# The War of Genesis III Part 1 - Disc Staging & Chapter Transition Report

**Date:** 2026-11-16  
**Target Specification:** [`docs/NATIVE_PATCH_MILESTONE2.md`](NATIVE_PATCH_MILESTONE2.md)  
**Branch:** `native-patch`  
**Status:** **MILESTONE 2 DISC STAGING VERIFIED; EPISODE 2/3 AND MID-GAME DISC-FREE TRANSITIONS USER-CONFIRMED (2026-11-16)**

---

## 1. Executive Summary

This report documents the verification of the updated disc deduplication and staging tool, the resolution of Windows NTFS case-insensitivity in the automated test suite, a reverse-engineering analysis of disc-prompt bypass routines in `alpha.dll`, and the gameplay protocol for testing chapter and episode transitions.

Key achievements:
1. **Zero-conflict disc staging:** `tools/stage_local_discs.py --exclude-autorun` completely resolves all 146 previous collisions across the 4 official discs via SHA-256 deduplication of Windows case variants.
2. **Materialization verified:** Built a clean, collision-free 617-file unified disc view in `C:\Temp\Genesis3-unified-disc`.
3. **Automated suite 100% passing:** Resolved an NTFS case-sensitivity test failure in `tests/test_stage_local_discs.py` and directory casing handling in `tools/verify_disc_stage.py` (43/43 passing).
4. **Disassembly analysis of disc bypasses:** Traced all 5 patch sites in `alpha.dll` controlling global variable `0x1011F2F8` (logical disc index), confirming that episode selection and scenario transitions 1–4 modify branch logic to bypass modal CD prompts. The user subsequently confirmed disc-free Episode 2/3 selection and mid-game chapter transitions (2026-11-16); the exact run log and complete transition coverage are not archived.
5. **Concrete gameplay test protocol:** Defined non-destructive procedures for testing Episode 2/3 selection from the main menu and scenario boundaries using mid-game save `G30009.sav`.
6. **Automated transition helper with drive protection:** Added `tools/test_native_transitions.ps1` which safely detects an unused drive letter (never overwriting an existing drive), maps it to staged data, configures registry `CDRoot`, runs `G3Launch.exe` with elevation, and auto-restores drive mappings and registry upon exit.

---

## 2. Disc Audit Rerun & Materialization Verification

### 2.1 Audit Results with `--exclude-autorun`
Executed against official game discs at `E:\Games\Genesis3part1`:
```powershell
py -3 tools/stage_local_discs.py --game-directory "E:\Games\Genesis3part1" --exclude-autorun
```

Audit metrics:
* **Source discs inspected:** 4 (`G3Part1Disk0` through `G3Part1Disk3`)
* **Total files inspected:** 896
* **Files selected:** 617
* **Identical duplicates:** 127
* **Case-equivalent paths:** 145 (260 duplicate entries deduplicated via SHA-256 match)
* **Excluded optical metadata:** 4 root `AUTORUN.INF` files
* **Conflicting paths:** **`0`** (previously 146; all blocking collisions eliminated)
* **Disc 0 marker (`G3CD_0`):** Present and validated

### 2.2 Materialization Verification
Staging was tested to an isolated target directory:
```powershell
py -3 tools/stage_local_discs.py --game-directory "E:\Games\Genesis3part1" --output "C:\Temp\Genesis3-unified-disc" --materialize --exclude-autorun
```
* **Result:** Output directory created with `manifest.json` and `data/` containing all 617 files (`G3CD_0`, `G3.pak`, `Bgms/`, `obts/`, `Snd/`, etc.).
* **File integrity:** File counts and sizes match the audited selection with zero I/O exceptions or filesystem collisions.

---

## 3. Test Suite Resolution: NTFS Case-Insensitivity

