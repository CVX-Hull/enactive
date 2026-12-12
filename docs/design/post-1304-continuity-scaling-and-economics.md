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
  - **`#1313` (under `#143`):** Clear `<canvas>` in `web/app/watch.js:86` before compositing every frame so alpha-`0` overmap pixels render cleanly on black; stream/tail `host.jsonl` past `16 MiB` in `harness/viewer/telemetry.py:818-819` and `views.py`; add rendered DOM parity assertions to `tools/spectator_probe.cjs` (shared Chromium parity check for all later cutovers); add `tools/spectator_probe.cjs` to `docs/documentation.md#from-code-to-its-documents`.
  - **`#1314` (under `#1312`):** Pure scaling — lift/replace the `1 MiB` `source-index.json` preflight cap in `tools/campaign_package.py:187-195`; replace eager full-tag materialization in `harness/curator/gate.py:192-252` with lazy `PinnedHistory` reads; replace quadratic loops (`_draw_record` at `tools/knowledge_export.py:98`, `_anchor_display`, archive fixed-point deep-copy + giant regex) with inverted indexes.
  - **`#1326` (shared `$0` Attempt 4 offline baselines)** and **`#1325` (Continuity Cutover 2-lens design discovery)** run alongside Wave 1 (with `#1322` coding-agent calibration suites 1–3 on included quota).
- **Wave 2 (file-disjoint parallel work after `#1314` and `#1313`):**
  - **`#1315` (under `#1312`):** Make hygiene final validation and `finish` atomic; replace the permanent session-long hygiene latch with a half-open cooldown breaker visible in spectator telemetry; pass the immutable publication cache key in `tools/curator_host/live_runner.py:476-478`; bound `_grooming_worklist` in `harness/curator/session.py:240-262` (`C-LLM-SURFACES` checked); add uniform HTTP `520–524` retries, redacted `403` refusal-class logging, and exclude valid `source_id` provenance pins from triggering `resume-degraded`.
  - **`#1328` (under `#1312`, offline measurement only):** Reuse and extend `tools/eviction_prefix_replay.py` to quantify exact avoidable cache-write savings on Attempt 4 (`169` image-omission requests / `$8.01` observed group charge) and benchmark deterministic lossless wire transcoding across Attempt 4's `41.41 GB` logged serialized request-body profile (`~95.9%` base64 image data); add `tools/eviction_prefix_replay.py` to `docs/documentation.md#from-code-to-its-documents`.

### Coordinated `S-MIGRATION` Continuity Cutover (`#1316`, `#1317`, `#1318`, `#1319` — after `#1325` owner decision and `#1326` baselines)

Landing these four leaves in ONE coordinated `S-MIGRATION` cutover publishes a single coherent working-state (`player-working-state/4`), briefing, and host-telemetry contract and migrates its live producers, spectator consumers, `C-LLM-SURFACES` projections, and isolated historical readers (`harness/historical/working_state.py`) together as required by `S-MIGRATION`:

