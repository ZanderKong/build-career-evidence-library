import unittest

from careerlib.duplicates import duplicate_candidates
from careerlib.export_jsonresume import export_jsonresume
from careerlib.gaps import find_gaps, gaps_markdown, plan_next_questions
from careerlib.mutations import create, replace_record
from careerlib.query import query_library, query_markdown
from careerlib.repository import read_json
from careerlib.validators import validate_library

from evals.test_support import LibraryFixture


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.fx = LibraryFixture()

    def tearDown(self):
        self.fx.close()

    def test_duplicates_export_markdown_and_library_validation(self):
        source = self.fx.source()
        experience = self.fx.experience(source["source_id"])
        first = self.fx.contribution(source["source_id"], experience["experience_id"])
        self.fx.contribution(source["source_id"], experience["experience_id"], title="建立湿度条件测试矩阵")
        duplicates = duplicate_candidates(self.fx.root, 0.4)
        self.assertTrue(duplicates["candidates"])
        resume = export_jsonresume(self.fx.root)
        self.assertEqual(len(resume["work"]), 2)
        self.assertTrue(resume["meta"]["careerEvidenceTrace"])
        query = query_library(self.fx.root, capabilities=["evaluation-matrix-design"], public_only=True)
        self.assertIn(first["contribution_id"], query_markdown(query))
        self.assertEqual(validate_library(self.fx.root), [])

    def test_structured_gaps_and_markdown(self):
        source = self.fx.source()
        experience = self.fx.experience(source["source_id"], disclosure="unknown")
        create(
            self.fx.root,
            "contribution",
            {
                "experience_id": experience["experience_id"],
                "title": "待补充贡献",
                "status": "discovered",
                "facts": [
                    {
                        "kind": "context",
                        "statement": "存在一个待确认问题。",
                        "value_status": "unknown",
                        "confirmation_status": "unreviewed",
                        "ownership": "unknown",
                        "confidence": "unknown",
                        "disclosure": "unknown",
                        "source_refs": [{"source_id": source["source_id"]}],
                    }
                ],
                "capabilities": [],
                "aliases": [],
                "date_range": {"start": None, "end": None, "precision": "unknown", "current": False},
            },
            "gap fixture",
        )
        result = find_gaps(self.fx.root)
        codes = {gap["gap_code"] for gap in result["gaps"]}
        self.assertTrue(
            {"missing_action", "missing_outcome", "disclosure_unknown", "capability_missing", "date_unknown"}
            <= codes
        )
        self.assertIn("missing_action", gaps_markdown(result))
        questions = plan_next_questions(self.fx.root, 3)
        self.assertEqual(len(questions["questions"]), 3)
        self.assertEqual(questions["questions"][0]["phase"], "actions")

    def test_empty_markdown_outputs(self):
        self.assertIn("未发现", gaps_markdown(find_gaps(self.fx.root)))
        self.assertIn("没有匹配", query_markdown(query_library(self.fx.root)))

    def test_deprecated_replace_record_creates_updates_and_normalizes_state(self):
        source = replace_record(
            self.fx.root,
            "source",
            {
                "source_type": "user_statement",
                "title": "兼容来源",
                "summary": "第一版",
                "captured_at": "2026-01-01T00:00:00Z",
                "availability": "available",
                "disclosure": "unknown",
                "full_text_retained": False,
            },
            "legacy create",
        )
        source["summary"] = "第二版"
        updated = replace_record(self.fx.root, "source", source, "legacy correction")
        self.assertEqual(updated["record_version"], 2)
        self.assertTrue((self.fx.root / "history" / "records" / source["source_id"] / "1.json").is_file())
        state = read_json(self.fx.root / "state" / "interview.json")
        state.pop("coverage_scope")
        state["next_questions"] = ["下一步是什么？"]
        normalized = replace_record(self.fx.root, "interview-state", state, "legacy pause")
        self.assertIsInstance(normalized["next_questions"][0], dict)


if __name__ == "__main__":
    unittest.main()
