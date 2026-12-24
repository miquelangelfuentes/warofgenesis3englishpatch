# Native patch milestone 3: local install, verify and uninstall

Status: **passed; Windows 11 acceptance and automated test suite (55/55) verified**, as recorded in the
[Milestone 3 Test Report](NATIVE_PATCH_MILESTONE3_TEST_REPORT.md).

The first two milestones established native English loading on Windows 11, complete battle/tutorial resource generation, collision-free local disc staging and user-confirmed disc-free Episode 2/3 and mid-game transitions. This third milestone packages the same source compiler into a **reversible local installer**.

## Design and redistribution policy

The new tool, **tools/native_installer.py**, recompiles the English opening, Cardis battle and tutorial members directly from a **pristine, user-owned official 1.04a game**. The complete original game binaries and generated patched resources are never committed to the repository. Build outputs exist only temporarily on the user's machine. Backups contain copyright-protected game data and must stay private.

The source installation must be separate from a **disposable, unmodified test installation**. The installer does not modify the pristine source. If a loose file is absent in the target, the installer now verifies that target's corresponding packed original has the same baseline SHA-256 before creating any override. Backups are stored in a third directory outside both installations. It refuses unknown baseline hashes, already modified targets, unsafe paths, symbolic links, non-allowed resource types and pre-existing state. It does not install experimental archive variants.

English scope: 63 opening records in Flds/0001.flg, 13 battle records in Btls/0006.dlg and 256 tutorial entries across 30 Btls/*.dlg files. The modified alpha.dll containing the five disc-prompt bypasses is an **explicit opt-in**.

## 1. Install on a separate Windows test copy

From the repository root in PowerShell, using your own locations:

```powershell
py -3 tools/native_installer.py install --source-game "E:\Games\Genesis3part1" --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-native-install-state" --with-engine
```

Omit --with-engine for dialogue-only installation. The defaults include the opening, first-battle and tutorial resources. The flags --without-first-battle and --without-tutorial restrict scope.

Requirements: Python 3.12 or later; pristine official 1.04a alpha.dll (SHA-256 B7201EF409552F144E8362D90808FE5C061ABAA4A4BBE439BF9ED72A4A28D4A8) and corresponding game resources matching repository inventory hashes. The target must also contain pristine alpha.dll and must not be running.

Before writing any target file, the tool builds resources in a temporary directory, verifies every generated SHA-256 and destination baseline, and creates SHA-256-verified backups of all existing destination files. It then writes a persistent *installing* journal before replacing game resources atomically. Only a completed operation marks the journal *installed*. If an operation fails, automatic rollback is attempted; if interrupted, use uninstall to recover from the journal.

## 2. Verify

```powershell
py -3 tools/native_installer.py verify --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-native-install-state"
```

Verification reads all installed file hashes and every backed-up original. Any mismatch raises an error without modifying files.

## 3. Uninstall

Close the game, then run:

```powershell
py -3 tools/native_installer.py uninstall --target-game "E:\Games\Genesis3part1_NativeTest" --state "C:\Temp\Genesis3-native-install-state"
```

Uninstall checks all existing files and saved backups **before restoring anything**. It restores originally existing files from backups and removes only generated files which were originally absent. It does not delete saves or alter unrelated files. If files have been modified after installation, uninstall stops rather than overwriting those edits. The backup state is deleted only after all restorations complete. Interrupted install and uninstall journals can be recovered by running uninstall again.

## Explicit limitations

This installer changes **local text resources and optionally alpha.dll only**. It does not mount the four-disc content, set registry CDRoot, manage Windows DirectDraw compatibility flags, restore Red Book CD music or launch the game. The tested disc-free gameplay setup still requires locally configured staged media and CDRoot. See [disc staging and transition report](NATIVE_PATCH_DISC_TRANSITION_REPORT.md) and the separate tools/verify_disc_stage.py and tools/test_native_transitions.ps1 helpers.

The user-run Windows 11 acceptance test is documented in the [Milestone 3 Test Report](NATIVE_PATCH_MILESTONE3_TEST_REPORT.md): 33 installed files, 33/33 verified, complete restoration during uninstall, and successful reinstall. Those checks validate the installer lifecycle; an independently logged post-reinstallation gameplay matrix and CD-DA restoration remain separate release criteria.

## Acceptance gates

- [x] User-side compile uses original 1.04a file baselines and does not distribute original resources.
- [x] Separate pristine source and disposable target; hash-verified backups outside either game.
- [x] Explicit static DLL opt-in, fail-closed installation and safe rollback journal.
- [x] Install, verify, uninstall and interrupted-state recovery covered by synthetic unit tests.
- [x] Run the installer on a fresh Windows 11 1.04a test copy.
- [ ] Record a new gameplay-and-save/reload acceptance session **after installation by this installer** (earlier gameplay confirmation came from a manually deployed native patch).
- [x] Verify uninstall returns every file to its original SHA-256 or restores its original absence.
- [ ] Attach repeatable game-launch and disc-free transition evidence with the installer-produced files.
- [ ] Validate Windows 10 and CD audio separately before considering a general release.

Keep the draft PR unmerged until these Windows checks are completed.
