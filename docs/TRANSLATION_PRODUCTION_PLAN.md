# Milestone 5: translation production plan and specialist reviews

**Planning baseline:** the source-text inventory committed on native-patch, 17 November 2026. This document proposes editorial workflow; it does not assert that new scenes were translated or played.

## Measured workload

The corrected candidate audit has 10,329 occurrences and **8,536 different exact source strings**, across 683 members with identified candidates. The older scan had 10,230 occurrences; structural corrections recovered additional battle records and rejected 28 header-contaminated candidates.

| Evidence | Different strings |
| --- | ---: |
| Exact source strings | **8,536** |
| Full byte-pattern mapping match | 542 |
| Partial mapping match | 812 |
| No mapping match | 7,182 |
| No complete mapping match (partial + none) | **7,994** |
| Dialogue records | 5,086 |
| Prose candidates | 1,902 |
| Short or label text | 1,039 |
| Formatted text | 492 |
| Alternate-control dialogue | 17 |

The source-text corpus contains about **198,335 Hangul syllables** and **62,196 sequences of Hangul characters**. These sequences are *not* a linguistically segmented Korean word count. They are useful only as an indication of corpus size.

Occurrences are distributed among `Flds` (6,238), `Btls` (3,240) and `Chps` (851). Identical Korean may require different English depending on speaker, context or byte limit, so **deduplication does not automatically reduce all repeats to a single translation decision**.

A full byte-pattern match is evidence of an existing mapping, *not* of correct translation, speaker voice or in-game display. The 7,994 partially/unmatched sources are **review candidates**, not precisely 7,994 completely new script lines. Some strings are interface labels, fragments, test records or require boundary investigation.

The original audit does not exhaustively cover `Dats`, `Chars`, `Eps`, compiled executable strings, image text or disc alternatives. The 3,367 structurally parsed battle records belong to 443 effective members, but 10 of those members are empty. The count must not be represented as a full-game completion percentage. These figures pertain to **Part 1 only**, not the entire War of Genesis III franchise.

## Realistic person-hour estimate for identified Part 1 work

These are aggregate human/project hours including research, translation work and review, not a calendar promise.

| Workstream | Approximate person-hours |
| --- | ---: |
| Source triage, continuity and glossary | 30–60 |
| Korean-to-English contextual first drafts | 200–360 |
| Independent Korean semantic/relationship review | 120–220 |
| Character voice and English dramatic editing | 90–180 |
| Native-byte constraints, file-format extensions and integration | 120–250 |
| In-game regression, visual display and save/reload validation | 100–220 |
| Coordinating reviewers, corrections, release notes | 40–80 |
| **Subtotal: identified corpus** | **700–1,370** |
| **Provision for not-yet-inventoried Part 1 formats/content** | **150–450** |
| **Working Part 1 planning envelope** | **850–1,820** |

The last allowance is a *risk contingency*, not a measured additional word count. Scope outside Part 1 would require a separate inventory and budget.

At 15 actual team-hours a week, the overall envelope represents roughly **57–121 weeks**; at 25 hours, **34–73 weeks**. Multiple workers may shorten calendar time but cannot eliminate the sequential critical path of source verification, translation, independent review and Windows gameplay acceptance. Automated drafting may improve throughput but does not remove review work.

### Calibration pilot before making a deadline

Choose **80–150 occurrence records** in a connected early-game sequence, including the documented opening, the field conversation, the Cardis cave battle and the likely next resource `Btls/0007.dlg`. The last member's actual episode/scene placement must be verified before giving it a story label.

Budget **45–90 person-hours** for the first complete pilot, including a character-voice review. Track actual draft speed, revised byte overflows, uncertain speakers, lore disputes and number of rounds returned by reviewers. Recalculate the full estimate using this measured throughput.

## Orchestrated translation and review gates

Every contribution is anchored to the **original occurrence ID**, original Korean SHA-256, verified member/record width and immutable controls.

