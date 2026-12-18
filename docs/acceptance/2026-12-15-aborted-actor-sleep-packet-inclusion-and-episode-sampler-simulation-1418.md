---
owner: lead
status: historical
kind: study
date: '2026-12-15'
scope: '$0.00 offline aborted-actor Board recovery audit (15 sealed sessions), Sleep packet-inclusion visibility, 4-arm episode-sampler simulation (4 lineages / 6,111 ops), H2-2026 9-paper review, and live Sleep No-Go (#1418)'
---

# Aborted-actor recovery, Sleep packet inclusion, and episode-sampler simulation (`#1418`)

## At a glance

- **Disposition — No-Go for live Sleep delivery; keep live Sleep OFF and default `sampler='stock'` bit-for-bit unchanged:**
  - **Aborted-actor continuity (`tools/endurance_eval.py`):** Attempt 3 (`a09e8060`) retains all **`71` normal successor recoveries across `296` normal carry opportunities** (`287` `context-cut` + `9` `session`), matching sealed `authentic-campaign-1385-r3-a09e8060-campaign/staging/endurance-eval.json` identically without synthesizing missing `final` snapshots into `state_snapshots`. One cryptographically verified aborted-actor transition in `s03` (`actor-1` -> `actor-2`, abort reason `request-timeout`) adds **`4` separately attributed `aborted_actor_carry_opportunities` (`p2`, `p3`, `p26`, `p28`) and `2` recoveries** (`p28` `plan_progressed` at `actor-2` line `46`, `p26` `resumed` at `actor-2` line `723`; arithmetic-only combined `73/300`). Across all `15` sealed `campaign-run/19` sessions (`19` indexed actors), `13` actors have `working-state-final.json` and `6` lack it (`4` verified same-session recoveries and `2` terminal without successor).
  - **Packed-packet inclusion visibility (`tools/endurance_eval.py`, `tools/curator_host/sleep.py`):** Joining `prior_eligible_sleep_ranges` to each segment's actual `packed_packet` shows **`1` eligible recurrence range (`1385 A3 S02 request-143 -> S03 request-54`, `stall-notice`) and `0` literal prior inclusions (`0/1`)** across all four compatible lineages (`prior_eligible_recurrences == 1`, `prior_packed_sleep_inclusions == 0`, `prior_unanchored_eligible_recurrences == 1`). Null identity and mismatched `(source_id, op_seq)` pairs never count as included.
  - **Episode-sampler simulation (`tools/curator_host/sleep_model.py`, `tools/curator_host/sleep.py`):** Across `6,111` closed operations (`6,091` grounded, `256 + 0` packed across `8` segments), the strictly game-neutral six-anchor `episode` comparator lifts unchanged-frame coverage from `4/112` (`stock`) to **`50/112`**, immediate changed next-step coverage from `3/87` to **`32/87`**, and complete windows (prior anchor + contiguous run + immediate changed successor) from `0/86` to **`32/86`** for `+1,926` reserved tokens (`0.0467%` -> `0.0472%` pooled RSI tax; peak session `0.2517% < 5%`), recovering both Attempt 3 stall windows (`S02 124–128` and `S03 41–45`, `0/5 -> 5/5`).
  - **Evidence ceiling prevents live Sleep activation:** Qualitative inspection of the recovered `S02 124–128` and `S03 41–45` packet text shows that mechanical receipts plus actor intent still carry no message text, interface state, or verified proof of causal outcome or transferable remedy. Live Sleep delivery stays OFF; `balanced` (`12` spread anchors) and `episode` (`6` spread anchors) remain offline `--shadow-replay` comparators only, while live Sleep CLI rejects `--sampler != 'stock'`.
- **Strictly `$0.00` spent, zero game launches, zero provider/model API calls, zero PNG visual reads:** Replayed offline from detached commit `e39784b318e239aa44cfbfe2af2855b7b6e42945`. To enforce zero image opens, the offline simulation validated stored SQLite metadata SHA-256 syntax and regular non-empty file presence (`os.lstat`) using the digests recorded by the sealed store (without re-hashing image bytes, distinct from live `shadow_replay` source-byte verification; all `4` Attempt 3 `stock` packets matched sealed staging byte-for-byte).

