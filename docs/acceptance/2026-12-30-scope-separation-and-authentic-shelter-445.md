---
owner: lead
status: historical
kind: run
date: '2026-12-30'
scope: 'Admission-time scope-separation verification (#1690) and three-sitting Terra Medium Authentic Shelter campaign on main ff2aac95 (#445, #1690, #164)'
---

# Admission-time scope separation yielded zero listed proper-name hits in 172 active final projected records (`v15` and `v55`); Cary Acuna survived three clean Terra sittings

## At a glance

1. **`#1690` admission-time scope-separation rule verified offline and in final live projections (`0` listed proper-name hits across `172` active records + `3` archived article revisions in final `v15` and `v55` unrelated-world projections):**
   - **Offline baseline (`$0`):** reproduced `#1703` `v50` (`53f6234b79bd6d5499d23e28157cbf0e61fbd048`) unrelated-world projection (`123` records, `135` active citations, `1` `F:105` `Yorkana (1)` leak) and verified `tools/source_index.py` `SourceIndex` denies ancestor PNG reads (`19083`, `19084`, `631`) to unrelated worlds (`SourceUnavailable: unknown-or-out-of-scope`, `0` PNG bytes) while passing same-lineage reads.
   - **Offline real-curator replay (`$0.0702227` settled):** replayed `#1695` `v18` (`s01` steps `560–564`, base `v17`) and `v13` (`s01` steps `396–436`, base `v12`) through `tools/curator_host/runtime.py` `run_one()` with the updated `tools/curator_host/prompt.md` (`ff2aac95`). In `v18`, the curator emitted unbound `save-quit-confirmation-returns-title` with **`"Yorkana (1)"` eliminated** while retaining `S`, `Y`, `2 s` wait, Load menu, and citation `19083`, and separated the local `138 murky water` sighting into `binds: ["world"]`. In `v13`, the curator extracted two unbound game-scoped facts (`frozen-murky-water-pickup-without-crushing-tool`, `rock-crush-frozen-murky-water-pickup`) plus an unbound game-scoped article (`frozen-murky-water-pickup`) while placing the local Rupert `186`-vs-`67` recess episode cleanly in `binds: ["world"]` (`rupert-field-recess-frozen-water-pickup`).
   - **Live final-projection proper-name audit (`v15` and `v55`):** case-insensitive substring scan of serialized JSON across all `172` active records + `3` archived article revisions in the final unrelated-world projections of drained `m14-mistral-trial-1714` `v15` (`45` game-only facts, `13` active game-only articles, `3` archived article revisions vs. `61` world-bound active records; tested terms `Choteau`, `Timothy`, `Barger`, `Barry`, `McCain`, `A-23`, `m14-mistral`) and drained `m14-terra-445` `v55` (`100` game-only facts, `14` active game-only articles, `0` archived vs. `166` world-bound active records; tested terms `Marksville`, `Cary`, `Acuna`, `Killingly`, `Cindy`, `A-23`, `m14-terra`) returned **`0` hits**.
