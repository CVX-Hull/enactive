---
owner: lead
status: historical
kind: review
date: '2026-12-28'
scope: 'Cross-campaign run-length sizing, player-route economics, and next-step assessment after #1548–#1691 at 1d07a338 (#445, #164, #143)'
---

# How long must runs be to move forward after #1691?

## At a glance

**Offline evidence over the exposed runs is exhausted; the next step requires fresh play, sized to avoid both `n = 1` noise and premature hold-triggered stops.** Across 14 sealed campaigns (`#896` through `#1648`), settled cost since `#1267` has stayed steady at `$3.6–$4.7` per wall-hour (reported player-lane charges `$3.00–$3.35` per wall-hour — a lower bound on `#1589` due to 1 unreported attempt — with `96.7%–97.1%` warm prompt cache hits) and `430–730` decisions per wall-hour. The short game-clock coverage in `#1627` (`0.55 h`, 55-minute clocks), `#1638` (`0.45 h`, `$11` hold-latched triggers), `#1648` (`3.67 h`, 55-minute opening clock and moose death on return), and `#1589` (`9.70 h`, `$14` curator-hold latch and 120-minute clock) reflected **both** short sitting caps/hold latches or early death **and** slow active game-time pace without sleep or long activities (`0.27–0.29` game-hours per wall-hour in `#1627`/`#1638`), rather than runaway per-decision spend. At active Shelter pace without sleep, 3 wall-hours can still cover under 1–4 game-hours—sufficient for same-day commitment capture, clean-reload follow-through, Watch verification, and same-life lesson reuse, while leaving multi-day 36-hour compounding separate.

**Recommended next run shape (conditional on separate owner gameplay and spend approval):** **2 independent Authentic Shelter lives × 3 × 60-minute sittings** (`3 h` play per life, `6 h` total, `518` occupied gameplay minutes using the `438 m` remaining gameplay allocation plus `80 m` returned from unused memory under `#occupied-lead-time`, `$13–$15` expected settled spend per life, `$56–$68` authorization envelope per life for conservative holds and finish reserves; planned stops on the 60-minute wall clock with `--commitment-stop-usd` omitted or set to `$19–$21`). Lighter option: **2 Shelter lives × 2 × 55-minute sittings** (`333 m` occupied gameplay, `$8–$10` expected settled per life, `$42–$51` envelope per life). Run **unchanged `main`** first without another prompt-shaping pass. Keep the `#164` player-model gate in place for now and prioritize `$0` `#143` Watch comprehension (comparable unit views plus numbered recorded inputs) on the resulting fresh traces. Keep `#1690` deferred until fresh play supplies an unexposed self-authored lesson.

No new play, spending, model change, or policy change is authorized by this assessment.

## Empirical campaign baseline (`#896`–`#1648`)

Observed metrics compiled from tracked ledgers (`data/evaluation/runs.jsonl`, `data/evaluation/run-metrics.jsonl`, `data/evaluation/runs-historical-v3.jsonl`) and dated acceptance records. `S` = Shelter/Evacuee, `W` = Wilderness/Campground. Settled USD sums reported charges across active lanes; unknowns and temporary holds are noted separately.

