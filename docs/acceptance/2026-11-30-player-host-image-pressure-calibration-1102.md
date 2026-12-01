---
owner: lead
status: historical
kind: study
date: '2026-11-30'
scope: '$0 offline #1102 study of image pressure and dynamic covered-first cuts across 1,982 sealed #1084 and #1060 player requests'
---

# #1102 player-host image pressure calibration

## At a glance

- **Verdict: No-Go for Wave 2 (`$0` spend, zero default or `player-host/14` schema changes).** None of the 14 tested policies cleared the frozen gate. Keep `max_context_images: 39`, `context_image_block: 20`, and the covered-first planner unchanged.
- **Marker-aware projection at 60 images** tied for the highest modeled savings at 573 net billed tokens per image, **$1.51275290 (+15.89%)**. It brought nine uncovered cuts forward under gross image pressure, five in #1084 and four in #1060, and reduced headroom in both campaigns.
- **Tier-2 decoupling at a 64-image cap or deferral ceiling** avoided all 43 eviction rewrites and produced zero uncovered cuts with the observed coverage schedule. Its savings were **$1.31114180 (+13.77%)**, with gains in both campaigns and all six billing cells positive. It used 29,780 and 32,432 extra tokens of conservative pre-cut headroom in #1084 and #1060. The per-campaign headroom requirement is decisive.
- **Scope.** All eight sealed actors, 1,982 player requests and $9.52052355 observed player spend. The historical replay reconciled exactly. The policy comparison and stress checks used $0 in provider spend.
- **Owner decision needed.** None (offline calibration closes `#1102` with a No-Go verdict and zero production changes).

