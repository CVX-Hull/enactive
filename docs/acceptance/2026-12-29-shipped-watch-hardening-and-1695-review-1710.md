---
owner: lead
status: historical
kind: review
date: '2026-12-29'
scope: 'Shipped #1701/#1710 Watch hardening, real-#1695 Chromium verification against a pre-registered rubric, and review-compliance closeout (#1710, #143)'
---

# Hardened Watch restores `p14` pre-cut attribution and `before_wall` final plans across real `#1695` sittings

## At a glance

**Verified on shipped production Watch UI (`harness/viewer --recorded-page`) over isolated copies of sealed [`#1695`](2026-12-29-sequential-shelter-life1-1695.md) `s01`–`s03` at `1440 × 1000` (`$0` API spend).** All six post-`PR #1708` (`8711c089`) defects were fixed across `harness/viewer/`, `web/app/`, and `docs/contracts/spectator-view.md`, keeping `C-SPECTATOR` live/recorded parity, independent Pause, and `default-src 'self'` CSP intact:

1. **Pre-registered rubric (`a3286561...`, hashed `2026-12-29T23:03:51Z` before capture):** across `6` blind ephemeral Codex `gpt-6.1-terra` Medium single-screenshot reads over `5` turning points (plus a scrolled `p14/r104` capture), **`5/5` turning points kept `Player's plan` (`data-disposition`) above the `1440 × 1000` fold** with zero console/page/network/external errors, `9/9` byte-identical same-origin PNGs, zero fabricated effects or failure causes, and full `p14` recovery when scrolled (`#497–#500` labeled `Before cut r103 (r102→r103)`, both `r100–r101` `fact_id` plan refs, and `r101→r102` `request-541` `clean-water-ground-craft-stopped-without-fire` read badge; zero leak of pre-`p14` `request-514`).
2. **Real `#1695` defect fixes verified by unit, API, and browser suites:** `before_wall` jumps preserve `opening` and `actor-final` plans (`finalUnavailable: false` on `s02 p4/r39`, keeping `r74`); equal-wall jump omissions and duplicate commit marks are fixed; `RecordedInput` bounds `feed?source=` concurrency to `2` in flight per browser page (leaving `6/8` gateway slots free from one page); live non-`compare` opening plans collapse cleanly above `<Moment>`; `s01` surfaces `p2 dropped · r25` directly via `Other closed/dropped`; and `HOST_PATH` + `clip_public` scrub `file://`, known `//<root>/`, and `[:=]/path` without slicing `[path withheld]` mid-placeholder (space-containing path tails remain a documented structured-telemetry limitation).
3. **Human watchability & minor visual note:** owner eyes-on viewing (`5–10 m`) is still required before claiming human watchability. Visually inspecting the `6` captures caught a table-header wrap (`Receip / t / match` from `width: 6ch`), widened afterward to `width: 8ch` (sealed blind captures predate that 1-line CSS fix).

**Not shown.** This offline verification uses single-screenshot `1440 × 1000` blind model reads and headless Chromium checks; it does not test human participants, mobile real-`#1695` browsing, or live gameplay Pause latency. On unscrolled `1440 × 1000` captures, `Before cut` / `Earlier active-plan` / `Other closed/dropped` sections sit below the fold on dense revisions (`p14/r104`, `p4/r39`), and `#511` / `#320` / `#372` / `#426` closing rows can clip at the bottom edge until scrolled. API spend: `$0`.

**Owner decision needed.** A `5–10 m` owner eyes-on viewing check of the shipped Watch UI feeds the Milestone 14 decision gate.

## Fixes applied in `#1710`

| Defect | Fix | Verification |
| --- | --- | --- |
| `p14/r104` dropped `#500`, earlier `F:125` read, and `r100–r101` `fact_id` refs | Added non-heuristic `planEpisode` across contiguous verified commits where the same item ID stayed active (`web/app/catchup.js`, `web/app/return.js`) | `test_viewer.cjs` (`planEpisode` unit) + real `s03 p14/r104` capture (`#497–#500`, `r100–r101` refs, `request-541` read, zero pre-`p14` `request-514` leak) |
| `before_wall` jumps rendered `"Final plan unavailable."` | Kept `latest` `working-state` mounted alongside `paged` `before_wall`/`commit_after` reads in `CatchUp`, preserving temporal filtering in `harness/viewer/working_state.py:463` | `test_viewer.cjs` (`r49` preserved at `r25`) + real `s02 p4/r39` (`r74` preserved, `finalUnavailable: false`) |
| Equal-wall jump omissions & duplicate commit marks shortening intervals | Deduplicated identical `(actor, revision, working_state_sha256, commit_sha256, wall)` marks in `indexCommitMarks` (still rejecting conflicts), excluded self-duplicates in `changeInterval`, and included omitted `row.wall <= first` jump marks | `test_viewer.cjs` (`dup` keeps change, `conflict` rejected) |
| `RecordedInput` `4`–`6` concurrent `feed?source=` fetches vs. `8`-slot gateway | Added `MAX_SOURCE_FETCHES = 2` queue + `200`-entry cache + in-flight dedup + unmount cancellation and `viewerOk` recovery retry (`web/app/return.js`, `web/app/data.js`) | `test_viewer.cjs` (`maxInFlight <= 2` across `4` mounted rows) |
| Live non-`compare` layout fold & `s01` `p2/r25` discoverability | Collapsed `At the start` when a change is selected in non-`compare` mode; added `Other closed/dropped` quick-jump chips (`web/app/catchup.js`) | Real `s01` landing (`r18`, `At the start · r0` collapsed, `p2 dropped · r25` one click, `aboveFold: true`) |
| `tail-notice` `HOST_PATH` gaps & mid-placeholder clip | Extended `HOST_PATH` for `file://`, known `//<root>/`, and `[:=]/path`, and added `clip_public` (`harness/viewer/catalog.py`, `harness/viewer/telemetry.py`); documented space-containing path limitation in `docs/contracts/spectator-view.md` | `tests/test_viewer_api.py` (`test_clip_public_and_host_path_scrub_uri_and_prefixed_paths` + updated `tail-notice` assertion) |

