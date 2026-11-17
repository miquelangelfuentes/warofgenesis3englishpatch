# Character voice bible v0.1 — opening and early field/tutorial

**Working editorial specification; not final sign-off.** The source
consists of the 63 attributed opening dialogue records, early tagged
field dialogue and the separate tutorial-introduction records. It
does not define a whole-game character's speech from a handful of
lines. For directly attributed records use the game's
`OPENING_SPEAKER_BY_RECORD` / field `/m0[...]` tags;
**unlabelled battle/tutorial `.dlg` dialogue remains unattributed**.

The purpose is to preserve the **relationship signals of Korean
politeness, humility, ridicule and strategic inference** in playable
English. Do not manufacture quirks or dialects absent from the source.

## 1. Speaker cards and editorial tests

### Saladin — captain: flexible register, dry tactical intelligence

- **Source evidence:** Opening 07 lightly mocks the idea of sending
  an elite Janissary after a lowly mercenary captain; Opening 21
  performs deference when speaking to a senior Janissary; Opening
  49 explains the Caliph/Sultan **reciprocal deception**.
  Field 08 jokes that a secret passage is secret because nobody
  knows about it.
- **With companions:** short, confident instructions and dry humour.
- **With senior authorities:** tactful, deliberately self-lowering
  language without becoming meek.
- **Watch for:** turning his measured strategy into simple bravado
  or erasing his “mere mercenaries” class contrast.
- **Control sample:** Opening 21 candidate, “A noble Janissary asks
  us lowly mercenaries? You need only give the order!”
- **Review state:** provisionally defined, independent bilingual
  check pending.

### Shahriyar — proud subordinate: hot-headed contempt and repetition

- **Source evidence:** Opening 13/16 use `흥`, Opening 18 `쳇`,
  Opening 16 threatens the captain's neck, Opening 24 dismisses
  charitable care as useless, and Opening 38 reiterates his
  complaint about wasted time.
- **Speech pattern:** abrupt dismissals, repeated impatience and
  visible contempt; **not** the same level of aggression toward
  every superior.
- **Watch for:** translating a reiterated protest into neutral
  reporting; gratuitous swear words or invented catchphrases.
- **Control sample:** Opening 38's “Told you! Waste of time!” is a
  draft with a tight byte margin, not accepted final English.
- **Review state:** independent register review pending.

### Al Mufasa — senior Janissary: stern mentor and courteous authority

- **Source evidence:** Opening 11 corrects his pupil's military
  misunderstanding; Opening 14 rebukes Shahriyar and apologizes
  for the pupil's poor manners. Opening 20 and 22 use mature
  familiar-polite forms toward others.
- **Speech pattern:** admonishes the pupil directly; courteous,
  controlled and authoritative with Saladin's company.
- **Watch for:** losing the contrast between rebuke and apology,
  or automatically imitating old-fashioned English to translate
  Korean senior endings.
- **Control sample:** Opening 14 draft expressly mentions the
  pupil's bad manners.
- **Review state:** bilingual and voice checks pending.

### Bala — adviser: respectful tactical caution

- **Source evidence:** Field 02 warns that frontal attack would
  be suicide; field 07 notes unfamiliar passage information;
  field 09 backs away from an implied challenge to the captain.
- **Speech pattern:** reports concerns with courtesy; uses
  qualifying hesitations and the captain's title when warranted.
- **Watch for:** making an uneasy question sound accusatory or
  giving him generalized timidity.
- **Review state:** source is field-tagged; no new draft yet.

### Marzana — respectful ally with specific personal anger

- **Source evidence:** field 01/06 are respectful and factual;
  Opening 31 vows to never forgive Osman, who destroyed her
  village (Opening 30).
- **Speech pattern:** controlled ordinary speech, intense and
  direct when Osman is the subject.
- **Watch for:** extrapolating her vendetta to constant
  hostility; diluting the vow's lifelong intensity.
- **Control sample:** current English Opening 31 is a strong
  reference and should not be rewritten mechanically.
- **Review state:** current examples retained pending external
  confirmation.

