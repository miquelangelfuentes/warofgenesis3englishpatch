"""Compile remaining static v26 resources into native 1.04a loose game files.

Covers:
- Dats/Item.dat, Dats/Job.dat, Dats/Abi.dat, Dats/Attack.dat (with mod-32000 checksum)
- Flds/*.flg early story/tutorial-intro/Shiban Fortress records (excluding 0001.flg)
- Chars/*.chr full (24-byte) and short (10-byte) inverted character names
- Chps/*.clg chapter-map labels that fit their original slot without shifting offsets
- Eps/episode.eps episode/chapter titles shown in the save/load menu (with mod-32000 checksum)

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


CHARACTER_SHORT_NAME_OVERRIDES: dict[str, str] = {
    "사피 알 딘": "Safi",
}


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
            if replacement != record[24:48]:
                updated[24:48] = replacement
                changes.append({"label": f"Character {filename} eng", "offset": 24, "length": 24})

        english_short = (
            CHARACTER_SHORT_NAME_OVERRIDES.get(korean_short)
            or CHARACTER_NAME_OVERRIDES.get(korean_short)
            or full_name_map.get(korean_short, "")
        )
        if not english_short and english_full:
            english_short = english_full
        if english_short and len(english_short.encode("ascii")) > 10:
            english_short = english_short[:10].rstrip()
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


EPISODE_CHAPTER_MAP: dict[str, str] = {
    # Episode 1 (20 chapters)
    "카디스 요새": "Cardis Fortress",
    "무타나비의 성녀": "Saint of Mutanabi",
    "포위망 돌파": "Breaking the Siege",
    "항구 티비앙": "Port Tivian",
    "사략해적": "Privateers",
    "호위선단": "Escort Convoy",
    "예니체리 얀 지슈카": "Janissary Jan Zizka",
    "카디스 공략작전": "Assault on Cardis",
    "자마후자리의 비밀": "Secret of Jamahuzari",
    "동방밀사": "Eastern Envoy",
    "시지아의 결전": "Battle of Sijia",
    "백의검객": "White-Clad Swordsman",
    "조의선인": "Joui Seonin",
    "불타는 자비단": "Burning Jabidan",
    "광휘의 후예": "Heir of Radiance",
    "사막의 광풍": "Desert Tempest",
    "시지아 방어작전": "Defense of Sijia",
    "운명의 사슬": "Chains of Fate",
    "불사조": "Phoenix",
    "형제": "Brothers",
    # Episode 2 (17 chapters)
    "반기": "Rebellion",
    "바이올라 헤이스팅스": "Viola Hastings",
    "과학마법연구소": "Sci-Magic Lab",
    "버킹엄": "Buckingham",
    "아델라이데 우드빌": "Adelaide Woodville",
    "다카마의 대상": "Merchant of Dakama",
    "크리사오르의 영광": "Glory of Chrysaor",
    "왕성탈환": "Retaking the Capital",
    "레이지 오브 라이언": "Rage of the Lion",
    "난공불락": "Impregnable",
    "호수의 여왕": "Queen of the Lake",
    "커티스침공작전": "Invasion of Curtis",
    "아스타니아의 바람": "Winds of Astania",
    "크림슨 크루세이더": "Crimson Crusader",
    "사막의 덫": "Desert Trap",
    "피로물든 대지": "Blood-Stained Land",
    "무영릉": "Shadowless Tomb",
    # Episode 3 (20 chapters)
    "인페르노의 음모": "Plot of Inferno",
    "임페리얼 발키리": "Imperial Valkyrie",
    "안타나나리보의 괴사": "Antananarivo Mystery",
    "철가면단 등장": "The Iron Mask Appears",
    "수수께끼의 방해자": "Mysterious Intruder",
    "암흑성": "Dark Castle",
    "흑태자교 봉기": "Black Prince Uprising",
    "그라나다": "Granada",
    "폭풍도의 결전": "Battle of Storm Isle",
    "자마후자리": "Jamahuzari",
    "흑전사": "Black Warrior",
    "생츄어리": "Sanctuary",
    "망국의 후예": "Heir of a Fallen Land",
    "사이럽스": "Cyrups",
    "기즈공작의 최후": "Fall of Duke Guise",
    "사막의 검": "Sword of the Desert",
    "살라딘": "Saladin",
    "라이트블링거": "Lightbringer",
    "크리스탈 신전": "Crystal Temple",
    "묵시록": "Apocalypse",
}


def compile_episode_chapters(game: Path) -> list[tuple[str, bytes, str, list[dict], str]]:
    """Translate 22-byte inverted CP949 chapter names in Eps/episode.eps and update checksum."""
    path = game / "Eps" / "episode.eps"
    if not path.is_file():
        raise NativePatchError(f"Missing required episode file: {path}")
    data = path.read_bytes()
    if len(data) < 4:
        raise NativePatchError("Truncated Eps/episode.eps")

    expected_sum = struct.unpack_from("<H", data, len(data) - 2)[0]
    actual_sum = dat_checksum(data[:-2])
    if expected_sum != actual_sum:
        raise NativePatchError(
            f"Checksum mismatch in Eps/episode.eps: expected {expected_sum}, got {actual_sum}"
        )

    updated = bytearray(data)
    changes: list[dict] = []
    off = 0
    episode = 0
    limit = len(data) - 2
    while off < limit:
        episode += 1
        if off + 2 > limit:
            raise NativePatchError(f"Truncated episode header in Eps/episode.eps at 0x{off:x}")
        count = struct.unpack_from("<H", data, off)[0]
        off += 2
        if off + count * 34 > limit:
            raise NativePatchError(
                f"Truncated episode {episode} records in Eps/episode.eps (count={count})"
            )
        for index in range(count):
            name_off = off + 4
            field = data[name_off : name_off + 22]
            end = len(field)
            for marker in (b"\xFF", b"\x00"):
                pos = field.find(marker)
                if pos >= 0 and pos < end:
                    end = pos
            try:
                korean = invert(field[:end]).decode("cp949")
            except UnicodeDecodeError:
                korean = ""
            english = EPISODE_CHAPTER_MAP.get(korean)
            if english is not None:
                encoded = english.encode("ascii")
                if len(encoded) > 21:
                    raise NativePatchError(
                        f"Episode chapter exceeds 21 bytes in Eps/episode.eps "
                        f"Ep{episode} #{index + 1:02d}: {english!r}"
                    )
                replacement = invert(encoded) + b"\xFF" * (22 - len(encoded))
                if replacement != field:
                    updated[name_off : name_off + 22] = replacement
                    changes.append({
                        "label": f"Episode {episode} chapter {index + 1:02d}: {english}",
                        "offset": name_off,
                        "length": 22,
                    })
            off += 34

    if not changes:
        return []
    new_sum = dat_checksum(bytes(updated[:-2]))
    struct.pack_into("<H", updated, len(updated) - 2, new_sum)
    if len(updated) != len(data):
        raise NativePatchError("Unexpected size change in Eps/episode.eps")
    return [("Eps/episode.eps", bytes(updated), digest(data), changes, "loose")]


def compile_all_v26_resources(game: Path) -> list[tuple[str, bytes, str, list[dict], str]]:
    """Compile all remaining static v26 resources in deterministic order."""
    combined: list[tuple[str, bytes, str, list[dict], str]] = []
    combined.extend(compile_field_story(game))
    combined.extend(compile_dat_tables(game))
    combined.extend(compile_characters(game))
    combined.extend(compile_chapter_maps(game))
    combined.extend(compile_episode_chapters(game))
    combined.sort(key=lambda item: item[0].casefold())
    return combined
