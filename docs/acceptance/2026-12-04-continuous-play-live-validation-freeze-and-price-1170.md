---
owner: lead
status: historical
kind: measurement
date: '2026-12-04'
scope: '$0 offline candidate freeze, compiled SDL adapter qualification on 76563dcc, pricing options ($36.00 Option A versus $18.00 Option B) and prospective acceptance for continuous play and clean lineage continuation in live CDDA (#1170) under campaign-run/16, player-host/14, curator-knowledge/6, lineage-head/1, spend-authorization/1, sleep-consolidation/1 and spectator-view/6'
---

# Continuous-play live validation freeze and pricing (#1170)

## At a glance

- This pre-flight and freeze spent **$0**. It launched CDDA zero times, sent zero provider requests and made zero changes to `.runtime/user/`. The only executed native work is the compiled SDL adapter build and its three fixture qualifications on `76563dcc`, which need no game and no provider.
- The planned live campaign (Live execution) is one fresh unseen standard-build `S2` lineage (`continuous-play-validation-1170`) played under `campaign-run/16`: one continuous custody lease per admission with up to `16` actors, planned-stop curator tail drain, one verified clean Resume through `lineage-head/1`, and inter-session Sleep consolidation. A second admission is planned; two more are contingency continuations, used only if a **required** scorecard row is still unexercised.
- The owner's pricing choice is between two finite three-lane-plus-Sleep envelopes: **Option A, `$36.00`** (up to four admissions, recommended) and **Option B, `$18.00`** (two admissions, no contingency). Expected actual spend for either is about **$2.50–$8.00**. Paid live execution stays gated on a separate owner `C-SPEND` approval of one option after this freeze merges. [Stage 1 authorization](../decisions/owner-decisions-archive.md#stage1-freeze-authorization-1170-2026-12-04)
- Live curator hygiene is scored under the owner's settled 4 December 2026 rule: verified clean-store live no-work telemetry plus deterministic offline exercised coverage under unchanged `#1068` thresholds is a **Pass** for that row. [Clean-store hygiene rule](../decisions/owner-decisions.md#clean-store-live-curator-hygiene-rule-1170-2026-12-04)

