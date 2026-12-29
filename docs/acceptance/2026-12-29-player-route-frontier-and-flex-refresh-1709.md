---
owner: lead
status: historical
kind: study
date: '2026-12-29'
scope: '$0 read-only player-route frontier, pricing-date, C-SPEND hold-ceiling, and passive #1367 OpenAI Flex refresh (#1709, #164)'
---

# Hold `gpt-6.1-terra` frozen pending eligibility: Mistral 5 Flash (`mistral/zdr`) is the first challenger to qualify; `#1367` stays parked

## At a glance

**Verdict: Hold `openai/gpt-6.1-terra` Medium frozen as default; identify `mistralai/mistral-5-flash` pinned to `mistral/zdr` as the first candidate to qualify in a separately authorized eligibility check.** Following [`#1705`'s `No-Go`](2026-12-29-ui-round-trips-and-stalled-hunt-wait-1705.md) on behavioral wait reduction (`0%` removable input requests; `0.55%` of fetch wall in exact payload repeats), provider waiting (`89.34%` of [`#1695`](2026-12-29-sequential-shelter-life1-1695.md) receipt wall; `4.3–4.8 s` sitting medians) dominates responsiveness. Refreshing [`#1456`](2026-12-18-post-1424-milestone-frontier-recheck-1456.md) (`2026-12-18`) against live public and authenticated OpenRouter metadata on `2026-12-29T22:58:53Z` (`491` public models; `$0` API spend, zero completions/probes, zero key/account edits) yields three findings:

1. **No non-Terra candidate meets `player-host/20` + `C-SPEND` eligibility yet, so Terra stays frozen.** `tools/curator_host/providers.py:182` (`campaign_openrouter`) returns the generic `OPENROUTER` provider for non-Terra models (no `prompt_bound`, empty `fixed_fields`), Mistral's endpoint advertises `max_tokens` rather than `max_completion_tokens`, and WebP / `59`-image / tool continuation / prompt-cache behavior are untested. Once qualified, `mistralai/mistral-5-flash` (`mistral/zdr`) clears both bars plausibly: **`$2.81`** (`-67.8%`) regular / **`$1.41`** (`-83.9%`) promo on the `#1695` token mix with cache misses billed at input rate (`$18.45` at `0%` cache hit), a proposed full-context `Price.reservation(1_048_576, 16_384)` hold of **`$0.23003`** regular (`-91.6%` vs. Terra's `$2.74788`), and **`0.64 s` / `147 tok/s` / `100.00%` uptime** on OpenRouter's HTML table (vs. `1.60–1.73 s` / `64–82 tok/s` on Terra).
2. **Gemini routes are priced out by January dates:** `google/gemini-3.8-flash` doubles on **`2027-01-01`** (`$9.23` → **`$18.46`**, `+111.4%` with misses at base input; `$18.68` / hold `$1.78313` if explicit `1.25×` write applies). Both `google/gemini-4-hydrogen` and newly listed `google/gemini-helium` (`2026-12-18`) bill `1.25×` cache writes from **`2027-01-12`** (`$12.12` at base-input misses → **`$13.10`**, `+50.0%` vs. Terra; Flex `$6.55`, `-25.0%`, misses `-30%`).
3. **Passive [`#1367`](https://github.com/CVX-Hull/enactive/issues/1367) OpenAI Flex check: not triggered.** OpenAI's Flex guide still gives no retirement date (`"we won't be adding it to future models"`), and `openai/gpt-6.1-terra` still lists `openai/flex` at half rates (`status: 0`, `uptime_last_30m: 100`). Any Curator model upgrade off Terra/Luna triggers `#1367`.

**Not shown.** OpenRouter's HTML table latency/throughput figures do **not** establish CDDA 50K-token multimodal latency, WebP decoding, `59`-image acceptance, multi-turn tool continuation, reasoning-effort mapping, or live cache-hit share. Authenticated Mistral responses omitted `mistral/contributor` (cause unverified by the snapshots). API spend: `$0`.

**Owner decision needed.** None to close `#1709`. Any `$0` `providers.py` coverage wiring, `<= $1` eligibility probe, or Milestone 14 matched challenger trial requires separate owner approval.

## Verified baseline (`#1695` player workload, `2026-12-29`)

Summed from sealed `sequential-shelter-1695-31cbfa68-s0{1,2,3}` `actors/actor-1/host.jsonl` (`1,831` usage-bearing responses out of `1,834` attempts: `2` TLS pre-dispatch releases on `s01` and `1` unreported HTTP `429` attempt on `s03 request-260`). Total prompt tokens = `87,166,364`.

| Sitting | Usage-bearing responses | Uncached input | Cache read | Cache write | Output | Reported USD | Prompts `>= 272k` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `s01` | `617` | `1,851` | `28,108,485` | `894,734` | `77,968` | `$2.9155` | `0` |
| `s02` | `589` | `1,767` | `27,947,773` | `911,824` | `82,066` | `$2.9493` | `0` |
| `s03` | `625` | `1,875` | `28,495,715` | `802,340` | `87,175` | `$2.8655` | `0` |
| **Total (`3` sittings)** | **`1,831`** | **`5,493`** | **`84,551,973`** (`97.00%`) | **`2,608,898`** (`2.99%`) | **`247,209`** | **`$8.7303`** | **`0`** |

Applying published `openai/gpt-6.1-terra` rates (`$1 / $5 / r:$0.05 / w:$1.25` per 1M) reproduces `$8.7303` to within `$0.0003`.

## Refreshed candidate table (`2026-12-29T22:58:53Z`, single tag per row)

**Note on cache misses:** when an endpoint omits an explicit `input_cache_write` rate (`—`), this table bills the `2,608,898` cache-write/miss tokens at the endpoint's **input** rate (correcting `route_refresh_summary.json` in the sealed pack, which set `w = 0` for missing write fields). Hold ceilings are proposed full-context `Price.reservation(context, 16_384)` calculations including declared `pricing.overrides` / `long_prompt` tiers. Among the **`27`** paired public-vs-authenticated `/endpoints` captures, `25/27` matched identically; both `mistralai/mistral-5-flash` and `mistralai/mistral-5-nano` omitted `mistral/contributor` in the authenticated response and returned only `mistral/zdr`.

| Model (`released`) | Single tag | `$/M` (`in / out / r / w`) | Proposed hold `16k` (`8k`) | `#1695` est. (`0%` hit) | OR HTML lat / tput / up30 | Key `player-host/20` / `C-SPEND` gaps |
| --- | --- | --- | ---: | ---: | --- | --- |
| `openai/gpt-6.1-terra` (baseline) | `openai` | `1 / 5 / 0.05 / 1.25` (`>=272k`: `2/7.5/0.1/2.5`) | **`$2.74788`** (`$2.68644`) | **`$8.73`** (`0.0%`; `$88.40`) | `1.73 s` / `64 tok/s` / `100%` | Current baseline; `providers.py` strict coverage active |
| `openai/gpt-6.2-sol` | `openai` | `2 / 10 / 0.10 / 2.50` (`>=272k`: `4/15/0.2/5`) | `$5.49576` (`$5.37288`) | `$17.46` (`+100.0%`; `$176.80`) | `1.07 s` / `59 tok/s` / `99.95%` | Stronger player; fails cost bar |
| `openai/gpt-6.2-sol` (`fast`) | `openai/fast` | `4 / 20 / 0.20 / 5.00` (`>=272k`: `8/30/0.4/10`) | `$10.99152` (`$10.74576`) | `$34.92` (`+300.0%`; `$353.61`) | — | `4×` Terra; fails cost bar |
| `openai/gpt-6.2-sol` (`ultrafast`) | `openai/ultrafast` | `6 / 30 / 0.30 / 7.50` (`>=272k`: `12/45/0.6/15`) | `$16.48728` (`$16.11864`) | `$52.38` (`+500.0%`; `$530.41`) | — | `6×` Terra; fails cost bar |
| `openai/gpt-6-luna` | `azure` | `0.10 / 0.50 / 0.01 / 0.125` (`>=272k`: `0.2/0.75/0.02/0.25`) | **`$0.27479`** (`$0.26864`) | **`$1.30`** (`-85.2%`; `$8.84`) | `1.69 s` / `69 tok/s` / `100%` | Same OpenAI schema; needs `providers.py` + competence trial |
| **`mistralai/mistral-5-flash`** (`2026-12-17`) | **`mistral/zdr`** (reg) | `0.21 / 0.60 / 0.025 / —` (`promo`: `0.105/0.30/0.0125`) | **`$0.23003`** (`$0.22512`) | **`$2.81`** (`-67.8%`; `$18.45`); promo **`$1.41`** (`-83.9%`) | **`0.64 s` / `147 tok/s` / `100%`** | `max_tokens` only; WebP/59-img/tools/cache untested; `providers.py` needed |
| `mistralai/mistral-5-nano` (`2026-12-17`) | `mistral/zdr` (reg) | `0.105 / 0.30 / 0.0125 / —` (`promo`: `0.0525/0.15/0.00625`) | `$0.11502` (`$0.11256`) | `$1.41` (`-83.9%`; `$9.23`); promo `$0.70` (`-91.9%`) | `0.61 s` / `217 tok/s` / `99.92%` | Same gaps as Flash; smaller tier |
| `anthropic/claude-haiku-5.5` | `anthropic` | `0.10 / 0.50 / 0.01 / 0.125` (`>=100k`: `0.5/2.5/0.05/0.625`, `1h:1.0`) | `$1.04096` (`$1.02048`) | `$1.30` (`-85.2%`, `<100k`; `$8.84`) | `0.85 s` / `151 tok/s` / `100%` | `5×` override at `100k`; `max_tokens` only; WebP/59-img/tools untested |
| `anthropic/claude-sonnet-5.6` (`2026-12-21`) | `anthropic` (`5m cw`) | `2 / 10 / 0.10 / 2.50` (`5m`; `1h cw: 4.00`) | `$2.66384` (`1h`: `$4.16384`) | `$17.46` (`+100.0%`; `1h`: `$21.37`) | `3.09 s` / `119 tok/s` / `100%` | Fails cost & latency bars |
| `google/gemini-3.8-flash` | `google-ai-studio` | `0.75/3.75/0.075` → `1.50/7.50/0.15` (`2027-01-01`) | `$1.69574` (`1.25×?`: `$1.78313`) | `$9.23`→**`$18.46`** (`+111.4%`; `1.25×?`: `$18.68`) | `2.01 s` / `83 tok/s` / `100%` | Doubles `2027-01-01`; ruled out |
| `google/gemini-4-hydrogen` | `google-ai-studio` | `1.50 / 7.50 / 0.075` (`2027-01-12` `1.25×`: `w: 1.875`) | `$2.08896` (`$2.02752`) | `$12.12`→**`$13.10`** (`+50.0%`; `$132.60`) | `2.26 s` / `169 tok/s` / `100%` | `1.25×` write fee rules out Standard; Flex `$6.55` (`-25.0%`) misses `-30%`; `max_c=65,536` |
| `google/gemini-helium` (`2026-12-18`) | `google-ai-studio` | `1.50 / 7.50 / 0.075` (`2027-01-12` `1.25×`: `w: 1.875`) | `$2.08896` (`$2.02752`) | `$12.12`→**`$13.10`** (`+50.0%`; `$132.60`) | `1.62 s` / `171 tok/s` / `99.94%` | Same post-Jan-12 cost vs. Terra; `max_c=65,536` |
| `moonshotai/kimi-k3.2-flash` (`2026-12-25`) | `moonshotai` | `0.30 / 1.20 / 0.006 / —` | `$0.33423` (`$0.32440`) | `$1.59` (`-81.8%`; `$26.45`) | `1.42 s` / `102 tok/s` / `100%` | Single endpoint, unverified ZDR/WebP/59-img |
| `deepseek/deepseek-v4.1-flash` | `fireworks` | `0.30 / 1.20 / 0.006 / —` | `$0.33423` (`$0.32440`) | `$1.59` (`-81.8%`; `$26.45`) | — | Unverified WebP/59-img/tools/cache |
| `deepseek/deepseek-v4.1-flash` | `deepinfra/fp8` | `0.14 / 0.42 / 0.0042 / —` | `$0.15368` (`$0.15024`) | `$0.82` (`-90.6%`; `$12.31`) | — | Quantized `fp8`; unverified WebP/59-img/tools/cache |
| `meta/muse-glimmer-1.5` (`2026-12-18`) | `deepinfra/fp4` | `0.30 / 1.20 / 0.04 / —` | `$0.33423` (`$0.32440`) | `$4.46` (`-48.9%`; `$26.45`) | `0.61 s` / `184 tok/s` / `99.97%` | Quantized `fp4`; unverified WebP/59-img/tools/ZDR |
| `meta/muse-ember-1.1` (`2026-12-08`) | `google-vertex/global` | `0.07 / 0.35 / 0.002 / —` | `$0.07913` (`$0.07627`) | `$0.44` (`-95.0%`; `$6.19`) | `1.42 s` / `329 tok/s` / `100%` | Ultra-light; unverified WebP/59-img/competence |
| `tencent/hy4.1-flash` (`2026-12-24`) | `tencent/fp8` | `0.035 / 0.1405 / 0.0015 / —` | `$0.03900` (`$0.03785`) | `$0.25` (`-97.1%`; `$3.09`) | `2.68 s` / `63 tok/s` / `100%` | Quantized `fp8`; slower latency; unverified WebP/59-img |
| `qwen/qwen4-35b-a3b` (`2026-12-04`) | `primeintellect/flex` | `0.03 / 0.18 / 0.0015 / —` | `$0.03441` (`$0.03293`) | `$0.25` (`-97.1%`; `$2.66`) | — | Flex quantized; unverified WebP/59-img/competence |

## Pricing-date status, OpenRouter schema drift, and `#1367` Flex check

- **`2026-12-31` (Mistral 5 Flash/Nano promo):** Live OpenRouter HTML (`2026-12-29`) displays `50% off` badges and API metadata sets `"discount": 0.5`. Primary Mistral docs (`docs.mistral.ai/models/mistral-5-flash`, regular `$0.21/$0.60`) and OpenRouter static HTML omitted an end date; primary-review web search located an OpenRouter Dec 24 announcement mirror listing `2026-12-31`. Budget all trials at **regular** rates.
- **`2027-01-01` (Gemini 3.8 Flash `2×`):** Confirmed verbatim on `https://aistudio.google.com/docs/pricing`: `"$0.75 through December 31, 2026. $1.50 starting January 1, 2027."` Live OpenRouter API metadata still lists `"discount": 0.5`.
- **`2027-01-12` (Gemini 4 cache-write `1.25×`):** Confirmed verbatim on `https://aistudio.google.com/docs/pricing` and `https://aistudio.google.com/docs/caching`: `"Starting January 12, 2027, cache writes on all Gemini 4 models cost 1.25x your service tier's base input rate."` OpenRouter `endpoints` currently report `input_cache_write: null` for `gemini-4-hydrogen` and `gemini-helium` — gateway pass-through after `2027-01-12` remains unverified.
- **OpenRouter schema drift (vs. `#1595` / `#1695`):** `overrides` remains nested under `pricing.overrides` (`gpt-6.1-terra`, `gpt-6.2-sol`, `gpt-6-luna`, `gpt-6.3-astra`, and `claude-haiku-5.5` — Haiku's `min_prompt_tokens: 100,000` tier includes `input_cache_write_1h`). `max_prompt_length` remains `null` across all inspected endpoints. `latency_last_30m` and `throughput_last_30m` API fields returned `null`; HTML table stats were read from `openrouter.ai/<slug>`. Note `max_completion_tokens` appears on `azure` (`terra`/`luna`), whereas `openai`, `mistral/zdr`, and `anthropic` advertise `max_tokens`.
- **Passive `#1367` OpenAI Flex check — NOT TRIGGERED:** Fetched `https://developers.openai.com/api/docs/guides/flex-processing` verbatim (`2026-12-29`): `"Flex is unavailable on GPT-6.2 Astra and GPT-6.2 Sol, and we won't be adding it to future models. We'll share the retirement date and migration guidance here once the date is confirmed."` OpenRouter `openai/gpt-6.1-terra` still lists `openai/flex` (`status: 0`, `uptime_last_30m: 100`, `$0.50/$2.50/r:$0.025/w:$0.625`, `>=272k` `$1.00/$3.75/r:$0.05/w:$1.25`). `#1367` stays parked.

## Qualification sequence before any Milestone 14 trial (NOT authorized here)

Keep Curator fixed on `openai/gpt-6.1-terra` Flex (`~$2.51` per 3 sittings on `#1695`, avoiding `#1367`):

1. **Step 1 (`$0`, code):** Add explicit `C-SPEND` frozen price-table, `prompt_bound`, `plugins: [{"id":"web","enabled":false}]`, and parameter-name (`max_tokens` vs. `max_completion_tokens`) verification in `tools/curator_host/providers.py` for `mistralai/mistral-5-flash` pinned to `mistral/zdr` (proposed hold **`$0.23003`** regular; alternate `openai/gpt-6-luna` `azure`, hold **`$0.27479`**, or `anthropic/claude-haiku-5.5` `anthropic`, hold **`$1.04096`**).
2. **Step 2 (`<= $1` eligibility probe, separate approval):** Verify lossless `data:image/webp;base64,...`, `59`-image context acceptance, multi-turn tool continuation, reasoning-effort mapping, and prompt-cache behavior using retained `#1695` frames and `docs/player-guide.md`.
3. **Step 3 (matched comparison, separate approval):** Specify control choice before opening any envelope (expected 3-sitting spend **before** active holds, unresolved exposure, or `$12` finish reserve):
   - **Fresh Terra + fresh Mistral pair:** `$8.73` (Terra player) + `$2.51` (Terra Flex Curator) + `$2.81` (Mistral regular player) + `$2.51` (Terra Flex Curator) = **`$16.55`** expected (requires a separate `u = 2` envelope sized to largest admission + reserve + potential unresolved hold exposure, e.g., `~$28–$35` if matching Terra's `$2.74788` hold rule).
   - **Historical `#1695` reference (descriptive only, not matched-day control):** `$2.81` (Mistral regular player) + `$2.51` (Terra Flex Curator) = **`$5.32`** expected before holds/reserve/exposure (requires e.g. `~$18–$20` envelope with `$12` finish reserve).

## Evidence and limits

Sealed pack: `route-refresh-1709` in [the evidence index](../../data/evidence/index.json) (`endpoints_sanitized.json`, `extra_endpoints.json`, `models_filtered.json`, `openrouter_pages_perf.json`, `route_refresh_summary.json`; zero keys, account IDs, or workspace billing details retained; note `route_refresh_summary.json` records `w = 0` for missing write fields, whereas the table above charges cache misses at input rate). Token totals were computed directly from sealed `sequential-shelter-1695-31cbfa68-s0{1,2,3}` `host.jsonl`. `data/curator/openrouter-prices-2026-11-08.json` remains unchanged. Primary review caught `5` findings on the initial draft (`REVISE` → all fixed here); full ledger row recorded in [`data/evaluation/coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl). API spend: **`$0`**.
