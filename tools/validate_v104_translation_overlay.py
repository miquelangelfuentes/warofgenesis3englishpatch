from __future__ import annotations

import json
import sys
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
manifest = json.loads((OUTPUT / "overlay104_manifest.json").read_text(encoding="utf-8"))

sys.path.insert(0, str(RUNTIME))
from field_story_dialogue import FIELD_STORY_RECORD_MAP  # noqa: E402
from menu_text import MENU_TEXT_MAP  # noqa: E402
from opening_story_dialogue import (  # noqa: E402
    OPENING_SPEAKER_BY_RECORD,
    OPENING_SPEAKER_NAME_MAP,
    OPENING_STORY_MAP,
)
from runtime_name_monitor import IMAGE_CODE_PATCH_MAP, build_patterns  # noqa: E402


def invert(data: bytes) -> bytes:
    return bytes(0xFF - value for value in data)


assert manifest
assert len({item['relative_path'] for item in manifest}) == len(manifest)
for item in manifest:
    relative = Path(item["relative_path"])
    source = PATCH104 / relative
    overlay = OVERLAY / relative
    assert source.is_file(), source
    assert overlay.is_file(), overlay
    assert source.stat().st_size == overlay.stat().st_size == item["overlay_size"]
    assert source.read_bytes() != overlay.read_bytes(), relative

opening = (OVERLAY / "Flds" / "0001.flg").read_bytes()
for korean, english, label in OPENING_STORY_MAP:
    number = int(label.rsplit(" ", 1)[1])
    korean_speaker = OPENING_SPEAKER_BY_RECORD[number]
    english_speaker = OPENING_SPEAKER_NAME_MAP[korean_speaker]
    old = b"/m0[" + korean_speaker.encode("cp949") + b"]/m1/n"
    old += korean.encode("cp949") + b"\0"
    new_prefix = b"/m0" + english_speaker.encode("ascii") + b"/m1/n"
    new_prefix += english.encode("ascii")
    assert invert(old) not in opening, label
    assert invert(new_prefix) in opening, label
    assert invert(b"/m0[" + english_speaker.encode("ascii")) not in opening, label

for korean, english, label in FIELD_STORY_RECORD_MAP:
    members = [item for item in manifest
               if any(row['label'] == label for row in item['replacements'])]
    assert members, label
    for item in members:
        field = (OVERLAY / item['relative_path']).read_bytes()
        assert invert(korean.encode("cp949") + b"\0") not in field, label
        assert invert(english.encode("ascii")) in field, label

menu_patterns = build_patterns()
date_row = next(row for row in MENU_TEXT_MAP if row[2] == "Timeline date")
date_source = date_row[0].encode("cp949") + b"\0"
date_replacement = menu_patterns[date_source][0]
assert date_replacement.rstrip(b"\0") == b"%dY        D"

alpha104 = (PATCH104 / "alpha.dll").read_bytes()
matched_code = [label for pattern, (_, label) in IMAGE_CODE_PATCH_MAP.items() if pattern in alpha104]
assert len(matched_code) == 5, matched_code

print("Overlay validation OK")
print(f"Files: {len(manifest)}")
print(f"Opening records: {len(OPENING_STORY_MAP)}")
print(f"Field records: {len(FIELD_STORY_RECORD_MAP)}")
print(f"1.04 no-CD code patches: {len(matched_code)}")
