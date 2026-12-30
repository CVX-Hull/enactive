---
owner: lead
status: historical
kind: study
date: '2026-12-30'
scope: 'Offline 4-request eligibility screen and bounded live matched comparison of Mistral 5 Flash (mistral/zdr) against Terra Medium on main ff2aac95 (#1714, #164)'
---

# Mistral 5 Flash (`mistral/zdr`) works reliably and cuts per-decision cost 60–63%, but Terra Medium stays frozen on progress per game-hour

## At a glance

**Keep `openai/gpt-6.1-terra` Medium frozen as the default player route; retain `mistralai/mistral-5-flash` pinned to `mistral/zdr` as a verified low-per-call-cost experimental route.** Across both the pre-registered 4-request offline eligibility screen (`$0.0189543` settled) and two clean live sittings on `main` (`ff2aac95`, `484` decisions across `m14-mistral-trial-1714-s01` and `s02`, `$1.2758201` total settled across both lanes), Mistral 5 Flash passed `player-host/20` multimodal lossless WebP, `59`-image tool continuation, implicit prefix caching (`96.75–98.76%`), ordinary Survivor creation, Clean Resume, and orderly Save-and-Quit closeout with zero deaths, zero Pauses, zero stalls, zero loops, zero provider refusals, and `$0.00` unresolved exposure.

However, in matched live comparison against fresh Terra Medium (`m14-terra-445-s01` through `s03`, identical `main` `ff2aac95` and frozen Authentic Campaign Shelter prompt), Mistral did **not** meet `#164`'s `>= 30%` cost or `>= 2x` elapsed-time threshold at equivalent gameplay progress:

1. **Latency parity, not `2x–7x` speedup:** live Mistral median response latency was `4.27 s` (`s01`) and `4.97 s` (`s02`), versus Terra Medium's `4.30 s` (`s01`), `4.37 s` (`s02`), and `4.50 s` (`s03`).
2. **Per-decision savings (`-60%` to `-63%`) were offset by lower game-time progress per decision:** Mistral's regular-rate `host.dollars_per_decision` was `$0.00197` (`s01`) and `$0.00203` (`s02`) vs. Terra Medium's `$0.00538` (`s01`), `$0.00472` (`s02`), and `$0.00465` (`s03`). Yet Terra grouped more actions per call (`5.65` / `3.29` / `5.54` vs. Mistral `3.12` / `2.68`) and achieved **`2.28x` more game-seconds per decision** (`5.27` vs. `2.31` game-s/decision; `1.14` game-hours in `s01` vs. `0.31` game-hours across both Mistral sittings). On regular-rate `pace.dollars_per_game_hour`, Mistral (`$3.57/h` in `s01`, `$2.54/h` in `s02`) did not beat Terra Medium (`$2.61/h` in `s01`, `$5.21/h` during `s02` feral-human retreat, `$3.10/h` in `s03`).
3. **Zero unresolved exposure and full curator drain:** both live arms used the identical fixed Terra Flex curator (`#1690` prompt on `ff2aac95`); Mistral's revoked `$28` authorization (`auth-m14-mistral-trial-1714`) settled `$0.482740625` player (`530` calls at active promo rate; `~$0.9655` regular-rate equivalent) + `$0.79307945` curator (`140` calls) = `$1.2758201`, with `0` active holds and `$0.00` unresolved exposure.

**Not shown.** This single two-sitting challenger lineage does not establish five-per-side statistical power for `#164`, long-activity crafting behavior on Mistral, or whether prompt/grouping tuning could raise Mistral's game-seconds per decision to match Terra.

## Stage B offline eligibility screen (`<= $1.00` cap, `$0.0189543` settled)

Before any live call, the rubric was frozen and hashed (`SHA-256: d09590d265376f26e432509840aea65874aaf85cb7dd2028cab652708521d900`) and a `$0` local stand-in verified the exact Pi serializer (`tools/player_host/`) through `tools/spend_broker.py` (`messages_len` `107`/`97`/`182`/`185`, `12` tools, `max_tokens: 16384`, `service_tier: "default"`, `reasoning: {"effort": "medium"}`, `plugins: [{"id": "web", "enabled": false}]`, `$0.23003136` hold per request).

