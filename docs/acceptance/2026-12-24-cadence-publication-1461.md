---
owner: lead
status: historical
kind: measurement
date: '2026-12-24'
scope: 'Prospective #1461 cadence amendment and reproduction of three rates from six sealed #1424 sessions at $0'
---

# Publishing all seven cadence measures for #1461

## At a glance

All three derived rates reproduced the published values for both earlier starts.
The [owner decision](../decisions/owner-decisions.md#cadence-publication-1461) changes
where three measures are published before any Stage 2 launch. No play or spending
was authorized. The [original freeze](2026-12-18-post-1442-five-surface-validation-stage1-freeze-1461.md)
required all seven in `evaluation-record/2`. Its dry run checked four direct families.
Describing the other three as report calculations in the issue did not amend that
requirement. This is a prospective deviation from S5. The original document
(SHA-256 `5f391a87dc6504b0098e7a0be2952aebac505d5757205f15f169817672cb3542`)
and Stage 1 receipt (`291fdd0d9f5283541aa2a21677af652a8c96a95fec0d43603b0aa1a39d076e97`)
remain unchanged.

## Stage 2 publication and verdict

Apply the original scorecard with only the S5 publication clause replaced below.
Keep S1–S4, the exposure rules and the live spectator requirement. Record this amendment’s
commit and file SHA-256 alongside the original freeze in the [campaign brief](../workflows/campaign-admission.md).
The closed runtime manifest stays unchanged.

For each start, publish one cadence section in the Stage 2 measurement record.
Identify each admission and cite its sealed evaluation, receipt, replay inputs
and live probe. Show the four direct families by admission from the finalized
[evaluation record](../contracts/evaluation-record.md#metrics-version-1).
Keep the recorded counts, denominators, keys and missing-data annotations.

| Direct measure | Required result for each admission |
| --- | --- |
| No effect | `no_effect.count` and `no_effect.longest` |
| Loop | `loop.count` and `loop.longest` |
| Host stalls | `host.stall_notices` |
| Runs outside play | `mode.out_of_play_run` for each of `p50`, `p95`, `max`, with sample size |

Both event counts carry completed decisions as denominator. The longest runs
and host notice count are absolute. Retain an explicit `no_runs` with sample
size zero for an observed empty distribution. Missing records cannot establish
an empty distribution.

In the same section report the three derived rates below. Show the inputs for
every session, sum numerator and denominator separately within each start,
then divide and round for display. Keep starts separate. Use each admission
exactly once. The rates describe cadence. None establishes useful decision latency.

| Derived measure | Calculation | Source |
| --- | --- | --- |
| Completed decisions per active wall hour | `3600 × completed inputs / receipt seconds` | [Endurance evaluation](../contracts/measurement-tools.md#endurance-evaluation-endurance-eval5), `sessions[].exposure.hands_on_decisions` and unrounded `wall_seconds` from receipt end minus start. Exclude time between sessions. |
| Changed captures (%) | `100 × (comparable − unchanged) / comparable` | [Timeline](../../harness/evaluation/core/live_timeline.py), `input.frame_unchanged_rate` row. Use `denominator` for comparable inputs and `count` for unchanged inputs. Report `value.excluded` separately. |
| Mid-window eviction rewrites per 1,000 foreground attempts | `1000 × baseline rewrites / foreground attempts` | [Prefix replay](../../tools/eviction_prefix_replay.py), `total.policies.baseline.mid_window_eviction_rewrites` and `total.foreground_attempts` including retries. Use recorded requests with default projection, without wire transcoding. |

**Fail** after any live admission if a required measure or its evidence is
missing, any aggregate rate lacks a positive denominator, a session is
omitted, any exercised admission lacks a successful live `spectator-probe/1` against
`spectator-view/18`, or any failed probe is unattributed. **Pass** after at
least one admission only if all seven are published as specified and all probe
conditions hold. **Inconclusive** if no admission launched. Preserve the original
Fail → Pass → Inconclusive order. Do not replace missing data with zeros.

## Reproduction on historical evidence

At `d36dd94b` a one-off read-only calculation reproduced the three published
[#1424 rates](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) separately
for Reference and Diverse. The inputs are the existing sealed campaign bundles
([Reference manifest](../../data/evidence/authentic-campaign-ref-1424-r1-984932c4-campaign.sha256),
[Diverse manifest](../../data/evidence/authentic-campaign-div-1424-r1-984932c4-campaign.sha256)).
Each contains three sessions. No visual PNGs were opened.

| Start | Decisions/hour | Changed captures | Rewrites/1,000 |
| --- | ---: | ---: | ---: |
| Reference | 476.68 | 97.14% (58 unchanged of 2,028 comparable, 0 excluded) | 8.70 (20/2,298) |
| Diverse | 429.98 | 97.09% (68 unchanged of 2,333 comparable, 0 excluded) | 7.08 (19/2,683) |

To reproduce, work within each bundle's `staging/` directory. Read the summed
`exposure` fields in `endurance-eval.json` at full precision. Sum the `total`
fields named above from `eviction-prefix-s01.json` through `eviction-prefix-s03.json`.
Open each of the three `evaluations/*/5-cdda-3.sqlite3` files read-only and immutable.
Sum the three columns of this query and apply the formulas above.

```sql
SELECT count, denominator, json_extract(value, '$.excluded')
FROM metrics WHERE name = 'input.frame_unchanged_rate';
```

This verifies the arithmetic on older sealed evidence only. The historical
sessions cannot exercise current evaluator emission, live spectator parity or
the Stage 2 verdict. No evaluator, viewer or ledger schema changes follow.
