---
owner: lead
review_trigger: Supervision stop rules, target binding, process ownership or Pause changes
status: active
---

# Supervise a finite development test

The [test supervisor](../../tools/campaign_supervision.py) wraps the maintained
[campaign custodian](campaign-run.md). It belongs to test operation, outside the
player context. The independent guardian owns the original custody deadline, Pause
receipt and owned wrapper cleanup; the existing custodian owns native input,
original allowances and native/host cleanup. The gateway serves the page, relays
passive status and source reads, forwards bounded viewer reads and verified Pause, and
never actor tools. A separate read-only viewer runs outside supervision.

Nobody is required to watch a run. Supervision asks for no acknowledgement and
generates none. An unwatched run can loop, or continue after the character dies,
until a run limit or the operator's Pause stops it. The limits are the package's
original mechanical input, request, frame and byte limits, host time and dollar budget, which
the custodian enforces, and the custody deadline: the guardian terminates the
custodian at the original `wall_seconds` bound, whatever the operator conversation
is doing. The lead cancels on first observed death or replacement.

This is a Mac finite-test helper. Source delivery grants no gameplay/provider
spending or new admission. General unattended operation remains unqualified.

## Process ownership and credentials

```mermaid
flowchart TB
  accTitle: Supervised processes, input custody and spend of one campaign run
  accDescr: The guardian runs the gateway and the loopback spend broker as threads of its own process and launches each child in its own process group. The custodian and keep-awake process are supervised. The viewer and the optional curator runner are not, and their exit never stops play. The custodian runs the driver and owns the game and the single input writer. It starts the player host, which owns its MCP child. Only the spend broker holds provider keys. The guardian issues scoped capability URLs, never a raw key, for the player and reflection lanes through the custodian, for the curator runner, and for Sleep. Every model request goes through the broker, which holds and settles it against the one shared rolling spend-authorization/2 envelope. No process starts or settles a per-lane slice. Pause revokes every capability.
  U["Operator"] -->|"Pause with a reason"| W
  U -->|"Signal"| G
  subgraph GP["Guardian process, campaign_supervision.py"]
    G["Guardian<br/>Custody deadline, Pause receipt, owned cleanup"]
    W["Gateway thread, campaign_watch.py<br/>Page, passive reads, Pause"]
    B["Spend broker thread, spend_broker.py<br/>Holds the provider keys"]
  end
  subgraph S["Supervised run: loss of any part ends it"]
    C["Custodian and driver, campaign_run.py<br/>Own group, single input writer"]
    K["Keep-awake, caffeinate<br/>Own group"]
    N["Game, OwnedTarget<br/>Own group"]
    H["Player host<br/>Own group, capability URL only"]
    M["stdio MCP adapter<br/>In the host's group"]
  end
  subgraph R["Not supervised: exit never stops play"]
    V["Viewer, harness.viewer<br/>Own group, read-only"]
    L["Curator runner<br/>Own group, capability URL only"]
    X["Sandboxed curator host<br/>Own group, capability URL only"]
  end
  G -->|"Starts, revokes every<br/>capability on Pause"| B
  G -->|"Launches and closes,<br/>passes player and reflection capabilities"| C
  G -->|"Launches and closes"| K
  G -->|"Launches and closes"| V
  G -->|"Launches with --curator-runner,<br/>passes the curator capability"| L
  W -->|"Verified Pause and passive reads"| C
  W -->|"Bounded view reads"| V
  C -->|"Inherited socket,<br/>the only automated input route"| N
  C -->|"Starts per actor,<br/>passes its capability"| H
  H -->|"Starts, sends sequential tool calls"| M
  M -.->|"HTTP with the actor's capability"| C
  L -->|"One session at a time"| X
  H -->|"Model requests"| B
  X -->|"Model requests"| B
  D["Spend ledger, spend-authorization/2<br/>.runtime/spend-authorizations/ID/ledger.sqlite3"]
  B -->|"Holds and settles each request<br/>in the shared rolling envelope"| D
```