[Issue #1102](https://github.com/CVX-Hull/enactive/issues/1102) · [Curator-written knowledge store outcome (#387)](https://github.com/CVX-Hull/enactive/issues/387) · [Prior #1090 study](2026-11-30-player-host-eviction-cut-replay-1090.md) · [#1084 campaign](2026-11-29-post-wave-s2-live-validation-1084.md) · [#1060 campaign](2026-11-28-fresh-world-continuous-memory-campaign-1060.md) · [Player host contract](../contracts/player-host.md) · [Sealed #1102 calibration manifest](../../data/evidence/player-host-image-pressure-calibration-1102.sha256)

## Predeclared gate and results

- More than 5% combined savings at 573 net billed tokens per image (strictly more than $0.4760261775 on $9.52052355), strictly positive (>0%) on each campaign at 573, and strictly positive combined at both the 450 and 573 endpoints under both cache-read assumptions. The 450/573 endpoints bound the empirical grid. Report both 1,371-token cells as extrapolations.
- Zero strict hard-fit rescue cuts or hard stops, zero 229,376-token reserve breaches, zero degradation of conservative safeguards with missing/stale usage, zero uncovered cuts where the pre-cut request fit and the calibrated score above the current briefing (`beforeCalibrated - beforeBrief`) was at most 100,000 (stricter than restricting only to windows where covered cuts were healthy), and preservation of each campaign's baseline headroom. The replay applies per-campaign preservation to the Tier-2 margin, gross pre-cut hard-fit margin, and gross sent update-reserve margin. A policy's Tier-2 score can change scale. The hard-fit and reserve comparisons use the same conservative scale on both sides.
- Recompute cut dates, prefix, eligibility, min_free and imageTarget on every request, including after any divergence. A fixed-timing benefit cannot pass.

| Policy | Billing | Nominal safeguards | Tier-2 headroom | Gross headroom | Usage stress | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| Current 39/20 | Fail | Pass | Pass | Fail | Pass | No-Go |
| Marker-aware raise 50 | Fail | Pass | Fail | Fail | Pass | No-Go |
| Marker-aware raise 60 | Pass | Fail | Fail | Fail | Pass | No-Go |
| Marker-aware raise 64 | Pass | Fail | Fail | Fail | Pass | No-Go |
| Marker-aware defer 55 | Pass | Fail | Fail | Fail | Pass | No-Go |
| Marker-aware defer 64 | Pass | Fail | Fail | Fail | Pass | No-Go |
| Calibrated 39/20 | Fail | Pass | Pass | Fail | Pass | No-Go |
| Calibrated raise 64 | Pass | Pass | Pass | Fail | Pass | No-Go |
| Calibrated defer 64 | Pass | Pass | Pass | Fail | Pass | No-Go |
| Tier-2 calibrated raise 64 | Pass | Pass | Pass | Fail | Pass | No-Go |
| Tier-2 calibrated defer 64 | Pass | Pass | Pass | Fail | Pass | No-Go |
| Tier-2 text floor raise 64 | Pass | Pass | Pass | Fail | Pass | No-Go |
| Tier-2 text floor defer 64 | Pass | Pass | Pass | Fail | Pass | No-Go |
| Tier-2 text floor defer 55 | Pass | Pass | Pass | Fail | Pass | No-Go |

*Note on `Gross headroom`:* The `Current 39/20` control itself shows `Fail` against the historical `#1090` baseline because the newer `#1093` briefing builder adds `426` / `460` tokens to the conservative pre-cut peaks (`86,616` vs. `86,190` in `#1084`; `87,947` vs. `87,487` in `#1060`). Every winning-savings candidate also fails conservative headroom preservation against both the historical baseline and the current-source `39/20` control (the 64-image decoupled arms lose `29,780` and `32,432` tokens relative to historical peaks, and `29,354` and `31,972` relative to `Current 39/20`).

## Sealed baseline reconciliation

Planner source `29c60e902ac7db567c6fc21522cf6aae54d14a28`. Historical planner and envelope `83b2a156a89da5c9d9f9c8265c9615f4f3340549`. SHA-256 verified all 3,830 entries in the six admission seals and the two #1090 study artifacts. The #1090 simulator and this replay's billing both reproduce every request in all six billing cells. Historical planner output matches every cut/hold event, all image counts and every recorded token estimate after the historical size reconstruction. The current planner control uses the newer briefing builder and is billed separately relative to observed spend.

| Cohort | Requests | Prompt | Cache read | Cache write | Uncached | Output | USD | Evictions | Cuts | Tier-2 margin | Gross sent / pre-cut |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Combined | 1982 | 72315861 | 68389801 | 3920114 | 5946 | 238989 | 9.52052355 | 43 | 39 | 14648 | 84,435 / 87,487 |
| #1084 | 874 | 32553216 | 30840137 | 1710457 | 2622 | 109670 | 4.23105010 | 18 | 16 | 16476 | 84,435 / 86,190 |
| #1060 | 1108 | 39762645 | 37549664 | 2209657 | 3324 | 129319 | 5.28947345 | 25 | 23 | 14648 | 83,828 / 87,487 |

Exact six admission inputs:

- `data/evidence/continuous-memory-1060-admission-01.sha256` (107 files)
- `data/evidence/continuous-memory-1060-lineage2-admission-01.sha256` (421 files)
- `data/evidence/continuous-memory-1060-lineage2-admission-02.sha256` (950 files)
- `data/evidence/continuous-memory-1060-lineage2-admission-03.sha256` (891 files)
- `data/evidence/post-wave-s2-validation-1084-admission-01.sha256` (460 files)
- `data/evidence/post-wave-s2-validation-1084-admission-02.sha256` (1,001 files)

The historical reconstruction matched every observed eviction, all 39 cut events and all 40 hold edges. It also reproduced 33 eviction rewrites above 30,000 cache-write tokens and peak billed prompt of 58,986. The frozen route used 39 images, block size 20, a 60,000 high mark, 20,000 low mark, 10-turn `min_free` and 100,000 `uncoveredHighMark`. A 262,144-token context window and 16,384 output allowance imply strict fit below 245,760. The 32,768-token context reserve implies strict update acceptance below 229,376.

## Replay and billing method

The Node process extracts `planVersion`, `planRequest`, `contextTurns`, the image omission rule and the strict update guard from the pinned source. It uses the source's `searchPrefix`, tested cut ordering and knowledge builders. Python checks input seals and models billing. Each arm maintains its own last cut, placed notices, eligible prefix, held search key, demand and omitted block count. On every request it jointly trials newly staged knowledge and cuts against the conservative estimate. It recomputes covered and uncovered eligibility, `min_free`, soft thresholds, target versus best effort, and `imageTarget` as `max_context_images - context_image_block`.

The pinned heuristic charges **4,800 UTF-16 character-equivalents per attached image**, about **1,371 gross heuristic tokens**. The real omission marker replaces the image, leaving about **1,250 net heuristic tokens** per image-to-marker change. Marker-aware arms use the exact marker length and projection. Calibrated soft scoring adds **573 heuristic tokens per retained image** above the all-marker floor and considers applicable provider usage plus soft trailing additions. The Tier-2-only version leaves Tier-1 high and low marks on their original score. The Tier-2 text floor retains marker text and removes the retained-image surcharge from the uncovered trigger. Hard fit, reduction checks and the update reserve always use the original gross estimate and applicable prior usage.

The **573 net billed tokens per image replacement** is the rounded median from #1090, separate from every heuristic estimate. The billing model applies changes in retained images and an all-marker text proxy to the sealed provider usage. It holds observed uncached input and output fixed and uses the actor's observed shared system cache floor on rewrites. The capped sensitivity assumption limits append reads to the prior modeled cacheable prompt. At 1,371 billed tokens, the replay floors physically impossible subtractions at the unchanged system prefix plus uncached input. No floor was needed at 450 or 573.

The sealed logs provide text and argument sizes, reasoning byte counts and payload digests. The historical reconstruction anchored 497 lossy assistant token equivalents to measured aggregates (maximum correction 87 tokens) and, after cut selection, 12 historical marker/suffix estimates (maximum correction 1 token). All current arms share those assistant equivalents. They generate their own briefing and cut markers. The current-source 39/20 control preserved the original cut and eviction sequence. The newer briefing builder changed modeled billing by -$0.06478540 in savings relative to the sealed baseline.

## Current-source comparisons

### Combined

| Policy | Evictions / peak retained | Cuts / targets / uncovered | Tier-2 margin / crossings | Gross sent / pre-cut | Peak billed prompt | Δ cache read / write | 573 nominal savings |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Current 39/20 | 43 / 39 | 39 / 0 / 0 | +14,648 / 0 | 84,578 / 87,947 | 59,200 | +592,833 / +28,115 | -$0.06478540 (-0.68%) |
| Marker-aware raise 50 | 30 / 50 | 39 / 0 / 0 | -1,497 / 1 | 100,992 / 103,919 | 67,547 | +5,937,702 / -113,914 | -$0.15449260 (-1.62%) |
| Marker-aware raise 60 | 0 / 56 | 39 / 9 / 9 | -1,797 / 14 | 102,446 / 104,091 | 68,956 | +6,055,742 / -1,452,432 | +$1.51275290 (+15.89%) |
| Marker-aware raise 64 | 0 / 56 | 39 / 9 / 9 | -1,797 / 14 | 102,446 / 104,091 | 68,956 | +6,055,742 / -1,452,432 | +$1.51275290 (+15.89%) |
| Marker-aware defer 55 | 3 / 55 | 39 / 6 / 6 | -1,797 / 11 | 102,446 / 104,091 | 67,547 | +6,666,452 / -1,284,034 | +$1.27171990 (+13.36%) |
| Marker-aware defer 64 | 0 / 56 | 39 / 9 / 9 | -1,797 / 14 | 102,446 / 104,091 | 68,956 | +6,055,742 / -1,452,432 | +$1.51275290 (+15.89%) |
| Calibrated 39/20 | 43 / 39 | 39 / 14 / 0 | +39,623 / 0 | 84,611 / 87,947 | 59,200 | +907,233 / +34,327 | -$0.08827040 (-0.93%) |
| Calibrated raise 64 | 0 / 63 | 39 / 6 / 0 | +25,793 / 0 | 115,964 / 119,919 | 73,652 | +11,038,834 / -1,329,575 | +$1.11002705 (+11.66%) |
| Calibrated defer 64 | 0 / 63 | 39 / 14 / 0 | +25,793 / 0 | 115,964 / 119,919 | 73,652 | +9,075,089 / -1,383,589 | +$1.27573180 (+13.40%) |
| Tier-2 calibrated raise 64 | 0 / 63 | 39 / 0 / 0 | +25,793 / 0 | 115,964 / 119,919 | 73,652 | +8,615,439 / -1,393,531 | +$1.31114180 (+13.77%) |
| Tier-2 calibrated defer 64 | 0 / 63 | 39 / 0 / 0 | +25,793 / 0 | 115,964 / 119,919 | 73,652 | +8,615,439 / -1,393,531 | +$1.31114180 (+13.77%) |
| Tier-2 text floor raise 64 | 0 / 63 | 39 / 0 / 0 | +60,824 / 0 | 115,964 / 119,919 | 73,652 | +8,615,439 / -1,393,531 | +$1.31114180 (+13.77%) |
| Tier-2 text floor defer 64 | 0 / 63 | 39 / 0 / 0 | +60,824 / 0 | 115,964 / 119,919 | 73,652 | +8,615,439 / -1,393,531 | +$1.31114180 (+13.77%) |
| Tier-2 text floor defer 55 | 6 / 55 | 39 / 0 / 0 | +60,824 / 0 | 108,420 / 108,867 | 70,660 | +7,997,035 / -1,096,007 | +$0.97015700 (+10.19%) |

| Policy | 450 nominal | 450 capped | 573 nominal | 573 capped | 1371 nominal | 1371 capped |
| --- | --- | --- | --- | --- | --- | --- |
| Current 39/20 | -$0.06478540 | -$0.06478540 | -$0.06478540 | -$0.06478540 | -$0.06478540 | -$0.06478540 |
| Marker-aware raise 50 | -$0.09865060 | -$0.09865060 | -$0.15449260 | -$0.15723700 | -$0.51678460 | -$1.34160940 |
| Marker-aware raise 60 | +$1.52354000 | +$1.52110760 | +$1.51275290 | +$1.50090410 | +$1.35865470 | +$0.46100670 |
| Marker-aware raise 64 | +$1.52354000 | +$1.52110760 | +$1.51275290 | +$1.50090410 | +$1.35865470 | +$0.46100670 |
| Marker-aware defer 55 | +$1.30154740 | +$1.30154740 | +$1.27171990 | +$1.26374950 | +$1.01843735 | +$0.13336535 |
| Marker-aware defer 64 | +$1.52354000 | +$1.52110760 | +$1.51275290 | +$1.50090410 | +$1.35865470 | +$0.46100670 |
| Calibrated 39/20 | -$0.10335635 | -$0.10335635 | -$0.08827040 | -$0.08911160 | +$0.00960430 | -$0.12509210 |
| Calibrated raise 64 | +$1.19909135 | +$1.19909135 | +$1.11002705 | +$1.10516825 | +$0.53219525 | -$0.58508035 |
| Calibrated defer 64 | +$1.35183805 | +$1.35183805 | +$1.27573180 | +$1.27298740 | +$0.78196930 | -$0.04285550 |
| Tier-2 calibrated raise 64 | +$1.38198980 | +$1.38198980 | +$1.31114180 | +$1.30839740 | +$0.85149380 | +$0.02666900 |
| Tier-2 calibrated defer 64 | +$1.38198980 | +$1.38198980 | +$1.31114180 | +$1.30839740 | +$0.85149380 | +$0.02666900 |
| Tier-2 text floor raise 64 | +$1.38198980 | +$1.38198980 | +$1.31114180 | +$1.30839740 | +$0.85149380 | +$0.02666900 |
| Tier-2 text floor defer 64 | +$1.38198980 | +$1.38198980 | +$1.31114180 | +$1.30839740 | +$0.85149380 | +$0.02666900 |
| Tier-2 text floor defer 55 | +$1.03756100 | +$1.03756100 | +$0.97015700 | +$0.96741260 | +$0.53285300 | -$0.29197180 |

### #1084

| Policy | Evictions / peak retained | Cuts / targets / uncovered | Tier-2 margin / crossings | Gross sent / pre-cut | Peak billed prompt | Δ cache read / write | 573 nominal savings |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Current 39/20 | 18 / 39 | 16 / 0 / 0 | +16,477 / 0 | 84,578 / 86,616 | 59,200 | +199,928 / +8,818 | -$0.02101890 (-0.50%) |
| Marker-aware raise 50 | 16 / 50 | 16 / 0 / 0 | +2,319 / 0 | 100,992 / 100,992 | 67,266 | +2,292,450 / +105,156 | -$0.24606750 (-5.82%) |
| Marker-aware raise 60 | 0 / 55 | 16 / 5 / 5 | -1,797 / 8 | 102,355 / 104,045 | 68,956 | +2,401,364 / -621,840 | +$0.65723180 (+15.53%) |
| Marker-aware raise 64 | 0 / 55 | 16 / 5 / 5 | -1,797 / 8 | 102,355 / 104,045 | 68,956 | +2,401,364 / -621,840 | +$0.65723180 (+15.53%) |
| Marker-aware defer 55 | 1 / 55 | 16 / 4 / 4 | -1,797 / 7 | 102,355 / 104,045 | 67,169 | +2,261,048 / -572,146 | +$0.60213010 (+14.23%) |
| Marker-aware defer 64 | 0 / 55 | 16 / 5 / 5 | -1,797 / 8 | 102,355 / 104,045 | 68,956 | +2,401,364 / -621,840 | +$0.65723180 (+15.53%) |
| Calibrated 39/20 | 18 / 39 | 16 / 3 / 0 | +41,045 / 0 | 84,611 / 86,616 | 59,200 | +371,107 / +11,509 | -$0.03294160 (-0.78%) |
| Calibrated raise 64 | 0 / 62 | 16 / 1 / 0 | +27,646 / 0 | 112,650 / 115,955 | 71,572 | +4,774,677 / -565,968 | +$0.46872615 (+11.08%) |
| Calibrated defer 64 | 0 / 62 | 16 / 3 / 0 | +26,815 / 0 | 114,170 / 117,475 | 72,417 | +3,950,414 / -588,198 | +$0.53772680 (+12.71%) |
| Tier-2 calibrated raise 64 | 0 / 61 | 16 / 0 / 0 | +27,645 / 0 | 112,665 / 115,970 | 71,587 | +3,690,452 / -593,786 | +$0.55770990 (+13.18%) |
| Tier-2 calibrated defer 64 | 0 / 61 | 16 / 0 / 0 | +27,645 / 0 | 112,665 / 115,970 | 71,587 | +3,690,452 / -593,786 | +$0.55770990 (+13.18%) |
| Tier-2 text floor raise 64 | 0 / 61 | 16 / 0 / 0 | +61,636 / 0 | 112,665 / 115,970 | 71,587 | +3,690,452 / -593,786 | +$0.55770990 (+13.18%) |
| Tier-2 text floor defer 64 | 0 / 61 | 16 / 0 / 0 | +61,636 / 0 | 112,665 / 115,970 | 71,587 | +3,690,452 / -593,786 | +$0.55770990 (+13.18%) |
| Tier-2 text floor defer 55 | 3 / 55 | 16 / 0 / 0 | +61,636 / 0 | 108,420 / 108,867 | 70,660 | +3,437,667 / -444,141 | +$0.38329290 (+9.06%) |

| Policy | 450 nominal | 450 capped | 573 nominal | 573 capped | 1371 nominal | 1371 capped |
| --- | --- | --- | --- | --- | --- | --- |
| Current 39/20 | -$0.02101890 | -$0.02101890 | -$0.02101890 | -$0.02101890 | -$0.02101890 | -$0.02101890 |
| Marker-aware raise 50 | -$0.22257450 | -$0.22257450 | -$0.24606750 | -$0.24721710 | -$0.39848550 | -$0.74379150 |
| Marker-aware raise 60 | +$0.65621705 | +$0.65621705 | +$0.65723180 | +$0.65407460 | +$0.61775190 | +$0.21908070 |
| Marker-aware raise 64 | +$0.65621705 | +$0.65621705 | +$0.65723180 | +$0.65407460 | +$0.61775190 | +$0.21908070 |
| Marker-aware defer 55 | +$0.60569095 | +$0.60569095 | +$0.60213010 | +$0.59982850 | +$0.53875740 | +$0.15955860 |
| Marker-aware defer 64 | +$0.65621705 | +$0.65621705 | +$0.65723180 | +$0.65407460 | +$0.61775190 | +$0.21908070 |
| Calibrated 39/20 | -$0.04147780 | -$0.04147780 | -$0.03294160 | -$0.03321400 | +$0.02243960 | -$0.05431840 |
| Calibrated raise 64 | +$0.50806770 | +$0.50806770 | +$0.46872615 | +$0.46757655 | +$0.21348585 | -$0.22636455 |
| Calibrated defer 64 | +$0.57179780 | +$0.57179780 | +$0.53772680 | +$0.53657720 | +$0.31668080 | -$0.02862520 |
| Tier-2 calibrated raise 64 | +$0.58870590 | +$0.58870590 | +$0.55770990 | +$0.55656030 | +$0.35661390 | +$0.01130790 |
| Tier-2 calibrated defer 64 | +$0.58870590 | +$0.58870590 | +$0.55770990 | +$0.55656030 | +$0.35661390 | +$0.01130790 |
| Tier-2 text floor raise 64 | +$0.58870590 | +$0.58870590 | +$0.55770990 | +$0.55656030 | +$0.35661390 | +$0.01130790 |
| Tier-2 text floor defer 64 | +$0.58870590 | +$0.58870590 | +$0.55770990 | +$0.55656030 | +$0.35661390 | +$0.01130790 |
| Tier-2 text floor defer 55 | +$0.41318190 | +$0.41318190 | +$0.38329290 | +$0.38214330 | +$0.18937890 | -$0.15592710 |

### #1060

| Policy | Evictions / peak retained | Cuts / targets / uncovered | Tier-2 margin / crossings | Gross sent / pre-cut | Peak billed prompt | Δ cache read / write | 573 nominal savings |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Current 39/20 | 25 / 39 | 23 / 0 / 0 | +14,648 / 0 | 84,276 / 87,947 | 58,028 | +392,905 / +19,297 | -$0.04376650 (-0.83%) |
| Marker-aware raise 50 | 14 / 50 | 23 / 0 / 0 | -1,497 / 1 | 100,319 / 103,919 | 67,547 | +3,645,252 / -219,070 | +$0.09157490 (+1.73%) |
| Marker-aware raise 60 | 0 / 56 | 23 / 4 / 4 | -1,497 / 6 | 102,446 / 104,091 | 67,547 | +3,654,378 / -830,592 | +$0.85552110 (+16.17%) |
| Marker-aware raise 64 | 0 / 56 | 23 / 4 / 4 | -1,497 / 6 | 102,446 / 104,091 | 67,547 | +3,654,378 / -830,592 | +$0.85552110 (+16.17%) |
| Marker-aware defer 55 | 2 / 55 | 23 / 2 / 2 | -1,497 / 4 | 102,446 / 104,091 | 67,547 | +4,405,404 / -711,888 | +$0.66958980 (+12.66%) |
| Marker-aware defer 64 | 0 / 56 | 23 / 4 / 4 | -1,497 / 6 | 102,446 / 104,091 | 67,547 | +3,654,378 / -830,592 | +$0.85552110 (+16.17%) |
| Calibrated 39/20 | 25 / 39 | 23 / 11 / 0 | +39,623 / 0 | 84,276 / 87,947 | 58,028 | +536,126 / +22,818 | -$0.05532880 (-1.05%) |
| Calibrated raise 64 | 0 / 63 | 23 / 5 / 0 | +25,793 / 0 | 115,964 / 119,919 | 73,652 | +6,264,157 / -763,607 | +$0.64130090 (+12.12%) |
| Calibrated defer 64 | 0 / 63 | 23 / 11 / 0 | +25,793 / 0 | 115,964 / 119,919 | 73,652 | +5,124,675 / -795,391 | +$0.73800500 (+13.95%) |
| Tier-2 calibrated raise 64 | 0 / 63 | 23 / 0 / 0 | +25,793 / 0 | 115,964 / 119,919 | 73,652 | +4,924,987 / -799,745 | +$0.75343190 (+14.24%) |
| Tier-2 calibrated defer 64 | 0 / 63 | 23 / 0 / 0 | +25,793 / 0 | 115,964 / 119,919 | 73,652 | +4,924,987 / -799,745 | +$0.75343190 (+14.24%) |
| Tier-2 text floor raise 64 | 0 / 63 | 23 / 0 / 0 | +60,824 / 0 | 115,964 / 119,919 | 73,652 | +4,924,987 / -799,745 | +$0.75343190 (+14.24%) |
| Tier-2 text floor defer 64 | 0 / 63 | 23 / 0 / 0 | +60,824 / 0 | 115,964 / 119,919 | 73,652 | +4,924,987 / -799,745 | +$0.75343190 (+14.24%) |
| Tier-2 text floor defer 55 | 3 / 55 | 23 / 0 / 0 | +60,824 / 0 | 107,065 / 107,065 | 68,540 | +4,559,368 / -651,866 | +$0.58686410 (+11.09%) |

| Policy | 450 nominal | 450 capped | 573 nominal | 573 capped | 1371 nominal | 1371 capped |
| --- | --- | --- | --- | --- | --- | --- |
| Current 39/20 | -$0.04376650 | -$0.04376650 | -$0.04376650 | -$0.04376650 | -$0.04376650 | -$0.04376650 |
| Marker-aware raise 50 | +$0.12392390 | +$0.12392390 | +$0.09157490 | +$0.08998010 | -$0.11829910 | -$0.59781790 |
| Marker-aware raise 60 | +$0.86732295 | +$0.86489055 | +$0.85552110 | +$0.84682950 | +$0.74090280 | +$0.24192600 |
| Marker-aware raise 64 | +$0.86732295 | +$0.86489055 | +$0.85552110 | +$0.84682950 | +$0.74090280 | +$0.24192600 |
| Marker-aware defer 55 | +$0.69585645 | +$0.69585645 | +$0.66958980 | +$0.66392100 | +$0.47967995 | -$0.02619325 |
| Marker-aware defer 64 | +$0.86732295 | +$0.86489055 | +$0.85552110 | +$0.84682950 | +$0.74090280 | +$0.24192600 |
| Calibrated 39/20 | -$0.06187855 | -$0.06187855 | -$0.05532880 | -$0.05589760 | -$0.01283530 | -$0.07077370 |
| Calibrated raise 64 | +$0.69102365 | +$0.69102365 | +$0.64130090 | +$0.63759170 | +$0.31870940 | -$0.35871580 |
| Calibrated defer 64 | +$0.78004025 | +$0.78004025 | +$0.73800500 | +$0.73641020 | +$0.46528850 | -$0.01423030 |
| Tier-2 calibrated raise 64 | +$0.79328390 | +$0.79328390 | +$0.75343190 | +$0.75183710 | +$0.49487990 | +$0.01536110 |
| Tier-2 calibrated defer 64 | +$0.79328390 | +$0.79328390 | +$0.75343190 | +$0.75183710 | +$0.49487990 | +$0.01536110 |
| Tier-2 text floor raise 64 | +$0.79328390 | +$0.79328390 | +$0.75343190 | +$0.75183710 | +$0.49487990 | +$0.01536110 |
| Tier-2 text floor defer 64 | +$0.79328390 | +$0.79328390 | +$0.75343190 | +$0.75183710 | +$0.49487990 | +$0.01536110 |
| Tier-2 text floor defer 55 | +$0.62437910 | +$0.62437910 | +$0.58686410 | +$0.58526930 | +$0.34347410 | -$0.13604470 |

Unchanged prompt floor clamps at the 1,371-token extrapolation:

| Policy | Combined requests | #1084 | #1060 |
| --- | --- | --- | --- |
| Current 39/20 | 0 | 0 | 0 |
| Marker-aware raise 50 | 0 | 0 | 0 |
| Marker-aware raise 60 | 36 | 18 | 18 |
| Marker-aware raise 64 | 36 | 18 | 18 |
| Marker-aware defer 55 | 21 | 15 | 6 |
| Marker-aware defer 64 | 36 | 18 | 18 |
| Calibrated 39/20 | 0 | 0 | 0 |
| Calibrated raise 64 | 0 | 0 | 0 |
| Calibrated defer 64 | 0 | 0 | 0 |
| Tier-2 calibrated raise 64 | 0 | 0 | 0 |
| Tier-2 calibrated defer 64 | 0 | 0 | 0 |
| Tier-2 text floor raise 64 | 0 | 0 | 0 |
| Tier-2 text floor defer 64 | 0 | 0 | 0 |
| Tier-2 text floor defer 55 | 0 | 0 | 0 |

## Divergence from the observed cut trajectory

A request can share the original cut date and still select a different prefix. First structural divergence includes a changed omission count, cut result, uncovered count or cumulative removed-turn boundary.

| Policy | Observed cut dates absent | New cut dates | Shared dates with changed prefix | First divergence by actor |
| --- | --- | --- | --- | --- |
| Current 39/20 | 0 | 0 | 0 | — |
| Marker-aware raise 50 | 0 | 0 | 0 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |
| Marker-aware raise 60 | 9 | 9 | 0 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |
| Marker-aware raise 64 | 9 | 9 | 0 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |
| Marker-aware defer 55 | 6 | 6 | 0 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |
| Marker-aware defer 64 | 9 | 9 | 0 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |
| Calibrated 39/20 | 0 | 0 | 6 | #1084 A01/001 r176, #1084 A02/001 r63, #1060 L2 A01 r133, #1060 L2 A02 r98, #1060 L2 A03 r198 |
| Calibrated raise 64 | 15 | 15 | 2 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |
| Calibrated defer 64 | 0 | 0 | 6 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |
| Tier-2 calibrated raise 64 | 0 | 0 | 0 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |
| Tier-2 calibrated defer 64 | 0 | 0 | 0 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |
| Tier-2 text floor raise 64 | 0 | 0 | 0 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |
| Tier-2 text floor defer 64 | 0 | 0 | 0 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |
| Tier-2 text floor defer 55 | 0 | 0 | 0 | #1084 A01/001 r41, #1084 A02/001 r51, #1084 A02/002 r50, #1060 L2 A01 r41, #1060 L2 A02 r42, #1060 L2 A03 r50 |

The first structural difference in all 64-ceiling arms was the first suppressed block eviction in the six longer actors. For marker-aware raise 60, 14 requests crossed Tier-2. Nine new cut dates displaced nine historical dates. All nine new cuts were uncovered and had calibrated scores within the 100,000 ceiling. With 573 applied to Tier-1 as well, raise 64 moved 15 cut dates and changed two prefixes on shared dates. The corresponding deferral preserved the dates and changed six prefixes. This isolates the effect of retaining the 19-image cut target under deferral.

The four 64-image arms that changed Tier-2 alone all preserved the 39 historical dates and prefixes on the observed coverage schedule. Each independently re-evaluated every request after avoiding eviction. A new cut appeared only when policy pressure and eligible turns met the planner gates. The extended-lag rows below show that the same arms selected different cut trajectories when frontier arrival moved.

### Conservative headroom for the 64-image Tier-2 arms

| Cohort | Historical hard-fit margin | Modeled hard-fit margin | Historical update-reserve margin | Modeled update-reserve margin | Savings at 573 nominal |
| --- | ---: | ---: | ---: | ---: | ---: |
| #1084 | 159,570 | 129,790 | 144,941 | 116,711 | +$0.55770990 (+13.18%) |
| #1060 | 158,273 | 125,841 | 145,548 | 113,412 | +$0.75343190 (+14.24%) |

Hard-fit margin is 245,760 less the peak conservative pre-cut estimate. Update-reserve margin is 229,376 less the peak conservative sent estimate. Both campaigns stayed within the capacity boundaries. Their margins fell even when compared with the current-source 39/20 control. The independently measured Tier-2 signal margin increased on both campaigns.

## Stress tests

| Synthetic case | Source-driven result |
| --- | --- |
| Covered min_free | 9 eligible held. 10 eligible selected target. |
| Dynamic imageTarget | Cap 23 → target 3 → cut 15 turns. Cap 29 → target 9 → cut 10 turns. |
| Normal Tier-2 and covered precedence | Gross chose 10 uncovered turns. Text floor held. With 10 covered turns the covered search won. An unknown first operation fenced both searches. |
| Decoupled genuine text pressure | Text-only Tier-2 cut 10 uncovered turns above 100,000. |
| Strict hard fit with missing/stale usage | Gross 274003 → 114829 with below-min_free covered rescue. A 410,000-token stale sample was excluded. Without coverage, one uncovered rescue turn restored fit. |
| Strict reserve / hard equality | 229,375 accepted and 229,376 refused with missing or stale usage. 245,760 is a hard-fit failure. |

Trace stresses hold adoption constant and delay the eligible coverage frontier by 12 or 30 requests, zero all provider context usages, or inject a +130,000 token perturbation into alternating historical observed provider samples (from the sealed `<= 39`-image runs rather than each arm's modeled usage). The latter sample still passes timestamp freshness before a cut. Synthetic stale usage is separately excluded by timestamp and all historical pre-cut usage is reset after a cut.

| Policy | Stress | Cohort | Cuts / uncovered / inflated | Rescues / hard / reserve / refusals | Gross sent / pre-cut | Tier-2 margin |
| --- | --- | --- | --- | --- | --- | --- |
| Current 39/20 | Coverage +12 requests | 1084 | 16 / 0 / 0 | 0 / 0 / 0 / 0 | 93,367 / 93,367 | +9,629 |
| Current 39/20 | Coverage +12 requests | 1060 | 22 / 0 / 0 | 0 / 0 / 0 / 0 | 93,350 / 93,350 | +9,072 |
| Current 39/20 | Coverage +30 requests | 1084 | 14 / 0 / 0 | 0 / 0 / 0 / 0 | 100,668 / 102,734 | +259 |
| Current 39/20 | Coverage +30 requests | 1060 | 20 / 0 / 0 | 0 / 0 / 0 / 0 | 100,521 / 100,521 | +2,074 |
| Current 39/20 | Missing provider usage | 1084 | 16 / 0 / 0 | 0 / 0 / 0 / 0 | 84,578 / 86,616 | +16,477 |
| Current 39/20 | Missing provider usage | 1060 | 23 / 0 / 0 | 0 / 0 / 0 / 0 | 84,276 / 87,947 | +14,648 |
| Current 39/20 | Inflated prior provider sample | 1084 | 81 / 81 / 0 | 0 / 0 / 0 / 0 | 191,851 / 191,851 | -89,230 |
| Current 39/20 | Inflated prior provider sample | 1060 | 109 / 109 / 0 | 0 / 0 / 0 / 0 | 191,742 / 191,742 | -89,171 |
| Marker-aware raise 60 | Coverage +12 requests | 1084 | 16 / 11 / 11 | 0 / 0 / 0 / 0 | 102,774 / 104,313 | -1,797 |
| Marker-aware raise 60 | Coverage +12 requests | 1060 | 23 / 15 / 15 | 0 / 0 / 0 / 0 | 102,447 / 105,001 | -2,339 |
| Marker-aware raise 60 | Coverage +30 requests | 1084 | 13 / 13 / 13 | 0 / 0 / 0 / 0 | 107,552 / 107,552 | -1,797 |
| Marker-aware raise 60 | Coverage +30 requests | 1060 | 20 / 18 / 18 | 0 / 0 / 0 / 0 | 102,446 / 104,091 | -1,496 |
| Marker-aware raise 60 | Missing provider usage | 1084 | 16 / 5 / 5 | 0 / 0 / 0 / 0 | 102,355 / 104,045 | -1,797 |
| Marker-aware raise 60 | Missing provider usage | 1060 | 23 / 4 / 4 | 0 / 0 / 0 / 0 | 102,446 / 104,091 | -1,497 |
| Marker-aware raise 60 | Inflated prior provider sample | 1084 | 81 / 81 / 0 | 0 / 0 / 0 / 0 | 191,851 / 191,851 | -89,230 |
| Marker-aware raise 60 | Inflated prior provider sample | 1060 | 109 / 109 / 0 | 0 / 0 / 0 / 0 | 191,742 / 191,742 | -89,171 |
| Tier-2 calibrated defer 64 | Coverage +12 requests | 1084 | 16 / 0 / 0 | 0 / 0 / 0 / 0 | 127,125 / 127,125 | +18,705 |
| Tier-2 calibrated defer 64 | Coverage +12 requests | 1060 | 22 / 0 / 0 | 0 / 0 / 0 / 0 | 125,174 / 125,174 | +20,646 |
| Tier-2 calibrated defer 64 | Coverage +30 requests | 1084 | 14 / 0 / 0 | 0 / 0 / 0 / 0 | 136,699 / 136,699 | +9,813 |
| Tier-2 calibrated defer 64 | Coverage +30 requests | 1060 | 20 / 0 / 0 | 0 / 0 / 0 / 0 | 127,825 / 127,825 | +18,113 |
| Tier-2 calibrated defer 64 | Missing provider usage | 1084 | 16 / 0 / 0 | 0 / 0 / 0 / 0 | 112,665 / 115,970 | +27,855 |
| Tier-2 calibrated defer 64 | Missing provider usage | 1060 | 23 / 0 / 0 | 0 / 0 / 0 / 0 | 115,964 / 119,919 | +25,943 |
| Tier-2 calibrated defer 64 | Inflated prior provider sample | 1084 | 81 / 81 / 0 | 0 / 0 / 0 / 0 | 191,851 / 191,851 | -88,555 |
| Tier-2 calibrated defer 64 | Inflated prior provider sample | 1060 | 109 / 109 / 0 | 0 / 0 / 0 / 0 | 191,742 / 191,742 | -88,496 |
| Tier-2 text floor defer 64 | Coverage +12 requests | 1084 | 16 / 0 / 0 | 0 / 0 / 0 / 0 | 127,125 / 127,125 | +54,547 |
| Tier-2 text floor defer 64 | Coverage +12 requests | 1060 | 22 / 0 / 0 | 0 / 0 / 0 / 0 | 125,174 / 125,174 | +56,265 |
| Tier-2 text floor defer 64 | Coverage +30 requests | 1084 | 14 / 0 / 0 | 0 / 0 / 0 / 0 | 136,699 / 136,699 | +46,138 |
| Tier-2 text floor defer 64 | Coverage +30 requests | 1060 | 20 / 0 / 0 | 0 / 0 / 0 / 0 | 127,825 / 127,825 | +50,039 |
| Tier-2 text floor defer 64 | Missing provider usage | 1084 | 16 / 0 / 0 | 0 / 0 / 0 / 0 | 112,665 / 115,970 | +61,636 |
| Tier-2 text floor defer 64 | Missing provider usage | 1060 | 23 / 0 / 0 | 0 / 0 / 0 / 0 | 115,964 / 119,919 | +60,824 |
| Tier-2 text floor defer 64 | Inflated prior provider sample | 1084 | 16 / 0 / 0 | 0 / 0 / 0 / 0 | 189,742 / 191,851 | +61,636 |
| Tier-2 text floor defer 64 | Inflated prior provider sample | 1060 | 23 / 0 / 0 | 0 / 0 / 0 / 0 | 188,940 / 191,742 | +60,824 |

Every arm had zero nominal hard-fit rescues, capacity stops, blocked latest batches, update-reserve breaches and context-capacity update refusals. The missing-usage and inflated-applicable-usage trace checks also recorded zero for those counters across all arms. The synthetic cases intentionally reach hard-fit rescue and exact refusal boundaries. At +30 requests of additional coverage lag, marker-aware raise 60 produced 13/18 uncovered cuts in #1084/#1060. The two decoupled deferral scores kept uncovered counts at zero. The +130,000 applicable-usage perturbation drove the calibrated Tier-2 deferral to 81/109 uncovered cuts. The text-floor deferral kept both at zero. This perturbation exercises an inflated sample that still passes the freshness rule. A truly stale sample was separately excluded in the synthetic case. The full sealed report includes the stress results for all 14 policies.

## Verdict, contract and limits

**No-Go.** The original covered-first ordering and conservative guard predicates held in the replay. The larger marker-aware arms failed the uncovered-cut and headroom gates. The decoupled 64-image arms cleared the billing test and the nominal Tier-2 checks. Their per-campaign conservative margins failed preservation. The 55-image text-floor deferral also used extra conservative headroom in both campaigns.

No policy advances to integration on this record. The replayed Tier-2 scores can be implemented internally with the existing route fields. Raising the cap uses existing `max_context_images`. Host contract prose would need to describe changed pressure semantics if adopted later. A new route field to tune the policy would alter the closed route schema and require a versioned migration. This study selects no `player-host/14` schema change.

The study holds player responses, tool results, observed update staging, and time-warning placements fixed. This preserves the sealed workload while allowing the planner to choose a different history on it. Actual counterfactual outputs, curator completion, time and spend warnings and cache partition are unobserved. Dynamic cut timing assumes same-actor coverage first becomes eligible at observed version adoption. The lag stress moves coverage only. Changed text costs use the host's text proxy, and modeled provider usage after divergence uses the previous request's 573-token projection. The paired traces are in-sample. They establish neither live spend nor player or curator outcome.

## Corrections to the `#1090` record

Per the [historical-record immutability decision](../decisions/owner-decisions.md#historical-pages-metadata-may-be-fixed-content-never), the body of [the merged `#1090` record](2026-11-30-player-host-eviction-cut-replay-1090.md) ([sealed `#1090` replay manifest](../../data/evidence/player-host-eviction-cut-replay-1090.sha256)) is preserved unchanged and two retrospective findings from `#1105` are corrected here:

- **Reproduction command:** The sealed `#1090` script `.runtime/evidence/player-host-eviction-cut-replay-1090/simulate.py` accepts `--repo` and `--evidence` and writes Markdown to stdout rather than taking `--out`. Run `.venv/bin/python .runtime/evidence/player-host-eviction-cut-replay-1090/simulate.py --repo <83b2a156-worktree> > /tmp/replay-1090-report.md` to reproduce the sealed `report.md` byte-for-byte.
- **Marker-aware sensitivity retention:** The `1,250`-token marker-aware sensitivity figures cited in the `#1090` text (`17` crossings, `+8.37%`, `+130` tokens) were not retained in the `#1090` sealed bundle (`simulate.py` uses `HOST_IMAGE = 1371` throughout) and cannot be verified from it. The sealed `player-host-image-pressure-calibration-1102` study below provides the retained, reproducible marker-aware measurement under dynamic cut timing.

## Reproduction

Retained as sealed read-only study `player-host-image-pressure-calibration-1102` ([manifest](../../data/evidence/player-host-image-pressure-calibration-1102.sha256); `calibrate.py` SHA-256 `cfd6d3b65a4c390e91ec42fe367bf051a3a771ed4855624b8068bba9ce6ac18c`, `report.md` SHA-256 `7502faa5df610193fa31800f08a1667424a6c934848299212472a36dedee2aeb`).
Historical size anchors changed 497 assistant equivalents (max 87 tokens) and 12 post-decision marker/suffix equivalents (max 1 token).

From the main checkout, with a worktree at `29c60e90` (note: the reproduction snippet printed inside the sealed `report.md` omits `--repo`):

```sh
.venv/bin/python .runtime/evidence/player-host-image-pressure-calibration-1102/calibrate.py --repo <29c60e90-worktree> --out /tmp/replay-1102-report.md
```

End-to-end command output:

```text
Verified 6 admission seals (3,830 files) and retained #1090 simulator/report. Baseline 1,982 requests, $9.52052355, zero billing residual.
Historical planner reconciliation: 1,982 requests, all estimates and 39 cuts / 40 holds exact.
Completed 14 policies × 6 billing cells, 4 full-trace stresses per policy, and 6 synthetic checks.
No-Go. Top nominal arm: Marker-aware raise 60, +$1.51275290.
/tmp/replay-1102-report.md
```

The development run exposed an impossible negative prompt in the 1,371-token extrapolation after a newly timed cut removed substantial history. The rerun applied the unchanged prompt floor only where needed. The frozen gate and its 450/573 inputs were unaffected.
