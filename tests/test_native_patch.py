"""Synthetic tests for the read-only native-patch compiler; no proprietary data."""
from __future__ import annotations

import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_native_patch as native


def index_entry(name: str, start: int, end: int) -> bytes:
    return name.encode("ascii").ljust(22, b"\0") + struct.pack("<II", start, end)


class ArchiveReaderTests(unittest.TestCase):
    def test_inclusive_archive_bounds_and_loose_override(self):
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary)
            folder = game / "Flds"
            folder.mkdir()
            (folder / "Flds.idx").write_bytes(
                struct.pack("<I", 2)
                + index_entry("0000.flg", 0, 2)
                + index_entry("0001.flg", 3, 7)
            )
            (folder / "Flds.pak").write_bytes(b"abcHELLO")
            data, origin = native.read_archive_member(game, "Flds", "0001.flg")
            self.assertEqual((data, origin), (b"HELLO", "pak"))
            (folder / "0001.flg").write_bytes(b"PATCHED")
            data, origin = native.read_archive_member(game, "Flds", "0001.flg")
            self.assertEqual((data, origin), (b"PATCHED", "loose"))

    def test_reject_truncated_and_ambiguous_archive(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / "Flds"
            folder.mkdir()
            (folder / "Flds.pak").write_bytes(b"123456")
            (folder / "Flds.idx").write_bytes(
                struct.pack("<I", 2) + index_entry("0001.flg", 0, 2)
            )
            with self.assertRaisesRegex(native.NativePatchError, "Truncated"):
                native.read_archive_member(Path(temporary), "Flds", "0001.flg")
            (folder / "Flds.idx").write_bytes(
                struct.pack("<I", 2)
                + index_entry("0001.flg", 0, 2)
                + index_entry("0001.FLG", 3, 5)
            )
            with self.assertRaisesRegex(native.NativePatchError, "duplicate"):
                native.read_archive_member(Path(temporary), "Flds", "0001.flg")

    def test_reject_invalid_offsets(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / "Flds"
            folder.mkdir()
            (folder / "Flds.pak").write_bytes(b"ABC")
            (folder / "Flds.idx").write_bytes(
                struct.pack("<I", 1) + index_entry("0001.flg", 0, 3)
            )
            with self.assertRaisesRegex(native.NativePatchError, "Invalid offsets"):
                native.read_archive_member(Path(temporary), "Flds", "0001.flg")


class ReplacementTests(unittest.TestCase):
    def test_single_inverted_record_with_null_padding(self):
        source = native.invert("/m0[발라]/m1/n대장, 칼리프측으로부터 사람들이 왔습니다.\0".encode("cp949"))
        replacement = native.opening_replacements()[0]
        self.assertEqual(replacement[0], source)
        before = b"HEADER" + source + b"TRAILER"
        after, report = native.apply_exact_replacements(before, [replacement])
        self.assertEqual(len(before), len(after))
        self.assertEqual(len(report), 1)
        self.assertNotIn(source, after)
        self.assertIn(native.invert(b"Captain, the Caliph sent visitors."), after)

    def test_all_opening_mappings_are_fixed_width(self):
        entries = native.opening_replacements()
        self.assertEqual(len(entries), len(native.OPENING_STORY_MAP))
        self.assertEqual(len({label for _, _, label in entries}), len(entries))
        for source, target, label in entries:
            with self.subTest(label=label):
                self.assertEqual(len(source), len(target))
                self.assertNotEqual(source, target)

    def test_engine_research_patterns_are_fixed_width(self):
        entries = native.engine_replacements()
        self.assertEqual(len(entries), 5)
        for source, target, label in entries:
            with self.subTest(label=label):
                self.assertEqual(len(source), len(target))

    def test_window_title_replacement_leaves_registry_key_untouched(self):
        reg_key = b"SOFTWARE\\Softmax\\" + "창세기전3".encode("cp949") + b"\0"
        title = b"\0" + "창세기전3".encode("cp949") + b"\0\0\0G3MainWnd\0"
        sample = b"PFX" + reg_key + b"MID" + title + b"SFX"
        after, report = native.apply_exact_replacements(sample, [native.window_title_replacement()])
        self.assertEqual(len(after), len(sample))
        self.assertEqual(len(report), 1)
        self.assertIn(reg_key, after)
        self.assertIn(b"\0Genesis 3\0\0\0G3MainWnd\0", after)
        self.assertNotIn(title, after)

    def test_alpha_ui_replacements_null_delimited_and_multi_occurrence(self):
        title = b"\0" + "창세기전3".encode("cp949") + b"\0\0\0G3MainWnd\0"
        reg_key = b"SOFTWARE\\Softmax\\" + "창세기전3".encode("cp949") + b"\0"
        menu_battle = b"\0" + "전투 시스템 메뉴".encode("cp949") + b"\0"
        menu_shivan = "시반 슈미터".encode("cp949") + b"\0"
        menu_qload = "퀵 로드".encode("cp949") + b"\0"
        menu_date = "%d년      일".encode("cp949") + b"\0"
        sample = reg_key + title + menu_battle + menu_shivan + menu_shivan + menu_qload + menu_date
        after, report = native.apply_alpha_ui_replacements(sample)
        self.assertEqual(len(after), len(sample))
        self.assertIn(reg_key, after)
        self.assertIn(b"\0Genesis 3\0\0\0G3MainWnd\0", after)
        self.assertIn(b"\0Battle Menu\0", after)
        self.assertEqual(after.count(b"\0Shivan\0"), 2)
        self.assertIn(b"\0Q.Load\0", after)
        self.assertIn(b"\0%dY        D\0", after)
        self.assertNotIn(b"Q.Load".replace(b"Load", b"Loa"), after.replace(b"Q.Load", b""))
        self.assertEqual(len(report), 6)  # title + Battle Menu + 2x Shivan + Q.Load + Timeline date
        with self.assertRaisesRegex(native.NativePatchError, "Window title"):
            native.apply_alpha_ui_replacements(b"\0no title here\0")

    def test_alpha_pe_enhancements_skips_non_pe_and_patches_synthetic_pe(self):
        unchanged, report = native.apply_alpha_pe_enhancements(b"small-non-pe")
        self.assertEqual(unchanged, b"small-non-pe")
        self.assertEqual(report, [])

        buf = bytearray(0x136000)
        buf[:2] = b"MZ"
        orig_push = b"\x68\x18\xba\x11\x10"
        for site in native.FULL_WINDOW_TITLE_PUSH_SITES:
            buf[site : site + 5] = orig_push
        for reloc_off, reloc_val in native.FULL_WINDOW_TITLE_RELOCS:
            buf[reloc_off : reloc_off + 2] = struct.pack("<H", reloc_val)
        for site in native.SET_TEXT_COLOR_CALL_SITES:
            buf[site : site + 6] = native.SET_TEXT_COLOR_CALL_ORIG
        for reloc_off, reloc_val in native.SET_TEXT_COLOR_RELOCS:
            buf[reloc_off : reloc_off + 2] = struct.pack("<H", reloc_val)
        for site, orig, _, reloc_off, reloc_val in native.SET_TEXT_COLOR_REG_SITES:
            buf[site : site + 6] = orig
            buf[reloc_off : reloc_off + 2] = struct.pack("<H", reloc_val)
        for site, orig, _ in native.STATUS_NAME_CALL_SITES:
            buf[site : site + 6] = orig
        for site, orig in native.CHAR_SAV_REFRESH_CALL_SITES:
            buf[site : site + 5] = orig
        buf[native.DEBUG_WIN_HOTKEY_CALL_SITE : native.DEBUG_WIN_HOTKEY_CALL_SITE + 6] = (
            native.DEBUG_WIN_HOTKEY_CALL_ORIG
        )

        after, report = native.apply_alpha_pe_enhancements(bytes(buf))
        self.assertEqual(len(after), len(buf))
        self.assertEqual(len(report), 20)
        self.assertEqual(
            after[native.DEBUG_WIN_HOTKEY_CALL_SITE : native.DEBUG_WIN_HOTKEY_CALL_SITE + 6],
            native.DEBUG_WIN_HOTKEY_CALL_ORIG,
        )
        self.assertEqual(
            after[native.DEBUG_WIN_HOTKEY_STUB_RAW : native.DEBUG_WIN_HOTKEY_STUB_RAW + 45],
            b"\x00" * 45,
        )
        self.assertEqual(
            after[native.FULL_WINDOW_TITLE_RAW : native.FULL_WINDOW_TITLE_RAW + 31],
            b"The War of Genesis III: Part 1\0",
        )
        self.assertEqual(after[0x715D : 0x715D + 5], b"\x68\x00\xac\x11\x10")
        self.assertEqual(after[0x85B2 : 0x85B2 + 5], b"\x68\x00\xac\x11\x10")
        self.assertEqual(
            after[native.SET_TEXT_COLOR_STUB_RAW : native.SET_TEXT_COLOR_STUB_RAW + 27],
            native.SET_TEXT_COLOR_STUB,
        )
        self.assertEqual(after[0x19500 : 0x19506], bytes.fromhex("e8 7b 96 0e 00 90"))
        self.assertEqual(after[0x1959D : 0x195A3], bytes.fromhex("e8 de 95 0e 00 90"))
        self.assertEqual(after[0x1238CE : 0x1238D0], b"\x00\x00")
        self.assertEqual(after[0x1238E2 : 0x1238E4], b"\x00\x00")
        for site, _, repl, reloc_off, reloc_val in native.SET_TEXT_COLOR_REG_SITES:
            self.assertEqual(after[site : site + 6], repl)
            self.assertEqual(after[reloc_off : reloc_off + 2], struct.pack("<H", reloc_val))
        self.assertEqual(
            after[native.STATUS_NAME_FALLBACK_STUB_RAW : native.STATUS_NAME_FALLBACK_STUB_RAW + 26],
            native.STATUS_NAME_FALLBACK_STUB,
        )
        self.assertEqual(after[0x918E3 : 0x918E9], bytes.fromhex("e8 bd 12 07 00 90"))
        self.assertEqual(after[0xBB76D : 0xBB773], bytes.fromhex("e8 2e 74 04 00 90"))
        self.assertEqual(after[0xCBA40 : 0xCBA46], bytes.fromhex("e8 5b 71 03 00 90"))
        self.assertEqual(
            after[native.CHAR_SAV_REFRESH_STUB_RAW : native.CHAR_SAV_REFRESH_STUB_RAW + 233],
            native.CHAR_SAV_REFRESH_STUB,
        )
        self.assertEqual(after[0x34134 : 0x34139], bytes.fromhex("e8 87 ea 0c 00"))
        self.assertEqual(after[0x9F07D : 0x9F082], bytes.fromhex("e8 3e 3b 06 00"))
        self.assertEqual(after[0xAD774 : 0xAD779], bytes.fromhex("e8 47 54 05 00"))
        self.assertEqual(after[0xB4B42 : 0xB4B47], bytes.fromhex("e8 79 e0 04 00"))

        after_dbg, report_dbg = native.apply_alpha_pe_enhancements(bytes(buf), debug_win_hotkey=True)
        self.assertEqual(len(report_dbg), 22)
        self.assertEqual(
            after_dbg[native.DEBUG_WIN_HOTKEY_STUB_RAW : native.DEBUG_WIN_HOTKEY_STUB_RAW + 45],
            native.DEBUG_WIN_HOTKEY_STUB,
        )
        self.assertEqual(after_dbg[0x31383 : 0x31389], bytes.fromhex("e8 28 19 0d 00 90"))

        bad = bytearray(buf)
        bad[0x19500] ^= 0xFF
        with self.assertRaisesRegex(native.NativePatchError, "SetTextColor call bytes"):
            native.apply_alpha_pe_enhancements(bytes(bad))

        bad_reg = bytearray(buf)
        bad_reg[0x1938A] ^= 0xFF
        with self.assertRaisesRegex(native.NativePatchError, "SetTextColor reg load bytes"):
            native.apply_alpha_pe_enhancements(bytes(bad_reg))

        bad_status = bytearray(buf)
        bad_status[0xBB76D] ^= 0xFF
        with self.assertRaisesRegex(native.NativePatchError, "Unexpected status name bytes"):
            native.apply_alpha_pe_enhancements(bytes(bad_status))

        bad_sav = bytearray(buf)
        bad_sav[0xAD774] ^= 0xFF
        with self.assertRaisesRegex(native.NativePatchError, "Unexpected save character load call bytes"):
            native.apply_alpha_pe_enhancements(bytes(bad_sav))

        bad_dbg = bytearray(buf)
        bad_dbg[0x31383] ^= 0xFF
        with self.assertRaisesRegex(native.NativePatchError, "Unexpected battle cheat buffer load bytes"):
            native.apply_alpha_pe_enhancements(bytes(bad_dbg), debug_win_hotkey=True)

    def test_reject_missing_duplicate_overlong_and_overlap(self):
        with self.assertRaisesRegex(native.NativePatchError, "not found"):
            native.apply_exact_replacements(b"AAAA", [(b"ZZ", b"YY", "absent")])
        with self.assertRaisesRegex(native.NativePatchError, "multiple matches"):
            native.apply_exact_replacements(b"ABAB", [(b"AB", b"CD", "repeat")])
        with self.assertRaisesRegex(native.NativePatchError, "length"):
            native.apply_exact_replacements(b"AAAA", [(b"AA", b"XYZ", "long")])
        with self.assertRaisesRegex(native.NativePatchError, "Overlapping"):
            native.apply_exact_replacements(
                b"ABCDEFG", [(b"ABC", b"123", "first"), (b"BCD", b"456", "second")]
            )


class BuildSafetyTests(unittest.TestCase):
    def test_archive_variant_is_alternative_and_does_not_edit_original_pak(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            game = root / "game"
            folder = game / "Flds"
            folder.mkdir(parents=True)
            (game / "alpha.dll").write_bytes(b"synthetic-engine")
            source, target, label = native.opening_replacements()[0]
            (folder / "Flds.idx").write_bytes(
                struct.pack("<I", 1) + index_entry("0001.flg", 0, len(source) - 1)
            )
            (folder / "Flds.pak").write_bytes(source)
            with patch.object(native, "verify_alpha", return_value=b"synthetic-engine"), \
                 patch.object(native, "expected_member_digest", return_value=native.digest(source)), \
                 patch.object(native, "opening_replacements", return_value=[(source, target, label)]):
                report = native.build(game, root / "output", archive_variant=True)
            self.assertEqual(len(report["generated_files"]), 3)
            from native_pak import parse_archive
            index = (root / "output" / "archive-variant" / "Flds" / "Flds.idx").read_bytes()
            archive = (root / "output" / "archive-variant" / "Flds" / "Flds.pak").read_bytes()
            self.assertEqual(parse_archive(index, archive), [("0001.flg", target)])
            self.assertEqual((folder / "Flds.pak").read_bytes(), source)

    def test_reject_output_inside_game_and_wrong_engine(self):
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary) / "game"
            game.mkdir()
            (game / "alpha.dll").write_bytes(b"wrong-engine")
            with self.assertRaisesRegex(native.NativePatchError, "outside"):
                native.build(game, game / "native")
            with self.assertRaisesRegex(native.NativePatchError, "hash"):
                native.build(game, Path(temporary) / "output")
            self.assertFalse((Path(temporary) / "output").exists())

    def test_build_synthetic_member_without_modifying_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            game = root / "game"
            folder = game / "Flds"
            folder.mkdir(parents=True)
            (game / "alpha.dll").write_bytes(b"synthetic-alpha")
            entry = native.opening_replacements()[0]
            original = b"PFX" + entry[0] + b"SFX"
            (folder / "Flds.idx").write_bytes(
                struct.pack("<I", 1) + index_entry("0001.flg", 0, len(original) - 1)
            )
            (folder / "Flds.pak").write_bytes(original)
            output = root / "native-output"
            with patch.object(native, "verify_alpha", return_value=b"synthetic-alpha"), \
                 patch.object(native, "expected_member_digest", return_value=native.digest(original)), \
                 patch.object(native, "opening_replacements", return_value=[entry]):
                report = native.build(game, output)
            result = (output / "Flds" / "0001.flg").read_bytes()
            self.assertEqual(result, b"PFX" + entry[1] + b"SFX")
            self.assertEqual((folder / "Flds.pak").read_bytes(), original)
            self.assertEqual(report["generated_files"][0]["replacement_count"], 1)
            self.assertFalse(report["gameplay_tested"])
            with self.assertRaisesRegex(native.NativePatchError, "overwrite"):
                native.build(game, output)


if __name__ == "__main__":
    unittest.main()
