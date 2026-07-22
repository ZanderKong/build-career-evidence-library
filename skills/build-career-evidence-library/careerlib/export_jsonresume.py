from __future__ import annotations

from pathlib import Path

from .query import is_public_fact
from .repository import list_records, read_json


def _public_contact(field):
    return (
        field.get("value")
        if field and field.get("confirmation_status") == "confirmed" and field.get("disclosure") == "public"
        else None
    )


def export_jsonresume(root: Path) -> dict:
    profile = read_json(root / "profile.json")
    basics = {}
    if profile["display_name_confirmation"] == "confirmed" and profile["display_name_disclosure"] == "public":
        basics["name"] = profile["display_name"]
    contacts = profile.get("contacts", {})
    for source, target in (("email", "email"), ("phone", "phone"), ("url", "url")):
        value = _public_contact(contacts.get(source))
        if value:
            basics[target] = value
    experiences = {item["experience_id"]: item for item in list_records(root, "experience")}
    source_disclosures = {item["source_id"]: item["disclosure"] for item in list_records(root, "source")}

    def visible_ref(ref):
        if source_disclosures.get(ref["source_id"]) == "public":
            return ref
        return {"source_id": ref["source_id"]}

    work, education, skills, trace = [], [], {}, []
    for contribution in list_records(root, "contribution"):
        if contribution["status"] == "tombstone":
            continue
        experience = experiences.get(contribution["experience_id"])
        if not experience:
            continue
        if experience.get("confirmation_status") != "confirmed" or experience.get("disclosure") != "public":
            continue
        cap_rows = []
        for capability in contribution["capabilities"]:
            if capability["confirmation_status"] != "confirmed":
                continue
            basis = [
                fact for fact in contribution["facts"] if fact["fact_id"] in capability["basis_fact_ids"]
            ]
            if (
                len(basis) != len(capability["basis_fact_ids"])
                or not basis
                or not all(is_public_fact(fact) for fact in basis)
            ):
                continue
            if not any(
                fact["ownership"] in {"individual", "led_others", "participated", "team_shared"}
                for fact in basis
            ):
                continue
            cap_rows.append((capability, basis))
        visible_ids = {fact["fact_id"] for _, facts in cap_rows for fact in facts}
        highlights = [
            fact["statement"]
            for fact in contribution["facts"]
            if fact["fact_id"] in visible_ids and fact["kind"] in {"action", "result", "failure", "learning"}
        ]
        if not highlights:
            continue
        row = {
            "name": experience.get("organization", ""),
            "position": experience.get("official_title") or experience.get("title", ""),
            "highlights": highlights,
        }
        date_range = experience.get("date_range", {})
        if date_range.get("start"):
            row["startDate"] = date_range["start"]
        if date_range.get("end"):
            row["endDate"] = date_range["end"]
        if experience["experience_type"] == "education":
            education.append(
                {
                    "institution": row["name"],
                    "area": row["position"],
                    "startDate": row.get("startDate"),
                    "endDate": row.get("endDate"),
                }
            )
        else:
            work.append(row)
        for capability, basis in cap_rows:
            skills.setdefault(capability["label"], set()).add(capability["category"])
            trace.append(
                {
                    "contribution_id": contribution["contribution_id"],
                    "capability_id": capability["capability_id"],
                    "fact_ids": [fact["fact_id"] for fact in basis],
                    "source_refs": [visible_ref(ref) for fact in basis for ref in fact["source_refs"]],
                    "confirmation_status": "confirmed",
                }
            )
    return {
        "$schema": "https://raw.githubusercontent.com/jsonresume/resume-schema/v1.0.0/schema.json",
        "basics": basics,
        "work": work,
        "education": education,
        "skills": [
            {"name": label, "keywords": sorted(categories)} for label, categories in sorted(skills.items())
        ],
        "meta": {
            "canonical": "career-evidence-library/2.0.0",
            "lossyProjection": True,
            "warning": "Factual compatibility projection; not a finished resume.",
            "careerEvidenceTrace": trace,
        },
    }
