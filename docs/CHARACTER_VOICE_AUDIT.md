# Character voice and semantic-loss audit — Korean original vs current English

**Scope:** 63 opening catalogue entries with speaker attribution from
`OPENING_SPEAKER_BY_RECORD`, 66 field catalogue entries with
embedded speaker tags (including 20 tutorial-introduction lines), 12
distinct first-battle catalogue entries and a **small** unlabelled
tutorial/early-battle sample. This is **not** a complete character study
of every Part 1 or Part 2 scene.

The notes below are inferences from the Korean lines preserved in the
repository and are meant for independent bilingual literary review.
No dialogue translation is changed merely because an alternative is
suggested. All candidate English lines require source-byte fitting and
later visual checks.

## How to understand Korean voice

Korean dialogue may encode character rank and intimacy in verb
endings, addresses and subject omission, rather than in English-style
lexical formality alone.

- **`-습니다 / -습니까 / -요`** often mark polite or
  deferential speech, depending on interlocutor and context.
- **Informal/plain endings** and commands can convey authority,
  closeness, anger or deliberate condescension.
- **`-일세 / -하네 / 자네`** can convey a senior speaking
  familiarly to a younger or lower-ranked person.
- **흥, 쳇, 후후, 글쎄** are not interchangeable filler; they can signal
  contempt, annoyance, amusement or insistence.

These are contextual signals, not rules for word-for-word translation.
Do not replace all polite Korean with stiff pseudo-Victorian English.
Preserve the **social relationship** through natural English
sentence structure, forms of address and level of directness.

## Verified opening speaker coverage

The explicit map supplies **63 speaker-attributed opening records**:

| Korean name | Working English name | Opening records |
| --- | --- | ---: |
| 살라딘 | Saladin | 21 |
| 알 무파사 | Al Mufasa | 11 |
| 발라 | Bala | 9 |
| 샤프리야르 | Shahriyar | 7 |
| 마르자나 | Marzana | 7 |
| 무카파 | Mukafa | 6 |
| 무카발라 | Mukabala | 2 |

These counts are **sample sizes**, not line totals for the full game.
The source tags of field dialogue provide additional, independently
identifiable speakers. In the unlabelled battle/tutorial `.dlg`
records, do **not** attribute dialogue by assumed story chronology
without cross-checking scene flow or a separate speaker source.

## 1. Saladin — adaptable captain, strategic humour and selective deference

**Korean evidence:** he gives familiar, confident orders to companions
("나를 따라오도록!", field record 03) and uses teasing rhetoric
("아무도 모르니까 비밀통로 아닌가", field record 08).
When dealing with senior Janissaries, he switches to deferential,
self-lowering speech about "저희 천한 용병들" (Opening 21).
His playful "후후" in Opening 49 introduces an extended explanation
of **both sides' strategic deception**.

**English strengths:** direct commands, confidence and the secret
passage joke are usually recognizable.

**Losses / repair targets:**

| Source ID | Existing English | Character or content lost |
| --- | --- | --- |
| Opening 21 | "A noble Janissary asks us? Just give the order." | Contrasting nobles with **"mere low-born mercenaries like us"** is important calculated deference. |
| Opening 49 | "Heh. It is probably a diversion./nOur attack will make the Sultan split his forces./nHe uses Sherazard to lure the Caliph here." | The original lays out the Caliph and Sultan's **reciprocal manipulations**; the compact English is less explicit and shifts the scope of "he". |
| Opening 07 | "Relax. No Janissary would come just to kill me." | Reduces the original's self-mocking notion that a mighty Janissary would not be deployed merely to kill **a mercenary captain like him**. |

**Translation direction:** confident and economical with comrades;
tactfully self-deprecating toward superior officers; occasional
dry humour when explaining strategy. Avoid making him a uniformly
brusque hero. Proposed meaning for Opening 21:
"A Janissary asking mere mercenaries like us? You need only give the
order." This is **editorial guidance**, not a byte-validated replacement.

## 2. Shahriyar — impatient, haughty and openly contemptuous

**Korean evidence:** recurrent **흥!** (Opening 13, 16), **쳇!**
(Opening 18), threats ("네녀석이 목은 한 개가 아닌가 보지!" in
Opening 16), and reiterated complaints ("글쎄, 시간낭비라니까요!"
in Opening 38). He dismisses Sherazard's charitable care as
**쓸데없는 일**, "useless things/work" (Opening 24).
He is sharp with mercenaries but not equally informal with all elders;
track the addressee before deciding the English rank.

**English strengths:** "Hmph!", the "two necks" threat and
"such useless work" preserve important hostility.

