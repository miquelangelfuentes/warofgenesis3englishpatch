"""Synthetic safety tests for user-side install, verify, rollback and uninstall."""
from __future__ import annotations

import hashlib
import json
import shutil
import struct
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import native_installer as ins


def hash_bytes(blob):
    return hashlib.sha256(blob).hexdigest()


class NativeInstallerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        self.source = root / "pristine"
        self.target = root / "test-game"
        self.state = root / "private-backup"
        self.source.mkdir()
        self.target.mkdir()
        self.old_alpha = b"unmodified-official-engine"
        for game in (self.source, self.target):
            (game / "alpha.dll").write_bytes(self.old_alpha)
            (game / "Flds").mkdir()
            (game / "Flds" / "0001.flg").write_bytes(b"original story")
            (game / "Btls").mkdir()
            payload = b"baseline battle"
            (game / "Btls" / "Btls.pak").write_bytes(payload)
            entry = b"0006.dlg".ljust(22, b"\0") + struct.pack("<II", 0, len(payload) - 1)
            (game / "Btls" / "Btls.idx").write_bytes(struct.pack("<I", 1) + entry)
            (game / "saves").mkdir()
            (game / "saves" / "keep.sav").write_bytes(b"keep my save")
        self.new = {
            "Flds/0001.flg": b"translated story",
            "Btls/0006.dlg": b"translated battle",
            "alpha.dll": b"modified-engine",
        }

    def compiler_stub(self, game, generated, **options):
        self.assertEqual(game, self.source)
        self.assertFalse(options["archive_variant"])
        generated.mkdir()
        result = []
        selected = ("Flds/0001.flg", "Btls/0006.dlg")
        if options["experimental_engine"]:
            selected += ("alpha.dll",)
        for filename in selected:
            target = generated / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.new[filename])
            origin = "alpha.dll" if filename == "alpha.dll" else filename
            original = (self.source / origin).read_bytes() if (self.source / origin).is_file() else b"baseline battle"
            result.append({
                "path": filename,
                "source_sha256": hash_bytes(original),
                "output_sha256": hash_bytes(self.new[filename]),
                "bytes": len(self.new[filename]),
            })
        return {"archive_variant": False, "generated_files": result}

    def install_stub(self, *, engine=False):
        with patch.object(ins.compiler, "OFFICIAL_ALPHA_SHA256", hash_bytes(self.old_alpha)), \
             patch.object(ins.compiler, "build", side_effect=self.compiler_stub):
            return ins.install(self.source, self.target, self.state, with_engine=engine)

    def test_install_verify_and_uninstall_restores_and_removes(self):
        result = self.install_stub(engine=True)
        self.assertEqual(result["files_verified"], 3)
        self.assertTrue(result["static_engine_included"])
        for file in ("Flds/0001.flg", "Btls/0006.dlg", "alpha.dll"):
            self.assertEqual((self.target / file).read_bytes(), self.new[file])
        self.assertEqual((self.state / "backup" / "Flds" / "0001.flg").read_bytes(), b"original story")
        self.assertEqual((self.state / "backup" / "alpha.dll").read_bytes(), self.old_alpha)
        self.assertEqual((self.source / "alpha.dll").read_bytes(), self.old_alpha)
        self.assertEqual((self.target / "saves" / "keep.sav").read_bytes(), b"keep my save")
        self.assertEqual(ins.installed_status(self.target, self.state)["files_verified"], 3)
        summary = ins.uninstall(self.target, self.state)
        self.assertEqual(summary["files_restored_or_removed"], 3)
        self.assertFalse((self.target / "Btls" / "0006.dlg").exists())
        self.assertEqual((self.target / "Flds" / "0001.flg").read_bytes(), b"original story")
        self.assertEqual((self.target / "alpha.dll").read_bytes(), self.old_alpha)
        self.assertFalse(self.state.exists())
        self.assertEqual((self.target / "saves" / "keep.sav").read_bytes(), b"keep my save")

    def test_missing_loose_target_requires_matching_packed_original(self):
        (self.target / "Btls" / "Btls.pak").write_bytes(b"wrong battle data")
        with self.assertRaisesRegex(ins.NativeInstallError, "packed resource baseline mismatch"):
            self.install_stub()
        self.assertFalse(self.state.exists())
        self.assertEqual((self.target / "Flds" / "0001.flg").read_bytes(), b"original story")

    def test_default_install_does_not_patch_engine(self):
        result = self.install_stub()
        self.assertEqual(result["files_verified"], 2)
        self.assertFalse(result["static_engine_included"])
        self.assertEqual((self.target / "alpha.dll").read_bytes(), self.old_alpha)
        ins.uninstall(self.target, self.state)

    def test_reject_target_baseline_mismatch_before_any_mutation(self):
        (self.target / "Flds" / "0001.flg").write_bytes(b"an existing edit")
        with self.assertRaisesRegex(ins.NativeInstallError, "baseline"):
            self.install_stub()
        self.assertFalse(self.state.exists())
        self.assertEqual((self.target / "Flds" / "0001.flg").read_bytes(), b"an existing edit")

    def test_refuse_uninstall_when_modified_after_install(self):
        self.install_stub()
        (self.target / "Flds" / "0001.flg").write_bytes(b"user modification")
        with self.assertRaisesRegex(ins.NativeInstallError, "modified"):
            ins.uninstall(self.target, self.state)
        self.assertTrue(self.state.exists())
        self.assertEqual((self.target / "Flds" / "0001.flg").read_bytes(), b"user modification")

    def test_refuse_corrupted_backup(self):
        self.install_stub()
        (self.state / "backup" / "Flds" / "0001.flg").write_bytes(b"bad backup")
        with self.assertRaisesRegex(ins.NativeInstallError, "backup"):
            ins.uninstall(self.target, self.state)
        self.assertTrue(self.state.exists())

    def test_interrupted_install_rolls_back_even_partial_new_file(self):
        original_copy = ins.atomic_copy
        counter = [0]

        def interrupt(source, destination, expected):
            counter[0] += 1
            if counter[0] == 2:
                raise OSError("simulated disk error")
            return original_copy(source, destination, expected)

        with patch.object(ins.compiler, "OFFICIAL_ALPHA_SHA256", hash_bytes(self.old_alpha)), \
             patch.object(ins.compiler, "build", side_effect=self.compiler_stub), \
             patch.object(ins, "atomic_copy", side_effect=interrupt):
            with self.assertRaisesRegex(ins.NativeInstallError, "restored"):
                ins.install(self.source, self.target, self.state)
        self.assertEqual((self.target / "Flds" / "0001.flg").read_bytes(), b"original story")
        self.assertFalse((self.target / "Btls" / "0006.dlg").exists())
        self.assertFalse(self.state.exists())

    def test_interrupted_install_journal_can_be_recovered_later(self):
        self.install_stub()
        manifest = self.state / "install-manifest.json"
        state = json.loads(manifest.read_text(encoding="utf-8"))
        state["phase"] = "installing"
        manifest.write_text(json.dumps(state), encoding="utf-8")
        # Simulate an install that copied the first file but never reached the
        # additional battle file (which was absent at baseline).
        (self.target / "Btls" / "0006.dlg").unlink()
        result = ins.uninstall(self.target, self.state)
        self.assertEqual(result["state"], "uninstalled")
        self.assertEqual((self.target / "Flds" / "0001.flg").read_bytes(), b"original story")

    def test_reject_paths_and_reinstall_and_source_equals_target(self):
        for name in ("../alpha.dll", "Flds/../alpha.dll", "/alpha.dll", "Btls//0006.dlg", "other/x.dat"):
            with self.subTest(path=name):
                with self.assertRaises(ins.NativeInstallError):
                    ins.safe_relative(name)
        self.install_stub()
        with self.assertRaisesRegex(ins.NativeInstallError, "already exists"):
            self.install_stub()
        ins.uninstall(self.target, self.state)
        with self.assertRaisesRegex(ins.NativeInstallError, "separate"):
            ins.install(self.source, self.source, self.state)

    def test_uninstall_never_deletes_game_or_parent_by_bad_state_arg(self):
        self.install_stub()
        with self.assertRaisesRegex(ins.NativeInstallError, "separate"):
            ins.uninstall(self.target, self.target)
        with self.assertRaisesRegex(ins.NativeInstallError, "separate"):
            ins.uninstall(self.target, self.target.parent)
        with self.assertRaisesRegex(ins.NativeInstallError, "separate"):
            ins.uninstall(self.target, self.target / "backup")
        self.assertTrue((self.target / "alpha.dll").is_file())
        self.assertTrue(self.state.is_dir())
        ins.uninstall(self.target, self.state)

    def test_forged_state_cannot_delete_pristine_source(self):
        self.install_stub()
        manifest = self.state / "install-manifest.json"
        before = json.loads(manifest.read_text(encoding="utf-8"))
        before["source_game"] = str(self.state.parent)
        manifest.write_text(json.dumps(before), encoding="utf-8")
        with self.assertRaisesRegex(ins.NativeInstallError, "source game"):
            ins.uninstall(self.target, self.state)
        self.assertTrue((self.source / "alpha.dll").exists())
        self.assertTrue(self.state.exists())

    def test_refuse_link_to_outside_game(self):
        outside = Path(self.temporary.name) / "outside"
        outside.mkdir()
        shutil.rmtree(self.target / "Btls")
        try:
            (self.target / "Btls").symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Directory symlinks not available on this filesystem")
        with self.assertRaisesRegex(ins.NativeInstallError, "linked"):
            self.install_stub()
        self.assertFalse(self.state.exists())


if __name__ == "__main__":
    unittest.main()
