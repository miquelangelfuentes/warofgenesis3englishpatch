"""Synthetic tests for static v26 resource compilers (Dats, Flds, Chars, Chps)."""
from __future__ import annotations

from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_native_patch as native
import native_v26_resources as v26


def make_dat(names: list[str], rec_size: int = 32) -> bytes:
    buf = bytearray()
    buf += len(names).to_bytes(2, "little")
    for name in names:
        raw = native.invert(name.encode("cp949"))
        buf += raw + b"\xFF" * (30 - len(raw))
        buf += b"\x00" * (rec_size - 30)
    buf += struct.pack("<H", v26.dat_checksum(bytes(buf)))
    return bytes(buf)


def make_clg(labels: list[str]) -> bytes:
    encoded = [native.invert(label.encode("cp949")) + b"\xFF" for label in labels]
    body = bytearray()
    offsets: list[int] = []
    for item in encoded:
        offsets.append(len(body))
        body += item
    header = struct.pack("<HH", len(offsets), len(body))
    for off in offsets:
        header += struct.pack("<H", off)
    return header + bytes(body)


def make_chr(korean_full: str, english_internal: str, korean_short: str) -> bytes:
    kf = native.invert(korean_full.encode("cp949"))
    ef = native.invert(english_internal.encode("ascii"))
    ks = native.invert(korean_short.encode("cp949"))
    rec = bytearray(
        kf + b"\xFF" * (24 - len(kf))
        + ef + b"\xFF" * (24 - len(ef))
        + ks + b"\xFF" * (10 - len(ks))
        + b"\x00" * (175 - 58)
    )
    assert len(rec) == 175
    struct.pack_into("<H", rec, 173, v26.dat_checksum(bytes(rec[:173])))
    return bytes(rec)