This diagram answers “Which process owns what in one supervised run, and which can
spend or send input?” Boxes are processes, threads and the SQLite WAL spend ledger. Solid
arrows are launches, calls or signals as labelled. The dashed arrow is the MCP adapter's
call back into the custodian. “Own group” is a process group of its own. The frames
separate the guardian's own process, the processes whose unexpected loss ends the run,
and those whose exit does not. Only the custodian sends automated game input.

Only the supervisor-owned [spend broker](../../tools/spend_broker.py) holds provider
keys. The guardian resolves them from the environment or the mapped keychain items and
pins each upstream origin and route. It issues scoped loopback capability URLs, never a
key, to four lanes:

- `player` and `reflection`, through the custodian (`ENACTIVE_CAMPAIGN_CAPABILITIES`) to
  each player host;
- `curator`, to the curator runner, whose sandboxed host uses it;
- `sleep`, published in `private/sleep-broker-url` for the
  [Sleep worker](curator-hosts.md#inter-session-sleep-consolidation).

Every request takes a hold from the one shared rolling `spend-authorization/2` envelope
and settles best-effort against it: the exact provider cost when reported, a token
estimate when a stream was cut, otherwise a diagnosed `missing_usage` row. The envelope
keeps the protected finish-up reserve. No process starts or settles a per-lane slice, and
no package carries its own spend limit. Pause revokes every capability at once. A broker
that stops, or an envelope within `finish_up.grace_seconds` of expiry, requests an orderly
finish-up. The game, MCP adapter, player and curator hosts, gateway, keep-awake process
and viewer hold no key. The sections below own [launch](#freeze-launch-and-inspect) and
[cleanup](#failure-and-owned-cleanup).

## Freeze, launch and inspect

1. Prepare the exact clean source and fresh `campaign-run/17` package through the
   [campaign procedure](campaign-run.md). Resolve scope, spending, original
   resources, ending reserves and stop rules before admission. Preserve original
   saves and failed chains; old experiment launchers stay historical evidence.
   Freeze the Board and matching route and package reflection values. On Resume,
   check the [verified closure and digest](campaign-run.md#clean-stop-resume).
2. Supply the selected route's credential: export its environment variable, or
   map it to your own keychain item in the git-ignored `.runtime/credentials.json`
   ([setup](../setup.md#install-the-generic-gameplay-host)). The supervisor reads a mapped
   item with `security find-generic-password` only when the variable is unset, and
   gives the value only to its own spend broker; every child receives capability URLs,
   executable lookup and locale, never a key. No global permission entry is installed.
3. Invoke from the selected checkout through engineering command permissions:

   ```sh
   .venv/bin/python -m tools.campaign_supervision --run .runtime/computer-sessions/SELECTED
   ```

   Add `--runs DIR` to let the viewer list archived run directories beside the live run.
   Repeat `--curator-drafts LABEL=DIR` to let the viewer read configured curator
   state directories (`drafts/` and `drafts-archive/` manifests, [draft contract](../contracts/spectator-view.md#curator-drafts)).
   Repeat `--curator-sessions LABEL=FILE` to select terminal curator close-out
   receipts by operator-supplied alias ([session contract](../contracts/spectator-view.md#recorded-curator-sessions)).
   Repeat `--curator-results LABEL=FILE` to let the viewer read explicitly selected
   current result journals or snapshots. Labels are unique and browser selection never
   accepts a filesystem path. These optional arguments go only to the unsupervised
   viewer; they do not change the frozen player package, credential routing, custody
   or Pause. The [recorded-result contract](../contracts/spectator-view.md#recorded-curator-results)
   owns bounds, source states and snapshot identity.

   With `--curator-runner CONFIG`, supervision validates the configuration before
   reservation using `live_runner.read_config`. The configured knowledge repository's
   state directory supplies `--curator-drafts live=DIR` and its `gate.jsonl` supplies
   `--curator-results live=FILE`. An explicit `live=` label overrides the automatic
   source for that option. The gate can create the directory after launch.

   Add `--curator-runner CONFIG` to run the [curator runner](../components/curator.md#runner-windows)
   beside play, with a `curator-runner-config/4` file
   ([`tools/curator_host/live_runner.py`](../../tools/curator_host/live_runner.py) states its fields).
   The supervisor then creates `curator-read.lock` and the runner's directory
   `curator-runner/` in the run directory before the custodian starts, and starts the
   runner after the custodian as an unsupervised child with no provider key: the
   broker holds the curator routes' keys, and the runner receives only the `curator`
   capability URL (`ENACTIVE_CURATOR_BROKER_URL`).
   A package that sets [`live_knowledge_updates`](campaign-run.md#live-knowledge-updates)
   receives the versions the runner leaves in `curator-runner/delivered/`.
   Without the option neither is created. With it, a package that already holds either
   is refused before the reservation, so the refusal leaves the package usable. A live run with the runner needs the owner's
   approval of its price ([operator permissions](../operator-permissions.md)).

4. Open the exact printed gateway URL to observe play and reach Pause. The
   supervisor starts the viewer as an unsupervised child on a free loopback port; if
   the page shows **viewer unavailable**, play, the frame and Pause are unaffected, and
   the cause is in the run directory's `viewer-stderr.txt`. Its exit is never a stop.
   See [viewer procedures](start-observe.md#viewer-procedures) for run navigation.
5. Use the page's **Pause** for immediate control and choose its reason (loop,
   fault, spend or other). The page asks for a reason, but the gateway never refuses a
   stop over one: it stops first, then records the reason as given, or `unspecified`
   when it is missing or unknown. It forwards an empty Pause to the custodian and
   records the reason in `watch-terminal.json`; Pause never waits for the viewer.
   Refreshing the page cannot resume or reopen a stopped/partial package.

The page shows retained evidence: the custodian's status and the source it names,
taken from the custodian's status and source reads, never from the viewer. Human
attention, physical paint, continuous capture and useful game effects remain
separate. Repeated or older retained pixels do not become new captures.

## Failure and owned cleanup

The guardian performs no HTTP work, so blocked source or viewer reads cannot suspend
the custody deadline or delay Pause. Original custody also bounds terminal coverage:
the receipt's wall-clock end is mapped onto the monotonic clock from readiness and
must fall strictly before the custody deadline. Incomplete startup JSON is retried
under the original clocks because producers expose the pathname before buffered
close; complete invalid marker objects fail.

The expected Pause receiver comes from the newly created custodian handle, not
retained process JSON. On the supported Mac deployment, the gateway verifies the
connected loopback socket against that receiver before posting Pause. An
uncertain receiver gets no POST; the guardian still stops and owned cleanup proceeds.
This does not qualify another OS or hostile-process isolation.

When `curator_drain` is configured, the custodian publishes a drain request only
after a planned stop with no stop signal, a present `curator-read.lock`,
successful store closure, revoked input, verified native absence, quiescent
deciding hosts and a matching session. The guardian enters the drain wait only
after the custodian exits with verified terminal coverage and a planned outcome,
an active curator runner is still running, and the drain request is valid; it
stops waiting when the curator runner exits or at the earliest of the request's
drain deadline, `max_seconds` from the start of the wait, and the original
custody deadline minus `closeout_reserve_seconds`. The gateway continues to accept the original Pause
signal during this wait. Pause immediately signals the runner, whose
interruption unwinds its owned sandbox process group.

On unplanned stop, signal, startup or supervision failure, custodian/gateway termination
is requested before bounded waits. Every launched child, including the viewer and Mac
`caffeinate`, receives an explicit cleanup result. A viewer that exits early or cannot
start is recorded but is not supervision loss, and never fails startup; the curator
runner is treated the same way. The viewer and the runner are terminated with the
first requests and their groups closed last, after the custodian's bounded wait.
At that point a live curator runner gets up to 15 s to finish closing its sandbox
and model proxy and write its final records. If the wait expires, the supervisor
records `grace_expired: true`. The group helper then stops any remaining group
members. The supervisor removes `curator-runner/snapshots/`,
which a killed runner can leave holding custody copies, and records a failure to do so
without raising. The runner's sandboxed curator host runs in a process group of its
own: it can outlive a forced kill of the runner, cannot spend once the runner's proxy
is gone, and is not covered by `cleanup_verified`. The shared group helper acts
only on groups created by those exact launches. Keep-awake is process-scoped.
Cleanup errors stay visible; arbitrary OS hangs, abrupt supervisor death and
native application responsiveness remain limits.

| Close-out state | Recovery |
| --- | --- |
| Verified clean terminal with deferred lineage advancement | The supervisor waits briefly for the game lock after publishing the terminal. If advancement still fails, the terminal and receipt remain available and the claim stays active. Once the supervisor exits and the game lock is free, use [campaign resume advance](campaign-run.md#clean-stop-resume) to verify the evidence and advance the checkpoint. |

Generic stopping needs no Save, model reply or normal native exit. The player
chooses ordinary actions. Persistence, native exit, host settlement, supervision
coverage and owned absence stay distinct. Fencing inputs does not pause a live
game's clock. Apply save/reload/exit criteria in their separately frozen lane.

## Retained artifacts and assurance

| Artifact | Current version and meaning |
| --- | --- |
| `watch-start.json` | `campaign-watch-start/5`, exactly `{schema, session, claim_id, manifest_sha256, viewer_port, source_commit}`: the exclusive reservation before any child, binding the session, the lineage launch claim, the manifest digest, the planned `viewer_port` (which the gateway must match) and the source commit, published as one complete file. A prior or partial marker refuses; never delete one to rearm. |
| `watch-terminal.json` | `campaign-watch-terminal/5`, exactly `{schema, session, claim_id, manifest_sha256, outcome, ended_at, receipt_sha256, receipt_ref, pause_requested, reason}`. `outcome` is `completed`, `orderly_stop`, `failed_pre_actor`, `failed_post_actor`, `paused` or `cancelled_starting`; `receipt_sha256` and `receipt_ref` bind the custodian's `campaign-receipt/9` when there is one. Only `completed` and `orderly_stop` may advance the lineage head; `paused` leaves the session permanently terminal. |
| `private/sleep-broker-url` | The `sleep` lane's capability URL, published for the Sleep worker while the broker serves and removed at teardown. |
| `viewer-stdout.txt`, `viewer-stderr.txt` | The viewer's own output, created exclusively by the supervisor; diagnostics only. |
| `curator-read.lock`, `curator-runner/` | Only with `--curator-runner`: the read admission lock, created before the custodian and never replaced, and the runner's own directory (its record, status file and output, `stdout.txt`, `stderr.txt` and, for a package with live knowledge updates, the exported versions under `delivered/`). `watch-terminal.json` records the runner as `curator_runner` with `supervised: false`, or its launch error, and its cleanup with `exited_before_teardown`, `snapshots_removed` and, when the wait expired, `grace_expired: true`. |

Supervision and the gateway refuse watch records of any other version.

Current `computer-start/2`, `computer-ready/2` and `campaign-receipt/9` must match
the fresh owned custodian/session/source and chronology. A terminal receipt at or
after the custody deadline, a substituted receipt/manifest or unresolved cleanup
cannot certify supervision success. No wrapper receipt accepts gameplay or restores
custody.

[Guard/process tests](../../tests/test_campaign_supervision.py) and
[local HTTP/socket tests](../../tests/test_campaign_watch.py) exercise maintained code;
the [control-strip browser suite](../../tests/test_investigation_session.cjs) drives the page.
Fixtures establish protocol behavior, not native game effects, human takeover,
model competence or real timing. Retain failures before temporary-test pruning;
use a fresh owned directory. Actual use remains a separately frozen lane.

The engineering lead owns maintenance. Replace this helper when the
custodian/observer supplies the same independent custody deadline, verified Pause
and owned cleanup.

[Operations index](../runbook.md).
