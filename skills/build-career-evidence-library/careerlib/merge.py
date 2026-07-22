from __future__ import annotations

import copy
import difflib
from pathlib import Path

from .errors import CareerLibraryError
from .query import normalize
from .repository import entity_path, load_record, read_json, snapshot_record, utc_now
from .transactions import Transaction
from .validators import require_valid_record


def _similar_fact_pairs(left: dict, right: dict, threshold: float = 0.82) -> list[dict]:
    pairs = []
    for left_fact in left["facts"]:
        for right_fact in right["facts"]:
            if left_fact["kind"] != right_fact["kind"]:
                continue
            score = difflib.SequenceMatcher(
                None, normalize(left_fact["statement"]), normalize(right_fact["statement"])
            ).ratio()
            if score >= threshold:
                pairs.append(
                    {
                        "left_fact_id": left_fact["fact_id"],
                        "right_fact_id": right_fact["fact_id"],
                        "kind": left_fact["kind"],
                        "score": round(score, 3),
                    }
                )
    return pairs


def merge_preview(
    root: Path, target_id: str, duplicate_id: str, target_experience: str | None = None
) -> dict:
    target = load_record(root, "contribution", target_id)
    duplicate = load_record(root, "contribution", duplicate_id)
    if target.get("redirect") or duplicate.get("redirect"):
        raise CareerLibraryError("cannot merge a tombstone")
    target_fact_ids = {fact["fact_id"] for fact in target["facts"]}
    duplicate_fact_ids = {fact["fact_id"] for fact in duplicate["facts"]}

    def source_ids(record):
        return {ref["source_id"] for fact in record["facts"] for ref in fact["source_refs"]}

    disclosure_conflicts = []
    for pair in _similar_fact_pairs(target, duplicate):
        left = next(f for f in target["facts"] if f["fact_id"] == pair["left_fact_id"])
        right = next(f for f in duplicate["facts"] if f["fact_id"] == pair["right_fact_id"])
        if left["disclosure"] != right["disclosure"]:
            disclosure_conflicts.append(pair)
    projected = copy.deepcopy(target)
    projected["experience_id"] = target_experience or target["experience_id"]
    projected["facts"] = target["facts"] + duplicate["facts"]
    projected["capabilities"] = target["capabilities"] + duplicate["capabilities"]
    return {
        "target_id": target_id,
        "duplicate_id": duplicate_id,
        "experience_ids": sorted({target["experience_id"], duplicate["experience_id"]}),
        "cross_experience": target["experience_id"] != duplicate["experience_id"],
        "counts": {
            "target_facts": len(target["facts"]),
            "duplicate_facts": len(duplicate["facts"]),
            "target_capabilities": len(target["capabilities"]),
            "duplicate_capabilities": len(duplicate["capabilities"]),
        },
        "id_conflicts": sorted(target_fact_ids & duplicate_fact_ids),
        "similar_facts": _similar_fact_pairs(target, duplicate),
        "ownership_conflicts": [
            pair
            for pair in _similar_fact_pairs(target, duplicate)
            if next(f for f in target["facts"] if f["fact_id"] == pair["left_fact_id"])["ownership"]
            != next(f for f in duplicate["facts"] if f["fact_id"] == pair["right_fact_id"])["ownership"]
        ],
        "disclosure_conflicts": disclosure_conflicts,
        "source_conflicts": sorted(source_ids(target) ^ source_ids(duplicate)),
        "projected_record": projected,
        "mutated": False,
    }


def merge(
    root: Path,
    target_id: str,
    duplicate_id: str,
    *,
    confirmed_by_user: bool,
    reason: str,
    allow_cross_experience: bool = False,
    target_experience: str | None = None,
    resolution: dict | None = None,
) -> dict:
    if not confirmed_by_user:
        raise CareerLibraryError("merge requires --confirmed-by-user")
    preview = merge_preview(root, target_id, duplicate_id, target_experience)
    if preview["cross_experience"] and not (allow_cross_experience and target_experience):
        raise CareerLibraryError(
            "cross-experience merge requires --allow-cross-experience and --target-experience"
        )
    if preview["id_conflicts"]:
        raise CareerLibraryError("fact id conflict must be resolved before merge")
    resolution = resolution or {}
    fact_map = resolution.get("fact_id_map", {})
    for pair in preview["similar_facts"]:
        left, right = pair["left_fact_id"], pair["right_fact_id"]
        if fact_map.get(right) != left and fact_map.get(left) != right:
            raise CareerLibraryError("similar facts require an explicit fact_id_map resolution")
    target = load_record(root, "contribution", target_id)
    duplicate = load_record(root, "contribution", duplicate_id)
    kept_duplicate_facts = [fact for fact in duplicate["facts"] if fact["fact_id"] not in fact_map]
    merged = copy.deepcopy(target)
    merged["experience_id"] = target_experience or target["experience_id"]
    merged["facts"].extend(kept_duplicate_facts)
    existing_caps = {cap["capability_id"] for cap in merged["capabilities"]}
    for capability in duplicate["capabilities"]:
        if capability["capability_id"] in existing_caps:
            raise CareerLibraryError(f"capability id conflict: {capability['capability_id']}")
        capability = copy.deepcopy(capability)
        capability["basis_fact_ids"] = list(
            dict.fromkeys(fact_map.get(fid, fid) for fid in capability["basis_fact_ids"])
        )
        merged["capabilities"].append(capability)
    merged["aliases"] = list(
        dict.fromkeys(merged.get("aliases", []) + duplicate.get("aliases", []) + [duplicate_id])
    )
    merged["record_version"] += 1
    merged["updated_at"] = utc_now()
    tombstone = copy.deepcopy(duplicate)
    tombstone["status"] = "tombstone"
    tombstone["merged_into"] = target_id
    tombstone["facts"] = []
    tombstone["capabilities"] = []
    tombstone["record_version"] += 1
    tombstone["updated_at"] = utc_now()
    require_valid_record("contribution", merged)
    require_valid_record("contribution", tombstone)
    state = read_json(root / "state" / "interview.json")
    state["completed_contribution_ids"] = [
        target_id if value == duplicate_id else value for value in state["completed_contribution_ids"]
    ]
    state["completed_contribution_ids"] = list(dict.fromkeys(state["completed_contribution_ids"]))
    if state["current_contribution_id"] == duplicate_id:
        state["current_contribution_id"] = target_id
    state["pending_fact_ids"] = list(
        dict.fromkeys(fact_map.get(value, value) for value in state["pending_fact_ids"])
    )
    for contradiction in state["contradictions"]:
        contradiction["fact_ids"] = list(
            dict.fromkeys(fact_map.get(value, value) for value in contradiction["fact_ids"])
        )
    state["record_version"] += 1
    state["updated_at"] = utc_now()
    require_valid_record("interview-state", state)
    snapshot_record(root, "contribution", target)
    snapshot_record(root, "contribution", duplicate)
    tx = Transaction(root, "merge", reason)
    tx.add_json(entity_path(root, "contribution", target_id), merged)
    tx.add_json(entity_path(root, "contribution", duplicate_id), tombstone)
    tx.add_json(root / "state" / "interview.json", state)
    tx_id = tx.commit()
    return {
        "status": "merged",
        "target_id": target_id,
        "tombstone_id": duplicate_id,
        "transaction_id": tx_id,
        "aliases": merged["aliases"],
    }
