"""Offline OpenAI agent role packing; no network, no paid requests."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import openai_agent_pilot as pilot


class OpenAIPilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.member = "Btls/0007.dlg"
        cls.originals = pilot.make_batch(
            cls.member, pilot.sources(), pilot.load_inventory()
        )["entries"]

    def test_draft_packet_is_offline_and_complete(self):
        request = pilot.make_request(self.member, "draft", "gpt-6.1-terra")
        self.assertEqual(request["url"], "/v1/responses")
        self.assertEqual(request["method"], "POST")
        self.assertEqual(request["body"]["model"], "gpt-6.1-terra")
        context = json.loads(request["body"]["input"])
        self.assertEqual(context["task"], "draft")
        self.assertEqual(len(context["records"]), 36)
        self.assertEqual(
            {x["id"] for x in context["records"]},
            {x["occurrence_id"] for x in self.originals}
        )
        self.assertEqual(
            request["custom_id"],
            pilot.make_request(self.member, "draft", "gpt-6.1-terra")["custom_id"]
        )
        self.assertFalse(context.get("game_modified", False))

    def test_review_requires_complete_validated_proposals(self):
        with self.assertRaisesRegex(pilot.OpenAIPilotError, "requires"):
            pilot.make_request(self.member, "semantic", "gpt-6.1-sol")

    def test_no_linguistic_approval_from_machine_validity(self):
        rows = [
            {"id": e["occurrence_id"], "en": "A", "note": "synthetic fixture"}
            for e in self.originals
        ]
        # These exact-source records are unlabelled and can contain
        # original control tokens; synthetic output copies required codes.
        for row, source in zip(rows, self.originals):
            row["en"] = "".join(source["control_tokens"]) + "A"
        proposals = {"entries": rows}
        self.assertEqual(len(pilot.validate_proposals(proposals, self.originals)), 36)
        request = pilot.make_request(self.member, "semantic", "gpt-6.1-sol",
                                     proposals=proposals)
        context = json.loads(request["body"]["input"])
        self.assertEqual(context["task"], "semantic")
        self.assertEqual(len(context["records"]), 36)
        self.assertNotIn("approved", request["custom_id"])
        self.assertEqual(context["records"][0]["english"], rows[0]["en"])

    def test_duplicate_and_missing_proposals_fail_closed(self):
        rows = [
            {"id": e["occurrence_id"],
             "en": "".join(e["control_tokens"]) + "A",
             "note": ""}
            for e in self.originals
        ]
        missing = {"entries": rows[:-1]}
        with self.assertRaisesRegex(pilot.OpenAIPilotError, "count"):
            pilot.validate_proposals(missing, self.originals)
        altered = copy.deepcopy(rows)
        altered[1]["id"] = altered[0]["id"]
        with self.assertRaisesRegex(pilot.OpenAIPilotError, "duplicate"):
            pilot.validate_proposals({"entries": altered}, self.originals)
        altered = copy.deepcopy(rows)
        altered[0]["en"] = "English without expected controls"
        if self.originals[0]["control_tokens"]:
            with self.assertRaisesRegex(pilot.OpenAIPilotError, "Control sequence"):
                pilot.validate_proposals({"entries": altered}, self.originals)

    def test_nonascii_and_overflow_rejected(self):
        rows = [
            {"id": e["occurrence_id"],
             "en": "".join(e["control_tokens"]) + "A",
             "note": ""}
            for e in self.originals
        ]
        rows[0]["en"] = "한글"
        with self.assertRaisesRegex(pilot.OpenAIPilotError, "Non-ASCII"):
            pilot.validate_proposals({"entries": rows}, self.originals)
        rows[0]["en"] = "X" * (self.originals[0]["source_byte_budget"] + 1)
        with self.assertRaisesRegex(pilot.OpenAIPilotError, "Overlong"):
            pilot.validate_proposals({"entries": rows}, self.originals)
        rows[0]["en"] = "bad\nliteral newline"
        with self.assertRaisesRegex(pilot.OpenAIPilotError, "Literal control"):
            pilot.validate_proposals({"entries": rows}, self.originals)

    def test_model_name_and_draft_proposals_incompatible(self):
        with self.assertRaisesRegex(pilot.OpenAIPilotError, "Unsupported model"):
            pilot.make_request(self.member, "draft", "invented-model")
        with self.assertRaisesRegex(pilot.OpenAIPilotError, "cannot receive"):
            pilot.make_request(self.member, "draft", "gpt-6-luna",
                               proposals={"entries": []})


if __name__ == "__main__":
    unittest.main()