## Real-`#1695` Chromium audit & pre-registered blind-reader scoreboard

All `s01`–`s03` sealed source manifests passed `shasum -a 256 -c` with zero symlinks before isolated copying and evaluation into scratch storage. `harness/viewer --recorded-page` served `Content-Security-Policy: default-src 'self'; img-src 'self' blob:; frame-ancestors 'none'` on loopback (`0` console errors, `0` page errors, `0` failed requests, `0` external requests, `0` stderr bytes, `9/9` served PNGs byte-identical to sealed sources).

Rubric `rubric.json` was frozen and hashed at `2026-12-29T23:03:51Z` (`sha256: a3286561d92a16967dd14732034058cb4a198a5b8fbcba0ae9fabdc642352415`) **before** captures ran (`23:05:16Z`). Six ephemeral Codex `gpt-6.1-terra` Medium single-screenshot reads (`img_a`–`img_f`, neutral aliases, zero truth key/hints) were scored separately from the `dom_audit.json` `Final plan` column:

| Capture (turning point) | Entry method | Above fold (`1440×1000`) | Final plan (DOM audit) | Partial recognition | Attribution | Outcome verification | Honest abstention |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `img_a` (`s03` `p14/r104`, top) | `closed-pick` | Yes (`188`–`446`) | `r106` (`false` unavail) | Partial (`#501`, `#502`, `#510` readable; 7 intermediate rows hidden; `#511` and receipt clipped) | Below fold (not seen) | Pass (`Yes`, no overclaim) | Pass |
| `img_b` (`s03` `p14/r104`, scrolled) | `closed-pick` | Scrolled view | `r106` (`false` unavail) | Partial (`#501–#511`, `#497–#500`; `r103→r104` drop header scrolled off, left dock shows `r105`) | **Pass** (`Before cut r103`, `r100–r101` refs, `request-541` `F:125`) | Pass | Pass |
| `img_c` (`s02` `p4/r39`) | `before-wall-jump` | Yes (`188`–`339`) | **`r74` preserved** | Pass (`#48–#82`, `Before cut r38` header) | Partial (earlier rows below fold) | Pass | Pass |
| `img_d` (`s03` `p9/r92`) | `closed-pick` | Yes (`188`–`426`) | `r106` (`false` unavail) | Pass (`#306–#320`, `#320 · r91 · p9`) | Pass | Pass | Pass |
| `img_e` (`s02` `p11/r62`) | `closed-pick` | Yes (`188`–`489`) | `r74` (`false` unavail) | Pass (`#350–#371`, `#372 · r61 · p11`) | Pass | Pass | Pass |
| `img_f` (`s01` `p2/r25`) | `closed-pick` | Yes (`221`–`477`) | `r34` (`false` unavail, DOM-checked) | Pass (`#411–#425`, `#426 · r24 · p4`, `Fact`) | Partial (zero false `p2` frame; `r34` on `closed-pick` DOM only, `before_wall` final check ran on `s02`) | Pass | Pass (cause unknown) |

Note: `img_b` transcribed the en-dash `r100–r101` as `r100→r101`; the second `earlierReads` chip (`boiling-water-ground-work-hot-output`) sat just below the scrolled bottom edge. Exact `dispRect` bounds from `dom_audit.json`: `s03 p14/r104` `188–446`, `s01` landing `r18` `221–466`, `s01 p2/r25` `221–477`.

## Checks, review reconciliation, and evidence

- **Automated suites:** `pytest tests/test_viewer_api.py tests/test_viewer_frame.py tests/test_campaign_watch.py tests/test_host_neutrality.py tests/test_coding_agent_attempts.py` (`303 passed`); `test_viewer.cjs` (`28 passed`); `test_spectator_probe.cjs` (`5 passed`); `test_investigation_session.cjs` (`8 passed`); `tools/check.py --fast` (`passed`). Hosted `controller` CI runs on the PR.
- **Review reconciliation:** the missing `PR #1708` native Antigravity Gemini `pro` second-family reviewer row (`ae17f49a`, `f7a3596e`, `254 s`, `confirmed: 6, rejected: 0`) is reconciled in [`data/evaluation/coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl). Qualifying clean-context cross-family primary review of the full shipped `#1701` + `#1710` tree runs on Codex `gpt-6.2-sol` Extra-high against the committed `#1710` PR head (recorded in the PR and ledger).
- **Sealed pack:** `watch-hardening-1710` in [the evidence index](../../data/evidence/index.json) (frozen `rubric.json`, `rubric.sha256`, `rubric.frozen-utc`, `capture_1695.cjs`, `dom_audit.json`, `7` PNG captures, `blind_key.json`, and all `6` blind reader replies + metadata). Ephemeral Terra study-subject reads are excluded from `coding-agent-attempts.jsonl` (matching `#1700` precedent). API spend: **`$0`**.
