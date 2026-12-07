---
owner: lead
status: historical
kind: measurement
date: '2026-12-06'
scope: 'Owner-approved #1170 Stage 2 Option A live validation on clean main 194b0cb1 (two clean orderly_stop sessions Morgan Hale / Gibson with exact 0 s Clean Resume, v0..v18 Flex curator, 24/24 Board commits, 5 covered cuts; independent cross-family scorecard: Rows 1/2/3/5 Pass, Row 4 Unexercised, Row 7 Fail, Rows 6/8 recording/capture gaps; auth-1170 revoked at $2.061557775 settled / $2.856526525 conservative of $36.00 ceiling, zero rollover)'
---

# `#1170` Stage 2 live validation on `194b0cb1`

## At a glance

- **Question.** On clean `main` at `194b0cb1b210e4901570ea28a72480b4b605adda` under the [post-custody freeze](2026-12-06-continuous-play-live-validation-post-custody-freeze-and-price-1170.md) and explicit owner `C-SPEND` Option A approval (`"I approve option A"`, `$36.00` single-pool rolling `spend-authorization/3` envelope, `finish_reserve_usd: "2"`, 48-hour UTC expiry, zero rollover), do all eight preregistered `#1170` rows pass so `#1170`, `#387`, and the `#136` core can close?
- **Result: NO-CLOSE — strong live custody, curator, cut, resume, and working-state proof across two clean `orderly_stop` sessions, halted under Stop Rule 1 after Session 2's external HTTP 200 SSE `502 provider_unavailable` on `request-94` (`$2.061557775` settled / `$2.856526525` conservative of `$36.00` approved ceiling, `auth-1170` revoked immediately with zero rollover).**
  - **Independent cross-family scorecard (`Codex`, `gpt-6.2-sol`, High, clean context, read-only):**
    - **Pass (4/8):** Row 1 (Custody and planned stop), Row 2 (Curator publication and hygiene), Row 3 (Covered context cuts), Row 5 (Working-state continuity and privacy).
    - **Unexercised (1/8):** Row 4 (Clean Resume custody/save/clock/adoption passed end-to-end at exact `0 s` `9:07:53 AM -> 9:07:53 AM` with `56/56` `save-manifest.jsonl` match and `v6` `41`-fact adoption, but the player never pinned a delivered `fact_id` in `update_plan` across `24` commits, leaving live `fact_id` premise evaluation unexercised).
    - **Fail (3/8):**
      - **Row 7 (Rolling Sleep):** S01 Segment 1 (`op_seq 1–102`) was marked `failed` (`sleep_broker_refused:upstream-stall`, `18,302` reserved tokens retained, cumulative `sleep_usage_complete: false`) even though `SpendBroker` released the hold at `$0` (`deadline-before-dispatch`) before sending bytes upstream; S02 Segment 2 (`op_seq 66–132`) abstained `$0` (`wake_usage_unusable_or_zero`) after S02 `request-94` lost usage to an external OpenRouter `502`.
      - **Row 6 (Spend and recording):** `auth-1170` revoked cleanly (`$2.061557775` settled, `active_holds: 0`) and both `dev-run/4` staging rows plus evaluator SQLite DBs verified, but no `run-metrics/2` JSONL snapshot had been materialized at audit time (materialized post-audit at SHA-256 `494c20637203351483895078291053e8efb5c995951efcc2ab09ee9fd280747b` and sealed here).
      - **Row 8 (Standard build, provenance, and spectator):** Standard `S2` build (`8/8/8/8`, Evacuee/Survivor/Shelter, zero selected gameplay traits and zero extra skills beyond default Survivor/background starting skills), `295/295` action provenance, live `spectator-view/10` (`available` on S02 + `other_run` on S01, `POST /api/status -> 403`), and live screenshots passed, but the retained probe JSON lacked attached browser console, page-error, failed-request, and full HTTP response listener logs.
  - **Follow-up `$0` wave authorized on 6 December 2026** ([owner decision](../decisions/owner-decisions.md#broker-sleep-refs-and-conservative-continuation-1249-1251-2026-12-06)): `#1249` (unified broker pre-dispatch truth, `5xx` vs `4xx` refusal split, Sleep per-segment receipts, Row 7 conservative `W > 0` continuation with diagnostic `wake_usage_complete: false`, and Stop Rule 1 bounded conservative continuation via `tools.run_ledger totals --spend-ledger`), `#1250` (`update_plan` premise ref selection guidance + `16,384`/`16,385 B` lifecycle cap boundary test), and `#1251` (reusable read-only Puppeteer live spectator observer `tools/spectator_probe.cjs` + this formal `194b0cb1` seal and archival).
- **What is not proved here.** Live `fact_id` premise evaluation (Row 4), post-`#1249` Sleep recovery/continuation (Row 7), and listener-backed live spectator capture via `tools/spectator_probe.cjs` (Row 8) require a fresh post-`#1251` `#1170` Stage 2 approval and run.

[Issue #1170](https://github.com/CVX-Hull/enactive/issues/1170) · [Issue #1249](https://github.com/CVX-Hull/enactive/issues/1249) · [Issue #1250](https://github.com/CVX-Hull/enactive/issues/1250) · [Issue #1251](https://github.com/CVX-Hull/enactive/issues/1251) · [Owner approval archive](../decisions/owner-decisions-archive.md#aborted-1170-option-a-envelope-194b0cb1-2026-12-06) · [Post-custody freeze](2026-12-06-continuous-play-live-validation-post-custody-freeze-and-price-1170.md)

## Frozen setup and sealed evidence

- **Codebase:** Clean `main` at `194b0cb1b210e4901570ea28a72480b4b605adda`.
- **SDL adapter build:** `build.json` SHA-256 `52290ec110c6aea75a96135870dc57dbe7e3c6d319b8eff5218d1f5240ae10ab` (all three adapter input hashes and both compiled outputs verified against `build.json`).
- **Owner approval & spend envelope:** Explicit finite `C-SPEND` approval on 6 December 2026 (`"I approve option A"`, [archive row](../decisions/owner-decisions-archive.md#aborted-1170-option-a-envelope-194b0cb1-2026-12-06)); `spend-authorization/3` envelope `e09b4277f6c7671bece1c3dd0f7e0a34`, `limit_usd: "36"`, `finish_reserve_usd: "2"`, `expires_at: "2026-12-09T02:16:12Z"`, `revoked: true`, `active_holds: 0`, zero rollover.
- **Lineage & character:** Lineage `e4e994403a60315a6dacc35120068650` (`continuous-play-validation-1170`), character Morgan Hale / world Gibson (`S2` standard build).
- **Sealed evidence studies:**
  - `continuous-play-validation-1170-194b0cb1-s01` ([`data/evidence/continuous-play-validation-1170-194b0cb1-s01.sha256`](../../data/evidence/continuous-play-validation-1170-194b0cb1-s01.sha256)) — Session 1 (`71af90af3c2d417fa1fe21b2512b1b50`, `continuous-play-validation-1170-s01`) sealed session store, driver/actor logs, curator-runner polls/status, receipts, and save manifest.
  - `continuous-play-validation-1170-194b0cb1-s02` ([`data/evidence/continuous-play-validation-1170-194b0cb1-s02.sha256`](../../data/evidence/continuous-play-validation-1170-194b0cb1-s02.sha256)) — Session 2 (`c96c06c712f1406986446ea7f56f9f7a`, `continuous-play-validation-1170-s02`) sealed session store, driver/actor logs, curator-runner polls/status, receipts, and save manifest.
  - `continuous-play-validation-1170-194b0cb1-campaign` ([`data/evidence/continuous-play-validation-1170-194b0cb1-campaign.sha256`](../../data/evidence/continuous-play-validation-1170-194b0cb1-campaign.sha256)) — lineage `head.json` (`cb19f94d322e545a14fc068c22d70044b31462fb02ba456527e11243bdee6495`), `board-commits/`, Sleep SQLite DBs and summaries, `cdda` + `cdda.state` knowledge store (`v0..v18`, Git commit `dd1a0b042177e46e55a6af7bf4c99e28ab687919`), revoked `auth-1170` SQLite spend ledger, `194b0cb1` SDL adapter build, evaluator SQLite DBs + materialized `1170-194b0cb1-run-metrics.jsonl` (SHA-256 `494c20637203351483895078291053e8efb5c995951efcc2ab09ee9fd280747b`), `staging-runs-1170.jsonl`, and S01/S02 live spectator screenshots and probe JSONs.

## Independent cross-family scorecard (`Codex`, `gpt-6.2-sol`, High)

Evaluated in a clean read-only session against the `194b0cb1` runtime artifacts and the [post-custody freeze](2026-12-06-continuous-play-live-validation-post-custody-freeze-and-price-1170.md):

| Row | Grade | Verified evidence |
| --- | --- | --- |
| 1. Custody and planned stop | **Pass** | Both `manifest.json` files were cap-free; `ready.json` and the initial curator poll preceded Actor 1 in both sessions; each `finish-up-request.json` ID matched the accepted `orderly_stop`; both receipts recorded sealed stores (`wal_bytes: 0`), `normal_native_exit_zero: true`, and `native_absence_verified: true`; `settled_closeout` and the sealed-store terminal-input verifier passed for both (sole unsettled input in each store was the final Quit confirmation: S01 op `164`, S02 op `145`, collected by original ID); `curator-runner/status.json` recorded `drained` at `163/163` (`112.692 s` remaining) and `144/144` (`92.801 s` remaining). Neither session rotated actors. |
| 2. Curator publication and hygiene | **Pass** | All `19` consecutive snapshots (`v0..v18`) validated with `18` published gate verdicts, `0` stale citations, `0` missing cited frames, and `0` hash or operation-position mismatches. All populated scopes used `ruleset: standard`. `v18` contains `86` records and `88` distinct cited frames at Git commit `dd1a0b042177e46e55a6af7bf4c99e28ab687919`. S01 `polls.jsonl:32–37` recorded `6` `no-work` hygiene polls (`pending_count: 3`, backlog `13–25`); both captures reported `hygiene_failed: 0`. |
| 3. Covered context cuts | **Pass** | S01 cut at requests `62, 101, 144` (through ops `42, 82, 123`); S02 cut at requests `54, 107` (through ops `41, 81`). All `5` cuts had `uncovered_turns: 0`, exact reconstructed cut-marker hashes, `5` recent intents, and preserved active items/situation. Peak serialized bodies were `6,403,679 B` (S01) and `8,013,983 B` (S02) with `0` HTTP `413`s. S01's `submission: "none"` preceded a successful cut. |
| 4. Clean Resume and live premise evaluation | **Unexercised** | Atomic `lineage-head/3` checkpoint chain verified through `cb19f94d322e545a14fc068c22d70044b31462fb02ba456527e11243bdee6495`. S01 `save-manifest.jsonl` and S02 `expected-save-manifest.jsonl` matched byte-for-byte across `56` files (`c0d48af04d85aacb989f495e4a768d476c443ef1696f16c81ce0b01b41b0f601`). OCR of S01 frames `5073/5075` and S02 frames `3/181` verified Morgan Hale, the same shelter and wielded pointy stick, and `9:07:53 AM -> 9:07:53 AM` (`gap_seconds: 0`, `rewound: false`). S02's opening prompt carried both `#1244` notices, linked `v14.json` to S01 tip `426be6dc6e4966c09f1c2d0b35359706ad99e6e1721ea21233cc87cca69b4b4f`, and adopted `v6` (`41` facts), but `0` live `fact_id` premise evaluations occurred across `24` commits. |
| 5. Working-state continuity and privacy | **Pass** | All `24` session commit files (`13 + 11`) and `2` lineage `board-commits` verified cryptographically through S02 tip `5385ee98a785e3c6e29b0046903b489bfecb829ca76b57216718a47fa72f17b5`. S01's final board matched both S02 opening copies byte-for-byte. `17` accepted `update_plan` commits, `5` cut commits, `2` finish commits, `0` paired-call barrier bypasses, and `0` reflection artifacts or ledger lanes. Offline `trace-projection/4` verified `0` private plan calls, results, revision fields, or board bytes leaked (reproducible directly from the sealed `s01`/`s02` studies via `harness.trace.projection.project([Path('.runtime/evidence/continuous-play-validation-1170-194b0cb1-s01/run')], out)` -> `168` files, `manifest.json` SHA-256 `066fcbfe81cfac3c560af32331d08477220da255c8acd499d408151100b2ea47`, and `s02/run` -> `149` files, `manifest.json` SHA-256 `563927681e1087ed10b225c47bcd7b1ad2eabca71def95d45ec86a263cde39f1`; `319` files when projected together with both player journals). |
| 6. Spend and recording | **Fail** | `auth-1170` is revoked (`active_holds: 0`) at `$2.061557775` settled across all lanes (`$2.856526525` conservative including S02 `request-94` `missing_usage` hold `5043a1211790bdddcf8c25c1303668c9` of `$0.79496875` after OpenRouter HTTP 200 SSE `502 provider_unavailable`). Both `dev-run/4` staging rows and evaluator SQLite DBs verified, but no `run-metrics/2` snapshot had been retained at audit time (materialized post-audit at SHA-256 `494c20637203351483895078291053e8efb5c995951efcc2ab09ee9fd280747b` and sealed in `continuous-play-validation-1170-194b0cb1-campaign`). |
| 7. Rolling Sleep | **Fail** | Both eight-file input pins recomputed exactly (`a537bfff...` S01, `02a7760e...` S02) and every recorded RSI ratio stayed `< 0.5%`, but S01 Segment 1 (`1–102`) recorded `failed` (`sleep_broker_refused:upstream-stall`, `18,302` reserved tokens, cumulative `sleep_usage_complete: false`) despite a `$0` broker release (`deadline-before-dispatch`), and S02 Segment 2 (`66–132`) abstained `$0` (`wake_usage_unusable_or_zero`) after `request-94` lost Wake usage. |
| 8. Standard build, provenance, and spectator | **Fail** | S01 frames `160–167, 566–567` verified Survivor points, Evacuee, Survivor, Shelter, `8/8/8/8`, zero selected gameplay traits, zero extra skills beyond the default Survivor/background starting skills shown in S01 frame `566` (`applied science 1`, `computers 1`, `electronics 1`, `fabrication 1`, `food handling 1`, `health care 1`, `mechanics 1`, `social 1`, `vehicles 2`; proficiencies `Driving`, `Food Preparation`), and underpowered/average ratings; `295/295` submitted operations (`158 + 137`) matched Actor 1 calls and action bytes; both live screenshots and JSON probes verified `spectator-view/10` (`available` on S02 + `other_run` on S01, `POST /api/status -> 403`, Core 5, nonzero spend, `0` missing commit bytes), but the ad-hoc probe did not retain browser console, page-error, failed-request, or full HTTP listener diagnostics. |

## Session, spend, Sleep, and evaluator figures

### Spend ledger summary (`auth-1170`, `e09b4277f6c7671bece1c3dd0f7e0a34`, revoked)

| Session | Lane | Settled holds | Released (`$0`) | `missing_usage` holds | Settled USD | Conservative USD |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| S01 (`71af90af`) | `player` | 183 | 1 (`request-108`) | 0 | `$0.79598005` | `$0.79598005` |
| S01 (`71af90af`) | `curator` | 38 | 0 | 0 | `$0.20581555` | `$0.20581555` |
| S01 (`71af90af`) | `sleep` | 1 | 1 (`9e2edd52...`) | 0 | `$0.00308525` | `$0.00308525` |
| **S01 subtotal** | **All 3 lanes** | **222** | **2** | **0** | **`$1.00488085`** | **`$1.00488085`** |
| S02 (`c96c06c7`) | `player` | 166 | 0 | 1 (`request-94`, `$0.79496875`) | `$0.81382725` | `$1.60879600` |
| S02 (`c96c06c7`) | `curator` | 53 | 0 | 0 | `$0.23979755` | `$0.23979755` |
| S02 (`c96c06c7`) | `sleep` | 1 | 0 | 0 | `$0.003052125` | `$0.003052125` |
| **S02 subtotal** | **All 3 lanes** | **220** | **0** | **1** | **`$1.056676925`** | **`$1.851645675`** |
| **Total (`445` holds)** | **All 3 lanes** | **442** | **2** | **1** | **`$2.061557775`** | **`$2.856526525`** |

### Rolling Sleep segments

| Session and ops | Stored disposition and reason | Accounting |
| --- | --- | --- |
| S01 `1–102` | `failed` / `sleep_broker_refused:upstream-stall` | Broker released `$0` (`deadline-before-dispatch`); Sleep retained `18,302` reserved tokens with `sleep_usage_complete: false`. |
| S01 `103–135` | `abstained` / `noisy_or_unresolved_evidence` | `4,538` additional tokens, `$0.00308525`; cumulative `22,840 / 232,986` budget (`0.4902%` RSI), `wake_usage_complete: true`, `sleep_usage_complete: false`. |
| S02 `1–65` | `abstained` / `noisy_or_unresolved_evidence` | `4,524 / 108,910` budget (`0.2077%` RSI), `$0.003052125`, both usage flags `true`. |
| S02 `66–132` | `abstained` / `wake_usage_unusable_or_zero` | `$0` (no Sleep request); cumulative `4,524 / 271,101` budget (`0.0834%` RSI), `sleep_usage_complete: true`, `wake_usage_complete: false` (`1` missing-usage Wake response out of `77`: `request-94`). |

### Evaluator `run-metrics/2` snapshot (materialized post-audit, SHA-256 `494c2063...`)

| Session | Wall s | Decisions | Survival game hours | Routine s / dec | Longest stall | `$/decision` (excluded) | Out-of-play share |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| S01 (`71af90af`) | 866 | 157 | `1.131 h` (`5212800 -> 5216873`, `operator_stop`) | `2.0` | 13 | `$0.005070` (`0`) | `60.1%` (`19` setup) |
| S02 (`c96c06c7`) | 788 | 136 | `1.604 h` (`5216873 -> 5222647`, `operator_stop`) | `3.0` | 16 | `$0.005984` (`1`) | `68.1%` (`1` setup) |
