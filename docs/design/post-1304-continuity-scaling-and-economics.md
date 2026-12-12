---
owner: lead
status: active
review_trigger: "Continuity Cutover (#1316-#1319), #1320, or #1327 lands on main, per-study sealed knowledge is revised (#1321), or player-host, player-working-state, delivered-knowledge, curator-knowledge, or spectator-view schemas change."
---

# Post-#1304 player continuity, corpus scaling, and foreground economics (`#1312`)

## At a glance

- **Question.** How should Enactive convert `#1304` Attempt 4's `76.544` in-game hours (`10.90` wall-hours) of operational continuity (`aa0683c3`, `e3ef8f8c`) into cumulative progress, eliminate demonstrated corpus/curator scaling cliffs, and reduce avoidable foreground spend without weakening `P-GENERALITY`, `ADR 006`, or `C-SPECTATOR`?
- **Answer.** Disjoint Wave 1–2 `$0.00` stabilization, scaling, hygiene, baseline, and benchmark leaves (`#1313`, `#1314`, `#1315`, `#1322`, `#1326`, `#1328`) are merged on `main` (`e761e226`), and `#1325` is settled by the [12 December 2026 Continuity Cutover owner decision](../decisions/owner-decisions.md#continuity-cutover-and-editorial-separation-1325-2026-12-12). Next: land ONE coordinated `S-MIGRATION` Continuity Cutover (`#1316`–`#1319`: `delivered-knowledge/7`, `player-working-state/4`, `player-host/18`, `spectator-view/12` if extended or `/11`-compatible projection); follow with foreground visual economics (`#1320`, starting from `#1328`'s `59/20` + lossless WebP route-verified candidate), decoupled `#1327` (`player_hint` + `hint_resolution` + delayed-outcome queue), and `#457` derived entity views (`#1329`); keep `#1321` (SQLite/FTS5 + incremental gate) trigger-gated.
- **Unknown.** End-to-end latency and memory of `#1321` at `20,000` articles (projections extrapolate microbenchmarks); provider TTFB, live cut-timing shifts under `59/20`, and route WebP compatibility (`#1320`); and live progression lift of `#1316`–`#1319` (`aim`, `episode` 1-cut TTL, recurrence cues) beyond offline counterfactual replay.
- **Decision needed.** None for `#1316`–`#1320` or `#1327` (`$0.00` engineering settled by [12 December 2026 Continuity Cutover decision](../decisions/owner-decisions.md#continuity-cutover-and-editorial-separation-1325-2026-12-12)). Per-study sealed knowledge stays in force ([12 December 2026 backlog decision](../decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12)), and any paid live play requires separate finite `C-SPEND` approval.

[Outcome #1312](https://github.com/CVX-Hull/enactive/issues/1312) · [Parent #445](https://github.com/CVX-Hull/enactive/issues/445) · [Spectator defect #1313](https://github.com/CVX-Hull/enactive/issues/1313) · [Discovery #1325](https://github.com/CVX-Hull/enactive/issues/1325) · [Attempt 4 scaling audit](../acceptance/2026-12-12-attempt-4-deep-dive-and-scaling-audit-1304.md) · [H2-2026 research](../research-corpus-scaling-and-long-horizon-mechanisms.md)

---

## 1. Current baseline on `main` (`e761e226`)

Live contracts on `main`: `campaign-run/19`, `player-host/17`, `player-working-state/3`, `lineage-head/3`, `lineage-config/2`, `spend-authorization/3`, `curator-knowledge/7`, `curator-fact/8`, `curator-gate/3`, `curator-runner-config/4`, `delivered-knowledge/6`, `player-knowledge/5`, `operational-notes/2` (live delivery OFF), `sleep-consolidation/2`, `endurance-eval/3`, `strategic-planning-probe/2`, and `spectator-view/11`. Wave 1–2 `$0.00` leaves `#1313` (PR `#1331`), `#1326` (PR `#1332`), `#1314` (PR `#1333`), `#1328` (PR `#1335`), `#1315` (PR `#1336`), and `#1322` (PR `#1337`) are merged and closed.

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

### Coordinated `S-MIGRATION` Continuity Cutover (`#1316`, `#1317`, `#1318`, `#1319` — approved by `#1325` owner decision)

Landing these four leaves in ONE coordinated `S-MIGRATION` cutover publishes a single coherent working-state (`player-working-state/4`), delivered-knowledge (`delivered-knowledge/7`), briefing, and host-telemetry (`player-host/18`, `telemetry_version: 18`) contract and migrates its live producers, spectator consumers, `C-LLM-SURFACES` projections, exposure/evaluation readers, and isolated historical readers together as required by `S-MIGRATION`. Section 5 specifies the `#1325` verified evidence, corrected disjoint worker split, frozen interfaces, and settled owner decisions.

- **Worker 1 slice (`tools/player_host/knowledge.mjs`, `tools/knowledge_export.py`, `tools/curator_host/prompt.md`, knowledge-only unit tests `tools/player_host/test/knowledge-delivery.test.mjs`, `tests/test_knowledge_export.py`):**
  - **`#1316` (Living Handbook Directory & typed printed-ID telemetry):** Mechanical **1-level flat** `part_of` article-hub projection (`<= 8` hubs; deferring 2–3-hop hub trees until scale demands them) plus wider ranked `memory_map` topic directory (up to `12` topics per scope with deterministic orphan access when `part_of` edges are absent), deterministic ranking of flagged and world-bound World Situation rows, proactive curator admission/hygiene prompt cues, bounded serialized briefing output `<= 24,000` JavaScript characters (no manual pinned/live-index hygiene pocket), and typed `printed` briefing-ID categories flowing into `knowledge-delivery`.
  - **`#1317` (Stale-premise briefing grouping & `delivered-knowledge/7` candidate links):** Fix `tools/knowledge_export.py` so stale `state_key` targets resolve to their ended/replaced public history IDs (preserving withholding/branch/scope boundaries and [the no-belief-value rule](../decisions/owner-decisions.md#no-belief-value-in-the-fact-store)), export derived `end_citations` shared-retirement-evidence candidate links on `delivered-knowledge/7` history entries (explicitly distinct from certified `superseded_by` successors), and group stale dependents under their shared failed premise in `knowledge.mjs` alongside current applicability and superseding/candidate completion evidence, verified on Attempt 4 replay for both stale-row reduction and completion exposure.
- **Worker 2 slice (`schemas/player-working-state.schema.json`, `tools/player_host/{working-state,host,run}.mjs`, `tools/player_working_state.py`, `tools/endurance_eval.py`, `tools/memory_measure.py`, `tools/strategic_planning_probe.py`, `tools/source_index.py`, `tools/evidence.py`, `tools/campaign_resume.py`, `harness/viewer/`, `harness/historical/{working_state,archive,evaluation}.py` + `player-working-state-v3.schema.json`, `data/evaluation/archive-sessions.json`, `web/app/` except `contracts.js`, and working-state/viewer/eval unit tests):**
  - **`#1318` (Minimal Campaign Horizon):** Single optional player-authored `aim` (`null | string <= 320 UTF-8 B`, unchanged by lifecycle summaries) inside `player-working-state/4` keeping flat `0..6` `items` (`<= 1` active) and zero `projects`/hierarchy, with event-driven strategic review decoupled from image-pressure cuts.
  - **`#1319` (Progress watermarks & ephemeral interaction episode):** Host-owned fallible per-item progress counters (`decisions`, `rewrites`, `cuts`, updated at commit points with live accrued delta included in mid-window watermarks without mutating earlier messages; player judges stall) plus event-driven game-neutral **multi-action recurrence cues** (low-noise multi-action cycle detection avoiding single-key travel false positives) and one provisional 1-cut auto-expiring player-owned `episode` slot (`<= 320 UTF-8 B`) inside `player-working-state/4` (zero harness modal handlers).
  - **Historical & Resume boundary:** Register sealed Attempt 4 (`player-working-state/3` + `player-host/17` under `campaign-run/19`) in `data/evaluation/archive-sessions.json` and update `harness/historical/evaluation.py` so sealed `telemetry_version: 17` / `player-working-state/3` runs dispatch cleanly to isolated historical readers even while `campaign-run/19` remains current; specify explicit offline conversion or clean-retirement handling for any pre-cutover `/3` lineage checkpoint in `tools/campaign_resume.py`.
- **Lead slice:** Single writer for approving the frozen cross-worker interface specs before branching, updating `harness/contracts.py`, generated `web/app/contracts.js`, `tools/campaign_player.py`, `harness/trace/projection.py`, `harness/evaluation/core/sources.py`, cross-boundary integration tests (`tools/player_host/test/{update-plan.test.mjs,briefing-replay.mjs,context-cut.test.mjs}`, `tests/test_player_host_contract.py`, `tests/test_live_path_dress_rehearsal.py`), and contract/operations/guide docs (`docs/contracts/{player-host,player-host-telemetry,curator,llm-surfaces,spectator-view}.md`, `docs/operations/campaign-run.md`, `docs/player-guide.md`). Reconcile `#1316`–`#1319` issue briefs before branching workers.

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

## 5. Continuity Cutover discovery blueprint (`#1325`, settled)

Read-only repository discovery, full-text reading of 14 primary 2026 papers ([H2-2026 research](../research-corpus-scaling-and-long-horizon-mechanisms.md)), and `$0.00` offline counterfactual simulations over sealed Attempt 4 (`aa0683c3` / `v189`, `0` visual PNG reads, audited alongside [the Attempt 4 deep-dive audit](../acceptance/2026-12-12-attempt-4-deep-dive-and-scaling-audit-1304.md) and [offline baselines](../acceptance/2026-12-12-attempt-4-offline-baselines-1326.md)) surfaced five verified empirical findings that settled the Continuity Cutover before implementation:

### 5.1 Directly verified repository, counterfactual simulation, and full-text literature findings

1. **Export projection root cause of the `420:4` stale-exposure ratio & Option C counterfactual win:** In stored `v189` (`facts.jsonl`), the ended premise `frances-cattail-job-accepted` (`state_key: frances-cattail-job`, ended at `v45` citing `0d9d...-41622`) is explicitly referenced in `depends_on` and `stale_citations: ["frances-cattail-job"]` by all four stale synthesis derivatives (`cattail-count-against-frances-request`, `forest-consume-view-cattail-job-gap`, `post-trade-seventeen-stalks-against-cattail-job`, `forest-eighteen-stalks-against-cattail-job`). Because `tools/knowledge_export.py` intersects `stale_citations` with public history record IDs, all four arrive as `stale_citations: []` (`4 -> 0`). Counterfactual simulation across all `6` unlinked retired facts in `v189` (`5` with real active completion/replacement outcomes, `1` pure drop) showed that BM25 premise-text seeding alone scored only `1/5` Rank-#1 (burying `frances-cattail-jelly-job-completed` at Rank #4 behind two stale dependents, burying `trailhead-patchwork-and-three-bandages-crafted` at Rank #5 behind four intermediate workpiece facts, and missing `morgan-inventory-at-shelter`'s locker pickups outside top-10), whereas derived `retired.events[*].end_citations` shared-retirement-evidence candidate links scored **`5/5` (100% recall, `0` false positives)**, including exact `1-for-1` matches for both the cattail job and patchwork sheet. Full-text reading of *STALE* (`arXiv:2605.06527`) and *ReTree* (`arXiv:2608.10676`) confirms that retrieval alone rarely drives stale-belief revision and structural downstream invalidation adds `+2.2–4.7 pp`.
2. **Zero `part_of` edges, `43/140` dropped-article briefings under unused char budget, and 1-level hub depth:** Across all `831` stored records (`694` active facts, `38` active articles), `v189` contains `0` `part_of` edges while `knowledge.mjs` prints only `2` topics per scope. All `140` Attempt 4 briefings peaked at `21,816` JS chars (`p50 = 19,101`; `0` hit `24,000`), yet `43/140` still dropped `1–4` articles (even at `17,451` chars) because `world_situation` hit its `~6,700`-char sub-cap. Full-text reading of *He et al.* (`arXiv:2607.17598`), *APDMem* (`arXiv:2610.02472`), and *Cochran* (`arXiv:2607.04576` v2) shows 1-level flat progressive disclosure beats deeper hierarchical routing (agents stop at the shallowest level `73.7%` of the time; middle layers add `-0.5%`; always-loaded child descriptions crowd context) and rejects a manual pinned index.
3. **Working-state consumer inventory, `situation` churn, and `aim` sizing:** `harness/player/working_state.py` does not exist; the live working-state surface spans `schemas/player-working-state.schema.json`, `tools/player_working_state.py`, `tools/endurance_eval.py`, `tools/memory_measure.py`, `tools/strategic_planning_probe.py`, `tools/source_index.py`, `tools/evidence.py`, `tools/campaign_resume.py`, `harness/viewer/working_state.py`, `harness/historical/{working_state,archive,evaluation}.py` (requiring sealed `/3` + `telemetry_version: 17` registration in `data/evaluation/archive-sessions.json`), `harness/contracts.py`, `web/app/contracts.js`, and `web/app/{continuity,records,diagnostics}.js`. Across all `278` sealed working-state commits (`max 1,989 B`), all `3` `finish` summaries overwrote `situation` with tactical save-and-quit status, while `58%` (`162/278`) of commits held `1` item (`94%` held `<= 3`, max `5` once), favoring a single optional `aim` over a multi-`aims` list.
4. **Attempt 4 stall loops (`p26`/`p29`, `33`/`43`-decision crafting cycles) and game-neutral multi-action recurrence calibration:** `p26` spanned `898` active decisions across `21` cuts (`15` total content rewrites) and `p29` spanned `1,285` active decisions across `28` cuts (`30` content rewrites across two actors). Both documented crafting loops (`33` decisions / `0` cuts, and `43` decisions / `1` cut) had `32/32` and `41/42` unique screenshot SHA-256s (evading pixel-equality `stall-detected`) and repeated 3-shape multi-action UI macro cycles. Counterfactual replay across all `6,402` Attempt 4 decisions showed naive single-key shape counting fired `806+` times on ordinary walking, whereas a game-neutral multi-action cycle cue (`>= 10/12` inputs from `<= 3` shapes, `>= 8` multi-action inputs, `>= 7` from top-2 multi-action shapes, cooldown `12`) fired only `20` times across `6,402` decisions (`0.31%`, `< 8` excluding single-repeated-key runs) while catching both loops (`decision 12/33` and `decision 14/43`). Because the 33-decision loop had `0` cuts, the cue must be event-driven, and full-text reading of *ProSPECT* (`2612.12854`, `12.03%` false-intervention floor even when LoRA-trained), *LoopRoute* (`2611.25363`, blocking increased irreversible losses), and *Progress Mirage* (`2607.25152`, `56%` self-report mirage) confirms it must stay strictly advisory and non-blocking.
5. **Printed briefing-ID telemetry overhead & Attempt 4 `player_hint` audit (`#1327`):** Replacing `knowledge-delivery`'s three ID arrays (`593,921 B` across `140` briefings, carrying `1,475` excess article-cited fact memberships) with typed `printed` categories serializes to `740,091 B` (`+146,170 B`). Separately, auditing all `20` `player_hint` records in Attempt 4 showed `15/20` (`75%`) were the player reporting stale/contradictory memory or completed missions (`14` stale disputes, `1` completion report), yet `19/20` carried `cites: []`, directly confirming the value of `#1327`'s structured `about`/`kind` fields and separate `hint_resolution` ledger.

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
  - Strategic review notices remain event-driven (never an `every_decisions` timer): keep pre-cut watermark opportunistic without delaying cuts (preserving jump-past), and trigger independent game-neutral advisory notices on item `done`/`dropped`, no active item, Resume, premise invalidation, or **material multi-action cycle recurrence** (e.g. a 12-input window with low shape entropy dominated by multi-action inputs, excluding single-repeated-key travel runs, with cooldown) — strictly non-blocking and decoupled from `image_peak` pressure.
  - One nullable player-owned `"episode": null | {"text": "<= 320 UTF-8 B>", "cut_age": 0 | 1}` slot. Under `update_plan`'s full-replacement contract, passing a non-empty string sets `episode` with `cut_age: 0`, and passing `null` or omitting `episode` clears it. Host advances `cut_age` `0 -> 1` on one applied cut and clears on the next cut, active-item change, explicit clear, or lifecycle termination. Strictly game-neutral reminder to re-observe; zero modal/crafting classifiers.
- **`#1327` boundary (decoupled from Continuity Cutover):**
  - Continuity Cutover touches zero of `player_hint`, `player-hint/1`, `player-ports`, `harness/player_tools.py`, `harness/player/journal.py`, `harness/curator/window.py`, `harness/curator/session.py`, `curator-knowledge/7`, or `curator-fact/8`.
  - `#1327` stores per-hint curator editorial outcomes in a separate hint-keyed record (`hint_resolution`, avoiding name collision with history `"disposition"`): `{hint_id, about: [fact_id | state_key], outcome: incorporated | unsupported | duplicate | deferred | open, publication_version, fact_ids}`. Nothing is attached to `curator-fact/8`, validators, dependency rules, or retrieval weights; `incorporated` must reference an independently gate-accepted publication, and a player dispute never auto-marks a fact `contested`.
  - Delayed-outcome questions stay in a bounded cross-window queue seeded strictly from player hints and resolved strictly by curator facts citing in-window frames (mechanically barring `harness/evaluation/**`, memorials, and final saves from curator workspaces and manifests).

### 5.4 Settled owner decisions unlocking `#1316`–`#1319` and `#1327`

Settled on 12 December 2026 in [Continuity Cutover and editorial separation](../decisions/owner-decisions.md#continuity-cutover-and-editorial-separation-1325-2026-12-12) (narrowing the [6 December flat working-state ruling](../decisions/owner-decisions.md#strategic-planning-working-state-cutover-1223-2026-12-06) and [9 December working-state/3 four-layer ruling](../decisions/owner-decisions.md#wave2-1285-working-state-v3-world-articles-and-177-2026-12-09) solely for `aim`, while preserving `P-GENERALITY`, `ADR 006`, `S-MIGRATION`, `C-SPECTATOR`, `C-LLM-SURFACES`, and [the no-belief-value rule](../decisions/owner-decisions.md#no-belief-value-in-the-fact-store)):

| Decision | Settled choice | Basis |
| --- | --- | --- |
| **1. `#1316` Living Handbook & `#1317` Stale-Premise Projection** | **Option C + 1-level flat hubs:** `delivered-knowledge/7` with stale-`state_key` -> history-ID mapping and derived `end_citations` shared-retirement-evidence candidate links (distinct from certified `superseded_by`), typed `printed` telemetry (`player-host/18`), wider `memory_map` (`<= 12` topics/scope with orphan access), flagged/world-bound World Situation ranking, and **1-level flat** `part_of` hubs (`<= 8`). **No** Option B manual hygiene pocket; 2–3-hop hub trees deferred. | Attempt 4 `v189` simulation: `end_citations` links hit `5/5` (`100%` recall, `0` false positives, exact `1-for-1` on cattail job and patchwork sheet) vs. `1/5` Rank-#1 for BM25 alone; full-text 2026 papers (*He et al.*, *APDMem*, *Cochran*, *STALE*, *ReTree*) favor 1-level flat disclosure and structural invalidation over deep hierarchies or manual indexes. |
| **2. `#1318` Campaign Horizon & `#1319` Progress/Stall/Episode (`player-working-state/4`)** | **Option A:** One optional player-authored `aim` (`null \| string <= 320 UTF-8 B`, unchanged by lifecycle summaries), keeping flat `0..6` `items` (`<= 1` active) and zero `projects`/hierarchy, paired with `#1319` `progress` counters, event-driven advisory **multi-action** recurrence cue, and provisional 1-cut `episode` (`<= 320 UTF-8 B`). | Attempt 4 commits: `3/3` `finish` summaries wiped `situation` with save-and-quit status while `58%` of commits held `1` item (`94% <= 3`); multi-action cycle cue caught both crafting loops (`0.31%` fire rate across `6,402` decisions vs. `806+` single-key fires); full-text *PoS*, *HIPIF*, *ProSPECT*, *LoopRoute*, and *Progress Mirage* confirm advisory external counters over blocking or zero-shot hierarchies. |
| **3. `#1327` Editorial Separation & Delayed-Outcome Boundary** | **Option A:** Approve decoupled `#1327` boundary now — Continuity Cutover leaves `player_hint`, `player-ports`, and `curator-fact/8` untouched; `#1327` lands next as its own `S-MIGRATION` batch with `about`/`kind` on `player_hint`, a separate hint-keyed `hint_resolution` ledger outside `curator-fact/8`, and an in-window-only delayed-outcome queue barring evaluator memorials/saves. | Attempt 4 `player_hint` audit: `15/20` (`75%`) hints reported stale/contradictory memory or completed missions while `19/20` had `cites: []`; full-text *ProSPECT*, *Environment-Probing Curation*, and *CUADebug* confirm separating editorial dispositions and uncertain delayed attribution from verified fact authority. |
