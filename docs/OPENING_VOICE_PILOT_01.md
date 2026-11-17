# First translation pilot: opening character voices (13 anchored records)

**Status: 8 revised English drafts, 4 retained voice-reference examples, 1 terminology hold.** These are **not approved translations**. No original game resources or active translation catalogues are changed.

This pilot focuses on the 63 opening entries with known speakers. The original Korean and the current English come from `patch/catalogue/opening.json`; speakers come from `OPENING_SPEAKER_BY_RECORD` in `patch/opening_story_dialogue.py`. The proposed English and review rationale are stored in [the machine-readable candidate file](../reference/translation-review/opening_voice_pilot.json).

## First editorial comparison

| Record · speaker | Existing English | Proposed English | Primary reason |
| --- | --- | --- | --- |
| **07 · Saladin** | "Relax. No Janissary would come just to kill me." | "Relax. Would they send a mighty Janissary to kill a mere mercenary captain like me?" | Recovers self-deprecating irony; full candidate also preserves the Caliph's trouble and original `/n/n/n` |
| **11 · Al Mufasa** | "Fool! The Sultan wants us divided and crushed!" | "Fool! The Sultan wants us to spread our forces around Cardis, then crush us one by one. How many times must I tell you?" | Restores tactical defeat-in-detail and repeated scolding |
| **14 · Al Mufasa** | "Shahriyar! Be quiet!/nForgive him. I am Al Mufasa, his teacher." | "Shahriyar! Quiet!/nForgive my rude pupil. I'm Al Mufasa." | Makes the pupil's rudeness explicit and retains the mentor relationship |
| **21 · Saladin** | "A noble Janissary asks us? Just give the order." | "A noble Janissary asks us lowly mercenaries? You need only give the order!" | Preserves the deliberate social contrast |
| **23 · Mukafa** | "The Caliph's sister is a goddess to commoners." | "The Caliph's sister is like a goddess to lowborn folk like us." | Restores identification with his own low social standing; full proposal retains both `/n` markers |
| **25 · Mukabala** | "Sultan scouts abducted Sherazard near Mutanabi." | "While Sherazard and her Muslim followers treated poor victims of an epidemic near Mutanabi, cowardly Sultan scouts abducted her." | Recovers the humanitarian plot cause, victims and escort |
| **38 · Shahriyar** | "This is a waste!" | "Told you! Waste of time!" | Recovers his petulant insistence |
| **49 · Saladin** | "Our attack will make the Sultan split his forces./nHe uses Sherazard to lure the Caliph here." | "The Caliph wants us to attack Cardis so the Sultan mistakes it for his main thrust and splits his army./nThe Sultan, in turn, uses Sherazard to lure the Caliph here." | Restores two distinct sides' reciprocal deception; complete draft retains two `/n` controls |

**Important:** the table abbreviates several multi-line quotations for readability. The JSON stores every **complete** proposed English record and its source-based explanation. Do not paste the shortened table text directly into an active catalogue.

### Fixed 1.04a text-envelope checks

The pilot verifier calculates the exact field capacity as:

`len(("/m0[" + Korean speaker + "]/m1/n" + Korean body + NUL).encode("cp949")) - len(("/m0" + English speaker + "/m1/n").encode("ascii")) - 1`

This reproduces the source/target envelope used by `build_native_patch.opening_replacements()`, including the space freed by converting the speaker label. The candidate's ASCII bytes must fit **without changing original `/n` or `/dN` control-token order**.

| Revised opening record | Source-derived capacity (ASCII bytes) | Proposed draft bytes | Spare bytes |
| --- | ---: | ---: | ---: |
| 07 | 193 | 140 | 53 |
| 11 | 144 | 119 | 25 |
| 14 | 97 | 56 | 41 |
| 21 | 90 | 74 | 16 |
| 23 | 177 | 130 | 47 |
| 25 | 146 | 128 | 18 |
| 38 | 26 | 24 | 2 |
| 49 | 240 | 195 | 45 |

The **2-byte margin for Opening 38** is narrow: any further expansion must be rechecked. The verifier rejects a too-long candidate, non-ASCII text, literal embedded control characters, wrong speaker attribution, and a changed control-token sequence. Technical fit does **not** prove the final layout, narrative quality or speaker animation in-game.

## Four existing lines worth preserving

- **Opening 16, Shahriyar:** the "two necks" threat keeps his arrogance and hostility.
- **Opening 24, Shahriyar:** the dismissive "useless work" already conveys his contempt, although independent register review remains valuable.
- **Opening 31, Marzana:** her vow of lifelong refusal to forgive Osman retains its emotional stakes.
- **Opening 50, Mukafa:** the moths-and-fire metaphor survives and gives him a distinctive image.

**Opening 42, Al Mufasa is on terminology hold**. `시반슈미터` appears in English under competing labels such as "Shivan Scimitars" and "Shiban Schmitter". Resolve the proper faction name from primary source and prior conventions before changing it.

## Specialist review handoffs (all pending)

1. **Independent Korean reviewer:** confirm the nuances of `휘하무슬림들` (Mukabala 25), rank and low-status language (Saladin 21, Mukafa 23), tactical logic (11, 49) and degrees of disrespect.
2. **Independent English dialogue editor:** judge whether each speaker has a recognizable yet natural voice without invented dialect or unnecessary archaism.
3. **Lore/terminology reviewer:** resolve "Shiban Schmitter" terminology and consistent formal addresses.
4. **Native technical reviewer:** check full encoded source matches the verified original member before compiling; the Python audit only checks catalogue envelopes.
5. **Integrator:** only after earlier reviews, decide which drafts enter active catalogue; later gameplay testing remains separate.

The writers and named independent reviewers should not certify each other's work by assumption. Until those gates are complete, the status remains **editorial draft**.

## Reproduce the offline check

```bash
python tools/audit_opening_voice.py --output build/checkpoint/opening-voice-pilot.json
python -m unittest tests.test_opening_voice_pilot -v
```

The output JSON includes the original Korean, original and candidate English, derived source-field SHA-256, attributed speaker, byte capacity and all pending review flags. It contains no proprietary game binary and **never modifies the patch**.

### Next connected pilot segment

After meaning/voice review of these 13 opening records, continue with tagged early field dialogue (Bala, Marzana, Gipayrang) and the Cardis cave dialogue. The resource `Btls/0007.dlg` has a separate 36-occurrence review packet but still needs reliable battle-speaker attribution and chronology before stylistic approvals.
