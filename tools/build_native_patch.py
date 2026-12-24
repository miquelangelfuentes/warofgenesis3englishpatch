"""Fail-closed prototype: build an English opening member from a verified 1.04a game.

Research artifact ONLY. Does not install, modify, launch or remove the runtime patch.
Never distribute the generated files: they contain copyrighted original game data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "patch"))

# Preserve one exception class when invoked as a script and lazily importing
# the structural-dialogue compiler, which references this helper module.
if __name__ == "__main__":
    sys.modules.setdefault("build_native_patch", sys.modules[__name__])

from opening_story_dialogue import (  # noqa: E402
    OPENING_SPEAKER_BY_RECORD,
    OPENING_SPEAKER_NAME_MAP,
    OPENING_STORY_MAP,
)

OFFICIAL_ALPHA_SHA256 = "b7201ef409552f144e8362d90808fe5c061abaa4a4bbe439bf9ed72a4a28d4a8"
OPENING_MEMBER = "Flds/0001.flg"


class NativePatchError(ValueError):
    """Stop rather than guess about binary formats or versions."""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def invert(data: bytes) -> bytes:
    return bytes(255 - value for value in data)


def expected_member_digest(member: str = OPENING_MEMBER) -> str:
    manifest = json.loads(
        (ROOT / "reference" / "inventory" / "manifest.json").read_text(encoding="utf-8")
    )
    matches = [row["sha256"] for row in manifest["files"] if row["path"] == member]
    if len(matches) != 1:
        raise NativePatchError(f"Expected exactly one baseline hash for {member}")
    return matches[0]


def verify_alpha(game: Path) -> bytes:
    source = game / "alpha.dll"
    if not source.is_file():
        raise NativePatchError(f"Official 1.04a alpha.dll not found: {source}")
    data = source.read_bytes()
    if digest(data) != OFFICIAL_ALPHA_SHA256:
        raise NativePatchError("alpha.dll hash does not match the supported official 1.04a release")
    return data


def read_archive_member(game: Path, folder: str, filename: str) -> tuple[bytes, str]:
    """Read a single indexed member, preferring a loose official-update file.

    This reflects the inventory's precedence assumption. Actual game loader
    precedence has NOT yet been confirmed by gameplay or file-access tracing.
    """
    if "/" in filename or "\\" in filename or filename in (".", ".."):
        raise NativePatchError("Invalid archive member name")
    if folder not in ("Flds", "Btls", "Chps"):
        raise NativePatchError("Unsupported archive folder")

    directory = game / folder
    loose = directory / filename
    if loose.is_file():
        return loose.read_bytes(), "loose"

    index_file = directory / (folder + ".idx")
    archive_file = directory / (folder + ".pak")
    if not index_file.is_file() or not archive_file.is_file():
        raise NativePatchError(f"Missing {folder} archive/index or loose {filename}")
    index = index_file.read_bytes()
    archive = archive_file.read_bytes()
    if len(index) < 4:
        raise NativePatchError("Truncated archive index header")
    count = struct.unpack_from("<I", index)[0]
    if count > (len(index) - 4) // 30:
        raise NativePatchError("Truncated archive index entries")

    found = None
    seen = set()
    for entry in range(count):
        offset = 4 + entry * 30
        raw_name = index[offset : offset + 22].split(b"\0", 1)[0]
        try:
            name = raw_name.decode("ascii")
        except UnicodeDecodeError as exc:
            raise NativePatchError("Non-ASCII archive member name") from exc
        if not name or "/" in name or "\\" in name or name.lower() in seen:
            raise NativePatchError(f"Invalid or duplicate archive member: {name!r}")
        seen.add(name.lower())
        start, end = struct.unpack_from("<II", index, offset + 22)
        if not (0 <= start <= end < len(archive)):
            raise NativePatchError(f"Invalid offsets in archive index: {name}")
        if name.lower() == filename.lower():
            found = archive[start : end + 1]  # The index stores inclusive ends.
    if found is None:
        raise NativePatchError(f"Archive member missing: {folder}/{filename}")
    return found, "pak"


def apply_exact_replacements(
    original: bytes,
    replacements: list[tuple[bytes, bytes, str]],
) -> tuple[bytes, list[dict]]:
    """Apply validated, equal-width replacements against the unmodified source.

    Reject absent/ambiguous signatures and overlaps. Never cascade replacements
    by searching output modified by another mapping.
    """
    spans = []
    labels = set()
    for source, target, label in replacements:
        if not source or len(source) != len(target) or source == target:
            raise NativePatchError(f"Invalid length/identity: {label}")
        if label in labels:
            raise NativePatchError(f"Duplicate mapping label: {label}")
        labels.add(label)
        at = original.find(source)
        if at < 0:
            raise NativePatchError(f"Original bytes not found: {label}")
        if original.find(source, at + 1) >= 0:
            raise NativePatchError(f"Ambiguous original bytes (multiple matches): {label}")
        spans.append((at, at + len(source), target, label))

    spans.sort(key=lambda item: item[0])
    for previous, current in zip(spans, spans[1:]):
        if previous[1] > current[0]:
            raise NativePatchError(f"Overlapping mappings: {previous[3]}, {current[3]}")

    changed = bytearray(original)
    report = []
    for start, end, target, label in spans:
        changed[start:end] = target
        report.append({"label": label, "offset": start, "length": end - start})
    if len(changed) != len(original):
        raise NativePatchError("Unexpected output size change")
    return bytes(changed), report


def opening_replacements() -> list[tuple[bytes, bytes, str]]:
    """Compile active catalogue text and matching speaker/control records."""
    result = []
    for korean, english, label in OPENING_STORY_MAP:
        try:
            number = int(label.rsplit(" ", 1)[1])
            speaker = OPENING_SPEAKER_BY_RECORD[number]
            translated_speaker = OPENING_SPEAKER_NAME_MAP[speaker]
        except (ValueError, IndexError, KeyError) as exc:
            raise NativePatchError(f"Unknown opening record: {label}") from exc

        source = (
            b"/m0[" + speaker.encode("cp949") + b"]/m1/n"
            + korean.encode("cp949") + b"\0"
        )
        translated = (
            b"/m0" + translated_speaker.encode("ascii") + b"/m1/n"
            + english.encode("ascii") + b"\0"
        )
        if len(translated) > len(source):
            raise NativePatchError(f"English exceeds opening field capacity: {label}")
        translated += b"\0" * (len(source) - len(translated))
        result.append((invert(source), invert(translated), label))
    return result


def engine_replacements() -> list[tuple[bytes, bytes, str]]:
    """Optional, UNTESTED file equivalents of five existing runtime code changes."""
    from runtime_name_monitor import IMAGE_CODE_PATCH_MAP

    # The inherited map contains five v1.03 patterns and five v1.04a patterns.
    # The latter use the relocated state field at 0x1011F2F8. Only these five
    # may be applied to the separately hash-verified official 1.04a DLL.
    state_address = bytes.fromhex("F8 F2 11 10")
    result = [
        (old, new, label)
        for old, (new, label) in IMAGE_CODE_PATCH_MAP.items()
        if state_address in old or state_address in new
    ]
    if len(result) != 5 or len({label for _, _, label in result}) != 5:
        raise NativePatchError("Expected exactly five unique 1.04a disc-selection patches")
    return result


def window_title_replacement() -> tuple[bytes, bytes, str]:
    """Replace the G3MainWnd window title without touching the registry key path."""
    source = b"\0" + "창세기전3".encode("cp949") + b"\0\0\0G3MainWnd\0"
    target = b"\0Genesis 3\0\0\0G3MainWnd\0"
    if len(source) != len(target):
        raise NativePatchError("Window title replacement length mismatch")
    return source, target, "Window title (Genesis 3)"


def _pe_data_section_bounds(data: bytes) -> tuple[int, int]:
    """Return raw [start, end) bounds for the PE .data section, or full buffer if non-PE."""
    if len(data) < 0x40 or data[:2] != b"MZ":
        return 0, len(data)
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if pe_offset + 24 > len(data) or data[pe_offset : pe_offset + 4] != b"PE\0\0":
        return 0, len(data)
    num_sections = struct.unpack_from("<H", data, pe_offset + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe_offset + 20)[0]
    section_offset = pe_offset + 24 + opt_size
    for index in range(num_sections):
        entry = section_offset + index * 40
        if entry + 40 > len(data):
            break
        name = data[entry : entry + 8].rstrip(b"\0")
        if name == b".data":
            raw_size, raw_ptr = struct.unpack_from("<II", data, entry + 16)
            return raw_ptr, min(raw_ptr + raw_size, len(data))
    raise NativePatchError("PE .data section not found in alpha.dll")


def apply_alpha_ui_replacements(alpha: bytes) -> tuple[bytes, list[dict]]:
    """Translate the window title and null-delimited .data menu strings in alpha.dll."""
    from catalogue_loader import load_group

    menu_entries = load_group("menu")
    lo, hi = _pe_data_section_bounds(alpha)
    spans: list[tuple[int, int, bytes, str]] = []

    title_src, title_dst, title_label = window_title_replacement()
    title_at = alpha.find(title_src)
    if title_at < 0:
        raise NativePatchError(f"Original bytes not found: {title_label}")
    if alpha.find(title_src, title_at + 1) >= 0:
        raise NativePatchError(f"Ambiguous original bytes (multiple matches): {title_label}")
    spans.append((title_at, title_at + len(title_src), title_dst, title_label))

    for korean, english, label in menu_entries:
        src = korean.encode("cp949")
        dst = english.encode("ascii")
        if len(dst) > len(src):
            raise NativePatchError(f"English exceeds alpha.dll menu field capacity: {label}")
        needle = b"\0" + src + b"\0"
        padded = dst + b"\0" * (len(src) - len(dst))
        pos = lo
        while True:
            at = alpha.find(needle, pos, hi)
            if at < 0:
                break
            spans.append((at + 1, at + 1 + len(src), padded, label))
            pos = at + 1

    spans.sort(key=lambda item: (item[0], item[1]))
    for previous, current in zip(spans, spans[1:]):
        if previous[1] > current[0]:
            raise NativePatchError(f"Overlapping UI mappings: {previous[3]}, {current[3]}")

    changed = bytearray(alpha)
    report: list[dict] = []
    for start, end, target, label in spans:
        changed[start:end] = target
        report.append({"label": label, "offset": start, "length": end - start})
    if len(changed) != len(alpha):
        raise NativePatchError("Unexpected alpha.dll output size change")
    return bytes(changed), report


FULL_WINDOW_TITLE = b"The War of Genesis III: Part 1\0"
FULL_WINDOW_TITLE_RAW = 0x11AC00
FULL_WINDOW_TITLE_PUSH_SITES = (0x715D, 0x85B2)
FULL_WINDOW_TITLE_RELOCS = ((0x1226F4, 0x315E), (0x122858, 0x35B3))

SET_TEXT_COLOR_STUB_RAW = 0x102B80
SET_TEXT_COLOR_STUB = bytes.fromhex(
    "83 7C 24 08 FF 75 08 C7 44 24 08 FF FF FF 00 E8 00 00 00 00 58 FF A0 A8 04 00 00"
)
SET_TEXT_COLOR_CALL_SITES = (0x19500, 0x1959D)
SET_TEXT_COLOR_CALL_ORIG = bytes.fromhex("FF 15 3C 30 10 10")
SET_TEXT_COLOR_RELOCS = ((0x1238CE, 0x3502), (0x1238E2, 0x359F))
SET_TEXT_COLOR_REG_SITES = (
    # (raw_offset, orig_bytes, replacement_bytes, reloc_raw_offset, reloc_entry_u16)
    (0x182B1, bytes.fromhex("8B 1D 3C 30 10 10"), bytes.fromhex("90 BB 80 2B 10 10"), 0x1236FA, 0x32B3),
    (0x1938A, bytes.fromhex("8B 2D 3C 30 10 10"), bytes.fromhex("90 BD 80 2B 10 10"), 0x123890, 0x338C),
    (0xF6F88, bytes.fromhex("8B 3D 3C 30 10 10"), bytes.fromhex("90 BF 80 2B 10 10"), 0x12B504, 0x3F8A),
)

STATUS_NAME_FALLBACK_STUB_RAW = 0x102BA0
STATUS_NAME_FALLBACK_STUB = bytes.fromhex(
    "83 C2 06 EB 03 83 C2 6E F6 02 80 74 09 80 7A 19 20 7E 03 83 C2 19 8B 4E 64 C3"
)
STATUS_NAME_CALL_SITES = (
    # (raw_offset, orig_bytes, stub_entry_raw)
    (0x918E3, bytes.fromhex("8B 4E 64 83 C2 6E"), 0x102BA5),  # Battle unit status (+0x6e)
    (0xBB76D, bytes.fromhex("8B 4E 64 83 C2 06"), 0x102BA0),  # World map status (+0x06)
    (0xCBA40, bytes.fromhex("8B 4E 64 83 C2 06"), 0x102BA0),  # Town/party status (+0x06)
)

CHAR_SAV_REFRESH_STUB_RAW = 0x102BC0
CHAR_SAV_REFRESH_STUB = bytes.fromhex(
    "55 89 E5 83 EC 64 53 56 57 FF 75 14 FF 75 10 FF 75 0C FF 75 08 E8 96 2A "
    "F0 FF 83 C4 10 89 C3 85 C0 0F 84 B9 00 00 00 8B 75 08 83 3E 00 0F 84 AD "
    "00 00 00 0F B7 46 04 3D 74 02 00 00 0F 83 9E 00 00 00 E8 00 00 00 00 5F "
    "50 8D 8F 55 99 01 00 51 8D 55 D8 52 E8 45 38 FE FF 83 C4 0C 8D 8F 31 89 "
    "01 00 51 8D 55 D8 52 E8 F0 3E FE FF 83 C4 08 85 C0 0F 84 69 00 00 00 89 "
    "C7 57 6A 3A 6A 01 8D 55 9C 52 E8 D0 40 FE FF 83 C4 10 50 57 E8 1D 3E FE "
    "FF 83 C4 04 58 83 F8 3A 0F 85 42 00 00 00 31 C9 8A 44 0D 9C F6 D0 88 44 "
    "0E 06 41 80 F9 18 72 F0 C6 46 1E 00 31 C9 8A 44 0D B4 F6 D0 88 44 0E 1F "
    "41 80 F9 18 72 F0 C6 46 37 00 31 C9 8A 44 0D CC F6 D0 88 44 0E 38 41 80 "
    "F9 0A 72 F0 C6 46 42 00 89 D8 5F 5E 5B 89 EC 5D C3"
)
CHAR_SAV_REFRESH_CALL_SITES = (
    # (raw_offset, orig_call_bytes)  # original calls to fread_inv (0x10005670)
    (0x34134, bytes.fromhex("E8 37 15 FD FF")),  # BattleUnit::LoadFromSav
    (0x9F07D, bytes.fromhex("E8 EE 65 F6 FF")),  # Character::LoadFromSav
    (0xAD774, bytes.fromhex("E8 F7 7E F5 FF")),  # Global .sav character roster
    (0xB4B42, bytes.fromhex("E8 29 0B F5 FF")),  # Secondary .sav character roster
)

DEBUG_WIN_HOTKEY_STUB_RAW = 0x102CB0
DEBUG_WIN_HOTKEY_STUB = bytes.fromhex(
    "6A 78 E8 00 00 00 00 58 FF 90 6D 07 00 00 F6 C4 80 74 13 "
    "C7 86 0A CA 00 00 64 75 6B 6A 66 C7 86 0E CA 00 00 61 00 "
    "8D 86 0A CA 00 00 C3"
)
DEBUG_WIN_HOTKEY_CALL_SITE = 0x31383
DEBUG_WIN_HOTKEY_CALL_ORIG = bytes.fromhex("8D 86 0A CA 00 00")


def apply_alpha_pe_enhancements(
    alpha: bytes,
    *,
    debug_win_hotkey: bool = False,
) -> tuple[bytes, list[dict]]:
    """Apply full window title and static SetTextColor white-text stub to 1.04a alpha.dll."""
    if len(alpha) < 0x136000 or alpha[:2] != b"MZ":
        return alpha, []

    changed = bytearray(alpha)
    report: list[dict] = []

    title_end = FULL_WINDOW_TITLE_RAW + len(FULL_WINDOW_TITLE)
    if alpha[FULL_WINDOW_TITLE_RAW:title_end] != b"\x00" * len(FULL_WINDOW_TITLE):
        raise NativePatchError("Expected zeroed .rdata tail for full window title")
    orig_push = b"\x68\x18\xba\x11\x10"
    new_push = b"\x68" + struct.pack("<I", 0x10000000 + FULL_WINDOW_TITLE_RAW)
    for site in FULL_WINDOW_TITLE_PUSH_SITES:
        if alpha[site : site + 5] != orig_push:
            raise NativePatchError(f"Unexpected window title push bytes at 0x{site:x}")
    for reloc_off, reloc_val in FULL_WINDOW_TITLE_RELOCS:
        if alpha[reloc_off : reloc_off + 2] != struct.pack("<H", reloc_val):
            raise NativePatchError(f"Unexpected window title reloc entry at 0x{reloc_off:x}")

    changed[FULL_WINDOW_TITLE_RAW:title_end] = FULL_WINDOW_TITLE
    report.append({
        "label": "Full window title string (The War of Genesis III: Part 1)",
        "offset": FULL_WINDOW_TITLE_RAW,
        "length": len(FULL_WINDOW_TITLE),
    })
    for site in FULL_WINDOW_TITLE_PUSH_SITES:
        changed[site : site + 5] = new_push
        report.append({
            "label": f"Window title push redirect (0x{site:x})",
            "offset": site,
            "length": 5,
        })

    stub_end = SET_TEXT_COLOR_STUB_RAW + len(SET_TEXT_COLOR_STUB)
    if alpha[SET_TEXT_COLOR_STUB_RAW:stub_end] != b"\x00" * len(SET_TEXT_COLOR_STUB):
        raise NativePatchError("Expected zeroed .text tail for SetTextColor stub")
    for site in SET_TEXT_COLOR_CALL_SITES:
        if alpha[site : site + 6] != SET_TEXT_COLOR_CALL_ORIG:
            raise NativePatchError(f"Unexpected SetTextColor call bytes at 0x{site:x}")
    for reloc_off, reloc_val in SET_TEXT_COLOR_RELOCS:
        if alpha[reloc_off : reloc_off + 2] != struct.pack("<H", reloc_val):
            raise NativePatchError(f"Unexpected SetTextColor reloc entry at 0x{reloc_off:x}")
    for site, orig, _, reloc_off, reloc_val in SET_TEXT_COLOR_REG_SITES:
        if alpha[site : site + 6] != orig:
            raise NativePatchError(f"Unexpected SetTextColor reg load bytes at 0x{site:x}")
        if alpha[reloc_off : reloc_off + 2] != struct.pack("<H", reloc_val):
            raise NativePatchError(f"Unexpected SetTextColor reg reloc entry at 0x{reloc_off:x}")

    status_stub_end = STATUS_NAME_FALLBACK_STUB_RAW + len(STATUS_NAME_FALLBACK_STUB)
    if alpha[STATUS_NAME_FALLBACK_STUB_RAW:status_stub_end] != b"\x00" * len(STATUS_NAME_FALLBACK_STUB):
        raise NativePatchError("Expected zeroed .text tail for status name fallback stub")
    for site, orig, _ in STATUS_NAME_CALL_SITES:
        if alpha[site : site + 6] != orig:
            raise NativePatchError(f"Unexpected status name bytes at 0x{site:x}")

    char_stub_end = CHAR_SAV_REFRESH_STUB_RAW + len(CHAR_SAV_REFRESH_STUB)
    if alpha[CHAR_SAV_REFRESH_STUB_RAW:char_stub_end] != b"\x00" * len(CHAR_SAV_REFRESH_STUB):
        raise NativePatchError("Expected zeroed .text tail for save character refresh stub")
    for site, orig in CHAR_SAV_REFRESH_CALL_SITES:
        if alpha[site : site + 5] != orig:
            raise NativePatchError(f"Unexpected save character load call bytes at 0x{site:x}")

    debug_stub_end = DEBUG_WIN_HOTKEY_STUB_RAW + len(DEBUG_WIN_HOTKEY_STUB)
    if debug_win_hotkey:
        if alpha[DEBUG_WIN_HOTKEY_STUB_RAW:debug_stub_end] != b"\x00" * len(DEBUG_WIN_HOTKEY_STUB):
            raise NativePatchError("Expected zeroed .text tail for debug win hotkey stub")
        if alpha[DEBUG_WIN_HOTKEY_CALL_SITE : DEBUG_WIN_HOTKEY_CALL_SITE + 6] != DEBUG_WIN_HOTKEY_CALL_ORIG:
            raise NativePatchError("Unexpected battle cheat buffer load bytes at 0x31383")

    changed[SET_TEXT_COLOR_STUB_RAW:stub_end] = SET_TEXT_COLOR_STUB
    report.append({
        "label": "SetTextColor 0xFFFFFFFF->0x00FFFFFF PIC stub",
        "offset": SET_TEXT_COLOR_STUB_RAW,
        "length": len(SET_TEXT_COLOR_STUB),
    })
    for site in SET_TEXT_COLOR_CALL_SITES:
        disp = SET_TEXT_COLOR_STUB_RAW - (site + 5)
        changed[site : site + 6] = b"\xe8" + struct.pack("<i", disp) + b"\x90"
        report.append({
            "label": f"SetTextColor call redirect (0x{site:x})",
            "offset": site,
            "length": 6,
        })
    for reloc_off, _ in SET_TEXT_COLOR_RELOCS:
        changed[reloc_off : reloc_off + 2] = b"\x00\x00"
        report.append({
            "label": f"SetTextColor reloc neutralize (0x{reloc_off:x})",
            "offset": reloc_off,
            "length": 2,
        })
    for site, _, repl, _, _ in SET_TEXT_COLOR_REG_SITES:
        changed[site : site + 6] = repl
        report.append({
            "label": f"SetTextColor reg load redirect (0x{site:x})",
            "offset": site,
            "length": 6,
        })

    changed[STATUS_NAME_FALLBACK_STUB_RAW:status_stub_end] = STATUS_NAME_FALLBACK_STUB
    report.append({
        "label": "Status name English fallback stub",
        "offset": STATUS_NAME_FALLBACK_STUB_RAW,
        "length": len(STATUS_NAME_FALLBACK_STUB),
    })
    for site, _, entry_raw in STATUS_NAME_CALL_SITES:
        disp = entry_raw - (site + 5)
        changed[site : site + 6] = b"\xe8" + struct.pack("<i", disp) + b"\x90"
        report.append({
            "label": f"Status name fallback redirect (0x{site:x})",
            "offset": site,
            "length": 6,
        })

    changed[CHAR_SAV_REFRESH_STUB_RAW:char_stub_end] = CHAR_SAV_REFRESH_STUB
    report.append({
        "label": "Save character name refresh stub",
        "offset": CHAR_SAV_REFRESH_STUB_RAW,
        "length": len(CHAR_SAV_REFRESH_STUB),
    })
    for site, _ in CHAR_SAV_REFRESH_CALL_SITES:
        disp = CHAR_SAV_REFRESH_STUB_RAW - (site + 5)
        changed[site : site + 5] = b"\xe8" + struct.pack("<i", disp)
        report.append({
            "label": f"Save character load refresh redirect (0x{site:x})",
            "offset": site,
            "length": 5,
        })

    if debug_win_hotkey:
        changed[DEBUG_WIN_HOTKEY_STUB_RAW:debug_stub_end] = DEBUG_WIN_HOTKEY_STUB
        report.append({
            "label": "Debug F9 instant-win battle stub",
            "offset": DEBUG_WIN_HOTKEY_STUB_RAW,
            "length": len(DEBUG_WIN_HOTKEY_STUB),
        })
        disp = DEBUG_WIN_HOTKEY_STUB_RAW - (DEBUG_WIN_HOTKEY_CALL_SITE + 5)
        changed[DEBUG_WIN_HOTKEY_CALL_SITE : DEBUG_WIN_HOTKEY_CALL_SITE + 6] = (
            b"\xe8" + struct.pack("<i", disp) + b"\x90"
        )
        report.append({
            "label": "Debug F9 battle win hook (0x31383)",
            "offset": DEBUG_WIN_HOTKEY_CALL_SITE,
            "length": 6,
        })

    if len(changed) != len(alpha):
        raise NativePatchError("Unexpected alpha.dll output size change")
    return bytes(changed), report


def build(
    game: Path,
    output: Path,
    *,
    experimental_engine: bool = False,
    include_first_battle: bool = False,
    include_tutorial: bool = False,
    include_v26_resources: bool = False,
    archive_variant: bool = False,
    debug_win_hotkey: bool = False,
) -> dict:
    game = game.resolve()
    output = output.resolve()
    if output == game or game in output.parents:
        raise NativePatchError("Output must be outside the game directory")
    if output.exists():
        raise NativePatchError(f"Refusing to overwrite an existing output: {output}")

    alpha = verify_alpha(game)
    opening, origin = read_archive_member(game, "Flds", "0001.flg")
    baseline = expected_member_digest()
    if digest(opening) != baseline:
        raise NativePatchError(
            f"Unexpected 0001.flg baseline ({origin}); expected {baseline}, got {digest(opening)}"
        )
    translated, records = apply_exact_replacements(opening, opening_replacements())

    generated = [(OPENING_MEMBER, translated, digest(opening), records)]
    origins = {OPENING_MEMBER: origin}

    if include_first_battle or include_tutorial:
        from native_dialogue import compile_first_battle, compile_tutorial
        additions = []
        if include_first_battle:
            additions.append(compile_first_battle(game))
        if include_tutorial:
            additions.extend(compile_tutorial(game))
        for relative, updated, source_hash, changes, member_origin in additions:
            generated.append((relative, updated, source_hash, changes))
            origins[relative] = member_origin

    if include_v26_resources:
        from native_v26_resources import compile_all_v26_resources
        for relative, updated, source_hash, changes, member_origin in compile_all_v26_resources(game):
            generated.append((relative, updated, source_hash, changes))
            origins[relative] = member_origin

    if experimental_engine:
        modified_alpha, engine_records = apply_exact_replacements(alpha, engine_replacements())
        modified_alpha, ui_records = apply_alpha_ui_replacements(modified_alpha)
        modified_alpha, pe_records = apply_alpha_pe_enhancements(
            modified_alpha, debug_win_hotkey=debug_win_hotkey
        )
        generated.append(("alpha.dll", modified_alpha, digest(alpha), engine_records + ui_records + pe_records))

    if archive_variant:
        from native_pak import build_archive_variants
        for relative, updated, source_hash, changes, member_origin in build_archive_variants(game, generated):
            generated.append((relative, updated, source_hash, changes))
            origins[relative] = member_origin

    manifest = {
        "kind": "research-only-native-opening-prototype",
        "game_version": "Part 1 official 1.04a",
        "gameplay_tested": False,
        "loader_precedence_confirmed": False,
        "locale_free_confirmed": False,
        "disc_free_confirmed": False,
        "experimental_engine": experimental_engine,
        "include_first_battle": include_first_battle,
        "include_tutorial": include_tutorial,
        "include_v26_resources": include_v26_resources,
        "archive_variant": archive_variant,
        "debug_win_hotkey": debug_win_hotkey,
        "member_origin": origin,
        "generated_files": [
            {
                "path": name,
                "origin": origins.get(name, "engine"),
                "source_sha256": source_hash,
                "output_sha256": digest(data),
                "bytes": len(data),
                "replacement_count": len(changes),
                "replacements": changes,
            }
            for name, data, source_hash, changes in generated
        ],
        "warning": (
            "Do not distribute these files: generated resources include original game content. "
            "Do not install without a backed-up, isolated test copy of the game."
        ),
    }

    # All validation precedes output creation; no game file is ever written.
    output.mkdir(parents=True, exist_ok=False)
    for name, data, _, _ in generated:
        destination = output / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "native-opening")
    parser.add_argument(
        "--experimental-engine",
        action="store_true",
        help="Also generate an untested static alpha.dll containing five disc-selection changes",
    )
    parser.add_argument(
        "--include-first-battle", action="store_true",
        help="Compile 12 current translations in Btls/0006.dlg as a native member",
    )
    parser.add_argument(
        "--include-tutorial", action="store_true",
        help="Compile 256 translated tutorial dialogue records across 30 members",
    )
    parser.add_argument(
        "--include-v26-resources", action="store_true",
        help="Compile remaining static v26 tables, characters, chapter maps, and field story records",
    )
    parser.add_argument(
        "--archive-variant", action="store_true",
        help="Also emit untested rebuilt .idx/.pak archives under archive-variant/ as an alternative to loose members",
    )
    parser.add_argument(
        "--debug-win-hotkey", action="store_true",
        help="Debug only: bind F9 during player battle turn to trigger instant battle victory",
    )
    args = parser.parse_args()
    try:
        manifest = build(
            args.game_directory, args.output, experimental_engine=args.experimental_engine,
            include_first_battle=args.include_first_battle, include_tutorial=args.include_tutorial,
            include_v26_resources=args.include_v26_resources,
            archive_variant=args.archive_variant,
            debug_win_hotkey=args.debug_win_hotkey,
        )
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Native patch build failed: {exc}\n")
    print(json.dumps({
        "output": str(args.output.resolve()),
        "files": len(manifest["generated_files"]),
        "opening_records": manifest["generated_files"][0]["replacement_count"],
        "native_dialogue_members": sum(row["path"].startswith("Btls/") for row in manifest["generated_files"]),
        "gameplay_tested": False,
    }, indent=2))


if __name__ == "__main__":
    main()
