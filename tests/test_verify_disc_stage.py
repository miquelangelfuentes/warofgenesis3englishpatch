"""Offline staged-disc verification tests using entirely synthetic test content."""
from __future__ import annotations

from pathlib import Path
import json
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import stage_local_discs as disc_stage
import verify_disc_stage as verify_stage


class StageVerifierTests(unittest.TestCase):
    def fixtures(self, root):
        discs = [root / f"G3Part1Disk{i}" for i in range(4)]
        for d in discs:
            d.mkdir()
        (discs[0] / "G3CD_0").write_bytes(b"")
        for i in range(1, 4):
            (discs[i] / f"G3CD_{i}").write_bytes(b"")
        (discs[0] / "data.bin").write_bytes(b"HELLO")
        (discs[2] / "data.bin").write_bytes(b"HELLO")
        return discs

    def test_complete_stage_verification_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            discs = self.fixtures(root)
            dest = root / "stage"
            disc_stage.stage(discs, dest, materialize=True)
            result = verify_stage.verify(dest)
            self.assertEqual(result["files_verified"], 2)
            self.assertTrue(result["all_hashes_match"])
            self.assertFalse(result["disc_free_gameplay_verified"])
            with (dest / "data" / "data.bin").open("ab") as file:
                file.write(b"X")
            with self.assertRaisesRegex(verify_stage.StageVerificationError, "mismatch"):
                verify_stage.verify(dest)

    def test_extra_file_and_manifest_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            discs = self.fixtures(root)
            dest = root / "stage"
            disc_stage.stage(discs, dest, materialize=True)
            (dest / "data" / "extra.txt").write_bytes(b"unexpected")
            with self.assertRaisesRegex(verify_stage.StageVerificationError, "inventory differs"):
                verify_stage.verify(dest)
            (dest / "data" / "extra.txt").unlink()
            path = dest / "manifest.json"
            report = json.loads(path.read_text(encoding="utf-8"))
            report["selected"][0]["path"] = "../untrusted.bin"
            path.write_text(json.dumps(report), encoding="utf-8")
            with self.assertRaisesRegex(verify_stage.StageVerificationError, "Unsafe"):
                verify_stage.verify(dest)

    def test_disc_accounting_is_disjoint_and_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            discs = self.fixtures(root)
            (discs[1] / "DATA.BIN").write_bytes(b"HELLO")
            (discs[3] / "AUTORUN.INF").write_bytes(b"disc label")
            plan, _ = disc_stage.scan_discs(discs, exclude_autorun=True)
            self.assertEqual(plan["conflicting_paths"], 0)
            self.assertEqual(plan["identical_duplicates"], 1)
            self.assertEqual(plan["case_variant_duplicates"], 1)
            self.assertEqual(plan["duplicates_removed_total"], 2)
            self.assertEqual(plan["case_equivalent_paths"], 1)
            self.assertEqual(
                plan["files_inspected"],
                plan["files_selected"]
                + plan["duplicates_removed_total"]
                + len(plan["excluded_autorun"])
                + len(plan["excluded_disc_markers"])
                + plan["unresolved_collision_entries"],
            )


    def test_stage_verification_handles_case_variant_parent_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            discs = self.fixtures(root)
            (discs[1] / "Bgms").mkdir()
            (discs[2] / "BGMs").mkdir()
            (discs[1] / "Bgms" / "0001.bgm").write_bytes(b"music1")
            (discs[2] / "BGMs" / "0000.bgm").write_bytes(b"music0")
            dest = root / "stage"
            disc_stage.stage(discs, dest, materialize=True)
            result = verify_stage.verify(dest)
            self.assertEqual(result["files_verified"], 4)
            self.assertTrue(result["all_hashes_match"])


if __name__ == "__main__":
    unittest.main()
