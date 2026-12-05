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
- The owner's pricing choice is between two finite three-lane-plus-Sleep envelopes: **Option A, `$36.00`** (up to four admissions, recommended) and **Option B, `$18.00`** (two admissions, no contingency). Expected actual spend for either is about **$2.50–$8.00**. Paid live execution stays gated on a separate owner `C-SPEND` approval of one option after this freeze merges. [Owner decision](../decisions/owner-decisions.md#stage1-freeze-and-clean-store-hygiene-rule-1170-2026-12-04)
- Live curator hygiene is scored under the owner's settled 4 December 2026 rule: verified clean-store live no-work telemetry plus deterministic offline exercised coverage under unchanged `#1068` thresholds is a **Pass** for that row.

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

This freeze PR adds only this dated record, its generated index (`docs/acceptance/index.md`), the owner-decision row, a one-line curator contract wording polish and attempts-ledger entries. Before Admission 1 launches (after this PR merges to `main`), the lead:

1. verifies **zero diff** from `76563dcc` to the clean launch `HEAD` (`launch_sha`) across `harness/`, `tools/`, `native/`, `schemas/`, `web/`, `data/curator/` and `docs/player-guide.md`;
2. builds and qualifies `.runtime/computer-builds/<launch_sha>/` at exact `launch_sha`, or re-verifies unchanged native inputs and builds at `launch_sha` so that `build.json.source_commit == launch_sha`;
3. hashes the Admission 1 package against the clean `launch_sha` checkout.

