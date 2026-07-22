#!/usr/bin/env python3
"""Dependency-free CLI for a versioned, evidence-backed career library."""

import argparse
import difflib
import json
import os
import re
import sys
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path


SCHEMA_VERSION = "1.0.0"
ID_KEYS = {
    "profile": ("profile_id", "profile"),
    "experience": ("experience_id", "exp"),
    "contribution": ("contribution_id", "contrib"),
    "source": ("source_id", "src"),
    "interview-state": ("state_id", "state"),
}
ENTITY_DIRS = {
    "experience": "experiences",
    "contribution": "contributions",
    "source": "sources",
}
FACT_KINDS = {
    "context", "problem", "goal", "constraint", "responsibility",
    "collaboration_boundary", "action", "method", "tool", "result",
    "failure", "learning",
}
VALUE_STATUSES = {"exact", "estimated", "range", "qualitative", "unknown"}
CONFIRMATION_STATUSES = {"confirmed", "unreviewed", "conflicted", "rejected"}
OWNERSHIPS = {
    "individual", "led_others", "participated", "team_shared",
    "organization_outcome", "unknown",
}
CONFIDENCES = {"high", "medium", "low", "unknown"}
DISCLOSURES = {"unknown", "public", "public_after_redaction", "confidential", "restricted"}
CAPABILITY_CATEGORIES = {
    "work_activity", "knowledge", "method", "tool", "domain",
    "problem_type", "project_stage", "collaboration_management",
}
CONTRIBUTION_STATUSES = {
    "discovered", "in_progress", "review_ready", "confirmed", "archived", "tombstone",
}
EXPERIENCE_TYPES = {
    "employment", "project", "education", "research", "volunteer", "freelance",
    "entrepreneurship", "internship", "caregiving", "career_break", "other",
}
INTERVIEW_STATUSES = {"not_started", "active", "paused", "review", "complete"}
INTERVIEW_PHASES = {
    "timeline", "projects", "contribution", "ownership", "actions", "results",
    "evidence", "capabilities", "review", "complete",
}
SOURCE_TYPES = {
    "user_statement", "document", "data", "certificate", "work_sample",
    "public_url", "third_party_statement",
}


def utc_now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def new_id(prefix):
    return "%s_%s" % (prefix, uuid.uuid4().hex)


def read_json(path):
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def read_input(path):
    if path == "-":
        return json.load(sys.stdin)
    return read_json(path)


def atomic_write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".%s." % path.name, suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=False)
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


