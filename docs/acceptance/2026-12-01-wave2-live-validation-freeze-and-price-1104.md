---
owner: lead
status: historical
kind: measurement
date: '2026-12-01'
scope: '$0 offline candidate freeze, pricing and prospective acceptance for fresh-world Wave 2 live validation (#1104) at 7176d2c6 under campaign-run/15 and player-host/14, with a finite $36.00 three-lane envelope'
---

# Fresh-world Wave 2 live validation freeze and pricing (#1104)

## At a glance

- The candidate freeze spent **$0**. It launched CDDA zero times, sent zero provider requests and made zero changes to `.runtime/user/` or `.runtime/evidence/`.
- The planned live campaign is one unseen standard-build `S2` lineage with an opening admission and one clean CLI Resume. The owner pre-approved a frozen worst-case aggregate strictly below $100.00. The **$36.00 hard three-lane campaign envelope** satisfies that condition, expires 48 hours after launch and allows up to four admissions with zero rollover. [Owner decision](../decisions/owner-decisions.md#wave2-fresh-world-live-validation-approved-1104)
- The live question is whether the Strategic Board, asynchronous reflection and temporal knowledge work across real play boundaries with verified custody and spending. The [#1103 No-Go](2026-12-01-admission-tail-coverage-and-vitals-1103.md#catch-up-options-and-feasibility-verdict) leaves the published coverage watermark and explicit incomplete-tail disclosure in place for this campaign.

[Issue #1104](https://github.com/CVX-Hull/enactive/issues/1104) · [Parent outcome #136](https://github.com/CVX-Hull/enactive/issues/136) · [Related curator outcome #387](https://github.com/CVX-Hull/enactive/issues/387) · [#1084 reference run](2026-11-29-post-wave-s2-live-validation-1084.md) · [#1056 freeze and accounting reference](2026-11-27-fresh-world-live-validation-freeze-and-price-proposal-1056.md)

## Candidate and launch checkpoint

The frozen baseline is `main` at `7176d2c64a372981c5145b4bb233fdcdf1c99c42`. The file on disk, `docs/player-guide.md`, has SHA-256 `6aa7d74c7033309a4a8ba029568e5e6beaea99ecb34452eb9ce9440f69de7bb0`.

Before Admission 1, the lead inspects the full diff from that baseline to the clean launch `HEAD`. The freeze PR may add only the dated record, its generated index, the decision-log row and the #1103 final-review and #1104 freeze/review attempts ledger rows. Verify zero diff in `harness/`, `tools/`, `native/`, `schemas/` and `docs/player-guide.md`, including unchanged native and root dependency pins and `data/curator/`. For such a docs, decision-log and ledger-only advance, record the new exact `source_commit`, re-run the offline validation and re-hash the package at that clean checkout. Any code, schema, native, dependency, route configuration or guide change before launch requires an explicitly renewed and re-verified freeze before execution. [Campaign package validator](../../tools/campaign_package.py) · [Development-first delivery](../workflows/development.md#development-first-delivery)

At the exact launch SHA, the lead builds `.runtime/computer-builds/<launch_sha>/bridge.dylib` via `tools/build_computer.py` with `--resources "$PWD/.runtime/Cataclysm.app/Contents/Resources"` and `--output "$PWD/.runtime/computer-builds/<launch_sha>"`. Exercise compiled native delivery, pipeline behavior and lock lifetime. Retain the results as `qual-native`, `qual-pipeline` and `qual-lock`. Record the launch SHA, bridge digest, qualification results and package inputs. The lead runs the pre-launch Astra package review on the unlaunched Admission 1 package, exact route and runner config, build qualifications and clean initial userdir, and resolves blocking findings before launch. [Build procedure](../setup.md#explicit-native-stages) · [Native acceptance](../operations/native-acceptance.md) · [Supervised launch](../operations/campaign-supervision.md#freeze-launch-and-inspect)

Before Admission 1, the lead archives any leftover `.runtime/user/` templates, saves or other carryover into `.runtime/archive/` and verifies that `.runtime/user/save/` is empty. Start an unseen world with default rules and the standard `S2` build, Evacuee / Shelter / Survivor, unmodified `8/8/8/8`, zero gameplay traits, zero starting skills and the default `story_teller` pool. Use `wave2-validation-1104` as both the world and lineage package label. The player chooses the survivor name and remaining setup details. The prepared windowed wrapper uses the explicit project userdir and the lock from the launch checkout. Freeze the active options and check the configured point pool, windowed mode and autosave settings before launch. Start with empty `delivered-knowledge/5`, `player-source-index/1` and `player-working-state/1`, and a new lineage-specific `curator-knowledge/6` store. [Campaign procedure](../operations/campaign-run.md#freeze-delivered-knowledge)

## Frozen Admission 1 and Admission 2 prompt

The two sealed #1084 `run/prompt.txt` files have identical bytes (SHA-256 `384fd5b74ded7fc81d7fa5f6fffdf953c6483e6fd19acefcf7f0e9523458943c`). Change the rest wording in the shared prompt from “after natural rest and waking when feasible” to “after rest and waking (with or without an alarm) when feasible”. Both admissions use the exact UTF-8 text below, with a final newline. Resume copies `prompt.txt` byte for byte from the predecessor. The prompt also makes the opening-admission condition explicit and gives the resumed actor a separate instruction to observe and continue the same survivor. The prompt gives the player control of timing and the choice to set an alarm. It contains zero `player_agenda` wording and assigns zero historical reads or origin extractions. Any such events must arise from play or curation. [#1084 Admission 1 seal](../../data/evidence/post-wave-s2-validation-1084-admission-01.sha256) · [#1084 Admission 2 seal](../../data/evidence/post-wave-s2-validation-1084-admission-02.sha256) · [Resume package writer](../../tools/campaign_resume.py)

```text
Your assignment is one fresh world with default world rules and a custom Survivor in Evacuee, starting at Shelter, using a standard character build: keep the default Survivor selection on the Points tab (in this CDDA build the default story-teller Points tab shows Survivor with no enforced numeric point limits, which is expected), keep baseline stats unmodified at 8/8/8/8, add no starting skills beyond the chosen scenario and profession, choose zero traits so the Summary build ratings stay average/underpowered (never overpowered), and do not use Freeform or an Overpowered build. Choose the survivor's name and all remaining setup options yourself. If you are the first actor on the opening admission of this fresh lineage, the operator has verified that it starts with no saved world or survivor. Observe the current screen and begin the assigned setup from the menu you see. On a resumed admission, observe the current screen and continue the same survivor from the saved checkpoint. If you have a sealed report from a predecessor in this session, observe first and use the report as fallible context to continue the same game or its unfinished setup. If the screen conflicts with the assignment and you cannot establish how to continue, stop and report what you see.

On the title screen, inspect the New Game submenu if it is already open. If you change menus or move a selection during title-screen setup, read the returned view before sending a confirmation. Confirm Custom Character only after a returned view visibly highlights it. During loading or an ambiguous transition, observe before entering another command. In the editor, keep the default Survivor selection on the Points tab, choose Evacuee, Survivor and Shelter, keep stats at 8/8/8/8, starting skills unchanged from the scenario and profession, and zero traits, and confirm the editor Summary ratings stay non-overpowered (not Freeform or Overpowered). Read back the accepted scenario, profession, location, stats, traits and Summary build rating in the editor before starting play. Inspect any confirmation view before accepting it. If an assigned choice remains unclear, observe again and stop if it cannot be verified. Once play opens, verify the displayed survivor name, starting setting and in-game clock using ordinary observations.

Establish a sustainable place to work and sleep. Make useful progress on survival, camp, replenishment or exploration needs and resume useful work after rest and waking (with or without an alarm) when feasible. You choose all actions, routes, objectives and timing. Let actual survival, observed needs and environmental constraints govern your schedule. When an earlier observation or curated memory item matters to a real choice, verify it against the current view and report its source, applicable condition, practical alternatives and observed result. Obtain a visible survivor name and in-game clock near a useful milestone when feasible. End when required by safety, lack of a feasible path or the host.

Before ending, capture the displayed survivor name, exact in-game clock and an unrelated persisted detail for Save. Use ordinary Save to title, then separately Quit the application normally. Report the world, survivor, starting build/rating, saved clock, observed progress, daily needs status, uncertainty and next useful objective. Keep Save, native exit and delivery acknowledgement distinct. Collect an uncertain operation on its original ID. Do not replay it.
```

## Frozen package and routes

### Campaign manifest

The following JSON fixes the admission parameters. Replace only the admission label with the actual index `1..N` (maximum four). Complete the manifest with the actual session ID, clean source commit and exact file maps, executable, library, initial options, shared lock, player store, adapter argv and selected loopback port. Freeze `context.txt` from the hashed player guide. Hold the reflection object identical in `manifest.json` and `route.json`. [Campaign package contract and construction](../operations/campaign-run.md)

```json
{
  "schema": "campaign-run/15",
  "live_knowledge_updates": true,
  "labels": {
    "arm": "wave2-validation",
    "start": "S2",
    "scenario": "Evacuee / Shelter / Survivor",
    "world": "wave2-validation-1104",
    "lineage": "wave2-validation-1104",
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

The same time and actor limits in #1084 allowed natural `001 → 002` handoffs on both admissions. Actor 001 reached the host-timeout notice and handed off at 1,632.0 s and 1,744.9 s respectively. These are opportunities to observe handoff on Wave 2, which remains subject to actual play and available resources. [#1084 timings](2026-11-29-post-wave-s2-live-validation-1084.md)

### Player and asynchronous reflection

The frozen `player-host/14` route uses `openai/gpt-6.1-terra`, medium, on OpenRouter `default`. Both the allowlist and preference order are `openai → azure`, with `allow_fallbacks: false`. The #1102 image peak and eviction block are 39/20. [Current model decision](../decisions/owner-decisions.md#current-player-model-and-effort-stay) · [Default-tier decision](../decisions/owner-decisions.md#development-runs-use-current-default-route) · [#1102 image replay](2026-11-30-player-host-image-pressure-calibration-1102.md)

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

The rate-derived bound is `(262144 × 1.25 + 16384 × 5) / 1000000 = $0.4096`. Package validation requires `0 < 0.75 < 5.50` and `0.75 >= 0.4096`. The ending reserve satisfies `1.25 >= 0.4096` and `1.25 + 0.4096 < 5.50`. Initial driver headroom for the reflection sub-cap is `max_safe_subcap = 5.50 - 0.4096 - 1.25 = 3.8404 >= 0.75`. The host additionally reserves room for a foreground attempt and the ending reserve before dispatching a reflection. [Package validator](../../tools/campaign_package.py) · [Actor driver](../../tools/campaign_player.py) · [Reflection contract](../contracts/player-host.md#reflection)

On handoff the driver deducts **all** prior reported player and reflection spend plus `unpriced_requests × 0.4096` from the admission limit. It also subtracts reflection attempts and reflection-only exposure (reported plus unpriced at the same bound) from the corresponding sub-cap counters, clamps the successor's reflection cap to its safe headroom and disables reflection if fewer than one bound or no attempts remain. Reflection is counted once in aggregate exposure. The isolation check covers `R-OVERSPEND`. [Actor driver](../../tools/campaign_player.py) · [Risk register](../risks.md)

### Live curator and optional boundary grooming

The `terra` arm selects `openai/gpt-6.1-terra` at medium effort and pins `openai/flex` with fallbacks disabled. Use 40/60 cadence and #1068's tuned hygiene. Hygiene draws from the live-curator cap. [Curator route decision](../decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027) · [Tracked arms](https://github.com/CVX-Hull/enactive/blob/db026f95/data/curator/shadow-arms.json) · [Runner configuration](../../tools/curator_host/live_runner.py)

```json
{
  "schema": "curator-runner-config/2",
  "knowledge_root": ".runtime/knowledge/wave2-validation-1104/cdda",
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

Optional boundary grooming uses the same arm and tier after the admission closes. Use `python -m tools.curator_host.groom --run RUN --config CONFIG --out OUT --cap-usd 0.50` only when needed and when the campaign grooming lane has at least $0.50 uncommitted under its $1.00 cap. Charge its `curator-boundary-grooming/2` summary to the admission. [Boundary grooming procedure](../operations/curator-hosts.md#post-admission-boundary-grooming)

## Pricing and continuation

| Spend component | Per-admission allocation | Per-admission forecast |
| --- | ---: | ---: |
| Play and async reflection (sub-cap included) | $5.50 | $2.00–$3.80 |
| Additional in-flight player allowance | $0.4096 | Included only in the exposure bound |
| Live curator, including interleaved hygiene | $2.00 | $0.50–$1.25 |
| Optional boundary grooming | $0.50 | $0.00–$0.20 |
| **Total** | **$8.00 configured, $8.4096 with in-flight allowance, rounded up to $8.50 for planning** | **$2.50–$5.25** |

The two-admission campaign forecast is **$5.50–$10.50**. It takes the top of the two-admission lane forecast and allows $0.50 above the sum of the lane minima for opening plus clean Resume. #1084 spent **$5.3973** ($5.39730310), with $4.23105010 in play, $1.16625300 in live curation and $0.00 in grooming. Its timed slices and observed spend inform this forecast. Wave 2 adds asynchronous reflection and changes what the player sees at boundaries. [#1084 observed spend and timing](2026-11-29-post-wave-s2-live-validation-1084.md)

The planned path is Admission 1 and one clean CLI Resume into Admission 2. Admissions 3 and 4 are contingency continuations on the same living, cleanly closed lineage, solely for a clean retry when a Board, handoff or Resume criterion is unexercised. Four complete $8.50 planning allocations fit at $34.00. The exact four-admission bound with the $1.00 campaign grooming cap is `4 × ($5.50 + $0.4096 + $2.00) + $1.00 = $32.6384`. This includes all three lanes and accounts for unpriced or unsettled exposure. The authorization is the **$36.00 hard three-lane aggregate cap**, including that exposure, and **$36.00 < $100.00** satisfies the owner's pre-approval condition. It covers at most four admissions and expires 48 wall-clock hours after the first launch, with zero rollover on closure or expiry. The owner-managed provider key credit limit is the account-level billing cap. [Finite owner decision](../decisions/owner-decisions.md#wave2-fresh-world-live-validation-approved-1104) · [C-SPEND](../controls.md) · [Budget delegation](../operator-permissions.md#finite-gameplay-budget-delegation)

For each closed admission, count reported player and reflection charges plus $0.4096 for each reconciled unpriced attempt. For live curator and grooming, Resume counts the proxy closing snapshot plus pending reservations (`spent_snapshot_usd + pending_reserved_usd`) whenever a valid closing ledger snapshot exists; when a started proxy lacks a valid closing snapshot or readable ledger, manual operator accounting conservatively charges its full recorded allocation (and Stop Rule 2 still halts further admissions on any incomplete accounting). Track provider-reported charges separately across all three lanes. Missing or unreadable receipts block further admission. For an incomplete player receipt, seal the explicit upper bound using `--record-upper-bound` and record the fault under Stop Rule 2. The player-only bound is `max(reported_usd, $5.50) + $0.4096`. Count curator and grooming separately. [Reference accounting](2026-11-27-fresh-world-live-validation-freeze-and-price-proposal-1056.md#accounting-and-continuation-rule-applied-before-every-admission) · [Resume accounting implementation](../../tools/campaign_resume.py)

Let `campaign_spent` be the sum of the charged exposures across closed admissions, and `largest_admission_so_far` be the largest of their three-lane totals. Before the first admission, both are zero. Start the next admission only with complete accounting and if both rules hold.

1. `campaign_spent + max($8.50, largest_admission_so_far) <= $36.00`
2. `actual_provider_subtotal + 2 × largest_admission_so_far <= $36.00`, where `actual_provider_subtotal` is settled provider-reported spend across the three lanes.

The lead applies the first rule before any launch, including Resume. The CLI's new-admission exposure is the new player limit plus the live-curator cap, so the lead's $8.50 planning floor also covers the next in-flight allowance and possible grooming. Check the remaining grooming allocation and expiry before any boundary request. [Resume accounting](../../tools/campaign_resume.py) · [Actual-spend admission rule](../operator-permissions.md#finite-gameplay-budget-delegation)

### Gemini API rate sensitivity (hypothetical)

Gemini 4 Argon paid Gemini Developer API list prices effective 1 December 2026, in USD per million tokens. The example uses 1 million uncached input tokens and 100,000 output tokens, including thinking, with no tool charges. [Google Gemini Developer API pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-4-argon)

| Hypothetical serving tier | Input | Output, including thinking | Example cost |
| --- | ---: | ---: | ---: |
| Standard | $4.00 | $20.00 | $6.00 |
| Flex | $2.00 | $10.00 | $3.00 |

The example only measures rate sensitivity at fixed volume. The authorized player, reflection, live curator and optional grooming all stay on the pinned `openai/gpt-6.1-terra` routes. A future model swap needs its own rate-derived request bound, measured workload and priced freeze. [Current player decision](../decisions/owner-decisions.md#current-player-model-and-effort-stay) · [Curator tier decision](../decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027)

## Execution boundaries and stop rules

At Admission 1, use the prepared and qualified package with `python -m tools.campaign_supervision --run RUN --curator-runner CONFIG`. The lead observes and can request ordinary finish-up using `python -m tools.campaign_resume request-stop --run RUN` when verified play and an orderly save are feasible. Give natural handoff time to occur within the frozen limits. The deciding player chooses gameplay actions and the timing of save. Keep the sealed closure and unchanged fingerprint before building any successor. [Supervised launch](../operations/campaign-supervision.md#freeze-launch-and-inspect) · [Clean stop and Resume](../operations/campaign-run.md#clean-stop-resume)

```sh
python -m tools.campaign_resume resume \
  --run "$predecessor" --out "$successor" \
  --persistence-mode native-exit-zero \
  --knowledge-root .runtime/knowledge/wave2-validation-1104/cdda \
  --curator-config "$runner_config" --curator-cap-usd 2.00 \
  --spend-limit-usd 5.50 --envelope-cap-usd 36.00 \
  --max-admissions 4 --deadline-utc "$campaign_deadline_utc" \
  --host-seconds 1800 --total-host-seconds 4200 --wall-seconds 4800
```

Set `campaign_deadline_utc` to 48 hours after the first launch and use that same value for every continuation. Supply one `--grooming PATH` for each charged grooming result, and `--prior-runs PATH [PATH ...]` for any additional admissions charged to the envelope outside the automatically discovered lineage. Verify the resumed config bytes, current pinned knowledge, disclosure of uncovered operations and Board digest in the resulting package before using the same supervised launch path. Resume pins the verified publication and discloses any uncovered operation count. Preserve any gap as incomplete coverage per #1103. [Resume CLI and coverage implementation](../../tools/campaign_resume.py) · [#1103 feasibility verdict](2026-12-01-admission-tail-coverage-and-vitals-1103.md#catch-up-options-and-feasibility-verdict)

1. **Envelope, admission or expiry cap.** End when the next eligible admission cannot fit either spend rule, the fourth admission closes, or 48 hours elapse. Start paid work only if its frozen allowance fits the remaining time and spend. Seal when the planned path and any eligible contingency are resolved. Unused money expires.
2. **Custody, accounting, fingerprint or Resume closure fault.** Stop on lost or uncertain custody, a missing, incomplete or conflicting receipt, a lock-bound fingerprint mismatch, failed native closure, or a refusal or mismatch in clean Resume. Preserve the receipts, partial evidence and conservative exposure. A closure fault ends this frozen run.
3. **Character death.** Stop this lineage and retain the evidence and spend.
4. **Opening admission without verified play and save.** Seal before Admission 2 if Admission 1 ends without verified play or a verified Save and Quit.
5. **Emergency Pause.** If a stop-rule fault occurs while custody is active, use terminal Emergency Pause, record the reason and preserve the evidence. An emergency-paused package is terminal and cannot supply a clean Resume. [Pause procedure](../operations/campaign-supervision.md#freeze-launch-and-inspect)

## Prospective acceptance

Score each exercised check against sealed evidence. A violated invariant is a **Fail**. Record each missing natural opportunity as **Unexercised**, separately from any verified behavior in the same row. Report individual boundaries, event counts and coverage limits. A campaign can establish verified continuity while natural history use remains unexercised. Full continuity qualification needs witnessed non-empty Board carry at all three boundaries and verified custody, spend and clean Resume. A clean reflection skip can verify its budget guard while leaving live fork completion unexercised.

| Check | Pass evidence | Fail evidence | Unexercised |
| --- | --- | --- | --- |
| Non-empty Strategic Board continuity | Player-authored goal and situation state in `player-working-state/1` carries across a context cut, inside-admission `player_handoff` and clean CLI Resume. Compare cut Board revisions and successor opening bytes to the appropriate committed state. At handoff, verify the host event's `working_state_sha256` against the actor-final Board and successor input. At Resume, match the final actor's `player_finish.working_state_sha256` in `receipt.json` and the embedded receipt in `watch-terminal.json` against `working-state-provenance.json`, exact final Board bytes, `resume-summary.json` (`campaign-resume-summary/2`) and the new manifest's `working-state.json` hash. `harness/application.py` and the `player-handoff-context/2` packet stay Board-free. The mechanically forwarded summary remains a fallible hint. | State lost, synthesized or changed outside accepted player-host transitions, mismatched bytes or digest, or structured Board state in the harness handoff packet. | Missing cut, handoff or clean Resume opportunity, or no naturally authored non-empty Board at a boundary. Identify the missing edge. |
| Async reflection and spend isolation | At least one observed clean fork outcome or clean skip or fence under `R-OVERSPEND`. Match each request and cost record by ID and `purpose` (`player` or `reflection`), including explicitly unpriced attempts. Confirm zero events after `settled`, cross-actor spend and unpriced exposure reconciliation, and `spend_complete: true`. | Unmatched cost or purpose, omitted prior exposure, cap or reserve breach, late event or commit, or incomplete settlement. | No reflection trigger, or no provider fork completion where evidence covers only a clean skip or fence. Mark successor reconciliation unexercised if no actor handoff occurred. |
| Premise transitions and behavioral continuity | Check eligible Board pins against the adopted live `delivered-knowledge/5` version and source evidence. Record observed transitions among `ok`, `uncertain` and `stale` and verify each matches the published premises and source availability. At each cut, handoff and Resume, measure elapsed wall time and decisions to the next verified useful action, whether and when the prior goal resumes, and justified retries with their observed reasons. | A premise transition conflicts with its evidence or expected status stays unchanged, or the trace shows unexplained loss of an active goal or an unjustified repeated action. | Tag each unseen transition or boundary and each metric with no eligible action or goal. Keep the measured intervals and denominators for exercised cases. |
| Temporal knowledge | Inspect a linear tagged `curator-knowledge/6` history with `curator-fact/7` records, `validate_snapshot` reporting 0 errors and corresponding `delivered-knowledge/5` publications. Count natural `player_knowledge_read` calls by `history_id`, `history_key` and `history_topic`, and natural `derived_from_history` origin extractions. Retain any eligible spontaneous paraphrase observed in natural play or curation with its exact trace reference, or record zero eligible cases. Verify telemetry and curator trace redaction against the closed shapes, and validate provenance for any origin extraction. Publish the actual coverage watermark and remaining tail count. | Invalid snapshot, nonlinear publication chain, falsely advanced watermark, leaked historical query or body, or ungrounded origin extraction. | Mark absent natural history reads and absent origin extractions individually **unexercised**. If no publication occurs, mark live temporal continuity unexercised. A separate recall measurement may be scoped only if natural reference cases support one. |
| Custody, independence and clean Resume | Verify the standard `S2` build from visible creation evidence and 100% 1:1 input provenance for delivered inputs with zero lead inputs or hints. Verify `custodian_terminal`, `normal_native_exit_zero: true` and the receipt-bound `userdir-fingerprint/1` captured under the lock and rechecked on Resume. Match visible saved and reloaded survivor, unrelated persisted detail and exact clock for **0 s** boundary continuity. | Standard-build, provenance, independence, closure, fingerprint, survivor, persisted-detail or clock check fails. | No eligible Resume boundary or no in-play inputs to score. Missing required opening play or save invokes Stop Rule 4. |

For the behavioral measures, start each interval at the recorded cut, successor opening or resumed checkpoint, and identify the first useful action by its report, operation and observed effect. Record whether the resumed goal was retained, retired or replaced in light of new evidence. Record justified retries only where a new observation or changed condition explains the action. These are descriptive results for this lineage. [Player-host contract](../contracts/player-host.md#strategic-board) · [Telemetry and redaction](../contracts/player-host-telemetry.md#telemetry) · [Curator knowledge contract](../contracts/curator.md#knowledge-repository-curator-knowledge6)

## Offline verification

A scratch Python script extracted the exact prompt and JSON blocks above and ran at the pinned clean SHA in a disposable checkout. It filled dynamic manifest fields with inert fixture artifacts, then ran the real `tools.campaign_package.preflight` including the tracked Node adapter's offline `validate` mode. It called `tools.campaign_player._effective_reflection` for initial and synthetic successor accounting and `tools.curator_host.live_runner.read_config` for the runner JSON. Exit code was 0.

```text
PASS: sealed prompt pair matches; frozen shared prompt SHA-256 5ecb1f95ecfbda8ab2d6a63e79eb895094f6229dcf3cc582fcef27acab8af03e
PASS: campaign-run/15 full opening preflight and real player-host/14 validate; labels 1–4 accepted
PASS: reflection bound 0.4096, safe initial sub-cap 3.8404, successor allowance 9 requests / $0.46, unpriced reflection case disabled
PASS: curator-runner-config/2 read_config, exact cadence and hygiene, Terra medium / openai/flex
```

This verified configuration and reflection arithmetic offline at the baseline. The lead still needs to qualify the real native build and review the exact launch package. Live handoff, clean Resume and the other acceptance observations remain prospective.