Any code, schema, native, dependency, route or guide change before launch needs a renewed and re-verified freeze. [Campaign package validator](../../tools/campaign_package.py) · [Development-first delivery](../workflows/development.md#development-first-delivery) · [Supervised launch](../operations/campaign-supervision.md#freeze-launch-and-inspect)

### Prepared game binary

The prepared windowed CDDA binary `.runtime/Cataclysm.app/Contents/Resources/cataclysm-tiles` (`CDDA 0.I-1`) has SHA-256 `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8`. It is intact and unchanged since 29 October, so no game rebuild is needed.

### Compiled SDL adapter on `76563dcc`

Built at `.runtime/computer-builds/76563dcc86b2630f1e625c4d5c14e660f10b6ab4/` (`build.json` `schema: "computer-build/1"`, `source_dirty: false`).

| Input | SHA-256 |
| --- | --- |
| `tools/build_computer.py` | `2e703ce93e70eea36cb00db04e90c41c5de4ab0b742744bddbae2c9aa613031b` |
| `harness/computer/native/bridge.mm` | `10fe07874fd5c22ce5e1ea0f951251086bd126d9d068812b9a1be82bb6b8ff7b` |
| `harness/computer/native/fixture.cpp` | `9ef59526df7ead548b44b7557cfed64b1b10ed1bf0cdf2bac103384969b388ca` |

| Output | SHA-256 |
| --- | --- |
| `bridge.dylib` | `021ef7eddda1aedc91eb5ab9d0fed30f7d75db4c9fd262db5ed53d838e4cae71` |
| `fixture` | `bd1ad2e6a9928a84123378b9d88b76a98fa79a2598ab35d8e85ca7beece57877` |

All three qualifications passed at `$0` and exercised the `#1165` updates to `harness/computer/{runtime,store}.py` (`max_actors=999`, `lease_healthy()`, `retire_actor()`, `deliveries_settled()`):

- `qual-native/check.json`: `passed: true` (actual independent SDL; synthetic unowned takeover, not a real human or game qualification).
- `qual-pipeline/check.json`: `passed: true`, `cleanup.native_absence_verified: true`, `cleanup.normal_native_exit_zero: true`.
- `qual-lock/check.json`: `passed: true`; `12/12` invalid lock, socket and legacy modes refused with `normal_exit: 0`; `exclusion_retained_after_parent_and_socket_close: true`; `released_after_native_exit: true`.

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

Replace only the admission label with the actual index `1..N` (maximum four under Option A, two under Option B). Complete the manifest with the actual session ID, clean launch `source_commit` (`launch_sha`), exact file maps, executable, library, initial options, shared lock, player store, adapter argv and loopback port. `lineage_head` is `null` on Admission 1 and populated with `lineage-head-ref/1` by Resume for later admissions; `spend_authorization` is bound by `tools.spend_authorization reserve-package` for Admission 1 and by Resume afterwards. Hold the reflection object identical in `manifest.json` and `route.json`. [Campaign package contract](../operations/campaign-run.md)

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

(`spend_authorization` is shown as `null` only because it is bound at package construction by `tools.spend_authorization reserve-package`.)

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

The `terra` arm selects `openai/gpt-6.1-terra` at medium effort with `service_tier: "flex"`, the `40/60` cadence, `#1068` and `#1136` tuned hygiene, and opt-in session-boundary `flex_escalation`. Hygiene draws from the `$2.00` live-curator cap. [Curator route decision](../decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027) · [Tracked arms](../../data/curator/shadow-arms.json) · [Runner configuration](../../tools/curator_host/live_runner.py)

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
| Admissions (two planned, two contingency) | up to `4` |
| Per-admission reservation (`$4.75` player, `$0.75` reflection, `$2.00` curator) | $7.50 |
| Four admissions reserved | $30.00 |
| `lane: "sleep"` campaign cap (`$0.50` per Sleep run, at most `$1.00`) | $1.00 |
| `envelope_finish_up_reserve` (must be `>= $1.00`) | $2.00 |

- Configured total: `4 × $7.50 + $1.00 + $2.00 = $33.00 <= $36.00` (`$3.00` cushion).
- Worst-case four-admission settlement plus Sleep: `4 × $8.03248 + $1.00 = $33.12992 <= $36.00`.
- Worst-case Admission 4 reservation after three worst-case settlements: `3 × $8.03248 + $7.50 + $1.00 + $2.00 = $34.59744 <= $36.00`.

### Option B: tight, two admissions only

| Item | Amount |
| --- | ---: |
| Hard cap (`48 h` expiry from first launch, zero rollover) | **$18.00** |
| Admissions (no contingency) | `2` |
| Per-admission reservation | $7.50 |
| Two admissions reserved | $15.00 |
| `lane: "sleep"` campaign cap | $0.75 |
| `envelope_finish_up_reserve` (`> $0.4096` foreground bound) | $0.75 |

- Configured total: `2 × $7.50 + $0.75 + $0.75 = $16.50 <= $18.00` (`$1.50` cushion).
- Worst-case two-admission settlement plus Sleep: `2 × $8.03248 + $0.75 = $16.81496 <= $18.00`.
- Worst-case Admission 2 reservation after a worst-case Admission 1 settlement: `$8.03248 + $7.50 + $0.75 + $0.75 = $17.03248 <= $18.00`.
- Tradeoff: no contingency admission if a required scorecard row (a covered cut, a premise transition or a reflection) is still unexercised after Admission 2.

### Admission and continuation procedure

The planned path is Admission 1, Sleep consolidation, then one clean Resume into Admission 2 (with a final Sleep run if the cap allows). Under Option A only, Admissions 3 and 4 are contingency continuations on the same living, cleanly closed lineage, used solely when a **required** scorecard row remains unexercised. Never launch a contingency admission to chase an optional naturally triggered event.

The lead drives the lifecycle through `tools.spend_authorization create`, `reserve-package`, `status`, `reconcile` and `close`; `tools.lineage_head key` and `advance`; and `tools.campaign_resume resume` and `abandon`. [Spend authorization procedure](../operations/campaign-run.md#spend-authorization) · [Clean-stop Resume](../operations/campaign-run.md#clean-stop-resume)

Besides the `spend-authorization/1` reservation admission rule, keep the standing actual-spend admission check before each admission: `actual_provider_subtotal + 2 × largest_admission_so_far <= authorized_envelope`. Missing or unreadable receipts block further admission; seal an incomplete player receipt with the explicit upper bound and record the fault under Stop Rule 2.

Set `campaign_deadline_utc` to 48 hours after the first launch and reuse that exact value for every continuation.

## Execution boundaries and stop rules

At Admission 1, launch the prepared and qualified package with `python -m tools.campaign_supervision --run RUN --curator-runner CONFIG`. Observe live play through the read-only spectator (`spectator-view/6`). Let ordinary play run long enough for `>= 3` runner-confirmed advancing ingestion windows and for the curator backlog to settle within hygiene's threshold, alongside at least one covered cut and a usable reflection, then stop with the planned orderly stop and verify `normal_native_exit_zero: true`.

Stop Rules 1–5:
1. **Envelope, admission-count or 48-hour expiry cap**, or a `spend-authorization/1` reservation refusal or breach. Unused money expires with zero rollover.
2. **Custody, accounting, fingerprint, `lineage-head/1` or Resume closure fault.** Unknown delivery and Emergency Pause stay strictly terminal. In-lease pre-dispatch transport recovery is permitted only within the `recovery` bounds, with `0` unknown operations and an intact Board digest.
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
| 1. Same-process continuous custody lease, actor rotation and planned-stop curator tail drain (`#1165`) *(required)* | One live game process per admission under `campaign-run/16` (`max_actors: 16`) with no forced time-slice quit and no use of retired `max_hosts`, `host_seconds` or `total_host_seconds`. Whenever actor rotation occurs inside a lease (through natural `player_handoff` or clean pre-dispatch transport recovery), `retire_actor()`, `lease_healthy()`, `deliveries_settled()` and byte-identical Strategic Board transfer are verified live. Planned-stop `curator_drain` drains the frozen eligible prefix within the monotonic deadline (`max_seconds: 180`, `closeout_reserve_seconds: 60`) with separate `examined` and `confirmed_covered` counts; `deliveries_settled()` holds; `normal_native_exit_zero: true`, `custodian_terminal` and `native_absence_verified: true`. | A forced quit inside a healthy lease, a lost or doubly held lease, an unsettled delivery at rotation or stop, drain beyond its deadline or without separate counts, conflated `examined` and `confirmed_covered`, or unsettled cleanup. | If every admission closes cleanly in one actor slice without needing rotation (since `campaign-run/16` retired forced `host_seconds` quits), record inside-lease actor rotation honestly as **Unexercised live** (covered deterministically by `tests/test_computer_runtime.py`, `tests/test_campaign_player.py` and native `qual-pipeline`) without failing or blocking the continuous-lease and planned-stop curator tail drain row. If planned-stop `curator_drain` is never exercised, mark Row 1 **Unexercised** and keep `#387`/`#136` open. |
| 2. Live `curator-knowledge/6` (`vN > v0`), `curator-fact/7` and clean-store live curator hygiene (`#1168` and the 4 December 2026 owner rule) *(required)* | Linear `v0 → vN` (`vN > v0`) with `0` `validate_snapshot` errors, `0` `stale_citations`, `0` missing citations, transition-evidence alignment accurate under `#1168`, consistent `ruleset: standard`; **and** hygiene satisfied by either a clean live pass completing within `max_requests: 8`, **or** verified clean-store live no-work telemetry (zero qualifying hygiene signals after `>= 3` confirmed windows and a backlog `<= 25` steps, with `hygiene_failed == 0`) paired with deterministic offline exercised coverage under unchanged `#1068` thresholds. | Store corruption, invalid snapshot, unsupported temporal alignment, ungrounded synthesis `use_citations`, a store left at `v0` across eligible play, or any non-deferred hygiene failure (`hygiene_failed > 0`). **Fail** takes precedence. | No `vN > v0` publication across the campaign (keep `#387`/`#136` open), or fewer than `3` confirmed windows so that no-work telemetry is not verified. |
| 3. Covered `#1118` context cuts *(required)* | At least one applied covered cut (`outcome: "cut"`, `uncovered_turns: 0`, valid `covered_through_operation_id`) after coverage advances, preserving active Board goals; `submission: "none"` does not jam cuts; unknown delivery keeps its barrier. | A cut that stalls or fails when required, a `submission: "none"` jam, or a cut across an unknown-delivery barrier. | No cut pressure after coverage advances. |
| 4. Verified clean Resume through `lineage-head/1`, exact `0 s` reload (`#1113`) and delivered-knowledge premise transitions *(required)* | Atomic compare-and-swap `lineage-head/1` advance and claim consumption, lock-bound `userdir-fingerprint/1` verified, exact `0 s` boundary clock (`rewound: false`, `normal_native_exit_zero: true`), preserved survivor and details, and at least one evidenced delivered-knowledge premise transition (`ok`/`uncertain`/`stale`) across a Resume adopting `vN > v0`. | A failed or non-atomic head advance, claim reuse, fingerprint mismatch, replayed input, saved/reloaded mismatch, wrong closure framing or inconsistent premise status. | No Resume occurred, or zero premise transitions across Resume (keep `#387`/`#136` open). |
| 5. Strategic Board continuity (`#1141`, `#1169`) and async reflection (`#1138`/`#1139`) *(required)* | 100% independent byte-level SHA-256 verification of every `working-state-commits/v<N>.json` (`mode 0600`, sealed `0400`, excluded from curator projections); byte-identical handoff and Resume transport; Board-free `player-handoff-context/2`; at least one usable live reflection (`applied` or canonical `unchanged`), `0` opaque rejections, and the `$0.34816` reflection reservation bound honored. | Any missing or mismatched commit file, mutated state outside accepted transitions, a Board leak into the curator or handoff packet, a mismatched Resume digest, zero usable reflections among completed forks, or an opaque rejection. | No reflection trigger, or no inside-admission handoff (record honestly). |
| 6. SQLite WAL `spend-authorization/1` isolation (`#1166`) *(required)* | Exact `Decimal` multi-lane ledger (`player`, `reflection`, `curator`, `sleep`) obeying `settled_usd + pending_conservative_usd + envelope_finish_up_reserve_usd <= authorized_envelope_usd`; no dangling reservation after reconciliation; 1:1 request/cost join by ID and `purpose`; `spend_complete: true`; `0` post-settled events; verified clean `close`. | A cap or reserve breach, unmatched request/cost, dangling reservation, late event or commit, incomplete settlement or failed `close`. | None expected. |
| 7. Inter-session `sleep-consolidation/1` and `operational-notes/1` (`#1178`) *(required)* | Sleep runs after a closed Wake range (after Admission 1 before Resume, and/or after the final admission): `frozen_manifest_unchanged: true`; complete Wake token accounting (`wake_tokens > 0`); cumulative `RSI Tax < 5%` (`sleep_tokens <= floor((W - 1) / 20)`); deterministic and paired gate executed with zero LLM self-grading and the step-153 counterexample probe intact; offline Wake Error Token Density recorded in `sleep-summary.json`; and either `disposition: "published"` (non-operator `authority_tier`, notes `<= 2,048` tokens, and fenced Wake-boundary rendering on the resumed admission) **or** a clean semantic `abstained` (`no_op_unchanged` or `noisy_or_unresolved_evidence`, leaving `operational_notes` unchanged with zero fault and bounded `< 5%` RSI Tax). | A frozen-manifest hash mismatch, `RSI Tax >= 5%`, an LLM-graded gate, an operator-tier note, notes over `2,048` tokens, a missing summary on a ran Sleep, an unfenced notes render, `disposition: "failed"`, or `wake_usage_unusable_or_zero` / `prior_sleep_usage_incomplete` on a completed priced Wake run. | No Sleep run executed (keep `#387`/`#136` open), or `disposition: "rejected"` / budget abstention (`sleep_prompt_exceeds_rsi_budget` or `rsi_tax_budget_exhausted`) without a software defect (record honestly and evaluate contingency if needed). |
| 8. Custody, independence, standard `S2` build, `spectator-view/6` (`#1169`/`#1178`) and settled cleanup *(required)* | Pixel-verified standard `S2` build (`8/8/8/8`, zero traits, zero extra skills, non-overpowered ratings); 100% 1:1 input provenance; zero lead inputs or hints; live read-only `spectator-view/6` observation (`GET / → 200`, `/api/status → 200`, the run-scoped endpoints including intermediate Strategic Board commits with `intermediate_commits_without_bytes: 0`, the Sleep summary projection, `POST /api/status → 403`); and settled cleanup (`native_absence_verified: true`, `normal_native_exit_zero: true`). | Any standard-build, provenance, independence, closure, fingerprint, read-only or Pause violation. | None expected. |

Optional rows, scored strictly when exercised naturally and otherwise recorded as **Unexercised** (never a reason for a contingency admission): `#1154` stream-start retry and diagnostics, `#1155`/`#1125` Flex backoff, escalation and capped SSE `429` settlement, `#1165` pre-dispatch transport recovery, the read-only `/curator/session/<id>` probe and natural `history_*` reads.

## Batched post-run checks

All run offline over the single sealed campaign at `$0` marginal cost:

- `#164`: live reflection latency and `#1166` spend isolation (`tools/host_analysis.py` and `ledger.sqlite3`).
- `#1154`: live stream-start `provider-refusal` trigger check. Revisit a capped `provider-refused` lane under `player-host/15` only if `>= 5` unbilled pre-output stream-start errors are positively classified, or more than `$2.00` conservative burn in one admission causes an early `spend-reserve-reached`.
- `#1178`: offline `Wake Error Token Density >= 5%` trigger measurement from `sleep-summary.json`. Complete coverage is required; any missing manifest, unmatched or ambiguous join, or unusable or zero denominator suppresses the trigger.
- `#384`: observational stated-intent audit (`intent` and optional `cites` tool-call coverage in sealed traces).
- `#336`: multi-day `spectator-view/6` responsiveness observation (read-only live endpoint timings and the `4 MiB` cap check).
- `#290`: read-only trace audit of key tokens. Attended human takeover stays out of `#1170`; an optional `$0` attended window may reuse the compiled build separately afterwards with owner consent.
- Passive reopen-trigger checks: `#457` (store-representation or entity-graph defect; mid-lineage rewind stays on a separate restore-study approval), `#177`/`#465` (routine-recurrence observation for parked programs and monitor) and `#666` (conflicting-origin revision census; formal qualification stays behind `C-STUDY`/`C-SPEND`).

## Offline verification

At `$0`, against `main` (`76563dcc86b2630f1e625c4d5c14e660f10b6ab4`):

- **Compiled adapter:** the `build.json` and the three `qual-native`, `qual-pipeline` and `qual-lock` results are recorded under [Compiled SDL adapter on `76563dcc`](#compiled-sdl-adapter-on-76563dcc).
- **Route and curator configuration validation:** `node tools/player_host/run.mjs validate` on the frozen `player-host/14` route JSON paired with freshly generated `tools.configure_player_tools --template` exited `0`; `tools.curator_host.live_runner.read_config` validated the frozen `curator-runner-config/3` JSON (`arm=terra`, `service_tier=flex`, `cap=2.00`, `session_cap=0.75`, `FlexEscalation(after_deferrals=3, cooldown_windows=2, cooldown_seconds=600)`).
- **Document, host-neutrality, attempts-ledger and fast checks:** `python -m tools.documents`, `python -m pytest -q tests/test_documents.py tests/test_coding_agent_attempts.py tests/test_host_neutrality.py` and `python tools/check.py --fast` ran in the freeze worktree after regenerating `docs/acceptance/index.md`.
- **Deferred to launch time:** full `tools.campaign_package` preflight and manifest hashing on the Admission 1 package directory run after this freeze PR merges and `launch_sha` is known.
