from __future__ import annotations

import argparse
import ctypes
import re
import time
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

from database_text import DATABASE_TEXT_MAP
from attack_text import translate_attack_name
from field_story_dialogue import FIELD_STORY_RECORD_MAP
from map_text import MAP_TEXT_MAP
from menu_text import MENU_FRAGMENT_MAP, MENU_TEXT_MAP
from opening_story_dialogue import (
    OPENING_SPEAKER_BY_RECORD,
    OPENING_SPEAKER_NAME_MAP,
    OPENING_STORY_MAP,
)
from tutorial_dialogue import TUTORIAL_DIALOGUE_MAP


PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
SYNCHRONIZE = 0x00100000
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
MEM_PRIVATE = 0x20000
MEM_MAPPED = 0x40000
MEM_IMAGE = 0x1000000
PAGE_NOACCESS = 0x01
PAGE_GUARD = 0x100
PAGE_EXECUTE_READWRITE = 0x40
WRITABLE_MASK = 0x04 | 0x08 | 0x40 | 0x80
WAIT_TIMEOUT = 0x102
SET_TEXT_COLOR_IAT = 0x1010303C
OPEN = b"/m0["
CLOSE = b"]/m1/n"
LOG = Path(__file__).with_name("runtime_name_monitor.log")

NAME_MAP = {
    "살라딘": "Saladn",
    "알 무파사": "Al Mufasa",
    "발라": "Vala",
    "마르자나 ": "Marzana  ",
    "마르자나": "Marzana ",
    "샤프리야르": "Shahriyar ",
    "무카파": "Mukaffa",
    "무카발라": "Muqabala",
    "< 살라딘 집무실 >": "<Saladin Office> ",
    "< 작전회의실 >": "< War Room >  ",
}

# Script records must keep their original byte length. Once the game has copied
# a tag into its zero-padded display buffer, these equal-size replacements can
# restore the final spelling and remove padding without shifting script data.
DISPLAY_BUFFER_MAP = {
    b"Saladn ": (b"Saladin", "Saladin"),
    b"Saladn\x00\x00": (b"Saladin\x00", "Saladin"),
    b"Saladn \x00": (b"Saladin\x00", "Saladin"),
    b"[Saladn]\x00\x00": (b"Saladin\x00\x00\x00", "Saladin"),
    b"Marzana  \x00": (b"Marzana\x00\x00\x00", "Marzana"),
    b"Marzana \x00": (b"Marzana\x00\x00", "Marzana"),
    b"[Marzana  ]\x00": (b"Marzana\x00\x00\x00\x00\x00", "Marzana"),
    b"[Marzana ]\x00": (b"Marzana\x00\x00\x00\x00", "Marzana"),
    b"Shahriyar \x00": (b"Shahriyar\x00\x00", "Shahriyar"),
    b"[Shahriyar ]\x00": (b"Shahriyar\x00\x00\x00\x00", "Shahriyar"),
}

# Battle and town interfaces copy bare CP949 names into fixed, zero-padded UI
# buffers rather than using the opening scene's /m0[...] tags.
BARE_NAME_BUFFER_MAP = {
    "살라딘": ("Saladin", 2),
    "마르자나": ("Marzana", 1),
    "무카파": ("Mukaffa", 2),
    "발라": ("Vala", 1),
    "기파랑": ("Giparang", 4),
}

# Character database display fields are ten bytes and use inverted ASCII for
# English. Matching the complete padded source field makes these replacements
# specific enough to patch writable runtime copies without changing Chars.pak.
CHARACTER_FIELD_MAP = {
    bytes.fromhex("44 13 49 0C 4A 0D FF FF FF FF"): "Saladin",
    bytes.fromhex("47 49 47 5C 3F 25 4C 55 FF FF"): "Marzana",
    bytes.fromhex("46 54 3B 54 39 3B FF FF FF FF"): "Mukaffa",
    bytes.fromhex("44 18 4B 26 38 2B FF FF FF FF"): "Vala",
    bytes.fromhex("4E 1D 39 3B 49 04 FF FF FF FF"): "Giparang",
}

# Longer names use the complete 24-byte character-record field. These appear
# in town status panels and mercenary lists rather than dialogue speaker tags.
CHARACTER_LONG_NAME_MAP = [
    ("발라 디 에빌 아이", "Vala di Evilai", "Character Vala di Evilai"),
    ("알가지", "Ghazi", "Character Ghazi"),
    ("바시아조크", "Bashi-Bazouk", "Character Bashi-Bazouk"),
    ("바시바조크A", "Bashi-Bazouk A", "Character Bashi-Bazouk A"),
    ("바시바조크B", "Bashi-Bazouk B", "Character Bashi-Bazouk B"),
    ("알가지베테랑", "Ghazi Veteran", "Character Ghazi Veteran"),
    ("알가지부메랑", "Ghazi Boomerang", "Character Ghazi Boomerang"),
]

