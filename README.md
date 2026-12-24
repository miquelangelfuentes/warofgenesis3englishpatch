# The War of Genesis III Part 1 — English translation

Public repository for **The War of Genesis III: Part 1** English translation, targeting the Korean PC release with the official **1.04a** update. This is a partial work in progress, not a complete English localization, and it contains source code, tooling, and translation data rather than game files.

There are two ways to run the translation:

- **Native patch installer** (recommended, see Milestones 1–4 below): compiles static English resources (opening, first battle, tutorial, early field scenes, `Dats/*.dat`, `Chars/*.chr`, `Chps/*.clg`, and `Eps/episode.eps` chapter titles, with mod-32000 checksums) from your own 1.04a files into a separate test copy of the game with backup/uninstall support. Passing `--with-engine` also patches `alpha.dll` for disc-free Episode 2/3 and chapter transitions, the `The War of Genesis III: Part 1` window title, `.data` menu/UI text, white-with-black-outline text rendering, and in-memory English character-name refresh when loading older Korean saves. An opt-in `--debug-win-hotkey` flag binds `F9` during player battle turns to instant victory for testing.
- **v26 runtime launcher** (legacy stable path, see [Local setup](#local-setup-v26-runtime-launcher)): `v26` is the project's inherited runtime-patching release. It starts your unmodified 1.04a game through Locale Emulator and patches English text into memory (covering the opening, first cave battle, tutorial, UI, items/jobs/abilities/attacks, character names, map labels, and early town scenes).

**Cloud translation workflow:** edit JSON translation entries directly on GitHub, then download a **checkpoint** (a validated ZIP of translation data and tools built by GitHub Actions — separate from the Milestone 4 installer preview ZIP). See [cloud translation and checkpoint reviews](docs/CLOUD_WORKFLOW.md). The repository includes an audited discovery inventory of **8,536 distinct text candidates / 10,329 context-specific occurrences**; these are extracted strings awaiting review, not a complete-script or untranslated-line count.

The [thorough candidate audit](reference/candidate-audit/README.md) distinguishes duplicates, strings already covered by existing translations, and verified battle dialogue ranges. Read [review findings and priorities](docs/CANDIDATE_REVIEW_NOTES.md) before translating new text entries.

## Running the game on Windows 10/11

Older Korean PC releases from this era often fail silently on modern 64-bit Windows. If you are installing or running the game:

- **Installing the original game (`setup.exe` does nothing):**
  1. Run `setup.exe` under a Korean locale using [Locale Emulator](https://github.com/xupefei/Locale-Emulator) (Korean profile set to run as administrator), or temporarily switch Windows' language for non-Unicode programs to Korean.
  2. If the legacy 16-bit / InstallShield installer still fails silently on 64-bit Windows 10/11, use a 16-bit compatibility wrapper ([otvdm / winevdm](https://github.com/otya128/winevdm)), a [32-bit InstallShield launcher](https://reactos.org/wiki/InstallShield), or install the game inside a Windows 98/XP VM and copy the installed folder and registry entries over to Windows 10/11.
- **Official Korean patches (Internet Archive):**
  - **Part 1 — v1.04a (`G3104a.exe`, required baseline for this project):** [direct download](https://archive.org/download/pc-the-war-of-genesis-iii-korea/Disc%20Images/PATCHES/G3104a.exe) ([Internet Archive item](https://archive.org/details/pc-the-war-of-genesis-iii-korea))
  - **Part 2 — v1.005 (`G3P21005.exe`, final official Softmax patch, for reference):** [direct download](https://archive.org/download/pc-the-war-of-genesis-iii-part-2-first-print-edition-korea/Disc%20Images/PATCHES/G3P21005.exe) ([Internet Archive item](https://archive.org/details/pc-the-war-of-genesis-iii-part-2-first-print-edition-korea))
- **Part 2 compatibility note:** This repository's scripts target **Part 1 (v1.04a)** only. For **The War of Genesis III: Part 2 (v1.005)**, the same Windows compatibility setup (Locale Emulator, `otvdm / winevdm` or a 32-bit InstallShield launcher, `DDrawCompat` with `DesktopColorDepth = 16`, `DWM8And16BitMitigation`, and BIN/CUE + x86 `Direct-WinMM` CD-DA audio) applies, and the JSON catalogue/installer workflow can be adapted, but the scripts themselves will not run unmodified because Part 2 uses `g3partii.dll` instead of `alpha.dll` with its own hashes, disc-check offsets, archives, registry keys, and script inventory.
- **Locale and display compatibility:**
  - Use a Korean [Locale Emulator](https://github.com/xupefei/Locale-Emulator) admin profile to prevent garbled text and scene-transition crashes (required for the v26 runtime launcher; the full native patch — 397 files plus `--with-engine` — has been user-tested without Locale Emulator on Windows 11 Home 21H2, build 22000.2538, across menus, Save/Load, world map, status cards, Cardis Tunnel battle dialogue, and the `F9` debug hotkey. Windows 10 and a full playthrough remain untested).
  - Modern Windows runs the desktop at 32-bit color, which triggers `GENERIC - Current Color Depth is not 16bit` in windowed mode. The repo handles this automatically: the windowed launcher copies in the bundled **DDrawCompat** wrapper (`DesktopColorDepth = 16`), and the transition test helper (`tools/test_native_transitions.ps1`) applies `DWM8And16BitMitigation`, cleaning up on exit. See [display compatibility notes](docs/NATIVE_PATCH_DISPLAY_COMPATIBILITY.md).
  - Avoid Alt+Tab while playing: the game's 1999 DirectDraw renderer corrupts graphics surfaces after losing focus.
- **Tested OS status:** On **Windows 11 Home (21H2, build 22000.2538)**, 15 of 16 release-readiness checks passed across the tested English scenes with no known failures ([Milestone 4 test report](docs/NATIVE_PATCH_MILESTONE4_TEST_REPORT.md)). The remaining open check — **Windows 10** — has not been tested yet.

## Contributing

Contributions are welcome — open an issue for regressions or playtest notes, submit a pull request, or edit translation entries in `patch/catalogue/*.json` using the [cloud translation workflow](docs/CLOUD_WORKFLOW.md). Before adding new extracted strings, check [review findings and priorities](docs/CANDIDATE_REVIEW_NOTES.md) for string-length and context cautions. Never commit copyrighted game binaries, archives, disc images, extracted audio, saves, or personal logs.

## Native patch (Milestones 1–2)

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

The [Milestone 4 plan](docs/NATIVE_PATCH_MILESTONE4.md) packages a
reproducible source-only ZIP (`genesis3-native-preview.zip`, downloadable from
the repository's GitHub Actions workflow artifacts) containing the native
installer (`tools/native_installer.py`), translation catalogues, supporting
Python modules, and a checksum manifest. Unlike the v26 memory-patching
launcher, the installer compiles the static English resource set (**397 files**
including the opening story, first Cardis cave battle, tutorial, early field
scenes, `Dats/*.dat`, `Chars/*.chr`, `Chps/*.clg`, and `Eps/episode.eps`) from
your own unmodified 1.04a install into a **separate test copy of the game**
with SHA-256-verified backups and uninstall. Adding `--with-engine` also applies
the static `alpha.dll` disc-free, window-title, menu-UI, white-text, and
save-character-name refresh patches:

```powershell
py -3 tools/native_installer.py install --source-game "C:\Games\Genesis3part1" --target-game "C:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-install-state" --with-engine
```

Append `--debug-win-hotkey` during translation testing to bind `F9` (on your
turn in battle) to Softmax's built-in `dukja` instant-victory handler; this flag
is off by default. See the [release and QA guide](docs/NATIVE_RELEASE_GUIDE.md)
for usage instructions and the manual checklist.

This bundle is a **pre-release preview**, not a general public release.
Validation results on Windows 11 Home (21H2, build 22000.2538) — covering the preview package,
install/verify/uninstall cycle, 16-bit DirectDraw display mode, English
scenes, disc-free episode/chapter transitions, save/reload integrity checks,
and CD-DA music playback — are recorded in the
[Milestone 4 test report](docs/NATIVE_PATCH_MILESTONE4_TEST_REPORT.md).

## CD-DA music restoration

The disc-free native setup serves game data files from a merged four-disc
folder, which cannot store original Red Book CD audio tracks. The
[local CD-DA guide](docs/NATIVE_CD_AUDIO.md) extracts PCM WAV tracks
(`Track02.wav`, `Track03.wav`, etc. — Track 01 is the disc's data track) from
**your own raw BIN/CUE disc images** (verified for all four discs: `Disc 0`
tutorial disc and `Discs 1–3` episode discs) and installs them — along with a
separately obtained **x86 Direct-WinMM** `winmm.dll` wrapper (linked from the
guide) — next to the executable in your **separate test copy** of the game.

In-game playback and looping are verified on Windows 11 without interfering
with sound effects, voice lines, or disc-free episode transitions. Automatic
soundtrack switching across different discs is not implemented yet — copy in
only one disc's `TrackNN` set at a time (replace those files if you need
another disc's music). If you use the v26 runtime launcher instead, its CD
Music variants expect original `Disc 1` (the Episode 1 game disc) mounted in
a real or virtual optical drive.

## Windows testing and complete translation execution plan

Always keep your original 1.04a installation untouched and run experiments
against a separate copy. The [Windows test runbook](docs/WINDOWS_TEST_SESSION_RUNBOOK.md)
walks through read-only preflight checks, 16-bit DirectDraw startup,
native gameplay checks, and CD-DA audio verification. Automated CI
checks validate translation data and packaging only — they never launch the
game, so gameplay results must be recorded separately.

For long-term translation planning across the remaining script, see the
[complete Part 1 translation execution roadmap](docs/TRANSLATION_EXECUTION_ROADMAP.md).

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

The [first opening voice review](docs/OPENING_VOICE_PILOT_01.md)
now contains **eight character/meaning revisions**, four examples to
retain and one terminology hold, anchored to the 1.04a Korean source.
The [opening candidate file](reference/translation-review/opening_voice_pilot.json)
and [technical review verifier](tools/audit_opening_voice.py) measure the
actual fixed-width speaker/dialogue envelope and ensure all original
control tokens are kept. **Editorial approval and in-game testing
remain pending**; the active English catalogue is unchanged.

## Modern Windows: 16-bit DirectDraw display compatibility

See [display compatibility investigation](docs/NATIVE_PATCH_DISPLAY_COMPATIBILITY.md)
for root-cause details on `GENERIC - Current Color Depth is not 16bit`. In
short: `tools/test_native_transitions.ps1` (invoked by
`tools/test_native_transitions_windowed.cmd`) sets `DWM8And16BitMitigation`
for the launch and clears it on exit, and the windowed launcher copies in
the bundled **DDrawCompat** (`DesktopColorDepth = 16`) and removes it on
exit. If you launch the game executable directly outside those scripts, you
will need to apply those settings yourself.

## Current status

The inherited release covers the opening story, first Cardis cave battle, tutorial, interface text, item/job/ability names, attack names, many character names, map labels and early town conversations. Later story and battle dialogue still need translation and playtesting. No reliable overall completion percentage is available.

See [audit results](docs/validation.json), [the original v26 release notes](patch/README.txt), and [the translation backlog](reference/genesis3_translation_todo_v26.xlsx). The workbook is a historical planning aid; Python mappings are the active source of truth. This import does not claim a new gameplay test.

## Local setup (v26 runtime launcher)

Use these steps for the stable v26 memory-patching launcher (for the
native loose-file installer, see
[Milestone 3](docs/NATIVE_PATCH_MILESTONE3.md) and the
[release guide](docs/NATIVE_RELEASE_GUIDE.md)).

1. Clone this repository or download its ZIP.
2. Translation, validation and checkpoint packaging work on any OS with Python 3.12, or entirely through GitHub Actions. Only gameplay and its launcher require Windows and PowerShell 5.1. No third-party Python packages are required.
3. For gameplay, install your own copy of Part 1 and apply the official 1.04a update. The game must have its normal registry installation entries. Copy the extracted file contents of each of your four discs (not ISO images) into `G3Part1Disk0` (tutorial disc) through `G3Part1Disk3` underneath the game directory. Keep them on the same NTFS volume as the game for hardlinks.
4. Install [Locale Emulator](https://github.com/xupefei/Locale-Emulator) and create a Korean profile configured to run as administrator. Obtain that profile's GUID from `LEConfig.xml` inside your Locale Emulator folder.
5. Copy `patch/config.example.json` to `patch/config.local.json`. Set the game directory, `LEProc.exe` path, your Korean profile GUID, and full path to `python.exe`. Use JSON-escaped backslashes or forward slashes. This file is ignored by Git.
6. From the repository root, validate the translation mappings and your game's `alpha.dll` version (1.04a). A passing run prints JSON counts and exits with code 0:

   ```powershell
   python tools/check_translation.py --game-directory "C:\Games\Genesis3part1"
   ```

7. Launch one of the scripts in `patch/` and approve its administrator prompt (all four apply the same English translation, including character names):
   - `Launch_Genesis3_English_Names.cmd` — fullscreen
   - `Launch_Genesis3_English_Windowed.cmd` — borderless windowed using the bundled DDrawCompat wrapper
   - `Launch_Genesis3_English_CD_Music.cmd` / `Launch_Genesis3_English_Windowed_CD_Music.cmd` — fullscreen or windowed with original CD audio (requires `Disc 1`, the Episode 1 game disc, mounted in a real or virtual optical drive)

The launcher patches process memory, builds a hardlinked merged folder from `G3Part1Disk0`–`G3Part1Disk3`, and temporarily changes the game's CD-root registry setting, restoring the captured value on exit.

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

Original scripts, tooling, documentation, and English translation files in this repository are licensed under [MIT No Attribution (MIT-0)](LICENSE), so anyone may clone, modify, and redistribute them without attribution.

This repository preserves translation source, launchers, rebuild/validation/extraction tools, references, and the licensed DDrawCompat binary/configuration. DDrawCompat's 0BSD license is included alongside it. No license is asserted for the original game's text or assets. The full game, official update binaries, disc images, generated game overlays, machine-specific registry backups, logs, and saves are excluded. Supply those external game dependencies yourself.

See [provenance](docs/provenance.json). Python translation sources were verified byte-for-byte against the recovered v26 ZIP before portability changes. The launcher now reads local configuration instead of developer-specific paths; the research tools accept command-line paths.
