import unittest

from evals.harness.downstream_runner import run_all


class DownstreamTests(unittest.TestCase):
    def test_five_jd_cases_are_traceable_without_interview_data(self):
        result = run_all()
        self.assertTrue(result["passed"])
        self.assertEqual(len(result["cases"]), 5)
        self.assertEqual(result["metrics"]["unsupported_claim_rate"], 0)


if __name__ == "__main__":
    unittest.main()
