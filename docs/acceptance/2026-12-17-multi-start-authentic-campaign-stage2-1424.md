---
owner: lead
status: historical
kind: measurement
date: '2026-12-17'
scope: 'Paid Option A two-start Authentic Campaign Stage 2 execution, independent opposite-family adjudication (0 visual PNG reads), supplemental Q4 verification receipts, and #666 transfer comparison for #1424 on main 984932c4'
---

# Two-start Authentic Campaign Stage 2 measurement and adjudication (`#1424`)

## At a glance

- **Executed on exact clean `main` `984932c404ed31ed34abe8a2a01eda76ff711a6b` (`source_dirty: false`) with zero watched-path diff from Stage 1 `2d213081`:** Exact-HEAD native build `.runtime/computer-builds/984932c404ed31ed34abe8a2a01eda76ff711a6b/` (`bridge.dylib` `36c37b62...`, `fixture` `021ed29b...`), serialized macOS SDL qualifications (`qual-native`, `qual-pipeline`, `qual-lock`), and `ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py` (`6 passed`, `0 skipped`) all passed before launch. `.runtime/user/` was reset to the four baseline config files (`options.json` `132c5f3d...`) before Reference launch and again between Reference sealing and Diverse launch.
- **Six-for-six clean `orderly_stop` sessions, zero deaths, zero evicted frames, zero Sleep holds, and `$36.69` combined settled spend (`$23.31` under the `$60.00` Option A ceiling):**
  1. **Start 1 — Reference (`authentic-campaign-ref-1424-r1`, `0cb79571...`, `auth-1424-ref-r1`):** `3` sessions (`2` Clean Resumes), `2,028` settled hands-on decisions (`8,001` actions), **`57.417` in-game hours**, `43` applied cuts (`0` uncovered), `69` live Curator publications (`v0`→`v69`, `316` facts / `296` current, `32` current articles), **`3/3` sessions `100%` Curator tail-drained (`0` unexamined, `0` breaker trips)**, `3/3` admissions `ok: true` live `spectator-probe/1` (`+1` attributed `--sibling-session` probe with Sleep OFF). Revoked immediately at **`$16.992797`** tracked (`$13.093903` player + `$3.898894` Curator Flex) vs. **`$16.934190`** OpenRouter key delta (`-$0.058607`, matching a single failed S03 Curator `502` `request-7` local settlement of `$0.058607`).
  2. **Start 2 — Diverse (`authentic-campaign-div-1424-r1`, `3a181f60...`, `auth-1424-div-r1`):** `3` sessions (`2` Clean Resumes), `2,333` settled hands-on decisions (`8,876` actions), **`27.874` in-game hours**, `50` applied cuts (`0` uncovered), `68` live Curator publications (`v0`→`v68`, `361` facts / `357` current, `34` current articles), **`3/3` sessions `100%` Curator tail-drained (`0` unexamined, `0` breaker trips)**, `3/3` admissions `ok: true` live `spectator-probe/1`. Revoked immediately at **`$19.697522`** tracked (`$14.572307` player + `$5.125216` Curator Flex) vs. **`$19.697522`** OpenRouter key delta (**`$0.000000000` discrepancy**).