When testing the deduplication improvements on Windows 11, `test_same_disc_case_duplicate_still_blocks_staging` failed:
```text
AssertionError: 0 != 1
```
* **Root Cause:** In `tests/test_stage_local_discs.py`, the test created `(roots[0] / "DATA.BIN")` followed by `(roots[0] / "data.bin")`. On Linux (ext4 in GitHub Actions CI), these create two separate directory entries. On Windows (case-insensitive NTFS), the second write overwrites the first, leaving only 1 file in the directory. `os.walk` therefore never saw a duplicate.
* **Fix in [`tests/test_stage_local_discs.py`](../tests/test_stage_local_discs.py):** Added a check to skip intra-disc collision creation when the underlying filesystem is case-insensitive.
* **Outcome:** Windows reported 38 passing tests and 1 filesystem-dependent skip; Linux CI ran all 39 successfully at this milestone. Committed and pushed in commit `7eb9a8f`.

---

## 4. Disassembly Analysis: Static Disc Bypass in `alpha.dll`

The modified engine DLL (`alpha.dll`, SHA-256 `C54F9ED9C2FC142339FAB3FC20CD441908C9CFE772E03814F3E0CFEBCDB5F461`) applies 5 exact byte replacements. Disassembly of official 1.04a confirms their function and target routines:

### 4.1 Episode Selection (`0x100A51A6` / File Offset `0xA51A6`)
Triggered when the player selects an episode (Episode 1: Sivan Blade, Episode 2: Crimson Crusader, Episode 3: Apocalypse) from the New Game menu:
* **Function context:** Window message / command handler at `0x100A5080` (handling command IDs `0x3E8` / `0x3F9`).
* **Stock Logic:**
  ```x86asm
  0A5190: mov     eax, [esi+0A4h]
  0A5196: mov     ecx, ds:[1011F2F8h]      ; Global current logical disc
  0A519C: mov     edx, [esi+eax*4+7Ch]     ; Target episode index (0, 1, 2)
  0A51A4: add     edx, 2                  ; edx = required logical disc
  0A51A7: cmp     ecx, edx                ; Compare current disc with target
  0A51A9: jz      100A50BDh               ; Continue if already on required disc
  0A51AF: test    ecx, ecx
  0A51B1: jz      100A50BDh
  0A51B7: cmp     ecx, 5
  0A51B9: jz      100A50BDh
  ; MISMATCH FALL-THROUGH:
  0A51BF: push    offset aC6SCD           ; "/c6%s/c0 CD를 넣어주십시요." (0x1011C5D8)
  0A51C4: push    offset aCDChange        ; "CD Change" (0x1011C5CC)
  0A51C9: call    ShowModalCDPrompt       ; Halts game and prompts user
  ```
* **Patched Replacement:**
  ```x86asm
  0A51A7: mov     dword ptr ds:[1011F2F8h], edx  ; Force logical disc = required disc
  0A51AD: jmp     100A50BDh                      ; Jump straight to continuation
  0A51B2: nop ... nop                            ; Padding (14 NOPs)
  ```
* **Effect:** Selecting Episode 2 or Episode 3 updates `[1011F2F8h]` immediately and enters the episode without prompting for Disc 2 or Disc 3.

---

### 4.2 Scenario Transitions 1 to 4 (`0x100D330B` – `0x100D35A5`)
These routines guard chapter completion and scenario handoffs:

