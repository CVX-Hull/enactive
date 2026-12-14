---
owner: lead
status: historical
kind: study
date: '2026-12-14'
scope: '$0.00 read-only offline Resume/cut hazard-ranking and changes_since outcome counterfactual replay over sealed #1385 Attempts 1–2 and #1339 Attempts 2–3 (#1363)'
---

# Offline Resume/cut hazard-ranking and outcome-delta replay (#1363)

## At a glance

- **Verdict — No-Go:** keep `boardSeeds()`, tactical briefing ranking (`tools/player_host/knowledge.mjs`, `tools/player_host/working-state.mjs`), and `changes_since` outcome filtering unchanged. Zero edits to runtime, schemas, prompts, or briefing budgets (`<= 24,000` JS chars / `<= 24` standalone facts).
- **Strictly `$0.00` spent (read-only offline replay):** zero live gameplay, zero provider API calls, zero PNG/WebP file reads, and zero mutations across all nine sealed bundles evaluated at baseline `9044744f57d78c8bd47c38e3d44a1323bc78ed41`.
- **Exact `99/99` baseline reproduction across `5` sessions (`4` lineages: `#1385` Attempt 2 S01/S02 `64907c94`, `#1385` Attempt 1 `7b12c3b3`, `#1339` Attempt 2 `691b9020`, `#1339` Attempt 3 `c1fc460a`):** reconstructed prompt SHA-256 digests and printed briefing placements matched `99/99` (`5` openings + `94` cuts; max shared briefing `21,868 <= 24,000` JS chars), reproducing `#1385` Attempt 2 S02's opening `v48` road-feral miss (`a23-west-road-feral-and-zombie-sighting` at rank `48/81` tactical facts, `64/99` tactical entries).
- **Why every tested game-neutral candidate failed the acceptance bounds:**
  - **Global `situation` seeding (`S`)** missed the S02 opening target (`rank 26` still outside `21` tactical slots), dropped parked-item relevant fact retention (`293 -> 241`, `56` displaced), cut Hubert cooperation-offer retention (`22 -> 11 / 26`), and increased earlier obsolete-competitor exposure (`8 -> 13 / 39`).
  - **Four newest unkeyed hazard promotions (`H4`)** recovered the S02 opening target (`rank 4`), but displaced `139` baseline standalone placements (`5` active, `8` parked; Hubert `22 -> 17 / 26`) and surfaced an unflagged obsolete tagged warning alone in a synthetic contrary-reading fixture.
  - **Context-reranked two-hazard promotion (`F2`) and opening-only promotion (`O2`)** recovered the S02 opening target (`rank 1`, displacing `2` facts), but failed on obsolete-competitor stress: across `94` counterfactual diagnostic openings (`O2`), it displaced `80` standalone placements (including active tool-crafting facts at `#1385` A2 S01 `v21`) and resurfaced `2` stale earlier pursuit readings (`#1385` A2 S02 `v51`, `#1339` A2 `v38`), and both `F2`/`O2` surfaced an unflagged obsolete tagged warning alone in the synthetic contrary-reading fixture.
  - **Cut-boundary hazard delivery is already complete:** across all `94` cuts, **`154/154` (`100%`)** newly added standalone hazard facts were already delivered by baseline `changes_since.added_facts`, so cut-time promotion duplicates existing delivery.
  - **Filed `outcome` facts in `changes_since`:** adding filed `outcome` facts admitted **`53` extra delta rows (`24,864` cumulative JS chars, max `1,570` in one cut)** across `31` cuts while all `54/54` newly filed outcomes already had a printed citing article (`43/54` explicit IDs, `5/54` covered by lead/claim text, `6/54` residual detail gaps of which only `1`, `#1339` A2 `v38`, was potentially consequential—and its cut's standalone delta already delivered the subsequent pursuit gap progression).
- **Explicit limitation:** no local executable or fixture named `StaleBench` exists in the repository at `9044744f` (the literature concept is cited in [`docs/research-belief-under-conflict.md`](../research-belief-under-conflict.md)); stale-competitor exposure is therefore bounded by the sealed `39`-boundary competitor audit, `94` counterfactual diagnostic openings, existing retrieval/delivery fixtures (`knowledge_retrieval_benchmark.py`, `knowledge-delivery.test.mjs`), and a schema-valid synthetic obsolete-warning probe.

[Issue #1363](https://github.com/CVX-Hull/enactive/issues/1363) · [Parent outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [Related #1383](https://github.com/CVX-Hull/enactive/issues/1383) · [Related #1385](https://github.com/CVX-Hull/enactive/issues/1385) · [Attempt 2 measurement (`64907c94`, PR `#1399`)](2026-12-13-first-authentic-campaign-attempt2-64907c94-1385.md) · [Attempt 1 measurement (`7b12c3b3`, PR `#1395`)](2026-12-13-first-authentic-campaign-7b12c3b3-1385.md) · [`#1339` Attempt 2 (`691b9020`)](2026-12-12-post-continuity-multi-day-validation-691b9020-1339.md) · [`#1339` Attempt 3 (`c1fc460a`)](2026-12-13-post-continuity-multi-day-validation-c1fc460a-1339.md)

## Corpus and baseline reproduction

All `5` sessions across `4` sealed lineages were replayed read-only against their manifest-verified inputs (`tools/player_host/knowledge.mjs`, `tools/player_host/working-state.mjs`, `tools/player_host/test/briefing-replay.mjs`; `#1339` `working-state/4` runs loaded their historical module from Git for exact SHA-256 verification and confirmed `41/41` identical printed placements under `/5` comparative projection):

| Sealed attempt | Openings | Cuts | Exact prompt SHA-256 matches | Printed placement matches | Max baseline shared chars |
| --- | ---: | ---: | ---: | ---: | ---: |
| `#1385` A2 S01 (`authentic-campaign-1385-r2-64907c94-s01`) | 1 | 25 | 26/26 | 26/26 | 21,132 |
| `#1385` A2 S02 (`authentic-campaign-1385-r2-64907c94-s02`) | 1 | 4 | 5/5 | 5/5 | 21,868 |
| `#1385` A1 (`authentic-campaign-1385-7b12c3b3-s01`) | 1 | 26 | 27/27 | 27/27 | 16,409 |
| `#1339` A2 (`post-continuity-1339-691b9020-s01`) | 1 | 23 | 24/24 | 24/24 | 19,916 |
| `#1339` A3 (`post-continuity-1339-c1fc460a-s01`) | 1 | 16 | 17/17 | 17/17 | 14,653 |
| **Total** | **5** | **94** | **99/99** | **99/99** | **21,868** |

**Exact S02 `v48` road-feral miss reproduction:** `a23-west-road-feral-and-zombie-sighting` (first published `v18`, observed S01 step `496` at `9:05:50 AM`, unkeyed active observation tagged `danger,sighting`) ranked **`48/81` tactical facts (`64/99` tactical entries)** at S02 Resume `v48` (`21` tactical slots available after `3` World Situation facts, `20,199` shared chars, unprinted). It printed at cuts `v49` (`5/86`), `v50` (`14/89`), and `v51` (`16/92`), and dropped back out at `v52` (`33/97`).

## Candidate rules and quantitative comparison

Four strictly game-neutral, schema-level candidate arms were evaluated in memory against baseline `D` under unchanged budgets (`<= 24,000` JS chars, `<= 24` standalone facts, unchanged article positions and pin rules):

- **`D` (Baseline):** current `boardSeeds()` and overflow ranking at `9044744f`.
- **`S` (Global `situation` seeding):** append `workingState.situation` to `boardSeeds()` for World Situation and Tactical ranking.
- **`H4` (Four newest eligible hazards):** during overflow, promote the `4` newest standalone unkeyed world-bound same-branch tactical facts tagged in `{danger, hazard, hostile, hostiles}` ahead of remaining tactical facts.
- **`F2` (Two context-reranked hazards):** rerank `H4`'s `4` candidates with `rankOverflowEntries(knowledge, workingState.situation, [], recent)` and promote the top `2`.
- **`O2` (Opening-only `F2`):** apply `F2` only when `situation` is nonempty and recent intents and read IDs are empty (fires only on the observed Clean Resume in these traces).

| Metric | `D` (Baseline) | `S` | `H4` | `F2` | `O2` |
| --- | ---: | ---: | ---: | ---: | ---: |
| S02 `v48` target tactical rank (21 slots) | 48 (miss) | 26 (miss) | **4** (hit) | **1** (hit) | **1** (hit) |
| Hazard opportunities printed / `1,660` | 664 (`40.0%`) | 789 (`47.5%`) | 760 (`45.8%`) | 706 (`42.5%`) | 666 (`40.1%`) |
| Newly added cut hazards in briefing / `154` (`154/154` already in `changes_since.added_facts`) | 107 | 134 | 149 | 125 | 107 |
| Active-item relevant facts retained / `284` | 268 | 256 | 266 | 270 | 268 |
| Parked-item relevant facts retained / `339` | 293 | **241** | 285 | 293 | 293 |
| Baseline standalone placements displaced | 0 | 435 | 139 | 60 | 2 |
| Hubert cooperation-offer retention / `26` | 22 | **11** | **17** | 22 | 22 |
| Resolved Board pins with prose / `31` | 31 | 31 | 31 | 31 | 31 |
| Earlier obsolete competitor printed / `39` sealed pairs | 8 | **13** | 8 | 8 | 8 |
| Max shared JS chars (`<= 24,000`) | 21,868 | 22,027 | 21,964 | 21,877 | 21,868 |

### Stale-competitor exposure and counterfactual Resume stress

- **Existing suites (`knowledge-delivery.test.mjs`, `knowledge_retrieval_benchmark.py`):** all five arms passed `25/25` delivery tests (`125/125` total), retained gold articles on `30/30` labelled queries and `8/8` `#998` probes (`max 23,997` JS chars, `24` standalone facts), and printed `0` stale Day-62 fire-ring or RV standalone facts. Because those historical corpora contained `0` facts with the four hazard tags, passing them does not validate tag-promotion safety.
- **Counterfactual Resume stress (`94` cut snapshots re-rendered as openings without cut deltas):** `O2` displaced **`80`** baseline standalone placements (`4` active/parked relevance-proxy facts, including tool-crafting facts `makeshift-hammer-recipe` and `a23-crowbar-crafted-and-picked-up` at `#1385` A2 S01 `v21`) and resurfaced **`2`** stale earlier pursuit readings alongside newer warnings (`#1385` A2 S02 `v51`, `#1339` A2 `v38`, displacing `acetaminophen-consumption-feral-distraction`).
- **Synthetic obsolete-warning probe:** extending the delivery fixture with an older hazard-tagged warning and a newer untagged contrary reading (without a stale flag) caused `H4`, `F2`, and `O2` to surface the obsolete warning alone. When an explicit stale premise was supported, all five arms suppressed the obsolete prose.
- **Tag-coverage limit:** `#1385` A1's `v27` hunter-closing observation carried only `movement,sighting` (no hazard tag), showing that tag-based promotion cannot reliably capture every consequential warning.

## `changes_since` filed-outcome counterfactual

Across all `94` cuts, `54` newly appearing `statement_kind === 'outcome'` facts were already filed into an article (`29` in `#1385` A2 S01, `0` in A2 S02, `5` in `#1385` A1, `9` in `#1339` A2, `11` in `#1339` A3):

- **`54/54`** had a printed citing article (`43/54` printed the explicit `fact_id`; `5/54` had substantive coverage via article lead or claim updates).
- Of the **`6`** remaining detail gaps, `5` were minor/superseded intermediate details (thermos pickup, `6` harvests yielding `16` stalks, bag-unload prompt, shelter-variant and eye-colour setup controls) and `1` was potentially consequential (`#1339` A2 `v38`: pursuer closing `19 W -> 9 W` during a dose), whose cut's standalone delta already delivered the subsequent `9 W -> 13 W -> 11 W -> 10 W` progression.
- Admitting filed `outcome` facts in `tools/player_host/knowledge.mjs:1133-1136` (preserving transparent-restatement exclusion) added **`53` delta rows (`24,864` cumulative JS chars, max `1,570` in one cut)** across `31` cuts for zero demonstrated omission of current threat state—insufficient value to justify the recurring context cost.

## Disposition

**No-Go on all tested ranking and `changes_since` modifications.** Keep `tools/player_host/knowledge.mjs` and `tools/player_host/working-state.mjs` unchanged. Reopen only if future `>= 24.0 h` multi-day traces demonstrate repeated consequential omissions across multiple Resumes or cuts that are not already covered by printed article summaries, `changes_since`, or active working-state context.

- **Offline replay explorer:** `codex` `gpt-6.3-astra` (`high`, `521 s`, `--timeout 1200`, `0` visual PNG reads, `$0.00`); logged in [`data/evaluation/coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl).
