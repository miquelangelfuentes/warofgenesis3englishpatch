"""Compile structurally verified battle-dialogue members as native English files.

No game files are modified. Data is read from the user's local 1.04a install.
This module is intentionally separate from runtime memory translation.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "patch"))

from catalogue_loader import load_group  # noqa: E402
from export_battle_records import parse_dialogue  # noqa: E402
from build_native_patch import (  # noqa: E402
    NativePatchError,
    digest,
    expected_member_digest,
    invert,
    read_archive_member,
)


def patch_records(data: bytes, requests: list[tuple[int | None, str, str, int | None, str]]):
    """Apply (record-number-or-None, Korean, English, source width, label).

    Explicit record numbers are required for tutorial records. First-battle
    catalogue rows have no record numbers, so unique Korean source equality
    is required within member 0006.dlg. A string shared by two records is
    deliberately rejected instead of editing the wrong dialogue.
    """
    try:
        header, rows = parse_dialogue(data)
    except (ValueError, UnicodeDecodeError) as exc:
        raise NativePatchError(f"Malformed .dlg record structure: {exc}") from exc
    by_number = {row["record"]: row for row in rows}
    changed = bytearray(data)
    touched = set()
    report = []

    for number, korean, english, declared_width, label in requests:
        if number is None:
            matches = [row for row in rows if row["source"] == korean]
            if len(matches) != 1:
                raise NativePatchError(
                    f"Expected exactly one dialogue record matching {label}, found {len(matches)}"
                )
            row = matches[0]
        else:
            row = by_number.get(number)
            if row is None:
                raise NativePatchError(f"Missing dialogue record {number}: {label}")
            if row["source"] != korean:
                raise NativePatchError(f"Original dialogue disagrees with catalogue: {label}")
        if row["record"] in touched:
            raise NativePatchError(f"Multiple translations for record {row['record']}")
        touched.add(row["record"])

        width = row["field_bytes"]
        if declared_width is not None and declared_width != width:
            raise NativePatchError(
                f"Dialogue width mismatch for {label}: catalogue={declared_width}, file={width}"
            )
        if b"\xff" not in data[row["offset"]:row["offset"] + width]:
            raise NativePatchError(f"No inverted terminator in {label}")
        try:
            encoded = english.encode("ascii")
        except UnicodeEncodeError as exc:
            raise NativePatchError(f"Non-ASCII translation for {label}") from exc
        if len(encoded) + 1 > width:
            raise NativePatchError(f"English exceeds {width}-byte dialogue record: {label}")

        translated = invert(encoded) + b"\xff" * (width - len(encoded))
        start, end = row["offset"], row["offset"] + width
        changed[start:end] = translated
        report.append({"label": label, "record": row["record"], "offset": start, "length": width})

    if changed[:header] != data[:header] or len(changed) != len(data):
        raise NativePatchError("Dialogue offsets, header or total length changed")

    # Reparse the complete rewritten member, including every untouched record.
    try:
        patched_header, patched_rows = parse_dialogue(bytes(changed))
    except (ValueError, UnicodeDecodeError) as exc:
        raise NativePatchError(f"Rewritten .dlg structure invalid: {exc}") from exc
    if patched_header != header or len(patched_rows) != len(rows):
        raise NativePatchError("Rewritten dialogue changed record boundaries")
    return bytes(changed), report


def compile_member(game: Path, member: str, requests):
    relative = f"Btls/{member}"
    original, origin = read_archive_member(game, "Btls", member)
    actual = digest(original)
    expected = expected_member_digest(relative)
    if actual != expected:
        raise NativePatchError(
            f"1.04a dialogue baseline mismatch: {relative} ({origin}); expected {expected}, got {actual}"
        )
    changed, report = patch_records(original, requests)
    if changed == original:
        raise NativePatchError(f"No effective translation generated for {relative}")
    return relative, changed, actual, report, origin


def compile_first_battle(game: Path):
    items = list(load_group("first_battle"))
    requests = [
        (index, korean, english, width, f"Cardis cave {index:02d}")
        for index, (korean, english, width) in enumerate(items, 1)
    ]
    # Official 1.04a member 0006.dlg has 13 records but the catalogue has
    # 12 *unique* text entries; the last creature voice appears in records
    # 12 and 13. Preserve an explicit fail-closed mapping if it changes.
    if len(items) != 12 or items[11][0] != "꾸꾸...":
        raise NativePatchError("Unexpected Cardis battle catalogue layout (expected 12 entries)")
    requests.append((13, items[11][0], items[11][1], items[11][2], "Cardis cave 13"))
    return compile_member(game, "0006.dlg", requests)


def compile_tutorial(game: Path):
    grouped = defaultdict(list)
    for member, number, korean, english in load_group("tutorial"):
        if not member.endswith(".dlg") or "/" in member or "\\" in member:
            raise NativePatchError(f"Invalid tutorial dialogue member {member!r}")
        grouped[member].append(
            (number, korean, english, None, f"Tutorial {member} record {number:02d}")
        )
    result = []
    for member, requests in sorted(grouped.items()):
        result.append(compile_member(game, member, requests))
    return result
