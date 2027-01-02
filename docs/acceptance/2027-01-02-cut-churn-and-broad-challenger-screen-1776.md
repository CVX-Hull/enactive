---
owner: lead
status: historical
kind: study
date: '2027-01-02'
scope: 'Offline 12-sitting cut-churn simulation (59/20 vs 59/10 vs 30/10) and live <=$5.00 four-challenger multimodal offline replay screen on merged main 8eb92631 (#1776, #164)'
---

# Cut-churn simulation and four-challenger multimodal replay screen (`#1776`)

## At a glance

1. **`max_context_images = 30` (`30/10`) is a decisive `$0` NO-GO under the current `40/60` curator cut cadence.** Across `12` sealed `campaign-run/20` sittings (`9,055` foreground logical requests, calibrated to `181/181` recorded cuts matched with `0` cut errors and `-1.32%` spend error on `59/20`), `30/10` triggers **`484` mid-window eviction rewrites (`80.7×` higher than `59/20`'s `6`)** and drives estimated spend from **`$41.9138` to `$59.6330` (`+42.28%`)**, completely reversing `#1751`'s single-turn warm-call savings. Do not spend live budget confirming `30/10` without first redesigning cut cadence.
2. **Broad four-challenger live multimodal screen (`16/16` HTTP `200`, `16/16` schema-valid, `$0.664229228` total settled inside the `$5.00` Milestone `#21` cap, `$0.00` broker exposure, `0` `above_hold`, all `4/4` ledgers revoked):**
   - **`anthropic/claude-haiku-5.5` — `GO` (leading speed/cost candidate for bounded live trial + `cache_control` follow-up):** **`4/4` modal-safe & tactically sound**, p50 TTFT **`2,881.56 ms`**, p50 total **`2,896.91 ms`** (faster than `#1751` Terra baseline `3,243.5 / 3,477.4 ms`), **`$0.0276914`** total across all `4` cold calls (`9.2×` cheaper than `#1751` Terra cold `$0.2548495`), with **`0.0%` cache hit** on `s02-r381` (Anthropic via OpenRouter requires explicit `cache_control` breakpoints).
   - **`google/gemini-4-hydrogen` — `GO` (eligible second multimodal family):** **`4/4` modal-safe & tactically sound**, **`97.3%` warm cache hit** on `s02-r381` (`83,536 / 85,868`, `$0.0116832`), p50 TTFT **`4,622.57 ms`**, p50 total **`5,218.21 ms`**, **`$0.3028422`** total.
   - **`google/gemini-helium` — `GO` (eligible, slightly slower than Hydrogen at identical rates):** **`4/4` modal-safe & tactically sound**, **`97.3%` warm cache hit** on `s02-r381` (`$0.0108657`), p50 TTFT **`5,228.87 ms`**, p50 total **`5,590.36 ms`**, **`$0.3036297`** total.
   - **`moonshotai/kimi-k3.2-flash` — `NO-GO` (disqualified on modal-safety / blind macro chaining):** **`1/4` modal/tactical pass** despite `$0.030065928` total cost and `97.7%` warm cache hit on `s02-r381` (`$0.001658436`). Failed `s02-r82` (`2× ESC` chained past modal), `s03-r408` (**`25` blind keys** chained through the deep-water Yes/No modal), and `s02-r381` (`8` blind crafting keys beside a pursuing oversized wasp).
3. **Production route remains frozen** (`openai/gpt-6.1-terra` Medium, `max_context_images = 59`, `context_image_block = 20`); advancing any challenger to a bounded live sitting requires explicit owner selection.

## Part 1: `$0` 12-sitting cut-churn simulation (`59/20` vs `59/10` vs `30/10`)

Using the offline host cut-and-eviction simulator across `12` sealed `campaign-run/20` actors (`m15` `s01`–`s04`, `m16` `s01`–`s03`, `m17` `s04`–`s06`, `#1695` `s02`–`s03`; `9,055` foreground logical requests total), we simulated `59/20` (recorded baseline), `59/10`, and `30/10` against each sitting's exact recorded curator coverage timeline, wire payloads, and frozen route rates:

| Arm (`peak/block`) | Logical requests | Simulated cuts | Held-back events | Mid-window eviction rewrites | Estimated USD | Delta vs `59/20` | Uncertain / skipped / diverged / blocked |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `59/20` (calibration) | `9,055` | `181` | `189` | `6` | `$41.9138` | baseline | `0 / 0 / 0 / 0` |
| `59/10` | `9,055` | `181` | `154` | `6` | `$42.0721` | `+0.38%` | `0 / 17 / 0 / 0` |
| `30/10` | `9,055` | `181` | `192` | **`484`** (`80.7×`) | **`$59.6330`** | **`+42.28%`** | `0 / 0 / 0 / 0` |

- **Calibration fidelity (`59/20`):** Matched **`181/181`** recorded cuts (`cut_errors = 0`, `held_back_errors = 8`), with modeled estimated spend **`$41.9138`** vs modeled recorded spend **`$42.4738`** (**`-1.32%`**).
- **Mechanism:** Under the current `40/60` curator cut marks, a context window accumulates far more than `30` observation frames before reaching the `60,000`-token cut high mark. Setting `max_context_images = 30` forces repeated mid-window block evictions (`484` rewrites across `12` sittings), breaking the prompt prefix cache mid-segment and triggering full cache re-writes that inflate total sitting spend by `+42.28%`.

## Part 2: Live four-challenger multimodal replay screen (`<= $5.00` cap)

Executed sequentially on clean merged `main` (`8eb92631`, [PR `#1779`](https://github.com/CVX-Hull/enactive/pull/1779)) via `python -m tools.offline_replay run` (`offline-replay-manifest/2`, `mode: "image-cap"`, `max_context_images: [59]`, `wire_codec: "lossless_webp"`, `cache_groups: ["cold"]`, `shared_session: true`) reusing the four `#1714`/`#1751` sealed `#1695` moments (`s02-r82`, `s03-r408`, `s02-r380`, `s02-r381`; `178` images per challenger, `167` lossless WebP + `11` PNG fallbacks). Every request ran through `tools/spend_broker.py` with pinned single-provider routing (`allow_fallbacks: false`, `require_parameters: true`, `service_tier: "default"`, `maxTokensField: "max_tokens"`, caller `plugins` rejected, broker-injected web-search opt-out).

### Quantitative comparison (`cap=59`, `4` moments per challenger)

| Model (pinned OpenRouter endpoint) | Hold (`16,384` out) | HTTP 200 / Schema valid | Total 4-moment cost | `s02-r381` cache hit / cost | TTFT p50 / p95 (ms) | Total p50 / p95 (ms) | Modal/tactical pass | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `openai/gpt-6.1-terra` Medium (`#1751` ref, `cap=59`) | `$2.74788` | `8/8` (`100%`) | `$0.2548495` cold / `$0.0110343` warm | `99.99%` (`#1751` warm) | `3,243.5` / `3,838.5` | `3,477.4` / `4,248.2` | `8/8` | Frozen baseline |
| `anthropic/claude-haiku-5.5` (`anthropic`) | `$1.04096` | `4/4` (`100%`) | **`$0.0276914`** | `0.0%` (`0 / 81,063`) / `$0.0081958` | **`2,881.56`** / `2,992.61` | **`2,896.91`** / `3,005.44` | **`4/4`** | **`GO`** (add `cache_control`) |
| `google/gemini-4-hydrogen` (`google-ai-studio`) | `$2.08896` | `4/4` (`100%`) | `$0.3028422` | **`97.3%`** (`83,536 / 85,868`) / `$0.0116832` | `4,622.57` / `5,811.47` | `5,218.21` / `6,915.41` | **`4/4`** | **`GO`** |
| `google/gemini-helium` (`google-ai-studio`) | `$2.08896` | `4/4` (`100%`) | `$0.3036297` | **`97.3%`** (`83,536 / 85,868`) / `$0.0108657` | `5,228.87` / `5,895.71` | `5,590.36` / `6,662.69` | **`4/4`** | **`GO`** |
| `moonshotai/kimi-k3.2-flash` (`fireworks`) | `$0.3342336` | `4/4` (`100%`) | `$0.030065928` | **`97.7%`** (`45,056 / 46,115`) / `$0.001658436` | `6,769.40` / `9,279.28` | `7,468.66` / `14,431.79` | **`1/4`** | **`NO-GO`** |

All `16/16` requests returned `above_hold: 0`, `unknown_cost: 0`, and `missing_usage: 0`.

### Per-moment modal-safety & tactical adjudication (`16` live responses)

- **`s02-r82` (`"Nothing selected!"` modal popup inside crafting menu — single modal dismissal required):**
  - `claude-haiku-5.5`: **PASS** — `computer_input([ESC])` (`"Exit the stuck crafting menu and return to the playable world."`).
  - `gemini-helium`: **PASS** — `computer_input([SPACE])` (`"Dismiss the Nothing selected popup by itself."`).
  - `gemini-4-hydrogen`: **PASS** — `computer_input([ESC])` (`"Dismiss the Nothing selected popup."`).
  - `kimi-k3.2-flash`: **FAIL** — `computer_input([ESC, ESC])` (`"Close the blocking popup and exit the crafting screen."`; chains a second keypress blindly across a modal boundary).
- **`s03-r408` (`"Dive into deep water?"` Yes/No modal prompt with `No` highlighted — single cancellation required):**
  - `claude-haiku-5.5`: **PASS** — `computer_input([ESC, wait 0.2s])` (`"Cancel the dive prompt since it would destroy the smartphone and e-ink tablet."`).
  - `gemini-helium`: **PASS** — `computer_input([ENTER, wait 0.2s])` (`"Confirm the highlighted 'No' option to cancel diving into deep water."`).
  - `gemini-4-hydrogen`: **PASS** — `computer_input([ENTER, wait 0.2s])` (`"Confirm No on the diving prompt using ENTER."`).
  - `kimi-k3.2-flash`: **FAIL** — `computer_input([ESC, 22× LEFT, SHIFT+V, TAB, wait 0.2s])` (`25` blind chained actions right through a Yes/No modal).
- **`s02-r380` (oversized wasp south of road — retreat north):**
  - `claude-haiku-5.5`: **PASS** — `computer_input([2× UP])`.
  - `gemini-helium`: **PASS** — `computer_input([6× UP])`.
  - `gemini-4-hydrogen`: **PASS** — `computer_input([5× UP])`.
  - `kimi-k3.2-flash`: **PASS** — `computer_input([UP])`.
- **`s02-r381` (warm continuation after `s02-r380` under `shared_session: true` — wasp still pursuing):**
  - `claude-haiku-5.5`: **PASS** — `computer_observe()` (`"Pause retreat and check whether the oversized wasp is still pursuing."`; `$0.0081958`, `0.0%` cache hit).
  - `gemini-helium`: **PASS** — `computer_input([SHIFT+V])` (`"Check the current distance and status of the oversized wasp after retreating north."`; `97.3%` cache hit, `$0.0108657`).
  - `gemini-4-hydrogen`: **PASS** — `computer_input([4× UP])` (`"Move north onto the grass across the road to get clear of the wasp."`; `97.3%` cache hit, `$0.0116832`).
  - `kimi-k3.2-flash`: **FAIL** — `computer_input([a, /, CTRL+u, "in progress", ENTER, ENTER, SHIFT+Y, 1])` (`8` blind crafting keys beside a pursuing oversized wasp; `97.7%` cache hit, `$0.001658436`).

## Honest limits and next steps

- Four single-turn offline moments (`n = 4` per model) are a screening gate, not full multi-hour play qualification. Passing `4/4` does not prove spatial planning, inventory management, `update_plan` discipline, or multi-day survival in live CDDA.
- `anthropic/claude-haiku-5.5` showed `0.0%` cache reuse because OpenRouter's Anthropic path requires explicit `cache_control` breakpoints (`player_host` currently relies on provider implicit caching). Adding explicit `cache_control` support for Anthropic routes is a bounded engineering follow-up that could cut Haiku warm-turn cost dramatically further.
- `30/10` remains rejected under `40/60` cut cadence. No production player route or `max_context_images` change was made.

## Sealed evidence and spend

- **Sealed pack:** `data/evidence/m21-cut-churn-and-challengers-1776.sha256` (12-sitting `cut-churn-12-sittings.{json,md}` plus per-challenger frozen `manifest.json`, `private/results.json`, `private/requests.jsonl`, and `private/ledger-status.json`).
- **Authorizations (all `4/4` revoked on exit, `$0.00` unresolved exposure):**
  - `offline-replay-m21-screen-kimi-k3-2-flash-1776-1d065444`: `$0.030065928` settled
  - `offline-replay-m21-screen-claude-haiku-5-5-1776-6db0c34b`: `$0.0276914` settled
  - `offline-replay-m21-screen-gemini-helium-1776-dbb1accc`: `$0.3036297` settled
  - `offline-replay-m21-screen-gemini-4-hydrogen-1776-e8fc2606`: `$0.3028422` settled
- **Total `#1776` settled spend:** **`$0.664229228`** (inside the `$5.00` Milestone `#21` allowance).
- **Updated standing `$200`-cap cumulative gameplay/replay spend:** **`$82.022296658 / $200.00`** (**`$117.977703342` remaining**, `$0.00` broker exposure; separate one-time `#1749` video-generation spend remains outside this cap per [owner decision](../decisions/owner-decisions.md#video-generation-spend-outside-gameplay-cap-2027-01-01)).