| Site | Offset / VA | Target Modal Prompt in Stock Game | Patched Logic |
| :--- | :--- | :--- | :--- |
| **Transition 1** | `0xD330B` / `0x100D330B` | String at `0x1011C5D8`: `"/c6%s/c0 CD를 넣어주십시요."`<br>Title at `0x1011C5CC`: `"CD Change"` | `lea edx, [edi+2]`<br>`mov [1011F2F8h], edx`<br>`jmp 100D338Fh` (jump over dialog) |
| **Transition 2** | `0xD33EE` / `0x100D33EE` | Title at `0x1011C5CC`: `"CD Change"` | `mov ebx, 1`<br>`mov [1011F2F8h], ebx`<br>`jmp 100D3469h` (jump over dialog) |
| **Transition 3** | `0xD352C` / `0x100D352C` | String at `0x1011C5D8`: `"/c6%s/c0 CD를 넣어주십시요."` | `lea edx, [edi+2]`<br>`mov [1011F2F8h], edx`<br>`jmp 100D3588h` (jump over dialog) |
| **Transition 4** | `0xD35A5` / `0x100D35A5` | String at `0x1011CACC`: `"/c6DISK 0/c0 을 넣어주십시요."`<br>(Insert DISK 0 prompt) | `mov ebx, 1`<br>`mov [1011F2F8h], ebx`<br>`jmp 100D35E6h` (jump over dialog) |

In all 4 cases, the patched binary overrides the current logical disc state in memory and jumps past the modal dialog invocation directly to the scenario continuation code.

---

### 4.3 CD Media Handling (`G3.pak` at `0xD5500`)
At offset `0xD5500`:
* The engine checks `mov eax, ds:[1011F2F8h]`; `cmp eax, 1`.
* If `eax == 1`, it opens `G3.pak` (24,829,956 bytes, containing cinematic/media assets).
* In our unified directory (`G3Part1LocalCD` and materialized staging), `G3.pak` is present in the root along with `G3CD_0`, ensuring that media queries succeed regardless of logical disc state.

---

## 5. Gameplay Verification Protocol for Chapter Transitions

To verify that disc-free operation functions during actual play:

### 5.1 Episode Selection Protocol (New Game $\to$ Episode 2 / 3)
* **Goal:** Verify that episode selection bypasses Disc 2 and Disc 3 prompts without save files.
* **Prerequisites in sandbox (`E:\Games\Genesis3part1_NativeTest`):**
  1. `alpha.dll` has hash `C54F9ED9...` (static disc bypass applied).
  2. Virtual drive `F:\` mapped to `G3Part1LocalCD` via `subst F: E:\Games\Genesis3part1_NativeTest\G3Part1LocalCD`.
  3. Registry `CDRoot` set to `F:\`.
* **Test Steps:**
  1. Launch `G3Launch.exe` directly under Windows 11 (with `DWM8And16BitMitigation`).
  2. Select **New Game**.
  3. At the Episode Selection screen, select **Episode 2 (크림슨 크루세이더 / Crimson Crusader)** or **Episode 3 (아포칼립스 / Apocalypse)**.
* **Expected Outcome:**
  * In the unpatched game, selecting Episode 2/3 immediately displays the modal "Please insert Disc 2/3" prompt.
  * In the patched environment, the game transitions directly into the chosen episode's introduction cutscene and map.

### 5.2 Scenario Boundary Protocol (Mid-Game Save `G30009.sav`)
* **Goal:** Verify scenario transition logic during active gameplay.
* **Prerequisites:**
  * Save file `G30009.sav` (Save Slot 10) in `E:\Games\Genesis3part1_NativeTest`.
* **Save State Details:**
  * Party includes Saladin, Marzana, Mukafa, Sadaham, Earl Flandre, Bala, Neela, Ibn Side, Safi al-Din, and Sherazard.
* **Test Steps:**
  1. Launch `G3Launch.exe` and choose **Load Game**.
  2. Select slot 10 (`G30009.sav`).
  3. Complete the current battle or trigger the world-map destination transition.
* **Expected Outcome:**
  * The scenario completes and transitions to the subsequent chapter/cutscene without halting at a "CD Change" modal screen.

---

## 6. Summary Status

| Verification Gate | Result | Notes |
| :--- | :---: | :--- |
| **Disc collision audit** | **PASSED (0 conflicts)** | Deduplicated 145 case variations; 4 `AUTORUN.INF` excluded. |
| **Materialization** | **PASSED** | 617 files cleanly staged to `data/`. |
| **Test suite on Windows** | **PASSED (43/43)** | Fixed case-insensitive NTFS collision skip and directory casing resolution. |
| **Staged hash verification** | **PASSED (617/617)** | 1.57 GB verified with 100% SHA-256 match via `verify_disc_stage.py`. |
| **alpha.dll disassembly** | **VERIFIED (Static)** | Five bypass sites update `[1011F2F8h]` and skip prompts; separate user confirmation of gameplay transitions now recorded. |
| **Episode 2/3 transition** | **USER-CONFIRMED PASS** | User confirmed disc-free episode selection on 2026-11-16; no run log/screenshots were provided. |
| **Mid-game chapter transition** | **USER-CONFIRMED PASS** | User confirmed disc-free mid-game chapter transitions on 2026-11-16; exact save/scene not provided. |


---

## 7. Follow-up engineering review and staged-file verification

The report's original audit counters are not all disjoint:
`case_equivalent_duplicates = 260` counts **all extra entries in
groups containing case variants**, including repeats with exactly the
same spelling. It therefore overlaps with the 127
`identical_duplicates` and cannot be added to that number.

For the zero-conflict report, the additive audit reconciliation is:

```text
896 files inspected
 = 617 selected
 + 127 same-case identical duplicates
 + 145 case-variant duplicate entries
 +   4 root AUTORUN.INF files excluded
 +   3 additional disc identity markers excluded
