import json
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
CLI = SKILL_ROOT / "scripts" / "career_library.py"
SCHEMAS = SKILL_ROOT / "references" / "schemas"


def rid(prefix):
    return "%s_%s" % (prefix, uuid.uuid4().hex)


class CareerLibraryCliTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name) / "library"
        result = self.run_cli("init", str(self.root), "--display-name", "虚构测试用户")
        self.assertEqual(result.returncode, 0, result.stderr)

    def tearDown(self):
        self.temporary.cleanup()

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(CLI), *args],
            text=True,
            capture_output=True,
            check=False,
        )

    def upsert(self, entity, payload, reason="test fixture"):
        input_path = Path(self.temporary.name) / (entity + "-input.json")
        input_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        result = self.run_cli(
            "upsert", str(self.root), entity, str(input_path), "--reason", reason,
        )
        parsed = json.loads(result.stdout) if result.stdout else {}
        return result, parsed

    def seed_source_and_experience(self, public=True):
        source = {
            "source_type": "user_statement",
            "title": "虚构访谈",
            "summary": "用户说明自己建立了测试矩阵。",
            "captured_at": "2026-01-01T00:00:00Z",
            "availability": "available",
            "disclosure": "unknown",
            "full_text_retained": False,
        }
        result, parsed = self.upsert("source", source)
        self.assertEqual(result.returncode, 0, result.stderr)
        source_id = parsed["record_id"]
        experience = {
            "experience_type": "employment",
            "title": "材料研发工程师",
            "organization": "虚构材料公司",
            "official_title": "研发工程师",
            "date_range": {
                "start": "2023-01", "end": "2024-12", "precision": "month", "current": False
            },
            "responsibility_facts": [],
            "source_refs": [{"source_id": source_id}],
            "confirmation_status": "confirmed",
            "disclosure": "public" if public else "unknown",
            "status": "complete",
        }
        result, parsed = self.upsert("experience", experience)
        self.assertEqual(result.returncode, 0, result.stderr)
        return source_id, parsed["record_id"]

    def contribution_payload(self, source_id, experience_id, title="建立湿度测试矩阵", public=True):
        fact_context = rid("fact")
        fact_action = rid("fact")
        fact_result = rid("fact")
        disclosure = "public" if public else "confidential"
        facts = [
            {
                "fact_id": fact_context,
                "kind": "context",
                "statement": "产品在不同湿度下出现响应差异。",
                "value_status": "qualitative",
                "confirmation_status": "confirmed",
                "ownership": "team_shared",
                "confidence": "high",
                "disclosure": disclosure,
                "source_refs": [{"source_id": source_id}],
                "updated_at": "2026-01-01T00:00:00Z",
            },
            {
                "fact_id": fact_action,
                "kind": "action",
                "statement": "用户建立了不同湿度条件下的测试矩阵。",
                "value_status": "qualitative",
                "confirmation_status": "confirmed",
                "ownership": "individual",
                "confidence": "high",
                "disclosure": disclosure,
                "source_refs": [{"source_id": source_id}],
                "updated_at": "2026-01-01T00:00:00Z",
            },
            {
                "fact_id": fact_result,
                "kind": "result",
                "statement": "测试结果支持团队定位湿度相关风险。",
                "value_status": "qualitative",
                "confirmation_status": "confirmed",
                "ownership": "team_shared",
                "confidence": "high",
                "disclosure": disclosure,
                "source_refs": [{"source_id": source_id}],
                "updated_at": "2026-01-01T00:00:00Z",
            },
        ]
        return {
            "experience_id": experience_id,
            "title": title,
            "status": "confirmed",
            "facts": facts,
            "capabilities": [
                {
                    "capability_id": rid("cap"),
                    "category": "work_activity",
                    "label": "设计评价矩阵",
                    "normalized_key": "evaluation-matrix-design",
                    "aliases": ["测试矩阵设计"],
                    "basis_fact_ids": [fact_action, fact_result],
                    "confirmation_status": "confirmed",
                }
            ],
            "aliases": [],
        }

    def test_schema_files_are_valid_json(self):
        names = []
        for path in sorted(SCHEMAS.glob("*.schema.json")):
            json.loads(path.read_text(encoding="utf-8"))
            names.append(path.name)
        self.assertEqual(len(names), 8)

    def test_empty_library_validates(self):
        result = self.run_cli("validate", str(self.root))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "valid")

    def test_end_to_end_query_gaps_and_public_export(self):
        source_id, experience_id = self.seed_source_and_experience(public=True)
        contribution = self.contribution_payload(source_id, experience_id)
        result, parsed = self.upsert("contribution", contribution)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        contribution_id = parsed["record_id"]

        result = self.run_cli(
            "query", str(self.root), "--capability", "evaluation-matrix-design",
            "--confirmed-only", "--public-only",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        query = json.loads(result.stdout)
        self.assertEqual([item["contribution_id"] for item in query["matches"]], [contribution_id])
        self.assertEqual(len(query["matches"][0]["match_basis_fact_ids"]), 2)

        result = self.run_cli("gaps", str(self.root))
        self.assertEqual(json.loads(result.stdout)["contributions"], [])

        output_path = Path(self.temporary.name) / "resume.json"
        result = self.run_cli("export-jsonresume", str(self.root), "--output", str(output_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        resume = json.loads(output_path.read_text(encoding="utf-8"))
        self.assertTrue(resume["meta"]["lossyProjection"])
        self.assertEqual(len(resume["work"]), 1)
        self.assertEqual(len(resume["work"][0]["highlights"]), 2)
        self.assertEqual(len(resume["meta"]["careerEvidenceTrace"]), 2)

    def test_public_unconfirmed_fact_is_rejected(self):
        source_id, experience_id = self.seed_source_and_experience(public=False)
        contribution = self.contribution_payload(source_id, experience_id)
        contribution["facts"][0]["confirmation_status"] = "unreviewed"
        result, parsed = self.upsert("contribution", contribution)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(parsed["status"], "invalid")
        self.assertFalse(any((self.root / "contributions").glob("*.json")))

    def test_update_creates_snapshot_and_audit_event(self):
        source_id, _ = self.seed_source_and_experience(public=False)
        source_path = self.root / "sources" / (source_id + ".json")
        source = json.loads(source_path.read_text(encoding="utf-8"))
        source["summary"] = "用户修正后的来源摘要。"
        result, parsed = self.upsert("source", source, reason="user corrected summary")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(parsed["record_version"], 2)
        snapshot = self.root / "history" / "records" / source_id / "1.json"
        self.assertTrue(snapshot.is_file())
        events = (self.root / "history" / "events.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertTrue(any(json.loads(line).get("reason") == "user corrected summary" for line in events))

    def test_duplicate_report_and_confirmed_merge_keep_tombstone(self):
        source_id, experience_id = self.seed_source_and_experience(public=False)
        first = self.contribution_payload(source_id, experience_id, public=False)
        second = self.contribution_payload(source_id, experience_id, title="建立湿度条件测试矩阵", public=False)
        result, first_result = self.upsert("contribution", first)
        self.assertEqual(result.returncode, 0, result.stderr)
        result, second_result = self.upsert("contribution", second)
        self.assertEqual(result.returncode, 0, result.stderr)

        result = self.run_cli("duplicates", str(self.root), "--threshold", "0.45")
        candidates = json.loads(result.stdout)["candidates"]
        self.assertTrue(candidates)
        keep_id = first_result["record_id"]
        merge_id = second_result["record_id"]
        result = self.run_cli(
            "merge", str(self.root), "--keep", keep_id, "--merge", merge_id,
            "--confirmed-by-user", "--reason", "user confirmed duplicate",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        kept = json.loads((self.root / "contributions" / (keep_id + ".json")).read_text(encoding="utf-8"))
        tombstone = json.loads((self.root / "contributions" / (merge_id + ".json")).read_text(encoding="utf-8"))
        self.assertIn(merge_id, kept["aliases"])
        self.assertEqual(tombstone["status"], "tombstone")
        self.assertEqual(tombstone["merged_into"], keep_id)
        self.assertTrue((self.root / "history" / "records" / keep_id / "1.json").is_file())
        self.assertTrue((self.root / "history" / "records" / merge_id / "1.json").is_file())

    def test_one_contribution_is_reusable_across_five_job_directions(self):
        source_id, experience_id = self.seed_source_and_experience(public=True)
        contribution = self.contribution_payload(source_id, experience_id)
        basis = [fact["fact_id"] for fact in contribution["facts"]]
        mappings = {
            "experiment-design": "实验设计",
            "product-validation": "产品验证",
            "evaluation-framework-design": "评价体系设计",
            "domain-data-organization": "专业领域数据组织",
            "workflow-evaluation-design": "工作流评价设计",
        }
        contribution["capabilities"] = [
            {
                "capability_id": rid("cap"),
                "category": "work_activity",
                "label": label,
                "normalized_key": key,
                "aliases": [],
                "basis_fact_ids": basis,
                "confirmation_status": "confirmed",
            }
            for key, label in mappings.items()
        ]
        result, parsed = self.upsert("contribution", contribution)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        expected_id = parsed["record_id"]
        for key in mappings:
            with self.subTest(job_direction=key):
                result = self.run_cli(
                    "query", str(self.root), "--capability", key,
                    "--confirmed-only", "--public-only",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                matches = json.loads(result.stdout)["matches"]
                self.assertEqual([item["contribution_id"] for item in matches], [expected_id])

    def test_estimated_value_requires_basis(self):
        source_id, experience_id = self.seed_source_and_experience(public=False)
        contribution = self.contribution_payload(source_id, experience_id, public=False)
        contribution["facts"][2]["value_status"] = "estimated"
        contribution["facts"][2]["value"] = {"number": 30, "unit": "percent"}
        result, parsed = self.upsert("contribution", contribution)
        self.assertEqual(result.returncode, 1)
        self.assertTrue(any("basis" in item["path"] for item in parsed["issues"]))

    def test_pause_state_round_trip(self):
        source_id, experience_id = self.seed_source_and_experience(public=False)
        contribution = self.contribution_payload(source_id, experience_id, public=False)
        result, parsed = self.upsert("contribution", contribution)
        self.assertEqual(result.returncode, 0, result.stderr)
        contribution_id = parsed["record_id"]
        state = json.loads((self.root / "state" / "interview.json").read_text(encoding="utf-8"))
        state.update({
            "status": "paused",
            "current_phase": "ownership",
            "current_experience_id": experience_id,
            "current_contribution_id": contribution_id,
            "pending_fact_ids": [contribution["facts"][0]["fact_id"]],
            "next_questions": ["哪部分由用户亲自完成？"],
            "last_checkpoint_at": "2026-01-01T00:00:00Z",
        })
        result, parsed = self.upsert("interview-state", state, reason="user paused")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(parsed["record_version"], 2)
        validate = self.run_cli("validate", str(self.root))
        self.assertEqual(validate.returncode, 0, validate.stdout + validate.stderr)

    def test_public_query_does_not_surface_capability_supported_only_by_private_fact(self):
        source_id, experience_id = self.seed_source_and_experience(public=True)
        contribution = self.contribution_payload(source_id, experience_id)
        private_fact = contribution["facts"][1]
        private_fact["disclosure"] = "confidential"
        contribution["capabilities"][0]["basis_fact_ids"] = [private_fact["fact_id"]]
        result, _ = self.upsert("contribution", contribution)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        result = self.run_cli(
            "query", str(self.root), "--capability", "evaluation-matrix-design",
            "--confirmed-only", "--public-only",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["matches"], [])


if __name__ == "__main__":
    unittest.main()
