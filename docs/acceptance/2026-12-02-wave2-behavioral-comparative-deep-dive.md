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
- **One line in `host.mjs` caused `#1128`'s `5.5×` reflection cost jump and cache-hit drop (`96.30%` → `72.30%` / `52.72%` in A03):** At [host.mjs:1621](../../tools/player_host/host.mjs#L1621), whenever `currentKnowledge.facts.length + articles.length > 0`, the host appends `Current knowledge: ${JSON.stringify(currentKnowledge)}` as an uncached tail user message on every reflection fork. At `#1115`'s empty `v0` store, reflections wrote `985–2,091` `cacheWrite` tokens (`$0.0065–$0.0071`/call); by `#1128` A02–A03 (`v15`–`v19`, `87–106` active facts), every reflection paid full `cacheWrite` on **`24,052–30,381` tokens (`$0.0325–$0.0418`/call)**. Compounding this, `cut_pending` never resets `decisions` ([host.mjs:2034, 2433](../../tools/player_host/host.mjs#L2034)), causing **`10` back-to-back reflection pairs `2–6` player requests apart**, while reserving foreground `unpricedBound` (`$0.4096`) against the `$0.75` sub-cap froze reflections once cumulative spend crossed `$0.3404` (`55%` of the sub-cap locked out).
- **Strategic Boards preserved narrative continuity across cuts/handoffs/Resumes, but `84–87%` of applied reflections were situation-only churn with `0` `state_key` pins:** All three Wave 2 runs stayed at **2–3 flat leaf nodes** (`8–13%` of the 24-node ceiling), with zero subgoal decomposition, zero `after` edges, zero `re-band`, zero gameplay `blocked` nodes (only terminal native-Quit uncertainty), and **`0` `state_key` pins** (`premise_degraded` fired `0` times across all of Wave 2). Only `3/19` (`15.8%`) applied reflections in `#1115` and `3/23` (`13.0%`) in `#1128` mutated any node (`10/10` in `#1128` A02 had `changed_nodes == 0`).
- **Missing `blocked` prerequisite cues drove `#1128`'s worst stalls and `57.17%` UI share:** In `#1128`, Mara Vale repeated **`102` dead-end shelter recipe checks** (`25` shovel/digging, `26` hammer/steel/billet, `24` fire-ring, `20` pot/boiling, `7` lockpick). The four largest in-play stalls (`29`, `22`, `21`, `20` decisions = `$0.61` burned) accounted for **`92/379` out-of-play decisions** and **`85/299` UI decisions**. Separately, the starting-location filter-entry trap recurred across **all three Wave 2 runs** (`#1104`, `#1115`, `#1128`: `21–38` setup decisions, `$0.07–$0.23` each).
- **`100%` of player large rewrites (`58/58`) came from image-block evictions, `0` from cuts or live updates:** Across `#1084`, `#1104`, `#1115`, and `#1128`, `58/58` player responses exceeding `30,000` `cacheWrite` tokens immediately followed image evictions (`$0.71883250` in `#1128` cache-write charges across `16` eviction responses; `$0.78113295` = `19.72%` of `#1128` player+reflection spend across all `17` `>30k` responses including A03's reflection tail), and `0` followed applied cuts, live knowledge updates, or actor openings.
- **Systemic `ruleset` omission in `#1128 v19`, tight `8`-request hygiene budget, and repeated closeout rating bursts:** `101/139` facts in `#1128 v19` (`100` world-bound + `trade-mark-item-controls`, vs. `0/107` in `#1104 v17`) omitted `ruleset: standard`, causing `StoreSupport.for_owner` ([temporal.py:682](../../harness/curator/temporal.py#L682)) to flag `3/4` syntheses `needs_review: true` in store (`2/3` cleared in delivery; `carried-rocks-versus-dirt-fire-ring` still failed temporally). A02's `hygiene-c5d58cf7` aborted at `8/8` requests (`34` `read_file` calls in requests `1–5`) because read-tool refusal only triggers at `80%` (leaving zero retry room after a failed `validate_submission` on request `7`). Meanwhile, `77.36%` (`82/106`) of active `v19` facts sat past the 24-fact briefing index cap, both `player_hint` calls (`#1128` and `#1104`) showed curator uptake, and all three `#1128` closeouts re-queried and re-read creation frame `-1803` because `mara-starting-build` omitted exact Summary ratings.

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

- **Why `#1084` reached `55.63 h` vs. `#1128`'s `22.45 h`:** Long activities (`34` totaling `52.31 h` in `#1084` — `31` in A02 alone — vs. `12` totaling `21.21 h` in `#1128`) explain **`31.10 h` of the `33.18 h` gap**. `#1128` also spent `5.55` percentage points more eligible decisions in UI (`57.17%` vs. `51.62%`) and paid `+$0.00155/decision` (`+28.0%`) above `#1084`, driven by reflection overhead (`$0.544`) and eviction rewrites.

### Top stalls and UI-friction root causes (`#1128`, `#1115`, `#1104`)

| Campaign / actor | Request range | Decisions | USD | Observed failure mode |
| --- | --- | ---: | ---: | --- |
| `#1128` A01/001 | `2–39` | `32` setup | `$0.1007` | Starting-location filter trap (numeric entry landed in filter, repeated clearing/cancel) + removing 6 skill-granting backgrounds. |
| `#1128` A02/001 | `9–42` | `29` | `$0.1727` | Repeated shovel, digging-quality, pot, hammer, construction, and lockpick recipe searches (+ 4 knowledge queries). |
| `#1128` A01/001 | `118–142` | `22` | `$0.1507` | Wield/drop prompts into water/pot/hammer recipe searches, retained filter replacement, `player_hint`, map check, crafting reopen. |
| `#1128` A02/001 | `171–196` | `21` | `$0.1514` | Rechecked shovel, digging, boiling, and hammering filters, map/knowledge queries, then keybinding search and Save & Quit. |
| `#1128` A02/001 | `102–123` | `20` | `$0.1350` | Post-cold-night browsing of bedding, clothing, hammer, steel, fire ring, shovel, lockpick, and needle recipes (ended crafting needle). |
| `#1128` A02/001 | `48–67` | `18` | `$0.1529` | Repeatedly reopened trade UI and declined empty confirmations before trading 1 burdock for Sid's bandage. |
| `#1115` A01/001 | `2–28` | `21` setup | `$0.0655` | Character editor + accidental starting-location filter recovery (same trap as `#1104` and `#1128`). |
| `#1115` A01/002 | `82–102` | `21` | `$0.2262` | Digging/tinder/bed recipe navigation into practice tabs and carving-stick item selection. |
| `#1104` A01/001 | `19–50` | `29` reqs | `$0.2294` | Starting-location filter stuck on a retained digit; cursor, backspace, word-delete, and source-read retries before cancel/select. |

### Large-rewrite (`cacheWrite > 30,000`) attribution

Across `#1084`, `#1104`, `#1115`, and `#1128`, **`65` completed responses** exceeded `30,000` `cacheWrite` tokens: **`58` player responses immediately followed image-block evictions** (`39/20`), **`7` were reflection tail writes** (`6` in `#1104` A01, `1` in `#1128` A03 at `30,381` tokens), and **`0`** immediately followed an applied context cut, a live knowledge update, or an actor opening.

| Campaign | Player / reflection `>30k` count | Attribution | Response spend USD | Cache-write charge USD |
| --- | --- | --- | ---: | ---: |
| `#1084` (A01–A02) | `14 / 0` | `14` image evictions | `$0.64852400` | `$0.63566000` |
| `#1104` (A01–A02) | `17 / 6` | `17` image evictions, `6` reflection tails | `$1.53200105` | `$1.50091500` |
| `#1115` (A01–A02) | `18 / 0` | `18` image evictions (`7` also after a reflection) | `$1.00080345` | `$0.98383875` |
| `#1128` (A01–A03) | `16 / 1` | `16` image evictions, `1` reflection tail (A03) | `$0.78113295` | `$0.75680875` |

In `#1128`, those `17` responses accounted for **`19.72%` of total player+reflection spend** (`$0.001395` of `$0.007073` per evaluator decision), with `$0.71883250` in cache-write charges from the `16` image evictions alone.

---

## 2. Strategic Board evolution, async reflections, and survival steering

### Flat umbrella Boards, situation-only churn, and `0` `state_key` pins

Whereas `#1084`'s pre-Wave 2 `player_agenda` was called `0` times across `874` requests, Wave 2's host-owned Strategic Board (`player-working-state/1`) was always populated — yet remained structurally minimal across all three campaigns (`2–3` flat leaf nodes, depth `1`, `join: null`, zero subgoal decomposition, zero `after` edges, zero `re-band`, zero gameplay `blocked` leaves):

| Campaign / actor | Applied / total refls | `changed_nodes > 0` | `changed_nodes == 0` (situation-only) | Avg cost / refl | `cacheWrite` range | Exhaustion / skip cause |
| --- | --- | ---: | ---: | ---: | --- | --- |
| `#1104` A01/001 | `0 / 8` (`8` discarded) | `0` | `0` | `$0.0471` | `20,875–55,535` | Sub-cap (`$0.3767 + $0.4096 > $0.75`); A01/002 `reflection: null` |
| `#1115` A01/001 | `10 / 12` (`1` unch, `1` disc) | `2` (`20.0%`) | `8` (`80.0%`) | `$0.0071` | `985–2,091` | `max_requests: 12` hit at req 212; A01/002 `reflection: null` |
| `#1115` A02/001 | `9 / 9` | `1` (`11.1%`) | `8` (`88.9%`) | `$0.0065` | `1,561–1,900` | Did not exhaust (`185` player reqs) |
| `#1128` A01/001 | `12 / 12` | `2` (`16.7%`) | `10` (`83.3%`) | `$0.0120` | `985–11,838` | `max_requests: 12` hit at req 172 (`9` skips); A01/002 `reflection: null` |
| `#1128` A02/001 | `10 / 10` | `0` (`0.0%`) | `10` (`100.0%`) | `$0.0359` | `24,052–27,910` | Sub-cap (`$0.3586 + $0.4096 > $0.75`, `2` skips) |
| `#1128` A03/001 | `1 / 1` | `1` (`100%`) | `0` (`0.0%`) | `$0.0418` | `30,381` | Short admission (`43` player reqs) |

Three concrete code-level mechanisms drove reflection cost, churn, and ref sparsity:

1. **Uncached full-knowledge tail dump ([host.mjs:1621](../../tools/player_host/host.mjs#L1621)):** Appending `Current knowledge: ${JSON.stringify(currentKnowledge)}` as a tail message invalidates the reflection suffix whenever the store is non-empty, scaling `cacheWrite` linearly with store size (`985` → `30,381` tokens) and driving reflection cost up `5.5×` from `#1115` (`v0`) to `#1128` A02–A03 (`v15`–`v19`).
2. **Uncoordinated `cut_pending` + `decision_interval` triggers & coarse sub-cap reservation ([host.mjs:1547, 2034, 2433](../../tools/player_host/host.mjs#L2034)):** `cut_pending` never resets `decisions`, so all `4/4` executed `cut_pending` reflections in `#1128` A01 and `3/3` in A02 fired `2–6` player requests before a `decision_interval` reflection (`0/7` `cut_pending` reflections in `#1128` changed any node). Meanwhile, checking `reflectionExposure + $0.4096 > $0.75` locked out `$0.4096` (`55%`) of the `$0.75` sub-cap.
3. **Wire-only reflection prompt & sticky empty `refs` ([host.mjs:1589-1615](../../tools/player_host/host.mjs#L1589-L1615)):** The prompt defines JSON grammar (`base_revs`, `state_key` `track`) without explaining *why* to decompose umbrella goals, *when* to mark verified local dead-ends `blocked` with `stop_when`/`recheck_when` cues, *when* to return `noChange`, or *what* `state_key` pins unlock (`boardSeeds`, premise staleness badges, `premise_degraded` triggers). In `#1128` A01, `b2`/`b3` were created at `v0` (`refs: []`) and never structurally edited again through A02, while `state_key` pins remained **`0`** across `#1104` (`11` keys), `#1115` (`0` keys), and `#1128` (`17` keys).

### Strategic wins vs. persistent blind spots

- **Verified wins:** Mid-field rock-gathering handoff continuity in `#1128` (`17/20` → `20/20` rocks in `12` requests after `A01 001→002` handoff); threat/objective preservation without curated knowledge in `#1115` (`v0` curator failed, yet Board `situation` kept Rowan away from the zombie-soldier shelter across handoff and Resume); multi-admission bench-sleep → needle-crafting → 2nd-curtain teardown arc and motel-zombie avoidance in `#1128`; and autonomous retirement of A02's carried Quit blocker `b3` in `#1128` A03 (`request-21`, opening `b4` pinned to two `v19` `fact_id`s).
- **Persistent blind spots:** Without `blocked` leaves or `after` prerequisite edges, Mara Vale spent `~60+` decisions collecting 20 rocks for a fire ring after already confirming `digging 1` and a boiling vessel were missing, repeated `102` dead-end shelter recipe checks across A01–A03, and still drank untreated toilet water twice without leaving the shelter's immediate edge to scavenge a boiling vessel or digging tool. Intermediate Board mutations between actor boundaries also remain opaque in `host.jsonl` (`working-state-commit` logs only scalar counts/SHA-256 while `knowledge-delivery` strips the Board at [host.mjs:1146](../../tools/player_host/host.mjs#L1146)), which also prevented independent per-cut digest verification on `7/9` `#1128` cuts.

---

## 3. `curator-knowledge/6` store quality, hygiene limits, and retrieval utility

### Cross-generation store comparison (`#1060 v39`, `#1104 v17`, `#1128 v19`)

| Metric | `#1060 v39` (published) | `#1104 v17` | `#1128 v19` |
| --- | ---: | ---: | ---: |
| Total / active / ended facts | `243` / `131` / `101` *(11 other)* | `107` / `88` / `19` (+4 articles) | `139` / `106` / `33` |
| Retirement share | `41.6%` | `17.76%` | `23.74%` |
| `statement_kind` mix | *(ended: `81` state, `20` synth)* | `44` obs, `31` out, `29` state, `3` synth | `55` obs, `30` out, `50` state, `4` synth |
| Distinct `state_key` / longest chain | `52` / `23` (`rowan-vale`) | `11` / `11` (`morgan-position`) | `17` / `12` (`mara-vale`, `mara-condition`) |
| Facts with `when` / `derived_from_history` | `1` boilerplate / — | `0` / `0` | `10` / `2` |
| `needs_review` (store / delivered) | — | `1` / `1` | `3` / `1` |
| Missing `ruleset: standard` | — | `0` | **`101`** (`100` world-bound + `trade-mark-item-controls`) |
| Active facts hidden past 24-fact briefing cap | `83/115` (`72.2%` at `v37`) | `64/88` (`72.73%`) | `82/106` (`77.36%`) |

### Systemic `needs_review` scope mismatch and `hygiene-c5d58cf7` request-limit root cause

1. **`StoreSupport.for_owner` scope mismatch ([temporal.py:13, 496, 642, 682](../../harness/curator/temporal.py#L682)):** Because `100` world-bound `#1128 v19` facts omitted `ruleset: standard`, `StoreSupport.for_owner` builds an owner resolver context without `ruleset`. Whenever a world-bound synthesis depends on a `ruleset: standard` premise, `_match` returns unknown, `resolve` returns `uncertain` before checking dates, and line `652` flags `needs_review: true` in `facts.jsonl` (all three flagged `v19` syntheses had this shape; `shelter-water-crafting-obstacles` and `curtain-salvage-makeshift-bed-gap` cleared to `false` in `delivered-knowledge.json` once the admitted `standard` ruleset was supplied, while `carried-rocks-versus-dirt-fire-ring` stayed `true` because its step-`286` link to step-`197` `dirt-fire-ring-construction` omitted `use_citations` — the same temporal defect seen on `#1104 v17`'s `shelter-string-pipe-hammer-and-pot-gap`).
2. **Why `hygiene-c5d58cf7` ran out of turns (`8/8` requests, `$0.02896`, `36.4 s` of `120 s`):** In [tools/curator_host/host.mjs:105, 339](../../tools/curator_host/host.mjs#L105), warnings fire at `50%` and read-tool refusal fires at `80%`. On an `8`-request budget, investigations can consume requests `1–5` (`c5d58cf7` issued `34` `read_file` calls = `50,617 B` + `5` `run_workbench` calls across requests `1–5`, spending `$0.02205` before writing on request `6`), leaving zero retry margin when `validate_submission` returned `all_passed: false` on request `7` (request `8` overwrote the draft with no turn left to validate or `finish`). By contrast, accepted passes (`#1128` `deeb190d`, `7/8` reqs, `$0.02140`; `#1104` `3e509488`, `8/8` reqs, `$0.02459`) succeeded only because their first validation passed.

### Player retrieval utility vs. waste (`#1128` and `#1104`)

| Run | Queries (`A` in-play / `B` closeout / `C` zero-hit, repeat, unused / `D` missed `v19`) | Current reads (`A` / `B` / `C`) | `player_source` (`A` / `B`) | `history_*` reads |
| --- | --- | --- | --- | ---: |
| `#1128` | `43` (`17 A` / `5 B` / `19 C` / `2 D`) | `16` (`12 A` / `3 B` / `1 C`) | `5` (`2 A` / `3 B`) | `0` |
| `#1104` | `16` (`8 A` / `5 B` / `3 C` / `0 D`) | `7` (`1 A` / `6 B` / `0 C`) | `3` (`0 A` / `1 B` / `2` stale pins) | `0` |

- **Current reads were highly productive (`12/16` in-play in `#1128`); queries had `44%` waste (`19/43` `C`):** Both `#1128` `D` misses (`brazier` at `v11`, `plant fiber` at `v17`) were publication lag rather than ranking bugs (`brazier-sheet-metal-recipe` arrived at `v16`; `heavy-duty-thread` at `v18`). Repeat closeout bursts accounted for `5` queries, `3` reads, and `3/5` `player_source` reads in `#1128` (every admission re-read `-1803.png` because `mara-starting-build` omitted exact Summary ratings).
- **Curator `player_hint` uptake:** Both hints (`#1128` `1a25e6e9…` waterpot search; `#1104` `f35712dd…` pipe/strings/metal gap) were followed by curator reads of `tools.jsonl`, inspection of the exact cited frames (`-4202` in `#1128`), and matching published facts (`v5` in `#1128`, `v16` in `#1104`).
- **Zero `history_*` reads:** All observed player lookups sought current recipes, routes, resources, or durable creation evidence; curators did read `knowledge/origins/` during hygiene.

### Live curation economics (`#1104` and `#1128` vs. `#1060`)

| Run | Settled reqs | `cacheWrite` (tok / USD) | `cacheRead` (tok / USD) | `output` (tok / USD) | Cache hit | Total USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `#1104` (`v0`→`v17`) | `137` | `593,462` / `$0.370914` | `3,874,020` / `$0.096851` | `77,547` / `$0.193868` | `86.71%` | `$0.661837250` |
| `#1128` (`v0`→`v19`) | `161` | `697,118` / `$0.435699` | `4,957,336` / `$0.123933` | `106,540` / `$0.266350` | `87.66%` | `$0.826223650` |
| `#1060` (`v0`→`v39`, pub.) | `300` | `54.4%` / `$0.8082` | `15.9%` / `$0.2371` | `29.7%` / `$0.4408` | `87.99%` | `$1.4866` |

`40/60` `flex` curation economics held steady from `#1060` into Wave 2: full-size live windows averaged `$0.0490` in `#1104` and `$0.0591` in `#1128` (A01 `$0.0596`, A02 `$0.0576`, showing flat per-admission window cost as the store grew to `139` facts, with `87.66%` cache hit).

---

## 4. Prioritized `$0` action items

1. **Fix reflection tail cache-write blowup, trigger double-firing, and coarse sub-cap reservation (`tools/player_host/host.mjs`):** Replace the uncached `JSON.stringify(currentKnowledge)` tail dump (`host.mjs:1621`) with a compact delta/ID index; reset `decisions` when `cut_pending` starts a reflection (`host.mjs:2034, 2433`); and replace the `$0.4096` foreground reservation bound on reflections (`host.mjs:1547`) with a reflection-sized bound.
2. **Add Strategic Board steering, `blocked`-prerequisite cues, `state_key` pinning, and `noChange` discipline (`tools/player_host/host.mjs`, `docs/player-guide.md`):** Guide reflections to decompose umbrellas into subgoals with `after` edges, mark verified local dead-ends `blocked` with `stop_when`/`recheck_when` cues (stopping the `102`-check shelter recipe loop), pin `state_key`s/`fact_id`s, return `noChange` instead of rewriting `situation` prose, and include a starting-location filter-recovery pattern for the recurring `#1104`/`#1115`/`#1128` setup stall.
3. **Sharpen `#1136` curator hygiene & store-scope checks (`harness/curator/temporal.py`, `tools/curator_host/host.mjs`):** In addition to `#1136`'s two defects (`mara-vale` window alignment + cross-window synthesis `use_citations`), address the systemic `ruleset: standard` omission on world-bound facts (`101/139` in `#1128 v19`, causing false store-side `needs_review: true` in `StoreSupport.for_owner`), cap hygiene investigation turns on 8-request passes (e.g., 4-request read budget so validation retries fit inside `max_requests: 8`), and include exact Summary build ratings in creation facts to eliminate closeout `-1803` re-read bursts.
4. **Replay image-block eviction prefix preservation (`tools/player_host/host.mjs`):** Measure the first changed prefix part across `#1128`'s `16` eviction rewrites (`$0.7188` in eviction cache-write charges; `$0.7811` = `19.72%` of `#1128` player+reflection spend across all `17` `>30k` responses) to test whether projection can preserve more of the cached prefix while keeping latest observations and source references.
5. **Intermediate Strategic Board telemetry observability (align with `#1133`):** Emit compact applied reflection `ops` / node diff summaries (and verifiable cut-boundary Board digest hooks) in `host.jsonl` so intermediate Board evolution is inspectable in the spectator and verifiable across every cut.
