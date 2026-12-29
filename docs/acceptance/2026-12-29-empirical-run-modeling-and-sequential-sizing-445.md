---
owner: lead
status: historical
kind: study
date: '2026-12-29'
scope: '20-attempt census, 4-long-run $0 audit, Hierarchical Bayesian Monte Carlo run-sizing model, EVSI sequential protocol, and ready-to-price Life 1 Shelter parameters at bafb55ca (#445, #1690, #143)'
---

# How to model run length and avoid wasted live spend after #1691?

## At a glance

**Stage one Authentic Shelter life at a time (`60m + cond60m + cond60m`), gated between sealed sittings, and do not fund longer runs on unchanged `main` expecting strict zero-leakage `#1690` triads.** Auditing all 20 started attempts since `#1267` (`52.08` wall-hours, `$209.48` including setup-only `#1625`) plus deep `$0` event audits of the four previously unaudited long runs (`#1304 r4`, `#1385 r3`, `#1424 Ref`, `#1424 Div`: `26.25` wall-hours, `13,324` decisions) changed three core conclusions:

1. **Shelter early-death hazard is steep (`0.153 / wall-h`, 95% Gamma CrI `0.064–0.316`):** 6 of 15 Shelter survivors died (5 of 6 within `2.11` wall-hours, median `1.30 h`), whereas Wilderness had `0` deaths in `12.92` wall-hours (upper bound `0.194 / h`). Planned hold- or clock-stopped campaigns accounted for `20.9%` (`$43.71` across `11.03 h`) of historical spend (premature commitment-triggered stops within that group are avoidable by omitting `--commitment-stop-usd`, though `$43.71` is total spend across those campaigns rather than a counterfactual savings estimate), while ops aborts that left a run unusable were only `0.7%` (`$1.47`).
2. **Same-life lesson opportunities (`E2`) are dense (`2.44 / wall-h` across the 4 long runs), collapsing uncertainty `>6×`:** Across 10,000 Hierarchical Bayesian Monte Carlo trials (power-prior weight `w = 0.5` on the pre-`#1442` long runs), **proxy-gated staging**—running Life 1 first (`60m + cond60m + cond60m`) and starting Life 2 only if Life 1 dies before its opening cap or produces zero broad actionable `E1`/`E2` signals—cuts expected settled spend from **`$13.57` → `$8.88`** (`$14.60` P90) and occupied time from **`310.2 m` → `203.6 m`** (Life 2 starts in `32.28%` of trials), with **`8.72%`** broad waste (`28.31%` under strict recent-only Model A). These numbers are proxy simulation estimates (the operational protocol below uses the lead's engineering-decision gate, which can trigger Life 2 more often if a signal leaves the decision unresolved). For **Life 1 alone**, expected settled spend is **`$6.81` mean (`$12.92` P90)** under a **`$56` (`u = 1` hold) or `$68` (`u = 2` holds)** rolling authorization envelope and **`259 m` max occupied** (`155.8 m` mean).
3. **Strict clean `#1690` triads (`E3`) occurred `0 / 20` times across all lives (`1.32%` modeled yield on unchanged `main`):** Even across `26` rich partial triads in the 4 long runs, every self-authored `player_hint` embedded survivor, companion, or location names (`Morgan`, `Frances`, `B-19`, `dairy-farm`). Unblocking `#1690` requires a separate curator/hint scope-separation design, not more live hours on unchanged `main`.

No new gameplay, spending, store sharing, or policy change is authorized by this study.

## Full 20-attempt census (`#1267 r1`–`#1648`, no survivorship bias)

Across all 43 sealed `host.jsonl` files (`37` gameplay sittings across `19` gameplay lives totaling `52.06` gameplay wall-hours and `$209.44`), plus setup-only `#1625` (`45 s` / `$0.04039425` in `data/evaluation/runs.jsonl:22`): total exposure across all 20 started lives is **`52.08` wall-hours**, `~29,400` decisions (`29,393` completed inputs in the 43 actor logs), and **`$209.48`** reported settled spend.

| Cause of run termination | Attempts | Settled USD | % USD | Wall h | % wall |
| --- | --- | ---: | ---: | ---: | ---: |
| Ops/setup abort with no usable play (later fixed: SSE retry, PR `#1310`, creation wording) | `#1304 r2`, `#1304 r3`, `#1625` | `$1.47` | `0.7%` | `0.30` | `0.6%` |
| Prompt or exit-lifecycle defect cutting a usable life short (fixed) | `#1267 r2`, `#1461` | `$17.38` | `8.3%` | `4.28` | `8.2%` |
| Planned hold- or clock-stopped campaigns (`$4.50/$5.50/$11/$14` triggers, `55/120m` clocks) | `#1548`, `#1558`, `#1589`, `#1627`, `#1638` | `$43.71` | `20.9%` | `11.03` | `21.2%` |
| Character death (`5` early within `2.11 h`: `$23.81` / `11.4%`; plus `#1267 r3` at `48.9` game-h) | `#1267 r1`, `#1267 r3`, `#1304 r1`, `#1385 r1`, `#1385 r2`, `#1648` | `$39.65` | `18.9%` | `10.21` | `19.6%` |
| Full length, target, or orderly multi-sitting closeout | `#1304 r4`, `#1385 r3`, `#1424 Ref`, `#1424 Div` | `$107.27` | `51.2%` | `26.25` | `50.4%` |
| **Total** | **20 started lives (16 Shelter, 4 Wilderness)** | **`$209.48`** | **`100%`** | **`52.08`** | **`100%`** |

Extracted operational parameters across the 32,348 player request starts in the 43 actor logs:

- **Request latency & cost:** median first-chunk `3.74 s`, median completion `4.67 s` (P90 `7.76 s`), mean reported charge `$0.00510` per priced request (`$0.00445` in the recent `#1548`–`#1648` cohort); combined player + curator spend is `$4.06 / wall-h` Shelter and `$3.96 / wall-h` Wilderness in the recent `#1548`–`#1648` cohort (`$4.09 / wall-h` Shelter and `$3.82 / wall-h` Wilderness across the full 19-life gameplay cohort).
- **Errors & holds:** `3` HTTP `403`s (`0.009%`), `2` `502`s (`0.006%`, including one inside HTTP 200), and `8` responses without reported charge (`0.025%`); recent records confirm `3` unknown charges at the current `$2.74788` hold ceiling (`#1589` × 1, `#1638` × 2).
- **Plan & curator cadence:** `665` applied context cuts (`1` per `44.2` decisions), `966` `update_plan` commits (`1` per `30.4` decisions; `97` `active->parked`, `90` `parked->active`, `239` active closures, `21` parked closures), and `985` non-baseline publications with median within-sitting gap `243 s` and median operation-to-publication lag `89 s` (P90 `159 s`).
- **Two-clock separation:** after subtracting `242` long jumps (P10 / median / P90 = `18 / 43 / 150` game-minutes), routine active game-clock progress averaged `1.51` game-h/wall-h in Shelter and `1.66` in Wilderness across 35 clock-scored sittings. Linear game-hour extrapolation is invalid for multi-day reach.

## `$0` prior-tightening audit of the four long runs (`26.25` wall-hours)

To narrow the `E1`–`E4` rate posteriors without spending live budget, four parallel read-only explorers audited every sitting of `#1304 r4`, `#1385 r3`, `#1424 Ref`, and `#1424 Div` against primary `host.jsonl`, `working-state-commits/`, `facts.jsonl`, and `receipt.json` logs. **Regime caveat:** all four are exposed historical runs predating `#1442` and `#1651`, and `#1424 Div` used the Bow Hunter profession rather than default Survivor. They calibrate organic CDDA event density via regime-discounted power priors (`w = 0.5`), not as direct tests of current `main` or fresh `#1690` targets.

| Audited lineage | Start | Wall h | Decisions | First `E1` arrival & capture | Post-reload `E1` payoffs | `E2` same-life opps (`/wall-h`) | Strict clean `E3` | Partial `E3` | `E4` Watch contrasts | `S1 60m` gate |
| --- | --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | --- |
| [`#1304 r4`](2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md) | Shelter | 10.90 | 5,869 | `2.4 m` (`d37`), captured (`p2`) | `p17` spear repair (`s03+1.8m`); `p2` finished S1 then repeated from stale memory | `9` (`0.83/h`: 6 mech, 3 world) | `0` (`19/19` hints named survivor/place) | 6 | `2/2` | Pass |
| [`#1385 r3`](2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md) | Shelter | 5.67 | 3,094 | `1.97 m`, captured (`p2`); inhaler `37.9 m` | Jay's inhaler (`191.4 m`); water boil (`s03`) | `18` (`3.18/h`: 4 mech, 14 world) | `0` (hints named `B-19` / lacked confirm) | 14 | `2/2` | Pass |
| [`#1424 Ref`](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) | Shelter | 4.25 | 2,028 | `2.14 m` (`d34`), captured (`p2`); 8 survived reload | Electric lighter (`84.1 m`), young leaves (`173.2 m`) | `26` (`6.11/h`: 7 mech, 19 world) | `0` (both hints named `"Morgan"`) | 2 | `2/2` | Pass |
| [`#1424 Div`](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) | Wilderness (Bow Hunter) | 5.43 | 2,333 | `6.9 m`, captured (`p4/p8`); 5 survived reload | Boiled water (`s02+0.9m`), 23-water batch (`s03+7.3m`) | `11` (`2.03/h`: 4 mech, 7 world) | `0` (embedded world/place names) | 4 | `2/2` | Pass |
| **Total** | **3 S, 1 W** | **26.25** | **13,324** | **4/4 captured (`2–7 m`)** | **4/4 lineages had post-reload payoffs** | **64** (`2.44/h`; `2.55/h` S, `2.03/h` W) | **0 / 4** (**0 / 20 lives ever**) | **26** | **8/8** | **4/4** |

Of the 64 historical `E2` entries, `48` had a recorded later use or re-check (`1` entry in `#1424 Div` lacked a later decision and remains in the audit total).

## Hierarchical Bayesian posterior predictive Monte Carlo (10,000 trials)

Two models were simulated with shared Gamma/Beta cohort draws and life-level frailty (`CV = 50%`, reproduced identically across repeated `--verify` runs):

- **Model B (Primary — Hierarchical Regime-Discounted, `w = 0.5`):** discounts each pre-`#1442` long run's likelihood by `w = 0.5` (with sensitivity at `w = 0.25` and `w = 1.0`) alongside the recent `#1548`–`#1648` cohort.
- **Model A (Strict Recent-Only):** uses only `#1548`, `#1558`, `#1589`, `#1627`, `#1638`, and `#1648` (zero historical pooling; Wilderness `E2` and `E4` are prior-only).

Definitions: **`Waste %`** = `P(0 positive E1 or E2)`; **`Broad %`** = `P(0 positive OR adjudicated-negative E1/E2)`; **`$/signal`** = mean settled USD divided by mean broad actionable count. **Proxy-gate note:** in the simulation, Sitting 1 and Sitting 2 continuation gates use observed open-board/candidate/publication proxies (without a separate Sitting 2 progress rubric), and in Design 2 (`Seq 1+cond1`), Life 2 starts after Life 1 closes *only* if Life 1 died before its opening cap or produced zero broad actionable `E1`/`E2` signals. Real operational gating uses the richer engineering-decision checks below, so the simulated spend/occupied savings are proxy benchmarks.

### Model B (`w = 0.5`, primary)

| # | Design | Settled USD (mean / P90) | Auth. USD | Occupied min (mean / cap) | Waste % | Broad % | `E1` % | `E2` % | Partial `E3` % | Strict `E3` % | `E4` % | `$/signal` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Shelter `Seq 1×(60+cond60+cond60)` | `$6.81 / $12.92` | `$56–$68` | `155.8 / 259` | `31.31` | `28.01` | `16.96` | `66.94` | `57.21` | `1.02` | `54.03` | `$2.88` |
| **2** | **Shelter `Seq 1+cond1×(60+cond60+cond60)`** | **`$8.88 / $14.60`** | **`$56–$68` per life** | **`203.6 / 518`** | **`12.60`** | **`8.72`** | **`21.89`** | **`85.19`** | **`69.96`** | **`1.32`** | **`68.09`** | **`$2.88`** |
| 3 | Shelter `Seq 2×(60+cond60+cond60)` | `$13.57 / $22.34` | `$112–$136` | `310.2 / 518` | `10.45` | `8.72` | `30.26` | `88.43` | `80.31` | `1.89` | `77.01` | `$2.85` |
| 4 | Shelter `Fixed 2×3×60m` | `$15.25 / $24.64` | `$112–$136` | `345.4 / 518` | `10.51` | `8.52` | `30.63` | `88.81` | `83.03` | `2.09` | `83.57` | `$2.81` |
| 5 | Shelter `Fixed 2×2×55m` | `$11.07 / $16.49` | `$84–$102` | `263.4 / 333` | `13.82` | `10.12` | `20.07` | `85.01` | `78.34` | `1.68` | `80.91` | `$2.89` |
| 6 | Shelter `Seq 2×(90+cond90)` | `$15.52 / $24.83` | `$102–$114` | `322.7 / 473` | `9.32` | `7.98` | `26.71` | `90.26` | `84.13` | `2.58` | `69.04` | `$2.89` |
| 7 | Wilderness `Seq 1×(60+cond60+cond60)`† | `$8.27 / $13.75` | `$56–$68` | `186.2 / 259` | `30.63` | `21.63` | `17.49` | `64.97` | `51.14` | `1.42` | `54.79` | `$4.04` |
| 8 | Wilderness `Seq 2×(60+cond60+cond60)`† | `$16.53 / $24.95` | `$112–$136` | `371.8 / 518` | `12.05` | `6.49` | `30.32` | `84.56` | `73.12` | `2.51` | `75.33` | `$3.98` |

† Wilderness historical calibration relies on `#1424 Div` (Bow Hunter), not default Survivor.

### Model A (Strict recent-only) & sensitivity bounds

| # | Model A Settled USD (mean / P90) | Model A Waste / Broad % | Model A `E1` / `E2` / `E4` % | Model B Waste % (`w = 0.25 / 0.5 / 1.0`) | Model B Waste % (Low / Mid / High quartiles at `w = 0.5`) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | `$6.88 / $13.11` | `64.31 / 50.17` | `9.67 / 30.53 / 48.85` | `36.72 / 31.31 / 26.28` | `41.00 / 30.91 / 23.81` |
| **2** | **`$10.26 / $17.10`** | **`49.05 / 28.31`** | **`13.86 / 43.47 / 65.37`** | **`17.23 / 12.60 / 9.14`** | **`20.53 / 12.21 / 7.24`** |
| 3 | `$13.85 / $23.57` | `44.72 / 28.31` | `16.96 / 48.56 / 70.95` | `14.94 / 10.45 / 7.31` | `17.33 / 10.13 / 6.14` |
| 4 | `$15.14 / $25.34` | `43.71 / 27.32` | `17.64 / 49.82 / 76.37` | `14.56 / 10.51 / 7.36` | `16.54 / 9.92 / 6.25` |
| 5 | `$10.90 / $16.55` | `52.80 / 34.50` | `10.87 / 42.07 / 70.34` | `19.97 / 13.82 / 9.86` | `21.60 / 13.08 / 8.03` |
| 6 | `$15.23 / $25.11` | `43.85 / 30.72` | `14.57 / 51.21 / 60.23` | `14.10 / 9.32 / 6.77` | `15.19 / 8.82 / 5.71` |
| 7 | `$8.63 / $14.10` | `67.44 / 47.67` | `8.73 / 26.37 / 40.18` | `39.92 / 30.63 / 22.39` | `53.97 / 29.77 / 14.27` |
| 8 | `$17.27 / $26.00` | `50.96 / 26.43` | `15.23 / 40.15 / 56.41` | `18.91 / 12.05 / 6.15` | `30.08 / 9.03 / 2.53` |

- **Uncertainty collapse:** on Design 3, the Low-to-High stress waste span narrowed from **`75.77` percentage points** in the un-audited prior model (`v1`: `14.8%–90.6%`) to **`62.33`** in `v2` Model A and **`11.19` percentage points** in `v2` Model B (`6.14%–17.33%`).
- **Strict `E3` sensitivity:** incorporating `0/20` observed (`0/6` deeply assessed, `25%` detection assumed on remaining logged lives) gives **`1.32%`** strict `E3` yield for Design 2 (`4.95%` under a weaker prior).

## Small-sample discrimination limits and EVSI anti-waste protocol

Exact binomial and Fisher bounds confirm what `N = 1–4` independent lineages can and cannot settle:

| Independent lineages `N` | `P(>=1)` at `p = 0.25` | `P(>=1)` at `p = 0.50` | 95% Clopper-Pearson upper if `0/N` (1-sided / 2-sided) | Best 2-sided Fisher `p` (`N/N` vs `0/N`, `N` per arm) | What `N` can settle |
| ---: | ---: | ---: | ---: | ---: | --- |
| `1` | `25%` | `50%` | `95.0% / 97.5%` | `1.000` | Existential discovery & failure diagnosis |
| `2` | `44%` | `75%` | `77.6% / 84.2%` | `0.333` | Discovery & presence check (at `p = 0.50`, `0/2` still occurs `25%` of the time) |
| `3` | `58%` | `88%` | `63.2% / 70.8%` | `0.100` | Higher-chance discovery (`0/3` caps `p <= 63.2%` 1-sided) |
| `4` | `68%` | `94%` | `52.7% / 60.2%` | `0.029` | First `N` per arm where unanimous `4/4 vs 0/4` reaches `alpha = 0.05` |

Never fund `N = 1–3` lives expecting causal proof of a modest effect (`#383` showed `1–2%` log-rank survival power at `n = 5/arm`). Instead, pre-register a **decision-flipping matrix** so both positive *and* clean negative outcomes trigger a concrete action:

| Sealed observation | Next engineering / product action |
| --- | --- |
| Accepted investment never enters `update_plan` or explicit disposition | Isolate initial capture timing offline against successful captures |
| Captured, then silently dropped across revision/cut | Investigate working-state revision retention |
| Preserved before save, missing on verified Resume | Stop affected play and repair Resume/board delivery |
| Failure→repair→confirmation occurs, never published or absent from view | Inspect curator capture, ranking, or context competition |
| Lesson delivered before comparable opportunity, ignored or mistake repeated | Freeze matched offline first-choice comparison for salience/attention |
| Selected investment pays off cleanly | Retain current player; run `$0` `#143` Watch comprehension comparison on the fresh trace |
| Death before payoff | End lineage honestly; separate survival hazard from follow-through |

### Contract-legal between-sitting continuation gates

Apply strictly **after sealed sitting closeout and before successor admission** (no mid-sitting rescue, patching, or silent extension per [development workflow](../workflows/development.md#minimum-checks-and-escalation) and [campaign run](../operations/campaign-run.md#clean-stop-resume); retain all stopped/dead lives in the denominator):

1. **Integrity & survival:** verified clean terminal, settled receipts, released custody, matched save/board, alive survivor, no Pause or disallowed unknown delivery.
2. **Resources:** valid authorization, `0` active holds, finish reserve and expiry margin intact, conservative continuation headroom `>= 0` across all lanes.
3. **Sitting-1 information gate (`t = 60 m`, `~$4.50` spent):** continue to Sitting 2 *only* if there is at least one locked unfinished investment with a plausible return payoff **or** a documented self-authored failure/repair lesson with a plausible next opportunity (note: an omitted board entry alone does not fail S1 if a concrete investment or lesson is live, as `#1648` showed). Declining S2 saves `~$9`.
4. **Sitting-2 incremental gate (`t = 120 m`, `~$9.00` spent):** continue to Sitting 3 *only* if the locked investment/lesson remains open with visible progress or actionable remaining prerequisites. Declining S3 saves `~$4.50` and `82m20s` occupied time.
5. **Life-2 gate:** authorize and start Life 2 (under a **separate run-ledger scope** and fresh authorization envelope so an incomplete Life 1 receipt cannot block Life 2 per [run-ledger contract](../contracts/run-ledger.md#conservative-continuation)) *only* if Life 1 died before its opening cap or did not already settle the next engineering decision. (Note: the Monte Carlo's `32.28%` Life-2 start rate models the narrower proxy trigger—opening death or zero broad actionable `E1`/`E2` signals.)

## Ready-to-approve Life 1 sequential proposal (pending separate owner approval)

- **Profile & code:** Authentic Shelter (`default` ordinary Survivor build with explicit build limits per `#ordinary-survivor`), **unchanged `main`** (no prior prompt-shaping pass).
- **Schedule & stop mechanism:** `60 m` Sitting 1 → sealed gate → `60 m` Sitting 2 → sealed gate → optional `60 m` Sitting 3 (`3 h` play cap, `259 m` max occupied lead time, `155.8 m` expected occupied — fits entirely inside the `426 m` remaining `#1602` gameplay allocation with zero memory-bucket transfer). Because [campaign supervision](../operations/campaign-supervision.md) enforces no automatic wall-clock custody deadline, each planned sitting stop uses a timed operator `request-finish-up` invoked by minute `55–58` from sitting invocation (leaving margin if `60 m` is a hard play cap, with `75 m` total allowance through grace and exit as in `#1638`/`#1648`). Omit `--commitment-stop-usd` (or set strictly `> $18.24` / `> $20.99`) so temporary `$2.74788` holds cannot prematurely latch.
- **Continuation minima at each Resume:** verify `0` active holds, at least `$6` finish reserve (`R_remaining >= 6`) and prior finish-spend floor, conservative headroom `>= 0` across all lanes, and proposed `--min-remaining-seconds 5400` (`> 90 m` envelope expiry margin, using an 8-hour Life 1 envelope window).
- **Pricing (`$4.50/h` planning rate, `H = $2.74788`, `$1` padding, `R = $12` finish reserve):**
  - Closed sitting allowance `A = ceil(4.50 + (u + 1)H + 1) = $11` (`u = 1` unresolved hold) or `$14` (`u = 2` holds).
  - Rolling authorization envelope `E = $12 + 4A = $56` (`u = 1`) or **`$68`** (`u = 2`, conservative).
  - **Expected actual settled spend for Life 1:** **`$6.81` mean (`$12.92` P90)**.
- **Separate Life 2:** not pre-authorized here; if Life 1 triggers the Life-2 gate, authorize Life 2 under a separate `$56/$68` envelope and separate run-ledger scope (if both lives reach their full `518 m` cap, `92 m` would return from unused memory under `#occupied-lead-time`).

## Limits and reproduction

- **Limits:** Pre-`#1442` audits (`#1304 r4`, `#1385 r3`, `#1424 Ref/Div`) reflect earlier prompts/working-state versions (`#1424 Div` also used Bow Hunter), so Model A (`28.31%` broad waste) and Model B (`8.72%`) bracket transfer uncertainty rather than guaranteeing exact future rates. Simulated sequential gates are proxy models (`openable_board`/candidate/publication triggers) rather than exact replicas of the lead's engineering-decision gate. Conditional stopping reduces expected spend but requires keeping every stopped/dead lineage in reported denominators to prevent selection bias.
- **Tracked reproduction assets:** [empirical-run-modeling-445.json](assets/empirical-run-modeling-445.json) stores the complete deterministic `seed = 445` (`10,000` trials × `128` model/sensitivity rows) simulation outputs, extracted 43-log empirical parameters, and 4-long-run summary counts extracted at `bafb55ca` (`--verify` byte-identical); [four-long-run-audit-events-445.json](assets/four-long-run-audit-events-445.json) stores the itemized `E1`, `E2`, `E3`, `E4`, and `S1`-gate event lists with exact `host.jsonl` / `facts.jsonl` citations across `#1304 r4`, `#1385 r3`, `#1424 Ref`, and `#1424 Div`. Standing run-sizing guidance is maintained in [development runs](../development-runs.md#prospective-run-sizing-and-sequential-gating).
- **Primary inputs verified at `bafb55ca`:** all 43 sealed `host.jsonl` files in `.runtime/evidence/` (`37` sittings, `19` gameplay lives plus `#1625`), `data/evaluation/runs.jsonl`, `data/evaluation/run-metrics.jsonl`, `data/evaluation/runs-historical-v3.jsonl`, `docs/acceptance/2026-12-28-run-sizing-and-next-steps-assessment-445.md`, `docs/operations/campaign-run.md`, `docs/operations/campaign-supervision.md`, `docs/contracts/run-ledger.md`, and `docs/workflows/development.md`.
