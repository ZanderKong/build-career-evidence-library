from __future__ import annotations

import copy
from pathlib import Path

from .constants import ID_KEYS
from .errors import CareerLibraryError, VersionConflict
from .repository import (
    atomic_write_json,
    audit,
    entity_path,
    load_record,
    new_id,
    snapshot_record,
    update_manifest,
    utc_now,
)
from .validators import require_valid_record

IMMUTABLE_FIELDS = {"record_version", "created_at"}


def _changed_paths(before, after, prefix="$", result=None):
    result = result if result is not None else []
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(set(before) | set(after)):
            path = f"{prefix}.{key}"
            if key not in before or key not in after:
                result.append(path)
            else:
                _changed_paths(before[key], after[key], path, result)
    elif before != after:
        result.append(prefix)
    return result


def _prepare_nested_ids(entity: str, record: dict) -> None:
    now = utc_now()
    for fact in record.get("facts", []) + record.get("responsibility_facts", []):
        fact.setdefault("fact_id", new_id("fact"))
        fact.setdefault("updated_at", now)
    for capability in record.get("capabilities", []):
        capability.setdefault("capability_id", new_id("cap"))


def create(root: Path, entity: str, incoming: dict, reason: str) -> dict:
    id_key, prefix = ID_KEYS[entity]
    immutable = {id_key, "record_version", "created_at", "updated_at"}
    supplied = sorted(immutable & set(incoming))
    if supplied:
        raise CareerLibraryError(f"create input may not set generated fields: {', '.join(supplied)}")
    record = copy.deepcopy(incoming)
    now = utc_now()
    record[id_key] = new_id(prefix)
    record["record_version"] = 1
    record["created_at"] = now
    record["updated_at"] = now
    _prepare_nested_ids(entity, record)
    require_valid_record(entity, record)
    path = entity_path(root, entity, record[id_key] if entity not in {"profile", "interview-state"} else None)
    if path.exists():
        raise CareerLibraryError(f"record already exists: {record[id_key]}")
    atomic_write_json(path, record)
    audit(root, "create", entity=entity, record_id=record[id_key], changed_paths=["$"], reason=reason)
    update_manifest(root)
    return record


def mutate(
    root: Path,
    entity: str,
    record_id: str | None,
    mutation: dict,
    expected_version: int,
    reason: str,
    confirmed_by_user: bool = False,
) -> dict:
    before = load_record(root, entity, record_id)
    if before.get("redirect"):
        raise CareerLibraryError(f"record was merged; use {before['redirect']}")
    actual = before["record_version"]
    if actual != expected_version:
        raise VersionConflict(
            "record version conflict",
            details={
                "status": "version_conflict",
                "expected_version": expected_version,
                "actual_version": actual,
                "record_id": record_id,
            },
        )
    id_key, _ = ID_KEYS[entity]
    immutable = IMMUTABLE_FIELDS | {id_key}
    after = copy.deepcopy(before)
    allowed = {
        "set_fields",
        "unset_fields",
        "upsert_facts",
        "remove_fact_ids",
        "upsert_capabilities",
        "remove_capability_ids",
    }
    unknown = set(mutation) - allowed
    if unknown:
        raise CareerLibraryError(f"unknown mutation operations: {', '.join(sorted(unknown))}")
    for key, value in mutation.get("set_fields", {}).items():
        if key in immutable or "." in key:
            raise CareerLibraryError(f"immutable or nested set_fields path: {key}")
        after[key] = copy.deepcopy(value)
    for key in mutation.get("unset_fields", []):
        if key in immutable or "." in key:
            raise CareerLibraryError(f"immutable or nested unset_fields path: {key}")
        after.pop(key, None)
    if entity in {"experience", "contribution"}:
        fact_field = "facts" if entity == "contribution" else "responsibility_facts"
        facts = {fact["fact_id"]: fact for fact in after.get(fact_field, [])}
        for patch in mutation.get("upsert_facts", []):
            patch = copy.deepcopy(patch)
            fact_id = patch.get("fact_id")
            if fact_id and fact_id in facts:
                facts[fact_id].update({key: value for key, value in patch.items() if key != "fact_id"})
                facts[fact_id]["updated_at"] = utc_now()
            elif fact_id:
                raise CareerLibraryError(f"new fact may not supply an id: {fact_id}")
            else:
                patch["fact_id"] = new_id("fact")
                patch["updated_at"] = utc_now()
                facts[patch["fact_id"]] = patch
        remove_ids = set(mutation.get("remove_fact_ids", []))
        remove_caps = set(mutation.get("remove_capability_ids", []))
        for fact_id in remove_ids:
            if fact_id not in facts:
                raise CareerLibraryError(f"fact not found: {fact_id}")
            referenced = [
                cap
                for cap in after.get("capabilities", [])
                if cap["capability_id"] not in remove_caps and fact_id in cap["basis_fact_ids"]
            ]
            if referenced:
                raise CareerLibraryError(
                    f"fact {fact_id} still supports capabilities; update or remove them in the same mutation"
                )
            if facts[fact_id]["confirmation_status"] == "confirmed":
                if not confirmed_by_user:
                    raise CareerLibraryError("removing a confirmed fact requires --confirmed-by-user")
                facts[fact_id]["confirmation_status"] = "rejected"
                facts[fact_id]["updated_at"] = utc_now()
            else:
                del facts[fact_id]
        after[fact_field] = list(facts.values())
    if entity == "contribution":
        capabilities = {cap["capability_id"]: cap for cap in after.get("capabilities", [])}
        for patch in mutation.get("upsert_capabilities", []):
            patch = copy.deepcopy(patch)
            cap_id = patch.get("capability_id")
            if cap_id and cap_id in capabilities:
                capabilities[cap_id].update(
                    {key: value for key, value in patch.items() if key != "capability_id"}
                )
            elif cap_id:
                raise CareerLibraryError(f"new capability may not supply an id: {cap_id}")
            else:
                patch["capability_id"] = new_id("cap")
                capabilities[patch["capability_id"]] = patch
        for cap_id in mutation.get("remove_capability_ids", []):
            if cap_id not in capabilities:
                raise CareerLibraryError(f"capability not found: {cap_id}")
            del capabilities[cap_id]
        after["capabilities"] = list(capabilities.values())
    after["record_version"] = actual + 1
    after["updated_at"] = utc_now()
    require_valid_record(entity, after)
    snapshot_record(root, entity, before)
    path = entity_path(root, entity, record_id)
    atomic_write_json(path, after)
    changed = _changed_paths(before, after)
    audit(root, "mutate", entity=entity, record_id=before[id_key], changed_paths=changed, reason=reason)
    update_manifest(root)
    return {"record": after, "changed_paths": changed}


