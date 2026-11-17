"""Safely select one of four user-owned episode CD-DA soundtracks before launch.

This is an explicitly invoked pre-launch selector, NOT automatic hot
switching inside a running game. Never point this at the pristine game.
Reuses the existing hash-verified native_cd_audio install journal.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

import native_cd_audio as audio

DISC_IDS = (0, 1, 2, 3)
TEMPLATE_DEFAULT = r"C:\Temp\Genesis3-private-CDDA-Disc{disc}"


class MusicSwitchError(ValueError):
    pass


def directory_for(template: str, disc: int) -> Path:
    if disc not in DISC_IDS or template.count("{disc}") != 1:
        raise MusicSwitchError("A single {disc} token is required for Discs 0–3")
    return Path(template.replace("{disc}", str(disc)))


def track_identity(rows: list[dict]) -> tuple:
    return tuple(
        (r["name"].lower(), r["size"], r["sha256"])
        for r in rows
    )


def state_track_identity(journal: dict) -> tuple:
    return tuple(
        (r["name"].split("/", 1)[1].lower(), r["bytes"], r["sha256"])
        for r in journal["files"] if r["name"] != "winmm.dll"
    )


def inspect_sources(template: str) -> dict[int, list[dict]]:
    available = {}
    for disc in DISC_IDS:
        folder = directory_for(template, disc)
        if not folder.is_dir() or audio.linked(folder):
            raise MusicSwitchError(f"Private tracks for Disc {disc} are missing or linked: {folder}")
        records = audio.scan_tracks(folder)
        if disc == 0 and len(records) == 3:
            pass  # user reported three tracks; other layouts may also be valid
        available[disc] = records
    return available


def identify_current(journal: dict, sources: dict[int, list[dict]]) -> int:
    current = state_track_identity(journal)
    found = [disc for disc, records in sources.items()
             if track_identity(records) == current]
    if len(found) != 1:
        raise MusicSwitchError(
            "Cannot uniquely match currently installed tracks to one of the four "
            "private original-disc folders. Do not uninstall or overwrite any music."
        )
    return found[0]


def running_game_windows() -> bool:
    """Conservative process check. Errors block modification on Windows."""
    if sys.platform != "win32":
        return False
    try:
        p = subprocess.run(
            ["tasklist.exe", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=15, check=True,
        )
    except (OSError, subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
        raise MusicSwitchError("Cannot confirm the game is stopped; refusing audio changes") from exc
    reader = csv.reader(io.StringIO(p.stdout))
    names = {row[0].casefold() for row in reader if row}
    return any(
        name.startswith(("g3launch", "genesis3", "g3part"))
        and name.endswith(".exe")
        for name in names
    )


def preflight(game: Path, state: Path, wrapper: Path, template: str) -> dict:
    game, _, wrapper, state = audio.separate(game, None, wrapper, state)
    # Force a separately named disposable test copy; never silently modify
    # the original owned game, even if the user supplied an incorrect path.
    if not game.name.casefold().endswith("_nativetest"):
        raise MusicSwitchError(
            "Refusing original/unknown game directory: use a copy whose "
            "folder name ends in _NativeTest"
        )
    sources = inspect_sources(template)
    wrapper_info = audio.verify_pe32_winmm(wrapper)
    if (game / "winmm.dll").exists() and not state.exists():
        raise MusicSwitchError("Unjournaled winmm.dll exists; do not overwrite it")
    current = None
    if state.exists():
        audio.verify(game, state)
        journal = audio.read_state(game, state)
        if wrapper_info["sha256"] != journal["files"][0]["sha256"]:
            raise MusicSwitchError("Private wrapper does not match installed winmm.dll")
        current = identify_current(journal, sources)
    else:
        if (game / "Music").exists():
            raise MusicSwitchError("An existing Music folder is present without a valid audio journal")
    return {
        "current_disc": current,
        "source_sets": sources,
        "wrapper_sha256": wrapper_info["sha256"],
        "game": game,
        "wrapper": wrapper,
        "state": state,
    }


def select(game: Path, state: Path, wrapper: Path, template: str,
           target: int, apply: bool) -> dict:
    if target not in DISC_IDS:
        raise MusicSwitchError("Only Disc 0, 1, 2 or 3 is supported")
    report = preflight(game, state, wrapper, template)
    previous = report["current_disc"]
    result = {
        "status": "selection-planned" if not apply else "selection-verified",
        "current_disc": previous,
        "target_disc": target,
        "target_tracks": len(report["source_sets"][target]),
        "user_audio_private": True,
        "game_running_check_passed": False,
        "music_playback_verified": False,
        "automatic_mid-game_track_switching": False,
    }
    if not apply:
        return result
    if running_game_windows():
        raise MusicSwitchError("Game is running. Exit before switching CD soundtracks.")
    result["game_running_check_passed"] = True
    if previous == target:
        result["status"] = "already-selected-verified"
        return result
    game_path = report["game"]
    state_path = report["state"]
    wrapper_path = report["wrapper"]
    target_dir = directory_for(template, target)
    if previous is not None:
        # The first reversible operation can fail closed when hashes changed.
        audio.uninstall(game_path, state_path)
    try:
        installed = audio.install(game_path, target_dir, wrapper_path, state_path)
        result["installed_file_hashes_verified"] = installed["files_verified"]
    except Exception as exc:
        if previous is None:
            raise MusicSwitchError(f"Audio install failed and no prior disc was installed: {exc}") from exc
        # Roll back the previous disc from the same original private folder,
        # but only if the new installer did not retain an incomplete journal.
        try:
            if state_path.exists():
                raise MusicSwitchError("New audio stage left a journal; manual recovery required")
            audio.install(game_path, directory_for(template, previous), wrapper_path, state_path)
        except Exception as rollback:
            raise MusicSwitchError(
                f"New audio failed ({exc}); restoring previous Disc {previous} failed ({rollback}). "
                "Preserve the game and audio journal for manual recovery."
            ) from exc
        raise MusicSwitchError(
            f"Switch to Disc {target} failed; Disc {previous} was restored and verified: {exc}"
        ) from exc
    return result


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, required=True)
    p.add_argument("--state", type=Path, required=True)
    p.add_argument("--wrapper", type=Path, required=True,
                   help="Separately obtained x86 Direct-WinMM winmm.dll")
    p.add_argument("--tracks-template", default=TEMPLATE_DEFAULT,
                   help="Absolute private track path with one literal {disc} placeholder")
    p.add_argument("--disc", type=int, required=True, choices=DISC_IDS,
                   help="0 = installation/prologue, 1–3 = episode soundtracks")
    p.add_argument("--apply", action="store_true",
                   help="Without this flag, only inspect and report planned changes")
    args = p.parse_args()
    try:
        result = select(args.game, args.state, args.wrapper, args.tracks_template,
                        args.disc, args.apply)
    except (MusicSwitchError, audio.CDAudioError, OSError, ValueError) as exc:
        p.exit(2, f"CD audio selection blocked: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