[Parent #1414](https://github.com/CVX-Hull/enactive/issues/1414) · [Measurement tools contract](../contracts/measurement-tools.md) · [Attempt 3 (`a09e8060`, `#1385`)](2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md) · [Endurance evaluator](../../tools/endurance_eval.py) · [Sleep shadow replay](https://github.com/CVX-Hull/enactive/blob/ff10d34d/tools/curator_host/sleep.py) · [Sleep packer](https://github.com/CVX-Hull/enactive/blob/ff10d34d/tools/curator_host/sleep_model.py)

## Aborted-actor recovery across a missing final Board

`tools/campaign_player.py:683–697,869–900` verifies the settled Board before handling failure, leaving `working-state-final.json` absent when an actor aborts. Previously `tools/endurance_eval.py` required `working-state-final.json` and `BoardLifecycle.start_actor` equality, dropping the verified actor boundary silently.

### S03 cryptographic evidence chain (`authentic-campaign-1385-r3-a09e8060-s03`)

All paths below are relative to `.runtime/evidence/authentic-campaign-1385-r3-a09e8060-s03/` (session `5bfd865381f44be69626ffbe6e9ba1b8`; one-based trace lines):

1. `receipt.json` binds `manifest_sha256`, `store_seal`, and `driver_ref.sha256` (`beb9586c72d9465f43df002b3b10cdabd08a7334c16e15ca5db8e6830436f1c3`), which matches `driver.json`. Its `actor_index_sha256` matches `actors.jsonl` (`82826a4d55de8247a9b500ad1ad0227c4973eb42f57ac0803a7307e73ee7c0c7`), binding `actor-1` to `actors/actor-1/driver-receipt.json` (`f62d7529599f26ef8d3b27cbffd13362e84ff3ec80e7fea1852a4687db30fe29`) and `actor-2` to `actors/actor-2/driver-receipt.json` (`9dd565c485cb297d070b49860e4485ea7c908cbfc916617c4111376208033d69`).
2. `actor-1` opens at `W45` (`actors/actor-1/board-tip.json`, `ordinal: 45`, state SHA-256 `e70ae9114f8b35d209fc5bcb0392181ec2349bfc8d3be17e7cb499e647fdb2dd`) and writes `95` verified `working-state-commit` entries spanning `W46–W140`. Its last `working-state-commit` at `actors/actor-1/host.jsonl:23441` (`request-1770`, cause `update_plan`) binds `working-state-commits/v140.json`. Line `23598` aborts `request-1782` for `request-timeout`; line `23599` emits `settled` with `ok: false`. No `actors/actor-1/working-state-final.json` exists.
3. `actors/actor-1/driver-receipt.json` matches the final `settled` event verbatim: `board_tip.ordinal == 140`, `commit_sha256 == fdd0da869962cff0dc8d405cd59ac270092c8ef75acf7536b78bde96f816564b`, compact `state_sha256 == a2156f17d3f7e3244f8611a9aaa5ba1a792ec4f15b83e860c343d505f40a6c20`, `cleanup` records `process_absent: true`, `group_absent: true`, and `signals: []`, and `recovery == {'reason': 'request-timeout', 'successor_index': 2}`.
4. `actors/actor-2/working-state.json` matches the `W140` state byte-for-byte (including `cut_count: 52`) and matches `actors/actor-2/frozen.json['files']['working-state.json']`. `working-state-commits/v141.json` (SHA-256 `9ae977e039d62eb066c92fcde5a030371548500bb29d6c2559a28d3c64330495`, `actor: 'actor-2'`, `parent_sha256 == W140`) is the successor's first edit at `actors/actor-2/host.jsonl:46` (`request-3`).
5. Separate attribution adds `4` items (`p2` parked, `p3` parked, `p26` parked, `p28` active) and `2` recoveries (`p28` `plan_progressed` at `actor-2` line `46` / `request-3`; `p26` `resumed` at `actor-2` line `723` / `request-54`), leaving all `296` normal carries (`287` `context-cut` + `9` `session`) and `71` normal recoveries untouched.

### Missing-final inventory across all `15` sealed `campaign-run/19` sessions

Across `15` `campaign-run/19` sessions (`19` indexed actors; `13` with finals, `6` without), every missing final has `settled.ok == false`:

| Session suffix | Actor | Abort reason | Verified tip | Successor / outcome |
| --- | --- | --- | --- | --- |
| `1385 r3 a09e8060 S03` | `actor-1` | `request-timeout` | `W140` | `actor-2` opens `W140`, commits `W141` (`4` carries, `2` recoveries) |
| `1304 r2 3983f527 S01` | `actor-1` | `provider-error` | `W5` | None (terminal, no successor) |
| `1304 r3 61f2aa9a S01` | `actor-1` | `upstream-stall` | `W6` | `actor-2` opens `W6`, no new commit |
| `1304 r3 61f2aa9a S01` | `actor-2` | `rate-breaker-open` | `W6` | None (terminal, no successor) |
| `1304 r4 aa0683c3 S01` | `actor-1` | `provider-error` | `W16` | `actor-2` opens `W16`, commits `W17` |
| `1304 r4 aa0683c3 S03` | `actor-1` | `provider-error` | `W210` | `actor-2` opens `W210`, commits `W211` |

Historical `/3` and `/4` working-state sessions received structural/digest verification only and never enter Attempt 3 counts. Recursive inventory also catalogued `248` earlier manifests (including `10` explicit `campaign-run/18` seals across `#1170` and `#1267`).

## Packed-packet inclusion vs. prior-range eligibility

`tools/endurance_eval.py::_recurrence` previously reported `prior_eligible_sleep_ranges` by checking only whether a prior segment existed and had `prompt_fits == True` (`op_seq` bounds were vacuous when `prior_evidence['op_seq']` was null). Joining each eligible range to the actual packed request (`observations`, `context`, and `nearby_operations`) across the `15` `campaign-run/19` sessions yields:

### Discovery and exclusions (`15` sealed `campaign-run/19` sessions)

- **Included in 4-arm Sleep sampling (`7` sessions / `4` lineages):** `1385` A1 (`7b12c3b3-s01`), `1385` A2 (`64907c94-s01`, `s02`), `1385` A3 (`a09e8060-s01`, `s02`, `s03`), and `1339` A3 (`c1fc460a-s01`; direct shadow replay accepts `player-host/19`, while `endurance_eval` uses archived Wake counts for `player-working-state/4`).
- **Historical recurrence only (`5` archived sessions):** `1304` r4 (`aa0683c3-s01..s03`, host `17`), `1339` A1 (`9264cf7f-s01`, host `18`), and `1339` A2 (`691b9020-s01`, host `18`).
- **Excluded (`3` unregistered host-17 sessions):** `1304` r1–r3 (`20ab673f-s01`, `3983f527-s01`, `61f2aa9a-s01`).

### Recurrence packets vs. actual packed inclusions

| Lineage | Prior -> target | `prior_eligible_sleep_ranges` | Literal prior in observations / context / nearby |
| --- | --- | --- | --- |
| `1385 A2` | `S01 1056 -> S02 176` | `[]` | No / No / No (both terminal unknown deliveries beyond sealed frontier) |
| `1385 A3` | `S01 432 -> S02 466` | `[]` | No / No / No (both terminal unknown deliveries beyond sealed frontier) |
| `1385 A3` | `S02 466 -> S03 2203` | `[]` | No / No / No (same exclusion) |
| `1385 A3` | `S02 request-143 line 1870 -> S03 request-54 line 705` | `fd32abc1d9524a57b3152226e8513da9`, `actor-1`, `[1, 465]` | No / No / No in every arm (`stall-notice` carries `source_id: null`, `op_seq: null`) |

`1385 A1` and `1339 A3` had `0` recurrence packets; historical `1304 r4` had `2` additional terminal-only pairs (`790 -> 812`, `812 -> 4277`) with empty ranges, and `1339` host-18 lineages had `0` recurrence packets. While literal `stall-notice` inclusion is `0/1` across all arms because the trace event has null identity, the surrounding stall windows diverge sharply:

| Diagnostic window (inclusive) | `stock` `op_seq` packed | `balanced` / `episode` / `trace` packed | Complete core (`5/5`) |
| --- | --- | --- | --- |
| `1385 A3 S02 actor-1`, `117–131` (prior) | `117, 131` | `117, 124–128` | `0/5 -> 5/5` |
| `1385 A3 S03 actor-1`, `1–49` (target, retrospective) | `1, 49` | `1, 41–45` | `0/5 -> 5/5` |

## 4-Arm offline sampler comparison (`6,111` closed ops, `8` segments)

Each arm packs `<= 32` slots per segment under the shared `< 5%` Wake RSI allowance `floor((W - 1) / 20)` with `offline-replay` settings. `G + C` denotes citable grounded observations plus context-only entries; coverage divides their union by all closed operations. Next Δ counts changed captures (`frame_changed == True`) immediately after an unchanged or adverse operation; Complete counts windows containing the preceding anchor, entire contiguous run, and immediate changed successor (among windows with all boundary anchors available).

In addition to `stock`, `balanced` (`12` spread anchors), and `episode` (`6` spread anchors), Pilot 3A evaluated a fourth offline-only comparator `trace` (`6` anchors plus up to `4` ops bracketing unanchored host `tool-refused` events). `trace` was **not** promoted into `sleep_model.py`: across the pooled corpus, `trace` sacrificed `4` complete windows versus `episode` (`-2` in `1385 A3 S03 actor-2` across two refusal brackets, `-1` in `1385 A2 S01`, and `-1` in `1385 A3 S02`). For example, in `S03 actor-2` around `line 9538`, bracketing `2148–2151` around an unanchored refusal between `2149` and `2150` packed intents concerning food, drink, and practice without recording the plan rejection.

**Reproduction commands:** `.venv/bin/python -m tools.endurance_eval .runtime/evidence/authentic-campaign-1385-r3-a09e8060-s0{1,2,3}` reproduces the Attempt 3 normal (`296`/`71`), aborted-actor (`4`/`2`), and recurrence inclusion (`1`/`0`/`1`) counts; `for s in stock balanced episode; do .venv/bin/python -m tools.curator_host.sleep --shadow-replay --run <SESSION> --model offline-replay --sampler "$s"; done` reproduces all `24/24` `stock`, `balanced`, and `episode` packets and token bounds against sealed `.runtime/evidence/` sessions (the unpromoted `trace` comparator and pooled 4-arm recount are retained in the lead's offline pilot scratch scripts rather than tracked live tooling).

### Pooled and per-lineage comparison

| Scope | Sampler | Closed ops | Grounded | Packed G + C | Coverage | Unchanged | Next Δ | Complete | Adverse | Bound | RSI % |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Pooled | `stock` | 6,111 | 6,091 | 256 + 0 | 4.19% | 4/112 | 3/87 | 0/86 | 0/0 | 153,546 | 0.0467 |
| Pooled | `balanced` | 6,111 | 6,091 | 256 + 0 | 4.19% | 44/112 | 29/87 | 27/86 | 0/0 | 154,574 | 0.0470 |
| Pooled | `episode` | 6,111 | 6,091 | 256 + 0 | 4.19% | 50/112 | 32/87 | 32/86 | 0/0 | 155,472 | 0.0472 |
| Pooled | `trace` | 6,111 | 6,091 | 256 + 0 | 4.19% | 46/112 | 29/87 | 28/86 | 0/0 | 155,003 | 0.0471 |
| `1385 A1` | `stock` | 1,094 | 1,093 | 32 + 0 | 2.93% | 0/3 | 0/3 | 0/3 | 0/0 | 18,204 | 0.0415 |
| `1385 A1` | `balanced` | 1,094 | 1,093 | 32 + 0 | 2.93% | 3/3 | 3/3 | 3/3 | 0/0 | 18,269 | 0.0416 |
| `1385 A1` | `episode` | 1,094 | 1,093 | 32 + 0 | 2.93% | 3/3 | 3/3 | 3/3 | 0/0 | 18,269 | 0.0416 |
| `1385 A1` | `trace` | 1,094 | 1,093 | 32 + 0 | 2.93% | 3/3 | 3/3 | 3/3 | 0/0 | 18,269 | 0.0416 |
| `1385 A2` | `stock` | 1,230 | 1,222 | 64 + 0 | 5.20% | 2/27 | 0/21 | 0/20 | 0/0 | 38,477 | 0.0635 |
| `1385 A2` | `balanced` | 1,230 | 1,222 | 64 + 0 | 5.20% | 8/27 | 5/21 | 5/20 | 0/0 | 38,486 | 0.0635 |
| `1385 A2` | `episode` | 1,230 | 1,222 | 64 + 0 | 5.20% | 9/27 | 6/21 | 6/20 | 0/0 | 38,915 | 0.0642 |
| `1385 A2` | `trace` | 1,230 | 1,222 | 64 + 0 | 5.20% | 8/27 | 5/21 | 5/20 | 0/0 | 38,819 | 0.0640 |
| `1385 A3` | `stock` | 3,098 | 3,088 | 128 + 0 | 4.13% | 2/75 | 3/58 | 0/58 | 0/0 | 77,989 | 0.0394 |
| `1385 A3` | `balanced` | 3,098 | 3,088 | 128 + 0 | 4.13% | 27/75 | 17/58 | 15/58 | 0/0 | 78,910 | 0.0399 |
| `1385 A3` | `episode` | 3,098 | 3,088 | 128 + 0 | 4.13% | 31/75 | 18/58 | 18/58 | 0/0 | 79,219 | 0.0401 |
| `1385 A3` | `trace` | 3,098 | 3,088 | 128 + 0 | 4.13% | 28/75 | 16/58 | 15/58 | 0/0 | 78,846 | 0.0399 |
| `1339 A3` | `stock` | 689 | 688 | 32 + 0 | 4.64% | 0/7 | 0/5 | 0/5 | 0/0 | 18,876 | 0.0701 |
| `1339 A3` | `balanced` | 689 | 688 | 32 + 0 | 4.64% | 6/7 | 4/5 | 4/5 | 0/0 | 18,909 | 0.0702 |
| `1339 A3` | `episode` | 689 | 688 | 32 + 0 | 4.64% | 7/7 | 5/5 | 5/5 | 0/0 | 19,069 | 0.0708 |
| `1339 A3` | `trace` | 689 | 688 | 32 + 0 | 4.64% | 7/7 | 5/5 | 5/5 | 0/0 | 19,069 | 0.0708 |

### Session Wake totals and RSI tax ceilings

| Session | Recorded Wake | Usage complete | Shared ceiling | `stock` | `balanced` | `episode` | `trace` | Unknown tail `op_seq` |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `1385 A1 S01` | 43,878,893 | True | 2,193,944 | 18,204 (0.0415%) | 18,269 (0.0416%) | 18,269 (0.0416%) | 18,269 (0.0416%) | `1095` |
| `1385 A2 S01` | 53,254,493 | False | 2,662,724 | 19,928 (0.0374%) | 19,994 (0.0375%) | 20,423 (0.0383%) | 20,327 (0.0382%) | `1056` |
| `1385 A2 S02` | 7,369,103 | True | 368,455 | 18,549 (0.2517%) | 18,492 (0.2509%) | 18,492 (0.2509%) | 18,492 (0.2509%) | `176` |
| `1385 A3 S01` | 26,060,914 | True | 1,303,045 | 19,893 (0.0763%) | 19,418 (0.0745%) | 19,418 (0.0745%) | 19,401 (0.0744%) | `432` |
| `1385 A3 S02` | 27,810,039 | True | 1,390,501 | 18,585 (0.0668%) | 19,201 (0.0690%) | 19,336 (0.0695%) | 19,535 (0.0702%) | `466` |
| `1385 A3 S03` | 143,839,886 | False | 7,191,994 | 39,511 (0.0275%) | 40,291 (0.0280%) | 40,465 (0.0281%) | 39,910 (0.0277%) | `2203` |
| `1339 A3 S01` | 26,922,567 | True | 1,346,128 | 18,876 (0.0701%) | 18,909 (0.0702%) | 19,069 (0.0708%) | 19,069 (0.0708%) | `690` |

### Per-segment detail (`8` segments across `4` lineages)

| Segment | Sampler | Closed ops | Grounded | Packed G + C | Coverage | Unchanged | Next Δ | Complete | Adverse | Bound | RSI % |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `1385 A1 S01 actor-1 1–1094` | `stock` | 1,094 | 1,093 | 32 + 0 | 2.93% | 0/3 | 0/3 | 0/3 | 0/0 | 18,204 | 0.0415 |
| `1385 A1 S01 actor-1 1–1094` | `balanced` | 1,094 | 1,093 | 32 + 0 | 2.93% | 3/3 | 3/3 | 3/3 | 0/0 | 18,269 | 0.0416 |
| `1385 A1 S01 actor-1 1–1094` | `episode` | 1,094 | 1,093 | 32 + 0 | 2.93% | 3/3 | 3/3 | 3/3 | 0/0 | 18,269 | 0.0416 |
| `1385 A1 S01 actor-1 1–1094` | `trace` | 1,094 | 1,093 | 32 + 0 | 2.93% | 3/3 | 3/3 | 3/3 | 0/0 | 18,269 | 0.0416 |
| `1385 A2 S01 actor-1 1–1055` | `stock` | 1,055 | 1,049 | 32 + 0 | 3.03% | 2/26 | 0/20 | 0/19 | 0/0 | 19,928 | 0.0374 |
| `1385 A2 S01 actor-1 1–1055` | `balanced` | 1,055 | 1,049 | 32 + 0 | 3.03% | 7/26 | 4/20 | 4/19 | 0/0 | 19,994 | 0.0375 |
| `1385 A2 S01 actor-1 1–1055` | `episode` | 1,055 | 1,049 | 32 + 0 | 3.03% | 8/26 | 5/20 | 5/19 | 0/0 | 20,423 | 0.0383 |
| `1385 A2 S01 actor-1 1–1055` | `trace` | 1,055 | 1,049 | 32 + 0 | 3.03% | 7/26 | 4/20 | 4/19 | 0/0 | 20,327 | 0.0382 |
| `1385 A2 S02 actor-1 1–175` | `stock` | 175 | 173 | 32 + 0 | 18.29% | 0/1 | 0/1 | 0/1 | 0/0 | 18,549 | 0.2517 |
| `1385 A2 S02 actor-1 1–175` | `balanced` | 175 | 173 | 32 + 0 | 18.29% | 1/1 | 1/1 | 1/1 | 0/0 | 18,492 | 0.2509 |
| `1385 A2 S02 actor-1 1–175` | `episode` | 175 | 173 | 32 + 0 | 18.29% | 1/1 | 1/1 | 1/1 | 0/0 | 18,492 | 0.2509 |
| `1385 A2 S02 actor-1 1–175` | `trace` | 175 | 173 | 32 + 0 | 18.29% | 1/1 | 1/1 | 1/1 | 0/0 | 18,492 | 0.2509 |
| `1385 A3 S01 actor-1 1–431` | `stock` | 431 | 429 | 32 + 0 | 7.42% | 0/3 | 1/3 | 0/3 | 0/0 | 19,893 | 0.0763 |
| `1385 A3 S01 actor-1 1–431` | `balanced` | 431 | 429 | 32 + 0 | 7.42% | 3/3 | 3/3 | 3/3 | 0/0 | 19,418 | 0.0745 |
| `1385 A3 S01 actor-1 1–431` | `episode` | 431 | 429 | 32 + 0 | 7.42% | 3/3 | 3/3 | 3/3 | 0/0 | 19,418 | 0.0745 |
| `1385 A3 S01 actor-1 1–431` | `trace` | 431 | 429 | 32 + 0 | 7.42% | 3/3 | 3/3 | 3/3 | 0/0 | 19,401 | 0.0744 |
| `1385 A3 S02 actor-1 1–465` | `stock` | 465 | 465 | 32 + 0 | 6.88% | 1/16 | 1/11 | 0/11 | 0/0 | 18,585 | 0.0668 |
| `1385 A3 S02 actor-1 1–465` | `balanced` | 465 | 465 | 32 + 0 | 6.88% | 9/16 | 5/11 | 4/11 | 0/0 | 19,201 | 0.0690 |
| `1385 A3 S02 actor-1 1–465` | `episode` | 465 | 465 | 32 + 0 | 6.88% | 10/16 | 5/11 | 5/11 | 0/0 | 19,336 | 0.0695 |
| `1385 A3 S02 actor-1 1–465` | `trace` | 465 | 465 | 32 + 0 | 6.88% | 9/16 | 5/11 | 4/11 | 0/0 | 19,535 | 0.0702 |
| `1385 A3 S03 actor-1 1–1542` | `stock` | 1,542 | 1,536 | 32 + 0 | 2.08% | 1/39 | 1/30 | 0/30 | 0/0 | 19,326 | 0.0134 |
| `1385 A3 S03 actor-1 1–1542` | `balanced` | 1,542 | 1,536 | 32 + 0 | 2.08% | 9/39 | 5/30 | 4/30 | 0/0 | 20,270 | 0.0141 |
| `1385 A3 S03 actor-1 1–1542` | `episode` | 1,542 | 1,536 | 32 + 0 | 2.08% | 11/39 | 5/30 | 5/30 | 0/0 | 20,251 | 0.0141 |
| `1385 A3 S03 actor-1 1–1542` | `trace` | 1,542 | 1,536 | 32 + 0 | 2.08% | 11/39 | 5/30 | 5/30 | 0/0 | 20,251 | 0.0141 |
| `1385 A3 S03 actor-2 1543–2202` | `stock` | 660 | 658 | 32 + 0 | 4.85% | 0/17 | 0/14 | 0/14 | 0/0 | 20,185 | 0.0140 |
| `1385 A3 S03 actor-2 1543–2202` | `balanced` | 660 | 658 | 32 + 0 | 4.85% | 6/17 | 4/14 | 4/14 | 0/0 | 20,021 | 0.0139 |
| `1385 A3 S03 actor-2 1543–2202` | `episode` | 660 | 658 | 32 + 0 | 4.85% | 7/17 | 5/14 | 5/14 | 0/0 | 20,214 | 0.0141 |
| `1385 A3 S03 actor-2 1543–2202` | `trace` | 660 | 658 | 32 + 0 | 4.85% | 5/17 | 3/14 | 3/14 | 0/0 | 19,659 | 0.0137 |
| `1339 A3 S01 actor-1 1–689` | `stock` | 689 | 688 | 32 + 0 | 4.64% | 0/7 | 0/5 | 0/5 | 0/0 | 18,876 | 0.0701 |
| `1339 A3 S01 actor-1 1–689` | `balanced` | 689 | 688 | 32 + 0 | 4.64% | 6/7 | 4/5 | 4/5 | 0/0 | 18,909 | 0.0702 |
| `1339 A3 S01 actor-1 1–689` | `episode` | 689 | 688 | 32 + 0 | 4.64% | 7/7 | 5/5 | 5/5 | 0/0 | 19,069 | 0.0708 |
| `1339 A3 S01 actor-1 1–689` | `trace` | 689 | 688 | 32 + 0 | 4.64% | 7/7 | 5/5 | 5/5 | 0/0 | 19,069 | 0.0708 |

## Qualitative ceiling inspection (`1385 A3` `S02 124–128` and `S03 41–45`)

- **Prior (`1385 A3 S02 actor-1`, `124–128`):** `stock` jumps from `op_seq 117` (cupboard inspection intent) to `131`. `episode` recovers `124–128`: `124` (`frame_changed: True`, `key 'ENTER'`, `'m'`, `'/'`, `type 5 code points`, `'ENTER'`), `125–127` (`frame_changed: False` after text-entry batch, `SPACE`, and `wait 2s`), and `128` (`frame_changed: True`, `key 'ENTER'`). While actor intent describes an unsuccessful map search and dismissing a notification, verified evidence contains no message text, interface state, or proof that `'ENTER'` dismissed that dialog.
- **Target (`1385 A3 S03 actor-1`, `41–45`, retrospective):** `episode` recovers `41–45`: `41` (`frame_changed: True`), `42–44` (three `14`-code-point text filter batches, all `frame_changed: False`), and `45` (`frame_changed: True`, `8 × key 'DOWN'` + `6` additional actions). Again, the packet cannot verify which control changed state or whether the intended item was selected, and this episode differs semantically from `S02`; generic advice to reconsider unchanged actions duplicates the existing pre-request `stall-notice`.
- **Counterexamples & refusals:** `1385 A3 S01 op_seq 94` and `1385 A2 S02 op_seq 18` are legitimate `wait` operations (`frame_changed: False`) with no emitted game inputs; `1339 A3 op_seq 684` nests `op_seq 685` in `nearby_operations` without its own citation anchor. Across all `6,111` closed ops, `0` closed operations settled as `refused`, `partial`, or `unknown` (`0/0`), while each of the `7` sessions has `1` terminal `unknown` input immediately beyond the sealed frontier (`0/7` directly packed).
- **Authority limit:** All `256` packed entries in each arm combine mechanical settlements/digests with fallible intent strings (`clock_label: null`). The gate (`sleep_gate.py`) can validate only narrow `OBSERVED_VERIFIED` delivery statements (`input settled as completed`, `frame_changed`), never causal prose interpretations.

## H2-2026 primary literature synthesis (cutoff `2026-12-15`)

Targeted full-PDF review across `9` arXiv preprints (`6` from July–December 2026 and `3` earlier foundations: SuRe 2025, SleepGate Mar 2026, AMV-L Feb 2026). All submission timestamps are UTC; SHA-256 digests were computed over each downloaded PDF.

| Paper & version | Submitted / revised (UTC) | PDF SHA-256 | Evidence from the paper | Transfer to `#1418` |
| --- | --- | --- | --- | --- |
| **SuRe** · Hazard et al. [2511.22367v1](https://arxiv.org/abs/2511.22367v1) ([PDF](https://arxiv.org/pdf/2511.22367v1)), §3.2 Eq. 4 & Table 1 | Thu, 27 Nov 2025 `12:06:33` | `76f454c03ba3b36426f02a092cd87d81e37c731ce52297a444f3d5f3eda01472` | Mean token negative log likelihood with per-task quotas lifts T5 large-task continual average from `69.1` (reservoir) to `72.1` (surprise) and `75.1` with slow learner (`76.9 -> 77.2` on standard tasks without slow learner). | Preserve full-span coverage and separate selection from integration; equal-frame hashes have no tested link to model surprise or learning value. |
| **SleepGate** · Xie [2603.14517v1](https://arxiv.org/abs/2603.14517v1) ([PDF](https://arxiv.org/pdf/2603.14517v1)), §§6–7, Table 2 & §8.5 | Sun, 15 Mar 2026 `17:54:43` | `0f65f812e31fe6495825f784c7f080a0f10811edc0ba85c75d3802aa95a6cae6` | KV-cache gate trained with explicit supersession labels (`200` episodes/depth) achieves `99.5%` retrieval at `5` updates, dropping to `16.5%` (`62%` stale retrieval) at `30` updates. | Supersession labels supply ground truth absent from repeated transport receipts; changed frame hashes cannot establish verified outcome or supersession. |
| **AMV-L** · Bamidele [2603.04443v1](https://arxiv.org/abs/2603.04443v1) ([PDF](https://arxiv.org/pdf/2603.04443v1)), §§4, 9–10 & Table 1 | Sun, 22 Feb 2026 `00:11:20` | `a091c3ca59d997b41ea966eef1e4d94df9439880e48e4367fca6c4b3c0b29c65` | Tiered utility eviction yields `950 ms` synthetic p95 latency vs. `4,504 ms` TTL / `922 ms` LRU, and `1,233 ms` vs. `1,453 ms` LRU at p99 (unbounded hot tier). | Separate retrieval eligibility from storage and enforce packet caps independently; systems latency does not imply decision-quality gain. |
| **Episodic-to-Semantic Consolidation** · Qin et al. [2607.01988v1](https://arxiv.org/abs/2607.01988v1) ([PDF](https://arxiv.org/pdf/2607.01988v1)), V1–V3 & Table 1 | Thu, 2 Jul 2026 `10:18:45` | `159968e470916c17266adcd3dd102d8833640e3025bf75efa34127f8d672d943` | Aggregating outcome histories into provenance-backed rules reduces unproductive attempts by `79.82%` vs. no memory (`10`-seed sim), while uniform confidence gives `-2.6%` (CI crossing zero). | Rule benefit requires outcome signals absent from transport receipts alone. |
| **StateMemBench v2** · Fan et al. [2608.19652v2](https://arxiv.org/abs/2608.19652v2) ([PDF](https://arxiv.org/pdf/2608.19652v2)), §6 & Tables 3–6 | Thu, 20 Aug 2026 `05:41:23` / v2 Sun, 13 Dec 2026 `02:32:30` | `dceaaa8154a1bdf00d5ed4363fed70c85a3d136c53fb604526fba2555fca1de5` | Across `234` evolving-state scenarios on the benchmarked fast model, dense retrieval scores `.205`, extraction `.174`, full StateMem `.363`, and removing dependency propagation scores `.373`. | Preserve chronological update ordering; explicit dependency inference can degrade accuracy even when histories hold answerable states. |
| **Eviction Audit** · Shen [2609.08279v1](https://arxiv.org/abs/2609.08279v1) ([PDF](https://arxiv.org/pdf/2609.08279v1)), §§3–4, Table 1 & limitations | Tue, 8 Sep 2026 `05:48:10` | `a4f8f918d38e1ec50d275ed36e58269ee315d7942ec5df656c2d3f74bea3aefb` | Gold restoration on LongMemEval-S at `80k` shows FIFO irreversible share of recoverable + irreversible errors is `.71` vs. `.60` for model importance (CI crossing `.5`). | Separate unavailable sources, missed packing selection, and incomplete interpretation; raw traces survive here so packing omissions are reversible offline. |
| **Separating Storage and Use** · Li & Li [2609.10263v1](https://arxiv.org/abs/2609.10263v1) ([PDF](https://arxiv.org/pdf/2609.10263v1)), §§3–4 & Table 2 | Wed, 9 Sep 2026 `14:48:09` | `73b73696a0e493e9b9629e20f5b850e7721e377e74305b11a32c6eb8750fd605` | Retaining a full archive while constructing query-specific revision views scores `93.59` vs. `60.26` without FORGET on LME-KU. | Keep the archive intact and evaluate what enters the packet; Sleep packs without a future target query, so target-conditioned packing would leak evidence. |
| **REALM** · Song et al. [2609.16053v1](https://arxiv.org/abs/2609.16053v1) ([PDF](https://arxiv.org/pdf/2609.16053v1)), §§3.4, 4.3 & Table 3 | Sun, 13 Sep 2026 `05:17:37` | `ec862517c9cbff9273c12371ca3625c887eacea9fcb57477851d606ccf8cf3f1` | Post-retrieval graph reconsolidation ablation reduces LoCoMo average `75.97 -> 73.96` and LongMemEval `65.11 -> 62.98`. | Co-use feedback paths do not exist in shadow replay and do not supply independent ground truth for fallible actor claims. |
| **Epistemics of Consolidation** · Annapureddy & Thamatani [2609.33013v1](https://arxiv.org/abs/2609.33013v1) ([PDF](https://arxiv.org/pdf/2609.33013v1)), §§5.4 & 9 | Sat, 26 Sep 2026 `23:10:45` | `6cc8d3cb36937efb8cb255e8422d11f10cde69507125e3545b89bbebcd85999d` | Consolidation promotion/abstraction quality correlates weakly/negatively with downstream transfer (`Spearman rho = -0.24` across `12` cells, CI spanning zero). | Episode coverage diagnoses missing inputs; downstream utility cannot be inferred without independent counterfactual testing. |

## Recommendation and falsifiable future trial criteria

**Keep live Sleep delivery OFF.** Freeze the six-anchor `episode` ordering solely as an offline `--shadow-replay` comparator (`stock` remains the default and only live ordering).

Before authorizing any bounded future Sleep trial, freeze the `episode` ordering and evaluate the **first `10` prospectively eligible nonterminal recurrences across at least `3` new, unexposed lineages** against all of the following thresholds (counting missing outcome evidence as failure):

1. At least **`8/10`** complete prior windows (preceding anchor + contiguous run + immediate changed successor).
2. At least **`5/10`** independently supported, nonredundant action–outcome lessons beyond the existing pre-request notices, with **agreement from two reviewers blinded to sampler and target**.
3. **`0`** unsupported `OBSERVED_VERIFIED` claims.
4. **`0`** endorsements on **`10` matched ignore-advice (`negative_control`) windows**.

If any threshold fails, keep live Sleep delivery OFF and retire sampler-only work on this Wake evidence surface. Passing would justify only a separately authorized, budget-capped trial measuring decision effects against a no-advice arm.
