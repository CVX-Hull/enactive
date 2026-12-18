---
owner: lead
status: historical
kind: measurement
date: '2026-12-03'
scope: '$0 offline candidate freeze, pricing and prospective acceptance for consolidated live curated Wave 4 validation (#1142) at 50660e1d under campaign-run/15, player-host/14, curator-knowledge/6 and spectator-view/4, with a finite $36.00 three-lane envelope'
---

# Consolidated live curated Wave 4 validation freeze and pricing (#1142)

## At a glance

- The candidate freeze spent **$0**. It launched CDDA zero times, sent zero provider requests and made zero changes to `.runtime/user/` or `.runtime/evidence/`.
- The planned live campaign is one unseen standard-build `S2` lineage (`wave4-validation-1142`) with an opening admission and one verified clean CLI Resume (plus bounded contingency continuation up to four admissions only if a required closure criterion remains unexercised). Under the owner's `C-SPEND` authorization on 3 December 2026, the frozen **$36.00 hard three-lane campaign envelope** covers up to four admissions on the same living lineage (exact 4-admission Resume-side worst-case bound `$33.12992`; planning floor `$34.40`), expires 48 wall-clock hours after the first launch, and closes with zero rollover on closure or expiry. [Owner decision](../decisions/owner-decisions.md#wave4-live-validation-approved-1142)
- The campaign re-verifies `#387` and `#136` required core (`campaign-136-core-closure-scope`) on merged Wave 1–3 `main` (`#1136` curator-hygiene remediation, `#1138` compact reflection knowledge index / cadence / reservation fixes, `#1139` game-neutral Strategic Board steering and setup filter recovery, `#1141` synchronous atomic `working-state-commits/v<version>.json` cut and reflection evidence, and `#1134`/`#1133` spectator QA and Strategic Board UI), requiring **Pass** on all six required scorecard rows — specifically including `#1120`/`#1136` curator hygiene and **100% independent byte-level SHA-256 verification** of every applied cut and reflection commit via `#1141`'s persisted commit files.

