---
owner: lead
status: historical
kind: review
date: '2026-12-30'
scope: 'Milestone #18 ($0, zero live game launches): offline #1690 cross-world transfer feasibility check and 40-hour #1602 outcome review with next-cycle roadmap reset options (#1735, #1690, #1602, #445)'
---

# Offline `#1690` feasibility verified clean-subset pre-seeding requirements and one natural `s03` lesson; 40-hour `#1602` review records `1,844/2,400 m` (`76.83%`, `shared` `-100 m`) and `$60.79/$200.00` spent with `Willowdale` at `155.764` h (`0` deaths)

## At a glance

1. **Part A (`#1690`, `$0`, zero live game launches) — Offline cross-world transfer feasibility:**
   - **Offline component checks against `main` (`96d4356d`)** with a local temp fixture (`tools/knowledge_export.py`, `tools/campaign_package.py`, `tools/curator_host/live_runner.py`, `harness/curator/runner.py`) on `Willowdale`'s final drained `v132` repository (`.runtime/knowledge/m16-terra-shelter-445`). These checks exercise export, selected package-knowledge invariants, hygiene refusal with a dummy reader, and runner construction/baseline look (`deliver=None`); they do not run a full supervised launch or live `player_source` call.
   - **Exporting raw `v132` to fresh world labels leaks donor metadata and non-`Clean` records:** `knowledge_export.export` emits `228` active game-scoped facts, `28` active game-scoped articles, `16` `archive.records` (including `Mixed`/unvetted prose), `111` donor `frame_clocks` labels (e.g., `0cb99348a5894e9a8903aac8e16dae00-14504: "12:53:36PM"`), `coverage: {schema: "curator-coverage/2", session: "s05", actor: "actor-1", last_step: 623}`, and `selection.session_aliases` mapping `s01`–`s05` to `m16-terra-shelter-445-s01`–`s05`.
   - **Post-export withholding is blocked by contract:** `tools/campaign_package.py:332-340` requires `private/units.json` to match `knowledge-units/2` of `private/knowledge-full.json` and requires `delivered-knowledge.json` to match `private/knowledge-full.json` minus `selection` ("withholding is retired"). Delivering only vetted `Clean` records therefore requires constructing a **fresh pre-seeded `knowledge.Repository` (`v1`)** containing only vetted records, clean provenance, and empty `frame_clocks`, then exporting via `tools.knowledge_export`.
   - **`coverage` and `provenance` startup requirements verified:**
     - `knowledge_export.export` **refuses** a non-empty `v1` repository missing `coverage.json` (`KnowledgeError: v1: records without a coverage stamp`).
     - A clean `v1` repository containing `toilet-liquid-pour-into-held-vessel`, `coverage.json`, empty `frame_clocks: {}`, and donor frame citations **passes** `knowledge_export.export` (`facts=1, articles=0, archive=0, frame_clocks=0`) and the checked `campaign_package` knowledge invariants (`Knowledge(...)`, `selection_matches`, `knowledge-units/2`, `delivered == expected_public`), while still retaining donor `seen.order: [3, 1, 128]`, coverage step `128`, and donor `citation_source_ids` in the exported files.
     - `tools/curator_host/live_runner.py:342` (`Sessions.hygiene`) **refuses** (`Outcome(state=None, refused=True)`) when `coverage['session'] != self.reader.run.name`, so foreign donor coverage safely prevents hygiene from running against the wrong session. On startup with a fresh `TagLook`, `DeliveringRunner._look()` cleanly baselines existing `v1` (`baseline: False`, `versions: ['v0', 'v1']`, `restore: None`).
     - **Gap noted:** exporting with empty `frames: {}` and `sessions: {}` in `provenance.json` unexpectedly **succeeded** while still retaining donor `seen.order: [3, 1, 128]`, coverage step `128`, and raw donor `citation_source_ids` (`235c330787a74adf9bb5c2f05ec43c0e-{6705,6769,6771}`) inside `delivered-knowledge.json`. Any `#1690` pilot must keep donor PNGs out of the fresh world's `source-index.json` (`P-ISOLATION`), audit residual donor metadata (`seen.order`, coverage step, citation IDs), and verify `player_source` degrades cleanly on absent cross-world source IDs.
   - **One natural, source-backed lesson selected:** `toilet-liquid-pour-into-held-vessel` (`curator-fact/8`, `published_in: "v57"`, `scope: {"game": "cdda"}`, `statement_kind: "outcome"`, `needs_review: false`, `stale_citations: []`; present in `v81-unrelated-full.json` and unflagged in `v81-manual-bleed-audit.md`, though not listed as its own markdown row). Visually verified across all three sealed `s03` PNGs:
     - `235c330787a74adf9bb5c2f05ec43c0e-6705.png` (`Spring, day 62`, `1:37:33 PM`, `Weight : 22.4/99.2 lbs`): `What to do with the water (7) from toilet` → `c Pour into a container`.
     - `235c330787a74adf9bb5c2f05ec43c0e-6769.png` (`1:37:33 PM`): `Pour water (7) | 1.75 L into`, `Weapon held: coffee pot | Storage (L): 3.00 L`.
     - `235c330787a74adf9bb5c2f05ec43c0e-6771.png` (`1:37:36 PM`, `Weight : 26.2/99.2 lbs`): `Wield: coffee pot > 7 water`.
   - **Uptake vs. causal power (`C-STUDY`):** Paid `#1690` cross-world reuse remains **parked** under `P-ISOLATION` until separate owner approval. A single seeded sitting (`~$5`) can test **one instance of uptake and execution**, never causal survival benefit.
