import copy
import unittest

from careerlib.query import query_library
from careerlib.repository import new_id, read_json
from careerlib.schema_registry import structural_issues

from evals.test_support import LibraryFixture


class SchemaFixtureMatrixTests(unittest.TestCase):
    def setUp(self):
        self.fx = LibraryFixture()
        source = self.fx.source()
        experience = self.fx.experience(source["source_id"])
        contribution = self.fx.contribution(source["source_id"], experience["experience_id"])
        self.records = {
            "manifest": read_json(self.fx.root / "manifest.json"),
            "profile": read_json(self.fx.root / "profile.json"),
            "interview-state": read_json(self.fx.root / "state" / "interview.json"),
            "source": source,
            "experience": experience,
            "contribution": contribution,
        }

    def tearDown(self):
        self.fx.close()

    def test_three_valid_and_eight_invalid_per_record_entity(self):
        id_fields = {
            "manifest": ("library_id", "lib"),
            "profile": ("profile_id", "profile"),
            "interview-state": ("state_id", "state"),
            "source": ("source_id", "src"),
            "experience": ("experience_id", "exp"),
            "contribution": ("contribution_id", "contrib"),
        }
        for entity, base in self.records.items():
            id_field, prefix = id_fields[entity]
            for _ in range(3):
                valid = copy.deepcopy(base)
                valid[id_field] = new_id(prefix)
                self.assertEqual(structural_issues(entity, valid), [], entity)
            variants = []
            item = copy.deepcopy(base)
            item.pop(id_field)
            variants.append(item)
            item = copy.deepcopy(base)
            item[id_field] = "bad"
            variants.append(item)
            item = copy.deepcopy(base)
            item["record_version"] = 0
            variants.append(item)
            item = copy.deepcopy(base)
            item["created_at"] = "yesterday"
            variants.append(item)
            item = copy.deepcopy(base)
            item["updated_at"] = "tomorrow"
            variants.append(item)
            item = copy.deepcopy(base)
            item["unexpected"] = True
            variants.append(item)
            item = copy.deepcopy(base)
            item["created_at"] = 3
            variants.append(item)
            item = copy.deepcopy(base)
            item["record_version"] = "one"
            variants.append(item)
            self.assertEqual(len(variants), 8)
            for invalid in variants:
                self.assertTrue(structural_issues(entity, invalid), entity)

    def test_query_result_fixture(self):
        result = query_library(self.fx.root)
        for _ in range(3):
            self.assertEqual(structural_issues("query-result", copy.deepcopy(result)), [])
        variants = []
        for field in ("schema_version", "query", "matches", "warnings"):
            item = copy.deepcopy(result)
            item.pop(field)
            variants.append(item)
        item = copy.deepcopy(result)
        item["schema_version"] = "1.0.0"
        variants.append(item)
        item = copy.deepcopy(result)
        item["extra"] = True
        variants.append(item)
        item = copy.deepcopy(result)
        item["warnings"] = "none"
        variants.append(item)
        item = copy.deepcopy(result)
        item["matches"] = {}
        variants.append(item)
        self.assertEqual(len(variants), 8)
        self.assertTrue(all(structural_issues("query-result", item) for item in variants))


if __name__ == "__main__":
    unittest.main()
