# OpenAI / ChatGPT Plus agent implementation for Genesis III Part 1

**Status: three role instructions and an OFFLINE Batch API request generator prepared. No LLM API request, schedule, subscription change, paid consumption, new translation or game edit has been triggered.**

## Subscription and infrastructure

The owner already has **ChatGPT Plus ($20/month)**. Plus can be used to write, inspect and iterate on the orchestration code, ChatGPT Work/Codex if available, and GitHub integration. **Plus does not include unlimited custom OpenAI API calls**: API billing is separate (see [official account/billing guidance](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform)).

Do **not** upgrade to Pro merely to run text translation workers. The scalable, unattended service should use [OpenAI Responses API](https://developers.openai.com/api/docs/guides/text) or [Batch API](https://developers.openai.com/api/docs/guides/batch) with explicit, separately enabled API billing and a bounded scheduler. Codex can help prepare the system with Plus usage allowances; the user's plan does **not** turn this ChatGPT conversation into a daemon.

### Current model pricing (17 November 2026)

Per 1 million input/output tokens under ordinary short-context standard processing, USD, before applicable taxes:

| API model | Input | Output | Batch input | Batch output | Intended work |
| --- | ---: | ---: | ---: | ---: | --- |
| `gpt-6-luna` | $0.10 | $0.50 | $0.05 | $0.25 | Classification, easy repeated UI labels |
| `gpt-6.1-terra` | $1.00 | $5.00 | $0.50 | $2.50 | Main Korean→English drafts |
| `gpt-6.1-sol` | $2.00 | $10.00 | $1.00 | $5.00 | Independent semantic and voice critique |
| `gpt-6-astra` | $10.00 | $50.00 | $5.00 | $25.00 | Only difficult cases, if demonstrably needed |

These are **pricing assumptions for the pilot**, not a fixed future contract. Always check [official current API rates](https://developers.openai.com/api/docs/pricing). Batch requests are asynchronous and generally discounted 50%, with a stated 24-hour completion window.

### Corpus budget, not a quote

The existing project hypothesis is **190 scene batches**, each generating about **100,000 aggregate input tokens and 18,000 aggregate output tokens across all stages**. Adding a 30% correction/retry margin produces **24.7M input / 4.446M output**. That is a provisional workload estimate, not measured model logs.

| If ALL tokens used one model | Standard | Batch 50% |
| --- | ---: | ---: |
| GPT-6 Luna | about **$4.69** | about **$2.35** |
| GPT-6.1 Terra | about **$46.93** | about **$23.47** |
| GPT-6.1 Sol | about **$93.86** | about **$46.93** |
| GPT-6 Astra | about **$469.30** | about **$234.65** |

A model **mix** is more realistic: Luna for routine classification, Terra for drafting and Sol for difficult Korean meaning/character voice review. Intra-API cache discounts may lower costs, but long reasoning outputs, failed requests, additional discovered text, quality retries and changed token mix can increase them. None of these amounts includes runtime/hosting, human reviewer costs or Windows QA. Start with a **$10–20 API pilot cap**, then re-estimate from actual input/output billing.

## Offline pilot tools already prepared

This repository now contains three distinct **prompt briefs**, not live autonomous workers:

- [Korean→English translator](../agents/translator_ko_en.md)
- [Semantic Korean reviewer](../agents/semantic_ko_reviewer.md)
- [Character voice reviewer](../agents/voice_en_reviewer.md)

The source-anchored Batch request builder `tools/openai_agent_pilot.py`
reuses `tools/translation_workflow.py` and the canonical inventory. It refuses
wrong/missing IDs, over-budget ASCII, changed control-token sequences and
incomplete reviewed translation proposals. Its output can later be passed
to an actual API client after explicit authorization.

### Prepare a translation task — without any cost or network access

```powershell
git switch native-patch
git pull --ff-only origin native-patch

# Btls/0007.dlg: 36 occurrences, original speaker IDs still NOT VERIFIED
py -3 tools/openai_agent_pilot.py --member Btls/0007.dlg --stage draft --model gpt-6.1-terra --output build/openai-pilot-btls0007-draft.jsonl

# Validate pilot helpers and the canonical source inventory:
py -3 -m unittest discover -s tests
```

This produces a local JSONL file containing **one** eligible `/v1/responses`
request, with an immutable list of source occurrence IDs, byte budgets,
control-token lists and primary Korean. The `custom_id` is deterministic,
and the program refuses to overwrite existing JSONL.

The output has **not** been submitted to OpenAI, and no model translation
has happened. Keep the generated request in `build/` or a private local
directory, not in pull requests or publicly distributed source bundles.

### Later independent reviewers (not yet active)

Once a draft exists, the coordinator must parse its JSON and validate
**all** entries against the canonical immutable source packet, then
produce an input object `{"entries":[{"id":"<occurrence-id>","en":"<complete-ASCII-translation>","note":"..."}]}`.
The Python command accepts that object as `--proposals` for
`--stage semantic` or `--stage voice`, which generates a **separate**
critic request. It should not be used as a substitute for an independent
human Korean check when a culturally critical line remains ambiguous.

The future always-on worker will submit/poll batch IDs, parse model
results, retry only failed requests, and persist a ledger of spend and
statuses. These integration parts are **not implemented yet**.
Do not mistakenly infer continuous agents simply because the prompt
briefs or a JSONL request file exist.

## Activation gates

1. **First finish seamless multi-disc CD-DA switching** and test it within a continuous Windows session, as requested by the owner.
2. Review code for data access, API key permissions and source-file safety.
3. Create separate API billing and set a cost threshold; never put the secret in repository content or model prompts.
4. Run a single 30–60-occurrence pilot on Terra, followed by a distinct Sol semantic/voice review.
5. Check source/byte/control constraints and assess English quality against the original Korean and voice bible.
6. If the pilot passes, implement a bounded durable queue, scheduler, explicit stop flag, error retries and PR-only integration, before enabling recurring runs.

**No automatic PR merge or release**: Windows 1.04a visual and story acceptance must remain independent from language-model output.
