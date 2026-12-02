---
owner: lead
status: historical
kind: review
date: '2026-12-02'
scope: 'Comparative behavioral deep dive across Wave 2 campaigns (#1104, #1115, #1128) vs. pre-Wave 2 (#1060, #1084): Strategic Board steering, async reflection cost/churn, gameplay stalls, large-rewrite attribution, curator-knowledge/6 scope/hygiene, and player retrieval utility; $0 provider spend, three clean-context explorers across sealed evidence'
---

# Comparative behavioral deep dive: Wave 2 (`#1104`, `#1115`, `#1128`) vs. pre-Wave 2 (`#1060`, `#1084`)

## At a glance

- **Evidence basis (`$0` provider spend):** Recomputed directly from sealed evidence across `#1060` (published metrics), `#1084` (`post-wave-s2-validation-1084-admission-01..02`), `#1104` (`wave2-validation-1104-admission-01..02`, `v0`→`v17`), `#1115` (`wave2-validation-1115-admission-01..02`, `v0`), and `#1128` (`wave2-validation-1128-admission-01..03`, `v0`→`v19`) by three clean-context explorers (`GPT-6.2 Sol` Medium × 2, `Gemini 4 Neon` High × 1), whose briefs and full reports are sealed as [`wave2-behavioral-deep-dive-2026-12-02`](../../data/evidence/wave2-behavioral-deep-dive-2026-12-02.sha256).
- **Conditional uncached knowledge tail in `host.mjs` coincided with `#1128` A02's `5.5×` reflection cost jump over `#1115` A02:** At [host.mjs:1621-1624](../../tools/player_host/host.mjs#L1621-L1624), whenever `currentKnowledge.facts.length + articles.length > 0` and `fits(...)` allows (otherwise falling back to `openingBriefing(...)`), the host appends `Current knowledge: ${JSON.stringify(currentKnowledge)}` as an uncached tail user message on the reflection fork. At `#1115`'s empty `v0` store, reflections wrote `985–2,091` `cacheWrite` tokens (admission means `$0.0065` in A02 and `$0.0071` in A01; individual calls `$0.0046–$0.0099`); by `#1128` A02–A03 (`v15`–`v19`, `87–106` active facts), reflections wrote **`24,052–30,381` `cacheWrite` tokens** (`$0.0325–$0.0418`/call; A02 mean `$0.0359`/call, `5.5×` `#1115` A02's mean). Compounding this, `cut_pending` never resets `decisions` ([host.mjs:2034, 2433](../../tools/player_host/host.mjs#L2034)), producing **`7` back-to-back `cut_pending` → `decision_interval` reflection pairs `2–6` player requests apart in `#1128`** (`0/7` `cut_pending` reflections changed any node), while reserving foreground `unpriced_request_usd` (`$0.4096`) per prospective call against the `$0.75` sub-cap halted reflections once cumulative spend crossed `$0.3404` (leaving `$0.3914` unspent in `#1128` A02).
- **Strategic Boards preserved narrative continuity across cuts/handoffs/Resumes, but `84–87%` of applied reflections were situation-only churn with `0` `state_key` pins:** Opening empty (until first reflection, or in `#1104` until handoff after `8` discarded reflections), populated actor endpoints across `#1104`, `#1115`, and `#1128` stayed at **`1–3` flat leaf nodes** (depth `1`, `join: null`), with zero subgoal decomposition, zero `after` edges, zero `re-band`, zero gameplay-reflection `blocked` nodes (only terminal `player_finish` Quit-uncertainty blockers), and **`0` `state_key` pins** (`premise_degraded` fired `0` times across all of Wave 2). Only `3/19` (`15.8%`) applied reflections in `#1115` and `3/23` (`13.0%`) in `#1128` mutated any node (`10/10` in `#1128` A02 had `changed_nodes == 0`).
- **Repeated shelter recipe checks and recurring setup filter episodes stood out in Wave 2 stalls:** In `#1128`, the four largest in-play stalls (`29`, `22`, `21`, `20` decisions; `$0.6098` across their inclusive request ranges) accounted for **`92/379` out-of-play decisions** and **`85/299` UI decisions**, alongside `102` summed shelter-recipe intent checks across five un-deduplicated categories (`25` shovel/digging, `26` hammer/steel/billet, `24` fire-ring, `20` pot/boiling, `7` lockpick). Separately, the starting-location filter-entry trap recurred across **all three Wave 2 runs** (`#1128` `32` setup decisions, `$0.1007`, and `#1115` `21` setup decisions, `$0.0655`, both full setup episodes including character editing; `#1104` filter episode across `29` player requests `19–50`, `$0.2294`, evaluator decision count and rank unreported out of `38` admission setup decisions).
- **`58/58` player large rewrites (`cacheWrite > 30,000`) coincided with same-request image-block evictions, `0` with cuts or live updates:** Across `#1084`, `#1104`, `#1115`, and `#1128`, all `58/58` player responses exceeding `30,000` `cacheWrite` tokens immediately followed an image-block eviction (`7` in `#1115` also followed a reflection; independent cost was not isolated on those `7`), accounting in `#1128` for `$0.71883250` in cache-write charges across `16` eviction responses (`$0.78113295` = `19.72%` of `#1128` player+reflection spend across all `17` `>30k` responses including A03's reflection tail), while `0` immediately followed applied cuts, live knowledge updates, or actor openings.
- **Systemic `ruleset` omission in `#1128 v19`, tight `8`-request hygiene sequence, and repeated closeout rating bursts:** `101/139` facts in `#1128 v19` (`100` world-bound + `1` game-only `trade-mark-item-controls`, vs. `0/107` in `#1104 v17`) omitted `ruleset: standard`, so `StoreSupport.for_owner` ([temporal.py:682](../../harness/curator/temporal.py#L682)) built an owner context without `ruleset` and `review()` ([temporal.py:656-657](../../harness/curator/temporal.py#L656-L657)) seeded `needs_review: true` on `3/4` syntheses in store (`2/3` cleared in `delivered-knowledge.json`; `carried-rocks-versus-dirt-fire-ring` still failed temporally). On an `8`-request budget with read-tool refusal at `80%` ([tools/curator_host/host.mjs:105, 344](../../tools/curator_host/host.mjs#L344)), A02's `hygiene-c5d58cf7` spent requests `1–5` investigating (`34` `read_file` calls = `50,617 B`), wrote on request `6`, failed `validate_submission` on request `7`, and overwrote on request `8` with no remaining turn to validate or `finish`. Meanwhile, `77.36%` (`82/106`) of active `v19` facts sat past the 24-fact briefing cap, both `player_hint` calls (`#1128` and `#1104`) showed matching published facts after curator `tools.jsonl`/frame reads, and all three `#1128` closeouts re-queried and re-read creation frame `-1803` because `mara-starting-build` omitted exact Summary ratings.

[Wave 2 `#1128` record](2026-12-01-wave2-live-validation-1128.md) · [`#1115` record](2026-12-01-wave2-live-validation-1115.md) · [`#1104` record](2026-12-01-wave2-live-validation-1104.md) · [`#1084` record](2026-11-29-post-wave-s2-live-validation-1084.md) · [`#1060` deep dive](2026-11-28-continuous-memory-behavioral-deep-dive-1060.md) · [Curator remediation `#1136`](https://github.com/CVX-Hull/enactive/issues/1136) · [Parent `#387`](https://github.com/CVX-Hull/enactive/issues/387) · [Spectator `#1133`](https://github.com/CVX-Hull/enactive/issues/1133)

---

## 1. Cross-campaign gameplay efficiency, stalls, and large-rewrite attribution

### Headline comparison (`#1060`, `#1084`, `#1104`, `#1115`, `#1128`)

Campaign totals pool eligible decisions from `data/evaluation/run-metrics.jsonl` and `data/evaluation/runs.jsonl`, take the maximum recorded stall, and divide total ledger spend by summed evaluator cost denominators. Large rewrites is the spend share on responses with `cacheWrite > 30,000` tokens. Prompt cache read is `cacheRead / (input + cacheRead + cacheWrite)` across completed responses (not recomputed for `#1060`).

| Campaign | Admissions | Game h | Decisions | Setup | Long activities (count / h) | Out of play | UI | Interruptions | Longest stall | `$/dec` | Large rewrites | Prompt cache read |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `#1060` (`player-host/13`) | 4 (`1+3`) | `68.77` | `1,001` | `28` | `35 / 64.41 h` | `72.46%` | `52.31%` | `20.25%` | `17` | `$0.005268` | `15.99%` | — |
| `#1084` (`player-host/13`) | 2 | `55.63` | `764` | `20` | `34 / 52.31 h` | `66.71%` | `51.62%` | `15.09%` | `24` | `$0.005524` | `15.33%` | `94.74%` |
| `#1104` (`player-host/14`) | 2 (`A2: 0 dec`) | `6.78` | `504` | `38` | `5 / 5.42 h` | `65.30%` | `48.92%` | `16.38%` | `21` | `$0.007924` | `38.28%` | `93.63%` |
| `#1115` (`player-host/14`, `v0`) | 2 | `2.67` | `595` | `23` | `1 / 0.96 h` | `53.85%` | `43.01%` | `10.84%` | `21` | `$0.006451` | `25.99%` | `94.96%` |
| `#1128` (`player-host/14`, `v19`) | 3 | `22.45` | `557` | `34` | `12 / 21.21 h` | `72.47%` | `57.17%` | `15.30%` | `29` | `$0.007073` | `19.72%` | `93.44%` |

- **Why `#1084` reached `55.63 h` vs. `#1128`'s `22.45 h`:** Long activities (`34` totaling `52.31 h` in `#1084` — `31` in A02 alone — vs. `12` totaling `21.21 h` in `#1128`) explain **`31.10 h` of the `33.18 h` gap**. `#1128` also spent `5.55` percentage points more eligible decisions in UI (`57.17%` vs. `51.62%`) and paid `+$0.00155/decision` (`+28.0%`) above `#1084`, alongside `$0.544` in reflection spend and eviction rewrites.

### Top stalls and UI-friction root causes (`#1128`, `#1115`, `#1104`)

| Campaign / actor | Request range | Decisions / requests | Inclusive-range USD | Observed failure mode |
| --- | --- | ---: | ---: | --- |
| `#1128` A01/001 | `2–39` | `32` setup dec | `$0.1007` | Starting-location filter trap (numeric entry landed in filter, repeated clearing/cancel) + removing 6 skill-granting backgrounds. |
| `#1128` A02/001 | `9–42` | `29` dec | `$0.1727` | Repeated shovel, digging-quality, pot, hammer, construction, and lockpick recipe searches (+ 4 knowledge queries). |
| `#1128` A01/001 | `118–142` | `22` dec | `$0.1507` | Wield/drop prompts into water/pot/hammer recipe searches, retained filter replacement, `player_hint`, map check, crafting reopen. |
| `#1128` A02/001 | `171–196` | `21` dec | `$0.1514` | Rechecked shovel, digging, boiling, and hammering filters, map/knowledge queries, then keybinding search and Save & Quit. |
| `#1128` A02/001 | `102–123` | `20` dec | `$0.1350` | Post-cold-night browsing of bedding, clothing, hammer, steel, fire ring, shovel, lockpick, and needle recipes (ended crafting needle). |
| `#1128` A02/001 | `48–67` | `18` dec | `$0.1529` | Repeatedly reopened trade UI and declined empty confirmations before trading 1 burdock for Sid's bandage. |
| `#1115` A01/001 | `2–28` | `21` setup dec | `$0.0655` | Character editor + accidental starting-location filter recovery (same trap as `#1104` and `#1128`). |
| `#1115` A01/002 | `82–102` | `21` dec | `$0.2262` | Digging/tinder/bed recipe navigation into practice tabs and carving-stick item selection. |
| `#1104` A01/001 | `19–50` | `29` player reqs *(dec count/rank unreported)* | `$0.2294` | Starting-location filter stuck on a retained digit; cursor, backspace, word-delete, and source-read retries before cancel/select. |

### Large-rewrite (`cacheWrite > 30,000`) association

Across `#1084`, `#1104`, `#1115`, and `#1128`, **`65` completed responses** exceeded `30,000` `cacheWrite` tokens: **`58` player responses immediately followed a same-request image-block eviction** (`7` of `#1115`'s `18` also followed a reflection; independent cost on those `7` was not isolated), **`7` were reflection tail writes** (`6` in `#1104` A01, `1` in `#1128` A03 at `30,381` tokens), and **`0`** immediately followed an applied context cut, a live knowledge update, or an actor opening.

| Campaign | Player / reflection `>30k` count | Co-occurring host event | Response spend USD | Cache-write charge USD |
| --- | --- | --- | ---: | ---: |
| `#1084` (A01–A02) | `14 / 0` | `14` image evictions | `$0.64852400` | `$0.63566000` |
| `#1104` (A01–A02) | `17 / 6` | `17` image evictions, `6` reflection tails | `$1.53200105` | `$1.50091500` |
| `#1115` (A01–A02) | `18 / 0` | `18` image evictions (`7` also after a reflection) | `$1.00080345` | `$0.98383875` |
| `#1128` (A01–A03) | `16 / 1` | `16` image evictions, `1` reflection tail (A03) | `$0.78113295` | `$0.75680875` |

In `#1128`, those `17` responses accounted for **`19.72%` of total player+reflection spend** (`$0.001395` of `$0.007073` per evaluator decision), with `$0.71883250` in cache-write charges on the `16` image-eviction responses alone.

---

## 2. Strategic Board evolution, async reflections, and survival steering

### Flat umbrella Boards, situation-only churn, and `0` `state_key` pins

Whereas `#1084`'s pre-Wave 2 `player_agenda` was called `0` times across `874` requests, Wave 2's host-owned Strategic Board (`player-working-state/1`) opened empty and became populated once reflections or lifecycle handoffs ran (`#1104` created its first `3` nodes at handoff after `8` discarded reflections; `#1128` created `b1`–`b3` at A01 `request-21`, moved `b2` to `in_progress` at `request-43`, ended A01 with `2` active / `0` tombstones, ended A02 with `1` active / `1` tombstone after `b3` acquired a Quit blocker and source ref `-6260` at `finish`, and ended A03 with `2` active / `2` tombstones). At populated actor endpoints across all three campaigns, active nodes stayed at **`1–3` flat leaf nodes** (depth `1`, `join: null`, zero subgoal decomposition, zero `after` edges, zero `re-band`, zero gameplay-reflection `blocked` leaves):

| Campaign / actor | Applied / total refls | `changed_nodes > 0` | `changed_nodes == 0` (situation-only) | Mean cost / refl | `cacheWrite` range | Exhaustion / skip cause |
| --- | --- | ---: | ---: | ---: | --- | --- |
| `#1104` A01/001 | `0 / 8` (`8` discarded) | `0` | `0` | `$0.0471` | `20,875–55,535` | Sub-cap (`$0.3767 + $0.4096 > $0.75`); A01/002 `reflection: null` |
| `#1115` A01/001 | `10 / 12` (`1` unch, `1` disc) | `2` (`20.0%`) | `8` (`80.0%`) | `$0.0071` | `985–2,091` | `max_requests: 12` hit at req 212; A01/002 `reflection: null` |
| `#1115` A02/001 | `9 / 9` | `1` (`11.1%`) | `8` (`88.9%`) | `$0.0065` | `1,561–1,900` | Did not exhaust (`185` player reqs) |
| `#1128` A01/001 | `12 / 12` | `2` (`16.7%`) | `10` (`83.3%`) | `$0.0120` | `985–11,838` | `max_requests: 12` hit at req 172 (`9` skips); A01/002 `reflection: null` |
| `#1128` A02/001 | `10 / 10` | `0` (`0.0%`) | `10` (`100.0%`) | `$0.0359` | `24,052–27,910` | Sub-cap (`$0.3586 + $0.4096 > $0.75`, `$0.3914` unspent, `2` skips) |
| `#1128` A03/001 | `1 / 1` | `1` (`100%`) | `0` (`0.0%`) | `$0.0418` | `30,381` | Short admission (`43` player reqs) |

Three concrete code-level mechanisms stood out behind reflection cost, churn, and ref sparsity:

1. **Conditional uncached full-knowledge tail payload ([host.mjs:1621-1624](../../tools/player_host/host.mjs#L1621-L1624)):** Whenever `currentKnowledge.facts.length + articles.length > 0` and `fits(...)` allows (otherwise falling back to `openingBriefing(...)`), the host appends `Current knowledge: ${JSON.stringify(currentKnowledge)}` as an uncached tail user message on the reflection fork. In `#1115` (`v0`, `0` facts), reflections fell back to the empty briefing (`985–2,091` `cacheWrite` tokens; individual calls `$0.0046–$0.0099`, admission means `$0.0065–$0.0071`). In `#1128` A01 (from empty knowledge through `v5`, before `v11` arrived later), `cacheWrite` grew across `985–11,838` tokens (`$0.0044–$0.0197`/call); by `#1128` A02–A03 (`v15`–`v19`, `87–106` active facts), every reflection wrote `24,052–30,381` `cacheWrite` tokens (`$0.0325–$0.0418`/call; A02 mean `$0.0359`/call, `5.5×` `#1115` A02's mean).
2. **Uncoordinated `cut_pending` + `decision_interval` triggers & coarse per-call sub-cap reservation ([host.mjs:1547, 2034, 2433](../../tools/player_host/host.mjs#L2034)):** `cut_pending` never resets `decisions`, so all `4/4` executed `cut_pending` reflections in `#1128` A01 and `3/3` in A02 (`7` pairs in `#1128`) fired `2–6` player requests before a `decision_interval` reflection. Across `#1115` + `#1128` combined, `10` executed `cut_pending` reflections produced `1` `changed_nodes > 0`, `8` `changed_nodes == 0`, and `1` `unchanged` (`0/7` node changes in `#1128`). Meanwhile, reserving foreground `unpriced_request_usd` (`$0.4096`) per prospective call against the `$0.75` sub-cap halted reflections once cumulative spend crossed `$0.3404`, leaving `$0.3914` unspent in `#1128` A02 (`$0.3586` spent across `10` calls).
3. **Wire-focused reflection prompt & sticky empty `refs` ([host.mjs:1589-1615](../../tools/player_host/host.mjs#L1589-L1615)):** Although line `1593` says `"If nothing changes"`, the prompt defines JSON syntax (`base_revs`, `state_key` `track`) without behavioral guidance on *what* makes a `situation` update worth recording vs. returning `noChange`, *why* to decompose umbrella goals, *when* to mark verified local dead-ends `blocked` with `stop_when`/`recheck_when` cues, or *what* `state_key` pins unlock (`boardSeeds`, premise staleness badges, `premise_degraded` triggers). In `#1128` A01, `b2` was created at `request-21` (`v0`, `refs: []`), moved to `in_progress` at `request-43`, and then kept `refs: []` through A02 `finish` even after `16–17` `state_key`s were published (`b3` gained source ref `-6260` only as an A02 `finish` Quit blocker). Across all three campaigns, `state_key` pins remained **`0`** (`#1104`: `11` keys; `#1115`: `0` keys; `#1128`: `17` keys).

### Strategic wins vs. persistent blind spots

- **Verified wins:** Mid-field rock-gathering handoff continuity in `#1128` (`17/20` → `20/20` rocks in `12` requests after `A01 001→002` handoff); threat/objective preservation without curated knowledge in `#1115` (`v0` curator failed, yet Board `situation` kept Rowan away from the zombie-soldier shelter across handoff and Resume); multi-admission bench-sleep → needle-crafting → 2nd-curtain teardown arc and motel-zombie avoidance in `#1128`; and autonomous retirement of A02's carried Quit blocker `b3` in `#1128` A03 (`request-21`, opening `b4` pinned to two `v19` `fact_id`s).
- **Persistent blind spots:** Without `blocked` leaves or `after` prerequisite edges, Mara Vale spent `~60+` decisions collecting 20 rocks for a fire ring after already confirming `digging 1` and a boiling vessel were missing, tallied `102` summed shelter-recipe intent checks across five un-deduplicated categories in A01–A03, and still drank untreated toilet water twice without leaving the shelter's immediate edge to scavenge a boiling vessel or digging tool (making `blocked`-prerequisite cues a direct offline replay hypothesis for reducing repeat recipe loops). Intermediate Board mutations and situation text between actor boundaries also remain opaque in `host.jsonl` (`working-state-commit` logs only scalar counts/SHA-256 while `knowledge-delivery` strips the Board at [host.mjs:1146](../../tools/player_host/host.mjs#L1146)), leaving cut-boundary Board text unavailable for post-hoc review without raw replay (and contributing to the unverified intermediate cut-digest gap recorded in [`2026-12-01-wave2-live-validation-1128.md`](2026-12-01-wave2-live-validation-1128.md)).

---

## 3. `curator-knowledge/6` store quality, hygiene limits, and retrieval utility

### Cross-generation store comparison (`#1060 v39`, `#1104 v17`, `#1128 v19`)

| Metric | `#1060 v39` (published audit) | `#1104 v17` | `#1128 v19` |
| --- | ---: | ---: | ---: |
| Total / active / ended facts | `243` / `131` / `101` *(11 unaccounted for in published counts)* | `107` / `88` / `19` *(+4 active articles)* | `139` / `106` / `33` |
| Retirement share | `41.6%` | `17.76%` | `23.74%` |
| `statement_kind` mix | *(full mix unpublished; ended: `81` state, `20` synth)* | `44` obs, `31` out, `29` state, `3` synth | `55` obs, `30` out, `50` state, `4` synth |
| Distinct `state_key` / longest chain | `52` / `23` (`rowan-vale`) | `11` / `11` (`morgan-position`) | `17` / `12` (`mara-vale`, `mara-condition`) |
| Facts with `when` / `derived_from_history` | `1` boilerplate example reported *(total & history unpublished)* | `0` / `0` | `10` / `2` |
| `needs_review` (store / delivered) | *(unpublished)* | `1` / `1` | `3` / `1` |
| Missing `ruleset: standard` | *(unpublished)* | `0` | **`101`** (`100` world-bound + `1` game-only `trade-mark-item-controls`) |
| Omitted by 24-fact briefing cap | `83/115` unlisted top-level records at `v37` | `64/88` (`72.73%`) active facts | `82/106` (`77.36%`) active facts |

### Systemic `needs_review` scope mismatch and `hygiene-c5d58cf7` request-limit sequence

1. **`StoreSupport.for_owner` scope mismatch ([temporal.py:13, 496, 642, 656-657, 682](../../harness/curator/temporal.py#L656-L657)):** Because `100` world-bound `#1128 v19` facts (plus game-only `trade-mark-item-controls`) omitted `ruleset: standard`, `StoreSupport.for_owner` builds an owner resolver context without `ruleset`. Whenever a world-bound synthesis depends on a `ruleset: standard` premise, `_match` returns unknown, `resolve` returns `uncertain` before checking dates, and the link loop (`temporal.py:652–657`) seeds `needs_review: true` on non-`ok` support (`3/4` `v19` syntheses had this shape in `facts.jsonl`). In `delivered-knowledge.json`, `shelter-water-crafting-obstacles` and `curtain-salvage-makeshift-bed-gap` cleared to `false` (inferred from sealed outputs and resolver behavior to reflect evaluation with the admitted `standard` ruleset available), while `carried-rocks-versus-dirt-fire-ring` stayed `true` because its step-`286` link to step-`197` `dirt-fire-ring-construction` omitted `use_citations` (the same temporal defect seen on `#1104 v17`'s `shelter-string-pipe-hammer-and-pot-gap`).
2. **Observed `hygiene-c5d58cf7` abort sequence (`8/8` requests, `$0.02896`, `36.4 s` of `120 s`):** In [tools/curator_host/host.mjs:105, 126, 339, 344](../../tools/curator_host/host.mjs#L344), budget warnings fire at `50%` and read-tool refusal fires at `80%` (line `344`). On an `8`-request budget, those thresholds permitted `c5d58cf7` to spend requests `1–5` investigating (`34` `read_file` calls = `50,617 B` + `5` `run_workbench` calls, `$0.02205`), write on request `6`, fail `validate_submission` (`all_passed: false`) on request `7`, and overwrite the draft on request `8` with no remaining turn to validate or `finish` (`$0.02896` of `$0.17`; request ceiling bound first). The accepted passes (`#1128` `deeb190d`, write at `5`, passed validation at `6`, finished at `7/8`, `$0.02140`; `#1104` `3e509488`, write at `6`, passed validation at `7`, finished at `8/8`, `$0.02459`) passed their first validations.

### Player retrieval utility vs. waste (`#1128` and `#1104`)

| Run | Queries (`A` in-play / `B` closeout / `C` zero-hit, repeat, unused / `D` missed `v19`) | Current reads (`A` / `B` / `C`) | `player_source` (`A` / `B`) | `history_*` reads |
| --- | --- | --- | --- | ---: |
| `#1128` | `43` (`17 A` / `5 B` / `19 C` / `2 D`) | `16` (`12 A` / `3 B` / `1 C`) | `5` (`2 A` / `3 B`) | `0` |
| `#1104` | `16` (`8 A` / `5 B` / `3 C` / `0 D`) | `7` (`1 A` / `6 B` / `0 C`) | *(not audited)* | `0` |

- **Current reads were highly productive (`12/16` in-play in `#1128`); queries had `44%` waste (`19/43` `C`):** Both `#1128` `D` misses (`brazier` at `v11`, `plant fiber` at `v17`) were publication lag rather than ranking bugs (`brazier-sheet-metal-recipe` arrived at `v16`; `heavy-duty-thread` at `v18`). Repeat closeout bursts accounted for `5` queries, `3` reads, and `3/5` `player_source` reads in `#1128` (every admission re-read `-1803.png` because `mara-starting-build` omitted exact Summary ratings).
- **Curator `player_hint` uptake:** Both hints (`#1128` `1a25e6e9…` waterpot search; `#1104` `f35712dd…` pipe/strings/metal gap) were followed by curator reads of `tools.jsonl`, inspection of the exact cited frames (`-4202` in `#1128`), and matching published facts (`v5` in `#1128`, `v16` in `#1104`; whether the hint itself drove publication is inferred from the sealed traces).
- **Zero `history_*` reads in `#1104` and `#1128`:** Observed player lookups sought current recipes, routes, resources, or durable creation evidence; curators did read `knowledge/origins/` during hygiene (`#1115` was outside Explorer C's authorized scope).

### Curation economics (all settled curator requests, plus live-window averages)

Totals below cover **all settled curator requests (live + hygiene/grooming)**. Exact `#1060` token counts are unpublished in the cited record (its table cells report published spend shares instead of token counts).

| Run | Settled reqs (all) | `cacheWrite` (tok or `#1060` spend % / USD) | `cacheRead` (tok or `#1060` spend % / USD) | `output` (tok or `#1060` spend % / USD) | Cache hit | Total USD (live + hygiene/groom) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `#1104` (`v0`→`v17`) | `137` (`129` live + `8` hyg) | `593,462` / `$0.370914` | `3,874,020` / `$0.096851` | `77,547` / `$0.193868` | `86.71%` | `$0.661837250` (`$0.6372` + `$0.0246`) |
| `#1128` (`v0`→`v19`) | `161` (`146` live + `15` hyg) | `697,118` / `$0.435699` | `4,957,336` / `$0.123933` | `106,540` / `$0.266350` | `87.66%` | `$0.826223650` (`$0.7759` + `$0.0504`) |
| `#1060` (`v0`→`v39`, pub.) | `300` | `54.4%` spend / `$0.8082` | `15.9%` spend / `$0.2371` | `29.7%` spend / `$0.4408` | `87.99%` | `$1.4866` (`$1.2946` + `$0.1920`) |

- **Live-window averages:** In `#1104`, `13` live attempts averaged `$0.0490` (`$0.0382` first window → `$0.0563` last publishing window, `+47.43%`). In `#1128`, `14` live attempts averaged `$0.0554` (`$0.0591` excluding the 1-step tail; A01 full-size `$0.0596`, A02 full-size `$0.0576`; endpoint cost rose `+46.02%` from `$0.0455` (`v1`+`v2`) to `$0.0665` (`v17`→`v19`) while per-admission averages showed no monotonic increase as the store grew to `139` facts).

---

## 4. Prioritized `$0` action items

1. **Fix reflection tail cache-write blowup, trigger double-firing, and coarse per-call sub-cap reservation (`tools/player_host/host.mjs`):** Replace the conditional uncached `JSON.stringify(currentKnowledge)` tail dump (`host.mjs:1621-1624`) with a compact delta/ID index; reset `decisions` when `cut_pending` starts a reflection (`host.mjs:2034, 2433`); and replace the `$0.4096` foreground reservation bound on reflections (`host.mjs:1547`) with a reflection-sized bound.
2. **Add Strategic Board steering, `blocked`-prerequisite cues, `state_key` pinning, and `noChange` discipline (`tools/player_host/host.mjs`, `docs/player-guide.md`):** Guide reflections on what makes a `situation` update worth recording vs. returning `noChange`, how to decompose umbrellas into subgoals with `after` edges, how to mark verified local dead-ends `blocked` with `stop_when`/`recheck_when` cues (as a replay hypothesis to cut repeat shelter recipe checks), how/why to pin `state_key`s/`fact_id`s, and include a starting-location filter-recovery pattern for the recurring `#1104`/`#1115`/`#1128` setup trap.
3. **Expand `#1136` curator hygiene & store-scope follow-ups (`harness/curator/temporal.py`, `tools/curator_host/host.mjs`):** Alongside `#1136`'s already-filed `#1120` defects (`mara-vale` window alignment and cross-window synthesis `use_citations`, filed from [`2026-12-01-wave2-live-validation-1128.md`](2026-12-01-wave2-live-validation-1128.md); Explorer C did not re-audit `#1136`'s issue text), address the `ruleset: standard` omission (`100` world-bound facts + `1` game-only fact in `#1128 v19`, leaving `StoreSupport.for_owner` without `ruleset` so `review()` seeds store-side `needs_review: true`), give `8`-request hygiene passes a `4`-request investigation budget so a failed first validation leaves room to validate and finish inside `max_requests: 8`, and carry exact Summary build ratings into creation facts/closeout to eliminate repeated `-1803` re-read bursts.
4. **Replay image-block eviction prefix preservation (`tools/player_host/host.mjs`):** Measure the first changed prefix part across `#1128`'s `16` eviction rewrites (`$0.7188` in eviction cache-write charges; `$0.7811` = `19.72%` of `#1128` player+reflection spend across all `17` `>30k` responses) to test whether projection can preserve more of the cached prefix while keeping latest observations and source references.
5. **Intermediate Strategic Board telemetry observability (align with `#1133`):** Emit compact applied reflection `ops` / node diff summaries (and verifiable cut-boundary Board digest hooks) in `host.jsonl` so intermediate Board evolution is inspectable in the spectator and verifiable across every cut.