CHARACTER_NAME_OVERRIDES = {
    # Episode 1
    "살라딘": "Saladin",
    "마르자나": "Marzana",
    "무카파": "Mukaffa",
    "발라": "Vala",
    "발라 디 에빌 아이": "Vala di Evilai",
    "사피 알 딘": "Safi al-Din",
    "셰라자드": "Sherazard",
    "샤프리야르": "Shahriyar",
    "알제브르 왈 무카발라": "Al-Jabr wal-Muqabala",
    "알제브르": "Al-Jabr",
    "무카발라": "Muqabala",
    "알 무파사": "Al Mufasa",
    "무파사": "Mufasa",
    "얀 지슈카": "Jan Zizka",
    "얀": "Jan",
    "아두스 베이": "Adus Bey",
    "아두스": "Adus",
    "이마드 에드 진 잔기": "Imad ad-Din Zangi",
    "이마드": "Imad",
    "누르 에드 딘": "Nur ad-Din",
    "누르": "Nur",
    "알 이스파히니": "Al-Isfahani",
    "이스파히니": "Isfahani",
    "오스만 누리파샤": "Osman Nuri Pasha",
    "오스만": "Osman",
    "이그나티어스": "Ignatius",
    "이그나": "Ignatius",
    "기파랑": "Giparang",
    # Episode 2
    "버몬트 대공": "Grand Duke of Beaumont",
    "버몬트": "Vermont",
    "지그문트 박사": "Dr. Sigmund",
    "지그문트": "Sigmund",
    "아델라이데 우드빌": "Adelaide Woodville",
    "아델라이데": "Adelaide",
    "해럴드 깁슨": "Harold Gibson",
    "해럴드": "Harold",
    "아스트럴 스태포트": "Astral Stafford",
    "스태포트": "Stafford",
    "R.엘핀스톤": "Leonardo Elphinstone",
    "레오나르도 엘핀스톤": "Leonardo Elphinstone",
    "엘핀스톤": "Elphinston",
    "로베르 디스카르": "Robert Discard",
    "디스카르": "Discard",
    "모건 르 페이": "Morgan le Fay",
    "모건": "Morgan",
    "윌리엄 헤이스팅스": "William Hastings",
    "윌리엄": "William",
    "노포크 후작": "Marquis Norfolk",
    "노포크": "Norfolk",
    "미카엘로 하워드": "Michael Howard",
    "하워드": "Howard",
    "바이올라 헤이스팅스": "Viola Hastings",
    "바이올라": "Viola",
    "자스퍼 튜더": "Jasper Tudor",
    "자스퍼": "Jasper",
    "루크 한센": "Luke Hansen",
    "루크": "Luke",
    "심넬 램버트": "Lambert Simnel",
    "램버트": "Lambert",
    # Episode 3 & generics
    "알바티니 데 메디치": "Albatini de Medici",
    "알바티니": "Albatini",
    "크리스티앙 메디치": "Christian de Medici",
    "크리스티앙 데 메디치": "Christian de Medici",
    "크리스티앙": "Christian",
    "이자벨 데 메디치": "Isabel de Medici",
    "이자벨": "Isabel",
    "카트린느 메디시스": "Catherine de Medici",
    "카트린느": "Catherine",
    "디안 드 푸와티에": "Diane de Poitiers",
    "디안": "Diane",
    "죠안 카트라이트": "Joan Cartwright",
    "죠안": "Joan",
    "말콤": "Malcolm",
    "도적": "Thief",
    "리치": "Lich",
    "워락": "Warlock",
}

# Disc data is merged into one local view. These branches update the game's
# logical disc number to the requested scenario before accepting the change.
IMAGE_CODE_PATCH_MAP = {
    bytes.fromhex(
        "3B CA 0F 84 46 FF FF FF 85 C9 0F 84 3E FF FF FF 83 F9 05 0F 84 35 FF FF FF"
    ): (
        bytes.fromhex(
            "89 15 58 F4 11 10 E9 43 FF FF FF 90 90 90 90 90 90 90 90 90 90 90 90 90 90"
        ),
        "Logical disc episode selection",
    ),
    bytes.fromhex(
        "8B 0D 58 F4 11 10 8D 57 02 3B CA 74 7A 85 C9 74 76 83 F9 05 74 71"
    ): (
        bytes.fromhex(
            "8D 57 02 89 15 58 F4 11 10 E9 79 00 00 00 90 90 90 90 90 90 90 90"
        ),
        "Logical disc scenario transition 1",
    ),
    bytes.fromhex(
        "8B 0D 58 F4 11 10 BB 01 00 00 00 3B CB 74 71 85 C9 74 6D 83 F9 05 74 68"
    ): (
        bytes.fromhex(
            "BB 01 00 00 00 89 1D 58 F4 11 10 E9 70 00 00 00 90 90 90 90 90 90 90 90"
        ),
        "Logical disc scenario transition 2",
    ),
    bytes.fromhex(
        "8B 15 58 F4 11 10 8D 79 02 3B D7 74 52 85 D2 74 4E 83 FA 05 74 49"
    ): (
        bytes.fromhex(
            "8D 79 02 89 3D 58 F4 11 10 E9 51 00 00 00 90 90 90 90 90 90 90 90"
        ),
        "Logical disc scenario transition 3",
    ),
    bytes.fromhex(
        "8B 0D 58 F4 11 10 BB 01 00 00 00 3B CB 74 37 85 C9 74 33 83 F9 05 74 2E"
    ): (
        bytes.fromhex(
            "BB 01 00 00 00 89 1D 58 F4 11 10 E9 36 00 00 00 90 90 90 90 90 90 90 90"
        ),
        "Logical disc scenario transition 4",
    ),
}

