"""Evidence matrix tests; do not claim CI executed a game."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import native_acceptance as qa


class AcceptanceTests(unittest.TestCase):
    def test_default_template_is_incomplete_and_has_all_gates(self):
        template = qa.new_template("a" * 40)
        report = qa.inspect(template)
        self.assertEqual(report["total_gates"], len(qa.GATES))
        self.assertEqual(len(report["pending"]), len(qa.GATES))
        self.assertEqual(report["manual_pass_claims"], 0)
        self.assertFalse(report["all_manual_gates_claimed_pass"])
        self.assertFalse(report["independent_gameplay_verification_by_tool"])
        self.assertFalse(report["release_approved_automatically"])

    def test_human_claim_requires_evidence_and_environment(self):
        template = qa.new_template("b" * 40)
        for row in template["cases"]:
            row["status"] = "pass"
        with self.assertRaisesRegex(qa.AcceptanceError, "evidence"):
            qa.inspect(template)
        for row in template["cases"]:
            row["evidence"] = "Manual test report, recorded by tester"
        report = qa.inspect(template)
        self.assertFalse(report["all_manual_gates_claimed_pass"])
        template["environment"]["windows_version"] = "Windows 11 example"
        report = qa.inspect(template)
        self.assertTrue(report["all_manual_gates_claimed_pass"])
        self.assertEqual(report["status"], "human-asserted-ready-for-review")
        self.assertFalse(report["release_approved_automatically"])
        template["cases"][0]["status"] = "fail"
        report = qa.inspect(template)
        self.assertFalse(report["all_manual_gates_claimed_pass"])
        self.assertEqual(report["failed"], ["baseline"])

    def test_malformed_missing_duplicate_and_unknown_entries_are_rejected(self):
        data = qa.new_template("c" * 40)
        data["cases"][0]["id"] = "wrong"
        with self.assertRaisesRegex(qa.AcceptanceError, "gates"):
            qa.inspect(data)
        data = qa.new_template("c" * 40)
        data["cases"].append(dict(data["cases"][0]))
        with self.assertRaisesRegex(qa.AcceptanceError, "gates"):
            qa.inspect(data)
        data = qa.new_template("c" * 40)
        data["cases"][0]["status"] = "guess"
        with self.assertRaisesRegex(qa.AcceptanceError, "status"):
            qa.inspect(data)

    def test_file_creation_will_not_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            output = Path(td) / "template.json"
            qa.write_new(output, qa.new_template("d" * 40))
            obj = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(obj["schema"], qa.SCHEMA)
            with self.assertRaisesRegex(qa.AcceptanceError, "overwrite"):
                qa.write_new(output, qa.new_template("e" * 40))
            self.assertEqual(qa.inspect(obj)["status"], "not-ready")


if __name__ == "__main__":
    unittest.main()
