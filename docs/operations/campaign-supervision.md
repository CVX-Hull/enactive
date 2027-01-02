---
owner: lead
review_trigger: Supervision stop rules, target binding, process ownership or Pause changes
status: active
---

# Supervise a finite development test

The [test supervisor](../../tools/campaign_supervision.py) wraps the maintained
[campaign custodian](campaign-run.md). It belongs to test operation, outside the
player context. The supervisor owns the lineage launch claim, the spend broker, Emergency
Pause and owned wrapper cleanup; the existing custodian owns native input,
the frozen package bounds and native/host cleanup. The gateway serves the page, relays
passive status and source reads, forwards bounded viewer reads and the Pause request, and
never actor tools. A separate read-only viewer runs outside supervision.

Nobody is required to watch a run. Supervision asks for no acknowledgement and
generates none. An unwatched run can loop, or continue after the character dies,
until the operator's Pause or an orderly finish-up stops it. There is no wall-clock
custody deadline and no per-admission input, request, frame, byte or actor limit
([run bounds](campaign-run.md#storage-and-recovery-bounds)). Finish-up triggers are the
[recorded causes](campaign-run.md#ending-reserve-and-external-stop), of which the supervisor
raises two: a stopped broker and an envelope within `finish_up.grace_seconds` of its expiry.
The lead cancels on first observed death or replacement.

This is a Mac finite-test helper. Source delivery grants no gameplay/provider
spending or new admission. General unattended operation remains unqualified.

## Process ownership and credentials

```mermaid
flowchart TB
  accTitle: Supervised processes, input custody and spend of one campaign run
  accDescr: The guardian runs the gateway and the loopback spend broker as threads of its own process, watches for broker failure and envelope expiry, and launches each child in its own process group. Before Actor 1 is admitted and before the broker opens dispatch, the guardian enforces a bounded pre-admission readiness handshake: viewer /api/view/runs through the gateway, custodian ready.json plus /api/status through the gateway, and any configured curator runner's first fresh store poll. Failure or timeout before release ends as failed_pre_actor at $0; Pause can win at any point. Once the guardian commits the private admission-release file atomically against Pause, ADR 008 mid-run isolation applies: loss of the custodian or native game ends the run (while a verified pre-dispatch player-host abort can recover with a successor actor inside the same lease under the package's rolling recovery breakers), whereas viewer, keep-awake helper, and curator runner exits never stop play. The custodian runs the driver and owns the game and the single input writer. EOF on the guardian's ownership pipe cancels custody. It starts the player host, which owns its MCP child. Only the spend broker holds provider keys. The guardian issues scoped capability URLs, never a raw key, for the player lane through the custodian, and for the curator runner. Every model request goes through the broker, which holds and settles it against the one shared rolling spend-authorization/4 envelope. The ledger retains unresolved exposure when usage is missing. No process starts or settles a per-lane slice. Pause revokes every capability.
  U["Operator"] -->|"Pause with a reason"| W
  U -->|"Signal"| G
  subgraph GP["Guardian process, campaign_supervision.py"]
    G["Guardian<br/>Pre-admission gate, broker watch, Pause receipt, owned cleanup"]
    W["Gateway thread, campaign_watch.py<br/>Page, passive reads, Pause"]
    B["Spend broker thread, spend_broker.py<br/>Holds provider keys; closed until admission"]
  end
  subgraph S["Supervised run: custodian/game loss ends it; verified pre-dispatch host aborts may recover"]
    C["Custodian and driver, campaign_run.py<br/>Own group; waits for admission release before Actor 1"]
    N["Game, OwnedTarget<br/>Own group"]
    H["Player host<br/>Own group, capability URL only"]
    M["stdio MCP adapter<br/>In the host's group"]
  end
  subgraph R["Pre-admission checked; post-admission isolated (ADR 008: exit never stops play)"]
    V["Viewer, harness.viewer<br/>Own group, read-only"]
    K["Keep-awake, caffeinate<br/>Own group"]
    L["Curator runner<br/>Own group, capability URL only"]
    X["Sandboxed curator host<br/>Own group, capability URL only"]
  end
  G -->|"Starts, revokes every<br/>capability on Pause"| B
  G -->|"Launches and closes,<br/>passes the player capability"| C
  G -->|"Ownership pipe<br/>EOF cancels custody"| C
  G -->|"Launches and closes"| K
  G -->|"Launches and closes"| V
  G -->|"Launches when lineage config names a curator,<br/>passes the curator capability"| L
  W -->|"Verified Pause and passive reads"| C
  W -->|"Bounded view reads"| V
  C -->|"Inherited socket,<br/>the only automated input route"| N
  C -->|"Starts per actor,<br/>passes its capability"| H
  H -->|"Starts, sends sequential tool calls"| M
  M -.->|"HTTP with the actor's capability"| C
  L -->|"One session at a time"| X
  H -->|"Model requests"| B
  X -->|"Model requests"| B
  D["Spend ledger, spend-authorization/4<br/>.runtime/state/spend-authorizations/ID/ledger.sqlite3"]
  B -->|"Holds and settles each request<br/>Retains unresolved exposure"| D
```

This diagram answers “Which process owns what in one supervised run, and which can
spend or send input?” Boxes are processes, threads and the SQLite WAL spend ledger. Solid
arrows are launches, calls or signals as labelled. The dashed arrow is the MCP adapter's
call back into the custodian. “Own group” is a process group of its own. The frames
separate the guardian's own process, the processes whose unexpected loss ends the run,
and those whose exit does not. Only the custodian sends automated game input.

The supervisor keeps the ownership pipe's write end until it reaps the custodian.
The pipe is the custodian's one bound channel from the supervisor: it carries exactly the
admission token line once, at admission, and otherwise only EOF. Any other bytes are refused.
The custodian inherits the read end and cancels custody on EOF, fencing input and
closing its owned processes if the supervisor exits first. The native launch gate
waits for the custodian to durably publish `native-process.json` before it executes
the game in the recorded process group.

Only the supervisor-owned [spend broker](../../tools/spend_broker.py) holds provider
keys. The guardian uses `tools/credentials.py` to resolve them from the environment or
the mapped keychain items and pins each upstream origin and route. It gives two lanes
scoped loopback capability URLs without exposing the keys:

- `player`, through the custodian (`ENACTIVE_CAMPAIGN_CAPABILITIES`) to
  each player host;
- `curator`, to the curator runner, whose sandboxed host uses it;

Every upstream request takes a hold from the shared rolling `spend-authorization/4` envelope.
The broker settles at the reported cost when available. A `missing_usage` settlement retains
the full hold ceiling as unresolved exposure without usable usage, or the portion above a
token-based estimate when only token counts are available. A verified pre-output Flex capacity
refusal settles as `capacity_deferred` with zero cost and zero exposure. The persisted
failure breaker uses `route:lane:tier`, so Flex failures leave the Standard breaker independent.
A request body that times out receives `408 client-timeout` before a hold is placed.
See [spend authorization](campaign-run.md#spend-authorization). The envelope
keeps the protected finish-up reserve. No process starts or settles a per-lane slice, and
no package carries its own spend limit. Pause revokes every capability at once. A broker
that stops, or an envelope within `finish_up.grace_seconds` of expiry, requests an orderly
finish-up. The game, MCP adapter, player and curator hosts, gateway, keep-awake process
and viewer hold no key. The sections below own [launch](#freeze-launch-and-inspect) and
[cleanup](#failure-and-owned-cleanup).

## Freeze, launch and inspect

1. Prepare the exact clean source and fresh `campaign-run/20` package through the
   [campaign procedure](campaign-run.md). Resolve scope, the spend envelope, storage
   and recovery bounds and stop rules before admission. Preserve original
   saves and failed chains; old experiment launchers stay historical evidence.
   Freeze the plan. On Resume,
   check the [verified closure and digest](campaign-run.md#clean-stop-resume).
2. Supply the selected route's credential: export its environment variable, or
   map it to your own keychain item in the git-ignored `.runtime/state/credentials.json`
   ([setup](../setup.md#install-the-generic-gameplay-host)). The supervisor uses
   `tools/credentials.py` to read a mapped item only when the variable is unset or empty, and
   gives the value only to its own spend broker; every child receives capability URLs,
   executable lookup and locale, never a key. No global permission entry is installed.
3. Invoke from the selected checkout through engineering command permissions:

   ```sh
   .venv/bin/python -m tools.campaign_supervision --run .runtime/state/computer-sessions/SELECTED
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
   or Pause. The spectator probe checks parked cut counts, delivered briefing rows
   and the curator editorial panel against the run API. The [recorded-result contract](../contracts/spectator-view.md#recorded-curator-results)
   owns bounds, source states and snapshot identity.

   Add `--commitment-stop-usd USD` for a planned study stop on the selected session's
   [all-lane commitment](campaign-run.md#spend-authorization). Supply positive canonical USD,
   for example `1.25`. The broker latches the first upward crossing after the hold or settlement
   commits, even if a transient hold has already dropped out by the next supervisor poll.
   It immediately requests finish-up with cause `operator` and the crossing's observation time.
   If publication raises an error, the supervisor retries that same crossing during active play.
   Because retries keep the original crossing's `observed_at`, driver finish-up grace shrinks by
   the retry delay (and is zero if failures outlast `grace_seconds`).
   An existing finish-up cause wins first, and Emergency Pause still fences the run and lineage
   even if the notification is in flight.

   When the lineage configuration names a curator, supervision reads the package's frozen
   `curator-runner-config.json` with `live_runner.read_config` before the claim and runs the
   runner. `--curator-runner CONFIG` is optional and is refused unless it is byte-identical to
   that file; it is also refused when the lineage names no curator. The configured knowledge repository's
   state directory supplies `--curator-drafts live=DIR` and its `gate.jsonl` supplies
   `--curator-results live=FILE`. An explicit `live=` label overrides the automatic
   source for that option. The gate can create the directory after launch.

   The runner is the [curator runner](../components/curator.md#runner-windows) beside play,
   configured by a `curator-runner-config/5` file
   ([`tools/curator_host/live_runner.py`](../../tools/curator_host/live_runner.py) states its fields).
   The supervisor creates the runner's directory `curator-runner/` in the run directory before the
   custodian starts, and starts the runner after the custodian as an unsupervised child with no
   provider key: the broker holds the curator routes' keys, and the runner receives only the
   `curator` capability URL (`ENACTIVE_CURATOR_BROKER_URL`, plus
   `ENACTIVE_CURATOR_DEFAULT_BROKER_URL` when flex escalation is configured).
   A lineage with [`live_knowledge_updates`](campaign-run.md#live-knowledge-updates)
   receives the versions the runner leaves in `curator-runner/delivered/`.
   A live run with the runner needs the owner's
   approval of its price ([operator permissions](../operator-permissions.md)).

4. Open the exact URL printed after `Campaign spectator:` to observe play,
   run the spectator probe and reach Pause. The `viewer_port` in
   `watch-start.json` serves the read-only viewer behind the gateway.
   Its root can return 404 even while the gateway page works. The
   supervisor starts the viewer as an unsupervised child on a free loopback port; once
   admission is released, if the page shows **viewer unavailable**, play, the frame
   and Pause are unaffected, and the cause is in the run directory's `viewer-stderr.txt`
   (after admission, its exit is never a stop).
   See [viewer procedures](start-observe.md#viewer-procedures) for run navigation.

   The supervised launch is the only launch: `tools.campaign_supervision` starts the custodian with
   the Pause URL, fence token, admission-release token and ownership pipe all required,
   and the custodian (`python -m tools.campaign_run`) has no standalone mode: it refuses a
   descriptor that is not a pipe. Under the held game lock, immediately before launch, the
   custodian re-verifies the launch claim, that a supervisor holds the run's lifetime lock, the
   lineage parent and the package's bound `target` descriptor.

   Readiness and isolation are separate. Before Actor 1 is admitted, supervised launch runs a bounded pre-admission
   readiness handshake under one monotonic deadline: it starts the viewer first and probes
   current-schema `GET /api/view/runs` through the gateway, launches the custodian (which
   waits after writing `ready.json` for the admission release on its ownership pipe) and
   probes `GET /api/status` (`computer-status/4`) through the gateway, and—when a curator is
   configured—starts `curator-runner` and waits for `curator-runner/status.json` and
   `curator-runner/polls.jsonl` to record a live runner with a successful store poll
   (`outcome: "read"`). Emergency Pause can win at any point during the
   wait (`paused_terminal`); any child exit, probe failure or timeout before release terminates
   and reaps all owned groups and records `failed_pre_actor` at `$0` (releasable via `abandon`).
   Once the supervisor records the private admission-release file, sends the admission token
   on the ownership pipe and play is live,
   [ADR 008](../decisions/008-evaluation-and-spectator.md)'s mid-run fail-isolation applies as
   described above: viewer or curator exit never stops play, `/api/status`, frames or Pause.
5. Use the page's **Pause** for immediate control and choose its reason (loop,
   fault, spend or other). The page asks for a reason, but the gateway never refuses a
   stop over one: it stops first, then records the reason as given, or `unspecified`
   when it is missing or unknown, in `pause-requested.json` and `watch-terminal.json`.
   Pause never waits for the viewer. It is Emergency Pause: strictly terminal, with no
   checkpoint continuation or rollback to the prior head. For a stop you want to continue
   from, [request finish-up](pause-timeout.md#request-finish-up) instead.
   Refreshing the page cannot resume or reopen a stopped/partial package.

The page shows retained evidence: the custodian's status and the source it names,
taken from the custodian's status and source reads, never from the viewer. Human
attention, physical paint, continuous capture and useful game effects remain
separate. Repeated or older retained pixels do not become new captures.

To record what a spectator sees without touching the run, point the read-only observer at the
printed gateway URL:
`node tools/spectator_probe.cjs --url http://127.0.0.1:PORT/ --out DIR [--session HEX32] [--sibling-session HEX32] [--claim-id HEX32] [--manifest-sha256 HEX64] [--source-commit HEX40]`.
For a campaign scorecard, take `PROBE_SCHEMA` from the
[producer](../../tools/spectator_probe.cjs) at the frozen commit (currently
`spectator-probe/2`) separately from the [live API schemas](../../web/app/contracts.js)
(current view `spectator-view/18`). A receipt covers only its capture window
and named session. Specify the timing, count and any required sibling reads
when defining the observation. Supply the expected session explicitly. Without it the probe
uses the session from `/api/status`, which cannot establish that the operator
picked the intended run. Compare the requested and resolved sessions, status
session and selected run with the package. Match the recorded claim ID to the
launch claim, the manifest SHA-256 to the package bytes and the source commit to
the frozen revision. Those three optional arguments are echoed, not verified
by the probe. Missing or mismatched provenance leaves attribution unproved.

The observer drives sandboxed Chrome without clicking controls. It blocks
unexpected mutations and off-origin requests and expects 403 for its one
intentional `POST /api/status`. Score the observation from a matching
`probe.json` with `ok: true`. The producer sets exit 0 on success. Investigate
a nonzero command result separately even if a file exists.
The producer checks browser problems, drawn and
composited pixels, current frame progress, session and picker agreement,
`computer-status/4`, runs and required view reads, intermediate commit bytes,
and rendered working state, intents, briefing and curator hint and poll parity.
With `--sibling-session` it also requires the sibling curator read on the current view.

Invalid arguments exit 2 before observation. An observed failure writes
`ok: false` and exits 1. Inspect `error`, `problems`, browser diagnostics,
response truncation and any captured `watch.png`, `curator.png` or
`diagnostics.png`. A missing receipt (for example after a write failure)
leaves no observation to score. Screenshots alone cannot establish success.
The probe is outside readiness, Pause, spend and [ADR 008](../decisions/008-evaluation-and-spectator.md)'s
mid-run isolation: its result never gates admission or stops play.

## Failure and owned cleanup

The supervisor holds `supervisor-live.lock` in the run directory for its whole lifetime, so
`campaign_resume recover` and `advance` refuse while it runs. Launch is two-phase under the game and lineage
locks: the head records a `starting` claim, the supervisor publishes `watch-start.json`, and the claim
becomes `active`. A crash between the phases leaves a claim that `campaign_resume recover` clears only
after the shared game lock, `supervisor-live.lock`, loopback gateway/viewer port probes, and
(on `starting` claims or unpublished terminals) the pre-spawn artifact checks in
[clean-stop Resume](campaign-run.md#clean-stop-resume) pass.

Pause is arbitrated before any I/O. The first of a clean terminal commit and an Emergency Pause wins; the
terminal rename is the clean commit point. A Pause that wins revokes every broker capability, shuts the broker
down, fences the custodian through its private `/internal/fence` route (terminating it if that fails) and
terminates the curator runner. The gateway answers `200` once the Pause is durable, `409 already-terminated` when
a clean terminal had committed, and `503` when the Pause could not yet be made durable. A won Pause writes
`pause-requested.json`, a `paused` terminal, and `paused_terminal` on the lineage claim, which permanently
fences the lineage.

A curator tail drain is configured by the lineage's `curator.drain_seconds`. The custodian publishes a drain
request only after a planned stop with revoked input, verified native absence, quiescent deciding hosts and a
sealed store. The supervisor waits for the runner only when the custodian exits cleanly with a planned outcome,
a runner is still running and the drain request is valid; it stops waiting when the runner exits or at the
earlier of `drain_seconds` and the request's own drain deadline. The gateway keeps accepting Pause during the
wait, and Pause signals the runner, whose interruption unwinds its owned sandbox process group.

On unplanned stop, signal, startup or supervision failure, the custodian is terminated before bounded waits.
On non-Pause closeout (planned or unplanned, after custodian and orphaned-native reap and before terminating the
curator runner), the supervisor closes new background (`curator`) broker admission (`402 broker-closing`)
and waits up to 20 s (`BACKGROUND_QUIESCE_SECONDS`) on WAL read snapshots for already-dispatched background holds
to settle so live curator streams report real provider usage instead of synthetic `missing_usage` rows;
Emergency Pause bypasses this wait and wakes it immediately to preserve the immediate Pause fence.
Every launched child, including the viewer and Mac `caffeinate`, is reaped as its own process group, and
an owned group that has not been closed is a refusal. After admission release, a viewer that exits early or cannot start is not a
supervision loss, and the curator runner is treated the same way; neither fails a live run
(before admission release, pre-admission readiness failures abort at `$0` as `failed_pre_actor`). The runner gets up to
2 s to close after a terminate and then its group is closed. The supervisor removes `curator-runner/snapshots/`,
which a killed runner can leave holding custody copies. A sandboxed curator host runs in its own process
group: it can outlive a forced kill of the runner and cannot spend once the broker is revoked. The shared group
helper acts only on groups created by those exact launches. Keep-awake is process-scoped. Cleanup errors stay
visible; arbitrary OS hangs, abrupt supervisor death and native application responsiveness remain limits.

A planned terminal needs a clean custodian exit, a `completed` or `orderly_stop` receipt outcome, every
custody flag true (`deciding_hosts_quiescent`, `native_absence_verified`, `input_authority_revoked`,
`normal_native_exit_zero`), `pause: false`, a sealed store, a matching `player-driver/12` record and
verified `save-manifest.jsonl` + `actors.jsonl` hashes, timely spend-broker shutdown, and no
supervisor-recorded `reason` (such as a caught initial reap failure or curator-runner reap failure;
by contrast, a custodian failure to write the curator drain request is recorded in `curator_drain_error`
without blocking `_planned`). An exception during the initial custodian reap is caught and recorded in
`reason` so the final reap can still run and reach terminal publication; if the final custodian reap
itself raises or the final receipt read rejects an invalid receipt before publication, no terminal
sidecar is published (though the `finally` block still persists `paused_terminal` if Pause won,
permanently fencing the lineage; without a winning Pause, an `active` claim stays in place, and
when no terminal sidecar exists [`campaign_resume recover`](campaign-run.md#clean-stop-resume) refuses once `pause-requested.json`,
`session.sqlite3`, `receipt.json`, or any non-directory `actors` path or nonempty `actors/`
directory — including actor directories, stray files, or symlinks — exists; `native-process.json`
alone does not block recovery once the shared game lock, `supervisor-live.lock`, and loopback
gateway/viewer port probes are clear). Once closeout reaches terminal publication without Pause winning, any non-planned
outcome publishes `failed_pre_actor` (zero actor dirs) or `failed_post_actor`. The supervisor commits
the planned terminal, checkpoints the plan, snapshots the verified userdir under
`save-snapshots/<save_manifest_sha256>/` and advances the lineage head under the game lock before
its final cleanup reaps auxiliary processes (viewer and `caffeinate`); if reaping an owned auxiliary
group later raises, the committed terminal and advanced checkpoint remain intact while the cleanup
refusal stays visible.

| Close-out state | Recovery |
| --- | --- |
| Verified clean terminal with deferred lineage advancement | The supervisor waits briefly for the game lock after publishing the terminal. If advancement still fails, the terminal and receipt remain available and the claim stays active. Once the supervisor exits and the game lock is free, use [campaign resume advance](campaign-run.md#clean-stop-resume) to verify the evidence and advance the checkpoint. |
| Stranded `starting` or pre-spawn `active` claim after a supervisor crash | [campaign resume recover](campaign-run.md#clean-stop-resume) clears it once the shared game lock, `supervisor-live.lock`, and loopback gateway/viewer port probes pass, together with the pre-spawn artifact absence checks on `starting` claims or unpublished terminals (an `active` claim with a verified matching `failed_pre_actor` terminal skips the artifact-absence check). |
| Verified zero-actor `failed_pre_actor` terminal holding a claim | [campaign resume abandon](campaign-run.md#clean-stop-resume) releases it; prepare a fresh package. |
| Verified non-Pause `failed_post_actor` terminal holding a claim (with `native-diagnostics/2` proving takeover-free native shutdown) | [campaign resume recover-aborted](campaign-run.md#clean-stop-resume) archives the aborted userdir, restores the verified parent snapshot without advancing the checkpoint and releases the claim; otherwise the lineage stays fenced. |
| `paused` terminal | No recovery: the lineage is permanently fenced. Start a fresh lineage. |

Generic stopping needs no Save, model reply or normal native exit. The player
chooses ordinary actions. Persistence, native exit, host settlement, supervision
coverage and owned absence stay distinct. Fencing inputs does not pause a live
game's clock. Apply save/reload/exit criteria in their separately frozen lane.

## Retained artifacts and assurance

| Artifact | Current version and meaning |
| --- | --- |
| `watch-start.json` | `campaign-watch-start/5`, exactly `{schema, session, claim_id, manifest_sha256, viewer_port, source_commit}`: the exclusive reservation before any child, binding the session, the lineage launch claim, the manifest digest, the viewer port used by the gateway for upstream reads and the source commit, published as one complete file. A prior or partial marker refuses. Never delete one to rearm. |
| `watch-terminal.json` | `campaign-watch-terminal/5`, exactly `{schema, session, claim_id, manifest_sha256, outcome, ended_at, receipt_sha256, receipt_ref, pause_requested, reason}`. `outcome` is `completed`, `orderly_stop`, `failed_pre_actor`, `failed_post_actor`, `paused` or `cancelled_starting`; `receipt_sha256` and `receipt_ref` bind the custodian's `campaign-receipt/11` when there is one. Only `completed` and `orderly_stop` may advance the lineage head; `paused` leaves the session permanently terminal. |
| `viewer-stdout.txt`, `viewer-stderr.txt` | The viewer's own output, created exclusively by the supervisor; diagnostics only. |
| `supervisor-live.lock` | Held by the supervisor for its whole run; the lock file may remain after exit. While it is held, `campaign_resume recover` and `advance` refuse. |
| `pause-requested.json` | Written when an Emergency Pause wins: `{session, reason, requested_at}`. |
| `curator-runner/` | Only when the lineage configuration names a curator: the runner's own directory (its record, status file, poll/version journals, and, for a lineage with live knowledge updates, the exported versions under `delivered/`); the supervisor writes `curator-runner-stdout.txt` and `curator-runner-stderr.txt` at the run root and removes `curator-runner/snapshots/` at cleanup. |

Supervision and the gateway refuse watch records of any other version.

Current `computer-start/2`, `computer-ready/3` and `campaign-receipt/11` must match
the fresh owned custodian/session/source and chronology. A substituted receipt/manifest, a receipt that fails its bound digests or unresolved cleanup
cannot certify supervision success. No wrapper receipt accepts gameplay or restores
custody.

[Guard/process tests](../../tests/test_campaign_supervision.py) and
[local HTTP/socket tests](../../tests/test_campaign_watch.py) exercise maintained code;
the [control-strip browser suite](../../tests/test_investigation_session.cjs) drives the page.
Fixtures establish protocol behavior, not native game effects, human takeover,
model competence or real timing. Retain failures before temporary-test pruning;
use a fresh owned directory. Actual use remains a separately frozen lane.

The engineering lead owns maintenance. Replace this helper when the
custodian/observer supplies the same arbitrated Pause, lineage claim handling
and owned cleanup.

[Operations index](../runbook.md).