# Version 1.04a keeps the same disc-selection logic but moves its state field
# and changes one long-branch displacement.
IMAGE_CODE_PATCH_MAP.update(
    {
        bytes.fromhex(
            "3B CA 0F 84 0E FF FF FF 85 C9 0F 84 06 FF FF FF 83 F9 05 0F 84 FD FE FF FF"
        ): (
            bytes.fromhex(
                "89 15 F8 F2 11 10 E9 0B FF FF FF 90 90 90 90 90 90 90 90 90 90 90 90 90 90"
            ),
            "Logical disc episode selection",
        ),
        bytes.fromhex(
            "8B 0D F8 F2 11 10 8D 57 02 3B CA 74 7A 85 C9 74 76 83 F9 05 74 71"
        ): (
            bytes.fromhex(
                "8D 57 02 89 15 F8 F2 11 10 E9 79 00 00 00 90 90 90 90 90 90 90 90"
            ),
            "Logical disc scenario transition 1",
        ),
        bytes.fromhex(
            "8B 0D F8 F2 11 10 BB 01 00 00 00 3B CB 74 71 85 C9 74 6D 83 F9 05 74 68"
        ): (
            bytes.fromhex(
                "BB 01 00 00 00 89 1D F8 F2 11 10 E9 70 00 00 00 90 90 90 90 90 90 90 90"
            ),
            "Logical disc scenario transition 2",
        ),
        bytes.fromhex(
            "8B 15 F8 F2 11 10 8D 79 02 3B D7 74 52 85 D2 74 4E 83 FA 05 74 49"
        ): (
            bytes.fromhex(
                "8D 79 02 89 3D F8 F2 11 10 E9 51 00 00 00 90 90 90 90 90 90 90 90"
            ),
            "Logical disc scenario transition 3",
        ),
        bytes.fromhex(
            "8B 0D F8 F2 11 10 BB 01 00 00 00 3B CB 74 37 85 C9 74 33 83 F9 05 74 2E"
        ): (
            bytes.fromhex(
                "BB 01 00 00 00 89 1D F8 F2 11 10 E9 36 00 00 00 90 90 90 90 90 90 90 90"
            ),
            "Logical disc scenario transition 4",
        ),
    }
)

# The first playable Cardis cave battle is member 0006.dlg in Btls.pak. Each
# entry is a fixed-size inverted-CP949 field terminated with 0xFF. English is
# inverted ASCII and padded with additional terminators to preserve all offsets.
FIRST_BATTLE_DIALOGUE_MAP = [
    ("이 동굴이 정말 카디스로  통할까요?", "Does this tunnel lead to Cardis?", 35),
    ("그렇지만,정말 으시시 한데요.", "Still, it is really creepy.", 29),
    ("걱정말고 빨리 움직이기나 해!", "Stop worrying and hurry up!", 29),
    ("입구를 발견했다!", "Entrance found!", 17),
    ("자,어서 위로 올라가 왕녀님을 구하도록 한다.", "Now, head up and rescue the princess.", 44),
    ("카디스 지하 통로", "Cardis Tunnel", 17),
    ("출구의 발견", "Find exit", 12),
    ("아군 부대의 전멸", "All allies lost", 17),
    ("이 지역은 아지다하카의 서식지 근방이다.", "This is near an Azi Dahaka habitat.", 40),
    ("뭐,나하고 함께 다니면 별 문제는 없겠지만...", "Stay close. We should be safe.", 44),
    ("이녀석들 얌전히 있거라.", "Behave yourselves!", 24),
    ("꾸꾸...", "Kuku...", 8),
]

# Dialogue archives are decoded into normal CP949 before the renderer receives
# them. These exact sentence replacements patch that second-stage display copy.
# ASCII spaces fill any unused Korean-byte capacity without moving controls.
DECODED_DIALOGUE_MAP = [
    ("이제 곧 카디스입니다.", "Cardis is just ahead.", "Field line 01"),
    (
        "이대로 정면으로 공격하는 것은 자살행위나 다름이 없습니다.",
        "A frontal attack would be suicide.",
        "Field line 02",
    ),
    ("이 근처일 텐데", "It is nearby", "Field line 03a"),
    ("자, 나를 따라오도록!", "Now, follow me!", "Field line 03b"),
    ("이곳은...", "Here...", "Field line 04"),
    (
        "모두들 나를 따라 차례로 들어오도록!",
        "Everyone, follow me in single file!",
        "Field line 05",
    ),
    (
        "설마... 이곳이 카디스요새로 통하는 것입니까?",
        "Does this lead to Cardis Fortress?",
        "Field line 06",
    ),
    (
        "카디스요새에 이런 통로가 있다는 이야기는 못 들었었는데...",
        "I never heard of a passage in Cardis Fortress...",
        "Field line 07",
    ),
    ("아무도 모르니까 비밀통로 아닌가.", "That is why it is secret.", "Field line 08a"),
    ("나를 못 믿겠다는 건가?", "You do not trust me?", "Field line 08b"),
    ("아닙니다. 너무 뜻밖이어서...", "No. It was unexpected...", "Field line 09a"),
    (
        "대장이 이런 곳의 통로를 알고 있을 줄이야...",
        "I never thought you knew this passage...",
        "Field line 09b",
    ),
    (
        "후후후... 누구에게나 비장의 무기는 하나쯤 있는 법이야.",
        "Heh heh... Everyone has a secret weapon.",
        "Field line 10a",
    ),
    ("모두들 서두르자고!", "Everyone, hurry!", "Field line 10b"),
    ("이 동굴이 정말 카디스로  통할까요?", "Does this tunnel lead to Cardis?", "Battle line 01 buffer"),
    ("이 동굴이 정말 카디스로 통할까요?", "Does this tunnel lead to Cardis?", "Battle line 01 compact buffer"),
    ("그렇지만,정말 으시시 한데요.", "Still, it is really creepy.", "Battle line 02 buffer"),
    ("걱정말고 빨리 움직이기나 해!", "Stop worrying and hurry up!", "Battle line 03 buffer"),
    ("입구를 발견했다!", "Entrance found!", "Battle line 04 buffer"),
    (
        "자,어서 위로 올라가 왕녀님을 구하도록 한다.",
        "Now, head up and rescue the princess.",
        "Battle line 05 buffer",
    ),
    ("카디스 지하 통로", "Cardis Tunnel", "Battle line 06 buffer"),
    ("출구의 발견", "Find exit", "Battle line 07 buffer"),
    ("아군 부대의 전멸", "All allies lost", "Battle line 08 buffer"),
    (
        "이 지역은 아지다하카의 서식지 근방이다.",
        "This is near an Azi Dahaka habitat.",
        "Battle line 09 buffer",
    ),
    (
        "뭐,나하고 함께 다니면 별 문제는 없겠지만...",
        "Stay close. We should be safe.",
        "Battle line 10 buffer",
    ),
    ("이녀석들 얌전히 있거라.", "Behave yourselves!", "Battle line 11 buffer"),
    ("꾸꾸...", "Kuku...", "Battle line 12 buffer"),
]


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wintypes.DWORD),
        ("PartitionId", wintypes.WORD),
        ("RegionSize", ctypes.c_size_t),
        ("State", wintypes.DWORD),
        ("Protect", wintypes.DWORD),
        ("Type", wintypes.DWORD),
    ]



