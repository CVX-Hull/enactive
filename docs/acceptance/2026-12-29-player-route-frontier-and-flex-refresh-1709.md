---
owner: lead
status: historical
kind: study
date: '2026-12-29'
scope: '$0 read-only player-route frontier, pricing-date, C-SPEND hold-ceiling, and passive #1367 OpenAI Flex refresh (#1709, #164)'
---

# Conditional Go to propose a Milestone 14 challenger trial: Mistral 5 Flash (`mistral/zdr`) clears cost and listed latency bars; `#1367` stays parked

## At a glance

**Verdict: Conditional Go to propose a bounded Milestone 14 challenger eligibility & matched comparison trial — keep `openai/gpt-6.1-terra` Medium frozen as default until eligibility and gameplay checks pass.** Following [`#1705`'s `No-Go`](2026-12-29-ui-round-trips-and-stalled-hunt-wait-1705.md) on behavioral wait reduction (`0%` removable input requests; `0.55%`–`0.86%` repeat queries), provider waiting (`89.34%` of [`#1695`](2026-12-29-sequential-shelter-life1-1695.md) receipt wall; `4.3–4.8 s` median) dominates responsiveness. Refreshing [`#1456`](2026-12-18-post-1424-milestone-frontier-recheck-1456.md) (`2026-12-18`) against live public and authenticated OpenRouter metadata on `2026-12-29T22:58:53Z` (`491` public models; `$0` API spend, zero completions/probes, zero key/account edits) yields three findings:

1. **Primary challenger worth proposing:** `mistralai/mistral-5-flash` pinned to **`mistral/zdr`** (workspace authentication excludes `mistral/contributor`) costs **`$2.26`** (`-74.1%`) at regular rates / **`$1.13`** (`-87.0%`) at current `50% off` promo rates on the exact `#1695` three-sitting player token mix (baseline `$8.73`), carries a **`$0.23003`** `Price.reservation(1_048_576, 16_384)` hold ceiling (`-91.6%` vs. Terra's `$2.74788`), and lists **`0.64 s` latency / `147 tok/s` / `100.00%` uptime** on OpenRouter (vs. `1.60–1.73 s` / `64–82 tok/s` on Terra). Two same-window alternates clear `-30%` cost: `openai/gpt-6-luna` (`openai`/`azure`, `$1.30`, `-85.2%`, hold `$0.27479`, high competence risk) and `anthropic/claude-haiku-5.5` (`anthropic`, `$1.30` below `100k` tokens, hold **`$1.04096`** due to a `>= 100k` `5×` `pricing.overrides` jump + `1h` cache write).
2. **Gemini routes are priced out by January dates:** `google/gemini-3.8-flash` doubles on **`2027-01-01`** (`$7.38` → **`$14.76`**, `+69.1%` vs. Terra), and both `google/gemini-4-hydrogen` and newly listed `google/gemini-helium` (`2026-12-18`) incur `1.25×` cache-write billing starting **`2027-01-12`** (`$8.20` → **`$13.10`**, `+50.0%` Standard; Flex `-25.0%` still misses `-30%`).
3. **Passive [`#1367`](https://github.com/CVX-Hull/enactive/issues/1367) OpenAI Flex check: not triggered.** OpenAI's Flex guide still gives no retirement date (`"we won't be adding it to future models"`), and `openai/gpt-6.1-terra` still serves `openai/flex` at half rates (`status: 0`, `uptime_last_30m: 100`). Any Curator model upgrade off Terra/Luna triggers `#1367`.

**Not shown.** Listing prices and OpenRouter's generic `latency_last_30m` HTML table values do **not** establish CDDA screenshot accuracy, `data:image/webp;base64,...` decoding on `mistral/zdr`, `max_context_images >= 59`, multi-turn tool continuation, reasoning-effort mapping, live prompt-cache hit rates on non-OpenAI providers, or `campaign_openrouter` price-table wiring (`tools/curator_host/providers.py:194` currently hard-codes strict `C-SPEND` coverage only for `openai/gpt-6.1-terra`). The `2026-12-31` Mistral promotion end date could not be verified from fetched page text, so all Milestone 14 budgeting assumes **regular** rates. API spend: `$0`.

**Owner decision needed.** None to close `#1709`. Any `$0` `providers.py` price-coverage wiring, `<= $1` lossless WebP / `59`-image / tool-continuation eligibility probe, or paid Milestone 14 matched challenger trial requires separate owner authorization.

## Verified baseline (`#1695` player workload, `2026-12-29`)

Summed directly from sealed `sequential-shelter-1695-31cbfa68-s0{1,2,3}` `actors/actor-1/host.jsonl` usage events (exact script in sealed pack `route-refresh-1709`):

| Sitting | Requests | Uncached input | Cache read | Cache write | Output | Reported USD | Requests `>= 272k` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `s01` | `617` | `1,851` | `28,108,485` | `894,734` | `77,968` | `$2.9155` | `0` |
| `s02` | `589` | `1,767` | `27,947,773` | `911,824` | `82,066` | `$2.9493` | `0` |
| `s03` | `625` | `1,875` | `28,495,715` | `802,340` | `87,175` | `$2.8655` | `0` |
| **Total (`3` sittings)** | **`1,831`** | **`5,493`** | **`84,551,973`** (`96.97%`) | **`2,608,898`** (`2.99%`) | **`247,209`** | **`$8.7303`** | **`0`** |

Applying published `openai/gpt-6.1-terra` rates (`$1 / $5 / r:$0.05 / w:$1.25` per 1M) to this exact token vector reproduces `$8.7303` to within `$0.0003`.

## Refreshed candidate table (`2026-12-29T22:58:53Z`, `C-SPEND` hold ceilings)

All hold ceilings are computed via `harness.curator.proxy.Price.reservation(context, 16_384)` (with `long_prompt` / `pricing.overrides` included where declared). Fixed-workload `#1695` estimates assume identical token counts and `96.97%` cache read share; models lacking explicit `cache_write` pricing (`w = 0`) could bill **full input rate** on cache misses. Public vs. authenticated `/api/v1/models/<slug>/endpoints` matched (`match=True`) for every listed model **except** `mistralai/mistral-5-flash` and `mistralai/mistral-5-nano`, where authenticated workspace settings excluded `mistral/contributor` and kept only **`mistral/zdr`**.

| Model (`released`) | Pinned tag (auth-eligible) | `$/M` (`in / out / r / w`) | Hold `16k` (`8k`) | `#1695` 3-sit est. (vs. Terra) | OR page lat / tput / up30 | Key `player-host/20` / `C-SPEND` gaps |
| --- | --- | --- | ---: | ---: | --- | --- |
| `openai/gpt-6.1-terra` (baseline) | `openai`, `azure` | `1 / 5 / 0.05 / 1.25` (`>=272k`: `2/7.5/0.1/2.5`) | **`$2.74788`** (`$2.68644`) | **`$8.73`** (`0.0%`) | `1.60–1.73 s` / `64–82 tok/s` / `100%` | Current baseline; `providers.py` strict coverage active |
| `openai/gpt-6.2-sol` | `openai`, `azure` (`fast`/`ultrafast` exist) | `2 / 10 / 0.10 / 2.50` (`>=272k`: `2×`) | `$5.49576` (`$5.37288`) | `$17.46` (`+100.0%`) | `1.07–2.61 s` / `59–81 tok/s` / `99.9%+` | Stronger player; fails cost bar; `ultrafast` is `$34.92` (`4×`) |
| `openai/gpt-6-luna` | `azure` (prefer over `openai` `86.7%` up) | `0.10 / 0.50 / 0.01 / 0.125` (`>=272k`: `2×`) | **`$0.27479`** (`$0.26864`) | **`$1.30`** (`-85.2%`) | `1.69 s` / `69 tok/s` / `100%` (`openai`: `1.03 s` / `86.7%`) | Same OpenAI schema/WebP; needs `providers.py` entry + competence trial |
| **`mistralai/mistral-5-flash`** (`2026-12-17`) | **`mistral/zdr`** (regular budget) | Reg `0.21 / 0.60 / 0.025 / —`; promo `50% off` | **`$0.23003`** reg (`$0.11502` promo) | **`$2.26`** reg (`-74.1%`); `$1.13` promo | **`0.64 s` / `147 tok/s` / `100%`** | WebP/59-img/tools/cache untested on `mistral/zdr`; promo end date unverified; `contributor` auth-blocked |
| `mistralai/mistral-5-nano` (`2026-12-17`) | `mistral/zdr` | Reg `0.105 / 0.30 / 0.0125 / —`; promo `50% off` | `$0.11502` reg (`$0.05751` promo) | `$1.13` reg (`-87.0%`); `$0.57` promo | `0.61 s` / `217 tok/s` / `99.92%` | Same gaps as Flash; smaller tier (curator candidate too) |
| `anthropic/claude-haiku-5.5` | `anthropic` | `0.10 / 0.50 / 0.01 / 0.125` (`>=100k`: **`5×`**, `1h w: 1.00`) | `$1.04096` (`$1.02048`) | `$1.30` (`-85.2%`, `<100k`) | `0.85 s` / `151 tok/s` / `100%` | `pricing.overrides` jumps `5×` at `100k`; WebP/59-img/tools untested |
| `anthropic/claude-sonnet-5.6` (`2026-12-21`) | `anthropic` | `2 / 10 / 0.10 / 2.50` (`5m w`) | `$2.66384` (`$2.58192`) | `$17.46` (`+100.0%`) | `3.09 s` / `119 tok/s` / `100%` | Fails cost & latency bars; `opus-5.6` (`$4/$20`) is Curator-scale only |
| `google/gemini-3.8-flash` | `google-ai-studio` | `0.75/3.75/0.075` → **`1.50/7.50/0.15`** (`2027-01-01`) | `$1.69574` (`2027-01-01`) | **`$14.76`** (`+69.1%`) | `2.01 s` / `83 tok/s` / `100%` | Doubles in 3 days; ruled out |
| `google/gemini-4-hydrogen` / `gemini-helium` (`2026-12-18`) | `google-ai-studio` (`flex` exists) | `1.50 / 7.50 / 0.075` (+ `1.25×` `w: 1.875` `2027-01-12`) | `$2.08896` post-Jan-12 | **`$13.10`** (`+50.0%`); Flex `$6.55` (`-25.0%`) | `2.26 s`/`169 tok/s`; Helium `1.62 s`/`171 tok/s` | `1.25×` cache-write fee rules out Standard; Flex misses `-30%` & adds deferral; `max_c=65,536` |
| `moonshotai/kimi-k3.2-flash` (`2026-12-25`) | `moonshotai` | `0.30 / 1.20 / 0.006 / —` | `$0.33423` (`$0.32440`) | `$0.81` (`-90.8%` w/ 97% hit; `$26.15` miss) | `1.42 s` / `102 tok/s` / `100%` | Single endpoint, implicit cache risk, unverified ZDR/WebP/59-img |
| `deepseek/deepseek-v4.1-flash` (`2026-12-14` `1214` too) | `fireworks` / `deepinfra/fp8` | `0.14–0.30 / 0.42–1.20 / 0.004–0.006 / —` | `$0.15368–$0.33423` | `$0.46–$0.81` (w/ 97% hit) | `0.27–0.55 s` / `138–261 tok/s` / `99.9%+` | Quantized third-party endpoints (`fp4`/`fp8`); unverified WebP/59-img/tools/cache |
| `meta/muse-glimmer-1.5` (`2026-12-18`) | `deepinfra/fp4` / `inworld/us` | `0.26–0.30 / 1.08–1.20 / 0.035–0.04 / —` | `$0.33423` | `$3.68` (`-57.9%`) | `0.29–0.62 s` / `184–380 tok/s` / `100%` | `fp4` third-party endpoints; unverified WebP/59-img/tools/ZDR |
| `meta/muse-ember-1.1` / `tencent/hy4.1-flash` / `qwen/qwen4-35b-a3b` | Various | `0.03–0.07 / 0.14–0.35 / 0.0015–0.002 / —` | `$0.034–$0.079` | `$0.16–$0.26` | `0.93–2.68 s` / `63–329 tok/s` | Ultra-light/quantized; unverified WebP/59-img/competence |

## Pricing-date status, OpenRouter schema drift, and `#1367` Flex check

- **`2026-12-31` (Mistral 5 Flash/Nano promo):** Live OpenRouter HTML (`2026-12-29`) displays `50% off` badges (`$0.105/$0.30/$0.0125` Flash `mistral/zdr`; `$0.0525/$0.15/$0.00625` Nano `mistral/zdr`), and API metadata sets `"discount": 0.5`. The `2026-12-31` end date did not appear in fetched Mistral docs (`docs.mistral.ai/models/mistral-5-flash`, which lists regular `$0.21/$0.60`) or OpenRouter static HTML text — treat promo end as **unverified** and budget at regular rates.
- **`2027-01-01` (Gemini 3.8 Flash `2×`):** Confirmed verbatim on `https://aistudio.google.com/docs/pricing`: `"$0.75 through December 31, 2026. $1.50 starting January 1, 2027."` Live OpenRouter API metadata still lists `"discount": 0.5`.
- **`2027-01-12` (Gemini 4 cache-write `1.25×`):** Confirmed verbatim on `https://aistudio.google.com/docs/pricing` and `https://aistudio.google.com/docs/caching`: `"Starting January 12, 2027, cache writes on all Gemini 4 models cost 1.25x your service tier's base input rate."` OpenRouter `endpoints` currently report `input_cache_write: null` for `gemini-4-hydrogen` and `gemini-helium` — gateway pass-through after `2027-01-12` remains unverified.
- **OpenRouter schema drift (vs. `#1595` / `#1695`):** `overrides` remains nested under `pricing.overrides` (confirmed on `gpt-6.1-terra`, `gpt-6.2-sol`, `gpt-6-luna`, `gpt-6.3-astra`, and `claude-haiku-5.5` — notice Haiku's `min_prompt_tokens: 100,000` tier includes `input_cache_write_1h`). `max_prompt_length` continues returning `null` across all inspected endpoints (`context_length` remains authoritative: `1,050,000` OpenAI, `1,048,576` Google/Mistral/Moonshot, `1,000,000` Anthropic). `latency_last_30m` and `throughput_last_30m` API fields returned `null` for all endpoints; page-level HTML stats were read directly from `openrouter.ai/<slug>` (recorded in `openrouter_pages_perf.json`). `web_search` is listed as `$0.01` on OpenAI/Anthropic and `$0.014` on Google AI Studio (absent on `mistral/zdr`, still disabled via `plugins: [{"id":"web","enabled":false}]`).
- **Passive `#1367` OpenAI Flex check — NOT TRIGGERED:** Fetched `https://developers.openai.com/api/docs/guides/flex-processing` verbatim (`2026-12-29`): `"Flex is unavailable on GPT-6.2 Astra and GPT-6.2 Sol, and we won't be adding it to future models. We'll share the retirement date and migration guidance here once the date is confirmed."` OpenRouter `openai/gpt-6.1-terra` still lists `openai/flex` (`status: 0`, `uptime_last_30m: 100`, `$0.50/$2.50/r:$0.025/w:$0.625`, `>=272k` `$1.00/$3.75/r:$0.05/w:$1.25`). `#1367` stays parked until a retirement date, material degradation, or Curator model transition occurs.

## Proposed Milestone 14 challenger trial scope (NOT authorized here)

If the owner wishes to test a faster, cheaper player route in Milestone 14 while keeping Curator fixed on `openai/gpt-6.1-terra` Flex (avoiding `#1367`):

1. **Step 1 (`$0`, code):** Add explicit `C-SPEND` frozen price-table + `prompt_bound` + `plugins: [{"id":"web","enabled":false}]` coverage in `tools/curator_host/providers.py` for the selected challenger (recommended primary: `mistralai/mistral-5-flash` pinned to `mistral/zdr`, regular-rate hold ceiling **`$0.23003`**; fallback alternate: `openai/gpt-6-luna` pinned to `azure`, hold ceiling **`$0.27479`**, or `anthropic/claude-haiku-5.5` pinned to `anthropic`, hold ceiling **`$1.04096`**).
2. **Step 2 (`<= $1` pre-merge eligibility probe, separate approval):** Verify lossless `data:image/webp;base64,...`, `59`-image context acceptance, multi-turn tool continuation, reasoning-effort mapping, and prompt-cache behavior with retained `#1695` frames and `docs/player-guide.md`.
3. **Step 3 (matched 1-to-3 sitting comparison budget, separate approval):** Fixed Curator (`gpt-6.1-terra` Flex, `~$0.80–$1.00/sitting`), paired `#1695`-style Shelter starts:
   - `mistral/zdr` player budget: **`~$0.75–$1.00/sitting` regular (`~$2.30–$3.00` for 3 sittings)** + `~$2.50` Curator + `u = 2` reserve ⇒ **`~$12`–`$15` finite envelope** (compare median latency vs. `4.3–4.8 s`, cost/decision vs. `$0.0053`, and `E1` cross-Resume survival/play quality).

## Evidence and limits

Sealed pack: `route-refresh-1709` in [the evidence index](../../data/evidence/index.json) (`endpoints_sanitized.json`, `extra_endpoints.json`, `models_filtered.json`, `openrouter_pages_perf.json`, `route_refresh_summary.json`; zero keys, account IDs, or workspace billing details retained). Primary docs fetched directly on `2026-12-29` (HTTP 200): OpenAI Flex guide & Terra/Luna cards, Google AI Studio pricing & caching, Mistral 5 Flash model & vision docs, and OpenRouter `/api/v1/models`, `/endpoints`, model HTML pages, and multimodal overview. `data/curator/openrouter-prices-2026-11-08.json` remains unchanged (Terra rates match verbatim). API spend: **`$0`**.