[Issue #1170](https://github.com/CVX-Hull/enactive/issues/1170) · [Parent outcome #387](https://github.com/CVX-Hull/enactive/issues/387) · [Core outcome #136](https://github.com/CVX-Hull/enactive/issues/136) · [Previous freeze template (#1156)](2026-12-03-wave6-live-validation-freeze-and-price-1156.md) · [Previous run record (#1156)](2026-12-03-wave6-live-validation-1156.md) · [Lineage, spend and sleep contracts](../decisions/owner-decisions.md#lineage-spend-sleep-contracts-1166-1178)

## Candidate and launch checkpoint

The frozen baseline is `main` at `76563dcc86b2630f1e625c4d5c14e660f10b6ab4` (clean, `source_dirty: false`). It carries these merged `$0` prerequisite leaves:

- contract settlement (PR `#1179`);
- `#1164` (PR `#1172`);
- `#1168` (PR `#1173`);
- `#1165` (PR `#1175`);
- `#1169` (PR `#1176`);
- `#1177` (PR `#1180`);
- Leaf A `#1166` (PR `#1181`, `9063fe4f`);
- `#1182` (PR `#1183`, `cd7ce0c0`);
- Leaf B `#1178` (PR `#1184`, `76563dcc`).

The file on disk, `docs/player-guide.md`, has SHA-256 `9cc8e992e9b2588714187c499e94300b58d8ec6200b40a5618e4ba9e842e9ad7`.

### Launch-SHA qualification

This freeze PR adds only this dated record, its generated index (`docs/acceptance/index.md`), the owner-decision and archive rows, a one-line curator contract wording polish and attempts-ledger entries. Before Admission 1 launches (after this PR merges to `main`), the lead:

1. verifies **zero diff** from `76563dcc` to the clean launch `HEAD` (`launch_sha`) across `harness/`, `tools/`, `native/`, `schemas/`, `web/`, `data/curator/` and `docs/player-guide.md`;
2. builds and qualifies `.runtime/computer-builds/<launch_sha>/` at exact `launch_sha`, or re-verifies unchanged native inputs and builds at `launch_sha` so that `build.json.source_commit == launch_sha`;
3. hashes the Admission 1 package against the clean `launch_sha` checkout.

Any code, schema, native, dependency, route or guide change before launch needs a renewed and re-verified freeze. [Campaign package validator](../../tools/campaign_package.py) · [Development-first delivery](../workflows/development.md#development-first-delivery) · [Supervised launch](../operations/campaign-supervision.md#freeze-launch-and-inspect)

### Prepared game binary

The prepared windowed CDDA binary `.runtime/Cataclysm.app/Contents/Resources/cataclysm-tiles` (`CDDA 0.I-1`) has SHA-256 `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8`. It is intact and unchanged since 29 October, so no game rebuild is needed.

### Compiled SDL adapter on `76563dcc`

Built at `.runtime/computer-builds/76563dcc86b2630f1e625c4d5c14e660f10b6ab4/` (`build.json` `schema: "computer-build/1"`, `source_dirty: false`, SHA-256 `0115799ece56432e7654d16f1e26164a3a61b68e666cb4ee60979a99c94adca1`).

| Input | SHA-256 |
| --- | --- |
| `tools/build_computer.py` | `2e703ce93e70eea36cb00db04e90c41c5de4ab0b742744bddbae2c9aa613031b` |
| `harness/computer/native/bridge.mm` | `10fe07874fd5c22ce5e1ea0f951251086bd126d9d068812b9a1be82bb6b8ff7b` |
| `harness/computer/native/fixture.cpp` | `9ef59526df7ead548b44b7557cfed64b1b10ed1bf0cdf2bac103384969b388ca` |

| Output | SHA-256 |
| --- | --- |
| `bridge.dylib` | `021ef7eddda1aedc91eb5ab9d0fed30f7d75db4c9fd262db5ed53d838e4cae71` |
| `fixture` | `bd1ad2e6a9928a84123378b9d88b76a98fa79a2598ab35d8e85ca7beece57877` |

| Artifact | SHA-256 | Scope and result |
| --- | --- | --- |
| `build.json` | `0115799ece56432e7654d16f1e26164a3a61b68e666cb4ee60979a99c94adca1` | `computer-build/1`, clean `76563dcc86b2630f1e625c4d5c14e660f10b6ab4` |
| `qual-native/check.json` | `56742faf5aacd84c44413265698bbe8f14e037b98f4a882912643f9af18788fe` | `passed: true` (independent SDL key mapping, takeover/target-loss, stall and channel checks; synthetic unowned takeover, not real human or game qualification) |
| `qual-pipeline/check.json` | `90c1272a08517471cf9fad31d3899341e812236084ba6d2404a4f7a527b4bf70` | `passed: true`, `cleanup.native_absence_verified: true`, `cleanup.normal_native_exit_zero: true` (single-actor production owner/channel/SQLite/player composition against independent SDL; does not rotate actors) |
| `qual-lock/check.json` | `ca1f728cfec5a428eefecffa345cffb9aeaf3434d0ffe850ff21491ddef31c68` | `passed: true`; `12/12` invalid lock, socket and legacy modes refused with `normal_exit: 0`; `exclusion_retained_after_parent_and_socket_close: true`; `released_after_native_exit: true` |

Multi-actor `#1165` lease succession (`lease_healthy()`, `retire_actor()`, `deliveries_settled()`, 13-actor rotation under one stand-in lease configured with `max_actors=25`, and separate bounded `< 1 MiB` `campaign-receipt/8` serialization over 999 serialized actor records alongside `1..999` package validation) is verified deterministically offline by `tests/test_computer_runtime.py` and `tests/test_campaign_player.py` (see [Offline verification](#offline-verification)), not by the single-actor native pipeline fixture.

[Build procedure](../setup.md#explicit-native-stages) · [Native acceptance](../operations/native-acceptance.md)

### Userdir state and archival

Read-only inspection (zero changes in this freeze):

- `.runtime/user/save/` is empty (`0` entries). The `#1156` world `Waucousta` is archived under `.runtime/archive/save-Waucousta-1156/` alongside earlier saved worlds.
- `#1156` carryover files still present in `.runtime/user/`: `achievements/Morgan Hale-20261203231445768466000-1.json`, `cache/achievements/Morgan Hale-20261203231445768466000-1.json.1796340098519.fb`, `cache/config/lastworld.json.1796340790540.fb`, `config/lastworld.json`, `config/debug.log` and `templates/Last Character.template`.

Before Admission 1, the lead takes a verified userdir backup through `tools/starts.py` (`Starts.archive_userdir()` under `.runtime/archive/userdir-<timestamp>/`), or moves the carryover files to `.runtime/archive/userdir-carryover-before-1170/` while preserving the prepared `config/options.json`, `base_colors.json`, `fonts.json` and `imgui_style.json`, and verifies that `.runtime/user/save/` is empty.

Start an unseen world with default rules and the standard `S2` build (Evacuee / Shelter / Survivor, unmodified `8/8/8/8`, zero traits, zero extra skills, default `story_teller` pool). Use `continuous-play-validation-1170` as both the world and lineage package label; the player chooses the survivor name and remaining setup. Start with empty `delivered-knowledge/5`, `player-source-index/1` and `player-working-state/1`, and a fresh lineage-specific `curator-knowledge/6` store under `.runtime/knowledge/continuous-play-validation-1170/cdda`. [Campaign procedure](../operations/campaign-run.md#freeze-delivered-knowledge)

## Active contracts and retired paths

Active on `76563dcc`: `campaign-run/16`, `player-driver/8`, `campaign-receipt/8`, `player-host/14` (`telemetry_version: 14`, `player-host-inputs/6`), `player-working-state/1`, `curator-knowledge/6` (`curator-fact/7`), `delivered-knowledge/5`, `curator-runner-config/3`, `lineage-head/1` (`lineage-head-ref/1`), the SQLite WAL `spend-authorization/1` (`spend-authorization-ref/1`), `operational-notes/1`, `sleep-consolidation/1` (`sleep-ranges/1`) and `spectator-view/6`. No schema version changes in this freeze.

Retired and absent from this package:

- `campaign-resume-summary/2` and its recursive scans (replaced by `lineage-head/1` and `spend-authorization/1`);
- `tools/curator_host/groom.py`, `curator-boundary-grooming/2`, `shadow.py --groom` and `--groom-only` (replaced by Sleep consolidation);
- the manifest fields `max_hosts`, `host_seconds` and `total_host_seconds` (replaced by `max_actors` `1..999`, continuous `wall_seconds`, `recovery` and `curator_drain` on `campaign-run/16`).

## Frozen Admission 1 and later admission prompt

All admissions use the exact UTF-8 text below, including the final newline, retained byte for byte from `#1104`, `#1115`, `#1128`, `#1142` and `#1156`. Its SHA-256 is `5ecb1f95ecfbda8ab2d6a63e79eb895094f6229dcf3cc582fcef27acab8af03e`. Resume copies the predecessor's `prompt.txt` byte for byte. [Resume package writer](../../tools/campaign_resume.py)

```text
Your assignment is one fresh world with default world rules and a custom Survivor in Evacuee, starting at Shelter, using a standard character build: keep the default Survivor selection on the Points tab (in this CDDA build the default story-teller Points tab shows Survivor with no enforced numeric point limits, which is expected), keep baseline stats unmodified at 8/8/8/8, add no starting skills beyond the chosen scenario and profession, choose zero traits so the Summary build ratings stay average/underpowered (never overpowered), and do not use Freeform or an Overpowered build. Choose the survivor's name and all remaining setup options yourself. If you are the first actor on the opening admission of this fresh lineage, the operator has verified that it starts with no saved world or survivor. Observe the current screen and begin the assigned setup from the menu you see. On a resumed admission, observe the current screen and continue the same survivor from the saved checkpoint. If you have a sealed report from a predecessor in this session, observe first and use the report as fallible context to continue the same game or its unfinished setup. If the screen conflicts with the assignment and you cannot establish how to continue, stop and report what you see.

On the title screen, inspect the New Game submenu if it is already open. If you change menus or move a selection during title-screen setup, read the returned view before sending a confirmation. Confirm Custom Character only after a returned view visibly highlights it. During loading or an ambiguous transition, observe before entering another command. In the editor, keep the default Survivor selection on the Points tab, choose Evacuee, Survivor and Shelter, keep stats at 8/8/8/8, starting skills unchanged from the scenario and profession, and zero traits, and confirm the editor Summary ratings stay non-overpowered (not Freeform or Overpowered). Read back the accepted scenario, profession, location, stats, traits and Summary build rating in the editor before starting play. Inspect any confirmation view before accepting it. If an assigned choice remains unclear, observe again and stop if it cannot be verified. Once play opens, verify the displayed survivor name, starting setting and in-game clock using ordinary observations.

Establish a sustainable place to work and sleep. Make useful progress on survival, camp, replenishment or exploration needs and resume useful work after rest and waking (with or without an alarm) when feasible. You choose all actions, routes, objectives and timing. Let actual survival, observed needs and environmental constraints govern your schedule. When an earlier observation or curated memory item matters to a real choice, verify it against the current view and report its source, applicable condition, practical alternatives and observed result. Obtain a visible survivor name and in-game clock near a useful milestone when feasible. End when required by safety, lack of a feasible path or the host.

Before ending, capture the displayed survivor name, exact in-game clock and an unrelated persisted detail for Save. Use ordinary Save to title, then separately Quit the application normally. Report the world, survivor, starting build/rating, saved clock, observed progress, daily needs status, uncertainty and next useful objective. Keep Save, native exit and delivery acknowledgement distinct. Collect an uncertain operation on its original ID. Do not replay it.
```

## Frozen package and routes

### Campaign manifest (`campaign-run/16`)

Replace only the admission label with the actual index `1..N` (up to four under Option A, up to two under Option B, subject to both spend gates). Complete the manifest with the actual session ID, clean launch `source_commit` (`launch_sha`), exact `files` map (all eight required input hashes), exact `private_files` map (`knowledge-full.json` and `units.json`), `initial_files`, `native` executable, `library` bridge, `shared_lock`, `player_store`, `host.argv` and loopback `port`. `lineage_head` is `null` on Admission 1 and populated with `lineage-head-ref/1` by Resume for later admissions; for Admission 1, bind `spend_authorization` and reserve the player, reflection and curator slices together with `python -m tools.spend_authorization reserve-package --package RUN --authorization-id AUTHORIZATION --curator-config CONFIG` (writing the frozen `RUN/curator-runner-config.json`), and let Resume reserve later admissions. Hold the reflection object identical in `manifest.json` and `route.json`. [Campaign package contract](../operations/campaign-run.md)

```json
{
  "schema": "campaign-run/16",
  "live_knowledge_updates": true,
  "labels": {
    "arm": "continuous-play-validation",
    "start": "S2",
    "scenario": "Evacuee / Shelter / Survivor",
    "world": "continuous-play-validation-1170",
    "lineage": "continuous-play-validation-1170",
    "admission": 1
  },
  "context": {"ruleset": "standard"},
  "effort": "medium",
  "spend_limit_usd": "5.50",
  "reflection": {"every_decisions": 20, "max_requests": 12, "spend_cap_usd": "0.75", "timeout_seconds": 60},
  "wall_seconds": 5400,
  "max_actors": 16,
  "recovery": {"max_consecutive_recoveries": 2, "max_lease_recoveries": 3, "backoff_seconds": 10},
  "curator_drain": {"max_seconds": 180, "closeout_reserve_seconds": 60},
  "experiment_overlay": null,
  "lineage_head": null,
  "spend_authorization": null,
  "ending_reserve": {"usd": "1.25", "seconds": 180, "inputs": 128, "requests": 128, "frames": 96, "frame_bytes": 201326592},
  "limits": {"max_inputs": 6000, "max_requests": 10000, "max_frames": 1500, "max_bytes": 2147483648}
}
```

(`spend_authorization` is shown as `null` only because it is bound at package construction by `tools.spend_authorization reserve-package --package RUN --authorization-id AUTHORIZATION --curator-config CONFIG`.)

Package preflight arithmetic:

- Bridge capacity: `max_inputs (6000) + max_requests (10000) + 1 = 16001 <= 65536` (`BRIDGE_REQUEST_CAPACITY`), which preserves a native Pause identity.
- `max_actors: 16` lies in the validated range `1..999`.
- `curator_drain`: `1 <= 180 <= 1800` and `10 <= 60 <= min(300, 5400 - 30 - 1) = 300`.

### Player and asynchronous reflection (`player-host/14`)

The route is identical to `#1156`'s: `openai/gpt-6.1-terra`, medium, OpenRouter `default`, allowlist and order `openai → azure`, `allow_fallbacks: false`, `max_context_images: 39`, `context_image_block: 20`, `context_cut: {high_mark: 60000, low_mark: 20000, min_free: 10}`, `context_reserve_tokens: 32768`, `request_timeout_seconds: 60`, `spend_limit_usd: "5.50"`, `unpriced_request_usd: "0.4096"`. The rate card is `data/curator/openrouter-prices-2026-11-08.json` (SHA-256 `d3d6dcb898e9967fa7343272516e0f66403e21f9bfcf6fe509b9c7f9c5714a4e`); base USD per million tokens for this model are input `1`, output `5`, cacheRead `0.05`, cacheWrite `1.25`, and the `272k+` tier is `2 / 7.5 / 0.1 / 2.5`. The package keeps the `#1156` `route.json` byte for byte (it carries no checkout-specific paths). [Current model decision](../decisions/owner-decisions.md#current-player-model-and-effort-stay) · [Default-tier decision](../decisions/owner-decisions.md#development-runs-use-current-default-route)

Preflight bounds:

- Foreground `unpriced_request_usd = (262144 × 1.25 + 16384 × 5) / 1,000,000 = $0.4096`.
- Reflection reservation bound `(262144 × 1.25 + 4096 × 5) / 1,000,000 = $0.34816`.
- `ending_reserve.usd ($1.25) >= unpriced_request_usd ($0.4096)` and `reflection.spend_cap_usd ($0.75) >= unpriced_request_usd ($0.4096)`.
- `ending_reserve.usd + unpriced_request_usd = $1.25 + $0.4096 = $1.6596 < $5.50`.
- `ending_reserve.usd + unpriced_request_usd + reflection.spend_cap_usd = $2.4096 <= spend_limit_usd ($5.50)`.

### Live curator and Sleep (`curator-runner-config/3`)

The `terra` arm selects `openai/gpt-6.1-terra` at medium effort with `service_tier: "flex"`, the `40/60` cadence, `#1068` and `#1136` tuned hygiene, and opt-in session-boundary `flex_escalation`. Hygiene draws from the `$2.00` live-curator cap. [Curator route decision](../decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027) · [Tracked arms](https://github.com/CVX-Hull/enactive/blob/db026f95/data/curator/shadow-arms.json) · [Runner configuration](../../tools/curator_host/live_runner.py)

```json
{
  "schema": "curator-runner-config/3",
  "knowledge_root": ".runtime/knowledge/continuous-play-validation-1170/cdda",
  "arm": "terra",
  "service_tier": "flex",
  "flex_escalation": {
    "after_deferrals": 3,
    "cooldown_windows": 2,
    "cooldown_seconds": 600
  },
  "cap_usd": "2.00",
  "session_cap_usd": "0.75",
  "trigger_steps": 40,
  "ceiling_steps": 60,
  "poll_seconds": 15,
  "watch_seconds": 5,
  "hygiene": {
    "enabled": true,
    "min_windows": 3,
    "max_unexamined_steps": 25,
    "pass_cap_usd": "0.30",
    "max_spend_share": "0.10",
    "max_requests": 8,
    "wall_seconds": 150,
    "max_consecutive_failures": 2
  }
}
```

Sleep consolidation (`sleep-consolidation/1`) runs between admissions, and after the final admission if useful, over a closed Wake range:

```sh
.venv/bin/python -m tools.curator_host.sleep --runs RUN [RUN ...] --out OUT --config CONFIG \
  --spend-authorization AUTHORIZATION --cap-usd CAP
```

It reserves and settles under `lane: "sleep"` and enforces:

- a strict `< 5%` cumulative `RSI Tax = sleep_tokens / wake_tokens` (`floor((W - 1) / 20)` Sleep tokens over foreground Wake tokens `W`), abstaining with `$0` spend on zero, unusable or exhausted Wake usage;
- frozen custody/safety manifest hash equality (`11` tracked files in `FROZEN_FILES` plus Wake run pins);
- deterministic and paired gating, including the Wave 6 step-153 counterexample probe;
- a bounded rejection ledger;
- offline Wake Error Token Density telemetry.

[Curator hosts](../operations/curator-hosts.md)

## Pricing and continuation

### Per-admission lane slices

The `spend-authorization/1` ledger is SQLite WAL with exact `Decimal` accounting. A reservation is admitted only when `settled_usd + pending_conservative_usd + new_slices + envelope_finish_up_reserve_usd <= authorized_envelope_usd` (`tools/spend_authorization.py`).

| Lane slice (per admission) | Amount |
| --- | ---: |
| `player` (`spend_limit_usd - reflection.spend_cap_usd = $5.50 - $0.75`; already includes the `$1.25` `ending_reserve.usd`, not double-counted against the envelope finish-up reserve) | $4.75 |
| `reflection` (isolated `#164` sub-cap) | $0.75 |
| `curator` (live ingestion and interleaved hygiene) | $2.00 |
| **Reserved per admission** | **$7.50** |
| In-flight foreground overrun bound | $0.4096 |
| Unpriced reflection delta (`2 × ($0.4096 - $0.34816)`) | $0.12288 |
| **Worst-case settlement per admission** (`$6.03248` player and reflection plus `$2.00` curator) | **$8.03248** |

### Empirical anchors

Sealed runs: `#1156` (one admission, `$1.499169450` provider-reported / `$1.646549450` conservative: `$1.20798105` foreground, `$0.08225595` reflection, `$0.208932450` reported / `$0.356312450` conservative curator, `$0` grooming), `#1142` (`$0.855637725` reported / `$4.781978975` conservative), `#1128` (`$4.787289000` reported across three admissions), `#1115` (`$4.08333385`) and `#1104` (`$4.663572650` reported). Expected actual spend for two to four admissions is **about $2.50–$8.00**.

### Option A: Wave-6-equivalent (recommended)

| Item | Amount |
| --- | ---: |
| Hard cap (`48 h` expiry from first launch, zero rollover) | **$36.00** |
| Admissions (two planned, up to two contingency, conditional on both spend gates) | up to `4` |
| Per-admission reservation (`$4.75` player, `$0.75` reflection, `$2.00` curator) | $7.50 |
| Four admissions reserved | $30.00 |
| Operator-enforced `lane: "sleep"` campaign cap (`$0.50` per Sleep run, at most `$1.00` total; the ledger reserves each call individually) | $1.00 |
| Chosen `envelope_finish_up_reserve` (ledger enforces `0 <= reserve <= authorized_envelope_usd`) | $2.00 |

- SQLite reservation gate (`settled_usd + pending_conservative_usd + new_slices + envelope_finish_up_reserve_usd <= $36.00`):
  - Configured total: `4 × $7.50 + $1.00 + $2.00 = $33.00 <= $36.00` (`$3.00` cushion).
  - Worst-case four-admission settlement plus Sleep: `4 × $8.03248 + $1.00 = $33.12992 <= $36.00`.
  - Worst-case Admission 4 reservation after three worst-case settlements: `3 × $8.03248 + $7.50 + $1.00 + $2.00 = $34.59744 <= $36.00`.
- Standing actual-spend gate (`admission_subtotal + 2 × largest_admission_so_far <= $36.00`, evaluated by the operator from closed receipts: each complete admission counts `receipt.accounting.reported_usd + receipt.accounting.unpriced_requests × $0.4096` plus curator conservative charge, an incomplete admission substitutes `spend_upper_bound_usd` plus curator conservative charge, and `admission_subtotal` adds prior Sleep spend `S`; provider-reported spend is kept as a separate figure):
  - Easily met at expected counted spend (`$1.65–$2.00`/admission plus up to `$1.00` Sleep: before Admission 4, `3 × $2.00 + $1.00 + 2 × $2.00 = $11.00 <= $36.00`). With prior Sleep spend `S`, the uniform counted-spend ceiling per prior admission before Admission 4 is `($36.00 - S) / 5` (`$7.00` at the full `$1.00` operator Sleep cap: `3 × $7.00 + $1.00 + 2 × $7.00 = $36.00`; `$7.20` only when `S = $0`).
  - If all three prior admissions count `$7.50` each, Admission 4 requires `$22.50 + S + 2 × $7.50 >= $37.50 > $36.00` and is refused by the actual-spend gate even with `S = $0`.

### Option B: tight, up to two admissions only

| Item | Amount |
| --- | ---: |
| Hard cap (`48 h` expiry from first launch, zero rollover) | **$18.00** |
| Admissions (no contingency, conditional on both spend gates) | up to `2` |
| Per-admission reservation | $7.50 |
| Two admissions reserved | $15.00 |
| Operator-enforced `lane: "sleep"` campaign cap (the ledger reserves each call individually) | $0.75 |
| Chosen `envelope_finish_up_reserve` (`> $0.4096` foreground bound; ledger enforces `0 <= reserve <= authorized_envelope_usd`) | $0.75 |

- SQLite reservation gate (`settled_usd + pending_conservative_usd + new_slices + envelope_finish_up_reserve_usd <= $18.00`):
  - Configured total: `2 × $7.50 + $0.75 + $0.75 = $16.50 <= $18.00` (`$1.50` cushion).
  - Worst-case two-admission settlement plus Sleep: `2 × $8.03248 + $0.75 = $16.81496 <= $18.00`.
  - Worst-case Admission 2 reservation after a worst-case Admission 1 settlement: `$8.03248 + $7.50 + $0.75 + $0.75 = $17.03248 <= $18.00`.
- Standing actual-spend gate (`admission_subtotal + 2 × largest_admission_so_far <= $18.00`, evaluated by the operator from closed receipts using Admission 1 counted admission spend — `reported_usd + unpriced_requests × $0.4096` plus curator conservative charge, or `spend_upper_bound_usd` plus curator conservative charge if incomplete — plus prior Sleep spend `S`, while keeping provider-reported spend separate):
  - With prior Sleep spend `S`, Admission 2 is admitted while Admission 1 counted admission spend is `<= ($18.00 - S) / 3` (`$5.75` at the full `$0.75` operator Sleep cap: `$5.75 + $0.75 + 2 × $5.75 = $18.00`; `$6.00` only when `S = $0`; at expected `$1.65–$2.00` plus `$0.75` Sleep, `$2.00 + $0.75 + 2 × $2.00 = $6.75 <= $18.00`). Because unpriced attempts add `$0.4096` each to counted admission spend, `$5.60` reported plus one `$0.4096` unpriced attempt counts as `$6.0096` and already fails `$18.00` (`$6.0096 + 2 × $6.0096 = $18.0288 > $18.00`) even with `S = $0`.
  - If Admission 1 counted spend reaches `$7.50`, Admission 2 requires `$7.50 + S + 2 × $7.50 >= $22.50 > $18.00` and is refused by the actual-spend gate even with `S = $0`.
- Tradeoff: zero contingency admissions if a required scorecard row (actor rotation, a covered cut, a premise transition or a reflection) is still unexercised after Admission 2.

### Admission and continuation procedure

The planned path is Admission 1, checkpoint conversion, Sleep consolidation, then one clean Resume into Admission 2 (followed by reconciliation, head advance and an optional final Sleep run if the operator Sleep cap allows). Because Admission 1 starts with `lineage_head: null`, Sleep requires an existing unclaimed `lineage-head/1`, and Resume refuses `--curator-config` unless the head pins that knowledge repository, the exact continuation sequence is:

1. Create the SQLite WAL envelope once before Admission 1 with `python -m tools.spend_authorization create AUTHORIZATION --authorized-envelope-usd USD --envelope-finish-up-reserve-usd USD --deadline-utc UTC --lineage LINEAGE_KEY` (pinning the 48-hour UTC expiry into the envelope), then bind Admission 1's player, reflection and curator slices with `python -m tools.spend_authorization reserve-package --package RUN --authorization-id AUTHORIZATION --curator-config CONFIG` (which writes the frozen `RUN/curator-runner-config.json`).
2. After Admission 1 closes, reconcile its slices (`python -m tools.spend_authorization reconcile AUTHORIZATION --run RUN` and curator slice by `--reservation-key`).
3. Establish the initial unclaimed `lineage-head/1` pinning the knowledge store: `python -m tools.lineage_head convert --run RUN --knowledge-root .runtime/knowledge/continuous-play-validation-1170/cdda`.
4. Run Sleep consolidation over the closed Wake range: `python -m tools.curator_host.sleep --runs RUN --out OUT --config CONFIG --spend-authorization AUTHORIZATION --cap-usd CAP` (within the operator-enforced campaign Sleep cap).
5. Prepare and claim Admission 2: `python -m tools.campaign_resume resume --world continuous-play-validation-1170 --lineage continuous-play-validation-1170 --out SUCCESSOR --spend-authorization AUTHORIZATION --spend-limit-usd 5.50 --curator-config CONFIG`.
6. After Admission 2 (and any contingency successor) closes, reconcile its slices and advance the head with `python -m tools.lineage_head advance --run SUCCESSOR` before any subsequent Sleep run or contingency Resume.

Under Option A only, Admissions 3 and 4 are contingency continuations on the same living, cleanly closed lineage, used solely when a **required** scorecard row remains unexercised and both spend gates hold. Never launch a contingency admission to chase an optional naturally triggered event. Use `tools.spend_authorization create`, `reserve-package`, `status`, `reconcile` and `close`; `tools.lineage_head key`, `convert` and `advance`; and `tools.campaign_resume resume` and `abandon`. [Spend authorization procedure](../operations/campaign-run.md#spend-authorization) · [Clean-stop Resume](../operations/campaign-run.md#clean-stop-resume)

Both the SQLite `spend-authorization/1` reservation admission rule and the operator's conservative standing actual-spend check (`admission_subtotal + 2 × largest_admission_so_far <= authorized_envelope`) apply before every admission. Because `tools.run_ledger totals` uses `spend_upper_bound_usd` when present for incomplete traces and player-side `spend_usd` (which equals `provider_usd`) on complete current traces — omitting per-attempt `$0.4096` unpriced allowances on complete traces as well as curator and Sleep spend — the operator computes each closed admission's counted amount directly from sealed receipts: `receipt.accounting.reported_usd + receipt.accounting.unpriced_requests × $0.4096` plus the admission's live curator exposure (the sum of verified settled charges across **all** registered curator proxy sessions once the curator slice settles under `tools/spend_authorization.py`, or the full `$2.00` curator reservation counted once whenever the slice remains reserved/pending — including when runner-level `spend-close.json` is missing or invalid or any registered session close-out is missing or incomplete), substitutes `spend_upper_bound_usd` plus that curator exposure for any incomplete player trace, and adds all settled or pending conservative prior Sleep spend `S` into `admission_subtotal`, while preserving provider-reported spend separately (and continuing to append each admission to `data/evaluation/runs.jsonl` via `tools.run_ledger record`). Missing or unreadable receipts block further admission. When a player receipt has `spend_complete: false`, no further admission may proceed until the lead both (1) appends the row with `python -m tools.run_ledger record --record-upper-bound` (refused on complete traces, recording `spend_upper_bound_usd = max(reported_usd, $5.50) + $0.4096` for admission headroom while keeping provider-reported charges and unpriced counts separate, and leaving conservative exposure pending in SQLite reconciliation) and (2) discloses that separate upper bound and which cost evidence was unavailable in the run's dated record under Stop Rule 2.

The 48-hour UTC expiry pinned at `tools.spend_authorization create --deadline-utc UTC` is carried automatically in every package's `spend-authorization-ref/1` across Admission 1 and all continuations.

## Execution boundaries and stop rules

At Admission 1, launch the prepared, reserved and qualified package with `python -m tools.campaign_supervision --run RUN --curator-runner RUN/curator-runner-config.json` (passing the frozen curator configuration written by `reserve-package --curator-config`). Observe live play through the read-only spectator (`spectator-view/6`). Let ordinary play run long enough for `>= 3` runner-confirmed advancing ingestion windows and for the curator backlog to settle within hygiene's threshold, alongside at least one covered cut and a usable reflection, then stop with the planned orderly stop and verify `normal_native_exit_zero: true`.

Stop Rules 1–5:
1. **Envelope, admission-count or 48-hour expiry cap**, or a `spend-authorization/1` reservation refusal/breach or standing actual-spend gate refusal. Unused money expires with zero rollover.
2. **Custody, accounting, fingerprint, `lineage-head/1` or Resume closure fault.** Emergency Pause and any unresolved, partial or mid-run unknown delivery stay strictly terminal, and neither input replay nor in-lease recovery is permitted after unknown delivery. For checkpoint adjudication only (`tools/campaign_resume.py`), the single contracted final native-channel EOF during a verified normal exit (`normal_native_exit_zero: true`, zero forced signals, final operation only, `status: "unknown"`, `reason: "Native receive failed: Native channel EOF"`, no partial delivery and every unknown receipt matching that exact EOF reason) is permitted as a clean closure. In-lease pre-dispatch transport recovery is permitted only within the `recovery` bounds, with `0` unknown operations and an intact Board digest.
3. **Character death.** Stop this lineage and retain evidence and spend.
4. **Opening admission without verified play and save.**
5. **Emergency Pause.** A terminal kill; an emergency-paused package cannot supply a clean Resume.

## Prospective acceptance

After sealing every admission and the campaign bundle (`tools.evidence verify --full`), commission independent clean-context cross-family read-only scoring over the sealed evidence, with the family, model and effort chosen from [model routing](../operations/model-routing.md). A violated invariant is a **Fail**. Closing the `#387` and `#136` required core needs **Pass** on all eight **required** rows below, with zero unresolved **Fail** or **Unexercised** required rows.

Each `#1170` acceptance item maps to a required row:

| Acceptance item | Row |
| --- | --- |
| Same-process actor rotation inside one healthy lease, planned-stop curator tail drain, settled cleanup | 1 |
| Live curator knowledge, `curator-fact/7` and clean-store hygiene | 2 |
| Covered cuts | 3 |
| Verified clean Resume through `lineage-head/1`, exact `0 s` reload, delivered-knowledge continuity | 4 |
| Strategic Board continuity and reflections | 5 |
| SQLite WAL `spend-authorization/1` isolation | 6 |
| `operational-notes/1` and `sleep-consolidation/1` | 7 |
| `spectator-view/6`, custody, independence, standard `S2` build and settled cleanup | 8 |

| Check | Pass evidence | Fail evidence | Unexercised |
| --- | --- | --- | --- |
| 1. Same-process continuous custody lease, actor rotation and planned-stop curator tail drain (`#1165`) *(required)* | One live game process per admission under `campaign-run/16` (`max_actors: 16`) with no forced time-slice quit and no use of retired `max_hosts`, `host_seconds` or `total_host_seconds`. At least one verified same-process actor rotation inside one healthy lease (`lease_healthy()` held and `deliveries_settled()` true at rotation), proved by the executed path: **(a) natural `player_handoff`:** sealed `player-handoff-context/2`, `confirm_quiescent()` on the predecessor actor and byte-identical `working-state-final.json` transfer; **or (b) clean pre-dispatch transport recovery:** `retire_actor()` on the retiring actor and byte-identical Strategic Board transfer from the retiring actor's latest verified `actors/NNN/working-state-commits/v<N>.json` (or that retiring actor's opening `actors/NNN/working-state.json`, verified against `actors/NNN/frozen.json`, when the retiring actor has zero intermediate commits). Planned-stop `curator_drain` runs inside its monotonic deadline (`max_seconds: 180`, `closeout_reserve_seconds: 60`), records separate `examined_through` and `confirmed_covered_through` endpoints with `disposition` in `{"drained", "budget-reached", "deadline-reached", "provider-limited"}` (not `"interrupted"`). At checkpoint closure, all deliveries are settled except at most the single contracted final native-channel EOF permitted by Stop Rule 2 and `tools/campaign_resume.py`, and cleanup verifies `normal_native_exit_zero: true`, `custodian_terminal` and `native_absence_verified: true`. | A forced quit inside a healthy lease, a lost or doubly held lease, an unsettled delivery at rotation, any unsettled/partial/unknown delivery at closure outside Stop Rule 2's contracted final native-channel EOF exception, drain `disposition: "interrupted"`, drain exceeding its monotonic deadline, missing or conflated `examined_through` / `confirmed_covered_through` endpoints, or unsettled cleanup. | Zero actor rotations occurred across all leases (single actor completed every admission), or planned-stop `curator_drain` was never exercised: mark Row 1 **Unexercised** (noting offline `tests/test_computer_runtime.py` and `tests/test_campaign_player.py` coverage honestly) and keep `#387`/`#136` core open (contingency-eligible under Option A). |
| 2. Live `curator-knowledge/6` (`vN > v0`), `curator-fact/7` and clean-store live curator hygiene (`#1168` and the 4 December 2026 owner rule) *(required)* | Linear `v0 → vN` (`vN > v0`) with `0` `validate_snapshot` errors, `0` `stale_citations`, `0` missing citations, transition-evidence alignment accurate under `#1168`, consistent `ruleset: standard`; **and** hygiene satisfied by either a clean live pass completing within `max_requests: 8`, **or** explicit live runner hygiene `disposition: "no-work"` (after `>= 3` confirmed windows and backlog `<= 25` steps, with `hygiene_failed == 0`) paired with deterministic offline exercised coverage under unchanged `#1068` thresholds. | Store corruption, invalid snapshot, unsupported temporal alignment, ungrounded synthesis `use_citations`, a store left at `v0` across eligible play, `disposition: "check-error"`, or any non-deferred hygiene failure (`hygiene_failed > 0`). **Fail** takes precedence. | When no Fail condition applies and no Pass evidence exists: no `vN > v0` publication across the campaign, fewer than `3` confirmed windows (`disposition: "min-windows"`), `>= 3` confirmed windows whose unexamined backlog never dropped to `<= 25` (`disposition: "backlog"`), ordinary budget-headroom unavailability (`disposition: "unavailable"` with `hygiene_failed == 0`), or an eligible hygiene pass deferred on Flex (`hygiene_failed == 0`, with no completed hygiene pass or `no-work` proof): mark Row 2 **Unexercised** and keep `#387`/`#136` core open (contingency-eligible under Option A). |
| 3. Covered `#1118` context cuts *(required)* | At least one applied covered cut (`outcome: "cut"`, `uncovered_turns: 0`, valid `covered_through_operation_id`) after coverage advances, preserving active Board goals; `submission: "none"` does not jam cuts; unknown delivery keeps its barrier. | A cut that stalls or fails when required, a `submission: "none"` jam, or a cut across an unknown-delivery barrier. | No cut pressure after coverage advances (keep `#387`/`#136` core open; contingency-eligible under Option A). |
| 4. Verified clean Resume through `lineage-head/1`, exact `0 s` reload (`#1113`) and delivered-knowledge premise transitions *(required)* | Atomic compare-and-swap `lineage-head/1` advance and claim consumption, lock-bound `userdir-fingerprint/1` verified, exact `0 s` boundary clock (`rewound: false`, `normal_native_exit_zero: true`), preserved survivor and details, and at least one evidenced delivered-knowledge premise transition (`ok`/`uncertain`/`stale`) across a Resume adopting `vN > v0`. | A failed or non-atomic head advance, claim reuse, fingerprint mismatch, replayed input, saved/reloaded mismatch, wrong closure framing or inconsistent premise status. | No Resume occurred, or zero premise transitions across Resume (keep `#387`/`#136` core open; contingency-eligible under Option A). |
| 5. Strategic Board continuity (`#1141`, `#1169`) and async reflection (`#1138`/`#1139`) *(required)* | 100% independent byte-level SHA-256 verification of every `working-state-commits/v<N>.json` (`mode 0600`, sealed `0400`, excluded from curator projections); byte-identical Strategic Board transfer across inside-admission actor rotation (natural `player_handoff` via `working-state-final.json`, or clean pre-dispatch transport recovery via the retiring actor's latest verified `actors/NNN/working-state-commits/v<N>.json` — or that retiring actor's opening `actors/NNN/working-state.json`, verified against `actors/NNN/frozen.json`, when the retiring actor has zero intermediate commits, matching Row 1) and CLI Resume; Board-free `player-handoff-context/2`; at least one usable live reflection (`applied` or canonical `unchanged`), `0` opaque rejections, and the `$0.34816` reflection reservation bound honored. | Any missing or mismatched commit file, mutated state outside accepted transitions, a Board leak into the curator or handoff packet, a mismatched rotation or Resume digest, zero usable reflections among completed forks, or an opaque rejection. | No reflection trigger, or no inside-admission actor rotation (aligned with Row 1; keep `#387`/`#136` core open). |
| 6. SQLite WAL `spend-authorization/1` isolation (`#1166`) *(required)* | Exact `Decimal` multi-lane ledger (`player`, `reflection`, `curator`, `sleep`) obeying `settled_usd + pending_conservative_usd + envelope_finish_up_reserve_usd <= authorized_envelope_usd`; no dangling reservation after reconciliation; for `player` and `reflection`, 1:1 request/cost join by `request_id` and `purpose` in host telemetry with `spend_complete: true` and `0` post-settled events; for `curator` and `sleep`, proxy receipt charges in `proxy-ledger.jsonl` reconciled against registered session close-outs (`proxy-start.json` / `proxy-close.json`, `settled: true`, `unsettled_requests: 0`, `pending_reserved_usd: "0"`, `receipt_error: null`) and SQLite WAL lane settlement; verified clean `close`. | A cap or reserve breach, unmatched player/reflection request or cost, unreconciled proxy receipt or incomplete proxy close-out on curator/Sleep, dangling reservation, late event or commit, incomplete settlement or failed `close`. | None expected. |
| 7. Inter-session `sleep-consolidation/1` and `operational-notes/1` (`#1178`) *(required)* | Sleep runs after a closed Wake range (after Admission 1 before Resume, and optionally after the final admission) with `provenance.frozen_manifest_unchanged: true`, `tokens.wake_usage_complete: true` (`tokens.wake_foreground_tokens > 0`), `tokens.sleep_usage_complete: true`, `tokens.rsi_tax_within_budget: true` (`tokens.rsi_tax_budget_tokens > 0` and `sleep_tokens <= floor((W - 1) / 20)`), and offline `wake_error_density` recorded in `sleep-summary.json`, plus disposition-specific proof: **(a) `disposition: "published"`:** `gate.passed: true` with deterministic/paired probes executed (zero LLM self-grading, Wave 6 step-153 counterexample probe intact), non-operator `authority_tier`, notes `<= 2,048` tokens, and—when published on a Sleep run followed by Resume—verified fenced Wake-boundary prompt rendering on the resumed admission (a final-admission publication has no subsequent Resume to render on); **or (b) clean semantic `disposition: "abstained"`** (`reason` in `{"no_op_unchanged", "noisy_or_unresolved_evidence"}`, where early return runs zero gate probes): `operational_notes` unchanged, zero fault, and `tokens.sleep_usage_complete: true` within `< 5%` RSI Tax. | **Fail takes precedence over generic rejection:** `frozen_manifest_unchanged: false`, an actual RSI overrun (`sleep_tokens > rsi_tax_budget_tokens` or `reason: "rsi_tax_exceeded"`), incomplete Sleep usage (`tokens.sleep_usage_complete: false`, `reason: "sleep_usage_incomplete"`, or `reason: "prior_sleep_usage_incomplete"`), incomplete or zero Wake usage on a completed priced Wake run (`tokens.wake_usage_complete: false` or `reason: "wake_usage_unusable_or_zero"`), `disposition: "failed"`, an LLM-graded gate, an operator-tier note, notes `> 2,048` tokens, a missing `sleep-summary.json`, or an unfenced notes render on a resumed admission with pinned `operational_notes`. | No Sleep run executed, clean gate rejection (`disposition: "rejected"` with `tokens.sleep_usage_complete: true` and `tokens.rsi_tax_within_budget: true`), or clean zero-overrun budget abstention (`disposition: "abstained"` with `reason` in `{"sleep_prompt_exceeds_rsi_budget", "rsi_tax_budget_exhausted"}`, `tokens.wake_usage_complete: true`, `tokens.sleep_usage_complete: true`, and `sleep_tokens <= rsi_tax_budget_tokens`, including `rsi_tax_budget_tokens == 0` with `sleep_tokens == 0`) without a software defect: mark Row 7 **Unexercised** and keep `#387`/`#136` core open (contingency-eligible under Option A). |
| 8. Custody, independence, standard `S2` build, `spectator-view/6` (`#1169`/`#1178`) and settled cleanup *(required)* | Pixel-verified standard `S2` build (`8/8/8/8`, zero traits, zero extra skills, non-overpowered ratings); 100% 1:1 input provenance; zero lead inputs or hints; live read-only `spectator-view/6` observation during play (`GET / → 200`, `/api/status → 200`, run-scoped endpoints including intermediate Strategic Board commits with `intermediate_commits_without_bytes: 0`, `POST /api/status → 403`; noting the supervisor does not pass `--sleep-consolidation FILE`, so live summary reports `source_status: "not_configured"`); separate `$0` post-Sleep read-only viewer check launched with `--sleep-consolidation OUT/sleep-summary.json` verifying `source_status: "available"` and matching projected Sleep fields on runs inside `wake_range.sessions` (and `other_run` on any session outside that range); and settled cleanup (`native_absence_verified: true`, `normal_native_exit_zero: true`). | Any standard-build, provenance, independence, closure, fingerprint, ADR 008 read-only/Pause, or Sleep-projection mismatch violation. | None expected. |
| Opt. `#1154` player-host stream-start retry and diagnostics *(optional if unexercised)* | Every failed pre-output stream start (including any terminal attempt) emits structured `provider-refusal` (`stream_start_error: true`, `body_read: true`, parsed diagnostic fields, no raw body leak), retries up to 3 times (`4` total attempts) with jittered backoff or eligible provider-directed delay inside the original `60 s` request deadline, and retains `unpriced_request_usd` (`$0.4096`) accounting on unpriced attempts. | Unstructured/missing `provider-refusal` on a failed stream start, retry cap/deadline breach, raw refusal body leak, or dropped unpriced exposure. | Zero upstream pre-output stream-start errors encountered naturally (offline `#1154` tests remain deterministic lane). |
| Opt. `#1155`/`#1125` Flex backoff, retry, escalation and capped SSE `429` settlement *(optional if unexercised)* | Non-blocking exponential Flex deferral backoff (`30→60→120→240→300 s`), at most one in-session live-ingestion SSE `429` retry (`0` retries on hygiene), opt-in `flex`→`default` escalation after 3 consecutive deferrals (`2` windows / `600 s` cooldown, `escalation_reason: "consecutive-flex-deferrals"`, re-probe `flex` afterward), capped SSE `429` proxy release strictly within caps (`<= 2`/session, `<= 12`/admission, all 6 preconditions met, prior revocation latched), fail-closed charge+revocation once either cap is exhausted, and deferred hygiene excluded from `hygiene_failed`. | Permanent runner halt on short-burst deferrals, hygiene retry `> 0`, escalation exceeding cooldown bounds, unpreconditioned/uncapped proxy release, clearing a prior revocation latch, or deferred hygiene counted as `hygiene_failed`. | Zero upstream Flex `429` deferrals encountered naturally (offline `#1155`/`#1125` tests remain deterministic lane). |
| Opt. `#1165` in-lease pre-dispatch transport recovery *(optional if unexercised)* | Triggered strictly on a clean pre-dispatch transport/provider abort with `0` unknown mechanical operations, verified quiescence (`deliveries_settled()`), `retire_actor()`, intact Strategic Board digest from the retiring actor's latest verified `actors/NNN/working-state-commits/v<N>.json` (or that retiring actor's opening `actors/NNN/working-state.json`, verified against `actors/NNN/frozen.json`, when the retiring actor has zero intermediate commits), conservative unpriced deduction, and within `recovery` bounds (`max_consecutive_recoveries: 2`, `max_lease_recoveries: 3`, `backoff_seconds: 10`). | Recovery attempted after any unknown delivery or Emergency Pause, Board digest mismatch, exceeding recovery bounds, or dropped conservative spend deduction. | Zero eligible pre-dispatch transport aborts encountered naturally (offline `#1165` tests remain deterministic lane). |
| Opt. Read-only `/curator/session/<id>` spectator probe *(optional if unexercised)* | At least one eligible curator session is probed live and **every** live read-only `GET /api/view/run/<run>/curator/session/<id>` probe returns `HTTP 200` matching sealed session `summary.json` (`escalation_reason` and tier), `proxy-ledger.jsonl` (per-request `response_error`) and `proxy-close.json` (settlement fields), with zero side effects. | Any probe on an eligible session ID returns non-`200`, mismatches sealed `summary.json`, `proxy-ledger.jsonl` or `proxy-close.json`, or causes a write side effect (**Fail** takes precedence). | Zero eligible curator sessions probed during the live spectator observation window. |
| Opt. Natural `history_*` reads and origin extractions *(optional if unexercised)* | At least one naturally triggered `history_*` read or `derived_from_history` origin extraction occurs and **every** exercised read and extraction cites verified lineage provenance. | Any exercised read or extraction has an ungrounded history citation, out-of-scope ancestor leak, or invalid provenance (**Fail** takes precedence). | Zero natural `history_*` reads or origin extractions occurred across the campaign. |

Never launch a contingency admission solely to chase an optional naturally triggered row.

## Batched post-run checks

All run offline over the single sealed campaign at `$0` marginal cost:

- `#164`: live reflection latency and `#1166` spend isolation (`tools/host_analysis.py` and `ledger.sqlite3`).
- `#1154`: live stream-start `provider-refusal` trigger check. Revisit a capped `provider-refused` lane under `player-host/15` only if positively classified, unbilled pre-output stream-start errors **cause early `spend-reserve-reached` stops** (`>= 5` such errors or `> $2.00` conservative burn in one admission).
- `#1178`: offline Wake Error Token Density trigger measurement from `sleep-summary.json`, using the exact boolean `wake_error_density.compaction_trigger_fired` (`error_tokens * 20 >= foreground_prompt_tokens`) together with `wake_error_density.complete: true` (never the rounded `density_ratio`); any missing manifest, unmatched or ambiguous join, or unusable or zero denominator marks `complete: false` and suppresses the trigger.
- `#384`: observational stated-intent audit (`tools/host_analysis.py` and `tools/memory_measure.py` over `intent` and optional `cites` tool-call coverage), evaluated against `#384`'s reopen criterion: whether an operator can name a review decision that remains ambiguous after inspecting existing intent, actions and linked evidence, with recurrent examples supplying a checkable outcome.
- `#336`: multi-day `spectator-view/6` responsiveness and human-investigation observation (read-only endpoint timings, `4 MiB` cap check, and `#336`'s friction trigger: whether a human investigating multi-day recorded runs loses material time stepping through repeated waits or idle stretches, or aligning cross-run markers).
- `#290`: read-only trace audit of key tokens. Attended human takeover stays out of `#1170`; an optional `$0` attended window may reuse the compiled build separately afterwards with owner consent.
- Passive reopen-trigger checks: `#457` (store-representation or entity-graph defect surviving `#1168`; mid-lineage rewind stays on a separate restore-study approval), `#177`/`#465` (whether multi-day continuous play still shows substantial recurring routine stretches surviving `#1139` steering and `#1178` `operational-notes/1`, or an owner-scoped `#466` model-slot policy) and `#666` (whether a recurring curator or memory-representation failure, including conflicting-origin revisions, survives post-`#1168`/`#1178` `#387`/`#457` hygiene, extraction and Sleep fixes and warrants a priced `C-STUDY`/`C-SPEND` comparison).

## Offline verification

At `$0`, against `main` (`76563dcc86b2630f1e625c4d5c14e660f10b6ab4`):

- **Compiled adapter:** the `build.json` and the three `qual-native`, `qual-pipeline` and `qual-lock` artifacts, hashes and exact scopes are recorded under [Compiled SDL adapter on `76563dcc`](#compiled-sdl-adapter-on-76563dcc).
- **Multi-actor lease succession offline suite:** `.venv/bin/python -m pytest -q tests/test_computer_runtime.py tests/test_campaign_player.py` passed (`160 passed`), covering `lease_healthy()`, `retire_actor()`, `deliveries_settled()`, 13-actor rotation under one stand-in lease configured with `max_actors=25`, separate bounded `< 1 MiB` `campaign-receipt/8` serialization over 999 serialized actor records, pre-dispatch recovery (both committed and opening-Board cases) and handoff transport.
- **Route and curator configuration validation:** generated a project-local MCP template via `.venv/bin/python -m tools.configure_player_tools --template --output <project-local-mcp-template.json>` and ran `node tools/player_host/run.mjs validate --config <route.json> --mcp-config <project-local-mcp-template.json> --model openai/gpt-6.1-terra --effort medium` on the frozen `player-host/14` route JSON (`exit 0`); `tools.curator_host.live_runner.read_config` validated the frozen `curator-runner-config/3` JSON against `.runtime` (`arm=terra`, `service_tier=flex`, `cap=2.00`, `session_cap=0.75`, `FlexEscalation(after_deferrals=3, cooldown_windows=2, cooldown_seconds=600)`).
- **Document, host-neutrality, attempts-ledger and fast checks:** `.venv/bin/python -m tools.documents`, `.venv/bin/python -m pytest -q tests/test_documents.py tests/test_coding_agent_attempts.py tests/test_host_neutrality.py` and `.venv/bin/python tools/check.py --fast` passed in the freeze worktree after regenerating `docs/acceptance/index.md`.
- **Deferred to launch time:** full `tools.campaign_package` preflight and manifest hashing on the Admission 1 package directory run after this freeze PR merges and `launch_sha` is known.
