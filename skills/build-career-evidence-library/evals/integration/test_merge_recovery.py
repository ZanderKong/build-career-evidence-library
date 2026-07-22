import copy
import os
import unittest
from unittest import mock

from careerlib.errors import CareerLibraryError
from careerlib.merge import merge, merge_preview
from careerlib.repository import load_record
from careerlib.transactions import recover, recovery_status

from evals.test_support import LibraryFixture


class MergeRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.fx = LibraryFixture()
        source = self.fx.source()
        self.experience = self.fx.experience(source["source_id"])
        self.first = self.fx.contribution(
            source["source_id"], self.experience["experience_id"], public=False, title="湿度矩阵 A"
        )
        self.second = self.fx.contribution(
            source["source_id"], self.experience["experience_id"], public=False, title="湿度矩阵 B"
        )

    def tearDown(self):
        self.fx.close()

    def resolution(self):
        preview = merge_preview(self.fx.root, self.first["contribution_id"], self.second["contribution_id"])
        return {
            "fact_id_map": {pair["right_fact_id"]: pair["left_fact_id"] for pair in preview["similar_facts"]}
        }

    def test_preview_never_mutates(self):
        before = load_record(self.fx.root, "contribution", self.first["contribution_id"])
        preview = merge_preview(self.fx.root, self.first["contribution_id"], self.second["contribution_id"])
        self.assertFalse(preview["mutated"])
        self.assertEqual(load_record(self.fx.root, "contribution", self.first["contribution_id"]), before)

    def test_confirmed_merge_retains_tombstone_and_redirect(self):
        result = merge(
            self.fx.root,
            self.first["contribution_id"],
            self.second["contribution_id"],
            confirmed_by_user=True,
            reason="user confirmed",
            resolution=self.resolution(),
        )
        self.assertEqual(result["status"], "merged")
        old = load_record(self.fx.root, "contribution", self.second["contribution_id"])
        self.assertEqual(old["redirect"], self.first["contribution_id"])

    def test_cross_experience_requires_explicit_scope(self):
        source = self.fx.source()
        other = self.fx.experience(source["source_id"], organization="另一虚构公司")
        third = self.fx.contribution(source["source_id"], other["experience_id"], public=False)
        with self.assertRaises(CareerLibraryError):
            merge(
                self.fx.root,
                self.first["contribution_id"],
                third["contribution_id"],
                confirmed_by_user=True,
                reason="unsafe",
                resolution={"fact_id_map": {}},
            )

    def test_partial_failure_is_recoverable_by_rollback(self):
        original_first = copy.deepcopy(
            load_record(self.fx.root, "contribution", self.first["contribution_id"])
        )
        with mock.patch.dict(os.environ, {"CAREERLIB_FAIL_AFTER_REPLACE": "1"}):
            with self.assertRaises(CareerLibraryError):
                merge(
                    self.fx.root,
                    self.first["contribution_id"],
                    self.second["contribution_id"],
                    confirmed_by_user=True,
                    reason="simulate",
                    resolution=self.resolution(),
                )
        statuses = recovery_status(self.fx.root)
        self.assertEqual(len(statuses), 1)
        recover(self.fx.root, statuses[0]["transaction_id"], "rollback")
        self.assertEqual(
            load_record(self.fx.root, "contribution", self.first["contribution_id"]), original_first
        )
        self.assertEqual(recovery_status(self.fx.root), [])


if __name__ == "__main__":
    unittest.main()
