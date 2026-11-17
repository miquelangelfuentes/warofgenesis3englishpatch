"""Audit a first opening-scene English voice-revision pilot without editing the game.

Matches original Korean and attributed speakers from the active catalogue,
measures EXACT 1.04a fixed-field capacity using the same envelope convention
as build_native_patch.opening_replacements(), and preserves original control
tokens. No editorial PASS, DLL, or playtest is claimed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "patch"))

from opening_story_dialogue import (  # noqa: E402
    OPENING_SPEAKER_BY_RECORD,
    OPENING_SPEAKER_NAME_MAP,
    OPENING_STORY_MAP,
)

PILOT = ROOT / "reference" / "translation-review" / "opening_voice_pilot.json"
SCHEMA = "genesis3-opening-voice-pilot-v1"
DECISIONS = {"revise", "retain", "terminology-hold"}
CONTROL = re.compile(r"/(?:n|d\d+|s\d+|m\d+)")


class OpeningVoiceAuditError(ValueError):
    pass


def audit(pilot: dict) -> dict:
    if not isinstance(pilot, dict) or pilot.get("schema") != SCHEMA:
        raise OpeningVoiceAuditError("Unexpected pilot schema")
    if pilot.get("source_catalogue") != "patch/catalogue/opening.json":
        raise OpeningVoiceAuditError("Pilot source catalogue changed")
    entries = pilot.get("entries")
    if not isinstance(entries, list) or not entries:
        raise OpeningVoiceAuditError("No pilot entries")

    original = {}
    for korean, english, label in OPENING_STORY_MAP:
        if label in original:
            raise OpeningVoiceAuditError(f"Duplicated active catalogue label: {label}")
        original[label] = (korean, english)

    seen = set()
    checked = []
    for row in entries:
        if not isinstance(row, dict) or set(row) != {
            "context", "speaker", "decision", "priority", "english",
            "meaning_note", "voice_note"
        }:
            raise OpeningVoiceAuditError("Malformed candidate record")
        context = row["context"]
        if context in seen or context not in original:
            raise OpeningVoiceAuditError(f"Duplicate or unknown opening record: {context}")
        seen.add(context)
        try:
            record_number = int(context.split(" ")[1])
            original_speaker = OPENING_SPEAKER_BY_RECORD[record_number]
            speaker = OPENING_SPEAKER_NAME_MAP[original_speaker]
        except (KeyError, IndexError, ValueError) as exc:
            raise OpeningVoiceAuditError(f"Missing attributed speaker: {context}") from exc
        if row["speaker"] != speaker:
            raise OpeningVoiceAuditError(f"Attribution mismatch: {context}")
        if row["decision"] not in DECISIONS:
            raise OpeningVoiceAuditError(f"Invalid editorial decision: {context}")
        if row["priority"] not in ("critical", "high", "medium", "reference"):
            raise OpeningVoiceAuditError(f"Invalid editorial priority: {context}")
        if not isinstance(row["meaning_note"], str) or len(row["meaning_note"].strip()) < 20:
            raise OpeningVoiceAuditError(f"Meaning note missing: {context}")
        if not isinstance(row["voice_note"], str) or len(row["voice_note"].strip()) < 20:
            raise OpeningVoiceAuditError(f"Character-voice note missing: {context}")
        if row["decision"] == "revise":
            if not isinstance(row["english"], str) or not row["english"]:
                raise OpeningVoiceAuditError(f"Missing English revision: {context}")
        elif row["english"] is not None:
            raise OpeningVoiceAuditError(f"Retain/hold entries must not silently change text: {context}")

        korean, current = original[context]
        proposal = row["english"] if row["decision"] == "revise" else current

        source_bytes = (
            b"/m0[" + original_speaker.encode("cp949") +
            b"]/m1/n" + korean.encode("cp949") + b"\0"
        )
        target_prefix = b"/m0" + speaker.encode("ascii") + b"/m1/n"
        capacity = len(source_bytes) - len(target_prefix) - 1
        try:
            candidate_bytes = proposal.encode("ascii")
        except UnicodeEncodeError as exc:
            raise OpeningVoiceAuditError(f"Non-ASCII candidate: {context}") from exc
        if any(code < 32 or code == 127 for code in candidate_bytes):
            raise OpeningVoiceAuditError(f"Literal newline/control byte: {context}")
        if len(candidate_bytes) > capacity:
            raise OpeningVoiceAuditError(
                f"Opening record exceeds fixed capacity: {context}; "
                f"{len(candidate_bytes)} > {capacity}"
            )
        source_controls = CONTROL.findall(korean)
        proposal_controls = CONTROL.findall(proposal)
        if source_controls != proposal_controls:
            raise OpeningVoiceAuditError(
                f"Source control-token sequence differs: {context}; "
                f"expected {source_controls!r}, got {proposal_controls!r}"
            )
        if row["decision"] == "revise" and current == proposal:
            raise OpeningVoiceAuditError(f"Revision equals existing translation: {context}")
        checked.append({
            "context": context,
            "speaker": speaker,
            "decision": row["decision"],
            "priority": row["priority"],
            "source": korean,
            "source_field_sha256": hashlib.sha256(source_bytes).hexdigest(),
            "source_field_bytes": len(source_bytes),
            "source_controls": source_controls,
            "english_before": current,
            "english_candidate": proposal,
            "english_candidate_bytes": len(candidate_bytes),
            "capacity_bytes": capacity,
            "headroom_bytes": capacity - len(candidate_bytes),
            "meaning_note": row["meaning_note"],
            "voice_note": row["voice_note"],
            "technical_fit_only": True,
            "independent_bilingual_review": "pending",
            "independent_voice_review": "pending",
            "runtime_playtest": "pending",
        })
    return {
        "schema": "genesis3-opening-voice-audit-result-v1",
        "state": "technically-checked-editorial-drafts-not-installed",
        "source": str(PILOT.relative_to(ROOT)),
        "record_count": len(checked),
        "revised_drafts": sum(row["decision"] == "revise" for row in checked),
        "retained_examples": sum(row["decision"] == "retain" for row in checked),
        "terminology_holds": sum(row["decision"] == "terminology-hold" for row in checked),
        "all_candidate_byte_constraints_pass": True,
        "all_original_control_sequences_preserved": True,
        "independent_editorial_reviews_completed": False,
        "changes_promoted_to_active_catalogue": False,
        "gameplay_tested": False,
        "records": checked,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, default=PILOT)
    parser.add_argument("--output", type=Path, help="New, private JSON report (never overwrites)")
    args = parser.parse_args()
    try:
        pilot = json.loads(args.pilot.read_text(encoding="utf-8"))
        report = audit(pilot)
        if args.output:
            if args.output.exists():
                raise OpeningVoiceAuditError("Refusing to overwrite a previous editorial review report")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8"
            )
        print(json.dumps({
            key: report[key] for key in (
                "state", "record_count", "revised_drafts", "retained_examples",
                "terminology_holds", "all_candidate_byte_constraints_pass",
                "all_original_control_sequences_preserved",
                "independent_editorial_reviews_completed",
                "changes_promoted_to_active_catalogue", "gameplay_tested",
            )
        }, ensure_ascii=False, indent=2))
        for item in report["records"]:
            print(f"{item['context']:>10} | {item['decision']:<16} "
                  f"| {item['english_candidate_bytes']:>3}/{item['capacity_bytes']:<3} "
                  f"| {item['speaker']}")
    except (OpeningVoiceAuditError, OSError, ValueError, UnicodeError, KeyError) as exc:
        parser.exit(2, f"Opening character-voice pilot failed: {exc}\n")


if __name__ == "__main__":
    main()
