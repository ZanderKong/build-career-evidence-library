from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from .constants import SCHEMA_VERSION
from .errors import ValidationFailure
from .repository import list_records, read_json, recovery_transactions
from .schema_registry import structural_issues


def issue(level: str, path: str, message: str, rule: str = "semantic") -> dict:
    return {"level": level, "path": path, "message": message, "rule": rule}


def _date_key(value: str | None, precision: str) -> tuple[int, int, int] | None:
    if value is None or precision == "unknown":
        return None
    formats = {
        "day": r"^(\d{4})-(\d{2})-(\d{2})$",
        "month": r"^(\d{4})-(\d{2})$",
        "quarter": r"^(\d{4})-Q([1-4])$",
        "year": r"^(\d{4})$",
        "approximate": r"^(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?$",
    }
    match = re.fullmatch(formats.get(precision, r"$^"), value)
    if not match:
        return None
    year = int(match.group(1))
    second = int(match.group(2) or 1) if match.lastindex and match.lastindex >= 2 else 1
    third = int(match.group(3) or 1) if match.lastindex and match.lastindex >= 3 else 1
    if precision == "quarter":
        second = (second - 1) * 3 + 1
    try:
        date(year, second, third)
    except ValueError:
        return None
    return year, second, third


def _fact_semantics(fact: dict, path: str) -> list[dict]:
    issues = []
    status, value = fact.get("value_status"), fact.get("value")
    if status == "range" and isinstance(value, dict):
        if (
            value.get("lower") is not None
            and value.get("upper") is not None
            and value["lower"] > value["upper"]
        ):
            issues.append(issue("error", f"{path}.value", "range lower must not exceed upper"))
    if fact.get("disclosure") == "public" and fact.get("confirmation_status") != "confirmed":
        issues.append(issue("error", path, "public fact must be confirmed"))
    return issues


def _date_semantics(record: dict, path: str) -> list[dict]:
    date_range = record.get("date_range")
    if not isinstance(date_range, dict):
        return []
    issues = []
    precision = date_range.get("precision")
    start, end = date_range.get("start"), date_range.get("end")
    start_key, end_key = _date_key(start, precision), _date_key(end, precision)
    if start is not None and start_key is None:
        issues.append(issue("error", f"{path}.date_range.start", f"invalid {precision} date"))
    if end is not None and end_key is None:
        issues.append(issue("error", f"{path}.date_range.end", f"invalid {precision} date"))
    if start_key and end_key and start_key > end_key:
        issues.append(issue("error", f"{path}.date_range", "start must not be after end"))
    if date_range.get("current") and end is not None:
        issues.append(issue("error", f"{path}.date_range.end", "current date range requires a null end"))
    return issues


def validate_record(entity: str, record: dict, path: str = "$") -> list[dict]:
    issues = structural_issues(entity, record)
    if issues:
        return issues
    if entity in {"experience", "contribution"}:
        issues.extend(_date_semantics(record, path))
    facts = record.get("facts", []) + record.get("responsibility_facts", [])
    for index, fact in enumerate(facts):
        issues.extend(_fact_semantics(fact, f"{path}.facts[{index}]"))
    if entity == "contribution":
        fact_ids = {fact["fact_id"] for fact in record["facts"]}
        for index, capability in enumerate(record["capabilities"]):
            missing = sorted(set(capability["basis_fact_ids"]) - fact_ids)
            if missing:
                issues.append(
                    issue(
                        "error",
                        f"{path}.capabilities[{index}].basis_fact_ids",
                        f"unknown fact ids: {', '.join(missing)}",
                    )
                )
        status = record["status"]
        active = [fact for fact in record["facts"] if fact["confirmation_status"] != "rejected"]
        if status in {"review_ready", "confirmed"}:
            if not any(fact["kind"] == "action" for fact in active):
                issues.append(issue("error", f"{path}.status", "review_ready requires an action fact"))
            if not any(fact["kind"] in {"result", "failure", "learning"} for fact in active):
                issues.append(
                    issue("error", f"{path}.status", "review_ready requires result, failure, or learning")
                )
            action_facts = [fact for fact in active if fact["kind"] == "action"]
            if action_facts and all(fact["ownership"] == "unknown" for fact in action_facts):
                issues.append(issue("error", f"{path}.status", "action ownership must be known"))
        if status == "confirmed":
            if any(fact["confirmation_status"] != "confirmed" for fact in active):
                issues.append(
                    issue("error", f"{path}.status", "confirmed contribution has unconfirmed facts")
                )
            if any(cap["confirmation_status"] != "confirmed" for cap in record["capabilities"]):
                issues.append(
                    issue("error", f"{path}.status", "confirmed contribution has suggested capabilities")
                )
    return issues


