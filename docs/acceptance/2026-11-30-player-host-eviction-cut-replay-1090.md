---
owner: lead
status: historical
kind: measurement
date: '2026-11-30'
scope: '$0 offline #1090 sealed-trace replay over #1084 (874 requests) and #1060 (1,108 requests) comparing image-block eviction and cut-coordination strategies on player-host/13'
---

# `#1090` `$0` offline player-host image-block eviction and cut-coordination replay

## At a glance

- **Question.** Across the sealed `#1084` (`874` requests) and `#1060` (`1,108` requests) traces (`1,982` requests total, `$9.52052355` player spend), can a zero-schema-bump `player-host/13` adjustment—either raising `max_context_images` (`50`, `60`, `64`, `70`) or deferring image-block eviction while a covered cut is `held-back` (`reason: uncovered`)—eliminate the observed eviction double-rewrites against `40/60` `flex` curator coverage lag and achieve **`> 5%` net dollar savings** without regressing context headroom?
- **Answer — Stage 2 No-Go under `#1090`'s zero-schema-bump gate (`$0` spend, zero default changes). Keep `max_context_images: 39` and `context_image_block: 20` unchanged on `player-host/13`.**
  - **Every tested arm either regresses Tier-2 context headroom or fails the `> 5%` net savings gate.** In [`tools/player_host/host.mjs`](../../tools/player_host/host.mjs), Tier-2 uncovered-cut pressure triggers when the host's heuristic token estimate above the current briefing exceeds `uncoveredHighMark = ceil(high_mark * 5 / 3) = 100,000` tokens (`high_mark = 60,000`). Because the pinned estimator charges every image `4,800` character-equivalents (`~1,371` heuristic tokens) while the frozen `openai/gpt-6.1-terra` route empirically billed `~573` net tokens per image-to-marker replacement (`2.4×` lower), retaining extra images past `39` inflates the host estimate far faster than actual billed prompt tokens.
  - **Unguarded raises (`50`, `60`, `64`, `70`) and unguarded deferral (`55`–`80` images):** Eliminating all `43/43` evictions at `64+` images shows a theoretical fixed-cut-timing upside of **`$1.3596` (`+14.28%` combined; `+0.79%` to `+15.03%` sensitivity)** with peak billed prompt only `73,204 / 262,144`, **but** pushes the host heuristic estimate up to `124,391` (`-22,177` Tier-2 margin), crossing `uncoveredHighMark` in **`20` segments (`15` before the recorded covered cut)** where the live host would fire Tier-2 uncovered cuts (`uncovered_turns > 0`).
  - **Deferral guarded strictly below `uncoveredHighMark` (`39 + defer · 55 img · fallback · uncovered`):** Avoids modeled Tier-2 crossings (`0` crossings), **but** collapses combined Tier-2 headroom from `+14,648` tokens down to **`+12` tokens**, saves only **`+0.61%` on `#1084`** (`$0.0259`; sensitivity `-11.57%` to `+1.23%`) and `+9.81%` on `#1060` (`+5.72%` combined base, **`-7.20%` to `+6.38%`** sensitivity across billing bounds), because evictions that still hit the fallback cap before coverage arrives pay extra cache-read tokens and still pay the rewrite.
  - **Deferral preserving baseline headroom (`39 + defer · 55 img · match all · uncovered`):** Eliminates **`0/43` evictions** (shifting `2` evictions later) and **increases spend by `+$0.00968280` (`-0.10%` savings; sensitivity `-0.55%` to `-0.09%`)**.
