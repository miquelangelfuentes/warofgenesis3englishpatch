"""Build and verify a deterministic, code-only native English release preview.

Never packages the original game, generated proprietary resources, save files,
extracted discs, registry exports, local configs, executables, or DLLs.
No original game installation is needed, even in CI.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
KIND = "genesis3-native-code-only-preview"
FORMAT_VERSION = 1
ALPHA_SHA256 = "b7201ef409552f144e8362d90808fe5c061abaa4a4bbe439bf9ed72a4a28d4a8"
MANIFEST_NAME = "native-release-manifest.json"
ZIP_TIME = (1980, 1, 1, 0, 0, 0)

# Intentional fixed allowlist, NOT a directory glob. New resources must be
# reviewed explicitly before being added to a redistributable artifact.
BUNDLE_FILES = (
    "docs/BATTLE_DEBUG_AND_CONDITIONS.md",
    "docs/NATIVE_AUDIO_SWITCHING.md",
    "docs/NATIVE_CD_AUDIO.md",
    "docs/NATIVE_RELEASE_GUIDE.md",
    "patch/attack_text.py",
    "patch/catalogue/additional.json",
    "patch/catalogue/database.json",
    "patch/catalogue/decoded_dialogue.json",
    "patch/catalogue/field.json",
    "patch/catalogue/first_battle.json",
    "patch/catalogue/maps.json",
    "patch/catalogue/menu.json",
    "patch/catalogue/menu_fragments.json",
    "patch/catalogue/opening.json",
    "patch/catalogue/tables.json",
    "patch/catalogue/tutorial.json",
    "patch/catalogue_loader.py",
    "patch/database_text.py",
    "patch/field_story_dialogue.py",
    "patch/map_text.py",
    "patch/menu_text.py",
    "patch/opening_story_dialogue.py",
    "patch/runtime_name_monitor.py",
    "patch/tutorial_dialogue.py",
    "reference/inventory/manifest.json",
    "tools/build_native_patch.py",
    "tools/debug_battle_keys.py",
    "tools/export_battle_records.py",
    "tools/inspect_battle_engine.py",
    "tools/live_disc_probe.py",
    "tools/native_acceptance.py",
    "tools/native_audio_switch.py",
    "tools/native_cd_audio.py",
    "tools/native_dialogue.py",
    "tools/native_installer.py",
    "tools/native_release.py",
)

class ReleaseBundleError(ValueError):
    """An unsafe package or unexpected source revision."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_label(label: str) -> None:
    if (
        not isinstance(label, str) or not label or "\\" in label
        or ":" in label or "\0" in label
        or label != PurePosixPath(label).as_posix()
        or PurePosixPath(label).is_absolute()
        or any(part in ("", ".", "..") for part in label.split("/"))
    ):
        raise ReleaseBundleError(f"Unsafe package path: {label!r}")


