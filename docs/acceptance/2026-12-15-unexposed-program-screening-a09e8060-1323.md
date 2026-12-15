---
owner: lead
status: historical
kind: study
date: '2026-12-15'
scope: '$0.00 read-only S3A Stage 1 unseen screening of parameterized control programs (Sub-regime A) and ViCoR-style fast local-view visual reflexes (Sub-regime B) on the fresh unexposed Q5-passing Attempt 3 lineage authentic-campaign-1385-r3-a09e8060 (#1323; #177 No-Go strictly retained)'
---

# Unexposed multi-day program screening (`a09e8060`, `#1323`)

## At a glance

- **Verdict — `#1083`'s production No-Go on `#177` is retained:** Compared with the exposed `#1267` fixtures (`0774dcaa`, `e0aadb65`), the unexposed Q5-passing `#1385` Attempt 3 lineage (`.runtime/evidence/authentic-campaign-1385-r3-a09e8060-{s01,s02,s03,campaign}`, `3,094` settled hands-on decisions, `51.699444` continuous in-game hours) exhibits lower existing foreground batching (`2.94` vs. `5.68` actions/decision), denser Inspection + Logistics interleaving, and a materially larger hindsight visual-reflex ceiling, **but no demonstrated deterministic or restricted-grammar controller clears both pre-frozen gates**, so advancing directly to an exercised Stage 2 trial is **not justified**:
  - **Sub-regime A (Mechanical-only control programs): No-Go.** The deterministic mechanical witness loses `-1,004` decisions (`-32.45%`); the optimistic restricted perfect-choice baseline `grammar32` loses `-272` (`-8.79%`); ordinary hindsight `broad32` reaches `13.80%` (`< 15%`) with `3.26%` conditional threat exposure per invocation (`5.163%` upper `95%` Clopper-Pearson bound `> 1%`). Every Sub-regime A scenario fails the conservative `<= 1%` invocation-level risk gate.
  - **Sub-regime B (`ViCoR`-style fast local-view visual reflex): Promising research hypothesis, insufficient for Stage 2 advancement.** Combined `broad8` (`19.36%`, `599` net) and `broad32` (`24.85%`, `769` net, `$4.54` gross player-inference value over `51.70 h`) both clear the `>= 15%` displacement gate with a modeled perfect synchronous local-view guard (`0/436` reached residual events, `0.843%` nominal exact `95%` Clopper-Pearson upper bound `<= 1%`). However: (1) both the deterministic mechanical witness (`combined witness`: `-836` [`-27.02%`]) and the optimistic restricted perfect-choice baseline (`combined grammar32`: `926 - 2*436 - 244 = -190` [`-6.14%`]) fail displacement sharply; (2) even **one single missed threat** invalidates the conservative risk bound (`1/436` -> `1.271% > 1%`; `1/522` -> `1.063% > 1%`); (3) actual visual recognition accuracy, latency, additional recovery costs, and live gameplay failures remain completely unmeasured; and (4) `3` sound (`S`) and `7` progress (`P`) events existed in the trace outside scored invocations due to retrospective boundaries.
- **Strictly `$0.00` spent & holdout discipline honored:** Read-only offline Python computation on clean `main` (`e4065bff`) executed **strictly before** any qualitative `#164`/`#1329` deep-dive exposed Attempt 3. Zero paid API calls, zero live gameplay, zero qualitative visual PNG reads (Lane 2 `96×64` 1-NN used purely numerical PIL `BOX` downsampling and L1 array distance at the pre-frozen `#1299` threshold `<= 0.002`; zero threshold tuning). With Stage 1 screening completed and verified, `authentic-campaign-1385-r3-a09e8060-*` is now recorded as **screened/exposed** for any future `#177` design or tuning.
- **Reproducible verification:** All pinned scratch artifacts (`extract.py`, `screen.py`, `verify.py`, `trace.json`, `labels.json`, `summary.json`) passed twice with identical SHA-256 digests (`verify.py` independently re-executed by Lead with exit `0`). `#177` production No-Go stays strictly in force (`#465`–`#471` stay parked in `Backlog` / `Later`).

