# Milestone 5 — Persistent multi-agent localization factory

**Design status:** architecture proposal, not a running translation service. **Active translation remains paused** under the project owner's explicit priority: finish the automatic four-disc CD-DA soundtrack switching and its real Windows acceptance before bulk translation. This document prepares the automation without launching agents, calling paid APIs or modifying playable translations.

## Why this architecture, rather than hundreds of chats?

The corrected Part 1 inventory contains **10,329 text occurrences**, **8,536 unique source strings** and **7,994 strings without a complete existing byte-pattern mapping**. The inventory spans **683 resource members with candidate text** and excludes unreconciled Dats/Chars/Eps, executable and image text. The previous interactive estimate of ~190 batches / ~600 chat turns / ~80–90 conversations should be treated as a **manual workflow**, not as a constraint of the project.

The aim is a durable **job queue**. A batch is a unit of machine work, not a ChatGPT conversation. For an initial planning envelope, target ~40–70 **contextual occurrences per batch** (150–260 batches on the known corpus). After the pilot, consider 80–120 where scenes and context windows permit; do not divide by raw line count without checking scene boundaries, controls and speaker attribution. Assign **3–5 successive batches per long-lived worker context**. A reviewer can process the same packet separately without duplicating translation work.

An alternative is 100–150 records per batch, as seen in the reviewed reference workflow, but it requires testing how well the Korean scene context and fixed-byte constraints survive larger inputs.

## Reference projects inspected