def replace_record(root: Path, entity: str, incoming: dict, reason: str) -> dict:
    """Deprecated whole-record compatibility operation."""
    id_key, _ = ID_KEYS[entity]
    record_id = incoming.get(id_key) or new_id(ID_KEYS[entity][1])
    incoming = copy.deepcopy(incoming)
    incoming[id_key] = record_id
    path = entity_path(root, entity, record_id)
    if path.exists():
        before = load_record(root, entity, record_id)
        snapshot_record(root, entity, before)
        incoming["created_at"] = before["created_at"]
        incoming["record_version"] = before["record_version"] + 1
    else:
        incoming.setdefault("record_version", 1)
        incoming.setdefault("created_at", utc_now())
    incoming["updated_at"] = utc_now()
    if entity == "interview-state":
        incoming.setdefault(
            "coverage_scope",
            {"type": "unknown", "experience_ids": [], "description": "兼容写入，覆盖范围待确认"},
        )
        incoming["next_questions"] = [
            item
            if isinstance(item, dict)
            else {
                "question_id": new_id("question"),
                "text": item,
                "phase": incoming.get("current_phase", "review"),
                "target_ids": [],
                "priority": 50,
                "reason": "deprecated upsert compatibility",
                "created_at": utc_now(),
            }
            for item in incoming.get("next_questions", [])[:3]
        ]
        converted = []
        for item in incoming.get("contradictions", []):
            if "contradiction_id" in item:
                converted.append(item)
            else:
                converted.append(
                    {
                        "contradiction_id": new_id("contradiction"),
                        "fact_ids": item.get("related_fact_ids", []),
                        "description": item["description"],
                        "status": item["status"],
                        "resolution": item.get("resolution", ""),
                        "created_at": utc_now(),
                        "resolved_at": None,
                    }
                )
        incoming["contradictions"] = converted
    _prepare_nested_ids(entity, incoming)
    require_valid_record(entity, incoming)
    atomic_write_json(path, incoming)
    audit(
        root,
        "replace_record_deprecated",
        entity=entity,
        record_id=record_id,
        changed_paths=["$"],
        reason=reason,
    )
    update_manifest(root)
    return incoming


def checkpoint(
    root: Path, incoming: dict, expected_version: int, reason: str, confirmed_by_user: bool
) -> dict:
    if not confirmed_by_user:
        raise CareerLibraryError("checkpoint requires --confirmed-by-user after reviewing its summary")
    if not isinstance(incoming.get("summary"), str) or not incoming["summary"].strip():
        raise CareerLibraryError("checkpoint input requires a non-empty user-reviewed summary")
    allowed = {
        "status",
        "current_phase",
        "current_experience_id",
        "current_contribution_id",
        "completed_experience_ids",
        "completed_contribution_ids",
        "pending_fact_ids",
        "contradictions",
        "next_questions",
        "coverage_scope",
    }
    updates = {key: value for key, value in incoming.items() if key in allowed}
    updates["last_checkpoint_at"] = utc_now()
    result = mutate(
        root, "interview-state", None, {"set_fields": updates}, expected_version, reason, confirmed_by_user
    )
    audit(
        root,
        "checkpoint",
        entity="interview-state",
        record_id=result["record"]["state_id"],
        changed_paths=result["changed_paths"],
        reason=reason,
    )
    return {"summary": incoming["summary"], **result}
