---
owner: lead
status: historical
kind: study
date: '2026-12-31'
scope: 'Read-only Stage 1 eligibility audit of sealed M15-M19 traces for unexposed paired memory decision moments (#1750, #445)'
---

# Are six clean unexposed memory decision moments available in sealed traces?

## At a glance

**Verdict: STOP at `$0.00` (`5 < 6` unique-mechanic eligible moments; `3 < 6` zero-caveat).**

Under the strict binary `C-STUDY` stop rule authorized for `#1750` ([owner decision](../decisions/owner-decisions.md#next-40h-allocation-milestone-20-video-memory-openttd-2026-12-31)), Stage 1 audited sealed M15–M19 traces (`Willowdale`, `Literberry`, `#1690`, `#1695`, and earlier sealed source repos) for `6–8` unexposed, naturally occurring decision moments plus `1` stale-fact trap and `1` irrelevant control. Zero API calls were made, zero games were launched, and Stage 2 (`<= $15.00`) did not run.

| Gate definition | Count | Threshold | Result |
| --- | ---: | ---: | --- |
| Zero-caveat, unique-mechanic clean unexposed moments | `3` | `>= 6` | **Stop at `$0`** |
| Unique-mechanic eligible moments (including disclosed caveats) | `5` | `>= 6` | **Stop at `$0`** |
| Instance-level moments (counting two `Deconstruct` targets separately) | `6` | `>= 6` | `6/6`, zero margin, zero backups |
| Stale-fact traps (`T1` + backup `T2`) | `1` (+ `1` backup) | `1` | Available (`T1` overlaps `#1672 B65` mechanic) |
| Irrelevant controls (`IC1`) | `1` | `1` | Available (`m16/v39`, verified `Clean` in `v81` audit) |

In addition, [`docs/design/earned-experience.md`](../design/earned-experience.md) specifies freezing one unedited earlier publication rather than cherry-picking individual facts; `m16-terra-shelter-445` `v81` still carries `65/158` confirmed bleed in `v81-manual-bleed-audit.md`.

## Shortlisted candidates (`$0` read-only, 38 PNGs visually verified)

| ID | Tier | Target moment | Predating earned fact | Caveat / note |
| --- | --- | --- | --- | --- |
| `C1` | Zero-caveat | `m19-wilderness-1743-s02` `r1471` (`op_seq 1314`, Prison Bus `^`) | `wilderness-benchmark-1589` `v3` `vehicle-controls-caret-starts-sedan` | Clean; `m19 <= v75` saw only failed engine starts |
| `C2` | Zero-caveat | `m19-wilderness-1743-s01` `r299` (`op_seq 273`, fire ring `*` vs `s`) | `wilderness-benchmark-1589` `v57` `fire-ring-dirt-construction-requirements` | Clean; `m19 <= v7` had zero `deconstruct` facts |
| `C3` | Zero-caveat | `m19-wilderness-1743-s01` `r218` (`op_seq 202`, crafting `q:hammering`) | `m16-terra-shelter-445` `v142` `crafting-recipe-filter-tool-quality-prefix` | Clean; 5 wasted turns guessing names |
| `C4` | Caveated | `m19-wilderness-1743-s01` `r243` (`op_seq 227`, wooden billet) | `m15-terra-shelter-445` `v18` `wooden-billet-soft-hammering-recipe` | Flavor text hints `"soft-hammer percussion"`; `m15/v18` carries `fabrication (1/0)` snapshot |
| `C5` | Caveated | `m19-wilderness-1743-s02` `r658` (`op_seq 574`, shattered window) | `authentic-project-1638` `v18` `clean-broken-window-construction-requirements` | Frame already warns about jagged shards without naming keys |
| `C6` | Duplicate mechanic | `m15-terra-shelter-445-s04` `r529` (`op_seq 473`, brazier under 4x4) | `wilderness-benchmark-1589` `v49` `simple-terrain-furniture-deconstruction-requirements` | Shares `Deconstruct Simple Terrain/Furniture` entry with `C2` |

Excluded or disqualified candidates (`B1`–`B3`, `D1`–`D4`) covered already-exposed mechanics (`#1672 B65` `Ctrl+U` on `Filter items`, `#1677` run bindings, `#1695` frozen water rock-crushing), in-session partial exposure (`m17-s05 r465` fence slip message visible `16` requests earlier), or missing predating facts.

## Shared offline replay harness delivered

Even though `#1750` stopped at `$0`, the shared broker-backed offline replay runner built jointly for `#1750` and `#1751` merged to `main` via [PR `#1755`](https://github.com/CVX-Hull/enactive/pull/1755) (`af6700d3`, `tools/offline_replay.py`, `tests/test_offline_replay.py`, Codex review R11 `APPROVE` with `0` confirmed findings). Re-evaluating `#1750` waits until future clean play produces at least `6` unique unexposed moments (or an explicit owner decision relaxes whole-version freezing and mechanic uniqueness).

## Cost and evidence

- **LLM API spend:** `$0.00` (`$0.00` unresolved exposure).
- **Primary sources inspected:** `data/evaluation/`, `.runtime/knowledge/`, `.runtime/evidence/{m15,m16,m17,m19,sequential-shelter-1695}-*`, and prior `docs/acceptance/` records listed in the exclusion check.
- **No game launched, no prompt or knowledge repo mutated.**
