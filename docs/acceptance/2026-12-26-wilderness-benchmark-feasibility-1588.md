---
owner: lead
status: historical
kind: measurement
date: '2026-12-26'
scope: 'Offline feasibility, capacity and price for one proposed default-stat Wilderness Benchmark (#1588)'
---

# Can four hours of play test next-day reuse?

## At a glance

**Revise before admission.** At the last Wilderness pace, four wall hours
buy about 48 game hours for $16.53. The slow case reaches only four.
One start can yield a useful observation if the owner accepts that an early
stop may leave the question unanswered. Keep the proposed $40 ceiling,
including $3 for finishing. More money cannot fix a slow clock within these
sittings.

There is also a price qualification gap. The proposed player route reserves
at one price even though the prior price check recorded a higher long-input
tier. The observed prompts fit the lower tier. The configured window alone
does not establish that future ones will. Resolve coverage at freeze or
stop. No observed overcharge or production failure follows from this check.

The [decision](../decisions/owner-decisions-archive.md#prepare-default-wilderness-benchmark)
covered $0 preparation only. No live package, authorization, game, inference,
provider request or change to play. [#1589](https://github.com/CVX-Hull/enactive/issues/1589)
needs separate approval of scope **and** funding. No repeat is included.

## Proposed brief at the inspected revision

Pin the [one-start design](../design/multi-day-progress.md) at
`0fb591c44d8a4551584d7a6445fa95f4b468d3f1` (design SHA-256
`db0b09e4ba02c3bd3ba39f4986ff188147003a4acf48ca04cba0f3b82c6b7941`).
That revision fixes the following candidate, including the evaluator code.
Any later freeze must reconcile changes and name its own clean source.

- One unseen default world and fresh lineage, empty knowledge, plan and
  ancestor index. Give the player the [guide](../player-guide.md) and
  [Benchmark](../../data/assignments/benchmark-profile.md). Objective —
  survive and pursue and revise goals of your own choosing. No Authentic
  anchors. Retain [binding clause 2](../design/cdda-clean-reload-campaign-brief.md#reviewed-cdda-game-binding-clauses)
  for normal exit, custody and uncertain input. Replace clause 1 entirely
  with the following setup direction.

> Only for initial creation, use the ordinary default non-Freeform pool,
> Wilderness and the default Survivor profession. Keep 8/8/8/8. Make no
> discretionary stat, skill or trait changes. Check the visible lists,
> selections, summary and any displayed rating. Report missing or unclear
> evidence. If the required setup cannot be established, stop and report
> it without substitution. Keep brief setup status in situation and
> lifecycle summaries. Continue interrupted setup from the current screen
> while authorized. At the first visible controllable world view this
> constraint expires permanently. Keep it out of later goals and searches.
> A cut or handoff never renews it. On clean Resume load the existing
> survivor only and verify identity, clock and a persistent detail before
> proceeding. Report any discrepancy without starting again.

The profile permits optional traits. This brief spends none. In the
[0.I-1 pin](../../native/upstream.json) (`7b2efa5`), the prepared app's
`data/json/scenarios.json` lists zero-point `wilderness` without a profession
list and `professions.json` lists zero-point Survivor (`unemployed`).
The [previous campaign](2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md)
establishes an ordinary Wilderness opening. Neither source verifies this
combined build in the UI. Check the first visible choices and rating at
segment review. A wrong build fails operations and invalidates Benchmark
credit. An obscured requirement stays unknown.

| Input | Proposed selection and offline evidence |
| --- | --- |
| Build | SHA-256 of `Contents/Resources/cataclysm-tiles` matched `0a5649cfb19e7d36d08580f7c88defb2a7c48c94f7b1d2368c051e7ca4e866b8`. Adapter and fixture for this revision remain unqualified. |
| Supervisor and executor | `campaign-run/20`, supervised Pi via Node `tools/player_host/run.mjs`. Use the [#1558 freeze](2026-12-25-cdda-wilderness-clean-reload-freeze-and-pricing-1558.md) as configuration template only. SHA-256 prefixes for guide, route, MCP template, curator and lineage config checked with `shasum -a 256` were `0970cde8`, `29838460`, `1d4c451e`, `37e8f000`, `c60e2794`. Replace identities, paths, capabilities and dependent hashes. Keep opaque labels out of context. |
| Player | `player-host/20`, OpenRouter `openai/gpt-6.1-terra` Medium, default, only openai then azure, no other fallback, 60 s timeout. Offline `run.mjs validate` accepted sealed S01 route and MCP template. |
| Curator | Same model and effort, `curator-runner-config/5`, openai/flex, standard openai after two deferrals, two windows / 600 s cooldown, 40/60 steps, hygiene and live updates on. Verified with `read_config` and `session_host_configuration` for both routes. Keep the current curator prompts and tools. |
| Continuity | `lineage-config/3`, `lineage-head/4`, `player-working-state/5`, `delivered-knowledge/7`, `player-source-index/2`. Verify save manifest, checkpoint, plan and exact drained export before releasing the successor. |

### Observer only

Exclude scoring, targets, timers and budget from both model contexts.
Apply the [commitment rubric](2026-12-26-commitment-reuse-1570.md#the-test-before-pricing)
to the first post-setup player plan item to acquire, make or improve
something for later use, ordered by committed revision then position.
Follow that object to the end even after cancellation. Check contrary
frames, losses, reversals, repeated setup, waiting, justified revision and
recovery. Never substitute a later success. Require an independent closeout read.

- **Gameplay.** From the first verified in-world clock, include through
  the first observed crossing of 129,600 elapsed game seconds on one survivor.
  Exclude finish-up and reload-only effects. Require production and a
  distinct visible consequence from use on a later game date with a cut or
  clean Resume between them. Verify date, order and link. Death before
  target fails. With sufficient coverage, no qualifying chain is negative,
  tagging no opportunity separately. Missing links, an order-sensitive clock
  gap or an early limit censor unresolved credit. Preserve known failures.
- **Operations.** Require verified setup, input accounting, normal close,
  save and clean reload continuity, drain, publication and sealed evidence
  with frame reconciliation. If the opening reaches target, use the one
  admissible Resume only to verify reload and finish. Otherwise an omitted
  check stays unexercised. No replacement life or extension.
- **Cadence.** Report changed captures, no-effect and loop counts and
  longest runs, stalls, outside-play run distribution, completed decisions
  per active hour and mid-window rewrites per thousand attempts.
  Include denominators, exclusions and visible effect times. Missing data
  is incomplete. No usefulness threshold.
- **Spectator.** Require an exit-zero, matching `spectator-probe/2` sample
  per admission with visible operation, `computer-status/4`, `spectator-view/18`,
  sibling on Resume and independent Pause availability. A failed sample
  fails the lane. Sampling says nothing about uninterrupted parity.
- **Cost.** Reconcile receipts, all holds, exposure, provider delta and
  revocation separately. Unexplained cost blocks continuation.

## What replay established

On macOS, `tools.evidence verify --full` passed. Used the latest compatible
sealed pair `cdda-reload-1558-r1-5a3956be-s01` and `-s02` in order.
Both passed `tools.campaign_evidence.complete_session`. With the project
Python, A and B denoting those directories and OUT a fresh local directory:

```sh
for run in "$A" "$B"; do
  .venv/bin/python -m tools.evaluate evaluate-run "$run" --binding cdda --memory "$run/player.sqlite3" --root "$OUT"
done
.venv/bin/python -m tools.evaluate evaluate-lineage "$A" "$B" --binding cdda --root "$OUT"
.venv/bin/python -m tools.endurance_eval "$A" "$B" --campaign-dir "$OUT"
```

Both `endurance-eval/5` time sources were final `evaluation-record/2`
(core 6, CDDA 3). Their sum agreed with the
[metrics snapshot](../../data/evaluation/run-metrics.jsonl) and stitched
75,523 seconds to rounding. Zero boundary gap or rewind. Automatic identity
remained unknown. Live v15 differed from opening v17 while confirmed,
drained v17 matched frozen v17. These are different checks. No change to
the older verdict. The focused finality, publication and conservative-ledger
fixtures passed (31 cases).

Reapplying the [timing join](2026-12-26-visible-progress-1568.md#recomputing-the-seven-measures)
on S02 requests 219–225 reproduced 29.71 s wall, 27.51 s model wait and
364 inputs/hour. Capture 7646 appeared at 29.35 s. This checks timing only.
Both Chromium suites passed (five `Curator hygiene` cases in
`tests/test_viewer.cjs` and five in `tests/test_spectator_probe.cjs`).
The probe blocks mutations. Separately,
`test_after_release_killing_the_viewer_never_stops_status_pause_or_the_custodian`
passed in [supervision](../../tests/test_campaign_supervision.py). With
stand-ins, viewer reads degraded to 503, status and frame remained readable
and gateway Pause returned 200 and ended supervision paused. No native
fence, real input or live provider was exercised.

## Capacity and price

One-off Python calculation across six exposed admissions. Join
[runs](../../data/evaluation/runs.jsonl) by session to the metrics snapshot
and each sealed campaign ledger (`mode=ro&immutable=1`). Multiply summed
`survival.game_hours.hours`, all-lane settled dollars and
[unresolved exposure](../../tools/spend_authorization.py) by
14,400 / summed receipt `wall_seconds`. These are separate scenarios
with different events and builds. No statistical interval is supported.

| Historical pace | Game hours | Settled projection | Additional unresolved exposure at that rate |
| --- | ---: | ---: | ---: |
| #1558 | 47.80 | $16.53 | $0 |
| #1461 | 38.53 | $16.29 | $0 |
| #1548 | 4.02 | $15.14 | $1.27 |

At the slow pace even 36 wall hours would barely suffice. At #1558 pace
82.2% of stitched game time was long activity. Player choices can change
that share. Four hours includes setup and overhead in the observed rates.

- **Space.** Scale each session's attempts and `session.sqlite3` source
  counts by 7,200 / receipt seconds. Expect 1,379–1,407 attempts and
  1,188–1,306 captures per sitting. Mean `sources.bytes` by session was
  132–207 KiB, peak single frame 341,092 bytes. At 1,500 frames per
  sitting and 350 KiB each, three copies use under 3.01 GiB total. Within
  10 GiB free that leaves about 6 GiB after protecting 1 GiB for finish,
  for saves, WAL, evaluator stores, curator versions and other growth.
  `df -h .` showed 62 GiB free. Pin every frame, reforecast at Resume
  and finish early on pressure. Copy counts and growth are assumptions.
- **Reader fit.** Maxima by file size across the six runs, scaled to
  twice the observed maximum for a stress check, give 16.34 MB per host
  trace, 0.64 MB polls, 1.07 MB delivered version and 1.06 MB inherited
  index (decimal). For comparison, scaling each trace and poll file by
  7,200 / receipt seconds gives maxima of 12.22 and 0.49 MB. The latter two are exempt from the package's ordinary
  1 MiB file limit. The [index reader](../../harness/player/source_index.py)
  reads the whole file. The player reads the whole export and bounds the
  separate source availability projection to 1 MiB (observed peak 195 bytes). Evaluator ordinary JSON
  files cap at 16 MiB, readiness polls at 4 MiB. The trace uses a separate
  parser (12,688 lines peak against two million, 56,364 bytes peak line
  against 32 MiB live and 64 MiB offline). Compact UTF-8 plan state peaked
  at 3,267 bytes versus 16,384, situation limited to 1,200. Replacement
  keeps six items at most. None of these samples guarantees future fit.
- **Context.** From actor-1 `host.jsonl`, peak estimate 81,943 tokens
  leaves 933,865 after the 32,768 reserve inside 1,048,576 (16,384 max
  output). Cuts aim at 60k/20k growth above briefing, minimum ten turns,
  subject to coverage and pressure. Peak 59 images, block 20. At 250 KiB
  each, base64 alone takes 19.21 MiB before text. At 350 KiB it exceeds
  20 MiB. Lossless WebP when smaller and dropping eligible older images
  matter. Peak observed request was 17,402,531 bytes. Protected batches
  can still fail. Curator caps at 16 images with a 7,500,000-byte budget
  and can return pointers instead.
- **Pricing.** Use the [dated rate observation](2026-12-25-cdda-wilderness-clean-reload-freeze-and-pricing-1558.md)
  only. Per million input/output/cache read/write, standard $1/5/0.05/1.25,
  Flex half, standard at ≥272k prompt $2/7.50/0.10/2.50. The
  [player broker construction](../../tools/campaign_supervision.py)
  uses flat rates. The [curator table](../../data/curator/openrouter-prices-2026-11-08.json)
  reserves at standard including the higher tier. For example with
  300k bounded prompt and 16,384 output, [reservation](../../harness/curator/proxy.py)
  gives $0.45692 flat versus $0.87288 tiered. A byte-based hold bound
  differs from billed usage. Peak reported player input plus cache reads
  and writes was 81,321. Largest observed player and curator holds were
  $1.4681 and $0.9136 rounded up, about $2.38 together if concurrent.
  The [dual route](../../tools/curator_host/providers.py) uses the generic
  10,000 tokens per inline image for reservations. This explains how a
  bound can cross the long tier even with modest billed input.

For a concrete stress case take the largest #1558 player `hold_usd`
overall and among `finish_up` rows. Invert the flat formula with the
configured 16,384 output limit, (hold × 1,000,000 − 81,920) / 1.25.
The respective prompt bounds of 1,108,875 and 970,430 would reserve
$2.8950675 and $2.548955 at the recorded long tier. A higher hold could
trigger the $11 stop earlier. A single dispatched finish with the latter
exposure and no usage would leave only $0.451045 of $3. That fails
the $1 Resume minimum and could prevent a second finish request even
with study money left. The [broker](../../tools/spend_authorization.py)
requires finishing holds to fit the remaining reserve itself.

These are sensitivities, not observed charges. Recheck reachable prices,
trigger timing and reserve fit together before considering funding.
Neither $12 nor $3 has been qualified under revised rates. Stop if
coverage cannot be established. The owner controls the key's hard cap.

### When continuation stops

Use the first of 120 wall minutes per sitting, $11 committed **that
session** across both lanes, 1,200 seconds before fixed eight-hour expiry,
storage pressure or observed target. A transient hold can latch the stop.
Charges can continue during closure. Allow 600 s grace, 420 s drain and
20 s background quiescence. That leaves 160 s inside the expiry margin
for other work, without guaranteeing closure. Two full sittings with those
tails leave 12,320 s for other work across eight hours. Never extend the
deadline. Emergency Pause remains terminal.

Apply [strict and conservative totals](../contracts/run-ledger.md#conservative-continuation).
Initially forecast $12 largest admission versus $8.27 per sitting at
#1558 pace. $40 minus twice $12 leaves $16, or $13 protecting $3.
Replace forecast on Resume. With one prior admission A counting every
lane, player receipt floor and uncovered missing usage, and R the unused
reserve after finishing charges and exposure, require $40 − 3A − R ≥ 0.
At R = $3, $12.33 fits and $12.34 fails. At A = $8 and R = $2.90 the margin
is $13.10. At $12 and $13 with full reserve it is $1 and −$2 respectively.

Require verified authorization, lineage and policy, no held or dispatched
rows, more than 9,000 s left and R at least the larger of $1 and prior
settled finish spend. Inspect explicit `admit` with ledger and reserve,
time and minimum-reserve flags. Keep incomplete receipts incomplete even
where conservative continuation fits. Stop for unbounded or unexplained
exposure. No margin grants funds or overrides the owner's key limit.

Before any play, recheck the [assignment surfaces](../contracts/llm-surfaces.md),
route limits, storage, exact native build, adapter, pipeline, lock,
Chromium and Seatbelt rehearsal, evaluator compatibility, viewer and
independent Pause under [campaign admission](../workflows/campaign-admission.md).
Live adherence, continuing context fit, identity, meaningful use and
safe closure remain unmeasured for this proposal.
