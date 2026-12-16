---
owner: lead
status: historical
kind: study
date: '2026-12-15'
scope: '$0.00 primary-source Decisions API refresh (gemini-decision-2, gpt-6-luna) and six-surface empirical assessment across sealed Attempt 3, #1323, #1381, #1415–#1418, #1423, and #383 reader gaps (#1429)'
---

# Decision models: six-surface empirical assessment (`#1429`)

## At a glance

- **Disposition — keep live gameplay, retrieval, Hygiene, and Sleep unchanged; register `#1429` (`Backlog` / `Follow-up`, `$0.00` hard cap, under `#143`) for an offline multimodal reader-disagreement probe:** Reviewing newly released single-pass, zero-output-token multimodal Decisions API endpoints (`gemini-decision-2` released `2026-12-15`; OpenAI `POST /v1/decisions` `gpt-6-luna`) against Enactive's sealed measurements (`#1385` Attempt 3, `#1323`, `#1381`, `#1415`–`#1418`, `#1423`, and `#383`) confirms:
  1. **Strongest immediate fit — offline evidence assessment (`#1429`):** [`data/evaluation/reader-validation.json`](../../data/evaluation/reader-validation.json) has `0` held-out examples for night clocks (`19:50–06:00`), severe need labels, positive death screens (`240/240` negatives), populated creature lists (`91/91` empty), and the UI-vs-prompt distinction, while `#1423` used single-rater retrospective judgments. Closed-set multimodal classification over one shared image prefill can surface disagreements with provenance and confidence at `$0.00` free-tier prototyping (or an estimated `~$0.024` paid equivalent for `120` frames) with zero live gameplay coupling and zero `ADR 006` player-boundary risk.
  2. **Conditional second hypothesis (deferred post-`#1424`) — Strategic Board parked-row `abandon_when` visibility:** Attempt 3's sole scorecard Fail, criterion `(b)` (while overall Q5 scored `Pass` under criterion `(f)`), was parked item `p3` remaining unretired for `14 min 40 s` across `3` watermarks. Inspecting sealed `working-state-commits/v167.json` showed `p3` carried a parked `abandon_when` clause with no `refs` whose evidence spanned earlier accomplishments rather than a single frame. Any future comparison should test a `$0.00` watermark presentation change (surfacing parked `abandon_when` beside `ready_when`) before adding a player-authored decision-model watermark monitor.
  3. **Live No-Go traps retained:** `#177` (`#466`/`#468`, `#1323` `-190` net restricted-grammar displacement), live `player_knowledge_query` reranking (`#1423` per-query union top-10 candidate ceiling `155/168` dev vs. `158/168` needed), Curator Hygiene gating (`$0.4298` / `~1.6%` of campaign spend across `21` runs; `#1416` already dropped eligible duplicates across `v1`–`v119` to `0`), and live Sleep (`#1418` `1` eligible recurrence across `6,111` ops) all remain unchanged.
- **Strictly `$0.00` spent, zero external API calls, zero game launches, zero PNG reads:** Read-only repository assessment conducted on clean `main` (`e3e5b692052c2700805dafaa2c2f7867ef068773`).

