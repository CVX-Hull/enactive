---
owner: lead
status: proposed
review_trigger: "Owner authorizes starting post-#1304 implementation under #1312, revises per-study sealed knowledge to allow cross-world reuse (#1321), or modifies player-host, player-working-state, curator-knowledge, or spectator-view schemas."
---

# Post-#1304 player continuity, corpus scaling, and foreground economics (`#1312`)

## At a glance

- **Question.** How should Enactive convert `#1304` Attempt 4's `76.544`-hour operational continuity (`aa0683c3`, `e3ef8f8c`) into cumulative progress, eliminate demonstrated corpus/curator scaling cliffs, and reduce avoidable foreground spend without weakening `P-GENERALITY`, `ADR 006`, or `C-SPECTATOR`?
- **Answer.** Sequence four `$0.00` engineering tracks: fix live spectator parity, the imminent `1 MiB` `source-index.json` cliff, eager `gate._history` reads, and the curator hygiene finish/breaker latch (`#1313`–`#1315`); add `part_of` Hub navigation, stale-premise reconciliation, structured `player_hint`, minimal campaign horizon (`aims`/`projects`), and progress/episode/entity cues (`#1316`–`#1319`); coordinate curator/image compaction and benchmark lossless wire transcoding (`#1320`); and defer the derived SQLite/FTS5 + transitive incremental-gate substrate (`#1321`) until scale or cross-world reuse triggers it.
- **Unknown.** End-to-end latency and memory of `#1321` at `20,000` articles (projections extrapolate microbenchmarks); exact lossless wire byte/TTFB savings and avoidable cache-write reduction prior to matched offline replay; and offline Layer-2 progression lift of `#1316`–`#1319`.
- **Decision needed.** Per-study sealed knowledge stays in force ([12 December 2026 owner decision](../decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12)), holding `#1321` until `~400` articles or explicit cross-world approval. Implementing `#1316`–`#1320` requires confirming per-leaf schema/surface contracts when implementation starts; any paid live play requires separate finite `C-SPEND` approval.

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
  accTitle: Post-#1304 continuity, scaling, and visual-economics architecture
  accDescr: Immutable Git knowledge and sealed session sources feed a derived read and projection layer (lazy history and indexed export now; SQLite/FTS5 when triggered) and part_of Hub plus belief reconciliation views into the player host's bounded 24,000-character briefing, progress watermarks, interaction episodes, and coordinated lossless visual wire projection. The player emits fallible player_hint updates to the asynchronous curator, which pairs atomic hygiene finishes and a half-open breaker with bounded editorial dispositions back into the Git knowledge store.

  subgraph Authority["Immutable authority"]
    G["Git knowledge store<br/>(canonical text, facts, articles)"]
    S["Sealed session sources<br/>(original PNGs, hashes, logs)"]
  end

  subgraph Index["Derived read and projection layer"]
    P["Lazy history and indexed export<br/>(#1314 now; SQLite/FTS5 #1321 when triggered)"]
    H["part_of Hub directory and<br/>belief reconciliation (#1316, #1317)"]
  end

  subgraph Player["Player host (24,000 JS-char briefing cap)"]
    B["Prefix-stable briefing and<br/>campaign horizon (#1318)"]
    W["Progress watermark and<br/>interaction episodes (#1319)"]
    V["Coordinated visual compaction and<br/>lossless wire projection (#1320)"]
  end

  subgraph Curator["Async curator and hygiene"]
    C["Atomic hygiene finish and<br/>half-open breaker (#1315)"]
    Q["Structured player_hint dispositions and<br/>delayed-outcome queue (#1317)"]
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
4. **Briefing builder** — bounded `<= 24,000` JavaScript-character serialized briefing output ([player host contract](../contracts/player-host.md#six-tier-briefing)) with `part_of` Hub progressive disclosure, stale-premise supersession grouping, and exposure telemetry (`#1313`, `#1316`, `#1317`); eliminating corpus-wide assembly scans is scoped separately to `#1321`'s indexed builder.
5. **Editorial view** — bounded curator grooming worklist, atomic hygiene finish, half-open breaker, and structured hint dispositions (`#1314`, `#1315`, `#1317`).

---

## 3. Staged delivery across `#1313`–`#1321`

### Immediate defects and imminent cliffs (`#1313`, `#1314`, `#1315`)

- **`#1313` (under `#143`):** Clear `<canvas>` in `web/app/watch.js:86` before compositing every frame so alpha-`0` overmap pixels render cleanly on black; stream/tail `host.jsonl` past `16 MiB` in `harness/viewer/telemetry.py:818-819` and `views.py`; add rendered DOM parity checks to `spectator_probe.cjs`; emit printed briefing IDs from `tools/player_host/knowledge.mjs` into `tools/endurance_eval.py`.
- **`#1314` (under `#1312`):** Lift/replace the `1 MiB` `source-index.json` preflight cap in `tools/campaign_package.py:187-195`; replace eager full-tag materialization in `harness/curator/gate.py:192-252` with lazy `PinnedHistory` reads; bound `_grooming_worklist` in `harness/curator/session.py:240-262` under a strict byte/row budget; replace quadratic loops (`_draw_record` at `tools/knowledge_export.py:98`, `_anchor_display`, archive fixed-point deep-copy + giant regex) with inverted indexes.
- **`#1315` (under `#1312`):** Make hygiene final validation and `finish` atomic (distinguishing bounded turn exhaustion from editorial failure); replace the permanent session-long hygiene latch with a half-open cooldown breaker visible in spectator telemetry; pass the immutable publication cache key in `tools/curator_host/live_runner.py:476-478`; add uniform HTTP `520–524` retries, redacted `403` refusal-class logging, and exclude valid `source_id` provenance pins from triggering `resume-degraded`.

### Continuity, belief revision, and long-horizon goals (`#1316`–`#1319`)

- **Living Handbook Directory (`#1316`):** Use existing `part_of` article links to organize `Root Map -> Domain/Topic Hubs -> Leaf Articles` organically (zero fixed game taxonomy), widen `memory_map` from `2` to `~12` topics, rank flagged/world-bound World Situation rows deterministically, and keep serialized briefing output strictly within the `24,000` JavaScript-character cap.
- **Belief reconciliation and bidirectional hints (`#1317`):**
  - Distinguish *observed fact*, *inferred dependent*, *current applicability*, and *superseding evidence*; group stale dependents under their failed premise alongside current evidence instead of repeating stale derivatives independently.
  - Extend `player_hint` with optional `about: [fact_id | state_key]` and `kind: dispute | question | lesson`, enabling bounded curator editorial dispositions (*resolved*, *still supported*, *ambiguous*, *additional observation needed*) while prohibiting curator-assigned tasks.
  - Maintain a bounded cross-window queue of unresolved delayed-outcome questions so subsequent observed adverse effects can link to earlier actions as tentative causal hypotheses with explicit uncertainty (never injecting evaluator-only memorial data).
- **Minimal Campaign Horizon (`#1318`):** Add optional player-owned `aims`/`projects` inside the working-state contract (single-writer player authority; discovered facts/milestones stay in curated knowledge; operational notes stay in Sleep) and trigger strategic reflection on event cues (milestone, repeated blocker, stagnation) rather than image-pressure cuts. Validate via offline Layer-2 progression replay before any live run.
- **Progress watermarks, interaction episodes, and derived entity views (`#1319`):**
  - Emit a lightweight, fallible pre-cut watermark counting per-commitment decisions/rewrites and recurring action/intent/source shapes; the player decides whether a sequence is genuinely stalled.
  - Add a tiny, auto-expiring player-owned interaction episode record (interrupted activity, last verified progress, resume route, unknowns) without any harness modal handler or autonomous executor.
  - Derive entity-centered spatial and social views over existing `state_keys` and `anchors` separating reference frames/origins and configured rules vs. live activity vs. requests.

### Foreground visual economics (`#1320`)

- **Joint scheduling:** Coordinate curator trigger cadence with image runway (`max_context_images`, eviction block) so one compaction boundary replaces double prefix rewrites (`evict` followed immediately by `cut`), targeting the observed `$8.01` (`22.4%` of foreground spend) cache-write charge on image-omission requests with avoidable savings quantified via matched offline replay. Keep transmitted image representations byte-stable between compaction boundaries to protect provider prompt caches.
- **Lossless wire transcoding:** Benchmark deterministic lossless wire projections (indexed/palette PNG or lossless WebP on model requests only) offline against Attempt 4's `41.41 GB` logged serialized request-body profile (where base64 image data accounts for `~95.9%` of serialized bytes), keeping exact original PNG bytes, SHA-256 hashes, and click-coordinate authority unchanged on disk.

### Trigger-gated `20,000`-article engine (`#1321`)

Deferred per [the 12 December 2026 owner decision](../decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12) until a single study approaches `~400` curated articles (`~10x` Attempt 4) or the owner separately revises per-study sealed knowledge to authorize a cross-world reusable library:

- Derived SQLite + FTS5 read model over immutable Git authority (shared by player, curator, hygiene neighborhoods, and viewer), also removing corpus-wide briefing assembly scans.
- **Transitive incremental validation closure `C(Delta)`:** Compute the full transitive set of affected records across dependency chains (matching `harness/curator/check.py:437` review-flag propagation and acyclicity checks), applicable state-key, scope, and branch changes; require exact equivalence to full validation and fall back to full validation whenever the affected set cannot be cleanly established.
- Compact publication descriptors replacing monolithic `delivered-knowledge.json` copies, removing the `16 MiB` viewer/evaluator ceiling and base64 IPC timeout.

---

## 4. Verification metrics (offline-first before live play)

Every leaf reuses existing `$0` offline benchmarks (`tools/knowledge_retrieval_benchmark.py`, `tools/player_host_replay_benchmark.py`, `tools/strategic_planning_probe.py`, `tools/endurance_eval.py`) before any separately approved live admission:

| Capability | Primary offline / replay measure |
| --- | --- |
| Scaling (`#1314`, `#1321`) | Publication, validation, adoption, and cut latency plus peak RSS vs. records and tag count |
| Navigation (`#1316`) | Dropped-article briefings, briefing character budget (`<= 24,000` JS chars), and judged `Hit@5` on replay |
| Belief revision (`#1317`) | Stale-dependent exposure ratio after superseding evidence lands |
| Foreground economics (`#1320`) | Matched-replay cache-write reduction, serialized request bytes, and prefix-stability test pass rate |
| Continuity & stalls (`#1318`, `#1319`) | Layer-2 commitment progression, decisions spent recovering interrupted interactions, and false-stall rate |
