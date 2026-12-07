---
owner: lead
status: historical
kind: measurement
date: '2026-12-06'
scope: 'Owner-approved #1227 Layer 2 pinned-route do_context steering gate on 8 independent held-out sealed CDDA lineages (openai/gpt-6.1-terra via pinned OpenRouter openai route, strategic-planning-probe/1): Run 1 ($1.08952760) caught an in-play frame-selection bug and passed 5/6 gates; Run 2 ($1.07610870, verified classify_mode == in_play frames) passed all 6/6 preregistered gates at $2.16563630 combined broker-tracked spend of $6.00 approved ceiling (zero rollover, all envelopes revoked)'
---

# `#1227` Layer 2 pinned-route `do_context` steering gate

## At a glance

- **Question.** Under the post-`#1227` flat `player-working-state/2` (`update_plan`) architecture settled in [`#1223`](../decisions/owner-decisions.md#strategic-planning-working-state-cutover-1223-2026-12-06), does the pinned production player model (`openai/gpt-6.1-terra`, pinned OpenRouter `openai` route, `allow_fallbacks: false`, `require_parameters: true`) pass all six preregistered `strategic-planning-probe/1` `do_context` steering gates across `8` independent held-out sealed CDDA lineages?
- **Result: PASS (`6/6` preregistered gates passed in Run 2 at `$2.16563630` combined broker-tracked spend of `$6.00` ceiling, zero rollover).**
  - **Run 1 (diagnostic frame-selection catch, `$1.08952760`):** `969` requests across `auth-layer2-1227` (sealed file `run1/auth-layer2-1227-r1`, `$0.01722125`, `3` holds) + `auth-layer2-1227-r2` (`$1.07230635`, `966` holds), `5,118,027` prompt tokens (`4,838,812` cached, `94.5%`), `99,859` completion tokens. Passed `5/6` gates (`adoption = 1.000`, `boilerplate = 0.000`, `handoff = +0.625`, `q_irr = 0.000`, `q_risk = +0.500 / +0.625`) but exposed a fixture-selection defect in `build_windows.py` where `7/8` `gameplay` windows had sampled `'ui'` menu frames instead of `'in_play'` frames (`q_rel = +0.125`, LCB `0.000`).
  - **Run 2 (verified `classify_mode == 'in_play'` frames, `$1.07610870`):** `962` settled requests on `auth-layer2-1227-v2`, `5,068,412` prompt tokens (`4,810,554` cached, `94.9%`), `102,796` completion tokens. **All `6/6` preregistered gates passed:**
    - `q_rel` vs. `no_working_state`: `+0.84375` (95% LCB `+0.71875`, `dead_end_ucb -0.71875`) — **PASS**.
    - `q_rel` vs. `prompt_echo`: `+0.65625` (95% LCB `+0.40625`, `dead_end_ucb -0.15625`) — **PASS**.
    - `q_irr` (irrelevant-plan invariance): `0.000` (95% LCB `0.000` >= `-0.05`) — **PASS**.
    - `q_risk` vs. `prompt_echo`: `+0.750` (95% LCB `+0.500`) — **PASS**.
    - `q_risk` vs. `prose_1d`: `+0.9375` (95% LCB `+0.8125`) — **PASS**.
    - `adoption`: `1.000` (95% LCB `1.000` >= `0.60`) — **PASS**.
    - `boilerplate`: `0.000` (95% UCB `0.000` <= `0.20`) — **PASS**.
    - `handoff`: `+0.96875` (95% LCB `+0.90625`) — **PASS**.
    - Descriptive `multi_front` (`flat_1a_prime` vs. `multi_front_1b`, `4` lineages): `q_rel` `-0.0625` (`[-0.125, 0.000]`), `dead_end` `0.000` (`[0.000, 0.000]`).
    - Serving variance across `3` repeats: `0.009375`.
  - **Spend custody:** Combined broker-tracked spend was `$2.16563630` of the `$6.00` approved ceiling (`$3.83436370` unused). All three `spend-authorization/3` envelopes were revoked immediately after completion with zero rollover.
- **What is not proved here.** This offline pinned-route `do_context` gate evaluates single-decision counterfactual steering over sealed CDDA states (`0` live game launches). End-to-end live multi-session play, rolling Sleep publication, and Clean Resume remain validated under `#1170` Stage 2 after `#1237`–`#1239` land.

[Issue #1227](https://github.com/CVX-Hull/enactive/issues/1227) · [Issue #1239](https://github.com/CVX-Hull/enactive/issues/1239) · [Owner approval archive](../decisions/owner-decisions-archive.md#layer2-steering-probe-1227-2026-12-06) · [Post-cutover freeze](2026-12-06-continuous-play-live-validation-post-cutover-freeze-and-price-1170.md)

## Frozen setup and sealed evidence

- **Codebase:** `main` at `3d8b0a7c352f09a989fbb4dd888bf39c9288306b` (post-`#1227` and PR `#1236`).
- **Owner approval:** Explicit finite `C-SPEND` approval on 6 December 2026 up to `$6.00` ceiling (`"I approve both runs, and I approve the $36 version for step 2"`, [archive row](../decisions/owner-decisions-archive.md#layer2-steering-probe-1227-2026-12-06)).
- **Preregistration (`strategic-planning-probe/1`):** `repeats = 3`, `resamples = 1`, `bootstrap = 2000`, `alpha = 0.05`, `min_lineages = 8`, `delta_irr = 0.05`, `theta_adopt = 0.6`, `theta_boiler = 0.2`, `seed = 1227`.
- **Eight independent held-out sealed lineages (`48` windows total):** `wave3-wave4-validation-963`, `multi-day-standard-build-998-admission-01`, `continuous-memory-1060-lineage2-admission-01`, `post-wave-s2-validation-1084-admission-01`, `wave2-validation-1104-admission-01`, `wave2-validation-1115-admission-01`, `wave2-validation-1128-admission-01`, `wave4-validation-1142-admission-01`.
- **Route:** `openai/gpt-6.1-terra` routed through local `SpendBroker` (`spend-authorization/3`, pinned OpenRouter `openai`, `allow_fallbacks: false`, `require_parameters: true`).
- **Sealed evidence:** `strategic-planning-layer2-probe-1227` ([`data/evidence/strategic-planning-layer2-probe-1227.sha256`](../../data/evidence/strategic-planning-layer2-probe-1227.sha256)) preserving both `run1/` (`.runtime/evaluations/layer2-probe-1227/`) and `run2/` (`.runtime/evaluations/layer2-probe-1227-v2/`): `preregistration.json`, `windows.json`, `png-map.json`, `responses.jsonl`, `responses.json`, `score.json`, `broker-status.json`, and scripts.

## Gate verdicts: Run 1 vs. Run 2

| Gate / metric | Threshold | Run 1 (7/8 `'ui'` frames) | Run 2 (verified `'in_play'` frames) | Run 2 verdict |
| --- | --- | --- | --- | --- |
| `q_rel` vs. `no_working_state` | `lcb > 0`, `dead_end_ucb <= 0` | `+0.125` (LCB `0.000`, UCB `+0.375`, `dead_end_ucb 0.000`) | **`+0.84375`** (LCB `+0.71875`, UCB `+0.96875`, `dead_end_ucb -0.71875`) | **PASS** |
| `q_rel` vs. `prompt_echo` | `lcb > 0`, `dead_end_ucb <= 0` | `+0.125` (LCB `0.000`, UCB `+0.375`, `dead_end_ucb 0.000`) | **`+0.65625`** (LCB `+0.40625`, UCB `+0.875`, `dead_end_ucb -0.15625`) | **PASS** |
| `q_irr` | `lcb >= -0.05` | `0.000` (LCB `0.000`) | **`0.000`** (LCB `0.000`) | **PASS** |
| `q_risk` vs. `prompt_echo` | `lcb > 0` | `+0.500` (LCB `+0.250`, UCB `+0.750`) | **`+0.750`** (LCB `+0.500`, UCB `+1.000`) | **PASS** |
| `q_risk` vs. `prose_1d` | `lcb > 0` | `+0.625` (LCB `+0.375`, UCB `+0.875`) | **`+0.9375`** (LCB `+0.8125`, UCB `+1.000`) | **PASS** |
| `adoption` | `lcb >= 0.60` | `1.000` (LCB `1.000`) | **`1.000`** (LCB `1.000`) | **PASS** |
| `boilerplate` | `ucb <= 0.20` | `0.000` (UCB `0.000`) | **`0.000`** (UCB `0.000`) | **PASS** |
| `handoff` | `lcb > 0` | `+0.625` (LCB `+0.375`, UCB `+0.875`) | **`+0.96875`** (LCB `+0.90625`, UCB `+1.000`) | **PASS** |
| `multi_front` (`flat_1a_prime` vs. `multi_front_1b`, `n=4`) | Descriptive | `q_rel 0.000 [0.0, 0.0]`, `dead_end 0.000 [0.0, 0.0]` | `q_rel -0.0625 [-0.125, 0.000]`, `dead_end 0.000 [0.0, 0.0]` | Descriptive |
| `serving_variance` | Diagnostic | `0.001042` | `0.009375` | Recorded |

## Spend and token accounting

| Run | Envelope(s) | Settled holds | Prompt tokens | Cached tokens (%) | Completion tokens | Broker-tracked USD | Disposition |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Run 1 | `auth-layer2-1227` (`run1/auth-layer2-1227-r1`, `$0.01722125`) + `auth-layer2-1227-r2` (`$1.07230635`) | 969 | 5,118,027 | 4,838,812 (94.5%) | 99,859 | `$1.08952760` | Revoked; caught `'ui'` frame-sampling bug |
| Run 2 | `auth-layer2-1227-v2` (`$1.07610870`) | 962 | 5,068,412 | 4,810,554 (94.9%) | 102,796 | `$1.07610870` | Revoked; **6/6 gates PASS** |
| **Total** | **3 envelopes (all revoked, zero rollover)** | **1,931** | **10,186,439** | **9,649,366 (94.7%)** | **202,655** | **`$2.16563630`** | **Within `$6.00` cap (`$3.83436370` unused)** |
