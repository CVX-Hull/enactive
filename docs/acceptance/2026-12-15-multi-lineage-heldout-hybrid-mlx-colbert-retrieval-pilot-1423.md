---
owner: lead
status: historical
kind: study
date: '2026-12-15'
scope: '$0.00 offline dev-vs-held-out multi-lineage retrieval pilot (779 held-out + 220 dev queries, 19 arms across BM25, FTS5, ONNX, MLX, ColBERT) and #1321 No-Go study (#1423)'
---

# Multi-lineage held-out hybrid, MLX, and ColBERT retrieval pilot (`#1423`)

## At a glance

- **Study disposition for `#1321` — No-Go for any live semantic dependency; keep zero-dependency `bm25_1hop` default (existing owner log keeps `#1321` parked in `Backlog`):** Across `220` dev calls (`59` distinct digests) and `779` held-out calls (`29` sealed evidence groups, `323` distinct digests, schemas `delivered-knowledge/1..7`), **zero** of `19` evaluated arms cleared all descriptive pilot screen thresholds on either dev or held-out (`pyproject.toml` and `package.json` retain zero new dependencies; live [`harness/player/knowledge.py`](../../harness/player/knowledge.py) and [`tools/player_host/knowledge.mjs`](../../tools/player_host/knowledge.mjs) defaults stay unchanged). Three independent empirical blockers prevent adoption:
  1. **Out-of-sample fact-lift collapse and article-vs-fact slot tension:** On dev (`220` calls, `168` available), standalone `colbert` passed both fact gates against feasible lexical reference `fts5_facets` (`141/168` `@3`, `161/168` `@10`; `+6` net `@10`, `+11.31 pp` `@3`) **but** collapsed on Article@3 (`35/72` = `48.61%` vs. `bm25_1hop` `58/72` = `80.56%`) and Read-proxy MRR (`0.4495` vs. `0.5603`). On pooled held-out (`779` calls, `567` available), **zero** semantic or hybrid arms passed the `+5.00 pp` `@3` lift gate vs. `fts5_facets` (`457/567` `@3`, `533/567` `@10`): standalone semantic models scored `-17` to `-41` net `@10` and `-2.12` to `-7.94 pp` `@3`; balanced three-channel RRF gained `+2` to `+5` net `@10` while losing `@3` (`-0.35` to `-2.47 pp`) and dropping Article@3 (`46.98%`–`57.72%` vs. `79.19%`); and protecting baseline top-3 articles (`preserve_*`) restored Article@3 (`79.19%`–`79.87%`) at the expense of fact slots (`425`–`438` `@3`, `-3.35` to `-5.64 pp`). Both sensitivity splits (`677` distinct-repo `repo_only` calls across `22` repositories; `434` calls across the `7` named `/6`–`/7` lineages) agreed (`0` passing arms vs. `fts5_facets` or vs. held-out lexical leader `fts5`).
  2. **Memory footprint, latency tails, and routing non-rescue (`AgentIR`):** On held-out (`323` digests), every semantic arm violated the `< 500 MiB` peak RSS gate (`500.8`–`1,045.5 MiB` Darwin `ru_maxrss`, plus `1,349.1 MiB` separate MLX unified-memory peak for 4-bit Qwen3-0.6B), with fresh index `build_ms` (including document inference) `4,718`–`17,902 ms` (vs. `19.0`–`65.1 ms` lexical) and Qwen warm p95 `52.13`–`116.61 ms` (`> 20 ms`). Margin-gated [`AgentIR`](https://arxiv.org/abs/2605.25092) routing (`bm25_margin_route`) bypassed the semantic channel on only `30`–`42 / 779` held-out calls (`94.61%`–`96.15%` escalation rate), retaining full semantic memory cost while failing to deliver meaningful tail latency relief (and dropping `-2` `@3` / `-1` `@10` fact hits on `route_bge`).
  3. **Selective abstention calibration fragility:** Calibrated on dev (`8/9 = 88.89%` precision, `0` lost available facts for `select_bge` and `select_qwen`), selective abstention failed to generalize on held-out: `select_bge` dropped to **`77.27%` (`34/44`) < `85%`** precision while losing `3` `@3` / `9` `@10` facts (`4` `@3` articles); `select_qwen` kept `88.57%` (`31/35`) precision on pooled held-out (losing `2` `@3` / `3` `@10` facts) **but** dropped below `85%` on both `repo_only` (`18/22 = 81.82%`, losing `2/3` facts) and `named` (`8/11 = 72.73%`, losing `1/2` facts), while failing fact, latency, and RSS gates. Meanwhile, zero-dependency `lex_rrf` (`bm25_1hop` + `fts5_facets` at `k=10`) achieved `0.5867` dev / `0.5546` held Read MRR (`65.11 ms` build, `1.58 ms` p95, `135.9 MiB` RSS) with zero new dependencies.
- **Zero-dependency CLI replay preserved in `tools/knowledge_retrieval_benchmark.py`:** `rrf_fuse`, `bm25_margin_route`, `evaluate_abstention_curve`, multi-lineage `evaluate_adjudicated_arm` non-collision, and `--multilin-adjudications ... --snapshots-root ...` (`multilin-lexical-benchmark/1`) reproduce exact rankings and scoring metrics for all five zero-dependency lexical arms across all `779` held-out and `220` dev calls with mandatory per-path SHA-256 verification and strict path containment.
- **Strictly `$0.00` spent, zero game launches, zero PNG reads:** Executed offline on Apple Silicon (`Apple M4 Max`, `64 GiB`) from detached commit `e39784b318e239aa44cfbfe2af2855b7b6e42945`.

[Issue #1423](https://github.com/CVX-Hull/enactive/issues/1423) · [Parent #1414](https://github.com/CVX-Hull/enactive/issues/1414) · [Issue #1321](https://github.com/CVX-Hull/enactive/issues/1321) · [Outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [`#1417` dev pilot](2026-12-15-retrieval-parity-7arm-benchmark-and-local-pilot-1417.md) · [Attempt 3 (`a09e8060`, `#1385`)](2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md) · [Benchmark tool](../../tools/knowledge_retrieval_benchmark.py)

## Hardware, corpus denominators, and SHA-256 provenance

- **Environment:** `Apple M4 Max` (`arm64`, `64 GiB` / `68,719,476,736` bytes RAM, `16` CPU cores: `12` performance and `4` efficiency), `macOS-27.2.1-arm64-arm-64bit-Mach-O`, Python `3.13.18` (pilot runtime), SQLite `3.54.1`, detached base commit `e39784b318e239aa44cfbfe2af2855b7b6e42945`. Provider spend `$0.00`, `0` game launches, `0` PNG reads.
- **Dev vs. held-out splits:**
  - **`dev` (`220` calls, `168` available, `72` article-eligible, `28` read proxies):** Unchanged `#1417` Attempt 3 benchmark (`dev_attempt3_220.json`, SHA-256 `cbe40ace94782c0e714f01f3a8f280c9bf13d05cbafed7b2b98bbab495f8f71a`), `197` unique query strings, `60` snapshot paths / `59` distinct digests (`443` records at `v119`), `100%` `delivered-knowledge/7`.
  - **`held` (`779` calls, `567` available, `149` article-eligible, `81` read proxies):** Exhaustive non-dev inventory (`heldout_multilin_queries.json`, SHA-256 `7b40cc2deeb0538463a3e4e5d2694b5993ac9f0508d63133d9cf91942f57705c`) across all `386` `host.jsonl` files in `.runtime/evidence/` (`122` hosts with query starts, `999/999` starts paired with non-error results, `788` manifest/update entries verified). Spans `29` evidence groups (grouped by lineage/study; `withholding-study-651` aggregates `47` distinct study sessions), `710` distinct query strings (`11` shared with dev), `348` snapshot paths, `323` distinct digests (`0` queried digests cross the dev/held-out boundary), and all `7` historical schemas (`102` `/1`, `4` `/2`, `41` `/3`, `92` `/4`, `63` `/5`, `439` `/6`, `38` `/7`).
  - **`repo_only` sensitivity (`677` calls, `521` available, `127` article-eligible, `81` read proxies):** Excludes all `102` schema-1 calls lacking `repository_id`, covering `22` repository-bearing lineages (`275` paths / `271` digests, `0` shared `repository_id`s with dev).
  - **`named` sensitivity (`434` calls, `334` available, `62` article-eligible, `56` read proxies):** The `7` named recent `/6`–`/7` lineages (`authentic-campaign-1385-7b12c3b3`, `authentic-campaign-1385-r2-64907c94`, `continuous-play-validation-1170-bd781801`, `endurance-continuous-play-1267-r2-e0aadb65`, `endurance-continuous-play-1267-r3-0774dcaa`, `post-1285-multi-day-validation-1304-r4-aa0683c3`, `post-continuity-1339-c1fc460a`; `165` paths / `164` digests; the largest group `aa0683c3` accounts for `236` calls and `40/81` held-out read proxies).

### Pinned model revisions, representation, and verification digests

| Key | Model repository | Pinned commit | License | Representation & quantization | Primary weight SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `qwen` | [`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/tree/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3) | `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` | `apache-2.0` | MLX Metal 4-bit affine (`group_size=64`), FP16 norms/activations, 28 causal blocks, last-token pooling, `1,024`-dim L2-normalized | Upstream `model.safetensors`: `0437e45c94563b09e13cb7a64478fc406947a93cb34a7e05870fc8dcd48e23fd`; local `mlx4.safetensors`: `8aab0e435fe80cf84f483bd0a6af8a94156ec4e844e29ecbf84f7609e7bcac73` |
| `bge` | [`Xenova/bge-base-en-v1.5`](https://huggingface.co/Xenova/bge-base-en-v1.5/tree/4d6cd88e18e51a5e020c2c305726d76ada9c03cf) (derived from [`BAAI/bge-base-en-v1.5`](https://huggingface.co/BAAI/bge-base-en-v1.5)) | `4d6cd88e18e51a5e020c2c305726d76ada9c03cf` | `mit` | ONNX Runtime CPU `model_int8.onnx` (`4` intra-op / `1` inter-op threads, batch `1`), CLS pooling, `768`-dim L2-normalized | `onnx/model_int8.onnx`: `b83dfe249580ff1c2d0dcebe61ee565b1f6dcd5c2469632773d4508b9efd0889` |
| `colbert` | [`answerdotai/answerai-colbert-small-v1`](https://huggingface.co/answerdotai/answerai-colbert-small-v1/tree/934fa8bb4ce2284f4c2baa232d81aca4d076fa5e) | `934fa8bb4ce2284f4c2baa232d81aca4d076fa5e` | `apache-2.0` | ONNX Runtime CPU root `model.onnx` FP32 with trained `96`-dim projection, true token-level exhaustive MaxSim (`32` query positions with MASK attention masking, `220`-token doc cap, punctuation stripped) | `model.onnx`: `bd4bee8b055ed7a8e8b6e401792ae6e9137d9712c35eaa16f915ba69cae6d633` |

- **Model config/tokenizer SHA-256s:** `qwen` (`config.json` `b5bf1f51fc45be473a54718cef92448d90a1be001bf9b9a44b8c7f10a19feaa9`, `tokenizer_config.json` `253153d0738ceb4c668d2eff957714dd2bea0b56de772a9fdccd96cbf517e6a0`, `tokenizer.json` `def76fb086971c7867b829c23a26261e38d9d74e02139253b38aeb9df8b4b50a`, `README.md` `c34d9b7e5a267ad3fdd13227a253686bc90844ff4744a2a6a86c7c905e3d06f3`); `bge` (`config.json` `d83c21fa7366994560727112ef0a31d8a2ec1c280c2a3e66326fdb877f64c91e`, `tokenizer_config.json` `9261e7d79b44c8195c1cada2b453e55b00aeb81e907a6664974b4d7776172ab3`, `tokenizer.json` `d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66`, `README.md` `1963d4a1a4eddad5efb3c46c9a26d4b4738f13e3f1f6c09117b4d4ee17b515bd`); `colbert` (`config.json` `8a7ef3067ec44d7909d28daaf0cd52a6739a25e689252789b0927c593e17b121`, `tokenizer_config.json` `0b29c7bfc889e53b36d9dd3e686dd4300f6525110eaa98c76a5dafceb2029f53`, `tokenizer.json` `d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66`, `README.md` `5852bad161ce37c95108ffd1b1d862abdff536f2c9efb66bdc37db688571a7a1`).
- **Retained local artifact bundle & retention policy (`S-EVIDENCE`):** All primary non-model outputs, adjudicated splits, per-group subprocess measurements (`runs/`), per-query scored rows (`scored/{dev,held}.json`), abstention sweeps (`sweeps.json`), and pilot scripts are retained locally under `.runtime/evaluations/retrieval-pilot-1423/` (untracked local retention alongside prior offline probe bundles; sealed `.runtime/evidence/` stays unmodified at `266/266`, and temporary venv/model weights under `.runtime/downloads/retrieval-pilot-1423/` were deleted before closeout).
- **Primary output SHA-256 manifest (`.runtime/evaluations/retrieval-pilot-1423/`):** `pilot_1423_results.json` `54347de0432221353989d375bc64e141b1acc0d2df829c0146d233230ec2b2bf` (`856,364` B); `calibration.json` `31cf108e46b4073496f8323c2a765d646d1a167f33d5e2c3c989e5265484e50d` (`2,469` B); `scored/dev.json` `a8bd1b546f6af8e0f9aba8456e74dcbb8bf51e3651142a63600c25a9ddfa555d` (`2,494,651` B); `scored/held.json` `b30f2c610ce44378166b0108291f5750916335160bb424568027d579f461cc76` (`8,628,793` B); `raw_heldout.json` `90dc2fd7de871d0a494285cd7653711b9d05f9c68f893c923f68a42446e84223` (`1,020,759` B); `pilot_1423_report.md` `9ed05f9a38c6d9401f383924f138e550fc8a7cb409429a53c1cbde1e9449b274` (`47,620` B); `lineages.md` `7d5e3fd4ed96568f74218e85f8c1be8394d27394150debbda10a04be13d72fc3` (`152,063` B).
- **Pilot script & input SHA-256 manifest (`.runtime/evaluations/retrieval-pilot-1423/`):** `run_pilot_1423.py` `919793deea896212bd5d5bbc9d624244947985e5ddcaeb2cd762827b57350a08`; `evaluate.py` `382aab85f8c25c077a67f908aeacff4517fc659f719b34d695f3e11005f413d0`; `extract_heldout.py` `0e9c1eb7b1399599bad1ca17199021886194d1fe0c5d9cc83fb49eb136bbfcc7`; `encoders.py` `51f2b35cf5202ae47d75b341c6147897d75ac44d89952ef9f7d5df1fa6e5eebc`; `calibrate.py` `6581dd4ff8ca9765885ae049c3d1fb22a31d64d8f0f6718073585403a92ec834`; `parity.py` `d12507e2970dc826884a67896f6005d8e8e732b0bbd10f1a7ee9f5fa15fd8ddc`; `verify.py` `31fd802ff21cdc3f11ff582b683514aeb5b228f5df3fda500d7f918e31f87a00`; `report.py` `8df57b256a847ae1399c486de7efc39d42ac08447b8ce5a365ece890f02de8e4`; `models.json` `f6e9efe198e1cf3daf1e1483e76a0497a264e68e26a90b0af8e22a52d9f1a09f`; `frozen.json` `b8627cf236e5730c84c3fb59d9d43f807cdf26ca1fb5e3640bda091f40daceaa`; `sweeps.json` `8841a10b097dcb7757849dcb994b4e28d2b00d34e16753f68f34720ce2b650d9`; `trace_audit.json` `1e2289ff2d2c7d8c8ec06e90cea22465d466902a429ef1f9d720dee34ebe35be`; `historical_parity.json` `146a24eac8a4c30cd5d6bded849b17cd818b8ab3aa03307b0e1b1177ee7abf78`; `reproduce.sh` `d18ab84ab42b4511199fbd1d49f4adf6648764c4dc7a371d0ca42bd9c5fc23e3`; `requirements.txt` `9e539a7b7b06e5dabc3e607ee76f8fae260dc5c483e45e76eb1ca4710f0a5def`; `judge.py` `50d0585a095dd3bb57aa02a65ed5d5fa26fe5ee1aba975ebc866fbe6c249a345`; `finalize_labels.py` `621ffceb797c5edf2c1b93d05bd838b41c44043de598070e0546fba2b66a9e0c`; `checklabels.py` `e66fa481f982833efcae1ecf3093459fa005aa526ca832a3be20a62bf7a3c100`; `models.py` `7823dce9a642093aa29f2fe8cf9b8a84c432a730140b6b9a0c7875a64ec7a982`; `env.sh` `e8db8b75e656f7dba07e01a15e65bf65c06c4989ee64e0e863f47855a945f496`; `method.md` `ee94b5e8cbc7eec6c320bb0ef551623e2e4d2b23859f55dc52ec6c61a9a4c835`; `article_choices.txt` `048bd4a6d46671676c9b7670ecaea392d3768576fad2f31c3867fc9671888fb1`; `decisions.txt` `2bede4e9a9db3bffd163f497b04f3803d76cb6dabc0d09243582eeaf8ca93be6`; `unavailable.txt` `65f605111a8123b4ece0375e1ba6bc7f3a41b255b3e8e86c7fa60e8de8ec9474`.
- **Verification commands (run from the repository root / main checkout; zero external dependencies):**
  - `W="$PWD" E="$PWD/.runtime/evidence" D="$PWD/.runtime/downloads/retrieval-pilot-1423" .venv/bin/python .runtime/evaluations/retrieval-pilot-1423/verify.py` (uses an absolute `E` path because retained `verify.py` checks `Path.resolve().is_relative_to(E)`; re-verifies all `26` hashes in `pilot_1423_results.json`, all `788` sealed snapshot manifest entries, `18,981` warm calls across `19` arms × `30` groups, all pooled counts & MRR against `scored/{dev,held}.json`, and all `8` 2,626-point sweeps without requiring `D` to exist).
  - `.venv/bin/python -m tools.knowledge_retrieval_benchmark --multilin-adjudications .runtime/evaluations/retrieval-pilot-1423/heldout_multilin_queries.json --snapshots-root .runtime/evidence --json` (and similarly for `dev_attempt3_220.json`) reproduces exact rankings and metrics for the five zero-dependency lexical arms directly from sealed `.runtime/evidence/`.

## Split gate summary and dev (`220`) vs. held-out (`779`) comparison

Every candidate arm's hyperparameters were calibrated on dev and saved to `frozen.json` before held-out execution: protected RRF (`w / (10 + rank)`, ties broken by `bm25_1hop`, `fts5_facets`, semantic order; retaining baseline top-3 articles at their exact slots) selected `BM25 weight = 0.25` for `bge` and `qwen` and `0.5` for `colbert`; AgentIR routing selected gap threshold `0.6` (`bge`) and `0.7` (`qwen`, `colbert`); selective abstention selected `(cos <= 0.52, margin <= 0.05, zero=True)` for `bge` and `(cos <= 0.39, margin <= 0.10, zero=True)` for `qwen`. Descriptive pilot screen thresholds vs. lexical reference `fts5_facets` (evaluated as pooled point estimates per `method.md`, not a cluster-resampled claim-deciding test) require: `Net@10 >= +3`, `Δ@3 >= +5.00 pp` (available), `Article@3 >= bm25_1hop`, `Read MRR >= bm25_1hop`, `Abstention precision >= 85%` (`> 0` empties), `warm p95 < 20 ms`, and `peak RSS < 500 MiB`.

| Split | Calls / avail / art / read | Lexical leader | Both fact gates vs. `4b` | All gates vs. `4b` | All gates vs. leader |
| --- | --- | --- | --- | --- | --- |
| `dev` | `220 / 168 / 72 / 28` | `fts5_facets` | `colbert` | `none` | `none` |
| `held` | `779 / 567 / 149 / 81` | `fts5` | `none` | `none` | `none` |
| `repo_only` | `677 / 521 / 127 / 81` | `fts5` | `none` | `none` | `none` |
| `named` | `434 / 334 / 62 / 56` | `fts5` | `none` | `none` | `none` |

### Dev (`220` Attempt 3 calls, `59` distinct digests)

| Arm | Fact avail % (`@1/@3/@10`) | Fact all % (`@1/@3/@10`) | Article % (`@1/@3/@10`) | MRR | Read | Stale | Correct/empty | Prec % | Absent R % | Esc % | Mean × | P95 × | Build ms | P95 ms | RSS MiB | MLX MiB | Net@10 / Δ@3 pp | Joint |
| --- | --- | --- | --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `bm25_1hop` | `14.29/60.71/88.69` | `10.91/46.36/67.73` | `63.89/80.56/87.50` | `0.4368` | `0.5603` | `10/11` | `6/7` | `85.71` | `11.54` | — | — | — | `45.17` | `0.68` | `77.9` | — | `-6` / `-11.90` | `FAIL` |
| `bounded_max` | `27.38/69.05/88.69` | `20.91/52.73/67.73` | `66.67/76.39/88.89` | `0.5054` | `0.6364` | `11/11` | `6/7` | `85.71` | `11.54` | — | — | — | `45.80` | `0.61` | `76.2` | — | `-6` / `-3.57` | `FAIL` |
| `fts5` | `48.21/70.83/91.07` | `36.82/54.09/69.55` | `26.39/61.11/86.11` | `0.5240` | `0.5537` | `10/11` | `6/7` | `85.71` | `11.54` | — | — | — | `10.76` | `0.28` | `63.4` | — | `-2` / `-1.79` | `FAIL` |
| `fts5_facets` | `52.98/72.62/92.26` | `40.45/55.45/70.45` | `23.61/59.72/83.33` | `0.5417` | `0.5472` | `10/11` | `6/7` | `85.71` | `11.54` | — | — | — | `10.61` | `0.42` | `63.6` | — | `0` / `0.00` | `FAIL` |
| `lex_rrf` | `38.10/70.24/89.29` | `29.09/53.64/68.18` | `51.39/75.00/87.50` | `0.5264` | `0.5867` | `10/11` | `6/7` | `85.71` | `11.54` | — | — | — | `56.05` | `1.46` | `80.5` | — | `-5` / `-2.38` | `FAIL` |
| `bge` | `54.17/77.98/92.26` | `41.36/59.55/70.45` | `13.89/50.00/73.61` | `0.5472` | `0.3949` | `5/5` | `0/0` | — | `0.00` | — | — | — | `6568.87` | `4.62` | `483.9` | — | `0` / `+5.36` | `FAIL` |
| `qwen` | `58.93/73.21/86.90` | `45.00/55.91/66.36` | `11.11/44.44/66.67` | `0.5436` | `0.3269` | `4/8` | `0/0` | — | `0.00` | — | — | — | `4341.58` | `9.08` | `548.3` | `1297.2` | `-9` / `+0.60` | `FAIL` |
| `colbert` | `57.14/83.93/95.83` | `43.64/64.09/73.18` | `13.89/48.61/83.33` | `0.5753` | `0.4495` | `10/11` | `0/0` | — | `0.00` | — | — | — | `2693.57` | `6.33` | `808.5` | — | `+6` / `+11.31` | `FAIL` |
| `balanced_bge` | `51.79/80.36/90.48` | `39.55/61.36/69.09` | `31.94/62.50/87.50` | `0.5633` | `0.5408` | `8/9` | `0/0` | — | `0.00` | — | — | — | `7118.37` | `5.89` | `510.0` | — | `-3` / `+7.74` | `FAIL` |
| `preserve_bge` | `13.10/67.26/91.07` | `10.00/51.36/69.55` | `63.89/80.56/88.89` | `0.4517` | `0.5399` | `8/8` | `0/0` | — | `0.00` | — | — | — | `6647.68` | `6.00` | `509.3` | — | `-2` / `-5.36` | `FAIL` |
| `route_bge` | `13.10/67.26/91.07` | `10.00/51.36/69.55` | `63.89/80.56/88.89` | `0.4506` | `0.5438` | `8/8` | `0/0` | — | `0.00` | `94.55` | `1.08` | `1.07` | `6639.67` | `5.63` | `493.9` | — | `-2` / `-5.36` | `FAIL` |
| `select_bge` | `13.10/67.26/91.07` | `10.00/51.36/69.55` | `63.89/80.56/88.89` | `0.4517` | `0.5399` | `8/8` | `8/9` | `88.89` | `15.38` | — | — | — | `6700.48` | `5.88` | `495.5` | — | `-2` / `-5.36` | `FAIL` |
| `balanced_qwen` | `50.60/77.38/91.67` | `38.64/59.09/70.00` | `30.56/59.72/87.50` | `0.5531` | `0.4932` | `10/11` | `0/0` | — | `0.00` | — | — | — | `4389.36` | `8.93` | `564.0` | `1297.2` | `-1` / `+4.76` | `FAIL` |
| `preserve_qwen` | `13.10/67.86/91.67` | `10.00/51.82/70.00` | `63.89/80.56/87.50` | `0.4442` | `0.5022` | `10/11` | `0/0` | — | `0.00` | — | — | — | `4434.84` | `8.52` | `563.2` | `1297.2` | `-1` / `-4.76` | `FAIL` |
| `route_qwen` | `13.10/67.86/91.67` | `10.00/51.82/70.00` | `63.89/80.56/87.50` | `0.4442` | `0.5022` | `10/11` | `0/0` | — | `0.00` | `97.73` | `1.05` | `1.04` | `4419.46` | `8.20` | `562.2` | `1297.2` | `-1` / `-4.76` | `FAIL` |
| `select_qwen` | `13.10/67.86/91.67` | `10.00/51.82/70.00` | `63.89/80.56/87.50` | `0.4442` | `0.5022` | `10/11` | `8/9` | `88.89` | `15.38` | — | — | — | `4406.63` | `9.01` | `562.5` | `1297.2` | `-1` / `-4.76` | `FAIL` |
| `balanced_colbert` | `49.40/76.79/92.26` | `37.73/58.64/70.45` | `33.33/66.67/87.50` | `0.5546` | `0.5379` | `10/11` | `0/0` | — | `0.00` | — | — | — | `2701.66` | `6.92` | `818.2` | — | `0` / `+4.17` | `FAIL` |
| `preserve_colbert` | `14.29/63.10/92.86` | `10.91/48.18/70.91` | `63.89/80.56/88.89` | `0.4529` | `0.5606` | `9/11` | `0/0` | — | `0.00` | — | — | — | `2641.30` | `8.29` | `818.8` | — | `+1` / `-9.52` | `FAIL` |
| `route_colbert` | `14.29/63.10/92.26` | `10.91/48.18/70.45` | `63.89/80.56/88.89` | `0.4523` | `0.5606` | `9/11` | `0/0` | — | `0.00` | `97.73` | `1.18` | `1.36` | `2615.37` | `6.11` | `811.4` | — | `0` / `-9.52` | `FAIL` |

Note on `dev`: `preserve_colbert` vs. `route_colbert` (`92.86` vs. `92.26` `@10` avail) lost `1` `@10` hit (`156 -> 155`, `route_colbert` bypassed `5/220` calls). On dev, **only** `colbert` passed both `Net@10` (`+6`) and `Lift@3` (`+11.31 pp`), while failing `Article@3` (`35/72 < 58/72`), `Read MRR` (`0.4495 < 0.5603`), `Precision` (`0/0`), and `RSS` (`808.5 MiB >= 500 MiB`).

### Held-out (`779` multi-lineage calls, `29` evidence groups, `323` distinct digests)

| Arm | Fact avail % (`@1/@3/@10`) | Fact all % (`@1/@3/@10`) | Article % (`@1/@3/@10`) | MRR | Read | Stale | Correct/empty | Prec % | Absent R % | Esc % | Mean × | P95 × | Build ms | P95 ms | RSS MiB | MLX MiB | Net@10 / Δ@3 pp | Gate checks failed |
| --- | --- | --- | --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `bm25_1hop` | `42.50/75.48/92.59` | `30.94/54.94/67.39` | `61.75/79.19/94.63` | `0.5148` | `0.5398` | `23/28` | `24/25` | `96.00` | `11.32` | — | — | — | `47.72` | `0.86` | `133.6` | — | `-8` / `-5.11` | `Net, Lift` |
| `bounded_max` | `50.79/77.60/92.77` | `36.97/56.48/67.52` | `49.66/71.81/91.95` | `0.5379` | `0.5648` | `21/26` | `24/25` | `96.00` | `11.32` | — | — | — | `45.82` | `0.68` | `134.1` | — | `-7` / `-3.00` | `Net, Lift, Art` |
| `fts5` | `61.90/80.07/94.18` | `45.06/58.28/68.55` | `15.44/50.34/82.55` | `0.5476` | `0.5679` | `18/22` | `23/24` | `95.83` | `10.85` | — | — | — | `19.02` | `0.32` | `113.7` | — | `+1` / `-0.53` | `Net, Lift, Art` |
| `fts5_facets` | `61.20/80.60/94.00` | `44.54/58.66/68.42` | `14.77/49.66/83.22` | `0.5453` | `0.5765` | `18/22` | `23/24` | `95.83` | `10.85` | — | — | — | `19.06` | `0.48` | `111.6` | — | `0` / `0.00` | `Net, Lift, Art` |
| `lex_rrf` | `51.15/79.54/93.65` | `37.23/57.89/68.16` | `38.26/68.46/93.29` | `0.5308` | `0.5546` | `20/24` | `23/24` | `95.83` | `10.85` | — | — | — | `65.11` | `1.58` | `135.9` | — | `-2` / `-1.06` | `Net, Lift, Art` |
| `bge` | `61.20/78.48/90.65` | `44.54/57.12/65.98` | `5.37/33.56/62.42` | `0.5256` | `0.4380` | `18/22` | `0/0` | — | `0.00` | — | — | — | `12931.25` | `5.84` | `500.8` | — | `-19` / `-2.12` | `Net, Lift, Art, Read, Prec, RSS` |
| `qwen` | `54.32/72.66/86.77` | `39.54/52.89/63.16` | `8.05/24.83/44.97` | `0.4851` | `0.3654` | `17/24` | `0/0` | — | `0.00` | — | — | — | `11270.79` | `53.00` | `598.3` | `1349.1` | `-41` / `-7.94` | `Net, Lift, Art, Read, Prec, P95, RSS` |
| `colbert` | `60.85/77.78/91.01` | `44.29/56.61/66.24` | `9.40/35.57/64.43` | `0.5291` | `0.5354` | `19/22` | `0/0` | — | `0.00` | — | — | — | `5090.62` | `6.63` | `1012.3` | — | `-17` / `-2.82` | `Net, Lift, Art, Read, Prec, RSS` |
| `balanced_bge` | `59.44/80.25/94.89` | `43.26/58.41/69.06` | `20.81/53.69/89.26` | `0.5458` | `0.5814` | `22/24` | `0/0` | — | `0.00` | — | — | — | `14313.69` | `11.69` | `524.5` | — | `+5` / `-0.35` | `Lift, Art, Prec, RSS` |
| `preserve_bge` | `45.50/77.25/95.41` | `33.12/56.23/69.45` | `61.75/79.87/87.92` | `0.5339` | `0.5354` | `22/23` | `0/0` | — | `0.00` | — | — | — | `13296.59` | `7.94` | `536.4` | — | `+8` / `-3.35` | `Lift, Read, Prec, RSS` |
| `route_bge` | `45.50/76.90/95.24` | `33.12/55.97/69.32` | `61.75/79.87/87.92` | `0.5336` | `0.5354` | `22/23` | `0/0` | — | `0.00` | `94.61` | `1.13` | `1.15` | `17901.55` | `6.90` | `541.3` | — | `+7` / `-3.70` | `Lift, Read, Prec, RSS` |
| `select_bge` | `45.33/76.72/93.83` | `32.99/55.84/68.29` | `61.07/77.18/84.56` | `0.5286` | `0.5354` | `22/23` | `34/44` | `77.27` | `16.04` | — | — | — | `14404.45` | `7.85` | `535.7` | — | `-1` / `-3.88` | `Net, Lift, Art, Read, Prec, RSS` |
| `balanced_qwen` | `57.67/79.72/94.36` | `41.98/58.02/68.68` | `14.77/46.98/89.26` | `0.5312` | `0.5677` | `20/24` | `0/0` | — | `0.00` | — | — | — | `11430.50` | `64.36` | `625.4` | `1349.1` | `+2` / `-0.88` | `Net, Lift, Art, Prec, P95, RSS` |
| `preserve_qwen` | `44.44/75.48/95.06` | `32.35/54.94/69.19` | `61.75/79.19/86.58` | `0.5304` | `0.5404` | `20/24` | `0/0` | — | `0.00` | — | — | — | `11893.45` | `77.78` | `621.7` | `1349.1` | `+6` / `-5.11` | `Lift, Prec, P95, RSS` |
| `route_qwen` | `44.44/75.48/95.06` | `32.35/54.94/69.19` | `61.75/79.19/86.58` | `0.5304` | `0.5404` | `20/24` | `0/0` | — | `0.00` | `96.15` | `0.87` | `0.67` | `11535.96` | `116.61` | `621.3` | `1349.1` | `+6` / `-5.11` | `Lift, Prec, P95, RSS` |
| `select_qwen` | `44.27/75.13/94.53` | `32.22/54.69/68.81` | `61.75/79.19/86.58` | `0.5284` | `0.5404` | `20/24` | `31/35` | `88.57` | `14.62` | — | — | — | `11410.15` | `52.13` | `621.9` | `1349.1` | `+3` / `-5.47` | `Lift, P95, RSS` |
| `balanced_colbert` | `58.38/78.13/94.89` | `42.49/56.87/69.06` | `23.49/57.72/88.59` | `0.5435` | `0.5988` | `23/25` | `0/0` | — | `0.00` | — | — | — | `5353.94` | `8.69` | `1043.8` | — | `+5` / `-2.47` | `Lift, Art, Prec, RSS` |
| `preserve_colbert` | `45.68/74.96/95.06` | `33.25/54.56/69.19` | `61.75/79.87/88.59` | `0.5326` | `0.5708` | `22/24` | `0/0` | — | `0.00` | — | — | — | `4718.51` | `8.41` | `1045.5` | — | `+6` / `-5.64` | `Lift, Prec, RSS` |
| `route_colbert` | `45.68/74.96/95.06` | `33.25/54.56/69.19` | `61.75/79.87/88.59` | `0.5326` | `0.5708` | `22/24` | `0/0` | — | `0.00` | `96.15` | `1.08` | `1.09` | `5053.02` | `7.74` | `1034.0` | — | `+6` / `-5.64` | `Lift, Prec, RSS` |

## Sensitivity pools (`repo_only` and `named`)

### `repo_only` (`677` calls, `521` available, `127` article-eligible, `81` read proxies, `271` distinct digests)

| Arm | Fact avail % | Article % | MRR | Read | Stale | Correct/empty | Prec % | Net@10 / Δ@3 pp | Joint |
| --- | --- | --- | ---: | ---: | --- | --- | ---: | --- | --- |
| `bm25_1hop` | `44.91/75.43/92.32` | `64.57/79.53/94.49` | `0.5500` | `0.5398` | `23/28` | `13/14` | `92.86` | `-9` / `-4.03` | `FAIL` |
| `bounded_max` | `51.63/76.78/92.51` | `49.61/71.65/91.34` | `0.5652` | `0.5648` | `21/26` | `13/14` | `92.86` | `-8` / `-2.69` | `FAIL` |
| `fts5` | `60.46/78.89/94.24` | `16.54/49.61/80.31` | `0.5698` | `0.5679` | `18/22` | `12/13` | `92.31` | `+1` / `-0.58` | `FAIL` |
| `fts5_facets` | `59.69/79.46/94.05` | `15.75/48.82/81.10` | `0.5671` | `0.5765` | `18/22` | `12/13` | `92.31` | `0` / `0.00` | `FAIL` |
| `lex_rrf` | `53.36/78.69/93.67` | `37.80/66.93/92.91` | `0.5634` | `0.5546` | `20/24` | `12/13` | `92.31` | `-2` / `-0.77` | `FAIL` |
| `bge` | `60.08/78.12/89.83` | `4.72/29.92/61.42` | `0.5477` | `0.4380` | `18/22` | `0/0` | — | `-22` / `-1.34` | `FAIL` |
| `qwen` | `53.36/72.17/86.95` | `7.87/22.05/42.52` | `0.5071` | `0.3654` | `17/24` | `0/0` | — | `-37` / `-7.29` | `FAIL` |
| `colbert` | `60.84/78.12/90.79` | `8.66/34.65/62.20` | `0.5581` | `0.5354` | `19/22` | `0/0` | — | `-17` / `-1.34` | `FAIL` |
| `balanced_bge` | `58.54/79.65/94.63` | `19.68/53.54/88.19` | `0.5687` | `0.5814` | `22/24` | `0/0` | — | `+3` / `+0.19` | `FAIL` |
| `preserve_bge` | `48.18/77.35/95.01` | `64.57/80.31/86.61` | `0.5715` | `0.5354` | `22/23` | `0/0` | — | `+5` / `-2.11` | `FAIL` |
| `route_bge` | `48.18/76.97/94.82` | `64.57/80.31/86.61` | `0.5713` | `0.5354` | `22/23` | `0/0` | — | `+4` / `-2.50` | `FAIL` |
| `select_bge` | `47.98/77.16/94.24` | `64.57/80.31/86.61` | `0.5690` | `0.5354` | `22/23` | `17/22` | `77.27` | `+1` / `-2.30` | `FAIL` |
| `balanced_qwen` | `57.01/79.65/94.24` | `14.17/45.67/88.19` | `0.5560` | `0.5677` | `20/24` | `0/0` | — | `+1` / `+0.19` | `FAIL` |
| `preserve_qwen` | `47.02/75.82/94.82` | `64.57/79.53/85.04` | `0.5679` | `0.5404` | `20/24` | `0/0` | — | `+4` / `-3.65` | `FAIL` |
| `route_qwen` | `47.02/75.82/94.82` | `64.57/79.53/85.04` | `0.5679` | `0.5404` | `20/24` | `0/0` | — | `+4` / `-3.65` | `FAIL` |
| `select_qwen` | `46.83/75.43/94.24` | `64.57/79.53/85.04` | `0.5656` | `0.5404` | `20/24` | `18/22` | `81.82` | `+1` / `-4.03` | `FAIL` |
| `balanced_colbert` | `57.77/77.93/94.82` | `24.41/57.48/87.40` | `0.5691` | `0.5988` | `23/25` | `0/0` | — | `+4` / `-1.54` | `FAIL` |
| `preserve_colbert` | `48.37/75.05/95.01` | `64.57/80.31/87.40` | `0.5702` | `0.5708` | `22/24` | `0/0` | — | `+5` / `-4.41` | `FAIL` |
| `route_colbert` | `48.37/75.05/95.01` | `64.57/80.31/87.40` | `0.5702` | `0.5708` | `22/24` | `0/0` | — | `+5` / `-4.41` | `FAIL` |

### `named` (`434` calls, `334` available, `62` article-eligible, `56` read proxies, `164` distinct digests)

| Arm | Fact avail % | Article % | MRR | Read | Stale | Correct/empty | Prec % | Net@10 / Δ@3 pp | Joint |
| --- | --- | --- | ---: | ---: | --- | --- | ---: | --- | --- |
| `bm25_1hop` | `43.41/72.46/92.22` | `69.35/82.26/93.55` | `0.5229` | `0.5877` | `21/24` | `7/8` | `87.50` | `-7` / `-5.09` | `FAIL` |
| `bounded_max` | `49.40/73.65/92.52` | `53.23/74.19/90.32` | `0.5365` | `0.6015` | `20/23` | `7/8` | `87.50` | `-6` / `-3.89` | `FAIL` |
| `fts5` | `57.78/76.35/94.61` | `22.58/50.00/79.03` | `0.5533` | `0.6285` | `18/20` | `6/7` | `85.71` | `+1` / `-1.20` | `FAIL` |
| `fts5_facets` | `55.99/77.54/94.31` | `22.58/50.00/80.65` | `0.5484` | `0.6257` | `18/20` | `6/7` | `85.71` | `0` / `0.00` | `FAIL` |
| `lex_rrf` | `51.20/75.75/94.01` | `45.16/70.97/93.55` | `0.5456` | `0.6092` | `20/22` | `6/7` | `85.71` | `-1` / `-1.80` | `FAIL` |
| `bge` | `61.38/80.84/92.22` | `3.23/35.48/69.35` | `0.5583` | `0.5404` | `18/19` | `0/0` | — | `-7` / `+3.29` | `FAIL` |
| `qwen` | `55.99/73.95/91.02` | `6.45/27.42/56.45` | `0.5234` | `0.4494` | `16/20` | `0/0` | — | `-11` / `-3.59` | `FAIL` |
| `colbert` | `61.68/79.64/94.31` | `8.06/40.32/74.19` | `0.5655` | `0.6277` | `19/20` | `0/0` | — | `0` / `+2.10` | `FAIL` |
| `balanced_bge` | `57.48/78.74/95.21` | `19.35/61.29/91.94` | `0.5569` | `0.6433` | `21/21` | `0/0` | — | `+3` / `+1.20` | `FAIL` |
| `preserve_bge` | `46.11/76.35/95.81` | `69.35/83.87/91.94` | `0.5472` | `0.5739` | `20/20` | `0/0` | — | `+5` / `-1.20` | `FAIL` |
| `route_bge` | `46.11/75.75/95.51` | `69.35/83.87/91.94` | `0.5464` | `0.5739` | `20/20` | `0/0` | — | `+4` / `-1.80` | `FAIL` |
| `select_bge` | `46.11/76.35/94.91` | `69.35/83.87/91.94` | `0.5456` | `0.5739` | `20/20` | `7/11` | `63.64` | `+2` / `-1.20` | `FAIL` |
| `balanced_qwen` | `57.48/80.54/94.91` | `16.13/56.45/91.94` | `0.5576` | `0.6414` | `20/22` | `0/0` | — | `+2` / `+2.99` | `FAIL` |
| `preserve_qwen` | `45.81/76.35/95.81` | `69.35/82.26/88.71` | `0.5463` | `0.5901` | `19/21` | `0/0` | — | `+5` / `-1.20` | `FAIL` |
| `route_qwen` | `45.81/76.35/95.81` | `69.35/82.26/88.71` | `0.5463` | `0.5901` | `19/21` | `0/0` | — | `+5` / `-1.20` | `FAIL` |
| `select_qwen` | `45.81/76.05/95.21` | `69.35/82.26/88.71` | `0.5450` | `0.5901` | `19/21` | `8/11` | `72.73` | `+3` / `-1.50` | `FAIL` |
| `balanced_colbert` | `57.19/76.05/96.11` | `25.81/66.13/90.32` | `0.5589` | `0.6705` | `23/23` | `0/0` | — | `+6` / `-1.50` | `FAIL` |
| `preserve_colbert` | `46.41/73.65/96.11` | `69.35/83.87/93.55` | `0.5448` | `0.6157` | `21/21` | `0/0` | — | `+6` / `-3.89` | `FAIL` |
| `route_colbert` | `46.41/73.65/96.11` | `69.35/83.87/93.55` | `0.5448` | `0.6157` | `21/21` | `0/0` | — | `+6` / `-3.89` | `FAIL` |

## AgentIR BM25-margin routing and selective abstention

### Margin-gated routing (`AgentIR`, `bm25_margin_route`)

Speedups compare protected three-channel fusion (`preserve_*`) divided by routed latency (`route_*`); `< 1.0` indicates a slowdown. `Matched ×` substitutes `preserve_*` latency on escalated queries while keeping measured bypass latencies to isolate run-to-run desktop contention. Deltas (`Δ@3`, `Δ@10`) are relative to the same `preserve_*` arm. On endurance run `0774dcaa` (`93` calls), noisy desktop timing gave `preserve_qwen` p95 `91.17 ms`, `route_qwen` p95 `265.38 ms` (`90/93` escalated), and `select_qwen` p95 `8.08 ms`, underscoring why ratios from separate runs are not causal throughput proof.

| Split | Model | BM wt | Gap | Escalated | Esc % | Full mean ms | Routed mean ms | Mean × | P95 × | Matched × | Δ@3 | Δ@10 |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dev` | `bge` | `0.25` | `0.6` | `208/220` | `94.55` | `4.37` | `4.04` | `1.08` | `1.07` | `1.06` | `0` | `0` |
| `dev` | `qwen` | `0.25` | `0.7` | `215/220` | `97.73` | `7.29` | `6.94` | `1.05` | `1.04` | `1.02` | `0` | `0` |
| `dev` | `colbert` | `0.5` | `0.7` | `215/220` | `97.73` | `5.74` | `4.88` | `1.18` | `1.36` | `1.02` | `0` | `-1` |
| `held` | `bge` | `0.25` | `0.6` | `737/779` | `94.61` | `5.32` | `4.73` | `1.13` | `1.15` | `1.05` | `-2` | `-1` |
| `held` | `qwen` | `0.25` | `0.7` | `749/779` | `96.15` | `26.39` | `30.32` | `0.87` | `0.67` | `1.03` | `0` | `0` |
| `held` | `colbert` | `0.5` | `0.7` | `749/779` | `96.15` | `5.71` | `5.28` | `1.08` | `1.09` | `1.03` | `0` | `0` |
| `repo_only` | `bge` | `0.25` | `0.6` | `635/677` | `93.80` | `5.40` | `4.75` | `1.14` | `1.19` | `1.06` | `-2` | `-1` |
| `repo_only` | `qwen` | `0.25` | `0.7` | `647/677` | `95.57` | `26.28` | `32.56` | `0.81` | `0.66` | `1.04` | `0` | `0` |
| `repo_only` | `colbert` | `0.5` | `0.7` | `647/677` | `95.57` | `5.75` | `5.31` | `1.08` | `1.10` | `1.04` | `0` | `0` |
| `named` | `bge` | `0.25` | `0.6` | `409/434` | `94.24` | `4.69` | `4.38` | `1.07` | `0.99` | `1.05` | `-2` | `-1` |
| `named` | `qwen` | `0.25` | `0.7` | `418/434` | `96.31` | `24.04` | `38.82` | `0.62` | `0.54` | `1.03` | `0` | `0` |
| `named` | `colbert` | `0.5` | `0.7` | `418/434` | `96.31` | `5.53` | `5.29` | `1.05` | `1.06` | `1.03` | `0` | `0` |

### Calibrated selective abstention (`evaluate_abstention_curve`, `2,626`-point dev grid)

Dev searched `cos_t` in `0.00..1.00` (step `0.01`), `13` margin thresholds (`0, 0.005, 0.01, 0.02, 0.03, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0`), and `use_zero in (False, True)` (`759` feasible settings for `bge`, `672` for `qwen`). The executed pilot calibrator (`calibrate.py`) maximized `(correct_abstentions, precision, -count(abstained rows with article_rank <= 10 or read_rank <= 10), int(use_zero), -margin_t, -cos_t)` subject to `abstentions > 0`, `precision >= 85%`, and `0` abstained rows with a top-10 fact hit (`fact_rank is not None`). The committed helper `evaluate_abstention_curve` uses tie-breaker `-(lost_article_at_3 + lost_read_at_10)` and breaks threshold ties by `-cos_t` then `-margin_t` under the same `>= 85%` precision and zero-lost-fact constraints; both objectives select the identical two frozen dev policies below. Held-out losses count previously retrieved hits dropped by the empty response.

| Split | Model | Cos ≤ | Gap ≤ | Zero | Correct/empty | Prec % | Absent R % | Lost@3 | Lost@10 | Lost art@3 | Lost read@10 |
| --- | --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `dev` | `bge` | `0.52` | `0.05` | `True` | `8/9` | `88.89` | `15.38` | `0` | `0` | `0` | `0` |
| `dev` | `qwen` | `0.39` | `0.1` | `True` | `8/9` | `88.89` | `15.38` | `0` | `0` | `0` | `0` |
| `held` | `bge` | `0.52` | `0.05` | `True` | `34/44` | `77.27` | `16.04` | `3` | `9` | `4` | `0` |
| `held` | `qwen` | `0.39` | `0.1` | `True` | `31/35` | `88.57` | `14.62` | `2` | `3` | `0` | `0` |
| `repo_only` | `bge` | `0.52` | `0.05` | `True` | `17/22` | `77.27` | `10.90` | `1` | `4` | `0` | `0` |
| `repo_only` | `qwen` | `0.39` | `0.1` | `True` | `18/22` | `81.82` | `11.54` | `2` | `3` | `0` | `0` |
| `named` | `bge` | `0.52` | `0.05` | `True` | `7/11` | `63.64` | `7.00` | `0` | `3` | `0` | `0` |
| `named` | `qwen` | `0.39` | `0.1` | `True` | `8/11` | `72.73` | `8.00` | `1` | `2` | `0` | `0` |

## Held-out per-lineage inventory (`29` sealed groups)

| Evidence group | Schema | Calls | Digests | Avail | Article | Read |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `authentic-campaign-1385-7b12c3b3` | `delivered-knowledge/7` | `2` | `2` | `0` | `0` | `0` |
| `authentic-campaign-1385-r2-64907c94` | `delivered-knowledge/7` | `26` | `13` | `20` | `8` | `2` |
| `continuous-memory-1060-lineage2` | `delivered-knowledge/4` | `49` | `18` | `40` | `21` | `8` |
| `continuous-play-validation-1170-194b0cb1` | `delivered-knowledge/6` | `18` | `5` | `12` | `0` | `0` |
| `continuous-play-validation-1170-bd781801` | `delivered-knowledge/6` | `12` | `4` | `9` | `0` | `1` |
| `delivery-check-642` | `delivered-knowledge/1` | `1` | `1` | `0` | `0` | `0` |
| `endurance-continuous-play-1267-88a02b71` | `delivered-knowledge/6` | `10` | `4` | `5` | `0` | `0` |
| `endurance-continuous-play-1267-r2-e0aadb65` | `delivered-knowledge/6` | `60` | `18` | `43` | `0` | `5` |
| `endurance-continuous-play-1267-r3-0774dcaa` | `delivered-knowledge/6` | `93` | `39` | `65` | `0` | `8` |
| `evacuee-delayed-decision-759` | `delivered-knowledge/1` | `1` | `1` | `1` | `1` | `0` |
| `joanna-campground-memory-803` | `delivered-knowledge/1` | `3` | `1` | `1` | `1` | `0` |
| `multi-day-standard-build-998` | `delivered-knowledge/3` | `25` | `24` | `23` | `23` | `5` |
| `oceana-farm-memory-788` | `delivered-knowledge/1` | `4` | `1` | `1` | `1` | `0` |
| `post-1285-multi-day-validation-1304-20ab673f` | `delivered-knowledge/6` | `10` | `4` | `9` | `3` | `1` |
| `post-1285-multi-day-validation-1304-r4-aa0683c3` | `delivered-knowledge/6` | `236` | `84` | `193` | `52` | `40` |
| `post-continuity-1339-691b9020` | `delivered-knowledge/7` | `4` | `4` | `3` | `0` | `1` |
| `post-continuity-1339-9264cf7f` | `delivered-knowledge/7` | `1` | `1` | `0` | `0` | `0` |
| `post-continuity-1339-c1fc460a` | `delivered-knowledge/7` | `5` | `4` | `4` | `2` | `0` |
| `post-wave-s2-validation-1084` | `delivered-knowledge/4` | `43` | `17` | `30` | `6` | `3` |
| `seven-day-896` | `delivered-knowledge/2` | `2` | `2` | `1` | `1` | `0` |
| `seven-day-896-b` | `delivered-knowledge/2` | `2` | `2` | `2` | `1` | `0` |
| `wave2-validation-1104` | `delivered-knowledge/5` | `16` | `5` | `13` | `0` | `2` |
| `wave2-validation-1128` | `delivered-knowledge/5` | `43` | `10` | `33` | `0` | `2` |
| `wave3-wave4-validation-963` | `delivered-knowledge/3` | `16` | `8` | `12` | `10` | `3` |
| `wave4-validation-1142` | `delivered-knowledge/5` | `2` | `1` | `2` | `0` | `0` |
| `wave6-validation-1156` | `delivered-knowledge/5` | `2` | `2` | `2` | `0` | `0` |
| `wilderness-delayed-memory-762` | `delivered-knowledge/1` | `1` | `1` | `0` | `0` | `0` |
| `withholding-pilot-619` | `delivered-knowledge/1` | `10` | `5` | `3` | `1` | `0` |
| `withholding-study-651` | `delivered-knowledge/1` | `82` | `46` | `40` | `18` | `0` |

## Judgment protocol, audit examples, and historical scoring parity

- **Blinded judgment protocol:** Each query and actor intent was reviewed against delivery-ordered active snapshot records using `judge.py` inputs that **omitted** live hits, subsequent reads, and all arm outputs. Facts required material coverage of the request; article eligibility was adjudicated independently on citing/covering articles (excluding tangential citations). Stale competitors identified tempting earlier observations superseded by stronger/completed evidence (in addition to delivered `needs_review`, `shadowed_by`, `replaced`, `ended`, and `retracted` flags). Read proxies matched `87` subsequent exact `player_knowledge_read` calls on `81` held-out queries (and `28` on dev) sharing the same actor, version, and prior query hit list.

| Held-out call | Audit decision and evidence |
| --- | --- |
| `1` | The requested run toggle is absent; later observations of rebinding cannot answer the earlier snapshot query. |
| `31` | Local `wilderness-scenario-options` supplies the default `08:00` start, also covered by the local article. |
| `129` | Locker salvage lists small metal sheets, not the sheet metal required by the pot. |
| `177` | `clean-water-batch-completed-into-tupperware` answers positively; earlier `shelter-grass-fire-clean-water-batch-view` only previews a batch (stale competitor). |
| `275` | General boiling requirements do not establish a particular can's quality. |
| `386` | `frances-cattail-jelly-job-completed` resolves mission status; earlier unsuccessful dialogue does not outweigh the completed tab. |
| `534` | Previously observed mission tab lacks the requested key. |
| `677` | A jug of vegetable oil does not answer a query for animal oil. |
| `689`, `700` | Fishing records differ across withheld openings; only the second supplies the rod recipe, and a generic string article is insufficient. |

- **Historical scoring parity (`502/502` exact match across `179` snapshot batches):** Schemas `2–4` reuse `harness.historical.benchmark_knowledge` field mappings (`project_delivered_v2`, `project_delivered_v3`, `project_delivered_v4`, matching the measured pilot's projections) inside `_HistoricalKnowledge` while keeping each snapshot's original schema label on the benchmark-facing document, and schemas `1`, `5`, and `6` use read-only in-memory projection preserving delivered order and original schema labels without mutating sealed files or stamping old shapes as `/7`. On all `502` schema-`5` (`63` queries across `20` snapshot batches) and schema-`6` (`439` queries across `159` snapshot batches) calls, full `production.Knowledge` replay with normalized sighting orders matched both `bm25_1hop` and `bounded_max` top-10 ID lists `502/502` (`historical_parity.json`).
- **Zero-dependency benchmark CLI reproduction:** Running `.venv/bin/python -m tools.knowledge_retrieval_benchmark --multilin-adjudications <heldout_multilin_queries.json> --snapshots-root .runtime/evidence --json` verifies every snapshot path and SHA-256 digest across all `779` held-out calls and reproduces all five zero-dependency lexical arms identically (`bm25_1hop`: `241/428/525`, `42.50/75.48/92.59%`; `bounded_max`: `288/440/526`; `fts5`: `351/454/534`; `fts5_facets`: `347/457/533`, `61.20/80.60/94.00%`; `lex_rrf`: `290/451/531`, `51.15/79.54/93.65%`); passing `<dev_attempt3_220.json>` reproduces the `220` dev calls (`bm25_1hop`: `24/102/149`; `fts5_facets`: `89/122/155`; `lex_rrf`: `64/118/150`).

## Limits and `#1321` handoff

- **Limits:** Single-rater retrospective relevance judgments (`no` second-rater adjudication); descriptive pooling over `779` calls across `29` unequal lineages (`236` calls from `aa0683c3`, `11` query strings shared with dev, historical `#998` and `#896-b` used in earlier engineering probes); offline retrieval comparison does not establish live gameplay improvement; per-arm wall latency and peak RSS come from sequential subprocess runs on an uncontrolled shared workstation (`build_ms` excludes model load and file parsing; `ru_maxrss` and MLX Metal unified memory overlap).
- **Handoff to `#1321`:** `#1321` receives this complete dev-vs-held-out negative evidence package and remains **parked in `Backlog`**. No live semantic encoder, reranker, ONNX runtime, or MLX dependency enters `pyproject.toml`, `package.json`, [`harness/player/knowledge.py`](../../harness/player/knowledge.py), or [`tools/player_host/`](../../tools/player_host/); the production player keeps the zero-dependency `bm25_1hop` default (`10` seeds, full-token Python/JS parity from `#1417`) while zero-dep offline comparators (`rrf_fuse`, `bm25_margin_route`, `evaluate_abstention_curve`, `run_multilin_lexical`) remain available in [`tools/knowledge_retrieval_benchmark.py`](../../tools/knowledge_retrieval_benchmark.py).
