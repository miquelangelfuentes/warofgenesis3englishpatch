from __future__ import annotations

import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path


import argparse
parser = argparse.ArgumentParser(description="Build or validate optional 1.04a translation overlays")
parser.add_argument("--patch104", type=Path, required=True, help="Extracted official G3104a folder")
parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "build")
args = parser.parse_args()
SOURCE_DIR = RUNTIME = Path(__file__).resolve().parents[1] / "patch"
PATCH104 = args.patch104.resolve()
OUTPUT = args.output.resolve()
OUTPUT.mkdir(parents=True, exist_ok=True)
OVERLAY = OUTPUT / "Overlay104"
REPORT = OUTPUT / "overlay104_manifest.json"

sys.path.insert(0, str(SOURCE_DIR))
from field_story_dialogue import FIELD_STORY_RECORD_MAP  # noqa: E402
from opening_story_dialogue import (  # noqa: E402
    OPENING_SPEAKER_BY_RECORD,
    OPENING_SPEAKER_NAME_MAP,
    OPENING_STORY_MAP,
)
from runtime_name_monitor import (  # noqa: E402
    CHARACTER_FIELD_MAP,
    FIRST_BATTLE_DIALOGUE_MAP,
)
from tutorial_dialogue import TUTORIAL_DIALOGUE_MAP  # noqa: E402


def invert(data: bytes) -> bytes:
    return bytes(0xFF - value for value in data)


def fixed_replacement(original_plain: bytes, replacement_plain: bytes) -> tuple[bytes, bytes]:
    if len(replacement_plain) > len(original_plain):
        raise ValueError(
            f"Replacement exceeds source by {len(replacement_plain) - len(original_plain)} bytes"
        )
    replacement_plain += b"\0" * (len(original_plain) - len(replacement_plain))
    return invert(original_plain), invert(replacement_plain)


def patch_file(relative: str, replacements: list[tuple[bytes, bytes, str]]) -> dict:
    source = PATCH104 / relative
    if not source.is_file():
        raise FileNotFoundError(source)
    data = source.read_bytes()
    applied = []
    for original, replacement, label in replacements:
        if len(original) != len(replacement):
            raise ValueError(f"Length mismatch for {relative}: {label}")
        count = data.count(original)
        if not count:
            raise ValueError(f"1.04 source text not found in {relative}: {label}")
        data = data.replace(original, replacement)
        applied.append({"label": label, "occurrences": count, "bytes": len(original)})

    target = OVERLAY / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return {
        "relative_path": relative.replace("/", "\\"),
        "source_size": source.stat().st_size,
        "overlay_size": len(data),
        "replacements": applied,
    }


if OVERLAY.exists():
    raise SystemExit("Output Overlay104 already exists; choose a new --output directory.")

manifest = []

opening_replacements = []
for korean, english, label in OPENING_STORY_MAP:
    record_number = int(label.rsplit(" ", 1)[1])
    korean_speaker = OPENING_SPEAKER_BY_RECORD[record_number]
    english_speaker = OPENING_SPEAKER_NAME_MAP[korean_speaker]
    original = b"/m0[" + korean_speaker.encode("cp949") + b"]/m1/n"
    original += korean.encode("cp949") + b"\0"
    replacement = b"/m0" + english_speaker.encode("ascii") + b"/m1/n"
    replacement += english.encode("ascii") + b"\0"
    old, new = fixed_replacement(original, replacement)
    opening_replacements.append((old, new, label))
manifest.append(patch_file("Flds/0001.flg", opening_replacements))

field_replacements = defaultdict(list)
field_sources = {str(p.relative_to(PATCH104)).replace("\\", "/"): p.read_bytes()
                 for p in sorted((PATCH104 / "Flds").glob("*.flg"))}
for korean, english, label in FIELD_STORY_RECORD_MAP:
    old, new = fixed_replacement(
        korean.encode("cp949") + b"\0",
        english.encode("ascii") + b"\0",
    )
    members = [member for member, data in field_sources.items() if old in data]
    if not members:
        raise ValueError(f"No official field file contains {label}")
    for member in members:
        field_replacements[member].append((old, new, label))
for member, replacements in sorted(field_replacements.items()):
    manifest.append(patch_file(member, replacements))

battle_replacements = []
for number, (korean, english, field_length) in enumerate(FIRST_BATTLE_DIALOGUE_MAP, 1):
    original = invert(korean.encode("cp949")) + b"\xFF"
    translated = invert(english.encode("ascii"))
    replacement = translated + b"\xFF" * (field_length - len(translated))
    if len(original) != field_length:
        raise ValueError(f"Unexpected first-battle field length: {number}")
    battle_replacements.append((original, replacement, f"First battle line {number:02d}"))
manifest.append(patch_file("Btls/0006.dlg", battle_replacements))

tutorial_by_member: dict[str, dict[bytes, tuple[bytes, list[str]]]] = defaultdict(dict)
for member, line_number, korean, english in TUTORIAL_DIALOGUE_MAP:
    original = invert(korean.encode("cp949")) + b"\xFF"
    translated = invert(english.encode("ascii"))
    replacement = translated + b"\xFF" * (len(original) - len(translated))
    label = f"Tutorial line {line_number:02d}"
    existing = tutorial_by_member[member].get(original)
    if existing:
        if existing[0] != replacement:
            raise ValueError(f"Conflicting tutorial translations in {member}: {korean}")
        existing[1].append(label)
    else:
        tutorial_by_member[member][original] = (replacement, [label])

for member, replacements in sorted(tutorial_by_member.items()):
    rows = [
        (original, replacement, ", ".join(labels))
        for original, (replacement, labels) in replacements.items()
    ]
    manifest.append(patch_file(f"Btls/{member}", rows))

character_files: dict[str, list[tuple[bytes, bytes, str]]] = defaultdict(list)
for path in sorted((PATCH104 / "Chars").glob("*.chr")):
    data = path.read_bytes()
    for original, english in CHARACTER_FIELD_MAP.items():
        if original not in data:
            continue
        translated = invert(english.encode("ascii"))
        replacement = translated + b"\xFF" * (len(original) - len(translated))
        character_files[path.name].append((original, replacement, english))

for member, replacements in sorted(character_files.items()):
    manifest.append(patch_file(f"Chars/{member}", replacements))

REPORT.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print(f"Overlay files: {len(manifest)}")
print(f"Replacements: {sum(sum(row['occurrences'] for row in item['replacements']) for item in manifest)}")
print(REPORT)
