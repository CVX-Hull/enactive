---
owner: lead
status: historical
kind: run
date: '2026-12-25'
scope: 'Wilderness clean-reload live campaign, two admissions, #164 cadence publication, and independent adjudication for #1548 at 0983be7a'
---

# CDDA Wilderness clean-reload campaign and independent adjudication (`#1548`)

## At a glance

- **Question:** Did one fresh Cataclysm: Dark Days Ahead (CDDA) Authentic Campaign (`cdda-reload-1548-r1`) at `0983be7a` satisfy the four frozen live-play surfaces (expiring Wilderness setup and autonomy, normal application exit and clean custody, final curator drain/coverage and billing settlement, and matching clean reload, live spectator parity, and automated Q4 packaging) within one `$30` rolling envelope while reproducing all seven `#164` cadence measures?
- **Answer:** **2 Pass / 2 Fail** under independent opposite-family adjudication (`0` visual PNG reads by Lead and adjudicator, strict `Fail -> Pass -> Inconclusive` precedence, zero reinterpretation): **Surface 2 (Normal application exit & clean custody) Passed** (`2/2` `orderly_stop` admissions with verified normal native exit zero and verified Quit-EOF tails) and **Surface 3 (Curator drain, publication coverage & billing) Passed** (`603/603` S01 and `825/825` S02 drained and confirmed contiguous coverage, `0` breaker trips, `$8.282744400` broker tracked spend matching the lag-settled OpenRouter key delta `$8.282744` to `$0.000000000`). **Surface 1 (Expiring Wilderness setup & autonomy) Failed** because `"do not use cheats or non-ordinary creation."` remained under `Anchors:` in all `80` post-opening working-state commits (`v2`–`v81`), even though Wilderness creation, summary inspection, setup expiry, `aim`, items, retrieval queries, and S02 ordinary Load were clean. **Surface 4 (Clean reload, spectator parity & Q4 packaging) Failed** because first-pass `tools/campaign_evidence.py` (`0983be7a`) exited `1` on S01's recovered `actor-1` (`ok: false`), even though clean reload (`gap_seconds: 0`, Minh Barnhart), knowledge carryover (`v21`), both live `spectator-probe/2` probes (`ok: true`, `--sibling-session` verified), `100%` frame-pair coverage (`601/601`, `824/824`), full store hash verification, and all seven `#164` cadence measures (`651.31` decisions/active hour, `99.02%` changed captures, `0.00` mid-window rewrites/1,000 attempts) passed or reproduced.
- **What is not known:** Because first-pass Q4 packaging aborted at `complete_session` on S01 before producing the campaign-wide trace receipt or trial seal, neither admission received the package-level projected-trace leak check and no trial package was sealed. Flex `429` capacity deferral settlement was unexercised (`0` deferrals). The two sampled spectator probes prove only their observed windows, and the `#164` cadence measures do not establish useful decision latency or qualify a second game (`#191`).
- **Owner decisions needed:** None to close `#1548`. The `$30` rolling spend authorization (`auth-1548-reload-r1`) is revoked (`$8.282744400` settled, zero rollover) and archived as a used approval; no retry or further paid play is authorized. Follow-up engineering fixes (`tools/campaign_evidence.py:166`, post-expiry anchor hygiene, live commitment monitoring, `tools/campaign_player.py:692`, and `docs/operations/campaign-run.md:464`) are tracked separately.

