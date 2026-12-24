"""Prepare and assess a human-completed Milestone 4 gameplay acceptance matrix.

This is not a gameplay automation tool. A PASS is a tester assertion, never a
claim by CI that the original game was run. Avoid personal paths and save data.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from native_release import revision_for, ReleaseBundleError

SCHEMA = "genesis3-native-milestone4-acceptance-v1"
GATES = (
    ("baseline", "Official 1.04a source baseline and original target confirmed"),
    ("release_package", "Code-only release ZIP independently SHA-256 verified"),
    ("install", "Final released installer installs native resources"),
    ("graphics_16bit", "Both supported launch modes initialize 16-bit DirectDraw without the color-depth error"),
    ("verify", "All installed target files and retained backups hash-verified"),
    ("opening", "Opening English, speaker controls and page changes visible"),
    ("first_battle", "Cardis first-battle English renders correctly"),
    ("tutorial", "Tutorial dialogue/controls render correctly"),
    ("episode_2", "Episode 2 starts without any CD prompt"),
    ("episode_3", "Episode 3 starts without any CD prompt"),
    ("chapter_change", "Mid-game chapter boundary works without CD prompt"),
    ("save_reload", "Save, exit, restart and reload continue successfully"),
    ("uninstall", "Uninstall restores original hashes and absent-file state"),
    ("windows_10", "Windows 10 supported setup and gameplay smoke test"),
    ("cd_audio", "Original CD-DA music audibly plays and loops in-game without mounted CD or disc swap"),
    ("scope", "Partial English coverage and unsupported features disclosed"),
)


class AcceptanceError(ValueError):
    pass


def new_template(revision: str) -> dict:
    if not re.fullmatch(r"[0-9a-fA-F]{40}", revision):
        raise AcceptanceError("Use a full Git commit revision")
    return {
        "schema": SCHEMA,
        "revision": revision.lower(),
        "environment": {
            "windows_version": "",
            "game_version": "Part 1 official 1.04a",
            "installer_mode": "native patch (opt-in static engine)",
        },
        "cases": [
            {"id": name, "status": "pending", "evidence": "", "notes": ""}
            for name, _ in GATES
        ],
        "warning": (
            "Human-entered evidence only. No private paths, save files, "
            "game binaries, registry exports or identifying personal data."
        ),
    }


def inspect(data: dict) -> dict:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise AcceptanceError("Unrecognized Milestone 4 acceptance format")
    if not isinstance(data.get("revision"), str) or not re.fullmatch(r"[0-9a-f]{40}", data["revision"]):
        raise AcceptanceError("Missing or invalid full revision")
    env = data.get("environment")
    if not isinstance(env, dict) or env.get("game_version") != "Part 1 official 1.04a":
        raise AcceptanceError("Game version must identify official Part 1 1.04a")
    cases = data.get("cases")
    if not isinstance(cases, list) or [v.get("id") for v in cases if isinstance(v, dict)] != [x[0] for x in GATES]:
        raise AcceptanceError("Acceptance gates missing, repeated or out of order")
    pending, failed, passed = [], [], []
    for row, (name, label) in zip(cases, GATES):
        if not isinstance(row, dict) or set(row) != {"id", "status", "evidence", "notes"}:
            raise AcceptanceError(f"Malformed acceptance gate: {name}")
        status = row["status"]
        evidence = row["evidence"]
        if status not in ("pending", "pass", "fail") or not isinstance(evidence, str):
            raise AcceptanceError(f"Invalid status/evidence for {name}")
        if not isinstance(row["notes"], str):
            raise AcceptanceError(f"Invalid notes for {name}")
        if status == "pass" and len(evidence.strip()) < 8:
            raise AcceptanceError(
                f"Cannot mark {name} as passed without a meaningful evidence description"
            )
        if status == "pass":
            passed.append(name)
        elif status == "fail":
            failed.append(name)
        else:
            pending.append(name)
    ready = (
        not pending and not failed
        and bool(str(env.get("windows_version", "")).strip())
    )
    return {
        "status": "human-asserted-ready-for-review" if ready else "not-ready",
        "revision": data["revision"],
        "total_gates": len(GATES),
        "manual_pass_claims": len(passed),
        "pending": pending,
        "failed": failed,
        "environment_documented": bool(str(env.get("windows_version", "")).strip()),
        "all_manual_gates_claimed_pass": ready,
        "independent_gameplay_verification_by_tool": False,
        "release_approved_automatically": False,
    }


def write_new(output: Path, data: dict) -> None:
    if output.exists():
        raise AcceptanceError(f"Refusing to overwrite acceptance file: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    template = sub.add_parser("template", help="Create an all-pending human QA checklist")
    template.add_argument("--output", required=True, type=Path)
    template.add_argument("--revision", help="Git SHA; automatic from checkout otherwise")
    check = sub.add_parser("check", help="Validate human-entered results")
    check.add_argument("--file", type=Path, required=True)
    check.add_argument("--allow-pending", action="store_true", help="CI template-format validation only")
    args = parser.parse_args()
    try:
        if args.action == "template":
            data = new_template(args.revision or revision_for(Path(__file__).resolve().parents[1]))
            write_new(args.output, data)
            result = inspect(data)
        else:
            data = json.loads(args.file.read_text(encoding="utf-8"))
            result = inspect(data)
    except (AcceptanceError, ReleaseBundleError, ValueError, OSError) as exc:
        parser.exit(2, f"Acceptance check failed: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.action == "check" and not args.allow_pending and not result["all_manual_gates_claimed_pass"]:
        parser.exit(1, "Milestone 4 acceptance has pending or failed manual gates.\n")


if __name__ == "__main__":
    main()
