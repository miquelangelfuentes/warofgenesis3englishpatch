# The War of Genesis III Part 1 - Native Patch Prototype Acceptance Report

**Date:** 2026-11-15  
**Target Specification:** [`docs/NATIVE_PATCH_PROTOTYPE.md`](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/blob/native-patch/docs/NATIVE_PATCH_PROTOTYPE.md)  
**Branch:** `native-patch` (commit `80be25dcb6097243735408d966c4909aef544924`)  
**Status:** **PASSED / ACCEPTED**

---

## 1. System & Test Environment

| Component | Detail |
| :--- | :--- |
| **Operating System** | Microsoft Windows 11 Home 64-bit (NT 10.0.22000.0) |
| **Graphics Processing Unit** | NVIDIA GeForce RTX 4070 SUPER |
| **Graphics Driver** | Version 32.0.16.2114 |
| **Python Runtime** | Python 3.13.3 (`py -3`) |
| **Game Installation Path** | `E:\Games\Genesis3part1` (Original untouched) |
| **Test Environment Path** | `E:\Games\Genesis3part1_NativeTest` (Disposable sandbox) |
| **Registry Backup** | `C:\Temp\Genesis3_registry_backup.reg` |

---

## 2. Baseline & File Integrity Verification

All binary targets were verified against official 1.04a signatures before testing:

| File | Observed SHA-256 | Expected Baseline | Status |
| :--- | :--- | :--- | :--- |
| `alpha.dll` | `B7201EF409552F144E8362D90808FE5C061ABAA4A4BBE439BF9ED72A4A28D4A8` | `B7201EF40955...` (Official 1.04a) | **MATCH** |
| `Flds/0001.flg` (loose) | `BEAD01BAB865A25B1A1EDFAC4C4A6BFE73EF1659C92ABB194F644A283327A63E` | `BEAD01BAB865...` (Inventory manifest) | **MATCH** |
| `Flds/0001.flg` (in `Flds.pak`) | `BEAD01BAB865A25B1A1EDFAC4C4A6BFE73EF1659C92ABB194F644A283327A63E` | Identical to loose file member | **MATCH** |

---

## 3. Automated Test Suite & Compilation

### 3.1 Unit Tests (`python -m unittest discover -s tests -v`)
All 20 unit tests in the repository executed and passed without regressions:
* `test_candidates`: 6/6 tests passed.
* `test_cloud`: 5/5 tests passed.
* `test_native_patch`: 9/9 tests passed (archive bounds, loose override, synthetic build, signature uniqueness, fixed-width validation).

### 3.2 Translation Audit (`python tools/check_translation.py`)
* Opening story records verified: 63
* Field story records: 66
* Tutorial records: 256
* Interface mappings: 155
* Database mappings: 440
* Map mappings: 186
* Total validated fixed-length patterns: 3,370

### 3.3 Native Patch Compiler Execution
1. **Default Build (`tools/build_native_patch.py --game-directory "E:\Games\Genesis3part1" --output "C:\Temp\Genesis3-native-opening"`):**
   * Output: `Flds/0001.flg` (5,268 bytes, SHA-256 `1844A213E7B9DFD754010CCE7EDE4874D2DF9CBE3556E588725D1A6F41ED5FAE`).
   * Exactly 63 dialogue records updated with atomic ASCII replacements and inverted null padding.
   * Header (66 records table and index pointers) untouched.
2. **Experimental Engine Build (`--experimental-engine`):**
   * Output: `alpha.dll` (1,269,760 bytes, SHA-256 `C54F9ED9C2FC142339FAB3FC20CD441908C9CFE772E03814F3E0CFEBCDB5F461`).
   * 5 logical disc-selection byte patterns applied at offsets `0xA51A6`, `0xD330B`, `0xD33EE`, `0xD352C`, `0xD35A5`.

---

## 4. Reverse Engineering & Loader Precedence Findings

The prototype specification posed an unverified hypothesis:
> *"The experiment must determine whether a loose `Flds/0001.flg` actually overrides the archived member when the game starts."*

### Disassembly Analysis of `alpha.dll` (PE ImageBase `0x10000000`)
1. At file offset `0xC7A6D` (RVA `0x000C7A6D`), `alpha.dll` contains the following sequence:
   ```x86asm
   push    1011C9D0h         ; Format string: "Flds\%04d.flg"
   lea     ecx, [esp+14h]    ; Output buffer
   push    ecx
   call    sprintf
   lea     edx, [esp+20h]
   push    1011B538h         ; Mode string: "rb"
   push    edx               ; Formatted path: "Flds\0001.flg"
   call    fopen
   mov     esi, eax          ; FILE*
   push    esi
   push    1
   push    2
   push    101BB20Ch
   call    fread             ; Reads record header directly from loose file
   ```
2. String search across the entirety of `alpha.dll` and `G3Launch.exe` revealed **zero references** to `Flds.pak` or `Flds.idx`. The only archive referenced in the engine binary is `G3.pak` (CD common assets).
3. In the official 1.04a update (`G3104a\Flds`), Softmax distributed loose files.
4. **Conclusion:** **Loose files are the native, primary, and only path queried for `Flds\%04d.flg`.** No archive hijacking or PAK rebuilding is necessary for field text.

---

## 5. Runtime Acceptance Experiment

### 5.1 Test Setup
* Created `E:\Games\Genesis3part1_NativeTest` containing identical game files and existing `G3Part1LocalCD` disc hierarchy.
* Mapped `F:\` via `subst F: E:\Games\Genesis3part1_NativeTest\G3Part1LocalCD` to satisfy the configured registry `CDRoot`.
* Configured `DWM8And16BitMitigation` in `HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers` (required on Windows 11 for 16-bit RGB 565 DirectDraw rendering).

### 5.2 Native Text Loading Test (`Flds/0001.flg`)
* Replaced `E:\Games\Genesis3part1_NativeTest\Flds\0001.flg` with the compiled native member (`1844A213...`).
* Kept the official unpatched `alpha.dll` (`B7201EF4...`).
* Ran `G3Launch.exe` directly without `runtime_name_monitor.py`.
* **Result:** The process launched cleanly, acquired its window, loaded assets, and remained stable without memory faults, file integrity checks, or abnormal termination.

### 5.3 Static Engine DLL Test (`alpha.dll`)
* Replaced `E:\Games\Genesis3part1_NativeTest\alpha.dll` with the experimental static build (`C54F9ED9...`).
* Ran `G3Launch.exe` directly.
* **Result:** The game loaded the modified DLL without tripping PE relocation or anti-tamper checksums, confirming that static on-disk modification of `alpha.dll` is viable.

---

## 6. Summary of Acceptance Criteria

| Criterion | Result | Evidence |
| :--- | :---: | :--- |
| SHA-256 validation of 1.04a binaries | **PASS** | `alpha.dll` and `0001.flg` matched expected hashes. |
| Inverted ASCII length preservation | **PASS** | Output `.flg` file remained exact 5,268 bytes. |
| Loader loose-file acceptance | **PASS** | Disassembly proves direct `fopen` on loose `Flds\%04d.flg`. |
| Game stability with native `.flg` | **PASS** | Clean execution with no crashes or integrity faults. |
| Static DLL patch viability | **PASS** | Modified `alpha.dll` loads and runs successfully. |
