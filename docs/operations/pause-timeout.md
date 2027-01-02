---
owner: maintainer
review_trigger: Responsibility, supported behavior, interfaces or qualification change
status: active
---

# Pause, timeout and recovery

Emergency Pause immediately and permanently fences automation and terminates the
supervised admission. Use the browser’s
[Pause control](campaign-supervision.md#freeze-launch-and-inspect). The gateway
forwards `{}` to the custodian. The supervisor records `loop`, `fault`, `spend`
or `other` as the operator’s reason, and records `unspecified` if the reason is
missing or unknown. Emergency Pause pre-empts [post-fence report grace](../contracts/player-host.md#settlement-and-handoff). There is no
manual save window or same-lineage recovery, including from an autosave.
[Pause contract](../contracts/computer-control.md#passive-spectator-reads-and-operator-pause).

The actor’s `computer_stop` and custodian cancellation also fence automation.
Real input in the native window takes precedence and fences synthetic input.

The Python stop event latches before executor/DB waits. A separate send lock has
a bounded Pause send; failure shuts down the socket write side to signal EOF.
The receive side remains open to collect original receipts. Report stop-requested
separately from native-confirmed Pause, especially during backpressure or failure.

On partial/unknown input or lost transport:

1. Retain the original operation ID and result/uncertainty. Do not repeat the action.
2. Collect `computer_result` for mechanical work or `player_result` for player-service work. Reads have no effects and never restore custody.
3. Preserve original charged resources and deadlines. A later receipt does not erase the earlier transport uncertainty.
4. Stop the finite run and inspect its owned cleanup receipts. Do not hand off, rearm or reopen a used package to continue input.

An invalid request known to have no submission may support a new explicit corrected
choice. A missing response does not prove nondelivery. The original complete
sequence is validated before its first effect; native emitted input cannot become
an undelivered rejection. [Exact contract](../contracts/computer-control.md#computer-operations-and-custody).

## Request finish-up

For a planned stop, request finish-up on the active admission while it still has
time and budget within its frozen limits.

```sh
python -m tools.campaign_resume request-finish-up --run .runtime/state/computer-sessions/RUN --reason "Ready to stop"
```

The one-shot request uses the existing orderly-stop control. The deciding
player chooses how to wrap up. Hard limits and Emergency Pause remain in effect.
After closure, use [clean-stop Resume](campaign-run.md#clean-stop-resume) to
verify eligibility and build a fresh admission in the same lineage.

## Operator recovery

Inspect the retained evidence after the run closes. Record any manual
intervention and observed effects. A run whose custody or persistence is
uncertain is ineligible for clean-stop Resume.

An active successor that failed after actor admission can be eligible for
[aborted successor recovery](campaign-run.md#recovering-an-aborted-successor).
The operator command requires positive evidence of takeover-free native shutdown
and a live userdir matching the failed admission's closeout digest. It restores
the last clean checkpoint's verified snapshot before another admission can be prepared.

The custodian closes its channel and terminates/reaps only exact owned children
and groups. Normal exit zero is sampled before forced signals and stays distinct
from process absence and player save claims. Unknown cleanup stays unknown; do
not kill unrelated processes or adopt a retained PID. A new run needs fresh
explicit admission/stores after the prior owner is closed.

[Operations index](../runbook.md).
