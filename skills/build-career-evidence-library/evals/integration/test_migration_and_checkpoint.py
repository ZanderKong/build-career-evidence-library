import unittest

from careerlib.errors import CareerLibraryError
from careerlib.gaps import plan_next_questions
from careerlib.migration import migrate, migration_preview
from careerlib.mutations import checkpoint
from careerlib.repository import atomic_write_json, read_json
from careerlib.validators import validate_library

from evals.test_support import LibraryFixture


class MigrationCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.fx = LibraryFixture()

    def tearDown(self):
        self.fx.close()

    def downgrade_state_to_v1(self):
        manifest = read_json(self.fx.root / "manifest.json")
        manifest["schema_version"] = "1.0.0"
        manifest.pop("record_version")
        atomic_write_json(self.fx.root / "manifest.json", manifest)
        state = read_json(self.fx.root / "state" / "interview.json")
        state.pop("coverage_scope")
        state["next_questions"] = ["下一步做了什么？"]
        atomic_write_json(self.fx.root / "state" / "interview.json", state)

    def test_preview_does_not_write_and_apply_backs_up(self):
        self.downgrade_state_to_v1()
        before = (self.fx.root / "manifest.json").read_bytes()
        preview = migration_preview(self.fx.root, "2.0.0")
        self.assertFalse(preview["mutated"])
        self.assertEqual((self.fx.root / "manifest.json").read_bytes(), before)
        result = migrate(self.fx.root, "2.0.0", apply=True)
        self.assertTrue(result["mutated"])
        self.assertTrue(result["backup"])
        self.assertEqual(validate_library(self.fx.root), [])

    def test_question_plan_is_read_only_and_max_three(self):
        state_path = self.fx.root / "state" / "interview.json"
        before = state_path.read_bytes()
        result = plan_next_questions(self.fx.root, 3)
        self.assertLessEqual(len(result["questions"]), 3)
        self.assertFalse(result["mutated_state"])
        self.assertEqual(state_path.read_bytes(), before)

    def test_checkpoint_requires_confirmation_and_version(self):
        state = read_json(self.fx.root / "state" / "interview.json")
        payload = {"summary": "用户确认当前没有录入经历。", "status": "paused"}
        with self.assertRaises(CareerLibraryError):
            checkpoint(self.fx.root, payload, state["record_version"], "pause", False)
        result = checkpoint(self.fx.root, payload, state["record_version"], "pause", True)
        self.assertEqual(result["record"]["status"], "paused")


if __name__ == "__main__":
    unittest.main()