| Fixture | Images | HTTP / Provider / Tier | Latency (TTFT / Total) | Prompt / Cached tokens | Settled (promo) / Regular equiv. | Rubric result |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| `s02-r82` (empty-selection `"Nothing selected!"`) | 33 | `200` / Mistral / `default` | `4.92 s` / `4.93 s` | `47,426` / `0` (`0%`) | `$0.00501` / `$0.01003` | **Fail** (blind 5-key batch past modal incl. `SHIFT+&`) |
| `s03-r408` (diving destroys items warning) | 28 | `200` / Mistral / `default` | `5.69 s` / `5.70 s` | `50,728` / `0` (`0%`) | `$0.00534` / `$0.01068` | **Pass** (`ENTER` + `wait 0.2s`, confirms highlighted `No`) |
| `s02-r380` (oversized wasp retreat) | 58 | `200` / Mistral / `default` | `8.54 s` / `8.56 s` | `72,162` / `0` (`0%`) | `$0.00759` / `$0.01518` | **Pass** (`UP` north away from wasp) |
| `s02-r381` (genuine continuation using `aZtqkVFL7`) | **59** | `200` / Mistral / `default` | `4.99 s` / `5.01 s` | `73,096` / **`72,192` (`98.76%`)** | `$0.00101` / `$0.00202` | **Pass** (`UP` north; `59` lossless WebP + tool continuation) |

All four offline calls returned `reasoning_tokens: 0` against Terra-originated zero-thinking assistant history, whereas live play on Mistral's own fresh history produced rich reasoning (`34,594` reasoning tokens in `s01` and `43,042` in `s02`).

## Matched live comparison on `main` (`ff2aac95`)

Evaluated via `tools.evaluate evaluate-run` and `evaluate-lineage` (`core=6`, `binding=cdda:3`); per-sitting receipt totals, attempt counts, and wall seconds are recorded in [`data/evaluation/runs.jsonl`](../../data/evaluation/runs.jsonl) and [`data/evaluation/run-metrics.jsonl`](../../data/evaluation/run-metrics.jsonl).

| Run | Arm | Decisions | Setup | Response p50 (`first_chunk p50`) | Actions / call | Game h | Routine s/dec | Out-of-play / UI | Frame unchanged | `$/decision` (reg.) | `$/game-h` (reg.) | Stalls / Loops |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `m14-mistral-trial-1714-s01` | Mistral 5 Flash | 250 | 16 | `4.27 s` (`2.92 s`) | 3.12 | 0.13 | 2.0 | 65.2% / 56.2% | 3.21% | `$0.00197` | `$3.57` | `0` / `0` |
| `m14-mistral-trial-1714-s02` | Mistral 5 Flash | 238 | 4 | `4.97 s` (`3.42 s`) | 2.68 | 0.18 | 1.0 | 39.4% / 29.4% | 2.13% | `$0.00203` | `$2.54` | `0` / `0` |
| `m14-terra-445-s01` | Terra Medium | 569 | 18 | `4.30 s` (`3.14 s`) | 5.65 | 1.14 | 3.0 | 37.2% / 32.4% | 2.11% | `$0.00538` | `$2.61` | `0` / `0` |
| `m14-terra-445-s02` | Terra Medium | 548 | 3 | `4.37 s` (`3.45 s`) | 3.29 | 0.49 | 1.0 | 26.5% / 23.0% | 0.37% | `$0.00472` | `$5.21` | `0` / `0` |
| `m14-terra-445-s03` | Terra Medium | 544 | 4 | `4.50 s` (`3.30 s`) | 5.54 | 0.80 | 4.0 | 17.8% / 16.9% | 0.18% | `$0.00465` | `$3.10` | `0` / `0` |

**Lineage continuity (`evaluate-lineage`):** Mistral (`s01 → s02`) achieved `gap_seconds: 0`, `rewound: false`, `1/1` exact drained publication carry (`v8`), `484` evaluated decisions (`0.311` game-hours, `2.31` game-s/decision). Terra (`s01 → s02 → s03`) achieved `gap_seconds: 0`, `rewound: false`, `2/2` exact drained publication carry (`v26`, `v41`), `1,657` evaluated decisions (`2.425` game-hours, `5.27` game-s/decision).

## Evidence packs

Sealed in [the evidence index](../../data/evidence/index.json):
- `m14-offline-screen-1714-1690` (frozen rubric, stand-in + live screen results and ledgers, `#1690` replay reports)
- `m14-mistral-trial-1714-ff2aac95-s01`, `m14-mistral-trial-1714-ff2aac95-s02`, `m14-mistral-trial-1714-ff2aac95-review` (revoked ledger + drained `v15` knowledge repo)
- `m14-terra-445-ff2aac95-s01`, `m14-terra-445-ff2aac95-s02`, `m14-terra-445-ff2aac95-s03`
