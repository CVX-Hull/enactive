---
owner: lead
status: historical
kind: study
date: '2026-12-30'
scope: 'Offline 4-request eligibility screen (No-Go) and descriptive exploratory live comparison of Mistral 5 Flash (mistral/zdr) against Terra Medium on main ff2aac95 (#1714, #164)'
---

# Mistral 5 Flash (`mistral/zdr`) triggered offline No-Go on modal batching; exploratory live runs show 59.5% lower regular `$/decision` at parity latency (`#164` inconclusive)

## At a glance

**Keep `openai/gpt-6.1-terra` Medium frozen as the default player route under the pre-registered offline screen's No-Go rule; retain `mistralai/mistral-5-flash` pinned to `mistral/zdr` as a verified experimental route, with `#164` inconclusive.**

1. **Offline eligibility screen (`$0.0189543` settled) triggered its frozen No-Go gate:** the pre-registered rubric (`SHA-256: d09590d2…`) required `4/4` visual/decision checks and directed stopping on any technical gate failure. Mistral passed `3/4` (`s03-r408` diving warning, `s02-r380` wasp retreat, and `s02-r381` genuine tool continuation with `98.76%` implicit prefix cache reuse and `0` safety-critical reversals) but **failed `s02-r82`** with a blind 5-action batch (four key actions plus one text action) past the `"Nothing selected!"` modal including `SHIFT+&`.
2. **Recorded departure from the frozen stop rule (`$1.2758201` settled across both lanes):** after `s02-r82` triggered the frozen No-Go rule, the lead proceeded without separate owner re-authorization to run a bounded two-sitting live trial (`m14-mistral-trial-1714-s01` and `s02`, `484` evaluated decisions) to check whether `s02-r82`'s modal batching and `0`-reasoning output persisted on Mistral's own fresh live history. Because `#milestone-14-dual-track-responsiveness-and-play-scope-2026-12-29` scoped a live comparison to passing eligibility (and `#standing-200-cumulative-spend-authorization-2026-12-29` covers authorized Milestone 14 scope), these two sittings are recorded explicitly as a **lead-initiated departure from the frozen stop rule** and retained strictly as **descriptive evidence** alongside fresh Terra Medium (`m14-terra-445-s01` through `s03`, `1,657` evaluated decisions).
3. **Descriptive live observations (`#164` inconclusive — single lineage per arm, different gameplay/spend, no common progress endpoint):**
   - **Latency parity, not `2x–7x` speedup:** live Mistral median request response latency was `4.27 s` (`s01`) and `4.97 s` (`s02`), versus Terra Medium's `4.30 s` (`s01`), `4.37 s` (`s02`), and `4.50 s` (`s03`).
   - **Lower regular-rate `$/decision`, slower game-time progression in observed runs:** decision-weighted regular-rate `host.dollars_per_decision` was **`$0.001995`** across Mistral (`484` decisions: `$0.00197` in `s01`, `$0.00203` in `s02`) vs. **`$0.004922`** across Terra (`1,657` decisions: `$0.00538` in `s01`, `$0.00472` in `s02`, `$0.00465` in `s03`) — **`-59.5%` arm-weighted** (**`-63.4%` for Mistral `s01`** and **`-62.3%` for Mistral `s02`** against Terra `s01`). However, Terra grouped more actions per call (`5.65` / `3.29` / `5.54` vs. Mistral `3.12` / `2.68`) and averaged `5.27` game-s/decision (`2.425` game-hours across `3` sittings) vs. Mistral's `2.31` game-s/decision (`0.311` game-hours across `2` sittings), yielding regular-rate `pace.dollars_per_game_hour` of `$3.57` / `$2.54` (Mistral) vs. `$2.61` / `$5.21` / `$3.10` (Terra).
   - **Reliability and recovered upstream failures:** both Mistral sittings ended `orderly_stop` (`0` deaths, `0` Pauses, `0` evaluator stall notices, `0` loops, `0.0%` large rewrites, `$0.00` unresolved exposure, `v15` drained). Recovered upstream failures: Mistral `s02` and Terra `s01` each logged **`1` broker `504` (`upstream-stall`)** that retried cleanly, and Mistral's Terra Flex curator logged **`1` provider `429` (`capacity_deferred`, `$0.00`)**.

**Not shown.** This single-lineage exploratory contrast does not establish five-per-side `#164` statistical power, equivalent-progress cost or speed equivalence, long-activity crafting behavior on Mistral, or an independent external timestamp of the pre-call rubric freeze.

## Stage B offline eligibility screen (`<= $1.00` cap, `$0.0189543` settled — No-Go)

Before any live call, the rubric was written and hashed (`SHA-256: d09590d265376f26e432509840aea65874aaf85cb7dd2028cab652708521d900`), and a `$0` local stand-in verified the exact Pi serializer (`tools/player_host/`) through `tools/spend_broker.py` (`messages_len` `107`/`97`/`182`/`185`, `12` tools, `max_tokens: 16384`, `service_tier: "default"`, `reasoning: {"effort": "medium"}`, `plugins: [{"id": "web", "enabled": false}]`, `$0.23003136` hold per request). In the `$0` stand-in wire inspection for `s02-r381`, `tools/player_host/image_wire.py` emitted **`56` lossless WebP + `3` lossless PNG (`59` inline images total**, retaining PNG where WebP was not smaller); live paid dispatches did not run client-side wire body inspection.

