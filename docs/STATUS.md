# Audit — 2026-11-15

Cloud milestone update: routine validation and checkpoint packaging now run from repository inputs alone. Active translations are in patch/catalogue; reference/inventory contains 10,230 discovery candidates from 1,534 members. See CLOUD_WORKFLOW.md. The historical Windows-only development limitation below is superseded for source checks and checkpoint packaging; gameplay remains Windows-only.

Recovered v26, a partial translation for Part 1 v1.04a. Python patch sources match the recovered release ZIP. The installed alpha.dll matches the required SHA-256 recorded in provenance.json.

Read-only mapping validation passed against the installed game: 3,370 equal-length replacement patterns, including 816 encoded/decoded attack patterns for the 408-record table. Source counts are recorded in validation.json. These counts are not a completion percentage or evidence of translation quality.

The original optional overlay builder predated the tutorial introduction and shop mappings. It incorrectly placed every field record in 0002.flg. It now finds the matching official field members by source bytes and fails if no match exists. The historical date-format assertion was also updated to the v26 mapping. The rebuilt research overlay contains 45 files and 418 replacements. Original and translated files retain their sizes.

Portability changes: local JSON configuration replaces hard-coded paths and Locale Emulator profile ID; the launcher restores the CD-root registry value from the current session rather than a previous machine's backup. Build, validation and extraction tools take local paths as arguments. No installed game files were changed by this audit.

Next work:

1. Playtest on a second Windows PC after configuring Python and the Korean Locale Emulator profile. The portable launcher was syntax-checked but not launched in this audit.
2. Check opening, tutorial introduction and floors, cave battle, shops, status panels, date formatting, saving/loading, and CD music. Record wrapping and rendering problems separately from missing translation.
3. Use the historical backlog and extracted text to identify untranslated later story/battle records. Preserve record lengths and control codes when adding mappings.
4. Review spelling consistency and the short forms imposed by narrow UI fields. Full-game coverage and linguistic review remain unfinished.

Development dependencies: Windows, Python 3.12 standard library, PowerShell 5.1, Git. Gameplay additionally needs a registered game installation, official 1.04a update, four extracted game discs, and a Korean Locale Emulator profile. Linux/macOS can edit sources and references but cannot run the Windows ctypes monitor as supplied.
