# Native English patch milestone 4 — code-only distribution and complete QA

Status: **preview packaging and automated checks implemented; human gameplay
acceptance and release approval pending**.

## Purpose

Milestone 1 demonstrated native loose-field English; Milestone 2 compiled
battle/tutorial text and confirmed targeted disc-free transitions on
Windows 11; Milestone 3 recorded a user-run Windows 11 install/verify/
uninstall/reinstall acceptance cycle for 33 files. Milestone 4 makes
these operations **reproducible without distributing proprietary game
binaries**, while explicitly tracking the additional manual game tests
needed before a general release.

### Code-only artifact

Run from an authenticated repository checkout:

```bash
python tools/native_release.py build --output build/native-release/genesis3-native-preview.zip
python tools/native_release.py verify --archive build/native-release/genesis3-native-preview.zip
```

The builder uses a **strict, alphabetically ordered allowlist**, not a
recursive folder ZIP. It includes the installer and its dependencies,
translation catalogues, official SHA-256 inventory and the
[release usage guide](NATIVE_RELEASE_GUIDE.md). It deliberately
excludes all .dll/.exe assets, local settings, extracted disc data,
saves, unofficial binaries, developer-specific launch helpers and
generated resources. **Do not include the runtime patch's DDrawCompat
DLL** or the original game's media in this package.

The ZIP is reproducible for identical source bytes and the same
40-hex Git revision: stable archive paths, permissions, ordering,
compression settings and timestamps. It contains a
`native-release-manifest.json` with every bundled file's SHA-256,
size, the source revision and the supported official 1.04a engine
hash. The verifier checks an exact allowlist, rejects paths that
escape the archive root, duplicate entries, symlinks or unexpected
files, and verifies every recorded SHA-256.

The archive's internal hashes establish consistency, **not an
independent publisher signature or source authenticity**. Compare
its revision to the authenticated commit. Neither this bundle nor
GitHub Actions executes the proprietary game.

### Automated CI

On draft PRs, GitHub Actions:
1. Runs the normal unit and translation validation suites.
2. Builds and verifies the code-only ZIP using the current commit SHA.
3. Generates an **all-pending** manual QA matrix and checks its format.
4. Uploads the preview ZIP and QA template as **private CI artifacts**
   available to authorized project collaborators. Do not publish a
   public release before the remaining gates pass.

The stable v26 runtime branch on `main` is unaffected.

### Human acceptance matrix

```powershell
py -3 tools/native_acceptance.py template --output "C:\Temp\genesis3-m4-qa.json"
py -3 tools/native_acceptance.py check --file "C:\Temp\genesis3-m4-qa.json"
```

The current matrix contains **16 mandatory gates**, including
`graphics_16bit`: the reported display-color-depth failure must be resolved
in the exact release under test, not treated as a translation failure.
The corrected transition helper has passed PowerShell syntax validation,
but visual/gameplay confirmation on Windows is still pending.

The matrix requires a manual evidence description before any gate can
be marked as `pass`. Required checks cover baseline, package
integrity, install/verify/uninstall, on-screen English opening,
battle/tutorial dialogue, Episode 2/3 transitions, mid-game scenario
transition, save/reload, Windows 10, CD audio and transparent disclosure
of partial English coverage. A passing matrix means only that the
tester **claims** all gates passed. The command cannot play the game
or independently assess screenshots.

The supplied Windows 11 reports for Milestones 1–3 are real evidence
for the previously tested paths. Do **not** transfer those PASS results
automatically to a new release revision. Run end-to-end tests with the
exact extracted bundle and record the test environment and revision.

### Priority: CD-DA / BGM soundtrack compatibility

The [CD-DA proof of concept](NATIVE_CD_AUDIO.md) prepares private
user-owned WAV tracks from supported mixed-mode `BIN/CUE` originals
and reversibly stages the x86 Direct-WinMM MCI wrapper. This
**preserves the unified data-drive architecture** instead of routing
`CDRoot` back to one mounted optical disc. The `.bgm` files in
the game archives are short loop segments, not replacement Red Book
CD tracks.

The complete local staging/extraction workflow can be tested offline
with synthetic fixtures; it cannot establish whether this specific
game's MCI call sequence is intercepted correctly. **CD-DA audio
remains pending** until Windows gameplay verifies actual audible
tracks, looping and scene-to-scene changes. See also the
[Windows 11 QA report](NATIVE_PATCH_MILESTONE4_TEST_REPORT.md):
14/16 pass, with Windows 10 and CD audio outstanding.

### Remaining release blockers

- [x] Code-only bundle with reproducible timestamps, fixed files and SHA-256 manifest.
- [x] Offline package verification and rejection of tampered/unexpected entries.
- [x] CI artifact generation without game files.
- [x] Machine-readable **all-pending** QA template and fail-closed result evaluator.
- [ ] Playtest the **extracted release ZIP** on Windows 11, including text rendering and save/reload.
- [ ] Verify the full install/verify/uninstall/reinstall lifecycle using this exact ZIP revision.
- [x] Implement private CD-DA track preparation and reversible local x86 wrapper staging (synthetic tests).
- [ ] Confirm **audible** CD-DA track playback, looping and chapter/episode switching on Windows 11 using the new tool.
- [ ] Document Windows 10 compatibility and additional chapters; do not guess an outcome.
- [ ] Review a fully completed acceptance matrix and approve a release policy.
- [ ] Decide whether to distribute the current partial-English preview or require wider translation coverage.

**Do not merge this draft branch or mark a public release completed on
the basis of synthetic tests alone.**

## First automated Milestone 4 build (2026-11-17)

The [GitHub Actions check](https://github.com/miquelangelfuentes/warofgenesis3englishpatch/actions/runs/44025824726)
for the initial implementation passed:

- **65/65 unit tests**, with translation validation and cloud checkpoint generation.
- **28 allowlisted source/translation files** inside the ZIP, independently checked against the packaged SHA-256 manifest.
- **SHA-256** of this specific CI-produced ZIP:
  `3453722606b99e592e4e7882bc73770f9c6960d6d5bcbda0737b54befe26b187`
- The ZIP was built from GitHub's PR test-merge revision
  `16d2db8df1276f77a21f522e572e267ee1399e86`.
  A later build uses a **different commit SHA and may have a different ZIP hash**.
- An all-pending **15-gate manual acceptance JSON** was generated at this
  *initial* commit. A subsequent display regression added a 16th manual
  gate (`graphics_16bit`), so new QA templates now have **16 gates**. No live
  gameplay result was invented or imported from older revisions.
- The preview ZIP and the QA JSON template were uploaded as GitHub Actions
  artifacts for authenticated project collaborators.

These results show a mechanically reproducible, source-only pre-release
candidate. **They do not satisfy the Windows gameplay or release-approval
gates listed above.**