class NativeV26ResourcesTests(unittest.TestCase):
    def test_dat_tables_translate_and_recompute_checksum(self):
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary)
            dats = game / "Dats"
            dats.mkdir()
            (dats / "Item.dat").write_bytes(make_dat(["단검"]))
            (dats / "Job.dat").write_bytes(make_dat(["슈미터"]))
            (dats / "Abi.dat").write_bytes(make_dat(["세검 장비"]))
            (dats / "Attack.dat").write_bytes(make_dat(["칼공격"]))

            results = v26.compile_dat_tables(game)
            self.assertEqual([r[0] for r in results], [
                "Dats/Item.dat", "Dats/Job.dat", "Dats/Abi.dat", "Dats/Attack.dat",
            ])
            for rel, updated, _, changes, origin in results:
                self.assertEqual(origin, "loose")
                self.assertEqual(len(changes), 1)
                stored = struct.unpack_from("<H", updated, len(updated) - 2)[0]
                self.assertEqual(stored, v26.dat_checksum(updated[:-2]))
                self.assertNotEqual(updated, (game / rel).read_bytes())

            item_out = dict((r[0], r[1]) for r in results)["Dats/Item.dat"]
            self.assertIn(native.invert(b"Dagger"), item_out)
            atk_out = dict((r[0], r[1]) for r in results)["Dats/Attack.dat"]
            self.assertIn(native.invert(b"Sword Attack"), atk_out)

            # Corrupted incoming checksum must fail closed.
            bad = bytearray((dats / "Item.dat").read_bytes())
            bad[-1] ^= 0x01
            (dats / "Item.dat").write_bytes(bytes(bad))
            with self.assertRaisesRegex(native.NativePatchError, "Checksum mismatch"):
                v26.compile_dat_tables(game)

    def test_field_story_translates_and_rejects_missing_record(self):
        sample_row = ("/m0[발라]/m1/n테스트", "/m0Vala/m1/nTest", "Field test 01")
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary)
            flds = game / "Flds"
            flds.mkdir()
            (flds / "0001.flg").write_bytes(b"ignored-opening")
            orig = native.invert(sample_row[0].encode("cp949") + b"\0")
            (flds / "0002.flg").write_bytes(b"HEAD" + orig + b"TAIL")
            with patch("catalogue_loader.load_group", return_value=[sample_row]):
                results = v26.compile_field_story(game)
            self.assertEqual(len(results), 1)
            rel, updated, _, changes, _ = results[0]
            self.assertEqual(rel, "Flds/0002.flg")
            self.assertEqual(len(changes), 1)
            self.assertEqual(len(updated), len(b"HEAD" + orig + b"TAIL"))
            self.assertIn(native.invert(b"/m0Vala/m1/nTest\0"), updated)

            (flds / "0002.flg").write_bytes(b"empty")
            with patch("catalogue_loader.load_group", return_value=[sample_row]):
                with self.assertRaisesRegex(native.NativePatchError, "No loose Flds"):
                    v26.compile_field_story(game)

    def test_characters_translate_full_and_short_with_overrides(self):
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary)
            chars = game / "Chars"
            chars.mkdir()
            (chars / "0000.chr").write_bytes(make_chr("살라딘", "Salad", "살라딘"))
            (chars / "0001.chr").write_bytes(make_chr("발라 디 에빌 아이", "BalaEye", "발라"))
            (chars / "0002.chr").write_bytes(make_chr("플랑드르 백작", "Earl Flandre", "플랑드르"))
            (chars / "0003.chr").write_bytes(make_chr("사피 알 딘", "Ssi Al Din", "사피 알 딘"))
            results = v26.compile_characters(game)
            by_path = {r[0]: r[1] for r in results}
            self.assertIn(native.invert(b"Saladin") + b"\xFF" * (24 - 7), by_path["Chars/0000.chr"][:24])
            self.assertIn(native.invert(b"Saladin") + b"\xFF" * (10 - 7), by_path["Chars/0000.chr"][48:58])
            self.assertIn(
                native.invert(b"Vala di Evilai") + b"\xFF" * (24 - len(b"Vala di Evilai")),
                by_path["Chars/0001.chr"][:24],
            )
            self.assertEqual(
                by_path["Chars/0001.chr"][24:48],
                native.invert(b"Vala di Evilai") + b"\xFF" * (24 - len(b"Vala di Evilai")),
            )
            self.assertEqual(
                by_path["Chars/0001.chr"][48:58],
                native.invert(b"Vala") + b"\xFF" * 6,
            )
            self.assertEqual(
                by_path["Chars/0002.chr"][48:58],
                native.invert(b"Earl Fland"),
            )
            self.assertEqual(
                by_path["Chars/0003.chr"][:24],
                native.invert(b"Safi al-Din") + b"\xFF" * (24 - len(b"Safi al-Din")),
            )
            self.assertEqual(
                by_path["Chars/0003.chr"][48:58],
                native.invert(b"Safi") + b"\xFF" * 6,
            )
            for data in by_path.values():
                stored = struct.unpack_from("<H", data, 173)[0]
                self.assertEqual(stored, v26.dat_checksum(data[:173]))

            # Corrupted incoming .chr checksum must fail closed.
            bad = bytearray((chars / "0000.chr").read_bytes())
            bad[174] ^= 0x01
            (chars / "0000.chr").write_bytes(bytes(bad))
            with self.assertRaisesRegex(native.NativePatchError, "Checksum mismatch"):
                v26.compile_characters(game)

    def test_chapter_maps_preserve_offsets_and_skip_overlong_entries(self):
        fake_maps = [
            ("카디스요새", "Cardis", "Map Cardis"),
            ("불사조", "Phoenix", "Map Phoenix"),  # 8 bytes > 7-byte slot
        ]
        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary)
            chps = game / "Chps"
            chps.mkdir()
            raw = make_clg(["카디스요새", "불사조"])
            (chps / "0000.clg").write_bytes(raw)
            with patch("catalogue_loader.load_group", return_value=fake_maps):
                results = v26.compile_chapter_maps(game)
            self.assertEqual(len(results), 1)
            rel, updated, _, changes, _ = results[0]
            self.assertEqual(rel, "Chps/0000.clg")
            self.assertEqual(len(updated), len(raw))
            # Header + offset table untouched
            self.assertEqual(updated[:8], raw[:8])
            self.assertEqual(len(changes), 1)
            self.assertIn(native.invert(b"Cardis"), updated)
            self.assertIn(native.invert("불사조".encode("cp949")), updated)

    def test_episode_chapters_translate_and_recompute_checksum(self):
        self.assertEqual(len(v26.EPISODE_CHAPTER_MAP), 57)
        for korean, english in v26.EPISODE_CHAPTER_MAP.items():
            with self.subTest(chapter=korean):
                encoded = english.encode("ascii")
                self.assertLessEqual(len(encoded), 21)

        episodes = [
            ["카디스 요새", "형제"],
            ["반기"],
            ["인페르노의 음모", "묵시록"],
        ]
        buf = bytearray()
        for chapters in episodes:
            buf += struct.pack("<H", len(chapters))
            for idx, title in enumerate(chapters):
                raw_name = native.invert(title.encode("cp949"))
                buf += struct.pack("<I", idx)
                buf += raw_name + b"\xFF" * (22 - len(raw_name))
                buf += b"\x00" * 8
        buf += struct.pack("<H", v26.dat_checksum(bytes(buf)))

        with tempfile.TemporaryDirectory() as temporary:
            game = Path(temporary)
            eps_dir = game / "Eps"
            eps_dir.mkdir()
            (eps_dir / "episode.eps").write_bytes(bytes(buf))
            results = v26.compile_episode_chapters(game)
            self.assertEqual(len(results), 1)
            rel, updated, _, changes, origin = results[0]
            self.assertEqual(rel, "Eps/episode.eps")
            self.assertEqual(origin, "loose")
            self.assertEqual(len(updated), len(buf))
            self.assertEqual(len(changes), 5)
            stored = struct.unpack_from("<H", updated, len(updated) - 2)[0]
            self.assertEqual(stored, v26.dat_checksum(updated[:-2]))
            for expected_en in (
                b"Cardis Fortress", b"Brothers", b"Rebellion", b"Plot of Inferno", b"Apocalypse"
            ):
                self.assertIn(native.invert(expected_en) + b"\xFF", updated)

            bad = bytearray(buf)
            bad[-1] ^= 0x01
            (eps_dir / "episode.eps").write_bytes(bytes(bad))
            with self.assertRaisesRegex(native.NativePatchError, "Checksum mismatch"):
                v26.compile_episode_chapters(game)


if __name__ == "__main__":
    unittest.main()
