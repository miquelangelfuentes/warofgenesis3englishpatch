"""Plan and gate English localization work from the committed original-text inventory.

This tool never launches a game, modifies original files, applies translations,
or treats an automatic check as a linguistic or gameplay approval.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from inventory import load_inventory

SCHEMA = "genesis3-localization-review-batch-v1"
ROLES = ("semantic", "character_voice", "terminology", "technical", "final_editor")
TOKEN = re.compile(r"/[A-Za-z][0-9]*|%(?:\d+\$)?[ds]")
HANGUL = re.compile(r"[\uac00-\ud7a3]")
HANGUL_RUN = re.compile(r"[\uac00-\ud7a3]+")
ALLOWED = {"pending", "pass", "fail"}


class TranslationWorkflowError(ValueError):
    pass


def sources(root: Path = ROOT) -> list[dict]:
    source_file = root / "reference" / "candidate-audit" / "unique_sources.json"
    records = json.loads(source_file.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise TranslationWorkflowError("Missing deduplicated candidate inventory")
    seen = set()
    for row in records:
        if not isinstance(row, dict) or row["id"] in seen:
            raise TranslationWorkflowError("Duplicate/malformed source candidate")
        seen.add(row["id"])
    return records


def summary(rows: list[dict]) -> dict:
    coverage = Counter()
    category = Counter()
    folders = Counter()
    first_folder = Counter()
    syllables = 0
    word_runs = 0
    occurrences = 0
    for row in rows:
        coverage[row["coverage"]] += 1
        category[row["kind"]] += 1
        syllables += len(HANGUL.findall(row["source"]))
        word_runs += len(HANGUL_RUN.findall(row["source"]))
        occurrences += len(row["occurrences"])
        first_folder[row["occurrences"][0].split("/")[0]] += 1
        for where in row["occurrences"]:
            folders[where.split("/")[0]] += 1
    return {
        "status": "planning-estimate-not-translation-completion",
        "unique_candidates": len(rows),
        "candidate_occurrences": occurrences,
        "coverage_evidence_unique": dict(sorted(coverage.items())),
        "source_categories_unique": dict(sorted(category.items())),
        "occurrences_by_archive": dict(sorted(folders.items())),
        "unique_sources_by_first_archive": dict(sorted(first_folder.items())),
        "hangul_syllables_unique": syllables,
        "hangul_word_runs_unique": word_runs,
        "word_count_caveat": (
            "Hangul word runs are separated by spaces/control characters; "
            "not a linguistically segmented Korean word count."
        ),
        "not_in_corpus": [
            "unreconciled Dats/Chars/Eps data",
            "executable strings", "text in graphics",
            "disc-specific variants", "uncaptured encoding or terminators",
        ],
        "playtested": False,
        "approved_for_automatic_promotion": False,
    }


def group_priority(row: dict) -> str:
    if row["flags"]:
        return "boundary-or-format-investigation"
    if row["coverage"] == "full-pattern-match":
        return "review-existing-translation"
    if row["kind"] == "dialogue-alternate-controls":
        return "special-controls-research"
    if row["coverage"] == "partial-pattern-match":
        return "translate-complete-record-and-compare-existing-fragments"
    if row["kind"] == "dialogue-record":
        return "bilingual-dialogue-and-character-voice"
    if row["kind"] == "label-or-short-text":
        return "terminology-and-layout"
    return "contextual-translation"


def make_batch(member: str, rows: list[dict], inventory: dict[str, dict],
               *, limit: int = 60) -> dict:
    if not re.fullmatch(r"(?:Flds/[0-9]{4}\.flg|Btls/[0-9]{4}\.dlg|Chps/[0-9]{4}\.[A-Za-z0-9]+)", member):
        raise TranslationWorkflowError("Supply one safe Flds/Btls/Chps member path")
    if not 1 <= limit <= 250:
        raise TranslationWorkflowError("Review batch size must be 1–250")
    work = []
    for item in rows:
        for where in item["occurrences"]:
            if where.split(":")[0] == member:
                original = inventory.get(where)
                if original is None or original["source"] != item["source"]:
                    raise TranslationWorkflowError(f"Candidate vs canonical inventory mismatch: {where}")
                budget = original["byte_budget"]
                source = item["source"]
                encoded = source.encode("cp949")
                if len(encoded) != budget:
                    raise TranslationWorkflowError(f"CP949 source width mismatch: {where}")
                work.append({
                    "occurrence_id": where,
                    "source_group_id": item["id"],
                    "source_sha256": hashlib.sha256(encoded).hexdigest(),
                    "source": source,
                    "source_byte_budget": budget,
                    "source_kind": item["kind"],
                    "control_tokens": TOKEN.findall(source),
                    "mapping_evidence": item["coverage"],
                    "flags": list(item["flags"]),
                    "workstream": group_priority(item),
                    "repeats_across": len(item["occurrences"]),
                    "speaker_attribution": "not-verified",
                    "english": "",
                    "drafter": "",
                    "review": {role: {"status": "pending", "reviewer": "", "note": ""}
                               for role in ROLES},
                })
    work.sort(key=lambda row: int(row["occurrence_id"].rsplit(":", 1)[1], 16))
    if not work:
        raise TranslationWorkflowError(f"No candidate dialogue found in {member}")
    if len(work) > limit:
        raise TranslationWorkflowError(
            f"{member} has {len(work)} candidates; choose a smaller member or "
            f"raise --limit to at least {len(work)} (maximum 250)"
        )
    return {
        "schema": SCHEMA,
        "member": member,
        "entries": work,
        "safety": (
            "All original IDs, Korean source text, widths and tokens are immutable. "
            "Do not guess a Btls speaker. Multiple occurrences need separate context checks. "
            "Linguistic approval is a human/editorial assertion, never gameplay verification."
        ),
        "generated_game_files": False,
    }


def check_batch(data: dict, rows: list[dict], inventory: dict[str, dict]) -> dict:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise TranslationWorkflowError("Invalid localization review format")
    recorded = data.get("entries")
    if not isinstance(recorded, list) or not recorded or len(recorded) > 250:
        raise TranslationWorkflowError("Invalid review batch entries")
    expected = make_batch(data.get("member", ""), rows, inventory, limit=250)
    canonical = {item["occurrence_id"]: item for item in expected["entries"]}
    if len(recorded) != len(canonical):
        raise TranslationWorkflowError("Review batch omits or adds original occurrences")
    accepted = []
    pending = []
    failed = []
    seen = set()
    immutable = (
        "occurrence_id", "source_group_id", "source_sha256", "source",
        "source_byte_budget", "source_kind", "control_tokens", "mapping_evidence",
        "flags", "workstream", "repeats_across",
    )
    for item in recorded:
        if not isinstance(item, dict) or not isinstance(item.get("occurrence_id"), str):
            raise TranslationWorkflowError("Malformed review entry")
        key = item["occurrence_id"]
        if key in seen or key not in canonical:
            raise TranslationWorkflowError(f"Duplicate or unrecognized occurrence: {key}")
        seen.add(key)
        source = canonical[key]
        if any(item.get(field) != source[field] for field in immutable):
            raise TranslationWorkflowError(f"Original source or technical metadata changed: {key}")
        if not isinstance(item.get("speaker_attribution"), str) or not item["speaker_attribution"]:
            raise TranslationWorkflowError(f"Invalid speaker attribution: {key}")
        english = item.get("english")
        if not isinstance(english, str):
            raise TranslationWorkflowError(f"Missing English draft: {key}")
        if english:
            try:
                encoded = english.encode("ascii")
            except UnicodeEncodeError as exc:
                raise TranslationWorkflowError(f"Non-ASCII English: {key}") from exc
            if any(value < 32 or value == 127 for value in encoded):
                raise TranslationWorkflowError(f"Literal control byte in English: {key}")
            if len(encoded) > source["source_byte_budget"]:
                raise TranslationWorkflowError(f"English exceeds original CP949 byte budget: {key}")
            if TOKEN.findall(english) != source["control_tokens"]:
                raise TranslationWorkflowError(f"Control-token sequence altered: {key}")
            if HANGUL.search(english):
                raise TranslationWorkflowError(f"Untranslated Hangul in English: {key}")
        reviewers = item.get("review")
        if not isinstance(reviewers, dict) or set(reviewers) != set(ROLES):
            raise TranslationWorkflowError(f"Missing mandatory specialist review: {key}")
        drafter = item.get("drafter")
        if not isinstance(drafter, str):
            raise TranslationWorkflowError(f"Invalid drafter: {key}")
        statuses = []
        people = []
        for role in ROLES:
            review = reviewers[role]
            if not isinstance(review, dict) or set(review) != {"status", "reviewer", "note"}:
                raise TranslationWorkflowError(f"Malformed {role} review: {key}")
            status = review["status"]
            if status not in ALLOWED:
                raise TranslationWorkflowError(f"Invalid {role} status: {key}")
            statuses.append(status)
            if status != "pending":
                if (not isinstance(review["reviewer"], str) or not review["reviewer"].strip()
                        or not isinstance(review["note"], str) or len(review["note"].strip()) < 8):
                    raise TranslationWorkflowError(f"Missing reviewer identity/evidence for {role}: {key}")
                people.append((role, review["reviewer"].strip()))
        if "fail" in statuses:
            failed.append(key)
        elif all(status == "pass" for status in statuses):
            if not english or not drafter.strip():
                raise TranslationWorkflowError(f"Approved item lacks English/drafter: {key}")
            # Semantic and voice reviewers must be independent of the drafter
            # and of each other. Other roles may overlap in small teams.
            semantic = reviewers["semantic"]["reviewer"].strip()
            voice = reviewers["character_voice"]["reviewer"].strip()
            if len({drafter.strip(), semantic, voice}) != 3:
                raise TranslationWorkflowError(f"Independent source/voice review required: {key}")
            accepted.append(key)
        else:
            pending.append(key)
    return {
        "status": "reviewers-asserted-approval-awaits-gameplay" if len(accepted) == len(recorded)
                  else "translation-review-incomplete",
        "member": data["member"],
        "entries": len(recorded),
        "claimed_editorially_approved": len(accepted),
        "failed": failed,
        "pending": pending,
        "promoted_to_game_files": False,
        "in_game_verified": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("summary", help="Show inventory-scaled translation workload")
    create = sub.add_parser("batch", help="Create an empty evidence-anchored scene review packet")
    create.add_argument("--member", required=True)
    create.add_argument("--output", required=True, type=Path)
    create.add_argument("--limit", type=int, default=60)
    review = sub.add_parser("check", help="Validate a completed or partial bilingual review packet")
    review.add_argument("--file", required=True, type=Path)
    review.add_argument("--require-approved", action="store_true")
    args = parser.parse_args()
    try:
        rows = sources()
        if args.action == "summary":
            result = summary(rows)
        elif args.action == "batch":
            if args.output.exists():
                raise TranslationWorkflowError("Refusing to overwrite an existing review packet")
            batch = make_batch(args.member, rows, load_inventory(), limit=args.limit)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(batch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            result = {"status": "review-packet-created-all-gates-pending",
                      "path": str(args.output), "records": len(batch["entries"])}
        else:
            item = json.loads(args.file.read_text(encoding="utf-8"))
            result = check_batch(item, rows, load_inventory())
    except (TranslationWorkflowError, OSError, ValueError, UnicodeError, KeyError) as exc:
        parser.exit(2, f"Translation workflow failed: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.action == "check" and args.require_approved and (
        result["claimed_editorially_approved"] != result["entries"]
    ):
        parser.exit(1, "Specialist reviews remain incomplete.\n")


if __name__ == "__main__":
    main()