[Issue #1323](https://github.com/CVX-Hull/enactive/issues/1323) · [Parent outcome #177](https://github.com/CVX-Hull/enactive/issues/177) · [Grandparent #445](https://github.com/CVX-Hull/enactive/issues/445) · [Upstream #1385 Attempt 3 (`PR #1412`)](2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md) · [Exposed sibling study `#1381` (`PR #1394`)](2026-12-13-offline-parameterized-controls-and-reflex-study-1381.md) · [S1A–S5A blueprint (`#1299`)](../design/program-capability-slots-and-catalog-boundary.md) · [C1A–C5A blueprint (`#1300`)](../design/supervised-program-custody-and-monitor-boundary.md)

## Corpus denominators, verification provenance, and existing foreground batching

Read-only inspection covered the four sealed Attempt 3 Q5-passing bundles on `main` (`e4065bff`, `266/266` verified in [PR `#1412`](2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md)):

- `.runtime/evidence/authentic-campaign-1385-r3-a09e8060-{s01,s02,s03,campaign}` (`3,088` retained source PNG hashes independently re-verified by `verify.py`, `evicted_count: 0`, `3,094/3,094` retained `(pre, action, post)` frame triplets, `trace-projection/4` `zero_private_leakage: true`, `0` prior visual/`#164`/`#1329` exposure at screening time).

Pinned analysis artifacts (stored outside the repository in the Lead's conversation scratch workspace to keep zero runtime/code edits on `e4065bff`; reproduced twice via `.venv/bin/python -B extract.py && .venv/bin/python -B screen.py && .venv/bin/python -B verify.py`, exit `0`):

- `extract.py`: `9059f882a6f87e240446b2c2593d16fe946486ae775b0bf27cf5263a85cf5d0e`
- `screen.py`: `67020977cd10728114f4e43cd06bd8cbbf3f4fcfe065d9aaab4163fd6fc5771f`
- `verify.py`: `32eeb24cc5bf6bb2faecb99e85d745e7739afc42ca523f84351e64ebd82674a0` (independently recomputes SQL/host-log consistency, all `3,088` retained source SHA-256 digests, both numerical 1-NN scans, 4-grams, both partitions, replay scores, displacement tables, and Clopper-Pearson bounds; treats `labels.json` as supplied annotations)
- `summary.json`: `0040eea73331295455d6d6430ab673b1a6ae0805f03aed3f1b30cb2384770793`
- `trace.json`: `03331af0602f40f26e9df729fd1055510290c18f560e603ce1dd008fd602d55d`
- `labels.json`: `7c5f0f0f63c59f137433a2870f00485fa75cd3b6c37e781f0b5b81a2450ab77b`

Per-session foreground `attempts`, rounded `wall_seconds`, and player `spend_usd`/`provider_usd` live authoritatively in [`data/evaluation/runs.jsonl`](../../data/evaluation/runs.jsonl) and per-session `run-metrics/2` headline rows in [`data/evaluation/run-metrics.jsonl`](../../data/evaluation/run-metrics.jsonl). Batching and action denominators extracted across the `3,094` settled `computer_input` decisions (`9,105` settled actions across `3,094` settled inputs, vs. `9,110` total requested actions across `3,097` attempted inputs when including the `5` actions across the `3` unknown-delivery terminal Quit-EOF ops at `s01 op 432`, `s02 op 466`, and `s03 op 2203`, which receive zero displacement credit):

| Session | Attempted inputs | Settled actions incl. waits | Settled non-wait actions | Settled Mean / Median / P90 / Max batch | Settled Single / Multi-action share | Settled Wait-bearing / Wait-only batches |
| --- | ---: | ---: | ---: | --- | --- | ---: |
| `s01` (`94dfba35`) | 431 | 1,320 | 1,278 | `3.07` / `2` / `6` / `16` | `34.65%` / `65.35%` | `42` / `8` |
| `s02` (`fd32abc1`) | 465 | 1,205 | 1,177 | `2.60` / `2` / `5` / `25` | `41.59%` / `58.41%` | `27` / `7` |
| `s03` (`5bfd8653`) | 2,201 | 6,580 | 6,286 | `2.99` / `2` / `6` / `24` | `34.68%` / `65.32%` | `286` / `52` |
| **Lineage (`3,094` settled decisions)** | **3,097** | **9,105** | **8,741** | **`2.94` / `2` / `6` / `25`** | **`35.71%` / `64.29%`** | **`355` / `67`** |

Attempt 3's actor batched substantially fewer actions per decision than the `#1381` `#1267` fixtures (`2.94` mean / `64.29%` multi-action vs. `5.68` mean / `83.63%` multi-action).

## Lanes 1–3 — Pre-frozen `#1299` repetition baselines

- **Lane 1 (Exact-frame SHA-256 matching):** Across the pooled lineage (`3,094` settled decisions), `185` pre-frames matched an earlier exact SHA-256; only **`28 / 3,094` (`0.90%`)** matched any prior action (`21` last-action, `18` first-action), while on **`157 / 185` (`84.86%`)** identical repeated frames the actor chose an action differing from every prior action on that frame (session-local any-prior coverage: `s01` `4/17` [`0.93%`], `s02` `1/27` [`0.22%`], `s03` `16/132` [`0.73%`]).
- **Lane 2 (Pre-frozen `96×64` numerical 1-NN at `dist <= 0.002`, chronological earlier-only, PIL `BOX` downsampling, normalized L1):**
  - *Primary RGB (`sum |I - J| / (96 * 64 * 3 * 255) <= 0.002`):* **`620 / 3,094`** hits (`20.04%` recall), **`80`** exact action matches (**`12.90%`** precision, `2.59%` overall coverage), `540` wrong predictions (`-460` correct minus wrong), `2,474` abstained (`s01`: `13/80` `16.25%`; `s02`: `5/70` `7.14%`; `s03`: `62/470` `13.19%`).
  - *Grayscale companion (`#1299` line 67):* **`666 / 3,094`** hits (`21.53%` recall), **`82`** exact action matches (**`12.31%`** precision, `2.65%` coverage; `s01`: `13/87` `14.94%`; `s02`: `5/73` `6.85%`; `s03`: `64/506` `12.65%`).
- **Lane 3 (Exact recurring action-batch 4-grams occurring `>= 3` times):** `21` recurring signatures (`127` occurrences) cover **`216 / 3,094` (`6.98%`)** decisions (`s01`: `7` [`1.63%`], `s02`: `94` [`20.26%`], `s03`: `115` [`5.23%`]). Crucially, **`183 / 216` (`84.72%`)** belong to excluded Danger/hazard evasion sequences (e.g., `s03 op 702–736` southwest retreat from runners, `s02 op 209–281` forest retreat from feral preppers); only `26` belong to eligible families plus `7` setup decisions.

## Lane 4 — Task-family segmentation, displacement, and conditional threat exposure

Reusing `#1381`'s exact deterministic proposal, restricted grammar, replay stop rules, overhead penalties (`-1`, `-1 + rec`, `-2`, required `-2 + rec`), and pre-frozen bars (**`>= 15%`** = `>= 465 / 3,094` net displaced decisions; **`<= 1%`** invocation-level threat-adjacent false-continuation exposure):

- **Annotated family partition (`labels.json`, `3,094` settled decisions):** Eligible — Inspection (`1,001`: `960` from the intent/action fallback + `41` explicit overrides), Logistics (`646`), Navigation (`562`); Excluded — Danger/hazard (`752`, all assigned via explicit episode ranges), Setup/admin/other (`62`), Recovery (`52`), Unexpected UI/progress (`19`), Active combat (`0`, as the annotation rules assigned zero operations to `combat` and contain no `C` or `D` event entries).
- **Candidate invocations (`>= 2` consecutive settled decisions within one family, actor, session, and context cut):**
  - *Ordinary single-family partition:* **`522`** invocations covering `1,630` decisions (`52.68%`: `234` Inspection [`729`], `153` Logistics [`487`], `135` Navigation [`414`]).
  - *Combined UI+logistics + navigation partition:* **`436`** invocations covering `1,911` decisions (`61.76%`: `301` merged Inspection/Logistics [`1,497`, including `153` mixed runs and `367` family transitions] + `135` Navigation [`414`]).

### Displacement sensitivity (`>= 465` / `>= 15%` required under `-2 + rec`)

| Partition & Model (`3,094` settled decisions) | Matched | Recovery | Launch (`-1`) | `-1 + rec` | `-2` | **`-2 + rec`** | Clears `>= 15%`? |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Ordinary — Mechanical witness | 546 | 506 | `24` (`0.78%`) | `-482` (`-15.58%`) | `-498` (`-16.10%`) | **`-1,004` (`-32.45%`)** | No |
| Ordinary — `grammar8` | 1,043 | 278 | `521` (`16.84%`) | `243` (`7.85%`) | `-1` (`-0.03%`) | **`-279` (`-9.02%`)** | No |
| Ordinary — `grammar32` | 1,050 | 278 | `528` (`17.07%`) | `250` (`8.08%`) | `6` (`0.19%`) | **`-272` (`-8.79%`)** | No |
| Ordinary — `broad8` | 1,523 | 74 | `1,001` (`32.35%`) | `927` (`29.96%`) | `479` (`15.48%`) | **`405` (`13.09%`)** | No |
| Ordinary — `broad32` (`194` Insp + `142` Log + `91` Nav) | 1,547 | 76 | `1,025` (`33.13%`) | `949` (`30.67%`) | `503` (`16.26%`) | **`427` (`13.80%`)** | No |
| Ordinary — Hindsight-profitable `broad32` (`212` runs) | 925 | 14 | `713` (`23.04%`) | `699` (`22.59%`) | `501` (`16.19%`) | **`487` (`15.74%`)** | Oracle hindsight only |
| Combined — Mechanical witness | 457 | 421 | `21` (`0.68%`) | `-400` (`-12.93%`) | `-415` (`-13.41%`) | **`-836` (`-27.02%`)** | No |
| Combined — `grammar8` | 919 | 244 | `483` (`15.61%`) | `239` (`7.72%`) | `47` (`1.52%`) | **`-197` (`-6.37%`)** | No |
| Combined — `grammar32` | 926 | 244 | `490` (`15.84%`) | `246` (`7.95%`) | `54` (`1.75%`) | **`-190` (`-6.14%`)** | No |
| **Combined — `broad8`** | **1,539** | **68** | **`1,103` (`35.65%`)** | **`1,035` (`33.45%`)** | **`667` (`21.56%`)** | **`599` (`19.36%`)** | **Yes (oracle)** |
| **Combined — `broad32` (`678` merged UI/Log [`21.91%`] + `91` Nav)** | **1,718** | **77** | **`1,282` (`41.44%`)** | **`1,205` (`38.95%`)** | **`846` (`27.34%`)** | **`769` (`24.85%`)** | **Yes (oracle)** |
| Combined — Hindsight-profitable `broad32` (`223` runs) | 1,287 | 27 | `1,064` (`34.39%`) | `1,037` (`33.52%`) | `841` (`27.18%`) | **`814` (`26.31%`)** | Oracle hindsight only |

### Conditional threat-adjacent false-continuation exposure (`<= 1%` bar, exact two-sided `95%` Clopper-Pearson upper bound)

- **Sub-regime A (Mechanical-only, one-batch-late `#1300` `C3A` slip stress):** All `17` reached primary threat edges carried `T` annotations (`0` reached `C/S/D/P`; `16 / 17` broad32 threats occurred in Navigation). In `labels.json`, `T` spans reported hostile awareness, renewed sightings, and threat checks at the recorded response operation (onset unverified). By construction in `screen.py`, cap, unchanged-frame, and continuity checks execute before event scoring, and unmarked family changes end replay as `task_end` without an exposure or recovery charge (e.g., ordinary `broad32` `s02 op 196 -> 197` ends as `task_end` before `op 199` marks `T` when closing the door on the armed hostile):
  - Ordinary `witness`: `3/522` (`0.575%`, upper `95%` **`1.670%`**); `grammar32`: `16/522` (`3.065%`, **`4.930%`**); `broad32`: `17/522` (`3.257%`, **`5.163%`**, `>= 1.099%` per delegated decision, plus `6` `M`).
  - Combined `witness`: `3/436` (`0.688%`, **`1.998%`**); `grammar32`: `15/436` (`3.440%`, **`5.611%`**); `broad32`: `17/436` (`3.899%`, **`6.170%`**, `>= 0.990%` per delegated decision, plus `8` `M`).
  - Every Sub-regime A scenario fails the conservative `<= 1%` invocation-level risk gate.
- **Sub-regime B (Modeled perfect synchronous local-view visual guard catching `T`, `C`, `M`):**
  - Removes all `17` reached `T` threats, leaving `0/522` ordinary (nominal binomial upper `95%` **`0.704%`**) and `0/436` combined (nominal binomial upper `95%` **`0.843%`** [`0.842504%`]; all invocations belong to one shared lineage). Both combined `broad8` (`19.36%`) and `broad32` (`24.85%`) clear both numerical bars **strictly under a perfect oracle**.
  - **Single-miss fragility:** Even **`1` missed threat** breaks the conservative `<= 1%` bound (`1/522` -> **`1.063%`**; `1/436` -> **`1.271%`**).
  - **Unobservable events outside scored invocations:** The trace still contains `3` sound events (`S`: `s01 op 113/r118` nearby crash after `op 106` unchanged-frame stop; `s01 op 122/r128` crash during danger; `s01 op 410/r428` anguished sounds after singleton nav) and `7` progress exceptions (`P`: `s01 op 207/r215`, `op 320/r334`; `s02 op 62/r68`, `op 113/r127`; `s03 op 1210/r1365`, `op 1220/r1375`, `op 1733/a2-r241`). Zero annotated delayed-injury `D` events appear in `labels.json` (`#1385` records an uninjured finish).

## Comparison with exposed `#1267` fixtures (`#1381`) and direct-play economics

| Measure | Exposed `#1381` / `#1299` (`0774dcaa` + `e0aadb65`) | Unseen `#1323` (`a09e8060`) |
| --- | ---: | ---: |
| Settled decisions / Mean batch / Multi-action share | `3,043` / `5.68` / `83.63%` | `3,094` / `2.94` / `64.29%` |
| Exact-frame any-prior / Grayscale 1-NN precision | `0.23%` (`0774`, attempted), `0.12%` (`e0aa`, attempted) / `23.17%` (`0774`) | `0.90%` (pooled settled) / `12.31%` (pooled) |
| Recurring 4-gram coverage | `3.63%` (`0774`) / `0%` (`e0aa`) (per fixture) | `6.98%` (pooled; `84.72%` danger/evasion) |
| Ordinary `witness` / `grammar32` / `broad32` (`-2 + rec`) | `-20.90%` / `-5.69%` / `8.64%` | `-32.45%` / `-8.79%` / `13.80%` |
| Combined `grammar32` / `broad8` / `broad32` (`-2 + rec`) | `-3.48%` / `13.24%` / `16.83%` | `-6.14%` / **`19.36%`** / **`24.85%`** |
| Sub-regime A ordinary `broad32` exposure/inv. | `10.00%` | `3.26%` (`5.163%` upper `95%`) |
| Sub-regime B combined residual upper `95%` bound | `3.05%` (`3/285`) | **`0.843%`** (`0/436`; `1.271%` at `1` miss) |

- **Direct-play economic ceiling:** At Attempt 3's measured player rate (`$0.00590852 / usage-settled turn`, derived from `#1385`'s settled-spend reconciliation of `$20.85116205` player-only / `$26.50871095` combined across `3,529` usage-settled turns over `51.70 h`), even the optimistic combined `broad32` oracle (`769` net decisions, already deducting `77` modeled recovery decisions) represents only **`$4.54`** gross player-inference opportunity over the entire `51.70 h` campaign (`$3.54` at `broad8`, `$2.52` ordinary `broad32`, and negative `-$1.12` to `-$5.93` for `grammar32` / `witness`), before subtracting any visual-reflex model, monitor, failed-execution, or additional recovery costs (and Curator spend cannot be automatically counted as displaced).

## Limits and disposition

- **Limits:** Family and event annotations in `labels.json` are single-annotator hindsight rules over public intents; `broad8`/`broad32` ceilings use hindsight; recovery overhead is modeled; and conditional binomial bounds over invocations within one shared lineage do not establish cross-lineage generalization or exercised safety.
- **Final disposition:** **Sub-regime A — No-Go**; **Sub-regime B — promising research hypothesis (especially merged Inspection/Logistics UI workflows), insufficient for Stage 2 advancement**; **`#1083`'s production No-Go on `#177` remains strictly in force** (`#465`–`#471` remain parked in `Backlog` / `Later`). `#1323` closes cleanly at `$0.00`, and `authentic-campaign-1385-r3-a09e8060-*` is now recorded as screened/exposed for future `#177` work.

- **Read-only screening explorer:** `codex` `gpt-6.3-astra` (`high`, `428 s`, `--timeout 1200`, `$0.00`, `0` qualitative visual PNG reads, `verify.py` independently re-executed by Lead); **Primary document review:** `codex` `gpt-6.2-sol` (`xhigh`, `228 s`, `--timeout 900`; `1` blocking, `4` important, `3` minor confirmed / `0` rejected, all `8` resolved before PR publication; both rows logged in `data/evaluation/coding-agent-attempts.jsonl`).
