"""Read-only verification of a generated local Genesis III disc-data stage.

Checks the complete staged data set against its accompanying SHA-256 manifest.
Does not modify the game, registry, drive mappings or stage contents.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath


class StageVerificationError(ValueError):
    pass


def sha256(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def verify(stage: Path) -> dict:
    stage = stage.resolve()
    metadata = stage / "manifest.json"
    data = stage / "data"
    if not metadata.is_file() or not data.is_dir():
        raise StageVerificationError("Expected manifest.json and data/ in staged directory")
    try:
        manifest = json.loads(metadata.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise StageVerificationError(f"Invalid stage manifest: {exc}") from exc
    if manifest.get("kind") != "user-supplied-disc-content-audit":
        raise StageVerificationError("Manifest does not describe a disc-content audit")
    if manifest.get("conflicting_paths") != 0 or manifest.get("collisions"):
        raise StageVerificationError("Refusing manifest with unresolved collisions")
    if not manifest.get("disc0_marker_present"):
        raise StageVerificationError("Missing audited Disc 0 marker")
    selected = manifest.get("selected")
    if not isinstance(selected, list) or len(selected) != manifest.get("files_selected"):
        raise StageVerificationError("Selected entry count disagrees with manifest")

    names = set()
    expected = {}
    for item in selected:
        if not isinstance(item, dict):
            raise StageVerificationError("Malformed selected-file entry")
        label = item.get("path")
        if not isinstance(label, str) or not label:
            raise StageVerificationError("Invalid manifest path")
        relative = PurePosixPath(label)
        if (
            relative.is_absolute()
            or label != relative.as_posix()
            or any(part in ("", ".", "..") for part in relative.parts)
            or "\\" in label or ":" in label
        ):
            raise StageVerificationError(f"Unsafe staged relative path: {label!r}")
        canonical = label.casefold()
        if canonical in names:
            raise StageVerificationError(f"Repeated case-insensitive file: {label}")
        names.add(canonical)
        target = data.joinpath(*relative.parts)
        if target.is_symlink() or (hasattr(target, "is_junction") and target.is_junction()):
            raise StageVerificationError(f"Staged symlink/junction is not allowed: {label}")
        if not target.is_file():
            raise StageVerificationError(f"Missing staged file: {label}")
        if target.stat().st_size != item.get("size") or sha256(target) != item.get("sha256"):
            raise StageVerificationError(f"Size or hash mismatch: {label}")
        expected[label] = target

    actual = set()
    for path in data.rglob("*"):
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise StageVerificationError(f"Unexpected staged link: {path}")
        if path.is_file():
            actual.add(path.relative_to(data).as_posix())
    if actual != set(expected):
        # On case-preserving case-insensitive filesystems (such as Windows NTFS),
        # directory case is determined by the first created path, causing subsequent
        # case-variant entries to adopt that directory's casing on disk.
        actual_canonical = {p.casefold(): p for p in actual}
        expected_canonical = {p.casefold(): p for p in expected}
        if actual_canonical.keys() != expected_canonical.keys():
            missing = sorted(expected_canonical[k] for k in expected_canonical.keys() - actual_canonical.keys())
            surplus = sorted(actual_canonical[k] for k in actual_canonical.keys() - expected_canonical.keys())
            raise StageVerificationError(f"Staged file inventory differs: missing={missing[:4]}, extra={surplus[:4]}")
    if "G3CD_0" not in names and "g3cd_0" not in names:
        raise StageVerificationError("No Disc 0 marker in staged files")
    if any(f"g3cd_{i}" in names for i in (1, 2, 3)):
        raise StageVerificationError("Unexpected extra disc identity marker")
    return {
        "kind": "read-only-staged-disc-verification",
        "stage": str(stage),
        "files_verified": len(expected),
        "total_bytes_verified": sum(p.stat().st_size for p in expected.values()),
        "all_hashes_match": True,
        "disc_free_gameplay_verified": False,
        "cd_audio_included": bool(manifest.get("cd_audio_included", False)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, required=True, help="Directory with manifest.json and data/")
    args = parser.parse_args()
    try:
        summary = verify(args.stage)
    except (StageVerificationError, OSError) as exc:
        parser.exit(2, f"Staged disc verification failed: {exc}\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