- **What is not known.** The calibrated simulator holds observed covered-cut request timing fixed and flags Tier-2 crossings where live host execution would diverge into uncovered cuts; counterfactual provider cache boundaries per manifest part are unobserved in `host.jsonl` and bounded via a 6-point sensitivity grid (`450 / 573 / 1,371` billed tokens per retained image × 2 cache-read assumptions).
- **Future implication.** The theoretical `+14.28%` (`$1.3596`) upside from eliminating eviction double-rewrites is real on billed tokens (peak `73,204` / `262,144` window), but realizing it safely without triggering Tier-2 uncovered cuts requires calibrating the host's `~1,371`-token image heuristic or decoupling `uncoveredHighMark` from `max_context_images` in a future `player-host/14` contract change rather than zero-schema-bump default tuning on `player-host/13`.
- **Owner decision needed.** None (`#1090`'s stop condition closes the issue cleanly without changing defaults).

[Issue #1090](https://github.com/CVX-Hull/enactive/issues/1090) · [Issue #387](https://github.com/CVX-Hull/enactive/issues/387) · [`#1084` run record](2026-11-29-post-wave-s2-live-validation-1084.md) · [`#1060` run record](2026-11-28-fresh-world-continuous-memory-campaign-1060.md) · [Player host contract](../contracts/player-host.md)

## Verified baseline reconciliation

Two read-only Codex (`gpt-6.2-sol`, High) explorer passes ran offline at `$0` provider spend against the eight SHA-256-verified sealed `host.jsonl` traces (pinned at commit `83b2a156`, zero calibration residual across all `1,982` HTTP attempts; baseline reconstruction cross-checked against [`tools/player_host/host.mjs`](../../tools/player_host/host.mjs), [`harness/evaluation/core/metrics.py`](../../harness/evaluation/core/metrics.py), and the tracked `data/evidence/*.sha256` manifests).

| Cohort | Sealed traces | Requests | Prompt tokens | Cache read | Cache write | Uncached input | Output | Player cost |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `#1084` | `A01/001` (`307`), `A01/002` (`40`), `A02/001` (`303`), `A02/002` (`224`) | `874` | `32,553,216` | `30,840,137` | `1,710,457` | `2,622` | `109,670` | `$4.23105010` |
| `#1060` | `L1 A01` (`16`), `L2 A01` (`184`), `L2 A02` (`472`), `L2 A03` (`436`) | `1,108` | `39,762,645` | `37,549,664` | `2,209,657` | `3,324` | `129,319` | `$5.28947345` |
| **Combined** | **8 sealed actors** | **`1,982`** | **`72,315,861`** | **`68,389,801`** | **`3,920,114`** | **`5,946`** | **`238,989`** | **`$9.52052355`** |

| Cohort | Eviction rewrites (large `> 30k`) | Full charge on large eviction reqs | Cut rewrites (large) | Uncovered holds | Peak billed prompt | Peak sent / pre-cut host estimate | Tier-2 margin |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| `#1084` | `18` (`14`) | `$0.64852400` (`15.33%`) | `16` (`0`) | `17` | `58,986` | `84,435` / `86,190` | `+16,476` |
| `#1060` | `25` (`19`) | `$0.84586800` (`15.99%`) | `23` (`0`) | `23` | `57,568` | `83,828` / `87,487` | `+14,648` |
| **Combined** | **`43` (`33`)** | **`$1.49439200` (`15.70%`)** | **`39` (`0`)** | **`40`** | **`58,986`** | **`84,435` / `87,487`** | **`+14,648`** |

- **Frozen route and thresholds:** Every actor froze `max_context_images: 39`, `context_image_block: 20`, `contextWindow: 262,144`, `maxTokens: 16,384`, `context_reserve_tokens: 32,768`, `high_mark: 60,000`, `low_mark: 20,000`, `min_free: 10`, and derived `uncoveredHighMark: 100,000` above the current briefing. Pricing matched `$1.00 / $0.05 / $1.25 / $5.00` per million tokens (uncached input / cache read / cache write / output) to the decimal on every request.
- **Hold-window coincidence:** **`43/43` (`100%`)** eviction rewrites occurred inside the `40` `held-back (reason: uncovered)` windows (`0` outside; `0` `below-min-free` or `insufficient-cover` holds occurred). `42` evictions preceded a covered cut and `1` preceded actor end; the lag from eviction to cut/end was `2`–`27` request ordinals (median `13`).
- **Empirical image-token ratio:** Matched local append medians imply `572.6` net billed tokens per image-to-marker replacement (range `557.4`–`578.8`, `n = 43`), versus `~1,371` heuristic tokens (`4,800` chars) charged by the host estimator.

## Counterfactual simulation and sensitivity results

A deterministic Python simulator swept `140` policy arms across `6` billing sensitivity points (`450`, `573` empirical median, and `1,371` host-heuristic upper bound billed tokens per retained image × nominal and read-capped prefix reuse) and reproduced its output byte-for-byte on re-execution.

### Combined (`#1084` + `#1060`, `1,982` requests, `$9.52052355` baseline)

| Policy arm | Evictions avoided / left | Peak sent images | Peak billed prompt (base) | Peak sent / pre-cut host estimate | Tier-2 margin | Tier-2 crossing segments | Base net savings (`573` tok/img) | All-bounds savings range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline `39/20` | `0 / 43` | `39` | `58,986` | `84,435 / 87,487` | `+14,648` | `0` | `$0.0000` (`0.00%`) | `0.00%` |
| Raise to `50` | `13 / 30` | `50` | `67,066` | `103,064 / 105,897` | `-3,957` | `5` | `-$0.0959` (`-1.01%`) | `-13.48%` to `-0.42%` |
| Raise to `60` | `40 / 3` | `60` | `70,601` | `115,993 / 115,993` | `-14,169` | `20` | `$1.1702` (`+12.29%`) | `-1.75%` to `+13.12%` |
| Raise to `64` or `70` | `43 / 0` | `63` | `73,204` | `120,436 / 124,391` | `-22,177` | `20` | `$1.3596` (`+14.28%`) | `+0.79%` to `+15.03%` |
| `39 + defer · 55 img` (unguarded) | `37 / 6` | `55` | `70,446` | `110,492 / 110,950` | `-8,334` | `19` | `$1.0213` (`+10.73%`) | `-2.53%` to `+11.44%` |
| `39 + defer · 64 img` (unguarded) | `43 / 0` | `63` | `73,204` | `120,436 / 124,391` | `-22,177` | `20` | `$1.3596` (`+14.28%`) | `+0.79%` to `+15.03%` |
| `39 + defer · 55 img · fallback` (zero Tier-2 crossings) | `28 / 15` | `55` | `66,048` | `102,586 / 102,586` | `+12` | `0` | `$0.5450` (`+5.72%`) | `-7.20%` to `+6.38%` |
| `39 + defer · 55 img · match all` (baseline headroom) | `0 / 43` | `43` | `58,986` | `84,435 / 87,487` | `+14,648` | `0` | `-$0.0097` (`-0.10%`) | `-0.55%` to `-0.09%` |

### Per-campaign breakdown for key arms

| Policy arm | `#1084` evictions avoided / left | `#1084` Tier-2 margin (crossings) | `#1084` base savings [range] | `#1060` evictions avoided / left | `#1060` Tier-2 margin (crossings) | `#1060` base savings [range] |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| Raise to `50` | `2 / 16` | `-129` (`3`) | `-$0.2257` (`-5.33%`) [`-17.10%` to `-4.78%`] | `11 / 14` | `-3,957` (`2`) | `$0.1297` (`+2.45%`) [`-10.58%` to `+3.06%`] |
| Raise to `64` / `39 + defer · 64 img` | `18 / 0` | `-18,918` (`11`) | `$0.5738` (`+13.56%`) [`+0.65%` to `+14.29%`] | `25 / 0` | `-22,177` (`9`) | `$0.7858` (`+14.86%`) [`+0.90%` to `+15.61%`] |
| `39 + defer · 55 img · fallback` | `8 / 10` | `+68` (`0`) | `$0.0259` (`+0.61%`) [`-11.57%` to `+1.23%`] | `20 / 5` | `+12` (`0`) | `$0.5191` (`+9.81%`) [`-3.70%` to `+10.50%`] |
| `39 + defer · 55 img · match all` | `0 / 18` | `+16,476` (`0`) | `-$0.0064` (`-0.15%`) [`-0.68%` to `-0.14%`] | `0 / 25` | `+14,648` (`0`) | `-$0.0033` (`-0.06%`) [`-0.45%` to `-0.06%`] |

## Gate verdict and modeling limits

- **Gate check:** `#1090` requires confirmed net dollar savings `> 5%` (`> $0.47602618` on `$9.52052355`) **without regressing context headroom** under zero schema bumps.
  - Every unguarded arm regresses Tier-2 headroom (`-3,957` to `-22,177` tokens, crossing `uncoveredHighMark` in `5`–`20` segments).
  - Guarding deferral below `uncoveredHighMark` collapses Tier-2 headroom from `+14,648` to `+12` tokens, achieves only `+0.61%` on `#1084`, and crosses negative under pessimistic image-token sensitivity (`-7.20%` combined).
  - Preserving baseline headroom achieves `-0.10%` savings (`0/43` evictions avoided).
- **Verdict:** **Stage 2 No-Go.** Keep `max_context_images: 39` and `context_image_block: 20` unchanged and close `#1090` with this record.
- **Limits:** Fixed-cut-timing simulation does not model how live provider responses, curator completion timing, or Tier-2 uncovered cuts would alter subsequent turns after a crossing. No arm advanced the first `high_mark` crossing or approached `context_reserve_tokens` (`32,768`), hard-fit rescue (`245,760`), or the `262,144` model window.