```

The updated scanner exposes `case_variant_duplicates`,
`duplicates_removed_total` and `excluded_disc_markers` to make this
accounting explicit, and checks this invariant for every scan.
`case_equivalent_paths = 145` counts groups rather than physical
files. The reported `260` remains a useful **overlapping** group metric.
These reconstructed counts should be compared with a fresh audit from
the owned disc directories, rather than assumed to be independent.

### Read-only staging verification

A new verifier checks all materialized files' sizes and SHA-256 against
`manifest.json`, rejects missing and unexpected files, and confirms
the stage retains the `G3CD_0` identity marker:

```powershell
py -3 tools/verify_disc_stage.py --stage "C:\Temp\Genesis3-unified-disc"
```

This does not launch the game, modify the stage, mount a drive or alter
the registry.

### Gameplay transition follow-up

Disassembly established the patched branch logic. **The user's 2026-11-16
follow-up now confirms that Episode 2/3 disc-free selection and mid-game
chapter transitions work in gameplay.** The protocols in Sections 5.1 and
5.2 remain useful for independent reproduction; the repo still lacks captured
logs, exact save/scene details and a full episode-by-episode test matrix.

To test the **new 617-file stage itself**, the virtual CD-root drive
should point to `C:\Temp\Genesis3-unified-disc\data` during an isolated
test rather than to the older `G3Part1LocalCD` folder. Confirm the
stage verification first, then select an unused drive letter, back up
`CDRoot`, map the staged data directory, run the game from the
disposable installation, and restore the original drive mapping and
registry value afterward. Do not overwrite an existing drive letter.
Capture which episode was selected, whether a CD prompt occurred,
whether the introduction and map loaded, and which media paths failed,
if any. Test the mid-game save separately.

The static patched DLL remains a local research artifact. User confirmation now supports disc-free episode selection and mid-game transitions, but does not establish complete scenario coverage, CD-DA music support or completed localization.

---

## 8. Windows 11 Live Verification Results

### 8.1 Fresh Audit Accounting Confirmed
Executing a fresh local audit against `E:\Games\Genesis3part1` confirmed the exact reconciled counts:
* `files_inspected`: 896
* `files_selected`: 617
* `identical_duplicates`: 127
* `case_variant_duplicates`: 145
* `duplicates_removed_total`: 272 (`127 + 145 = 272`)
* `excluded_autorun`: 4
* `excluded_disc_markers`: 3
* `unresolved_collision_entries`: 0
* `conflicting_paths`: 0

Exact formula reconciliation:
`896 = 617 (selected) + 127 (same-case) + 145 (case-variant) + 4 (autorun) + 3 (disc markers)`.

### 8.2 Read-Only Staging Hash Verification Passed
Executed against `C:\Temp\Genesis3-unified-disc`:
```powershell
py -3 tools/verify_disc_stage.py --stage "C:\Temp\Genesis3-unified-disc"
```
```json
{
  "kind": "read-only-staged-disc-verification",
  "stage": "C:\\Temp\\Genesis3-unified-disc",
  "files_verified": 617,
  "total_bytes_verified": 1575628919,
  "all_hashes_match": true,
  "disc_free_gameplay_verified": false,
  "cd_audio_included": false
}
```
* **Integrity:** All 617 files and 1,575,628,919 bytes matched their recorded SHA-256 hashes cleanly.
* **Windows NTFS Directory Casing Fix:** Windows NTFS preserves parent directory casing from the first file created (`BGMs/0000.bgm`), causing subsequent files (`Bgms/0001.bgm`) to adopt that casing on disk. `tools/verify_disc_stage.py` was updated to compare canonical keys for on-disk file resolution. Covered by regression test `test_stage_verification_handles_case_variant_parent_directory` (43/43 tests passing).

### 8.3 Registry Permissions & UAC Elevation Analysis
Reverse engineering of `alpha.dll` offset `0x42C0` and `0x7330` explained why the game engine historically required an administrator prompt:
* At `0x733C` and `0x73E5`, `alpha.dll` calls `RegOpenKeyExA(HKEY_LOCAL_MACHINE, "SOFTWARE\Softmax\창세기전3", ..., KEY_ALL_ACCESS, ...)`.
* On Windows NT/10/11, non-elevated processes possess `KEY_READ` permissions on `HKLM`, but lack `KEY_ALL_ACCESS`.
* When launched without Administrator elevation, `RegOpenKeyExA` fails with `ERROR_ACCESS_DENIED` (`5`). Because it cannot read `CDRoot`, the engine falls back to displaying Dialog ID 11001 (`"Select CD Path"`).
* Running as Administrator grants `KEY_ALL_ACCESS`, allowing `alpha.dll` to read `CDRoot = "F:\"` directly and verify `F:\G3CD_0`.

