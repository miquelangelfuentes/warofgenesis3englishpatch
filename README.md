# The War of Genesis III Part 1 — English translation

Public repository for **The War of Genesis III: Part 1** English translation (currently based on the **v26 partial English test patch** on `main` and active development on the **`native-patch` branch**), targeting the Korean PC release with the official **1.04a** update. This is a partial work in progress, not a complete English localization.

**Cloud workflow is ready:** edit translation JSON in GitHub, then download a validated checkpoint from Actions. Routine builds need no game files. See [cloud translation and checkpoint reviews](docs/CLOUD_WORKFLOW.md). The repository contains 10,230 discovery candidates on `main` (further audited on `native-patch`); this is not a complete-script or untranslated-line count.

The [thorough candidate audit](reference/candidate-audit/README.md) now distinguishes duplicates, existing mapping coverage and verified battle boundaries. Read [review findings and priorities](docs/CANDIDATE_REVIEW_NOTES.md) before translating new records.

## Active development (`native-patch` branch)

The `main` branch preserves the stable **v26 runtime memory-patching launcher** and cloud checkpoint workflow. Newer engineering and localization planning live on the **[`native-patch` branch](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/tree/native-patch)**, including:

- **Native loose-file English loading** and a **reversible user-side installer** (with explicit `--with-engine` opt-in for static `alpha.dll` disc-prompt patches).
- **16-bit DirectDraw compatibility fix** (`DesktopColorDepth = 16` + `DWM8And16BitMitigation`) — see [display compatibility notes](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/blob/native-patch/docs/NATIVE_PATCH_DISPLAY_COMPATIBILITY.md).
- **Verified CD-DA Red Book music restoration** using user-owned BIN/CUE tracks and a separately obtained x86 Direct-WinMM wrapper — see the [CD-DA guide](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/blob/native-patch/docs/NATIVE_CD_AUDIO.md).
- **15/16 Milestone 4 QA gates passed on Windows 11 Home (21H2, build 22000.2538)** — see the [Milestone 4 test report](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/blob/native-patch/docs/NATIVE_PATCH_MILESTONE4_TEST_REPORT.md). Native **Windows 10** testing remains pending.
- **Full Part 1 translation roadmap** and character voice audits on [`native-patch`](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/tree/native-patch).

## Running the game on Windows 10/11

Older Korean PC releases from this era often fail silently when run on modern 64-bit Windows. If you are trying to install or run the game to test translations:

- **Installing the original game (`setup.exe` does nothing):**
  1. Run `setup.exe` under a Korean locale using [Locale Emulator](https://github.com/xupefei/Locale-Emulator) (Korean profile set to run as administrator), or temporarily switch Windows' language for non-Unicode programs to Korean.
  2. If the legacy 16-bit / InstallShield installer still fails silently on 64-bit Windows 10/11, use a 16-bit compatibility wrapper ([otvdm / winevdm](https://github.com/otya128/winevdm)), a [32-bit InstallShield launcher](https://reactos.org/wiki/InstallShield), or install the game inside a Windows 98/XP VM and copy the installed folder and registry entries over to Windows 10/11.
- **Official Korean patches (Internet Archive):**
  - **Part 1 — v1.04a (`G3104a.exe`, required baseline for this project):** [direct download](https://archive.org/download/pc-the-war-of-genesis-iii-korea/Disc%20Images/PATCHES/G3104a.exe) ([Internet Archive item](https://archive.org/details/pc-the-war-of-genesis-iii-korea))
  - **Part 2 — v1.005 (`G3P21005.exe`, final official Softmax patch, for reference):** [direct download](https://archive.org/download/pc-the-war-of-genesis-iii-part-2-first-print-edition-korea/Disc%20Images/PATCHES/G3P21005.exe) ([Internet Archive item](https://archive.org/details/pc-the-war-of-genesis-iii-part-2-first-print-edition-korea))
- **Locale and display compatibility:**
  - The v26 runtime launcher requires a Korean [Locale Emulator](https://github.com/xupefei/Locale-Emulator) admin profile to prevent garbled text and scene-transition crashes.
  - Modern Windows runs the desktop at 32-bit color, which can trigger `GENERIC - Current Color Depth is not 16bit` in windowed mode. Configuring **DDrawCompat** (`DesktopColorDepth = 16`) together with the Windows `DWM8And16BitMitigation` compatibility flag resolves this (see the [display compatibility notes on `native-patch`](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/blob/native-patch/docs/NATIVE_PATCH_DISPLAY_COMPATIBILITY.md)).
  - Avoid Alt+Tab while playing: the 1999 DirectDraw renderer has known surface corruption issues after losing focus.
- **Verified OS status:** **Windows 11 Home (21H2, build 22000.2538)** is verified (15/16 Milestone 4 QA gates passed on `native-patch`). Native **Windows 10** testing remains pending.

## Contributing

Contributions are welcome — open an issue for regressions/playtest notes, submit a pull request, or edit translation entries directly via the cloud workflow in `patch/catalogue/*.json`. Please read [review findings and priorities](docs/CANDIDATE_REVIEW_NOTES.md) and never commit copyrighted game binaries, archives, disc images, extracted audio, saves, or personal logs.

## Current status

The inherited release covers the opening story, first Cardis cave battle, tutorial, interface text, item/job/ability names, attack names, many character names, map labels and early town conversations. Later story and battle dialogue still need translation and playtesting. No reliable overall completion percentage is available.

See [audit results](docs/validation.json), [the original v26 release notes](patch/README.txt), and [the translation backlog](reference/genesis3_translation_todo_v26.xlsx). The workbook is a historical planning aid; Python mappings are the active source of truth. This import does not claim a new gameplay test.

## Local setup (v26 runtime launcher)

1. Clone this repository or download its ZIP.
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
