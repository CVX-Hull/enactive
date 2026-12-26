---
owner: lead
status: historical
kind: review
date: '2026-12-26'
scope: 'Observer walkthrough of the current browser fixture, operator finish-up and independent Pause (#1604)'
---

# The spectator missed a request to finish

## At a glance

In the loopback fixture, the live control panel said **Finish-up — not requested** after a valid
operator request, even after the next observation. Running is still possible
during orderly finish. The false negative is the problem. It could prompt an
operator to use terminal Pause when they intended a clean stop.

Pause remained distinct and worked with the viewer offline. This was a
browser inspection on a fixture, with no game, live player or human study.

A second fixture reproduced the same field at sequence 5. The screenshot
shows only that row to exclude unrelated host details.

![Sequence 5 after the verified operator request. Source, Record and storage shows Finish-up as not requested.](assets/spectator-finish-request-1604.png)

## What a spectator could tell

On `f55fe147`, the [loopback fixture](../../tests/fixtures/spectator/real_stack.py)
served the current gateway, control and viewer pages with synthetic pixels
and activity. I used sandboxed headless Chrome for Testing 155.0.8059.79
at 1440 × 900 on macOS. The compact strip truncates some details. The
underlying status text and the visible Watch page answer different questions.

| Fixture truth | Browser evidence | Limit |
| --- | --- | --- |
| Active actor, last input complete, sequence 4 settled | Running, actor-1 active, step 4 and a control frame. The status text includes the last operation. | An active actor does not prove a decision is underway. |
| No new fixture operation for 5.3 s, status polls succeeding | Frame age rose from 2 to 7 seconds. The green status indicator remained visible. The receipt timestamp advanced in the hidden status text. Evaluation stayed at 4/4. | The image is aging. The reason could be waiting or stalled work. There was no controlled model wait. |
| Valid operator finish request, then observation 5 | Running, evaluation 5/5 and the negative finish-up line above | Neither a request acknowledgment nor evidence of delivery to a player. |
| Viewer stopped, control responding | Viewer unavailable, grey interpretation, control frame and Pause still visible | Loss of interpretation is separate from loss of control. |
| Enter on Pause, then keyboard confirmation with a reason | Warning that the run ends permanently, then one Pause submission and native pause confirmed. The fixture receiver stopped. | This checks the simulated receiver. It does not establish native game behavior. |
| Fixture custodian HTTP server closed in a separate browser test | The status error appeared and Pause remained enabled. The error warns that availability is unconfirmed. | An enabled button alone does not establish that a stop will succeed. |

The [read-only page](../../tests/test_viewer_api.py) was checked separately
at the HTTP and markup boundary. It omits the live control script, Pause
button and sheet. Its Pause endpoint returned 404. Choosing history on the
supervised page is a different operation.

## Reproduce the false negative

1. Start the [existing stack](../../tests/fixtures/spectator/support.cjs)
   in an isolated temporary directory, open its live URL and wait for
   `ready`. Match the temporary live manifest to the fixture session.
2. Only in that fixture, call [request_finish_up](../../harness/finish_up.py)
   with the live directory, fixture session and `CAUSE_OPERATOR`. Read
   the request back, matching the winning ID, session and cause.
3. Use the fixture's `advance(1)`. Wait for sequence 5 on the control
   strip. Expand **Source → Record and storage** and allow further polls.
   The live status had a null `storage.finish_up_id` and no emergency
   stop. The panel still said “not requested”. No intercepted responses
   or modified schemas were used.
4. Stop only the fixture viewer and wait for the unavailable banner.
   Open Pause with Enter. Confirm with a reason and check the stopped
   receiver and disabled button. The page reported no unexpected errors.

The [store](../../harness/computer/store.py) sets the ID in its eviction
result only under disk pressure. [Runtime status](../../harness/computer/runtime.py)
reports cached storage information. The [browser](../../web/app/control.js)
interprets the missing ID as absence of *any* request. A refreshed storage
sample cannot settle that question.

The smallest honest correction is to label the field as storage evidence
and show “unknown” for overall finish-up when there is no authoritative
signal. To say “requested” for all causes, use the validated session
request independently of storage. Distinguish a request from delivery,
completion and [terminal Pause](../operations/pause-timeout.md#request-finish-up).