[Issue #1429](https://github.com/CVX-Hull/enactive/issues/1429) · [Parent #143](https://github.com/CVX-Hull/enactive/issues/143) · [Related #445](https://github.com/CVX-Hull/enactive/issues/445) · [Related #1424](https://github.com/CVX-Hull/enactive/issues/1424) · [Owner decision (15 December 2026)](../decisions/owner-decisions.md#decision-models-assessment-and-offline-reader-probe-1429-2026-12-15) · [Prior 12 December research](../research-corpus-scaling-and-long-horizon-mechanisms.md#3-decision-apis-and-player-owned-decision-inputs-177--1323) · [Evaluation contract](../contracts/evaluation-record.md)

## Primary-source API specifications (reviewed `2026-12-15`)

External pricing, latency, and limit figures below are taken from primary product documentation retrieved on `2026-12-15` and treated as unmeasured assumptions until an authorized probe runs (zero external API calls were made here):

| Endpoint & model | Release / review date | Mechanics, question types, and limits | Stated pricing, caching, and latency |
| --- | --- | --- | --- |
| [Google Gemini Decisions API](https://aistudio.google.com/docs/decisions-api) (`POST /v1beta/decisions`: `gemini-decision-1`, `gemini-decision-2`) | `gemini-decision-1` (`2026-11-11`); `gemini-decision-2` (`2026-12-15`); reviewed `2026-12-15` | Stateless single-pass prefill, `0` output tokens; up to `262,144` (`256K`) input tokens across text, images, video, audio, and PDFs; up to `1,000` parallel typed questions billed once on shared input: `noul` (yes/no calibrated probability + confidence), `choice` (`2`–`255` mutually exclusive options), `score` (`2`–`255` ordered rubric levels). | `$0.10 / 1M` input tokens, `$0` output; Google AI Studio free-tier prototyping; **no native context caching** or batch API tier; `gemini-decision-2` benchmarked `120`–`170 ms` end-to-end (`~123 ms` median vs. `~211 ms` `gemini-decision-1`). |
| [OpenAI Decisions API](https://developers.openai.com/api/docs/guides/decisions) (`POST /v1/decisions`: `gpt-6-luna`) | GA `2026`; reviewed `2026-12-11` & `2026-12-15` | Single-pass prefill, `0` output tokens; up to `400` parallel typed questions (`predicate`, `choice`, `score`) over shared text/images/JSON input (with images supported in question instructions). | `$0.10 / 1M` input tokens, `$0` output; **native prompt caching** (cached reads down to `~$0.01 / 1M` depending on tier); ~`10x` faster than standard generation endpoints. |

**Governing boundary ([12 December decision](../decisions/owner-decisions.md#post-1304-backlog-per-study-knowledge-and-engineering-routing-2026-12-12)):** In any future gameplay use (`#177` `#466`/`#468` or advisory Board monitors), **the playing system—never the harness—chooses which observations, predicates, or candidate options enter a decision model** (`ADR 006`, `P-GENERALITY`).

## Six-surface empirical assessment (on `e3e5b692`)

Baseline denominator from [Attempt 3 (`a09e8060`, `#1385`)](2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md): `3,094` hands-on decisions, `3,529` usage-settled foreground turns, `51.70 h` in-game (`20,402.47 s` receipt wall time), `3.836 s` p50 `first_chunk`, `$26.5087` settled spend (`$20.8512` player + `$5.6575` curator + `$0.00` Sleep), `220` knowledge queries, `183` working-state commits, `65` applied cuts, `406` current facts, `37` current articles.

### 1. Offline evaluation & second-rater adjudication (`#1429` — strongest immediate fit)

- **Artifact source:** [`data/evaluation/reader-validation.json`](../../data/evaluation/reader-validation.json) and [`docs/contracts/evaluation-record.md`](../contracts/evaluation-record.md#L193-L219) show five explicit unvalidated coverage gaps: clock (`175/175` exact, `0` held-out `19:50`–`06:00` night clocks, popup-obstructed clocks excluded), hunger/thirst/weariness (`137/137` each, `0` severe labels), death (`240/240`, `0` positive death screens), threat (`91/91`, empty creature lists only), and UI-vs-prompt (`0` held-out examples). Separately, [`#1423`](2026-12-15-multi-lineage-heldout-hybrid-mlx-colbert-retrieval-pilot-1423.md) records single-rater retrospective retrieval judgments.
- **Projected cost estimate:** Under an illustrative `2,000` input tokens per single-frame multimodal request at `$0.10 / 1M` input tokens (`$0.0002 / frame`, all closed-set questions sharing one prefill), `120` frames has a nominal paid equivalent of **`$0.024`** (estimate; target execution is `$0.00` hard cap on Google AI Studio free tier, no paid fallback).
- **Limits:** A second model cannot supply missing positive ground truth (human labels are still required), must support explicit `unknown/unreadable` abstention (e.g., clipped fields such as Attempt 3's inconclusive creation location), and remains strictly interpretive (`disagreements` produce human review candidates and never auto-rewrite acceptance verdicts).

### 2. Strategic Board condition monitoring (conditional second hypothesis, post-`#1424`)

- **Artifact source:** Attempt 3's sole scorecard Fail, criterion `(b)` (while overall Q5 passed under criterion `(f)`), was parked item `p3` staying unretired across `3` watermarks. Inspecting sealed `.runtime/evidence/authentic-campaign-1385-r3-a09e8060-s03/working-state-commits/v167.json` and `actors/actor-2/host.jsonl` (`lines 7354` and `9414–9416`) shows `p3` carried `abandon_when: "An accessible alternative makes the station's danger unnecessary."` with no `refs`, remaining unretired for **`14 min 40 s`** (`04:26:31Z` to `04:41:11Z`). Counting `tail-notice` events across the four Attempt 3 actor `host.jsonl` traces yields `66` `pre-cut-watermark` notices (`65` applied cuts).
- **Projected cost & latency estimates (illustrative `2,000` input tokens/call at `$0.10 / 1M`, `120`–`170 ms` serialized `gemini-decision-2`):**
  - At `66` existing watermarks: estimated `$0.0132`, `7.9`–`11.2 s` cumulative latency (`~4` false flags/campaign at `6` questions/call and a hypothetical `1%` per-question false-positive rate).
  - At `183` Board commits: estimated `$0.0366`, `22`–`31 s`.
  - At `3,094` hands-on decisions: estimated `$0.6188`, `371`–`526 s` (`~186` pre-dedup false flags at `1%` FP).
- **Why deferred behind `#1424`:** `p3` failed on parked `abandon_when` whose evidence accumulated over earlier turns (not visible on one stateless frame), and `#1408` showed actors can omit falsifying conditions altogether. If `#1424` reproduces parked-row lag, surface parked `abandon_when` beside `ready_when` at existing watermarks (`$0.00` presentation baseline) before evaluating a player-authored decision-model monitor.

### 3. Parked `#177` (`#466`/`#468`) & `#1381` fast visual reflexes (keep No-Go)

- **Artifact source:** [`#1323`](2026-12-15-unexposed-program-screening-a09e8060-1323.md) proved that even a free, instantaneous, perfect chooser over the restricted grammar loses **`-190` net decisions** (`926 - 2 × 436 - 244`, vs. `+465` required), and `1/436` missed threats yields a `1.271%` nominal upper 95% bound exceeding the `1%` safety gate. `120`–`170 ms` improves plausibility over `500`–`3,000+ ms` but still exceeds deterministic runner budgets (`10 ms` Mac / `35 ms` Ubuntu) and cannot resolve the upstream action-vocabulary/displacement ceiling.

### 4. Live `player_knowledge_query` reranking & abstention (`#1423`/`#1321` — No-Go trap)

- **Artifact source & derivation:** Taking the per-query union of top-10 candidate IDs from retained `.runtime/evaluations/retrieval-pilot-1423/scored/{dev,held}.json` against adjudicated `acceptable_fact_ids` (where `4b` is `fts5_facets`, verified against the `#1423` SHA-256 manifest):

| Candidate pool (top-10 lists) | Dev oracle ceiling (`168` avail) | Held-out oracle ceiling (`567` avail) |
| --- | ---: | ---: |
| `bm25_1hop` top-10 | `149/168` | `525/567` |
| `fts5_facets` (`4b`) top-10 | `155/168` | `533/567` |
| Per-query union `bm25_1hop ∪ fts5_facets` | **`155/168`** | **`536/567`** |
| Per-query union `bm25_1hop ∪ fts5_facets ∪ fts5` | `155/168` | `537/567` |
| Required `+3` net `@10` over `4b` (`fts5_facets`) | **`158/168`** | **`536/567`** |

- **Consequence:** Even a perfect oracle reranker over `bm25_1hop ∪ fts5_facets` top-10 cannot clear the dev `+3` Fact@10 threshold (`155 < 158`) and leaves zero tolerance for any lost held-out hit (`536 == 536`). Moreover, `~123 ms` median exceeds the `< 20 ms` warm p95 target by `6x`, adds an external network dependency to local `player_knowledge_query`, and cannot infer corpus-wide absence from an incomplete candidate list. Keep `#1321` parked on its `~400`-article / cross-world trigger.

### 5. Curator Hygiene & admission triage (`#1416`/`#1415` — No-Go right now)

- **Artifact source & derivation:** Summing `reported_cost_usd` across all `21` sealed Hygiene session `summary.json` files in `.runtime/evidence/authentic-campaign-1385-r3-a09e8060-s0{1,2,3}/curator-runner/sessions/hygiene/*/summary.json` yields **`17` published sessions** (`$0.42551795`), **`3` `flex-capacity-deferred`** outcomes (`$0.004237275` on one partially charged deferral `hygiene-762f7fb2`), and **`1` `broker-refusal`** (`hygiene-e37312e8`), totaling **`$0.429755225`** (`$0.4298`, **`~1.6%`** of Attempt 3's `$26.5087` spend). Closed `#1416` (`PR #1421`) already reduced eligible duplicate pairs across `v1`–`v119` to `0` (`harness/curator/hygiene.py`).
- **Projected pairwise scan estimate:** `406` current facts yield `406 × 405 / 2 = 82,215` unordered pairs. At `1,000` questions/request (`gemini-decision-2`), an exhaustive scan requires `ceil(82,215 / 1,000) = 83` requests (`ceil(82,215 / 400) = 206` OpenAI requests). Passing `15,000`–`30,000` shared store tokens per Google request at `$0.10 / 1M` yields an estimated **`$0.1245`–`$0.249` per complete scan** before question-prompt tokens—while zero-output classifiers still cannot synthesize repairs. Measure post-`#1416` residual Hygiene load in `#1424` first.

### 6. Offline Sleep evidence extraction (`#1418` — keep live Sleep OFF)

- **Artifact source:** [`#1418`](2026-12-15-aborted-actor-sleep-packet-inclusion-and-episode-sampler-simulation-1418.md) found only `1` eligible recurrence across `4` lineages (`6,111` closed operations). Multimodal `noul`/`choice` questions could enrich offline UI-state observations beyond `frame_changed`, but cannot establish single-action causality inside multi-action batches (e.g., `14` actions in `S03 41–45`) or prove remedy transferability. Keep live Sleep OFF per [the 15 December post-`#1414` decision](../decisions/owner-decisions.md#grooming-post-1414-closeout-sleep-and-1424-stage1-2026-12-15).
