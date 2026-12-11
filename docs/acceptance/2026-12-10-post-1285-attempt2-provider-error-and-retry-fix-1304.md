---
owner: lead
status: historical
kind: measurement
date: '2026-12-10'
scope: 'Retained failure record for #1304 Stage 2 Option A Attempt 2 (3983f527, Session 1 e8a45fae, Morgan Hale / Cainsville, halted at 8m24s / request-109 under Stop Rules 2 & 4 on an unretried OpenRouter HTTP 200 mid-stream SSE 502 provider_unavailable event, $0.7584426 locally tracked across 129 settled holds + 1 interrupted curator missing_usage hold on revoked auth-1304-r2 zero rollover, 312 sealed files verified --full 245/245), root-cause fix adding bounded mid-stream-error retry in tools/player_host/host.mjs with unit tests, and renewed Stage 1 freeze digests for fresh unseen Attempt 3 lineage post-1285-multi-day-validation-1304-r3'
---

# Post-`#1285` Attempt 2 provider-error failure, mid-stream SSE retry fix, and Attempt 3 refreeze (#1304)

## At a glance

- **Attempt 2 (`3983f527`) halted early under Stop Rules 2 & 4 and is retained as sealed failure evidence:**
  - Authorized under the owner's 10 December 2026 Option A approval (`auth-1304-r2`, `2223c230d8b71241f607301b437ac8d8`, `$48.00` limit, `finish_reserve_usd: "3"`, `expires_at: "2026-12-14T03:57:25Z"`, zero rollover, live Sleep OFF; [archived `auth-1304-r2` envelope](../decisions/owner-decisions-archive.md#used-1304-option-a-r2-envelope-3983f527-2026-12-10)).
  - Rebuilt and qualified `.runtime/computer-builds/3983f52719c7fbd3c68b532cffb526105a277f81/` (`build.json` `3830b50c...`, `bridge.dylib` `b54be6bb...`, `fixture` `bd1ad2e6...`, `qual-native` `56742faf...`, `qual-pipeline` `0d6965f3...`, `qual-lock` `ca1f728c...`, all `passed: true`) and launched Session 1 (`e8a45fae63f344fdb80a03b0cf43b40b`, `post-1285-multi-day-validation-1304-r2-s01`, `claim_id: d21a6db1...`, `manifest_sha256: 5e6ce5df...`).
  - Session 1 ran `108` completed turns (`102` `computer_input` calls with `max_batch=13, median=3`, `1` context cut, `5` working-state commits, `v1` curator publication with `12` facts, `s01-early` live `spectator-probe/1` `ok: true` with `0` console / unexpected HTTP errors) before **`request-109` aborted at `8m24s` (`500 s`) with `outcome: "incomplete"` / `watch-terminal.json` `outcome: "failed_post_actor"`**.
  - **Spend reconciliation & immediate revocation:** `auth-1304-r2` was revoked immediately (`revoked: true`, `active_holds: 0`, zero rollover) at **`$0.7584426`** locally tracked broker spend across `129` settled holds (`$0.620674` player / `109` holds + `$0.137769` curator / `20` holds + `$0.00` Sleep) plus `1` interrupted curator `missing_usage` hold (`$0.40877375` on SIGTERM during teardown; `$47.2415574` tracked headroom unused). Unsealed operator OpenRouter `usage_daily` observation moved `$2.7303812 -> $3.362052125` (`+$0.6316709`).
  - **Sealed & verified `--full` (`245/245` studies consistent; `312` newly sealed files, `14,397,237` B):**
    - `post-1285-multi-day-validation-1304-r2-3983f527-s01`: `163` files, `12,412,972` B, `manifest_sha256: 4ba62f09105574ac1ea14b69d169f6ead29455dddc62af0fd9938ede9ef689e6`.
    - `post-1285-multi-day-validation-1304-r2-3983f527-campaign`: `149` files, `1,984,265` B, `manifest_sha256: 0d10404939a8b166fb1c01111fd68826d51919a1e5a78da3914c5261e5a012a4`.
  - All transient `.runtime/` working copies were cleared cleanly after sealing.
- **Root cause & landed resilience fix (`tools/player_host/host.mjs`, zero schema bump):**
  - On `request-109`, OpenRouter returned **HTTP `200`** (`text/event-stream`), streamed `14` chunks (`92` bytes of partial tool-call arguments), and then emitted an inline SSE error event: `{"error_code": 502, "error_type": "provider_unavailable", "kind": "provider-error-event"}`.
  - Because `peekFirstEvent` only inspected the first SSE event, `openai/core/streaming.mjs:114` threw `APIError` on the inline `data.error` chunk before yielding it to `onProviderStreamEvent`, and `host.mjs` had no mid-stream gateway-error recovery, a single transient `502` SSE blip aborted the entire session even though `host.mjs` buffers completed turns and **zero tools had executed**.
  - Added bounded **`mid-stream-error`** recovery in `tools/player_host/host.mjs` (documented in `tools/player_host/README.md`, verified in `tools/player_host/test/server-error-retry.test.mjs` and `tools/player_host/test/rate-limit-retry.test.mjs`): taps opened SSE streams with a bounded `16 KiB`/event scanner (`observeMidStreamErrors`), emits `provider-refusal` (`mid_stream_error: true`), and retries up to `2` times per logical request on HTTP `200` pre-`finish_reason` inline errors classified as gateway `502`/`503`/`504` or `provider_unavailable` (not terminal/credit/suppressed/over-cap), settling the failed attempt privately, keeping byte-identical payload checks (`originalDigest`), honoring orderly-stop/cancellation precedence during abortable backoff, and keeping `500`/`400`/auth/credits/post-finish/raw-transport-reset terminal.
