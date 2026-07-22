from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .constants import ENTITIES, ID_KEYS, SCHEMA_VERSION, __version__
from .duplicates import duplicate_candidates
from .errors import CareerLibraryError, RecoveryRequired, ValidationFailure, VersionConflict
from .export_jsonresume import export_jsonresume
from .gaps import find_gaps, gaps_markdown, plan_next_questions
from .merge import merge, merge_preview
from .migration import migrate
from .mutations import checkpoint, create, mutate, replace_record
from .query import query_library, query_markdown
from .repository import (
    ensure_library,
    initialize,
    load_record,
    read_input,
    recovery_transactions,
)
from .transactions import recover, recovery_status
from .validators import validate_library


def output_json(data) -> None:
    json.dump(data, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


def _root(value: str, *, recovery=False) -> Path:
    return ensure_library(value, allow_recovery=recovery)


def cmd_init(args):
    manifest = initialize(args.library, args.locale, args.display_name)
    output_json(
        {
            "status": "initialized",
            "library": str(Path(args.library).expanduser().resolve()),
            "library_id": manifest["library_id"],
            "schema_version": SCHEMA_VERSION,
        }
    )


def cmd_validate(args):
    root = _root(args.library, recovery=True)
    pending = recovery_transactions(root)
    if pending:
        raise RecoveryRequired("library has unfinished transaction(s)", details={"transactions": pending})
    issues = validate_library(root, strict=args.strict)
    result = {
        "status": "valid" if not any(item["level"] == "error" for item in issues) else "invalid",
        "valid": not any(item["level"] == "error" for item in issues),
        "strict": args.strict,
        "schema_version": SCHEMA_VERSION,
        "issues": issues,
    }
    if not result["valid"]:
        raise ValidationFailure("library validation failed", details=issues)
    output_json(result)


def cmd_create(args):
    root = _root(args.library)
    record = create(root, args.entity, read_input(args.input), args.reason)
    output_json({"status": "created", "record": record})


def cmd_show(args):
    root = _root(args.library)
    record_id = None if args.entity in {"profile", "interview-state"} else args.record_id
    output_json(load_record(root, args.entity, record_id))


def cmd_mutate(args):
    root = _root(args.library)
    result = mutate(
        root,
        args.entity,
        args.record_id,
        read_input(args.mutation),
        args.expected_version,
        args.reason,
        args.confirmed_by_user,
    )
    output_json({"status": "mutated", **result})


def cmd_upsert(args):
    print("warning: upsert is deprecated and replaces the whole record; use create/mutate", file=sys.stderr)
    root = _root(args.library)
    record = replace_record(root, args.entity, read_input(args.input), args.reason)
    id_key, _ = ID_KEYS[args.entity]
    output_json(
        {
            "status": "replaced",
            "deprecated": True,
            "record_id": record[id_key],
            "record_version": record["record_version"],
            "record": record,
        }
    )


def cmd_query(args):
    result = query_library(
        _root(args.library),
        capabilities=args.capability,
        match=args.match,
        category=args.category,
        ownership=args.ownership,
        status=args.status,
        confirmed_only=args.confirmed_only,
        public_only=args.public_only,
        include_suggested=args.include_suggested,
        support=args.support,
    )
    if args.format == "markdown":
        print(query_markdown(result), end="")
    else:
        output_json(result)


def cmd_gaps(args):
    result = find_gaps(_root(args.library))
    print(gaps_markdown(result), end="") if args.format == "markdown" else output_json(result)


def cmd_plan_questions(args):
    output_json(plan_next_questions(_root(args.library), args.limit))


def cmd_duplicates(args):
    output_json(duplicate_candidates(_root(args.library), args.threshold))


def cmd_merge_preview(args):
    output_json(merge_preview(_root(args.library), args.target_id, args.duplicate_id, args.target_experience))


def cmd_merge(args):
    root = _root(args.library)
    target_id = args.keep or args.target_id
    duplicate_id = args.merge_id or args.duplicate_id
    if not target_id or not duplicate_id:
        raise CareerLibraryError("merge requires target and duplicate ids")
    resolution = read_input(args.resolution) if args.resolution else None
    output_json(
        merge(
            root,
            target_id,
            duplicate_id,
            confirmed_by_user=args.confirmed_by_user,
            reason=args.reason,
            allow_cross_experience=args.allow_cross_experience,
            target_experience=args.target_experience,
            resolution=resolution,
        )
    )


def cmd_recovery_status(args):
    output_json(
        {
            "transactions": recovery_status(_root(args.library, recovery=True)),
            "default_recommendation": "rollback",
        }
    )


def cmd_recover(args):
    action = "rollback" if args.rollback else "complete"
    output_json(recover(_root(args.library, recovery=True), args.transaction, action))


def cmd_migrate(args):
    output_json(migrate(_root(args.library, recovery=True), args.to, apply=args.apply))


def cmd_checkpoint(args):
    output_json(
        checkpoint(
            _root(args.library),
            read_input(args.input),
            args.expected_version,
            args.reason,
            args.confirmed_by_user,
        )
    )


def cmd_export(args):
    result = export_jsonresume(_root(args.library))
    if args.output:
        from .repository import atomic_write_json

        atomic_write_json(args.output, result)
        output_json({"status": "exported", "output": str(Path(args.output).resolve())})
    else:
        output_json(result)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="career-library", description="Build and query a safe career evidence library"
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("init", help="initialize a private Schema v2 library")
    command.add_argument("library")
    command.add_argument("--locale", default="zh-CN")
    command.add_argument("--display-name", default="")
    command.set_defaults(func=cmd_init)
    command = sub.add_parser("validate", help="validate schema and cross-record invariants")
    command.add_argument("library")
    command.add_argument("--no-strict", dest="strict", action="store_false", default=True)
    command.set_defaults(func=cmd_validate)
    command = sub.add_parser("create", help="create a record with generated identity and version")
    command.add_argument("library")
    command.add_argument("entity", choices=ENTITIES)
    command.add_argument("input")
    command.add_argument("--reason", required=True)
    command.set_defaults(func=cmd_create)
    command = sub.add_parser("show", help="show one record; tombstones include redirect")
    command.add_argument("library")
    command.add_argument("entity", choices=ENTITIES)
    command.add_argument("record_id", nargs="?")
    command.set_defaults(func=cmd_show)
    command = sub.add_parser("mutate", help="apply a partial, optimistic-locking mutation")
    command.add_argument("library")
    command.add_argument("entity", choices=ENTITIES)
    command.add_argument("record_id")
    command.add_argument("mutation")
    command.add_argument("--expected-version", type=int, required=True)
    command.add_argument("--reason", required=True)
    command.add_argument("--confirmed-by-user", action="store_true")
    command.set_defaults(func=cmd_mutate)
    command = sub.add_parser("upsert", help="deprecated whole-record replacement")
    command.add_argument("library")
    command.add_argument("entity", choices=ENTITIES)
    command.add_argument("input")
    command.add_argument("--reason", default="deprecated compatibility replacement")
    command.set_defaults(func=cmd_upsert)
    command = sub.add_parser("query", help="query contribution events and fact-level support")
    command.add_argument("library")
    command.add_argument("--capability", action="append", default=[])
    command.add_argument("--match", choices=("any", "all"), default="any")
    command.add_argument("--category")
    command.add_argument("--ownership")
    command.add_argument("--status")
    command.add_argument("--confirmed-only", action="store_true")
    command.add_argument("--public-only", action="store_true")
    command.add_argument("--include-suggested", action="store_true")
    command.add_argument("--support", choices=("complete", "partial", "any"))
    command.add_argument("--format", choices=("json", "markdown"), default="json")
    command.set_defaults(func=cmd_query)
    command = sub.add_parser("gaps", help="report structured evidence gaps")
    command.add_argument("library")
    command.add_argument("--format", choices=("json", "markdown"), default="json")
    command.set_defaults(func=cmd_gaps)
    command = sub.add_parser(
        "plan-next-questions", help="derive at most three questions without mutating state"
    )
    command.add_argument("library")
    command.add_argument("--limit", type=int, default=3, choices=(1, 2, 3))
    command.set_defaults(func=cmd_plan_questions)
    command = sub.add_parser("duplicates", help="report duplicate candidates without mutation")
    command.add_argument("library")
    command.add_argument("--threshold", type=float, default=0.72)
    command.set_defaults(func=cmd_duplicates)
    command = sub.add_parser("merge-preview", help="preview merge conflicts and projected record")
    command.add_argument("library")
    command.add_argument("target_id")
    command.add_argument("duplicate_id")
    command.add_argument("--target-experience")
    command.set_defaults(func=cmd_merge_preview)
    command = sub.add_parser("merge", help="merge user-confirmed duplicates transactionally")
    command.add_argument("library")
    command.add_argument("target_id", nargs="?")
    command.add_argument("duplicate_id", nargs="?")
    command.add_argument("--keep")
    command.add_argument("--merge", dest="merge_id")
    command.add_argument("--confirmed-by-user", action="store_true")
    command.add_argument("--reason", required=True)
    command.add_argument("--allow-cross-experience", action="store_true")
    command.add_argument("--target-experience")
    command.add_argument("--resolution")
    command.set_defaults(func=cmd_merge)
    command = sub.add_parser("recovery-status", help="list unfinished transactions")
    command.add_argument("library")
    command.set_defaults(func=cmd_recovery_status)
    command = sub.add_parser("recover", help="rollback or complete a transaction")
    command.add_argument("library")
    command.add_argument("--transaction", required=True)
    group = command.add_mutually_exclusive_group(required=True)
    group.add_argument("--rollback", action="store_true")
    group.add_argument("--complete", action="store_true")
    command.set_defaults(func=cmd_recover)
    command = sub.add_parser("migrate", help="preview or apply an explicit schema migration")
    command.add_argument("library")
    command.add_argument("--to", required=True)
    group = command.add_mutually_exclusive_group(required=True)
    group.add_argument("--preview", action="store_true")
    group.add_argument("--apply", action="store_true")
    command.set_defaults(func=cmd_migrate)
    command = sub.add_parser("checkpoint", help="save a user-confirmed interview checkpoint")
    command.add_argument("library")
    command.add_argument("input")
    command.add_argument("--expected-version", required=True, type=int)
    command.add_argument("--reason", required=True)
    command.add_argument("--confirmed-by-user", action="store_true")
    command.set_defaults(func=cmd_checkpoint)
    command = sub.add_parser("export-jsonresume", help="create a lossy confirmed-public projection")
    command.add_argument("library")
    command.add_argument("--output")
    command.set_defaults(func=cmd_export)
    return parser


def main(argv=None) -> int:
    try:
        args = build_parser().parse_args(argv)
        args.func(args)
        return 0
    except CareerLibraryError as exc:
        payload = {"status": "error", "error": exc.__class__.__name__, "message": str(exc)}
        if isinstance(exc, ValidationFailure):
            payload = {"status": "invalid", "issues": exc.details or [], "message": str(exc)}
        elif exc.details is not None:
            if isinstance(exc, VersionConflict) and isinstance(exc.details, dict):
                payload = exc.details
            else:
                payload["details"] = exc.details
        output_json(payload)
        return exc.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
