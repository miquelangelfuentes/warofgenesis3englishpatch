# Portable Launcher (`G3Portable.exe`) & Zero-`setup.exe` Extractor

`G3Portable.exe` replaces `G3Launch.exe` (from Softmax, the original developer) for **The War of Genesis III: Part 1 (Korean v1.04a)**. Paired with `tools/extract_game_install.py`, it installs and launches the game on modern Windows without:

- running the legacy 16-bit InstallShield `Setup.exe`,
- administrator/UAC elevation,
- Windows registry writes,
- Locale Emulator, or
- external CD audio (`winmm.dll`) wrappers.

No copyrighted game files, patches, disc images, or audio are included.

## What `G3Portable.exe` Does

On launch, `G3Portable.exe` loads the game's engine DLL (`alpha.dll`) and patches 21 entries in its Import Address Table:

1. **Registry virtualization (5 hooks, `ADVAPI32.dll`):** maps `SOFTWARE\Softmax\창세기전3` and `SOFTWARE\Softmax\Genesis3\Settings` to `genesis3.ini` beside the `.exe`, with first-run defaults so fresh installs skip the game's `Hardware Settings` dialog.
2. **Virtual CD drive and exit cleanup (2 hooks, `KERNEL32.dll`):** mounts an unused drive letter to your merged disc folder via `DefineDosDeviceW`, reports it as `DRIVE_CDROM` via `GetDriveTypeA`, and unmounts it on exit (including through `ExitProcess`).
3. **Built-in 4-disc CD-DA audio (1 hook, `WINMM.dll`):** handles `mciSendCommandA` for CD audio by streaming `Music\Track02.wav`–`Track14.wav` (mixed-mode CDs reserve Track 01 for data) through Windows' `waveOut` API, supporting play, pause, resume, stop, status checks, and live updates from the game's in-game BGM volume setting (`BGMMain`, stored under `[Main]` in `genesis3.ini`).
4. **Built-in CP949 locale/font/text shim (13 hooks, `KERNEL32.dll` / `GDI32.dll` / `USER32.dll`):** translates code-page queries, font creation, text rendering, window creation/titles, and message boxes through Korean code page 949 and Unicode Win32 calls.

## Quick Start

### 1. Build or download `G3Portable.exe`

