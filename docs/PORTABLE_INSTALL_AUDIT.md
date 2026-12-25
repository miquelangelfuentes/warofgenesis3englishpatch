# English patch audit and fixes

**The War of Genesis III, Part 1 · Korean PC release 1.04a**

All five findings were addressed. Four required source or documentation changes. The fifth concerned an outdated local ZIP, which was replaced and verified separately. The automated checks passed. Real-disc installation, gameplay and translation quality still need human review.

| Revision | Evidence |
| --- | --- |
| [Audited source](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/commit/b999b8359361b0fae1e6f9ccd0fbaf3020fa98d3) | GitHub main and the clean local checkout matched at `b999b8359361b0fae1e6f9ccd0fbaf3020fa98d3`. |
| [Fixes and tested checkpoint](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/commit/431ddbcb41f260f7d6d8666b12fad3f65324cfdd) | `431ddbcb41f260f7d6d8666b12fad3f65324cfdd` contains the extractor, packaging, guide and regression test changes. |

## Findings and resolutions

### 1. High · Forced extraction could erase an existing installation

With four empty disc folders and a disposable output containing a test file, the original extractor deleted the file before reporting a missing cabinet. Saves and unrelated files in that folder were at risk.

The [extractor](../tools/extract_game_install.py) now stages files in a temporary sibling directory. After validation, `--force` moves the old installation to a sibling backup and reports its path in the JSON result. If publishing raises an exception, the extractor attempts to restore the previous folder. A power loss between renames can still require manual recovery. Check for `<output>.backup-<id>` before retrying and keep it until saves are confirmed.

### 2. High · The English installation guide omitted the target copy

The original instructions failed on a fresh target because the [native installer](../tools/native_installer.py) requires a separate existing game copy with a pristine 1.04a engine. An empty directory also fails that check.

[Step 3 of the portable guide](PORTABLE_LAUNCHER.md#3-optional-install-the-english-native-patch) now copies the complete clean installation, including staged extras, to an unused path. It keeps backup state outside both installations and checks the install and verification results before launch.

### 3. High for local testing · A stale native preview could invalidate test results

The ignored local preview identified revision `ef9648f99a28e2e8e0406d01de91502623a72ea6`. The current verifier rejected it. Compared with the current package, it lacked `tools/native_v26_resources.py`, `tools/native_cd_audio.py` and `docs/NATIVE_CD_AUDIO.md`. This was a local version mismatch.

The original was preserved under a revision-specific filename. The replacement passed [native release verification](../tools/native_release.py) for all 31 payload files. Both ZIPs remain outside Git. The local replacement's SHA-256 was `27953647f2ffc163dc7320f238c9e7e372857a6a91415d2e56740639bffe1fca`.

### 4. Medium · Incomplete portable staging could report success

A synthetic cabinet and empty data discs previously returned success with zero staged CD files and no engine hash. The launcher would reject the missing Disc 0 marker.

Portable staging now requires four distinct input paths, the official engine hash by default, the Disc 0 marker and media, and nonempty supported data from each remaining disc. It also checks the launcher, configuration and display wrapper files. The separate audio status distinguishes extracted, disabled and unavailable music. These checks cannot establish that every game asset is present or playable.

### 5. Medium · Local checkpoint packaging could include unrelated files

An untracked test text file entered a checkpoint because the builder selected files by extension. No actual disclosure was observed. The [checkpoint builder](../tools/build_checkpoint.py) now uses explicit paths, rejects missing or linked package inputs and limits catalogue counts to the listed catalogues. Future runtime files require an explicit packaging update.

## Verification

The local Windows run used Python 3.12.16 and synthetic test inputs. The game and launcher were never executed.

| Check | Result |
| --- | --- |
| Unit tests before fixes | 100 passed, 3 skipped, 0 failed |
| Unit tests after fixes | 105 passed, 3 skipped, 0 failed |
| [Extraction regression tests](../tests/test_extract_game_install.py) | Verified backup retention, complete staging, missing inputs, wrong engine hash, launcher overlap and interrupted publication |
| [Packaging regression test](../tests/test_cloud.py) | Confirmed unrelated files stay out and missing required files stop packaging |
| Translation validation | 3,370 fixed-length patterns passed. All 2,460 catalogue rows had translated status. |
| Checkpoint ZIP | 35 entries, archive integrity check passed, expected revision present, local configuration absent |
| Native preview | 31 payload files verified after replacement |

Two symlink tests were skipped because the test environment could not create the required links. A third test required a case-sensitive filesystem.

The corrected inventory contained 10,329 occurrences across 8,536 unique sources. Of these sources, 542 fully matched existing patterns, 812 partly matched and 7,182 had no match. These figures help prioritize review. They do not measure translation completion. The opening voice pilot passed technical checks for 13 examples, with one terminology decision and independent editorial review still pending.

## Reproduce the checks

Run from the repository root with Python 3.12 in a clean checkout. Use the tested revision above to reproduce the original run. The commands below label new builds with the checked-out revision.

```powershell
$revision = git rev-parse HEAD
python -m unittest discover -s tests -v
python tools/check_translation.py
python tools/build_checkpoint.py --revision $revision
python tools/native_release.py build --output build/native-release/audit-preview.zip --revision $revision
python tools/native_release.py verify --archive build/native-release/audit-preview.zip
```

## Remaining release checks

- Rehearse the [portable guide](PORTABLE_LAUNCHER.md) on Windows 10 and 11 with original media. Cover four CUE sheets with audio and a folder installation without audio.
- Check Korean and English startup, cave dialogue, save/load, episode changes and music controls. Verify uninstall restores original hashes and preserves saves.
- Record the exact tested revision with each result. Review partial matches and the opening terminology decision in context before advancing translation status.
