from __future__ import annotations

import difflib
from pathlib import Path

from .query import normalize
from .repository import list_records


def duplicate_candidates(root: Path, threshold: float = 0.72) -> dict:
    records = [record for record in list_records(root, "contribution") if record["status"] != "tombstone"]
    candidates = []
    for index, left in enumerate(records):
        for right in records[index + 1 :]:
            title_score = difflib.SequenceMatcher(
                None, normalize(left["title"]), normalize(right["title"])
            ).ratio()
            left_facts = " ".join(normalize(fact["statement"]) for fact in left["facts"])
            right_facts = " ".join(normalize(fact["statement"]) for fact in right["facts"])
            fact_score = difflib.SequenceMatcher(None, left_facts, right_facts).ratio()
            score = round(0.45 * title_score + 0.55 * fact_score, 3)
            if score >= threshold:
                candidates.append(
                    {
                        "left_id": left["contribution_id"],
                        "right_id": right["contribution_id"],
                        "same_experience": left["experience_id"] == right["experience_id"],
                        "score": score,
                        "action": "review_only",
                    }
                )
    return {"candidates": sorted(candidates, key=lambda item: -item["score"]), "mutated": False}
