"""Transactional user-side installer for native English resources (official 1.04a).

Runs the repository's compiler against a separate, pristine, user-owned game
installation. No copyrighted full resources are stored or shipped in Git.
Only loose English dialogue resources and, by explicit opt-in, alpha.dll are
installed into a disposable test copy. Registry, CD mapping and music are
deliberately untouched.

State is written outside both installations BEFORE any target file changes,
so interruption can be recovered with the uninstall command.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tempfile

import build_native_patch as compiler


class NativeInstallError(ValueError):
    """An installation safety check failed; never overwrite by guesswork."""


SCHEMA = "genesis3-native-local-install-v1"
INSTALLABLE = {"alpha.dll"}
ALLOWED_FOLDERS = {"Flds": ".flg", "Btls": ".dlg", "Dats": ".dat", "Chars": ".chr", "Chps": ".clg", "Eps": ".eps"}


def file_hash(path: Path) -> str:
    checksum = hashlib.sha256()
    with path.open("rb") as inp:
        for part in iter(lambda: inp.read(1024 * 1024), b""):
            checksum.update(part)
    return checksum.hexdigest()


def safe_relative(label: str) -> Path:
    if not isinstance(label, str) or not label or ":" in label or "\\" in label:
        raise NativeInstallError(f"Invalid install member path: {label!r}")
    posix = PurePosixPath(label)
    if (
        posix.is_absolute() or posix.as_posix() != label
        or any(s in ("", ".", "..") for s in label.split("/"))
    ):
        raise NativeInstallError(f"Unsafe install member path: {label!r}")
    if label not in INSTALLABLE:
        if len(posix.parts) != 2 or ALLOWED_FOLDERS.get(posix.parts[0]) != posix.suffix.lower():
            raise NativeInstallError(f"Unsupported native install member: {label!r}")
    return Path(*posix.parts)


def refuse_links(path: Path, root: Path) -> None:
    """Reject symlinks/junctions in the full target path, not only at its leaf."""
    if path != root and root not in path.parents:
        raise NativeInstallError(f"Path escapes install root: {path}")
    current = root
    if current.is_symlink() or (hasattr(current, "is_junction") and current.is_junction()):
        raise NativeInstallError(f"Refusing linked directory: {current}")
    for part in path.relative_to(root).parts:
        current = current / part
        if current.is_symlink() or (hasattr(current, "is_junction") and current.is_junction()):
            raise NativeInstallError(f"Refusing linked file or directory: {current}")


def distinct_locations(source: Path, target: Path, state: Path) -> tuple[Path, Path, Path]:
    for item in (source, target, state):
        if item.is_symlink() or (hasattr(item, "is_junction") and item.is_junction()):
            raise NativeInstallError(f"Refusing link as install root: {item}")
    source, target, state = (p.resolve() for p in (source, target, state))
    if not source.is_dir() or not target.is_dir():
        raise NativeInstallError("Source and target must both be existing game directories")
    if source == target or source in target.parents or target in source.parents:
        raise NativeInstallError("Pristine source and disposable target must be separate directories")
    if (
        state == target or target in state.parents or state in target.parents
        or state == source or source in state.parents or state in source.parents
    ):
        raise NativeInstallError("Backup state must be outside both game directories")
    return source, target, state


def write_json_atomic(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Unique exclusive temporary file: never follow a pre-existing .tmp link.
    fd, temporary_name = tempfile.mkstemp(prefix=".genesis-journal-", dir=path.parent)
    temp = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
            json.dump(obj, out, ensure_ascii=False, indent=2)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def atomic_copy(source: Path, destination: Path, expected: str) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".genesis-native-", dir=destination.parent)
    os.close(fd)
    temp = Path(name)
    try:
        shutil.copy2(source, temp)  # preserves old metadata when restoring backup
        if file_hash(temp) != expected:
            raise NativeInstallError(f"Copy hash mismatch for {destination}")
        os.replace(temp, destination)
        if file_hash(destination) != expected:
            raise NativeInstallError(f"Installed file hash mismatch: {destination}")
    finally:
        if temp.exists():
            temp.unlink()


def validate_files(generated: Path, manifest: dict, target: Path) -> list[dict]:
    if manifest.get("archive_variant") or not isinstance(manifest.get("generated_files"), list):
        raise NativeInstallError("Archive variants and incomplete compiler manifests are not installable")
    rows = []
    seen = set()
    for item in manifest["generated_files"]:
        label = item["path"]
        relative = safe_relative(label)
        folded = label.casefold()
        if folded in seen:
            raise NativeInstallError(f"Duplicate destination (Windows case-folded): {label}")
        seen.add(folded)
        out = generated / relative
        refuse_links(out, generated)
        if not out.is_file():
            raise NativeInstallError(f"Generated file missing: {label}")
        if file_hash(out) != item["output_sha256"] or out.stat().st_size != item["bytes"]:
            raise NativeInstallError(f"Generated file failed manifest verification: {label}")
        dest = target / relative
        refuse_links(dest, target)
        existed = dest.exists()
        if existed:
            if not dest.is_file() or file_hash(dest) != item["source_sha256"]:
                raise NativeInstallError(f"Target is not the pristine 1.04a baseline: {label}")
        elif label != "alpha.dll":
            # The game can fall back to its packed member when a loose file
            # does not exist. Verify that target member too; a correct DLL
            # alone does not prove a compatible target resource installation.
            folder, filename = relative.parts
            try:
                fallback, origin = compiler.read_archive_member(target, folder, filename)
            except (OSError, compiler.NativePatchError) as exc:
                raise NativeInstallError(
                    f"Missing loose original and no verifiable archive member: {label}"
                ) from exc
            if origin != "pak" or hashlib.sha256(fallback).hexdigest() != item["source_sha256"]:
                raise NativeInstallError(f"Target packed resource baseline mismatch: {label}")
        rows.append({
            "path": label,
            "existed": existed,
            "original_sha256": item["source_sha256"] if existed else None,
            "installed_sha256": item["output_sha256"],
            "bytes": item["bytes"],
        })
    if not rows or "flds/0001.flg" not in seen:
        raise NativeInstallError("Missing mandatory English opening resource")
    return rows


def read_state(state: Path, target: Path) -> dict:
    if state.is_symlink() or (hasattr(state, "is_junction") and state.is_junction()):
        raise NativeInstallError("Refusing a linked backup-state directory")
    path = state / "install-manifest.json"
    if not path.is_file() or path.is_symlink():
        raise NativeInstallError(f"Missing safe install state: {path}")
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as exc:
        raise NativeInstallError(f"Cannot parse install state: {exc}") from exc
    if report.get("schema") != SCHEMA or report.get("target_game") != str(target):
        raise NativeInstallError("State has an unexpected format or belongs to another game")
    recorded_source = report.get("source_game")
    if not isinstance(recorded_source, str) or not recorded_source:
        raise NativeInstallError("Installation state is missing its pristine source path")
    source = Path(recorded_source).resolve()
    if state == source or state in source.parents or source in state.parents:
        raise NativeInstallError("Backup state must be separate from the pristine source game")
    if report.get("phase") not in ("installing", "installed", "uninstalling"):
        raise NativeInstallError("Invalid installation journal phase")
    entries = report.get("files")
    if not isinstance(entries, list) or not entries:
        raise NativeInstallError("Installation journal has no files")
    seen = set()
    for row in entries:
        label = row.get("path")
        relative = safe_relative(label)
        if label.casefold() in seen:
            raise NativeInstallError("Duplicate files in installation journal")
        seen.add(label.casefold())
        refuse_links(target / relative, target)
        if not isinstance(row.get("existed"), bool):
            raise NativeInstallError(f"Bad original-existence flag: {label}")
        for key in ("installed_sha256",):
            if not isinstance(row.get(key), str) or len(row[key]) != 64:
                raise NativeInstallError(f"Invalid {key} in installation journal: {label}")
        if row["existed"]:
            if not isinstance(row.get("original_sha256"), str) or len(row["original_sha256"]) != 64:
                raise NativeInstallError(f"Invalid original digest: {label}")
    return report


def protected_existing_paths(target: Path, state: Path) -> tuple[Path, Path]:
    # Do not resolve away a symlink/junction or let the cleanup state point
    # to the game, an ancestor of it, or any directory inside the game.
    for path in (target, state):
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise NativeInstallError(f"Refusing linked game or state directory: {path}")
    target, state = target.resolve(), state.resolve()
    if state == target or state in target.parents or target in state.parents:
        raise NativeInstallError("Backup state must be separate from the game directory")
    if not target.is_dir() or not state.is_dir():
        raise NativeInstallError("Expected an installed game directory and a backup-state folder")
    return target, state


def installed_status(target: Path, state: Path) -> dict:
    target, state = protected_existing_paths(target, state)
    report = read_state(state, target)
    if report["phase"] != "installed":
        raise NativeInstallError("Installation incomplete; use uninstall to recover")
    for row in report["files"]:
        dest = target / safe_relative(row["path"])
        if not dest.is_file() or file_hash(dest) != row["installed_sha256"]:
            raise NativeInstallError(f"Installed file was modified or is missing: {row['path']}")
        if row["existed"]:
            backup = state / "backup" / safe_relative(row["path"])
            refuse_links(backup, state)
            if not backup.is_file() or file_hash(backup) != row["original_sha256"]:
                raise NativeInstallError(f"Original backup was modified: {row['path']}")
    return {
        "state": "installed-verified",
        "target": str(target),
        "files_verified": len(report["files"]),
        "static_engine_included": report["with_engine"],
    }


def uninstall(target: Path, state: Path) -> dict:
    target, state = protected_existing_paths(target, state)
    report = read_state(state, target)
    # Validate every target and every backup BEFORE the first restoration.
    # When recovering an interrupted install/uninstall, either original state
    # or installed state is valid. Foreign modifications are always rejected.
    for row in report["files"]:
        rel = safe_relative(row["path"])
        dest = target / rel
        installed_hash = row["installed_sha256"]
        original_hash = row["original_sha256"]
        possible = {installed_hash}
        if row["existed"]:
            backup = state / "backup" / rel
            refuse_links(backup, state)
            if not backup.is_file() or file_hash(backup) != original_hash:
                raise NativeInstallError(f"Missing or corrupted backup: {row['path']}")
            if report["phase"] != "installed":
                possible.add(original_hash)
        if dest.exists():
            if not dest.is_file() or file_hash(dest) not in possible:
                raise NativeInstallError(f"Refusing to discard modified file: {row['path']}")
        elif row["existed"] or report["phase"] == "installed":
            raise NativeInstallError(f"Installed file unexpectedly missing: {row['path']}")

    report["phase"] = "uninstalling"
    write_json_atomic(state / "install-manifest.json", report)
    removed = 0
    for row in reversed(report["files"]):
        rel = safe_relative(row["path"])
        dest = target / rel
        if row["existed"]:
            atomic_copy(state / "backup" / rel, dest, row["original_sha256"])
        else:
            if dest.exists():
                dest.unlink()
        removed += 1
    # Do not delete any target directory, save file, game archive or registry.
    # Preserve the state until every target has been restored; interrupted
    # uninstall can run again with the 'uninstalling' journal.
    shutil.rmtree(state)
    return {"state": "uninstalled", "target": str(target), "files_restored_or_removed": removed}


def install(
    source: Path, target: Path, state: Path, *,
    with_engine: bool = False,
    first_battle: bool = True,
    tutorial: bool = True,
    v26_resources: bool = True,
    debug_win_hotkey: bool = False,
) -> dict:
    source, target, state = distinct_locations(source, target, state)
    if state.exists():
        raise NativeInstallError("Backup state already exists; verify or uninstall first")
    state.parent.mkdir(parents=True, exist_ok=True)
    refuse_links(target / "alpha.dll", target)
    if not (target / "alpha.dll").is_file() or file_hash(target / "alpha.dll") != compiler.OFFICIAL_ALPHA_SHA256:
        raise NativeInstallError("Target alpha.dll is not pristine official 1.04a")

    with tempfile.TemporaryDirectory(prefix="genesis-native-build-", dir=state.parent) as temporary:
        generated = Path(temporary) / "generated"
        manifest = compiler.build(
            source, generated, experimental_engine=with_engine,
            include_first_battle=first_battle, include_tutorial=tutorial,
            include_v26_resources=v26_resources,
            archive_variant=False,
            debug_win_hotkey=debug_win_hotkey,
        )
        rows = validate_files(generated, manifest, target)
        # Backup every existing target BEFORE installing any translated file.
        pending = Path(tempfile.mkdtemp(prefix="genesis-native-state-", dir=state.parent))
        try:
            for row in rows:
                if row["existed"]:
                    rel = safe_relative(row["path"])
                    original = target / rel
                    backup = pending / "backup" / rel
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(original, backup)
                    if file_hash(backup) != row["original_sha256"]:
                        raise NativeInstallError(f"Backup verification failed: {row['path']}")
            journal = {
                "schema": SCHEMA,
                "phase": "installing",
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "source_game": str(source),
                "target_game": str(target),
                "with_engine": with_engine,
                "include_first_battle": first_battle,
                "include_tutorial": tutorial,
                "include_v26_resources": v26_resources,
                "debug_win_hotkey": debug_win_hotkey,
                "files": rows,
                "note": "User-owned resources; do not publish backup data",
            }
            write_json_atomic(pending / "install-manifest.json", journal)
            if state.exists():
                raise NativeInstallError("Backup state appeared during preparation")
            pending.rename(state)
        except BaseException:
            if pending.exists():
                shutil.rmtree(pending)
            raise

        try:
            for row in rows:
                rel = safe_relative(row["path"])
                refuse_links(target / rel, target)
                atomic_copy(generated / rel, target / rel, row["installed_sha256"])
            journal["phase"] = "installed"
            write_json_atomic(state / "install-manifest.json", journal)
        except Exception as exc:
            try:
                uninstall(target, state)
            except Exception as rollback:
                raise NativeInstallError(
                    f"Install failed ({exc}); rollback failed ({rollback}). "
                    f"Backup preserved in {state}; investigate before retrying"
                ) from exc
            raise NativeInstallError(f"Install failed, original files restored: {exc}") from exc

    result = installed_status(target, state)
    result["installation_state"] = str(state)
    result["warning"] = (
        "This only installs native text and optional static engine bytes; "
        "it does not set up the CD-root drive, registry or CD audio."
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("install", help="Compile from pristine source and install into separate game copy")
    add.add_argument("--source-game", type=Path, required=True)
    add.add_argument("--target-game", type=Path, required=True)
    add.add_argument("--state", type=Path, required=True, help="New backup directory OUTSIDE both game copies")
    add.add_argument("--with-engine", action="store_true", help="Also apply five static disc bypasses to target alpha.dll")
    add.add_argument("--without-first-battle", action="store_true")
    add.add_argument("--without-tutorial", action="store_true")
    add.add_argument("--without-v26-resources", action="store_true")
    add.add_argument(
        "--debug-win-hotkey", action="store_true",
        help="Debug only: bind F9 during player battle turn to trigger instant battle victory",
    )
    for command in ("verify", "uninstall"):
        subcommand = sub.add_parser(command)
        subcommand.add_argument("--target-game", type=Path, required=True)
        subcommand.add_argument("--state", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "install":
            result = install(
                args.source_game, args.target_game, args.state,
                with_engine=args.with_engine,
                first_battle=not args.without_first_battle,
                tutorial=not args.without_tutorial,
                v26_resources=not args.without_v26_resources,
                debug_win_hotkey=args.debug_win_hotkey,
            )
        elif args.command == "verify":
            result = installed_status(args.target_game, args.state)
        else:
            result = uninstall(args.target_game, args.state)
    except (NativeInstallError, compiler.NativePatchError, OSError, ValueError) as exc:
        parser.exit(2, f"Native installation failed: {exc}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
