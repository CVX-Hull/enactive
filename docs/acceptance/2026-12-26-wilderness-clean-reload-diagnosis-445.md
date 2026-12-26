---
owner: lead
status: historical
kind: measurement
date: '2026-12-26'
scope: 'Post-#1558 multi-lens offline diagnosis (gameplay, curator memory, systems/clock/cost forensics, and erratum to #1558 campaign record §2) on sealed cdda-reload-1558-r1 evidence at 6e96f40a'
---

# Post-`#1558` Wilderness clean-reload diagnosis and erratum (`#445`)

## At a glance

- **Question:** Beneath `#1558`'s **4 Pass / 0 Fail** operational verdict on `5a3956be`, what did a four-lens read-only offline audit across gameplay, curator memory, systems/clock/cost forensics, and post-`#1558` governance uncover in the sealed `cdda-reload-1558-r1` evidence?
- **Answer:** The independent `4 Pass / 0 Fail` verdict in [the `#1558` campaign record](2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md) stands, with **one factual erratum** to that merged record's §2 and **two concrete offline evaluation defects** tracked in [`#1562`](https://github.com/CVX-Hull/enactive/issues/1562), plus **curator briefing saturation (`22/26` briefings at the 24 standalone-fact cap), `71.0%` disconnected facts (`149/210`), and `0/89` live hygiene triggers** tracked in [`#1563`](https://github.com/CVX-Hull/enactive/issues/1563).
- **Erratum to [the `#1558` campaign record](2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md) (§2, line 48):** That historical record's body stays unmodified per `S-DOCS`. Its sentence `"Zero retries or actor recoveries occurred."` is corrected here: actor recoveries were indeed zero (`0`), while **S02 `actor-1` executed two player-request `provider-retry`s** (`request-326` and `request-327`, both broker-generated HTTP `504` `upstream-stall` pre-dispatch refusals at `\$0`) before `request-328` succeeded ~23 s later (`foreground_attempts: 675` vs. `foreground_turns: 673`). In addition, the finalized `evaluation-record/2` `lineage.knowledge_carry` metric recorded `matched: 0` (`closing_knowledge_version: "v15"` vs. `opening_knowledge_version: "v17"`) because post-stop S01 curator drain published `v16`–`v17` after the S01 player's last live delivery (`v15`) before S02 opened byte-identically on `v17`. Neither fact alters any of the four frozen `#1558` surface verdicts.
- **Method and scope limits:** `$0.00` provider spend, zero live game launches, zero edits to sealed bundles, and **zero visual PNG opens** across all `1,086` PNGs. Conducted by four parallel read-only cross-family explorers (`Claude Code claude-opus-5-5` Medium, `Codex gpt-6.3-astra` High, `Codex gpt-6.2-sol` High, `Antigravity gemini-4-neon-xhigh` XHigh) at `6e96f40a`, with headline bugs, metrics, and quotes Lead-verified directly against source code and sealed files (`S-AGENT`). No causal claim about counterfactual gameplay, visual frame contents, or provider-side network root cause is made.