**Losses:** Opening 38, "This is a waste!", loses the **"I told you"
insistence**. Consider a compact variant such as "Told you! Waste
of time!" only **after byte-budget testing**. Ensure later scenes
do not turn his haughty irritation into generic action-hero bravado.

## 3. Al Mufasa — commanding elder, mentor and political tactician

**Korean evidence:** he directly rebukes his apprentice
("샤프리야르! 조용히 하지 못하겠느냐!", Opening 14),
then softens toward Saladin with "미안하네. 제자가 버릇이 없어서",
apologizing for **his pupil's poor manners**. Uses senior
speech forms `-일세, -하네, 자네` (Opening 20, 22,
42), distinct from Shahriyar's insults.
Opening 11 is severe tactical instruction to his pupil.

**Major loss:** current Opening 14 reads
"Shahriyar! Be quiet!/nForgive him. I am Al Mufasa, his teacher."
It removes **the explanation that his student is ill-mannered**,
weakening the teacher/pupil relationship. A candidate:
"Shahriyar! Silence!/nForgive my pupil's manners. I am Al Mufasa."
Check exact byte width and whether a more natural phrase is needed.

**Voice direction:** restrained confidence, measured courtesy toward
mercenaries, sharp control when correcting his pupil. Do **not** force
archaic "thou" or 19th-century diction as a shortcut for Korean senior
speech levels.

## 4. Bala — practical caution and respectful disagreement