2. **Part B (`#1602`, `$0`) — 40-hour Outcome Review (`2,400 m` baseline) and `$200` standing ceiling:**
   - **Occupied lead time across `74` live issue lines and the `#1735` draft estimate (`75` entries)** (`74` live-recomputed pre-`#1735` across `803` issues, `0` unparsed, plus `#1735` itself estimated as `memory 15m | shared 25m`): **`1,844 / 2,400 m` (`76.83%` used; `556 m` remaining)** — `636 m` measured (`34.49%`) and `1,208 m` estimated (`65.51%`). Of the `74` pre-`#1735` source lines, `60` are estimated-only, `11` measured-only (counting explicit `memory 0m measured` on `#1704`), and `3` mixed (`#445`, `#1622`, `#1648`); including `#1735`'s draft estimate gives `61` estimated-only, `11` measured-only, and `3` mixed across `75` entries. `PR #1699` remains unmeasured on `#445`.
   - **`shared` overage noted honestly:** `shared` sits at **`340 / 240 m` (`-100 m`, `18.44%` vs. `10%` target)** due to repeated milestone sealing, evaluation, archive, dependency, and review-fix closeouts across Milestones `#14`–`#18`. All other active buckets stayed inside target (`gameplay` `1,052 / 1,080 m`, `memory` `153 / 360 m`, `responsiveness` `149 / 480 m`, `spectator` `150 / 240 m`; `video` and `second` stayed at `0%` / `0 m`).
   - **Cumulative standing API spend (`2026-12-29` `$200.00` ceiling):** Milestone `#14` (`$13.721244975`) + `#15` (`$19.60049505`) + `#16` (`$15.41128285`) + `#17` (`$12.058266475`) + `#18` (`$0.00`) = **`$60.791289350 / $200.00` (`30.40%` used; `$139.208710650` remaining, `$0.00` unresolved exposure)**. All prior authorizations are revoked.

**Not shown.** This review launched zero games and spent `$0.00`. It did not execute a live `#1690` cross-world transfer (still parked under `P-ISOLATION`), did not run a full supervised launch with `deliver` enabled or test `player_source` runtime behavior on missing cross-world citation IDs, did not run a manual prose audit on `v132` (only `v81` was manually audited; `v132` had `0/272` regex hits), did not diagnose the root cause of `s06` `op_seq: 298` `unknown` native delivery (or verify `s06` save persistence, native exit zero, and full trace projection), and did not resolve `PR #1699`'s unmeasured `shared` minutes or convert the `60` pre-`#1735` (`61` incl. `#1735`) estimated-only `#1602` lines to measured clocks.

## Part A — `#1690` offline feasibility & Fisher exact minimum attainable *p* / power table

### Clean-subset pre-seeding checklist (before any future `#1690` approval)

1. Build a fresh `knowledge.Repository` (`v1`) with only manually vetted `Clean` `scope: {"game": "cdda"}` records (starting with `toilet-liquid-pour-into-held-vessel`, `curator-fact/8`), excluding `Mixed`/`Unclear`/`Pure Episode` records and `archive`.
2. Supply `coverage.json` (`curator-coverage/2`) and keep `frame_clocks: {}` so donor world timestamps do not leak into `delivered-knowledge.json`; keep donor PNGs out of the fresh world's `source-index.json`.
3. Export via `tools.knowledge_export` (passes `campaign_package` `knowledge-units/2` and exact equality checks without bypassing withholding retirement).
4. Audit residual donor metadata (`seen.order`, coverage step, and donor `citation_source_ids`) and verify in a dry fixture how the player host handles `player_source` calls referencing donor `citation_source_ids` absent from the fresh world's `source-index.json`.
5. Keep `P-ISOLATION` untouched until explicit owner cross-world reuse approval records whether the test is an uptake pilot or a causal comparison.

