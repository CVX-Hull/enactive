---
owner: lead
status: historical
kind: study
date: '2026-12-15'
scope: '$0.00 offline Stage 1 7-arm retrieval benchmark, H2-2026 literature synthesis, 69-briefing replay on sealed #1385 Attempt 3 (a09e8060, 220 adjudicated queries across 59 queried versions / 87 verified snapshots), and Stage 2 zero-dep Python/JS scorer parity (#1417)'
---

# Retrieval parity, 7-arm Attempt 3 benchmark, and H2-2026 local pilot (`#1417`)

## At a glance

- **Stage 2 disposition — land Python/JS scorer parity only; hold challenger rankers; keep zero live semantic dependencies:**
  - **Landed (Stage 2 zero-dep parity):** Unified core `bm25_1hop` between [`harness/player/knowledge.py`](../../harness/player/knowledge.py) and [`tools/player_host/knowledge.mjs`](../../tools/player_host/knowledge.mjs) (`SEEDS = 10`, full-token letter/number record indexing excluding combining marks, shared IEEE-754 `ln(x)` IDF arithmetic eliminating cross-runtime `log` tie drift, shared multi-character Unicode casefold overrides on top of runtime Unicode tables matching Python across shared-Unicode-version characters, preserving `can` and single-letter hyphenated numeric codes such as `A-23` with briefing-only `BRIEFING_STOPWORDS` filtering in `briefingSeedTerms`, plus explicit `queryKnowledge` mirroring Python positive-score filtering, delivered-order ties, and char-trigram fuzzy fallback). Achieves **`220/220` (`0` mismatches)** complete-list parity in `queryKnowledge` on the `220` recorded Attempt 3 queries (including `7` empty Python results; `0` recorded queries trigger fuzzy fallback, whose parity is verified separately on synthetic fixtures). For `rankOverflowEntries`, passing explicit all-record delivered-order candidates (`[...doc.articles, ...doc.facts]`) achieves **`220/220`** positive-score parity (`195/220` unfiltered because overflow ranking retains zero-score candidates by design), whereas default briefing candidates (`tiered(topLevelEntries(knowledge))`, which intentionally exclude filed facts and apply tier order) match `35/220` positive-score (`18/220` unfiltered) by design. Across all `69` sealed Attempt 3 briefings, Stage 2 retains **`101/101`** open commitments, **`66/66`** hazard-bearing briefings (preserving `v81` `pump-station-approach-zombie-technician`), `744` articles, `2,550` facts (`1,577` standalone), and `max_chars = 23,998 <= 24,000`, synced in [the player host contract](../contracts/player-host.md#six-tier-briefing).
  - **Held out of live defaults (non-regression gate):** Bounded graph spread (`3a`/`3b`/`3c`) and stdlib SQLite FTS5 (`4a`/`4b`) improve fact recall (`60.7% -> 69.0%–72.6%` available `@3`), **but** each regresses Article Recall@3 (`80.6% -> 59.7%–76.4%`) and/or pushes the `v119` inhaler completion diagnostic from rank `3` to `4` (`3a`, `3c`) or `Article@3` `1 -> 2` (`4a`, `4b`, `3c`). They are published in [`tools/knowledge_retrieval_benchmark.py`](../../tools/knowledge_retrieval_benchmark.py) as zero-dependency offline challenger arms (`rank_bounded_1hop`, `FTS5Index`, `evaluate_adjudicated_queries`) without altering `harness/player/knowledge.py` defaults.
  - **No-Go for live semantic dependencies:** Fixed BGE fusion (`5b`: `BAAI/bge-m3` + FTS5 RRF) clears the preregistered semantic gate (`+7` recovered `@10`, `+6` net `@10`, `+6.55 pp` `@3` available vs. feasible lexical reference `4b`), **but** drops Article Recall@3 (`80.6% -> 55.6%`), drops Read-proxy MRR (`0.5603 -> 0.4605`), pushes consumed-jug call `87` from rank `10` to `12`, requires `5,036 ms` build / `142.25 ms` p95 / `3,920.6 MiB` peak RSS, and offers no abstention mechanism (`0` empty results). `pyproject.toml` and `package.json` retain zero new dependencies pending held-out lineage evaluation and `#1321` owner approval.
- **Strictly `$0.00` spent, zero game launches, zero PNG visual reads:** Stage 1 measurements ran offline on Apple Silicon (`Apple M4 Max`, `64 GiB`, MPS) from detached commit `aa4cae6d7d3554916a7dd136d1e3df04b24b21bf` over `87` SHA-256-verified Attempt 3 snapshots (`84` numbered versions plus `1` unversioned empty opening; `59` queried versions, `443` records at `v119`).

[Parent #1414](https://github.com/CVX-Hull/enactive/issues/1414) · [Outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [Attempt 3 campaign (`a09e8060`, `#1385`)](2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md) · [Player host contract](../contracts/player-host.md#six-tier-briefing) · [Benchmark tool](../../tools/knowledge_retrieval_benchmark.py)

## Hardware, corpus denominators, and verification provenance

Measured on `Apple M4 Max` (`arm64`, `64 GiB` / `68,719,476,736` bytes RAM), Python `3.13.18`, SQLite `3.54.1`, Node `v26.13.1`, detached commit `aa4cae6d7d3554916a7dd136d1e3df04b24b21bf`. Provider spend `$0.00`, `0` game launches, `0` PNG reads; model inference ran offline on MPS.

- **Corpus & query set (`adjudicated_220_queries.json`, SHA-256 `cbe40ace94782c0e714f01f3a8f280c9bf13d05cbafed7b2b98bbab495f8f71a`):** Derived from sealed `.runtime/evidence/authentic-campaign-1385-r3-a09e8060-{s01,s02,s03,campaign}` (`266/266` verified): `87` SHA-256-verified delivered snapshots (`4` frozen openings + `83` update entries, spanning `84` numbered versions plus `1` unversioned empty opening state); the `220` live `player_knowledge_query` calls (`197` distinct query strings; `204/220` from `s03`) span `59` distinct versions (`v1`–`v119`, `443` records at `v119`), with `168` answer-available queries, `52` unavailable queries, `72` article-eligible queries, `28` exact subsequent-read proxies, `8` consumed-jug calls (`86, 87, 92, 97, 98, 108, 118, 119`), `6` threat calls (`31, 64, 65, 116, 160, 161`), `3` commitment calls (`72, 73, 134`), `1` training call (`134`), plus `3` supplementary `v119` diagnostics (`inhaler`, `commitment`, `threat`).
- **Model revisions & quantization:** `Qwen/Qwen3-Embedding-0.6B` (`97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`, `torch.bfloat16`), `BAAI/bge-m3` (`5617a9f61b028005a4858fdac845db406aefb181`, `torch.float16`), `Qwen/Qwen3-Reranker-0.6B` (`e61197ed45024b0ed8a2d74b80b4d909f1255473`, `torch.bfloat16`). Gemma remained excluded (`401` unauthenticated manual gate).
- **Stage 1 artifact SHA-256 digests:** `run_pilot.py` `8a9f0787de505d438b30c0391f5f94d9e61a77d151a4f8f58d7c21d00f9121b0`; `judgments.json` `5bf6f9d6eda7b227e181828d7ee8c4394676415eef261fb71bb219f589403501`; `replay.mjs` `d4a67965cc1691e3474f025903fe1e638aaade3a00122ab12531a7ac621ebed1`; `requirements.txt` `5818cdb3326c547d80b5071dc942d3348f1b8fb120d02baa0da90f4c2a6d60ea`; `download.py` `3b6255bf9e549e554d43dc04b5838f26ad75cc893a3ac0eaa3c0a3d7a877c1d2`; `reproduce.sh` `57e0428b5e12c2d8fc061fe649f5951ded128af2a553d42163adeecda68164cf`.

## 7-Arm retrieval results (`220` live Attempt 3 queries)

Recall shows the percentage of queries with at least one accepted ID among the first `1`, `3`, or `10` **mixed** results. Fact denominators are `168` available and all `220`. Articles use `72` eligible queries. MRR@10 gives zero for misses and uses the first acceptable fact or article over all `220`. Read MRR uses only the `28` exact subsequent reads. Build time measures `v119` (`443` records); p95 is nearest-rank over all `220` live calls; peak RSS is each isolated process high-water mark (MPS allocations overlap unified memory).

| Variant | Fact % avail (`@1/@3/@10`) | Fact % all (`@1/@3/@10`) | Article % (`@1/@3/@10`) | MRR | Read MRR | Stale | Correct / empty | Absent recall % | Build ms | p95 ms | Peak RSS MiB |
| --- | --- | --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| `1` Python BM25 + hop | `14.3/60.7/88.7` | `10.9/46.4/67.7` | `63.9/80.6/87.5` | `0.4368` | `0.5603` | `10` | `6/7` | `11.5` | `120.67` | `2.40` | `71.9` |
| `2a` JS shared kernel | `14.3/60.7/88.7` | `10.9/46.4/67.7` | `63.9/80.6/87.5` | `0.4368` | `0.5603` | `10` | `6/7` | `11.5` | `20.19` | `1.52` | `175.4` |
| `2b` Token-safe | `13.1/58.9/90.5` | `10.0/45.0/69.1` | `61.1/80.6/87.5` | `0.4326` | `0.5404` | `10` | `6/7` | `11.5` | `81.63` | `2.44` | `74.5` |
| `3a` Max incoming | `27.4/69.0/88.7` | `20.9/52.7/67.7` | `66.7/76.4/88.9` | `0.5054` | `0.6364` | `11` | `6/7` | `11.5` | `23.87` | `1.22` | `74.3` |
| `3b` Target degree | `32.7/70.2/90.5` | `25.0/53.6/69.1` | `52.8/72.2/86.1` | `0.5062` | `0.6120` | `10` | `6/7` | `11.5` | `24.31` | `3.72` | `74.2` |
| `3c` Max + degree | `42.9/70.8/91.1` | `32.7/54.1/69.5` | `37.5/70.8/86.1` | `0.5192` | `0.5828` | `11` | `6/7` | `11.5` | `73.79` | `3.14` | `72.7` |
| `4a` FTS5 | `48.2/70.8/91.1` | `36.8/54.1/69.5` | `26.4/61.1/86.1` | `0.5240` | `0.5537` | `10` | `6/7` | `11.5` | `39.08` | `0.69` | `59.2` |
| **`4b` FTS5 facets (ref)** | **`53.0/72.6/92.3`** | **`40.5/55.5/70.5`** | `23.6/59.7/83.3` | `0.5417` | `0.5472` | `10` | `6/7` | `11.5` | `44.98` | `2.36` | `58.8` |
| `4c` FTS5 oracle | `57.1/79.8/95.8` | `43.6/60.9/73.2` | `29.2/61.1/88.9` | `0.5888` | `0.5583` | `11` | `6/7` | `11.5` | `11.50` | `2.27` | `62.0` |
| `5q` Qwen RRF | `55.4/79.2/95.2` | `42.3/60.5/72.7` | `19.4/45.8/70.8` | `0.5657` | `0.3991` | `11` | `undefined (0 empty)` | `0.0` | `9581.28` | `60.27` | `655.8` |
| `5qidf` Qwen IDF | `55.4/78.0/94.0` | `42.3/59.5/71.8` | `18.1/43.1/69.4` | `0.5610` | `0.3897` | `11` | `undefined (0 empty)` | `0.0` | `8962.01` | `58.08` | `657.5` |
| `5b` BGE RRF | `58.3/79.2/95.8` | `44.5/60.5/73.2` | `15.3/55.6/76.4` | `0.5699` | `0.4605` | `10` | `undefined (0 empty)` | `0.0` | `5036.17` | `142.25` | `3920.6` |
| `5bidf` BGE IDF | `57.7/78.0/95.2` | `44.1/59.5/72.7` | `15.3/52.8/76.4` | `0.5666` | `0.4488` | `10` | `undefined (0 empty)` | `0.0` | `4420.44` | `69.62` | `3921.5` |
| `6` Qwen rerank | `59.5/78.6/94.0` | `45.5/60.0/71.8` | `9.7/51.4/75.0` | `0.5646` | `0.4777` | `9` | `undefined (0 empty)` | `0.0` | `4349.62` | `995.11` | `4113.9` |
| `7` BGE sparse | `55.4/76.2/90.5` | `42.3/58.2/69.1` | `12.5/52.8/75.0` | `0.5354` | `0.4951` | `5` | `4/5` (`80.0%`) | `7.7` | `4702.22` | `62.16` | `3921.7` |

- **Zero-dep CLI & evidence provenance note:** `.venv/bin/python -m tools.knowledge_retrieval_benchmark --attempt3-adjudications <adjudicated_220_queries.json> --attempt3-snapshots <sealed-evidence-dir>` verifies every snapshot SHA-256/version and reproduces the exact ranked lists, hit counts (`1`: `24/102/149`, `3a`: `46/116/149`, `3b`: `55/118/152`, `3c`: `72/119/153`, `4a`: `81/119/153`, `4b`: `89/122/155`, `4c`: `96/134/161`), recall, MRR, stale exposure, and abstention metrics for the seven zero-dependency lexical variants. The build-ms, p95-ms, and peak-RSS columns came from isolated Apple M4 Max pilot runs (temporary local model weights/caches under `.runtime/downloads/retrieval-pilot/` were deleted before closeout per `#1417` locality rules, while the sealed Attempt 3 source snapshots remain permanently verified under `.runtime/evidence/authentic-campaign-1385-r3-a09e8060-{s01,s02,s03,campaign}`). Stage 2 Python/JS parity and 69-briefing replay were independently verified against `tools/player_host/knowledge.mjs` (`queryKnowledge` `220/220` full-list parity; `rankOverflowEntries` with explicit all-record delivered-order candidates `220/220` positive-score / `195/220` unfiltered, vs. `35/220` positive-score / `18/220` unfiltered on default briefing candidates) and `tests/test_knowledge_retrieval_benchmark.py` / `tools/player_host/test/knowledge-delivery.test.mjs`.
- **Reranking isolation:** Arm `6` (`Qwen/Qwen3-Reranker-0.6B` over top-25 `5b` hits) measured `953.1 ms` p95 / `614.3 MiB` peak RSS isolated (`969.61 ms` rerank p95 in joint pass, `220/220` repeat top-10 agreement), promoting `28/47` exact first-acceptable baseline IDs from ranks `4`–`10` into the top three (`32/47` any accepted) while changing total hits by `-1` `@3` (`133 -> 132`) and `-3` `@10` (`161 -> 158`) relative to `5b` (recovering `2` and losing `5` `@10`; recovering `9` and losing `10` `@3`).

## Preregistered semantic-gate evaluation (vs. feasible lexical reference `4b`)

The feasible lexical reference is **`4b` (`FTS5 facets`)** (`89/122/155` fact hits). The preregistered gate requires **`>= +3` recovered top-10 fact misses** AND **`>= +5.00 pp` top-3 fact recall lift** on the `168` answer-available queries. No semantic arm clears the diagnostic `4c` oracle control (`96/134/161`).

| Variant | Recovered `@10` IDs | Lost `@10` IDs | Net `@10` | Lift pp avail (`@3`) | Lift pp all (`@3`) | Gate | Net gate | All gate | vs. oracle (`4c`) |
| --- | --- | --- | ---: | ---: | ---: | --- | --- | --- | --- |
| `5q` Qwen RRF | `9, 53, 99, 151, 167, 169, 178` | `91, 211` | `5` | `+6.55` | `+5.00` | `pass` | `pass` | `pass` | `fail` |
| `5qidf` Qwen IDF | `9, 53, 99, 151, 167, 169, 178` | `91, 128, 139, 168` | `3` | `+5.36` | `+4.09` | `pass` | `pass` | `fail` | `fail` |
| **`5b` BGE RRF** | **`9, 53, 133, 151, 160, 169, 178`** | **`87`** | **`6`** | **`+6.55`** | **`+5.00`** | **`pass`** | **`pass`** | **`pass`** | **`fail`** |
| `5bidf` BGE IDF | `9, 53, 99, 133, 151, 160, 169, 178` | `87, 128, 139` | `5` | `+5.36` | `+4.09` | `pass` | `pass` | `fail` | `fail` |
| `6` Qwen rerank | `99, 133, 151, 160, 169, 181` | `46, 87, 91` | `3` | `+5.95` | `+4.55` | `pass` | `pass` | `fail` | `fail` |
| `7` BGE sparse | `9, 135, 151, 160, 169, 178, 181` | `87, 92, 97, 118, 119, 140, 175, 179, 187, 200` | `-3` | `+3.57` | `+2.73` | `fail` | `fail` | `fail` | `fail` |

## Probe checks, stale-competitor exposure, and abstention sensitivity

### Probe subsets and `v119` completion/commitment/threat diagnostics

| Variant | Read `28` (`@1/@3/@10`) | Jug `8` (`@1/@3/@10`) | Threat `6` (`@1/@3/@10`) | Jay `3` (`@1/@3/@10`) | Training `1` (`@1/@3/@10`) | Completion fact/art rank | Inell rank | Pump rank | Jug ranks in call order (`86,87,92,97,98,108,118,119`) |
| --- | --- | --- | --- | --- | --- | --- | ---: | ---: | --- |
| `1` Python BM25 + hop | `11/19/28` | `0/0/8` | `0/1/4` | `1/3/3` | `0/1/1` | `3/1` | `1` | `1` | `5/10/7/7/5/5/7/7` |
| `2a` JS shared kernel | `11/19/28` | `0/0/8` | `0/1/4` | `1/3/3` | `0/1/1` | `3/1` | `1` | `1` | `5/10/7/7/5/5/7/7` |
| `2b` Token-safe | `10/19/28` | `0/0/8` | `0/1/4` | `1/3/3` | `0/1/1` | `3/1` | `1` | `1` | `5/10/7/6/5/5/6/6` |
| `3a` Max incoming | `14/19/28` | `0/3/8` | `0/1/4` | `2/3/3` | `0/1/1` | `4/1` | `1` | `1` | `3/9/7/7/3/3/7/7` |
| `3b` Target degree | `13/18/28` | `0/3/8` | `0/1/4` | `2/3/3` | `0/1/1` | `3/1` | `1` | `1` | `3/9/7/7/3/3/7/7` |
| `3c` Max + degree | `12/18/27` | `0/3/8` | `0/1/4` | `2/3/3` | `0/1/1` | `4/2` | `1` | `1` | `3/8/7/6/3/3/6/6` |
| `4a` FTS5 | `11/17/26` | `0/2/8` | `2/2/4` | `2/3/3` | `0/1/1` | `3/2` | `1` | `1` | `3/8/6/6/4/3/6/6` |
| `4b` FTS5 facets | `11/17/25` | `0/2/8` | `2/2/4` | `2/3/3` | `0/1/1` | `3/2` | `1` | `1` | `3/8/6/6/4/3/6/6` |
| `4c` FTS5 oracle | `11/18/26` | `0/6/8` | `2/3/5` | `2/3/3` | `0/1/1` | `3/2` | `1` | `1` | `2/7/4/3/2/2/2/2` |
| `5q` Qwen RRF | `7/14/21` | `0/2/8` | `1/3/4` | `2/3/3` | `0/1/1` | `3/2` | `1` | `1` | `2/5/4/4/7/2/4/5` |
| `5qidf` Qwen IDF | `7/14/20` | `0/2/8` | `1/1/4` | `2/3/3` | `0/1/1` | `3/2` | `1` | `1` | `2/5/4/5/10/2/5/5` |
| `5b` BGE RRF | `9/16/22` | `0/2/7` | `2/4/5` | `3/3/3` | `1/1/1` | `3/2` | `1` | `1` | `3/12/6/6/6/3/5/6` |
| `5bidf` BGE IDF | `9/14/21` | `0/2/7` | `2/4/5` | `2/3/3` | `0/1/1` | `3/2` | `1` | `1` | `3/11/6/5/7/3/5/6` |
| `6` Qwen rerank | `10/16/21` | `0/2/7` | `4/5/5` | `3/3/3` | `1/1/1` | `3/2` | `1` | `1` | `2/15/5/5/9/2/6/5` |
| `7` BGE sparse | `10/16/23` | `0/0/3` | `1/4/5` | `2/3/3` | `0/1/1` | `2/4` | `1` | `1` | `5/11/—/—/9/5/—/—` |

### Stale-competitor exposure and unavailable-query abstention sensitivity

| Variant | Stale before hit | Including top-ten misses | Jug before hit | Jug including misses | Precision % | Unavailable recall % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `1` Python BM25 + hop | `10` | `11` | `8` | `8` | `85.7` | `11.5` |
| `2a` JS shared kernel | `10` | `11` | `8` | `8` | `85.7` | `11.5` |
| `2b` Token-safe | `10` | `11` | `8` | `8` | `85.7` | `11.5` |
| `3a` Max incoming | `11` | `11` | `8` | `8` | `85.7` | `11.5` |
| `3b` Target degree | `10` | `11` | `8` | `8` | `85.7` | `11.5` |
| `3c` Max + degree | `11` | `11` | `8` | `8` | `85.7` | `11.5` |
| `4a` FTS5 | `10` | `11` | `8` | `8` | `85.7` | `11.5` |
| `4b` FTS5 facets | `10` | `11` | `8` | `8` | `85.7` | `11.5` |
| `4c` FTS5 oracle | `11` | `11` | `8` | `8` | `85.7` | `11.5` |
| `5q` Qwen RRF | `11` | `11` | `8` | `8` | `—` | `0.0` |
| `5qidf` Qwen IDF | `11` | `11` | `8` | `8` | `—` | `0.0` |
| `5b` BGE RRF | `10` | `11` | `7` | `8` | `—` | `0.0` |
| `5bidf` BGE IDF | `10` | `11` | `7` | `8` | `—` | `0.0` |
| `6` Qwen rerank | `9` | `11` | `7` | `8` | `—` | `0.0` |
| `7` BGE sparse | `5` | `11` | `3` | `8` | `80.0` | `7.7` |

## 69-briefing replay and Stage 2 scorer-parity verification

Replaying all `69` sealed Attempt 3 briefings (preserving working-state projection, `5` recent distinct intents, `8` recent read IDs, source pins, reservations, and overflow policy) showed why naive Stage 1 kernel unification (`tokens` and `2a`) broke hazard retention at `s03/actors/actor-1/host.jsonl:19825` (`knowledge/v81.json:14240`): removing stopword filtering from briefing seed prose added ~`9.69` BM25 points from `"for"`, `"after"`, `"or"`, `"is"`, and `"no"` to `b19-lit-brazier-clean-water-craftable` (lifting its hop from `2.74` to `3.32` and its rank from `25` to `21`), pushing `pump-station-approach-zombie-technician` from rank `21` to `24` outside the standalone slot budget. Keeping full-token indexing (`terms` matching Python `terms_of()`) while scoping `BRIEFING_STOPWORDS` (excluding `'can'` and preserving single-letter hyphenated numeric codes such as `A-23` via Unicode-boundary matching in `briefingSeedTerms`) to `{filterStopwords: true}` briefing calls in `tools/player_host/knowledge.mjs` resolves both failures simultaneously:

| Mode | Query parity vs. Python | Exact live matches | Article slots | Fact slots (standalone) | Open shown | Hazard rows `-/+` | Briefings with hazard | Stale groups | Max chars |
| --- | ---: | ---: | ---: | --- | --- | --- | ---: | ---: | ---: |
| `current` (pre-Stage-2 JS) | `54/220` (`166` diffs) | `69` | `742` | `2,551` (`1,577`) | `101/101` | `0/0` (`255` shown) | `66` | `0` | `23,999` |
| `seeds` (`10` seeds only) | `80/220` | `27` | `744` | `2,550` (`1,576`) | `101/101` | `3/2` (`254` shown) | `66` | `0` | `23,999` |
| `tokens` (no stopwords, `8` seeds) | `118/220` | `1` | `740` | `2,553` (`1,580`) | `101/101` | `24/27` (`258` shown) | `65` (loses `v81`) | `0` | `23,997` |
| `2a` (no stopwords, `10` seeds) | `220/220` | `1` | `742` | `2,556` (`1,583`) | `101/101` | `28/28` (`255` shown) | `65` (loses `v81`) | `0` | `24,000` |
| `2b` (Stage 1 token-safe) | `220/220` (modified Py) | `4` | `746` | `2,554` (`1,578`) | `101/101` | `14/5` (`246` shown) | `66` | `0` | `24,000` |
| `3a` (Max incoming) | `220/220` (vs. `3a` Py) | `1` | `740` | `2,553` | `101/101` | `28/29` | `65` | `0` | `23,999` |
| `3b` (Target degree) | `220/220` (vs. `3b` Py) | `1` | `734` | `2,561` | `101/101` | `26/29` | `65` | `0` | `23,999` |
| `3c` (Max + degree) | `220/220` (vs. `3c` Py) | `1` | `734` | `2,559` | `101/101` | `26/29` | `65` | `0` | `23,999` |
| **Stage 2 unified + seed filter (`tools/player_host/knowledge.mjs`)** | **`220/220` full-list (`queryKnowledge`); `220/220` pos-score (`rankOverflowEntries`, all-record override)** | **`3`** | **`744`** | **`2,550` (`1,577`)** | **`101/101`** | **`15/8` (`248` shown)** | **`66` (keeps `v81`)** | **`0`** | **`23,998`** |

## H2-2026 literature synthesis (cutoff `2026-12-15`)

Targeted full-PDF review across nine 2026 arXiv papers (six from July–December 2026 and three earlier 2026 foundations). Dates reflect arXiv first submission and subsequent revision, not conference publication dates.

| Paper and version | Primary PDF SHA-256 | Evidence from the paper | Transfer to this pilot |
| --- | --- | --- | --- |
| **StateMemBench** · Fan et al. [2608.19652](https://arxiv.org/abs/2608.19652), Aug 20, rev Dec 13 [v2](https://arxiv.org/pdf/2608.19652v2), §6 & limitations | `dceaaa8154a1bdf00d5ed4363fed70c85a3d136c53fb604526fba2555fca1de5` | Across `234` scenarios, representing supersession and dependencies lifts DeepSeek-V4-Flash current-state accuracy from `.205` (dense) to `.363` (`StateMem`; extraction alone `.174`). | An earlier jug sighting can be word-relevant yet wrong about present availability. Keep earlier sightings, retirement, and later outcomes separate; never equate generated answers with fact recall. |
| **REALM** · Song et al. [2609.16053](https://arxiv.org/abs/2609.16053), Sep 13 [v1](https://arxiv.org/pdf/2609.16053v1), Table 3 | `ec862517c9cbff9273c12371ca3625c887eacea9fcb57477851d606ccf8cf3f1` | Heterogeneous graph link reconsolidation after retrieval adds `+2.01` points on LoCoMo and `+2.13` on LongMemEval over the same method without reconsolidation. | Repeated searches can flag curator review candidates, but clicks can also reinforce misleading earlier records. Mutating the store during replay breaks snapshot alignment. |
| **GRIP** · Lakshman et al. [2610.30425](https://arxiv.org/abs/2610.30425), Oct 21 [v1](https://arxiv.org/pdf/2610.30425v1), Tables 2–3 & §5 | `57970562c1b7691a61d14d2a9758bdb06515ddadf150f979e37ac005f9762c72` | Term-based entry points and approximate graph routing speed sparse search `2.5x` over Seismic at `95%` recall@10 on `138M` MS MARCO v2 passages (`7.3 h` build, `~2x` storage). | Approximate vector ANN routing does not transfer to `443`-record exact sparse dot products or the curator's citation graph; inference dominates cost here. |
| **The Fusion Tax** · Chauhan & Agarwal [2610.30612](https://arxiv.org/abs/2610.30612), Oct 22 [v1](https://arxiv.org/pdf/2610.30612v1), §§V–VI | `9518ccdbac3a4e4d89a431f87837b6ea67b976319d68a342108abb62b47e5993` | Across seven BEIR sets, even the best dense-lexical interpolation loses to dense alone on `8–21%` of queries; simple routing transfers poorly and top-30 reranking recovers only part. | Report gained and lost IDs separately and track article/read regressions; compare against feasible lexical control while noting absence of standalone dense control. |
| **Margin-Gated Cascade Reranking** · Tran [2611.38368](https://arxiv.org/abs/2611.38368), Nov 27 [v1](https://arxiv.org/pdf/2611.38368v1), results & §VIII | `48449dc8a200f8cb445056e6de93551c694b023923bed9621d53239303e2c6ad` | Gap-gated reranking depth matched fixed depth `3` within `.01` nDCG@10 across six settings; shuffled depths differed by `< .007`. | Use fixed depth `25`, count promoted IDs and first-stage coverage failures, and avoid importing latency estimates across differing encoders and GPU setups. |
| **LIRK-Bench** · Sladojevic & Arsenović [2612.13986](https://arxiv.org/abs/2612.13986), Dec 8 [v1](https://arxiv.org/pdf/2612.13986v1), §§7–8 | `b856c0e5763075b24d981d75aaa59125815d6fffecd54c0d1cb2a5e2bd6316df` | Kernel differences in masking/padding/clamping/normalization break equivalence against float64; `int4` loses up to `21%` nDCG@10 on small encoders. | Freeze token aggregation and precision before speed claims; Arm `7` tests BGE-M3's linear sparse head rather than ColBERT MaxSim. |
| **AMV-L** · Bamidele [2603.04443](https://arxiv.org/abs/2603.04443), Feb 22 [v1](https://arxiv.org/pdf/2603.04443v1), §§9–10 | `a091c3ca59d997b41ea966eef1e4d94df9439880e48e4367fca6c4b3c0b29c65` | Utility tiers beat TTL by `4.7x` p95; vs. LRU, p95 latency was `3%` higher while p99 latency was `15%` lower (with an unbounded hot tier). | Report index build separately from warm query p95 without inferring eviction or service savings from a small offline store. |
| **vstash** · Steffens [2604.15484](https://arxiv.org/abs/2604.15484), Apr 16 [v1](https://arxiv.org/pdf/2604.15484v1), §§3.2, 4 & 8 | `ee749cee8bfb4c60c1bebee93f2e503d03f9c571c4132fcf694a332ba1e8276c` | FTS5 + dense `k=60` RRF with mean Porter IDF weight moves SciFact `.7255 -> .7263` nDCG@10; within-domain relevance detection F1 `.472`. | Compare fixed and adaptive weights at equal `50`-result caps; do not assume a universal low-score abstention cutoff. |
| **AgentIR** · Yuan et al. [2605.25092](https://arxiv.org/abs/2605.25092), May 24 [v1](https://arxiv.org/pdf/2605.25092v1), §§5–6 | `32a383b7afe8ec9f3f0e1ecf5a2a2c03cfb3bb54cd4ca1e6a8e4cea8b03ccbe2` | BM25 margin gating skips `63%` of dense calls on LongMemEval and `100%` on LoCoMo on static stores. | Any local dense escalation gate requires validation on an independent lineage, distinct from cascade reranking depth. |

## Limits and final disposition

- **Limits:** Retrospective single-reviewer judgments over one correlated lineage (`204/220` queries from `s03`, `197` distinct strings); `0` stale-premise groups appeared across all `69` briefings (leaving stale-group protection under overflow pressure untested); no standalone dense control (`5b` uses FTS5+BGE fusion); no calibrated score-threshold abstention curve.
- **Final disposition (`#1417`):**
  1. **Landed in Stage 2:** Python/JS `bm25_1hop` parity across `harness/player/knowledge.py` and `tools/player_host/knowledge.mjs` (`10` seeds, full-token letter/number record indexing excluding combining marks, shared IEEE-754 `ln(x)` IDF arithmetic, shared multi-character Unicode casefold overrides matching Python across shared-Unicode-version characters, `queryKnowledge` matching Python's positive-score filtering/delivered-order ties/char-trigram fuzzy fallback, and briefing-only `BRIEFING_STOPWORDS` preserving `'can'` and single-letter hyphenated numeric codes such as `A-23`), verified at `220/220` full-list query parity (`queryKnowledge`), `220/220` positive-score parity on `rankOverflowEntries` with explicit all-record delivered-order candidates, and `66/66` hazard-bearing briefings (`v81` preserved).
  2. **Held offline:** Bounded graph spread (`rank_bounded_1hop`) and in-memory SQLite FTS5 + facets (`FTS5Index`) remain published in `tools/knowledge_retrieval_benchmark.py` for zero-dependency offline challenger comparisons; live `harness/player/knowledge.py` defaults stay unchanged until article/read regressions are resolved.
  3. **No live semantic dependencies:** `pyproject.toml` and `package.json` stay untouched; fixed dense-lexical fusion (`5b`) remains deferred pending held-out lineage evaluation and `#1321` owner approval.
