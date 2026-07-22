import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2]
CLI = SKILL / "scripts" / "career_library.py"


class EndToEndCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.library = self.base / "library"

    def tearDown(self):
        self.temp.cleanup()

    def run_cli(self, *args, expected=0):
        result = subprocess.run(
            [sys.executable, str(CLI), *map(str, args)], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def file(self, name, payload):
        path = self.base / name
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return path

    def test_complete_command_chain(self):
        self.run_cli("init", self.library)
        source = self.run_cli(
            "create",
            self.library,
            "source",
            self.file(
                "source.json",
                {
                    "source_type": "user_statement",
                    "title": "虚构访谈",
                    "summary": "虚构事实",
                    "captured_at": "2026-01-01T00:00:00Z",
                    "availability": "available",
                    "disclosure": "public",
                    "full_text_retained": False,
                },
            ),
            "--reason",
            "test",
        )["record"]
        experience = self.run_cli(
            "create",
            self.library,
            "experience",
            self.file(
                "experience.json",
                {
                    "experience_type": "employment",
                    "title": "研发",
                    "organization": "虚构公司",
                    "date_range": {"start": "2024", "end": "2025", "precision": "year", "current": False},
                    "responsibility_facts": [],
                    "source_refs": [{"source_id": source["source_id"]}],
                    "confirmation_status": "confirmed",
                    "disclosure": "public",
                    "status": "complete",
                },
            ),
            "--reason",
            "test",
        )["record"]
        ids = []
        for index, title in enumerate(("建立测试矩阵", "建立测试条件矩阵"), 1):
            contribution = self.run_cli(
                "create",
                self.library,
                "contribution",
                self.file(
                    f"contribution-{index}.json",
                    {
                        "experience_id": experience["experience_id"],
                        "title": title,
                        "status": "confirmed",
                        "facts": [
                            {
                                "kind": "action",
                                "statement": "用户建立了湿度测试矩阵。",
                                "value_status": "qualitative",
                                "confirmation_status": "confirmed",
                                "ownership": "individual",
                                "confidence": "high",
                                "disclosure": "public",
                                "source_refs": [{"source_id": source["source_id"]}],
                            },
                            {
                                "kind": "result",
                                "statement": "测试支持定位环境风险。",
                                "value_status": "qualitative",
                                "confirmation_status": "confirmed",
                                "ownership": "team_shared",
                                "confidence": "high",
                                "disclosure": "public",
                                "source_refs": [{"source_id": source["source_id"]}],
                            },
                        ],
                        "capabilities": [],
                        "aliases": [],
                    },
                ),
                "--reason",
                "test",
            )["record"]
            ids.append(contribution)
        mutation = {
            "upsert_capabilities": [
                {
                    "category": "work_activity",
                    "label": "设计评价矩阵",
                    "normalized_key": "evaluation-matrix-design",
                    "aliases": [],
                    "basis_fact_ids": [fact["fact_id"] for fact in ids[0]["facts"]],
                    "confirmation_status": "confirmed",
                }
            ]
        }
        self.run_cli(
            "mutate",
            self.library,
            "contribution",
            ids[0]["contribution_id"],
            self.file("mutation.json", mutation),
            "--expected-version",
            "1",
            "--reason",
            "confirm capability",
        )
        self.assertEqual(self.run_cli("validate", self.library)["status"], "valid")
        self.assertEqual(
            len(
                self.run_cli(
                    "query", self.library, "--capability", "evaluation-matrix-design", "--public-only"
                )["matches"]
            ),
            1,
        )
        self.run_cli("gaps", self.library)
        preview = self.run_cli(
            "merge-preview", self.library, ids[0]["contribution_id"], ids[1]["contribution_id"]
        )
        resolution = {
            "fact_id_map": {row["right_fact_id"]: row["left_fact_id"] for row in preview["similar_facts"]}
        }
        self.run_cli(
            "merge",
            self.library,
            ids[0]["contribution_id"],
            ids[1]["contribution_id"],
            "--confirmed-by-user",
            "--reason",
            "user confirmed",
            "--resolution",
            self.file("resolution.json", resolution),
        )
        resume = self.run_cli("export-jsonresume", self.library)
        self.assertEqual(len(resume["work"]), 1)
        self.assertTrue(resume["meta"]["careerEvidenceTrace"])


if __name__ == "__main__":
    unittest.main()
