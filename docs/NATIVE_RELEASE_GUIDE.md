# The War of Genesis III Part 1 — native English code-only preview

**Supported original:** Korean PC Part 1, official 1.04a. This is a
**partial English test patch**. The preview archive contains project
source code and translation catalogues only. It includes **no original
game files**, executable binaries, complete translated game resources,
save files or disc images. No third-party library is needed beyond
Python 3.12 or later.

## Before installing

You need your own legitimate, updated original game, plus a separate,
disposable copy for testing. Do **not** run the installer against your
only installation or a game directory containing an older runtime patch.
The source and target must contain matching unmodified 1.04a resources.

On Windows, extract the preview ZIP into a new folder. From that folder,
in PowerShell, first check its file manifest:

```powershell
py -3 tools/native_release.py verify --archive "C:\Temp\genesis3-native-preview.zip"
```

The verifier detects missing, unexpected, duplicate and altered
release files. Its result proves archive integrity **relative to the
included manifest**, not that the ZIP came from a trusted publisher.
Obtain it from the project owner or authenticated repository, and
check the revision against the project commit.

## Install

Run from the extracted preview directory, replacing the paths with
your own. The game must be closed.

```powershell
py -3 tools/native_installer.py install --source-game "E:\Games\Genesis3part1" --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-native-install-state" --with-engine
```

The `--with-engine` option explicitly installs the five static
disc-prompt patches to `alpha.dll`. Without it, only the translated
loose opening/battle/tutorial resources are installed. The installer
verifies the official baseline hashes before writing, creates
hash-verified backups outside both game directories and retains a
recovery journal.

**Native English coverage in this preview:** 63 opening translations,
13 Cardis battle records and 256 tutorial entries in 30 dialogue files.
Many other strings, story scenes and UI labels remain Korean.

## Verify and uninstall

```powershell
py -3 tools/native_installer.py verify --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-native-install-state"
py -3 tools/native_installer.py uninstall --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-native-install-state"
```

Uninstall refuses to discard files edited since installation. If the
game or installer is interrupted, preserve the private state directory
and use the same uninstall command to recover after closing the game.

## Disc access and compatibility

This code-only archive does **not** install your disc content, map a
drive letter, change Windows registry CDRoot, manage DirectDraw flags,
install Locale Emulator, or supply Red Book CD audio. You must set up
your original disc content separately and verify it with the project's
local staging tools. Episode 2/3 selection and one mid-game transition
were previously confirmed in a Windows 11 test environment, but that
does not establish full-game operation for every Windows version.

## Battle navigation for translation testers

The [battle-debug and condition-analysis guide](BATTLE_DEBUG_AND_CONDITIONS.md)
documents built-in debug codes (including `dukja` to defeat enemies)
and an **opt-in F9/F8/F7 keyboard-only helper**. This does **not**
guarantee mission success when the objective requires more than enemy
elimination. A read-only PE32 scanner is included to investigate
possible engine branches using the tester's own `alpha.dll`.
No cheat DLL, process-write hook or edited save is shipped.

## Multi-episode CD soundtrack selection

The [audio switching guide](NATIVE_AUDIO_SWITCHING.md) describes
`tools/native_audio_switch.py`, a journal-verified **prelaunch**
selector for private Disc 0–3 WAV sets. It does not switch tracks
automatically during a running game; that still requires validated
engine state and track-opening behavior.

## Optional CD-DA soundtrack support (experimental)

This preview now contains `tools/native_cd_audio.py` and
[the CD-audio preparation guide](NATIVE_CD_AUDIO.md). It can audit
user-owned `BIN/CUE` disc images, extract their Red Book tracks to
private WAV files, then install a **separately obtained x86
Direct-WinMM `winmm.dll`** with the numbered audio tracks into the
native test game. It does not distribute any recorded music or external
DLL, and retains the tested staged-disc `CDRoot` mapping.

**No successful audible in-game soundtrack test has yet been recorded
for this prototype.** Do not mark `cd_audio` PASS solely because files
were extracted or installed. See the guide for audio, loop and
episode-transition test criteria.

## Record gameplay validation

From the extracted directory:

```powershell
py -3 tools/native_acceptance.py template --output "C:\Temp\genesis3-m4-qa.json"
```

The `graphics_16bit` gate specifically checks the previously reported
`GENERIC - Current Color Depth is not 16bit` regression using the supported
fullscreen and windowed launchers. See the
[DirectDraw troubleshooting notes](../docs/NATIVE_PATCH_DISPLAY_COMPATIBILITY.md)
in the main repository checkout (they are not bundled in this compact ZIP).

Edit the resulting **private** JSON after completing each test, setting
`status` to `pass`, `fail` or `pending`, and recording a short,
non-sensitive evidence description. Then evaluate it:

```powershell
py -3 tools/native_acceptance.py check --file "C:\Temp\genesis3-m4-qa.json"
```

The command returns a nonzero exit status while required tests are
pending or failed. Human-entered PASS results are **not independent
automated game verification**. Do not upload saves, original game
resources, registry exports or personal paths in a public issue.

This is a **pre-release preview**, not an approved general release.
