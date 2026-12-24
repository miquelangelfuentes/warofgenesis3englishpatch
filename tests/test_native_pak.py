"""Synthetic .pak/.idx replacement tests; no game content involved."""
from __future__ import annotations

import sys
import struct
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_native_patch import NativePatchError
import native_pak


class NativeArchiveTests(unittest.TestCase):
    def test_binary_index_roundtrip_and_rebuilt_updates(self):
        initial = [("0001.flg", b"orig"), ("0002.flg", b"AB")]
        idx, pak = native_pak.render_archive(initial)
        self.assertEqual(native_pak.parse_archive(idx, pak), initial)
        rebuilt_idx, rebuilt_pak, report = native_pak.rewrite_archive(
            idx, pak,
            {"0002.flg": ("0002.flg", b"UPDATED"), "0003.flg": ("0003.flg", b"ADDED")},
            {"0001.flg": b"ENGLISH"},
        )
        self.assertEqual(
            native_pak.parse_archive(rebuilt_idx, rebuilt_pak),
            [("0001.flg", b"ENGLISH"), ("0002.flg", b"UPDATED"), ("0003.flg", b"ADDED")],
        )
        self.assertEqual(report["output_members"], 3)
        self.assertEqual(report["official_members_added"], ["0003.flg"])
        self.assertFalse(report["loader_compatibility_tested"])

    def test_reject_corrupt_index_and_unknown_trailing_bytes(self):
        idx, pak = native_pak.render_archive([("0001.flg", b"A")])
        with self.assertRaisesRegex(NativePatchError, "trailer"):
            native_pak.parse_archive(idx + b"unexpected", pak)
        with self.assertRaisesRegex(NativePatchError, "contiguous"):
            native_pak.parse_archive(idx[:-8] + struct.pack("<II", 1, 1), pak)
        with self.assertRaisesRegex(NativePatchError, "Unindexed"):
            native_pak.parse_archive(idx, pak + b"X")

    def test_reject_duplicate_case_and_missing_english_target(self):
        with self.assertRaisesRegex(NativePatchError, "Duplicate"):
            native_pak.render_archive([("A.FLG", b"X"), ("a.flg", b"Y")])
        idx, pak = native_pak.render_archive([("0001.flg", b"OLD")])
        with self.assertRaisesRegex(NativePatchError, "absent"):
            native_pak.rewrite_archive(idx, pak, {}, {"0002.flg": b"NEW"})

    def test_read_official_loose_and_full_variant(self):
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary)
            folder = game / "Flds"
            folder.mkdir()
            idx, pak = native_pak.render_archive([("0001.flg", b"old"), ("0002.flg", b"x")])
            (folder / "Flds.idx").write_bytes(idx)
            (folder / "Flds.pak").write_bytes(pak)
            (folder / "0001.flg").write_bytes(b"updated")
            (folder / "0003.fld").write_bytes(b"new resource")
            files = native_pak.build_archive_variants(
                game, [("Flds/0001.flg", b"english", "sourcehash", [{"label": "opening"}])]
            )
            self.assertEqual(len(files), 2)
            self.assertTrue(files[0][0].startswith("archive-variant/"))
            new_idx = next(data for name, data, *_ in files if name.endswith(".idx"))
            new_pak = next(data for name, data, *_ in files if name.endswith(".pak"))
            self.assertEqual(
                native_pak.parse_archive(new_idx, new_pak),
                [("0001.flg", b"english"), ("0002.flg", b"x"), ("0003.fld", b"new resource")],
            )
            self.assertEqual((folder / "Flds.pak").read_bytes(), pak)
            self.assertEqual((folder / "0001.flg").read_bytes(), b"updated")


if __name__ == "__main__":
    unittest.main()
