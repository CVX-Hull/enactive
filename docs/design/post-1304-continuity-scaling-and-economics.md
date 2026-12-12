---
owner: lead
status: proposed
review_trigger: "Owner authorizes starting post-#1304 implementation under #1312, #1325 converges on a Continuity Cutover owner decision, per-study sealed knowledge is revised (#1321), or player-host, player-working-state, curator-knowledge, or spectator-view schemas change."
---

# Post-#1304 player continuity, corpus scaling, and foreground economics (`#1312`)

## At a glance

- **Question.** How should Enactive convert `#1304` Attempt 4's `76.544` in-game hours (`10.90` wall-hours) of operational continuity (`aa0683c3`, `e3ef8f8c`) into cumulative progress, eliminate demonstrated corpus/curator scaling cliffs, and reduce avoidable foreground spend without weakening `P-GENERALITY`, `ADR 006`, or `C-SPECTATOR`?
- **Answer.** Execute disjoint `$0.00` waves while minimizing `S-MIGRATION` churn: fix live spectator parity (`#1313`), pure scaling cliffs (`#1314`), shared Attempt 4 offline baselines (`#1326`), Continuity Cutover design discovery (`#1325`), curator hygiene reliability + bounded worklist (`#1315`), and offline compaction/transcoding benchmarks (`#1328`); land ONE coordinated `S-MIGRATION` Continuity Cutover (`#1316`–`#1319`); follow with foreground visual economics implementation (`#1320`), bidirectional `player_hint`/dispositions/delayed outcomes (`#1327`), and `#457` derived entity views (`#1329`); and defer the derived SQLite/FTS5 + transitive incremental-gate substrate (`#1321`) until scale or cross-world reuse triggers it.
- **Unknown.** End-to-end latency and memory of `#1321` at `20,000` articles (projections extrapolate microbenchmarks); serialized request-byte and local encoding/serialization savings plus avoidable cache-write reduction prior to `#1328` matched offline replay (provider TTFB remains unmeasured offline and requires provider observations); and offline Layer-2 progression lift of `#1316`–`#1319`.
- **Decision needed.** Per-study sealed knowledge stays in force and sealed Attempt 4 is designated as the shared `$0.00` offline development fixture ([12 December 2026 owner decision](../decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12)). Starting `$0.00` engineering waves requires owner go-ahead, `#1325` will settle ONE owner decision for the Continuity Cutover contracts (including narrowing the 6 December flat working-state ruling for `#1318` and respecting the no-belief-value rule for `#1327`), and any paid live play requires separate finite `C-SPEND` approval.

