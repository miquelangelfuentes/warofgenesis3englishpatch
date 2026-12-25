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

- **GitHub Actions:** open the latest **Translation checkpoint** workflow run on `main` and download the `portable-launcher-<sha>` artifact (`G3Portable.exe` and `genesis3.ini.example`). Place `G3Portable.exe` in `build\launcher\`, or pass its path with `--launcher-exe` in step 2.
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

To play the Korean v1.04a game (without the English translation), double-click `C:\Games\Genesis3part1_Clean\G3Portable.exe`.

### 3. Optional: install the English native patch

Keep `C:\Games\Genesis3part1_Clean` untouched as your baseline, and install the English patch into a separate folder. `--state` stores backups so `uninstall` can revert the target copy; `--with-engine` patches `alpha.dll` for disc-free episode switching, the English window title, white-outlined menu text (fixing black-on-black text on modern Windows), and English character names when loading saves from the Korean game:

```powershell
py -3 tools/native_installer.py install `
  --source-game "C:\Games\Genesis3part1_Clean" `
  --target-game "C:\Games\Genesis3part1_English" `
  --state "C:\Games\Genesis3-install-state" `
  --with-engine
```

`native_installer.py` copies the base game, applies the English files, and patches `alpha.dll`, but does not copy launcher/audio extras. Copy `G3Portable.exe`, `genesis3.ini`, `ddraw.dll`, `DDrawCompat.ini`, `G3Part1LocalCD\`, `Music\`, and `Tracks.ini` from `C:\Games\Genesis3part1_Clean` into `C:\Games\Genesis3part1_English`, then double-click `C:\Games\Genesis3part1_English\G3Portable.exe`.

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
- `--dry-run-check` (diagnostic smoke test: mounts the virtual CD drive, installs all IAT hooks, checks registry virtualization, `GetDriveTypeA`, `GetACP`, and CD-DA `MCI_OPEN`/`PLAY`/`PAUSE`/`STOP`/`CLOSE`, unmounts the drive, and exits `0` on `DRY_RUN_PASS` without starting the game)

## Verification Status

- **Windows 11 Home (21H2, build 22000.2538):** Verified live on both an English-patched (`--with-engine`) install and a fresh Korean v1.04a install extracted by `tools/extract_game_install.py` from all 4 raw `BIN/CUE` discs + `G3104a`. `G3Portable.exe` launched with `DDrawCompat v0.7.1`, skipped the `Hardware Settings` dialog using portable defaults, played CD-DA music via `waveOut`, and unmounted its virtual CD drive on exit. A spot-check of 13 representative extracted files (`alpha.dll`, `G3Launch.exe`, `g3_icon.ico`, `Font\G3Eng.ttf`, `Font\G3Han.ttf`, `Eps\episode.eps`, `Eps\episode.elg`, `Bgms\0019.bgm`, `Bgms\0059.bgm`, `Dats\Item.dat`, `Dats\Job.dat`, `BGRs\BGRs.idx`, `Snd\Snd.idx`) matched a legacy `Setup.exe` install byte-for-byte.
- **Windows 10:** Not yet tested.
