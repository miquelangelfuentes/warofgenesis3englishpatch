# Portable Launcher (`G3Portable.exe`) & Zero-`setup.exe` Extractor

`G3Portable.exe` replaces Softmax's `G3Launch.exe` and the old PowerShell/UAC/registry/Locale Emulator wrappers for **The War of Genesis III: Part 1 (Korean v1.04a)**. Together with `tools/extract_game_install.py`, it lets you install and run the game without:

- running the legacy 16-bit InstallShield `Setup.exe`,
- administrator/UAC elevation,
- `HKLM` or `HKCU\AppCompatFlags` registry writes,
- Locale Emulator,
- a third-party `winmm.dll` wrapper, or
- PowerShell launcher scripts.

It does **not** bundle any copyrighted game files, patches, disc images, or audio.

## What `G3Portable.exe` Does In-Process

When you double-click `G3Portable.exe`, it loads `alpha.dll` and patches 21 entries in `alpha.dll`'s 32-bit Import Address Table (leaving `G3Portable.exe`'s own imports untouched):

1. **Registry virtualization (5 `ADVAPI32.dll` hooks):** redirects `SOFTWARE\Softmax\창세기전3` and `SOFTWARE\Softmax\Genesis3\Settings` to `genesis3.ini` next to the `.exe`, with portable first-run defaults so fresh PCs skip the 1999 `Hardware Settings` dialog automatically.
2. **Temporary virtual CD drive (no admin):** maps an unused drive letter via `DefineDosDeviceW` to your unified 4-disc folder (`G3Part1LocalCD`), reports it as `DRIVE_CDROM` via `GetDriveTypeA`, and unmounts it on exit (including when `alpha.dll` calls `ExitProcess` directly).
3. **Built-in 4-disc CD-DA audio player (`WINMM.dll!mciSendCommandA`):** streams `Music\Track02.wav`–`Track14.wav` directly through Windows system `<SystemDirectory>\winmm.dll` (`waveOut`), supporting play, pause, resume, stop, status polling, and live in-game `BGMMain` volume changes.
4. **Built-in CP949 locale/font/text shim (13 hooks):** handles `GetACP`, `GetCPInfo`, `MultiByteToWideChar`, `WideCharToMultiByte`, `CreateFontIndirectA`, `TextOutA`, `ExtTextOutA`, `GetTextExtentPoint32A`, `DrawTextA`, `TabbedTextOutA`, `CreateWindowExA` (preserving 16-bit class atoms), `SetWindowTextA`, and `MessageBoxA` via code page 949 and Unicode Win32 calls.

## Quick Start

### 1. Build or download `G3Portable.exe`

- **GitHub Actions:** download the `portable-launcher-<sha>` artifact from a workflow run on `main`. It contains `G3Portable.exe` and `genesis3.ini.example`.
- **Build from source:** run `launcher\build.ps1` (supports Zig, `i686-w64-mingw32-gcc`, or MSVC x86):

  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File launcher\build.ps1
  ```

  Pass `-Compiler zig`, `-Compiler mingw`, or `-Compiler msvc` to pick a specific toolchain. The binary is written to `build\launcher\G3Portable.exe`.

### 2. Extract the game from your 4 discs + `G3104a` (no `Setup.exe`)

`tools/extract_game_install.py` uses Python 3's standard library only. It reads raw `.BIN/.CUE` (MODE2/2352 or MODE1/2352, including Joliet filenames), `.ISO`, or extracted `G3Part1Disk0..3` folders, inflates InstallShield 5 `data1.hdr`/`data1.cab` directly, overlays the official `G3104a` patch (folder, `.zip`, or ZIP-SFX `.exe`), verifies the v1.04a `alpha.dll` SHA-256, builds deduplicated `G3Part1LocalCD`, merges CD-DA tracks into `Music\Track02.wav`–`Track14.wav` with unified `Tracks.ini`, and stages `G3Portable.exe`, `genesis3.ini`, and `DDrawCompat`:

```powershell
py -3 tools/extract_game_install.py `
  --discs-dir "D:\MyDiscs\Genesis3" `
  --patch-104a "D:\MyPatches\G3104a" `
  --output "C:\Games\Genesis3part1_Clean" `
  --stage-portable