[Parent `#445`](https://github.com/CVX-Hull/enactive/issues/445) · [Corrected record (`#1558`)](2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md) · [Evaluation-bug follow-up (`#1562`)](https://github.com/CVX-Hull/enactive/issues/1562) · [Curator briefing/hygiene follow-up (`#1563`)](https://github.com/CVX-Hull/enactive/issues/1563)

---

## 1. Erratum and offline evaluation defects (`#1562`)

### A. Erratum: S02 player retries and simultaneous IPv6 TLS stall

Direct inspection of `cdda-reload-1558-r1-5a3956be-s02/actors/actor-1/host.jsonl` (lines `4305–4325`), `cdda-reload-1558-r1-5a3956be-campaign/campaign/auth-1558-reload-r1-ledger.sqlite3`, and `cdda-reload-1558-r1-5a3956be-s02/curator-runner/examined.jsonl` (line `13`) establishes that S02's player retries and S02's lone failed curator window were the **same simultaneous IPv6 TLS deadline event**:

| Lane | Requests | Ledger `holds` diagnostic | Settled USD | Outcome |
| --- | --- | --- | ---: | --- |
| Player (`actor-1`) | `request-326`, `request-327` | `family=ipv6`, `phase=tls`, `release=deadline-before-dispatch`, `10,001 ms` each (`8e956cd1…`, `b5f55d19…`) | `$0.00` | Two HTTP `504` `upstream-stall` `broker-refusal`s → two `provider-retry`s → `request-328` succeeded (`27.518 s` max first-tool-result interval) |
| Curator (`actor-1-246-285-f5acee1e`) | `1`, `2` | `family=ipv6`, `phase=tls`, `release=deadline-before-dispatch`, `10,005 ms` each (`7a91652a…`, `38844fd4…`) | `$0.00` | Window failed after 2 attempts → breaker entered `half_open` (`poll 83`) → retry covered ops `246–288` (`v26`, `poll 84`, breaker `closed`, `49`-op temporary gap reduced to `6` ops on adoption) |

### B. `tools/endurance_eval.py` directory discovery mismatch (`7.5153 h` vs. `20.9786 h`)

Replaying `tools/endurance_eval.py` (`_game_metrics`, lines `112–149`) against the sealed `#1558` campaign directory and `data/evaluation/run-metrics.jsonl` (lines `3–4`) accounts for the entire **13.4633 h (`48,468 s`)** gap reported in `#1558` §3:

- `_game_metrics` globs `campaign/'evaluations'` and `campaign/'staging'/'evaluations'` for finalized `*.sqlite3` records, whereas live campaign directories and sealed evidence place finalized `6-cdda-3.sqlite3` databases under **`evaluators/<session>/`** (`cdda-reload-1558-r1-5a3956be-campaign/campaign/evaluate-lineage.json`).
- Missing those SQLite files, `endurance-eval/5` fell back to `observed-clock-labels` from delivered `frame_clocks`, which stop at each admission's last live briefing (`v15` in S01; `v33` in S02), omitting `16,042 s` at the end of S01 (`11:57:39` → `16:25:01`) and `104 s` at S02 start plus `32,322 s` at S02 end (`20:00:01` Day 61 → `04:58:43` Day 62 overnight sleep).
- Authoritative `evaluation-record/2` `survival.game_hours` is **`8.4169 h`** (S01, `5212800 -> 5243101`) + **`12.5617 h`** (S02, `5243101 -> 5288323`) = **`20.9786 h`** (`long_activity_share: 0.822`, `17.2519 h` across `13` long activities).

### C. `lineage.knowledge_carry` post-drain boundary mismatch (`matched: 0`)

Both sealed `6-cdda-3.sqlite3` evaluator databases record `lineage.knowledge_carry = {"boundaries":[{"closing_knowledge_version":"v15","matches":false,"opening_knowledge_version":"v17",...}],"matched":0}` (`harness/evaluation/core/lineage.py:202-211`). S01's player last received `v15` live before stop; S01's final curator drain then published `v16` and `v17`, and S02 opened byte-identically on `v17`. Both `#1562` fixes are bounded `$0.00` offline engineering work.

---

## 2. Curator memory, briefing saturation, and dormant hygiene (`#1563`)

Measured directly from all 35 Git publications (`v1`–`v35`, `.runtime/knowledge/cdda-reload-1558-r1/cdda`), `endurance-eval.json`, both `host.jsonl` files, both `curator-runner/polls.jsonl` / `status.json` files, `tools/player_host/knowledge.mjs`, and `harness/curator/hygiene.py`:

| Measure | S01 | S02 | Combined / Final (`v35`) |
| --- | ---: | ---: | ---: |
| Delivered briefings / at full 24 standalone-fact cap | `12` / `8` | `14` / `14` | **`26` / `22`** |
| World-fact omission instances (`endurance-eval.json`) | `148` | `970` | **`1,118`** (`106` distinct; `156` / `14.0%` discovered in-window) |
| Last briefing omitted world facts / unlisted tactical entries | `36` / `46` | `97` / `138` | Longest briefing `14,895 / 24,000` chars |
| Active facts / active articles / superseded articles | `104` / `6` / `2` (`v17`) | — | **`210` / `10` / `3`** (`42` explicit links; `0` contradictions) |
| Disconnected facts (no link, backlink, or citing article) | — | — | **`149 / 210` (`71.0%`)** (`36` facts cited in articles) |
| Knowledge calls (`queries` / `reads`) | `4` / `4` | `49` / `21` | `53` queries (`51` nonempty, `39` hit 10-result cap) + `25/25` reads |
| Hygiene poll dispositions (`no-work` / `min-windows` / `backlog` / `ingestion-due`) | `37` / `12` / `62` / `14` | `52` / `17` / `77` / `17` | **`89` `no-work` polls, `0` live hygiene starts** |

Key diagnostic findings:

1. **Slot saturation well below the character ceiling:** Starting at S01 `v6` (`request-191`), every remaining briefing filled all `24` standalone-fact slots while using at most `62%` of the `24,000`-character budget. The expired character-creation summary (`K/facts.jsonl:1`) occupied a printed standalone slot in `13` briefings and an overflow read ID in `10` more through `v31` despite `0` queries.
2. **Traceability was clean, but graph organization lagged ingestion:** All `406` citations across `210` facts resolved in provenance and matched frames viewed by the publishing curator session, with zero demonstrably false facts in text inspection. However, `71.0%` of facts remained disconnected, and overlapping time-sensitive sightings accumulated unlinked (e.g., three near-identical motorcycle inspections at `facts.jsonl:16,51,95`; frozen → unfrozen → picked-up oil jug records at `facts.jsonl:9,118,132`, where S02 `request-505` ranked the pickup below the earlier sightings).
3. **Hygiene thresholds never fired and `pending_count` is misreadable:** `harness/curator/hygiene.py:819-843` triggers only on `>= 1` stale citation, `>= 3` eligible duplicate pairs, `>= 1` oversized overlapping article, or `>= 8` structural advisories. Across `89` content-check polls (`37` S01, `52` S02), none triggered — matching `#1548`'s `137` `no-work` polls and `0` starts. `status.json`'s `hygiene.pending_count` (`13` S01, `15` S02) counts confirmed ingestion windows since the last hygiene run (not an actionable backlog), and drain suppresses further hygiene checks while leaving stale `state: "ingestion-due"`.
4. **Retrieval helped concrete actions while raw hit rate (`96.2%`) overstated precision:** Retrieval clearly supported S02's basement dust-mask recovery (`request-219–226`), swamp cattail-rhizome harvest (pinning `3` facts in `v60`, `request-529–531`), and phone-flashlight craft resumption (`request-600–610`). However, `39/53` queries hit the `10`-result cap with loose lexical matches (preventing zero-hit fuzzy fallback) and S01 `request-386` (`bowl`, `v11`) hit real publication lag one version before `v12`.

---

## 3. Systems latency, rewrite cost, and three-campaign economics

Measured from `host-summary.json`, `eviction-prefix-replay.json`, `auth-1558-reload-r1-ledger.sqlite3`, `data/evaluation/runs.jsonl`, and the sealed `#1548` / `#1461` records:

- **S02's lone mid-window eviction rewrite (`request-256`):** S02 hit the image threshold at `request-234` while `v21` covered through op `163`. Curator window `164–205` succeeded (HTTP `200`, `0` refusals) in `98.543 s` (`slow-completion`), holding the cut `uncovered` for `129.617 s` until `request-256` hit `60` images and projected out `20`. That response used `60,349` cache-write tokens (`$0.07622495` settled hold `8b12420a…`; `$0.07124640` excess input premium vs. warm `request-255`; `$0.0679` net cut-aligned saving, `1.18%` of player spend).
- **Routing, cache share, and latency:** Player completions routed `537` OpenAI / `0` Azure (S01) and `673` / `0` (S02), with `97.11%` prompt cache-read share in both admissions (`response_ms` `p50/p95 = 4.232/7.127 s` S01, `4.427/7.035 s` S02; combined `1.98%` within `2 s`, `66.4%` within `5 s`; `first_tool_result_interval_ms` `p50/p95 = 4.976/8.521 s` S01, `5.061/8.147 s` S02).
- **Stop precision and unit cost across `#1558`, `#1548`, and `#1461`:**

| Campaign | Active min | Decisions / hr | Settled spend | All-lane / player USD per decision | Cuts (`S01+S02`, per 100 dec) | `60k–<100k` completed prompts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `#1558` (`5a3956be`) | `105.34` | `1,080` / **`615.13`** | **`$7.254595400`** | `$0.006717` / `$0.005308` | `11 + 13` (`2.22`) | **`262`** |
| `#1548` (`0983be7a`) | `131.27` | `1,425` / **`651.31`** | **`$8.282744400`** | `$0.005812` / `$0.004495` | `13 + 19` (`2.25`) | `128` |
| `#1461` (`d8ce5f45`) | `164.01` | `1,707` / **`624.48`** | **`$11.133172550`** | `$0.006522` / `$0.005138` | `21 + 20` (`2.40`) | — |

`--commitment-stop-usd` cut total spend below `#1548` by firing within `1.84¢` (S01) and `6.68¢` (S02) of threshold crossings (vs. `13m33s` and `15m45s` polling lag in `#1548`), while per-decision cost rose because `#1558` executed roughly twice as many `60k–<100k` prompts (`262` vs. `128`) despite being shorter.

---

## 4. Gameplay continuity, recurring difficulties, and `#164` churn

Measured from all `67` `working-state-commits/v*.json`, `host.jsonl`, `endurance-eval.json`, and `data/evaluation/run-metrics.jsonl`:

- **Recurring difficulties invisible to harness-level `difficulty_recurrence` (`0`):** `tools/endurance_eval.py:292-349` deliberately excludes game semantics (counting only stalls, refusals, `unknown`/`partial` settlements, error hints, and unchanged-screen repeats). In play, S02 dropped the two-handed wooden spear `11` times and picked it up `16` times (leaving it behind in `4` situations and abandoning an in-progress water craft at `request-107/108` to reclaim it), suffered repeated water-container losses/warnings (S01 `v4–v7`; S02 `v37`), and repeatedly cleared recipe search filters — none recorded as a `player_hint` lesson.
- **Parked item `p8` worked while parked, with `abandon_when` rewritten:** `p8` ("Seek dandelions to prepare the perishable burdock as nourishing tea") stayed parked for `14` cuts (`22` of `47` carry opportunities, `refs: []`, `parked_recheck_notices: 0`) while S02 ran `3` dandelion queries and field checks. After eating one burdock with `7` remaining (`v56`, `request-467`), the player used the pre-cut prompt at `request-469` (`v57`) to rewrite `abandon_when` from `"The burdock spoils or is consumed."` to `"All remaining burdock spoils or is consumed."` (`rewrites: 0 -> 1`).
- **`strategic-review` worked `3/3` times in S02:** All `3` S02 notices (`request-200`, `295`, `581`, each at `active_unchanged_cuts: 2`) immediately produced a rewrite or closure (`p10`, `p11`, `p18`).
- **Out-of-play churn vs. pixel diffs (`#164`):** `mode.out_of_play_share` rose to **`55.4%`** (S01) / **`61.0%`** (S02) vs. `#1548`'s `46.0%` / `40.4%` (longest normal-play stretches were `15–19` turn recipe-browsing runs), while `changed_captures` remained `98.52%`, reinforcing that pixel-diff cadence does not establish useful progress per wall-hour.
