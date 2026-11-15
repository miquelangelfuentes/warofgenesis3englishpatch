"""Experimental archive-level English output for old Genesis III .pak/.idx files.

A strictly validated *alternative* to loose translated resources, not an
installer and not a verified loader-compatible format. Never ship generated
archives: they contain the original proprietary resources.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import struct

from build_native_patch import NativePatchError, digest

EXTENSIONS = {
    "Flds": frozenset({".flg", ".fld"}),
    "Btls": frozenset({".dlg", ".btl"}),
    "Chps": frozenset({".cpr", ".clg", ".chp"}),
}


def check_name(name: str) -> bytes:
    if not name or name in {".", ".."} or any(c in name for c in "/\\:\0"):
        raise NativePatchError(f"Unsafe archive name: {name!r}")
    try:
        raw = name.encode("ascii")
    except UnicodeEncodeError as exc:
        raise NativePatchError(f"Non-ASCII archive name: {name!r}") from exc
    if len(raw) > 22:
        raise NativePatchError(f"Archive filename exceeds 22 bytes: {name!r}")
    return raw


def parse_archive(index: bytes, archive: bytes) -> list[tuple[str, bytes]]:
    if len(index) < 4:
        raise NativePatchError("Archive index missing count")
    count = struct.unpack_from("<I", index)[0]
    if count == 0 or count > (len(index) - 4) // 30:
        raise NativePatchError("Invalid archive index entry count")
    if len(index) != 4 + 30 * count:
        raise NativePatchError("Unrecognized archive index trailer; refusing rebuild")

    rows = []
    seen = set()
    previous_end = -1
    for number in range(count):
        at = 4 + number * 30
        name_field = index[at:at + 22]
        raw_name = name_field.split(b"\0", 1)[0]
        if not raw_name or name_field != raw_name.ljust(22, b"\0"):
            raise NativePatchError("Unexpected archive name padding")
        try:
            name = raw_name.decode("ascii")
        except UnicodeDecodeError as exc:
            raise NativePatchError("Non-ASCII archive filename") from exc
        check_name(name)
        if name.casefold() in seen:
            raise NativePatchError(f"Duplicate case-insensitive archive filename: {name}")
        seen.add(name.casefold())
        start, end = struct.unpack_from("<II", index, at + 22)
        if not (start == previous_end + 1 and start <= end < len(archive)):
            raise NativePatchError(
                f"Archive offsets are not strictly contiguous, or exceed bounds: {name}"
            )
        previous_end = end
        rows.append((name, archive[start:end + 1]))
    if previous_end != len(archive) - 1:
        raise NativePatchError("Unindexed bytes remain at the end of .pak")
    return rows


def render_archive(members: list[tuple[str, bytes]]) -> tuple[bytes, bytes]:
    if not members:
        raise NativePatchError("Refusing to build empty archive")
    if len(members) > 0xFFFFFFFF:
        raise NativePatchError("Too many archive members")
    index = bytearray(struct.pack("<I", len(members)))
    pak = bytearray()
    seen = set()
    for name, data in members:
        raw_name = check_name(name)
        if name.casefold() in seen:
            raise NativePatchError(f"Duplicate archive filename: {name}")
        seen.add(name.casefold())
        if not data:
            raise NativePatchError(f"Empty archive member unsupported: {name}")
        start = len(pak)
        end = start + len(data) - 1
        if end > 0xFFFFFFFF:
            raise NativePatchError("Archive offsets exceed 32-bit limit")
        index.extend(raw_name.ljust(22, b"\0"))
        index.extend(struct.pack("<II", start, end))
        pak.extend(data)
    result = bytes(index), bytes(pak)
    if parse_archive(*result) != members:
        raise NativePatchError("Archive self-check failed")
    return result


def read_official_loose(game: Path, folder: str) -> dict[str, bytes]:
    directory = game / folder
    if folder not in EXTENSIONS or not directory.is_dir():
        raise NativePatchError(f"Unsupported archive directory: {folder}")
    loose = {}
    for path in sorted(directory.iterdir()):
        if path.suffix.lower() not in EXTENSIONS[folder]:
            continue
        if path.is_symlink() or not path.is_file():
            raise NativePatchError(f"Unexpected loose resource link: {path}")
        check_name(path.name)
        canonical = path.name.casefold()
        if canonical in loose:
            raise NativePatchError(f"Duplicate loose resource filename: {path.name}")
        loose[canonical] = (path.name, path.read_bytes())
    return loose


def rewrite_archive(
    idx: bytes,
    pak: bytes,
    official_loose: dict[str, tuple[str, bytes]],
    english: dict[str, bytes],
):
    """Fold official loose updates into an archive, then replace English members.

    Compiles the effective 1.04a member set, including official update-only
    resources missing from base archives. No runtime precedence is assumed.
    """
    source = parse_archive(idx, pak)
    members = [(name, data) for name, data in source]
    positions = {name.casefold(): i for i, (name, _) in enumerate(members)}
    official_applied = []
    new_official = []
    for canonical, (name, data) in sorted(official_loose.items()):
        check_name(name)
        if canonical != name.casefold() or not data:
            raise NativePatchError(f"Invalid official update member: {name!r}")
        if canonical in positions:
            i = positions[canonical]
            old_name, old_data = members[i]
            members[i] = (old_name, data)
            if old_data != data:
                official_applied.append(old_name)
        else:
            positions[canonical] = len(members)
            members.append((name, data))
            new_official.append(name)

    english_applied = []
    for name, data in sorted(english.items()):
        check_name(name)
        canonical = name.casefold()
        if canonical not in positions:
            raise NativePatchError(f"English member is absent from the effective archive: {name}")
        pos = positions[canonical]
        current_name, current_data = members[pos]
        if current_data == data:
            raise NativePatchError(f"English member has no effect: {name}")
        members[pos] = (current_name, data)
        english_applied.append(current_name)

    result_idx, result_pak = render_archive(members)
    report = {
        "original_members": len(source),
        "output_members": len(members),
        "official_updates_changed": official_applied,
        "official_members_added": new_official,
        "english_members_changed": english_applied,
        "baseline_archive_sha256": digest(pak),
        "generated_archive_sha256": digest(result_pak),
        "loader_compatibility_tested": False,
    }
    return result_idx, result_pak, report


def build_archive_variants(game: Path, generated: list[tuple]):
    translated = defaultdict(dict)
    for name, data, _, _ in generated:
        parts = Path(name).parts
        if len(parts) != 2 or parts[0] not in EXTENSIONS:
            continue
        translated[parts[0]][parts[1]] = data

    variants = []
    for folder in sorted(translated):
        directory = game / folder
        idx_path, pak_path = directory / (folder + ".idx"), directory / (folder + ".pak")
        if not idx_path.is_file() or not pak_path.is_file():
            raise NativePatchError(f"Cannot rebuild {folder}: original .idx/.pak missing")
        idx, pak = idx_path.read_bytes(), pak_path.read_bytes()
        new_idx, new_pak, report = rewrite_archive(
            idx, pak, read_official_loose(game, folder), translated[folder]
        )
        for filename, source, translated_file in [
            (folder + ".idx", idx, new_idx),
            (folder + ".pak", pak, new_pak),
        ]:
            variants.append((
                f"archive-variant/{folder}/{filename}",
                translated_file,
                digest(source),
                [{"label": "Experimental archive rebuild", **report}],
                "experimental-repacked-archive",
            ))
    return variants