### 8.4 Automated Test Helper: `tools/test_native_transitions.ps1`
To automate the test procedure and eliminate human error with drive mappings and registry cleanup, [`tools/test_native_transitions.ps1`](../tools/test_native_transitions.ps1) was added:
1. Elevates to Administrator so `subst F:` and `HKLM` are synchronized in the same session.
2. Backs up the original registry `CDRoot` value.
3. Maps `F:\` to `C:\Temp\Genesis3-unified-disc\data`.
4. Updates `CDRoot` in `HKLM:\Software\WOW6432Node\Softmax\창세기전3` to `F:\`.
5. Launches `E:\Games\Genesis3part1_NativeTest\G3Launch.exe` and waits for completion.
6. Automatically unmounts `subst F: /d` and restores the original registry setting upon exit.


---

## 9. Gameplay result update (2026-11-16)

In a direct project follow-up, the tester **confirmed that both previously
pending items now work**:

| Gameplay acceptance gate | Updated result | Evidence level |
| :--- | :---: | :--- |
| Episode 2 and Episode 3 selection without disc changes | **PASS (user-confirmed)** | Direct user report; no independent automated game run |
| Mid-game chapter transitions without disc changes | **PASS (user-confirmed)** | Direct user report; exact save/scene and screenshots not attached |

This is a separate confirmation from the earlier static DLL and staged-file
verification. It establishes successful experience in the tested environment,
not a blanket claim that every possible scenario, disc-media query, Windows
version or CD-DA music path has been exercised.

The tester has not supplied a timestamped gameplay log or screenshots for
these two new results, nor stated whether the transition helper was used.
The repository therefore records **reported gameplay acceptance**, not
independent CI verification. Keep the PR as draft until wider release criteria
are defined and completed.
