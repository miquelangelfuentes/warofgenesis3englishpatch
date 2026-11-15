# Candidate review findings — 2026-11-15

This pass mechanically validates every raw candidate and reviews extraction risks. It is not a sentence-by-sentence translation review. No new English translations were activated.

## Confirmed boundary error

The original `Btls/0006.dlg:00000018` candidate begins `沁檢층이 동굴이...`. Its first six bytes are dialogue-header offsets, not part of the line. The structured member parser places record 1 at offset `0x1e`, with source `이 동굴이 정말 카디스로  통할까요?`. The original candidate is retained as evidence but cannot be promoted by the checkpoint builder.

The same structural check found 28 header-contaminated candidates. All 443 effective installed `.dlg` members are now accounted for: 433 populated members and ten exact two-zero-byte empty-count sentinels. The parser verifies header sizes, record offsets, monotonic ends, terminators, padding and strict CP949 decoding. It exports text and metadata only. Full record data and game binaries remain outside GitHub.

There are 3,367 structured records. Of these, 254 have no equivalent raw candidate ID. They are not all new translation work: this set includes corrected first records, short Korean replies, empty strings, English, and apparent test strings such as `Won Test` in 0019.dlg. Non-Korean records remain in the structural evidence but are excluded from the active Korean candidate view.

## Alternate dialogue controls

Seventeen unique strings flagged by an initial `/m0`-without-`/m1` rule use consistent `/m0[speaker]/t1-or-t2/c4-or-c5/n` formatting. Examples occur in 0095.flg, 0183.flg, 0202.flg and 0203.flg. These are now classified as dialogue with alternate controls, not rejected. Preserve their tokens; do not rewrite them to the opening scene's format without runtime evidence.

`Flds/0105.flg:00000372`, `/m0[마을여인`, remains unresolved: it lacks a closing bracket and body separator. Keep it in boundary review; do not invent a repair or silently discard it.

## Short text and false positives

The original two-Hangul-syllable filter missed genuine short text. A separate pass found 30 one-syllable occurrences. Ten are battle records such as `예?`, `쳇...`, `응?` and `숲`, now recovered by the structural parser. The remaining 20 field/chapter occurrences are retained in reference/short-text, outside automatic promotion.

These 20 include plausible labels (`/m0[<밤>]/m1/n`, `/m0[<배>]/m1/n`, `숲`, numbered labels) and suspicious fragments in `.cpr` files. Short decodable bytes are especially easy to mistake for text. Two-byte Korean `숲` cannot hold ASCII `Forest` in the same field; it needs a separately investigated display-buffer strategy or agreed compact wording, not a larger write into adjacent data.

## Translation work order

1. Use the corrected, deduplicated queue in reference/candidate-audit/unique_sources.json. Keep every listed occurrence and follow contexts.json for neighbouring text. Work in scene/member order rather than treating identical Korean as context-free.
2. Start with no-pattern-match dialogue records and structured battle records. Review partial-pattern-match entries too: a translated speaker name does not translate the dialogue body.
3. Keep boundary-review entries separate. Do not promote raw header-contaminated IDs; use structured replacements.
4. Full-pattern-match entries need linguistic and gameplay review, not automatic retranslation. Byte coverage does not establish correct rendering, timing or meaning.
5. Reconcile the remaining data tables, episode text, executable labels, graphics and alternate disc versions before claiming exhaustive coverage. The current inventory is not a full-game completion denominator.

Future checkpoint builds regenerate the audit from GitHub files only and include it alongside the checkpoint artifact. The committed audit is a snapshot; use the artifact for the exact revision being tested.
