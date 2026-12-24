# Native CD-DA soundtrack support — experimental local emulation

**Priority:** restore original battle/background CD audio while retaining
the previously validated single-root, disc-free native English patch.

**Status:** verified in live gameplay on Windows 11. All 4 disc images (Discs 0..3) have been extracted to private local PCM WAV tracks and audited. Direct-WinMM x86 successfully intercepts MCI CD audio commands and plays/loops Red Book audio in-game concurrently with sound effects and voices. Unified 4-disc soundtrack merging (`merge-discs`) and automatic episode switching (`install --unified-tracks-ini`) are also verified in live Windows 11 gameplay.

## Why the existing approach cannot supply music

The unified four-disc staging directory contains ordinary data files,
but **does not contain Red Book audio tracks**. A mounted filesystem
view or ordinary ISO does not recreate those tracks. The older
`-MountedDiscAudio` runtime launcher points `CDRoot` back at a
mounted optical drive; that can compromise the unified-data
disc-free workflow and is not a solution for install-once native mode.

We are testing a user-side CD-DA emulation option based on
[Direct-WinMM](https://github.com/Jione/Direct-WinMM), a third-party
`winmm.dll` wrapper that intercepts old Windows MCI CD-audio commands
and plays numbered user-provided local audio files via
DirectSound/WASAPI. Its authors document `Music/TrackNN.wav` naming
and recommend an **x86 (32-bit)** DLL for 32-bit games.

**Do not copy `winmm.dll` from unknown websites.** Obtain the x86
version from the [original project releases](https://github.com/Jione/Direct-WinMM/releases)
and review its licence and any third-party notices. The project
source-only ZIP does not include this executable DLL or any original
game music. The installer checks the binary's PE32 x86 architecture
and reports its SHA-256, but does not authenticate the publisher.
The wrapper may require third-party runtime dependencies on some
systems; consult its upstream README.

## 1. Prepare audio from your own original disc

### Option A: raw BIN/CUE with CD audio tracks

This is suitable for a **2352-byte-per-sector BINARY** mixed-mode
image containing CD audio tracks, with `FILE ... BINARY` and
`TRACK 02 AUDIO`, `INDEX 01` and subsequent tracks. It supports
single or multiple raw `.bin` files referenced by one CUE.

```powershell
py -3 tools/native_cd_audio.py cue-plan --cue "C:\OwnedDiscs\Genesis3Disc1.cue"
py -3 tools/native_cd_audio.py extract-cue --cue "C:\OwnedDiscs\Genesis3Disc1.cue" --output "C:\Temp\Genesis3-private-CDDA"
```

The extractor copies **only audio track sectors** to standard
uncompressed stereo PCM WAV files (44,100 Hz, 16-bit) named
`Track02.wav`, `Track03.wav` and so on. It records SHA-256 values in
a **private, local** manifest. No input disc image is modified.

It refuses unsupported CUE directives, non-2352-byte BIN layouts,
bad sector offsets, duplicate track numbers, missing Track02 and
pre-existing output directories. Conventional ISO files and folders
of extracted game data **do not preserve Red Book audio** and cannot
be converted by this tool. If you have only an ISO or data files,
obtain the original audio tracks from your own mixed-mode disc/image
before proceeding.

### Option B: tracks already extracted from the original disc

Use your own WAV/FLAC/OGG/MP3 tracks in a private directory, named
`Track02.wav`, `Track03.flac`, etc. Track 01 is usually the disc's
data track, but **check your disc's CUE/track layout**: file naming
must match the track numbers the original game actually requests.
An ordinary audio ripper can extract a physical original CD.

Run the read-only inventory preflight:

```powershell
py -3 tools/native_cd_audio.py inspect --tracks "C:\Temp\Genesis3-private-CDDA"
```

The preflight checks track names, duplicate numbers and common
format signatures; it is **not** an audio decoder and does not
establish that the music sounds correct.

### Option C: merge all four discs for automatic switching

Once Discs 0–3 have each been extracted into separate folders, merge the 12
unique music tracks (`8 7 6 9 10 11 12 13 14 15 26 29`) plus the 4-second
silent end track into a single `Track02.wav`–`Track14.wav` folder:

```powershell
py -3 tools/native_cd_audio.py merge-discs --disc0 "C:\Temp\Genesis3-private-CDDA-Disc0" --disc1 "C:\Temp\Genesis3-private-CDDA-Disc1" --disc2 "C:\Temp\Genesis3-private-CDDA-Disc2" --disc3 "C:\Temp\Genesis3-private-CDDA-Disc3" --output "C:\Temp\Genesis3-private-CDDA-Unified"
```

## 2. Opt in to the emulation on the existing native test installation

Quit the game first. The paths below are illustrative; keep your
private tracks and third-party DLL outside the repository:

```powershell
py -3 tools/native_cd_audio.py install --game "E:\Games\Genesis3part1_NativeTest" --tracks "C:\Temp\Genesis3-private-CDDA" --wrapper "C:\Temp\DirectWinMM-x86\winmm.dll" --state "C:\Temp\Genesis3-cdda-install-state"
```

When using the merged folder from Option C, append `--unified-tracks-ini` to
back up `Tracks.ini` to the state directory and switch it to the unified
12-track layout (restored automatically on `uninstall`):

```powershell
py -3 tools/native_cd_audio.py install --game "E:\Games\Genesis3part1_NativeTest" --tracks "C:\Temp\Genesis3-private-CDDA-Unified" --wrapper "C:\Temp\DirectWinMM-x86\winmm.dll" --state "C:\Temp\Genesis3-cdda-install-state" --unified-tracks-ini
```

The installer refuses unsupported original `alpha.dll` versions,
existing `winmm.dll`, existing tracks with the same CD track number,
unsafe linked directories and overlapping source/target/state
directories. It installs only `winmm.dll` plus private
`Music/TrackNN.*` files next to the game's executable. A separate
journal records every installed file's SHA-256.

It **does not** modify your native English patch, registry, drives,
`CDRoot`, saves, game archives, DDrawCompat or original disc files.
This lets the already verified unified `G3CD_0` stage continue to
serve all game data while the audio wrapper independently answers
the game's CD-audio calls.

Verify the staging (this checks files, **not audible playback**):

```powershell
py -3 tools/native_cd_audio.py verify --game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-cdda-install-state"
```

## 3. Mandatory game test

From the **full repository checkout**, launch the native test game
through the existing corrected Windows test helper:

```powershell
.\tools\test_native_transitions_windowed.cmd
```

During gameplay, verify that a scene which normally starts Red Book
music actually plays **audible background/battle music** from the
private tracks. Check track changes, repeat/loop, pause/resume,
volume, sound effects and the existing disc-free Episode 2/3 and
chapter transitions. Test without mounting the CD; the unified
staged data remains the only `CDRoot` target.

If there is no music, do not call the gate complete. The game might
not issue standard MCI CD-audio commands, might request a different
track number, might select a different audio disc, or might load
`winmm.dll` differently. Record the scene, intended track number,
wrapper version/hash, whether short sound effects work, and whether
the wrapper initialized. **Do not commit private audio or game logs.**

Audio tracks from multiple discs can share the same `TrackNN` numbers. Single-disc
staging remains supported if you only want one disc's tracks; for all four discs
at once, use `merge-discs` and `install --unified-tracks-ini` so every episode
and the tutorial automatically resolve to their matching tracks.

## 4. Uninstall safely

```powershell
py -3 tools/native_cd_audio.py uninstall --game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-cdda-install-state"
```

The uninstall preflights all stored hashes, removes only its own
wrapper and track files and removes an empty `Music` folder only if
it created it. If a staged file was edited after installation,
uninstall stops instead of deleting the edits. Interrupted journal
states can be recovered with the same command.

## Acceptance scope

- [x] Read-only CUE track layout validation and private sector extraction for Discs 0, 1, 2, and 3.
- [x] Private numbered-track preflight and x86 wrapper architecture check.
- [x] Hash-verified reversible local staging with synthetic rollback tests.
- [x] CD-DA calls intercepted by **this original game** (Windows 11 test).
- [x] Audible music on the tested soundtrack scene, including looping.
- [x] Disc-free transitions continue to work with emulated music enabled.
- [x] Automated episode-level soundtrack mapping and track switching across episodes (verified in live Windows 11 gameplay with `merge-discs` and `--unified-tracks-ini`).

**CD audio acceptance for Milestone 4 is fully verified.**
