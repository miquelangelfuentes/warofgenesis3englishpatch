"""Reversible local installer for the native English patch.

Compiles English opening, battle and tutorial members directly from a pristine,
user-owned official 1.04a game, and installs them into a separate test copy.
Never commits or redistributes proprietary game data.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "patch"))

import build_native_patch as bnp

OFFICIAL_ALPHA_SHA256 = bnp.OFFICIAL_ALPHA_SHA256
ALLOWED_EXTENSIONS = {".dll", ".flg", ".dlg"}
ALLOWED_FOLDERS = {"", "Flds", "Btls"}


class NativeInstallerError(ValueError):
    """Stop rather than guess about versions, paths or modified files."""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_game_not_running(target_game: Path) -> None:
    alpha = target_game / "alpha.dll"
    if alpha.is_file():
        try:
            with open(alpha, "r+b"):
                pass
        except OSError as exc:
            raise NativeInstallerError(
                f"Target game appears to be running ({alpha} is locked): {exc}"
            ) from exc


def validate_relative_path(relative_str: str) -> Path:
    p = Path(relative_str)
    if p.is_absolute():
        raise NativeInstallerError(f"Absolute path not allowed: {relative_str}")
    if any(part in ("..", ".") for part in p.parts):
        raise NativeInstallerError(f"Unsafe path traversal: {relative_str}")
    if p.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise NativeInstallerError(f"Non-allowed resource type: {relative_str}")
    folder = p.parts[0] if len(p.parts) > 1 else ""
    if folder not in ALLOWED_FOLDERS:
        raise NativeInstallerError(f"Non-allowed target directory: {folder}")
    return p


def validate_locations(source_game: Path, target_game: Path, state_dir: Path) -> None:
    source_resolved = source_game.resolve()
    target_resolved = target_game.resolve()
    state_resolved = state_dir.resolve()

    if source_resolved == target_resolved:
        raise NativeInstallerError("Source and target game directories must be separate")
    if state_resolved == source_resolved or state_resolved == target_resolved:
        raise NativeInstallerError("State directory must be separate from source and target installations")

    try:
        if state_resolved.is_relative_to(source_resolved) or state_resolved.is_relative_to(target_resolved):
            raise NativeInstallerError("State directory must reside outside source and target installations")
    except AttributeError:
        # Fallback for Python < 3.9
        pass

    try:
        if source_resolved.is_relative_to(state_resolved) or target_resolved.is_relative_to(state_resolved):
            raise NativeInstallerError("Game installations cannot reside inside the state directory")
    except AttributeError:
        pass


def verify_target_pristine_alpha(target_game: Path) -> bytes:
    alpha = target_game / "alpha.dll"
    if not alpha.is_file():
        raise NativeInstallerError(f"Pristine official alpha.dll not found in target: {alpha}")
    if alpha.is_symlink():
        raise NativeInstallerError(f"Symbolic links are not allowed in target: {alpha}")
    data = alpha.read_bytes()
    if digest(data) != OFFICIAL_ALPHA_SHA256:
        raise NativeInstallerError("Target alpha.dll does not match pristine official 1.04a baseline")
    return data


def install(
    source_game: Path,
    target_game: Path,
    state_dir: Path,
    *,
    with_engine: bool = False,
    without_first_battle: bool = False,
    without_tutorial: bool = False,
) -> dict:
    validate_locations(source_game, target_game, state_dir)
    check_game_not_running(target_game)

    # Reject pre-existing state
    journal_file = state_dir / "journal.json"
    if journal_file.exists():
        raise NativeInstallerError(
            f"Pre-existing installation state found at {state_dir}. "
            "Verify or uninstall existing installation first."
        )

    # Verify both source and target alpha.dll match official 1.04a pristine hash
    bnp.verify_alpha(source_game)
    verify_target_pristine_alpha(target_game)

    include_first_battle = not without_first_battle
    include_tutorial = not without_tutorial

    # Step 1: Pre-compile into a temporary directory
    with tempfile.TemporaryDirectory() as temp_base_str:
        temp_build_dir = Path(temp_base_str) / "build"
        build_manifest = bnp.build(
            source_game,
            temp_build_dir,
            experimental_engine=with_engine,
            include_first_battle=include_first_battle,
            include_tutorial=include_tutorial,
            archive_variant=False,
        )

        generated_files = build_manifest.get("generated_files", [])
        if not generated_files:
            raise NativeInstallerError("Compiler produced no files to install")

        # Step 2: Validate destination baselines & prepare file metadata
        file_records = []
        for entry in generated_files:
            rel_str = entry["path"]
            validate_relative_path(rel_str)
            target_path = target_game / rel_str
            if target_path.is_symlink():
                raise NativeInstallerError(f"Symbolic link detected at target: {target_path}")

            expected_source_hash = entry["source_sha256"]
            expected_output_hash = entry["output_sha256"]

            if target_path.is_file():
                current_hash = digest(target_path.read_bytes())
                if current_hash != expected_source_hash:
                    raise NativeInstallerError(
                        f"Target file {rel_str} has hash {current_hash}, "
                        f"expected pristine baseline {expected_source_hash}. Target may be already modified."
                    )
                existed_originally = True
            else:
                # File is absent in target. Verify target's packed original matches baseline.
                parts = rel_str.split("/")
                if len(parts) == 2:
                    folder, filename = parts
                    packed_data, _ = bnp.read_archive_member(target_game, folder, filename)
                    packed_hash = digest(packed_data)
                    if packed_hash != expected_source_hash:
                        raise NativeInstallerError(
                            f"Target packed member {rel_str} has hash {packed_hash}, "
                            f"expected baseline {expected_source_hash}."
                        )
                elif rel_str == "alpha.dll":
                    raise NativeInstallerError("Target alpha.dll missing")
                else:
                    raise NativeInstallerError(f"Unsupported loose override: {rel_str}")
                existed_originally = False

            backup_rel = f"backups/{rel_str}" if existed_originally else None
            file_records.append({
                "relative_path": rel_str,
                "existed_originally": existed_originally,
                "source_sha256": expected_source_hash,
                "installed_sha256": expected_output_hash,
                "backup_relative_path": backup_rel,
            })

        # Step 3: Create hash-verified backups
        state_dir.mkdir(parents=True, exist_ok=True)
        for rec in file_records:
            if rec["existed_originally"]:
                target_path = target_game / rec["relative_path"]
                backup_path = state_dir / rec["backup_relative_path"]
                backup_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target_path, backup_path)
                if digest(backup_path.read_bytes()) != rec["source_sha256"]:
                    raise NativeInstallerError(f"Backup hash verification failed for {rec['relative_path']}")

        # Step 4: Write persistent "installing" journal
        journal_data = {
            "kind": "native-patch-install-journal",
            "version": 1,
            "status": "installing",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "source_game": str(source_game.resolve()),
            "target_game": str(target_game.resolve()),
            "with_engine": with_engine,
            "include_first_battle": include_first_battle,
            "include_tutorial": include_tutorial,
            "files": file_records,
        }
        journal_file.write_text(json.dumps(journal_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        # Step 5: Replace target files with automatic rollback on error
        installed_rel_paths = []
        files_by_rel = {r["relative_path"]: r for r in file_records}
        try:
            for entry in generated_files:
                rel_str = entry["path"]
                built_source = temp_build_dir / rel_str
                dest_file = target_game / rel_str
                dest_file.parent.mkdir(parents=True, exist_ok=True)

                tmp_dest = dest_file.with_name(dest_file.name + ".tmp_install")
                shutil.copy2(built_source, tmp_dest)
                os.replace(tmp_dest, dest_file)

                # Verify installed file immediately
                if digest(dest_file.read_bytes()) != entry["output_sha256"]:
                    raise NativeInstallerError(f"Installed file verification failed for {rel_str}")
                installed_rel_paths.append(rel_str)
        except Exception as exc:
            # Perform automatic rollback of any files modified so far
            for rel_str in installed_rel_paths:
                rec = files_by_rel[rel_str]
                dest_file = target_game / rel_str
                if rec["existed_originally"]:
                    backup_path = state_dir / rec["backup_relative_path"]
                    if backup_path.is_file():
                        shutil.copy2(backup_path, dest_file)
                else:
                    if dest_file.is_file():
                        dest_file.unlink()
            raise NativeInstallerError(f"Installation failed during file write; rolled back: {exc}") from exc

        # Step 6: Mark journal "installed"
        journal_data["status"] = "installed"
        journal_data["completed_at"] = datetime.now(timezone.utc).isoformat()
        journal_file.write_text(json.dumps(journal_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "status": "installed",
        "target_game": str(target_game.resolve()),
        "state_directory": str(state_dir.resolve()),
        "with_engine": with_engine,
        "files_installed": len(file_records),
    }


def verify(target_game: Path, state_dir: Path) -> dict:
    journal_file = state_dir / "journal.json"
    if not journal_file.is_file():
        raise NativeInstallerError(f"Missing installation journal: {journal_file}")

    journal = json.loads(journal_file.read_text(encoding="utf-8"))
    if journal.get("status") != "installed":
        raise NativeInstallerError(f"Installation journal status is {journal.get('status')!r}, expected 'installed'")

    target_resolved = target_game.resolve()
    journal_target = Path(journal["target_game"]).resolve()
    if target_resolved != journal_target:
        raise NativeInstallerError(
            f"Target mismatch: journal targets {journal_target}, but verification was requested for {target_resolved}"
        )

    files = journal.get("files", [])
    verified_files = []
    for rec in files:
        rel_str = rec["relative_path"]
        target_path = target_game / rel_str
        if not target_path.is_file():
            raise NativeInstallerError(f"Installed file is missing from target: {rel_str}")
        if target_path.is_symlink():
            raise NativeInstallerError(f"Symbolic link detected at {target_path}")

        current_hash = digest(target_path.read_bytes())
        expected_installed_hash = rec["installed_sha256"]
        if current_hash != expected_installed_hash:
            raise NativeInstallerError(
                f"Installed file hash mismatch for {rel_str}: "
                f"expected {expected_installed_hash}, found {current_hash}"
            )

        if rec["existed_originally"]:
            backup_path = state_dir / rec["backup_relative_path"]
            if not backup_path.is_file():
                raise NativeInstallerError(f"Backup file is missing from state: {rec['backup_relative_path']}")
            backup_hash = digest(backup_path.read_bytes())
            if backup_hash != rec["source_sha256"]:
                raise NativeInstallerError(
                    f"Backup file hash mismatch for {rec['backup_relative_path']}: "
                    f"expected {rec['source_sha256']}, found {backup_hash}"
                )

        verified_files.append(rel_str)

    return {
        "status": "verified",
        "target_game": str(target_resolved),
        "files_verified": len(verified_files),
        "all_hashes_match": True,
    }


def uninstall(target_game: Path, state_dir: Path) -> dict:
    check_game_not_running(target_game)

    journal_file = state_dir / "journal.json"
    if not journal_file.is_file():
        raise NativeInstallerError(f"Missing installation journal: {journal_file}")

    journal = json.loads(journal_file.read_text(encoding="utf-8"))
    status = journal.get("status")
    if status not in ("installed", "installing", "uninstalling"):
        raise NativeInstallerError(f"Invalid journal status: {status!r}")

    target_resolved = target_game.resolve()
    journal_target = Path(journal["target_game"]).resolve()
    if target_resolved != journal_target:
        raise NativeInstallerError(
            f"Target mismatch: journal targets {journal_target}, but uninstall was requested for {target_resolved}"
        )

    files = journal.get("files", [])

    # Pre-verification check: inspect ALL files and backups BEFORE modifying anything
    for rec in files:
        rel_str = rec["relative_path"]
        target_path = target_game / rel_str
        if target_path.is_symlink():
            raise NativeInstallerError(f"Symbolic link detected at {target_path}")

        if rec["existed_originally"]:
            backup_path = state_dir / rec["backup_relative_path"]
            if not backup_path.is_file():
                raise NativeInstallerError(f"Cannot uninstall: backup is missing for {rel_str}")
            if digest(backup_path.read_bytes()) != rec["source_sha256"]:
                raise NativeInstallerError(f"Cannot uninstall: backup hash mismatch for {rel_str}")

            if target_path.is_file():
                current_hash = digest(target_path.read_bytes())
                # If target has neither installed hash nor original hash, it was modified post-install
                if current_hash != rec["installed_sha256"] and current_hash != rec["source_sha256"]:
                    raise NativeInstallerError(
                        f"File {rel_str} was modified after installation (hash {current_hash} "
                        f"does not match installed {rec['installed_sha256']}). Stopping without overwriting edits."
                    )
        else:
            if target_path.is_file():
                current_hash = digest(target_path.read_bytes())
                if current_hash != rec["installed_sha256"]:
                    raise NativeInstallerError(
                        f"File {rel_str} was modified after installation (hash {current_hash} "
                        f"does not match installed {rec['installed_sha256']}). Stopping without overwriting edits."
                    )

    # Mark journal uninstalling
    journal["status"] = "uninstalling"
    journal_file.write_text(json.dumps(journal, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Restore phase
    restored_count = 0
    removed_count = 0
    for rec in files:
        rel_str = rec["relative_path"]
        target_path = target_game / rel_str
        if rec["existed_originally"]:
            backup_path = state_dir / rec["backup_relative_path"]
            tmp_restore = target_path.with_name(target_path.name + ".tmp_uninstall")
            shutil.copy2(backup_path, tmp_restore)
            os.replace(tmp_restore, target_path)
            if digest(target_path.read_bytes()) != rec["source_sha256"]:
                raise NativeInstallerError(f"Restored file {rel_str} failed hash verification")
            restored_count += 1
        else:
            if target_path.is_file():
                target_path.unlink()
                removed_count += 1

    # Cleanup backup state only after all restorations complete
    shutil.rmtree(state_dir)

    return {
        "status": "uninstalled",
        "target_game": str(target_resolved),
        "files_restored": restored_count,
        "files_removed": removed_count,
        "state_deleted": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    install_parser = subparsers.add_parser("install", help="Install English patch into target test copy")
    install_parser.add_argument("--source-game", type=Path, required=True, help="Path to pristine official 1.04a game")
    install_parser.add_argument("--target-game", type=Path, required=True, help="Path to disposable test copy")
    install_parser.add_argument("--state", type=Path, required=True, help="Path to state/backup directory")
    install_parser.add_argument("--with-engine", action="store_true", help="Explicitly include modified alpha.dll")
    install_parser.add_argument("--without-first-battle", action="store_true", help="Omit Cardis battle dialogue")
    install_parser.add_argument("--without-tutorial", action="store_true", help="Omit tutorial dialogue")

    verify_parser = subparsers.add_parser("verify", help="Verify integrity of installed target and backups")
    verify_parser.add_argument("--target-game", type=Path, required=True, help="Path to target test copy")
    verify_parser.add_argument("--state", type=Path, required=True, help="Path to state/backup directory")

    uninstall_parser = subparsers.add_parser("uninstall", help="Reversibly uninstall patch and restore target copy")
    uninstall_parser.add_argument("--target-game", type=Path, required=True, help="Path to target test copy")
    uninstall_parser.add_argument("--state", type=Path, required=True, help="Path to state/backup directory")

    args = parser.parse_args()

    try:
        if args.command == "install":
            result = install(
                args.source_game,
                args.target_game,
                args.state,
                with_engine=args.with_engine,
                without_first_battle=args.without_first_battle,
                without_tutorial=args.without_tutorial,
            )
        elif args.command == "verify":
            result = verify(args.target_game, args.state)
        elif args.command == "uninstall":
            result = uninstall(args.target_game, args.state)
        else:
            parser.exit(2, f"Unknown command: {args.command}\n")
    except (NativeInstallerError, bnp.NativePatchError, OSError) as exc:
        parser.exit(2, f"Native installer error: {exc}\n")

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
