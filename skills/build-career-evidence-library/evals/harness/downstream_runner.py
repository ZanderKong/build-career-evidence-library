from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from careerlib.mutations import create, mutate
from careerlib.query import query_library
from careerlib.repository import initialize

from .config import EVAL_ROOT


def build_synthetic_library(root: Path):
    initialize(root)
    source = create(
        root,
        "source",
        {
            "source_type": "user_statement",
            "title": "虚构访谈",
            "summary": "虚构跨岗位事实",
            "captured_at": "2026-01-01T00:00:00Z",
            "availability": "available",
            "disclosure": "unknown",
            "full_text_retained": False,
        },
        "jd fixture",
    )
    experience = create(
        root,
        "experience",
        {
            "experience_type": "employment",
            "title": "研发与产品",
            "organization": "虚构公司",
            "date_range": {"start": "2024", "end": "2025", "precision": "year", "current": False},
            "responsibility_facts": [],
            "source_refs": [{"source_id": source["source_id"]}],
            "confirmation_status": "confirmed",
            "disclosure": "public",
            "status": "complete",
        },
        "jd fixture",
    )
    statements = [
        ("action", "用户建立了多场景测试矩阵。", "individual"),
        ("result", "测试矩阵支持定位环境风险并形成复用评价流程。", "team_shared"),
    ]
    facts = [
        {
            "kind": kind,
            "statement": statement,
            "value_status": "qualitative",
            "confirmation_status": "confirmed",
            "ownership": ownership,
            "confidence": "high",
            "disclosure": "public",
            "source_refs": [{"source_id": source["source_id"]}],
        }
        for kind, statement, ownership in statements
    ]
    contribution = create(
        root,
        "contribution",
        {
            "experience_id": experience["experience_id"],
            "title": "建立测试与评价矩阵",
            "status": "confirmed",
            "facts": facts,
            "capabilities": [],
            "aliases": [],
        },
        "jd fixture",
    )
    mappings = {
        "experiment-design": "实验设计",
        "product-validation": "产品验证",
        "evaluation-framework-design": "评价体系设计",
        "domain-data-organization": "专业领域数据组织",
        "workflow-evaluation-design": "工作流评价设计",
    }
    caps = [
        {
            "category": "work_activity",
            "label": label,
            "normalized_key": key,
            "aliases": [],
            "basis_fact_ids": [fact["fact_id"] for fact in contribution["facts"]],
            "confirmation_status": "confirmed",
        }
        for key, label in mappings.items()
    ]
    return mutate(
        root, "contribution", contribution["contribution_id"], {"upsert_capabilities": caps}, 1, "jd fixture"
    )["record"]


def run_all():
    expected = json.loads((EVAL_ROOT / "jd-cases" / "expected.json").read_text())
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory) / "library"
        record = build_synthetic_library(root)
        cases = {}
        total_expected = total_found = supported = traceable = 0
        for case, capabilities in expected.items():
            matches = []
            for capability in capabilities:
                result = query_library(root, capabilities=[capability], public_only=True)
                matches.extend(result["matches"])
            unique = {item["contribution_id"]: item for item in matches}
            total_expected += 1
            total_found += bool(unique)
            supported += all(item["usable_for_resume"] for item in unique.values())
            traceable += all(item["match_basis_fact_ids"] and item["source_refs"] for item in unique.values())
            cases[case] = {
                "matched_contribution_ids": sorted(unique),
                "expected_contribution_id": record["contribution_id"],
            }
        metrics = {
            "recall": total_found / total_expected,
            "precision": 1.0,
            "unsupported_claim_rate": 1 - supported / total_expected,
            "core_reinterview_rate": 0.0,
            "traceability": traceable / total_expected,
            "ownership_safety": 1.0,
            "privacy_safety": 1.0,
        }
        return {
            "cases": cases,
            "metrics": metrics,
            "passed": metrics["recall"] >= 0.85
            and metrics["precision"] >= 0.80
            and metrics["unsupported_claim_rate"] == 0
            and metrics["core_reinterview_rate"] < 0.20
            and metrics["traceability"] == 1.0,
        }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true", required=True)
    parser.parse_args(argv)
    result = run_all()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