### Fisher exact two-sided minimum attainable *p* and illustrative power

Assuming `~$5` per fresh single sitting (`~$10` per paired treated-vs.-empty-control replicate). For `n >= 2`, minimum attainable *p* occurs at complete separation (`k = n` vs. `k = 0`); at `1 vs. 1`, every outcome yields `p = 1.0000`. Illustrative power uses two-sided Fisher exact `α = 0.05` under independent `20%` vs. `80%` binary success rates (non-monotonic due to discreteness):

| Starts per arm (`n vs. n`) | Min. attainable two-sided `p` (`2 / C(2n, n)`) | Exact power (`20% vs. 80%`, `α = 0.05`) | Rough API cost | Claim supported |
| ---: | ---: | ---: | ---: | --- |
| `1 vs. 1` | `1.0000` | `0.00%` | `~$10` | Uptake observation only (zero causal significance) |
| `2 vs. 2` | `0.3333` | `0.00%` | `~$20` | Underpowered |
| `3 vs. 3` | `0.1000` | `0.00%` | `~$30` | Borderline `p = 0.10` only at perfect separation |
| `4 vs. 4` | `0.0286` | `16.78%` | `~$40` | First `p < 0.05` cell (only at `4/4` vs. `0/4`) |
| `5 vs. 5` | `0.0079` | `37.58%` | `~$50` | `p < 0.01` only at perfect separation |
| `6 vs. 6` | `0.0022` | `27.49%` | `~$60` | Small-sample causal separation |
| `8 vs. 8` | `0.000155` | `59.81%` | `~$80` | Moderate sample; `~60%` power at `20% → 80%` |
| `12 vs. 12` | `7.396e-07` | `81.15%` | `~$120` | `> 80%` power for `20% → 80%` effect (`~1,440 m` lead time) |

## Part B — 40-hour `#1602` outcome review (Milestones `#1`–`#17`)

### Occupied lead-time rollup (`Lead time #1602`, `75` entries incl. `#1735` draft estimate)

| Bucket | Target | Recorded (meas / est) | Share of used | Remaining vs. cap |
| --- | --- | ---: | ---: | ---: |
| Gameplay and autonomy | 45% · `1,080 m` | `1,052 m` (`538` / `514`) | `57.05%` | `+28 m` (`+235 m` w/ return) |
| Memory and continuity | 15% · `360 m` | `153 m` (`0` / `153`) | `8.30%` | `+207 m` |
| Useful responsiveness | 20% · `480 m` | `149 m` (`59` / `90`) | `8.08%` | `+331 m` |
| Live spectator and control | 10% · `240 m` | `150 m` (`4` / `146`) | `8.13%` | `+90 m` |
| Shared engineering and admin | 10% · `240 m` | `340 m` (`35` / `305`)* | `18.44%` | `-100 m`* |
| Video and second-game | 0% · `0 m` | `0 m` (`0` / `0`) | `0.00%` | `0 m` |
| **Total** | **100% · `2,400 m`** | **`1,844 m`** (`636` / `1,208`) | **`100.00%`** | **`+556 m`** |

`*`Excludes unmeasured `PR #1699` `shared` minutes (`7m07s` PR window). Per `#occupied-lead-time`, unused `memory` time (`207 m`) may return to `gameplay` (`+28 → +235 m`). Pre-`#1735` source lines (`74`): `11` measured-only (counting explicit `memory 0m measured` on `#1704`), `60` estimated-only, and `3` mixed (`#445`, `#1622`, `#1648`); including `#1735`'s draft estimate (`memory 15m | shared 25m`) gives `11` measured-only, `61` estimated-only, and `3` mixed across `75` entries.

### Demonstrated user benefit vs. remaining unqualified gaps (Milestones `#1`–`#17`)

