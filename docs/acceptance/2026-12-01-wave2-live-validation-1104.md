---
owner: lead
status: historical
kind: measurement
date: '2026-12-01'
scope: 'Fresh-world Wave 2 live validation (#1104) at 65197882, with verified Board transport and a Stop Rule 2 closure on Resume'
---

# Fresh-world Wave 2 live validation (#1104)

## At a glance

- **Full continuity qualification failed.** The four non-empty context cuts preserved the Strategic Board's nodes and situation while advancing only `version` and `cut_count`, and predecessor-final and successor-opening files matched byte for byte at actor handoff and CLI Resume. Admission 2 treated the predecessor's unresolved Quit delivery as a blocker on the new custody session. It made zero game inputs and ended at the Load menu. Forced native teardown invoked Stop Rule 2.
- **Reflection spend isolation passed; live batch production failed.** Eight paid asynchronous forks returned HTTP 200 and ended `discarded/invalid_batch` at a combined **$0.37667790** (0 usable batches from 8 completed forks). Nine later triggers skipped before send, successor suppression matched the remaining sub-cap, and all three hosts settled cleanly. The seal preserves the outcome class and cost. The response text and underlying validation exception are unavailable, so the exact rejection within that class is unresolved.
- **Temporal publication passed.** Seventeen publications from 12 accepted window sessions and one accepted hygiene session reached `v17`. The final snapshot validated with zero errors. Resume disclosed **46 uncovered operations**. Natural historical reads and history-origin extractions were unexercised.
- **The $36.00 approval closed** at **$4.663572650** in recorded provider charges and **$4.826387650** in conservative exposure. One teardown-interrupted curator request contributes the difference. All unused authority expired with zero rollover.

