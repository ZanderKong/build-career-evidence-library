from __future__ import annotations

import copy
import shutil
from pathlib import Path

from .constants import SCHEMA_VERSION
from .errors import CareerLibraryError
from .repository import new_id, read_json, utc_now
from .transactions import Transaction
from .validators import validate_library


def _upgrade_date_range(record: dict) -> None:
    if "date_range" in record:
        record["date_range"].setdefault("start", None)
        record["date_range"].setdefault("end", None)
        record["date_range"].setdefault("current", False)


def _upgrade_facts(record: dict) -> None:
    for fact in record.get("facts", []) + record.get("responsibility_facts", []):
        if fact.get("value_status") == "exact" and "value" not in fact:
            fact["value"] = {"text": fact["statement"]}


def migration_preview(root: Path, to_version: str) -> dict:
    manifest = read_json(root / "manifest.json")
    source_version = manifest.get("schema_version")

    def semver(value):
        try:
            return tuple(int(part) for part in value.split("."))
        except (AttributeError, ValueError) as exc:
            raise CareerLibraryError(f"invalid schema version: {value}") from exc

    if semver(source_version) > semver(SCHEMA_VERSION):
        raise CareerLibraryError(f"library uses unsupported future schema {source_version}")
    if to_version != SCHEMA_VERSION:
        raise CareerLibraryError(f"only migration target {SCHEMA_VERSION} is supported")
    if source_version == SCHEMA_VERSION:
        return {
            "from": source_version,
            "to": to_version,
            "changes": [],
            "already_current": True,
            "mutated": False,
        }
    if source_version != "1.0.0":
        raise CareerLibraryError(f"no migration path from {source_version}")
    changes = [
        "manifest.schema_version",
        "manifest.record_version",
        "interview-state.next_questions",
        "interview-state.contradictions",
        "interview-state.coverage_scope",
        "date_range defaults",
    ]
    return {
        "from": source_version,
        "to": to_version,
        "changes": changes,
        "already_current": False,
        "mutated": False,
    }


def _migrated_records(root: Path) -> list[tuple[Path, dict]]:
    records = []
    manifest = read_json(root / "manifest.json")
    manifest["schema_version"] = SCHEMA_VERSION
    manifest["record_version"] = manifest.get("record_version", 1) + 1
    manifest["updated_at"] = utc_now()
    records.append((root / "manifest.json", manifest))
    for path in [
        root / "profile.json",
        *sorted((root / "experiences").glob("*.json")),
        *sorted((root / "contributions").glob("*.json")),
        *sorted((root / "sources").glob("*.json")),
    ]:
        record = read_json(path)
        _upgrade_date_range(record)
        _upgrade_facts(record)
        records.append((path, record))
    state_path = root / "state" / "interview.json"
    state = read_json(state_path)
    created = state.get("updated_at", utc_now())
    state["next_questions"] = [
        question
        if isinstance(question, dict)
        else {
            "question_id": new_id("question"),
            "text": question,
            "phase": state.get("current_phase", "review"),
            "target_ids": [],
            "priority": 50,
            "reason": "从 Schema 1.0 迁移，优先级待复核",
            "created_at": created,
        }
        for question in state.get("next_questions", [])[:3]
    ]
    converted = []
    for contradiction in state.get("contradictions", []):
        converted.append(
            {
                "contradiction_id": contradiction.get("contradiction_id", new_id("contradiction")),
                "fact_ids": contradiction.get("fact_ids", contradiction.get("related_fact_ids", [])),
                "description": contradiction["description"],
                "status": contradiction["status"],
                "resolution": contradiction.get("resolution", ""),
                "created_at": contradiction.get("created_at", created),
                "resolved_at": contradiction.get("resolved_at"),
            }
        )
    state["contradictions"] = converted
    state["coverage_scope"] = state.get(
        "coverage_scope",
        {"type": "unknown", "experience_ids": [], "description": "Schema 1.0 未记录覆盖范围"},
    )
    state["record_version"] = state.get("record_version", 1) + 1
    state["updated_at"] = utc_now()
    records.append((state_path, state))
    return records


def migrate(root: Path, to_version: str, *, apply: bool) -> dict:
    preview = migration_preview(root, to_version)
    if not apply or preview["already_current"]:
        return preview
    backup = root / "history" / "migration-backups" / f"1.0.0-to-{to_version}-{new_id('backup')}"
    backup.mkdir(parents=True)
    for relative in ("manifest.json", "profile.json", "experiences", "contributions", "sources", "state"):
        source = root / relative
        target = backup / relative
        if source.is_dir():
            shutil.copytree(source, target)
        elif source.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    tx = Transaction(root, "migrate", f"schema migration 1.0.0 to {to_version}")
    for path, record in _migrated_records(root):
        tx.add_json(path, copy.deepcopy(record))
    tx_id = tx.commit()
    issues = validate_library(root)
    if any(item["level"] == "error" for item in issues):
        raise CareerLibraryError(
            f"migration produced invalid library; recover transaction {tx_id}", details=issues
        )
    return {**preview, "mutated": True, "backup": str(backup), "transaction_id": tx_id}
