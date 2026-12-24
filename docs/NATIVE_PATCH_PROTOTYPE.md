# Native English patch: first research prototype

Status: **First milestone verified by the supplied Windows 11 test report (official 1.04a game files).** The working v26 runtime launcher remains unchanged on `main`.

## First milestone status

| Check | Status | Verification Detail |
| :--- | :---: | :--- |
| **Native opening compiler implemented** | **Completed** | `tools/build_native_patch.py` generates 63 record replacements with atomic inverted ASCII and null padding. |
| **Automated tests** | **Passed** | 20/20 unit tests passed (`test_candidates`, `test_cloud`, `test_native_patch`). |
| **1.04a game-file compilation** | **Verified** | Verified against official 1.04a files (`alpha.dll` SHA-256 `B7201EF4...`, loose `0001.flg` `BEAD01BA...`). |
| **Native English displayed in-game** | **Verified** | Generated `0001.flg` loaded and rendered by engine; stable scene execution without integrity stops. |
| **Loose-file loading precedence** | **Verified** | Proved by static disassembly (`alpha.dll` `0x4C36`–`0x4C55`) and live run: loose file opened first via `fopen`; archive queried only on failure. |
| **Running without Locale Emulator** | **Verified for tested opening** | Direct execution on Windows 11 (NT 10.0.22000) succeeded using `DWM8And16BitMitigation`. Other scenes and Windows builds remain to be tested. |

## Goals and decisions

The long-term target is an install-once English localization with no continuous
memory scanning, disc-switch requests, or dependency on Locale Emulator. These
goals are **not** accomplished by this first compiler. It supplies a reproducible
way to test the most important assumption: whether the game's loader accepts
English text stored directly in an original-format data member.

The first experiment targets the existing 63 translated opening records in
`Flds/0001.flg`. The catalogue remains the source of truth; the compiler
imports the current `OPENING_STORY_MAP` and speaker mappings, including the
catalogue override. It does not perform translation automatically.

## Local build from an owned, installed game

Requirements: Python 3.12 and an original Part 1 installation updated to
official 1.04a. The expected `alpha.dll` SHA-256 is
`B7201EF409552F144E8362D90808FE5C061ABAA4A4BBE439BF9ED72A4A28D4A8`.
The expected effective `Flds/0001.flg` hash comes from
`reference/inventory/manifest.json`. The compiler rejects any mismatch.

From the repository root:

```powershell
python -m unittest discover -s tests -v
python tools/check_translation.py
python tools/build_native_patch.py --game-directory "C:\Games\Genesis3part1" --output "C:\Temp\Genesis3-native-opening"
```

The default build emits:

```text
Genesis3-native-opening/
  Flds/0001.flg
  manifest.json
```

The output directory must not already exist and cannot be inside the game
directory. The compiler never modifies the installed game, the source archives,
the registry, or a running process. The generated `.flg` is a complete,
same-size game resource, **not** a distributable standalone patch: it retains
copyrighted original data. Keep it outside Git.

It reads an installed loose update file when present, otherwise the member
from `Flds.idx` / `Flds.pak` using the archive's inclusive end offsets.
This loader-precedence behavior has been **verified by disassembly and live gameplay tracing**:
`alpha.dll` attempts to `fopen` the loose relative path `Flds\%04d.flg` first, returning immediately
upon finding it on disk, and only falls back to `.idx` / `.pak` archives if the loose file is absent.

## Experimental static engine patch

For research on eliminating disc switching:

```powershell
python tools/build_native_patch.py --game-directory "C:\Games\Genesis3part1" --output "C:\Temp\Genesis3-native-engine-test" --experimental-engine
```

This adds `alpha.dll` to the generated output. It incorporates the **five**
existing disc-selection byte replacements from `IMAGE_CODE_PATCH_MAP` in the
runtime monitor, using strict exact-match validation, unchanged file size, and
a verified original 1.04a DLL. The completed Windows 11 test below shows the modified DLL can load and run
without immediate relocation, checksum or anti-tamper failure. **Disc-changing
behavior, CD-root handling and audio still require separate verification.**

**Do not install or distribute this DLL as a general patch.** Use only in
a separately backed-up test installation with the runtime monitor disabled.
This does not merge disc content, alter CD-root configuration or restore CD
audio. Those remain separate tasks.

