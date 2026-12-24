"""Build a collision-audited local view from a user's four extracted Genesis III discs.

A data-preparation tool, NOT a no-CD patch. Does not touch the game registry,
modify disc sources, change logical disc numbers, or implement CD-DA audio.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import shutil
import tempfile


class DiscStageError(ValueError):
    pass


def file_sha256(path: Path) -> str:
    checksum = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            checksum.update(chunk)
    return checksum.hexdigest()


def game_disc_paths(game: Path) -> list[Path]:
    return [game / f"G3Part1Disk{index}" for index in range(4)]


def scan_discs(
    discs: list[Path], *, exclude_autorun: bool = False
) -> tuple[dict, list[tuple[int, Path]]]:
    if len(discs) != 4:
        raise DiscStageError("Exactly four extracted-disc folders are required")
    discs = [source.resolve() for source in discs]
    if len(set(discs)) != 4:
        raise DiscStageError("Disc folders must be distinct")
    grouped = defaultdict(list)
    excluded_autorun = []
    excluded_disc_markers = []
    files_inspected = 0
    for index, root in enumerate(discs):
        if not root.is_dir():
            raise DiscStageError(f"Extracted Disc {index} directory missing: {root}")
        for path in sorted(root.rglob("*")):
            if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
                raise DiscStageError(f"Refusing symbolic links or junctions: {path}")
            if not path.is_file():
                continue
            files_inspected += 1
            rel = path.relative_to(root)
            if any(part in ("", ".", "..") for part in rel.parts):
                raise DiscStageError(f"Unsafe relative file path: {rel}")
            if len(rel.parts) == 1 and rel.name.upper().startswith("G3CD_"):
                # Retain Disc 0 identity only; the engine still needs an
                # independently verified logical-disc fix for other episodes.
                if rel.name.upper() != "G3CD_0" or index != 0:
                    excluded_disc_markers.append({"disc": index, "path": rel.as_posix()})
                    continue
            metadata = {
                "disc": index,
                "path": rel.as_posix(),
                "size": path.stat().st_size,
                "sha256": file_sha256(path),
            }
            # Only the root optical-disc autorun descriptor is optionally
            # omitted. It is not a game asset and contains per-disc labels.
            # Never silently omit any other conflicting resource.
            if exclude_autorun and len(rel.parts) == 1 and rel.name.casefold() == "autorun.inf":
                excluded_autorun.append(metadata)
                continue
            grouped[rel.as_posix().casefold()].append(metadata)

    selected = []
    collisions = []
    case_equivalent = []
    matches = 0
    case_variant_duplicates = 0
    for canonical, variants in sorted(grouped.items()):
        variants.sort(key=lambda row: (row["disc"], row["path"]))
        unique = {(row["size"], row["sha256"]) for row in variants}
        names = {row["path"] for row in variants}
        by_disc = defaultdict(set)
        for row in variants:
            by_disc[row["disc"]].add(row["path"])
        if any(len(paths) > 1 for paths in by_disc.values()):
            # Two names differing only in case on the *same* source disc
            # are ambiguous when copying to a case-insensitive NTFS view.
            collisions.append({
                "key": canonical, "variants": variants,
                "reason": "case-collision-within-one-disc",
            })
        elif len(unique) > 1:
            collisions.append({
                "key": canonical, "variants": variants,
                "reason": "different-content",
            })
        else:
            # Case-insensitive NTFS resolves case variants to one file; only
            # collapse them after confirming full SHA-256 equality.
            if len(names) > 1:
                case_equivalent.append({
                    "key": canonical,
                    "selected": variants[0]["path"],
                    "alternatives": [row["path"] for row in variants[1:]],
                })
            matches += sum(row["path"] == variants[0]["path"] for row in variants[1:])
            case_variant_duplicates += sum(
                row["path"] != variants[0]["path"] for row in variants[1:]
            )
            selected.append(variants[0])

    marker = any(row["path"].upper() == "G3CD_0" and row["disc"] == 0 for row in selected)
    # These counters are disjoint. case_equivalent_duplicates is the
    # total number of extra entries *within groups containing case variants*;
    # it overlaps with identical_duplicates and must never be added to it.
    total_duplicates_removed = matches + case_variant_duplicates
    unresolved_entries = sum(len(row["variants"]) for row in collisions)
    accounted = (
        len(selected)
        + total_duplicates_removed
        + len(excluded_autorun)
        + len(excluded_disc_markers)
        + unresolved_entries
    )
    if accounted != files_inspected:
        raise DiscStageError(
            f"Disc inventory does not reconcile: inspected={files_inspected}, accounted={accounted}"
        )
    plan = {
        "kind": "user-supplied-disc-content-audit",
        "source_discs": 4,
        "files_inspected": files_inspected,
        "files_selected": len(selected),
        "identical_duplicates": matches,
        "case_variant_duplicates": case_variant_duplicates,
        "duplicates_removed_total": total_duplicates_removed,
        "case_equivalent_paths": len(case_equivalent),
        # Overlapping diagnostic (NOT additive with identical_duplicates).
        "case_equivalent_duplicates": sum(len(row["alternatives"]) for row in case_equivalent),
        "case_equivalences": case_equivalent,
        "conflicting_paths": len(collisions),
        "disc0_marker_present": marker,
        "excluded_autorun": excluded_autorun,
        "excluded_disc_markers": excluded_disc_markers,
        "unresolved_collision_entries": unresolved_entries,
        "collisions": collisions,
        "selected": selected,
        "disc_free_verified": False,
        "cd_audio_included": False,
        "notes": (
            "Files identical by SHA-256 are deduplicated including Windows case variants. "
            "Different-content paths, including AUTORUN.INF unless explicitly excluded, "
            "still prevent staging. This cannot eliminate disc prompts without "
            "separately validated engine and CD-root behavior."
        ),
    }
    return plan, [(row["disc"], Path(row["path"])) for row in selected]


def stage(
    discs: list[Path],
    output: Path,
    *,
    materialize: bool = False,
    exclude_autorun: bool = False,
) -> dict:
    discs = [root.resolve() for root in discs]
    output = output.resolve()
    if output.exists():
        raise DiscStageError(f"Output already exists: {output}")
    for source in discs:
        if output == source or source in output.parents or output in source.parents:
            raise DiscStageError("Output must not contain or be within an extracted-disc source")

    plan, selected = scan_discs(discs, exclude_autorun=exclude_autorun)
    if not materialize:
        return plan
    if plan["collisions"]:
        raise DiscStageError(
            f"Refusing to stage {len(plan['collisions'])} conflicting paths; run without --materialize for the audit"
        )
    if not plan["disc0_marker_present"]:
        raise DiscStageError("Disc 0 identity marker G3CD_0 is missing")

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=output.name + ".partial-", dir=output.parent))
    try:
        destination_data = temporary / "data"
        for disc, rel in selected:
            origin = discs[disc] / rel
            destination = destination_data / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origin, destination)  # No hardlinks to copyrighted originals.
            expected = next(row["sha256"] for row in plan["selected"]
                            if row["disc"] == disc and row["path"] == rel.as_posix())
            if file_sha256(destination) != expected:
                raise DiscStageError(f"Copied file changed unexpectedly: {rel}")
        (temporary / "manifest.json").write_text(
            json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        if output.exists():
            raise DiscStageError(f"Output appeared during staging: {output}")
        temporary.rename(output)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise
    return plan


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="New output directory when --materialize is used")
    parser.add_argument(
        "--materialize", action="store_true",
        help="Copy collision-free disc data to OUTPUT/data; without this, audit only",
    )
    parser.add_argument(
        "--exclude-autorun", action="store_true",
        help="Explicitly omit only root AUTORUN.INF files (disc-specific optical labels)",
    )
    args = parser.parse_args()
    if args.materialize and args.output is None:
        parser.error("--materialize requires --output")
    if args.output is not None:
        destination = args.output
    else:
        destination = args.game_directory.resolve().parent / "Genesis3-disc-audit-only"
    try:
        plan = stage(
            game_disc_paths(args.game_directory), destination,
            materialize=args.materialize, exclude_autorun=args.exclude_autorun,
        )
    except (DiscStageError, OSError) as exc:
        parser.exit(2, f"Disc audit failed: {exc}\n")
    summary_fields = (
        "source_discs", "files_inspected", "files_selected", "identical_duplicates",
        "case_variant_duplicates", "duplicates_removed_total",
        "case_equivalent_paths", "case_equivalent_duplicates",
        "unresolved_collision_entries", "conflicting_paths",
        "disc0_marker_present", "disc_free_verified", "cd_audio_included",
    )
    summary = {key: plan[key] for key in summary_fields}
    summary["excluded_autorun"] = len(plan["excluded_autorun"])
    summary["excluded_disc_markers"] = len(plan["excluded_disc_markers"])
    summary["case_equivalent_duplicates_note"] = (
        "Includes same-case repeats within case-variant groups; not additive to "
        "identical_duplicates. Use duplicates_removed_total for audit reconciliation."
    )
    summary["case_equivalences"] = plan["case_equivalences"][:5]
    summary["additional_case_equivalences_omitted"] = max(0, len(plan["case_equivalences"]) - 5)
    summary["collisions"] = plan["collisions"][:20]
    summary["additional_conflicts_omitted"] = max(0, len(plan["collisions"]) - 20)
    if args.materialize:
        summary["staged_directory"] = str(destination.resolve())
        summary["full_manifest"] = str((destination / "manifest.json").resolve())
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if plan["conflicting_paths"] and not args.materialize:
        parser.exit(1, "Disc content conflicts detected. No data was copied.\n")


if __name__ == "__main__":
    main()
