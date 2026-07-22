from __future__ import annotations

SCHEMA_VERSION = "2.0.0"
SUPPORTED_SCHEMA_VERSIONS = {"1.0.0", SCHEMA_VERSION}
__version__ = "0.2.0"

ID_KEYS = {
    "profile": ("profile_id", "profile"),
    "experience": ("experience_id", "exp"),
    "contribution": ("contribution_id", "contrib"),
    "source": ("source_id", "src"),
    "interview-state": ("state_id", "state"),
}
ENTITY_DIRS = {"experience": "experiences", "contribution": "contributions", "source": "sources"}
ENTITIES = tuple(ID_KEYS)

FACT_KINDS = {
    "context",
    "problem",
    "goal",
    "constraint",
    "responsibility",
    "collaboration_boundary",
    "action",
    "method",
    "tool",
    "result",
    "failure",
    "learning",
}
VALUE_STATUSES = {"exact", "estimated", "range", "qualitative", "unknown"}
CONFIRMATION_STATUSES = {"confirmed", "unreviewed", "conflicted", "rejected"}
OWNERSHIPS = {"individual", "led_others", "participated", "team_shared", "organization_outcome", "unknown"}
DISCLOSURES = {"unknown", "public", "public_after_redaction", "confidential", "restricted"}
CAPABILITY_CATEGORIES = {
    "work_activity",
    "knowledge",
    "method",
    "tool",
    "domain",
    "problem_type",
    "project_stage",
    "collaboration_management",
}
PUBLIC_OWNERSHIPS = {"individual", "led_others", "participated", "team_shared"}