**Korean evidence:** formal `-습니다` when reporting to
the captain ("이대로 정면으로 공격하는 것은 자살행위나
다름이 없습니다", field record 02). In field record 09,
"아닙니다. 너무 뜻밖이어서... 대장이 이런 곳의
통로를 알고 있을 줄이야..." he retreats from apparent
doubt and explicitly addresses the captain.

**English strengths:** "A frontal attack would be suicide" carries
the tactical caution.

**Risk:** current field 09:
"No. It was unexpected.../nI never thought you knew this passage..."
drops the direct address and softening, making Bala sound more
confrontational. Consider retaining "Captain" and hesitant explanation
where width permits. His recurring trait should be **courteous
professional concern**, not unvarying nervousness.

## 5. Marzana — courteous teammate with a personal vendetta

**Korean evidence:** deferential forms appear in field records 01 and
06. The emotional edge emerges at Osman: "내가 살아있는한 결코
그녀석은 용서치 못할 거여요!" (Opening 31), a vow never to
forgive him while she lives.

**English strengths:** "As long as I live, I will never forgive
him!" retains the oath's strength and emotional priority.

**Voice direction:** keep ordinary lines respectful and controlled.
Allow sharper syntax specifically when confronting Osman and
the destruction of her village. Do not convert that tension into
permanent aggression. Her full-game voice needs additional samples
before claiming any stable verbal catchphrase.

## 6. Gipayrang — teasing veteran trainer with a paternal edge

**Evidence:** in tagged field tutorial-introduction records he
comments on Saladin's small build (field 11), invites hard training
(field 13–15), laughs ("하하하하", field 19), and jokes that
the baby Azi Dahaka might serve as **emergency food** (field
27). Saladin panics, and Gipayrang reassures him ("농담이야 농담",
field 30) before promising to train him.

**English strengths:** the emergency-food joke and final reassurance
survive. "I will make you Tour's finest warrior" carries the
mentor's ambition.

**Likely major loss in a different resource:** the unlabelled
tutorial `0415.dlg` source
"자,꼬마!/n너 움직일줄은 아냐?" asks **whether the kid
even knows how to move**, teasing him. Current "Move, kid!"
turns the taunt into a simple order and loses the relationship.
"Hey, kid! Know how to move?" is a *candidate meaning*,
not an approved revision. Cross-check the **actual speaker**
for this `.dlg` before assigning it to Gipayrang.

A further tutorial line "호오,그래? /n ... 가르켜주도록
하마" carries an elder's "Oh, really? ... I'll teach you";
the current "I will teach group basics." is functionally useful but
strips the playful, paternal lead-in. Dialogue and interface teaching
instructions should be translated separately in a review.

## 7. Mukafa — caution and unexpectedly vivid metaphor

**Korean evidence:** warns the captain about the Janissaries (Opening
06), respectfully describes Sherazard as almost a goddess for
ordinary people (Opening 23) and uses the striking image of
**moths flying into fire** to describe the party's sacrifice
(Opening 50).

**English strengths:** "So we are moths forced to fly into the
flame" preserves the distinctive metaphor well.

**Potential nuance loss:** Opening 23 has "저희같은 천민에게는",
literally people of **low social status like us**; translating it only
as "commoners" suppresses the speaker's own class identification.
It needs a lore-and-register review, not automatic replacement.
The six attributed opening lines are too few to invent a detailed
full-game dialect or recurring catchphrase.

## 8. Mukabala — senior duty and high-stakes exposition

Only two opening lines are explicitly attributed. In Opening 25 he
explains that Sherazard was **treating plague-stricken poor people
near Mutanabi when Sultan scouts abducted her**.

Current English:
"Sultan scouts abducted Sherazard near Mutanabi."

This is a **critical semantic omission**. It removes why she was
exposed to danger and weakens her characterization through her
actions. An editorial candidate:
"She was treating plague victims near Mutanabi when Sultan scouts
abducted her." Verify the translation with a Korean reader and
against the original record byte width. **Do not** invent a complete
Mukabala idiolect based on only two samples.

## 9. Secondary voices and NPC dialogue

The tagged field dialogue gives early evidence of NPC style differences:

- **Mercenary guild owner:** strongly promotional, with comparisons
  to a competing nearby shop ("앞에 있는 가게와는 비교도
  안되는 인재들이 잔뜩!"). Current "Our talent is second
  to none!" is idiomatic but loses the pointed **rivalry**.
- **Innkeeper:** friendly, encouraging "~" endings. The line
  "힘내세요~" becomes simply "Go!", which sounds abrupt and
  loses the supportive tone. "Cheer up!" is a candidate,
  pending exact source-field width and stylistic review.
- **Townswoman:** admiring Saladin with personal aspiration;
  preserve warmth rather than generic quest-guide speech.
- **Elder/guide:** advisory, reflective tone differs from sales
  speech; preserve rhetorical questions rather than converting
  every line to imperative instructions.
- **Shahriyar vs Al Mufasa vs Mukabala:** distinct named characters.
  Do not conflate adjacent Korean name strings or infer relationships
  from similar romanizations.

The game's **Sherazard** herself is largely **described by others**
in the present opening sample. Her compassionate reputation is
important narrative evidence, but it is **not yet direct evidence
for how she speaks**. A voice profile for her must wait for
speaker-attributed dialogue.

## Editorial review priorities (risk labels)

| Severity | Case | Why |
| --- | --- | --- |
| **Critical** | Opening 25, plague-care setting deleted | Alters plot and moral characterization |
| **High** | Opening 21, low-status self-description deleted | Flattens Saladin's strategic formality |
| **High** | Opening 14, pupil's poor manners deleted | Weakens Al Mufasa/Shahriyar relationship |
| **High** | Opening 49, reciprocal military deception compressed | Reduces the captain's strategic insight |
| **High** | Tutorial 0415, question → command | Erases teasing mentor/learner dynamics |
| **Medium** | Opening 38, reiterated impatience removed | Makes Shahriyar too generic |
| **Medium** | Field 09, Bala's deference compressed | Changes the social balance with Saladin |
| **Medium** | Guild owner rivalry and innkeeper encouragement | Makes minor NPCs less distinct |
| **Positive** | Marzana's oath, Shahriyar's "two necks", Mukafa's moth metaphor, Gipayrang's emergency-food joke | Preserve as voice reference points |

All examples above are based on *committed primary Korean source strings
and existing English translations*. The assessments are preliminary
and should be challenged by an independent native-level Korean
reviewer. A rewritten text must preserve control codes and fit the
verified field width; **none of these alternative English phrases
has been installed or gameplay-accepted**.

## Required style-guide decisions before large-scale translation

1. Resolve the competing forms `Shiban Schmitter`,
   `Shivan Scimitars` and `Schmitter`
   in unit/ability names, using lore evidence rather than guessing.
2. Freeze transliterations for Tour, Cardis, Sherazard, Janissary,
   Al Mufasa, Mukabala and Mukafa; distinguish character identities.
3. Write one register card per speaker: addressee, relative status,
   politeness, verbal habits, emotional triggers, examples and
   confidence level. Update cards as later scenes are attributed.
4. Do not automatically insert fake dialects, archaisms, profanity
   or pet expressions. Translate **existing evidence**.
5. Preserve meaningful repetition, delays, theatrical rhetoric
   and metaphors unless space constraints force an explicitly
   documented tradeoff.
6. When source record length forces abridgment, prioritize **plot
   causes and relationship cues** over decorative details; record
   what was omitted and require editorial approval.

For the full production sequence, see
[Milestone 5 translation production plan](TRANSLATION_PRODUCTION_PLAN.md).