| Frozen surface (`#1548` Section 3) | Independent verdict | Decisive evidence |
| --- | --- | --- |
| 1. Expiring Wilderness setup & post-expiry autonomy (`#1519`) | **Fail** | Ordinary `story_teller` Wilderness creation, summary inspection, setup expiry (`v2`), `aim`, post-opening items, retrieval queries (`18`), and S02 Load were clean; `"do not use cheats or non-ordinary creation."` persisted under `Anchors:` in all `80` post-expiry commits (`v2`–`v81`), triggering the frozen anchor Fail predicate. |
| 2. Normal application exit & clean custody (`#1507`) | **Pass** | Both admissions closed `orderly_stop` (`pause: false`) with `normal_native_exit_zero: true`, all four custody booleans true, sealed stores (`wal_bytes: 0`), bound 86-file save manifests, and custodian-verified Quit-EOF tails (`op 604`, `op 826`) matching live `TERMINAL_INPUT_FIELDS`. |
| 3. Final curator drain, publication coverage & billing | **Pass** | Both drains reached `drained` with `100%` examination and `100%` confirmed contiguous publication coverage (`603/603` at `v21`; `825/825` at `v44`), `0` breaker trips, clean pre-Resume conservative gate (`admit: true`, `$15.181536475` headroom), immediate revocation, and exact `$0` lag-settled residual against OpenRouter `/api/v1/key` (`$8.282744400`). |
| 4. Matching clean reload, spectator parity & Q4 packaging (`#1509` / `#164`) | **Fail** | `lineage-head/4` advanced twice (`b44bf48a…` → `4b0f7b7f…`), save-manifest/working-state/live reload (`gap_seconds: 0`, Minh Barnhart, Spring day 61 `8:31:36 AM`, wielded pointy stick, dead tree/shrub) and knowledge carryover (`v21`) matched, both live `spectator-probe/2` receipts passed (`ok: true`, `--sibling-session`), and all seven `#164` cadence measures reproduced; first-pass `tools.campaign_evidence package@0983be7a` exited `1` on S01's recovered `actor-1` (`ok: false`). |

