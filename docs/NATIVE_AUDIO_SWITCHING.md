# CD-DA completion work: four-disc prelaunch selection and runtime diagnosis

**Priority 1. No new translation batches until the audio acceptance criteria are resolved.**
At the current checkpoint, Windows 11 live gameplay confirmed Direct-WinMM
x86 playing/looping private **Disc 1** audio with effects and voices. Four
user-owned sets have been privately extracted and audited: Disc 0 has 3
tracks, Discs 1, 2 and 3 have 6 each (21 tracks overall). These were
reported by the local Windows tester and are not checked into Git.

## What the repository can do now

The new \`tools/native_audio_switch.py\` is an explicit, safe selector for
**pre-launch** music. It uses the existing reversible
\`tools/native_cd_audio.py\` state, compares **all WAV hashes and track
numbers** against the four private disc folders, and selects the target
set for the next session. It refuses changed audio files, unjournaled
wrappers, unknown current discs, missing sources, an unrecognized
source/test installation and an already running game. It requires
\`--apply\`; without that, it only prints a plan. If an installation
fails after removing the previous verified set, it attempts to restore
the previous private disc set, and reports recovery failure explicitly.

**This is NOT automatic in-game switching.** The current wrapper looks
for the same \`Music/Track02.wav\` to \`Track07.wav\` names independently
of episode; these numbers repeat on three discs. A read-only logical
disc index exists in the engine, but we have not yet established that
it is a correct CD-DA selection trigger, nor whether Direct-WinMM
reopens files on every track request. Do **not** swap files while they
are in use or install untested process-memory hooks.

## Fast launch: choose a private soundtrack in one command

From the **full GitHub checkout**, with the game closed:

```powershell
# First inspect, do not modify game files:
.\tools\start_episode_with_audio.ps1 -Disc 2 -PlanOnly

# Choose Disc 2 music, verify it, then open the native windowed game:
.\tools\start_episode_with_audio.ps1 -Disc 2
```

The launcher delegates to the same hash-verified Python selector.
If audio selection fails, it **does not launch** the game. It starts
only the disposable native test copy using the existing windowed
transition helper. This feature does not dynamically detect an
episode once gameplay is running.

## Choose and verify the soundtrack, game closed

These commands are for the already **disposable**
\`E:\Games\Genesis3part1_NativeTest\` copy. The script refuses to modify
a directory whose name does not end in \`_NativeTest\`.

\`\`\`powershell
# First command: only inspect and plan; nothing is changed.
py -3 tools/native_audio_switch.py --game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-cdda-install-state" --wrapper "C:\Temp\DirectWinMM-x86\winmm.dll" --tracks-template "C:\Temp\Genesis3-private-CDDA-Disc{disc}" --disc 2

# Only if the plan identifies the existing set and reports no conflicts:
py -3 tools/native_audio_switch.py --game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-cdda-install-state" --wrapper "C:\Temp\DirectWinMM-x86\winmm.dll" --tracks-template "C:\Temp\Genesis3-private-CDDA-Disc{disc}" --disc 2 --apply

# The existing official audio-stage verifier remains available:
py -3 tools/native_cd_audio.py verify --game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-cdda-install-state"

# Start game normally from the complete repository:
.\tools\test_native_transitions_windowed.cmd
\`\`\`

Disc 1 = Episode 1; Disc 2 = Episode 2; Disc 3 = Episode 3;
Disc 0 = installation/prologue material, per the Windows extraction
reports. Always verify the chosen scene actually uses that soundtrack
rather than inferring from the file naming.

### Required Windows acceptance matrix

| ID | Test | Current evidence |
| --- | --- | --- |
| A1 | Disc 1: playing, looping, effects, no physical CD | **Reported PASS** on Windows 11 |
| A2 | Disc 2: audible Episode 2 music after safe prelaunch switch | **PENDING** |
| A3 | Disc 3: audible Episode 3 music after safe prelaunch switch | **PENDING** |
| A4 | Disc 0: identify playable prologue/install audio usage | **PENDING** |
| A5 | Switch 1→2→3→1, verify all hashes and game startup | **PENDING** |
| A6 | Switch soundtrack **within one continuous game session**, without manual intervention | **PENDING: design/instrumentation required** |
| A7 | CD root remains unified, scene transitions and saves still work | Previous targeted scenario tests passed; recheck with soundtrack selection |
| A8 | Close game, uninstall audio, compare untouched original and private sources | Reversible mechanics tested synthetically; replay on user machine if release needs it |

If a playthrough moves between episodes without exiting the game,
**A6 is a release blocker for calling this fully automatic music**.
Manual prelaunch selection is a safe interim workaround, not a solved
automatic episode-to-track mapping.

## Read-only engine-state research

Previous disassembly of the official engine identified the 32-bit
logical-disc index at absolute \`0x1011F2F8\` assuming the historic
\`alpha.dll\` base of \`0x10000000\`, thus RVA \`0x11F2F8\`.
**This is a disc/data logical index, not yet a proven audio-disc
selector.** Five static bypass patches update or skip disc prompts.

The new \`tools/live_disc_probe.py\` safely reads only the reported
RVA from the *actual alpha.dll module base* in an existing Windows
game process, provided its on-disk SHA-256 matches the known original
or static-patched 1.04a engine. It does not change memory or sound
files and logs only changes in a 32-bit value.

\`\`\`powershell
# With the disposable game open; determine actual PID:
Get-Process | Where-Object { $_.ProcessName -match "G3|Genesis" } |
  Select-Object Id, ProcessName

# Example only: substitute the actual PID.
py -3 tools/live_disc_probe.py --pid 1234 --seconds 120
\`\`\`

While it runs, start Episode 2 and Episode 3 and note the reported
\`raw_value\` changes. Test again at a chapter boundary. This gives
us evidence whether the data-disc index maps to the music source.
If Windows process rights deny the read, **do not change the engine
or security settings** merely to force the probe.

The full integration will require (1) a validated episode-to-audio
mapping, (2) a safe audio-path change exactly at a track-open
boundary, (3) an atomic, recoverable switch while preserving active
streams, and (4) successful Windows gameplay/audio testing. We will
not market the switch as automatic until all four conditions pass.

## Private-material policy

This repository must never include original music, the extracted WAV
sets, CUE/BIN/ISO disc images, original/modified engine binaries,
process dumps or private saves. It includes only text guides and
read-only/source-side tools. Direct-WinMM is a separately obtained
third-party product with its own license and runtime requirements.