def revision_for(root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ReleaseBundleError(
            "Cannot determine Git revision; supply --revision with a 40-hex commit SHA"
        ) from exc
    return result.stdout.strip()


def source_bytes(root: Path) -> dict[str, bytes]:
    if root.is_symlink() or not root.is_dir():
        raise ReleaseBundleError("Package root must be a normal directory")
    if len(BUNDLE_FILES) != len(set(BUNDLE_FILES)) or tuple(sorted(BUNDLE_FILES)) != BUNDLE_FILES:
        raise ReleaseBundleError("Package allowlist is duplicated or not alphabetically sorted")
    payload = {}
    for label in BUNDLE_FILES:
        safe_label(label)
        path = root
        for component in label.split("/"):
            path = path / component
            if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
                raise ReleaseBundleError(f"Refusing linked package file or directory: {label}")
        if not path.is_file():
            raise ReleaseBundleError(f"Required release source missing: {label}")
        data = path.read_bytes()
        if not data or len(data) > 4 * 1024 * 1024:
            raise ReleaseBundleError(f"Unexpected release source size: {label}")
        payload[label] = data
    return payload


def archive_entry(name: str, data: bytes) -> tuple[zipfile.ZipInfo, bytes]:
    info = zipfile.ZipInfo(name, ZIP_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    return info, data


def build(root: Path, output: Path, revision: str) -> dict:
    if not re.fullmatch(r"[0-9a-fA-F]{40}", revision):
        raise ReleaseBundleError("Revision must be a full 40-digit Git commit SHA")
    root = root.absolute()
    output = output.absolute()
    if output.exists():
        raise ReleaseBundleError(f"Refusing to overwrite existing release archive: {output}")
    payload = source_bytes(root)
    records = [
        {"path": path, "sha256": sha256(data), "bytes": len(data)}
        for path, data in payload.items()
    ]
    manifest = {
        "kind": KIND,
        "format_version": FORMAT_VERSION,
        "revision": revision.lower(),
        "original_game_version_required": "Part 1 official 1.04a",
        "official_alpha_sha256": ALPHA_SHA256,
        "included_files": records,
        "game_files_included": False,
        "installer_windows_acceptance": "Milestone 3 tested; this archive has not been gameplay tested",
        "release_status": "PREVIEW - not a completed game localization",
    }
    manifest_bytes = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=".genesis-native-preview-", suffix=".zip", dir=output.parent)
    os.close(fd)
    temporary = Path(temporary_name)
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for name, data in list(payload.items()) + [(MANIFEST_NAME, manifest_bytes)]:
                info, body = archive_entry(name, data)
                zf.writestr(info, body, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        summary = verify(temporary)
        if summary["revision"] != revision.lower():
            raise ReleaseBundleError("Unexpected output revision")
        if output.exists():
            raise ReleaseBundleError("Release output appeared during build")
        os.replace(temporary, output)
        summary["archive"] = str(output)
        return summary
    finally:
        if temporary.exists():
            temporary.unlink()


def verify(archive: Path) -> dict:
    if not archive.is_file():
        raise ReleaseBundleError(f"Release archive not found: {archive}")
    try:
        with zipfile.ZipFile(archive, "r") as zf:
            infos = zf.infolist()
            names = [info.filename for info in infos]
            if len(names) != len(set(names)) or len(names) != len(BUNDLE_FILES) + 1:
                raise ReleaseBundleError("Missing or duplicate package entries")
            if set(names) != set(BUNDLE_FILES) | {MANIFEST_NAME}:
                raise ReleaseBundleError("Package contains missing or unexpected files")
            total = 0
            for info in infos:
                safe_label(info.filename)
                mode = (info.external_attr >> 16) & 0o170000
                if info.is_dir() or mode not in (0, 0o100000):
                    raise ReleaseBundleError(f"Non-regular package entry: {info.filename}")
                if info.file_size <= 0 or info.file_size > 4 * 1024 * 1024:
                    raise ReleaseBundleError(f"Invalid package entry size: {info.filename}")
                total += info.file_size
            if total > 16 * 1024 * 1024:
                raise ReleaseBundleError("Release exceeds source-only size limit")
            try:
                manifest = json.loads(zf.read(MANIFEST_NAME))
            except (ValueError, KeyError, UnicodeDecodeError) as exc:
                raise ReleaseBundleError("Invalid release manifest") from exc
            if manifest.get("kind") != KIND or manifest.get("format_version") != FORMAT_VERSION:
                raise ReleaseBundleError("Unrecognized release format")
            if manifest.get("game_files_included") is not False:
                raise ReleaseBundleError("Manifest must explicitly exclude game data")
            if manifest.get("official_alpha_sha256") != ALPHA_SHA256:
                raise ReleaseBundleError("Unexpected original-game baseline")
            revision = manifest.get("revision")
            if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
                raise ReleaseBundleError("Invalid source revision metadata")
            rows = manifest.get("included_files")
            if not isinstance(rows, list) or [r.get("path") for r in rows if isinstance(r, dict)] != list(BUNDLE_FILES):
                raise ReleaseBundleError("Manifest paths do not match the strict allowlist")
            for row in rows:
                if not isinstance(row, dict) or set(row) != {"path", "sha256", "bytes"}:
                    raise ReleaseBundleError("Malformed release file record")
                blob = zf.read(row["path"])
                if len(blob) != row["bytes"] or sha256(blob) != row["sha256"]:
                    raise ReleaseBundleError(f"Release content hash mismatch: {row['path']}")
    except (zipfile.BadZipFile, RuntimeError, OSError) as exc:
        raise ReleaseBundleError(f"Malformed or unreadable release archive: {exc}") from exc
    return {
        "status": "code-only-preview-verified",
        "revision": revision,
        "files_verified": len(BUNDLE_FILES),
        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
        "contains_proprietary_game_files": False,
        "gameplay_tested_by_this_command": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    build_cmd = commands.add_parser("build", help="Build deterministic ZIP from allowlisted project text/code")
    build_cmd.add_argument("--output", type=Path, required=True)
    build_cmd.add_argument("--root", type=Path, default=ROOT)
    build_cmd.add_argument("--revision", help="Full 40-hex Git SHA (autodetected if omitted)")
    check_cmd = commands.add_parser("verify", help="Verify all files and hashes in a release ZIP")
    check_cmd.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = (
            build(args.root, args.output, args.revision or revision_for(args.root))
            if args.action == "build" else verify(args.archive)
        )
    except (ReleaseBundleError, OSError) as exc:
        parser.exit(2, f"Native release failed: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
