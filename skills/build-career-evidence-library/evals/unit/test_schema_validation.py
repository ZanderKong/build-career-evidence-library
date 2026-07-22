import copy
import unittest

from careerlib.repository import new_id, utc_now
from careerlib.schema_registry import load_schemas, structural_issues
from careerlib.validators import validate_record


def fact(status="qualitative"):
    value = None
    if status == "exact":
        value = {"number": 3, "unit": "tests"}
    elif status == "estimated":
        value = {"number": 30, "unit": "percent", "basis": "用户根据实验记录估算"}
    elif status == "range":
        value = {"lower": 20, "upper": 30, "unit": "percent", "basis": "用户给出范围"}
    data = {
        "fact_id": new_id("fact"),
        "kind": "action",
        "statement": "虚构行动",
        "value_status": status,
        "confirmation_status": "confirmed",
        "ownership": "individual",
        "confidence": "high",
        "disclosure": "public",
        "source_refs": [{"source_id": new_id("src")}],
        "updated_at": utc_now(),
    }
    if value is not None:
        data["value"] = value
    return data


class SchemaValidationTests(unittest.TestCase):
    def test_all_schemas_are_draft_2020_12_valid(self):
        self.assertEqual(len(load_schemas()), 8)

    def test_value_status_positive_matrix(self):
        for status in ("exact", "estimated", "range", "qualitative", "unknown"):
            self.assertEqual(structural_issues("contribution", self.contribution(fact(status))), [], status)

    def test_value_status_negative_matrix(self):
        cases = []
        exact = fact("exact")
        exact["value"] = {"basis": "not a value"}
        cases.append(exact)
        estimated = fact("estimated")
        estimated["value"].pop("basis")
        cases.append(estimated)
        ranged = fact("range")
        ranged["value"].pop("upper")
        cases.append(ranged)
        qualitative = fact()
        qualitative["value"] = {"number": 9}
        cases.append(qualitative)
        unknown = fact("unknown")
        unknown["value"] = {"number": 9}
        cases.append(unknown)
        for item in cases:
            self.assertTrue(structural_issues("contribution", self.contribution(item)))

    def test_unknown_fields_enums_ids_and_formats_fail(self):
        base = self.contribution(fact())
        variants = []
        item = copy.deepcopy(base)
        item["extra"] = True
        variants.append(item)
        item = copy.deepcopy(base)
        item["status"] = "pretty"
        variants.append(item)
        item = copy.deepcopy(base)
        item["contribution_id"] = "bad"
        variants.append(item)
        item = copy.deepcopy(base)
        item["updated_at"] = "yesterday"
        variants.append(item)
        for item in variants:
            self.assertTrue(structural_issues("contribution", item))

    def test_range_and_date_semantics(self):
        item = fact("range")
        item["value"]["lower"] = 31
        record = self.contribution(item)
        record["date_range"] = {"start": "2025-12", "end": "2024-01", "precision": "month", "current": False}
        messages = [issue["message"] for issue in validate_record("contribution", record)]
        self.assertTrue(any("lower" in message for message in messages))
        self.assertTrue(any("start" in message for message in messages))

    @staticmethod
    def contribution(one_fact):
        return {
            "contribution_id": new_id("contrib"),
            "experience_id": new_id("exp"),
            "record_version": 1,
            "title": "虚构贡献",
            "status": "in_progress",
            "facts": [one_fact],
            "capabilities": [],
            "aliases": [],
            "created_at": utc_now(),
            "updated_at": utc_now(),
        }


if __name__ == "__main__":
    unittest.main()