2. **`#445` fresh three-sitting Terra Medium continuous campaign (`m14-terra-445-s01` through `s03`):**
   - **Cary Acuna** (`Marksville`, ordinary `8/8/8/8` Evacuee Survivor) completed `3/3` clean `orderly_stop` admissions with `2/2` clean Resumes (`gap_seconds: 0`, `rewound: false`, `2/2` exact drained publication carry `v26` and `v41` → final `v55`), `1,657` evaluated decisions (`568` / `547` / `542`), `2.425` game-hours (`Spring day 61, 8:00:00 AM → 10:25:31 AM`), `0` deaths, `0` Pauses, `0` actor replacements, `0` evaluator stall notices, `0` loops, and `$0.00` unresolved exposure. `s01` logged **`1` recovered broker `504` (`upstream-stall`)** that retried cleanly; no non-recovered provider refusals occurred.
   - Crafted and wielded a `pointy stick` in `s01`, survived a live **feral human pursuit** across the `s02 → s03` Clean Resume boundary (`L LEG ||||\`, `23%` stamina withdrawal in fog), and dropped `s03` UI share to `16.9%` (`0.18%` frame-unchanged rate) while advancing to a newly mapped roadside building east of Killingly.
   - Revoked authorization `auth-m14-terra-445` (`$68` limit, `$12` finish reserve) settled `$8.15583635` player (`1,771` calls) + `$2.186586725` curator (`451` Flex calls) = **`$10.3424231`** total, with `0` active holds and `$0.00` unresolved exposure.

**Not shown.** Cary remained on Day 1 morning (`10:25 AM`) with `0` long boiling/crafting activities completed yet; intermediate snapshots (`v1`–`v14`, `v1`–`v54`) were not scanned individually beyond the final `v15`/`v55` projections (and non-name episode portability was not audited record-by-record); multi-day (`>24 h`) survival, Day 2 food/water replenishment, and live cross-life `#1690` transfer benefit in a fresh world remain open for follow-up campaigns.

## `#1690` offline replay and final live-projection audit

| Check | Scope / Version | Unrelated-world projected records | World-bound active records | Listed proper-name hits | Key observation |
| --- | --- | --- | ---: | ---: | --- |
| Offline `#1695` baseline (`$0`) | `v50` (`53f6234b`) | `103` facts, `13` art., `7` arch. | `192` | `1` (`F:105` `Yorkana (1)`) | `SourceIndex` denies `19083`/`19084`/`631` to unrelated worlds (`0` PNG bytes) |
| Offline replay `v18` (`s01` `560–564`) | base `v17` (new prompt) | `2` new facts (`save-quit`, `title-quit`) | `1` new fact (`wooded-field`) | **`0`** | `Yorkana (1)` eliminated; `S`/`Y`/Load/`19083` preserved |
| Offline replay `v13` (`s01` `396–436`) | base `v12` (new prompt) | `2` new facts + `1` new article | `2` new facts (`rupert-field`, `mission`) | **`0`** | Reusable rock-crushing separated from `186`-vs-`67` Rupert recesses |
| Live Arm A (`m14-mistral-trial-1714`) | final `v15` | `45` facts, `13` art., `3` arch. (`58` active) | `61` (`56` facts, `5` art.) | **`0`** | Clean separation in final projection (`484` decisions) |
| Live Arm B (`m14-terra-445`) | final `v55` | `100` facts, `14` art., `0` arch. (`114` active) | `166` (`148` facts, `18` art.) | **`0`** | Clean separation in final projection (`1,657` decisions) |

*Note on offline replay gate diagnostic:* disposable replay of `#1695` windows against the sealed directory name (`sequential-shelter-1695-31cbfa68-s01` vs. original live directory `sequential-shelter-1695-s01`) tripped the gate's session-label consistency check after the curator wrote and submitted both candidate `submission.json` files; both verbatim submissions are sealed in `m14-offline-screen-1714-1690` for inspection. Live runs `v1`–`v15` and `v1`–`v55` passed the production admission gate on every publication.

## Terra Medium three-sitting summary (`m14-terra-445`)

`Decisions` uses exact evaluator decision counts from [`data/evaluation/run-metrics.jsonl`](../../data/evaluation/run-metrics.jsonl) (`core=6`, `binding=cdda:3`); curator drain lists canonical `op_seq` step counts; per-sitting receipt spend, attempt counts, and wall seconds live solely in [`data/evaluation/runs.jsonl`](../../data/evaluation/runs.jsonl).

| Sitting | End | Decisions | Game h | Routine s/dec | Out-of-play / UI | Frame unchanged | `$/decision` | Eval stalls / Loops | Curator drain (`op_seq`) & `v` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `m14-terra-445-s01` | `orderly_stop` | 568 | 1.14 | 3.0 | 37.2% / 32.4% | 2.11% | `$0.00538` | `0` / `0` | `drained` `569/569`, `v26` |
| `m14-terra-445-s02` | `orderly_stop` | 547 | 0.49 | 1.0 | 26.5% / 23.0% | 0.37% | `$0.00472` | `0` / `0` | `drained` `548/548`, `v41` |
| `m14-terra-445-s03` | `orderly_stop` | 542 | 0.80 | 4.0 | 17.8% / 16.9% | 0.18% | `$0.00465` | `0` / `0` | `drained` `544/544`, `v55` |

## Total Milestone 14 cumulative API spend

Against the owner's standing under-`$200` cumulative Milestone 14 authorization (`#standing-200-cumulative-spend-authorization-2026-12-29`), total settled API spend across all Milestone 14 work was **`$11.70742015`** (`5.85%` of `$200`, `$0.00` unresolved exposure): `$0.0189543` (`#1714` screen) + `$0.0702227` (`#1690` replay) + `$1.275820075` (Mistral Arm A `s01`–`s02`) + `$10.342423075` (Terra Arm B `s01`–`s03`).

## Evidence packs

Sealed in [the evidence index](../../data/evidence/index.json):
- `m14-offline-screen-1714-1690`
- `m14-mistral-trial-1714-ff2aac95-review`
- `m14-terra-445-ff2aac95-s01`, `m14-terra-445-ff2aac95-s02`, `m14-terra-445-ff2aac95-s03`, `m14-terra-445-ff2aac95-review`
