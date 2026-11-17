# The War of Genesis III Part 1 — English translation

Private development repository for the **v26 partial English test patch**, targeting the Korean PC release with the official **1.04a** update. This is not a complete English localization.

**Cloud workflow is ready:** edit translation JSON in GitHub, then download a validated checkpoint from Actions. Routine builds need no game files. See [cloud translation and checkpoint reviews](docs/CLOUD_WORKFLOW.md). The repository contains 10,230 discovery candidates; this is not a complete-script or untranslated-line count.

The [thorough candidate audit](reference/candidate-audit/README.md) now distinguishes duplicates, existing mapping coverage and verified battle boundaries. Read [review findings and priorities](docs/CANDIDATE_REVIEW_NOTES.md) before translating new records.

## Experimental native patch (development branch)

The [first native-file patch milestone](docs/NATIVE_PATCH_PROTOTYPE.md) has
**a reported successful Windows 11 (1.04a) gameplay test**: the game loaded
English directly from loose `Flds/0001.flg`, without the runtime translator
or Locale Emulator for the tested opening. Disassembly and gameplay support
loose files taking precedence over the packed archive. A static modified
`alpha.dll` also loaded successfully. **Disc-free Episode 2/3 selection and
mid-game chapter transitions were subsequently confirmed by the tester on
2026-11-16; Windows 10 and complete locale independence remain unverified.**

The [Milestone 2 Test Report](docs/NATIVE_PATCH_MILESTONE2_TEST_REPORT.md)
records successful Windows 11 compilation and stable startup with 31 native
battle/tutorial dialogue members and the modified `alpha.dll`. Battle `.dlg`
files use the same loose-file-first engine loader. The
[Milestone 2 guide](docs/NATIVE_PATCH_MILESTONE2.md) explains the revised
four-disc SHA-256 audit, which now deduplicates identical case variants and
can explicitly exclude root `AUTORUN.INF` volume descriptors. **Disc-free Episode 2/3 selection and mid-game chapter transitions are now
user-confirmed; full English dialogue display and CD-DA playback remain
unverified.** The experimental archive fallback is retained
for other resource types. A [subsequent disc staging report](docs/NATIVE_PATCH_DISC_TRANSITION_REPORT.md)
documents zero-conflict, 617-file unified staging and static DLL
disassembly. An offline SHA-256 stage verifier is available at
`tools/verify_disc_stage.py`. The [disc report](docs/NATIVE_PATCH_DISC_TRANSITION_REPORT.md)
now records **user-confirmed gameplay PASS** for Episode 2/3 selection and
mid-game chapter transitions (2026-11-16), without independent captured logs.
The v26 runtime launcher and cloud checkpoint
workflow remain the stable path.

## Milestone 3: reversible native patch installation

A [new user-side native installer](docs/NATIVE_PATCH_MILESTONE3.md) compiles
English resources from pristine, user-owned 1.04a files and installs them
into a separate test game copy with hash-verified backup, verification,
uninstallation and crash-recovery journal. It does not bundle copyrighted
game resources. Static alpha.dll disc-prompt patches are an explicit opt-in
via `--with-engine`.

**The user-reported Windows 11 installer lifecycle passed:** 33 files
installed and verified, uninstalled with restored baselines, and successfully
reinstalled. The separately confirmed Episode 2/3 and Kadis Fortress gameplay
tests used manually deployed artifacts; gameplay from the final installer
still needs its own recorded acceptance session. CDRoot setup, virtual disc
mapping, CD audio and compatibility flags remain separate.

## Milestone 4: code-only release preview and QA

The [Milestone 4 plan](docs/NATIVE_PATCH_MILESTONE4.md) adds a reproducible
source-only ZIP containing the installer, translation catalogues, supporting
Python modules and checksum inventory, **without any copyrighted game
binaries or generated full resources**. GitHub Actions builds and verifies
that ZIP and attaches an all-pending [manual gameplay QA checklist](docs/NATIVE_RELEASE_GUIDE.md).
The bundle remains a **preview**, not an approved public release. Windows 11
CD-DA playback has been confirmed with the Disc 1 soundtrack; **Windows 10,
automatic cross-disc track selection and broader text/playthrough regression**
remain pending.

## CD-DA music restoration (priority: experimental)

The native disc-free setup serves all game data from the verified unified
local stage but does not supply Red Book CD music. The
[local CD-DA prototype](docs/NATIVE_CD_AUDIO.md) optionally extracts
WAV music tracks from **user-owned raw BIN/CUE images**, audits
`TrackNN` audio and reversibly installs a separately obtained **x86
Direct-WinMM** wrapper and private music files next to the *test game's*
executable. The code-only distribution includes the tooling and guide,
**not** the wrapper binary or copyrighted audio.

**The [Windows 11 tester report](docs/NATIVE_PATCH_MILESTONE4_TEST_REPORT.md)
now records 15/16 gates PASS**: Disc 1 CD-DA playback, looping and effects
mixing were observed in-game; the four user-owned disc sets yielded **21
private audio tracks**. The remaining acceptance gate is **Windows 10**.
Selecting a different soundtrack for each episode still requires a manual
stage change; automatic switching across discs has **not** been accepted.

