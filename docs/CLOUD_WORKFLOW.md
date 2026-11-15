# Work entirely from the repository

Routine translation, validation and checkpoint packaging now require only this repository and Python 3.12. GitHub Actions performs these steps on Linux without your game or your computer. Windows, a registered 1.04a game installation, extracted discs, and Locale Emulator are needed only to playtest the resulting patch.

## Translate

Edit `english` in `patch/catalogue/*.json` through GitHub or a checkout on any computer. JSON files are the active source of truth; the older Python literal tables are retained as historical fallback documentation but are overridden by the catalogue. Do not edit those literal translations. Existing entries are marked `translated`, not linguistically reviewed or gameplay tested. Advance status to `reviewed` or `tested` only with evidence.

Keep IDs, Korean source, template, byte widths, encoding, and baseline control tokens unchanged. A failed check normally means the English is too long, contains unsupported characters, or changes a control token. Shorten wording instead of enlarging a field. If token changes are intentional, review the format and update the baseline explicitly in the same change. Tables contain separate encoded and decoded rows; keep both variants of a name consistent.

`reference/inventory/` contains a one-time text discovery export from the installed archives plus loose update files. Its 10,230 entries are **candidates**, not a certified complete script or an untranslated count. It includes text already translated, duplicates, and potentially non-dialogue data. Artwork, executable strings not already mapped, unknown encodings, and text missed by the detector remain outside this inventory.

Use the [candidate audit](../reference/candidate-audit/README.md) and [review findings](CANDIDATE_REVIEW_NOTES.md) before selecting work. The corrected view combines the preserved raw inventory with structurally verified battle records. It excludes 28 proven header-contaminated IDs and includes missed Korean battle records. Current counts are in the audit, and each checkpoint regenerates them. For battle text, edit the corresponding `english` in `reference/battle-structure/records.json`; for other original candidates use reference/inventory. Derived files under candidate-audit are reports, not translation input.

For new text: identify context, confirm the boundary and encoding, and translate in the inventory entry. After technical review, copy the ID, source and English into `patch/catalogue/additional.json` with `status: reviewed` and `mode: inverted-null`. Only this explicit promotion activates a candidate. The build checks it against the committed inventory. This mode supports inverted null-terminated records only; other layouts need a separately reviewed compiler change. Global memory matching can affect repeated identical text, so test all relevant contexts. The runtime does not use inventory offsets to target individual scenes.

Promotion uses the corrected candidate view, not the raw list alone. Header-contaminated IDs will fail validation. The separate `reference/short-text` queue has 20 field/chapter occurrences needing boundary and matching-scope review; they are not automatically promotable. Its ten battle entries are already included through structural extraction.

## Checkpoints

Push a change or open a pull request. In **Actions → Translation checkpoint**, successful runs provide an artifact named with the full commit SHA. Download it, extract the outer artifact, then extract `checkpoint.zip` into a new folder. Copy `config.example.json` beside the launcher as `config.local.json` and enter your playtest machine's paths, or copy your existing local config. Start one of the included `.cmd` launchers. The ZIP contains CHECKPOINT.json identifying the exact revision. The SETUP.md file is the repository guide; its `patch/` paths refer to the ZIP root in this flattened package.

The artifact includes progress.json, progress.md, and SHA256SUMS.txt. Counts distinguish active catalogue rows and discovery candidates; no full-game completion percentage is claimed. Encoded/decoded variants mean catalogue rows are not unique lines. Builds validate technical constraints, not translation accuracy, visual layout, or gameplay stability.

Open **Issues → New issue → Checkpoint review** and supply the checkpoint revision, scene, reproduction steps and screenshot. Report successful checks as well as problems. You only need to review checkpoints; no local translation/build setup is necessary. Artifact retention is 90 days, subject to repository settings. The source history remains in GitHub and a checkpoint can be rebuilt from its commit. A workflow run starts on commits; this does not autonomously translate future batches.

## Offline reproducibility

On Windows, Linux or macOS with Python 3.12:

```text
python -m unittest discover -s tests -v
python tools/check_translation.py
python tools/build_checkpoint.py --revision YOUR_COMMIT_SHA
```

Outputs go to `build/checkpoint`. No network requests, API keys, original archives, official patch binaries, or local config are required by these commands. The optional research overlay builder still requires the official update and is not part of checkpoint production. `export_inventory.py` is a one-time discovery tool, not a build dependency.
