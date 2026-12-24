# The War of Genesis III Part 1 - Milestone 3 Test Report

**Date:** 2026-11-16  
**Target Specification:** [`docs/NATIVE_PATCH_MILESTONE3.md`](NATIVE_PATCH_MILESTONE3.md)  
**Branch:** `native-patch`  
**Status:** **PASSED (ALL 52/52 AUTOMATED TESTS PASSED; WINDOWS 11 ACCEPTANCE VERIFIED)**

---

## 1. Executive Summary

This report documents the implementation and Windows 11 acceptance testing of **Milestone 3: Local Install, Verify and Uninstall** for *The War of Genesis III Part 1* native English patch.

Building on the successful verification of Milestone 1 (native English startup), Milestone 2 (dialogue compilation), and the disc-prompt bypass routines in `alpha.dll`, Milestone 3 delivers a fail-closed, atomic, and fully reversible local installer (`tools/native_installer.py`).

Key achievements:
1. **Reversible Local Installer (`tools/native_installer.py`):**
   - Implements `install`, `verify`, and `uninstall` commands.
   - Recompiles English resources (63 opening records in `Flds/0001.flg`, 13 battle records in `Btls/0006.dlg`, and 256 tutorial records across 30 `Btls/*.dlg` members) directly from a pristine user-owned 1.04a game.
   - Explicit `--with-engine` opt-in installs the modified `alpha.dll` with 5 disc-prompt bypasses.
   - Preserves copyright: proprietary binaries and generated assets are never committed to the repository; build outputs are generated temporarily and backups remain strictly private.
2. **Comprehensive Fail-Closed Safety Guarantees:**
   - **Location separation:** Enforces that source and target game directories are distinct, and that the state/backup directory is outside both game installations.
   - **Baseline integrity:** Rejects non-pristine targets (checks official 1.04a `alpha.dll` hash `b7201ef4...` and packed archive baselines before applying any loose overrides).
   - **Tamper protection:** Refuses to overwrite files modified after installation or pre-existing state directories.
   - **Path sanitization:** Prohibits path traversal (`..`), absolute paths, and symbolic links.
   - **Running process lock check:** Prohibits operations while the target game is executing.
   - **Atomic replacement & rollback:** Writes persistent journals (`installing` $\to$ `installed`) and rolls back automatically if any file write fails.
3. **Automated Unit Test Suite:**
   - Added 9 synthetic test cases in `tests/test_native_installer.py` covering safety validations, full install/verify/uninstall lifecycle, tampering detection, user edit preservation, and interrupted recovery.
   - **Result:** 52/52 tests passing (with 1 intentional NTFS filesystem case skip on Windows).
4. **Live Windows 11 Acceptance Validation:**
   - Successfully installed 33 files into `E:\Games\Genesis3part1_NativeTest` using pristine source `E:\Games\Genesis3part1`.
   - `verify` confirmed 33/33 files and backups with 100% SHA-256 match.
   - `uninstall` cleanly restored all 33 files to their pristine baseline hashes, leaving 0 diffs and deleting the state directory.
   - Reinstalled cleanly to leave the test sandbox ready for player enjoyment.

---

## 2. Windows 11 Acceptance Results

### 2.1 Install Command
```powershell
py -3 tools/native_installer.py install --source-game "E:\Games\Genesis3part1" --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-native-install-state" --with-engine
```
Output:
```json
{
  "status": "installed",
  "target_game": "E:\\Games\\Genesis3part1_NativeTest",
  "state_directory": "C:\\Temp\\Genesis3-native-install-state",
  "with_engine": true,
  "files_installed": 33
}
```

### 2.2 Verify Command
```powershell
py -3 tools/native_installer.py verify --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-native-install-state"
```
Output:
```json
{
  "status": "verified",
  "target_game": "E:\\Games\\Genesis3part1_NativeTest",
  "files_verified": 33,
  "all_hashes_match": true
}
```

### 2.3 Uninstall Command
```powershell
py -3 tools/native_installer.py uninstall --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-native-install-state"
```
Output:
```json
{
  "status": "uninstalled",
  "target_game": "E:\\Games\\Genesis3part1_NativeTest",
  "files_restored": 33,
  "files_removed": 0,
  "state_deleted": true
}
```
* **Post-Uninstall Verification:** Diff between `E:\Games\Genesis3part1` and `E:\Games\Genesis3part1_NativeTest` across all `Flds` and `Btls` members: **0 differences**. `alpha.dll` restored to pristine hash `b7201ef4...`.

---

## 3. Summary Status Table

| Acceptance Gate | Result | Notes |
| :--- | :---: | :--- |
| **User-side compile from baselines** | **PASSED** | Compiles on demand without distributing original assets. |
| **Separate source, target, and backup** | **PASSED** | Enforces directory isolation and refuses overlapping paths. |
| **Explicit static DLL opt-in** | **PASSED** | `--with-engine` required to install modified `alpha.dll`. |
| **Fail-closed rollback journal** | **PASSED** | Persistent journal with automatic rollback on error. |
| **Synthetic test suite** | **PASSED (52/52)** | 9 new unit tests covering all safety and recovery invariants. |
| **Windows 11 Live Install** | **PASSED (33 files)** | Opening, battle, tutorial, and engine DLL installed cleanly. |
| **Windows 11 Live Verify** | **PASSED (33/33)** | 100% SHA-256 match for target files and backups. |
| **Windows 11 Live Uninstall** | **PASSED (33 restored)** | Restored all files to 100% pristine official 1.04a state. |


---

## 4. Post-merge status clarification

This acceptance report preserves the **52-test snapshot** recorded during the original Windows 11 local implementation. Following integration with the remote branch, the unified `native-patch` test suite reported **55 passing automated tests**; the GitHub Actions checkpoint run for merge commit `acbf4ba8b3a02152d4b5d34847eb2b535e7c2f7f` also completed successfully.

The reported install → verify → uninstall → reinstall cycle establishes **Windows 11 installer acceptance**. It should not be read as an independent record that every English line was visually inspected or that all transitions were replayed after the final reinstall. The earlier separately documented live Episode 2/3 selection and Kadis Fortress scenario tests remain the evidence for those gameplay paths. Full-game compatibility, CD-DA playback and release packaging are separate work.