## Active Windows testing and complete translation execution plan

The [prioritized Windows test runbook](docs/WINDOWS_TEST_SESSION_RUNBOOK.md)
separates safe preflight, 16-bit DirectDraw, existing native gameplay and
the **priority CD-DA experiment**. Outcomes are never assumed from CI.
Use the original 1.04a game only as a pristine source, and keep local
saves and copyrighted audio off GitHub.

The [complete Part 1 translation execution roadmap](docs/TRANSLATION_EXECUTION_ROADMAP.md)
turns the 10,329 context-specific occurrences into approximately **150–260
coherent batches of 40–70 occurrences**, with **4–6 specialist handoffs
per batch** before separate gameplay verification. These are provisional
planning units, not guaranteed ChatGPT turns or human-review approvals.

## Current priority: complete audio selection and build battle-navigation debug support

The [four-disc audio switching research](docs/NATIVE_AUDIO_SWITCHING.md) adds
an explicit **prelaunch** selector for the 21 privately extracted
CD-DA tracks, with SHA-256 checked Disc 0–3 source sets and reversible
uninstall/reinstall. A separate read-only live engine-state probe
will help determine whether a **seamless automatic episode switch**
is actually safe. Disc 1 in-game audio was accepted on Windows 11;
**automatic in-session switching is not yet approved**.

The [battle debug and mission-outcome guide](docs/BATTLE_DEBUG_AND_CONDITIONS.md)
documents the native `dukja`, `igo` and `salja` cheat words and adds
a **keyboard-only opt-in helper** for the disposable game copy.
The Cardis exit condition differs from an enemy-elimination objective,
so even `dukja` cannot be assumed to trigger the next story scene.
The new static PE scanner investigates **candidate references**, not
confirmed victory/defeat variables.

**No new translation text will be activated until the audio release
blocker is addressed.** Editorial glossary decisions may continue
without asking the project owner to know Korean: we document the best
source-grounded choice and any unresolved uncertainty.

## ChatGPT Plus / OpenAI agent pilot — no paid jobs running

The [OpenAI/ChatGPT Plus implementation guide](docs/OPENAI_AGENT_PIPELINE.md)
explains how to prepare three specialist roles using the existing
subscription for interactive development while keeping API billing
separate. It includes an **offline, no-network request builder**
(`tools/openai_agent_pilot.py`) that packages original Korean records
and control/byte constraints as future OpenAI Batch API tasks. A
complete request is **not** a running agent or translation.

**The soundtrack's seamless CD-DA switch must still be resolved before
enabling continuous translation.** No LLM API key, schedule, paid
request or auto-merge has been activated.

## Planned: persistent multi-agent translation queue (not activated)

