# Native patch milestone 2: structured dialogue and disc preparation

Status: **Milestone 2 compilation, Windows 11 startup, and disc-free chapter transitions passed**, as recorded in the
[Milestone 2 Test Report](NATIVE_PATCH_MILESTONE2_TEST_REPORT.md) and [Disc Transition Report](NATIVE_PATCH_DISC_TRANSITION_REPORT.md).
The report covers all 31 loose battle/tutorial dialogue members and a modified `alpha.dll`.
Direct tester confirmation (2026-11-16) establishes successful Episode 2/3 disc-free selection and mid-game chapter transitions using the unified 617-file staged data. Correct display of every translated line, CD audio, and full-game locale independence remain future work.
The working v26 runtime patch remains unchanged on `main`.

## Native battle and tutorial dialogue

The compiler accepts two additional opt-in scopes:
- `--include-first-battle` processes **13 records** in `Btls/0006.dlg`
  using 12 unique catalogue translations; records 12 and 13 share the
  creature voice `꾸꾸...` → `Kuku...`.
- `--include-tutorial` processes the 256 existing tutorial translations across 30 `.dlg` members.

Both use the translation catalogue; neither changes the language of the other
remaining Korean content. They preserve the actual dialogue record structure:
a validated header, record boundaries, inverted CP949 input and inverted ASCII
output, with 0xFF-terminated padding. Source hashes must match official 1.04a
inventory metadata. Tutorial records are matched by member and record number;
first-battle records are addressed by explicit 1-based record numbers,
including the repeated creature voice. Every rewritten member is reparsed.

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

The optional `--experimental-engine` DLL compiled and **loaded successfully**
in the reported Windows 11 sandbox. The report also analyzes five logical-disc
branches. **Episode 2/3 disc-free selection and mid-game chapter transitions
have since been user-confirmed (2026-11-16).** Keep the unmodified DLL for
rollback; further Windows and full-game coverage remain necessary.

## Disc collision audit and local-content preparation

Supply your own four extracted discs at `G3Part1Disk0` through
`G3Part1Disk3` beneath the game directory.

**Audit only (does not copy anything):**
```powershell
python tools/stage_local_discs.py --game-directory "C:\Games\Genesis3part1"
```

The audit compares file **SHA-256 hashes**, not only lengths. The supplied
Windows 11 audit inspected **472 files** and reported **12 identical
duplicates**, **142 same-hash case-only path variations**, and
disc-specific differences in four `AUTORUN.INF` files. These are the reported
measurements; GitHub Actions does not contain the four original discs.

The updated tool now records matching-hash case variants as
`case_equivalences` and deduplicates them for a Windows case-insensitive data
view. It still rejects any actual content conflict, including root
`AUTORUN.INF` differences, **unless those autorun descriptors are explicitly
excluded**. It retains the Disc 0 identity marker and excludes the other
disc markers.

**If the only remaining collision is root-level `AUTORUN.INF`**, whose
contents are disc-specific optical-media labels, rerun the audit using the
explicitly limited exclusion:

```powershell
python tools/stage_local_discs.py --game-directory "C:\Games\Genesis3part1" --exclude-autorun
```

Once the audit reports **zero remaining collisions**, create an independent
staged copy in a new output directory:

```powershell
python tools/stage_local_discs.py --game-directory "C:\Games\Genesis3part1" --output "C:\Temp\Genesis3-disc-stage" --materialize --exclude-autorun
```

The opt-in flag affects **only root `AUTORUN.INF`** and records the omitted
files and SHA-256 hashes in the manifest. It never bypasses content
differences for other assets. Do not use it until the source-disc audit
confirms the autorun conflict is limited to the reported volume labels.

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
3. **Sandbox startup passed** with all 31 loose battle/tutorial dialogue
   members and the modified DLL. Next verify on-screen English for the Cardis
   cave battle and tutorial scenarios, with controls, scene changes and
   save/reload, without the Python runtime translator.
4. **Disc audit and materialization completed:** The 4-disc audit with `--exclude-autorun` confirmed 0 conflicts across 896 files (145 case variations deduplicated by SHA-256) and successfully staged 617 files to `data/`. See the [Disc Staging & Chapter Transition Report](NATIVE_PATCH_DISC_TRANSITION_REPORT.md).
5. The static DLL **loaded**, its five bypasses were **disassembled**, and the tester subsequently **confirmed disc-free Episode 2/3 and mid-game chapter transitions**. The [Disc Report](NATIVE_PATCH_DISC_TRANSITION_REPORT.md) records the distinction between user confirmation and reproducible gameplay logs.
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


## Verified unified-disc staging (subsequent Windows report)

The [disc staging and chapter transition report](NATIVE_PATCH_DISC_TRANSITION_REPORT.md)
records **896 scanned files, 617 materialized files, zero conflicts** and
a successfully loaded patched `alpha.dll`. The original report's
`case_equivalent_duplicates` is an overlapping grouping measure;
do not add it to `identical_duplicates`. The scanner now exposes a
separate `case_variant_duplicates` measure and enforces a complete
input/output accounting equation.

Before using the staged directory in a chapter-transition test, run:

```powershell
py -3 tools/verify_disc_stage.py --stage "C:\Temp\Genesis3-unified-disc"
```

This performs read-only checks of every staged file's SHA-256,
expected count, `G3CD_0` marker and unexpected files. **It does not
demonstrate gameplay behavior.** For the next test, map an unused
drive letter to the verified **`data/`** directory in the new stage,
temporarily point the game's `CDRoot` setting at that drive only
after recording the previous setting, and restore the mapping and
registry entry afterward. Do not test through the older
`G3Part1LocalCD` folder if the goal is to verify the new stage.

**Episode 2/3 selection and mid-game scenario transitions are now
user-confirmed PASS outcomes (2026-11-16).** Unlike the earlier disassembly-only
evidence, this reports successful gameplay behavior. Exact logs, broader
scenario coverage and independent regression reproduction are still missing;
see Section 9 of the [Disc Report](NATIVE_PATCH_DISC_TRANSITION_REPORT.md).
