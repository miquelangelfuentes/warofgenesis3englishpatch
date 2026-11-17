"""Synthetic+inventory-anchored tests for phased translation review."""
from __future__ import annotations

import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import translation_workflow as flow


class TranslationWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = flow.sources()
        cls.inventory = flow.load_inventory()

    def test_current_inventory_is_not_a_completion_percentage(self):
        result = flow.summary(self.rows)
        self.assertEqual(result["unique_candidates"], 8536)
        self.assertEqual(result["candidate_occurrences"], 10329)
        self.assertEqual(result["hangul_syllables_unique"], 198335)
        self.assertEqual(result["hangul_word_runs_unique"], 62196)
        self.assertEqual(result["coverage_evidence_unique"]["no-pattern-match"], 7182)
        self.assertEqual(result["coverage_evidence_unique"]["partial-pattern-match"], 812)
        self.assertEqual(result["coverage_evidence_unique"]["full-pattern-match"], 542)
        self.assertFalse(result["approved_for_automatic_promotion"])

    def test_early_battle_batch_retains_source_ids_and_byte_limits(self):
        batch = flow.make_batch("Btls/0007.dlg", self.rows, self.inventory)
        self.assertEqual(batch["schema"], flow.SCHEMA)
        self.assertEqual(batch["member"], "Btls/0007.dlg")
        self.assertEqual(len(batch["entries"]), 36)
        ids = [e["occurrence_id"] for e in batch["entries"]]
        self.assertEqual(len(set(ids)), 36)
        for entry in batch["entries"]:
            original = self.inventory[entry["occurrence_id"]]
            self.assertEqual(entry["source"], original["source"])
            self.assertEqual(entry["source_byte_budget"], original["byte_budget"])
            self.assertEqual(entry["speaker_attribution"], "not-verified")
            self.assertEqual(
                set(entry["review"]), set(flow.ROLES)
            )
        result = flow.check_batch(batch, self.rows, self.inventory)
        self.assertEqual(result["claimed_editorially_approved"], 0)
        self.assertFalse(result["promoted_to_game_files"])
        self.assertFalse(result["in_game_verified"])

    def test_reject_forged_original_text_and_dropped_record(self):
        batch = flow.make_batch("Btls/0007.dlg", self.rows, self.inventory)
        forged = copy.deepcopy(batch)
        forged["entries"][0]["source"] = "wrong original"
        with self.assertRaisesRegex(flow.TranslationWorkflowError, "[Oo]riginal source"):
            flow.check_batch(forged, self.rows, self.inventory)
        truncated = copy.deepcopy(batch)
        truncated["entries"].pop()
        with self.assertRaisesRegex(flow.TranslationWorkflowError, "omits or adds"):
            flow.check_batch(truncated, self.rows, self.inventory)

    def test_reject_overlong_non_ascii_and_control_drift(self):
        batch = flow.make_batch("Btls/0007.dlg", self.rows, self.inventory)
        row = batch["entries"][0]
        row["english"] = "X" * (row["source_byte_budget"] + 1)
        with self.assertRaisesRegex(flow.TranslationWorkflowError, "exceeds"):
            flow.check_batch(batch, self.rows, self.inventory)
        row["english"] = "Unsafe\nnewline"
        with self.assertRaisesRegex(flow.TranslationWorkflowError, "Literal control"):
            flow.check_batch(batch, self.rows, self.inventory)
        row["english"] = "Not English 한"
        with self.assertRaisesRegex(flow.TranslationWorkflowError, "Non-ASCII"):
            flow.check_batch(batch, self.rows, self.inventory)
        with_codes = next(x for x in batch["entries"] if x["control_tokens"])
        with_codes["english"] = "English text without original formatting tokens"
        row["english"] = ""
        with self.assertRaisesRegex(flow.TranslationWorkflowError, "Control-token"):
            flow.check_batch(batch, self.rows, self.inventory)

    def test_independent_roles_and_evidence_required_for_editorial_approval(self):
        batch = flow.make_batch("Btls/0007.dlg", self.rows, self.inventory)
        item = batch["entries"][0]
        item["english"] = "Break through"
        self.assertLessEqual(len(item["english"].encode("ascii")), item["source_byte_budget"])
        item["drafter"] = "English writer"
        for i, role in enumerate(flow.ROLES):
            item["review"][role] = {
                "status": "pass",
                "reviewer": f"Specialist {i}",
                "note": f"Reviewed original/source consistency in {role}"
            }
        result = flow.check_batch(batch, self.rows, self.inventory)
        self.assertEqual(result["claimed_editorially_approved"], 1)
        self.assertEqual(result["status"], "translation-review-incomplete")
        item["review"]["character_voice"]["reviewer"] = "Specialist 0"
        with self.assertRaisesRegex(flow.TranslationWorkflowError, "Independent"):
            flow.check_batch(batch, self.rows, self.inventory)
        item["review"]["character_voice"]["reviewer"] = "Specialist 1"
        item["review"]["semantic"]["note"] = "short"
        with self.assertRaisesRegex(flow.TranslationWorkflowError, "evidence"):
            flow.check_batch(batch, self.rows, self.inventory)

    def test_missing_or_unbounded_scene_scope_rejected(self):
        with self.assertRaisesRegex(flow.TranslationWorkflowError, "safe"):
            flow.make_batch("../Btls/0007.dlg", self.rows, self.inventory)
        with self.assertRaisesRegex(flow.TranslationWorkflowError, "batch size"):
            flow.make_batch("Btls/0007.dlg", self.rows, self.inventory, limit=0)
        with self.assertRaisesRegex(flow.TranslationWorkflowError, "raise --limit"):
            flow.make_batch("Btls/0007.dlg", self.rows, self.inventory, limit=12)


if __name__ == "__main__":
    unittest.main()
