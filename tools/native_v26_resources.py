"""Compile remaining static v26 resources into native 1.04a loose game files.

Covers:
- Dats/Item.dat, Dats/Job.dat, Dats/Abi.dat, Dats/Attack.dat (with mod-32000 checksum)
- Flds/*.flg early story/tutorial-intro/Shiban Fortress records (excluding 0001.flg)
- Chars/*.chr full (24-byte) and short (10-byte) inverted character names
- Chps/*.clg chapter-map labels that fit their original slot without shifting offsets

Only compiles from user-owned local 1.04a files. Never distributes game assets.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import struct

from build_native_patch import NativePatchError, digest, invert


def dat_checksum(payload: bytes) -> int:
    """Weighted mod-32000 checksum used by alpha.dll (0x100a7d90) for Dats/*.dat."""
    acc = 0
    for index, value in enumerate(payload):
        acc = (acc + value * (((index & 3) * 2) + 1)) % 32000
    return acc


def compile_dat_tables(game: Path) -> list[tuple[str, bytes, str, list[dict], str]]:
    """Translate fixed 30-byte inverted-CP949 names in Dats/*.dat and update checksums."""
    from attack_text import translate_attack_name
    from catalogue_loader import load_group

    db_map = {korean: (english, label) for korean, english, label in load_group("database")}
    results: list[tuple[str, bytes, str, list[dict], str]] = []

    for filename in ("Item.dat", "Job.dat", "Abi.dat", "Attack.dat"):
        path = game / "Dats" / filename
        if not path.is_file():
            raise NativePatchError(f"Missing required data table: Dats/{filename}")
        data = path.read_bytes()
        if len(data) < 4:
            raise NativePatchError(f"Truncated data table: Dats/{filename}")
        count = int.from_bytes(data[:2], "little")
        payload_size = len(data) - 4
        if count <= 0 or payload_size % count != 0:
            raise NativePatchError(f"Invalid record layout in Dats/{filename}")
        record_size = payload_size // count
        if record_size < 30:
            raise NativePatchError(f"Record too narrow in Dats/{filename}: {record_size}")

        expected_sum = struct.unpack_from("<H", data, len(data) - 2)[0]
        actual_sum = dat_checksum(data[:-2])
        if expected_sum != actual_sum:
            raise NativePatchError(
                f"Checksum mismatch in Dats/{filename}: expected {expected_sum}, got {actual_sum}"
            )

        updated = bytearray(data)
        changes: list[dict] = []
        for index in range(count):
            offset = 2 + index * record_size
            field = data[offset : offset + 30]
            end = len(field)
            for marker in (b"\xFF", b"\x00"):
                pos = field.find(marker)
                if pos >= 0 and pos < end:
                    end = pos
            try:
                korean = invert(field[:end]).decode("cp949")
            except UnicodeDecodeError:
                continue
            if not korean:
                continue

            if filename == "Attack.dat":
                english = translate_attack_name(korean)
                label = f"Attack {index:03d}: {english}" if english else ""
            else:
                entry = db_map.get(korean)
                if not entry:
                    continue
                english, label = entry

            if not english:
                continue
            encoded = english.encode("ascii")
            if len(encoded) > 30:
                raise NativePatchError(
                    f"English exceeds 30-byte field in Dats/{filename} record {index}: {english!r}"
                )
            replacement = invert(encoded) + b"\xFF" * (30 - len(encoded))
            if replacement != field:
                updated[offset : offset + 30] = replacement
                changes.append({"label": label, "offset": offset, "length": 30})

        if changes:
            new_sum = dat_checksum(bytes(updated[:-2]))
            struct.pack_into("<H", updated, len(updated) - 2, new_sum)
            if len(updated) != len(data):
                raise NativePatchError(f"Unexpected size change in Dats/{filename}")
            results.append((f"Dats/{filename}", bytes(updated), digest(data), changes, "loose"))

    return results


def compile_field_story(game: Path) -> list[tuple[str, bytes, str, list[dict], str]]:
    """Translate loose Flds/*.flg records from catalogue/field.json (excluding 0001.flg)."""
    from catalogue_loader import load_group

    flds_dir = game / "Flds"
    if not flds_dir.is_dir():
        raise NativePatchError(f"Missing Flds directory: {flds_dir}")
    field_sources = {
        path.name: path.read_bytes()
        for path in sorted(flds_dir.glob("*.flg"))
        if path.name.lower() != "0001.flg"
    }

    spans_by_file: dict[str, list[tuple[int, int, bytes, str]]] = defaultdict(list)
    for korean, english, label in load_group("field"):
        orig = invert(korean.encode("cp949") + b"\0")
        enc_en = english.encode("ascii")
        if len(enc_en) + 1 > len(orig):
            raise NativePatchError(f"Field record exceeds capacity: {label}")
        repl = invert(enc_en + b"\0" * (len(orig) - len(enc_en)))

        matched_any = False
        for filename, data in field_sources.items():
            pos = 0
            while True:
                at = data.find(orig, pos)
                if at < 0:
                    break
                spans_by_file[filename].append((at, at + len(orig), repl, label))
                matched_any = True
                pos = at + len(orig)
        if not matched_any:
            raise NativePatchError(f"No loose Flds/*.flg contains field record: {label}")

    results: list[tuple[str, bytes, str, list[dict], str]] = []
    for filename in sorted(spans_by_file):
        original = field_sources[filename]
        spans = sorted(spans_by_file[filename], key=lambda item: (item[0], item[1]))
        for prev, curr in zip(spans, spans[1:]):
            if prev[1] > curr[0]:
                raise NativePatchError(
                    f"Overlapping field records in Flds/{filename}: {prev[3]}, {curr[3]}"
                )
        updated = bytearray(original)
        changes: list[dict] = []
        for start, end, repl, label in spans:
            updated[start:end] = repl
            changes.append({"label": label, "offset": start, "length": end - start})
        if len(updated) != len(original):
            raise NativePatchError(f"Unexpected size change in Flds/{filename}")
        results.append((f"Flds/{filename}", bytes(updated), digest(original), changes, "loose"))
    return results


def compile_characters(game: Path) -> list[tuple[str, bytes, str, list[dict], str]]:
    """Translate full (24-byte) and short (10-byte) names in loose 175-byte Chars/*.chr files."""
    from runtime_name_monitor import (
        CHARACTER_LONG_NAME_MAP,
        CHARACTER_NAME_OVERRIDES,
        decode_inverted_field,
    )

    chars_dir = game / "Chars"
    if not chars_dir.is_dir():
        raise NativePatchError(f"Missing Chars directory: {chars_dir}")
    long_map = {korean: english for korean, english, _ in CHARACTER_LONG_NAME_MAP}
    chr_files = sorted(chars_dir.glob("*.chr"))

    rows = []
    full_name_map: dict[str, str] = {}
    for path in chr_files:
        record = path.read_bytes()
        if len(record) != 175:
            raise NativePatchError(f"Unexpected Chars/{path.name} size: {len(record)} (expected 175)")
        expected_sum = struct.unpack_from("<H", record, 173)[0]
        actual_sum = dat_checksum(record[:173])
        if expected_sum != actual_sum:
            raise NativePatchError(
                f"Checksum mismatch in Chars/{path.name}: expected {expected_sum}, got {actual_sum}"
            )
        korean_full = decode_inverted_field(record[:24], "cp949")
        try:
            english_full = decode_inverted_field(record[24:48], "ascii").strip()
        except UnicodeDecodeError:
            english_full = ""
        english_full = CHARACTER_NAME_OVERRIDES.get(korean_full, long_map.get(korean_full, english_full))
        korean_short = decode_inverted_field(record[48:58], "cp949")
        if english_full:
            full_name_map.setdefault(korean_full, english_full)
        rows.append((path.name, record, korean_full, english_full, korean_short))

    results: list[tuple[str, bytes, str, list[dict], str]] = []
    for filename, record, korean_full, english_full, korean_short in rows:
        updated = bytearray(record)
        changes: list[dict] = []
        if english_full and any(ord(ch) > 127 for ch in korean_full):
            encoded = english_full.encode("ascii")
            if len(encoded) > 24:
                raise NativePatchError(
                    f"Character full name exceeds 24 bytes in Chars/{filename}: {english_full!r}"
                )
            replacement = invert(encoded) + b"\xFF" * (24 - len(encoded))
            if replacement != record[:24]:
                updated[:24] = replacement
                changes.append({"label": f"Character {filename} full", "offset": 0, "length": 24})

        english_short = full_name_map.get(korean_short, "")
        if not english_short and len(english_full) <= 10:
            english_short = english_full
        if english_short and any(ord(ch) > 127 for ch in korean_short):
            encoded_short = english_short.encode("ascii")
            if len(encoded_short) <= 10:
                replacement_short = invert(encoded_short) + b"\xFF" * (10 - len(encoded_short))
                if replacement_short != record[48:58]:
                    updated[48:58] = replacement_short
                    changes.append({"label": f"Character {filename} short", "offset": 48, "length": 10})

        if changes:
            struct.pack_into("<H", updated, 173, dat_checksum(bytes(updated[:173])))
            results.append((f"Chars/{filename}", bytes(updated), digest(record), changes, "loose"))
    return results


def compile_chapter_maps(game: Path) -> list[tuple[str, bytes, str, list[dict], str]]:
    """Translate in-place fitting chapter-map labels in loose Chps/*.clg files."""
    from catalogue_loader import load_group

    chps_dir = game / "Chps"
    if not chps_dir.is_dir():
        raise NativePatchError(f"Missing Chps directory: {chps_dir}")
    maps_map = {korean: (english, label) for korean, english, label in load_group("maps")}

    results: list[tuple[str, bytes, str, list[dict], str]] = []
    for path in sorted(chps_dir.glob("*.clg")):
        raw = path.read_bytes()
        if len(raw) < 4:
            raise NativePatchError(f"Truncated chapter map file: Chps/{path.name}")
        count, body_len = struct.unpack_from("<HH", raw, 0)
        header = 4 + count * 2
        if header + body_len != len(raw):
            raise NativePatchError(f"Invalid header length in Chps/{path.name}")
        offsets = [struct.unpack_from("<H", raw, 4 + i * 2)[0] for i in range(count)]

        updated = bytearray(raw)
        changes: list[dict] = []
        for i, off in enumerate(offsets):
            end = offsets[i + 1] if i + 1 < count else body_len
            if not (0 <= off <= end <= body_len):
                raise NativePatchError(f"Invalid record offset in Chps/{path.name} record {i}")
            record = raw[header + off : header + end]
            if not record or record[-1] != 0xFF:
                continue
            try:
                korean = invert(record[:-1]).decode("cp949")
            except UnicodeDecodeError:
                continue
            entry = maps_map.get(korean)
            if not entry:
                continue
            english, label = entry
            encoded = english.encode("ascii")
            # Skip entries that cannot fit their fixed-size .clg slot without shifting offsets.
            if len(encoded) + 1 > len(record):
                continue
            replacement = invert(encoded) + b"\xFF" * (len(record) - len(encoded))
            if replacement != record:
                updated[header + off : header + end] = replacement
                changes.append({"label": label, "offset": header + off, "length": len(record)})

        if changes:
            results.append((f"Chps/{path.name}", bytes(updated), digest(raw), changes, "loose"))
    return results


def compile_all_v26_resources(game: Path) -> list[tuple[str, bytes, str, list[dict], str]]:
    """Compile all remaining static v26 resources in deterministic order."""
    combined: list[tuple[str, bytes, str, list[dict], str]] = []
    combined.extend(compile_field_story(game))
    combined.extend(compile_dat_tables(game))
    combined.extend(compile_characters(game))
    combined.extend(compile_chapter_maps(game))
    combined.sort(key=lambda item: item[0].casefold())
    return combined
