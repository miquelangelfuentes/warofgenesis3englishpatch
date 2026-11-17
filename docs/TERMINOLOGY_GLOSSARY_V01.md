# Glossary v0.1 — War of Genesis III Part 1 (editorial working terms)

**Status: draft, editorial approval pending.** This is a source-anchored
working termbase, not a claim of definitive official English names.
It does **not** modify the active in-game translation.

The primary source is the original Korean in
`patch/catalogue/opening.json` and `patch/catalogue/field.json`,
including the text labels on individual opening records. Working
English forms are the current translation catalogues. Where indicated,
external English-labelled character art or Korean-language franchise
reference pages provide **secondary evidence**, not proof of a
developer-approved 1999 English spelling.

## Canon decisions and open questions

| Korean in original | Current English / preferred working form | Editorial status | Source and reason |
| --- | --- | --- | --- |
| 시반슈미터 | **Shivan Scimitars** (company); *Shivan Scimitar* (possible singular/title) | **HOLD — verify title and number** | Opening 42 uses `Shivan Scimitars`; Korean reference [시반 슈미터](https://seore.org/raw/%EC%8B%9C%EB%B0%98%20%EC%8A%88%EB%AF%B8%ED%84%B0) glosses the name as **Shivan Scimitar**, singular; other working documents use `Shiban Schmitter`. The distinction between the company, unit/class and Episode 1 title needs confirmation. Do not perform global replacement. |
| 살라딘 | **Saladin** | Working | Opening speaker map; English-labelled [character art](https://www.creativeuncut.com/art_war-of-genesis-3_a.html) corroborates |
| 셰라자드 | **Sherazard** | Working | Openings 22–25; same English spelling in character-art gallery |
| 샤프리야르 | **Shahriyar** | Working | Opening 14, 16, 38 and speaker map |
| 알 무파사 | **Al Mufasa** | Working | Opening 14 and speaker map |
| 마르자나 | **Marzana** | Working | Opening 31; field 01, 06; character-art gallery |
| 발라 | **Bala** | Working | Opening speaker map and field 07 |
| 무카파 | **Mukafa**; variant **Mukapah** | **HOLD — external spelling conflict** | Opening speaker map currently Mukafa; character-art gallery uses **Mukapah**, possibly a preferred Romanization. Confirm before mass translation |
| 무카발라 | **Mukabala** | Working; identity distinction required | Openings 15, 25; separate from Mukafa, never conflate |
| 기파랑 | **Gipayrang**; variant **Gifarang** | **HOLD — external spelling conflict** | Field tutorial introduction identifies Gipayrang; character-art gallery uses **Gifarang** |
| 사피 알 딘 | **Safi al-Din**; variant **Sapi Al Din** | **HOLD — authority/source conflict** | Opening 15 active translation Safi al-Din; English-labelled character art uses Sapi Al Din. Verify Korean transcription and identity before deciding |
| 오스만 누리파샤 | **Osman Nuri Pasha**; variant **Osman Nurifasha** | Working, review title spacing | Opening 28; character-art gallery gives Osman Nurifasha |
| 투르 | **Tour** | Working | Opening 19; field tutorial 03 |
| 카디스 | **Cardis** / **Cardis Fortress** | Working | Openings 11, 34, 49, 52; field 06 |
| 무타나비 | **Mutanabi** | Working | Opening 25; transliteration still needs canonical review |
| 아지다하카 | **Azi Dahaka** | Working | Opening 52; tutorial introduction |
| 예니체리 | **Janissary** / **Janissaries** | Working | Openings 05, 15, 19, 21; rank/faction-specific usage, not generic soldier |
| 칼리프 | **Caliph** | Working; maintain role | Openings 02, 19, 49; distinguish ruler/faction from the Sultan |
| 술탄 | **Sultan** | Working; maintain role | Openings 11, 25, 49 |
| 백의성녀 | **White Saint** | Working; review epithet context | Opening 23 (Sherazard); not a substitute for her name in dialogue |
| 휘하무슬림들 | **Muslim followers** (current pilot); possibly a named in-world religious/class group | **HOLD — semantic and worldbuilding** | Opening 25. Avoid assuming this has exactly the contemporary English religious sense; some game material uses `무슬림` as a class/unit type. Independent bilingual + lore review required |
| 광선검 | **lightsaber** (current); possible generic **beam sword** | **HOLD — equipment terminology** | Opening 04. Confirm class weapon/item wording across battle menus before replacing globally |

**Do not silently “correct” a current string in active resources.** Every
change must be tracked by source occurrence and recomputed for the
original CP949-byte envelope. A short name that fits in one record may
exceed the available space in another.

## Normalization rules

- Use **one canonical spelling per named entity** after the identity is
  resolved; preserve aliases in translation memory only for lookup.
- Preserve distinctions among **Mukafa / Mukabala**, **Caliph / Sultan**
  and **Shahriyar / Al Mufasa**, including pronoun resolution.
- Transliteration is not semantic translation. The company title
  `시반슈미터` is currently a **proper-noun editorial decision**, not a
  license to translate each component as a literal noun.
- Keep story and UI vocabulary separate: named unit classes and quest
  labels may need compact forms, while conversational speech must
  preserve interpersonal status.
- Translate insults, rank deference and social status **contextually**;
  do not replace every `천민` with an undifferentiated “commoner.”
- Preserve scene control tokens such as `/n`, `/d2`, `/m0`,
  `/m1`, and check each approved string against its own byte budget.

## Decision queue before the next large batch

1. **High priority:** decide whether to standardize the episode/faction
   on `Shivan Scimitar` vs `Shivan Scimitars`, and confirm how the
   proper name is used for individuals and the collective.
2. **High priority:** settle Mukafa/Mukapah, Gipayrang/Gifarang and
   Safi/Sapi al-Din with primary printed/in-game authority if available.
3. **High priority:** review `휘하무슬림들` with the original game's
   class system and Opening 25; the humanitarian context is essential.
4. **Medium priority:** define consistent Caliph/Sultan military ranks
   and Janissary terminology before expanding the battle dialogue.
5. **Medium priority:** confirm generic weapon nomenclature for
   `광선검` in all UI and dialogue locations.

## Evidence quality and next editorial gate

**Primary Korean sources:** `patch/catalogue/opening.json`,
`patch/catalogue/field.json`,
`patch/opening_story_dialogue.py`.

**Secondary references:** [Korean article on the company title](https://seore.org/raw/%EC%8B%9C%EB%B0%98%20%EC%8A%88%EB%AF%B8%ED%84%B0),
[Korean class/job nomenclature](https://seore.org/raw/%EB%AC%B8%EC%84%9C%3A%EC%B0%BD%EC%84%B8%EA%B8%B0%EC%A0%84%203/%EC%A7%81%EC%97%85),
[English-labelled character-art gallery](https://www.creativeuncut.com/art_war-of-genesis-3_a.html).
Reference and fan sites can introduce different transliterations.

No editorial hold has been resolved by an automatic search alone.
The next gate is the **named bilingual and lore reviewer** recording
a decision, source rationale, and any affected occurrences. The
[opening voice pilot](OPENING_VOICE_PILOT_01.md) remains independent
of the active resource compilation until then.
