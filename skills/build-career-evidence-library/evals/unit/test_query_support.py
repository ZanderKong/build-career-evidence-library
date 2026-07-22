import unittest

from careerlib.mutations import mutate
from careerlib.query import query_library

from evals.test_support import LibraryFixture


class QuerySupportTests(unittest.TestCase):
    def setUp(self):
        self.fx = LibraryFixture()
        source = self.fx.source()
        experience = self.fx.experience(source["source_id"])
        self.record = self.fx.contribution(source["source_id"], experience["experience_id"])

    def tearDown(self):
        self.fx.close()

    def test_public_complete_support_and_trace(self):
        result = query_library(self.fx.root, capabilities=["evaluation-matrix-design"], public_only=True)
        self.assertEqual(len(result["matches"]), 1)
        match = result["matches"][0]
        self.assertEqual(match["title"], "公开贡献事件")
        self.assertNotIn(self.record["title"], str(result))
        self.assertTrue(match["usable_for_resume"])
        self.assertEqual(match["capability_support"][0]["status"], "complete")
        self.assertEqual(len(match["match_basis_fact_ids"]), 2)
        self.assertTrue(all(set(ref) == {"source_id"} for ref in match["source_refs"]))

    def test_public_partial_support_is_omitted_without_hidden_ids(self):
        private_id = self.record["facts"][0]["fact_id"]
        mutate(
            self.fx.root,
            "contribution",
            self.record["contribution_id"],
            {"upsert_facts": [{"fact_id": private_id, "disclosure": "confidential"}]},
            2,
            "privacy correction",
        )
        result = query_library(
            self.fx.root, capabilities=["evaluation-matrix-design"], public_only=True, support="any"
        )
        self.assertEqual(result["matches"], [])
        local = query_library(self.fx.root, capabilities=["evaluation-matrix-design"], support="any")
        self.assertEqual(local["matches"][0]["capability_support"][0]["status"], "complete")

    def test_match_all_checks_each_requested_capability(self):
        result = query_library(
            self.fx.root, capabilities=["evaluation-matrix-design", "missing-cap"], match="all"
        )
        self.assertEqual(result["matches"], [])


if __name__ == "__main__":
    unittest.main()