[Issue #1142](https://github.com/CVX-Hull/enactive/issues/1142) · [Parent outcome #387](https://github.com/CVX-Hull/enactive/issues/387) · [Core outcome #136](https://github.com/CVX-Hull/enactive/issues/136) · [Related #445](https://github.com/CVX-Hull/enactive/issues/445) · [#1128 run record](2026-12-01-wave2-live-validation-1128.md) · [Wave 2 behavioral deep dive](2026-12-02-wave2-behavioral-comparative-deep-dive.md) · [#1140 eviction replay](2026-12-02-image-eviction-prefix-replay-1140.md)

## Candidate and launch checkpoint

The frozen baseline is `main` at `50660e1d7ceccb1b3b8b300620d985dc26477e42`. It includes all Wave 1–3 `$0` remediation leaves on top of `#1128`: `#1138` reflection efficiency, compact knowledge index, cadence coordination, and reflection-sized reservation bound (PR `#1144`, `97a7c3bb`), `#1136` `#1120` curator-hygiene remediation (`location`-fluent opening-frame alignment, cross-window synthesis `use_citations`, consistent `ruleset` scoping, `8`-request hygiene budget guards, creation-summary closeout guidance; PR `#1145`, `abb1875b`), `#1139` Strategic Board reflection steering, blocked-prerequisite cues, `state_key`/`fact_id` pinning, and setup filter recovery (PR `#1146`, `013f2997`), `#1134` spectator QA fixes (PR `#1147`, `873c555a`), `#1141` design settlement and synchronous atomic `working-state-commits/v<version>.json` persistence (PR `#1148`, `5e7a9689`; PR `#1149`, `c8fb71c0`), `#1133` read-only spectator Strategic Board inspection and reflection diagnostics (PR `#1150`, `3a12ff43`), and `#1140` offline image-eviction replay closed No-Go (PR `#1151`, `50660e1d`). The file on disk, `docs/player-guide.md`, has SHA-256 `9cc8e992e9b2588714187c499e94300b58d8ec6200b40a5618e4ba9e842e9ad7`.

Before Admission 1, the lead inspects the full diff from `50660e1d7ceccb1b3b8b300620d985dc26477e42` to the clean launch `HEAD`. The freeze PR may add only this dated record, its generated index (`docs/acceptance/index.md`), the decision-log row (`docs/decisions/owner-decisions.md`), and attempts-ledger entries (`data/evaluation/coding-agent-attempts.jsonl`) recorded through the `#1142` freeze. Verify zero diff in `harness/`, `tools/`, `native/`, `schemas/`, `web/`, `data/curator/`, and `docs/player-guide.md`, including unchanged native and root dependency pins. For such a docs, decision-log, and ledger-only advance, record the new exact `source_commit`, re-run offline package validation, and re-hash the package at that clean checkout. Any code, schema, native, dependency, route configuration, or guide change before launch requires an explicitly renewed and re-verified freeze before execution. [Campaign package validator](../../tools/campaign_package.py) · [Development-first delivery](../workflows/development.md#development-first-delivery)

At the exact launch SHA, the lead builds `.runtime/computer-builds/<launch_sha>/bridge.dylib` via `tools/build_computer.py` with `--resources "$PWD/.runtime/Cataclysm.app/Contents/Resources"` and `--output "$PWD/.runtime/computer-builds/<launch_sha>"`, reusing the prepared windowed CDDA binary/wrapper. Exercise compiled native delivery, pipeline behavior, and lock lifetime once on the frozen launch commit (`tests/computer_native_check.py`, `tests/computer_pipeline_check.py`, `tests/computer_lock_check.py`) and retain the results as `qual-native`, `qual-pipeline`, and `qual-lock`. Record the launch SHA, bridge digest, qualification results, and package inputs. Before Admission 1 launches, the lead commissions a read-only cross-family prelaunch audit (`codex` / `gpt-6.2-sol` High) of the unlaunched Admission 1 package, exact route and runner config, build qualifications, and clean initial userdir, resolving any blocking findings before launch. [Build procedure](../setup.md#explicit-native-stages) · [Native acceptance](../operations/native-acceptance.md) · [Model routing](../operations/model-routing.md) · [Supervised launch](../operations/campaign-supervision.md#freeze-launch-and-inspect)

The `#1128` world Wakpala was archived to `.runtime/archive/save-Wakpala-1128/`. Before Admission 1, the lead archives any remaining carryover files from `.runtime/user/` (`achievements/`, `templates/`, `cache/`, `graveyard/`, `memorial/`, `config/lastworld.json`, `config/debug.log`) to `.runtime/archive/userdir-carryover-before-1142/` while preserving prepared `config/options.json`, `base_colors.json`, `fonts.json`, and `imgui_style.json`, and verifies `.runtime/user/save/` is empty. Start an unseen world with default rules and the standard `S2` build, Evacuee / Shelter / Survivor, unmodified `8/8/8/8`, zero gameplay traits, zero starting skills, and the default `story_teller` pool. Use `wave4-validation-1142` as both the world and lineage package label. The player chooses the survivor name and remaining setup details. The prepared windowed wrapper uses the explicit project userdir and the lock from the launch checkout. Freeze active options and check the configured point pool, windowed mode, and autosave settings before launch. Start with empty `delivered-knowledge/5`, `player-source-index/1`, and `player-working-state/1`, and a fresh lineage-specific `curator-knowledge/6` store under `.runtime/knowledge/wave4-validation-1142/cdda`. [Campaign procedure](../operations/campaign-run.md#freeze-delivered-knowledge)

## Frozen Admission 1 and Admission 2 prompt

Both admissions use the exact UTF-8 text below, including the final newline, retained byte for byte from `#1104`, `#1115`, and `#1128`. Its SHA-256 is `5ecb1f95ecfbda8ab2d6a63e79eb895094f6229dcf3cc582fcef27acab8af03e`. CLI Resume copies the predecessor's `prompt.txt` byte for byte. Historical reads, origin extractions, and spontaneous paraphrases arise naturally from play or curation with zero synthetic triggers. [#1128 frozen prompt](2026-12-01-wave2-live-validation-freeze-and-price-1128.md#frozen-admission-1-and-admission-2-prompt) · [Resume package writer](../../tools/campaign_resume.py)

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
    "arm": "wave4-validation",
    "start": "S2",
    "scenario": "Evacuee / Shelter / Survivor",
    "world": "wave4-validation-1142",
    "lineage": "wave4-validation-1142",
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

The frozen `player-host/14` route uses `openai/gpt-6.1-terra`, medium, on OpenRouter `default`. Both the allowlist and preference order are `openai → azure`, with `allow_fallbacks: false`. The `#1102`/`#1140` image peak and eviction block remain `39/20`. [Current model decision](../decisions/owner-decisions.md#current-player-model-and-effort-stay) · [Default-tier decision](../decisions/owner-decisions.md#development-runs-use-current-default-route) · [#1140 eviction replay](2026-12-02-image-eviction-prefix-replay-1140.md)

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

The foreground rate-derived bound is `(262144 × 1.25 + 16384 × 5) / 1000000 = $0.4096`. Under `#1138` (PR `#1144`), each reflection fork caps output at `4,096` tokens and uses the reflection-sized conservative reservation bound `(262144 × 1.25 + 4096 × 5) / 1000000 = $0.34816` instead of the full foreground `$0.4096` bound, while package validation still requires `0 < 0.75 < 5.50`, `0.75 >= 0.4096`, `1.25 >= 0.4096`, and `1.25 + 0.4096 < 5.50`. On handoff, the driver deducts all prior reported player and reflection spend plus unpriced exposure from the admission limit, deducts reflection attempts and reflection exposure from the sub-cap counters, clamps the successor's reflection cap to safe headroom, and disables reflection when fewer than one bound or zero attempts remain (`R-OVERSPEND`). [Package validator](../../tools/campaign_package.py) · [Actor driver](../../tools/campaign_player.py) · [Reflection contract](../contracts/player-host.md#reflection)

### Live curator and optional boundary grooming

The `terra` arm selects `openai/gpt-6.1-terra` at medium effort and pins `openai/flex` with fallbacks disabled. Use `40/60` cadence and `#1068` + `#1136` tuned hygiene. Hygiene draws from the `$2.00` live-curator cap. [Curator route decision](../decisions/owner-decisions.md#curation-cost-cadence-and-non-realtime-tier-1027) · [Tracked arms](https://github.com/CVX-Hull/enactive/blob/db026f95/data/curator/shadow-arms.json) · [Runner configuration](../../tools/curator_host/live_runner.py)

```json
{
  "schema": "curator-runner-config/2",
  "knowledge_root": ".runtime/knowledge/wave4-validation-1142/cdda",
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

Optional boundary grooming uses the same arm and tier after an admission closes, only when grooming is needed, at least `$0.50` remains uncommitted under the `$1.00` campaign grooming cap, and `now + 1800 s <= campaign_deadline_utc`: `python -m tools.curator_host.groom --run RUN --config CONFIG --out OUT --cap-usd 0.50`. [Boundary grooming procedure](../operations/curator-hosts.md#post-admission-boundary-grooming)

## Pricing and continuation

| Spend component | Per-admission allocation |
| --- | ---: |
| Play and async reflection (sub-cap included) | $5.50 |
| Additional in-flight foreground allowance | $0.4096 |
| Resume-vs-host unpriced reflection delta (`2 × ($0.4096 - $0.34816)`) | $0.12288 |
| Live curator, including interleaved hygiene | $2.00 |
| Optional boundary grooming | $0.50 |
| **Total** | **$8.00 configured, $8.53248 Resume-side bound, rounded up to $8.60 for planning** |

The observed multi-admission historical anchors are **$4.08333385** in `#1115`, **$4.663572650** reported / **$4.826387650** conservative in `#1104`, and **$4.787289000** reported / **$4.936087750** conservative across three admissions in `#1128`. Expected two-to-three-admission actual spend under `#1138`+`#1139` is **$3.50–$6.50**. The conservative `$8.60` planning floor and `$36.00` hard three-lane aggregate bound still govern admission.

The planned path is Admission 1 and one clean CLI Resume into Admission 2. Admissions 3 and 4 are contingency continuations on the same living, cleanly closed lineage, solely when a **required** closure criterion (live `vN > v0` publication, a covered `#1118` cut with `uncovered_turns: 0`, a verified Resume carrying `vN > v0` with at least one evidenced delivered-knowledge premise transition, a usable live reflection, or a live `#1136` hygiene pass) remains unexercised after the preceding admission. Never launch a contingency admission solely to chase an optional naturally triggered event. Because the host reserves `$0.34816` per unpriced reflection while `tools/campaign_resume.py` charges the full foreground `$0.4096` per unpriced attempt (`unpriced_request_usd`), up to two unpriced reflections fit within the `$0.75` sub-cap (`2 × $0.34816 = $0.69632`) and add `$0.12288` per admission under Resume's conservative accounting. Four complete `$8.60` planning allocations fit at `$34.40`; the exact four-admission Resume-side worst-case bound with the `$1.00` campaign grooming cap is `4 × ($5.50 + $0.4096 + $0.12288 + $2.00) + $1.00 = $33.12992`. The owner authorization is the **$36.00 hard three-lane aggregate cap**, covering at most four admissions and expiring 48 wall-clock hours after the first launch, with zero rollover on closure or expiry. [Owner decision](../decisions/owner-decisions.md#wave4-live-validation-approved-1142) · [C-SPEND](../controls.md)

For each closed admission, count reported player and reflection charges plus `$0.4096` for each reconciled unpriced attempt. For live curator and boundary grooming, Resume counts the proxy closing snapshot plus pending reservations (`spent_snapshot_usd + pending_reserved_usd`) whenever a valid closing ledger snapshot exists; when a started proxy lacks a valid closing snapshot or readable ledger, manual operator accounting conservatively charges its full recorded allocation (and Stop Rule 2 still halts further admissions on any incomplete accounting). Missing or unreadable receipts block further admission. For an incomplete player receipt, seal the explicit upper bound using `--record-upper-bound` (`max(reported_usd, $5.50) + $0.4096`) and record the fault under Stop Rule 2.

Let `campaign_spent` be the sum of the charged three-lane conservative exposures across closed admissions, `actual_provider_subtotal` be settled provider-reported spend across all three lanes, and `largest_admission_so_far` be the largest single three-lane admission total so far. Before Admission 1, all three are zero. Admit the next admission only with complete accounting and when both manual spend gates hold:

1. `campaign_spent + max($8.60, largest_admission_so_far) <= $36.00`
2. `actual_provider_subtotal + 2 × largest_admission_so_far <= $36.00`

Check that remaining grooming allocation (`<= $0.50` per admission and `<= $1.00` total campaign grooming cap) and the full `1,800 s` grooming wall allowance (`now + 1800 s <= campaign_deadline_utc`) fit before starting any optional boundary grooming request.

## Execution boundaries and stop rules

At Admission 1, launch the prepared and qualified package with `python -m tools.campaign_supervision --run RUN --curator-runner CONFIG`. Observe live play through the read-only `#1134`/`#1133` spectator (`spectator-view/4`) and verify ADR 008 isolation. Use `python -m tools.campaign_resume request-stop --run RUN` for clean finish-up once verified play, live curator publication (`vN > v0`), covered context cuts, and orderly Save & Quit are feasible. Resume with:

```sh
python -m tools.campaign_resume resume \
  --run "$predecessor" --out "$successor" \
  --persistence-mode native-exit-zero \
  --knowledge-root .runtime/knowledge/wave4-validation-1142/cdda \
  --curator-config "$runner_config" --curator-cap-usd 2.00 \
  --spend-limit-usd 5.50 --envelope-cap-usd 36.00 \
  --max-admissions 4 --deadline-utc "$campaign_deadline_utc" \
  --host-seconds 1800 --total-host-seconds 4200 --wall-seconds 4800
```

Set `campaign_deadline_utc` to 48 hours after the first launch and reuse that exact value for every continuation. Supply `--grooming PATH` for each charged boundary grooming result (`$0.50` per-admission cap / `$1.00` campaign cap) and `--prior-runs PATH [PATH ...]` for any additional charged admission outside the auto-discovered lineage. Verify the resumed config bytes, pinned knowledge version, disclosure of any uncovered tail operations, and Board digest before launching the next admission. Stop immediately once all **required** prospective closure criteria pass (do not launch contingency admissions for absent optional triggers).

Stop Rules 1–5:
1. **Envelope, admission, or expiry cap.** Stop when the next eligible admission cannot fit either manual spend rule, the fourth admission closes, or 48 hours elapse. Unused money expires with zero rollover.
2. **Custody, accounting, fingerprint, or Resume closure fault.** Stop on lost or uncertain custody, a missing, incomplete, or conflicting receipt, a lock-bound fingerprint mismatch, failed native closure, or a refusal or mismatch in clean Resume. Preserve all receipts, partial evidence, and conservative exposure.
3. **Character death.** Stop this lineage and retain evidence and spend.
4. **Opening admission without verified play and save.** Seal before Admission 2 if Admission 1 ends without verified play or a verified Save and Quit.
5. **Emergency Pause.** If a stop-rule fault occurs while custody is active, use terminal Emergency Pause, record the reason, and preserve the evidence. An emergency-paused package is terminal and cannot supply a clean Resume.

## Prospective acceptance

Score each exercised check against sealed evidence. A violated invariant is a **Fail**. Closing `#387` and `#136` required core (`campaign-136-core-closure-scope`) requires **Pass** on all six **required** criteria below with zero unresolved **Fail** or **Unverified**/**Unexercised** required rows:

1. Live `curator-knowledge/6` (`vN > v0`), `curator-fact/7`, and `#1120` + `#1136` hygiene compliance across the exercised store (including at least one clean live `#1136` hygiene pass completing within `max_requests: 8`, zero unsupported temporal alignment, zero ungrounded cross-window synthesis `use_citations`, consistent `ruleset: standard`, `0` `validate_snapshot` errors, `0` `stale_citations`).
2. At least one covered `#1118` context cut (`type: "context-cut"`, `outcome: "cut"`, eligible `covered_through_operation_id`, `uncovered_turns: 0`) after coverage advances.
3. `#1113` `0 s` post-Resume reload (`rewound: false`, `normal_native_exit_zero: true`) **and** at least one carried Board reference with an evidenced before/after delivered-knowledge premise transition (`ok`/`uncertain`/`stale`) across a verified Resume adopting `vN > v0`.
4. Non-empty Strategic Board continuity with **100% independent byte-level SHA-256 verification** of every applied cut and reflection commit via `#1141`'s `actors/NNN/working-state-commits/v<version>.json` (`mode 0600`, canonical `player-working-state/1` bytes, excluded from curator projections), plus byte-identical inside-admission handoff (if reached) and CLI Resume transport and Board-free `player-handoff-context/2`.
5. Async reflection usability, `#1138` efficiency/cadence/reservation, `#1139` Strategic Board steering, and `R-OVERSPEND` spend isolation (`spend_complete: true`, `0` opaque rejections).
6. Custody, 1:1 input provenance, independence, standard `S2` build, and live read-only `#1129`/`#1134`/`#1133` spectator observation.

Optional naturally triggered sub-checks (`#1125` Flex HTTP 429 / HTTP 200 SSE `429` deferral handling, natural `history_*` reads, `derived_from_history` extractions, spontaneous paraphrases, native debug modal classification, and optional `#1127` boundary grooming) are scored strictly when exercised and recorded honestly as **Unexercised** if not encountered naturally.

| Check | Pass evidence | Fail evidence | Unexercised |
| --- | --- | --- | --- |
| Live `curator-knowledge/6` (`vN > v0`), `curator-fact/7`, and `#1120` + `#1136` hygiene *(required)* | Linear `v0`→`vN` (`vN > v0`) publication with `0` `validate_snapshot` errors, `0` `stale_citations`, `0` missing citations; keyed location-fluent and state `valid_from`/`valid_to` align with observed opening/transition frames without spanning contradicting covered frames; cross-window synthesis `depends_on` edges carry contemporaneous `use_citations` (zero ungrounded `stale`/`needs_review` synthesis edges); consistent `ruleset: standard` scoping on facts; **and** at least one clean live `#1136` hygiene pass completing within `max_requests: 8`. | Store stays at `v0` across eligible play, invalid snapshot, unsupported temporal alignment across covered frames, ungrounded synthesis `use_citations` resolving `stale`, missing `ruleset` causing spurious `needs_review`, hygiene budget breach/corruption, or a non-deferred hygiene failure (`hygiene_failed > 0`). **Fail** takes precedence whenever any listed violation is observed. | Only when zero listed violations occur and no qualifying completed live hygiene pass occurs across the campaign (e.g., hygiene trigger threshold never met, or triggered passes only experience clean `#1125` Flex deferral without a completed pass): mark this required row **Unexercised** and keep `#387`/`#136` core open (contingency eligible under continuation rules). Separately record absent natural `history_*` reads, origin extractions, spontaneous paraphrases, combat injury cap pressure, native debug modal, or optional boundary grooming. |
| `#1125` Flex HTTP 429 and HTTP 200 SSE `429` deferral handling *(optional if unexercised)* | Ordinary HTTP 429 retry or HTTP 200 SSE `429` exit `76` deferral keeps proxy settled/unrevoked, surfaces `response_error` in spectator, and excludes deferred hygiene from `hygiene_failed`. | Proxy revoked on SSE `429`, deferred hygiene counted as `hygiene_failed`, or upstream error dropped. | Zero upstream `429` responses (offline `#1125` tests remain deterministic lane). |
| Covered `#1118` context cuts *(required)* | At least one applied covered cut (`outcome: "cut"`, `uncovered_turns: 0`, valid `covered_through_operation_id`) after coverage advances, preserving active Board goals; `submission: "none"` errors do not jam cuts; unknown delivery retains its barrier. | Cut stalls or fails when required, `submission: "none"` jams cut, or cut crosses unknown-delivery barrier. | Absent cut pressure after coverage advances (keep `#387`/`#136` open; contingency eligible), or absent `submission: "none"` / `#1037` uncovered fallback / unknown barrier. |
| `#1113` `0 s` reload and delivered-knowledge premise transitions across Resume *(required)* | Verified-closure framing, exact **0 s** boundary clock (`rewound: false`, `normal_native_exit_zero: true`), preserved survivor/details, and at least one evidenced delivered-knowledge premise transition (`ok`/`uncertain`/`stale`) across Resume adopting `vN > v0`. | Incorrect closure framing, replayed input, saved/reloaded mismatch, or inconsistent Board premise status. | Absent carried shutdown blocker or other transition directions beyond the evidenced transition. If zero premise transitions occur across Resume, mark this row **Unexercised** and keep `#387`/`#136` open. |
| Non-empty Strategic Board continuity and `#1141` per-commit byte verification *(required)* | All `working-state-commit` (`cut` and `reflection`) digests match independently read canonical bytes in `actors/NNN/working-state-commits/v<version>.json` (`100%` of intermediate commits verified, `0` missing/mismatched files, excluded from curator projections), plus byte-identical handoff (if reached) and CLI Resume transport and Board-free `player-handoff-context/2`. | Any missing/mismatched `working-state-commits/v<N>.json` file, unverified cut digest, mutated state outside accepted transitions, Board leak into curator/handoff packet, or mismatched Resume digest. | Inside-admission actor handoff if an admission closes cleanly in one actor slice. |
| Async reflection, `#1138`/`#1139` efficiency & steering, and `R-OVERSPEND` isolation *(required)* | At least one usable live reflection (`applied` or canonical `unchanged`), `0` opaque rejections, closed diagnostic subcode on any discard; `#1138` live telemetry verifies reflection cadence coordination (no duplicate/post-cut spam at `every_decisions: 20`), `$0.34816` reflection reservation bound, and measured cache-hit rate and per-call cost vs `#1128` (`72.30%`, `$0.0359`/call A02 mean), while compact reflection knowledge index selection is verified deterministically offline (`tools/player_host/test/reflection.test.mjs`, since reflection requests do not emit context manifests); `#1139` steering verified via before/after Board commit diffs whenever steering opportunities arise (sub-goal decomposition, verified blocked-prerequisite cues, earned `state_key`/`fact_id` references on dependent goals), and setup filter recovery verified from returned frames and input receipts if a menu/filter trap occurs; 1:1 request/cost join by ID and `purpose`, `spend_complete: true`, and `0` post-settled events. | Zero usable reflections among completed forks, opaque rejection, duplicate/post-cut reflection cadence spam, fabricated/unearned `state_key`/`fact_id` pins or unverified blocker claims, failed setup filter recovery when menu-stuck, unmatched request/cost, cap/reserve breach, late event/commit, or incomplete settlement. | Absent reflection trigger (keep `#387`/`#136` open), absent unpriced reflection attempt, absent handoff successor suppression, or absent natural steering/filter-trap opportunity (recorded honestly as **Unexercised** without failing or masking a real regression). |
| Custody, independence, standard `S2` build, and `#1134`/`#1133` live spectator *(required)* | Pixel-verified standard `S2` build (`8/8/8/8`, zero traits, zero extra skills, non-overpowered ratings), 100% 1:1 input provenance, zero lead inputs/hints, `custodian_terminal`, `normal_native_exit_zero: true`, lock-bound `userdir-fingerprint/1` verified at Resume, and live read-only `#1134`/`#1133` spectator observation (`/api/status` + `/api/view/run/<session>/{summary,curator,telemetry,working-state,working-state/events}`). | Any standard-build, provenance, independence, closure, fingerprint, or ADR 008 read-only/Pause violation. | None expected on an eligible 2-admission campaign. |

## Offline verification

All candidate freeze artifacts were verified offline at `$0` against `main` (`50660e1d7ceccb1b3b8b300620d985dc26477e42`):

- **Baseline and file digests:** `HEAD` equals `50660e1d7ceccb1b3b8b300620d985dc26477e42`; extracted frozen prompt UTF-8 bytes (with trailing newline) match SHA-256 `5ecb1f95ecfbda8ab2d6a63e79eb895094f6229dcf3cc582fcef27acab8af03e` byte for byte; `docs/player-guide.md` matches SHA-256 `9cc8e992e9b2588714187c499e94300b58d8ec6200b40a5618e4ba9e842e9ad7`.
- **Player host route validation (`player-host/14`):** Extracted `route.json` and freshly generated `tools.configure_player_tools --template` passed `node tools/player_host/host.mjs validate --effort medium` with exit code `0`.
- **Live curator runner config (`curator-runner-config/2`):** Extracted runner config passed `tools.curator_host.live_runner.read_config` targeting `.runtime/knowledge/wave4-validation-1142/cdda`, `arm=terra`, `service_tier=flex`, `cap=2.00`, `session_cap=0.75`, `trigger_steps=40`, `ceiling_steps=60`, `request_timeout_seconds=960`, and hygiene (`enabled=True`, `min_windows=3`, `max_unexamined_steps=25`, `pass_cap_usd=0.30`, `max_spend_share=0.10`, `max_requests=8`, `wall_seconds=150`, `max_consecutive_failures=2`).
- **Handoff reflection headroom (`tools.campaign_player._effective_reflection`):** Initial admission (`$5.50` remaining, `0` requests, `$0` spent) retains `max_requests=12`, `spend_cap_usd="0.75"`; mid-admission handoff (`$2.10` remaining, `4` requests, `$0.15` spent) clamps to `max_requests=8`, `spend_cap_usd="0.4404"`; tight headroom (`$1.50` remaining, `2` requests, `$0.10` spent) cleanly disables reflection (`None`).
- **Userdir and archive state:** `.runtime/user/save/` is empty (`0` entries) and `#1128`'s Wakpala world archive is intact under `.runtime/archive/save-Wakpala-1128/`.
- **Document, host-neutrality, and attempts-ledger checks:** `tools/documents.py`, `tests/test_coding_agent_attempts.py`, and `tests/test_host_neutrality.py` pass after regenerating `docs/acceptance/index.md`.
