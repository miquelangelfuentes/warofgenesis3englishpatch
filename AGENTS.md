# Translation project instructions

Read docs/CLOUD_WORKFLOW.md and the latest checkpoint report before working.

- Normal translation and checkpoint builds must work from repository files alone. Do not introduce dependencies on a developer's drives, game installation, credentials, or Codex caches.
- Edit active translations in patch/catalogue/*.json. Imported Python literal translations are historical; catalogue bindings override them.
- Preserve stable IDs, source bytes, field widths, and control codes. Do not mark a row reviewed or tested without evidence. Keep paired encoded/decoded table fields consistent.
- Discovery candidates are not automatically safe runtime records. Verify context and boundaries before promoting to additional.json. Do not count candidates as unique untranslated lines or claim full coverage.
- Run `python -m unittest discover -s tests -v`, `python tools/check_translation.py`, and `python tools/build_checkpoint.py` before a checkpoint. Do not execute the game or launcher as an automated build step.
- Keep full game files, personal config, saves and logs out of Git. Reference text, translation mappings and minimal text-byte patterns are intentional repository inputs.
- Record limitations honestly. Automated technical validation is not linguistic review or gameplay testing.
- Use checkpoint-review issues for user-reported regressions and successful checks. Include the exact checkpoint revision in reports.
