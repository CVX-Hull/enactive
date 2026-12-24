---
owner: lead
status: historical
kind: measurement
date: '2026-12-24'
scope: '$0.00 post-#1475 backlog grooming (#1499 registration, 7 stale issue refreshes, #143 Horizon Later) and #1461 Stage 1 launch-baseline reconciliation on clean main 8d840e83 (PR #1477 supervisor/credential qualification, exact-HEAD macOS SDL qual-native/qual-pipeline/qual-lock, 6/6 Chromium Dress Rehearsal, fresh passive #1367 Flex pricing check, and unchanged finite Stage 2 C-SPEND options)'
---

# Post-`#1475` backlog grooming and `#1461` Stage 1 launch-baseline reconciliation (`#445`, `#1461`, `#1499`)

## At a glance

- **Strictly `$0.00` spent (offline grooming, native qualification, dress rehearsal, and passive pricing check only):** zero paid provider API calls, zero live CDDA launches, zero open `spend-authorization/4` envelopes, `0` visual campaign-evidence PNGs opened (synthetic fixture decoding occurs only inside `tests/test_live_path_dress_rehearsal.py`), and zero edits to live runtime, player host, curator host, or `web/app/`.
- **Post-`#1475` backlog grooming & retrospective action-item registration ([owner decision](../decisions/owner-decisions.md#grooming-post-1475-offline-engine-leaf-and-1461-reconciliation-2026-12-24)):**
  - Registered **one** new `Backlog` / `Follow-up` leaf ([#1499](https://github.com/CVX-Hull/enactive/issues/1499), child of `#143`, `work` label) to promote `video-direction-bible/2` + the modular offline video engine into tracked source behind an offline `tools/` CLI over `harness/historical/` and `tools/credentials.py` and validate a contrasting synthetic second-game fixture with timed native-audio ingest at `$0.00` (keeping `#143` Chronicle / Video UI strictly parked).
  - Refreshed `7` stale open issues (`#445`, `#1461`, `#191`, `#987`, `#1429`, `#470`, `#164`) plus `#143`'s child inventory (`#1499`) and shifted `#143` Horizon `Now -> Later` on Project `#2` while parked, making `#445` the sole active `Horizon: Now` outcome.
- **`#1461` Stage 1 launch-baseline reconciliation on clean `main` `8d840e834aade622984a71345920cea0c31bd0c9` (`source_dirty: false`):**
  - Preserved original read-only `.runtime/evaluations/campaign-1461-stage1/stage1_freeze_receipt.json` (`291fdd0d...`). Verified `268/269` watched source files remain byte-identical; the sole delta since `PR #1465` (`89ccbd38`) is `tools/campaign_supervision.py` (`438f09ec...`, `47,959` B) migrated in `PR #1477` (`51338bc9`) to additive `tools/credentials.py` (`2186fc77...`, `4,968` B). Zero player-host, curator-host, native-adapter, spectator, or live-schema files changed.
  - Passed `96/96` focused tests (`tests/test_credentials.py`, `tests/test_campaign_supervision.py`, `.runtime/evaluations/campaign-1461-stage1/test_stage1_freeze.py` in `25.55 s`, receipt `focused_tests_96.log` `87089d52...`) and verified `OPENROUTER_API_KEY` (`userspace-dev-openrouter`, `present: true`) via `python -m tools.credentials check` (`credentials_check.json` `4b8a3e17...`) without exposing secrets.
  - Rebuilt exact-HEAD adapter `.runtime/computer-builds/8d840e834aade622984a71345920cea0c31bd0c9/` (`source_dirty: false`) and passed serialized `qual-native`, `qual-pipeline` (`native_absence_verified: true`, `normal_native_exit_zero: true`, `sealed: true`, `wal_bytes: 0`), `qual-lock` (`12/12` invalid modes refused), and `ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py` (`6 passed, 0 skipped in 33.01 s`).
- **Fresh passive `#1367` pricing check (`2026-12-24`, HTTP `200` — NOT triggered):** `openai/gpt-6.1-terra` Standard (`$1.00 / $5.00 / $0.05 / $1.25`), `openai/flex` (`$0.50 / $2.50 / $0.025 / $0.625`, `status: 0`), OpenAI Flex guide (*"once the date is confirmed"*), and `google/gemini-helium` Flex (`$0.75 / $3.75 / $0.0375`, `status: 0`) are unchanged from `2026-12-18`. Finite `#1461` Stage 2 `C-SPEND` options remain unchanged (`Option B` `$30.00` Reference-only recommended / `Option A` `$60.00` two-start / `Option C` `$0.00` Hold).

[Issue #1461](https://github.com/CVX-Hull/enactive/issues/1461) · [Parent outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [New offline video-engine leaf #1499](https://github.com/CVX-Hull/enactive/issues/1499) · [Stage 1 freeze record (`PR #1465`)](2026-12-18-post-1442-five-surface-validation-stage1-freeze-1461.md) · [`#1475` full retrospective (`PR #1498`)](2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md) · [Owner decision](../decisions/owner-decisions.md#grooming-post-1475-offline-engine-leaf-and-1461-reconciliation-2026-12-24)

---

## 1. Post-`#1475` backlog grooming & retrospective action-item registration

Concurrently with `#1475` closeout (`PR #1498`, `8d840e83`), two cross-family read-only grooming tracks audited all `25` open issues (including `#1475` prior to its closure) and Project `#2` against `main` (`65d40207`) and the `#1475` retrospective (`track_a_core_sol` and `track_b_backlog_agy_opus`, retained under `.runtime/evaluations/backlog-grooming-2026-12-24/`); after `#1475` closed, the owner approved executing the resulting reconciliation on `8d840e83`:

| Action | Disposition |
| --- | --- |
| Retrospective offline video-engine promotion & `#191` second-game generalization | Registered **one** new leaf [#1499](https://github.com/CVX-Hull/enactive/issues/1499) (`work`, child of `#143`, Project `#2` `Backlog` / `Follow-up`): promote `video-direction-bible/2` into `docs/design/` and modular `engine/` schema/compiler/audits behind one offline `tools/` CLI over `harness/historical/` + `tools/credentials.py`; replace sample-count `_level` monkey-patches with turn-ID gain planning + input-hash rebuild caching; move beats/Episode Two continuity (`audience_witnessed`, Day-63 carry-over, open setups) to declarative data; validate both CDDA Episode One v13 rebuild and a contrasting synthetic second-game fixture with timed native-audio clip ingest at `$0.00` while keeping `#143` UI parked (`R-GAME-COUPLING`, `R-CONTROL-BLOAT`). |
| Stale issue body & Project `#2` reconciliation | Refreshed `#445`, `#1461`, `#191`, `#987`, `#1429`, `#470` (removing retired live `experiment-overlay/2` reuse assumption under `campaign-run/20`), `#164` (clean stop condition), and `#143` (linking `#1499`); shifted `#143` Horizon `Now -> Later` while parked so `#445` is the sole active `Horizon: Now` outcome. |
| Deliberately not registered as separate issues (`R-CONTROL-BLOAT`) | Episode Two script polish (`t25` tense, stale script notes, `t24` repetition — stays in `#1475`'s retrospective record until Episode Two is requested); 4-item PR documentation-reconciliation checklist (stays inside existing review preparation); standalone credential or live video-UI cards. |

---

## 2. `#1461` Stage 1 launch-baseline reconciliation (`8d840e83`)

Original read-only Stage 1 freeze receipt `.runtime/evaluations/campaign-1461-stage1/stage1_freeze_receipt.json` (SHA-256 `291fdd0d9f5283541aa2a21677af652a8c96a95fec0d43603b0aa1a39d076e97`) was preserved untouched. All additive reconciliation outputs live under `.runtime/evaluations/campaign-1461-stage1/reconciliation-2026-12-24/`.

### Watched-file reconciliation (`82cf24c1` -> `8d840e83`)

- **Matched watched files:** `268 / 269` byte-identical.
- **Sole modified watched file (`PR #1477`, `51338bc9`):** `tools/campaign_supervision.py` (`47,959` B, SHA-256 `438f09ecd46f4a49381cf9ada6ac741760ca0687f7fcabd21f3e33d5bfb9eaed`; previously `965d07f2fbf63786f9733c44c40a277de9ccd5783b9cff94274e16c2280b58da`).
- **Added launch dependency (`PR #1477`):** `tools/credentials.py` (`4,968` B, SHA-256 `2186fc772100523698e1a16bae12d0b74daeb8e47fb668b62ce440d454886ff8`).
- **Focused verification (sanitized receipts retained under `reconciliation-2026-12-24/`):** `PYTHONPATH=. .venv/bin/pytest -v tests/test_credentials.py tests/test_campaign_supervision.py .runtime/evaluations/campaign-1461-stage1/test_stage1_freeze.py` passed (`96 passed in 25.55s`, `focused_tests_96.log` `11,377` B, SHA-256 `87089d523df4f6c12f513f8a083c090ba3a6fce87601c30965fc4b33ca5f42b5`); `.venv/bin/python -m tools.credentials check` (`credentials_check.json` `398` B, SHA-256 `4b8a3e1758ed90e47b3e919add4023f264aa978c50682837fce67e164d6d60ff`) verified `OPENROUTER_API_KEY` (`source: keychain`, `keychain_service: userspace-dev-openrouter`, `present: true`) and `ELEVENLABS_API_KEY` (`present: true`) with zero secret output.

### Exact-HEAD macOS SDL qualification & Chromium Dress Rehearsal (`8d840e834aade622984a71345920cea0c31bd0c9`)

| Artifact | Bytes | SHA-256 | Observed result |
| --- | ---: | --- | --- |
| `.runtime/computer-builds/8d840e834aade622984a71345920cea0c31bd0c9/build.json` | `1,966` | `e0ee48b4e29b9732f5de104e887ce5fa3328ee5ce2e8e7c779fdeb3da70a4327` | `computer-build/1`, `source_commit: 8d840e83...`, `source_dirty: false`; all 3 native inputs unchanged |
| `.../bridge.dylib` | `235,968` | `2ee75faa655d2a0e1addd705cdcee5a537708f5aef38d4856e9a7a5a4ed8cc50` | Compiled macOS SDL2 adapter |
| `.../fixture` | `79,176` | `021ed29bb177a72cb732f215dc5ce053589ee890a8f62ea595dabdfc26e45e1d` | Compiled SDL2 qualification fixture |
| `.../qual-native/check.json` | `121` | `56742faf5aacd84c44413265698bbe8f14e037b98f4a882912643f9af18788fe` | `passed: true` |
| `.../qual-pipeline/check.json` | `6,666` | `1e4804e098fc91b7c5277ef0104e65005f37db51f05024941c0bc40f5ac64eec` | `passed: true`, `native_absence_verified: true`, `normal_native_exit_zero: true`, `sealed: true`, `wal_bytes: 0` |
| `.../qual-lock/check.json` | `1,265` | `ca1f728cfec5a428eefecffa345cffb9aeaf3434d0ffe850ff21491ddef31c68` | `passed: true`, `12/12` invalid modes refused, `exclusion_retained_after_parent_and_socket_close: true`, `released_after_native_exit: true` |
| `.../reconciliation-2026-12-24/dress-rehearsal-8d840e834aade622984a71345920cea0c31bd0c9.log` | `1,108` | `5788d5a0469b169b22ce0078df11a5fee41df8cdd5eebf4fbdfffab0ff09ca92` | `ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py`: **`6 passed, 0 skipped in 33.01s`** |

**Local host state (`2026-12-24`):** `88.67 GiB` free disk space (`>= 10 GiB` required), `libwebp` available (`freeze_diff_summary.json` `1,433` B, SHA-256 `d74ba5c9ef6069f0de15868589b888a97461dfb346112568336ff2128b26500f`), `.venv/bin/python -m tools.evidence verify --index-only` consistent (`evidence_verify.log` `61` B, SHA-256 `bbca7ed1f9bf6c8d2585a144ba465c9bd9fbfff7b8aee39c90b876ad541c57ee`), `.runtime/user/` retains `14` files (`4` baseline configs + `10` post-`#1424` Diverse artifacts, pending reset back to the `4` baseline configs only if Stage 2 is authorized).

---

## 3. Fresh passive `#1367` pricing check & finite `#1461` Stage 2 `C-SPEND` options

Recorded in `.runtime/evaluations/campaign-1461-stage1/reconciliation-2026-12-24/passive_1367_check.json` (`2026-12-24`, HTTP `200`, `$0.00`):

- **OpenRouter `openai/gpt-6.1-terra` endpoints (`HTTP 200`):** `openai` & `azure` Standard `$1.00 / $5.00 / $0.05 / $1.25` (`status: 0`, `1,050,000` ctx); `openai/flex` `$0.50 / $2.50 / $0.025 / $0.625` (`status: 0`, `1,050,000` ctx) — **unchanged**.
- **OpenAI Flex guide (`HTTP 200`):** Still reads *"once the date is confirmed"* — **`#1367` remains NOT triggered**.
- **OpenRouter `google/gemini-helium` endpoints (`HTTP 200`):** `google-ai-studio/flex` `$0.75 / $3.75 / $0.0375` (`status: 0`, `1,048,576` ctx) — **unchanged** contingency only.

Because both empirical `#1424` burn rates (`$16.99` Reference / `$36.69` combined) and live OpenRouter/OpenAI rates are unchanged, the finite Stage 2 `C-SPEND` options remain unchanged:

| Option | Local cap | Envelope(s) (`spend-authorization/4`) | Expected spend | Scope |
| --- | ---: | --- | ---: | --- |
| **Option B — Single-Start Five-Surface Validation (recommended)** | **`$30.00`** | `$30.00` `auth-1461-ref-r1` (`$2.50` reserve, `72 h`, `<= 8` sessions, target `3` sessions / `2` Resumes) | **`$12–$22`** (`~$17` central) | Exercises all five post-`#1442` surfaces (`S1–S5`), `#1445` watermark recurrence on the Reference profile, `tools/campaign_evidence.py`, and `#164` cadence under `evaluation-record/2` |
| **Option A — Two-Start Full Five-Surface Validation** | **`$60.00`** | Sequential `$30.00` `auth-1461-ref-r1` + `$30.00` `auth-1461-div-r1` | **`$25–$45`** (`~$37` central) | Exercises all five surfaces + `#164` cadence across both Reference and Diverse starts |
| **Option C — Hold** | **`$0.00`** | Zero envelopes | **`$0.00`** | Keep `#1461` Stage 2 held at `$0.00` with zero live launches |

---

## 4. Logged grooming delegate attempts

Both cross-family read-only grooming explorations on base commit `65d402073ae5c2e43c1c48dd75a9965d98225845` (plus this PR's clean-context review attempt upon review completion) are logged in `data/evaluation/coding-agent-attempts.jsonl`:

| Track | Coding agent / model / effort | Issue | Hand-back | Wall s | Outcome |
| --- | --- | ---: | --- | ---: | --- |
| Grooming Track A (core readiness, `#1461` freeze audit & technical action items) | `Codex / gpt-6.2-sol / high` | `1461` | `handed_back` | `245` | `used` |
| Grooming Track B (25-issue hygiene, strategy & action-item registration) | `Antigravity / claude-opus-5-5 / high` | `445` | `handed_back` | `222` | `used` |