1. [MTL Games — Translation Works](https://mtlgames.org/status/) exposes a hopper, machine floor, holding queues (queued, waiting on you, parked) and shipping states. Its public UI demonstrates a production-board concept; current real job counts and backend implementation were **not independently verified** from the client-rendered status page.
2. [minhnhattonthat/translate-retro-game](https://github.com/minhnhattonthat/translate-retro-game) supplies a documented, working Japanese-retro-game pipeline (SNES/GBA/NDS/PS1/PSP) with translator and independent reviewer subagents, batch split/check/merge, a frozen glossary, headless emulator QA, a visual-quality gate and patch-only release. Its own translation guide reports a project dispatching **95 translators**. Reuse its **workflow principles** and compatible templates, not its JP platform-specific extraction/ROM code as if it supported Korean Windows native .flg/.dlg files.
3. [fan-translation-template](https://github.com/minhnhattonthat/fan-translation-template) keeps decisions, glossary and source-hash rules in persistent files, allowing the next worker/session to resume without relying on model conversation memory.

## Proposed factory — one coordinator, narrow workers

```text
Canonical inventory & hashes (read-only)
                │
                ▼
    Batch planner + durable work queue
      (member, offsets, speaker evidence)
                │
                ▼
  Korean→English translator workers (2–4)
      scene context + style references
                │
                ▼
  Independent bilingual semantic reviewers
       (read-only, separate context)
                │
                ▼
  Character-voice / lore reviewers (read-only)
                │
                ▼
  Fixed-byte + CP949/control-code check
         (deterministic, fail closed)
                │
                ▼
  Integrator writes a NEW review branch/PR
                │
                ▼
  GitHub Actions tests + native build checks
                │
                ▼
  Real Windows scene QA when possible
                │
                ▼
    Approved catalogue / releasable preview
```

Distinct role instructions and, where feasible, different models reduce correlated blind spots but **do not constitute a verified independent human Korean review**. Missing context, disputed identity, semantic conflict, self-inconsistent speaker relationships and meaningful loss through byte fitting move a record to a **HOLD** queue; the coordinator must never fabricate approval.

### Required per-occurrence data

- Stable `member:record-offset` ID; source SHA-256; original Korean; actual CP949 field width; original control tokens; workstream; translation-memory links.
- Scene/episode and preceding/following lines; `confirmed / inferred / unknown` speaker status with evidence. Do not equate file numbering with narrative chronology.
- English proposal, immutable reviewer comments, editorial decision, technical hash/check results and actual Windows-playtest status.
- Versioned glossary and character-voice bible references; source/input/agent/model and prompt-policy version for reproducibility.
- No original game binaries, private CDDA WAV, saves or full game resources in the Git repository or model prompts.

### Persistent state machine

`QUEUED → DRAFTED → MEANING_REVIEWED → VOICE_REVIEWED → TECHNICAL_PASS → EDITORIALLY_ACCEPTED → INTEGRATION_PR → PLAYTESTED`

Possible side states: `HOLD_SOURCE`, `HOLD_CONTEXT`, `HOLD_TERMINOLOGY`, `REVISE`, `FAILED_VALIDATION`, `BLOCKED_WINDOWS`, `CANCELLED`.

A worker must lease one batch atomically; on expiry, retry with the same **idempotency key** (`source hash + offset range + glossary revision + stage`). Commits and PRs must never overwrite another worker's results. Keep a decision/audit log and make retries bounded. Translation memory suggests reuse, but each occurrence is checked for scene-specific meaning and byte limits.

## Deployment options and actual continuous operation

**Option A (preferred for text-only work):** GitHub Actions or an external cloud worker plus a private LLM API, processing a bounded number of queued batches per run. API keys are configured via **GitHub Actions secrets**, never in code, PRs or logs. Use read-only permissions for fetch/validation and separately scoped write permission for a review PR. Add rate limits, an hourly/daily spend cap, bounded concurrency, retries/backoff, paused and stop flags, and a manual approval gate for releases. It can run while the owner's Windows machine is off. **GitHub's `schedule` event runs workflows from the default branch `main`**; this project currently develops on `native-patch`. Do not add a cron to `native-patch` and assume it will start scheduling. Use explicit `workflow_dispatch` for pilot runs until the coordinator is safely available from a suitable default-branch workflow or separate private automation repo.

**Option B (Windows QA lane):** a dedicated, sandboxed Windows tester task, on the owner's machine **only while powered on** or a separate isolated Windows VM with legitimately owned game data. It can launch a disposable installed copy, use verified save-state/scene-navigation tools, take screenshots and return anonymized results. Do not grant untrusted PR workflows access to original game folders, privileged tokens or a shared always-on self-hosted runner; GitHub documents persistent compromise risks for self-hosted runners.

**Option C (true 24/7 private daemon):** an always-on VM/server runs the coordinator and calls model APIs. This is possible but more expensive operationally than event-driven scheduled or queued runs. We should not describe a ChatGPT chat as a daemon: **this conversation cannot independently keep translating after the turn ends**. A connected external service is required for autonomous execution, and it incurs model API/hosting costs unless a properly provisioned local model is used.

## Test and safety gates

1. **Identity/roundtrip:** never edit proprietary game originals or binary headers; check original source hash and exact record ID.
2. **Strict content:** ASCII-only target for the current native engine path, byte capacity, original control placeholders/order, no accidental embedded control bytes, no empty fields silently accepted.
3. **Context:** glossary and speaker voice references fixed to a revision, consistency warnings across adjacent batches; no automatic mass text replacement based solely on identical Korean.
4. **Adversarial review:** separate critic flags omissions and altered relationships; if unresolved, **HOLD**, not a rubber-stamped PASS.
5. **Compilation:** run existing native patch tests and preview-only packaging. No game binary or translated compiled copyrighted game resources published.
6. **Runtime:** a real Windows runner eventually checks actual speech bubbles, combat conditions, save/reload, audio; CI-green does not imply gameplay-green.
7. **Release:** human-controlled, reversible, source-only or legal delta distribution, explicit test scope.

## Concrete milestones to implement

| Gate | Deliverable | Safe activation |
| --- | --- | --- |
| **F0** | Finish automated multi-episode CD-DA selection and Windows in-session tests | Required before bulk text production per owner's priority |
| **F1** | Read-only batch planner supporting stable offset slices and small-member grouping; queue/lease DB; no model calls | Can implement immediately |
| **F2** | Three specialist briefs (Korean source/translator, semantic critic, English/character voice); glossary locking | Can prepare now; no paid tasks |
| **F3** | **Pilot 30–60 records**, dry-run and limited API activation; verify changes, costs, retry rules and stop flag | Only after explicit credentials/budget and F0 |
| **F4** | 2–4 parallel translators each handling several batches; independent review stages; PRs with concise diffs | Only when pilot passes |
| **F5** | Periodic autonomous queue runner + progress dashboard (queued, translated, reviewed, blocked, integrated, playtested, spend) | Only when cost/security gates pass |
| **F6** | Headless/assisted Windows scene replay for selected segments; release gate | Requires safe actual game access |

## What the owner should need to do

- One initial authorization for the hosting/API billing, model provider, monthly budget and allowed repository write privileges. Avoid asking them to translate Korean themselves.
- Occasionally inspect **only flagged critical choices** or visual/gameplay regressions; the editor chooses best source-grounded English with transparent uncertainty.
- Approve a release or privileged game test separately.
- Monitor one dashboard, not hundreds of conversations.

### Revised interaction estimate

The **150–260 translation batches still exist as work units**, but the orchestrator handles them automatically. Instead of 80–90 manual ChatGPT conversations, a plausible target is **5–15 owner checkpoints** across pilot, episode milestones and final acceptance, plus as many genuine technical/semantic exceptions as arise. This is a **management target, not a productivity guarantee**, and cannot erase the cost or requirement of independent review and Windows QA.

The next engineering task is **not** to activate endless translation immediately: first prototype F1/F2 safely, complete the higher-priority automatic CD-DA gate, then explicitly authorize and measure F3.
