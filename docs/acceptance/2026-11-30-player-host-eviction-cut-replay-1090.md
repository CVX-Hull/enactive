---
owner: lead
status: historical
kind: study
date: '2026-11-30'
scope: '$0 offline #1090 sealed-trace replay study over #1084 (874 requests) and #1060 (1,108 requests) comparing image-block eviction and cut-coordination strategies on player-host/13'
---

# `#1090` `$0` offline player-host image-block eviction and cut-coordination replay

## At a glance

- **Question.** Across the sealed `#1084` (`874` requests) and `#1060` (`1,108` requests) traces (`1,982` requests total, `$9.52052355` player spend), can a zero-schema-bump `player-host/13` adjustment—either raising `max_context_images` (`50`, `60`, `64`, `70`) or deferring image-block eviction while a covered cut is `held-back` (`reason: uncovered`)—eliminate the observed eviction double-rewrites against `40/60` `flex` curator coverage lag and achieve **`> 5%` net dollar savings** (`> $0.4760261775`) without regressing each campaign's baseline context headroom?
- **Answer — Stage 2 No-Go under `#1090`'s zero-schema-bump gate (`$0` spend, zero default changes). Keep `max_context_images: 39` and `context_image_block: 20` unchanged on `player-host/13`.**
  - **Every tested arm either regresses Tier-2 context headroom (measured against each campaign's own baseline peaks) or fails the `> 5%` net savings gate.** In [`tools/player_host/host.mjs`](../../tools/player_host/host.mjs), Tier-2 uncovered-cut pressure arms when the host's heuristic token estimate above the current briefing exceeds `uncoveredHighMark = ceil(high_mark * 5 / 3) = 100,000` tokens (`high_mark = 60,000`). The pinned estimator charges a **gross** `4,800` character-equivalents (`~1,371` heuristic tokens) per attached image before subtracting the shorter omitted-image marker text (`~1,250` net heuristic tokens per image-to-marker replacement), whereas the frozen `openai/gpt-6.1-terra` route empirically billed `~573` net tokens per image-to-marker replacement (`> 2×` lower). Retaining extra images past `39` therefore inflates the host heuristic estimate much faster than actual billed prompt tokens.
  - **Unguarded raises (`50`, `60`, `64`, `70`) and unguarded deferral (`55`–`80` images):** Under fixed observed covered-cut timing, eliminating all `43/43` evictions at `64+` images produces a conditional savings estimate of **`$1.3596` (`+14.28%` combined; `+0.79%` to `+15.03%` sensitivity)** with peak billed prompt `73,204 / 262,144`, **but** pushes the gross-delta host estimate up to `124,391` (`-22,177` Tier-2 margin), crossing `uncoveredHighMark` in **`20` segments (`15` before the recorded covered cut)**—and still in **`17` segments** under a marker-aware `1,250`-token net sensitivity check—creating modeled divergence points where live `host.mjs` can enter Tier-2 uncovered-cut evaluation.
  - **Hybrid raise + guarded deferral (`50 + defer · 55 img · fallback`):** Clears `5%` at base pricing (`$0.5986` = `+6.29%`, sensitivity `-6.67%` to `+6.95%`, `29/43` evictions avoided), **but** still crosses `uncoveredHighMark` in **`5` segments** (`-3,957` Tier-2 margin) because the token guard caps only the deferral while the ordinary `50`-image projection still applies.
  - **Deferral guarded strictly below `uncoveredHighMark` (`39 + defer · 55 img · fallback`):** Produces `0` modeled Tier-2 crossings, **but** collapses combined Tier-2 headroom from `+14,648` tokens down to **`+12` tokens** under the gross-delta model (and **`+130` tokens** with `+8.37%` base savings under the `1,250`-token marker-aware check), yields only **`+0.61%` on `#1084`** (`$0.0259`; sensitivity `-11.57%` to `+1.23%`) and `+9.81%` on `#1060` (`+5.72%` combined base, **`-7.20%` to `+6.38%`** sensitivity across billing bounds), because evictions that still hit the fallback cap before coverage arrives pay extra cache reads and still pay the rewrite.
  - **Deferral preserving each campaign's baseline headroom (`39 + defer · 55 img · match all`):** Eliminates **`0/43` evictions** (shifting `2` evictions later) and **increases modeled spend by `+$0.00968280` (`-0.10%` savings; sensitivity `-0.55%` to `-0.09%`)** under both gross and marker-aware checks.
- **What is not known.** The calibrated simulator holds observed covered-cut timing and removed prefixes fixed and flags Tier-2 crossings as modeled divergence points rather than guaranteed uncovered cuts (live `host.mjs` searches covered cuts first, requires `min_free` eligible turns and a viable prefix, and raising `max_context_images` also shifts `imageTarget = max_context_images - context_image_block`). Counterfactual provider cache boundaries per manifest part are unobserved in `host.jsonl` and bounded via a 6-point sensitivity grid (`450 / 573 / 1,371` billed tokens per retained image × 2 cache-read assumptions).
- **Future implication.** The conditional `+14.28%` (`$1.3596`) fixed-cut-timing estimate suggests meaningful room if the host's heuristic image-token estimate or `uncoveredHighMark` coupling is revisited separately; whether such a change would require a schema revision remains open and outside `#1090`.
- **Owner decision needed.** None (`#1090`'s stop condition closes the issue cleanly without changing defaults).

[Issue #1090](https://github.com/CVX-Hull/enactive/issues/1090) · [Issue #387](https://github.com/CVX-Hull/enactive/issues/387) · [`#1084` run record](2026-11-29-post-wave-s2-live-validation-1084.md) · [`#1060` run record](2026-11-28-fresh-world-continuous-memory-campaign-1060.md) · [Player host contract](../contracts/player-host.md) · [Sealed replay manifest](../../data/evidence/player-host-eviction-cut-replay-1090.sha256)

## Exact inputs, retained simulator, and command

- **Source pin:** `83b2a156a89da5c9d9f9c8265c9615f4f3340549` (read-only detached worktree, `$0` provider spend).
- **Retained simulator and full 140-policy report:** Sealed read-only as study `player-host-eviction-cut-replay-1090` ([manifest](../../data/evidence/player-host-eviction-cut-replay-1090.sha256); `simulate.py` and `report.md` under `.runtime/evidence/player-host-eviction-cut-replay-1090/`).
- **Six sealed input manifests verified by SHA-256:** [`post-wave-s2-validation-1084-admission-01.sha256`](../../data/evidence/post-wave-s2-validation-1084-admission-01.sha256), [`post-wave-s2-validation-1084-admission-02.sha256`](../../data/evidence/post-wave-s2-validation-1084-admission-02.sha256), [`continuous-memory-1060-admission-01.sha256`](../../data/evidence/continuous-memory-1060-admission-01.sha256), [`continuous-memory-1060-lineage2-admission-01.sha256`](../../data/evidence/continuous-memory-1060-lineage2-admission-01.sha256), [`continuous-memory-1060-lineage2-admission-02.sha256`](../../data/evidence/continuous-memory-1060-lineage2-admission-02.sha256), and [`continuous-memory-1060-lineage2-admission-03.sha256`](../../data/evidence/continuous-memory-1060-lineage2-admission-03.sha256).
- **Reproducible command:**

```sh
.venv/bin/python .runtime/evidence/player-host-eviction-cut-replay-1090/simulate.py --out /tmp/replay-1090-report.md
```

## Verified baseline reconciliation

All `1,982` HTTP attempts across the eight sealed actors reconciled with zero calibration residual across prompt tokens, cache reads, cache writes, eviction/cut counts, and settled dollar totals (cross-checked against [`tools/player_host/host.mjs`](../../tools/player_host/host.mjs) and [`harness/evaluation/core/metrics.py`](../../harness/evaluation/core/metrics.py)).

| Cohort | Sealed actors | Requests | Prompt tokens | Cache read | Cache write | Uncached input | Output | Player cost |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `#1084` | `A01/001` (`307`), `A01/002` (`40`), `A02/001` (`303`), `A02/002` (`224`) | `874` | `32,553,216` | `30,840,137` | `1,710,457` | `2,622` | `109,670` | `$4.23105010` |
| `#1060` | `L1 A01` (`16`), `L2 A01` (`184`), `L2 A02` (`472`), `L2 A03` (`436`) | `1,108` | `39,762,645` | `37,549,664` | `2,209,657` | `3,324` | `129,319` | `$5.28947345` |
| **Combined** | **8 sealed actors** | **`1,982`** | **`72,315,861`** | **`68,389,801`** | **`3,920,114`** | **`5,946`** | **`238,989`** | **`$9.52052355`** |

| Cohort | Eviction rewrites (large `> 30k`) | Full charge on large eviction reqs | Cut rewrites (large) | Uncovered holds | Peak billed prompt | Peak sent / pre-cut host estimate | Tier-2 margin |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| `#1084` | `18` (`14`) | `$0.64852400` (`15.33%`) | `16` (`0`) | `17` | `58,986` | `84,435` / `86,190` | `+16,476` |
| `#1060` | `25` (`19`) | `$0.84586800` (`15.99%`) | `23` (`0`) | `23` | `57,568` | `83,828` / `87,487` | `+14,648` |
| **Combined** | **`43` (`33`)** | **`$1.49439200` (`15.70%`)** | **`39` (`0`)** | **`40`** | **`58,986`** | **`84,435` / `87,487`** | **`+14,648`** |

- **Frozen route and thresholds:** Every actor froze `max_context_images: 39`, `context_image_block: 20`, `contextWindow: 262,144`, `maxTokens: 16,384`, `context_reserve_tokens: 32,768` (knowledge-update acceptance boundary `229,376`), `high_mark: 60,000`, `low_mark: 20,000`, `min_free: 10`, and derived `uncoveredHighMark: 100,000` above the current briefing. Pricing matched `$1.00 / $0.05 / $1.25 / $5.00` per million tokens (uncached input / cache read / cache write / output) to the decimal on every request.
- **Hold-window coincidence:** **`43/43` (`100%`)** eviction rewrites occurred inside the `40` `held-back (reason: uncovered)` windows (`0` outside; `0` `below-min-free` or `insufficient-cover` holds occurred). `42` evictions preceded a covered cut and `1` preceded actor end; the lag from eviction to cut/end was `2`–`27` request ordinals (median `13`).
- **Empirical image-token ratio:** Matched local append medians imply `572.6` net billed tokens per image-to-marker replacement (range `557.4`–`578.8`, `n = 43`), versus the host estimator's gross `~1,371` heuristic tokens (`4,800` chars) before subtracting omitted-image marker text.

## Counterfactual simulation and sensitivity results

`simulate.py` swept `140` policy arms across `6` billing sensitivity points (`450`, `573` empirical median, and `1,371` upper bound billed tokens per retained image × nominal and read-capped prefix reuse). Tier-2 margins and crossing counts below use the gross-delta heuristic approximation (`+1,371` host-estimated tokens per retained image); a read-only marker-aware sensitivity check at `1,250` net tokens per image reduced `Raise to 64` crossings from `20` to `17`, shifted `39 + defer · 55 img · fallback` to `+8.37%` base savings with only `+130` tokens of Tier-2 margin, and left baseline-headroom-preserving deferral net negative.

### Combined (`#1084` + `#1060`, `1,982` requests, `$9.52052355` baseline)

| Policy arm | Evictions avoided / left | Peak sent images | Peak billed prompt (base) | Peak sent / pre-cut host | Tier-2 margin (crossings) | Simulated prompt (`573`) | Δ cache read (`573`) | Δ cache write (`573`) | Base net savings (`573`) | All-bounds savings range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline `39/20` | `0 / 43` | `39` | `58,986` | `84,435 / 87,487` | `+14,648` (`0`) | `72,315,861` | `+0` | `+0` | `$0.0000` (`0.00%`) | `0.00%` |
| Raise to `50` | `13 / 30` | `50` | `67,066` | `103,064 / 105,897` | `-3,957` (`5`) | `77,518,701` | `+5,339,693` | `-136,853` | `-$0.0959` (`-1.01%`) | `-13.48%` to `-0.42%` |
| Raise to `60` | `40 / 3` | `60` | `70,601` | `115,993 / 115,993` | `-14,169` (`20`) | `78,848,061` | `+7,779,500` | `-1,247,300` | `$1.1702` (`+12.29%`) | `-1.75%` to `+13.12%` |
| Raise to `64` or `70` | `43 / 0` | `63` | `73,204` | `120,436 / 124,391` | `-22,177` (`20`) | `78,916,821` | `+8,009,036` | `-1,408,076` | `$1.3596` (`+14.28%`) | `+0.79%` to `+15.03%` |
| `39 + defer · 55 img` (unguarded) | `37 / 6` | `55` | `70,446` | `110,492 / 110,950` | `-8,334` (`19`) | `78,595,941` | `+7,392,823` | `-1,112,743` | `$1.0213` (`+10.73%`) | `-2.53%` to `+11.44%` |
| `39 + defer · 64 img` (unguarded) | `43 / 0` | `63` | `73,204` | `120,436 / 124,391` | `-22,177` (`20`) | `78,916,821` | `+8,009,036` | `-1,408,076` | `$1.3596` (`+14.28%`) | `+0.79%` to `+15.03%` |
| `50 + defer · 55 img · fallback` | `29 / 14` | `55` | `67,066` | `103,064 / 105,897` | `-3,957` (`5`) | `78,183,381` | `+6,610,850` | `-743,330` | `$0.5986` (`+6.29%`) | `-6.67%` to `+6.95%` |
| `39 + defer · 55 img · fallback` | `28 / 15` | `55` | `66,048` | `102,586 / 102,586` | `+12` (`0`) | `78,137,541` | `+6,518,436` | `-696,756` | `$0.5450` (`+5.72%`) | `-7.20%` to `+6.38%` |
| `39 + defer · 55 img · match all` | `0 / 43` | `43` | `58,986` | `84,435 / 87,487` | `+14,648` (`0`) | `72,384,621` | `+63,556` | `+5,204` | `-$0.0097` (`-0.10%`) | `-0.55%` to `-0.09%` |

### Per-campaign breakdown for key arms

| Policy arm | `#1084` evictions avoided / left | `#1084` Tier-2 margin (crossings) | `#1084` base savings [range] | `#1060` evictions avoided / left | `#1060` Tier-2 margin (crossings) | `#1060` base savings [range] |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| Raise to `50` | `2 / 16` | `-129` (`3`) | `-$0.2257` (`-5.33%`) [`-17.10%` to `-4.78%`] | `11 / 14` | `-3,957` (`2`) | `$0.1297` (`+2.45%`) [`-10.58%` to `+3.06%`] |
| Raise to `64` / `39 + defer · 64 img` | `18 / 0` | `-18,918` (`11`) | `$0.5738` (`+13.56%`) [`+0.65%` to `+14.29%`] | `25 / 0` | `-22,177` (`9`) | `$0.7858` (`+14.86%`) [`+0.90%` to `+15.61%`] |
| `39 + defer · 55 img · fallback` | `8 / 10` | `+68` (`0`) | `$0.0259` (`+0.61%`) [`-11.57%` to `+1.23%`] | `20 / 5` | `+12` (`0`) | `$0.5191` (`+9.81%`) [`-3.70%` to `+10.50%`] |
| `39 + defer · 55 img · match all` | `0 / 18` | `+16,476` (`0`) | `-$0.0064` (`-0.15%`) [`-0.68%` to `-0.14%`] | `0 / 25` | `+14,648` (`0`) | `-$0.0033` (`-0.06%`) [`-0.45%` to `-0.06%`] |

## Gate verdict and modeling limits

- **Gate check:** `#1090` requires confirmed net dollar savings `> 5%` (`> $0.4760261775` on `$9.52052355`) **without regressing each campaign's baseline context headroom** under zero schema bumps.
  - Every unguarded arm and `50 + defer · 55 img · fallback` regresses Tier-2 headroom (`-3,957` to `-22,177` tokens, creating `5`–`20` modeled Tier-2 divergence segments).
  - Guarding `39`-image deferral below `uncoveredHighMark` collapses Tier-2 headroom from `+14,648` to `+12` tokens (`+130` under `1,250`-token marker-aware sensitivity), achieves only `+0.61%` on `#1084`, and crosses negative under pessimistic image-token sensitivity (`-7.20%` combined).
  - Preserving each campaign's baseline headroom achieves `-0.10%` savings (`0/43` evictions avoided).
- **Verdict:** **Stage 2 No-Go.** Keep `max_context_images: 39` and `context_image_block: 20` unchanged and close `#1090` with this record.
- **Limits:** Fixed-cut-timing simulation does not model how live provider responses, curator completion timing, altered `imageTarget` values, or Tier-2 cut searches would alter subsequent turns after a divergence point. No arm advanced the first `high_mark` crossing or approached the `229,376`-token knowledge-update acceptance boundary (`262,144 - 32,768`), hard-fit rescue (`245,760`), or the `262,144` model window.