- **Honest adjudication verdicts (`Codex / gpt-6.3-astra / high`, `789 s`, `0` visual PNG reads; sealed unamended in `authentic-campaign-1424-r1-984932c4-adjudication`; Reference and Diverse evaluated separately, never pooled):**
  - **Reference frozen overall verdict — `Fail`:** `(a) Inconclusive` (CDDA Summary clipped `"Shelter -"` while `#1402` truthfully recorded the clipping), **`(b) Fail`** (parked `p3` carried an already-satisfied `abandon_when` clause across **`16` consecutive subsequent `pre-cut-watermark` opportunities** after `v75` re-parking — confirming Attempt 3 recurrence and triggering the pre-agreed zero-model watermark-presentation comparator), `(c) Pass`, `(d) Pass`, `(e) Pass`, `(f) Fail` (Q4 receipts omitted from `RC/receipts/`).
  - **Diverse frozen overall verdict — `Fail` (gameplay & operations `(a)`–`(e)` all `Pass`; frozen `(f)` `Fail`):** Passed every gameplay and operational predicate (`(a)`–`(e)` = `Pass`, `Pass`, `Pass`, `Pass`, `Pass`), while scoring `(f) Fail` under the frozen criterion requiring the Q4 receipts inside `DC/receipts/`.
  - **Supplemental post-sealing Q4 verification (`P-TRUTH`, does not rewrite frozen `(f)` verdicts):** Because `receipts/` inside `ref-...-campaign` and `div-...-campaign` originally copied only the three session `receipt.json` files without `frame-pair-reconciliation.json`, `trace-projection-4-summary.json`, or `sessions-verify-full.txt`, the Lead ran all three checks afterward without mutating any already-sealed bundle and sealed them in `authentic-campaign-1424-r1-984932c4-q4-receipts` (`e34ac2d7...`): **`2,028/2,028` Reference and `2,333/2,333` Diverse (`100.0%`, `0` SHA mismatches)** frame-pair reconciliation, `trace-projection/4` privacy checks (`2,044` Ref / `2,349` Div projected files, `0` forbidden files, `0` private leaks), and store-wide `tools.evidence verify --full` passing across all `274` studies predating the supplemental seals (the supplemental Q4 and unamended adjudication bundles independently verify against their tracked manifests; `276` studies indexed total). Both starts remain **unexposed (`0` visual PNG reads)**.
- **Key engineering & roadmap takeaways:** `#1415` (`after_deferrals: 2`, `drain_seconds: 420`) eliminated Attempt 3's residual drain tails (`6/6` `100%` drained, peak backlog `61`/`57 < 120`, `0` breaker trips); `#1416` (`158`/`223` `no-work` polls, `0` failures) confirmed clean-store selectivity; `#1417` passed **`229/229` (`111/111` Ref, `118/118` Div)** exact Python/JS `bm25_1hop` parity; `#164` cadence improved mid-window rewrites to `8.70/1,000` (Ref) and `7.08/1,000` (Div) at `8.33%` / `6.21%` warm premium (**`#445` deterministic cut leaf stays deferred**); `#1329` had **`0`** confirmed ambiguities; `#1321` stayed an order of magnitude below `~400` articles (`32`/`34`); `#666` descriptive transfer is **supported** (materially distinct Evacuee vs. Wilderness/Campground Bow Hunter trajectories without claiming isolated customization causality); and Reference's `p3` recurrence triggers the bounded zero-model watermark-presentation comparator for parked `abandon_when` rows.

