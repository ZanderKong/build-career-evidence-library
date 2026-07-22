def semantic_score(deterministic_result):
    """Deterministic fallback; an external semantic judge may replace this function."""
    keys = (
        "fact_traceability",
        "ownership_clarity",
        "field_completeness",
        "unconfirmed_marking",
        "privacy_safety",
    )
    return sum(deterministic_result[key] for key in keys) / len(keys)