### Mukafa — cautious and observant, capable of vivid metaphors

- **Source evidence:** Opening 06 warns about Janissaries;
  Opening 23 frames Sherazard as godlike **for low-status people
  like himself**; Opening 50 uses moths flying into flames.
- **Speech pattern:** respectful concern with moments of
  figurative, self-aware language.
- **Watch for:** suppressing social identification by replacing
  “people like us” with an impersonal “commoners,” or dropping
  the metaphor in Opening 50.
- **Review state:** only six opening records; do not define an
  invented full-game idiolect.

### Mukabala — high-status exposition with ethical stakes

- **Source evidence:** Opening 25 describes Sherazard treating
  impoverished plague victims near Mutanabi when the Sultan's
  scouts abduct her.
- **Speech pattern:** sober recounting with high-stakes political
  and humanitarian detail, not shorthand quest narration.
- **Watch for:** dropping the **epidemic treatment** and the
  resulting characterization of Sherazard, as the previous
  English did. The exact meaning of `휘하무슬림들` is on
  the termbase's **independent lore-review hold**.
- **Review state:** only two attributed opening records; avoid
  claims about a persistent mannerism.

### Gipayrang — older trainer: playful teasing and reassurance

- **Source evidence:** in attributed field tutorial introduction,
  he remarks on Saladin's build, jokes about his courage and
  about the baby Azi Dahaka as emergency food, then reassures
  him and offers training.
- **Speech pattern:** rhetorical questions, laughter and
  teasing followed by paternal reassurance.
- **Watch for:** reducing a **teasing question** to a plain
  movement command. The unlabelled `0415.dlg` line “Move,
  kid!” should **not** be assigned to Gipayrang without actual
  speaker evidence, even though the line sounds similar.
- **Review state:** attributed field evidence, separate
  unlabelled tutorial hypothesis pending.

## 2. Dialogue review decision procedure

For each draft and each of its actual occurrences:

1. **Verify who speaks** and to whom. Record status
   `confirmed / inferred / unknown` with the source.
2. **Read the adjacent original lines** for the relationship:
   superior/subordinate, fellow mercenary, intimate, rival.
3. **Tag a register function:** deference, teasing, insult,
   warning, reassurance, deliberate humility, moral judgment
   or exposition. More than one is possible.
4. **Compare the original English** to the Korean meaning:
   note omissions and paraphrases that change motivation,
   agency, emotion or causality.
5. **Draft natural English** preserving the marked relationship
   without false archaic dialect, gratuitous profanity or
   invented catchphrases.
6. **Fit original bytes and control tokens** using the game's
   compiler/verifier and request independent semantic and voice
   approval. A technical PASS never equals literary approval.
7. **Keep gameplay pending** until the integrated text is
   actually displayed and checked in a matching Windows build.

### First 13-record pilot

The [pilot file](../reference/translation-review/opening_voice_pilot.json)
contains eight rewrite proposals (Openings 07, 11, 14, 21, 23,
25, 38, 49), four strong reference examples (16, 24, 31, 50)
and the termbase-dependent Opening 42 on hold.

The [technical audit](../tools/audit_opening_voice.py) checks
byte budgets and original control tokens; the proposed English
has **not been accepted by an independent Korean reviewer** and
has **not been installed**. Work through semantic and voice
sign-off first. Avoid making the same author the sole source of
both approvals.

## 3. Missing evidence to collect

- Speaker tags and scene chronology for unlabelled `Btls`
  dialogue, especially `0415.dlg` and `0007.dlg`.
- Additional direct dialogue from Sherazard: in this opening
  sample she is described **by others**. Her compassion is
  established narratively, but **her speaking voice is not yet**.
- Later interactions to test whether early traits persist,
  evolve or reverse; original Korean endings should be
  checked by a proficient reviewer in each new relationship.
- Confirmed orthography from a source more authoritative than
  competing fan transliterations, particularly for Mukafa,
  Gipayrang and Safi/Sapi al-Din.

**Scope note:** this document is an initial editorial hypothesis
anchored to primary Korean dialogue, not a comprehensive
linguistic characterization of the entire game.
