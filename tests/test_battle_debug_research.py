"""Synthetic PE research and safe debug-helper unit tests; no game files."""
from __future__ import annotations

import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import inspect_battle_engine as probe
import debug_battle_keys as hotkeys
import live_disc_probe as disc


def fixture_pe() -> bytes:
    data=bytearray(0x800)
    data[:2]=b"MZ"
    struct.pack_into("<I",data,0x3C,0x80)
    data[0x80:0x84]=b"PE\0\0"
    struct.pack_into("<H",data,0x84+4,0x14C)
    struct.pack_into("<H",data,0x80+6,2)
    struct.pack_into("<H",data,0x80+20,0xE0)
    opt=0x80+24
    struct.pack_into("<H",data,opt,0x10B)
    struct.pack_into("<I",data,opt+28,0x10000000)
    sections=opt+0xE0
    def section(i,name,rva,raw,size,flags):
        at=sections+i*40
        data[at:at+8]=name.ljust(8,b"\0")
        struct.pack_into("<I",data,at+12,size)
        struct.pack_into("<I",data,at+16,size)
        struct.pack_into("<I",data,at+20,raw)
        struct.pack_into("<I",data,at+36,flags)
    section(0,b".text",0x1000,0x400,0x100,0x60000020)
    section(1,b".rdata",0x2000,0x500,0x100,0x40000040)
    data[0x510:0x515]=b"dukja"
    data[0x520:0x523]=b"igo"
    data[0x530:0x535]=b"salja"
    data[0x540:0x540+len("승리".encode("cp949"))]="승리".encode("cp949")
    data[0x410]=0x68  # PUSH imm32 reference to 'dukja' in .rdata
    struct.pack_into("<I",data,0x411,0x10002010)
    data[0x430]=0xA1  # MOV EAX, [documented logical disc index]
    struct.pack_into("<I",data,0x431,probe.DOCUMENTED_DISC_STATE_VA)
    return bytes(data)


class EngineProbeTests(unittest.TestCase):
    def test_static_pe_finds_cheat_strings_and_candidate_address_references(self):
        report=probe.inspect(fixture_pe())
        self.assertEqual(report["pe_image_base"],"0x10000000")
        dukja=report["identified_strings"]["cheat_dukja"]
        self.assertEqual(len(dukja),1)
        self.assertEqual(dukja[0]["va"],0x10002010)
        self.assertEqual(dukja[0]["candidate_references"][0]["file_offset"],0x411)
        self.assertEqual(len(report["disc_index_address_byte_references"]),1)
        self.assertIsNone(report["confirmed_victory_variable"])
        self.assertIsNone(report["confirmed_scene_advance_variable"])
        self.assertEqual(report["baseline"],"unrecognized_hash")
        self.assertEqual(report["file_sha256"],hashlib.sha256(fixture_pe()).hexdigest())

    def test_bad_pe_or_non_x86_rejected(self):
        with self.assertRaises(probe.AlphaAuditError):
            probe.inspect(b"invalid")
        modified=bytearray(fixture_pe())
        struct.pack_into("<H",modified,0x84,0x8664)
        with self.assertRaisesRegex(probe.AlphaAuditError,"x86"):
            probe.inspect(bytes(modified))

    def test_no_false_victory_flag_when_cheat_strings_absent(self):
        empty=bytearray(fixture_pe())
        empty[0x510:0x515]=b"xxxxx"
        empty[0x520:0x523]=b"xxx"
        empty[0x530:0x535]=b"xxxxx"
        report=probe.inspect(bytes(empty))
        self.assertEqual(report["identified_strings"]["cheat_dukja"],[])
        self.assertIsNone(report["confirmed_defeat_variable"])

    def test_hotkey_mapping_and_guard_only_disposable_folder(self):
        self.assertEqual(hotkeys.HOTKEY_CODES[0x78],"dukja")
        self.assertEqual(hotkeys.HOTKEY_CODES[0x77],"igo")
        self.assertEqual(hotkeys.HOTKEY_CODES[0x76],"salja")
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            game=root/"Genesis3part1_NativeTest"
            game.mkdir()
            exe=game/"G3Launch.exe"
            exe.write_text("fake")
            foreign=root/"Genesis3part1"/"G3Launch.exe"
            foreign.parent.mkdir()
            foreign.write_text("fake")
            self.assertTrue(hotkeys.allowed_game_path(exe,game))
            self.assertFalse(hotkeys.allowed_game_path(foreign,game))

    def test_logical_disc_label_does_not_assume_music_mapping(self):
        self.assertEqual(disc.logical_disc_label(2),"candidate_disc_index_2")
        self.assertIn("unknown",disc.logical_disc_label(99))


if __name__=="__main__":
    unittest.main()