- **Renewed freeze state:** `tools/player_host/host.mjs` (`53420ae8...`) changed while `docs/player-guide.md` (`3217b559...`), `tools/curator_host/prompt.md` (`303daa21...`), schemas, native inputs, `prompt.txt`, and `Cataclysm.app` remain unchanged. Fresh unseen Attempt 3 lineage `post-1285-multi-day-validation-1304-r3` (`lineage_key = b4a1f26646a9e69247034938359a59b9`) and pending Attempt 3 pre-launch qualification and `C-SPEND` options live on [Issue `#1304`](https://github.com/CVX-Hull/enactive/issues/1304).

[Issue #1304](https://github.com/CVX-Hull/enactive/issues/1304) · [Parent outcome #445](https://github.com/CVX-Hull/enactive/issues/445) · [Original Stage 1 freeze (`6efd0e16`)](2026-12-10-post-1285-multi-day-validation-freeze-and-price-1304.md) · [Attempt 1 measurement (`20ab673f`)](2026-12-10-post-1285-multi-day-validation-20ab673f-1304.md) · [Surface refreeze (`3983f527`)](2026-12-10-post-1285-surface-refreeze-1304.md) · [Archived `auth-1304-r2`](../decisions/owner-decisions-archive.md#used-1304-option-a-r2-envelope-3983f527-2026-12-10) · [Evidence index](../../data/evidence/index.json)

## Sealed Attempt 2 evidence and spend accounting

| Study | Files | Bytes | Manifest SHA-256 | Contents |
| --- | ---: | ---: | --- | --- |
| `post-1285-multi-day-validation-1304-r2-3983f527-s01` | 163 | 12,412,972 | `4ba62f09105574ac1ea14b69d169f6ead29455dddc62af0fd9938ede9ef689e6` | Session 1 (`e8a45fae...`, `claim_id: d21a6db1...`, `incomplete` / `failed_post_actor` at `request-109` on HTTP `200` mid-stream SSE `502 provider_unavailable`, `1` cut, `v1` curator, `5` working-state commits, sealed `session.sqlite3`) |
| `post-1285-multi-day-validation-1304-r2-3983f527-campaign` | 149 | 1,984,265 | `0d10404939a8b166fb1c01111fd68826d51919a1e5a78da3914c5261e5a012a4` | Revoked `auth-1304-r2` ledger (`$0.7584426` tracked, `1` SIGTERM curator `missing_usage` hold `$0.40877375`), `curator-knowledge/7` (`v0..v1`, `12` facts), `lineage-head/3`, `s01-early` `spectator-probe/1` (`ok: true`), `dev-run/4` staging ledger, `Cainsville` save |

## Renewed Attempt 3 digests and verification

| File / artifact | Status vs. `3983f527` | Verified SHA-256 |
| --- | --- | --- |
| `tools/player_host/host.mjs` | **Updated** (`mid-stream-error` SSE retry) | `53420ae82ff1663f63ca9a293c48e3997261593df3250706b1367a94ad4d0fb9` |
| `tools/player_host/README.md` | **Updated** (`mid-stream-error` contract docs) | `ab33ecf0ce8c512e3d13a01290024e67912bbf6e9f70352d4a3427a9930c9da4` |
| `docs/player-guide.md` | Unchanged | `3217b5591706324a993880006fbcf0a0a1aa6893c2e641b74f9834e938aa2357` |
| `tools/curator_host/prompt.md` | Unchanged | `303daa2131c8db3c639ea10551232095d8a88dd73bf59e8d21e10a802bb8503e` |
| `docs/contracts/llm-surfaces.md` | Unchanged | `deba85be146fd460e03b636295601cec24da054aa8244820887c1ebae6c6642f` |
| `data/curator/openrouter-prices-2026-11-08.json` | Unchanged | `d3d6dcb898e9967fa7343272516e0f66403e21f9bfcf6fe509b9c7f9c5714a4e` |
| Frozen `prompt.txt` (`4,445` B) | Unchanged | `701b0960699064d9715e9c2e6729807c4401c1d50d05d48d140efae49463fa6e` |
| `.runtime/Cataclysm.app/.../cataclysm-tiles` | Unchanged (`CDDA 0.I-1`) | `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8` |
| Native inputs (`build_computer.py`, `bridge.mm`, `fixture.cpp`) | Unchanged | `2e703ce9...`, `ca9626da...`, `9ef59526...` |

Fresh unseen Attempt 3 lineage identity verified via `tools.lineage_head.lineage_key`: `post-1285-multi-day-validation-1304-r3` → `b4a1f26646a9e69247034938359a59b9`.

- **Local verification:** `node --test tools/player_host/test/server-error-retry.test.mjs tools/player_host/test/rate-limit-retry.test.mjs tools/player_host/test/retry-deadlines.test.mjs` (`113 passed, 0 failed`), full `tools/player_host/test/*.test.mjs`, `tools.evidence verify --full` (`245/245` studies consistent), `tools/documents.py --write`, `tests/test_documents.py`, `tests/test_host_neutrality.py`, `tests/test_llm_surfaces.py`, and `tools/check.py --fast` all run prior to cross-family review and hosted full CI.
