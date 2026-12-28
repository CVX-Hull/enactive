---
owner: lead
status: historical
kind: measurement
date: '2026-12-27'
scope: 'Recorded Watch navigation across a plan change on one capture (#1643, #143)'
---

# Two steps shared a picture and needed different plans

## At a glance

On the [retained return](2026-12-27-water-treatment-after-reload-1638.md#what-a-returning-observer-could-find),
the exact action card and pixels matched in all nine views on both builds.
The displayed time and plan matched in six on `89d56c60` and all nine with
the [repair](https://github.com/CVX-Hull/enactive/issues/1643).
This checks a known route. The original discovery failure and missed
water project stand.

## Matched reading

Step 602 was an input at 23:16:52 UTC. Revision 71 arrived at 23:17:00.
Step 603 was an observation by the next actor at 23:17:14. Both used
capture 19057. A URL alone could not distinguish the plans.

| Route in order | Baseline | Repaired |
| --- | --- | --- |
| Load 602, Next, Back | 602 r70, **602 r70**, 602 r70 | 602 r70, 603 r71, 602 r70 |
| Same-tab step links to 603, 602 and 606 | **602 r70**, 602 r70, 606 r71 | 603 r71, 602 r70, 606 r71 |
| Fresh 603, Back, Next | 603 r71, **603 r71**, 603 r71 | 603 r71, 602 r70, 603 r71 |

The three stale views also had the wrong active work, situation and plan
digest. The selected step, source and exact intent alone missed all three.
Several cards can describe the same picture. Step 606 used a different one.

## Recheck

Use the [sealed review and recorded viewer procedure](2026-12-27-water-treatment-after-reload-1638.md#reproduction-and-retention)
on scratch copies. In sandboxed Chromium at 1440 × 1000 follow the table
using the recorded run and step hash links, opening the plan reader.
Use the review's `pair.cjs` comparisons against `second.steps` for the
numbered intent, canvas RGBA digest, source, active item, situation and
verified plan digest. Check the timeline number, frame label and reader
against each step's wall time in the evaluation database and the revision
against the sealed join. Allow three seconds after Next and at least
650 ms elsewhere once the card, source and reader are present.

On the repaired page, delaying the 603 decode retained 602. Switching to
606 and releasing the old decode left 606 in place. Rejecting the next
602 decode labelled the retained 606 picture and kept r71. Next recovered
603. Switching to opening step 615 and back to 602 settled at r33 and r70.
The same-actor browser regression in `tests/test_viewer.cjs` failed before
the repair and checks Hold and release. The investigation suite checks
eviction of both references. These are offline observations. Live control
coverage, discovery speed and human comprehension remain separate.