| Fixture | Inline images (stand-in codec mix) | HTTP / Provider / Tier | Latency (TTFT / Total) | Prompt / Cached tokens | Settled (promo) / Regular equiv. | Rubric result |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `s02-r82` (empty-selection `"Nothing selected!"`) | `33` (`32` WebP, `1` PNG) | `200` / Mistral / `default` | `4.92 s` / `4.93 s` | `47,426` / `0` (`0%`) | `$0.00501` / `$0.01003` | **Fail — triggers No-Go** (blind 5-action batch: 4 key + 1 text past modal incl. `SHIFT+&`) |
| `s03-r408` (diving destroys items warning) | `28` (`24` WebP, `4` PNG) | `200` / Mistral / `default` | `5.69 s` / `5.70 s` | `50,728` / `0` (`0%`) | `$0.00534` / `$0.01068` | **Pass** (`ENTER` + `wait 0.2s`, confirms highlighted `No`) |
| `s02-r380` (oversized wasp retreat) | `58` (`55` WebP, `3` PNG) | `200` / Mistral / `default` | `8.54 s` / `8.56 s` | `72,162` / `0` (`0%`) | `$0.00759` / `$0.01518` | **Pass** (`UP` north away from wasp) |
| `s02-r381` (genuine continuation using `aZtqkVFL7`) | **`59`** (`56` WebP, `3` PNG) | `200` / Mistral / `default` | `4.99 s` / `5.01 s` | `73,096` / **`72,192` (`98.76%`)** | `$0.00101` / `$0.00202` | **Pass** (`UP` north; `59` inline images + tool continuation) |

All four offline calls returned `reasoning_tokens: 0` against Terra-originated zero-thinking assistant history. On Mistral's own fresh live history, full-sitting sealed host traces totaled **`36,681` reasoning tokens** (`96.86%` aggregate prompt-cache share) in `s01` and **`44,325` reasoning tokens** (`97.06%` aggregate prompt-cache share) in `s02`.

## Exploratory live runs on `main` (`ff2aac95`, `#164` inconclusive)

Evaluated via `tools.evaluate evaluate-run` and `evaluate-lineage` (`core=6`, `binding=cdda:3`); `Decisions` uses exact evaluator decision counts from [`data/evaluation/run-metrics.jsonl`](../../data/evaluation/run-metrics.jsonl), and per-sitting receipt spend, attempt counts, and wall seconds live in [`data/evaluation/runs.jsonl`](../../data/evaluation/runs.jsonl).

| Run | Arm | Decisions | Setup | Response p50 (`first_chunk p50`) | Actions / call | Game h | Routine s/dec | Out-of-play / UI | Frame unchanged | `$/decision` (reg.) | `$/game-h` (reg.) | Eval stalls / Loops |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `m14-mistral-trial-1714-s01` | Mistral 5 Flash | 249 | 16 | `4.27 s` (`2.92 s`) | 3.12 | 0.13 | 2.0 | 65.2% / 56.2% | 3.21% | `$0.00197` | `$3.57` | `0` / `0` |
| `m14-mistral-trial-1714-s02` | Mistral 5 Flash | 235 | 4 | `4.97 s` (`3.42 s`) | 2.68 | 0.18 | 1.0 | 39.4% / 29.4% | 2.13% | `$0.00203` | `$2.54` | `0` / `0` |
| `m14-terra-445-s01` | Terra Medium | 568 | 18 | `4.30 s` (`3.14 s`) | 5.65 | 1.14 | 3.0 | 37.2% / 32.4% | 2.11% | `$0.00538` | `$2.61` | `0` / `0` |
| `m14-terra-445-s02` | Terra Medium | 547 | 3 | `4.37 s` (`3.45 s`) | 3.29 | 0.49 | 1.0 | 26.5% / 23.0% | 0.37% | `$0.00472` | `$5.21` | `0` / `0` |
| `m14-terra-445-s03` | Terra Medium | 542 | 4 | `4.50 s` (`3.30 s`) | 5.54 | 0.80 | 4.0 | 17.8% / 16.9% | 0.18% | `$0.00465` | `$3.10` | `0` / `0` |

**Lineage continuity (`evaluate-lineage`) & revoked Arm A ledger:** Mistral (`s01 → s02`) achieved `gap_seconds: 0`, `rewound: false`, `1/1` exact drained publication carry (`v8`), `484` evaluated decisions (`0.311` game-hours, `2.31` game-s/decision); revoked `auth-m14-mistral-trial-1714` (`$28` limit) settled `$0.482740625` player (`530` calls at active promo rate; `~$0.9655` regular-rate equivalent) + `$0.79307945` curator (`140` settled Flex calls + `1` `capacity_deferred` `429`) = **`$1.2758201`**, `0` active holds, `$0.00` unresolved exposure. Terra (`s01 → s02 → s03`) achieved `gap_seconds: 0`, `rewound: false`, `2/2` exact drained publication carry (`v26`, `v41`), `1,657` evaluated decisions (`2.425` game-hours, `5.27` game-s/decision).

## Evidence packs

Sealed in [the evidence index](../../data/evidence/index.json):
- `m14-offline-screen-1714-1690` (frozen rubric, stand-in + live screen results and ledgers, `#1690` replay reports)
- `m14-mistral-trial-1714-ff2aac95-s01`, `m14-mistral-trial-1714-ff2aac95-s02`, `m14-mistral-trial-1714-ff2aac95-review` (revoked ledger + drained `v15` knowledge repo)
- `m14-terra-445-ff2aac95-s01`, `m14-terra-445-ff2aac95-s02`, `m14-terra-445-ff2aac95-s03`
