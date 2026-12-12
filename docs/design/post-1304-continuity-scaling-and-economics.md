---
owner: lead
status: proposed
review_trigger: "Owner authorizes starting post-#1304 implementation under #1312, revises per-study sealed knowledge to allow cross-world reuse (#1321), or modifies player-host, player-working-state, curator-knowledge, or spectator-view schemas."
---

# Post-#1304 player continuity, corpus scaling, and foreground economics (`#1312`)

## At a glance

- **Question.** After `#1304` Attempt 4 (`aa0683c3`, `e3ef8f8c`) sustained `76.544` in-game hours (`6,415` turns, `189` curator publications, `38` organic article slugs, `$44.07` settled) with zero deaths, how should Enactive convert operational continuity into cumulative progress, remove demonstrated scaling cliffs, and cut avoidable foreground spend while preserving `P-GENERALITY`, `ADR 006`, `C-SPECTATOR`, and `O(1)` live context budgets?
- **Answer (staged architecture across `#1312` and `#1313`):**
  1. **Immediate defects and imminent cliffs (`Ready` leaves `#1313`–`#1315`, `$0.00`):** Clear the spectator `<canvas>` for alpha-`0` overmap frames and stream `host.jsonl` past `16 MiB` (`#1313`); lift the `1 MiB` `source-index.json` preflight cap blocking any S04 continuation, make `gate._history` lazy, bound `_grooming_worklist`, and index `tools/knowledge_export.py` (`#1314`); make hygiene final validation + `finish` atomic with a half-open cooldown breaker, wire the missing `live_runner.py` hygiene cache key, and land transport/resume polish (`#1315`).
  2. **Player continuity and belief revision (`Backlog` leaves `#1316`–`#1319`, `$0.00` offline-first):** Activate `part_of` Hub / Map-of-Content navigation with wider `memory_map` (`2 -> ~12` topics) and ranked World Situation rows (`#1316`); group stale dependent claims under failed premises alongside superseding evidence (`420:4` fix), add structured `player_hint` (`about`/`kind`) with bounded curator dispositions, and track cross-window unresolved delayed-outcome questions (`#1317`); add a minimal player-owned campaign horizon (`aims`/`projects`) with event-driven strategic review (`#1318`); add lightweight pre-cut semantic progress watermarks, ephemeral player interaction episodes, and derived entity spatial/social views (`#1319`).
  3. **Foreground visual economics (`Backlog` leaf `#1320`, `$0.00` offline replay first):** Align curator coverage trigger with image compaction at fixed prefix-stable boundaries (targeting Attempt 4's `$8.01` / `22.4%` image-omission cache-write overhead) and benchmark deterministic lossless wire transcoding over Attempt 4's `41.41 GB` payload profile while preserving exact original PNGs and click authority on disk.
  4. **Multi-thousand-article substrate (`Backlog` leaf `#1321`, trigger-gated):** Keep Git as the sole immutable authority and defer the derived SQLite/FTS5 read model, incremental validation closure `C(Delta)`, neighborhood hygiene linting, and descriptor-based delivery until a single study approaches `~400` articles or the owner approves cross-world knowledge reuse.
- **Evidence standing.** Grounded in direct code inspection of `main` (`e3ef8f8c`), sealed Attempt 4 measurements ([Attempt 4 deep-dive & scaling audit](../acceptance/2026-12-12-attempt-4-deep-dive-and-scaling-audit-1304.md)), and strictly H2-2026 primary literature ([corpus scaling & long-horizon mechanisms research](../research-corpus-scaling-and-long-horizon-mechanisms.md)). Zero implementation work has started.
- **Unknown.** Actual end-to-end latency and memory of `#1321` at `20,000` articles (projections come from microbenchmarks); exact lossless wire byte/TTFB savings on Attempt 4 PNGs (`0` PNGs opened here); offline Layer-2 progression lift of `#1316`–`#1319` prior to replay benchmarking.
- **Decision needed.** Per-study sealed knowledge vs. cross-world reuse was settled on 12 December 2026 ([owner decision log](../decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12)): keep per-study sealed knowledge and park `#1321` in `Backlog`. Moving `#1316`–`#1320` from `Backlog` to `Ready` requires confirming exact schema/surface changes per leaf when implementation is authorized; any future paid live play requires separate finite `C-SPEND` approval.

[Outcome #1312](https://github.com/CVX-Hull/enactive/issues/1312) · [Parent #445](https://github.com/CVX-Hull/enactive/issues/445) · [Spectator defect #1313](https://github.com/CVX-Hull/enactive/issues/1313) · [Attempt 4 scaling audit](../acceptance/2026-12-12-attempt-4-deep-dive-and-scaling-audit-1304.md) · [H2-2026 research](../research-corpus-scaling-and-long-horizon-mechanisms.md)

---

## 1. Current baseline on `main` (`e3ef8f8c`)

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
  subgraph Authority["Immutable authority"]
    G["Git knowledge store<br/>(canonical text, facts, articles)"]
    S["Sealed session sources<br/>(original PNGs, hashes, logs)"]
  end

  subgraph Index["Derived read & projection layer"]
    P["Lazy history & indexed export<br/>(#1314 now; SQLite/FTS5 #1321 when triggered)"]
    H["part_of Hub directory &<br/>belief reconciliation (#1316, #1317)"]
  end

  subgraph Player["Player host (O(1) 24k briefing)"]
    B["Prefix-stable briefing +<br/>campaign horizon (#1318)"]
    W["Progress watermark &<br/>interaction episodes (#1319)"]
    V["Coordinated visual compaction &<br/>lossless wire projection (#1320)"]
  end

  subgraph Curator["Async curator & hygiene"]
    C["Atomic hygiene finish +<br/>half-open breaker (#1315)"]
    Q["Structured player_hint dispositions &<br/>delayed-outcome queue (#1317)"]
  end

  G --> P --> H --> B
  S --> V
  B --> W
  W -->|"fallible player_hint"| Q --> G
  C --> G
```

To prevent monolithic coupling as the corpus grows from `38` to thousands of articles, keep five logical seams cleanly separated even before `#1321` introduces SQLite/FTS5:

1. **Knowledge repository** — immutable Git authority, lazy tag reads (`#1314`), and future incremental closure validation (`#1321`).
2. **Knowledge projection** — deterministic export and delivery descriptors (`#1314`, `#1321`), never duplicating full JSON snapshots per publication once triggered.
3. **Knowledge index** — lexical + 1-hop graph lookup and bounded hygiene candidate neighborhoods (`#1316`, `#1321`).
4. **Briefing builder** — `O(1)` `24k`-char assembly with `part_of` Hub progressive disclosure, stale-premise supersession grouping, and exposure telemetry (`#1313`, `#1316`, `#1317`).
5. **Editorial view** — bounded curator grooming worklist, atomic hygiene finish, half-open breaker, and structured hint dispositions (`#1314`, `#1315`, `#1317`).

---

## 3. Staged delivery across `#1313`–`#1321`

### Immediate defects and imminent cliffs (`Ready`: `#1313`, `#1314`, `#1315`)

- **`#1313` (`Urgent`, under `#143`):** Clear `<canvas>` in `web/app/watch.js` before compositing every frame so alpha-`0` overmap pixels render cleanly on black; stream/tail `host.jsonl` past `16 MiB` in `harness/viewer/telemetry.py` and `views.py`; add rendered DOM parity checks to `spectator_probe.cjs`; emit printed briefing IDs from `tools/player_host/knowledge.mjs` into `tools/endurance_eval.py`.
- **`#1314` (`Urgent`, under `#1312`):** Lift/replace the `1 MiB` `source-index.json` preflight cap in `tools/campaign_package.py`; replace eager `O(V^2)` full-tag materialization in `harness/curator/gate.py` with lazy `PinnedHistory` reads; bound `_grooming_worklist` in `harness/curator/session.py` under a strict byte/row budget; replace quadratic loops and giant regexes in `tools/knowledge_export.py` with inverted indexes.
- **`#1315` (`Important`, under `#1312`):** Make hygiene final validation and `finish` atomic (distinguishing bounded turn exhaustion from editorial failure); replace the permanent session-long hygiene latch with a half-open cooldown breaker visible in spectator telemetry; pass the immutable publication cache key in `harness/curator/live_runner.py`; add uniform HTTP `520–524` retries, redacted `403` refusal-class logging, and exclude valid `source_id` provenance pins from triggering `resume-degraded`.

### Continuity, belief revision, and long-horizon goals (`Backlog`: `#1316`–`#1319`)

- **Living Handbook Directory (`#1316`):** Use existing `part_of` article links to organize `Root Map -> Domain/Topic Hubs -> Leaf Articles` organically (zero fixed game taxonomy), widen `memory_map` from `2` to `~12` topics, rank flagged/world-bound World Situation rows deterministically, and keep the live briefing strictly `O(1)` (`<= 24k` chars).
- **Belief reconciliation & bidirectional hints (`#1317`):**
  - Distinguish *observed fact*, *inferred dependent*, *current applicability*, and *superseding evidence*; group stale dependents under their failed premise alongside current evidence instead of repeating stale derivatives independently.
  - Extend `player_hint` with optional `about: [fact_id | state_key]` and `kind: dispute | question | lesson`, enabling bounded curator editorial dispositions (*resolved*, *still supported*, *ambiguous*, *additional observation needed*) while prohibiting curator-assigned tasks.
  - Maintain a bounded cross-window queue of unresolved delayed-outcome questions so subsequent observed adverse effects can link to earlier actions as tentative causal hypotheses with explicit uncertainty (never injecting evaluator-only memorial data).
- **Minimal Campaign Horizon (`#1318`):** Add optional player-owned `aims`/`projects` inside the working-state contract (single-writer player authority; discovered facts/milestones stay in curated knowledge; operational notes stay in Sleep) and trigger strategic reflection on event cues (milestone, repeated blocker, stagnation) rather than image-pressure cuts. Validate via offline Layer-2 progression replay before any live run.
- **Progress watermarks, interaction episodes, and derived entity views (`#1319`):**
  - Emit a lightweight, fallible pre-cut watermark counting per-commitment decisions/rewrites and recurring action/intent/source shapes; the player decides whether a sequence is genuinely stalled.
  - Add a tiny, auto-expiring player-owned interaction episode record (interrupted activity, last verified progress, resume route, unknowns) without any harness modal handler or autonomous executor.
  - Derive entity-centered spatial and social views over existing `state_keys` and `anchors` separating reference frames/origins and configured rules vs. live activity vs. requests.

### Foreground visual economics (`Backlog`: `#1320`)

- **Joint scheduling:** Coordinate curator trigger cadence with image runway (`max_context_images`, eviction block) so one compaction boundary replaces double prefix rewrites (`evict` followed immediately by `cut`). Keep transmitted image representations byte-stable between compaction boundaries to protect provider prompt caches.
- **Lossless wire transcoding:** Benchmark deterministic lossless wire projections (indexed/palette PNG or lossless WebP on model requests only) offline against Attempt 4's `41.41 GB` request profile, keeping exact original PNG bytes, SHA-256 hashes, and click-coordinate authority unchanged on disk.

### Trigger-gated `20,000`-article engine (`Backlog`: `#1321`)

Parked until a single study approaches `~400` curated articles (`~10x` Attempt 4) or the owner separately revises per-study sealed knowledge to authorize a cross-world reusable library:

- Derived SQLite + FTS5 read model over immutable Git authority (shared by player, curator, hygiene neighborhoods, and viewer).
- Incremental validation closure `C(Delta)` (touched records plus 1-hop dependents/keys) replacing full-corpus schema scans.
- Compact publication descriptors replacing monolithic `delivered-knowledge.json` copies, removing the `16 MiB` viewer/evaluator ceiling and base64 IPC timeout.

---

## 4. Verification metrics (offline-first before live play)

Every leaf reuses existing `$0` offline benchmarks (`tools/knowledge_retrieval_benchmark.py`, `tools/player_host_replay_benchmark.py`, `tools/strategic_planning_probe.py`, `tools/endurance_eval.py`) before any separately approved live admission:

| Capability | Primary offline / replay measure |
| --- | --- |
| Scaling (`#1314`, `#1321`) | Publication, validation, adoption, and cut latency plus peak RSS vs. records and tag count |
| Navigation (`#1316`) | Dropped-article briefings, briefing character budget, and `Hit@5` on Attempt 4 replay |
| Belief revision (`#1317`) | Stale-dependent exposure ratio after superseding evidence lands |
| Foreground economics (`#1320`) | Cache-write tokens per cut/omission, uploaded request bytes, and prefix-stability test pass rate |
| Continuity & stalls (`#1318`, `#1319`) | Layer-2 commitment progression, decisions spent recovering interrupted interactions, and false-stall rate |
