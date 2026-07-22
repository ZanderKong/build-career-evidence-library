import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CLI = ROOT / "skills" / "build-career-evidence-library" / "scripts" / "career_library.py"


class CliCompatibilityTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(CLI), *args], text=True, capture_output=True, check=False)

    def test_help_retains_v01_commands_and_adds_safe_commands(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        for command in (
            "init",
            "validate",
            "upsert",
            "query",
            "gaps",
            "duplicates",
            "merge",
            "export-jsonresume",
            "create",
            "show",
            "mutate",
            "merge-preview",
            "migrate",
            "recover",
        ):
            self.assertIn(command, result.stdout)

    def test_init_validate_query_gaps_export_snapshots(self):
        with tempfile.TemporaryDirectory() as directory:
            library = Path(directory) / "library"
            init = self.run_cli("init", str(library))
            self.assertEqual(init.returncode, 0, init.stderr)
            normalized = re.sub(r"lib_[0-9a-f]{32}", "lib_UUID", init.stdout)
            self.assertIn('"schema_version": "2.0.0"', normalized)
            validate = json.loads(self.run_cli("validate", str(library)).stdout)
            self.assertEqual(validate["status"], "valid")
            query = json.loads(self.run_cli("query", str(library)).stdout)
            self.assertEqual(query["matches"], [])
            gaps = json.loads(self.run_cli("gaps", str(library)).stdout)
            self.assertEqual(gaps["gaps"], [])
            export = json.loads(self.run_cli("export-jsonresume", str(library)).stdout)
            self.assertTrue(export["meta"]["lossyProjection"])


if __name__ == "__main__":
    unittest.main()
