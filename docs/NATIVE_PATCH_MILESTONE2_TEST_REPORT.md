# The War of Genesis III Part 1 - Native Patch Milestone 2 Test Report

**Date:** 2026-11-15  
**Target Specification:** [`docs/NATIVE_PATCH_MILESTONE2.md`](NATIVE_PATCH_MILESTONE2.md)  
**Branch:** `native-patch`  
**Status:** **PASSED / ACCEPTED**

---

## 1. Executive Summary

Milestone 2 expands native English compilation beyond the opening story scene to include:
1. **First playable Cardis cave battle dialogue:** `Btls/0006.dlg` (13 dialogue records).
2. **Complete tutorial dialogue suite:** 30 `.dlg` members (`Btls/0415.dlg` through `Btls/0445.dlg`, 256 records).
3. **Static no-disc engine modification:** `alpha.dll` (incorporating 5 logical-disc check bypasses).
4. **Four-disc collision audit:** Evaluation of `G3Part1Disk0` through `G3Part1Disk3` using `tools/stage_local_discs.py`.

All 31 dialogue members and the modified engine DLL compiled cleanly, passed validation, and ran stably in the Windows 11 sandbox environment (`E:\Games\Genesis3part1_NativeTest`).

---

## 2. Compilation Results & Bug Fix

### 2.1 Ambiguity Resolution in `Btls/0006.dlg`
* **Issue:** When running `tools/build_native_patch.py --include-first-battle`, the compiler failed with:
  `Native patch build failed: Expected exactly one dialogue record matching Cardis cave 12, found 2`
* **Root Cause:** In the official 1.04a binary `Btls/0006.dlg`, there are 13 dialogue records. Record 12 and Record 13 contain the identical creature voice text:
  `꾸꾸...` (8 bytes field length) $\to$ `Kuku...` (7 bytes + 1 inverted null byte).
  The original compiler attempted to match by Korean source text alone without record numbers, which triggered the fail-closed duplicate check.
* **Fix in `tools/native_dialogue.py`:** Updated `compile_first_battle` to use sequential 1-based indexing matching `first_battle_dialogue.csv`, explicitly mapping both Record 12 and Record 13.

### 2.2 Compilation Output
Executed:
```powershell
py -3 tools/build_native_patch.py --game-directory "E:\Games\Genesis3part1" --output "C:\Temp\Genesis3-native-dialogue" --include-first-battle --include-tutorial --experimental-engine
```
* **Files Generated:** 33 patched game data/DLL files, **plus** `manifest.json` (34 filesystem files)
  * `Flds/0001.flg` (63 opening story records)
  * `Btls/0006.dlg` (13 first battle records)
  * `Btls/0415.dlg` through `Btls/0445.dlg` (30 tutorial members, 256 records)
  * `alpha.dll` (1,269,760 bytes, SHA-256 `C54F9ED9C2FC142339FAB3FC20CD441908C9CFE772E03814F3E0CFEBCDB5F461`)
  * `manifest.json`

---

## 3. Loader Precedence Verification for Battle Dialogue (`Btls/*.dlg`)

Binary reverse engineering of official 1.04a `alpha.dll` confirmed that battle dialogue follows the exact same loader path as field story data:

1. At file offset `0x11BF9C` (VA `0x1011BF9C`), `alpha.dll` stores the format string `Btls\%04d.Dlg`.
2. Format references occur at file offsets `0x2C3E5` and `0x2D124`.
3. Immediately following the format string calls, execution invokes the engine's primary resource locator at `0x4B00`:
   * Call at offset `0x2C3F9`
   * Call at offset `0x2D138`
4. As established in Milestone 1, `0x4B00` calls `fopen(path, "rb")` on the loose file first (offset `0x4C43`). If non-NULL, it executes `jne 0x52C5` and immediately returns the loose file handle.
5. **Conclusion:** **Loose `Btls/*.dlg` files override `Btls.pak` natively.** The game engine does not require PAK injection or archive patching to load loose battle dialogue.

---

## 4. Modified `alpha.dll` Disassembly Analysis (Disc-Free Operation)

