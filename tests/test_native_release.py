"""Synthetic archive tests: no original game binaries or Windows required."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import native_release as release


class NativeReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.revision = "e" * 40

    def make(self, name="first.zip"):
        path = self.work / name
        release.build(ROOT, path, self.revision)
        return path

    def test_bundle_reproducibility_manifest_and_no_game_files(self):
        one = self.make()
        two = self.make("second.zip")
        self.assertEqual(one.read_bytes(), two.read_bytes())
        result = release.verify(one)
        self.assertEqual(result["files_verified"], len(release.BUNDLE_FILES))
        self.assertFalse(result["contains_proprietary_game_files"])
        self.assertFalse(result["gameplay_tested_by_this_command"])
        with zipfile.ZipFile(one) as zf:
            self.assertEqual(set(zf.namelist()), set(release.BUNDLE_FILES) | {release.MANIFEST_NAME})
            self.assertEqual(zf.namelist(), list(release.BUNDLE_FILES) + [release.MANIFEST_NAME])
            self.assertFalse(any(n.lower().endswith(
                (".exe", ".dll", ".pak", ".idx", ".flg", ".dlg", ".sav", ".reg", ".cmd")
            ) for n in zf.namelist()))
            manifest = json.loads(zf.read(release.MANIFEST_NAME))
            self.assertFalse(manifest["game_files_included"])
            self.assertEqual(manifest["revision"], self.revision)
            self.assertEqual(manifest["official_alpha_sha256"], release.ALPHA_SHA256)
            self.assertTrue(all(x.date_time == release.ZIP_TIME for x in zf.infolist()))

    def test_bundle_imports_compiler_and_exposes_installer_cli(self):
        archive = self.make()
        extracted = self.work / "extracted"
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(extracted)
        commands = [
            [sys.executable, "tools/native_installer.py", "--help"],
            [sys.executable, "tools/build_native_patch.py", "--help"],
            [sys.executable, "tools/native_acceptance.py", "--help"],
            [sys.executable, "tools/native_cd_audio.py", "--help"],
            [sys.executable, "tools/native_audio_switch.py", "--help"],
            [sys.executable, "tools/inspect_battle_engine.py", "--help"],
            [sys.executable, "tools/live_disc_probe.py", "--help"],
            [sys.executable, "tools/debug_battle_keys.py", "--help"],
            [sys.executable, "-c",
             "import sys; sys.path.insert(0, 'tools'); import build_native_patch as p; assert len(p.engine_replacements()) == 5"],
        ]
        for command in commands:
            result = subprocess.run(
                command, cwd=extracted, capture_output=True,
                text=True, timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_manipulated_bundle_member_is_rejected(self):
        archive = self.make()
        altered = self.work / "altered.zip"
        with zipfile.ZipFile(archive) as original, zipfile.ZipFile(altered, "w") as output:
            for info in original.infolist():
                data = original.read(info.filename)
                if info.filename == "docs/NATIVE_RELEASE_GUIDE.md":
                    data += b"unexpected"
                output.writestr(info, data)
        with self.assertRaisesRegex(release.ReleaseBundleError, "hash mismatch"):
            release.verify(altered)

    def test_extra_or_duplicate_zip_entries_rejected(self):
        archive = self.make()
        for filename in ("../escape.dat", "docs/NATIVE_RELEASE_GUIDE.md"):
            new_archive = self.work / ("path.zip" if filename.startswith(".") else "duplicate.zip")
            with zipfile.ZipFile(archive) as original, zipfile.ZipFile(new_archive, "w") as output:
                for info in original.infolist():
                    output.writestr(info, original.read(info.filename))
                with patch("warnings.warn"):
                    output.writestr(filename, b"not allowed")
            with self.assertRaisesRegex(release.ReleaseBundleError, "Missing or duplicate"):
                release.verify(new_archive)
        with self.assertRaisesRegex(release.ReleaseBundleError, "Unsafe"):
            release.safe_label("../outside.txt")

    def test_reject_missing_source_and_existing_output(self):
        archive = self.make()
        with self.assertRaisesRegex(release.ReleaseBundleError, "overwrite"):
            release.build(ROOT, archive, self.revision)
        empty = self.work / "incomplete"
        empty.mkdir()
        with self.assertRaisesRegex(release.ReleaseBundleError, "missing"):
            release.build(empty, self.work / "missing.zip", self.revision)
        self.assertFalse((self.work / "missing.zip").exists())

    def test_reject_symlinks_in_allowlisted_input(self):
        fixture = self.work / "fixture"
        (fixture / "docs").mkdir(parents=True)
        outside = self.work / "real.txt"
        outside.write_text("fake")
        try:
            (fixture / "docs" / "NATIVE_RELEASE_GUIDE.md").symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic links unavailable on this platform")
        with patch.object(release, "BUNDLE_FILES", ("docs/NATIVE_RELEASE_GUIDE.md",)):
            with self.assertRaisesRegex(release.ReleaseBundleError, "linked"):
                release.build(fixture, self.work / "link.zip", self.revision)
        self.assertFalse((self.work / "link.zip").exists())


if __name__ == "__main__":
    unittest.main()
