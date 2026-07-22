import json
import unittest

from careerlib.errors import CareerLibraryError, ValidationFailure, VersionConflict
from careerlib.mutations import mutate

from evals.test_support import LibraryFixture


class MutationSafetyTests(unittest.TestCase):
    def setUp(self):
        self.fx = LibraryFixture()
        source = self.fx.source()
        experience = self.fx.experience(source["source_id"])
        self.record = self.fx.contribution(source["source_id"], experience["experience_id"], public=False)
        self.path = self.fx.root / "contributions" / f"{self.record['contribution_id']}.json"

    def tearDown(self):
        self.fx.close()

    def test_partial_mutation_preserves_omitted_fields(self):
        before = json.loads(self.path.read_text())
        result = mutate(
            self.fx.root,
            "contribution",
            self.record["contribution_id"],
            {"set_fields": {"title": "修正标题"}},
            2,
            "user correction",
        )["record"]
        self.assertEqual(result["facts"], before["facts"])
        self.assertEqual(result["title"], "修正标题")
        self.assertEqual(result["record_version"], 3)

    def test_stale_write_fails_with_machine_readable_details(self):
        with self.assertRaises(VersionConflict) as caught:
            mutate(self.fx.root, "contribution", self.record["contribution_id"], {}, 1, "stale")
        self.assertEqual(caught.exception.details["actual_version"], 2)

    def test_invalid_mutation_does_not_write_or_snapshot(self):
        before = self.path.read_bytes()
        with self.assertRaises(ValidationFailure):
            mutate(
                self.fx.root,
                "contribution",
                self.record["contribution_id"],
                {"unset_fields": ["title"]},
                2,
                "invalid",
            )
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(
            (self.fx.root / "history" / "records" / self.record["contribution_id"] / "2.json").exists()
        )

    def test_identity_and_created_at_are_immutable(self):
        for field in ("contribution_id", "record_version", "created_at"):
            with self.subTest(field=field), self.assertRaises(CareerLibraryError):
                mutate(
                    self.fx.root,
                    "contribution",
                    self.record["contribution_id"],
                    {"set_fields": {field: "bad"}},
                    2,
                    "invalid",
                )

    def test_confirmed_fact_cannot_be_removed_without_confirmation(self):
        fact_id = self.record["facts"][0]["fact_id"]
        cap_id = self.record["capabilities"][0]["capability_id"]
        operation = {
            "set_fields": {"status": "in_progress"},
            "remove_fact_ids": [fact_id],
            "remove_capability_ids": [cap_id],
        }
        with self.assertRaises(CareerLibraryError):
            mutate(self.fx.root, "contribution", self.record["contribution_id"], operation, 2, "remove")
        result = mutate(
            self.fx.root,
            "contribution",
            self.record["contribution_id"],
            operation,
            2,
            "user rejected fact",
            confirmed_by_user=True,
        )["record"]
        rejected = next(fact for fact in result["facts"] if fact["fact_id"] == fact_id)
        self.assertEqual(rejected["confirmation_status"], "rejected")

    def test_supporting_fact_cannot_be_removed_without_capability_update(self):
        fact_id = self.record["facts"][0]["fact_id"]
        with self.assertRaises(CareerLibraryError):
            mutate(
                self.fx.root,
                "contribution",
                self.record["contribution_id"],
                {"remove_fact_ids": [fact_id]},
                2,
                "unsafe",
                confirmed_by_user=True,
            )

    def test_audit_contains_paths_not_sensitive_values(self):
        secret = "PRIVATE-SECRET-VALUE"
        mutate(
            self.fx.root,
            "contribution",
            self.record["contribution_id"],
            {"set_fields": {"title": secret}},
            2,
            "privacy-safe audit",
        )
        audit = (self.fx.root / "history" / "events.jsonl").read_text()
        self.assertNotIn(secret, audit)
        self.assertIn("$.title", audit)


if __name__ == "__main__":
    unittest.main()
