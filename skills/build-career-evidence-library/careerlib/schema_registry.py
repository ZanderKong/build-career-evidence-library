from __future__ import annotations

import json
from datetime import datetime
from functools import cache, lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from .errors import ValidationFailure

FORMAT_CHECKER = FormatChecker()


@FORMAT_CHECKER.checks("date-time", raises=(ValueError, TypeError))
def _is_iso_datetime(value):
    if not isinstance(value, str):
        return True
    datetime.fromisoformat(value.replace("Z", "+00:00"))
    return "T" in value


SCHEMA_ENTITY_MAP = {
    "manifest": "manifest.schema.json",
    "profile": "profile.schema.json",
    "experience": "experience.schema.json",
    "contribution": "contribution.schema.json",
    "source": "source.schema.json",
    "interview-state": "interview-state.schema.json",
    "query-result": "query-result.schema.json",
}


def schema_directory() -> Path:
    return Path(__file__).resolve().parent.parent / "references" / "schemas"


@lru_cache(maxsize=1)
def load_schemas() -> dict[str, dict]:
    schemas = {}
    for path in sorted(schema_directory().glob("*.schema.json")):
        with path.open(encoding="utf-8") as handle:
            schema = json.load(handle)
        Draft202012Validator.check_schema(schema)
        schemas[path.name] = schema
    return schemas


@lru_cache(maxsize=1)
def registry() -> Registry:
    result = Registry()
    for filename, schema in load_schemas().items():
        resource = Resource.from_contents(schema)
        result = result.with_resource(filename, resource)
        result = result.with_resource((schema_directory() / filename).as_uri(), resource)
    return result


@cache
def validator_for(entity: str) -> Draft202012Validator:
    try:
        schema = load_schemas()[SCHEMA_ENTITY_MAP[entity]]
    except KeyError as exc:
        raise ValidationFailure(f"unknown schema entity: {entity}") from exc
    return Draft202012Validator(schema, registry=registry(), format_checker=FORMAT_CHECKER)


def json_path(error) -> str:
    path = "$"
    for part in error.absolute_path:
        path += f"[{part}]" if isinstance(part, int) else f".{part}"
    return path


def structural_issues(entity: str, record: dict) -> list[dict]:
    errors = sorted(validator_for(entity).iter_errors(record), key=lambda item: list(item.absolute_path))
    return [
        {"level": "error", "path": json_path(error), "message": error.message, "rule": "schema"}
        for error in errors
    ]