First clone or download this repository so you have `tools/extract_game_install.py` and the bundled `DDrawCompat` wrapper (`patch\DDrawCompat\`, which supplies 16-bit color mode on modern Windows).

- **GitHub Releases (easiest, no sign-in required):** download [G3Portable.exe](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/releases/latest/download/G3Portable.exe) from the [latest release](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/releases/latest) (if you already cloned the repo, you already have `DDrawCompat` in `patch\DDrawCompat\`; otherwise download [G3Portable-win32.zip](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/releases/latest/download/G3Portable-win32.zip), which bundles `G3Portable.exe`, `genesis3.ini.example`, and `DDrawCompat`).
- **GitHub Actions (latest `main` build, requires GitHub sign-in):** open the latest **Translation checkpoint** workflow run on `main` and download the `portable-launcher-<sha>` artifact (`G3Portable.exe` and the `genesis3.ini.example` config template; use the repo's `patch\DDrawCompat\`).

For either download, place `G3Portable.exe` in `build\launcher\`, or pass its path with `--launcher-exe` in step 2.
- **Build from source:** run `launcher\build.ps1` (auto-detects Zig, `i686-w64-mingw32-gcc`, or MSVC x86):

  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File launcher\build.ps1
  ```

  Pass `-Compiler zig`, `-Compiler mingw`, or `-Compiler msvc` to select a specific toolchain. The binary is written to `build\launcher\G3Portable.exe`.

### 2. Extract the game from your 4 discs + `G3104a`

`tools/extract_game_install.py` uses Python 3's standard library only. Point `--discs-dir` at a folder containing either:

- raw images `GENESIS3_0.CUE`–`GENESIS3_3.CUE` (with their `.BIN` files — required for CD-DA audio extraction),
- `GENESIS3_0.BIN`–`GENESIS3_3.BIN` or `.ISO` images (no CD-DA audio is extracted without `.CUE` sheets), or
- extracted disc folders named `G3Part1Disk0`–`G3Part1Disk3` (or `Disk0`–`Disk3`; no CD-DA audio is extracted).

It extracts the base game directly from Disc 0's `Setup\` data (`data1.hdr`/`data1.cab`), overlays the official Korean v1.04a patch (`G3104a.exe` — [Internet Archive download](https://archive.org/download/pc-the-war-of-genesis-iii-korea/Disc%20Images/PATCHES/G3104a.exe), accepted as an extracted folder, `.zip`, or self-extracting `.exe`), verifies the engine DLL (`alpha.dll`) matches the v1.04a SHA-256, builds `G3Part1LocalCD` (combining files shared across Discs 0–3 with duplicate assets removed), and—when `.CUE` sheets are provided—extracts and merges all 4 discs' CD-DA tracks into `Music\Track02.wav`–`Track14.wav` alongside a unified `Tracks.ini` music-lookup table. Passing `--stage-portable` also copies `G3Portable.exe`, `genesis3.ini`, and `DDrawCompat` into the output folder:

```powershell
py -3 tools/extract_game_install.py `
  --discs-dir "D:\MyDiscs\Genesis3" `
  --patch-104a "D:\MyPatches\G3104a" `
  --output "C:\Games\Genesis3part1_Clean" `
  --stage-portable
```

Other useful options: `--disc0`..`--disc3` (explicit file or folder paths bypassing the naming rules above), `--no-cdda` (skip WAV extraction), and `--launcher-exe PATH` (if `G3Portable.exe` is not in `build\launcher\`).

Use a new output folder. With `--force`, extraction runs in a temporary sibling folder. After validation the previous folder moves to a sibling named `<output>.backup-<id>`. The JSON result gives its path in `backup`. Keep that folder until you have checked your saves. If power fails during the swap, look for the backup beside the output before retrying.

Portable staging checks the 1.04a engine hash, Disc 0 marker and media, data from each other disc, launcher, configuration and display wrapper. The result reports `cdda_status` as `extracted`, `disabled` or `unavailable`. Folder and ISO installations can run without CD music.

To play in Korean, double-click `C:\Games\Genesis3part1_Clean\G3Portable.exe`.

### 3. Optional: install the English native patch

Close the game. From the repository root, copy the **entire** clean installation to a new folder, including the launcher, wrapper, disc data and any extracted music. The installer requires an existing target with the pristine 1.04a engine. Keep the clean folder unchanged and store the backup state outside both copies.

```powershell
$clean = 'C:\Games\Genesis3part1_Clean'
$english = 'C:\Games\Genesis3part1_English'
$state = 'C:\Games\Genesis3-install-state'
if ((Test-Path -LiteralPath $english) -or (Test-Path -LiteralPath $state)) {
    throw 'Choose unused target and state paths.'
}
Copy-Item -LiteralPath $clean -Destination $english -Recurse -ErrorAction Stop
py -3 tools/native_installer.py install --source-game $clean --target-game $english --state $state --with-engine
if ($LASTEXITCODE -ne 0) { throw 'Installation failed. Preserve the backup state.' }
py -3 tools/native_installer.py verify --target-game $english --state $state
if ($LASTEXITCODE -ne 0) { throw 'Verification failed. Preserve the backup state.' }
```

After verification, double-click `C:\Games\Genesis3part1_English\G3Portable.exe`. Keep the state folder for `uninstall`. The `--with-engine` option enables disc-free episode switching, an English window title, white-outlined menu text and English character names when loading Korean saves.

## Configuration (`genesis3.ini`)

`--stage-portable` creates `genesis3.ini` automatically. If you set up a folder manually, copy `launcher/genesis3.ini.example` to `genesis3.ini` beside `G3Portable.exe`. Settings live under `[Game]`:

| Key | Default | Description |
| --- | --- | --- |
| `Windowed` | `1` | `1` = windowed mode, `0` = fullscreen mode |
| `DiscData` | `G3Part1LocalCD` | Path to the merged 4-disc folder containing Disc 0's marker file `G3CD_0` (relative or absolute); auto-detected if blank |
| `LocaleShim` | `1` | `1` = built-in CP949 locale/font/text shim, `0` = disabled |
| `BuiltinCDDA` | `1` | `1` = built-in `waveOut` CD-DA player, `0` = disabled |
| `MusicDir` | `Music` | Folder containing `Track02.wav`–`Track14.wav` (relative to `G3Portable.exe` or absolute) |
| `MusicVolume` | `100` | Master CD-DA volume percent (`0`–`100`), multiplied by the in-game BGM volume setting (`BGMMain` in `[Main]`) |
| `CompatLayer` | `auto` | Controls Windows' 16-bit DirectDraw mitigation layer (`__COMPAT_LAYER=DWM8And16BitMitigation`): `auto` = leave unset and rely on `DDrawCompat` (reserved for future fallback); `force` = relaunch once with the layer enabled; `off` = never enable it |
| `DebugLog` | `0` | `1` = write `G3Portable.log` beside `G3Portable.exe` |
| `ExtraArgs` | *(empty)* | Extra arguments appended to Softmax's launch command (`/startjob:6 /startfile:0`, plus `/full` in fullscreen) |

`[Main]` and `[Settings]` sections are written automatically when the game saves hardware or audio settings.

### CLI flags

CLI flags override `genesis3.ini` for that launch:

- `--windowed` / `--fullscreen`
- `--disc-data <path>`
- `--no-locale-shim`
- `--no-cdda-shim`
- `--compat-layer` (same as `CompatLayer=force` for this run)
- `--debug-log`
- `--dry-run-check` (diagnostic smoke test: mounts the virtual CD drive, installs all IAT hooks, checks registry virtualization, `GetDriveTypeA`, `GetACP`, and CD-DA MCI commands — skipping track playback if `Music\Track02.wav` is absent — unmounts the drive, writes `DRY_RUN_PASS` to `G3Portable.log` when `--debug-log` is set, and exits `0` without starting the game)

## Verification Status

- **Windows 11 Home (21H2, build 22000.2538):**
  - **4 raw `.BIN/.CUE` discs with CD-DA audio (plus Step 3 English install lifecycle):** Rehearsed on real media using `tools/extract_game_install.py --stage-portable` (`cdda_status: "extracted"`, 13 tracks, `local_cd_files: 350`, official v1.04a `alpha.dll` hash verified), followed verbatim by Step 3 (`Copy-Item -Recurse`, `native_installer.py install --with-engine`, `verify` for 418 files, `--dry-run-check` returning `DRY_RUN_PASS`, live launch into `The War of Genesis III: Part 1` at `80.3 MB` with clean shutdown and virtual drive unmount, and `uninstall` restoring `alpha.dll` SHA-256 and preserving a test `G30009.sav` file).
  - **4 extracted `G3Part1Disk0`–`G3Part1Disk3` folders without audio:** Rehearsed with `tools/extract_game_install.py --stage-portable` (`cdda_status: "unavailable"`, `cdda_tracks: 0`), `--dry-run-check` returning `DRY_RUN_PASS` (`CDDA_DRY_RUN_OK (no Track02.wav)`), and live launch into the Korean v1.04a window with clean shutdown and virtual drive unmount.
  - Earlier spot-check of 13 representative extracted files (`alpha.dll`, `G3Launch.exe`, `g3_icon.ico`, `Font\G3Eng.ttf`, `Font\G3Han.ttf`, `Eps\episode.eps`, `Eps\episode.elg`, `Bgms\0019.bgm`, `Bgms\0059.bgm`, `Dats\Item.dat`, `Dats\Job.dat`, `BGRs\BGRs.idx`, `Snd\Snd.idx`) matched a legacy `Setup.exe` install byte-for-byte.
- **Windows 10:** Not yet tested.
- **Interactive gameplay check of the rehearsed clean extract:** Startup, shutdown, and install/uninstall were checked automatically; extended interactive playtesting (cave dialogue, episode switches, in-game music controls) on a freshly extracted install and on Windows 10 remains open.