| Phase | Specialist | Mandatory decision |
| --- | --- | --- |
| **A. Source fidelity** | Corpus analyst / reverse engineer | Verify original CP949 record, context, offsets, speaker evidence and technical format. Reject suspect boundaries. |
| **B. Korean interpretation** | Bilingual Korean reader | Identify exact meaning, honorific speech, status relations, implied subjects, idioms and ambiguities. Supply literal notes. |
| **C. English writing** | Literary/game localization writer | Produce concise, idiomatic game dialogue aligned with the source meaning and context. |
| **D. Character voice** | **Independent dialogue/voice editor** | Compare register, irony, insults, restraint, humour, recurrent phrases and relationship changes with the voice bible. |
| **E. Continuity** | Narrative and terminology specialist | Enforce names, factions, locations, abilities and cross-scene terminology. Escalate conflicting canon spellings. |
| **F. Technical fit** | Native resource engineer | Preserve the control-token sequence, fixed ASCII byte budget, structural offsets and source hashes. Fail on overflows. |
| **G. Editorial acceptance** | Integrating editor | Review the meaning, voice, terminology and technical evidence; sign off on the **specific occurrence**. |
| **H. Runtime acceptance** | Windows playtester | Check actual speaker, timing, rendered lines, font, save/reload and gameplay. Keep this separately pending when no Windows testing is possible. |

The bilingual meaning reviewer and voice editor must be **independent of the writer and of one another**. Other roles can overlap in a small team, but disagreements must be recorded rather than hidden by a single final rewrite.

Do not assign speakers to unlabeled `Btls/*.dlg` automatically. For opening scenes, the repository has an explicit speaker-by-record map; for field records, speaker tags often exist. Neither proves a voice assignment for arbitrary battle text. A repeated Korean line may also require scene-specific translation even if translation memory suggests an existing equivalent.

### Packet content and specialist handoffs

Each review packet retains an immutable source ID, Korean source, CP949 original byte width and control codes. Editable fields hold the English draft, named drafter, specialist statuses and evidence notes. Maintain a separate story-order map, termbase and character voice bible; do not insert unresolved literal glosses into active translated catalogues.

A revision is *editorially accepted* only after the source, semantic, voice, continuity, technical and final-editor gates. That is **not** a substitute for in-game playback. The project continues to use the official 1.04a hash-verified native compiler to build actual game resources.

## Production waves

**Wave 0: base and style.** Establish a definitive termbase for Shiban Schmitter/Shivan Scimitars, Tour, abilities, factions and character names. Audit the 542 pre-existing full matches, particularly abbreviations that erase key meaning.

**Wave 1: voice pilot.** Review Saladin, Shahriyar, Al Mufasa, Bala, Marzana, Gipayrang and other early speakers. Prioritize the relationship-rich opening and tutorial. Do not change catalogues until examples pass independent semantic and voice gates.

**Wave 2: scene-sized batches.** Work in narrative order once verified. Use roughly **40–80 record occurrences per packet**. Keep mission objective labels and tutorial mechanics separate from spoken drama, with shared terminology decisions.

**Wave 3: difficult formats.** Investigate alternate `/m0` controls, short byte-limited labels, Flds/Chps structure, missing original-resource inventories and text embedded in images. Never expand a binary record merely to fit English.

**Wave 4: release regression.** Once gameplay is accessible, visually verify connected scenes after installation, dialogue attributes, disc-free transitions and saving. Keep the separate CD-DA and Windows 10 gates open until actually tested.

## Tooling, safety and first assignments

The new `tools/translation_workflow.py__ supports evidence-anchored scene planning without local game binaries:

```bash
python tools/translation_workflow.py summary
python tools/translation_workflow.py batch --member Btls/0007.dlg --output build/translation/btls-0007.json
python tools/translation_workflow.py check --file build/translation/btls-0007.json
python tools/translation_workflow.py check --file build/translation/btls-0007.json --require-approved
```

A generated packet starts with empty English and **five pending editorial checks**. It rejects altered original text and hashes, missing IDs, non-ASCII or overlong English, changes to the control-token sequence and fake approval without reviewer identity and evidence. Even a fully accepted packet reports only **reviewer-asserted editorial approval**, not independently verified human review or actual gameplay. It does not install or automatically promote new translations.

Immediate editorial priorities:

1. Revisit Saladin's strategic deference in Opening 21 and the relationship shift in Opening 49.
2. Preserve Shahriyar's *repeated insistence* in Opening 38 and his contempt in Opening 24.
3. Restore the master/pupil dynamic in Al Mufasa's Opening 14 and Gipayrang's tutorial.
4. Review Opening 25 because the existing translation drops the important **plague-victim treatment** and Sherazard's humanitarian role.
5. Audit the high-risk terminology conflicts and then process `Btls/0007.dlg` as an early *candidate* batch after identifying its scene and speakers.

Use the separate [character-voice audit](CHARACTER_VOICE_AUDIT.md) before accepting new English dialogue. The estimate must be recalibrated after the pilot, not presented as a guaranteed finish date.
