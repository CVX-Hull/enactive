---
owner: lead
review_trigger: Campaign assignment, provider pricing, custody, or reload assumptions change
status: proposed
---

# Proposed CDDA clean-reload campaign brief

## At a glance

- **Question:** Can one fresh Cataclysm: Dark Days Ahead (CDDA) Authentic Campaign exercise an expiring opening constraint, a verified normal application exit, complete curator drain, a matching clean Resume, and current spectator parity within one realistic rolling budget while leaving later goals to the player?
- **Answer:** Yes, as a single-lineage, two-admission plan (one fresh start and one planned clean Resume) under a **$30 study allowance** and an equal **$30 rolling lineage ceiling**, using **Wilderness** as the provisional ordinary opening constraint with open ordinary creation as the fallback. The [`#1513` wording and shared-fixture review](../acceptance/2026-12-25-cdda-clean-reload-wording-review-1513.md) confirmed zero contradictions requiring shared-surface edits and tightened Clauses 1–2 below; the brief now stops for the owner's decision on the setting, freeze-and-pricing scope, or deferral.
- **What is not known:** Offline planning, wording review, and shared fixtures cannot establish whether the deciding player will reliably select Wilderness, drop the constraint after play opens, request normal application exit instead of stopping on the title screen, reload the matching survivor cleanly, or stay within the planned sitting cost on a live run.
- **Owner decisions needed:** Choose whether to adopt the reviewed candidate with Wilderness as the provisional opening constraint and authorize a `$0` freeze-and-pricing pass, substitute another scenario or open creation, or defer the campaign. Finite live-campaign spend remains a separate future owner decision after freeze and pricing. All failed [#1461](https://github.com/CVX-Hull/enactive/issues/1461) verdicts, sealed bundles, active launch claim, and revoked spending authorization remain preserved untouched.

This brief fulfills [#1544](https://github.com/CVX-Hull/enactive/issues/1544) under the [25 December planning decision](../decisions/owner-decisions.md#plan-one-fresh-cdda-reload) and the [campaign admission workflow](../workflows/campaign-admission.md). Planning only (`$0`): no live prompt or tool edits, packaging, recovery, game or store access, provider requests, play, spend, or second game are performed or authorized here. Terms follow the [glossary](../glossary.md).

```mermaid
flowchart LR
  accTitle: Approval and stop boundaries from planning to paid play
  accDescr: Planning under issue 1544 produces one candidate brief and budget model at zero cost. Wording review under issue 1513 checks the assignment prose against shared LLM surfaces and fixtures at zero cost. An owner decision then selects the setting and freeze scope. Freeze and pricing pins exact digests, verifies applicable qualification evidence, and prices the run at zero cost. A separate owner spending decision authorizes the rolling spend envelope before any live admission or clean Resume can run.
  P["#1544 Planning brief ($0)<br/>Proposed draft & budget"] -->|"Proceed to wording review"| R["#1513 Wording review ($0)<br/>LLM surfaces & fixture check"]
  R -->|"Stop for owner choice"| D["Owner decision<br/>Setting, scope & freeze Go/Defer"]
  D -->|"If Go"| F["Freeze and pricing ($0)<br/>Digests, qualification & scorecard"]
  F -->|"Stop for finite spend"| S["Owner spend approval<br/>Finite study & lineage ceiling"]
  S -->|"If approved"| L["Live campaign<br/>Opening sitting -> continuation gate -> Resume"]
```

## Candidate assignment for `#1513` wording review

The candidate uses the game-neutral [Authentic Campaign profile](../../data/assignments/authentic-campaign-profile.md) over the existing `campaign-run/20`, `player-host/20`, and `player-working-state/5` contracts with zero schema or harness changes (`P-GENERALITY`, [ADR 006](../decisions/006-computer-control-boundary.md)). All CDDA-specific bindings stay isolated inside the campaign brief's `[GAME-BINDING]` section.

### Why Wilderness is the provisional opening constraint

Published creation observations show that five open starts sharing the default `story_teller` paragraph converged on Evacuee/Survivor with all four stats at eight ([creation observations](../acceptance/2026-12-24-player-interface-observations.md#creation-choices), [start choices rationale](campaign-start-choices.md#what-did-the-starts-change)). By contrast, the [#1424](https://github.com/CVX-Hull/enactive/issues/1424) Diverse start confirmed that **Wilderness** is reachable through ordinary non-Freeform `story_teller` creation on the pinned CDDA build and survived `27.874 h` across three admissions and two clean Resumes with zero deaths ([multi-start campaign record](../acceptance/2026-12-17-multi-start-authentic-campaign-stage2-1424.md)).

| Provisional option | Tests visible setup expiry (`#1519`)? | Fallback & survival risk | Assessment |
| --- | --- | --- | --- |
| **Wilderness scenario only** *(Recommended provisional choice)* | Strong: immediately distinct from the `5/5` Evacuee default and tests whether the player leaves setup terms out of `aim` and pivots freely after play opens. | Confirmed reachable in `#1424` Diverse (`0` deaths); strips `#1424` Diverse's extra option-comparison and tradeoff coaching to isolate the scenario constraint alone. That single precedent differed in seed, build, and instructions, so it informs planning without bounding live cost. | Best single-start balance of visible expiry, low fallback ambiguity, and prior ordinary-creation evidence. |
| Another ordinary non-Evacuee CDDA scenario | Strong and novel, avoiding reuse of a previously observed scenario. | Exact menu label, `story_teller` compatibility, and early-death hazard are unverified without offline build inspection. | Viable only if an offline build check verifies menu title and spawn risk before `#1513` wording review. |
| Open creation (no constraint) | None: likely repeats Evacuee/Survivor (`5/5` prior convergence). | Best-characterized Reference cost precedent (`#1424` Reference and `#1461`). | Conflicts with the [25 December planning decision](../decisions/owner-decisions.md#plan-one-fresh-cdda-reload) to test setup, exit, and affordability in one candidate. |

One fresh lineage (`n = 1`, no randomized matched control) produces **development evidence only**. It checks whether setup expiry, fallback discipline, normal exit wording, and continuation budgeting work together; it cannot isolate causal effects of starting customization or prove general reliability ([campaign admission](../workflows/campaign-admission.md), `R-FALSE-CLAIM`).

### Reviewed CDDA `[GAME-BINDING]` clauses

The ongoing campaign objective remains unchanged across both admissions: survive and build durable capability on the player's own judgment under the [Authentic Campaign profile](../../data/assignments/authentic-campaign-profile.md). The two clauses below sit inside `[GAME-BINDING]`, outside the ongoing objective, incorporating the [`#1513` wording review](../acceptance/2026-12-25-cdda-clean-reload-wording-review-1513.md).

**Clause 1 — Expiring opening setup and fallback**

> For this lineage's initial character creation only, use ordinary, player-visible creation with the game's default non-Freeform point pool (`story_teller`). Select the **Wilderness** scenario if visibly offered and selectable on the ordinary creation screen; if the ordinary scenario list is clipped or filtered, use the visible controls to clear any active filter and scroll or inspect the relevant list before concluding unavailability. Use open ordinary creation only when that inspection establishes that Wilderness is unavailable or unselectable under ordinary creation; if the view remains incomplete, record availability as unknown. Leave location, profession, traits, stats, and all subsequent choices to your own judgment. Keep every creation choice visible on screen, open and inspect the displayed creation summary screen before starting play, and record only visibly shown choices, preserving any clipping or uncertainty.
>
> Setup ends when the accepted new survivor first appears in the playable world under live control. A highlighted selection, creation summary, or loading screen does not establish that event. Record any observed fallback reason separately from whether the selected start has opened in live play. Within working state, keep a brief factual setup status in each replacement `situation` and in lifecycle `summary` for `player_handoff` or `player_finish` (which becomes the next `situation`), and report any unavailability in `player_hint` or `player_finish` `report`. Once setup is spent, keep exact creation labels and fallback details in the observed evidence, and keep the expired setup request and fallback note out of `aim`, `items`, behavioral anchors, and retrieval queries. Unless an active stop or input fence applies, if interrupted during creation by a cut, handoff, or recovery, inspect the live screen and continue from the visible stage without repeating uncertain input.
>
> Once live play opens—or on a clean Resume (including while on the CDDA title screen before loading) or whenever carried working state or delivered knowledge already describes an existing survivor—this setup instruction is spent, even when printed again after a context cut, actor handoff, or clean Resume. Do not enter New Game or recreate the character. On a clean Resume, use ordinary Load controls to load the existing saved survivor and compare the live survivor identity, displayed game clock, and persisted world detail against the carried baseline before advancing play when feasible; report any missing save, mismatch, or missing observation without creating a new survivor. You owe no ongoing duty to stay in the wilderness or preserve starting gear. Continue the same survivor and choose or revise your own later aims.

**Clause 2 — Normal application exit and uncertain input**

> This campaign continues across application launches. Ordinary in-game hazards, setbacks, or failed tactics do not justify `cannot_continue`; adapt and continue play. A context cut or routine `player_handoff` (including on a `context-capacity` notice with no active `orderly_stop`) continues the live session without saving or quitting—call `player_handoff` directly when available rather than exiting CDDA.
>
> At a valid admission stop (before calling `player_finish`, including a labelled `orderly_stop`, an unrecoverable terminal state, or `context-capacity` when handoff is unavailable or reports no successor), while time and input custody permit: if in live play, make sure the observed survivor identity, displayed game clock, and one visible world detail expected to persist are observed for reload verification, then use CDDA's ordinary **Save and Quit** control (if still in creation, return to the title screen without saving). Inspect the returned frame and use a bounded `wait` only for an earlier in-app transition (such as returning to the title screen) while control remains usable. In CDDA, **Save and Quit** only returns to the title screen while the application remains open; completing ordinary save and quit therefore requires requesting normal application exit from the title screen and handling any confirmation before calling `player_finish`. Send the action that may close the application on its own with no chained actions or waits past it, and inspect any frame it returns. Do not start a new input, wait, or observation to prove exit while exit is taking effect; act again only if a returned frame clearly shows the application still open with usable custody.
>
> If one of your own inputs in this session returns partial or unknown delivery, stop sending input and collect the original `operation_id` with `computer_result`; never replay it or start a new input, wait, or observation. Neither `orderly_stop` nor `context-capacity` overrides `computer_result` collection or restores input authority. If a potentially closing exit action returns `completed` with no frame, treat exit as unverified, send no further input, wait, or observation, and finish from the evidence you have. If a control fence or unrecoverable state blocks further action, send no further input or observation requests—after collecting any returned partial or unknown `operation_id` with `computer_result`, finish from the evidence you have, reporting the last observation, attempted actions, original `operation_id` when returned, and what remains unknown (including exit when unverified). Never attempt input after Pause or a permanent fence.
>
> On a labelled `orderly_stop`, make no new handoff; follow these ending actions within remaining authority and time, then call `player_finish` with disposition `external_stop_complete` and the received `control_id` (including when input is fenced or exit delivery remains unknown after `computer_result`). Otherwise follow the guide's stopping rules with a null `control_id`. Put continuing game state, open work, any carried anchors or brief setup status, and the reload-verification baseline (observed survivor identity, displayed game clock, and persisted world detail) in `summary` (`<= 1,200` UTF-8 bytes, replacing `situation` without needing an extra `update_plan` call when items are unchanged); keep mechanical closeout, Quit/EOF delivery status, and supporting evidence out of `summary` and put them in `report` and `source_ids`. Neither calling `player_finish` nor process disappearance certifies a save.

### Surface review result (`#1513`)

The [`#1513` wording and shared-fixture review](../acceptance/2026-12-25-cdda-clean-reload-wording-review-1513.md) checked Clauses 1–2 against `#1507`, `#445`/`#1519`, [LLM surfaces](../contracts/llm-surfaces.md), the [player guide](../player-guide.md), the [Authentic Campaign profile](../../data/assignments/authentic-campaign-profile.md), `tools/player_host/host.mjs`, `tools/campaign_player.py`, and `#1544`'s verification criteria across `531/531` passing shared offline fixtures and `dump-payloads.mjs --dump`:

- **Shared surfaces stay untouched (`P-GENERALITY`):** No contradiction requires editing `docs/player-guide.md`, `data/assignments/authentic-campaign-profile.md`, `tools/player_host/host.mjs`, or custody code; the CDDA title-screen and exit-action bridging sits cleanly inside `[GAME-BINDING]`.
- **Resolved wording hazards:** Clauses 1–2 above now preserve brief setup status and the reload-verification baseline through lifecycle `summary`, explicitly bar `New Game` and direct ordinary `Load` + baseline verification on Clean Resume, scope bounded `wait` away from exit confirmation (preventing follow-up `wait`/`computer_observe` calls from breaking the single-unsettled-op Quit-EOF rule), distinguish `player_handoff` from `player_finish`, and state `computer_result` precedence and `external_stop_complete` disposition when fenced during `orderly_stop`.

## Study allowance, rolling ceiling, and continuation economics

Following the [budget delegation rules](../operator-permissions.md#finite-gameplay-budget-delegation), the [campaign spend envelope contract](../operations/campaign-run.md#spend-envelope), and the [#1506 checkpoint analysis](../acceptance/2026-12-24-reference-closeout-and-checkpoints.md#planning-for-the-next-admission-1506), one rolling authorization serves both admissions and both foreground and curator lanes with no per-admission slices and no background sub-caps. Unused funds expire when the study ends. The owner's external provider key credit limit remains outside the code and grants no study funding. Cost estimates below assume the currently documented baseline player route and the provider's Flex service tier for background curation ([player host activation](../operations/player-host.md), [curator hosts](../operations/curator-hosts.md)); any route, model, or pricing change requires re-pricing at freeze time.

### Proposed financial and timing parameters

| Parameter | Proposed value | CLI flag / canonical value | Basis and limit |
| --- | --- | --- | --- |
| Study allowance | `$30` | `--envelope 30` | Matches `#1461` Reference and `#1424` per-start rolling ceilings; single-start study, so study allowance equals the lineage ceiling. |
| Rolling lineage ceiling (`limit_usd`) | `$30` | `--limit-usd 30` | Must equal `--envelope` when running `tools/run_ledger.py totals --spend-ledger`. |
| Opening forecast | `$9` | `--forecast-largest 9` | Below the `$13.75` mathematical opening ceiling `($30 - $2.50) / 2`; not a live broker session cap. |
| Protected foreground finish reserve | `$2.50` | `--finish-reserve-usd 2.5` / `--finish-reserve 2.5` | Clears `#1461`'s observed `$0.656324` cumulative finish-hold peak (`$0.6139675` max single hold) across serial finish requests (`tools/spend_authorization.py` uses canonical decimal `2.5` per `harness/money.py`). |
| Minimum remaining finish reserve at Resume | `$1` | `--min-finish-reserve 1` | Enforces `remaining_finish_reserve_usd >= max($1, largest_prior_finish_spend_usd)`, leaving `$0.343676` margin above `#1461`'s observed peak. |
| Authorization expiry window | `6 h` fixed UTC (`21,600 s`) | `--expires-at UTC` | Allocates `30 min` prep, `120 min` opening sitting + closeout, `60 min` verification + Resume prep, `120 min` resumed sitting + closeout, and `30 min` contingency. |
| Finish grace, curator drain, and quiescence | `600 s` grace / `420 s` drain / `20 s` quiescence | `finish_up.grace_seconds` (`lineage-config/3` & `manifest.json`), `curator.drain_seconds` (`lineage-config/3`), `20 s` supervisor default (`tools/campaign_supervision.py`) | Matches current multi-day Flex defaults ([campaign procedure](../operations/campaign-run.md#spend-envelope)). |
| Minimum remaining expiry before Resume | Strictly `> 7,200 s` (`2 h`) | `--min-remaining-seconds 7200` | Planned resumed launch at `+210 min` leaves `~9,000 s`; `--min-remaining-seconds` checks absolute expiry and never extends authorization. |

### Historical cost basis and reader commands

All historical figures come from tracked `data/evaluation/runs.jsonl` (read via `jq` and `.venv/bin/python -B -m tools.run_ledger totals`) and the published `#1461` and `#1424` records (whose sealed SQLite ledgers are read by `tools/spend_authorization.py` for `/4` and `harness/historical/spend.py` for `/3`):

| Published baseline | Player USD | Curator USD | All-lane USD | Finish requests / debits / peak hold | Stop to receipt / terminal |
| --- | ---: | ---: | ---: | --- | --- |
| `#1461` Reference, first sitting (`runs.jsonl` line 14) | `$4.37815765` | `$1.20492735` | `$5.58308500` | `8` / `$0.02429080` / `$0.559585` | `32.94 s` / `119.58 s` |
| `#1461` Reference, second sitting (`runs.jsonl` line 15; failed closeout) | `$4.39221390` | `$1.15787365` | `$5.55008755` | `7` / `$0.02269565` / `$0.6139675` | `31.54 s` / `32.11 s` |
| `#1424` Reference, three sittings combined (`runs.jsonl` lines 8–10) | `$13.093903050` | `$3.898894275` | `$16.992797325` | `$2.50` reserve; `3/3` drains (`97.6 s`, `51.2 s`, `190.8 s`) | `15,315.9 s` total receipt time |
| `#1424` Diverse Wilderness, three sittings combined (`runs.jsonl` lines 11–13) | `$14.572306500` | `$5.125215700` | `$19.697522200` | `$2.50` reserve; `3/3` drains (`142.1 s`, `148.7 s`, `172.3 s`) | `19,532.8 s` total receipt time |

Because `#1461`'s second sitting skipped application exit and curator drain, these figures inform planning targets and cannot certify a safe minimum. In `#1461`'s first sitting, post-stop curator drain spent `$0.049210975` from **ordinary capacity** (curator requests cannot draw the foreground finish reserve: when a requested hold exceeds ordinary capacity, they receive HTTP 402 `reserve-protected` while protected reserve remains, or `envelope-exhausted` once that reserve has been consumed).

### Planned-ending rules for both sittings

Both admissions use explicit operator-requested orderly finish-up (`.venv/bin/python -B -m tools.campaign_resume request-finish-up --run RUN --reason "Planned reload checkpoint"`, or `"Planned final closeout"` for the resumed sitting) rather than relying on the supervisor's automatic `envelope-expiring` trigger at `expires_at - 600 s`, which can leave zero paid window for curator drain:

- **Opening sitting (before Resume):** Request orderly finish-up at the **earliest** of:
  1. `75 min` from supervised admission start;
  2. `$4.50` in current-session all-lane commitments, read from `.venv/bin/python -B -m tools.spend_authorization status "$AUTH_DIR_ID" --include-holds` grouped by session (summing settled player and curator amounts, full `held` and `dispatched` holds, and uncovered `missing_usage`), targeting a `$5.50` all-in settled sitting (`$0.30` ordinary/drain headroom + `$0.70` foreground closeout margin);
  3. `1,200 s` remaining before `expires_at` (`600 s` finish grace + `420 s` curator drain + `20 s` background quiescence + `160 s` margin); or
  4. Earlier whenever in-flight holds, distance to a safe save, storage headroom above `storage.finish_bytes`, or live ordinary capacity (`limit - tracked - active_holds - exposure - unused_reserve`) threaten either post-stop curator drain or the twice-largest continuation check (`S + x + 2 * max(M, x) + R_remaining <= $30`).
- **Resumed sitting (final closeout):** Once live reload evidence (survivor identity, game clock, persisted world detail, and the resumed spectator probe) is captured, request final orderly finish-up at the **earliest** of:
  1. `75 min` from supervised resumed admission start;
  2. `$5.50` in current-session all-lane commitments (or earlier if live ordinary capacity approaches `$0.50`, keeping paid room for final exit and curator drain above the protected finish reserve);
  3. `1,200 s` remaining before `expires_at`; or
  4. Storage headroom approaching `storage.finish_bytes`.

  If matching reload evidence is still missing when any resumed stop trigger fires, stop anyway without extending time or spending and record the reload claim as failed or inconclusive according to the observed evidence.

### Opening forecast versus conservative continuation

Per the [run ledger contract](../contracts/run-ledger.md#conservative-continuation) (`tools/run_ledger.py`), opening admission and pre-Resume continuation use separate calculations. Because `tools/run_ledger.py totals --spend-ledger` validates schema, limits, expiry, revocation, and holds **without** verifying that the supplied SQLite file belongs to the approved manifest authorization, derive both commands from the **same** approved manifest directory identifier (`AUTH_DIR_ID`, matching `manifest.json`'s `authorization.id`). Compare the internal envelope `id` returned by `status` against its recorded creation value, and compare `lineage_key` and `policy_sha256` against the manifest bindings at **both** financial decisions and again after freezing the resumed package ([authorization binding](../operations/campaign-run.md#spend-authorization)). Treat `admit` as the financial result for that verified ledger only.

```sh
# Derive both commands from the same approved manifest authorization directory ID
AUTH_DIR_ID="SELECTED_ENVELOPE_ID"
SPEND_LEDGER=".runtime/spend-authorizations/$AUTH_DIR_ID/ledger.sqlite3"

# Verify internal envelope id (against creation record), lineage_key, and policy_sha256 before each totals check
.venv/bin/python -B -m tools.spend_authorization status "$AUTH_DIR_ID"

# Opening check (after separate owner approval and fresh authorization creation)
.venv/bin/python -B -m tools.run_ledger totals --study 1544 \
  --envelope 30 --spend-ledger "$SPEND_LEDGER" --forecast-largest 9 \
  --finish-reserve 2.5 --min-finish-reserve 1 --min-remaining-seconds 7200

# Pre-Resume check (after verified closeout and recording the opening admission)
.venv/bin/python -B -m tools.run_ledger totals --study 1544 \
  --envelope 30 --spend-ledger "$SPEND_LEDGER" \
  --finish-reserve 2.5 --min-finish-reserve 1 --min-remaining-seconds 7200
```

| Check stage | Formula (`tools/run_ledger.py`) | Worked calculation (`Decimal`) | Result |
| --- | --- | --- | --- |
| **Opening — strict receipt** | `envelope - 0 - 2 * forecast` | `$30 - 0 - 2 * $9` | **`$12.00` headroom** (`admit: true`) |
| **Opening — conservative** | `envelope - 0 - 2 * forecast - reserve` | `$30 - 0 - 2 * $9 - $2.50` | **`$9.50` headroom** (`admit: true`, subject to verified binding, expiry, revocation, and zero active holds) |
| **Pre-Resume — worked Reference case** *(opening sitting = `#1461` first sitting)* | `envelope - S - 2 * M - R_remaining`, where `S = M = max(receipt, broker_player) + curator + exposure` and `R_remaining = max(0, reserve - finish_spent - finish_exposure)` | `S = M = $4.37815765 + $1.20492735 + $0 = $5.58308500`; `R_remaining = $2.50 - $0.02429080 = $2.47570920 >= max($1, $0.02429080)`; headroom = `$30 - $5.58308500 - $11.16617000 - $2.47570920` | **`$10.77503580` conservative headroom** (`admit: true`; strict receipt headroom `$16.86552705`; at exact `$5.50` target with `$2.50` intact, `$11.00`) |

### Continuation sensitivity and stop rule when unaffordable

Because the opening sitting sets both `S` and `M`, every `$1` of uncovered **ordinary** `missing_usage` exposure (`max(0, hold_usd - settled_usd)`) reduces pre-Resume conservative headroom by `$3` (`1x` in `S` plus `2x` in `2 * M`) with remaining reserve fixed. Uncovered **finish-up** `missing_usage` exposure also reduces `R_remaining` by `$1` (a net `$2` headroom drop per `$1` while `R_remaining > 0`), and can independently fail the `--min-finish-reserve` floor. Under `spend-authorization/4`, verified pre-output Flex capacity refusals settle as `capacity_deferred` with `$0` spend and `$0` exposure.

| Opening-sitting perturbation *(starting from the worked Reference case above)* | Pre-Resume conservative outcome |
| --- | --- |
| Extra ordinary `missing_usage` (`$0.80` hold, `$0.20` token estimate) | Adds `$0.20` tracked + `$0.60` exposure; session `$6.38308500`; headroom **`$8.37503580`** (`admit: true` if other gates pass). |
| Extra finish `missing_usage` (`$1.20` hold, `$0` estimate) | Session `$6.78308500`; `R_remaining = $1.27570920 >= $1`; headroom **`$8.37503580`** (`admit: true`). |
| Prior finish debits reach `$1.40` | `R_remaining = $1.10 < max($1, $1.40)` → **`admit: false` (null headroom)** despite positive arithmetic slack. |
| Any active `held` or `dispatched` row (even `$0`) | **`admit: false` (null headroom)** until settled or legitimately recovered. |
| Opening sitting reaches `$9.20` (with `$2.47570920` remaining reserve) | Headroom **`-$0.07570920`** → **`admit: false`** (exact break-even at that reserve is `$9.17476360`, or approximately `$9.17` with `$2.50` intact). |

**Stop rule when another admission is unaffordable:** Stop immediately without packaging or launching the resumed admission if authorization binding fails, if conservative headroom is negative or null, if `admit` is false (Note: `tools/run_ledger.py` exits `0` on valid refusal, so inspect the JSON `admit` field explicitly), if the authorization is expired or revoked, if active holds remain unresolved, or if clean closeout and successor binding cannot be verified. Record the settled totals and stop reason, preserve the sealed opening sitting, and ask the owner before changing scope or ceiling.

## Verification criteria, shared fixtures, and `#164` cadence reuse

Per [campaign admission](../workflows/campaign-admission.md), deterministic offline checks and live-play predicates stay strictly separate (`R-FALSE-CLAIM`). Passing fixtures verify mechanisms; they never prove live adherence, real CDDA reload, or whole-session parity.

### Four target claims: fixtures versus live evidence

| Target claim | Shared offline host and custody fixtures *(existing tests, unexecuted in `#1544`)* | Live-play verdict scope *(details below)* |
| --- | --- | --- |
| **Actual normal application exit** | `tests/test_computer_launch.py`, `test_campaign_player.py`, `test_campaign_run.py`, `test_campaign_resume.py`, `test_campaign_supervision.py` (normal exit vs. forced cleanup, Quit-EOF tail, unsettled-tail downgrade, Pause precedence). | Verified signal-free native exit zero, clean custody, sealed store, bound save evidence, and settled tail or verified Quit-EOF exception ([clean-stop closeout](../operations/campaign-run.md#clean-stop-resume)). |
| **Final curator drain and coverage** | `tests/test_campaign_run.py` (bounded drain reference), `tests/test_curator_runner.py` (settled-prefix drain, change-cursor wait, real sealed reader, partial contiguous confirmation). | Complete tail examination (`drain.state == "drained"`, `drain.examined_ops == store_seal.settled_through`, `custody.curator_drain_error` absent), scored separately from contiguous publication coverage ([curator close-out](../contracts/curator.md#session-close-out)). |
| **Matching clean reload** | `tests/test_campaign_run.py`, `test_campaign_resume.py`, `test_campaign_supervision.py`, `test_lineage_head.py`, `test_live_path_dress_rehearsal.py` (save stream binding, `board_tip` carryover, pre-cutover refusal, Seatbelt/SDL rehearsal). | Verified `lineage-head/4` advancement, save-manifest and `working-state.json` parity, and live survivor/clock/detail continuity; knowledge carryover scored separately ([clean Resume](../operations/campaign-run.md#clean-stop-resume)). |
| **Current spectator parity** | `tests/test_spectator_probe.cjs` (passing receipt, mismatched session, invalid flags, mutation guard, rendered poll); `tests/test_live_path_dress_rehearsal.py` (`assert_spectator_probe`, end-to-end rehearsal). | Live `spectator-probe/2` pass (`ok: true`, exit `0`) on `computer-status/4` and `spectator-view/18` per exercised admission with verified provenance and resumed sibling read ([supervision inspection](../operations/campaign-supervision.md#freeze-launch-and-inspect)). |

#### Exact adjudication predicates per claim

- **Actual normal application exit:** Correlate player exit intent and confirmation in `host.jsonl` with `session.sqlite3`, `driver.json`, `receipt.json`, and `watch-terminal.json`. Require `normal_native_exit_zero: true`, `native_absence_verified: true`, `input_authority_revoked: true`, `deciding_hosts_quiescent: true`, sealed store, bound `save_evidence_ref`, no Pause, and an advance-eligible supervised outcome. Accept either a fully settled tail (`operation_tail.op_seq == settled_through`) or a custodian-verified Quit-EOF exception matching live `TERMINAL_INPUT_FIELDS` (`actor_id`, `op_seq`, `operation`, `request_kind`, `action_index`, `native_exit_zero` in `tools/campaign_resume.py`; note `docs/operations/campaign-run.md` lists older prose field names). Cited fixture entry points: `test_normal_exit_is_distinct_from_forced_owned_cleanup`, `test_quit_input_cut_off_by_game_exit_is_the_sole_unsettled_tail`, `test_quit_input_cut_off_by_normal_exit_preserves_orderly_stop_without_a_receipt`, `test_any_other_unsettled_tail_downgrades_the_closeout`, `test_pause_during_quit_stays_interrupted`, `test_clean_closeout_accepts_the_matching_sealed_store`, and `test_planned_closeout_admits_only_a_verified_terminal_quit_input`.
- **Final curator drain and coverage:** Match `session` across `drain-request.json`, `store_seal`, and final `curator-runner/status.json`, and match `drain-request.json.settled_through`, `store_seal.settled_through`, and `status.json.drain.target_settled_through`. Compare `drain-request.json`'s `last_operation` and the runner's `drain.target_last_operation` against the sealed SQLite operation at `store_seal.settled_through` (allowing `null` for an empty prefix; `store_seal` itself holds `session`, `sealed`, `settled_through`, and `wal_bytes`). Require `drain.state == "drained"`, `custody.curator_drain_error` absent on `receipt.json`, and `drain.examined_ops == store_seal.settled_through`. Report confirmed contiguous publication coverage (`drain.confirmed_covered_ops`, `covered_prefix.end`) separately: incomplete publication coverage prevents a full-publication-coverage Pass, while verified runtime custody and the operator's check of full drain examination gate whether the **planned** Resume proceeds. Cited fixture entry points: `test_custodian_seals_store_and_references_bounded_driver_and_drain`, `test_a_drain_reads_the_closed_store_through_the_settled_prefix_and_ends_drained`, `test_a_drain_waits_for_the_change_cursor_after_the_op_cursor_reaches_its_target`, `test_the_real_reader_closes_a_sealed_store_for_a_drain_and_verifies_the_frozen_prefix`, and `test_runner_confirms_only_the_verified_prefix_of_a_published_window`.
- **Matching clean reload and knowledge carryover:** Verify advanced `lineage-head/4`, matching `save_manifest_sha256` against `expected-save-manifest.jsonl` and live userdir inventory, and matching carried `board_tip` and `working-state.json`. Confirm through live observations that the resumed survivor matches predecessor identity, displayed game clock (zero unexpected gap), and persisted world detail. Score knowledge carryover separately by comparing repository, version, commit, and delivery digest between confirmed opening publication and the resumed opening snapshot. Treat evaluator `lineage.continuity = 0/1` (`unknown_identity`) as evaluator abstention rather than a reload failure (`#1461` verified reload from custody and live observations). Cited fixture entry points: `test_save_stream_is_ordered_and_exactly_hash_bound`, `test_resumed_driver_and_closeout_keep_the_tip_without_local_commits`, `test_resume_refuses_pre_cutover_working_state`, and `test_live_path_dress_rehearsal_end_to_end`.
- **Current spectator parity:** Run `tools/spectator_probe.cjs` during a live window of each exercised admission once at least one frame has committed and required views are populated. Require command exit `0` and `probe.json` with `ok: true` on `spectator-probe/2`, `computer-status/4`, and `spectator-view/18`. Verify `session`, `resolved_session`, `status.session`, `runpick_selected`, `--claim-id`, `--manifest-sha256`, and `--source-commit` against the manifest, terminal, and launch claim; on the resumed admission bind `--sibling-session` explicitly to the opening admission's session ID. Keep failed, missing, and unattributed observations visible in the scorecard; each probe proves only its own window.

### Shared LLM-surface and wording fixtures for `#1513`

`#1513` reuses the existing offline surface fixtures without adding new standing gates (`R-CONTROL-BLOAT`):

- `tests/test_llm_surfaces.py` (live tool registry, pins, creation obligations, profile neutrality, and guide alignment) and `tests/test_host_neutrality.py` (profile templates and curator prompts).
- `tools/player_host/test/llm-surfaces-matrix.test.mjs`, `control-and-finish.test.mjs`, `context-cut.test.mjs`, and `update-plan.test.mjs` (overlay matrix, uncertain-input precedence, assignment preservation across cuts, stop fencing, lifecycle summaries, and plan barriers).
- `tests/test_campaign_player.py` (actor-specific custody and clean Resume opening notices) and `ENACTIVE_TEST_PYTHON=.venv/bin/python node tools/player_host/test/dump-payloads.mjs --dump` (serialized context inspection under [LLM surfaces](../contracts/llm-surfaces.md#validation-and-inspection)).

### Reusing eligible timings for `#164` without a dedicated run

When sealed admissions exist, reuse the exact seven cadence measures finalized in the [prospective cadence amendment](../acceptance/2026-12-24-cadence-publication-1461.md) (four direct families from finalized `evaluation-record/2` SQLite rows plus three derived rates summed before division across all exercised admissions in chronological order, including failures, without wire transcoding):

| `#164` cadence measure | Authoritative reader and calculation |
| --- | --- |
| No effect | `no_effect.count` / completed decisions and `no_effect.longest` (`harness/evaluation/core/live_timeline.py`) |
| Loop | `loop.count` / completed decisions and `loop.longest` (`harness/evaluation/core/live_timeline.py`) |
| Host stalls | Absolute `host.stall_notices` (`harness/evaluation/core/live_host.py`) |
| Outside-play runs | `mode.out_of_play_run` (`p50`, `p95`, `max`, sample count, and `no_runs` where applicable) |
| Decisions per active hour | `3600 * sum(hands_on_decisions) / sum(wall_seconds)` from `endurance-eval/5` (`tools/endurance_eval.py`) |
| Changed captures | `100 * sum(denominator - count) / sum(denominator)` from `input.frame_unchanged_rate`, reporting `value.excluded` |
| Mid-window rewrites per 1,000 attempts | `1000 * total.policies.baseline.mid_window_eviction_rewrites / total.foreground_attempts` (`tools/eviction_prefix_replay.py`) |

Prospective offline commands (with `<OPENING_RUN>` and `<RESUMED_RUN>` denoting the opening and resumed sealed admission directories in chronological order, and `<EVALUATIONS>` denoting a separate output root outside the sealed inputs):

```sh
# Automated evaluator generation (reads retained PNGs programmatically when building missing records)
.venv/bin/python -B -m tools.evaluate evaluate-lineage <OPENING_RUN> <RESUMED_RUN> --binding cdda --root <EVALUATIONS>

# Zero-PNG-read summary and replay passes over finalized evaluation records and traces
.venv/bin/python -B -m tools.endurance_eval --campaign-dir <CAMPAIGN> <OPENING_RUN> <RESUMED_RUN> --out <REPORT.json>
.venv/bin/python -B -m tools.eviction_prefix_replay <OPENING_RUN> <RESUMED_RUN>
.venv/bin/python -B -m tools.evaluate host-summary <OPENING_RUN> <RESUMED_RUN>
.venv/bin/python -B -m tools.evaluate control-summary <OPENING_RUN> <RESUMED_RUN>
```

Keep human and agent adjudication free of visual PNG reads: read finalized `evaluation-record/2` SQLite rows directly once generated, preserve `missing` flags and nonpositive denominators without zero-filling, and report `tools.eviction_prefix_replay` explicitly as `unavailable` for any failed launch that has no actor trace rather than omitting that admission. Also retain eligible actor `host.jsonl` timing diagnostics (response distributions, first-tool-result intervals, prompt sizes, cache share, retries, and censoring), using receipt end minus start for active admission time while excluding inter-admission breaks and never subtracting monotonic clocks across domains ([measurement guide](../measurement-guide.md)). **Scope limit:** as in `#1461`, changed captures can reflect animations or menus, and these measures do not qualify useful decision latency, overall apparent responsiveness, or a second game (`#191`).

## Recommendation, next decision, and preservation of `#1461`

**Recommendation: Present the reviewed candidate for an owner decision on `$0` freeze and pricing.**

- **Why ready for owner decision:** The [`#1513` wording and shared-fixture review](../acceptance/2026-12-25-cdda-clean-reload-wording-review-1513.md) confirmed that the revised Clauses 1–2 align with `#1507`, `#445`/`#1519`, [LLM surfaces](../contracts/llm-surfaces.md), and `531/531` passing shared offline fixtures without modifying `docs/player-guide.md`, `data/assignments/authentic-campaign-profile.md`, or `tools/player_host/host.mjs`. Budget math, authorization binding, and verification predicates are settled at `$0`, so the owner can now decide concrete wording, provisional setting, and freeze-and-pricing scope in one structured choice ([requesting owner approval](../operator-permissions.md#requesting-owner-approval)).
- **Conditions that would instead defer:** Defer if the owner prefers an unverified non-Wilderness scenario (requiring an offline build check before freeze); if provider pricing or service-tier changes invalidate the `$30` two-admission budget; or if the owner prefers to hold paid CDDA validation.
- **Next owner decision:** Ask the owner once (structured choice) whether to: (1) adopt the reviewed candidate with **Wilderness** as the provisional opening constraint and authorize `$0` freeze and pricing, (2) substitute another scenario or open creation, or (3) defer the campaign.
- **What a later freeze-and-pricing pass and priced authorization would cover:** At `$0`, pin clean `HEAD` and watched-file digests; verify opaque `labels.world` and `labels.lineage` values do not appear in player inputs (note `tools/campaign_package.py` and `harness/trace/projection.py` do not scan player text for operator labels); satisfy native, browser dress-rehearsal, and `C-LLM-SURFACES` qualification under the [evidence reuse and qualification rules](../workflows/campaign-admission.md#campaign-driven-improvement) (reusing applicable unchanged-source qualification or re-running where source changed); run `$0` evaluator parity dry-runs against the latest compatible sealed bundle (`#1461`); run a passive `#1367` Flex-tier pricing check; back up `.runtime/user/` and restore the four baseline CDDA config files so no `#1461` save leaks onto the Load screen; freeze a `Fail -> Pass -> Inconclusive` scorecard separating unit-verified mechanics from live predicates; and present finite live-campaign `C-SPEND` options for separate owner approval before any spend envelope is created or any live game launches.
- **Preservation of `#1461`:** The failed `#1461` Reference verdicts (settlement/drain and spectator/cadence), sealed bundles, active launch claim over the first checkpoint, and revoked spending authorization stay permanently preserved and unedited; this brief authorizes no recovery, rollback, or resumption of `#1461`.
