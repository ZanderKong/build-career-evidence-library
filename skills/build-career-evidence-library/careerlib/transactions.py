from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from .errors import CareerLibraryError
from .repository import atomic_write_json, audit, new_id, read_json, utc_now


class Transaction:
    """Recoverable multi-file replacement transaction."""

    def __init__(self, root: Path, operation: str, reason: str):
        self.root = root
        self.tx_id = new_id("tx")
        self.directory = root / "history" / "transactions" / self.tx_id
        self.operation = operation
        self.reason = reason
        self.entries: list[dict] = []

    def add_json(self, path: Path, data: dict) -> None:
        relative = path.relative_to(self.root).as_posix()
        index = len(self.entries)
        prepared = self.directory / "prepared" / f"{index}.json"
        backup = self.directory / "backups" / f"{index}.json"
        atomic_write_json(prepared, data)
        existed = path.exists()
        if existed:
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup)
        self.entries.append(
            {
                "path": relative,
                "prepared": str(prepared.relative_to(self.directory)),
                "backup": str(backup.relative_to(self.directory)),
                "existed": existed,
            }
        )

    def _descriptor(self, state: str, replaced: int = 0, error: str | None = None) -> dict:
        return {
            "transaction_id": self.tx_id,
            "operation": self.operation,
            "reason": self.reason,
            "state": state,
            "created_at": utc_now(),
            "replaced_count": replaced,
            "entries": self.entries,
            "error": error,
        }

    def commit(self) -> str:
        descriptor_path = self.directory / "transaction.json"
        atomic_write_json(descriptor_path, self._descriptor("prepared"))
        replaced = 0
        try:
            for entry in self.entries:
                target = self.root / entry["path"]
                target.parent.mkdir(parents=True, exist_ok=True)
                prepared = self.directory / entry["prepared"]
                descriptor, temporary = tempfile.mkstemp(prefix=f".{target.name}.", dir=str(target.parent))
                os.close(descriptor)
                shutil.copy2(prepared, temporary)
                os.replace(temporary, target)
                replaced += 1
                if os.environ.get("CAREERLIB_FAIL_AFTER_REPLACE") == str(replaced):
                    raise OSError("simulated transaction interruption")
        except Exception as exc:
            atomic_write_json(descriptor_path, self._descriptor("recovery_required", replaced, str(exc)))
            raise CareerLibraryError(f"transaction {self.tx_id} requires recovery: {exc}") from exc
        atomic_write_json(descriptor_path, self._descriptor("committed", replaced))
        audit(
            self.root,
            self.operation,
            changed_paths=[entry["path"] for entry in self.entries],
            reason=self.reason,
            tx_id=self.tx_id,
        )
        return self.tx_id


def recovery_status(root: Path) -> list[dict]:
    statuses = []
    for path in sorted((root / "history" / "transactions").glob("*/transaction.json")):
        data = read_json(path)
        if data.get("state") in {"prepared", "recovery_required"}:
            statuses.append(
                {
                    "transaction_id": data["transaction_id"],
                    "state": data["state"],
                    "operation": data["operation"],
                    "replaced_count": data.get("replaced_count", 0),
                    "recommendation": "rollback",
                }
            )
    return statuses


def recover(root: Path, tx_id: str, action: str) -> dict:
    directory = root / "history" / "transactions" / tx_id
    path = directory / "transaction.json"
    if not path.is_file():
        raise CareerLibraryError(f"transaction not found: {tx_id}")
    data = read_json(path)
    if data.get("state") not in {"prepared", "recovery_required"}:
        raise CareerLibraryError(f"transaction is not recoverable: {data.get('state')}")
    entries = data["entries"]
    if action == "rollback":
        for entry in reversed(entries):
            target = root / entry["path"]
            backup = directory / entry["backup"]
            if entry["existed"]:
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup, target)
            elif target.exists():
                target.unlink()
        state = "rolled_back"
    elif action == "complete":
        for entry in entries:
            target = root / entry["path"]
            prepared = directory / entry["prepared"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(prepared, target)
        state = "committed"
    else:
        raise CareerLibraryError("recovery action must be rollback or complete")
    data["state"] = state
    data["recovered_at"] = utc_now()
    atomic_write_json(path, data)
    audit(root, f"recover_{action}", changed_paths=[item["path"] for item in entries], tx_id=tx_id)
    return {"transaction_id": tx_id, "state": state}