| Campaign | Start / build | Sittings | Wall h | Game h | Decisions | Settled USD | USD / 1k dec | USD / wall-h | Game-h / wall-h | Stop / outcome |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| [#896-b](2026-11-22-seven-day-campaign-896.md) | W, custom `12/12/12/12` | 10 | 6.31 | 168.40 | 3,630 | 80.31 | 22.1 | 12.7 | 26.7 | Seven-day target reached |
| [#998](2026-11-26-multi-day-standard-build-campaign-998.md) | W, `8/8/8/8` | 4 | 4.65 | 72.05 | 2,197 | 35.45 | 16.1 | 7.6 | 15.5 | Spend notices / target |
| [#1267 r3](2026-12-09-endurance-continuous-play-0774dcaa-1267.md) | S, `8/8/8/8` | 1 | 4.13 | 48.89 | 2,202 | 15.84 | 7.2 | 3.8 | 11.8 | Death on day 63 |
| [#1304 r4](2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md) | S, `8/8/8/8` | 3 | 10.90 | 76.54 | 5,869 | 44.07 | 7.5 | 4.0 | 7.0 | Scheduled stops / reserve |
| [#1385 r3](2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md) | S, `8/8/8/8` | 3 | 5.67 | 51.70 | 3,094 | 26.51 | 8.6 | 4.7 | 9.1 | Stop rule 6 (`>=24 h`) |
| [#1424 Ref](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) | S, Evacuee | 3 | 4.25 | 57.42 | 2,028 | 16.99 | 8.4 | 4.0 | 13.5 | Orderly stops |
| [#1424 Div](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) | W, Bow Hunter | 3 | 5.43 | 27.87 | 2,333 | 19.70 | 8.4 | 3.6 | 5.1 | Orderly stops |
| [#1461](2026-12-24-reference-campaign-1461.md) | S, `8/8/8/8` | 2 | 2.73 | 26.33 | 1,707 | 11.13 | 6.5 | 4.1 | 9.6 | S2 `failed_post_actor` |
| [#1548](2026-12-25-cdda-wilderness-clean-reload-campaign-1548.md) | W, default | 2 | 2.19 | 2.20 | 1,425 | 8.28 | 5.8 | 3.8 | 1.0 | `$4.50/$5.50` triggers |
| [#1558](2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md) | W, default | 2 | 1.76 | 20.98 | 1,080 | 7.25 | 6.7 | 4.1 | 12.0 | `$4.50/$5.50` triggers (4/4 ops pass) |
| [#1589](2026-12-27-wilderness-benchmark-1589.md) | W, `8/8/8/8` | 2 | 3.55 | 9.70 | 2,256 | 14.13 (+<=2.75 unk) | 6.3 | 4.0 | 2.7 | S1 `$14` hold latch; S2 120m clock |
| [#1627](2026-12-27-shelter-goal-dispositions-1627.md) | S, default | 2 | 1.87 | 0.55 | 1,220 | 7.05 | 5.8 | 3.8 | 0.29 | 55m clock both sittings |
| [#1638](2026-12-27-water-treatment-after-reload-1638.md) | S, default | 2 | 1.67 | 0.45 | 1,225 | 6.99 (+2 unk, <=12.49) | 5.7 | 4.2 | 0.27 | `$11` trigger both sittings; no boil |
| [#1648](2026-12-27-cooking-and-the-lost-commitment-1648.md) | S, default | 2 | 1.23 | 3.67 | 851 | 5.32 | 6.3 | 4.3 | 3.0 | S1 55m clock; S2 moose death at 17.5m |

Key empirical constraints:

- **Context cuts** occur roughly every `42–48` decisions (`77` in `#896-b`, `53` in `#1267`, `135` in `#1304`, `65` in `#1385`, `43` in `#1424 Ref`, `41` in `#1461`, `32` in `#1548`, `28` in `#1627`).
- **Multi-day game time is driven by sleep and long activities** (`79.2%` of game time in `#1304`, `82.9%` in `#1385` S03; `19` jumps made up `16,943 / 34,924` scored seconds in `#1589`). Every multi-day lineage (`#896`–`#1424`) ran `4–11` wall hours across multiple sittings without a tight `$11–$14` per-sitting trigger.
- **Shelter vs. Wilderness:** Shelter starts immediately generate concrete NPC commitments (`A29` in `#1648`), crafting/container/water failure cycles, and same-life lesson opportunities (`v20` delivered at request `664` in `#1648`) inside 50–60 minute sittings, whereas Wilderness delays commitments and yielded zero container-failure triads in [`#1685`](2026-12-28-learning-from-predecessors-1685.md).

## Quantitative run-sizing regimes

Occupied lead-time baseline at `1d07a338`: **`984 / 2,400` occupied minutes** recorded across 52 `Lead time #1602` lines (`642 / 1,080 m` gameplay, `73 / 360 m` memory, `46 / 480 m` responsiveness, `96 / 240 m` spectator, `127 / 240 m` shared, `0 / 0` video and second game). Under [the occupied lead-time decision](../decisions/owner-decisions.md#occupied-lead-time), unused memory time (`287 m` remaining) returns to play.

| Regime | Play time / life (total) | Est. completed inputs / life | Occupied gameplay (incl. closeout & review) | Expected settled USD / life (total) | Authorization envelope / life (total) | What it resolves |
| --- | --- | ---: | ---: | --- | --- | --- |
| **2 Shelter × 2 × 55 min** | 1h50 (3h40) | 1,155–1,357 | `333 m` (fits inside `438 m` gameplay alone) | ~$8–$10 (~$16–$20) | $42–$51 ($84–$102) | Replication (`N = 2`) for capture, 1 return, Watch, and same-life lesson check; minimal spend |
| **3 Shelter × 2 × 55 min** | 1h50 (5h30) | 1,155–1,357 | `500 m` (`438 m` + `62 m` memory) | ~$8–$10 (~$24–$30) | $42–$51 ($126–$153) | Three independent openings and first returns; limited post-reload depth |
| **2 Shelter × 3 × 60 min (recommended)** | **3h00 (6h00)** | **1,890–2,220** | **`518 m`** (`438 m` + `80 m` memory; retains `117 m` memory + `90 m` memory review; separately allows `60 m` Watch from `144 m` spectator remaining) | **~$13–$15 (~$26–$30)** | **$56–$68 ($112–$136)** | Two independent lives with **four clean Resumes** (second return per life), raising probability of same-day commitment payoff, same-life lesson use, and fresh `#1690` candidates (expected game time `~1–4+ h` unless sleep occurs) |
| 1 Wilderness × 4 × 135 min (stress contrast) | 9h00 (9h00) | 5,670–5,769 | `641 m` | ~$36–$40 | $100–$110 | Still no guarantee of 36 game-hours (`#1619` No-Go); `N = 1` concentrates death risk |

*Derivation notes:* Completed input estimates multiply wall caps by recent post-cutover Shelter rates (`630–740` decisions/h across `#1627`/`#1638`/`#1648`, with `#1461` at `625`; across all Shelter campaigns the wider band is `~480–740` decisions/h, down to `477` in `#1424 Ref`) and Wilderness rates (`630–641` decisions/h in `#1589`). Occupied gameplay budgets wall caps plus `1,040 s` closeout + `5 m` admission overhead per sitting and `12 m` review per life.

### Preventing premature hold-triggered stops

In `#1638` (both sittings at `49m22s` / `49m52s`) and `#1589` (`91m42s`, curator hold crossing `$14.0001`), the broker latched `--commitment-stop-usd` permanently when temporary `$2.74788` holds stacked (`tools/spend_broker.py:654`). For planned stops on the `2 × (3 × 60m)` shape:

- Use the **60-minute wall clock** for planned sitting stops, and **omit `--commitment-stop-usd`** or set threshold `T > r·h + (4 + u)·H` (`$19–$21` for `r = $4.50/h`, `h = 1 h`, `H = $2.74788`, `u = 1–2` exposed requests, allowing 3 player holds + 1 curator hold).
- Size closed sitting budget `A = ceil(r·h + (u + 1)·H + $1)` and rolling envelope `E = R + max((k + 1)·A, (k − 1)·A + T)` with finish reserve `R = $9 / $12 / $15` for `k = 2 / 3 / 4` sittings, preserving the `run_ledger` continuation gate (`E − ΣA_actual − 2·max(A_actual) − R_remaining >= 0`, where `A_actual` is the conservative session amount across all lanes plus unresolved exposure per `docs/contracts/run-ledger.md:91-93`, with a proposed `--min-remaining-seconds` setting of `> 90 m` at each Resume).

### Run unchanged `main` first

Both [`#1665`](2026-12-27-remembering-decisions-and-seeing-change-1665.md) (permanent choice slot displaced local evidence and grabbed `cancel`/`No`) and [`#1668`](2026-12-27-when-a-note-changes-the-next-choice-1668.md) (choice-focused `update_plan` wording regressed completed hand-in `2→1` and added turn-stealing control rewrites) failed their stop rules on exposed data, while [`#1651`](2026-12-27-revising-unfinished-work-1646.md) already landed on `main`. Do not run another prompt-shaping pass before collecting fresh baseline lives on unchanged `main`.

## Player-route economics (`#164`) vs. Watch comprehension (`#143`)

Recomputed directly from sealed `actors/actor-1/host.jsonl` `response-complete.usage` logs for the pinned player route (`openai/gpt-6.1-terra`, medium effort, OpenRouter Standard):

| Campaign | Player attempts | Player spend | USD / 1k attempts | Player USD / wall-h | Cached prompt share |
| --- | ---: | ---: | ---: | ---: | ---: |
| `#1558` | 1,212 | $5.73 | $4.73 | $3.27 | 97.11% |
| `#1589` | 2,438 | $11.02 (+<=2.75 unk, 1 unreported) | $4.52 (reported) | $3.10 (reported) | 96.94% |
| `#1627` | 1,290 | $5.60 | $4.34 | $3.00 | 96.70% |
| `#1648` | 926 | $4.12 | $4.45 | $3.35 | 96.96% |

Peak observed prompts across all four runs stayed at `81,321` tokens (well below the `272k` long-input tier). In `#1648`, player spend was `$0.00446` per successful response (`$4.32/wall-h` including curator).

- **Why lifting the `#164` player-model gate now is lower value:**
  1. **Terra Low is not a material cost lever:** reasoning tokens were only `3.82%` of `#1648` player spend (`13.12%` for all output combined).
  2. **Cheaper-model upside is cache- and quality-fragile:** repricing `#1648`'s exact token mix on `GPT-6 Luna` using previously recorded list rates (`docs/design/cadence-plan.md`, [`#1456`](2026-12-18-post-1424-milestone-frontier-recheck-1456.md); unverified externally here) yields an optimistic `~$0.41–$0.61` vs. `$4.12` depending on cache-discount terms *only if* warm cache share holds (uncached Luna ≈ `$4.20`, zero saving), and historical smaller-player screens (`Luna Low`, `DeepSeek Flash`, `Qwen`, `Haiku`, `MiniMax`, `Gemini 3.8 Flash` in [`#1565`](2026-12-26-project-retrospective-and-engineering-routes-1565.md) and Oct 2026 records) exhibited visual, spatial, and tool-continuation regressions. Offline prefix screens cannot certify warm-cache latency or sustained gameplay.
  3. **Post-cut latency vs. cost tradeoff (`#1589`, all 53 applied cuts recomputed):** median first-chunk latency halved immediately after cuts (`4.89 → 2.23 s` opening; `4.66 → 2.22 s` Resume), while cached prompt share dropped (`98.6% → 32.6%` / `29.4%`) and request charge jumped `~4.5×` (`$0.0048 → $0.0213` / `$0.0050 → $0.0246`; 3-request aggregate `$0.78 → $1.61`). Faster post-cut responses reflect smaller payload/context rather than improved cache reuse, and cutting earlier would raise cost and risk continuity.
- **Why `#143` Watch comprehension is the stronger immediate companion (`$0`):**
  - Navigation accuracy is already verified (`27/27` known-step checks), yet [`#1675`](2026-12-28-when-to-change-course-1672.md) showed that even with hand-picked frames, readers missed a `+4` clean-water increase (`6+8→18`), mistook a weight preview (`40.4→31.5 lb`) for committed loss, and misread monotone flight as fighting without input history.
  - Testing comparable unit-scoped views plus numbered recorded inputs from the same unaided two-interaction entry on fresh traces resolves a concrete `#143` product gap at `$0` without confounding `#445`. Reopen `#164` for `GPT-6 Luna` / `Mistral 5 Flash` once `#445` settles (proposed screening bar for `#164`: `>=30%` cost or elapsed-time savings at equivalent safe progress, subject to owner decision at reopening).

## Limits and reproduction

- **Limits:** Run-length yields for same-life lesson opportunities and `#1690` candidates remain empirical estimates (no statistical yield distribution exists across exposed lives). Multi-day 36-hour reach remains unproven (`#1619` No-Go stands). No live model calls, gameplay, or external pricing queries were executed.
- **Sources verified at `1d07a338`:** `data/evaluation/runs.jsonl`, `data/evaluation/run-metrics.jsonl`, `data/evaluation/runs-historical-v3.jsonl`, sealed `#1558`/`#1589`/`#1627`/`#1648` `actors/actor-1/host.jsonl` logs, `tools/spend_broker.py`, `tools/spend_authorization.py`, `tools/run_ledger.py`, `docs/operations/player-host.md`, `docs/decisions/owner-decisions.md`, and the linked dated acceptance records.
