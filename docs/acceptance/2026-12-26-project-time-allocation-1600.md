---
owner: lead
status: historical
kind: measurement
date: '2026-12-26'
scope: 'Where delivery, delegation and campaign time went during 20–26 December and across available Enactive history, with the limits of each clock (#1600)'
---

# Where Enactive spent time

## At a glance

**Responsiveness and spectator work together accounted for under 2%
of weekly delivery time and under 2% of recorded delegate time.**
The proposal gives them 30% of lead attention, a different measure. Even after attention shifted
back to gameplay on 25–26 December, their combined share was only
2.4% of delivery time and 3.3% of delegate time.

Video dominated the week. Earlier, memory and the engineering work
of choosing and evaluating coding agents absorbed much more time.
These efforts bought different things. The owner accepted an episode,
and the system can carry knowledge through a clean reload. Whether the
player uses yesterday's work well remains open.

There is no complete record of lead attention. The comparison uses
two observed clocks with different gaps. The proposed split in
[#445](https://github.com/CVX-Hull/enactive/issues/445) is a planning
reference for the next 40 hours of lead attention, including occupied
supervision. It sets no acceptance threshold or spending authority.

## Comparing the same outcomes

The week covers 20–26 December 2026 UTC through main at
[`31e44148`](https://github.com/CVX-Hull/enactive/commit/31e44148334a3d5b0632c6506e1a42d2d998ca7c).
The last day is partial. History starts on 17 October for commits,
18 October for matched pull requests and 20 November for delegate
records. Each column uses its own denominator. Percentages are rounded.

| Primary outcome | Proposed | Week delivery | Week delegates | Project delivery | All recorded delegates |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gameplay and autonomy (G) | 45% | 32.3% | 22.0% | 35.8% | 21.2% |
| Memory and continuity (M) | 15% | 3.9% | 1.6% | 44.8% | 31.3% |
| Useful responsiveness (R) | 20% | 1.2% | 0.7% | 2.2% | 3.2% |
| Spectator and control (S) | 10% | 0.5% | 1.1% | 4.5% | 4.9% |
| Shared engineering and upkeep (E) | 10% | 13.1% | 2.5% | 11.2% | 31.6% |
| Video and narrative (V) | 0% | 44.5% | 67.2% | 1.4% | 7.4% |
| Second-game investigation (P) | 0% | 4.4% | 4.9% | 0.1% | 0.4% |
| **Hours measured** | **40 planned** | **10.77** | **18.12** | **424.86** | **208.86** |

**Delivery** counts each second covered by at least one merged pull
request from its first listed commit or opening, whichever came first,
to merge. Simultaneous requests share the second equally. This includes
review, CI, waiting and idle time. It misses research, implementation,
rendering and live supervision before the first recorded event. A fast
merge can conceal hours of work. **Delegates** sum recorded attempt
durations, including parallel work, across all three engineering hosts.
They omit the lead and have no rows dated 21 December. Neither series
can establish the exact labor split. Never add the two columns.

## What drives the differences

- **Video was a concentrated investment.** [Episode One](2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md)
  alone accounts for 176 attempts and 36,602 delegate seconds, 56.1%
  of the week. Video overall took 12.18 delegate hours. On 25–26 December
  its share fell to 0.7%, while gameplay reached 73.9% of delegate and
  63.0% of delivery time. The week spans a change in priority.
- **Engineering experiments explain much of the historical overhead.**
  The four evaluation studies [#973](https://github.com/CVX-Hull/enactive/issues/973),
  [#991](https://github.com/CVX-Hull/enactive/issues/991),
  [#993](https://github.com/CVX-Hull/enactive/issues/993) and
  [#994](https://github.com/CVX-Hull/enactive/issues/994) account for
  733 attempts and 28.11 delegate hours, 13.5% of the ledger.
  They are a subset of E. Reviewers across all outcomes took 40.1%
  of recorded time and 45.3% in the week. That role includes product
  verification. Treating all review as overhead would double count
  it and confuse calibration with independent acceptance.
- **Budget work was visible but smaller in these records.** The two
  [pricing](2026-12-26-wilderness-price-coverage-1593.md) and
  [workspace](2026-12-26-wilderness-workspace-fees-1595.md) issues
  (#1593 and #1595) account for 547 delegate seconds, 0.8% of the week.
  Their PRs (#1594 and #1596) account for 721 delivery seconds, 1.9%.
  Both include code changes. These are narrow examples within gameplay.
  They miss pre-commit investigation and the subsequent prelaunch pause.
  They cannot price routine administration or justify repeated billing checks.
- **Memory is sensitive to long reviews.** The mixed [discovery and
  memory PR](https://github.com/CVX-Hull/enactive/pull/180) alone spanned
  74.4 hours. As a sensitivity check, summing at most 30 minutes per PR
  without sharing overlaps gives 37.3% memory and 22.3% shared engineering
  across 193.01 hours. Even then responsiveness gets 2.8% and spectator
  work 6.1%. The cap is illustrative. It does not recover labor.
- **The experience gap survives the change of focus.** Only two of
  78 weekly deliveries primarily addressed responsiveness and one
  primarily addressed the spectator. Mixed campaigns also exercised both.
  [Changed screens](2026-12-26-visible-progress-1568.md) included corrections.
  Useful progress needs the time to a visible consequence, including
  repeated interactions and response waits. A sampled view also leaves
  open whether a person could follow the player's reasoning.

## A third clock for play

The [current admissions](../../data/evaluation/runs.jsonl) include six
ending in the week, five orderly stops and one post-actor failure.
They total 24,036 wall seconds (6 h 40 min 36 s). Across the 19 current
and 192 [historical rows](../../data/evaluation/runs-historical-v3.jsonl),
211 distinct sessions total 401,158 seconds (111.43 hours). The earliest
end is 6 November. [October activity](2026-10-28-organic-play.md) falls
outside these files. The [ledger contract](../contracts/run-ledger.md)
separates formats. These are recorded admission windows, including
failures and closeout. They can overlap other work. They measure neither
active play nor human supervision and cannot give a lifetime gameplay share.

## Reproducing the comparison

One-off tabulation from the [frozen classifications and times](assets/project-time-1600.json).
The asset holds short commit IDs unique in the sample, UTC epoch seconds
and the primary issue groups. A missing PR is null. No account data or
private transcripts are needed.

1. At the asset's cutoff use `git log --first-parent --reverse --format='%H %ct %s'`.
   Join the full commit ID to GitHub's `mergeCommit.oid` for merged PRs
   into main. Read `number`, `createdAt`, `mergedAt` and the first
   `commits(first:1).nodes[].commit.committedDate`. All 863 PRs matched.
   The first 28 of 891 commits have no matching interval. They count
   toward history only. Assign each delivery to the UTC date of the main
   commit and include its whole interval. The week has 78 matched PRs.
2. For each window sort the distinct interval endpoints. Divide each
   adjacent gap among the requests active at its left edge, excluding
   those already ended. Sum by area and divide by the union of intervals.
   The denominator is 38,774 seconds for the week and 1,529,512 overall.
   For the sensitivity use `min(1800, merged - min(first_commit, opened))`
   per PR and sum directly. For the last two days use 25 December UTC
   as the lower bound (19,846 delivery and 17,173 delegate seconds).
3. Read [the attempt ledger at cutoff](https://github.com/CVX-Hull/enactive/blob/31e44148334a3d5b0632c6506e1a42d2d998ca7c/data/evaluation/coding-agent-attempts.jsonl)
   by `date`. Sum `wall_seconds` by `issue` using the 297 issue mappings,
   or separately by `role`. The week has 403 rows and 65,214 seconds.
   All 2,861 rows sum to 751,895 seconds. Use the same revision for
   both run ledgers, select by UTC `ended` date, check distinct `session`
   values and sum `wall_seconds` across all outcomes.
4. Classification is judgment from commit subjects and issue scope.
   Reviews, tests, documentation and campaign-specific admission work
   follow the outcome served. Working plans, curator and reload continuity
   go to M. Latency, cadence and reaction controls go to R. Common
   infrastructure, CI, governance and agent comparisons go to E. A
   mixed issue gets one label, including all its delegates. For example
   #445 includes some backlog and memory analysis under G. A viewer fix
   inside a campaign can therefore be invisible in S. Reassign the
   corresponding row or issue in a copy of the asset to test a different
   reading. Counts and primary labels cannot measure effort within a task.