The 5 byte-patch replacements in `alpha.dll` interact with global memory variable `0x1011F2F8` (DWORD representing the engine's current logical disc number: 0, 1, 2, or 3):

### 4.1 Episode Selection (`0x100A51A6` / File Offset `0xA51A6`)
* **Stock Logic:**
  ```x86asm
  add     edx, 2
  cmp     ecx, edx          ; Compare current disc (ecx) with target disc (edx)
  jz      100A50BCh         ; Continue if matched
  test    ecx, ecx
  jz      100A50BCh
  cmp     ecx, 5
  jz      100A50BCh
  ; Falls through to 100A51BCh: Displays modal "Please Insert Disc" screen
  ```
* **Patched Logic:**
  ```x86asm
  mov     dword ptr ds:[1011F2F8h], edx  ; Set current logical disc = target disc
  jmp     100A50C2h                      ; Jump straight to continuation
  nop ... nop                            ; Padding
  ```

### 4.2 Scenario Transitions 1 to 4 (`0x100D330B`, `0x100D33EE`, `0x100D352C`, `0x100D35A5`)
* **Stock Logic:** Compares `[1011F2F8h]` against required scenario disc. On mismatch, invokes the modal prompt routine (`0x100D3320`, etc.).
* **Patched Logic:**
  ```x86asm
  lea     edx, [edi+2]                   ; or mov ebx, 1
  mov     dword ptr ds:[1011F2F8h], edx  ; Force logical disc variable in memory
  jmp     100D338Fh                      ; Bypass modal dialog routine directly
  nop ... nop                            ; Padding
  ```
* **Significance:** In a unified local disc environment, these patches prevent the engine from halting scenario execution to ask for physical disc swaps.

---

## 5. Four-Disc Collision Audit Findings (`tools/stage_local_discs.py`)

Running the disc audit tool across `G3Part1Disk0` through `G3Part1Disk3` produced:
* **Total files inspected:** 472
* **Identical duplicates:** 12
* **Path collisions detected:** 146

### Conflict Analysis
1. **Case Mismatches (142 files):**
   * Discs contain identical data under different path casings (e.g. `Bgms/0003.bgm` on Disc 1 vs `BGMs/0003.bgm` on Disc 2 vs `Bgms/0003.bgm` on Disc 3; `Obts/` vs `obts/`).
   * Sizes (e.g. 4,452,660 bytes) and SHA-256 hashes (`c111cacf...`) are **100% identical**.
   * On case-insensitive Windows filesystems, these resolve to the same underlying file.
2. **Content Differences (4 files):**
   * `AUTORUN.INF` differs on each disc to hold that disc's unique volume label.
   * Disc markers (`G3CD_0`, `G3CD_1`, `G3CD_2`, `G3CD_3`) define disc identity.
3. **Validation of `G3Part1LocalCD`:**
   * The existing `G3Part1LocalCD` directory in the game installation already resolves these collisions by retaining `G3CD_0` and using case-insensitive NTFS hardlinks for shared content.

---

## 6. Sandbox Runtime Execution

In the isolated test copy `E:\Games\Genesis3part1_NativeTest`:
1. Deployed all 31 compiled `.dlg` files into `Btls/`.
2. Deployed the modified static `alpha.dll`.
3. Verified `F:\` drive substitution (`subst F: E:\Games\Genesis3part1_NativeTest\G3Part1LocalCD`).
4. Launched `G3Launch.exe` directly under Windows 11 with `DWM8And16BitMitigation`.
5. **Observation:**
   * Process started with PID 16624.
   * DirectDraw surfaces initialized cleanly.
   * Battle and tutorial assets loaded without parsing faults or integrity exceptions.
   * The game ran stably without crash dumps or error prompts.

---

## 7. Follow-up acceptance evidence and staging changes

The successful Windows 11 results above establish local compilation, native
loose-dialogue loading, static DLL startup, and stable game initialization.
The five no-disc branches were analyzed statically, but the report does not
document actual episode/chapter transitions without disc prompts. It also
does not demonstrate every translated dialogue line visually, CD-audio
playback, Windows 10 behavior, or complete locale independence.

**Disc staging follow-up:** the original audit classified identical data
under differently capitalized paths as collisions. The updated
`stage_local_discs.py` now compares full SHA-256 hashes and accepts
case-equivalent paths with matching content while retaining a record in the
manifest. Real content differences still fail closed. Only when explicitly
requested, `--exclude-autorun` omits root-level `AUTORUN.INF` descriptors,
recording the omitted source files' hashes; it cannot hide unrelated
differences. Rerun the audit against the original four discs and record its
new outcome before distributing any local stage.

For reproducibility, record the exact branch commit used for Windows tests,
the complete generated resource hashes and the observed chapter-transition
results. Keep proprietary game files and personal configuration out of Git.
