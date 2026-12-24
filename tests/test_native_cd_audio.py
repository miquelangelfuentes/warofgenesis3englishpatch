"""Offline, synthetic CD-DA preparation and reversible staging regression tests."""
from __future__ import annotations

import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import native_cd_audio as cdda


def fake_x86_dll(path: Path, *, x64=False) -> None:
    blob = bytearray(1024)
    blob[:2] = b"MZ"
    struct.pack_into("<I", blob, 0x3C, 0x80)
    blob[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", blob, 0x84, 0x8664 if x64 else 0x014c)
    struct.pack_into("<H", blob, 0x96, 0x2102)
    struct.pack_into("<H", blob, 0x98, 0x20B if x64 else 0x10B)
    path.write_bytes(blob)


def make_wav(path: Path, *, byte=4):
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(44100)
        out.writeframes(bytes([byte]) * 4096)


class CDAudioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.game = self.root / "test-game"
        self.game.mkdir()
        (self.game / "G3Launch.exe").write_bytes(b"synthetic fake game")
        self.alpha = b"synthetic alpha"
        (self.game / "alpha.dll").write_bytes(self.alpha)
        self.tracks = self.root / "ripped"
        self.tracks.mkdir()
        make_wav(self.tracks / "Track02.wav")
        make_wav(self.tracks / "Track03.wav", byte=9)
        self.wrapper = self.root / "winmm.dll"
        fake_x86_dll(self.wrapper)
        self.state = self.root / "cdda-state"

    def install(self):
        with patch.object(cdda, "OFFICIAL_DLL", cdda.sha256(self.game / "alpha.dll")):
            return cdda.install(self.game, self.tracks, self.wrapper, self.state)

    def test_x86_wrapper_and_audio_track_inspection(self):
        result = cdda.verify_pe32_winmm(self.wrapper)
        self.assertEqual(result["architecture"], "x86 PE32 DLL")
        records = cdda.scan_tracks(self.tracks)
        self.assertEqual([x["number"] for x in records], [2, 3])
        self.assertTrue(records[0]["sha256"])
        fake_x86_dll(self.wrapper, x64=True)
        with self.assertRaisesRegex(cdda.CDAudioError, "x86"):
            cdda.verify_pe32_winmm(self.wrapper)

    def test_install_verify_uninstall_leaves_original_game(self):
        original = {n: cdda.sha256(self.game / n) for n in ("G3Launch.exe", "alpha.dll")}
        result = self.install()
        self.assertEqual(result["status"], "audio-stage-verified")
        self.assertEqual(result["tracks"], 2)
        self.assertEqual(result["files_verified"], 3)
        self.assertFalse(result["audio_playback_in_game_confirmed"])
        self.assertTrue((self.game / "winmm.dll").is_file())
        self.assertTrue((self.game / "Music" / "Track02.wav").is_file())
        self.assertEqual(cdda.verify(self.game, self.state)["tracks"], 2)
        done = cdda.uninstall(self.game, self.state)
        self.assertEqual(done["files_removed"], 3)
        self.assertFalse(self.state.exists())
        self.assertFalse((self.game / "winmm.dll").exists())
        self.assertFalse((self.game / "Music").exists())
        self.assertEqual(original, {n: cdda.sha256(self.game / n) for n in original})

    def test_reject_existing_winmm_before_mutation(self):
        (self.game / "winmm.dll").write_bytes(b"important user library")
        with self.assertRaisesRegex(cdda.CDAudioError, "conflicts"):
            self.install()
        self.assertFalse(self.state.exists())
        self.assertEqual((self.game / "winmm.dll").read_bytes(), b"important user library")

    def test_reject_existing_track_even_with_different_extension(self):
        (self.game / "Music").mkdir()
        (self.game / "Music" / "Track02.mp3").write_bytes(b"ID3" + b"user track")
        with self.assertRaisesRegex(cdda.CDAudioError, "overlap"):
            self.install()
        self.assertFalse(self.state.exists())

    def test_refuse_uninstall_modified_audio(self):
        self.install()
        (self.game / "Music" / "Track02.wav").write_bytes(b"edited by user")
        with self.assertRaisesRegex(cdda.CDAudioError, "edited"):
            cdda.uninstall(self.game, self.state)
        self.assertTrue(self.state.exists())
        self.assertTrue((self.game / "winmm.dll").exists())

    def test_recover_interrupted_install_and_uninstall(self):
        self.install()
        manifest = self.state / "manifest.json"
        state = json.loads(manifest.read_text(encoding="utf-8"))
        state["phase"] = "installing"
        manifest.write_text(json.dumps(state), encoding="utf-8")
        (self.game / "Music" / "Track03.wav").unlink()
        done = cdda.uninstall(self.game, self.state)
        self.assertEqual(done["status"], "audio-stage-uninstalled")
        self.assertFalse(self.state.exists())

    def test_state_cannot_be_game_or_ancestor_and_extra_state_is_preserved(self):
        self.install()
        for folder in (self.game, self.root, self.game / "nested"):
            with self.subTest(state=str(folder)):
                with self.assertRaises(cdda.CDAudioError):
                    cdda.uninstall(self.game, folder)
        (self.state / "unrelated.txt").write_text("do not delete")
        with self.assertRaisesRegex(cdda.CDAudioError, "Unexpected"):
            cdda.uninstall(self.game, self.state)
        self.assertTrue((self.state / "unrelated.txt").is_file())
        (self.state / "unrelated.txt").unlink()
        cdda.uninstall(self.game, self.state)

    def test_invalid_audio_magic_and_duplicate_track_numbers(self):
        (self.tracks / "Track02.wav").write_bytes(b"NOT_RIFF" * 128)
        with self.assertRaisesRegex(cdda.CDAudioError, "magic"):
            cdda.scan_tracks(self.tracks)
        make_wav(self.tracks / "Track02.wav")
        (self.tracks / "Track02.flac").write_bytes(b"fLaC" + b"\0" * 60)
        with self.assertRaisesRegex(cdda.CDAudioError, "duplicate"):
            cdda.scan_tracks(self.tracks)

    def test_cue_raw_mixed_mode_extraction(self):
        disc = self.root / "original.bin"
        disc.write_bytes(b"D" * (3 * 2352) + b"A" * (3 * 2352) + b"B" * (2 * 2352))
        cue = self.root / "original.cue"
        cue.write_text(
            'FILE "original.bin" BINARY\n'
            '  TRACK 01 MODE1/2352\n'
            '    INDEX 01 00:00:00\n'
            '  TRACK 02 AUDIO\n'
            '    INDEX 01 00:00:03\n'
            '  TRACK 03 AUDIO\n'
            '    INDEX 01 00:00:06\n',
            encoding="utf-8",
        )
        plan = cdda.cue_plan(cue)
        self.assertEqual([p["pcm_bytes"] for p in plan], [3*2352, 2*2352])
        extracted = self.root / "extracted-private"
        result = cdda.extract_cue(cue, extracted)
        self.assertEqual(result["tracks"], 2)
        with wave.open(str(extracted / "Track02.wav"), "rb") as inp:
            self.assertEqual(inp.getframerate(), 44100)
            self.assertEqual(inp.getnchannels(), 2)
            self.assertEqual(inp.getnframes(), 3 * 2352 // 4)
            self.assertEqual(inp.readframes(1), b"AAAA")
        with wave.open(str(extracted / "Track03.wav"), "rb") as inp:
            self.assertEqual(inp.readframes(1), b"BBBB")
        self.assertEqual(len(cdda.scan_tracks(extracted)), 2)
        with self.assertRaisesRegex(cdda.CDAudioError, "overwrite"):
            cdda.extract_cue(cue, extracted)

    def test_cue_with_one_file_per_track(self):
        (self.root / "data.bin").write_bytes(b"D" * 2352)
        (self.root / "audio02.bin").write_bytes(b"A" * 2352)
        (self.root / "audio03.bin").write_bytes(b"B" * 2352)
        cue = self.root / "split.cue"
        cue.write_text(
            'FILE "data.bin" BINARY\n'
            ' TRACK 01 MODE1/2352\n  INDEX 01 00:00:00\n'
            'FILE "audio02.bin" BINARY\n'
            ' TRACK 02 AUDIO\n  INDEX 01 00:00:00\n'
            'FILE "audio03.bin" BINARY\n'
            ' TRACK 03 AUDIO\n  INDEX 01 00:00:00\n',
            encoding="utf-8",
        )
        self.assertEqual([p["pcm_bytes"] for p in cdda.cue_plan(cue)], [2352, 2352])

    def test_cue_rejects_path_traversal_and_invalid_size(self):
        cue = self.root / "bad.cue"
        cue.write_text(
            'FILE "../outside.bin" BINARY\n'
            ' TRACK 02 AUDIO\n  INDEX 01 00:00:00\n',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(cdda.CDAudioError, "Unsafe"):
            cdda.cue_plan(cue)
        (self.root / "bad.bin").write_bytes(b"NOT A SECTOR")
        cue.write_text(
            'FILE "bad.bin" BINARY\n'
            ' TRACK 02 AUDIO\n  INDEX 01 00:00:00\n',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(cdda.CDAudioError, "2352"):
            cdda.cue_plan(cue)

    def test_merge_discs_and_unified_tracks_ini_lifecycle(self):
        disc_dirs = {}
        counts = {0: 4, 1: 7, 2: 7, 3: 7}
        expected_hashes = {}
        for d, last in counts.items():
            folder = self.root / f"disc{d}"
            folder.mkdir()
            disc_dirs[d] = folder
            for num in range(2, last + 1):
                p = folder / f"Track{num:02}.wav"
                make_wav(p, byte=(d * 16 + num) & 0xFF)
                expected_hashes[(d, num)] = cdda.sha256(p)

        merged = self.root / "merged"
        result = cdda.merge_discs(disc_dirs, merged)
        self.assertEqual(result["status"], "merged")
        self.assertEqual(result["tracks"], 13)
        self.assertEqual(result["bgm_ids"], list(cdda.UNIFIED_TRACK_ORDER))
        for out_num, src_disc, src_num, _ in cdda.UNIFIED_DISC_MAP:
            out_path = merged / f"Track{out_num:02}.wav"
            self.assertTrue(out_path.is_file())
            self.assertEqual(cdda.sha256(out_path), expected_hashes[(src_disc, src_num)])

        orig_tracks_ini = b"-1\r\n15 29 -1\r\n6 7 12 13 14 -1\r\n"
        (self.game / "Tracks.ini").write_bytes(orig_tracks_ini)
        with patch.object(cdda, "OFFICIAL_DLL", cdda.sha256(self.game / "alpha.dll")):
            installed = cdda.install(
                self.game, merged, self.wrapper, self.state, unified_tracks_ini=True
            )
        self.assertEqual(installed["status"], "audio-stage-verified")
        self.assertEqual(installed["tracks"], 13)
        self.assertEqual(installed["files_verified"], 14)
        self.assertTrue(installed["unified_tracks_ini"])
        self.assertEqual((self.game / "Tracks.ini").read_bytes(), cdda.UNIFIED_TRACKS_INI_CONTENT)

        # Editing Tracks.ini blocks uninstall
        (self.game / "Tracks.ini").write_bytes(b"edited by user")
        with self.assertRaisesRegex(cdda.CDAudioError, "Tracks.ini"):
            cdda.uninstall(self.game, self.state)

        # Restoring lets uninstall revert Tracks.ini cleanly
        (self.game / "Tracks.ini").write_bytes(cdda.UNIFIED_TRACKS_INI_CONTENT)
        done = cdda.uninstall(self.game, self.state)
        self.assertEqual(done["status"], "audio-stage-uninstalled")
        self.assertEqual((self.game / "Tracks.ini").read_bytes(), orig_tracks_ini)
        self.assertFalse(self.state.exists())

    def test_unified_tracks_ini_rejects_incomplete_track_set(self):
        (self.game / "Tracks.ini").write_bytes(b"-1\r\n")
        with patch.object(cdda, "OFFICIAL_DLL", cdda.sha256(self.game / "alpha.dll")):
            with self.assertRaisesRegex(cdda.CDAudioError, "Track02 through Track14"):
                cdda.install(
                    self.game, self.tracks, self.wrapper, self.state, unified_tracks_ini=True
                )
        self.assertFalse(self.state.exists())


if __name__ == "__main__":
    unittest.main()