[Outcome #1312](https://github.com/CVX-Hull/enactive/issues/1312) · [Parent #445](https://github.com/CVX-Hull/enactive/issues/445) · [Spectator defect #1313](https://github.com/CVX-Hull/enactive/issues/1313) · [Discovery #1325](https://github.com/CVX-Hull/enactive/issues/1325) · [Attempt 4 scaling audit](../acceptance/2026-12-12-attempt-4-deep-dive-and-scaling-audit-1304.md) · [H2-2026 research](../research-corpus-scaling-and-long-horizon-mechanisms.md)

---

## 1. Current baseline on `main` (`17bdfdc9`)

Live contracts on `main`: `campaign-run/19`, `player-host/17`, `player-working-state/3`, `lineage-head/3`, `lineage-config/2`, `spend-authorization/3`, `curator-knowledge/7`, `curator-fact/8`, `curator-gate/3`, `curator-runner-config/4`, `delivered-knowledge/6`, `player-knowledge/5`, `operational-notes/2` (live delivery OFF), `sleep-consolidation/2`, `endurance-eval/3`, `strategic-planning-probe/2`, and `spectator-view/11`.

Every leaf below preserves:

- `P-GENERALITY` and `ADR 006` (basic pixels/input only in `harness/computer/`; zero game-specific taxonomies or success classifiers).
- `S-MIGRATION` (one current contract version; migrate every caller and viewer together; zero dual live paths).
- `C-SPECTATOR` (live spectator parity on current schemas with `ADR 008` mid-run read-only isolation).
- `C-LLM-SURFACES` (stable serialized prompt prefixes, explicit fallible-data fences, and parity tests).

---

## 2. Architecture map and logical boundaries

```mermaid
flowchart LR
  accTitle: Post-#1304 continuity, scaling, and visual-economics architecture
  accDescr: Immutable Git knowledge and sealed session sources feed a derived read and projection layer (lazy history and indexed export in #1314; SQLite/FTS5 in #1321 when triggered) and part_of Hub plus stale-premise reconciliation views (#1316, #1317) into the player host's bounded 24,000-character briefing, campaign horizon (#1318), progress watermarks and interaction episodes (#1319), and coordinated lossless visual wire projection (#1320 after #1328). The player emits fallible player_hint updates to the asynchronous curator (#1327), which pairs atomic hygiene finishes, bounded worklists, and a half-open breaker (#1315) back into the Git knowledge store.

  subgraph Authority["Immutable authority"]
    G["Git knowledge store<br/>(canonical text, facts, articles)"]
    S["Sealed session sources<br/>(original PNGs, hashes, logs)"]
  end

  subgraph Index["Derived read and projection layer"]
    P["Lazy history and indexed export<br/>(#1314 now; SQLite/FTS5 #1321 when triggered)"]
    H["part_of Hub directory and<br/>stale-premise grouping (#1316, #1317)"]
  end

  subgraph Player["Player host (24,000 JS-char briefing cap)"]
    B["Prefix-stable briefing and<br/>campaign horizon (#1318)"]
    W["Progress watermark and<br/>interaction episodes (#1319)"]
    V["Coordinated visual compaction and<br/>lossless wire projection (#1328, #1320)"]
  end

  subgraph Curator["Async curator and hygiene"]
    C["Atomic hygiene finish, bounded worklist,<br/>and half-open breaker (#1315)"]
    Q["Structured player_hint dispositions and<br/>delayed-outcome queue (#1327)"]
  end

  G --> P --> H --> B
  S --> V
  B --> W
  W -->|"fallible player_hint"| Q --> G
  C --> G
```

To prevent monolithic coupling as the corpus grows from `38` to thousands of articles, keep five logical seams cleanly separated even before `#1321` introduces SQLite/FTS5:

1. **Knowledge repository** — immutable Git authority, lazy tag reads (`#1314`), and future transitive incremental closure validation (`#1321`).
2. **Knowledge projection** — deterministic export and delivery descriptors (`#1314`, `#1321`), avoiding full JSON snapshot duplication per publication once triggered.
3. **Knowledge index** — lexical + 1-hop graph lookup and bounded hygiene candidate neighborhoods (`#1316`, `#1321`).
4. **Briefing builder** — bounded `<= 24,000` JavaScript-character serialized briefing output ([player host contract](../contracts/player-host.md#six-tier-briefing)) with `part_of` Hub progressive disclosure, stale-premise supersession grouping, and printed-ID exposure telemetry (`#1316`, `#1317`); eliminating corpus-wide assembly scans is scoped separately to `#1321`'s indexed builder.
5. **Editorial view** — bounded curator grooming worklist, atomic hygiene finish, half-open breaker, and structured hint dispositions (`#1315`, `#1327`).

---

## 3. Groomed waves and coordinated `S-MIGRATION` batching

### Disjoint stabilization, scaling, and offline prep (`#1313`–`#1315`, `#1325`, `#1326`, `#1328`)

- **Wave 1 (file-disjoint parallel work):**
  - **`#1313` (under `#143`):** Clear `<canvas>` in `web/app/watch.js:86` before compositing every frame so alpha-`0` overmap pixels render cleanly on black; remove the `16 MiB` whole-file rejection on `host.jsonl` in `harness/viewer/telemetry.py:818-819` and `views.py` while retaining incremental/bounded line reads; add rendered DOM parity assertions to `tools/spectator_probe.cjs` (shared Chromium parity check for all later cutovers); add `tools/spectator_probe.cjs` to `docs/documentation.md#from-code-to-its-documents`.
  - **`#1314` (under `#1312`):** Pure scaling — lift/replace the `1 MiB` `source-index.json` preflight cap in `tools/campaign_package.py:187-195`; replace eager full-tag materialization in `harness/curator/gate.py:192-252` with lazy `PinnedHistory` reads; replace quadratic loops (`_draw_record` at `tools/knowledge_export.py:98`, `_anchor_display`, archive fixed-point deep-copy + giant regex) with inverted indexes.
  - **`#1326` (shared `$0` Attempt 4 offline baselines)** and **`#1325` (Continuity Cutover 2-lens design discovery)** run alongside Wave 1.
- **Wave 2 (file-disjoint parallel work after `#1314` and `#1313`):**
  - **`#1315` (under `#1312`):** Make hygiene final validation and `finish` atomic; replace the permanent session-long hygiene latch with a half-open cooldown breaker visible in spectator telemetry; pass the immutable publication cache key in `tools/curator_host/live_runner.py:476-478`; bound `_grooming_worklist` in `harness/curator/session.py:240-262` (`C-LLM-SURFACES` checked); add uniform HTTP `520–524` retries, redacted `403` refusal-class logging, and exclude valid `source_id` provenance pins from triggering `resume-degraded`.
  - **`#1328` (under `#1312`, offline measurement only):** Reuse and extend `tools/eviction_prefix_replay.py` to quantify exact avoidable cache-write savings on Attempt 4 (`169` image-omission requests / `$8.01` observed group charge) and benchmark deterministic lossless wire transcoding across Attempt 4's `41.41 GB` logged serialized request-body profile (`~95.9%` base64 image data); add `tools/eviction_prefix_replay.py` to `docs/documentation.md#from-code-to-its-documents`.

### Coordinated `S-MIGRATION` Continuity Cutover (`#1316`, `#1317`, `#1318`, `#1319` — after `#1325` owner decision and `#1326` baselines)

Landing these four leaves in ONE coordinated `S-MIGRATION` cutover publishes a single coherent working-state (`player-working-state/4`), briefing, and host-telemetry (`player-host/18`, `telemetry_version: 18`) contract and migrates its live producers, spectator consumers, `C-LLM-SURFACES` projections, exposure/evaluation readers, and isolated historical readers together as required by `S-MIGRATION`. Section 5 specifies the `#1325` discovery findings, corrected disjoint worker split, frozen interfaces, and concrete owner decision options.

- **Worker 1 slice (`tools/player_host/knowledge.mjs`, `tools/knowledge_export.py`, `tools/curator_host/prompt.md`, knowledge-only unit tests `tools/player_host/test/knowledge-delivery.test.mjs`, `tests/test_knowledge_export.py`):**
  - **`#1316` (Living Handbook Directory & typed printed-ID telemetry):** Mechanical `part_of` article-hub projection (`<= 8` hubs, cycle-safe bounded traversal supporting 2–3-hop disclosure) plus wider ranked `memory_map` topic directory (up to `~12` topics per scope with deterministic orphan access when `part_of` edges are absent), deterministic ranking of flagged and world-bound World Situation rows, proactive curator admission/hygiene prompt cues, bounded serialized briefing output `<= 24,000` JavaScript characters, and typed `printed` briefing-ID categories flowing into `knowledge-delivery`.
  - **`#1317` (Stale-premise briefing grouping):** Fix `tools/knowledge_export.py` so stale `state_key` targets resolve to their ended/replaced public history IDs (preserving withholding/branch/scope boundaries and [the no-belief-value rule](../decisions/owner-decisions.md#no-belief-value-in-the-fact-store)), group stale dependents under their shared failed premise in `knowledge.mjs` alongside current applicability and superseding evidence instead of repeating stale derivatives independently, and surface unlinked completion candidates via disclosure-safe ranking seeds (Option A) or explicit derived candidate relations (Option C), verified on Attempt 4 replay for both stale-row reduction and completion exposure.
- **Worker 2 slice (`schemas/player-working-state.schema.json`, `tools/player_host/{working-state,host,run}.mjs`, `tools/player_working_state.py`, `tools/endurance_eval.py`, `tools/memory_measure.py`, `tools/strategic_planning_probe.py`, `tools/source_index.py`, `tools/evidence.py`, `tools/campaign_resume.py`, `harness/viewer/`, `harness/historical/{working_state,archive,evaluation}.py` + `player-working-state-v3.schema.json`, `data/evaluation/archive-sessions.json`, `web/app/` except `contracts.js`, and working-state/viewer/eval unit tests):**
  - **`#1318` (Minimal Campaign Horizon):** Optional player-authored strategic horizon field inside `player-working-state/4` (settled by the `#1325` owner decision relative to the 6 December and 9 December working-state rulings) with event-driven strategic review decoupled from image-pressure cuts.
  - **`#1319` (Progress watermarks & ephemeral interaction episode):** Host-owned fallible per-item progress counters (`decisions`, `rewrites`, `cuts`, updated at commit points with live accrued delta included in mid-window watermarks without mutating earlier messages; player judges stall) plus recurring action/intent/source cues and one auto-expiring player-owned `episode` slot inside `player-working-state/4` (zero harness modal handlers).
  - **Historical & Resume boundary:** Register sealed Attempt 4 (`player-working-state/3` + `player-host/17` under `campaign-run/19`) in `data/evaluation/archive-sessions.json` and update `harness/historical/evaluation.py` so sealed `telemetry_version: 17` / `player-working-state/3` runs dispatch cleanly to isolated historical readers even while `campaign-run/19` remains current; specify explicit offline conversion or clean-retirement handling for any pre-cutover `/3` lineage checkpoint in `tools/campaign_resume.py`.
- **Lead slice:** Single writer for approving the frozen cross-worker interface specs before branching, updating `harness/contracts.py`, generated `web/app/contracts.js`, `tools/campaign_player.py`, `harness/trace/projection.py`, `harness/evaluation/core/sources.py`, cross-boundary integration tests (`tools/player_host/test/{update-plan.test.mjs,briefing-replay.mjs,context-cut.test.mjs}`, `tests/test_player_host_contract.py`, `tests/test_live_path_dress_rehearsal.py`), and contract/operations/guide docs (`docs/contracts/{player-host,player-host-telemetry,llm-surfaces,spectator-view}.md`, `docs/operations/campaign-run.md`, `docs/player-guide.md`). Reconcile `#1316`–`#1319` issue briefs before branching workers.

### Subsequent batches (`#1320`, `#1327`, `#1329`, and trigger-gated `#1321`)

- **`#1320` (Foreground visual economics implementation):** After `#1328` and the Continuity Cutover land, implement the validated joint curator/image compaction scheduler (`host.mjs`, `harness/curator/runner.py`, strict byte-prefix stability between compaction boundaries) and deterministic lossless wire projection (preserving exact original PNG bytes, SHA-256 hashes, and click-coordinate authority on disk).
- **`#1327` (Structured `player_hint`, separate hint-resolution records, and delayed outcomes):** Separate contract batch (`player-ports`, `harness/player_tools.py`, `harness/application.py`, `harness/player/journal.py`, `harness/player_view.py`, `harness/trace/projection.py`, `curator-knowledge`, `delivered-knowledge`, viewer) extending `player_hint` with optional `about: [fact_id | state_key]` and `kind: dispute | question | lesson`, storing per-hint curator editorial resolutions in a separate hint-keyed record/ledger strictly outside `curator-fact/8` ([no-belief-value rule](../decisions/owner-decisions.md#no-belief-value-in-the-fact-store)), and tracking a cross-window unresolved delayed-outcome question queue seeded strictly by player hints and resolved strictly by in-window cited facts (mechanically excluding evaluator-only memorial and final-save data).
- **`#1329` (under `#457`, derived entity views):** Build derived entity-centered spatial and social reference-frame views over existing `state_keys` and `anchors` after the Continuity Cutover, introducing zero premature persistent entity-graph schema.
- **`#1321` (Trigger-gated `20,000`-article engine):** Deferred per [the 12 December 2026 owner decision](../decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12) until a single study approaches `~400` curated articles (`~10x` Attempt 4) or the owner separately authorizes a cross-world reusable library:
  - Derived SQLite + FTS5 read model over immutable Git authority (shared by player, curator, hygiene neighborhoods, and viewer), also removing corpus-wide briefing assembly scans.
  - **Transitive incremental validation closure `C(Delta)`:** Compute the full transitive set of affected records across dependency chains (matching `harness/curator/check.py:437` review-flag propagation and `harness/curator/check.py:709` acyclicity checks), applicable state-key, scope, and branch changes; require exact equivalence to full validation and fall back to full validation whenever the affected set cannot be cleanly established.
  - Compact publication descriptors replacing monolithic `delivered-knowledge.json` copies, removing the `16 MiB` viewer/evaluator ceiling and base64 IPC timeout.

---

## 4. Verification metrics (offline-first before live play)

`#1326` and `#1328` establish the shared `$0` offline Attempt 4 baselines (`tools/knowledge_retrieval_benchmark.py`, `tools/player_host_replay_benchmark.py`, `tools/eviction_prefix_replay.py`, `tools/strategic_planning_probe.py`, `tools/endurance_eval.py`); downstream implementation leaves (`#1316`–`#1320`, `#1327`) verify against those baselines before any separately approved live admission (`#1320` consumes both `#1326` and `#1328`):

| Capability | Primary offline / replay measure |
| --- | --- |
| Scaling (`#1314`, `#1321`) | Publication, validation, adoption, and cut latency plus peak RSS vs. records and tag count |
| Navigation (`#1316`) | Dropped-article briefings, briefing character budget (`<= 24,000` JS chars), and judged `Hit@5` on replay |
| Belief revision (`#1317`, `#1327`) | Stale-dependent exposure ratio and completion-outcome exposure after superseding evidence lands |
| Foreground economics (`#1328`, `#1320`) | Matched-replay cache-write reduction, serialized request bytes, and prefix-stability test pass rate |
| Continuity & stalls (`#1318`, `#1319`) | Layer-2 commitment progression, decisions spent recovering interrupted interactions, and false-stall rate |

---

## 5. Continuity Cutover discovery blueprint (`#1325`, ready for owner decision)

Read-only repository and sealed-Attempt-4 (`aa0683c3`, `0` visual PNG reads, `$0.00`) discovery over `main` (`6aafcd37`, audited alongside [the Attempt 4 deep-dive audit](../acceptance/2026-12-12-attempt-4-deep-dive-and-scaling-audit-1304.md)) surfaced four verified structural findings that shape the Continuity Cutover before implementation:

### 5.1 Directly verified repository and sealed-evidence findings

1. **Export projection root cause of the `420:4` stale-exposure ratio:** In stored `v189` (`facts.jsonl`), the ended premise `frances-cattail-job-accepted` (`state_key: frances-cattail-job`, ended at `v45` citing `0d9d...-41622`) is explicitly referenced in `depends_on` and `stale_citations: ["frances-cattail-job"]` by all four stale synthesis derivatives (`cattail-count-against-frances-request`, `forest-consume-view-cattail-job-gap`, `post-trade-seventeen-stalks-against-cattail-job`, `forest-eighteen-stalks-against-cattail-job`). However, `tools/knowledge_export.py:595` drops `depends_on` edges whose target `state_key` has no current delivered reading, and `tools/knowledge_export.py:654` intersects `stale_citations` with public history record IDs (dropping the state key because the archived record ID is `frances-cattail-job-accepted`). Delivered briefings therefore receive `needs_review: true` with `stale_citations: []`, pinning all four derivatives at priority 1 in every post-`v45` briefing (`420` appearances across `105` post-`v45` briefings vs. `4` appearances of unlinked `frances-cattail-jelly-job-completed`, whose archived premise entry has empty `successor_ids` and `sources` and shares only stored retirement citation `0d9d...-41622`). Restoring the stale history ID in `tools/knowledge_export.py` enables grouping; surfacing unlinked completion outcomes additionally requires either a disclosure-safe ranking seed from premise text/tags (Option A) or a derived shared-evidence candidate relation distinct from certified successors (Option C).
2. **Zero `part_of` edges in sealed `v189`:** Across all `831` stored records (`732` current, `38` current articles), `v189` contains `0` `part_of` edges (`30` `see_also`, `25` `depends_on`). Delivered `v189` spans `14` game-wide and `29` world-bound first-tag topics (stored `v189`: `18` and `30`) while `knowledge.mjs:740-755` prints only top `2` topics per scope. A hierarchy-only hub projector would render nothing on Attempt 4 unless paired with a wider ranked topic directory, deterministic World Situation ranking, and orphan access.
3. **Working-state consumer inventory and Attempt 4 churn clarification:** `harness/player/working_state.py` does not exist; the live working-state surface spans `schemas/player-working-state.schema.json`, `tools/player_working_state.py`, `tools/endurance_eval.py`, `tools/memory_measure.py`, `tools/strategic_planning_probe.py`, `tools/source_index.py`, `tools/evidence.py`, `tools/campaign_resume.py`, `harness/viewer/working_state.py`, `harness/historical/{working_state,archive,evaluation}.py` (currently reading `/2` only; sealed `/3` + `telemetry_version: 17` under `campaign-run/19` require explicit `data/evaluation/archive-sessions.json` registration and historical-dispatch routing), `harness/contracts.py`, `web/app/contracts.js`, and `web/app/{continuity,records,diagnostics}.js`. Additionally, Attempt 4's `p26`/`p29` counts (`52`/`61`) were total commits (`25`/`33` `update_plan` + `27`/`28` host `cut` bumps); actual content rewrites (`text`/`status`/`ready_when` changes) were `15` and `30`. All `135/135` applied cuts involved `image_peak` (`109` alone, `26` with `high_mark`), and the largest digest-bound canonical working state across all `278` sealed commits was `1,989 B` (`S02 working-state-commits/v73.json`) against the `16,384 B` cap.
4. **Printed briefing-ID telemetry overhead and exposure readers:** Current `knowledge-delivery.fact_ids` includes every cited fact of listed articles (`1,475` excess ID memberships across `140` Attempt 4 briefings), forcing `tools/endurance_eval.py` to duplicate `knowledge.mjs`'s 3-per-row rule and `harness/viewer/` to re-parse redacted text, while `tools/memory_measure.py:772` also reads `fact_ids` and `article_ids` to credit exposure. Across all `140` sealed briefings, the existing three ID arrays serialize to `593,921 B`; replacing them with the typed `printed` shape in §5.2 serializes to `740,091 B` (`+146,170 B`, with empty `handbook` and `stale_premises` arrays), compared to `+562,906 B` for appending a redundant flat `printed_ids` array including read pointers. (`docs/contracts/player-host-telemetry.md:27-33,57` also still cites telemetry version `16` despite live `host.mjs:1640` emitting `17`; the cutover aligns both at `18`.)

### 5.2 Frozen cross-worker interfaces (approved by lead before branching)

1. **`boardSeeds(state) -> {ids: Set<string>, text: string}` (implemented by Worker 2 in `working-state.mjs`; consumed by Worker 1 in `knowledge.mjs` and Worker 2 in `host.mjs`):** `ids` remains strictly confined to earned fact/state-key `refs` (never `source_ids`); `text` draws from active item text, parked item text + `ready_when`, and any approved strategic horizon prose (falling back to `situation` when empty) while excluding ephemeral `episode` prose from tactical ranking.
2. **`planProjection(state, evidence, maxChars) -> object` (implemented by Worker 2 in `working-state.mjs`; consumed by Worker 1 in `knowledge.mjs`):** Preserves the `16,384 B` canonical cap and `4,000`-character briefing reservation; clipping preserves item IDs, readiness, and premise status before truncating horizon or episode prose.
3. **Typed `printed` telemetry payload (implemented by Worker 1 in `knowledge.mjs`; carried via `host.mjs:1517` spread; consumed by Worker 2 in `tools/endurance_eval.py`, `tools/memory_measure.py`, and `harness/viewer/`):**
   ```jsonc
   "printed": {
     "world": ["<id>"],
     "world_compact": ["<id>"],
     "leads": ["<article_id>"],
     "index": ["<id>"],
     "article_fact_ids": {"<article_id>": ["<fact_id>"]},
     "read_ids": {"world": ["<id>"], "tactical": ["<id>"]},
     "handbook": ["<hub_article_id>"],
     "stale_premises": [{"premise_id": "<id>", "dependent_ids": ["<id>"]}]
   }
   ```
   Applies to `kind: "briefing"` `knowledge-delivery` events (`delta`/on-demand deliveries retain their exact delivered IDs), derived strictly from the final fitted `<= 24,000` JS-char briefing, credited only on settled delivered requests, with working-state prose redacted in telemetry. Exposure readers (`endurance_eval.py`, `memory_measure.py`, viewer) explicitly separate full-prose rows (`world`, `leads`, `index`, `article_fact_ids`), compact rows (`world_compact`), and read pointers (`read_ids`, `handbook`, `stale_premises`).

### 5.3 Converged `#1319` mechanics and `#1327` decoupling contract

- **`#1319` progress counters, watermark cues & ephemeral episode (`player-working-state/4`):**
  - Each `item` gains host-owned `"progress": {"decisions": uint, "rewrites": uint, "cuts": uint}` (never accepted as `update_plan` input; persisted only at commit points `update_plan`/`cut`/`handoff`/`finish`). `decisions` counts settled successful logical decisions while active; `rewrites` increments only when `text`, `status`, or `ready_when` changes; `cuts` counts survived applied cuts. When a watermark notice fires between commits, it appends the live in-memory accrued delta since the last commit plus bounded recurring action, intent, and source-digest cues as a new tail notice without mutating any earlier message in the prompt prefix. Fallible observation only: the player judges whether progress is stalled.
  - Strategic review notices remain event-driven (never an `every_decisions` timer): keep pre-cut watermark opportunistic without delaying cuts (preserving jump-past), and trigger independent game-neutral notices on item `done`/`dropped`, no active item, Resume, premise invalidation, or material recurrence—decoupled from `image_peak` pressure.
  - One nullable player-owned `"episode": null | {"text": "<= 320 UTF-8 B>", "cut_age": 0 | 1}` slot. Under `update_plan`'s full-replacement contract, passing a non-empty string sets `episode` with `cut_age: 0`, and passing `null` or omitting `episode` clears it. Host advances `cut_age` `0 -> 1` on one applied cut and clears on the next cut, active-item change, explicit clear, or lifecycle termination. Strictly game-neutral reminder to re-observe; zero modal/crafting classifiers.
- **`#1327` boundary (decoupled from Continuity Cutover):**
  - Continuity Cutover touches zero of `player_hint`, `player-hint/1`, `player-ports`, `harness/player_tools.py`, `harness/player/journal.py`, `harness/curator/window.py`, `harness/curator/session.py`, `curator-knowledge/7`, or `curator-fact/8`.
  - `#1327` stores per-hint curator editorial outcomes in a separate hint-keyed record (`hint_resolution`, avoiding name collision with history `"disposition"`): `{hint_id, about: [fact_id | state_key], outcome: incorporated | unsupported | duplicate | deferred | open, publication_version, fact_ids}`. Nothing is attached to `curator-fact/8`, validators, dependency rules, or retrieval weights; `incorporated` must reference an independently gate-accepted publication, and a player dispute never auto-marks a fact `contested`.
  - Delayed-outcome questions stay in a bounded cross-window queue seeded strictly from player hints and resolved strictly by curator facts citing in-window frames (mechanically barring `harness/evaluation/**`, memorials, and final saves from curator workspaces and manifests).

### 5.4 Owner decisions required to unlock `#1316`–`#1319` and `#1327`

Three concrete choices are ready for owner sign-off (all preserving `P-GENERALITY`, `ADR 006`, `S-MIGRATION`, `C-SPECTATOR`, `C-LLM-SURFACES`, and the no-belief-value rule). Note that every option in Decision 2 includes `#1319`'s host-owned `progress` counters, `episode` slot (`<= 320 UTF-8 B`), recurring action/intent/source watermark cues, and event-driven strategic-review notices, and references both the [6 December flat working-state ruling](../decisions/owner-decisions.md#strategic-planning-working-state-cutover-1223-2026-12-06) and the [9 December working-state/3 four-layer ruling](../decisions/owner-decisions.md#wave2-1285-working-state-v3-world-articles-and-177-2026-12-09):

| Decision | Recommended option | Alternatives | Technical trade-off |
| --- | --- | --- | --- |
| **1. `#1316` Living Handbook & `#1317` Stale-Premise Projection** | **Option A:** Mechanical `part_of` hub projection (`<= 8` hubs, 2–3-hop disclosure) + wider ranked `memory_map` (`<= 12` topics/scope with orphan access) + deterministic flagged/world-bound World Situation ranking + curator prompt cues + `knowledge_export.py` stale-`state_key` -> history-ID mapping (reusing `delivered-knowledge/6`'s existing history-ID field) + premise-text/tag BM25 ranking seed for unlinked completion facts + typed `printed` telemetry (`player-host/18`). **No** separate pinned/live-index hygiene pocket. | **Option B:** Add an explicit curator-maintained pinned/live-index hygiene pocket inside the `24,000`-char briefing.<br>**Option C:** Also bump `delivered-knowledge/7` to export derived shared-retirement-evidence candidate links (distinct from certified successors) alongside stale-premise grouping. | Option A fixes stale-premise grouping directly with existing history-ID semantics and avoids spending hygiene turns on a manual index that can drift into stale privileged text; Option C guarantees a structural link to unlinked completion outcomes if `#1326` offline replay shows BM25 ranking seeds miss them. |
| **2. `#1318` Campaign Horizon in `player-working-state/4` (alongside `#1319` `progress` + `episode` + notices)** | **Option A:** Narrow the 6 December / 9 December rulings by adding **one optional player-authored `aim`** (`null \| string <= 320 UTF-8 B`, unchanged by lifecycle summaries), keeping flat 0–6 `items` (at most 1 `active`) with zero `projects` collection or hierarchy. | **Option B:** Add a flat `aims` list (`0..3`, `id: a<n>`, `text <= 160 B`, no aim->item edges or `projects`).<br>**Option C:** Defer `#1318`'s horizon field to a later batch (keeping `#1318` open in `Backlog`) and ship only `#1319`'s `progress`, `episode`, and decoupled strategic-review notices in `player-working-state/4`. | Option A separates persistent multi-day strategic purpose from tactical `situation` churn without introducing multi-item horizon bookkeeping or hierarchy; Option B supports up to 3 concurrent horizons; Option C isolates `#1319` + `#1316`/`#1317` lift before adding any horizon prose. |
| **3. `#1327` Editorial Separation & Delayed-Outcome Boundary** | **Option A:** Approve the decoupled `#1327` boundary now — Continuity Cutover leaves `player_hint`, `player-ports`, and `curator-fact/8` untouched, and `#1327` lands next as its own `S-MIGRATION` batch with a separate hint-keyed `hint_resolution` ledger and in-window-only delayed-outcome queue barring evaluator memorials/saves. | **Option B:** Hold `#1327`'s contract specification open (do not approve its schema shape yet) and re-run focused discovery for `#1327` after Continuity Cutover offline replay completes. | Option A settles the architectural firewall now so `#1327` can proceed cleanly right after Continuity Cutover; Option B defers `#1327` contract sign-off until Continuity Cutover replay evidence is in hand. |
