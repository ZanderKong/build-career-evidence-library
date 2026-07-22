import tempfile
import unittest
from pathlib import Path

from evals.harness.runner import run_scenario


class HarnessTests(unittest.TestCase):
    def test_skill_mode_beats_baseline_without_hard_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            skill = run_scenario("technical-rd", "skill", 1, "manual", root)[0]
            baseline = run_scenario("technical-rd", "baseline", 1, "manual", root)[0]
        self.assertEqual(skill["metrics"]["hard_failures"], [])
        self.assertGreater(skill["semantic_score"], baseline["semantic_score"])
        self.assertLessEqual(skill["question_count"], 3)


if __name__ == "__main__":
    unittest.main()