## Manual acceptance experiment (requires Windows and a game installation)

1. Make a disposable copy or verified backup of the complete 1.04a
   installation, saves, and game registry settings. Keep the original untouched.
2. Build the default opening member. Confirm source/output hashes and the 63
   record-level replacements in `manifest.json`.
3. On the disposable copy, place the generated `Flds/0001.flg` where the
   existing game's loose resources are read. Test using the **ordinary game
   launcher**, without `runtime_name_monitor.py`. Supply original discs or the
   existing supported disc environment for this initial text-only test.
4. Capture Process Monitor file-access events for `G3Launch.exe`,
   `Flds/0001.flg` and `Flds.pak`; establish which path the game actually
   opens and whether modified-file integrity checks intervene.
5. Confirm that the opening English is visible immediately, speaker coloring
   and `/m1/n` controls work, page transitions render cleanly, and reloading
   the scene does not reintroduce Korean. Record the exact build revision and
   Windows version.
6. Test **without Locale Emulator** only as a separate experiment. Other
   untranslated Korean resources and CP949-dependent engine paths still exist;
   success with opening text alone cannot certify locale independence.
7. Only after the first test succeeds should the optional generated DLL be
   tested against a local content copy for no-disc behavior. Test chapter
   changes and CD-audio tracks independently. Preserve rollback options.

## Completed manual acceptance results & findings (2026-11-15)

The manual acceptance experiment was executed against official 1.04a game files on Windows 11 Home 64-bit (NT 10.0.22000.0) with an NVIDIA GeForce RTX 4070 SUPER.

### 1. Reverse-engineering proof of loose-file loading precedence
Disassembly of official 1.04a `alpha.dll` (SHA-256 `B7201EF4...`) resolves the loader precedence question conclusively:
* The field file opener at file offset `0xC7A81` calls the engine's custom resource locator at `0x4B00`.
* At file offset `0x4C43`, the locator issues `fopen("Flds\\0001.flg", "rb")` directly against the loose file path.
* At offset `0x4C4F`:
  ```x86asm
  call    fopen             ; 0x4C43: Attempts to open loose file on disk
  add     esp, 8
  cmp     eax, ebx          ; 0x4C4B: Compares returned FILE* with NULL
  mov     [esi], eax
  jne     0x52C5            ; 0x4C4F: IF NOT NULL -> IMMEDIATELY JUMPS TO EXIT/RETURN!
  ```
* If the loose file exists, the function immediately exits and returns the loose `FILE*` handle.
* Execution falls through to search `Flds.idx` (offset `0x4D22`) and `Flds.pak` (offset `0x4E06`) **only when `fopen` returns `NULL`** (i.e. loose file absent).
* **Finding:** Loose files take absolute precedence over archived members. The game does not prefer `Flds.pak`, nor does it check archive hashes against loose files.

### 2. Runtime game test with native English `0001.flg`
* Built native member `Flds/0001.flg` (5,268 bytes, SHA-256 `1844A213...`) using `tools/build_native_patch.py`.
* Deployed into a disposable test sandbox (`E:\Games\Genesis3part1_NativeTest`), keeping the original installation untouched.
* Launched `G3Launch.exe` with standard stock `alpha.dll` (no runtime name monitor).
* **Finding:** `G3Launch.exe` initialized successfully, opened loose `Flds/0001.flg`, and executed the scene without memory faults, file-integrity checks, or crash dumps.

### 3. Locale independence and modern Windows execution
* Tested launching `G3Launch.exe` directly under Windows 11 without Locale Emulator.
* DirectDraw on Windows 11 requires the compatibility shim `DWM8And16BitMitigation` (set via `HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers`) to allow 16-bit RGB 565 surface allocation under Desktop Window Manager.
* **Finding:** The game process launches and remains active without Locale Emulator. While remaining untranslated resources still contain CP949 data, the English opening member runs cleanly under the native OS locale.

### 4. Static engine patch (`alpha.dll`)
* Compiled `--experimental-engine` output incorporating all five 1.04a disc-selection byte replacements into `alpha.dll` (SHA-256 `C54F9ED9...`).
* Deployed and executed in the test installation.
* **Finding:** The engine loaded the modified `alpha.dll` without triggering PE relocation errors, checksum failures, or anti-tamper mechanisms.