def collect_library(root: Path) -> dict:
    return {
        "manifest": read_json(root / "manifest.json"),
        "profile": read_json(root / "profile.json"),
        "interview-state": read_json(root / "state" / "interview.json"),
        "experience": list_records(root, "experience"),
        "contribution": list_records(root, "contribution"),
        "source": list_records(root, "source"),
    }


def validate_library(root: Path, *, strict: bool = True) -> list[dict]:
    issues = []
    data = collect_library(root)
    version = data["manifest"].get("schema_version")
    if version != SCHEMA_VERSION:
        issues.append(
            issue("error", "$.manifest.schema_version", f"expected {SCHEMA_VERSION}, got {version}")
        )
        return issues
    for entity in ("manifest", "profile", "interview-state"):
        issues.extend(validate_record(entity, data[entity], f"$.{entity}"))
    for entity in ("experience", "source", "contribution"):
        for index, record in enumerate(data[entity]):
            issues.extend(validate_record(entity, record, f"$.{entity}[{index}]"))
    source_ids = {record["source_id"] for record in data["source"]}
    experience_ids = {record["experience_id"] for record in data["experience"]}
    contributions = {record["contribution_id"]: record for record in data["contribution"]}
    fact_ids = set()
    for record in data["experience"] + data["contribution"]:
        for fact in record.get("responsibility_facts", []) + record.get("facts", []):
            if fact["fact_id"] in fact_ids:
                issues.append(issue("error", "$.facts", f"duplicate fact id: {fact['fact_id']}"))
            fact_ids.add(fact["fact_id"])
            for ref in fact["source_refs"]:
                if ref["source_id"] not in source_ids:
                    issues.append(issue("error", "$.source_refs", f"missing source: {ref['source_id']}"))
    for experience in data["experience"]:
        for ref in experience["source_refs"]:
            if ref["source_id"] not in source_ids:
                issues.append(
                    issue("error", "$.experience.source_refs", f"missing source: {ref['source_id']}")
                )
    for contribution in data["contribution"]:
        if contribution["experience_id"] not in experience_ids:
            issues.append(
                issue(
                    "error",
                    "$.contribution.experience_id",
                    f"missing experience: {contribution['experience_id']}",
                )
            )
    state = data["interview-state"]
    if state["current_experience_id"] is not None and state["current_experience_id"] not in experience_ids:
        issues.append(
            issue("error", "$.interview-state.current_experience_id", "current experience does not exist")
        )
    if state["current_contribution_id"] is not None and state["current_contribution_id"] not in contributions:
        issues.append(
            issue("error", "$.interview-state.current_contribution_id", "current contribution does not exist")
        )
    referenced = set(state["pending_fact_ids"])
    for contradiction in state["contradictions"]:
        referenced.update(contradiction["fact_ids"])
    for missing in sorted(referenced - fact_ids):
        issues.append(issue("error", "$.interview-state", f"state references missing fact: {missing}"))
    for contribution_id, record in contributions.items():
        seen = {contribution_id}
        current = record
        while current.get("merged_into"):
            target = current["merged_into"]
            if target in seen:
                issues.append(issue("error", "$.contribution.merged_into", "alias cycle detected"))
                break
            seen.add(target)
            if target not in contributions:
                issues.append(issue("error", "$.contribution.merged_into", f"missing merge target: {target}"))
                break
            current = contributions[target]
        if record["status"] == "tombstone" and record.get("merged_into") in contributions:
            if contributions[record["merged_into"]]["status"] == "tombstone":
                issues.append(issue("error", "$.contribution.merged_into", "merge target must be active"))
    if recovery_transactions(root):
        issues.append(issue("error", "$.history.transactions", "recovery required", "recovery"))
    if not strict:
        for item in issues:
            if item["rule"] not in {"schema", "recovery"}:
                item["level"] = "warning"
    return issues


def require_valid_record(entity: str, record: dict) -> None:
    issues = validate_record(entity, record)
    if any(item["level"] == "error" for item in issues):
        raise ValidationFailure(f"invalid {entity} record", details=issues)


def require_valid_library(root: Path) -> None:
    issues = validate_library(root)
    if any(item["level"] == "error" for item in issues):
        raise ValidationFailure("library validation failed", details=issues)