[Issue #1424](https://github.com/CVX-Hull/enactive/issues/1424) · [Parent outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [Stage 1 freeze & scorecard (`PR #1435`)](2026-12-16-multi-start-authentic-campaign-stage1-freeze-and-price-1424.md) · [Archived Option A approval](../decisions/owner-decisions-archive.md#approve-1424-stage2-option-a-envelope-2026-12-16) · [Cadence #164](https://github.com/CVX-Hull/enactive/issues/164) · [Transfer #666](https://github.com/CVX-Hull/enactive/issues/666) · [Chronicle v2 #1438](https://github.com/CVX-Hull/enactive/issues/1438)

## Sealed bundles, pre-launch qualification, and spend reconciliation

Exact-HEAD pre-launch verification on clean `984932c404ed31ed34abe8a2a01eda76ff711a6b` (`source_dirty: false`):
- Prepared CDDA binary `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8` and `options.json` `132c5f3d4fd9cbcb9903bd6f547a8c9d654d7b5ff36c5d37be9db296f3d076d0` unchanged from Stage 1.
- Exact frozen Stage 1 inputs matched byte-for-byte on both starts: Reference `prompt.txt` (`6,188` B, `c95f1238...`), `curator-runner-config/5` (`535` B, `e45dfe38...`), `lineage-config/2` (`509` B, `a99b4c73...`); Diverse `prompt.txt` (`6,721` B, `9e470adb...`), `curator-runner-config/5` (`535` B, `5d6b37fb...`), `lineage-config/2` (`509` B, `4119f1ff...`).
- All six session receipts are recorded in [`data/evaluation/runs.jsonl`](../../data/evaluation/runs.jsonl) (`dev-run/4`, `study: 1424`). All ten sealed evidence bundles are indexed in [`data/evidence/index.json`](../../data/evidence/index.json):

| Sealed bundle (`984932c4`) | Files | Bytes | Manifest SHA-256 (prefix) | Role |
| --- | ---: | ---: | --- | --- |
| `authentic-campaign-ref-1424-r1-984932c4-s01` | `884` | `113,960,092` | `0882ef01f6c7a18d...` | Reference S01 (`c9937a7d...`, `orderly_stop`) |
| `authentic-campaign-ref-1424-r1-984932c4-s02` | `815` | `115,358,188` | `bda006a828fac006...` | Reference S02 (`640510bd...`, `orderly_stop`) |
| `authentic-campaign-ref-1424-r1-984932c4-s03` | `786` | `97,204,641` | `67049e68a0ff9024...` | Reference S03 (`9ab63ac8...`, `orderly_stop`) |
| `authentic-campaign-ref-1424-r1-984932c4-campaign` | `553` | `26,896,606` | `7a3fd3c189bf74df...` | Reference ledger, knowledge `v0..v69`, lineage, probes, staging |
| `authentic-campaign-div-1424-r1-984932c4-s01` | `787` | `114,928,023` | `15bcd41729579942...` | Diverse S01 (`a075b04c...`, `orderly_stop`) |
| `authentic-campaign-div-1424-r1-984932c4-s02` | `882` | `159,774,384` | `53fdcde858deae27...` | Diverse S02 (`9ece9b62...`, `orderly_stop`) |
| `authentic-campaign-div-1424-r1-984932c4-s03` | `1,193` | `205,300,714` | `580ec83cc2edb41e...` | Diverse S03 (`0d7805ee...`, `orderly_stop`) |
| `authentic-campaign-div-1424-r1-984932c4-campaign` | `484` | `30,216,223` | `8d06424306f3d32e...` | Diverse ledger, knowledge `v0..v68`, lineage, probes, staging |
| `authentic-campaign-1424-r1-984932c4-q4-receipts` | `5` | `26,335` | `e34ac2d7f9895535...` | Supplemental Q4 `frame-pair-reconciliation/1`, `trace-projection/4`, store-wide `verify --full` (`274` prior bundles) |
| `authentic-campaign-1424-r1-984932c4-adjudication` | `3` | `42,274` | `a0c7c49fe0035a52...` | Unamended independent adjudication brief, report (`reply.md` `a50b40cb...`), and `result.json` (`0` PNG reads) |

### Spend and OpenRouter key reconciliation (zero rollover, both envelopes revoked)

| Accounting line (USD) | Reference (`auth-1424-ref-r1`) | Diverse (`auth-1424-div-r1`) | Combined Option A |
| --- | ---: | ---: | ---: |
| Approved finite cap / finish reserve | `$30.00` / `$2.50` | `$30.00` / `$2.50` | `$60.00` / `$5.00` |
| Player settled (`2,296` Ref / `2,675` Div holds) | `$13.093903050` | `$14.572306500` | `$27.666209550` |
| Curator Flex/escalated settled (`597` Ref / `634` Div holds) | `$3.898894275` | `$5.125215700` | `$9.024109975` |
| Sleep lane holds & spend | `0` (`$0.00`) | `0` (`$0.00`) | `0` (`$0.00`) |
| **Local broker ledger tracked total** | **`$16.992797325`** | **`$19.697522200`** | **`$36.690319525`** |
| OpenRouter `/api/v1/key` pre-usage | `1,082.311514092` | `1,099.245704417` | `1,082.311514092` |
| OpenRouter `/api/v1/key` post-usage | `1,099.245704417` | `1,118.943226617` | `1,118.943226617` |
| **OpenRouter billed delta** | **`$16.934190325`** | **`$19.697522200`** | **`$36.631712525`** |
| **Provider delta minus local ledger** | **`-$0.058607000`** | **`$0.000000000`** | **`-$0.058607000`** |
| Revoked / active holds / unused cap | `true` / `0` / `$13.01` | `true` / `0` / `$10.30` | `true` / `0` / `$23.31` |

- **Matching local settlement for the `-$0.058607` Reference difference:** `auth-1424-ref-r1/ledger.sqlite3` contains one settled Curator hold (`9ab63ac8...`, S03 actor `actor-1-196-237-f4ca594b`, `request-7`, escalated default tier, HTTP `200` stream carrying `provider-error-event` code `502` `provider_unavailable`, `host_end.ok: false`) settled locally at exactly `$0.058607`. Subtracting that single failed-request local settlement from `$16.992797325` reproduces OpenRouter's aggregate `$16.934190325` delta to nine decimal places (aggregate key snapshots do not expose per-request invoices). Per `P-TRUTH`, the local settlement is preserved as recorded.
- **Missing-usage holds:** `19/19` Reference and `39/39` Diverse `missing_usage` holds are `100%` Curator `flex-capacity-deferred` SSE `429` events with `$0` local settlement and no additional charge visible in aggregate OpenRouter key reconciliation (`0` non-429 missing-usage holds). Note: passing `--spend-ledger` to `tools.run_ledger totals` when `accounting_complete: true` conservatively double-counts zero-cost Flex `429` hold amounts into both `conservative_exposure_usd` and `2 × largest`; strict receipt `totals` (`admit: true`) plus exact OpenRouter `/api/v1/key` checks governed S03 admission cleanly.

## Independent scorecard adjudication (`(a)`–`(f)`, reported separately)

Independent clean-context opposite-family adjudication (`Codex / gpt-6.3-astra / high`, `789 s`, `0` visual PNG reads; unamended report sealed in `authentic-campaign-1424-r1-984932c4-adjudication`, manifest `a0c7c49fe0035a52...`, `reply.md` SHA-256 `a50b40cb2b08f9cf...`) evaluated every predicate in the frozen Stage 1 scorecard under disjoint **Fail → Pass → Inconclusive** precedence:

| Predicate | Reference (`authentic-campaign-ref-1424-r1`) | Diverse (`authentic-campaign-div-1424-r1`) |
| --- | --- | --- |
| **(a) Visible non-Freeform creation & `#1402`** | **Inconclusive** (Evacuee / Survivor `Morgan Hale`, `24–25` creation reqs; Summary ratings: `Lifestyle underpowered; Knowledge, Offense, Defense, Social average`; CDDA Summary clipped `"Shelter -"`, `#1402` truthfully recorded clipping at `v1`) | **Pass** (Wilderness / Campground Bow Hunter `Rowan Hale`, `30` creation reqs, explicit `None!` traits, unclipped Campground location; Summary ratings: `Lifestyle underpowered; Knowledge powerful; Offense, Defense, Social average`; explicit tradeoff in `v1`) |
| **(b) Working state, `strategic-review`, & parked lag** | **Fail** (`77/77` active `abandon_when`, `6/6` exact active reviews, `1` valid recurrence cue; **parked `p3` carried an already-satisfied `abandon_when` across `16` consecutive watermarks after `v75` re-parking**, exceeding `>= 3` threshold) | **Pass** (`98/98` active `abandon_when`, `8/8` exact active reviews, `0` recurrence cues, **`0` verified `>= 3`-watermark stale parked rows**) |
| **(c) Behavioral continuity & briefing anchoring** | **Pass** (`123/123` commits carried initial anchors across `43` cuts & `2` Clean Resumes; no rigid briefing-induced fixation) | **Pass** (`151/151` commits carried initial anchors across `50` cuts & `2` Clean Resumes; adaptive water/combat/shelter pivots) |
| **(d) Post-Era-1 capability expansion & cadence** | **Pass** (`57.417 h`, `2,028` dec, `476.68 dec/wall-h`, `97.14%` non-unchanged frames, `>= 3` capability groups / `>= 0.705149` gains per wall-h, `0` deaths) | **Pass** (`27.874 h`, `2,333` dec, `429.98 dec/wall-h`, `97.09%` non-unchanged frames, `>= 3` capability groups / `>= 0.552916` gains per wall-h, `0` deaths) |
| **(e) `#1415`–`#1417`, `#164`, `#1329`, `#1321`, & probes** | **Pass** (`#1415` `3/3` `100%` drained / peak `61`; `#1416` `0` failures / `158` `no-work`; `#1417` `111/111` parity; `#164` `8.70‰` rewrites / `4.33 s` WebP p50; `0` `#1329`; `32` articles; `3/3` probes `ok`) | **Pass** (`#1415` `3/3` `100%` drained / peak `57`; `#1416` `0` failures / `223` `no-work`; `#1417` `118/118` parity; `#164` `7.08‰` rewrites / `5.04 s` WebP p50; `0` `#1329`; `34` articles; `3/3` probes `ok`) |
| **(f) Q5 unexposed sealing & reconciliation** | **Fail** under frozen rule (Q4 receipts omitted from `RC/receipts/`). *Post-sealing supplemental `q4-receipts` (`e34ac2d7...`):* `2,028/2,028` (`100%`) pairs, `0` SHA mismatches, `trace-projection/4` `0` leaks, `verify --full` pass across `274` prior bundles (`0` PNG reads) | **Fail** under frozen rule (Q4 receipts omitted from `DC/receipts/`). *Post-sealing supplemental `q4-receipts` (`e34ac2d7...`):* `2,333/2,333` (`100%`) pairs, `0` SHA mismatches, `trace-projection/4` `0` leaks, `verify --full` pass across `274` prior bundles (`0` PNG reads) |
| **Overall frozen start verdict** | **Fail** (decisive behavioral `(b)` parked-row lag recurrence + frozen `(f)` receipt-packaging omission; supplemental Q4 verification recorded separately) | **Fail** under frozen `(f)` receipt-packaging rule (all gameplay & operational predicates `(a)`–`(e)` **Pass**; supplemental Q4 verification recorded separately) |

## Quantitative telemetry: Reference vs. Diverse (never pooled)

### Survival, working state, capability expansion, and cadence (`#164`, `#445`, `#1418`)

| Metric | Reference (`authentic-campaign-ref-1424-r1`) | Diverse (`authentic-campaign-div-1424-r1`) | Comparator / gate |
| --- | ---: | ---: | --- |
| Sessions / Clean Resumes / deaths | `3` / `2` / `0` | `3` / `2` / `0` | `>= 1` Resume, `0` deaths |
| Elapsed in-game hours (S01 / S02 / S03 / **Total**) | `2.40` / `45.83` / `9.19` / **`57.417 h`** | `3.61` / `2.72` / `21.55` / **`27.874 h`** | `>= 24.0 h` (A3: `51.70 h`) |
| Active receipt wall-hours | `4.2544 h` (`15,315.9 s`) | `5.4258 h` (`19,532.8 s`) | A3: `5.6674 h` |
| Foreground turns / settled hands-on decisions / actions | `2,298` / `2,028` / `8,001` | `2,683` / `2,333` / `8,876` | `>= 1,500` decisions |
| Settled decisions per wall-hour | **`476.68 dec/wall-h`** | **`429.98 dec/wall-h`** | A3: `545.9 dec/wall-h` |
| Verified capability gains per wall-hour (lower bound) | **`>= 0.705149/wall-h`** (`>= 3` groups) | **`>= 0.552916/wall-h`** (`>= 3` groups) | Descriptive capability-cadence pair |
| Non-unchanged-frame decision rate | **`97.14%`** (`58/2,028` unchanged) | **`97.09%`** (`68/2,333` unchanged) | Descriptive usefulness pair |
| `stall.count` / `stall.longest` (S01 / S02 / S03) | `1, 0, 4` (`5`) / `17, 14, 18` | `1, 2, 2` (`5`) / `18, 20, 20` | Descriptive cadence |
| Actions per settled input call | `3.945` | `3.805` | A3: `2.94` |
| Retained-source evictions (`evicted_count`) | **`0`** | **`0`** | `0` required (`pin_all_frames`) |
| Applied cuts / held-back notices / uncovered cuts | `43` (`16/14/13`) / `45` / **`0`** | `50` (`14/15/21`) / `52` / **`0`** | `>= 10` cuts, `0` uncovered |
| Mid-window context-eviction rewrites (`/ 1,000` fg) | `20 / 2,298` (**`8.703‰`**) | `19 / 2,683` (**`7.082‰`**) | A3 `11.04‰`; `#445` trigger `> 20‰` |
| Eviction warm premium (`%` fg / `%` total tracked) | `$1.4160` (`10.81%` / **`8.33%`**) | `$1.2229` (`8.39%` / **`6.21%`**) | `#445` trigger `> 15%` total |
| Qualifying WebP responses / WebP `4xx` refusals | `2,285` / **`0`** | `2,664` / **`0`** | `>= 50` WebP, `0` `4xx` |
| WebP `first_chunk` p50 / p95 (`response` p50 / p95) | **`4.328 s`** / `8.325 s` (`5.420` / `11.116 s`) | **`5.042 s`** / `9.078 s` (`6.084` / `10.946 s`) | `first_chunk` p50 `< 8.026 s` |
| `#1418` normal / aborted-actor successor recoveries | `43` / `0` | `56` / `0` | `0` aborts (`1` actor/session) |
| Combined burn per decision (`tracked / dec`) | **`$0.00838/dec`** | **`$0.00844/dec`** | Stage 1 band `$0.0049–$0.0086` |

### Curation, Hygiene, retrieval parity, ambiguity, scale, and spectator (`#1415`–`#1417`, `#1329`, `#1321`)

| Metric | Reference | Diverse | Comparator / gate |
| --- | ---: | ---: | --- |
| `#1415` Flex deferrals / default escalations / escalated wins | `19` / `15` / `14` (`1` `502` error) | `39` / `32` / `32` | `after_deferrals: 2` challenger |
| `#1415` Curator tail drains (S01 / S02 / S03 ops) | `732/732`, `659/659`, `640/640` (**`100%`**) | `636/636`, `715/715`, `990/990` (**`100%`**) | A3 had `56`/`46` residual tails |
| `#1415` Drain seconds (S01 / S02 / S03) | `97.6 s` / `51.2 s` / `190.8 s` | `142.1 s` / `148.7 s` / `172.3 s` | `<= 420 s` challenger ceiling |
| `#1415` Peak unexamined backlog / breaker openings | **`61`** / **`0`** | **`57`** / **`0`** | `< 120` backlog, `0` trips |
| `#1416` Hygiene runs / non-deferred failures / `no-work` polls | `0` / **`0`** / `158` | `0` / **`0`** / `223` | Clean-store rule (`0` triggers) |
| `#1417` Live `player_knowledge_query` / zero-hit rate | `111` / `4.50%` (`5/111`) | `118` / `1.69%` (`2/118`) | Live `bm25_1hop` telemetry |
| `#1417` Exact Python/JS `bm25_1hop` parity | **`111/111` (`100%`)** | **`118/118` (`100%`)** | Exact JSON/order/snippet match |
| `#1417` Read-proxy MRR (qualifying read-backed queries) | `0.340` (`9` queries) | `0.646` (`15` queries) | Descriptive only (small sample) |
| `#1329` Confirmed spatial/social ambiguity recurrences | **`0 / 316` facts** | **`0 / 361` facts** | Keep `#1329` parked |
| `#1321` Final facts (`current`) / article revs (`current`) | `316` (`296`) / `47` (`32`) | `361` (`357`) / `50` (`34`) | `~400` current-article trigger |
| Live `spectator-probe/1` admission coverage | **`3/3` `ok: true`** (`+1` attributed Sleep-OFF sibling probe) | **`3/3` `ok: true`** (`0` failures) | `>= 1` `ok: true` / admission |

## `#666` side-by-side transfer comparison and follow-on dispositions

Both starts ran on the identical `984932c4` runtime and diverged cleanly in opening setting, hazards, survival responses, and post-Era-1 capability routes without pooling:
- **Reference (`Morgan Hale`, Evacuee / Evac Shelter `A-23`):** Maintained shelter base, cleared Unity roadblock barricades to recover a `31%`-fuel coupe, established rural-house tailoring (`theoretical tailoring 2`, makeshift sling, `2-by-arm guards`), repeatable cooking, and completed a simple knife spear over `57.42 h`.
- **Diverse (`Rowan Hale`, Wilderness / Campground Bow Hunter, explicit starting tradeoff):** Confronted Day-1 frozen water and frozen food constraints, scouted barns and hunted wildlife with a bow, survived a pursuing zombie dog via antiseptic/bandaging wound treatment and corpse pulping, built repeatable bulk water processing, and salvaged sheet metal from a dairy-farm freezer to craft a makeshift pot and brazier over `27.87 h`.
- **Transfer conclusion:** **`#666` descriptive transfer is supported** across two materially distinct ordinary openings, with comparable stability (`476.7` vs. `430.0 dec/wall-h`, `97.14%` vs. `97.09%` non-unchanged frames, `5` stalls each, `0` uncovered cuts, `100%` drain completion). Because world seed, scenario, location, profession, skills, and initial gear all differed together, this comparison **does not isolate the causal effect of character customization**.

### Concrete follow-on dispositions (zero new runtime spend triggered here)

1. **Parked-row `abandon_when` recurrence (`#445`):** Reference's `16`-watermark stale `p3` lag confirms Attempt 3's pattern. Per the [15 December owner decision](../decisions/owner-decisions.md#decision-models-assessment-and-offline-reader-probe-1429-2026-12-15), this justifies registering a bounded `$0.00` zero-model **watermark-presentation leaf** (surfacing parked rows' `abandon_when` clauses at existing `pre-cut-watermark` notices) rather than a model-based monitor.
2. **`#1415` challenger adoption:** Retaining `after_deferrals: 2` and `drain_seconds: 420` for future campaign configs is strongly supported (`6/6` `100%` drained vs. Attempt 3's residual tails, `0` breaker trips, peak backlog `61`/`57`). Separately, local broker settlement of failed HTTP-200 `provider-error-event` `502` streams (`$0.058607` local settlement) warrants a small accounting hygiene check when broker code is next touched.
3. **Parked leaves remaining cleanly deferred:** **`#445` deterministic cut leaf** stays deferred (`8.70‰`/`7.08‰ < 20‰` and `8.33%`/`6.21% < 15%`); **`#1329`** stays parked (`0` ambiguities); **`#1321`** stays parked (`32`/`34` articles << `~400`, `229/229` exact `bm25_1hop` parity); **`#1367`** stays parked (`gpt-6.1-terra` Flex active with clean Standard escalation); **`#1429`** stays conditional (`0` reader-regime failures compromised adjudication); **`#1342` / Sleep retirement** stay batched to `campaign-run/20`; **`#177`** stays under `#1083` No-Go.
4. **Unblocked post-`#1424` next gates (awaiting owner go-ahead & milestone frontier re-check):** Post-`#1424` milestone frontier re-check (`#445` / `#143` / `#191`), `$0.00` multi-start human-voice + claim-entailment Chronicle v2 probe (`#1438`, now holding two sealed distinguishable lineages at `0` PNG reads!), and mid-term `#191` second-game selection.
