"""Synthetic four-disc CD audio selector tests: no proprietary media."""
from __future__ import annotations

from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import native_cd_audio as audio
import native_audio_switch as switch


def fake_x86_winmm(path):
    data = bytearray(1024)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3c, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", data, 0x84, 0x14C)
    struct.pack_into("<H", data, 0x96, 0x2102)
    struct.pack_into("<H", data, 0x98, 0x10B)
    path.write_bytes(data)


def wav(path, byte):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(bytes([byte]) * 4096)


class AudioSwitcherTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        root = Path(t.name)
        self.game = root / "Genesis3part1_NativeTest"
        self.game.mkdir()
        (self.game / "G3Launch.exe").write_bytes(b"test executable")
        (self.game / "alpha.dll").write_bytes(b"test engine")
        self.state = root / "state"
        self.wrapper = root / "winmm.dll"
        fake_x86_winmm(self.wrapper)
        self.template = str(root / "private-Disc{disc}")
        self.folders = []
        for disc in switch.DISC_IDS:
            folder = switch.directory_for(self.template, disc)
            folder.mkdir()
            for number in (2, 3, 4) if disc == 0 else (2, 3, 4, 5, 6, 7):
                wav(folder / f"Track{number:02}.wav", disc + 1)
            self.folders.append(folder)
        self.hash_patch = patch.object(audio, "OFFICIAL_DLL", audio.sha256(self.game / "alpha.dll"))
        self.hash_patch.start()
        self.addCleanup(self.hash_patch.stop)

    def use(self, disc, apply=True):
        return switch.select(self.game, self.state, self.wrapper, self.template, disc, apply)

    def test_all_four_original_sets_and_no_modification_in_plan_mode(self):
        report = self.use(1, apply=False)
        self.assertIsNone(report["current_disc"])
        self.assertEqual(report["target_tracks"], 6)
        self.assertFalse(self.state.exists())
        self.assertFalse((self.game / "winmm.dll").exists())
        sources = switch.inspect_sources(self.template)
        self.assertEqual([len(sources[i]) for i in switch.DISC_IDS], [3, 6, 6, 6])

    def test_select_all_discs_and_repeat_existing(self):
        initial = self.use(1)
        self.assertEqual(initial["status"], "selection-verified")
        self.assertEqual(initial["installed_file_hashes_verified"], 7)
        self.assertEqual(switch.identify_current(audio.read_state(self.game, self.state),
                                                 switch.inspect_sources(self.template)), 1)
        for target, count in [(2, 7), (3, 7), (0, 4), (1, 7)]:
            changed = self.use(target)
            self.assertEqual(changed["installed_file_hashes_verified"], count)
            self.assertEqual(audio.verify(self.game, self.state)["files_verified"], count)
            self.assertFalse(changed["automatic_mid-game_track_switching"])
        same = self.use(1)
        self.assertEqual(same["status"], "already-selected-verified")
        self.assertFalse((self.game / "Music" / "Track08.wav").exists())

    def test_current_staged_audio_tampering_prevents_changes(self):
        self.use(1)
        (self.game / "Music" / "Track02.wav").write_bytes(b"user edited")
        with self.assertRaisesRegex(audio.CDAudioError, "corrupted"):
            self.use(2)
        self.assertTrue(self.state.exists())
        self.assertEqual((self.game / "Music" / "Track02.wav").read_bytes(), b"user edited")

    def test_unjournaled_wrapper_blocks_changes(self):
        (self.game / "winmm.dll").write_bytes(b"someone else's wrapper")
        with self.assertRaisesRegex(switch.MusicSwitchError, "Unjournaled"):
            self.use(1)
        self.assertEqual((self.game / "winmm.dll").read_bytes(), b"someone else's wrapper")

    def test_missing_one_of_four_original_sources_fails_closed(self):
        for p in self.folders[2].iterdir():
            p.unlink()
        self.folders[2].rmdir()
        with self.assertRaisesRegex(switch.MusicSwitchError, "missing"):
            self.use(1)
        self.assertFalse(self.state.exists())

    def test_reject_ambiguous_current_source(self):
        self.use(1)
        for p in self.folders[3].glob("Track*.wav"):
            p.write_bytes((self.folders[1] / p.name).read_bytes())
        with self.assertRaisesRegex(switch.MusicSwitchError, "uniquely match"):
            self.use(2)
        self.assertEqual(audio.verify(self.game, self.state)["tracks"], 6)

    def test_game_running_prevents_apply_but_not_plan(self):
        self.use(1)
        with patch.object(switch, "running_game_windows", return_value=True):
            self.assertEqual(self.use(2, apply=False)["status"], "selection-planned")
            with self.assertRaisesRegex(switch.MusicSwitchError, "running"):
                self.use(2)
        self.assertEqual(audio.verify(self.game, self.state)["tracks"], 6)

    def test_failed_switch_rolls_back_verified_prior_disc(self):
        self.use(1)
        original = audio.sha256(self.game / "Music" / "Track02.wav")
        genuine_install = audio.install
        def fail_on_new(game, tracks, wrapper, state):
            if Path(tracks) == self.folders[2]:
                raise audio.CDAudioError("synthetic disk error")
            return genuine_install(game, tracks, wrapper, state)
        with patch.object(audio, "install", side_effect=fail_on_new):
            with self.assertRaisesRegex(switch.MusicSwitchError, "restored and verified"):
                self.use(2)
        self.assertEqual(audio.sha256(self.game / "Music" / "Track02.wav"), original)
        self.assertEqual(self.use(1)["status"], "already-selected-verified")

    def test_invalid_template_rejected(self):
        with self.assertRaisesRegex(switch.MusicSwitchError, "token"):
            switch.directory_for("C:/folder", 1)
        with self.assertRaisesRegex(switch.MusicSwitchError, "token"):
            switch.directory_for("{disc}/{disc}", 1)


if __name__ == "__main__":
    unittest.main()