from catalogue_loader import load_group
FIRST_BATTLE_DIALOGUE_MAP = load_group("first_battle")


from catalogue_loader import load_group
DECODED_DIALOGUE_MAP = load_group("decoded_dialogue")

def append_log(message: str) -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with LOG.open("a", encoding="ascii") as handle:
        handle.write(f"[{timestamp}] {message}\n")


def encode_inverted(text: str, encoding: str) -> bytes:
    return bytes(0xFF - value for value in text.encode(encoding))


def decode_inverted_field(field: bytes, encoding: str) -> str:
    encoded = re.split(b"[\x00\xFF]", field, maxsplit=1)[0]
    return bytes(0xFF - value for value in encoded).decode(encoding)


def build_character_table_patterns(
    game_directory: Path,
) -> dict[bytes, tuple[bytes, str]]:
    archive = game_directory / "Chars" / "Chars.pak"
    data = archive.read_bytes()
    record_size = 175
    if not data or len(data) % record_size:
        raise ValueError(f"Unexpected character archive size: {archive}")

    rows = []
    full_name_map = {}
    for index in range(len(data) // record_size):
        record = data[index * record_size : (index + 1) * record_size]
        korean_full = decode_inverted_field(record[:24], "cp949")
        try:
            english_full = decode_inverted_field(record[24:48], "ascii").strip()
        except UnicodeDecodeError:
            english_full = ""
        english_full = CHARACTER_NAME_OVERRIDES.get(korean_full, english_full)
        korean_short = decode_inverted_field(record[48:58], "cp949")
        if english_full:
            full_name_map.setdefault(korean_full, english_full)
        rows.append((index, record, korean_full, english_full, korean_short))

    patterns = {}
    for index, record, korean_full, english_full, korean_short in rows:
        if english_full and any(ord(character) > 127 for character in korean_full):
            replacement = encode_inverted(english_full, "ascii")
            replacement += b"\xFF" * (24 - len(replacement))
            if len(replacement) != 24:
                raise ValueError(
                    f"Character name exceeds its 24-byte field: "
                    f"{index:04d}: {english_full!r}"
                )
            label = f"Character {index:04d} full"
            patterns[record[:24]] = (replacement, label)

            decoded_source = korean_full.encode("cp949")
            decoded_source += b"\x00" * (24 - len(decoded_source))
            decoded_output = english_full.encode("ascii")
            decoded_output += b"\x00" * (24 - len(decoded_output))
            patterns[decoded_source] = (decoded_output, label)

        english_short = full_name_map.get(korean_short, "")
        if not english_short and len(english_full) <= 10:
            english_short = english_full
        if (
            english_short
            and len(english_short) <= 10
            and any(ord(character) > 127 for character in korean_short)
        ):
            replacement = encode_inverted(english_short, "ascii")
            replacement += b"\xFF" * (10 - len(replacement))
            label = f"Character {index:04d} short"
            patterns[record[48:58]] = (replacement, label)

            decoded_source = korean_short.encode("cp949")
            decoded_source += b"\x00" * (10 - len(decoded_source))
            decoded_output = english_short.encode("ascii")
            decoded_output += b"\x00" * (10 - len(decoded_output))
            patterns[decoded_source] = (decoded_output, label)
    return patterns


def build_attack_table_patterns(
    game_directory: Path,
) -> dict[bytes, tuple[bytes, str]]:
    attack_path = game_directory / "Dats" / "Attack.dat"
    if not attack_path.is_file():
        return {}
    data = attack_path.read_bytes()
    if len(data) < 4:
        return {}
    record_count = int.from_bytes(data[:2], "little")
    payload_size = len(data) - 4
    if record_count <= 0 or payload_size % record_count:
        return {}
    record_size = payload_size // record_count
    if record_size < 30:
        return {}

    patterns = {}
    for index in range(record_count):
        record_start = 2 + index * record_size
        source_field = data[record_start : record_start + 30]
        terminator = source_field.find(b"\xFF")
        encoded_source = source_field if terminator < 0 else source_field[:terminator]
        try:
            korean = bytes((0xFF - value) & 0xFF for value in encoded_source).decode(
                "cp949"
            )
        except UnicodeDecodeError:
            continue
        english = translate_attack_name(korean)
        if not english:
            continue
        encoded_english = encode_inverted(english, "ascii")
        if len(encoded_english) > 30:
            raise ValueError(f"Attack name is too long: {korean!r} -> {english!r}")
        replacement = encoded_english + b"\xFF" * (30 - len(encoded_english))
        label = f"Attack {english}"
        patterns[source_field] = (replacement, label)

        decoded_source = korean.encode("cp949")
        decoded_output = english.encode("ascii")
        decoded_original = decoded_source + b"\x00" * (30 - len(decoded_source))
        decoded_replacement = decoded_output + b"\x00" * (30 - len(decoded_output))
        patterns[decoded_original] = (decoded_replacement, label)
    return patterns


def build_patterns(
    game_directory: Path | None = None,
) -> dict[bytes, tuple[bytes, str]]:
    patterns = {}
    patterns.update(IMAGE_CODE_PATCH_MAP)
    from catalogue_loader import table_patterns, extra_patterns
    patterns.update(table_patterns())
    for korean, english, label in FIELD_STORY_RECORD_MAP:
        original = korean.encode("cp949") + b"\x00"
        korean_name, _ = korean.split("/m1/n", 1)
        english_name, english_body = english.split("/m1/n", 1)
        korean_name_width = len(korean_name.removeprefix("/m0").encode("cp949"))
        english_name_bytes = english_name.removeprefix("/m0").encode("ascii")
        if label.startswith("Tutorial intro "):
            replacement_name = english_name_bytes
        else:
            if len(english_name_bytes) > korean_name_width:
                raise ValueError(
                    f"Field speaker exceeds its fixed display slot: "
                    f"{label}: {english_name!r}"
                )
            replacement_name = english_name_bytes + b" " * (
                korean_name_width - len(english_name_bytes)
            )
        replacement_text = b"/m0" + replacement_name + b"/m1/n"
        replacement_text += english_body.encode("ascii")
        replacement = replacement_text + b"\x00"
        replacement += b"\x00" * (len(original) - len(replacement))
        if len(replacement_text) + 1 > len(original) or len(replacement) != len(original):
            raise ValueError(f"Field record is too long: {label}: {english!r}")
        patterns[original] = (replacement, label)
    for korean, english, label in MENU_TEXT_MAP:
        original = korean.encode("cp949") + b"\x00"
        replacement_text = english.encode("ascii")
        replacement = replacement_text + b"\x00"
        replacement += b"\x00" * (len(original) - len(replacement))
        if len(replacement_text) + 1 > len(original) or len(replacement) != len(original):
            raise ValueError(f"Menu label is too long: {label}: {english!r}")
        patterns[original] = (replacement, label)
    for korean, english, label in MENU_FRAGMENT_MAP:
        original = korean.encode("cp949")
        replacement_text = english.encode("ascii")
        replacement = replacement_text + b" " * (len(original) - len(replacement_text))
        if len(replacement_text) > len(original) or len(replacement) != len(original):
            raise ValueError(f"Menu fragment is too long: {label}: {english!r}")
        patterns[original] = (replacement, label)
    for korean, english in NAME_MAP.items():
        original = OPEN + korean.encode("cp949") + CLOSE
        replacement = b"/m0" + english.rstrip().encode("ascii")
        replacement += b" " * (len(original) - len(replacement) - len(b"/m1/n"))
        replacement += b"/m1/n"
        if len(original) != len(replacement):
            raise ValueError(f"Unsafe mapping length: {korean!r} -> {english!r}")
        patterns[original] = (replacement, english.rstrip())
    for original, (replacement, label) in DISPLAY_BUFFER_MAP.items():
        if len(original) != len(replacement):
            raise ValueError(f"Unsafe display-buffer mapping: {label!r}")
        patterns[original] = (replacement, label)
    for korean, (english, trailing_zeros) in BARE_NAME_BUFFER_MAP.items():
        original = korean.encode("cp949") + b"\x00" * trailing_zeros
        replacement = english.encode("ascii") + b"\x00"
        replacement += b"\x00" * (len(original) - len(replacement))
        if len(original) != len(replacement):
            raise ValueError(f"Unsafe bare-name mapping: {korean!r} -> {english!r}")
        patterns[original] = (replacement, english)
    for original, english in CHARACTER_FIELD_MAP.items():
        encoded = encode_inverted(english, "ascii")
        replacement = encoded + b"\xFF" * (len(original) - len(encoded))
        if len(original) != len(replacement):
            raise ValueError(f"Character-field name is too long: {english!r}")
        patterns[original] = (replacement, english)
    for korean, english, label in CHARACTER_LONG_NAME_MAP:
        source_text = encode_inverted(korean, "cp949")
        replacement_text = encode_inverted(english, "ascii")
        if len(source_text) > 24 or len(replacement_text) > 24:
            raise ValueError(f"Character name is too long: {label}: {english!r}")
        original = source_text + b"\xFF" * (24 - len(source_text))
        replacement = replacement_text + b"\xFF" * (24 - len(replacement_text))
        patterns[original] = (replacement, label)

        decoded_original = korean.encode("cp949") + b"\x00" * (
            24 - len(korean.encode("cp949"))
        )
        decoded_replacement = english.encode("ascii") + b"\x00" * (
            24 - len(english.encode("ascii"))
        )
        patterns[decoded_original] = (decoded_replacement, label)

        if len(english.encode("ascii")) <= len(korean.encode("cp949")):
            compact_original = korean.encode("cp949") + b"\x00"
            compact_replacement = english.encode("ascii") + b"\x00"
            compact_replacement += b"\x00" * (
                len(compact_original) - len(compact_replacement)
            )
            patterns[compact_original] = (compact_replacement, label)
    for korean, english, label in DATABASE_TEXT_MAP:
        if korean == english:
            continue
        if label.startswith("Ability ") and len(english) > 14:
            raise ValueError(
                f"Ability name exceeds the 14-character LV-column limit: "
                f"{label}: {english!r}"
            )
        source_text = encode_inverted(korean, "cp949")
        replacement_text = encode_inverted(english, "ascii")
        if len(source_text) > 30 or len(replacement_text) > 30:
            raise ValueError(f"Database name is too long: {label}: {english!r}")
        original = source_text + b"\xFF" * (30 - len(source_text))
        replacement = replacement_text + b"\xFF" * (30 - len(replacement_text))
        patterns[original] = (replacement, label)

        # Database tables are decoded into conventional zero-padded character
        # arrays before shops and status panels draw them. Match that second
        # form without touching ordinary dialogue words.
        decoded_source = korean.encode("cp949")
        decoded_replacement = english.encode("ascii")
        buffer_size = max(30, len(decoded_source) + 1, len(decoded_replacement) + 1)
        decoded_original = decoded_source + b"\x00" * (buffer_size - len(decoded_source))
        decoded_output = decoded_replacement + b"\x00" * (
            buffer_size - len(decoded_replacement)
        )
        patterns[decoded_original] = (decoded_output, label)

        # Most list controls make a compact null-terminated copy instead of
        # retaining the full database field. Limit this fallback to names of
        # at least two characters so ordinary one-syllable dialogue words are
        # never mistaken for menu entries.
        if len(korean) >= 2 and len(decoded_replacement) <= len(decoded_source):
            compact_original = decoded_source + b"\x00"
            compact_output = decoded_replacement + b"\x00"
            compact_output += b"\x00" * (len(compact_original) - len(compact_output))
            patterns[compact_original] = (compact_output, label)
    for korean, english, label in MAP_TEXT_MAP:
        original = encode_inverted(korean, "cp949") + b"\xFF"
        replacement_text = encode_inverted(english, "ascii")
        replacement = replacement_text + b"\xFF" * (
            len(original) - len(replacement_text)
        )
        if len(replacement_text) > len(original) or len(replacement) != len(original):
            raise ValueError(f"Unsafe map label: {label}: {english!r}")
        patterns[original] = (replacement, f"Map {label}")

        # Chapter labels also pass through decoded, null-terminated buffers.
        # Space padding preserves the following fields while moving the null
        # terminator nowhere.
        decoded_original = korean.encode("cp949") + b"\x00"
        decoded_text = english.encode("ascii")
        if len(decoded_text) + 1 <= len(decoded_original):
            decoded_output = decoded_text + b" " * (
                len(decoded_original) - len(decoded_text) - 1
            ) + b"\x00"
            patterns[decoded_original] = (decoded_output, f"Map {label}")
    for line_number, (korean, english, field_length) in enumerate(
        FIRST_BATTLE_DIALOGUE_MAP, start=1
    ):
        original = encode_inverted(korean, "cp949") + b"\xFF"
        replacement_text = encode_inverted(english, "ascii")
        replacement = replacement_text + b"\xFF" * (field_length - len(replacement_text))
        if len(original) != field_length or len(replacement) != field_length:
            raise ValueError(f"Unsafe first-battle line {line_number}: {english!r}")
        patterns[original] = (replacement, f"Battle line {line_number:02d}")
    for korean, english, label in DECODED_DIALOGUE_MAP:
        original = korean.encode("cp949")
        replacement_text = english.encode("ascii")
        replacement = replacement_text + b" " * (len(original) - len(replacement_text))
        if len(replacement_text) > len(original) or len(replacement) != len(original):
            raise ValueError(f"Decoded dialogue is too long: {label}: {english!r}")
        patterns[original] = (replacement, label)
    for member, line_number, korean, english in TUTORIAL_DIALOGUE_MAP:
        label = f"Tutorial {member} line {line_number:02d}"
        visible_text = english.replace("/n", "").replace("/s3", "")
        if member == "0415.dlg" and 4 <= line_number <= 46 and len(visible_text) > 28:
            raise ValueError(
                f"Tutorial line exceeds the first-floor bubble limit: "
                f"{label}: {english!r}"
            )
        original = encode_inverted(korean, "cp949") + b"\xFF"
        replacement_text = encode_inverted(english, "ascii")
        replacement = replacement_text + b"\xFF" * (
            len(original) - len(replacement_text)
        )
        if len(replacement_text) > len(original) or len(replacement) != len(original):
            raise ValueError(f"Unsafe tutorial line: {label}: {english!r}")
        patterns[original] = (replacement, label)

        decoded_original = korean.encode("cp949")
        decoded_text = english.encode("ascii")
        decoded_replacement = decoded_text + b"\x00" * (
            len(decoded_original) - len(decoded_text)
        )
        if len(decoded_text) > len(decoded_original):
            raise ValueError(f"Decoded tutorial line is too long: {label}: {english!r}")
        patterns[decoded_original] = (decoded_replacement, f"{label} buffer")
    for korean, english, label in OPENING_STORY_MAP:
        record_number = int(label.rsplit(" ", 1)[1])
        korean_speaker = OPENING_SPEAKER_BY_RECORD[record_number]
        english_speaker = OPENING_SPEAKER_NAME_MAP[korean_speaker]
        original = OPEN + korean_speaker.encode("cp949") + CLOSE
        original += korean.encode("cp949") + b"\x00"
        original_name_width = len(b"[" + korean_speaker.encode("cp949") + b"]")
        replacement_name = english_speaker.encode("ascii")
        replacement_name += b" " * (original_name_width - len(replacement_name))
        replacement_text = b"/m0" + replacement_name + b"/m1/n"
        replacement_text += english.encode("ascii")
        replacement = replacement_text + b"\x00"
        replacement += b"\x00" * (len(original) - len(replacement))
        if len(replacement_text) + 1 > len(original) or len(replacement) != len(original):
            raise ValueError(f"Opening record is too long: {label}: {english!r}")
        patterns[original] = (replacement, label)
    for source, value in extra_patterns().items():
        if source in patterns and patterns[source][0] != value[0]:
            raise ValueError(f"Additional mapping conflicts with existing text: {value[1]}")
        patterns[source] = value
    return patterns


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("pid", type=int)
    parser.add_argument("--game-directory", type=Path)
    args = parser.parse_args()
    patterns = build_patterns(args.game_directory)
    ordered_patterns = sorted(
        patterns.items(), key=lambda item: len(item[0]), reverse=True
    )

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.VirtualQueryEx.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        ctypes.POINTER(MEMORY_BASIC_INFORMATION),
        ctypes.c_size_t,
    ]
    kernel32.VirtualQueryEx.restype = ctypes.c_size_t
    kernel32.ReadProcessMemory.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    kernel32.ReadProcessMemory.restype = wintypes.BOOL
    kernel32.WriteProcessMemory.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_size_t),
    ]
    kernel32.WriteProcessMemory.restype = wintypes.BOOL
    kernel32.VirtualProtectEx.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        ctypes.c_size_t,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.VirtualProtectEx.restype = wintypes.BOOL
    kernel32.VirtualAllocEx.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        ctypes.c_size_t,
        wintypes.DWORD,
        wintypes.DWORD,
    ]
    kernel32.VirtualAllocEx.restype = ctypes.c_void_p
    kernel32.FlushInstructionCache.argtypes = [
        wintypes.HANDLE,
        ctypes.c_void_p,
        ctypes.c_size_t,
    ]
    kernel32.FlushInstructionCache.restype = wintypes.BOOL
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    access = (
        PROCESS_QUERY_INFORMATION
        | PROCESS_VM_OPERATION
        | PROCESS_VM_READ
        | PROCESS_VM_WRITE
        | SYNCHRONIZE
    )
    process = kernel32.OpenProcess(access, False, args.pid)
    if not process:
        raise ctypes.WinError(ctypes.get_last_error())

    append_log(f"Monitoring game PID {args.pid}")
    totals = {label: 0 for _, label in patterns.values()}
    regex_cache = {}
    region_fingerprints = {}

    def install_default_white_text_hook() -> None:
        original = ctypes.c_uint32()
        read = ctypes.c_size_t()
        if not kernel32.ReadProcessMemory(
            process,
            ctypes.c_void_p(SET_TEXT_COLOR_IAT),
            ctypes.byref(original),
            ctypes.sizeof(original),
            ctypes.byref(read),
        ) or read.value != ctypes.sizeof(original):
            raise ctypes.WinError(ctypes.get_last_error())

        # The game uses 0xFFFFFFFF as its default white COLORREF. Modern GDI
        # treats that value as invalid, leaving the previous (usually black)
        # color selected. Convert only that sentinel to real RGB white.
        stub = bytes.fromhex(
            "8B 44 24 08 83 F8 FF 75 08 C7 44 24 08 FF FF FF 00 B8"
        )
        stub += original.value.to_bytes(4, "little")
        stub += bytes.fromhex("FF E0")

        remote = kernel32.VirtualAllocEx(
            process,
            None,
            len(stub),
            MEM_COMMIT | MEM_RESERVE,
            PAGE_EXECUTE_READWRITE,
        )
        remote_address = int(remote or 0)
        if not remote_address or remote_address > 0xFFFFFFFF:
            raise ctypes.WinError(ctypes.get_last_error())

        written = ctypes.c_size_t()
        stub_buffer = ctypes.create_string_buffer(stub)
        if not kernel32.WriteProcessMemory(
            process,
            ctypes.c_void_p(remote_address),
            stub_buffer,
            len(stub),
            ctypes.byref(written),
        ) or written.value != len(stub):
            raise ctypes.WinError(ctypes.get_last_error())

        old_protect = wintypes.DWORD()
        if not kernel32.VirtualProtectEx(
            process,
            ctypes.c_void_p(SET_TEXT_COLOR_IAT),
            ctypes.sizeof(ctypes.c_uint32),
            PAGE_EXECUTE_READWRITE,
            ctypes.byref(old_protect),
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            hook_pointer = ctypes.c_uint32(remote_address)
            written = ctypes.c_size_t()
            if not kernel32.WriteProcessMemory(
                process,
                ctypes.c_void_p(SET_TEXT_COLOR_IAT),
                ctypes.byref(hook_pointer),
                ctypes.sizeof(hook_pointer),
                ctypes.byref(written),
            ) or written.value != ctypes.sizeof(hook_pointer):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            restored = wintypes.DWORD()
            kernel32.VirtualProtectEx(
                process,
                ctypes.c_void_p(SET_TEXT_COLOR_IAT),
                ctypes.sizeof(ctypes.c_uint32),
                old_protect.value,
                ctypes.byref(restored),
            )

        kernel32.FlushInstructionCache(
            process, ctypes.c_void_p(remote_address), len(stub)
        )
        append_log("Installed default-white text compatibility hook")

    def patch_memory(
        selected_patterns: list[tuple[bytes, tuple[bytes, str]]],
        memory_types: tuple[int, ...],
        allow_read_only: bool,
        *,
        scan_id: str,
        max_region_size: int = 8 * 1024 * 1024,
        address_start: int = 0,
        address_end: int = 0x7FFF0000,
    ) -> dict[str, int]:
        patched = {label: 0 for _, (_, label) in selected_patterns}
        for label in patched:
            totals.setdefault(label, 0)
        if not selected_patterns:
            return patched
        pattern_key = tuple(original for original, _ in selected_patterns)
        if pattern_key not in regex_cache:
            expression = b"|".join(re.escape(original) for original in pattern_key)
            regex_cache[pattern_key] = re.compile(expression)
        matcher = regex_cache[pattern_key]
        selected_lookup = dict(selected_patterns)
        address = address_start
        while address < address_end:
            mbi = MEMORY_BASIC_INFORMATION()
            queried = kernel32.VirtualQueryEx(
                process, ctypes.c_void_p(address), ctypes.byref(mbi), ctypes.sizeof(mbi)
            )
            if not queried:
                address += 0x1000
                continue
            base = int(mbi.BaseAddress or 0)
            size = int(mbi.RegionSize)
            eligible = (
                mbi.State == MEM_COMMIT
                and mbi.Type in memory_types
                and (allow_read_only or bool(mbi.Protect & WRITABLE_MASK))
                and not bool(mbi.Protect & PAGE_NOACCESS)
                and not bool(mbi.Protect & PAGE_GUARD)
                and 0 < size <= max_region_size
                and base < address_end
                and base + size > address_start
            )
            if eligible:
                buffer = ctypes.create_string_buffer(size)
                read = ctypes.c_size_t()
                if kernel32.ReadProcessMemory(
                    process, ctypes.c_void_p(base), buffer, size, ctypes.byref(read)
                ):
                    data = buffer.raw[: read.value]
                    fingerprint_key = (scan_id, base, size)
                    fingerprint = hash(data)
                    if region_fingerprints.get(fingerprint_key) == fingerprint:
                        next_address = base + size
                        address = (
                            next_address if next_address > address else address + 0x1000
                        )
                        continue
                    region_fingerprints[fingerprint_key] = fingerprint
                    for match in list(matcher.finditer(data)):
                            original = match.group(0)
                            replacement, label = selected_lookup[original]
                            pos = match.start()
                            target = base + pos
                            written = ctypes.c_size_t()
                            replacement_buffer = ctypes.create_string_buffer(replacement)
                            old_protect = wintypes.DWORD()
                            protection_changed = False
                            if not bool(mbi.Protect & WRITABLE_MASK):
                                protection_changed = bool(
                                    kernel32.VirtualProtectEx(
                                        process,
                                        ctypes.c_void_p(target),
                                        len(replacement),
                                        PAGE_EXECUTE_READWRITE,
                                        ctypes.byref(old_protect),
                                    )
                                )
                            ok = kernel32.WriteProcessMemory(
                                process,
                                ctypes.c_void_p(target),
                                replacement_buffer,
                                len(replacement),
                                ctypes.byref(written),
                            )
                            if protection_changed:
                                restored = wintypes.DWORD()
                                kernel32.VirtualProtectEx(
                                    process,
                                    ctypes.c_void_p(target),
                                    len(replacement),
                                    old_protect.value,
                                    ctypes.byref(restored),
                                )
                            if ok and written.value == len(replacement):
                                patched[label] += 1
                                totals[label] += 1
            next_address = base + size
            address = next_address if next_address > address else address + 0x1000
        return patched

    def log_changes(prefix: str, changed_counts: dict[str, int]) -> None:
        changed = {name: count for name, count in changed_counts.items() if count}
        if changed:
            summary = ", ".join(f"{name}={count}" for name, count in sorted(changed.items()))
            append_log(f"{prefix}{summary}")

    try:
        menu_labels = {label for _, _, label in MENU_TEXT_MAP}
        code_labels = {label for _, label in IMAGE_CODE_PATCH_MAP.values()}
        menu_labels.update(code_labels)
        image_patterns = [
            item for item in ordered_patterns if item[1][1] in menu_labels
        ]
        database_labels = {label for _, _, label in DATABASE_TEXT_MAP}
        database_labels.update(
            label for _, label in patterns.values() if label.startswith("Attack ")
        )
        map_labels = {f"Map {label}" for _, _, label in MAP_TEXT_MAP}
        database_patterns = [
            item for item in ordered_patterns if item[1][1] in database_labels
        ]
        map_patterns = [item for item in ordered_patterns if item[1][1] in map_labels]
        runtime_patterns = [
            item
            for item in ordered_patterns
            if item[1][1] not in code_labels
            and item[1][1] not in database_labels
            and item[1][1] not in map_labels
        ]
        runtime_patterns.sort(key=lambda item: len(item[0]), reverse=True)
        hook_installed = False
        image_scan_at = 0.0
        database_scan_at = 0.0
        map_scan_at = 0.0
        fast_scan_until = time.monotonic() + 15.0

        while kernel32.WaitForSingleObject(process, 0) == WAIT_TIMEOUT:
            runtime_changes = patch_memory(
                runtime_patterns,
                (MEM_PRIVATE, MEM_MAPPED),
                allow_read_only=True,
                scan_id="runtime",
            )
            log_changes("Patched ", runtime_changes)
            now = time.monotonic()
            if now >= database_scan_at:
                log_changes(
                    "Patched database: ",
                    patch_memory(
                        database_patterns,
                        (MEM_PRIVATE, MEM_MAPPED),
                        allow_read_only=True,
                        scan_id="database",
                    ),
                )
                database_scan_at = now + 0.5
            if now >= map_scan_at:
                log_changes(
                    "Patched maps: ",
                    patch_memory(
                        map_patterns,
                        (MEM_PRIVATE, MEM_MAPPED),
                        allow_read_only=True,
                        scan_id="maps",
                    ),
                )
                map_scan_at = now + 0.1
            if not hook_installed:
                try:
                    install_default_white_text_hook()
                    hook_installed = True
                except OSError:
                    pass
            if now >= image_scan_at:
                log_changes(
                    "Patched static menus: ",
                    patch_memory(
                        image_patterns,
                        (MEM_IMAGE,),
                        allow_read_only=True,
                        scan_id="alpha-image",
                        max_region_size=2 * 1024 * 1024,
                        address_start=0x10000000,
                        address_end=0x10200000,
                    ),
                )
                image_scan_at = now + 0.5
            time.sleep(0.02 if now < fast_scan_until else 0.1)
    finally:
        kernel32.CloseHandle(process)

    summary = ", ".join(f"{name}={count}" for name, count in sorted(totals.items()) if count)
    append_log(f"Game exited. Totals: {summary or 'none'}")


if __name__ == "__main__":
    main()
