"""Prepare OFFLINE OpenAI Batch API requests for the native text review pipeline.

This utility only reads the versioned inventory and writes ONE local JSONL
request, without network calls, keys, API usage, game binaries, DLL edits,
or scheduled jobs. The generated file may later be submitted to /v1/batches
after explicit cost and authorization checks and the CD-DA priority gate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from translation_workflow import (  # noqa: E402
    make_batch, sources, load_inventory, TranslationWorkflowError, TOKEN,
)

ROLES = {
    "draft": "agents/translator_ko_en.md",
    "semantic": "agents/semantic_ko_reviewer.md",
    "voice": "agents/voice_en_reviewer.md",
}
MODELS = ("gpt-6-luna", "gpt-6.1-terra", "gpt-6.1-sol")


class OpenAIPilotError(ValueError):
    pass


def validate_proposals(proposals: dict, originals: list[dict]) -> list[dict]:
    if not isinstance(proposals, dict) or set(proposals) != {"entries"}:
        raise OpenAIPilotError("Proposals must have exactly one 'entries' array")
    rows = proposals["entries"]
    if not isinstance(rows, list) or len(rows) != len(originals):
        raise OpenAIPilotError("Proposal count differs from complete source packet")
    expected = {r["occurrence_id"]: r for r in originals}
    if len(expected) != len(originals):
        raise OpenAIPilotError("Duplicate canonical occurrence IDs")
    seen = set()
    out = []
    for candidate in rows:
        if not isinstance(candidate, dict) or set(candidate) != {"id", "en", "note"}:
            raise OpenAIPilotError("Malformed proposal item; expected id/en/note")
        key = candidate["id"]
        if not isinstance(key, str) or key not in expected or key in seen:
            raise OpenAIPilotError(f"Invalid, duplicate or unknown proposal ID: {key}")
        seen.add(key)
        english = candidate["en"]
        if not isinstance(english, str) or not english:
            raise OpenAIPilotError(f"Empty or malformed translation: {key}")
        if not isinstance(candidate["note"], str):
            raise OpenAIPilotError(f"Invalid translator note: {key}")
        try:
            encoded = english.encode("ascii")
        except UnicodeEncodeError as exc:
            raise OpenAIPilotError(f"Non-ASCII English: {key}") from exc
        if any(byte < 32 or byte == 127 for byte in encoded):
            raise OpenAIPilotError(f"Literal control byte in English: {key}")
        if len(encoded) > expected[key]["source_byte_budget"]:
            raise OpenAIPilotError(f"Overlong English for source field: {key}")
        if TOKEN.findall(english) != expected[key]["control_tokens"]:
            raise OpenAIPilotError(f"Control sequence changed: {key}")
        out.append({
            "occurrence_id": key,
            "korean": expected[key]["source"],
            "source_sha256": expected[key]["source_sha256"],
            "english": english,
            "translator_note": candidate["note"],
            "speaker_attribution": expected[key]["speaker_attribution"],
            "control_tokens": expected[key]["control_tokens"],
            "source_byte_budget": expected[key]["source_byte_budget"],
        })
    if seen != set(expected):
        raise OpenAIPilotError("Missing translated occurrence")
    # Return sorted back to the original review packet for stable critic input.
    by_id = {entry["occurrence_id"]: entry for entry in out}
    return [by_id[item["occurrence_id"]] for item in originals]


def make_request(
    member: str, stage: str, model: str, *,
    proposals: dict | None = None, max_records: int = 60
) -> dict:
    if stage not in ROLES:
        raise OpenAIPilotError("Unknown agent role")
    if model not in MODELS:
        raise OpenAIPilotError("Unsupported model identifier")
    source = make_batch(member, sources(), load_inventory(), limit=max_records)
    original = source["entries"]
    if stage == "draft":
        if proposals is not None:
            raise OpenAIPilotError("Draft stage cannot receive prior translations")
        records = [{
            "id": x["occurrence_id"],
            "ko": x["source"],
            "max_english_bytes": x["source_byte_budget"],
            "control_tokens": x["control_tokens"],
            "speaker": x["speaker_attribution"],
            "source_hash": x["source_sha256"],
            "type": x["source_kind"],
            "mapping_evidence": x["mapping_evidence"],
        } for x in original]
    else:
        if proposals is None:
            raise OpenAIPilotError("Reviewer stage requires a complete checked draft JSON")
        records = validate_proposals(proposals, original)

    instructions = (ROOT / ROLES[stage]).read_text(encoding="utf-8")
    # A small, checked catalogue, rather than arbitrary context from the
    # user's other accounts, is supplied as reference for this stage.
    context = {
        "game": "The War of Genesis III Part 1, original Korean PC 1.04a",
        "task": stage,
        "member": member,
        "scope": "Text proposal or read-only review; never an accepted game patch",
        "records": records,
        "source_order_note": "File order may not equal narrative order.",
        "glossary_rule": "Follow project glossary; flag unresolved transliterations.",
        "voice_rule": "Do not invent a speaker where none was verified.",
    }
    payload = {
        "custom_id": hashlib.sha256(
            (stage + ":" + member + ":" + model + ":" +
             json.dumps(context, ensure_ascii=False, sort_keys=True)).encode("utf-8")
        ).hexdigest()[:32],
        "method": "POST",
        "url": "/v1/responses",
        "body": {
            "model": model,
            "instructions": instructions,
            "input": json.dumps(context, ensure_ascii=False, separators=(",", ":")),
            "max_output_tokens": 12000 if stage == "draft" else 8000,
        },
    }
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--member", required=True)
    parser.add_argument("--stage", choices=tuple(ROLES), default="draft")
    parser.add_argument("--model", choices=MODELS, default="gpt-6.1-terra")
    parser.add_argument("--proposals", type=Path)
    parser.add_argument("--max-records", type=int, default=60)
    parser.add_argument("--output", type=Path, required=True,
                        help="New local JSONL file; refuses overwrite")
    args = parser.parse_args()
    try:
        if args.output.exists() or args.output.is_symlink():
            raise OpenAIPilotError("Refusing to overwrite existing Batch request")
        if args.stage != "draft" and args.proposals is None:
            raise OpenAIPilotError("Reviewers require --proposals")
        if args.proposals is not None and (not args.proposals.is_file()
                                           or args.proposals.is_symlink()):
            raise OpenAIPilotError("Missing or linked proposals file")
        proposals = None if args.proposals is None else json.loads(
            args.proposals.read_text(encoding="utf-8")
        )
        packet = make_request(args.member, args.stage, args.model,
                              proposals=proposals, max_records=args.max_records)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(packet, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    except (OpenAIPilotError, TranslationWorkflowError, OSError, ValueError,
            UnicodeError, KeyError) as exc:
        parser.exit(2, f"Offline agent request preparation failed: {exc}\n")
    print(json.dumps({
        "state": "OFFLINE_REQUEST_ONLY_NO_API_CALL_NO_CHARGE",
        "stage": args.stage, "model": args.model,
        "member": args.member,
        "request_id": packet["custom_id"],
        "output_file": str(args.output),
        "background_agent_running": False,
        "game_modified": False,
        "soundtrack_gate": "still_required_before_submitting_translation_jobs",
    }, indent=2))


if __name__ == "__main__":
    main()