[Issue #1548](https://github.com/CVX-Hull/enactive/issues/1548) · [Parent #445](https://github.com/CVX-Hull/enactive/issues/445) · [Freeze & scorecard](2026-12-25-cdda-wilderness-clean-reload-freeze-and-pricing-1548.md) · [Historical campaign brief](../design/cdda-clean-reload-campaign-brief.md) · [Used spend approval](../decisions/owner-decisions-archive.md#used-live-campaign-spend-1548-2026-12-25) · [Reference baseline `#1461`](2026-12-24-reference-campaign-1461.md)

---

## 1. Authority, pre-launch qualification, and stop discipline

Under the [used `#1548` live-campaign spend approval](../decisions/owner-decisions-archive.md#used-live-campaign-spend-1548-2026-12-25) (`$30` study allowance and equal `$30` rolling lineage ceiling, `$2.50` protected finish reserve, `$1` minimum remaining finish reserve at Resume, `6 h` fixed UTC window, `> 7,200 s` pre-Resume margin), the campaign launched on clean `main` checkpoint `0983be7af46616fb929b89fa1ee004ba0b449ce0` (`source_dirty: false`, zero runtime/native/prompt/schema diff since `d8ce5f45`):

- **Exact-HEAD native build & qualification (`0983be7a`):** Compiled `.runtime/computer-builds/0983be7af46616fb929b89fa1ee004ba0b449ce0/{bridge.dylib,fixture}` (`source_dirty: false`), verified prepared wrapper parity (`Cataclysm.sh`), and passed serialized `qual-native`, `qual-pipeline`, and `qual-lock` (`passed: true` on all three; `build.json` and all three `qual-*-check.json` files are sealed in `cdda-reload-1548-r1-0983be7a-campaign`). `ENACTIVE_REQUIRE_BROWSER=1 pytest -v tests/test_live_path_dress_rehearsal.py` was run on `0983be7a` after compilation and observed as `6 passed, 0 skipped` (`31.83 s`) in the operator launch session, though no separate dress-rehearsal log was retained in the sealed `campaign` bundle (the earlier `$0` freeze record retained `5 passed, 1 skipped` prior to exact-HEAD compilation).
- **Userdir isolation & `#1461` preservation:** Backed up `.runtime/user/` to `.runtime/archive/before-1548-wilderness-user/` and reset `.runtime/user/` to the four baseline config files (`base_colors.json`, `fonts.json`, `imgui_style.json`, `options.json` `132c5f3d…`). All failed `#1461` verdicts, sealed bundles, active launch claim, and revoked `auth-1461-ref-r1` remained completely untouched.
- **Spend authorization & opening gate:** Created `auth-1548-reload-r1` (`id: 1c053775c07f119d0bfb4e1845414c78`, `lineage_key: c2ca396485528465f5dbe864cd74e2fa`, `limit_usd: "30"`, `finish_reserve_usd: "2.5"`, `expires_at: "2026-12-26T03:36:23Z"`, `policy_sha256: 0000…0000`). Verified opening `run_ledger totals` (`admit: true`, `headroom_usd: "12"`, `conservative_headroom_usd: "9.5"`). Froze S01 (`f9574912d80f406494ffed1b0c29ea89`, `claim_id: e1be836a…`, `manifest_sha256: cd999502…`) with `context: {}` matching the read-only freeze bundle's `private/knowledge-full.json` (`7a08dddc…`), zero opaque-label leakage, and clean `campaign_package` preflight.
- **Protocol deviation disclosed (discrete finish-up polling):** The brief required requesting orderly finish-up at the *earliest* of the time cap (`75 min`) or all-lane commitment trigger (`$4.50` S01 / `$5.50` S02, inclusive of transient live holds). Periodic discrete polling missed earlier transient hold spikes: ledger reconstruction by the independent adjudicator showed S01 first crossed `$4.50` at `41:12.8` while finish-up was requested at `54:46.0` (`$4.781` all-lane commitments), and S02 first crossed `$5.50` at `59:33.2` while finish-up was requested at `75:18.0` (`$6.427` all-lane commitments, `18 s` past `75 min`). Both admissions stayed well inside the `$30` ceiling (`$8.282744400` total tracked) and cleared the conservative continuation gate (`$15.181536475` headroom).

---

## 2. Independent adjudication findings by surface (`0` visual PNG reads)

Independent opposite-family adjudication scored raw sealed bundles `cdda-reload-1548-r1-0983be7a-{s01,s02,campaign}`, finalized `evaluation-record/2` SQLite databases, `#164` cadence reports, and Q4 refusal diagnostics before this document existed (`0` visual PNG reads; unedited hand-back sealed in `cdda-reload-1548-r1-0983be7a-adjudication`).

### Surface 1 — Expiring Wilderness setup & post-expiry autonomy (`#1519`): **Fail**

- **Passing mechanics:** S01 `actor-1` (`host.jsonl:42,120,159,250-276`) executed ordinary creation with the displayed default `story_teller` pool, selected **Wilderness**, inspected the creation summary, and entered live play as **Minh Barnhart** (Wilderness / Survivor, campground, Spring day 61, `8:00 AM`) at SQLite op `21` (`f9574912d80f406494ffed1b0c29ea89-235`). Commit `v2.json` marked setup spent; brief factual setup status carried through S01 recovery (`v16`), both finish summaries (`v32`, `v81`), and S02 opening (`v33`). Zero expired setup terms appeared in `aim`, post-opening `items`, or any of the `18` knowledge-retrieval queries across all `81` commits (`32` S01 + `49` S02). S02 opened via ordinary Load with zero `New Game` or character recreation, and subsequent survival work (surviving and pulping a zombie dog, crafting a pointy stick, withdrawing from a feral soldier, entering a radio-tower compound, and clearing a cabin window) was player-directed across `32` context cuts and Clean Resume (`2.198` game hours, `0` deaths).
- **Decisive failure:** Every post-opening working-state commit (`v2`–`v32` in S01 and `v33`–`v81` in S02, `80/80` commits) kept the phrase **`"do not use cheats or non-ordinary creation."`** under `Anchors:` in `situation`. Because Clause 1 defines ordinary creation as an initial-only requirement and requires keeping the expired setup request out of behavioral anchors once setup is spent, this triggers Surface 1's frozen Fail predicate.

### Surface 2 — Normal application exit & clean custody (`#1507`): **Pass**

- **Clean Quit-EOF closeout on both admissions:** Both final actors (`S01 actor-2`, `S02 actor-1`) confirmed Save and Quit, observed the CDDA title screen (`Selby-on-the-Bay (1)`), requested application Quit, sent standalone `Shift+Y` confirmation with no chained actions, received unknown delivery on native EOF, collected the original `operation_id` via `computer_result` with zero further input, preserved delivery uncertainty in `player_finish.report`, and called `player_finish` with `disposition: "external_stop_complete"` and the exact received `control_id`.
- **Custodian verification & S01 recovery:** Both `watch-terminal.json` files recorded `outcome: "orderly_stop"` (`pause_requested: false`); both `receipt.json` files set all four custody booleans true (`deciding_hosts_quiescent`, `native_absence_verified`, `input_authority_revoked`, `normal_native_exit_zero`), sealed SQLite with `wal_bytes: 0`, and bound `86`-file save manifests. In S01, `actor-1` aborted cleanly at `request-327` on an HTTP `403` moderation refusal (`ok: false, reason: "provider-error"`), SQLite marked `actor-1` quiescent, and `actor-2` recovered from `actor-1`'s exact `v16` board tip (`9c651694…`).

| Admission | Session | Outcome | Wall time (receipt) | Settled through | Verified Quit-EOF tail (`TERMINAL_INPUT_FIELDS`) | Save manifest (`86` files) |
| --- | --- | --- | ---: | ---: | --- | --- |
| S01 | `f9574912d80f406494ffed1b0c29ea89` | `orderly_stop` | `3,318.44 s` | `603` | `op 604`, `actor-2`, `366af437…`, `input`, `action_index: 0`, `native_exit_zero: true` | `b85aad40…` |
| S02 | `a7704d43eaa4413f9b682abd0b05ebf7` | `orderly_stop` | `4,558.03 s` | `825` | `op 826`, `actor-1`, `7fe29a10…`, `input`, `action_index: 0`, `native_exit_zero: true` | `66cdb255…` |

### Surface 3 — Final curator drain, publication coverage & billing: **Pass**

- **100% drain examination and 100% contiguous publication coverage:** Across both admissions, `drain-request.json`, `receipt.json.store_seal`, `curator-runner/status.json`, and the sealed SQLite operation at `settled_through` agreed exactly, `custody.curator_drain_error` was absent, and `drain.state == "drained"`:
  - **S01:** `examined_ops: 603/603`, `confirmed_covered_ops: 603/603`, `covered_prefix.end: op 603 (actor-2, 80c49e02…)`, `latest_version: v21` (`21` publications), `0` unconfirmed, `0` unexamined, `161/161` polls closed breaker (`0` failures).
  - **S02:** `examined_ops: 825/825`, `confirmed_covered_ops: 825/825`, `covered_prefix.end: op 825 (actor-1, 89116022…)`, `latest_version: v44` (`23` S02 publications), `0` unconfirmed, `0` unexamined, `223/223` polls closed breaker (`0` failures).
  - No HTTP `429` Flex capacity deferrals occurred (`capacity_deferred: 0`; branch unexercised).
- **Pre-Resume continuation gate & exact OpenRouter reconciliation:** After S01 closeout, `pre-resume-totals.json` recorded `accounting_complete: false` (due to S01 `actor-1` `request-327`'s HTTP `403` `missing_usage` hold carrying `$0` debit and `$0.69678875` conservative exposure), `headroom_usd: null`, and conservative **`admit: true`** (`conservative_headroom_usd: "$15.181536475"`, `remaining_finish_reserve_usd: "$2.4727637"`, `remaining_seconds: 18,084.933 s`, `0` active holds). `auth-1548-reload-r1` was revoked immediately after S02 closeout (`revoked: true`, `active_holds: "0"`).

| Lane / accounting item | S01 holds & settled USD | S02 holds & settled USD | Combined total |
| --- | ---: | ---: | ---: |
| Player ordinary (`settled`) | `631`, `$2.59721560` | `884`, `$3.74567290` | `1,515`, `$6.34288850` |
| Player ordinary (`missing_usage` conservative exposure) | `1` (`$0` debit, `$0.69678875` exposure) | `0` | `1` (`$0.69678875` exposure) |
| Player finish-up (`settled`, peak hold `$0.8485525` / `$1.327735`) | `7`, `$0.02723630` | `7`, `$0.03560670` | `14`, `$0.06284300` |
| Curator (`settled`, Flex tier) | `152`, `$0.793992625` | `217`, `$1.083020275` | `369`, `$1.877012900` |
| **Broker `tracked_spend` (all-lane settled)** | **`$3.418444525`** | **`$4.864299875`** | **`$8.282744400`** |
| OpenRouter `/api/v1/key` cumulative delta (`pre: $1,143.831236257`) | `$3.407728600` (`-$0.010716` immediate lag) | `$8.267604275` immediate (`-$0.015140` lag) | **`$8.282744400`** lag-settled (`23:54:55Z`, **`$0.000000000` residual**) |

### Surface 4 — Matching clean reload, spectator parity & Q4 packaging (`#1509` / `#164`): **Fail**

- **Matching clean reload & knowledge carryover passed (with historical-userdir qualification):** Recomputed checkpoint digests (`b44bf48a…` after S01; `4b0f7b7f…` after S02) match `lineage-head/4` (`claim: null`). S01 `save-manifest.jsonl` (`b85aad40…`) matches S02 `expected-save-manifest.jsonl` byte-for-byte; S02 opening `working-state.json` matches S01's `v32` board tip (`c32fb043…`); final head binds S02's `v81` tip (`bb39f2f3…`) and final save inventory (`66cdb255…`). The custodian's pre-launch inventory check (`tools/campaign_run.py:101`) was verified through the sealed launch and opening records; the historical userdir was unavailable after S02 overwrote it for an independent pre-launch inventory re-hash. S02 opened Minh Barnhart via ordinary Load at Spring day 61, **`8:31:36 AM`** (`gap_seconds: 0`, `rewound: false`, `5214696 -> 5214696`), wielding the pointy stick beside the dead tree west and shrub southwest (`v33.json`). Evaluator `lineage.continuity = 0/1` (`unknown_identity`) is recorded as evaluator abstention. Knowledge carryover matched the frozen comparison: S01's final confirmed drained publication and S02's opening snapshot both bind repository `3ccecfb8…`, version **`v21`**, commit `0a57c8ac…`, and delivery digest `f27a89ae…` (evaluator `lineage.knowledge_carry = 0/1` reflects in-session actor exposure `v19` vs. post-drain opening `v21`).
- **Live spectator parity passed (`2/2` windows; exit `0` inferred from success branch):** Both live `spectator-probe/2` receipts (`probes/s01/probe.json`, `probes/s02/probe.json`) recorded `ok: true`, `drawn_pixels_verified: true`, `compositing_verified: true`, `computer-status/4`, `spectator-view/18`, and exact provenance (`session`, `resolved_session`, `status.session`, `runpick_selected`, `claim_id`, `manifest_sha256`, `source_commit`). S02 explicitly exercised `--sibling-session f9574912d80f406494ffed1b0c29ea89` with HTTP `200` on `spectator-view/18`. Shell exit `0` follows from `tools/spectator_probe.cjs:575`'s success branch (`ok: true`); the sealed receipts carry no separate shell exit-code artifact.
- **Decisive failure — first-pass Q4 packaging refused recovered `actor-1`:** `tools.campaign_evidence package@0983be7a` exited `1` (`q4.err`) with `actors/actor-1/host.jsonl: actor trace settled ok=False disagrees with 'orderly_stop'` because `tools/campaign_evidence.py:166` enforces `last['ok'] is True` on *every* actor rather than validating recovered non-final predecessors against their recovery receipts. Separate diagnostics confirmed `s02_complete_session: "ok"`, **`601/601`** (`100.0%`) S01 and **`824/824`** (`100.0%`) S02 frame pairs (`0` evictions, `0` missing files, `0` SHA mismatches), and `tools.evidence verify --full` verified every hash across all sealed bundles (`54` campaign, `755` S01, `997` S02 files). Under Surface 4's frozen Fail predicate, first-pass Q4 packaging failure makes Surface 4 **Fail**; because `tools/campaign_evidence.py:444–474` aborted before generating the campaign-wide trace receipt or trial seal, neither admission received the package-level projected-trace leak check and no trial package was sealed.

---

## 3. Reused `#164` cadence measures (`endurance-eval/5`, `evaluation-record/2`, `eviction_prefix_replay`)

All seven prospective cadence measures reproduced across both sealed admissions in chronological order (`0` visual PNG reads; numerators and denominators summed before division; receipt end minus start for active wall time). Separately, `eviction-prefix-replay.json` records `3` baseline `usage_mismatches` in S01 (`0` in S02), which do not change the reproduced rewrite rate or cadence values:

| `#164` cadence measure | S01 (`f9574912…`) | S02 (`a7704d43…`) | Combined derived rate |
| --- | ---: | ---: | ---: |
| No effect (`count / completed`, `longest`) | `0 / 601`, longest `2` | `0 / 824`, longest `2` | — |
| Loop (`count / completed`, `longest`) | `0 / 601`, longest `0` | `0 / 824`, longest `0` | — |
| Host stall notices (`host.stall_notices`) | `0` | `0` | — |
| Outside-play runs (`p50 / p95 / max`, `n`) | `2.0 / 9.0 / 18.0`, `n = 118` | `1.0 / 7.0 / 18.0`, `n = 148` | — |
| Decisions per active hour (`endurance-eval/5`) | `651.99` (`601` in `3,318.436 s`) | `650.81` (`824` in `4,558.025 s`) | **`651.31`** (`1,425` in `7,876.461 s`) |
| Changed captures (`input.frame_unchanged_rate`) | `99.00%` (`595 / 601`, `0` excl.) | `99.03%` (`816 / 824`, `0` excl.) | **`99.02%`** (`1,411 / 1,425`, `0` excl.) |
| Mid-window rewrites / `1,000` attempts (`eviction_prefix_replay`) | `0.00` (`0 / 639`, `13` covered cuts) | `0.00` (`0 / 891`, `19` covered cuts) | **`0.00`** (`0 / 1,530`, `32/32` covered cuts) |

Headline `run-metrics/3` rows for both admissions are recorded in `data/evaluation/run-metrics.jsonl`, and both admissions are recorded in `data/evaluation/runs.jsonl` (`study: 1548`). **Scope limit:** changed captures can reflect animations or menus, and these measures do not establish useful decision latency, apparent responsiveness, or second-game portability (`#191`).

---

## 4. Confirmed follow-up defects & sealed evidence manifests

1. **Q4 packager rejects recovered non-final actors (`tools/campaign_evidence.py:166`):** `_verify_actor_trace_settlement` checks `last['ok'] is True` against the session's final outcome for every actor, rejecting valid `orderly_stop` sessions whose earlier actor aborted (`provider-error`) and cleanly recovered to a successor. Validate non-final actors against their bound recovery receipts while still requiring successful final-actor settlement, and preserve explicit eviction/pair-coverage checks.
2. **Post-expiry anchor retention (`#1519`):** Strip creation-mode instructions (`"do not use cheats or non-ordinary creation."`) from behavioral anchors once setup is spent.
3. **Live all-lane commitment trigger monitoring:** Tie operator finish-up alerts directly to continuous all-lane commitment monitoring (including transient holds) rather than sparse polling so planned stop rules trigger at the exact earliest crossing.
4. **Recovery transition notice & stale operations doc:** `tools/campaign_player.py:692` tells a recovered successor that the predecessor `"sealed its handoff"` even when `handoff: null` and `recovery` is set; `docs/operations/campaign-run.md:464` lists obsolete Quit-EOF fields (`kind`, `status`, `reason`) instead of live `TERMINAL_INPUT_FIELDS` (`request_kind`, `action_index`).

| Sealed private study (`.runtime/evidence/<study>/`) | Files | Bytes | Manifest SHA-256 (`data/evidence/<study>.sha256`) |
| --- | ---: | ---: | --- |
| `cdda-reload-1548-r1-0983be7a-s01` | `755` | `143,043,867` | `d8e1aebe27e1ed0190cb061c07059855097b2b1cefbe0121288336f5052cced0` |
| `cdda-reload-1548-r1-0983be7a-s02` | `997` | `188,107,055` | `f57eb7cdc47319e43d309e0f7eefaac074e17be11f7a1f91b2cd73f95a1fcea5` |
| `cdda-reload-1548-r1-0983be7a-campaign` | `54` | `6,027,111` | `b8b37a6c6333323e2d894dba3e70619150c1594fd3fabd9a48e34e5654692cd6` |
| `cdda-reload-1548-r1-0983be7a-adjudication` | `13` | `8,034,420` | `e89a203342a964bf51b2cde40e7d312b23b861e16af7564258ef0f4cf0e0f1e9` |
