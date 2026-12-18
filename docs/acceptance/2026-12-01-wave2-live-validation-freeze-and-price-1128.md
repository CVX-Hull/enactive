---
owner: lead
status: historical
kind: measurement
date: '2026-12-01'
scope: '$0 offline candidate freeze, pricing and prospective acceptance for integrated live curated Wave 2 validation (#1128) at fdb3c467 under campaign-run/15, player-host/14, curator-knowledge/6 and spectator-view/4, with a finite $36.00 three-lane envelope'
---

# Fresh-world integrated live curated Wave 2 validation freeze and pricing (#1128)

## At a glance

- The candidate freeze spent **$0**. It launched CDDA zero times, sent zero provider requests and made zero changes to `.runtime/user/` or `.runtime/evidence/`.
- The planned live campaign is one unseen standard-build `S2` lineage (`wave2-validation-1128`) with an opening admission and one verified clean CLI Resume (plus optional boundary grooming if needed). Under Option A of the owner's `C-SPEND` authorization (pre-approved strictly under `$40.00` worst-case aggregate cap), the frozen **$36.00 hard three-lane campaign envelope** covers up to four admissions on the same living lineage (exact 4-admission worst-case bound `$32.6384`; planning floor `$34.00`), expires 48 wall-clock hours after the first launch, and closes with zero rollover on closure or expiry. [Owner decision](../decisions/owner-decisions-archive.md#wave2-fresh-world-live-validation-approved-1128)
- The campaign validates `#387` (and `#136`'s required core under `campaign-136-core-closure-scope`) in one integrated live lineage exercising `curator-knowledge/6` (`vN > v0`) and `curator-fact/7` publication, `#1120` curator hygiene, `#1125` Flex HTTP 200 SSE `429` deferral handling (if upstream rate-limits occur; offline fault-injection tests remain the deterministic lane otherwise), covered `#1118` context cuts, delivered-knowledge premise transitions (`ok`/`uncertain`/`stale`) across Resume, `#1113` `0 s` reload and Strategic Board continuity, `#1114`/`#1119` usable live reflection and spend isolation, `#1127` boundary-grooming deferral honesty (if boundary grooming runs), and live read-only `#1129` spectator observation. The [#1103 No-Go](2026-12-01-admission-tail-coverage-and-vitals-1103.md#catch-up-options-and-feasibility-verdict) leaves the published coverage watermark and explicit incomplete-tail disclosure in place.

[Issue #1128](https://github.com/CVX-Hull/enactive/issues/1128) · [Parent outcome #387](https://github.com/CVX-Hull/enactive/issues/387) · [Core outcome #136](https://github.com/CVX-Hull/enactive/issues/136) · [Related #445](https://github.com/CVX-Hull/enactive/issues/445) · [#1115 run record](2026-12-01-wave2-live-validation-1115.md) · [#1104 run record](2026-12-01-wave2-live-validation-1104.md) · [#1056 freeze and accounting reference](2026-11-27-fresh-world-live-validation-freeze-and-price-proposal-1056.md)

## Candidate and launch checkpoint

The frozen baseline is `main` at `fdb3c4673597c6463bc61e10cab83db5701e321f`. It includes verified Resume framing (`#1113`, PR `#1116`), reflection batch repair and diagnostics (`#1114`, PR `#1117`), curator evidence hygiene and player retrieval guidance (`#1120`, PR `#1121`), context-cut progression and reflection cache reuse (`#1118` and `#1119`, PR `#1122`), Flex HTTP 200 SSE `429 rate_limit_exceeded` deferral without proxy revocation (`#1125`, PR `#1126`), boundary-grooming Flex-deferral failure classification (`#1127`, PR `#1130`), and Wave 2 spectator alignment (`#1129`, PR `#1131`). The file on disk, `docs/player-guide.md`, has SHA-256 `a836d5f005eaf1a6de6b94b8b161cb896555d853bbaa3fa5af16b3131143b962`.

Before Admission 1, the lead inspects the full diff from `fdb3c4673597c6463bc61e10cab83db5701e321f` to the clean launch `HEAD`. The freeze PR may add only this dated record, its generated index (`docs/acceptance/index.md`), the decision-log row (`docs/decisions/owner-decisions.md`), and attempts-ledger entries (`data/evaluation/coding-agent-attempts.jsonl`) recorded through the `#1128` freeze. Verify zero diff in `harness/`, `tools/`, `native/`, `schemas/`, `web/`, and `docs/player-guide.md`, including unchanged native and root dependency pins and `data/curator/`. For such a docs, decision-log, and ledger-only advance, record the new exact `source_commit`, re-run offline package validation, and re-hash the package at that clean checkout. Any code, schema, native, dependency, route configuration, or guide change before launch requires an explicitly renewed and re-verified freeze before execution. [Campaign package validator](../../tools/campaign_package.py) · [Development-first delivery](../workflows/development.md#development-first-delivery)

At the exact launch SHA, the lead builds `.runtime/computer-builds/<launch_sha>/bridge.dylib` via `tools/build_computer.py` with `--resources "$PWD/.runtime/Cataclysm.app/Contents/Resources"` and `--output "$PWD/.runtime/computer-builds/<launch_sha>"`, reusing the prepared windowed CDDA binary/wrapper. Exercise compiled native delivery, pipeline behavior, and lock lifetime once on the frozen launch commit and retain the results as `qual-native`, `qual-pipeline`, and `qual-lock`. Record the launch SHA, bridge digest, qualification results, and package inputs. Before Admission 1 launches, the lead commissions a cross-family clean-context review (`codex` / `gpt-6.2-astra` High) of the unlaunched Admission 1 package, exact route and runner config, build qualifications, and clean initial userdir, resolving any blocking findings before launch. [Build procedure](../setup.md#explicit-native-stages) · [Native acceptance](../operations/native-acceptance.md) · [Model routing](../operations/model-routing.md) · [Supervised launch](../operations/campaign-supervision.md#freeze-launch-and-inspect)

The `#1115` world Farmington Hills was archived to `.runtime/archive/save-Farmington-Hills-1115/`. Before Admission 1, the lead archives any remaining carryover files from `.runtime/user/` (such as `achievements/`, `templates/`, `cache/`, `graveyard/`, `memorial/`, `config/lastworld.json`, or `config/debug.log`) while preserving prepared `config/options.json` and verifies `.runtime/user/save/` is empty. Start an unseen world with default rules and the standard `S2` build, Evacuee / Shelter / Survivor, unmodified `8/8/8/8`, zero gameplay traits, zero starting skills, and the default `story_teller` pool. Use `wave2-validation-1128` as both the world and lineage package label. The player chooses the survivor name and remaining setup details. The prepared windowed wrapper uses the explicit project userdir and the lock from the launch checkout. Freeze active options and check the configured point pool, windowed mode, and autosave settings before launch. Start with empty `delivered-knowledge/5`, `player-source-index/1`, and `player-working-state/1`, and a fresh lineage-specific `curator-knowledge/6` store under `.runtime/knowledge/wave2-validation-1128/cdda`. [Campaign procedure](../operations/campaign-run.md#freeze-delivered-knowledge)

## Frozen Admission 1 and Admission 2 prompt

Both admissions use the exact UTF-8 text below, including the final newline, retained byte for byte from `#1104` and `#1115`. Its SHA-256 is `5ecb1f95ecfbda8ab2d6a63e79eb895094f6229dcf3cc582fcef27acab8af03e`. CLI Resume copies the predecessor's `prompt.txt` byte for byte. Historical reads, origin extractions, and spontaneous paraphrases arise naturally from play or curation with zero synthetic triggers. [#1115 frozen prompt](2026-12-01-wave2-live-validation-freeze-and-price-1115.md#frozen-admission-1-and-admission-2-prompt) · [Resume package writer](../../tools/campaign_resume.py)

```text
Your assignment is one fresh world with default world rules and a custom Survivor in Evacuee, starting at Shelter, using a standard character build: keep the default Survivor selection on the Points tab (in this CDDA build the default story-teller Points tab shows Survivor with no enforced numeric point limits, which is expected), keep baseline stats unmodified at 8/8/8/8, add no starting skills beyond the chosen scenario and profession, choose zero traits so the Summary build ratings stay average/underpowered (never overpowered), and do not use Freeform or an Overpowered build. Choose the survivor's name and all remaining setup options yourself. If you are the first actor on the opening admission of this fresh lineage, the operator has verified that it starts with no saved world or survivor. Observe the current screen and begin the assigned setup from the menu you see. On a resumed admission, observe the current screen and continue the same survivor from the saved checkpoint. If you have a sealed report from a predecessor in this session, observe first and use the report as fallible context to continue the same game or its unfinished setup. If the screen conflicts with the assignment and you cannot establish how to continue, stop and report what you see.

On the title screen, inspect the New Game submenu if it is already open. If you change menus or move a selection during title-screen setup, read the returned view before sending a confirmation. Confirm Custom Character only after a returned view visibly highlights it. During loading or an ambiguous transition, observe before entering another command. In the editor, keep the default Survivor selection on the Points tab, choose Evacuee, Survivor and Shelter, keep stats at 8/8/8/8, starting skills unchanged from the scenario and profession, and zero traits, and confirm the editor Summary ratings stay non-overpowered (not Freeform or Overpowered). Read back the accepted scenario, profession, location, stats, traits and Summary build rating in the editor before starting play. Inspect any confirmation view before accepting it. If an assigned choice remains unclear, observe again and stop if it cannot be verified. Once play opens, verify the displayed survivor name, starting setting and in-game clock using ordinary observations.

Establish a sustainable place to work and sleep. Make useful progress on survival, camp, replenishment or exploration needs and resume useful work after rest and waking (with or without an alarm) when feasible. You choose all actions, routes, objectives and timing. Let actual survival, observed needs and environmental constraints govern your schedule. When an earlier observation or curated memory item matters to a real choice, verify it against the current view and report its source, applicable condition, practical alternatives and observed result. Obtain a visible survivor name and in-game clock near a useful milestone when feasible. End when required by safety, lack of a feasible path or the host.

Before ending, capture the displayed survivor name, exact in-game clock and an unrelated persisted detail for Save. Use ordinary Save to title, then separately Quit the application normally. Report the world, survivor, starting build/rating, saved clock, observed progress, daily needs status, uncertainty and next useful objective. Keep Save, native exit and delivery acknowledgement distinct. Collect an uncertain operation on its original ID. Do not replay it.
```

## Frozen package and routes

### Campaign manifest

The following JSON fixes the admission parameters. Replace only the admission label with the actual index `1..N` (maximum four). Complete the manifest with the actual session ID, clean launch `source_commit`, and exact file maps, executable, library, initial options, shared lock, player store, adapter argv, and selected loopback port. Freeze `context.txt` from the hashed player guide. Hold the reflection object identical in `manifest.json` and `route.json`. [Campaign package contract and construction](../operations/campaign-run.md)

```json
{
  "schema": "campaign-run/15",
  "live_knowledge_updates": true,
  "labels": {
    "arm": "wave2-validation",
    "start": "S2",
    "scenario": "Evacuee / Shelter / Survivor",
    "world": "wave2-validation-1128",
    "lineage": "wave2-validation-1128",
    "admission": 1
  },
  "context": {"ruleset": "standard"},
  "effort": "medium",
  "spend_limit_usd": "5.50",
  "reflection": {"every_decisions": 20, "max_requests": 12, "spend_cap_usd": "0.75", "timeout_seconds": 60},
  "host_seconds": 1800,
  "total_host_seconds": 4200,
  "wall_seconds": 4800,
  "max_hosts": 2,
  "ending_reserve": {"usd": "1.25", "seconds": 180, "inputs": 128, "requests": 128, "frames": 96, "frame_bytes": 201326592},
  "limits": {"max_inputs": 6000, "max_requests": 10000, "max_frames": 1500, "max_bytes": 2147483648}
}
```

### Player and asynchronous reflection

The frozen `player-host/14` route uses `openai/gpt-6.1-terra`, medium, on OpenRouter `default`. Both the allowlist and preference order are `openai → azure`, with `allow_fallbacks: false`. The `#1102` image peak and eviction block are `39/20`. [Current model decision](../decisions/owner-decisions.md#current-player-model-and-effort-stay) · [Default-tier decision](../decisions/owner-decisions.md#development-runs-use-current-default-route) · [#1102 image replay](2026-11-30-player-host-image-pressure-calibration-1102.md)

```json
{
  "api_key_env": "OPENROUTER_API_KEY",
  "context_cut": {
    "high_mark": 60000,
    "low_mark": 20000,
    "min_free": 10
  },
  "context_image_block": 20,
  "context_reserve_tokens": 32768,
  "endpoint_costs": {
    "azure": {
      "cacheRead": 0.05,
      "cacheWrite": 1.25,
      "input": 1,
      "output": 5
    },
    "openai": {
      "cacheRead": 0.05,
      "cacheWrite": 1.25,
      "input": 1,
      "output": 5
    }
  },
  "max_context_images": 39,
  "model": {
    "api": "openai-completions",
    "baseUrl": "https://openrouter.ai/api/v1",
    "compat": {
      "maxTokensField": "max_tokens",
      "openRouterRouting": {
        "allow_fallbacks": false,
        "only": [
          "openai",
          "azure"
        ],
        "order": [
          "openai",
          "azure"
        ],
        "require_parameters": true
      },
      "supportsDeveloperRole": false,
      "supportsReasoningEffort": true,
      "supportsStore": false,
      "supportsStrictMode": false,
      "supportsUsageInStreaming": true,
      "thinkingFormat": "openrouter"
    },
    "contextWindow": 262144,
    "cost": {
      "cacheRead": 0.05,
      "cacheWrite": 1.25,
      "input": 1,
      "output": 5
    },
    "id": "openai/gpt-6.1-terra",
    "input": [
      "text",
      "image"
    ],
    "maxTokens": 16384,
    "name": "GPT-6.1 Terra via OpenRouter openai/azure failover (player)",
    "provider": "openrouter",
    "reasoning": true,
    "thinkingLevelMap": {
      "medium": "medium"
    }
  },
  "reflection": {
    "every_decisions": 20,
    "max_requests": 12,
    "spend_cap_usd": "0.75",
    "timeout_seconds": 60
  },
  "request_timeout_seconds": 60,
  "schema": "player-host/14",
  "service_tier": "default",
  "spend_limit_usd": "5.50",
  "unpriced_request_usd": "0.4096"
}
```

The rate-derived bound is `(262144 × 1.25 + 16384 × 5) / 1000000 = $0.4096`. Package validation requires `0 < 0.75 < 5.50` and `0.75 >= 0.4096`. The ending reserve satisfies `1.25 >= 0.4096` and `1.25 + 0.4096 < 5.50`. Initial driver headroom for the reflection sub-cap is `max_safe_subcap = 5.50 - 0.4096 - 1.25 = 3.8404 >= 0.75`. The host additionally reserves room for a foreground attempt and the ending reserve before dispatching a reflection. On handoff, the driver deducts all prior reported player and reflection spend plus `unpriced_requests × 0.4096` from the admission limit, deducts reflection attempts and reflection exposure from the sub-cap counters, clamps the successor's reflection cap to safe headroom, and disables reflection when fewer than one bound or zero attempts remain (`R-OVERSPEND`). [Package validator](../../tools/campaign_package.py) · [Actor driver](../../tools/campaign_player.py) · [Reflection contract](../contracts/player-host.md#reflection)

### Live curator and optional boundary grooming

The `terra` arm selects `openai/gpt-6.1-terra` at medium effort and pins `openai/flex` with fallbacks disabled. Use `40/60` cadence and `#1068`'s tuned hygiene. Hygiene draws from the `$2.00` live-curator cap. With `#1125` merged, an eligible ordinary HTTP 429 may retry once inside the curator host and recover without exiting, whereas an unrecovered HTTP 429 or a qualifying HTTP 200 SSE `429 rate_limit_exceeded` stream error exits the curator host with code `76` (`flex-capacity-deferred`), keeping the proxy settled and unrevoked so the runner backs off and retries within its deferral limit without premature permanent failure. [Curator route decision](../decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027) · [Tracked arms](https://github.com/CVX-Hull/enactive/blob/db026f95/data/curator/shadow-arms.json) · [Runner configuration](../../tools/curator_host/live_runner.py)

```json
{
  "schema": "curator-runner-config/2",
  "knowledge_root": ".runtime/knowledge/wave2-validation-1128/cdda",
  "arm": "terra",
  "service_tier": "flex",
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

Optional boundary grooming uses the same arm and tier after an admission closes, only when grooming is needed (or selected as a bounded post-admission verification), at least `$0.50` remains uncommitted under the `$1.00` campaign grooming cap, and the full frozen grooming wall allowance (`1,800 s` default) fits before the 48-hour campaign deadline (`now + 1800 s <= campaign_deadline_utc`): `python -m tools.curator_host.groom --run RUN --config CONFIG --out OUT --cap-usd 0.50`. If the just-closed admission published nothing (even when an earlier admission published `vN > v0`), `groom.py` legitimately returns exit `0` with `status: "skipped"`, `reason: "no-published-admission"`, and `cost_usd: "0"`. Under `#1127`, a Flex capacity deferral during boundary grooming records `status: "failed"`, `reason: "flex-capacity-deferred"`, and exit code `1`. Charge its `curator-boundary-grooming/2` summary to the admission. [Boundary grooming procedure](../operations/curator-hosts.md#post-admission-boundary-grooming)

## Pricing and continuation

| Spend component | Per-admission allocation |
| --- | ---: |
| Play and async reflection (sub-cap included) | $5.50 |
| Additional in-flight player allowance | $0.4096 |
| Live curator, including interleaved hygiene | $2.00 |
| Optional boundary grooming | $0.50 |
| **Total** | **$8.00 configured, $8.4096 with in-flight allowance, rounded up to $8.50 for planning** |

The observed two-admission historical anchors are **$4.08333385** in `#1115` (`$3.85128385` play and reflection plus `$0.232050` conservative curator charges, with live curator stopped at `v0`) and **$4.663572650** reported / **$4.826387650** conservative in `#1104` (including `$0.661837250` reported live curator across `v0`→`v17` plus hygiene). With live curation active across both admissions and optional boundary grooming, expected two-admission actual spend is **$4.00–$7.50**. The conservative `$8.50` planning floor and `$36.00` hard three-lane aggregate bound still govern admission.

The planned path is Admission 1 and one clean CLI Resume into Admission 2. Admissions 3 and 4 are contingency continuations on the same living, cleanly closed lineage, solely when a **required** closure criterion (live `vN > v0` publication, a covered `#1118` cut with `uncovered_turns: 0`, a verified Resume carrying `vN > v0` with at least one evidenced delivered-knowledge premise transition, or a usable live reflection) remains unexercised after the preceding admission. Never launch a contingency admission solely to chase an optional naturally triggered event (such as an upstream Flex 429, natural `history_*` read, origin extraction, debug modal, or boundary grooming). Four complete `$8.50` planning allocations fit at `$34.00`. The exact four-admission worst-case bound with the `$1.00` campaign grooming cap is `4 × ($5.50 + $0.4096 + $2.00) + $1.00 = $32.6384`. The authorization is the **$36.00 hard three-lane aggregate cap** (strictly under the owner's `< $40.00` Option A pre-approval ceiling), covering at most four admissions and expiring 48 wall-clock hours after the first launch, with zero rollover on closure or expiry. The owner-managed provider key credit limit remains the account-level billing cap. [Finite owner decision](../decisions/owner-decisions-archive.md#wave2-fresh-world-live-validation-approved-1128) · [C-SPEND](../controls.md) · [Budget delegation](../operator-permissions.md#finite-gameplay-budget-delegation)

For each closed admission, count reported player and reflection charges plus `$0.4096` for each reconciled unpriced attempt. For live curator and grooming, Resume counts the proxy closing snapshot plus pending reservations (`spent_snapshot_usd + pending_reserved_usd`) whenever a valid closing ledger snapshot exists; when a started proxy lacks a valid closing snapshot or readable ledger, manual operator accounting conservatively charges its full recorded allocation (and Stop Rule 2 still halts further admissions on any incomplete accounting). Missing or unreadable receipts block further admission. For an incomplete player receipt, seal the explicit upper bound using `--record-upper-bound` (`max(reported_usd, $5.50) + $0.4096`) and record the fault under Stop Rule 2.

Let `campaign_spent` be the sum of the charged exposures across closed admissions, and `largest_admission_so_far` be the largest of their three-lane totals. Before Admission 1, both are zero. Admit the next admission only with complete accounting and if both rules hold:

1. `campaign_spent + max($8.50, largest_admission_so_far) <= $36.00`
2. `actual_provider_subtotal + 2 × largest_admission_so_far <= $36.00`, where `actual_provider_subtotal` is settled provider-reported spend across all three lanes.

Check that remaining grooming allocation (`<= $1.00` total) and the full `1,800 s` grooming wall allowance (`now + 1800 s <= campaign_deadline_utc`) fit before starting any boundary grooming request.

## Execution boundaries and stop rules

At Admission 1, launch the prepared and qualified package with `python -m tools.campaign_supervision --run RUN --curator-runner CONFIG`. Observe live play through the updated `#1129` read-only spectator (`spectator-view/4`) and verify ADR 008 isolation. The lead may request ordinary finish-up using `python -m tools.campaign_resume request-stop --run RUN` once verified play, live curator publication (`vN > v0`), and an orderly save are feasible (giving natural actor handoff and covered context cuts time to occur within the frozen limits). Keep the sealed closure and unchanged fingerprint before building Admission 2:

```sh
python -m tools.campaign_resume resume \
  --run "$predecessor" --out "$successor" \
  --persistence-mode native-exit-zero \
  --knowledge-root .runtime/knowledge/wave2-validation-1128/cdda \
  --curator-config "$runner_config" --curator-cap-usd 2.00 \
  --spend-limit-usd 5.50 --envelope-cap-usd 36.00 \
  --max-admissions 4 --deadline-utc "$campaign_deadline_utc" \
  --host-seconds 1800 --total-host-seconds 4200 --wall-seconds 4800
```

Set `campaign_deadline_utc` to 48 hours after the first launch and reuse that exact value for every continuation. Supply `--grooming PATH` for each charged grooming result and `--prior-runs PATH [PATH ...]` for any additional charged admission outside the auto-discovered lineage. Verify the resumed config bytes, pinned knowledge version (preferring `vN > v0`; if A01 closed cleanly with verified play and save while the curator remained at `v0`, Resume may still validly pin `v0` for A02 so A02 can publish `vN > v0` and A03 can exercise Resume over `vN > v0` if spend and stop rules hold), disclosure of any uncovered tail operations, and Board digest before launching the next admission. Stop immediately once all **required** prospective closure criteria pass (do not launch contingency admissions for absent optional triggers such as upstream 429s, natural `history_*` reads, or boundary grooming).

1. **Envelope, admission, or expiry cap.** Stop when the next eligible admission cannot fit either spend rule, the fourth admission closes, or 48 hours elapse. Unused money expires with zero rollover.
2. **Custody, accounting, fingerprint, or Resume closure fault.** Stop on lost or uncertain custody, a missing, incomplete, or conflicting receipt, a lock-bound fingerprint mismatch, failed native closure, or a refusal or mismatch in clean Resume. Preserve all receipts, partial evidence, and conservative exposure.
3. **Character death.** Stop this lineage and retain evidence and spend.
4. **Opening admission without verified play and save.** Seal before Admission 2 if Admission 1 ends without verified play or a verified Save and Quit.
5. **Emergency Pause.** If a stop-rule fault occurs while custody is active, use terminal Emergency Pause, record the reason, and preserve the evidence. An emergency-paused package is terminal and cannot supply a clean Resume.

## Prospective acceptance

Score each exercised check against sealed evidence. A violated invariant is a **Fail**. Record each missing natural opportunity as **Unexercised**, separately from verified behavior in the same row. Closing `#387` and `#136` required core (`campaign-136-core-closure-scope`) requires **Pass** on all six **required** criteria below with zero unresolved **Fail** rows:

1. Live `curator-knowledge/6` (`vN > v0`) and `curator-fact/7` publication, `validate_snapshot` `0` errors, and `#1120` hygiene compliance across the exercised store.
2. At least one covered `#1118` context cut (`type: "context-cut"`, `outcome: "cut"`, eligible `covered_through_operation_id`, `uncovered_turns: 0`) after coverage advances.
3. Non-empty Strategic Board continuity across context cuts and verified CLI Resume (inside-admission actor handoff was already live-verified in `#1104` and `#1115`; if reached in `#1128`, it is verified and scored, and if an admission finishes cleanly in one actor slice, handoff is recorded as Unexercised without blocking closure).
4. `#1113` `0 s` post-Resume reload (`rewound: false`, `normal_native_exit_zero: true`) **and** at least one carried Board reference with an evidenced before/after delivered-knowledge premise transition (`ok`/`uncertain`/`stale`) across a verified Resume adopting `vN > v0` (if zero premise transitions occur across Resume, mark this criterion Unexercised and keep `#387`/`#136` open; other specific transition directions not encountered may remain Unexercised).
5. `#1114`/`#1119` usable live async reflection (`applied` or canonical `unchanged`), prompt cache measurement, and `R-OVERSPEND` spend isolation (`spend_complete: true`).
6. Custody, 1:1 input provenance, independence, standard `S2` build, and live read-only `#1129` spectator observation.

Optional naturally triggered sub-checks — upstream Flex HTTP 429 / HTTP 200 SSE `429` deferral handling, natural `history_*` reads, `derived_from_history` extractions, spontaneous paraphrases, 16-image cap selection, dated synthesis edges, native debug modal classification, and optional `#1127` boundary grooming — are scored strictly when exercised and recorded honestly as **Unexercised** (without blocking closure or triggering paid retries) if not encountered naturally.

| Check | Pass evidence | Fail evidence | Unexercised |
| --- | --- | --- | --- |
| Live `curator-knowledge/6` (`vN > v0`), `curator-fact/7`, and `#1120` hygiene *(required)* | At least one live curator window publishes `vN > v0` (`curator-knowledge/6` with `curator-fact/7` records), `validate_snapshot` reports `0` errors, and corresponding `delivered-knowledge/5` versions adopt and deliver during play and across Resume. Keyed `state` `valid_from` aligns with the earliest frame proving the reading, and on a `changed` transition closes the prior reading at that boundary; conditional facts carry grounded `when` conditions; at the 16-image cap, state changes/inventory/combat injury/healing/final status are prioritized; dated synthesis edges carry contemporaneous `use_citations`; if a native debug modal appears, the evaluator classifies it as `mode: "prompt"` with zero abstention (distinct from `unknown` and ordinary loading). Record coverage watermark, remaining tail count, and any natural `history_id`/`history_key`/`history_topic` reads, `derived_from_history` extractions, or attributable spontaneous paraphrases (with closed trace redaction). If `#1127` boundary grooming runs, verify `curator-boundary-grooming/2` outcome (`completed` with `stale_records == 0`, legitimate `skipped/no-published-admission` at `$0`, or honest `failed`/`flex-capacity-deferred` exit `1` on Flex deferral). | Store stays at `v0` across the entire campaign, invalid snapshot, nonlinear publication, unsupported temporal alignment, missing prior-reading closure on a keyed `changed` transition, ungrounded `when` or synthesis citation, unsupported image selection at the cap, native debug modal misclassified as `unknown` or ordinary loading, falsely advanced watermark, leaked historical query/body, ungrounded origin extraction, or silent false completion on boundary-grooming Flex deferral. | Absent natural `history_*` reads, origin extractions, spontaneous paraphrases, conditional `when` facts, keyed `changed` transitions, 16-image cap pressure, dated synthesis, native debug modal, or optional boundary grooming (recorded individually). |
| `#1125` Flex HTTP 429 and HTTP 200 SSE `429` deferral handling *(optional if unexercised)* | Score ordinary HTTP 429 and HTTP 200 SSE `429 rate_limit_exceeded` separately: an eligible ordinary HTTP 429 may retry once inside the curator host and recover without exit `76` (leaving the SSE path unexercised), while an unrecovered HTTP 429 or a qualifying HTTP 200 SSE `429 rate_limit_exceeded` exits `76` (`flex-capacity-deferred`), keeps the proxy settled and unrevoked (`revoked: false`, `settled: true`), lets the runner back off and recover (or stop cleanly at `flex_deferral_limit`), surfaces `response_error` in `#1129` spectator detail when present upstream, and excludes any deferred hygiene session from `hygiene_failed`. | HTTP 200 SSE `429` revokes the proxy or causes premature permanent curator failure, a deferred hygiene pass is counted in `hygiene_failed`, or a present upstream SSE error is dropped from spectator session detail. | Zero upstream `429` responses (or ordinary HTTP 429 recovery only, leaving SSE `429` unexercised; or no hygiene session deferred, leaving deferred-hygiene exclusion unexercised). Offline `#1125` fault-injection tests remain the deterministic lane. |
| Covered `#1118` context cuts *(required)* | At least one applied covered context cut (`type: "context-cut"`, `outcome: "cut"`, eligible `covered_through_operation_id`, `uncovered_turns: 0`) executes after curator coverage advances (`vN > v0`), preserving active Board goals and advancing cleanly; any pre-submission `submission: "none"` error blocks neither subsequent covered cuts nor `#1037` fallback; genuine `unknown` delivery retains its barrier. | A cut fails or stalls when host contract pressure and eligible coverage require one, a `submission: "none"` error jams an eligible cut, or a cut crosses a genuine unknown-delivery barrier. | No cut pressure opportunity arose after coverage advanced (keep `#387`/`#136` open; contingency eligible under continuation rules), or absent `submission: "none"` error, `#1037` uncovered fallback, or genuine unknown-delivery barrier (marked separately). |
| `#1113` `0 s` reload and delivered-knowledge premise transitions across Resume *(required)* | Resumed actor receives verified-closure framing, observes current screen, reassesses any predecessor-only shutdown blocker, reloads the saved survivor with exact name, unrelated persisted detail, and **0 s** boundary clock (`rewound: false`, `normal_native_exit_zero: true`), and continues active goals. At least one carried Board reference shows an evidenced before/after delivered-knowledge premise transition (`ok`/`uncertain`/`stale`) across a verified Resume adopting `vN > v0`, consistent with adopted `delivered-knowledge/5` and sources. | Incorrect closure framing, replayed input, predecessor blocker preventing play, lost active objective, saved/reloaded mismatch, or Board premise status inconsistent with adopted `delivered-knowledge/5` / sources. | Absent carried shutdown blocker, or absent specific transition directions beyond the evidenced Resume transition. If zero premise transitions occur across Resume, mark this row Unexercised and keep `#387`/`#136` open. |
| Non-empty Strategic Board continuity *(required)* | Player-authored goals and situation in `player-working-state/1` advance cleanly across context cuts (verifying `version` and `cut_count` progression, retained active goals/situation, and `working-state-commit` SHA-256 agreement per cut), carry byte for byte across inside-admission `player_handoff` if reached (predecessor-final bytes matching successor-opening bytes and host `handoff.working_state_sha256`), and carry byte for byte across clean CLI Resume (`player_finish.working_state_sha256` in `receipt.json` and `watch-terminal.json` matching `working-state-provenance.json`, final Board bytes, `campaign-resume-summary/2`, and successor `manifest.json`). `harness/application.py` and `player-handoff-context/2` remain Board-free. | State lost, mutated outside accepted transitions, mismatched bytes or digest at its own boundary, or structured Board fields in the harness handoff packet. | Inside-admission actor handoff if an admission closes cleanly within one actor slice (already live-verified in `#1104` and `#1115`). |
| Async reflection, cache reuse, and `R-OVERSPEND` isolation (`#1114`, `#1119`) *(required)* | At least one usable live reflection (`applied` or canonical `unchanged`), zero opaque rejections, closed `working-state-reflection-diagnostic` subcode on any discard, measured reflection cache-hit rate reported against `#1104` (`7.95%`) and `#1115` (`96.30%`), 1:1 request/cost join by ID and `purpose`, reconciled cross-actor spend and unpriced exposure, `spend_complete: true`, and zero post-settled events. | Zero usable reflections among completed forks, opaque rejection, unmatched request/cost, wrong purpose, cap/reserve breach, late event/commit, or incomplete settlement. | Absent reflection trigger, absent unpriced reflection attempt, or absent handoff for successor suppression. |
| Custody, independence, standard `S2` build, and `#1129` live spectator *(required)* | Visible standard `S2` build (`8/8/8/8`, zero traits, zero extra skills, non-overpowered ratings), 100% 1:1 delivered input provenance to player operations, zero lead inputs/hints, `custodian_terminal`, `normal_native_exit_zero: true`, lock-bound `userdir-fingerprint/1` verified at Resume, and `#1129` spectator observed live read-only with zero control interference. | Any standard-build, provenance, independence, closure, fingerprint, or ADR 008 read-only/Pause violation. | None expected on an eligible 2-admission campaign. |

## Offline verification

An offline verification script extracted the exact prompt and three JSON blocks above from this freeze record at baseline `fdb3c4673597c6463bc61e10cab83db5701e321f` and exited with code `0`. It verified the prompt byte for byte against `#1104`/`#1115`, verified `docs/player-guide.md`'s digest, ran the tracked Node `player-host/14` `validate` mode against the extracted `route.json` and sealed `mcp-template.json`, verified initial and successor reflection allowance and unpriced disablement via `campaign_player._effective_reflection`, parsed the frozen `curator-runner-config/2` via `live_runner.read_config`, and confirmed `.runtime/user/save/` is empty with `.runtime/archive/save-Farmington-Hills-1115/` intact.

```text
PASS baseline fdb3c4673597c6463bc61e10cab83db5701e321f, clean Git status
PASS player-guide.md SHA-256 a836d5f005eaf1a6de6b94b8b161cb896555d853bbaa3fa5af16b3131143b962
PASS shared prompt matches #1104/#1115 byte for byte, SHA-256 5ecb1f95ecfbda8ab2d6a63e79eb895094f6229dcf3cc582fcef27acab8af03e
PASS real Node player-host/14 validate on extracted route.json and mcp-template.json
PASS _effective_reflection, bound $0.4096, initial safe headroom $3.8404, 12 requests / $0.75
PASS _effective_reflection, synthetic successor 9 requests / $0.46, unpriced case disabled
PASS live_runner.read_config, curator-runner-config/2, $2.00 cap, 40/60 cadence, exact #1068 hygiene, Terra medium / openai/flex
PASS prepared .runtime/user/save/ is empty, save-Farmington-Hills-1115 archive directory exists
```

Native build qualification (`qual-native`, `qual-pipeline`, `qual-lock`) and cross-family prelaunch review (`codex` / `gpt-6.2-astra` High) are launch checkpoints for the lead after this freeze PR merges onto `main`. The live acceptance checks above remain prospective.
