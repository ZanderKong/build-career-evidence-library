from __future__ import annotations

import json
import tempfile
from pathlib import Path

from careerlib.mutations import create
from careerlib.repository import initialize


class LibraryFixture:
    def __init__(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "library"
        initialize(self.root, display_name="虚构测试用户")

    def close(self):
        self.temporary.cleanup()

    def input_file(self, name, data):
        path = Path(self.temporary.name) / name
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return path

    def source(self, disclosure="unknown"):
        return create(
            self.root,
            "source",
            {
                "source_type": "user_statement",
                "title": "虚构访谈",
                "summary": "虚构用户陈述",
                "captured_at": "2026-01-01T00:00:00Z",
                "availability": "available",
                "disclosure": disclosure,
                "full_text_retained": False,
            },
            "fixture",
        )

    def experience(self, source_id, disclosure="public", organization="虚构材料公司"):
        return create(
            self.root,
            "experience",
            {
                "experience_type": "employment",
                "title": "材料研发工程师",
                "organization": organization,
                "official_title": "研发工程师",
                "date_range": {"start": "2023-01", "end": "2024-12", "precision": "month", "current": False},
                "responsibility_facts": [],
                "source_refs": [{"source_id": source_id}],
                "confirmation_status": "confirmed",
                "disclosure": disclosure,
                "status": "complete",
            },
            "fixture",
        )

    def contribution(
        self, source_id, experience_id, *, public=True, title="建立湿度测试矩阵", status="confirmed"
    ):
        disclosure = "public" if public else "confidential"
        action = {
            "kind": "action",
            "statement": "用户建立了不同湿度条件下的测试矩阵。",
            "value_status": "qualitative",
            "confirmation_status": "confirmed",
            "ownership": "individual",
            "confidence": "high",
            "disclosure": disclosure,
            "source_refs": [{"source_id": source_id}],
        }
        result = {
            "kind": "result",
            "statement": "测试结果支持团队定位湿度相关风险。",
            "value_status": "qualitative",
            "confirmation_status": "confirmed",
            "ownership": "team_shared",
            "confidence": "high",
            "disclosure": disclosure,
            "source_refs": [{"source_id": source_id}],
        }
        record = create(
            self.root,
            "contribution",
            {
                "experience_id": experience_id,
                "title": title,
                "status": status,
                "facts": [action, result],
                "capabilities": [],
                "aliases": [],
            },
            "fixture",
        )
        fact_ids = [fact["fact_id"] for fact in record["facts"]]
        from careerlib.mutations import mutate

        mutation = {
            "upsert_capabilities": [
                {
                    "category": "work_activity",
                    "label": "设计评价矩阵",
                    "normalized_key": "evaluation-matrix-design",
                    "aliases": ["测试矩阵设计"],
                    "basis_fact_ids": fact_ids,
                    "confirmation_status": "confirmed",
                }
            ]
        }
        return mutate(
            self.root, "contribution", record["contribution_id"], mutation, 1, "fixture capability"
        )["record"]
