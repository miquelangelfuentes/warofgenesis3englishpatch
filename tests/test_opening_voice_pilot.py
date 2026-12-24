"""Offline safety and semantic-evidence tests for first opening voice pilot."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_opening_voice as voice


class OpeningVoicePilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(voice.PILOT.read_text(encoding="utf-8"))

    def test_all_opening_candidates_fit_real_byte_envelope(self):
        result = voice.audit(self.data)
        self.assertEqual(result["record_count"], 13)
        self.assertEqual(result["revised_drafts"], 8)
        self.assertEqual(result["retained_examples"], 4)
        self.assertEqual(result["terminology_holds"], 1)
        self.assertTrue(result["all_candidate_byte_constraints_pass"])
        self.assertTrue(result["all_original_control_sequences_preserved"])
        self.assertFalse(result["changes_promoted_to_active_catalogue"])
        self.assertFalse(result["independent_editorial_reviews_completed"])
        self.assertFalse(result["gameplay_tested"])
        for row in result["records"]:
            self.assertGreaterEqual(row["headroom_bytes"], 0)
            self.assertEqual(
                row["english_candidate_bytes"] + row["headroom_bytes"],
                row["capacity_bytes"]
            )
            self.assertEqual(row["independent_bilingual_review"], "pending")

    def test_critical_story_omission_restored_without_promoting(self):
        rows = {x["context"]: x for x in voice.audit(self.data)["records"]}
        self.assertIn("epidemic", rows["Opening 25"]["english_candidate"])
        self.assertIn("Muslim followers", rows["Opening 25"]["english_candidate"])
        self.assertNotIn("epidemic", rows["Opening 25"]["english_before"])
        self.assertEqual(rows["Opening 25"]["speaker"], "Muqabala")
        self.assertIn("lowly mercenaries", rows["Opening 21"]["english_candidate"])
        self.assertEqual(rows["Opening 14"]["source_controls"], ["/n"])
        self.assertEqual(rows["Opening 07"]["source_controls"], ["/n", "/n", "/n"])
        self.assertEqual(rows["Opening 49"]["source_controls"], ["/n", "/n"])
        self.assertEqual(rows["Opening 38"]["headroom_bytes"], 2)

    def test_reject_control_drift_even_when_shorter(self):
        altered = copy.deepcopy(self.data)
        row = next(x for x in altered["entries"] if x["context"] == "Opening 07")
        row["english"] = row["english"].replace("/n/n/n", "/n")
        with self.assertRaisesRegex(voice.OpeningVoiceAuditError, "control-token"):
            voice.audit(altered)

    def test_reject_overlong_and_non_ascii_candidate(self):
        altered = copy.deepcopy(self.data)
        row = next(x for x in altered["entries"] if x["context"] == "Opening 38")
        row["english"] = "X" * 100
        with self.assertRaisesRegex(voice.OpeningVoiceAuditError, "exceeds fixed capacity"):
            voice.audit(altered)
        row["english"] = "안녕"
        with self.assertRaisesRegex(voice.OpeningVoiceAuditError, "Non-ASCII"):
            voice.audit(altered)
        row["english"] = "Told you!\nWaste of time!"
        with self.assertRaisesRegex(voice.OpeningVoiceAuditError, "Literal newline"):
            voice.audit(altered)

    def test_reject_wrong_speaker_and_silent_retain_change(self):
        altered = copy.deepcopy(self.data)
        row = next(x for x in altered["entries"] if x["context"] == "Opening 14")
        row["speaker"] = "Shahriyar"
        with self.assertRaisesRegex(voice.OpeningVoiceAuditError, "Attribution"):
            voice.audit(altered)
        row["speaker"] = "Al Mufasa"
        retained = next(x for x in altered["entries"] if x["context"] == "Opening 31")
        retained["english"] = "new unreviewed text"
        with self.assertRaisesRegex(voice.OpeningVoiceAuditError, "Retain/hold"):
            voice.audit(altered)

    def test_reject_duplicate_context_and_missing_review_rationale(self):
        altered = copy.deepcopy(self.data)
        altered["entries"].append(copy.deepcopy(altered["entries"][0]))
        with self.assertRaisesRegex(voice.OpeningVoiceAuditError, "Duplicate"):
            voice.audit(altered)
        altered = copy.deepcopy(self.data)
        altered["entries"][0]["voice_note"] = ""
        with self.assertRaisesRegex(voice.OpeningVoiceAuditError, "note missing"):
            voice.audit(altered)


if __name__ == "__main__":
    unittest.main()