```

You can also pass explicit `--disc0`..`--disc3` paths (each a `.cue`, `.bin`, `.iso`, or folder), `--no-cdda` to skip WAV extraction, or `--launcher-exe PATH` if `G3Portable.exe` is outside `build\launcher\`.

### 3. Optional: install the English native patch

Keep your extracted 1.04a folder untouched as the source baseline and install into a separate target copy:

```powershell
py -3 tools/native_installer.py install `
  --source-game "C:\Games\Genesis3part1_Clean" `
  --target-game "C:\Games\Genesis3part1_English" `
  --state "C:\Games\Genesis3-install-state" `
  --with-engine
```

Copy `G3Portable.exe`, `genesis3.ini`, `ddraw.dll`, `DDrawCompat.ini`, `G3Part1LocalCD\`, `Music\`, and `Tracks.ini` into `C:\Games\Genesis3part1_English` if they aren't already there, then double-click `G3Portable.exe`.

## Configuration (`genesis3.ini`)

Copy `launcher/genesis3.ini.example` to `genesis3.ini` beside `G3Portable.exe`. All keys live under `[Game]`:

| Key | Default | Description |
| --- | --- | --- |
| `Windowed` | `1` | `1` = windowed mode, `0` = fullscreen mode |
| `DiscData` | `G3Part1LocalCD` | Path to unified 4-disc folder containing `G3CD_0` (relative or absolute); auto-detected if blank |
| `LocaleShim` | `1` | `1` = built-in CP949 locale/font/text shim, `0` = disabled |
| `BuiltinCDDA` | `1` | `1` = built-in `waveOut` CD-DA player, `0` = disabled |
| `MusicDir` | `Music` | Folder containing `Track02.wav`–`Track14.wav` |
| `MusicVolume` | `100` | Master CD-DA volume percent (`0`–`100`), multiplied by in-game `BGMMain` |
| `CompatLayer` | `auto` | `auto` = rely on `DDrawCompat` first; `force` = relaunch once with `__COMPAT_LAYER=DWM8And16BitMitigation` (no registry writes); `off` = never set it |
| `DebugLog` | `0` | `1` = write `G3Portable.log` beside `G3Portable.exe` |
| `ExtraArgs` | *(empty)* | Optional extra command-line args appended to Softmax's launch args |

`[Main]` and `[Settings]` sections are written automatically when the game saves hardware or audio settings.

### CLI flags

- `--windowed` / `--fullscreen`
- `--disc-data <path>`
- `--no-locale-shim`
- `--no-cdda-shim`
- `--compat-layer` (forces `__COMPAT_LAYER=DWM8And16BitMitigation` for this run without writing registry keys)
- `--debug-log`
- `--dry-run-check` (mounts temp drive, installs all IAT hooks, self-tests registry virtualization, `GetDriveTypeA`, `GetACP`, and CD-DA `MCI_OPEN`/`PLAY`/`PAUSE`/`STOP`/`CLOSE`, unmounts drive, exits `0` on `DRY_RUN_PASS`)

## Verification Status

- **Windows 11 Home (21H2, build 22000.2538):** Verified live — double-clicking `G3Portable.exe` without admin, PowerShell, registry entries, Locale Emulator, or local `winmm.dll` launches into `The War of Genesis III: Part 1` with `DDrawCompat v0.7.1`, skips the `Hardware Settings` dialog using portable defaults, plays CD-DA music via `waveOut`, and cleanly unmounts the temporary CD drive on exit. Fresh zero-`setup.exe` extraction from all 4 raw `BIN/CUE` discs + `G3104a` matched 13/13 reference SHA-256 checks byte-for-byte and booted cleanly.
- **Windows 10:** Not yet tested.