[Issue #1104](https://github.com/CVX-Hull/enactive/issues/1104) · [Parent #136](https://github.com/CVX-Hull/enactive/issues/136) · [Related #387](https://github.com/CVX-Hull/enactive/issues/387) · [Freeze and price](2026-12-01-wave2-live-validation-freeze-and-price-1104.md) · [Archived owner approval](../decisions/owner-decisions-archive.md#wave2-fresh-world-live-validation-approved-1104)

## What ran

The launch commit was `65197882072ebd6d160fc30f50bfbfb95d869f12`. The diff from frozen candidate `7176d2c6` touched only the freeze record, its index, the owner decision and the attempts ledger. The sealed `computer-build/1` declares that launch commit and `source_dirty: false`. The bridge digest is `d742e5a8a1655b5b548ab334741674122ea3a2e4b98b2b41bdc3a547379d4512`. The recorded `qual-native`, `qual-pipeline` and `qual-lock` results each say `passed: true`. The clean-context Codex GPT-6.2 Astra High prelaunch review (99 s) identified previous-lineage cache files. The operator note records archiving them and checking empty saves, templates and cache before launch.

Both manifests use `campaign-run/15`, `player-host/14`, and the same prompt bytes (SHA-256 `5ecb1f95ecfbda8ab2d6a63e79eb895094f6229dcf3cc582fcef27acab8af03e`). Both use Terra medium on OpenRouter default tier (`openai → azure`, no fallback), a 39-image ceiling and 20-image eviction block, live updates, `$5.50` player-lane limit including a `$1.25` ending reserve, 1,800 s per host, 4,200 s total host, 4,800 s wall and two hosts maximum. The curator used Terra medium on `openai/flex`, 40/60-operation cadence, `$2.00` per admission and `$0.75` per window with the frozen hygiene settings. A01 opened with empty knowledge, source index and Board. A02 opened with publication `v17`, one ancestor root and 511 indexed sources, and the predecessor's final Board. The package label `wave2-validation-1104` identified the lineage and world in the harness. The game displayed **El Porvenir / Morgan Reed**.

| Seal | Files | Bytes | Manifest SHA-256 |
| --- | ---: | ---: | --- |
| [Admission 1](../../data/evidence/wave2-validation-1104-admission-01.sha256) | 677 | 60,245,666 | `eee6456baec098131ca8ba689408b670bc027ea15a7ca39f40db45a1e9cac9b5` |
| [Admission 2](../../data/evidence/wave2-validation-1104-admission-02.sha256) | 330 | 3,905,462 | `8ae18e7ad67f2c49f428849c18bb17feefbbb8fa77ef0232c181072baf54f337` |
| [Campaign](../../data/evidence/wave2-validation-1104-campaign.sha256) | 134 | 828,234 | `9691340bf62565a86c701d32f104a9d221cefede09ef7ac9fac846ddd058a2ca` |

In this record, A01 and A02 identify the admission seals. Request IDs count from one within each actor's `run/actors/<actor>/host.jsonl`. Frame numbers abbreviate `run/sources/<session>-<number>.png` in the specified admission. Amounts use decimal arithmetic on the sealed receipts and ledgers.

| Admission | Session | Requests | Receipt wall time | Last verified in-play time | Outcome |
| --- | --- | ---: | ---: | --- | --- |
| A01 opening, 05:33:39 UTC | `f6a80b3d215fc5021688b56605cdf5aa` | 543 (316 → 227) | 2,797.236646834004 s | Spring day 61 2:46:46 PM, game second 5,237,206. Elapsed 24,406 game seconds from 8:00:00 AM. | `player_external_stop_complete_unassessed`, native exit zero |
| A02 CLI Resume, 06:23:21 UTC (watch/receipt start; operator launch log 06:23:20 UTC) | `59b4865151b542148084123314ac6b27` | 5 | 34.472710625006584 s | Load menu only | `player_cannot_continue_unassessed`, SIGTERM teardown |

[Run ledger](../../data/evaluation/runs.jsonl) · [Generated evaluator headlines](../development-runs.md#fresh-world-wave-2-live-validation-1104)

## Prospective acceptance scorecard

| Frozen check | Pass | Fail | Unexercised |
| --- | --- | --- | --- |
| Non-empty Strategic Board continuity | **Pass** on transport: four non-empty cuts preserved nodes and situation while advancing `version` and `cut_count`, and predecessor-final and successor-opening files matched byte for byte at actor handoff and CLI Resume. Harness packet stayed Board-free. | No transport violation. Finding A (predecessor-only shutdown blocker preventing behavioral Resume) is scored under behavioral continuity and clean Resume below. | The first cut carried an empty Board at that boundary. |
| Async reflection and spend isolation | **Pass** on spend isolation: all 548 priced requests joined by actor and request ID; nine triggers skipped before send; successor suppression matched the remaining sub-cap; all three hosts settled last with complete accounting and zero late events or commits. | No spend-isolation violation. Finding B is retained as an exercised live functional failure: **0 usable batches from 8 completed forks** (`discarded/invalid_batch`, `$0.37667790`). | Successful application or unchanged reflection batch, late-commit fencing, and unpriced reflection exposure. |
| Premise transitions and behavioral continuity | Source pins degraded as expected on Resume, the water fact stayed `ok`, and all five applied cuts plus the handoff had a verified useful next action. | **Fail** (Finding A): the carried predecessor-only shutdown blocker stopped A02 at the Load menu, so the recognized injury-and-return goal did not resume after CLI Resume. | All other directed changes among `ok`, `uncertain` and `stale`, value and existence pins, and a time-to-action value on Resume. |
| Temporal knowledge | Linear tagged history, validated snapshot, live delivery, coverage disclosure and inspected trace shapes. | No observed violation. | Natural `history_id`, `history_key`, `history_topic`, `derived_from_history` extraction, and attributable historical paraphrase. |
| Custody, independence and clean Resume | Visible S2 build, 504/504 delivered input operations with matching host provenance, zero operator inputs or hints, A01 terminal closure, receipt-bound fingerprint and A02 launch. Both admissions revoked input authority and verified native absence. | **Fail** (Finding A): A02 ended at the Load menu with zero game inputs and `normal_native_exit_zero: false` (`SIGTERM` teardown). Stop Rule 2 ended the campaign. | A02 in-play input, reloaded survivor, unrelated persisted detail and exact 0 s boundary clock comparison. |

### Board transport

The actor-final files use compact serialization. The opening A01 file hashes as frozen. For the five cuts, reconstructing the compact bytes from the preceding state by advancing only `version` and `cut_count` reproduced the exact `working-state-commit` hashes. The four Actor 002 cuts preserve all three nodes and the situation. Node and situation revisions change only in the accepted lifecycle calls below.

| Board revision | Boundary and active content | SHA-256 |
| --- | --- | --- |
| v0 | A01 package and Actor 001 opening. Empty. | `9ec280c1e02cfabfb318c04b4a8a7fda544008e990002caaefc66cee6a4f749c` |
| v1 | Actor 001 cut, request 57, cut count 1. Empty. The request 316 timeout notice repeats the hash. | `23e491ddcd6296e26f8c3586050e173d6e3f3a6c93e636fa68994de8af55d8f7` |
| v2 | Actor 001 handoff, request 316. Situation revision 1, three newly authored goals. Exact successor input for Actor 002. | `0cedb9dd4356b4c1e9c8607d052b5c8d88ce3f1c3a76ab200244c1e0a2da6242` |
| v3 | Actor 002 cut, request 68, cut count 2. | `ab3d29cd573c4d343449d19bd2e0d7ceefab7cc04b4e8560518983a09208b1c4` |
| v4 | Actor 002 cut, request 93, cut count 3. | `ba6716a91abba7ea6b8e51798f23e985a4ac4924724cfe9f5380a0bedd8b3a96` |
| v5 | Actor 002 cut, request 145, cut count 4. | `38df12bcd1494127d3c0f4187d6a4927653fd5c00d8c550adaaf00d8e144af31` |
| v6 | Actor 002 cut, request 191, cut count 5. The request 203 orderly-stop notice repeats the hash. | `ea12c6f0c8e532294eb84b8817a854ff2709db4a2327542deced4e90a49f9a97` |
| v7 | A01 Actor 002 finish, request 227, situation revision 2. Exact A02 package and Actor 001 input. | `82ea6d72c9d67fe485c04056c65c0cc6b8486d23ca19e7ef7546ddffb6887478` |
| v8 | A02 Actor 001 finish, request 5, situation revision 3 and zero node changes. | `9bc4b06ad0b7b2a2288b76ec9417984e784b459050c785787e713b99ef3c204d` |

At handoff the `handoff.working_state_sha256` agrees in host telemetry, the actor driver receipt, the run receipt and the embedded watch receipt. It matches Actor 001's final bytes, Actor 002's opening bytes and the successor's frozen file hash. The separate packet `run/contexts/875d7366de52467fb1e253901ef53e28.json` hashes to `893c64d530137076e79fced4f39cb552d6070a7b87cd5c157b84146f57fde5ae`, agreeing with the handoff's `context_sha256`. Its closed shape contains identity, timestamp, a string `summary`, `summary_is_hint: true` and `grants_authority: false`. `Application.snapshot` writes those fields and accepts only a summary string. [Harness application](../../harness/application.py)

For v7 and v8, the terminal commit and `player-finish` agree with the actor-final file, authoritative run-final file, `working-state-provenance.json`, `receipt.json` and the watch's embedded receipt. For v7, `campaign-resume-summary/2`, A02 `manifest.json.files["working-state.json"]` and the frozen actor input also agree. Both watch manifest hashes were checked against the sealed manifests.

### Finding A — Predecessor shutdown state blocked the resumed actor

A01 Actor 002 reached the spend reserve at request 202. Ordinary work stopped when `$0.98089065 + $0.4096 + $1.25 = $2.64049065` exceeded the actor allocation of `$2.6395604`. The actor then accepted the spend-triggered finish-up. Request 220 opened the save confirmation (frame 23265). Request 221 confirmed it and frame 23326 showed the title Load menu. Request 222 raised the separate native Quit confirmation (frame 23342). Request 223 sent its confirmation as operation `f45585e43e294953a0386be09dcb2eb4`. The transport receipt recorded `unknown` and `emitted_events: null`. Request 224 collected the original operation and returned the same unknown result and “Service unavailable” receipt reason. There was zero replay. The player sealed a conservative report at request 227. Supervisor custody independently verified native exit zero with no forced signal. The supervisor result does not convert the unknown input into a delivered receipt.

The v7 Board stored `b3` revision 2, status `blocked`, title “Save to title observed; native Quit confirmation delivery unknown”, `stop_when` “Quit confirmation delivery cannot be determined and no input may be replayed”, and `recheck_when` “Only if original operation receives a late receipt”. The situation likewise recorded unknown delivery after collection. CLI Resume reproduced both verbatim. A02 request 1 observed the newly launched Load menu at `El Porvenir (1)`. Requests 2–4 sought the predecessor operation, attempted both Board source reads (both unavailable), and reviewed current knowledge. The accepted request 5 finish intent was “End without further input because the prior quit confirmation remains of unknown delivery.” The actor could state the injury-and-return goal and never dispatched a game input. Its finish refreshed the situation and retained all node states. The trace directly attributes the refusal to the carried shutdown ambiguity.

A02 ended with a quiescent host and CDDA still open. Custodian teardown sent `SIGTERM` and verified process and group absence. Although the wrapper's recorded return code was 0, `normal_exit_zero_before_forced_signal` and `normal_native_exit_zero` were false. The supervisor recorded `custodian_terminal` with no Pause. Stop Rule 2 closed the study after the terminal receipt. Rules 1, 3, 4 and 5 did not end it. [Frozen stop rules](2026-12-01-wave2-live-validation-freeze-and-price-1104.md#execution-boundaries-and-stop-rules)

### Reflection and spend isolation

The frozen check exercises [R-OVERSPEND](../risks.md#operating-risks).

| Actor | Player requests and reported dollars | Reflection requests and reported dollars | Total |
| --- | --- | --- | --- |
| A01 001 | 308 / $2.48376170 | 8 / $0.37667790 | 316 / $2.86043960 |
| A01 002 | 227 / $1.11070310 | 0 / $0 | 227 / $1.11070310 |
| A02 001 | 5 / $0.03059270 | 0 / $0 | 5 / $0.03059270 |
| Campaign | 540 / $3.62505750 | 8 / $0.37667790 | 548 / $4.00173540 |

For each actor, the contiguous start IDs biject to completions with matching purpose, counted provider charge and running subtotal. The three driver receipts and two aggregate receipts reconcile to those joins, with `spend_complete: true`, zero unpriced attempts, and zero events after each sole `settled`. The reflection requests emitted no player tool dispatch or Board commits.

**Finding B — All eight paid forks were discarded.** Each trace line below is the `working-state-reflection` outcome within A01 Actor 001. Each joined request returned HTTP 200 with `stop_reason: "stop"`. The telemetry and empty host stderr give only `outcome: "discarded", reason: "invalid_batch"`.

| Request | Trace line | Base Board | Trigger | Reported charge |
| --- | ---: | --- | --- | ---: |
| 21 | 302 | v0 | decision interval | $0.02814550 |
| 38 | 501 | v0 | cut pending | $0.04107445 |
| 43 | 558 | v0 | decision interval | $0.04549945 |
| 64 | 839 | v1 | decision interval | $0.02884195 |
| 80 | 1053 | v1 | cut pending | $0.04572570 |
| 86 | 1099 | v1 | decision interval | $0.05049070 |
| 107 | 1377 | v1 | decision interval | $0.06398820 |
| 128 | 1631 | v1 | decision interval | $0.07291195 |

The confirmed failure is in the host's terminal output acceptance path. The frozen catch maps a returned tool call, excessive text bytes, a `JSON.parse` exception, or a non-`board-stale` error from `applyReflectionBatch` to the same `invalid_batch` value. It emits neither the output nor the caught reason. There are zero retained response bodies or validation subcodes for these eight requests in the sealed host artifacts, and the context manifests describe foreground payloads by digest. No specific malformed field or exception can be attributed to a request.

The request sets `response_format.type: "json_schema"` with `name: "working_state_reflection"`, the generated `reflection_batch` schema and `strict: false`. Its prose tells the model to “Return empty ops with the existing situation and its revision if there is no change.” The schema requires `schema: "player-working-state-reflection/1"`, `base_version`, `base_revs`, `ops` and `situation`. A non-null situation is `{base_rev, text}`. A direct offline check on the frozen validator reproduced one concrete wire/semantic mismatch: `{schema: "player-working-state-reflection/1", base_version: 0, base_revs: [], ops: [], situation: null}` passes the returned JSON contract but `applyReflectionBatch` throws exactly `invalid-board`. Replacing null with `{base_rev: 0, text: ""}` is accepted as unchanged on the empty Board. The runtime can also raise reasons such as `board-reference-unearned`. The eight live errors cannot be attributed to the null/empty case or any other candidate from the retained trace. [Fork implementation](../../tools/player_host/host.mjs) · [Batch validator](../../tools/player_host/working-state.mjs) · [Closed schema](../../schemas/player-working-state.schema.json)

**All nine skips used the reflection sub-cap.** At trace lines 1871, 2132, 2395, 2656, 2919, 3180, 3443, 3704 and 3967, there were eight charged forks, zero in-flight requests, and `$0.37667790 + $0.4096 = $0.78627790 > $0.75`. Each skip had a null request ID, `reserved_usd: "0"`, and no HTTP attempt. The attempt ceiling was 12 and the largest total spend at any of those guards was `$2.67596605`. Even adding both request bounds and the `$1.25` reserve leaves `$4.74516605 < $5.50`.

At 001 → 002, the driver carried 8 used requests, `$0.3766779` charged and 0 unpriced. It allocated `$5.50 − $2.8604396 = $2.6395604` for the successor. The general spend allowance for reflection was `$2.6395604 − $0.4096 − $1.25 = $0.9799604`. The tighter reflection allowance was `$0.75 − $0.3766779 = $0.3733221`, below the `$0.4096` minimum even with four unused attempts. `_effective_reflection` therefore returned null, matching Actor 002's `host-start`. A02 opened with the configured reflection allowance and completed only five decisions, before the 20-decision trigger. [Driver arithmetic](../../tools/campaign_player.py) · [Telemetry contract](../contracts/player-host-telemetry.md)

### Premises and useful action after boundaries

`v0–v1` contain no refs. `v2–v6` pin A01 frame 14547 on `b1` (same-session feral and companion evidence, `ok`), the active fact `hot-water-spilled-and-bottled` on `b2` (`ok`), and nothing on `b3`. The frame was issued to Actor 001, present locally for Actor 002, and observed again by Actor 002 in request 1. The fact is present without a degraded flag in each version adopted while pinned, from `v9` through `v17`. In `v7`, `b1` replaces its ref with A01 frame 22689 (injury and stats) and `b3` adds frame 23342 (Quit confirmation). Both were issued to Actor 002 and were `ok` in A01. A02's index contains the correct bytes for both, but neither frame is cited by an eligible world-bound fact in the admitted `v17` export. The host's ancestor pin rule therefore derives `ok → stale` for both at Resume, and request 3 independently returned `unknown-or-out-of-scope` for each. The pinned fact remains `ok`. These statuses are derived from the frozen classifier and inputs. Persisted node status is a separate field, and `v8` preserves `b3` as `blocked`. `ok → uncertain`, `uncertain → ok`, `uncertain → stale`, `stale → uncertain` and `stale → ok` were unexercised. No `state_key` value or existence pin was authored. [Pin classifier](../../tools/player_host/working-state.mjs) · [Source checks](../../tools/player_host/run.mjs)

The table counts foreground decisions inclusively through the first useful returned action, including intervening observation or lookup decisions and excluding reflection. Wall time runs from the cut event or successor host opening to the matching `tool-result`. A visible diagnostic that advances the prior goal qualifies. The operation ID and frame identify the observed effect. All cuts were covered best-effort cuts, with zero uncovered turns. Twelve further cut decisions held the context in place.

| Boundary | First useful action and effect | Seconds / decisions | Prior goal |
| --- | --- | ---: | --- |
| A01 001, cut v1 at 05:36:42.601 | r57 `91fbb69c350948dd86d284b38e35d109`, frame 3762 opens the Talk to Wilbur choice. r60 frame 3810 confirms recruitment. | 3.246 / 1 | Continued shelter setup and immediate safety from the visible situation. No Board goal existed yet. |
| A01 001 → 002, opening 06:00:58.984 | r3 `7f45805b5f63427782e9ecf59588bbb3`, frame 14553 shows movement toward Wilbur after the observed nearby feral and the two r2 queries. | 9.104 / 3 | Resumed the critical regroup-and-survive goal. |
| A01 002, cut v3 at 06:06:41.164 | r68 `976035141dee4974914dff385c0f3b11`, frame 17174 maps A-23 and the Chapman approach. | 5.939 / 1 | Shifted from blocked pot crafting to safer search for supplies. |
| A01 002, cut v4 at 06:08:50.660 | r93 `eaaf00146fb7493387170d9dfd64d273`, frame 18257 shows options for the newly reached murky water. r95 frame 18323 confirms collection. | 3.897 / 1 | Resumed the water goal. |
| A01 002, cut v5 at 06:13:04.292 | r147 `75e28d3b80744bea85614ff2693ecbb1`, frame 20074 verifies the pipe is wielded. r148 frame 20075 shows level 1 hammering. | 9.261 / 3 | Resumed checking the tool gap for water preparation. |
| A01 002, cut v6 at 06:16:34.847 | r191 `eebcc9990f244a99be3e17ca48cc5884`, frame 21843 shows arrival on the westward detour and a renewed feral warning. | 5.063 / 1 | Continued avoiding the faster feral. The renewed contact changed the plan back to regrouping and defense. |
| A01 → A02, opening 06:23:22.436 | r1 observed Load. r5 ended at 06:23:54.780, after five foreground decisions and zero inputs. | Unexercised. Censored at 32.344 s after host opening. | Injury-and-return goal retained in the report but blocked in play by Finding A. |

Observed retries include the A01 location selector, where r19 entered a filter (356), the original selector read at r47 informed a cancel and arrow selection, and r49–50 selected and confirmed Shelter (3560, 3597). The intervening filter-clear attempts include unproductive repetitions, including one rejected control-text request. At handoff Actor 002 r9 again asked Wilbur to stop after r1 independently showed him still performing the task while the hostile approached. At cut v5, r145 observed the same frame after Esc, and r146 used the pickup pane's `q` control to close it (20050 → 20051). The r192 move followed the renewed safe-mode warning on 21843. The final Save & Quit retry at r220 followed a keybinding lookup and closed menu. The native Quit was collected once with no duplicate input. A02's two source lookups addressed different pins and were followed by knowledge reads, with zero attempt to retry the predecessor input.

`tools.evaluate host-summary` over the three sealed host traces returned complete diagnostic coverage, 316/227/5 HTTP starts, five applied cuts, 12 held and one spend-reserve event. `tools.evaluate control-summary` required writable SQLite scratch copies so it could open the sealed WAL-mode snapshots read-only. The source databases stayed sealed. It reported A01 515 completed operations, one sealed handoff and one transport-unknown input, and A02 one completed observe. `tools.host_analysis` supplies the host summary and does not adjudicate usefulness. The standing `tools.memory_measure` recipes require independent annotated packets or judge data for attribution. No such materials were generated for this run. [Measurement contracts](../contracts/measurement-tools.md)

### Temporal knowledge

`published_history` verified Git objects and the linear `v0–v17` chain in A02's `knowledge/cdda`. `v0` was the empty repository. A direct `validate_snapshot` against the final coverage and pinned history returned 111 records, all `curator-fact/7`, with zero errors. Every accepted version maps to one `published` entry in `knowledge/cdda.state/gate.jsonl`, with the immediately preceding tag as its base, no restore, and empty diagnostics.

| Version | Commit | Gate session | Submission |
| --- | --- | --- | --- |
| v1 | `a5bada8` | `001-1-40-ae584809-daf62cc2` | `character-setup` |
| v2 | `82481b2` | `001-41-80-fd5cecd9-1a3d7965` | `shelter-entry` |
| v3 | `7bbd661` | `001-81-121-6d7306a5-037d31d1` | `field-scout` |
| v4 | `acfc5d4` | `001-81-121-6d7306a5-037d31d1` | `survey-controls` |
| v5 | `c118c36` | `001-122-164-c7fae07a-9b8557c9` | `shelter-cloth` |
| v6 | `e595cd9` | `001-165-204-700a5f58-a32294f4` | `shelter-water-and-scout` |
| v7 | `b079f46` | `001-205-244-567126cc-db85aa2b` | `shelter-fire-and-feral` |
| v8 | `6cfe307` | `001-245-286-777e302c-95c1ebbf` | `field-recovery` |
| v9 | `55ccf18` | `001-245-286-777e302c-95c1ebbf` | `field-reserves` |
| v10 | `7960c1b` | `001-287-306-181d1897-6c4b0d3c` | `field-threat` |
| v11 | `5c09402` | `002-1-41-3a129b07-4fef82fb` | `field-return` |
| v12 | `d0682f5` | `002-42-81-16140504-bdbf0df2` | `shelter-forest` |
| v13 | `ca6fd9d` | `002-82-123-45348248-555c6307` | `forest-water-string` |
| v14 | `54a527b` | `002-82-123-45348248-555c6307` | `hammer-binding-lesson` |
| v15 | `65a02b9` | `002-124-165-f543a060-d592a9db` | `shelter-pipe-and-water` |
| v16 | `b19ace8` | `002-124-165-f543a060-d592a9db` | `water-tool-gap` |
| v17 | `80f9633` | `hygiene-3e509488-c4941d3c` | `crafting-reference` |

A01 started 13 window sessions, of which 12 were accepted and one was interrupted. Four accepted windows published twice, producing 16 window publications. One interleaved hygiene pass published v17 for `$0.024593500` across eight requests. Both runners reported zero session, snapshot and hygiene failures and zero flex deferrals. The separate teardown interruption is visible in the runner ledger and produced zero gate entries and no coverage advance. A02 started zero curator sessions.

The last confirmed window stamped actor `002`, step 165 (operation `06d69181c97149ffa33a6334323ee435`). The hygiene tag retained that watermark. The source DB contains 306 operations for Actor 001 and 211 for Actor 002. Covered operations are `306 + 165 = 471` of 517, leaving exactly the 46 Actor 002 steps `166–211` disclosed in A02's `resume-summary.json`. Window `002-166-205-da75b335` began but did not complete or publish. The A02 opening export pins `v17` at `80f9633a252ff2995e8baa3b7cc6c0057fd24d29`.

The A01 Actor 001 `delivered-knowledge/5` trace delivered empty opening knowledge, then `v1, v2, v4, v5, v6, v7, v9`. Actor 002 opened at `v9` and received `v10, v11, v12, v14, v16, v17`. A02 opened at `v17`. All 16 deliveries succeeded (eight briefings including the empty opening and eight updates). Tags v3, v8, v13 and v15 were published intermediate versions without a distinct delivered event.

| Admission | Queries | Current reads | `history_id` | `history_key` | `history_topic` | `player_source` | Calls with cites / cite entries | Origin extractions |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: |
| A01 | 13 | 2 | 0 | 0 | 0 | 1 available, current admission | 1 / 3 | 0 |
| A02 | 3 | 5 | 0 | 0 | 0 | 2 unavailable predecessor pins | 1 / 5 | 0 |

A01 queries were Actor 002 requests 2 (two), 32 (two), 64, 96, 115, 121, 153, 172, 177, 212 and 225. Its two current ID reads were `shelter-locker-smash-metal-yield` at r117 (`v12`) and `survivor-points-mode-no-limits` at r226 (`v17`). A01 Actor 001 r47 reread the location selector (frame 218). A02 queries were r2 and r3 (two). Its five current ID reads at r4 were `survivor-points-mode-no-limits`, `evacuee-survivor-baseline-preview`, `shelter-bench-sleep-attempt`, `hot-water-spilled-and-bottled` and `waiting-two-hours-pain-reduced`. Its two r3 source attempts are the stale pins above.

All eight citation entries occur in the two sealed finish reports. A01 Actor 002 r227 summarizes the creation ratings following the current r226 read and cites three records. A02 r5 cites its five r4 reads and paraphrases the ratings, prior rest attempt and earlier water progress. Its reported save time is explicitly attributed to the predecessor. These are natural uses of current knowledge and carried context. The audit found zero eligible historical paraphrases and zero `derived_from_history` links or origin publications across all 18 tagged snapshots.

The host event audit verified closed Board commit and reflection outcome field sets and sanitized lifecycle logging. Reprojecting the sealed runs as `trace-projection/3` on scratch copies yielded 308, 228 and 11 tool rows, with private finish and reflection traffic excluded, current reads retained and the secret guard passing. Current handoff projection omits the summary and Board. The history redaction contract permits only `{by}` in arguments and `{history:{version,by,record_count,more,outcome}}` in results. There were zero eligible live history events in either player telemetry or the curator projection. Trace inspection found zero leaked historical query or body fields; the populated history redaction path remains unexercised in live play. [Telemetry contract](../contracts/player-host-telemetry.md#telemetry) · [Curator contract](../contracts/curator.md) · [Trace projection](../../harness/trace/projection.py)

### Standard build, custody and the missing reload observation

- **Visible creation.** A01 frames 5 (El Porvenir and unchanged default creation settings), 164 (Survivor point pool with no numeric point limits), 166–167 (Evacuee / Survivor), 169–172 (8/8/8/8, traits, skills and baseline description), 3560–3597 (Shelter – Open Floorplan and Morgan Reed) and 3760 (A-23 in play) show the standard build. Frame 3597 lists cosmetic appearance traits and the same baseline skills and backgrounds as frame 172. The intervening creation operations change the name and starting location, with zero gameplay trait or extra skill selections. Lifestyle reads underpowered, and Knowledge, Offense, Defense and Social read average. The sealed options pin `story_teller`, windowed mode and autosave.
- **Per-delivery provenance.** A01 ran 506 `computer_input` calls and recorded 505 input operations. Joining the unique host result operation ID, actor, session, status and receipt IDs against the session DB matched all 505. There were 504 completed input operations (Actor 001 296, Actor 002 208), with 1,963 delivered native receipts and 3,793 emitted events. The one unknown input is r223 in Finding A. The r45 control-text rejection (“Text must be 1..31 UTF8 bytes without controls”) created no operation. A02 has zero input calls and DB input rows. The campaign's `operator-note-1104.md` records zero operator inputs, hints or edits. The one `player_hint` at A01 Actor 002 r154 was player-authored about the switch to a pipe and the remaining hammer-material gap, with actor and frame provenance in the tool result.
- **Fingerprint and launch.** A01 terminal closure was independently verified with `normal_native_exit_zero: true`, process and group absent, quiescent hosts, and revoked input authority. Its locked `userdir-fingerprint/1` lists 81 files and 1,795,798 bytes, with entry digest `6721bb0ac5e39638d3e9b7b13a604f8c53f222de7b76cbed707c1dbe6ed6ae3b` and receipt hash `63244abb951b8e1da4af770f983d0b3f43ffebbdd38a174e578579ad21c490a5`. A02's `expected-userdir-fingerprint.json` is byte-identical and its SHA-256 `29812a0a1d010b366facc6d511e58c3126be46e7a0560c6e934f7ad40c386ffa` matches the A02 manifest pin. The frozen launch verifies the expected fingerprint before native launch under the lock. A02 reached `ready` and observed the game. Its teardown generated its own fingerprint and receipt for the new process.
- **Visible boundary observation.** A01 frame 22689 displays Morgan Reed, fabrication 1 (48%) and a poor torso bandage. Frame 23265 shows Spring day 61 2:46:46 PM and the Save & Quit confirmation. Frame 23326 shows return to `El Porvenir (1)`. A02 frame 2 shows the same world entry on the Load menu. The trace has zero reload selections and zero post-load frames. Survivor continuity, the independent persisted detail and exact 0 s clock continuity remain unverified. The launched admission ended at Stop Rule 2 as documented in Finding A. [Resume fingerprint implementation](../../tools/campaign_run.py) · [Resume package writer](../../tools/campaign_resume.py)

## Three-lane spend and envelope closure

| Admission | Play plus reflection | Live curator including hygiene | Boundary grooming | Reported subtotal | Conservative exposure |
| --- | ---: | ---: | ---: | ---: | ---: |
| A01 | $3.971142700 | $0.661837250 | $0.00 | $4.632979950 | $4.795794950 |
| A02 | $0.030592700 | $0.000000000 | $0.00 | $0.030592700 | $0.030592700 |
| Campaign | $4.001735400 | $0.661837250 | $0.00 | **$4.663572650** | **$4.826387650** |

The 137 completed curator requests all joined the host `request-end` costs to the proxy ledger totals at HTTP 200 on applied `flex`, with zero missing usage or breaches. They comprise `$0.589652150` in 12 accepted windows, `$0.024593500` in hygiene and `$0.047591600` in eight settled requests of the interrupted window. Its `proxy-close.json` retained one unsettled request with `pending_reserved_usd: "0.16281500"` and `settled: false`. This gives `$0.824652250` conservative exposure in the curator lane. Native and player host settlement completed even though that curator request's charge remained unresolved.

Resume's CLI admission check charged the full prior exposure of `$4.795794950` plus the new `$5.50` player and `$2.00` curator limits, for `$12.295794950` against `$36.00`. Retrospectively checking both frozen continuation rules from the sealed A01 amounts also stayed well within `$36.00`: the planning-floor rule gives `$4.795794950 + $8.50 = $13.295794950 <= $36.00`, and the actual-spend rule gives `$4.632979950 + 2 × $4.795794950 = $14.224569850 <= $36.00`. The original 48-hour deadline was `2026-12-03T05:33:39Z`, with at most four admissions. The second admission closed the finite authorization under Stop Rule 2, with zero later admissions or grooming. The nominal unspent amount was `$31.336427350` against reported charges, with `$31.173612350` remaining after reserving the unsettled exposure. All unused authority expired at closure with zero rollover. [Archived finite authorization](../decisions/owner-decisions-archive.md#wave2-fresh-world-live-validation-approved-1104)

## Follow-up scope

1. **Scope predecessor shutdown state at a verified Resume boundary.** Use `tools/campaign_resume.py` for the receipt and fingerprint binding, `tools/campaign_run.py` for locked launch verification, and `tools/player_host/host.mjs` and `working-state.mjs` for the Board projection and lifecycle. Specify in `docs/contracts/player-host.md` and `docs/operations/campaign-run.md` what the new actor sees about verified predecessor closure and how predecessor-only blockers become historical. Preserve exact predecessor bytes and actionable survival goals. Any new manifest, Resume summary or Board fields would require a coordinated closed-schema migration. A focused offline acceptance case should use sealed v7, receipt, fingerprint and Load frame. Verify that verified predecessor exit allows fresh-session decisions despite an unknown old input, that old input can never be replayed, and that a bad receipt, fingerprint or active-session unknown still fails closed. Include the two stale pin cases without broadening ancestor-source eligibility. A separately authorized live acceptance would check the reloaded survivor, exact clock and independent persisted detail.
2. **Make reflection batch production and rejection diagnosable.** In `tools/player_host/host.mjs`, inspect the serialized fork request and make the no-op example explicit. Align the generated `reflection_batch` wire shape in `schemas/player-working-state.schema.json` with the semantic requirement on empty ops and the situation. Exercise it against `tools/player_host/working-state.mjs` with an empty Board, non-empty Board, valid no-op, malformed JSON, wrong shape, unearned ref, stale base and fencing. Expose bounded reason codes for actionable rejection classes in `docs/contracts/player-host-telemetry.md` and update telemetry consumers with any closed-shape change. Keep response bodies and private history out of public or curator traces. A check should show a valid completion, preserve one charged completion per sent request and the nine budget skips under the recorded budget inputs, reject invalid batches without mutation and forbid any commit after settlement. The old eight failures lack payload evidence, so a controlled replay checks the protocol defect and the new diagnostic path independently of their unknown per-request causes.

This is one lineage and one resumed opening, with no measured on-reload behavior, no natural history read or extraction, and no successful reflection application. The evidence supports the scored mechanisms and the two bounded follow-up scopes.
