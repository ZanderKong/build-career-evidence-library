from __future__ import annotations

from pathlib import Path

from .repository import list_records, new_id, read_json, utc_now

GAP_PRIORITY = {
    "contradiction_open": 100,
    "ownership_unknown": 95,
    "missing_action": 90,
    "missing_outcome": 85,
    "missing_source": 80,
    "disclosure_unknown": 75,
    "date_unknown": 60,
    "capability_missing": 50,
}


def _gap(code, severity, contribution_id=None, target_fact_ids=None, phase="review", reason=""):
    return {
        "gap_code": code,
        "severity": severity,
        "contribution_id": contribution_id,
        "target_fact_ids": target_fact_ids or [],
        "recommended_phase": phase,
        "recommended_question": QUESTION_TEXT[code],
        "reason": reason or code.replace("_", " "),
    }


QUESTION_TEXT = {
    "contradiction_open": "这几条事实存在冲突，哪一种表述更准确？",
    "ownership_unknown": "这项行动中，你亲自完成、主导、参与或与团队共同完成的边界是什么？",
    "missing_action": "为了推进这项贡献，你具体采取了什么行动？",
    "missing_outcome": "这项工作最终带来了什么结果、状态变化、失败或学习？",
    "missing_source": "这条事实来自你的回忆还是可定位的文件、数据或作品？",
    "disclosure_unknown": "这条事实是否允许在公开简历中使用？",
    "date_unknown": "这段经历大致发生在什么时间，能确认到年、季度还是月份？",
    "capability_missing": "这段经历具体证明了哪些工作活动、方法或领域能力？",
}


def find_gaps(root: Path) -> dict:
    gaps = []
    state = read_json(root / "state" / "interview.json")
    for contradiction in state["contradictions"]:
        if contradiction["status"] == "open":
            gaps.append(
                _gap(
                    "contradiction_open",
                    "blocking",
                    target_fact_ids=contradiction["fact_ids"],
                    phase="review",
                    reason=contradiction["description"],
                )
            )
    for contribution in list_records(root, "contribution"):
        if contribution["status"] == "tombstone":
            continue
        active = [fact for fact in contribution["facts"] if fact["confirmation_status"] != "rejected"]
        cid = contribution["contribution_id"]
        if not any(fact["kind"] == "action" for fact in active):
            gaps.append(_gap("missing_action", "blocking", cid, phase="actions"))
        if not any(fact["kind"] in {"result", "failure", "learning"} for fact in active):
            gaps.append(_gap("missing_outcome", "important", cid, phase="results"))
        unknown = [
            fact["fact_id"] for fact in active if fact["kind"] == "action" and fact["ownership"] == "unknown"
        ]
        if unknown:
            gaps.append(_gap("ownership_unknown", "blocking", cid, unknown, "ownership"))
        no_source = [fact["fact_id"] for fact in active if not fact["source_refs"]]
        if no_source:
            gaps.append(_gap("missing_source", "blocking", cid, no_source, "evidence"))
        unknown_disclosure = [fact["fact_id"] for fact in active if fact["disclosure"] == "unknown"]
        if unknown_disclosure:
            gaps.append(_gap("disclosure_unknown", "important", cid, unknown_disclosure, "evidence"))
        if not contribution["capabilities"]:
            gaps.append(_gap("capability_missing", "optional", cid, phase="capabilities"))
        if contribution.get("date_range", {}).get("precision") == "unknown":
            gaps.append(_gap("date_unknown", "optional", cid, phase="timeline"))
    gaps.sort(key=lambda item: (-GAP_PRIORITY[item["gap_code"]], item.get("contribution_id") or ""))
    return {
        "schema_version": "2.0.0",
        "gaps": gaps,
        "contributions": sorted({gap["contribution_id"] for gap in gaps if gap.get("contribution_id")}),
        "summary": {
            level: sum(gap["severity"] == level for gap in gaps)
            for level in ("blocking", "important", "optional")
        },
    }


def plan_next_questions(root: Path, limit: int = 3) -> dict:
    gaps = find_gaps(root)["gaps"]
    questions, seen = [], set()
    for gap in gaps:
        signature = (gap["gap_code"], gap.get("contribution_id"))
        if signature in seen:
            continue
        seen.add(signature)
        questions.append(
            {
                "question_id": new_id("question"),
                "text": gap["recommended_question"],
                "phase": gap["recommended_phase"],
                "target_ids": ([gap["contribution_id"]] if gap.get("contribution_id") else [])
                + gap["target_fact_ids"],
                "priority": GAP_PRIORITY[gap["gap_code"]],
                "reason": gap["reason"],
                "created_at": utc_now(),
            }
        )
        if len(questions) >= min(limit, 3):
            break
    return {"questions": questions, "mutated_state": False}


def gaps_markdown(result: dict) -> str:
    lines = ["# 经历库缺口", ""]
    if not result["gaps"]:
        return "# 经历库缺口\n\n当前覆盖范围内未发现结构化缺口。\n"
    for gap in result["gaps"]:
        lines.append(f"- [{gap['severity']}] `{gap['gap_code']}`：{gap['reason']}")
    lines.append("")
    return "\n".join(lines)
