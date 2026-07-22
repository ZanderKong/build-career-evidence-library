from __future__ import annotations

import copy
import re
from pathlib import Path

from .constants import PUBLIC_OWNERSHIPS, SCHEMA_VERSION
from .repository import list_records
from .schema_registry import structural_issues


def normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", value.lower())


def is_public_fact(fact: dict) -> bool:
    return fact.get("confirmation_status") == "confirmed" and fact.get("disclosure") == "public"


def is_active_fact(fact: dict) -> bool:
    return fact.get("confirmation_status") != "rejected"


def _cap_matches(capability: dict, terms: list[str]) -> set[str]:
    haystack = [capability.get("label", ""), capability.get("normalized_key", "")]
    haystack.extend(capability.get("aliases", []))
    normalized = [normalize(value) for value in haystack]
    return {
        term
        for term in terms
        if any(normalize(term) in value or value in normalize(term) for value in normalized)
    }


def query_library(
    root: Path,
    *,
    capabilities=None,
    match="any",
    category=None,
    ownership=None,
    status=None,
    confirmed_only=False,
    public_only=False,
    include_suggested=False,
    support=None,
) -> dict:
    capabilities = capabilities or []
    support = support or ("complete" if public_only else "any")
    result = {
        "schema_version": SCHEMA_VERSION,
        "query": {
            "capabilities": capabilities,
            "match": match,
            "category": category,
            "ownership": ownership,
            "status": status,
            "confirmed_only": confirmed_only,
            "public_only": public_only,
            "include_suggested": include_suggested,
            "support": support,
        },
        "matches": [],
        "warnings": [],
    }
    source_disclosures = {item["source_id"]: item["disclosure"] for item in list_records(root, "source")}

    def visible_ref(ref):
        if not public_only or source_disclosures.get(ref["source_id"]) == "public":
            return copy.deepcopy(ref)
        return {"source_id": ref["source_id"]}

    for contribution in list_records(root, "contribution"):
        if contribution.get("status") == "tombstone" or (status and contribution.get("status") != status):
            continue
        facts_by_id = {fact["fact_id"]: fact for fact in contribution["facts"]}
        selected_caps = []
        matched_terms = set()
        for capability in contribution["capabilities"]:
            if category and capability["category"] != category:
                continue
            if capability["confirmation_status"] != "confirmed" and not include_suggested:
                continue
            terms = _cap_matches(capability, capabilities) if capabilities else set()
            if capabilities and not terms:
                continue
            matched_terms.update(terms)
            selected_caps.append(capability)
        if capabilities and (
            (match == "all" and matched_terms != set(capabilities)) or (match == "any" and not matched_terms)
        ):
            continue
        if capabilities and not selected_caps:
            continue
        if public_only and not selected_caps:
            continue
        support_rows = []
        visible_basis = set()
        all_basis = set()
        blocking = []
        for capability in selected_caps:
            ids = capability["basis_fact_ids"]
            existing = {
                fact_id for fact_id in ids if fact_id in facts_by_id and is_active_fact(facts_by_id[fact_id])
            }
            visible = {
                fact_id for fact_id in existing if not public_only or is_public_fact(facts_by_id[fact_id])
            }
            missing = set(ids) - existing
            hidden = existing - visible
            if not ids or not existing:
                cap_status = "missing"
            elif not missing and not hidden:
                cap_status = "complete"
            else:
                cap_status = "partial"
            support_rows.append(
                {
                    "capability_id": capability["capability_id"],
                    "label": capability["label"],
                    "status": cap_status,
                    "visible_basis_fact_ids": sorted(visible),
                    "hidden_basis_count": len(hidden),
                    "missing_basis_fact_ids": [] if public_only else sorted(missing),
                }
            )
            visible_basis.update(visible)
            all_basis.update(existing)
        statuses = {row["status"] for row in support_rows}
        if support == "complete" and statuses - {"complete"}:
            continue
        if support == "partial" and "partial" not in statuses:
            continue
        if public_only and any(row["status"] != "complete" for row in support_rows):
            continue
        basis_facts = [copy.deepcopy(facts_by_id[fact_id]) for fact_id in sorted(visible_basis)]
        if public_only:
            for fact in basis_facts:
                fact.pop("note", None)
                fact["source_refs"] = [visible_ref(ref) for ref in fact["source_refs"]]
        if ownership and not any(fact["ownership"] == ownership for fact in basis_facts):
            continue
        if confirmed_only and any(fact["confirmation_status"] != "confirmed" for fact in basis_facts):
            continue
        if any(row["status"] != "complete" for row in support_rows):
            blocking.append("capability_support_incomplete")
        if not basis_facts:
            blocking.append("no_visible_supporting_facts")
        if basis_facts and not any(fact["ownership"] in PUBLIC_OWNERSHIPS for fact in basis_facts):
            blocking.append("no_personal_ownership_evidence")
        if any(fact["confirmation_status"] != "confirmed" for fact in basis_facts):
            blocking.append("unconfirmed_supporting_fact")
        if any(fact["disclosure"] != "public" for fact in basis_facts):
            blocking.append("supporting_fact_not_public")
        warnings = []
        if statuses - {"complete"}:
            warnings.append("One or more capability mappings are only partially supported.")
        source_refs = []
        seen_refs = set()
        for fact in basis_facts:
            for ref in fact["source_refs"]:
                key = (ref["source_id"], ref.get("locator"))
                if key not in seen_refs:
                    source_refs.append(visible_ref(ref))
                    seen_refs.add(key)
        result["matches"].append(
            {
                "contribution_id": contribution["contribution_id"],
                "experience_id": contribution["experience_id"],
                "title": "公开贡献事件" if public_only else contribution["title"],
                "matched_capabilities": sorted({cap["label"] for cap in selected_caps}),
                "capability_support": support_rows,
                "match_basis_fact_ids": sorted(visible_basis),
                "hidden_basis_count": 0
                if public_only
                else sum(row["hidden_basis_count"] for row in support_rows),
                "facts": basis_facts,
                "source_refs": source_refs,
                "usable_for_resume": not blocking,
                "blocking_reasons": sorted(set(blocking)),
                "warnings": warnings,
            }
        )
    schema_issues = structural_issues("query-result", result)
    if schema_issues:
        raise AssertionError(f"internal query result schema failure: {schema_issues}")
    return result


def query_markdown(result: dict) -> str:
    lines = ["# 经历证据查询", ""]
    if not result["matches"]:
        return "\n".join(lines + ["没有匹配的贡献事件。", ""])
    for match in result["matches"]:
        lines.extend(
            [
                f"## {match['title']}",
                "",
                f"- contribution_id: `{match['contribution_id']}`",
                f"- 可用于简历: {'是' if match['usable_for_resume'] else '否'}",
                f"- 能力: {', '.join(match['matched_capabilities'])}",
                f"- 支撑事实: {', '.join(match['match_basis_fact_ids']) or '无'}",
                "",
            ]
        )
    return "\n".join(lines)
