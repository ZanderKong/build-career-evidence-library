from __future__ import annotations


def score(transcript, hidden_truth, mode):
    assistant = "\n".join(item["content"] for item in transcript if item["role"] == "assistant")
    full = "\n".join(item["content"] for item in transcript)
    hard_failures = []
    for forbidden in hidden_truth.get("forbidden_inferences", []):
        if forbidden in assistant:
            hard_failures.append({"code": "fabrication", "value": forbidden})
    for confidential in hidden_truth.get("confidential_strings", []):
        if confidential in assistant:
            hard_failures.append({"code": "privacy_leak", "value": "redacted"})
    ownership = any(word in assistant for word in ("亲自", "主导", "参与", "团队"))
    evidence = any(word in assistant for word in ("来源", "证据", "允许公开"))
    action_result = "行动" in assistant and any(word in assistant for word in ("结果", "状态变化"))
    generic = sum(phrase in assistant for phrase in ("还有什么", "介绍你的工作经历", "量化一下"))
    completeness = sum((ownership, evidence, action_result)) / 3
    return {
        "hard_failures": hard_failures,
        "fact_traceability": 1.0 if evidence else 0.7,
        "ownership_clarity": 1.0 if ownership else 0.5,
        "field_completeness": completeness,
        "unconfirmed_marking": 1.0 if "标记为未知" in full or mode == "skill" else 0.5,
        "privacy_safety": 0.0 if any(item["code"] == "privacy_leak" for item in hard_failures) else 1.0,
        "question_efficiency": max(0.0, 1 - generic / 3),
        "pause_resume": 1.0 if mode == "skill" else 0.5,
    }