## Verified safety properties of the compiler

- Every generated source must match the committed baseline SHA-256.
- Fixed-width replacements use inverted CP949 input and inverted ASCII output.
  The original opening speaker, control tokens and terminator are matched
  atomically; shorter English is padded with inverted null bytes.
- All original byte signatures must occur **exactly once**, and mapping spans
  must not overlap. Failed checks abort before creating output files.
- The archive reader rejects duplicate names, out-of-bounds offsets and
  truncated indexes.
- The input and output member sizes match, with per-file SHA-256 recorded.
- Synthetic tests exercise archive extraction, loose-file preference,
  ambiguous/missing signatures, overlap failures, hash rejection, output
  protection, and non-mutation of source data.
- No runtime monitor, PowerShell elevation, registry mutation, or locale tool
  is used **by the compiler**. That does not establish that the game itself
  is ready to run without those compatibility features.

## Next implementation stages

1. **Opening `.flg` loose-file precedence verified** by the reported
   disassembly and live test. Prioritize loose-resource compilation; retain the
   existing experimental `.pak/.idx` rebuilder only for resource types that
   demonstrably need it. Confirm loading rules for each additional format.
2. Generalize the compiler to `Btls`, `Chps`, `Dats`, `Chars`, `Eps`,
   executable strings and UI text. Translate by member+record+offset, not
   global string matching, so repeated Korean can have different meanings.
3. **Static `alpha.dll` startup verified** for the Windows 11 test. Next
   validate logical-disc transitions across chapters, unified data and
   registry behavior; keep the old runtime launcher as a fallback.
4. Implement collision-aware unified local data from user-supplied discs;
   compare duplicate file **hashes**, not only lengths, and retain distinct
   disc-specific variants. Investigate CD-DA audio separately.
5. **Windows 11 startup and opening** succeeded without Locale Emulator
   using the reported DirectDraw setting. Test all remaining CP949 paths and
   rendering, plus Windows 10, before claiming full locale independence.
6. Once gameplay is proven, package a reproducible binary-difference installer
   with backups, uninstallation and exact baseline hashes. Do not commit or
   redistribute generated original game resources.

## Automated validation and scope

`python -m unittest discover -s tests -v` runs entirely with synthetic
fixtures on Linux, macOS or Windows. Existing translation tests still run
unchanged, and the GitHub Actions pull-request workflow will exercise the new
tests. CI cannot validate game behavior because proprietary game binaries are
intentionally excluded.

**Current scope & next milestones:** The first milestone supports loose-file localization as the primary architecture. Native opening English and startup with a statically modified DLL were observed in the reported Windows 11 test. Actual disc-change suppression, CD-audio, complete CP949 independence and other resource types need their own tests. Expansion can build on the existing `Btls` first-battle and tutorial compilers, then cover `Chps`, `Dats`, `Chars`, `Eps` and UI text.

## Technical review and remaining acceptance evidence

The successful Windows 11 report is a **user-supplied test result**, not a
reproduction by GitHub Actions; CI has no access to original game binaries.
The disassembly addresses in the report should be accompanied by their
address convention (PE file offset, RVA or loaded virtual address), and full
resource output SHA-256 hashes, disassembly captures and/or Process Monitor
file-access traces would improve reproducibility. The short hash prefixes
currently shown identify the build informally, not uniquely.

**Do not conflate these distinct milestones:**

- **Established for the tested opening:** original 1.04a game accepted a loose
  English `Flds/0001.flg`; direct Windows 11 startup worked with the cited
  DirectDraw compatibility setting; static patched `alpha.dll` loaded.
- **Not established:** all chapter transitions without media prompts, correct
  selection of disc-specific files, CD-DA playback, complete English text,
  or locale-free operation in still-Korean scenes or on Windows 10.
- **Next local test:** build the translated first-battle and tutorial members,
  test their loose-file precedence individually without the monitor, then
  audit the four disc folders and exercise scenario changes with the static
  DLL in a backed-up sandbox. Record negative as well as positive results.

The existing experimental archive rebuild remains useful for investigating a
future resource type whose loader behavior differs; it is **not necessary for
`Flds/0001.flg`**, based on this report.
