"""Synthetic tests for the reversible local installer; no proprietary game data."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "patch"))

import build_native_patch as bnp
import native_installer as installer


def make_index_entry(name: str, start: int, end: int) -> bytes:
    return name.encode("ascii").ljust(22, b"\0") + struct.pack("<II", start, end)


def setup_synthetic_game(root: Path, name: str, *, alpha_data: bytes = b"pristine-alpha", packed_flg: bytes = b"orig-flg") -> Path:
    game = root / name
    flds = game / "Flds"
    flds.mkdir(parents=True)
    (game / "alpha.dll").write_bytes(alpha_data)
    (flds / "Flds.idx").write_bytes(
        struct.pack("<I", 1) + make_index_entry("0001.flg", 0, len(packed_flg) - 1)
    )
    (flds / "Flds.pak").write_bytes(packed_flg)
    return game


class InstallerSafetyTests(unittest.TestCase):
    def test_reject_same_source_and_target(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            game = setup_synthetic_game(root, "game")
            state = root / "state"
            with self.assertRaisesRegex(installer.NativeInstallerError, "separate"):
                installer.install(game, game, state)

    def test_reject_state_inside_target_or_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = setup_synthetic_game(root, "src")
            dst = setup_synthetic_game(root, "dst")
            with self.assertRaisesRegex(installer.NativeInstallerError, "outside"):
                installer.install(src, dst, dst / "state")
            with self.assertRaisesRegex(installer.NativeInstallerError, "outside"):
                installer.install(src, dst, src / "state")

    def test_reject_modified_target_alpha(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = setup_synthetic_game(root, "src")
            dst = setup_synthetic_game(root, "dst", alpha_data=b"corrupted-alpha")
            state = root / "state"
            with patch.object(bnp, "verify_alpha", return_value=b"pristine-alpha"):
                with self.assertRaisesRegex(installer.NativeInstallerError, "pristine"):
                    installer.install(src, dst, state)

    def test_reject_modified_target_loose_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = setup_synthetic_game(root, "src")
            dst = setup_synthetic_game(root, "dst")
            # Create pre-existing loose file that doesn't match baseline
            (dst / "Flds" / "0001.flg").write_bytes(b"tampered-content")
            state = root / "state"
            mock_manifest = {
                "generated_files": [
                    {
                        "path": "Flds/0001.flg",
                        "source_sha256": installer.digest(b"orig-flg"),
                        "output_sha256": installer.digest(b"patched-flg"),
                        "bytes": len(b"patched-flg"),
                    }
                ]
            }
            with patch.object(bnp, "verify_alpha", return_value=b"pristine-alpha"), \
                 patch.object(installer, "verify_target_pristine_alpha", return_value=b"pristine-alpha"), \
                 patch.object(bnp, "build", return_value=mock_manifest):
                with self.assertRaisesRegex(installer.NativeInstallerError, "already modified"):
                    installer.install(src, dst, state)

    def test_reject_preexisting_state(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = setup_synthetic_game(root, "src")
            dst = setup_synthetic_game(root, "dst")
            state = root / "state"
            state.mkdir()
            (state / "journal.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(installer.NativeInstallerError, "Pre-existing"):
                installer.install(src, dst, state)


class InstallVerifyUninstallWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.orig_flg = b"orig-flg"
        self.patched_flg = b"patched-flg"
        self.orig_alpha = b"pristine-alpha"
        self.patched_alpha = b"patched-alpha"

    def _mock_build_output(self, temp_out: Path, with_engine: bool):
        (temp_out / "Flds").mkdir(parents=True, exist_ok=True)
        (temp_out / "Flds" / "0001.flg").write_bytes(self.patched_flg)
        gen = [
            {
                "path": "Flds/0001.flg",
                "source_sha256": installer.digest(self.orig_flg),
                "output_sha256": installer.digest(self.patched_flg),
                "bytes": len(self.patched_flg),
            }
        ]
        if with_engine:
            (temp_out / "alpha.dll").write_bytes(self.patched_alpha)
            gen.append({
                "path": "alpha.dll",
                "source_sha256": installer.digest(self.orig_alpha),
                "output_sha256": installer.digest(self.patched_alpha),
                "bytes": len(self.patched_alpha),
            })
        return {"generated_files": gen}

    def test_full_lifecycle_dialogue_and_engine(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = setup_synthetic_game(root, "src", alpha_data=self.orig_alpha, packed_flg=self.orig_flg)
            dst = setup_synthetic_game(root, "dst", alpha_data=self.orig_alpha, packed_flg=self.orig_flg)
            state = root / "install-state"

            def mock_build(game, out_dir, **kwargs):
                return self._mock_build_output(out_dir, with_engine=kwargs.get("experimental_engine", False))

            with patch.object(bnp, "verify_alpha", return_value=self.orig_alpha), \
                 patch.object(installer, "verify_target_pristine_alpha", return_value=self.orig_alpha), \
                 patch.object(bnp, "build", side_effect=mock_build):

                # 1. Install
                res = installer.install(src, dst, state, with_engine=True)
                self.assertEqual(res["status"], "installed")
                self.assertEqual(res["files_installed"], 2)

                # Check destination
                self.assertEqual((dst / "alpha.dll").read_bytes(), self.patched_alpha)
                self.assertEqual((dst / "Flds" / "0001.flg").read_bytes(), self.patched_flg)

                # Check state backups
                self.assertTrue((state / "journal.json").is_file())
                self.assertEqual((state / "backups" / "alpha.dll").read_bytes(), self.orig_alpha)
                # 0001.flg was absent originally, so no backup for it
                self.assertFalse((state / "backups" / "Flds" / "0001.flg").exists())

                # 2. Verify
                v_res = installer.verify(dst, state)
                self.assertEqual(v_res["status"], "verified")
                self.assertEqual(v_res["files_verified"], 2)
                self.assertTrue(v_res["all_hashes_match"])

                # 3. Uninstall
                u_res = installer.uninstall(dst, state)
                self.assertEqual(u_res["status"], "uninstalled")
                self.assertEqual(u_res["files_restored"], 1)  # alpha.dll
                self.assertEqual(u_res["files_removed"], 1)   # Flds/0001.flg
                self.assertFalse(state.exists())

                # Confirm destination returned to pristine
                self.assertEqual((dst / "alpha.dll").read_bytes(), self.orig_alpha)
                self.assertFalse((dst / "Flds" / "0001.flg").exists())

    def test_verify_detects_installed_file_tampering(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = setup_synthetic_game(root, "src", alpha_data=self.orig_alpha, packed_flg=self.orig_flg)
            dst = setup_synthetic_game(root, "dst", alpha_data=self.orig_alpha, packed_flg=self.orig_flg)
            state = root / "install-state"

            with patch.object(bnp, "verify_alpha", return_value=self.orig_alpha), \
                 patch.object(installer, "verify_target_pristine_alpha", return_value=self.orig_alpha), \
                 patch.object(bnp, "build", side_effect=lambda g, o, **k: self._mock_build_output(o, False)):
                installer.install(src, dst, state, with_engine=False)

            # Corrupt installed file
            (dst / "Flds" / "0001.flg").write_bytes(b"tampered")

            with self.assertRaisesRegex(installer.NativeInstallerError, "mismatch"):
                installer.verify(dst, state)

    def test_uninstall_refuses_when_user_modified_installed_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = setup_synthetic_game(root, "src", alpha_data=self.orig_alpha, packed_flg=self.orig_flg)
            dst = setup_synthetic_game(root, "dst", alpha_data=self.orig_alpha, packed_flg=self.orig_flg)
            state = root / "install-state"

            with patch.object(bnp, "verify_alpha", return_value=self.orig_alpha), \
                 patch.object(installer, "verify_target_pristine_alpha", return_value=self.orig_alpha), \
                 patch.object(bnp, "build", side_effect=lambda g, o, **k: self._mock_build_output(o, True)):
                installer.install(src, dst, state, with_engine=True)

            # User hex-edited alpha.dll after install
            (dst / "alpha.dll").write_bytes(b"user-customized-bytes")

            with self.assertRaisesRegex(installer.NativeInstallerError, "modified after installation"):
                installer.uninstall(dst, state)

            # Files and state remain untouched
            self.assertEqual((dst / "alpha.dll").read_bytes(), b"user-customized-bytes")
            self.assertTrue(state.exists())

    def test_interrupted_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            src = setup_synthetic_game(root, "src", alpha_data=self.orig_alpha, packed_flg=self.orig_flg)
            dst = setup_synthetic_game(root, "dst", alpha_data=self.orig_alpha, packed_flg=self.orig_flg)
            state = root / "install-state"

            with patch.object(bnp, "verify_alpha", return_value=self.orig_alpha), \
                 patch.object(installer, "verify_target_pristine_alpha", return_value=self.orig_alpha), \
                 patch.object(bnp, "build", side_effect=lambda g, o, **k: self._mock_build_output(o, True)):
                installer.install(src, dst, state, with_engine=True)

            # Simulate interrupted state by setting status = "installing"
            journal_path = state / "journal.json"
            journal = json.loads(journal_path.read_text(encoding="utf-8"))
            journal["status"] = "installing"
            journal_path.write_text(json.dumps(journal), encoding="utf-8")

            # Uninstall recovers from "installing" status
            u_res = installer.uninstall(dst, state)
            self.assertEqual(u_res["status"], "uninstalled")
            self.assertEqual((dst / "alpha.dll").read_bytes(), self.orig_alpha)
            self.assertFalse((dst / "Flds" / "0001.flg").exists())


if __name__ == "__main__":
    unittest.main()