The [multi-agent automation design](docs/AGENT_TRANSLATION_AUTOMATION.md)
replaces hundreds of manual chat turns with a recoverable queue of
scene-sized jobs, parallel Korean-to-English drafting, independent
semantic/character-voice critics, strict byte/control validation,
review PRs and later Windows gameplay QA. It draws on the
[translate-retro-game](https://github.com/minhnhattonthat/translate-retro-game)
workflow, adapted for this Korean Windows PC game's native resources.

**No continuous translation agent, paid LLM API or new scheduled workflow
has been started.** The owner requested completing automatic four-disc
CD-DA first. Agent code can be prepared offline, but model credentials,
operating budget and explicit activation are separate gates.

## Milestone 5: translation scale, specialist reviews and character voices

The [realistic translation production plan](docs/TRANSLATION_PRODUCTION_PLAN.md)
uses the corrected **8,536 distinct text candidates / 10,329 occurrences**,
not an invented percentage of the complete script. It estimates
**700–1,370 work-hours** for translation, editorial and technical work
on the identified Part 1 inventory, with additional contingency for
uncovered resource types. A [Korean-to-English character voice audit](docs/CHARACTER_VOICE_AUDIT.md)
identifies where shortened English has lost social register, humor
or important story information. No new translations have been
automatically applied.

The offline [translation workflow tool](tools/translation_workflow.py)
generates per-member review packets with original source hashes,
record byte limits and independent semantic, voice, terminology,
technical and final-editor gates. Gameplay status stays separate.

The [provisional terminology glossary](docs/TERMINOLOGY_GLOSSARY_V01.md)
and [character voice bible](docs/CHARACTER_VOICE_BIBLE_V01.md)
are now available for independent Korean/lore and English editorial review.
Competing romanizations (notably the Shivan Scimitar company title,
Mukafa/Mukapah and Gipayrang/Gifarang) remain **on hold** until primary
authority is confirmed; no in-game names have been silently changed.

The [first opening voice review](docs/OPENING_VOICE_PILOT_01.md)
now contains **eight character/meaning revisions**, four examples to
retain and one terminology hold, anchored to the 1.04a Korean source.
The [opening candidate file](reference/translation-review/opening_voice_pilot.json)
and [technical review verifier](tools/audit_opening_voice.py) measure the
actual fixed-width speaker/dialogue envelope and ensure all original
control tokens are kept. **Editorial approval and in-game testing
remain pending**; the active English catalogue is unchanged.

## Windows 11: 16-bit DirectDraw display compatibility

A recently reported `GENERIC - Current Color Depth is not 16bit` startup
error can occur when the native transition helper starts an executable
without its prior DirectDraw compatibility settings. The helper now
temporarily applies `DWM8And16BitMitigation`; the windowed CMD launcher
also enables the project's temporary DDrawCompat wrapper. See the
[display compatibility investigation](docs/NATIVE_PATCH_DISPLAY_COMPATIBILITY.md).
**The later Windows 11 Milestone 4 tester report confirms the 16-bit
display correction and Disc 1 CD-DA playback**; Windows 10 and automatic
episode-specific soundtrack selection remain pending.

## Current status

The inherited release covers the opening story, first Cardis cave battle, tutorial, interface text, item/job/ability names, attack names, many character names, map labels and early town conversations. Later story and battle dialogue still need translation and playtesting. No reliable overall completion percentage is available.

See [audit results](docs/validation.json), [the original v26 release notes](patch/README.txt), and [the translation backlog](reference/genesis3_translation_todo_v26.xlsx). The workbook is a historical planning aid; Python mappings are the active source of truth. This import does not claim a new gameplay test.

## Continue on another computer

1. Clone this private repository using your GitHub account, or download its ZIP.
2. Translation, validation and checkpoint packaging work on any OS with Python 3.12, or entirely through GitHub Actions. Only gameplay and its launcher require Windows and PowerShell 5.1. No third-party Python packages are required.
3. For gameplay, install your own copy of Part 1 and apply the official 1.04a update. The game must have its normal registry installation entries. Copy your own four extracted discs into `G3Part1Disk0` through `G3Part1Disk3` underneath the game directory. Keep them on the same NTFS volume as the game for hardlinks.
4. Install [Locale Emulator](https://github.com/xupefei/Locale-Emulator) and create a Korean profile configured to run as administrator. Obtain that profile's GUID from its `LEConfig.xml`. The original developer's GUID will not work on another installation.
5. Copy `patch/config.example.json` to `patch/config.local.json`. Set the game directory, `LEProc.exe` path, Korean profile GUID, and full path to `python.exe`. Use JSON-escaped backslashes or forward slashes. This file is ignored by Git.
6. From the repository root, run:

   ```powershell
   python tools/check_translation.py --game-directory "C:\Games\Genesis3part1"
   ```

7. Launch `patch/Launch_Genesis3_English_Names.cmd`, or the Windowed variant. Approve its administrator prompt. The windowed variant uses the bundled DDrawCompat wrapper. CD Music variants need original Disc 1 mounted for CD audio.

The launcher patches process memory, creates a local merged CD view, and temporarily changes the game's CD-root registry setting. It restores the value captured at the start of that launch. It does not install the generated overlays over game files. Avoid Alt+Tab: the inherited renderer has known corruption problems.

## Translation workflow

- Edit `english` in `patch/catalogue/*.json`. The catalogue overrides the inherited Python literal tables. See the cloud guide for adding newly discovered text.
- Preserve CP949 source bytes, ASCII output constraints, fixed record lengths, control tokens, and dialogue page boundaries. The validation command checks replacement lengths; it cannot establish correct translation or visual fit.
- Run `python tools/check_translation.py` without a game installation. The committed text snapshots supply version-specific character and attack mappings. The optional `--game-directory` checks a local installation's DLL version.
- Playtest the changed scene and record the save/scene, expected text, wrapping, speaker colors, and regressions. Update the backlog and commit the mappings and notes. Do not commit saves or game assets.
- Commit and push before switching computers; pull before resuming elsewhere.

## Research and optional overlay rebuild

`reference/` contains extracted text and the v26 backlog. `tools/extract_genesis3_strings.py --game-directory PATH --output build/extract` regenerates candidate strings from a local installation.

The historical overlay builder is retained for research. Supply your own extracted official update folder (containing `Btls`, `Chars`, `Flds`, `alpha.dll`, etc.):

```powershell
python tools/build_v104_translation_overlay.py --patch104 "C:\Source\G3104a" --output build/check
python tools/validate_v104_translation_overlay.py --patch104 "C:\Source\G3104a" --output build/check
```

Choose a new output directory for each build; the builder refuses to overwrite an existing `Overlay104`. These generated files are not needed by the memory-patching launcher and are not a complete installable patch. Do not copy them over game files without separate testing.

## Included files and rights

This repository preserves translation source, launchers, rebuild/validation/extraction tools, references, and the licensed DDrawCompat binary/configuration. DDrawCompat's 0BSD license is included alongside it. No license is asserted for the original game's text or assets. The full game, official update binaries, disc images, generated game overlays, machine-specific registry backups, logs, and saves are excluded. Supply those external game dependencies yourself.

See [provenance](docs/provenance.json). Python translation sources were verified byte-for-byte against the recovered v26 ZIP before portability changes. The launcher now reads local configuration instead of developer-specific paths; the research tools accept command-line paths.
