"""Synthetic structural dialogue tests for the research native resource compiler."""
from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import native_dialogue as dialogue
from build_native_patch import NativePatchError, invert


def member(*text: str, padded=0) -> bytes:
    fields = [invert(t.encode("cp949")) + b"\xff" * (padded + 1) for t in text]
    size = sum(map(len, fields))
    ends = []
    total = 0
    for field in fields[:-1]:
        total += len(field)
        ends.append(total)
    return struct.pack("<HHH", len(fields), size, 0) + struct.pack("<" + "H"*len(ends), *ends) + b"".join(fields)


class NativeDialogueTests(unittest.TestCase):
    def test_rewrite_by_number_preserves_header_offsets_and_untouched_text(self):
        source = member("안녕", "예?", "끝", padded=8)
        changed, rows = dialogue.patch_records(
            source, [(2, "예?", "Yes?", None, "middle")]
        )
        self.assertEqual(changed[:10], source[:10])
        self.assertEqual(len(changed), len(source))
        _, parsed = dialogue.parse_dialogue(changed)
        self.assertEqual([r["source"] for r in parsed], ["안녕", "Yes?", "끝"])
        self.assertEqual(rows[0]["record"], 2)

    def test_match_unique_source_when_record_unknown(self):
        source = member("첫", "둘", "셋", padded=5)
        changed, report = dialogue.patch_records(
            source, [(None, "둘", "Two", None, "second")]
        )
        self.assertEqual(report[0]["record"], 2)
        self.assertIn(invert(b"Two"), changed)
        with self.assertRaisesRegex(NativePatchError, "exactly one"):
            dialogue.patch_records(member("둘", "둘", padded=5), [(None,"둘","Two",None,"duplicate")])

    def test_reject_wrong_number_source_length_and_structure(self):
        source = member("안녕", "예?", padded=1)
        with self.assertRaisesRegex(NativePatchError, "disagrees"):
            dialogue.patch_records(source, [(1, "잘못", "Bad", None, "wrong")])
        with self.assertRaisesRegex(NativePatchError, "width mismatch"):
            dialogue.patch_records(source, [(1, "안녕", "Ok", 999, "width")])
        with self.assertRaisesRegex(NativePatchError, "exceeds"):
            dialogue.patch_records(source, [(2, "예?", "A sentence far too long", None, "overflow")])
        with self.assertRaisesRegex(NativePatchError, "Malformed"):
            dialogue.patch_records(b"\0\0\0", [(1, "예?", "Yes", None, "bad")])

    def test_reject_two_writes_to_one_record(self):
        source = member("안녕", padded=7)
        with self.assertRaisesRegex(NativePatchError, "Multiple"):
            dialogue.patch_records(source, [
                (1, "안녕", "Hello", None, "one"),
                (None, "안녕", "Hi", None, "again"),
            ])

    def test_compile_member_verifies_hash_before_edit(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "Btls"
            folder.mkdir()
            data = member("예?", padded=8)
            (folder / "0006.dlg").write_bytes(data)
            with patch.object(dialogue, "expected_member_digest", return_value="0"*64):
                with self.assertRaisesRegex(NativePatchError, "baseline mismatch"):
                    dialogue.compile_member(Path(directory), "0006.dlg", [(1,"예?","Yes",None,"first")])
            with patch.object(dialogue, "expected_member_digest", return_value=dialogue.digest(data)):
                output = dialogue.compile_member(Path(directory), "0006.dlg", [(1,"예?","Yes",None,"first")])
            self.assertEqual(output[0], "Btls/0006.dlg")
            self.assertEqual(output[-1], "loose")
            self.assertEqual((folder / "0006.dlg").read_bytes(), data)

    def test_cardis_duplicate_voice_is_explicitly_addressed_twice(self):
        with patch.object(dialogue, "compile_member", return_value="synthetic") as compiler:
            result = dialogue.compile_first_battle(Path("unused"))
        self.assertEqual(result, "synthetic")
        args = compiler.call_args.args
        self.assertEqual(args[1], "0006.dlg")
        requests = args[2]
        self.assertEqual(len(requests), 13)
        self.assertEqual([row[0] for row in requests], list(range(1, 14)))
        self.assertEqual(requests[11][1:4], requests[12][1:4])
        self.assertEqual(requests[11][1], "꾸꾸...")
        self.assertEqual(requests[12][2], "Kuku...")

    def test_catalogue_scopes_are_nonempty(self):
        from catalogue_loader import load_group
        self.assertEqual(len(load_group("first_battle")), 12)
        tutorial = load_group("tutorial")
        self.assertEqual(len(tutorial), 256)
        self.assertGreater(len(set(row[0] for row in tutorial)), 10)


if __name__ == "__main__":
    unittest.main()
