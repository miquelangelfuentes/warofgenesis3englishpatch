# Native patch milestone 2: structured dialogue and disc preparation

Status: **Milestone 2 verified on Windows 11** in the [Milestone 2 Test Report](NATIVE_PATCH_MILESTONE2_TEST_REPORT.md). First battle (`Btls/0006.dlg`), complete tutorial dialogue (30 `.dlg` members), static modified `alpha.dll`, and 4-disc collision audit are compiled and verified. Existing v26 runtime patch remains unchanged on `main`.

## Native battle and tutorial dialogue

The compiler accepts two additional opt-in scopes:
- `--include-first-battle` processes the 12 existing English translations in `Btls/0006.dlg`.
- `--include-tutorial` processes the 256 existing tutorial translations across 30 `.dlg` members.

Both use the translation catalogue; neither changes the language of the other
remaining Korean content. They preserve the actual dialogue record structure:
a validated header, record boundaries, inverted CP949 input and inverted ASCII
output, with 0xFF-terminated padding. Source hashes must match official 1.04a
inventory metadata. Tutorial records are matched by member and record number;
early battle records without known numbers must match uniquely by original
Korean text within that member. Every rewritten member is reparsed.

```powershell
python -m unittest discover -s tests -v
python tools/check_translation.py
python tools/build_native_patch.py --game-directory "C:\Games\Genesis3part1" --output "C:\Temp\Genesis3-native-dialogue" --include-first-battle --include-tutorial
```

This creates complete translated **research resources**, not a distributable
English patch. The generated files still contain game content. The compiler
never writes into the installation or the Windows registry. Failed baseline,
length, ambiguity or structural checks abort before output creation. No
proprietary game files are available to GitHub Actions, so successful CI tests
do not prove that all these resources compile from a real installation.

For the optional and **unverified** static no-disc engine experiment, use
`--experimental-engine` in a *separate* build and a disposable backed-up
installation. It is deliberately independent of text replacement tests.

## Disc collision audit and local-content preparation

Supply your own four extracted discs at `G3Part1Disk0` through
`G3Part1Disk3` beneath the game directory.

**Audit only (does not copy anything):**
```powershell
python tools/stage_local_discs.py --game-directory "C:\Games\Genesis3part1"
```

The audit compares file **SHA-256 hashes**, not only lengths. It detects same
relative filenames with different content and case-insensitive name
collisions. Such conflicts are reported, never resolved by picking an
arbitrary disc. It retains the Disc 0 marker and excludes other disc markers.

**After an audit with zero conflicts, explicitly create a new staged copy:**
```powershell
python tools/stage_local_discs.py --game-directory "C:\Games\Genesis3part1" --output "C:\Temp\Genesis3-disc-stage" --materialize
```

Output layout:
```text
Genesis3-disc-stage/
  manifest.json
  data/
    G3CD_0
    ...
```

Every selected file is copied and its hash reverified. Original disc files
are never hardlinked or modified. Staging requires free disk space, and the
target must not already exist or overlap input folders. Do not commit or
distribute staged game files.

**Staging does NOT eliminate disc requests on its own.** The 1.04a engine
still needs a validated logical-disc fix, confirmed CD-root access and an
independent solution for Red Book CD audio tracks. The staged folder is merely
a safe data-preparation experiment.

## Manual validation required for the next milestone

1. Make an independent backup of the official game and saves. Use only a
   disposable test installation.
2. **Opening already verified:** the Windows 11 first-milestone report records
   successful loading of a loose English `Flds/0001.flg` and a disassembly
   explanation for loose-file precedence. Preserve the test evidence and
   repeat access tracing for each new resource format.
3. Test the first battle and a tutorial resource individually, without the
   Python runtime translator. Verify first-render English, speaker/color
   controls, scene changes, and save/reload.
4. Audit all four *actual* disc dumps. If collisions arise, investigate which
   variant the original engine expects per episode. Keep them separate until
   their meaning is understood.
5. Only after the previous tests succeed should static `alpha.dll` and a
   staged data directory be tested together for chapter transitions.
6. Test CP949/Locale Emulator removal separately on Windows 11 and Windows 10;
   some original game code may still require Korean code-page behavior.
7. Document audio separately: copying a disc's files will not include CD-DA
   tracks, nor automatically implement playback of extracted audio files.

The opening `.flg` and battle `.dlg` loaders' loose-file priority is verified by binary analysis and Windows gameplay testing (see [Milestone 2 Test Report](NATIVE_PATCH_MILESTONE2_TEST_REPORT.md) for disassembly details of `0x4B00` handling `Btls\%04d.Dlg`). If any later non-dialogue resource type ignores loose resources or has integrity checks, analyze that loader before relying on the archive fallback.

The new automated unit tests are synthetic. They cannot replace gameplay.


## Optional archive-level fallback

The tested opening **does not require archive rebuilding**. If a different
resource type proves to ignore loose translated members, an **experimental
alternative** is to generate a full archive/index pair from local originals:

```powershell
python tools/build_native_patch.py --game-directory "C:\Games\Genesis3part1" --output "C:\Temp\Genesis3-native-archive" --include-first-battle --include-tutorial --archive-variant
```

This creates normal loose translated members *and*, separately,
`archive-variant/Flds/Flds.pak` with `Flds.idx` and the corresponding
`archive-variant/Btls/Btls.pak` with `Btls.idx`. They are alternative
experiments; **never install both variants together** when testing resource
precedence, because that makes the result ambiguous.

The archive builder reconstructs the *effective* member set: it reads each
base indexed member, incorporates local loose official-update resources (also
new members), and then applies the generated English resources. All offsets
are rewritten as inclusive 32-bit ranges. The output is reparsed and checked
against its intended member sequence before writing.

The exact format assumption is intentionally strict: `.idx` must have only
the 4-byte member count and 30-byte entries, and `.pak` must contain members
contiguously with no mysterious trailing data. If the installed files do not
match these assumptions, rebuilding stops. That is evidence to investigate
the actual format, **not** a reason to remove safety checks.

The resulting archives are local research artifacts containing the full
copyrighted game resources. They must not be redistributed or committed.
Even a structurally correct archive is **not proof** that this engine will
load it or pass its integrity validation. Use a backed-up test installation,
one resource type at a time, and capture actual file reads with Process
Monitor.

Note: the archive variant only covers source groups that have native English
members in the current build. It does not automatically translate all other
Korean strings, replace code-page dependencies, or fix disc switching.
