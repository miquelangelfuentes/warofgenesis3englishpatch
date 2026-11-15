from __future__ import annotations

import re

from database_text import DATABASE_TEXT_MAP


_DATABASE_NAMES = {korean: english for korean, english, _ in DATABASE_TEXT_MAP}

_ROOTS = {
    "격": "Gyeok",
    "광": "Gwang",
    "기도": "Prayer",
    "네크로": "Necro",
    "디케이": "Decay",
    "라이트닝볼츠": "Lightning",
    "배리어": "Barrier",
    "버써크": "Berserk",
    "블래스": "Bless",
    "블러드러스트": "Bloodlust",
    "비": "Bi",
    "살": "Sal",
    "쇼크웨이브": "Shockwave",
    "쉐도우실드": "Shadow Shield",
    "스피디": "Speedy",
    "썬더블레이드": "Thunder Blade",
    "아이스미사일": "Ice Missile",
    "아이스블레이드": "Ice Blade",
    "아이스실드": "Ice Shield",
    "에너지필드": "Energy Field",
    "참": "Cham",
    "커즈": "Curse",
    "큐어": "Cure",
    "킬링필드": "Killing Field",
    "파": "Pa",
    "프로즌아이스": "Frozen Ice",
    "혼": "Hon",
    "화이어 애로우": "Fire Arrow",
    "화이어볼": "Fireball",
    "화이어블레이드": "Fire Blade",
    "화이어필드": "Fire Field",
    "힐": "Heal",
    "힐윈드": "Heal Wind",
}

_EXACT = {
    "2연": "2-Hit",
    "2연사": "2-Round Burst",
    "3연": "3-Hit",
    "4연": "4-Hit",
    "5연": "5-Hit",
    "6연": "6-Hit",
    "관통사격": "Piercing Shot",
    "근성": "Grit",
    "다연장 미사일": "Multi Missile",
    "다하카_애로우": "Dahaka Arrow",
    "다하카_힐": "Dahaka Heal",
    "단발사격": "Single Shot",
    "럴커공격": "Lurker Attack",
    "마룡 광아탄": "Dragon Fang Shot",
    "마장기마비": "Machina Paralyze",
    "메테오 스트라이크": "Meteor Strike",
    "문라이트": "Moonlight",
    "부메랑공격": "Boomerang",
    "빔라이플공격": "Beam Rifle",
    "빔소드공격": "Beam Sword",
    "새틀라이트어택": "Satellite Attack",
    "소드 브레이크": "Sword Break",
    "소환 (전격 거인)": "Summon Thunder Giant",
    "소환 (준혁이 상상)": "Summon Imaginary",
    "소환 머스펠 헤임": "Summon Muspelheim",
    "소환 어비스 네레이드": "Summon Abyss Nereid",
    "소환 헬카이트": "Summon Hellkite",
    "썬라이트": "Sunlight",
    "아이템 소울": "Item Soul",
    "아이템 큐어": "Item Cure",
    "아이템 힐": "Item Heal",
    "아지다하카9연사": "Azi Dahaka 9-Shot",
    "열기": "Heat",
    "용병파": "Merc Pa",
    "창공격": "Spear Attack",
    "칼공격": "Sword Attack",
    "플라즈마블레이드": "Plasma Blade",
    "화면 필살기": "Screen Special",
    "활공격": "Bow Attack",
}

_NUMBERED_PATTERNS = (
    (r"더블 어택(\d+)", "Double Attack{}"),
    (r"쌍권총(\d+)", "Dual Pistols{}"),
    (r"창필살기(\d+)", "Spear Special{}"),
    (r"플래시소드(\d+)", "Flash Sword{}"),
    (r"활필살기(\d+)", "Bow Special{}"),
)

_MERCENARY_ROOTS = {
    "2연": "2-Hit",
    "2연사": "2-Burst",
    "3연": "3-Hit",
    "3연사": "3-Burst",
    "기관총": "Machine Gun",
    "단발사격": "Single Shot",
    "던지기 공격": "Throw Attack",
    "라이트닝볼츠": "Lightning",
    "바즈카": "Bazooka",
    "부메랑공격": "Boomerang",
    "빔라이플공격": "Beam Rifle",
    "빔소드공격": "Beam Sword",
    "아이스미사일": "Ice Missile",
    "창공격": "Spear Attack",
    "화이어 애로우": "Fire Arrow",
    "칼공격": "Sword Attack",
}


def translate_attack_name(korean: str) -> str | None:
    if korean in _DATABASE_NAMES:
        return _DATABASE_NAMES[korean]
    if korean in _EXACT:
        return _EXACT[korean]

    match = re.fullmatch(r"(.+?)(\d+)", korean)
    if match:
        root, number = match.groups()
        if root in _ROOTS:
            return f"{_ROOTS[root]}{number}"
        spaced_root = root.replace("화이어", "화이어 ", 1)
        if spaced_root in _DATABASE_NAMES:
            return f"{_DATABASE_NAMES[spaced_root]}{number}"

    for pattern, template in _NUMBERED_PATTERNS:
        match = re.fullmatch(pattern, korean)
        if match:
            return template.format(match.group(1))

    match = re.fullmatch(r"필살_화이어볼_(.+)", korean)
    if match:
        return f"Special Fireball {match.group(1)}"

    match = re.fullmatch(r"용병 ?(.+?) 레벨(\d+)", korean)
    if match and match.group(1) in _MERCENARY_ROOTS:
        return f"Merc {_MERCENARY_ROOTS[match.group(1)]} Lv{match.group(2)}"

    match = re.fullmatch(r"용병 (.+?)(\d+)", korean)
    if match and match.group(1) in _MERCENARY_ROOTS:
        return f"Merc {_MERCENARY_ROOTS[match.group(1)]}{match.group(2)}"

    return None
