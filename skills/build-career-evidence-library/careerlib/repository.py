from __future__ import annotations

import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .constants import ENTITY_DIRS, ID_KEYS, SCHEMA_VERSION
from .errors import CareerLibraryError, RecoveryRequired


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def read_json(path: Path | str) -> dict:
    with Path(path).open(encoding="utf-8") as handle:
        return json.load(handle)


def read_input(path: str) -> dict:
    if path == "-":
        import sys

        return json.load(sys.stdin)
    return read_json(path)


def atomic_write_json(path: Path | str, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def append_jsonl(path: Path, event: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n").encode()
    descriptor = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(descriptor, payload)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def ensure_library(root: Path | str, *, allow_recovery: bool = False) -> Path:
    root = Path(root).expanduser().resolve()
    if not (root / "manifest.json").is_file():
        raise CareerLibraryError(f"not a career library: missing manifest.json at {root}")
    if not allow_recovery and recovery_transactions(root):
        raise RecoveryRequired("library has an unfinished transaction; run recovery-status and recover")
    return root


def entity_path(root: Path, entity: str, record_id: str | None = None) -> Path:
    if entity == "profile":
        return root / "profile.json"
    if entity == "interview-state":
        return root / "state" / "interview.json"
    if entity not in ENTITY_DIRS or not record_id:
        raise CareerLibraryError(f"record id required for entity {entity}")
    return root / ENTITY_DIRS[entity] / f"{record_id}.json"


def load_record(root: Path, entity: str, record_id: str | None = None) -> dict:
    path = entity_path(root, entity, record_id)
    if not path.is_file():
        raise CareerLibraryError(f"record not found: {entity}/{record_id or ''}")
    record = read_json(path)
    id_key, _ = ID_KEYS[entity]
    if record_id is not None and record.get(id_key) != record_id:
        raise CareerLibraryError(f"record id does not match {entity}: {record_id}")
    if entity == "contribution" and record.get("status") == "tombstone":
        return {**record, "redirect": record.get("merged_into")}
    return record


def list_records(root: Path, entity: str) -> list[dict]:
    if entity not in ENTITY_DIRS:
        return [load_record(root, entity)]
    return [read_json(path) for path in sorted((root / ENTITY_DIRS[entity]).glob("*.json"))]


def snapshot_record(root: Path, entity: str, record: dict) -> Path:
    id_key, _ = ID_KEYS[entity]
    path = root / "history" / "records" / record[id_key] / f"{record.get('record_version', 1)}.json"
    if not path.exists():
        atomic_write_json(path, record)
    return path


def audit(
    root: Path, operation: str, *, entity=None, record_id=None, changed_paths=None, reason=None, tx_id=None
):
    event = {
        "event_id": new_id("event"),
        "timestamp": utc_now(),
        "operation": operation,
        "entity": entity,
        "record_id": record_id,
        "changed_paths": sorted(set(changed_paths or [])),
        "reason": reason,
        "transaction_id": tx_id,
    }
    append_jsonl(root / "history" / "events.jsonl", event)
    return event


def update_manifest(root: Path) -> None:
    manifest = read_json(root / "manifest.json")
    manifest["updated_at"] = utc_now()
    manifest["record_version"] = manifest.get("record_version", 1) + 1
    atomic_write_json(root / "manifest.json", manifest)


def recovery_transactions(root: Path) -> list[dict]:
    result = []
    for path in sorted((root / "history" / "transactions").glob("*/transaction.json")):
        data = read_json(path)
        if data.get("state") in {"prepared", "recovery_required"}:
            result.append(data)
    return result


def initialize(root: Path | str, locale: str = "zh-CN", display_name: str = "") -> dict:
    root = Path(root).expanduser().resolve()
    if root.exists() and any(root.iterdir()):
        raise CareerLibraryError(f"target directory is not empty: {root}")
    now = utc_now()
    for name in (
        "experiences",
        "contributions",
        "sources",
        "state",
        "history/records",
        "history/transactions",
    ):
        (root / name).mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "library_id": new_id("lib"),
        "record_version": 1,
        "locale": locale,
        "privacy_default": "unknown",
        "created_at": now,
        "updated_at": now,
    }
    profile = {
        "profile_id": new_id("profile"),
        "record_version": 1,
        "display_name": display_name,
        "display_name_confirmation": "unreviewed",
        "display_name_disclosure": "unknown",
        "contacts": {},
        "notes": [],
        "created_at": now,
        "updated_at": now,
    }
    state = {
        "state_id": new_id("state"),
        "record_version": 1,
        "status": "not_started",
        "current_phase": "timeline",
        "current_experience_id": None,
        "current_contribution_id": None,
        "completed_experience_ids": [],
        "completed_contribution_ids": [],
        "pending_fact_ids": [],
        "contradictions": [],
        "next_questions": [],
        "coverage_scope": {"type": "unknown", "experience_ids": [], "description": "尚未盘点"},
        "last_checkpoint_at": None,
        "created_at": now,
        "updated_at": now,
    }
    atomic_write_json(root / "manifest.json", manifest)
    atomic_write_json(root / "profile.json", profile)
    atomic_write_json(root / "state" / "interview.json", state)
    (root / "history" / "events.jsonl").touch(mode=0o600)
    return manifest