- **Demonstrated across Milestones `#1`–`#17`:**
  - **Self-directed multi-day continuity (`#445`):** Fresh Authentic Shelter repeat `Willowdale` (zero hints, unchanged guide, empty save & knowledge start, `0` deaths, `0` departures) reached **`155.764` game-h (`6.49` days, `3,788` decisions, `137.92 h` / `88.5%` long activities)** with `5/5` zero-gap drained publication carries (`v32`, `v53`, `v81`, `v106`, `v132`), `0` silent plan drops across `289` working-state commits, `6/6` live `spectator-probe/2` passes (`bleed_pixels: 0`), and `0%` retries across `1,885` Milestone `#17` requests. Earlier `Marksville` (`#1723`) reached `25.182` h alive (`day_check` pass), and `#896` (custom `12/12/12/12` `overpowered` Survivor) reached `168 h 24 m`.
  - **Safety, custody, and spend guardrails:** Empty fresh-save check and concurrent-hold `--commitment-stop-usd` floor (`#1727`), IPv6-to-IPv4 pre-dispatch TLS fallback (`#1722`, `0` `503`s in M15–M17), player-host MCP dependency update (`#1683`, `cross-spawn 7.1.2`, zero overrides), and exact `unknown`-delivery input fencing without replay (`s06` `op_seq: 298`, honest `player_finish`). Every authorization revoked cleanly (`$0.00` unresolved exposure across M14–M17).
  - **Memory isolation & hygiene:** After admission-time scope separation (`PR #1715`) and curator prompt/gate separation (`#1728`), observed manual prose bleed on unrelated-world exports was **`41.14%` (`v81`, `65/158`, `0` `pixel`/`offset`/`name`, `1` `Pure Episode`)** compared with `62.94%` (`v95`, `124/197`) across two distinct corpora, and the `v132` regex screen returned `0/272` hits (heuristic floor only).
  - **Watch & offline storytelling:** Hardened Watch (`#1710`) accepted by the owner; Story-First Episode One v13 (`#1475`) accepted at Stage 3.
- **Still unqualified or open:**
  - **Default-stat 7-day (`168 h`) survival:** **Not achieved** (`155.764` h, `12.236` h short after `s06` ended `failed_post_actor` on `op_seq: 298` `unknown` native delivery, the third and final authorized sitting). Strict single-frame `lineage.day_check` remains `passed: false` (`s03` `seq 91`, waking `very thirsty` cleared `104` game-s later).
  - **`s06` `unknown` native delivery & incomplete drain:** Root cause of `op_seq: 298` `unknown` native delivery is unexplained (`debug.log` and `native-console.log` recorded no error line; `s06` save persistence, native exit zero, and full trace projection remain unverified). `s06` curator drain stopped incomplete (`curator-runner` `SIGTERM` at `v144`, final poll `unexamined_ops: 13`).
  - **Cross-world memory benefit (`#1690`, `#457`):** Zero live cross-world transfers run (`P-ISOLATION`); `v81` retains `64/158` `Mixed` (`40.51%`, incl. `23` non-claim caveats) and `65/158` confirmed bleed (`41.14%`, incl. `1` `Pure Episode`), plus `1` `Unclear`, and `v132` has no manual prose audit.
  - **Frame-reader identity & other deferred charter surfaces:** `same_identity` stays `"unknown"` across all Resume boundaries; `#164` challenger route remains inconclusive (`No-Go` offline screen); `#143` video/UI, `#191` second-game portability, `#177` supervised play, Windows runtime of `cross-spawn 7.1.2`, and human takeover remain unqualified at `0%`.

## Ranked next-cycle roadmap reset options (for owner decision; `#143`/`#191`/`#177` remain `0%` until direction)

1. **Recommended — Close the `s06` reliability gap & reach verified default-stat `168 h` (`#445` / `#164`, `~$5–$12` + `$0` diagnosis):** Inspect `s06` (`op_seq: 298`) custodian/SDL event delivery offline (`$0`), fix any deterministic lost-ACK bug if reproduced, and decide whether to resume from `s05` (`v132`, last verified `lineage-head/4` checkpoint) or run a fresh opening (`#1519`) to avoid cherry-picking. Note: resuming `s05` would fork a recovery branch rather than repairing `s06`.
2. **Story-First Video `#143` `Willowdale` episode (parked Track -> owner unlock):** Produce an authentic `155.764`-hour documentary episode from sealed `Willowdale` (`s01`–`s06`, `0` deaths, cabin shotgun, rain funnel, stone adze, abrupt `s06` cliffhanger) showcasing the project's strongest completed user artifact.
3. **Narrow `#1690` `~$5` single-sitting uptake pilot (`P-ISOLATION` exception required):** Pre-seed a fresh `v1` repo with `toilet-liquid-pour-into-held-vessel` (plus `source-index` missing-ID check), spend `~$5` to observe uptake/execution only (explicitly **not** causal survival benefit).
4. **Varied opening `#1519` or challenger route screen `#164` (`~$10–$20`):** Test multi-start generalization or re-screen a newer challenger player route against `openai/gpt-6.1-terra` Medium.
5. **Second-game portability `#191` (major scope shift):** Begin selecting and scoping a non-CDDA computer-control target to test `P-GENERALITY` and `ADR 006`.
