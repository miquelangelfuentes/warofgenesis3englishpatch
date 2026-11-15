"""Synthetic four-disc collision checks. No game content and no Windows required."""
from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import stage_local_discs as discs


class DiscStagingTests(unittest.TestCase):
    def make_discs(self, root):
        roots = [root / f"G3Part1Disk{i}" for i in range(4)]
        for directory in roots:
            directory.mkdir()
        (roots[0] / "G3CD_0").write_bytes(b"")
        for number in range(1, 4):
            (roots[number] / f"G3CD_{number}").write_bytes(b"")
        return roots

    def test_scan_and_stage_identical_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            roots = self.make_discs(root)
            (roots[0] / "Flds").mkdir()
            (roots[1] / "Flds").mkdir()
            (roots[0] / "Flds" / "same.bin").write_bytes(b"shared")
            (roots[1] / "Flds" / "same.bin").write_bytes(b"shared")
            (roots[3] / "battle.bin").write_bytes(b"unique")
            plan, selected = discs.scan_discs(roots)
            self.assertEqual(plan["identical_duplicates"], 1)
            self.assertEqual(plan["conflicting_paths"], 0)
            self.assertTrue(plan["disc0_marker_present"])
            self.assertNotIn("G3CD_1", [entry["path"] for entry in plan["selected"]])
            output = root / "merged"
            report = discs.stage(roots, output, materialize=True)
            self.assertEqual(report["files_selected"], len(selected))
            self.assertEqual((output / "data" / "Flds" / "same.bin").read_bytes(), b"shared")
            self.assertFalse((output / "data" / "G3CD_2").exists())
            self.assertEqual((roots[0] / "Flds" / "same.bin").read_bytes(), b"shared")

    def test_same_length_different_data_is_conflict(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            roots = self.make_discs(root)
            (roots[0] / "asset.bin").write_bytes(b"ABC")
            (roots[1] / "asset.bin").write_bytes(b"XYZ")
            plan = discs.stage(roots, root / "merged")
            self.assertEqual(plan["conflicting_paths"], 1)
            self.assertEqual(plan["collisions"][0]["variants"][0]["size"], 3)
            with self.assertRaisesRegex(discs.DiscStageError, "conflicting"):
                discs.stage(roots, root / "merged", materialize=True)
            self.assertFalse((root / "merged").exists())

    def test_case_equivalent_data_deduplicates_for_windows(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            roots = self.make_discs(root)
            (roots[0] / "Bgms").mkdir()
            (roots[2] / "BGMs").mkdir()
            (roots[0] / "Bgms" / "0003.bgm").write_bytes(b"shared")
            (roots[2] / "BGMs" / "0003.bgm").write_bytes(b"shared")
            plan, _ = discs.scan_discs(roots)
            self.assertEqual(plan["conflicting_paths"], 0)
            self.assertEqual(plan["case_equivalent_paths"], 1)
            self.assertEqual(plan["case_equivalent_duplicates"], 1)
            self.assertEqual(plan["identical_duplicates"], 0)
            discs.stage(roots, root / "stage", materialize=True)
            self.assertEqual((root / "stage" / "data" / "Bgms" / "0003.bgm").read_bytes(), b"shared")

    def test_same_disc_case_duplicate_still_blocks_staging(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            roots = self.make_discs(root)
            (roots[0] / "DATA.BIN").write_bytes(b"same")
            if (roots[0] / "data.bin").exists():
                self.skipTest("Filesystem is case-insensitive; cannot create intra-disc case duplicates")
            (roots[0] / "data.bin").write_bytes(b"same")
            plan, _ = discs.scan_discs(roots)
            self.assertEqual(plan["conflicting_paths"], 1)
            self.assertEqual(plan["collisions"][0]["reason"], "case-collision-within-one-disc")

    def test_autorun_diff_requires_explicit_opt_in(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            roots = self.make_discs(root)
            for i, source in enumerate(roots):
                (source / "AUTORUN.INF").write_text(f"volume {i}")
            plan, _ = discs.scan_discs(roots)
            self.assertEqual(plan["conflicting_paths"], 1)
            self.assertEqual(plan["collisions"][0]["reason"], "different-content")
            with self.assertRaisesRegex(discs.DiscStageError, "conflicting"):
                discs.stage(roots, root / "stage", materialize=True)
            safe = discs.stage(roots, root / "stage", materialize=True, exclude_autorun=True)
            self.assertEqual(safe["conflicting_paths"], 0)
            self.assertEqual(len(safe["excluded_autorun"]), 4)
            self.assertFalse((root / "stage" / "data" / "AUTORUN.INF").exists())
            self.assertEqual((root / "stage" / "data" / "G3CD_0").read_bytes(), b"")

    def test_autorun_flag_does_not_hide_nested_or_other_conflicts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            roots = self.make_discs(root)
            for source in roots[:2]:
                (source / "Content").mkdir()
            (roots[0] / "Content" / "AUTORUN.INF").write_bytes(b"abc")
            (roots[1] / "Content" / "AUTORUN.INF").write_bytes(b"xyz")
            plan, _ = discs.scan_discs(roots, exclude_autorun=True)
            self.assertEqual(plan["conflicting_paths"], 1)
            self.assertEqual(len(plan["excluded_autorun"]), 0)

    def test_reject_overlapping_output_existing_output_missing_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            roots = self.make_discs(root)
            with self.assertRaisesRegex(discs.DiscStageError, "within"):
                discs.stage(roots, roots[0] / "output", materialize=True)
            with self.assertRaisesRegex(discs.DiscStageError, "already exists"):
                discs.stage(roots, roots[0], materialize=True)
            (roots[0] / "G3CD_0").unlink()
            with self.assertRaisesRegex(discs.DiscStageError, "marker"):
                discs.stage(roots, root / "merged", materialize=True)
            self.assertFalse((root / "merged").exists())


if __name__ == "__main__":
    unittest.main()
