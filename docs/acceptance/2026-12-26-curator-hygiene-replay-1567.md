---
owner: lead
status: historical
kind: measurement
date: '2026-12-26'
scope: 'Offline replay of curator scheduling and publication worklists on exposed #1558 and #1548 for #1567'
---

# What the curator's pending windows counted

## At a glance

**Decision for [#1567](https://github.com/CVX-Hull/enactive/issues/1567) — clarify reporting.**
All 226 content checks returned no work. Replaying all 79 positive version
tags produced zero eligible duplicate pairs, text-repairable stale citations,
oversized overlapping articles or structural advisories. Lowering any of
those thresholds to one would still launch zero additional passes. Keep
the trigger and ingestion policy. A sparse graph alone cannot establish
a missed repair.

## Schedule reconstruction

Used the two sealed admissions each of `cdda-reload-1558-r1-5a3956be` and
`cdda-reload-1548-r1-0983be7a`. Read the frozen runner configuration,
`curator-runner/{polls,examined,versions}.jsonl`, terminal `status.json` and
delivered exports. The [runner](../../harness/curator/runner.py),
[live callback](../../tools/curator_host/live_runner.py) and
[worklist](../../harness/curator/hygiene.py) match the deployed sources.
Join poll ID to start, then session-local label to end. All polls were reads.
Each row below partitions the polls into five exclusive dispositions. Due
includes tail windows, even during drain. The last column is a separate total.

| Admission | Polls | Due ingestion | Drain without a window | Backlog | Minimum windows | Content checked | Confirmed windows |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| #1558 S01 | 125 | 13 | 1 | 62 | 12 | 37 | 13 |
| #1558 S02 | 163 | 16 | 1 | 77 | 17 | 52 | 15 |
| #1548 S01 | 161 | 16 | 1 | 78 | 10 | 56 | 16 |
| #1548 S02 | 223 | 21 | 1 | 106 | 14 | 81 | 21 |

All 66 due polls started ingestion. The ordinary threshold was 40 operations.
There were 61 regular windows and five ended tails. Four of those were draining tails.
No hygiene start occurred. The #1558 S02 provider error on 246–285 was
followed by accepted coverage of 246–288. Multiple publications inside one
window count once. The successful windows sum to 65.

When no ingestion window was due, drain suppressed further hygiene.
On remaining reads the breaker did not intervene. More than 25 unexamined
operations deferred the check, followed by fewer than three confirmed
windows. All remaining dispositions matched `no-work`. Thus #1558's
14 and 17 recorded `ingestion-due` states each include one last polling
iteration with no window. The [contract](../contracts/curator.md) defines
`pending_count` as confirmed windows since the last completed hygiene
attempt. Here it accumulated from session start. All four sessions ended
drained with zero unexamined and unconfirmed operations and contiguous ends
at 501, 581, 603 and 825 respectively. The last recorded hygiene state
remained `ingestion-due`. No residual ingestion queue follows from that label.

## Version and worklist reconstruction

Use the greatest version first present by poll start as the lower bound.
Use the greatest version whose last absence began by poll end as the upper
bound, including the opening baseline and treating unknown absence as
possible. At every content check both bounds agreed with `latest_version`.
This assumes serialized publication by the session runner, with no unseen
external publisher. The positive tags across admissions were contiguous.
Within each admission the nonbaseline watcher versions exactly matched
published verdicts in the ingestion end rows (17, 18, 21 and 23 in table
order). These are inferred selections. A no-work call does not log its
callback argument. Without that publication assumption the upper bound
would be unknown. For reproduction, the following are version × poll
counts, in order. Repeated checks of unchanged content are correlated.

| Admission | Versions checked |
| --- | --- |
| #1558 S01 | 5×2, 6×2, 7×5, 8×8, 10×5, 11×4, 13×3, 14×4, 15×4 |
| #1558 S02 | 20×5, 21×6, 23×3, 25×5, 26×6, 27×3, 28×5, 30×4, 31×6, 32×5, 33×4 |
| #1548 S01 | 5×5, 6×6, 8×5, 9×6, 10×5, 12×3, 14×5, 15×5, 16×6, 17×5, 18×2, 19×3 |
| #1548 S02 | 26×4, 27×4, 28×3, 29×3, 30×4, 31×6, 32×5, 33×7, 34×6, 35×5, 36×5, 37×4, 38×5, 39×3, 40×5, 41×5, 42×5, 43×2 |

In each retained campaign knowledge repository, resolve tags v1 through
v35 or v44 to commits. Check the commit against each available sealed
export (28 and 37 respectively). Use `git show` on each commit's `facts.jsonl` and `provenance.json`,
parse with `knowledge.parse_records` and JSON respectively. Apply
`hygiene_trigger(records, provenance=provenance, key=commit)` and
`worklist(records, provenance=provenance, limit=None)` as in the callback.
The 50 checked versions have direct timing support. The additional 29 are
sensitivity checks across retained history, including end states. They
do not represent dispatched polls. No reconstruction of a model's response
or of a hypothetical history-enriched hygiene prompt is possible.

The live thresholds are one repairable stale citation, three mergeable pairs,
one oversized overlapping article or eight structural advisories. All reason
lists were empty. The only raw duplicate candidate was the pair of eastern
inspections at v15–35, 21 versions and 56 actual checks. Similarity varied
from 0.737 to 0.749. No citations were shared. Both facts were world-bound,
so none counted. #1548 v3–44 carried content-loss and key-churn inspection
cues for the changing pointy-stick workpiece. These cues do not enter the
advisory count. They do not by themselves establish stale support.

## Citation audit and controls

Use the session and numeric capture suffix below to find the cited PNG
under the original session's `sources/`. All 24 distinct citation files for these facts matched the session-store
SHA-256 values (13 on #1558 and 11 on #1548). Read the fact, its scope,
kind, anchor and citations at publication. The following image checks are
purposefully selected, not a random sample.

- **Repeated observation.** #1558 S01 captures 766, 8189 and 17897 show
  0.5 L and 21% on the vehicle screen. The first fact says only one of the
  pair. Matching fields do not resolve its position. The later eastern
  inspections at steps 218 and 438 are independent observations at different
  times. Western capture 8225 shows 3.4 L and 39%. All share the
  `campsite-cycles` anchor. The one raw candidate preserves corroboration,
  while merging by anchor could erase the distinction between vehicles.
- **Changing state.** #1558 S01 capture 593 shows the grass pickup row
  with 240 oil marked frozen. S02 captures 489 and 5193 lack that label.
  Capture 5321 shows the 240 in inventory. The pickup is an outcome,
  unlike the earlier observations. All three have the `field-campsite`
  anchor and world scope. A historical label is not a stale article citation.
  Object continuity is plausible but unproven. Keep the records distinct.
  See the [ranking replay](2026-12-26-briefing-retrieval-replay-1563.md)
  for the effect of ordering. No correction of identity is established.
- **Similar controls with different effects.** #1548 S01 captures 664
  and 715 show movement choices, running and a safe-mode stop. Captures
  1629 and 1670 show the change from running to walking. Both facts are
  game-wide. They serve different actions despite shared vocabulary.
- **Changing workpiece.** #1548 S01 capture 633 shows a half-finished
  stick wielded and 2519 shows a knife instead. That frame alone does
  not prove where the stick was stored. S02 captures 15918 and 17352
  show a drop and later wielding. Five recorded changes at v44 warrant
  inspection, not automatic consolidation.

No missed eligible merge or text-only stale repair was identified in these
four case families. None would warrant an automatic pass. The sole raw pair
would be a spurious merge request under a rule treating every lexical match
as sufficient. Zero such requests were dispatched. No complete human
labeling of every possible pair exists, so population recall is unknown.

**Ingestion already grouped the vehicle evidence.** Under the
[existing ingestion guidance](../../tools/curator_host/prompt.md), a
persistent location can warrant a short article. In all 18 available
exports from v15 through v35, `field-campsite-motorcycles` cites both
eastern inspections in one claim. At v35 the western claim is separate
and `field-campsite-layout` cites the first, unspecified cycle. Checking
only direct links would miss this organization. The earlier
[diagnosis](2026-12-26-wilderness-clean-reload-diagnosis-445.md) overstated
the lack of linkage in this example. The three jug facts at v35 have
no links, backlinks or citing articles. Their changing label and possession
are poor candidates for a durable location claim. Whether a temporal link
would help the player remains open. Retain the existing ingestion guidance
and world scope.

[#1416](https://github.com/CVX-Hull/enactive/issues/1416) reported 110
appearances of 20 distinct false pairs and five of 17 passes doing only
redundant structural work. Those are historical counts, not a matched
estimate here. The focused suites retained negative controls for distinct
doors, recipes, numbers and keys and positive controls for paraphrase,
co-citation and the three-pair boundary. Run
`.venv/bin/python -m pytest -q tests/test_curator_hygiene.py tests/test_curator_hygiene_replay.py`
(71 passed).

## Cost, scheduling and display

No hygiene windows, campaign model charges or measured hygiene blocking time
were added. With positive thresholds reduced to one, the fixed replay also
adds zero windows, $0 and zero dispatch delay. An intentionally overbroad
rule using even one world pair would flag 56 poll opportunities across
12 checked versions. They are not 56 projected calls. A pass would change
window counts, cooldown, digest suppression, possibly the repository and
the future poll schedule. There is no observed per-pass cost in either run.

As a scheduling sensitivity check, compare each content poll's end with
the next recorded ingestion poll's start. The frozen hygiene ceiling was
150 seconds and eight requests. The gap was under 150 seconds for 29/37
and 37/52 in #1558 and 34/56 and 58/81 in #1548. Among the 56
world-pair opportunities specifically, the gap was under
150 seconds at 4/4 in S01 and 37/52 in S02, or 41/56 overall. This
measures possible contention for a full-length pass. It is neither
actual delay nor a forecast. No external calls, native execution or
mutations of sealed evidence were needed.

The viewer already passes through the recorded state and count.
[Curator details](../../web/app/curator.js) and
[records](../../web/app/records.js) both say windows are pending. Prefer
“Confirmed windows since hygiene” with a session-start explanation when
none has run, plus “Hygiene state” alongside current drain and coverage. Explain that
drain may preserve the last decision and that the breaker can instead
report cooldown or half-open based on time. Keep the last decision visible when
recorded. A separate
display change should check C-SPECTATOR parity across live and recorded
views, missing fields, a completed pass, and a drained zero-backlog fixture
with a positive count. Keep the wire and player/curator prompts untouched.
No C-LLM-SURFACES change is needed for labels alone. A future prompt or
worklist change would need separate review of that control, trigger replay
and confirmation that ingestion and world-specific history are preserved.