- **Worker 1 slice (`tools/player_host/knowledge.mjs`, `tools/endurance_eval.py`, `tools/curator_host/prompt.md`):**
  - **`#1316` (Living Handbook Directory & printed-ID telemetry):** Activate `part_of` Hub / Map-of-Content hierarchy plus proactive curator handbook/index cues (and any `#1325`-approved pinned/live-index hygiene pocket), widen `memory_map` (`2 -> ~12` topics), rank flagged/world-bound World Situation rows deterministically, keep serialized briefing output `<= 24,000` JavaScript characters, and emit printed briefing IDs for `tools/endurance_eval.py`.
  - **`#1317` (Stale-premise briefing grouping):** Distinguish *observed fact*, *inferred dependent*, *current applicability*, and *superseding evidence*; group stale dependents under their failed premise alongside current evidence instead of repeating stale derivatives independently (preserving [the no-belief-value rule](../decisions/owner-decisions.md#no-belief-value-in-the-fact-store)).
- **Worker 2 slice (`tools/player_host/host.mjs`, `working-state.mjs`, `harness/player/`, `harness/historical/working_state.py`, `harness/viewer/`, `web/`):**
  - **`#1318` (Minimal Campaign Horizon):** Optional player-owned `aims`/`projects` inside `player-working-state/4` (explicitly settling the 6 December flat working-state intersection in `#1325`) with event-driven strategic review decoupled from image-pressure cuts.
  - **`#1319` (Progress watermarks & ephemeral interaction episodes):** Fallible pre-cut per-commitment decision/rewrite counters and recurring action/intent/source cues (player judges stall) plus a tiny, auto-expiring player-owned interaction episode slot inside `player-working-state/4` (no harness modal handler).
- **Lead slice:** Single writer for `docs/contracts/player-host.md`, `docs/contracts/llm-surfaces.md`, `docs/player-guide.md`, and the shared `boardSeeds` boundary.

### Subsequent batches (`#1320`, `#1327`, `#1329`, and trigger-gated `#1321`)

- **`#1320` (Foreground visual economics implementation):** After `#1328` and the Continuity Cutover land, implement the validated joint curator/image compaction scheduler (`host.mjs`, `harness/curator/runner.py`, strict byte-prefix stability between compaction boundaries) and deterministic lossless wire projection (preserving exact original PNG bytes, SHA-256 hashes, and click-coordinate authority on disk).
- **`#1327` (Structured `player_hint`, bounded curator dispositions, and delayed outcomes):** Separate contract batch (`player-ports`, `harness/player_tools.py`, `curator-knowledge`, `delivered-knowledge`, viewer) extending `player_hint` with optional `about: [fact_id | state_key]` and `kind: dispute | question | lesson`, bounded curator editorial dispositions kept strictly outside fact belief values ([no-belief-value rule](../decisions/owner-decisions.md#no-belief-value-in-the-fact-store)), and a cross-window unresolved delayed-outcome question queue (never injecting evaluator-only memorial data).
- **`#1329` (under `#457`, derived entity views):** Build derived entity-centered spatial and social reference-frame views over existing `state_keys` and `anchors` after the Continuity Cutover, introducing zero premature persistent entity-graph schema.
- **`#1321` (Trigger-gated `20,000`-article engine):** Deferred per [the 12 December 2026 owner decision](../decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12) until a single study approaches `~400` curated articles (`~10x` Attempt 4) or the owner separately authorizes a cross-world reusable library:
  - Derived SQLite + FTS5 read model over immutable Git authority (shared by player, curator, hygiene neighborhoods, and viewer), also removing corpus-wide briefing assembly scans.
  - **Transitive incremental validation closure `C(Delta)`:** Compute the full transitive set of affected records across dependency chains (matching `harness/curator/check.py:437` review-flag propagation and acyclicity checks), applicable state-key, scope, and branch changes; require exact equivalence to full validation and fall back to full validation whenever the affected set cannot be cleanly established.
  - Compact publication descriptors replacing monolithic `delivered-knowledge.json` copies, removing the `16 MiB` viewer/evaluator ceiling and base64 IPC timeout.

---

## 4. Verification metrics (offline-first before live play)

`#1326` and `#1328` establish the shared `$0` offline Attempt 4 baselines (`tools/knowledge_retrieval_benchmark.py`, `tools/player_host_replay_benchmark.py`, `tools/eviction_prefix_replay.py`, `tools/strategic_planning_probe.py`, `tools/endurance_eval.py`); downstream implementation leaves (`#1316`–`#1320`, `#1327`) verify against those baselines before any separately approved live admission (`#1320` consumes both `#1326` and `#1328`):

| Capability | Primary offline / replay measure |
| --- | --- |
| Scaling (`#1314`, `#1321`) | Publication, validation, adoption, and cut latency plus peak RSS vs. records and tag count |
| Navigation (`#1316`) | Dropped-article briefings, briefing character budget (`<= 24,000` JS chars), and judged `Hit@5` on replay |
| Belief revision (`#1317`, `#1327`) | Stale-dependent exposure ratio after superseding evidence lands |
| Foreground economics (`#1328`, `#1320`) | Matched-replay cache-write reduction, serialized request bytes, and prefix-stability test pass rate |
| Continuity & stalls (`#1318`, `#1319`) | Layer-2 commitment progression, decisions spent recovering interrupted interactions, and false-stall rate |