def append_event(root, event):
    event_path = Path(root) / "history" / "events.jsonl"
    event_path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
    descriptor = os.open(str(event_path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(descriptor, line.encode("utf-8"))
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def output_json(data):
    json.dump(data, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


def ensure_library(root):
    root = Path(root).expanduser().resolve()
    if not (root / "manifest.json").is_file():
        raise ValueError("not a career library: missing manifest.json at %s" % root)
    return root


def entity_path(root, entity, record_id=None):
    root = Path(root)
    if entity == "profile":
        return root / "profile.json"
    if entity == "interview-state":
        return root / "state" / "interview.json"
    if record_id is None:
        raise ValueError("record id required for %s" % entity)
    return root / ENTITY_DIRS[entity] / (record_id + ".json")


def snapshot(root, entity, record):
    id_key, _ = ID_KEYS[entity]
    record_id = record[id_key]
    version = record.get("record_version", 1)
    path = Path(root) / "history" / "records" / record_id / (str(version) + ".json")
    if not path.exists():
        atomic_write_json(path, record)


def update_manifest(root):
    path = Path(root) / "manifest.json"
    manifest = read_json(path)
    manifest["updated_at"] = utc_now()
    atomic_write_json(path, manifest)


def issue(level, path, message):
    return {"level": level, "path": path, "message": message}


def require_keys(record, keys, path, issues):
    for key in keys:
        if key not in record:
            issues.append(issue("error", path, "missing required field: %s" % key))


def validate_id(value, prefix):
    return isinstance(value, str) and re.fullmatch(r"%s_[0-9a-f]{32}" % re.escape(prefix), value) is not None


def validate_source_ref(ref, path, source_ids, issues):
    if not isinstance(ref, dict) or not validate_id(ref.get("source_id"), "src"):
        issues.append(issue("error", path, "invalid source_ref"))
        return
    if source_ids is not None and ref["source_id"] not in source_ids:
        issues.append(issue("error", path, "source does not exist: %s" % ref["source_id"]))


def validate_fact(fact, path, source_ids, issues):
    required = {
        "fact_id", "kind", "statement", "value_status", "confirmation_status",
        "ownership", "confidence", "disclosure", "source_refs", "updated_at",
    }
    if not isinstance(fact, dict):
        issues.append(issue("error", path, "fact must be an object"))
        return
    require_keys(fact, required, path, issues)
    if not validate_id(fact.get("fact_id"), "fact"):
        issues.append(issue("error", path + ".fact_id", "invalid fact id"))
    if fact.get("kind") not in FACT_KINDS:
        issues.append(issue("error", path + ".kind", "invalid fact kind"))
    if not isinstance(fact.get("statement"), str) or not fact.get("statement", "").strip():
        issues.append(issue("error", path + ".statement", "statement must be non-empty"))
    if fact.get("value_status") not in VALUE_STATUSES:
        issues.append(issue("error", path + ".value_status", "invalid value status"))
    if fact.get("confirmation_status") not in CONFIRMATION_STATUSES:
        issues.append(issue("error", path + ".confirmation_status", "invalid confirmation status"))
    if fact.get("ownership") not in OWNERSHIPS:
        issues.append(issue("error", path + ".ownership", "invalid ownership"))
    if fact.get("confidence") not in CONFIDENCES:
        issues.append(issue("error", path + ".confidence", "invalid confidence"))
    if fact.get("disclosure") not in DISCLOSURES:
        issues.append(issue("error", path + ".disclosure", "invalid disclosure"))
    refs = fact.get("source_refs")
    if not isinstance(refs, list) or not refs:
        issues.append(issue("error", path + ".source_refs", "every fact needs at least one source"))
    else:
        for index, ref in enumerate(refs):
            validate_source_ref(ref, "%s.source_refs[%d]" % (path, index), source_ids, issues)
    if fact.get("value_status") in {"estimated", "range"}:
        value = fact.get("value")
        if not isinstance(value, dict) or not str(value.get("basis", "")).strip():
            issues.append(issue("error", path + ".value.basis", "estimated/range value requires a user-provided basis"))
    if fact.get("disclosure") == "public" and fact.get("confirmation_status") != "confirmed":
        issues.append(issue("error", path, "public fact must be confirmed"))


def validate_capability(capability, path, fact_ids, issues):
    required = {
        "capability_id", "category", "label", "normalized_key",
        "basis_fact_ids", "confirmation_status",
    }
    if not isinstance(capability, dict):
        issues.append(issue("error", path, "capability must be an object"))
        return
    require_keys(capability, required, path, issues)
    if not validate_id(capability.get("capability_id"), "cap"):
        issues.append(issue("error", path + ".capability_id", "invalid capability id"))
    if capability.get("category") not in CAPABILITY_CATEGORIES:
        issues.append(issue("error", path + ".category", "invalid capability category"))
    key = capability.get("normalized_key")
    if not isinstance(key, str) or re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key) is None:
        issues.append(issue("error", path + ".normalized_key", "use lowercase kebab-case"))
    basis = capability.get("basis_fact_ids")
    if not isinstance(basis, list) or not basis:
        issues.append(issue("error", path + ".basis_fact_ids", "capability needs supporting facts"))
    else:
        for fact_id in basis:
            if fact_id not in fact_ids:
                issues.append(issue("error", path + ".basis_fact_ids", "unknown basis fact: %s" % fact_id))
    if capability.get("confirmation_status") not in {"suggested", "confirmed"}:
        issues.append(issue("error", path + ".confirmation_status", "invalid capability confirmation status"))


def validate_entity_record(entity, record, path, source_ids=None, experience_ids=None, contribution_ids=None):
    issues = []
    if not isinstance(record, dict):
        return [issue("error", path, "record must be an object")]
    id_key, prefix = ID_KEYS[entity]
    common = {id_key, "record_version", "created_at", "updated_at"}
    require_keys(record, common, path, issues)
    if not validate_id(record.get(id_key), prefix):
        issues.append(issue("error", path + "." + id_key, "invalid prefixed UUID4"))
    if not isinstance(record.get("record_version"), int) or record.get("record_version", 0) < 1:
        issues.append(issue("error", path + ".record_version", "must be an integer >= 1"))

    if entity == "profile":
        require_keys(record, {"display_name", "display_name_confirmation", "display_name_disclosure", "contacts"}, path, issues)
        if record.get("display_name_confirmation") not in CONFIRMATION_STATUSES:
            issues.append(issue("error", path + ".display_name_confirmation", "invalid confirmation status"))
        if record.get("display_name_disclosure") not in DISCLOSURES:
            issues.append(issue("error", path + ".display_name_disclosure", "invalid disclosure"))
        if record.get("display_name_disclosure") == "public" and record.get("display_name_confirmation") != "confirmed":
            issues.append(issue("error", path + ".display_name", "public display name must be confirmed"))
        contacts = record.get("contacts", {})
        if not isinstance(contacts, dict):
            issues.append(issue("error", path + ".contacts", "contacts must be an object"))
        else:
            for name, field in contacts.items():
                if not isinstance(field, dict) or not isinstance(field.get("value"), str):
                    issues.append(issue("error", path + ".contacts." + name, "invalid contact field"))
                elif field.get("disclosure") == "public" and field.get("confirmation_status") != "confirmed":
                    issues.append(issue("error", path + ".contacts." + name, "public contact must be confirmed"))

    elif entity == "source":
        require_keys(record, {"source_type", "title", "summary", "captured_at", "availability", "disclosure", "full_text_retained"}, path, issues)
        if record.get("source_type") not in SOURCE_TYPES:
            issues.append(issue("error", path + ".source_type", "invalid source type"))
        if record.get("availability") not in {"available", "unavailable", "unknown"}:
            issues.append(issue("error", path + ".availability", "invalid availability"))
        if record.get("disclosure") not in DISCLOSURES:
            issues.append(issue("error", path + ".disclosure", "invalid disclosure"))
        if not isinstance(record.get("full_text_retained"), bool):
            issues.append(issue("error", path + ".full_text_retained", "must be a boolean"))
        digest = record.get("sha256")
        if digest is not None and (not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None):
            issues.append(issue("error", path + ".sha256", "invalid SHA-256"))

    elif entity == "experience":
        require_keys(record, {"experience_type", "title", "organization", "date_range", "responsibility_facts", "source_refs", "confirmation_status", "disclosure"}, path, issues)
        if record.get("experience_type") not in EXPERIENCE_TYPES:
            issues.append(issue("error", path + ".experience_type", "invalid experience type"))
        if record.get("confirmation_status") not in CONFIRMATION_STATUSES:
            issues.append(issue("error", path + ".confirmation_status", "invalid confirmation status"))
        if record.get("disclosure") not in DISCLOSURES:
            issues.append(issue("error", path + ".disclosure", "invalid disclosure"))
        if record.get("disclosure") == "public" and record.get("confirmation_status") != "confirmed":
            issues.append(issue("error", path, "public experience must be confirmed"))
        if record.get("status") not in {"active", "complete", "archived"}:
            issues.append(issue("error", path + ".status", "invalid experience status"))
        facts = record.get("responsibility_facts", [])
        if not isinstance(facts, list):
            issues.append(issue("error", path + ".responsibility_facts", "must be an array"))
        else:
            for index, fact in enumerate(facts):
                validate_fact(fact, "%s.responsibility_facts[%d]" % (path, index), source_ids, issues)
        refs = record.get("source_refs")
        if not isinstance(refs, list) or not refs:
            issues.append(issue("error", path + ".source_refs", "experience needs at least one source"))
        else:
            for index, ref in enumerate(refs):
                validate_source_ref(ref, "%s.source_refs[%d]" % (path, index), source_ids, issues)

    elif entity == "contribution":
        require_keys(record, {"experience_id", "title", "status", "facts", "capabilities", "aliases"}, path, issues)
        if experience_ids is not None and record.get("experience_id") not in experience_ids:
            issues.append(issue("error", path + ".experience_id", "experience does not exist"))
        if record.get("status") not in CONTRIBUTION_STATUSES:
            issues.append(issue("error", path + ".status", "invalid contribution status"))
        facts = record.get("facts")
        fact_ids = set()
        if not isinstance(facts, list) or not facts:
            issues.append(issue("error", path + ".facts", "contribution needs at least one fact"))
        else:
            for index, fact in enumerate(facts):
                validate_fact(fact, "%s.facts[%d]" % (path, index), source_ids, issues)
                if isinstance(fact, dict) and fact.get("fact_id") in fact_ids:
                    issues.append(issue("error", "%s.facts[%d].fact_id" % (path, index), "duplicate fact id"))
                elif isinstance(fact, dict):
                    fact_ids.add(fact.get("fact_id"))
        capabilities = record.get("capabilities", [])
        if not isinstance(capabilities, list):
            issues.append(issue("error", path + ".capabilities", "must be an array"))
        else:
            for index, capability in enumerate(capabilities):
                validate_capability(capability, "%s.capabilities[%d]" % (path, index), fact_ids, issues)
        if record.get("status") == "tombstone":
            target = record.get("merged_into")
            if not target:
                issues.append(issue("error", path + ".merged_into", "tombstone needs merged_into"))
            elif contribution_ids is not None and target not in contribution_ids:
                issues.append(issue("error", path + ".merged_into", "merge target does not exist"))

    elif entity == "interview-state":
        required = {
            "status", "current_phase", "current_experience_id", "current_contribution_id",
            "completed_experience_ids", "completed_contribution_ids", "pending_fact_ids",
            "contradictions", "next_questions",
        }
        require_keys(record, required, path, issues)
        if record.get("status") not in INTERVIEW_STATUSES:
            issues.append(issue("error", path + ".status", "invalid interview status"))
        if record.get("current_phase") not in INTERVIEW_PHASES:
            issues.append(issue("error", path + ".current_phase", "invalid interview phase"))
        if len(record.get("next_questions", [])) > 3:
            issues.append(issue("error", path + ".next_questions", "store at most three next questions"))
        current_exp = record.get("current_experience_id")
        if current_exp and experience_ids is not None and current_exp not in experience_ids:
            issues.append(issue("error", path + ".current_experience_id", "experience does not exist"))
        current_contrib = record.get("current_contribution_id")
        if current_contrib and contribution_ids is not None and current_contrib not in contribution_ids:
            issues.append(issue("error", path + ".current_contribution_id", "contribution does not exist"))
    return issues


def load_records(directory, id_key):
    records = {}
    directory = Path(directory)
    if not directory.exists():
        return records
    for path in sorted(directory.glob("*.json")):
        try:
            record = read_json(path)
            record_id = record.get(id_key, path.stem)
            if record_id in records:
                records[path.stem] = (path, ValueError("duplicate record id: %s" % record_id))
            else:
                records[record_id] = (path, record)
        except (OSError, json.JSONDecodeError) as exc:
            records[path.stem] = (path, exc)
    return records


def collect_library(root):
    root = Path(root)
    sources = load_records(root / "sources", "source_id")
    experiences = load_records(root / "experiences", "experience_id")
    contributions = load_records(root / "contributions", "contribution_id")
    return sources, experiences, contributions


def validate_library(root):
    root = Path(root)
    issues = []
    manifest_path = root / "manifest.json"
    try:
        manifest = read_json(manifest_path)
        require_keys(manifest, {"schema_version", "library_id", "locale", "privacy_default", "created_at", "updated_at"}, "manifest.json", issues)
        if manifest.get("schema_version") != SCHEMA_VERSION:
            issues.append(issue("error", "manifest.json.schema_version", "expected %s" % SCHEMA_VERSION))
        if not validate_id(manifest.get("library_id"), "lib"):
            issues.append(issue("error", "manifest.json.library_id", "invalid library id"))
        if manifest.get("privacy_default") != "unknown":
            issues.append(issue("error", "manifest.json.privacy_default", "privacy default must remain unknown"))
    except (OSError, json.JSONDecodeError) as exc:
        issues.append(issue("error", "manifest.json", str(exc)))
        return issues

    sources, experiences, contributions = collect_library(root)
    source_ids = {key for key, (_, value) in sources.items() if isinstance(value, dict)}
    experience_ids = {key for key, (_, value) in experiences.items() if isinstance(value, dict)}
    contribution_ids = {key for key, (_, value) in contributions.items() if isinstance(value, dict)}

    for entity, records in (("source", sources), ("experience", experiences), ("contribution", contributions)):
        id_key, _ = ID_KEYS[entity]
        for _, (path, record) in records.items():
            relative = str(path.relative_to(root))
            if isinstance(record, Exception):
                issues.append(issue("error", relative, str(record)))
            else:
                if path.stem != record.get(id_key):
                    issues.append(issue("error", relative, "filename must equal %s" % record.get(id_key)))
                issues.extend(validate_entity_record(entity, record, relative, source_ids, experience_ids, contribution_ids))

    for entity, path in (("profile", root / "profile.json"), ("interview-state", root / "state" / "interview.json")):
        try:
            record = read_json(path)
            issues.extend(validate_entity_record(entity, record, str(path.relative_to(root)), source_ids, experience_ids, contribution_ids))
        except (OSError, json.JSONDecodeError) as exc:
            issues.append(issue("error", str(path.relative_to(root)), str(exc)))
    return issues


def cmd_init(args):
    root = Path(args.library).expanduser().resolve()
    if (root / "manifest.json").exists():
        raise ValueError("library already initialized: %s" % root)
    if root.exists() and any(root.iterdir()):
        raise ValueError("refusing to initialize a non-empty directory: %s" % root)
    for relative in ("experiences", "contributions", "sources", "state", "history/records"):
        (root / relative).mkdir(parents=True, exist_ok=True)
    now = utc_now()
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "library_id": new_id("lib"),
        "locale": args.locale,
        "privacy_default": "unknown",
        "created_at": now,
        "updated_at": now,
    }
    profile = {
        "profile_id": new_id("profile"),
        "record_version": 1,
        "display_name": args.display_name or "",
        "display_name_confirmation": "confirmed" if args.display_name else "unreviewed",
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
        "last_checkpoint_at": None,
        "created_at": now,
        "updated_at": now,
    }
    atomic_write_json(root / "manifest.json", manifest)
    atomic_write_json(root / "profile.json", profile)
    atomic_write_json(root / "state" / "interview.json", state)
    append_event(root, {
        "event_id": new_id("event"), "event_type": "init", "at": now,
        "library_id": manifest["library_id"], "reason": "initialize career evidence library",
    })
    output_json({"status": "initialized", "library": str(root), "library_id": manifest["library_id"]})


def prepare_record(entity, incoming, existing=None):
    if not isinstance(incoming, dict):
        raise ValueError("input must be a JSON object")
    record = dict(incoming)
    id_key, prefix = ID_KEYS[entity]
    now = utc_now()
    if existing:
        record[id_key] = existing[id_key]
        record["record_version"] = existing.get("record_version", 1) + 1
        record["created_at"] = existing.get("created_at", now)
    else:
        record[id_key] = record.get(id_key) or new_id(prefix)
        record["record_version"] = 1
        record["created_at"] = record.get("created_at") or now
    record["updated_at"] = now
    if entity == "source":
        record.setdefault("full_text_retained", False)
    elif entity == "experience":
        record.setdefault("responsibility_facts", [])
        record.setdefault("source_refs", [])
        record.setdefault("status", "active")
        record.setdefault("confirmation_status", "unreviewed")
        record.setdefault("disclosure", "unknown")
    elif entity == "contribution":
        record.setdefault("facts", [])
        record.setdefault("capabilities", [])
        record.setdefault("aliases", [])
        record.setdefault("status", "discovered")
    elif entity == "profile":
        record.setdefault("contacts", {})
        record.setdefault("notes", [])
        record.setdefault("display_name_confirmation", "unreviewed")
        record.setdefault("display_name_disclosure", "unknown")
    return record


def cmd_upsert(args):
    root = ensure_library(args.library)
    incoming = read_input(args.input)
    id_key, _ = ID_KEYS[args.entity]
    incoming_id = incoming.get(id_key) if isinstance(incoming, dict) else None
    if args.entity in ENTITY_DIRS:
        path = entity_path(root, args.entity, incoming_id) if incoming_id else None
        existing = read_json(path) if path and path.exists() else None
    else:
        path = entity_path(root, args.entity, incoming_id)
        existing = read_json(path) if path.exists() else None
    if args.entity in {"profile", "interview-state"} and existing:
        incoming[id_key] = existing[id_key]
    record = prepare_record(args.entity, incoming, existing)
    path = entity_path(root, args.entity, record[id_key])
    if path.exists() and existing is None:
        existing = read_json(path)
        record = prepare_record(args.entity, incoming, existing)

    sources, experiences, contributions = collect_library(root)
    source_ids = {key for key, (_, value) in sources.items() if isinstance(value, dict)}
    experience_ids = {key for key, (_, value) in experiences.items() if isinstance(value, dict)}
    contribution_ids = {key for key, (_, value) in contributions.items() if isinstance(value, dict)}
    if args.entity == "source":
        source_ids.add(record[id_key])
    elif args.entity == "experience":
        experience_ids.add(record[id_key])
    elif args.entity == "contribution":
        contribution_ids.add(record[id_key])
    problems = validate_entity_record(args.entity, record, args.entity, source_ids, experience_ids, contribution_ids)
    errors = [item for item in problems if item["level"] == "error"]
    if errors:
        output_json({"status": "invalid", "issues": errors})
        return 1

    if existing:
        snapshot(root, args.entity, existing)
    atomic_write_json(path, record)
    append_event(root, {
        "event_id": new_id("event"),
        "event_type": "update" if existing else "create",
        "entity": args.entity,
        "record_id": record[id_key],
        "from_version": existing.get("record_version") if existing else None,
        "to_version": record["record_version"],
        "reason": args.reason,
        "session_id": args.session_id,
        "at": record["updated_at"],
    })
    update_manifest(root)
    output_json({
        "status": "updated" if existing else "created",
        "entity": args.entity,
        "record_id": record[id_key],
        "record_version": record["record_version"],
        "path": str(path),
    })
    return 0


def cmd_validate(args):
    root = ensure_library(args.library)
    issues = validate_library(root)
    errors = [item for item in issues if item["level"] == "error"]
    output_json({"status": "valid" if not errors else "invalid", "errors": len(errors), "issues": issues})
    return 0 if not errors else 1


def normalize_term(value):
    value = str(value).strip().lower()
    value = re.sub(r"[^\w\u4e00-\u9fff]+", "-", value, flags=re.UNICODE)
    return value.strip("-")


def public_fact(fact):
    return (
        fact.get("confirmation_status") == "confirmed"
        and fact.get("disclosure") == "public"
        and fact.get("ownership") != "unknown"
        and fact.get("confirmation_status") != "rejected"
    )


def selected_capabilities(contribution, include_suggested=False, category=None):
    selected = []
    for capability in contribution.get("capabilities", []):
        if not include_suggested and capability.get("confirmation_status") != "confirmed":
            continue
        if category and capability.get("category") != category:
            continue
        selected.append(capability)
    return selected


def query_library(root, args):
    _, _, contributions = collect_library(root)
    requested = [normalize_term(item) for item in (args.capability or [])]
    matches = []
    for _, (_, contribution) in contributions.items():
        if not isinstance(contribution, dict) or contribution.get("status") == "tombstone":
            continue
        if args.status and contribution.get("status") != args.status:
            continue
        capabilities = selected_capabilities(contribution, args.include_suggested, args.category)
        capability_hits = {}
        for capability in capabilities:
            terms = {normalize_term(capability.get("normalized_key", "")), normalize_term(capability.get("label", ""))}
            terms.update(normalize_term(alias) for alias in capability.get("aliases", []))
            for wanted in requested:
                if wanted in terms:
                    capability_hits.setdefault(wanted, []).append(capability)
        facts = [fact for fact in contribution.get("facts", []) if fact.get("confirmation_status") != "rejected"]
        if args.confirmed_only:
            facts = [fact for fact in facts if fact.get("confirmation_status") == "confirmed"]
        if args.public_only:
            facts = [fact for fact in facts if public_fact(fact)]
        if args.ownership:
            facts = [fact for fact in facts if fact.get("ownership") == args.ownership]
        if not facts:
            continue
        visible_fact_ids = {fact.get("fact_id") for fact in facts}
        visible_hits = {}
        for wanted, hit_capabilities in capability_hits.items():
            for capability in hit_capabilities:
                if visible_fact_ids.intersection(capability.get("basis_fact_ids", [])):
                    visible_hits.setdefault(wanted, []).append(capability)
        if requested:
            hit_count = sum(1 for wanted in requested if wanted in visible_hits)
            if args.match == "all" and hit_count != len(requested):
                continue
            if args.match == "any" and hit_count == 0:
                continue
        matched_caps = []
        basis_ids = []
        for wanted in requested:
            for capability in visible_hits.get(wanted, []):
                if capability.get("normalized_key") not in matched_caps:
                    matched_caps.append(capability.get("normalized_key"))
                basis_ids.extend(capability.get("basis_fact_ids", []))
        if not requested:
            capabilities = [
                capability for capability in capabilities
                if visible_fact_ids.intersection(capability.get("basis_fact_ids", []))
            ]
            matched_caps = [capability.get("normalized_key") for capability in capabilities]
            for capability in capabilities:
                basis_ids.extend(capability.get("basis_fact_ids", []))
        basis_ids = sorted({fact_id for fact_id in basis_ids if fact_id in visible_fact_ids})
        source_refs = []
        seen_refs = set()
        warnings = []
        for fact in facts:
            if fact.get("ownership") == "unknown":
                warnings.append("存在责任归属未知的事实：%s" % fact.get("fact_id"))
            if fact.get("confirmation_status") != "confirmed":
                warnings.append("存在尚未确认的事实：%s" % fact.get("fact_id"))
            if fact.get("disclosure") == "unknown":
                warnings.append("存在公开状态未知的事实：%s" % fact.get("fact_id"))
            for ref in fact.get("source_refs", []):
                key = (ref.get("source_id"), ref.get("locator"), ref.get("note"))
                if key not in seen_refs:
                    seen_refs.add(key)
                    source_refs.append(ref)
        matches.append({
            "contribution_id": contribution["contribution_id"],
            "experience_id": contribution["experience_id"],
            "title": contribution["title"],
            "matched_capabilities": sorted(set(matched_caps)),
            "match_basis_fact_ids": basis_ids,
            "facts": facts,
            "source_refs": source_refs,
            "warnings": warnings,
        })
    return {
        "schema_version": SCHEMA_VERSION,
        "query": {
            "capabilities": args.capability or [],
            "match": args.match,
            "category": args.category,
            "ownership": args.ownership,
            "status": args.status,
            "confirmed_only": args.confirmed_only,
            "public_only": args.public_only,
            "include_suggested": args.include_suggested,
        },
        "matches": matches,
        "warnings": [],
    }


def query_markdown(result):
    lines = ["# 经历库查询结果", "", "匹配贡献事件：%d" % len(result["matches"]), ""]
    for match in result["matches"]:
        lines.extend([
            "## %s" % match["title"], "",
            "- contribution_id: `%s`" % match["contribution_id"],
            "- experience_id: `%s`" % match["experience_id"],
            "- matched_capabilities: %s" % (", ".join(match["matched_capabilities"]) or "—"),
            "- basis_fact_ids: %s" % (", ".join(match["match_basis_fact_ids"]) or "—"),
            "",
        ])
        for fact in match["facts"]:
            lines.append("- [%s | %s | %s] %s (`%s`)" % (
                fact.get("kind"), fact.get("ownership"), fact.get("confirmation_status"),
                fact.get("statement"), fact.get("fact_id"),
            ))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def cmd_query(args):
    root = ensure_library(args.library)
    result = query_library(root, args)
    if args.format == "markdown":
        sys.stdout.write(query_markdown(result))
    else:
        output_json(result)
    return 0


def find_gaps(root):
    _, _, contributions = collect_library(root)
    items = []
    for _, (_, contribution) in contributions.items():
        if not isinstance(contribution, dict) or contribution.get("status") == "tombstone":
            continue
        facts = contribution.get("facts", [])
        kinds = {fact.get("kind") for fact in facts}
        gaps = []
        for required_kind in ("context", "action", "result"):
            if required_kind not in kinds:
                gaps.append("missing_%s" % required_kind)
        if any(fact.get("ownership") == "unknown" for fact in facts):
            gaps.append("unknown_ownership")
        if any(fact.get("confirmation_status") != "confirmed" for fact in facts):
            gaps.append("unconfirmed_facts")
        if any(fact.get("disclosure") == "unknown" for fact in facts):
            gaps.append("unknown_disclosure")
        if any(not fact.get("source_refs") for fact in facts):
            gaps.append("missing_sources")
        if not contribution.get("capabilities"):
            gaps.append("missing_capability_mapping")
        if gaps:
            items.append({
                "contribution_id": contribution["contribution_id"],
                "title": contribution["title"],
                "gaps": gaps,
            })
    state = read_json(Path(root) / "state" / "interview.json")
    return {
        "schema_version": SCHEMA_VERSION,
        "contributions": items,
        "open_contradictions": [item for item in state.get("contradictions", []) if item.get("status") == "open"],
        "next_questions": state.get("next_questions", []),
    }


def gaps_markdown(result):
    lines = ["# 经历库缺口", "", "存在缺口的贡献事件：%d" % len(result["contributions"]), ""]
    for item in result["contributions"]:
        lines.append("- **%s** (`%s`): %s" % (item["title"], item["contribution_id"], ", ".join(item["gaps"])))
    if result["open_contradictions"]:
        lines.extend(["", "## 未解决矛盾", ""])
        for contradiction in result["open_contradictions"]:
            lines.append("- " + contradiction.get("description", ""))
    if result["next_questions"]:
        lines.extend(["", "## 下次问题", ""])
        lines.extend("- " + question for question in result["next_questions"])
    return "\n".join(lines).rstrip() + "\n"


def cmd_gaps(args):
    root = ensure_library(args.library)
    result = find_gaps(root)
    if args.format == "markdown":
        sys.stdout.write(gaps_markdown(result))
    else:
        output_json(result)
    return 0


def similarity(left, right):
    left_title = normalize_term(left.get("title", ""))
    right_title = normalize_term(right.get("title", ""))
    title_score = difflib.SequenceMatcher(None, left_title, right_title).ratio()
    left_text = " ".join(fact.get("statement", "") for fact in left.get("facts", []))
    right_text = " ".join(fact.get("statement", "") for fact in right.get("facts", []))
    fact_score = difflib.SequenceMatcher(None, normalize_term(left_text), normalize_term(right_text)).ratio()
    same_experience = 1.0 if left.get("experience_id") == right.get("experience_id") else 0.0
    return min(1.0, 0.45 * title_score + 0.45 * fact_score + 0.10 * same_experience)


def cmd_duplicates(args):
    root = ensure_library(args.library)
    _, _, contributions = collect_library(root)
    active = [record for _, record in (item for _, item in contributions.items()) if isinstance(record, dict) and record.get("status") != "tombstone"]
    candidates = []
    for index, left in enumerate(active):
        for right in active[index + 1:]:
            score = similarity(left, right)
            if score >= args.threshold:
                candidates.append({
                    "left_id": left["contribution_id"],
                    "right_id": right["contribution_id"],
                    "score": round(score, 4),
                    "same_experience": left.get("experience_id") == right.get("experience_id"),
                    "decision": "user_confirmation_required",
                })
    candidates.sort(key=lambda item: item["score"], reverse=True)
    output_json({"schema_version": SCHEMA_VERSION, "threshold": args.threshold, "candidates": candidates})
    return 0


def merge_unique_by_id(left, right, key):
    merged = []
    seen = {}
    for item in list(left) + list(right):
        item_id = item.get(key)
        if item_id in seen:
            if seen[item_id] != item:
                raise ValueError("conflicting %s: %s" % (key, item_id))
            continue
        seen[item_id] = item
        merged.append(item)
    return merged


def cmd_merge(args):
    root = ensure_library(args.library)
    if not args.confirmed_by_user:
        raise ValueError("merge requires --confirmed-by-user")
    if args.keep == args.merge:
        raise ValueError("keep and merge IDs must differ")
    keep_path = entity_path(root, "contribution", args.keep)
    merge_path = entity_path(root, "contribution", args.merge)
    if not keep_path.exists() or not merge_path.exists():
        raise ValueError("both contribution IDs must exist")
    keep = read_json(keep_path)
    merged = read_json(merge_path)
    if keep.get("status") == "tombstone" or merged.get("status") == "tombstone":
        raise ValueError("cannot merge a tombstone contribution")
    now = utc_now()
    next_keep = dict(keep)
    next_keep["facts"] = merge_unique_by_id(keep.get("facts", []), merged.get("facts", []), "fact_id")
    next_keep["capabilities"] = merge_unique_by_id(keep.get("capabilities", []), merged.get("capabilities", []), "capability_id")
    next_keep["aliases"] = sorted(set(keep.get("aliases", []) + merged.get("aliases", []) + [args.merge]))
    next_keep["record_version"] = keep.get("record_version", 1) + 1
    next_keep["updated_at"] = now
    next_merged = dict(merged)
    next_merged["status"] = "tombstone"
    next_merged["merged_into"] = args.keep
    next_merged["record_version"] = merged.get("record_version", 1) + 1
    next_merged["updated_at"] = now

    sources, experiences, contributions = collect_library(root)
    source_ids = set(sources)
    experience_ids = set(experiences)
    contribution_ids = set(contributions)
    problems = validate_entity_record("contribution", next_keep, "keep", source_ids, experience_ids, contribution_ids)
    problems += validate_entity_record("contribution", next_merged, "merge", source_ids, experience_ids, contribution_ids)
    errors = [item for item in problems if item["level"] == "error"]
    if errors:
        output_json({"status": "invalid_merge", "issues": errors})
        return 1
    snapshot(root, "contribution", keep)
    snapshot(root, "contribution", merged)
    atomic_write_json(keep_path, next_keep)
    atomic_write_json(merge_path, next_merged)
    append_event(root, {
        "event_id": new_id("event"), "event_type": "merge", "at": now,
        "keep_id": args.keep, "merged_id": args.merge, "reason": args.reason,
        "confirmed_by_user": True, "session_id": args.session_id,
    })
    update_manifest(root)
    output_json({"status": "merged", "keep_id": args.keep, "tombstone_id": args.merge})
    return 0


def contact_public(field):
    return isinstance(field, dict) and field.get("confirmation_status") == "confirmed" and field.get("disclosure") == "public"


def cmd_export_jsonresume(args):
    root = ensure_library(args.library)
    profile = read_json(root / "profile.json")
    _, experiences, contributions = collect_library(root)
    basics = {}
    if profile.get("display_name_confirmation") == "confirmed" and profile.get("display_name_disclosure") == "public":
        basics["name"] = profile.get("display_name", "")
    for name, field in profile.get("contacts", {}).items():
        if contact_public(field):
            basics[name] = field.get("value")
    trace = []
    work = []
    education = []
    public_fact_ids = set()
    active_contributions = [record for _, record in (item for _, item in contributions.items()) if isinstance(record, dict) and record.get("status") != "tombstone"]
    by_experience = {}
    for contribution in active_contributions:
        by_experience.setdefault(contribution.get("experience_id"), []).append(contribution)
    for experience_id, (_, experience) in experiences.items():
        if not isinstance(experience, dict):
            continue
        if experience.get("confirmation_status") != "confirmed" or experience.get("disclosure") != "public":
            continue
        date_range = experience.get("date_range", {})
        if experience.get("experience_type") == "education":
            education.append({
                "institution": experience.get("organization", ""),
                "area": experience.get("title", ""),
                "startDate": date_range.get("start"),
                "endDate": date_range.get("end"),
                "x-experience-id": experience_id,
            })
            continue
        if experience.get("experience_type") not in {"employment", "internship", "freelance", "entrepreneurship", "volunteer", "research", "project"}:
            continue
        item = {
            "name": experience.get("organization", ""),
            "position": experience.get("official_title") or experience.get("title", ""),
            "startDate": date_range.get("start"),
            "endDate": None if date_range.get("current") else date_range.get("end"),
            "highlights": [],
            "x-experience-id": experience_id,
        }
        for contribution in by_experience.get(experience_id, []):
            for fact in contribution.get("facts", []):
                if fact.get("kind") not in {"action", "result", "failure", "learning"} or not public_fact(fact):
                    continue
                if fact.get("ownership") == "organization_outcome":
                    continue
                highlight_index = len(item["highlights"])
                item["highlights"].append(fact.get("statement"))
                public_fact_ids.add(fact.get("fact_id"))
                trace.append({
                    "work_index": len(work), "highlight_index": highlight_index,
                    "experience_id": experience_id,
                    "contribution_id": contribution.get("contribution_id"),
                    "fact_id": fact.get("fact_id"),
                    "ownership": fact.get("ownership"),
                    "source_ids": [ref.get("source_id") for ref in fact.get("source_refs", [])],
                })
        work.append(item)
    skill_groups = {}
    for contribution in active_contributions:
        for capability in contribution.get("capabilities", []):
            basis = set(capability.get("basis_fact_ids", []))
            if capability.get("confirmation_status") != "confirmed" or not basis or not basis.issubset(public_fact_ids):
                continue
            category = capability.get("category", "other")
            skill_groups.setdefault(category, []).append(capability.get("label"))
    skills = [
        {"name": category, "keywords": sorted(set(labels))}
        for category, labels in sorted(skill_groups.items())
    ]
    result = {
        "$schema": "https://raw.githubusercontent.com/jsonresume/resume-schema/v1.0.0/schema.json",
        "basics": basics,
        "work": work,
        "education": education,
        "skills": skills,
        "meta": {
            "canonical": "career-evidence-library/%s" % SCHEMA_VERSION,
            "lossyProjection": True,
            "warning": "This is a factual compatibility projection, not a finished resume.",
            "careerEvidenceTrace": trace,
        },
    }
    if args.output:
        output_path = Path(args.output).expanduser().resolve()
        atomic_write_json(output_path, result)
        output_json({"status": "exported", "path": str(output_path), "highlights": len(trace)})
    else:
        output_json(result)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description="Build and query a versioned career evidence library")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="initialize a private local library")
    init_parser.add_argument("library")
    init_parser.add_argument("--locale", default="zh-CN")
    init_parser.add_argument("--display-name", default="")
    init_parser.set_defaults(func=cmd_init)

    validate_parser = subparsers.add_parser("validate", help="validate structure and cross-record invariants")
    validate_parser.add_argument("library")
    validate_parser.set_defaults(func=cmd_validate)

    upsert_parser = subparsers.add_parser("upsert", help="atomically create or update a record")
    upsert_parser.add_argument("library")
    upsert_parser.add_argument("entity", choices=sorted(ID_KEYS))
    upsert_parser.add_argument("input", help="JSON file path, or - for stdin")
    upsert_parser.add_argument("--reason", required=True)
    upsert_parser.add_argument("--session-id")
    upsert_parser.set_defaults(func=cmd_upsert)

    query_parser = subparsers.add_parser("query", help="query reusable contribution events")
    query_parser.add_argument("library")
    query_parser.add_argument("--capability", action="append")
    query_parser.add_argument("--match", choices=["any", "all"], default="any")
    query_parser.add_argument("--category", choices=sorted(CAPABILITY_CATEGORIES))
    query_parser.add_argument("--ownership", choices=sorted(OWNERSHIPS))
    query_parser.add_argument("--status", choices=sorted(CONTRIBUTION_STATUSES - {"tombstone"}))
    query_parser.add_argument("--confirmed-only", action="store_true")
    query_parser.add_argument("--public-only", action="store_true")
    query_parser.add_argument("--include-suggested", action="store_true")
    query_parser.add_argument("--format", choices=["json", "markdown"], default="json")
    query_parser.set_defaults(func=cmd_query)

    gaps_parser = subparsers.add_parser("gaps", help="report missing or risky fields")
    gaps_parser.add_argument("library")
    gaps_parser.add_argument("--format", choices=["json", "markdown"], default="json")
    gaps_parser.set_defaults(func=cmd_gaps)

    duplicate_parser = subparsers.add_parser("duplicates", help="report duplicate candidates without changing data")
    duplicate_parser.add_argument("library")
    duplicate_parser.add_argument("--threshold", type=float, default=0.65)
    duplicate_parser.set_defaults(func=cmd_duplicates)

    merge_parser = subparsers.add_parser("merge", help="merge confirmed duplicate contributions and retain a tombstone")
    merge_parser.add_argument("library")
    merge_parser.add_argument("--keep", required=True)
    merge_parser.add_argument("--merge", required=True)
    merge_parser.add_argument("--confirmed-by-user", action="store_true")
    merge_parser.add_argument("--reason", required=True)
    merge_parser.add_argument("--session-id")
    merge_parser.set_defaults(func=cmd_merge)

    export_parser = subparsers.add_parser("export-jsonresume", help="create a lossy public-only JSON Resume projection")
    export_parser.add_argument("library")
    export_parser.add_argument("--output")
    export_parser.set_defaults(func=cmd_export_jsonresume)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = args.func(args)
        return 0 if result is None else result
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
