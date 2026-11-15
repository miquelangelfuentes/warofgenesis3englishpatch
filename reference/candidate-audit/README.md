# Candidate audit

Validated all **10,230 raw occurrences** (8,483 exact source strings), then applied structural battle corrections. The corrected view contains **10,329 occurrences** representing **8,536 exact source strings**. There are 1,793 repeated occurrences across 683 members with candidates.

## Existing mapping evidence

- full-pattern-match: 542 unique strings
- no-pattern-match: 7,182 unique strings
- partial-pattern-match: 812 unique strings

A full match means matching source bytes exist in the patch. A partial match may translate only a name or fragment. Neither proves the line displays correctly or is linguistically reviewed.

## Triage

- dialogue-alternate-controls: 17
- dialogue-record: 5,086
- formatted-text: 492
- label-or-short-text: 1,039
- prose-candidate: 1,902

## Boundaries and missing coverage

- All 443 installed battle-dialogue members were parsed: 433 populated and 10 empty. There are 3,367 structured records, including non-Korean and empty entries.
- 28 raw battle candidates include header bytes. They are excluded from promotion; corrected records use their real offsets. The structural export also recovers short text and records the original detector missed.
- A separate one-Hangul-syllable pass found 30 occurrences. Ten battle occurrences are already covered by structured extraction. The 20 field/chapter occurrences remain a separate boundary-review queue in `reference/short-text`; they are not automatically activated.
- The original detector required at least four bytes and two Hangul syllables: shorter names, one-syllable labels and punctuation-only entries can be missing.
- Only inverted CP949 runs ending in a null byte were captured. Plain CP949, fixed-width fields, other terminators and malformed boundaries are not comprehensively covered.
- This discovery scan covers Flds, Btls and Chps. Dats, Chars and Eps have older extracts/mappings elsewhere in the repository but have not been exhaustively reconciled here. Executable text, text in images and disc-specific alternatives also remain coverage gaps.
- Loose update files were selected over archive members by filename. Runtime precedence and alternative disc versions have not been verified for every member.
- No source has been rejected solely because it contains Hanja, symbols or unusual punctuation. Flagged entries remain visible for boundary review.
- Exact duplicates share a work item but retain every location. Repeated Korean can require different English by scene; global memory matching cannot distinguish those contexts.

## Files

`unique_sources.json` is the deduplicated work queue; `contexts.json` links neighbouring candidate IDs within each member; `members.json` provides per-member coverage. Raw inventory stays unchanged. Regenerate with `python tools/audit_candidates.py`. This is an exhaustive mechanical audit of the committed inventory, not a claim that every sentence was manually reviewed.
