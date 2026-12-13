---
owner: lead
review_trigger: Curator trace access, session isolation, publication, restore or runner changes
status: active
---

# Curator and trace workbench

The curator reads projected traces and holds no custody or direct player access.
The player and computer do not import curator code. The runner supports windowed
sessions beside an admission. Live evidence on `curator-knowledge/3` covers full
single-actor multi-window publication, within-admission delivery and post-admission
boundary grooming ([live validation run #889](../acceptance/2026-11-22-live-validation-run-889.md),
following [first paid live run #859](../acceptance/2026-11-21-live-curator-run-859.md))
and ten-admission campaign play with `86/86` settled live sessions, coverage-gated
context cuts and actor handoffs in `A4` and `A9`
([seven-day campaign #896](../acceptance/2026-11-22-seven-day-campaign-896.md), with
custom-character and unablated caveats, alongside the offline
[stand-in run](../acceptance/2026-11-20-live-curator-stand-in-run-851.md)).
The prior `curator-knowledge/4` (`curator-fact/5`) and `delivered-knowledge/3` formats
were verified by bounded single-actor standard-build live validation (`27/27` live
curator windows `v1`–`v29`, post-admission boundary grooming `v29` to `v30` with
`stale_records: 0`, `151` active facts and `9` active articles including `4`
world-scoped articles, all carrying `scope.ruleset == "standard"`,
[live validation #963](../acceptance/2026-11-25-wave3-wave4-live-validation-963.md))
and one multi-day standard-build campaign
([#998](../acceptance/2026-11-26-multi-day-standard-build-campaign-998.md)).
The current `curator-knowledge/7` store uses `curator-fact/8` facts and article revisions.
Dated facts keep support tied to witnessed use. Keyed projections track current readings.
Grooming and hygiene can extract an observation from documented history on a verified
publication lineage. Player delivery uses `delivered-knowledge/7`, with an archive for
explicit historical lookup. The tagged gate, scoped exporter and staged validator have
offline coverage. [Curator contract](../contracts/curator.md)
Field-weighted BM25 + 1-hop ranking was evaluated offline on projected `#889`/`#896-b`
`delivered-knowledge/2` exports
([retrieval baseline #936](../acceptance/2026-11-24-wave3-retrieval-baseline-and-curator-recount-936.md))
and sealed `#998` snapshots
([#1046](../acceptance/2026-11-27-store-migration-freeze-and-998-baselines-1046.md)).
The lineage configuration can enable [delivery to a running actor](#delivery-to-a-running-actor)
with `live_knowledge_updates`. Otherwise the actor uses its frozen knowledge export.

## From live trace to delivered knowledge

```mermaid
flowchart LR
  accTitle: Curator pipeline from live trace to delivered knowledge
  accDescr: During play a bounded snapshot under a shared read lock is projected and a runner session examines one window, submitting knowledge proposals to the gate which alone publishes a repository version tag, and writing optional editorial hint proposals under resolutions/ that close-out validates against gate-accepted publications into a separate hint-resolution/2 ledger and delayed-outcome-queue/1 outside curator-fact/8. Facts and articles carry declared scopes and typed links. A confirmed live version is exported for the running actor with the unbroken covered prefix, and a restore invalidates that prefix. After a closed non-overlapping Wake range ends, Sleep consolidation evaluates sealed Wake evidence and atomically pins operational-notes/2 via lineage-head/3 without submitting to the curator gate; those non-authoritative notes are adopted at the next Wake boundary.
  subgraph L["During an admission: curator runner"]
    S["Live write-ahead-log store<br/>Bounded snapshot under store-read.lock"] --> P["trace-projection/4<br/>Allowlisted, secret-guarded"]
    P --> W["Window session in the sandbox<br/>v1 to vN"]
  end
  subgraph B["After a closed Wake range: operator"]
    Z["Closed non-overlapping<br/>Wake range"] --> Q["tools.curator_host.sleep<br/>Sleep consolidation"]
  end
  W -->|"Submission"| G["Gate, curator-gate/3<br/>Pure checks, scopes, fixed point"]
  W -.->|"Optional resolutions/<br/>curator-hint-resolutions/1"| E["Editorial state (outside curator-fact/8)<br/>hint-resolution/2 & delayed-outcome-queue/1"]
  G -->|"Publishes"| K["Knowledge repository<br/>curator-knowledge/7, curator-fact/8<br/>Version tag vN"]
  G -.->|"Verifies accepted publication"| E
  O["Operator restore<br/>of a compatible snapshot"] --> G
  K -->|"Runner exports confirmed live version,<br/>for package world, lineage and context"| D["delivered/vN.json"]
  K -->|"Runner writes unbroken confirmed coverage"| C["delivered/covered-prefix.json"]
  K -.->|"Runner writes restored true after restore:<br/>no further cuts"| C
  D --> A["Driver to running actor"]
  C --> A
  K -->|"Exported into a later package"| F["Frozen delivered-knowledge.json"]
  Q -->|"Deterministic gate and CAS"| N["Lineage operational-notes/2<br/>notes_tip in lineage-head/3"]
  N -.->|"Wake-boundary fenced block"| A
```

This diagram answers “How does what happened in play become knowledge an actor can
read?” Boxes are data or the step that writes it, the two frames separate work beside
play from work after it, and arrows give the direction of data. The dashed arrow is the
invalidation the runner writes after a restore. After `repo.ensure()` initializes `v0`,
the gate is the only writer of subsequent repository versions and operator restores, and
nothing here holds custody. The sections below own each step.
The [host contract](../contracts/player-host.md#coverage-gated-context-cut) owns how the
actor uses the covered prefix.

## Internal responsibilities

| Part | Owned data and consequence |
| --- | --- |
| [Trace projection](../../harness/trace/projection.py) | `trace-projection/4`: an allowlisted, secret-guarded copy of sealed sessions (frames, steps, received text, handoffs) for a curator workspace. [Projection and evidence readers](#projection-and-evidence-readers) |
| [Sealed readers](../../harness/trace/stores.py), [memory reader](../../harness/historical/memory_reader.py) | Immutable SQLite opens that refuse a non-empty write-ahead log; a read-only current journal reader and explicit data-only historical readers |
| [Workbench](../../harness/trace/workbench.py), [images](../../harness/trace/images.py) | Read-only JSON lines from the [workbench commands](#workbench-and-sidecars) |
| [Sidecars](../../harness/trace/sidecar.py) | `container-manifest/1` and `container-index/1` beside sealed evidence (`data/containers/`), which is never rewritten |
| [Sandbox](../../harness/curator/sandbox.py) | Default-deny Seatbelt profile and polling supervisor: writes only in the workspace's writable directories, one loopback port, and bounded memory, processes, time and size of the session's own files. It does not watch or protect the rest of the disk ([what is bounded](../operations/curator-hosts.md#what-the-sandbox-bounds)). [Research and residual risks](../research-curator-sandbox.md) |
| [Spend broker](../../tools/spend_broker.py), [request rules](../../harness/curator/proxy.py) | The supervisor-owned loopback broker holds the provider key, pins the upstream origin and routing, takes a hold from the shared `spend-authorization/3` envelope for every request and settles it best-effort; the curator receives a scoped capability URL. `harness/curator/proxy.py` is its stateless part: a provider-neutral `Provider` value, request allowlists, prices and usage decoding. |
| [Providers](../../tools/curator_host/providers.py) (an adapter) | Model service adapters define routes, key and forwarding headers, request validation and conversion of reported usage to dollars. Provider and model identities stay in the curator host's adapters; the broker receives them from its caller. |
| [Knowledge repository](../../harness/curator/knowledge.py), [gate](../../harness/curator/gate.py), [check](../../harness/curator/check.py) | One Git repository per game. Pure checks validate submissions before and at the gate ([checks](../contracts/curator.md#gate-and-pre-validation)), and the gate handles [operator restore](../contracts/curator.md#operator-restore). |
| [Windows](../../harness/curator/window.py) | A range of one actor's steps as the whole of a session's trace, and the coverage stamp the gate publishes with each version. Windowed admission and hygiene projections remove the journal JSON. Only retained tool calls can carry hints. [Window rules](../contracts/curator.md#windows-of-decisions) and [coverage stamp](../contracts/curator.md#coverage-stamp-curator-coverage2) |
| [Drafts](../../harness/curator/containers.py), [sessions](../../harness/curator/session.py) | Draft lifecycle (open, stale, abandoned, promoted) and ephemeral sandboxed sessions whose close-out never follows a link. [Drafts](../contracts/curator.md#drafts) and [close-out](../contracts/curator.md#session-close-out) |
| [Curator host](../../tools/curator_host) (an adapter) | Workspace-only tools (`validate_submission`, atomic writes), budget phases and a frozen prompt with no game knowledge. [Operations](../operations/curator-hosts.md) |
| [Shadow runner](../../tools/curator_host/shadow.py) | Replays sealed traces offline from the seven-day development lineage (#397) and the development-loop sample (#372) under a dollar cap. The runner refuses the held-out lineages (#382, #522) by name. The lead knows #382's from operating them and reviewing admission summaries. The [curator memory study](../design/curator-memory-study-protocol-revised.md#limitations) records that exposure. |
| [Curator runner](../../harness/curator/runner.py) | Window triggers, the durable record of examined ranges, publication watching, covered prefix and lag, stops, and status. [Runner windows](#runner-windows) |
| [Runner process](../../tools/curator_host/live_runner.py) (an adapter) | The process the guardian starts when the lineage configuration names a curator: its `curator-runner-config/4` file (defaulting `flex`-capable arms to `service_tier: "flex"` on their pinned non-real-time endpoint), sessions through the [shared session runtime](../../tools/curator_host/runtime.py) over the supervisor-owned spend broker (including tier-configurable routing and bounded interleaved hygiene passes), its own knowledge repository, signal handling and [delivery to a running actor](#delivery-to-a-running-actor) |
| [Sleep consolidation](../../tools/curator_host/sleep.py) (an adapter) | Consolidates a closed non-overlapping Wake range into lineage-pinned `operational-notes/2` from a strict-schema model delta that the host materializes, under frozen-manifest, `<5%` RSI Tax, and deterministic source-anchor and prune gates, charging `spend-authorization/3` (`lane='sleep'`). Writes a `sleep-consolidation/2` receipt (`sleep-summary.json`). |

## Projection and evidence readers

The workbench and the curator window require the same [projection format](../contracts/measurement-tools.md#trace-projection).
A sealed session and a closed staged snapshot use the same immutable reader.
The projection keeps evidence the actor could see or produce, with the public
identifiers needed to cite it. Raw custody, route, configuration and process files,
custodian and viewer records, receipts, raw host logs, run manifests and the raw
session database stay outside the projection.

The projector checks frame identifiers against the session and verifies PNG bytes
against sealed SHA-256 metadata before copying. It omits an unavailable, linked or
unindexed frame from its step. A digest mismatch, foreign frame identifier, unreadable
store or malformed host event fails projection. It skips linked actor directories
and requires a frozen manifest in each included actor directory. Optional label
evidence has its own [diagnostics](../contracts/measurement-tools.md#trace-projection).

Reports, handoffs, records and error reasons can contain free text. The projector
builds a sibling directory and scans its files for known custody and route values
from readable actor configuration and process files, and for key-like patterns.
Public session and actor IDs remain available for citations. Only a completed
projection that passes the scan is renamed into place. The [design rationale](../design/trace-workbench.md)
explains the choice of projection and read-only tools.

The [historical memory reader](../../harness/historical/memory_reader.py) reads sealed
`player-memory/2` records with supports and sources, programs and source metadata.
Live projection can include the current public journal without image bytes.
The [sealed reader](../../harness/trace/stores.py) refuses a nonempty write-ahead log
because immutable mode would ignore it. [Reader evidence](../acceptance/2026-11-09-moved-results.md#trace-workbench-evidence-reader)

## Workbench and sidecars

The workbench emits JSON lines. `steps` filters by actor, sequence range and kind,
`frames` gives source IDs and paths for a range, and `tools` lists calls, optionally
by tool. `diff` measures per-cell change on a grid. `similar` ranks other frames by
64-bit difference-hash distance. A threshold for screen equivalence needs calibration
on labelled pairs. [Hash and secret-scan measurements](../acceptance/2026-11-08-moved-measurements.md#trace-workbench-secret-scan-and-perceptual-hashes)

The sidecar manifest describes actor sessions, curator sessions, submissions and drafts
by identity, kind, owner role, inputs, pinned versions, budgets, lifecycle, provenance
and retention. The actor-session index records frozen prompt and context digests
beside the sealed evidence and excludes custody and route files from those input
digests. [Tracked sidecar example](../../data/containers/397-seven-day.json)

## Runner windows

The guardian starts the runner alongside the custodian. Its exit leaves play running.
The [launch](../operations/campaign-supervision.md#freeze-launch-and-inspect) and [cleanup](../operations/campaign-supervision.md#failure-and-owned-cleanup) procedure
owns process setup and termination. The runner handles cancellation by interrupting
the session and any active read. Input revocation proceeds independently.

The runner stages at most one snapshot per poll. In admission order, it selects the
oldest contiguous finished operations beyond one actor's examined cursor. Defaults
are a 15-second poll, a 40-step trigger and a 60-step ceiling. A
[pending cut hint](../contracts/curator.md#live-runner-configuration) makes
ingestion eligible from 20 steps by default at the next poll, ahead of interleaved
hygiene. The ceiling also applies at handoff. An ended actor's verified nonempty tail
can run below the trigger before the successor's range. A repository lock admits one
session at a time. After a lock refusal the next poll selects again. Backlog never
blocks player input.

A sealed session advances the cursor on acceptance, no submission, rejection or an
unknown verdict. Rejection and an unknown verdict count as failures. An aborted or
interrupted session leaves the cursor in place. The [examined and publication records](../contracts/measurement-tools.md#runner-records-and-schedule-replay)
keep examination separate from confirmed coverage.

### Staging a growing trace

The [snapshot reader](../../harness/trace/snapshot.py) takes a shared read lock,
checks the closing marker and collects rows from the live write-ahead-log store in
one bounded read transaction. It closes the cursors and connection before releasing
the lock. After revoking input the custodian marks the store as closing and waits
up to the read bound for an admitted reader. Reads add disk work and can delay
checkpointing. An overrun can leave a log the sealed reader refuses.

The staged directory keeps the session name and one bounded range of an actor's
settled operations, ordered by canonical `op_seq`. Its `curator-window-store/1`
database contains projection inputs. The live paged reader requires
`computer-session/2`. Staging uses a per-actor host-log byte cursor to index complete
new lines and extracts the selected window's answered tool calls. It includes
verified frames and the frozen inputs used by the projection. Failed snapshots are
discarded, and a poll releases its staged copy. A drain materializes at most one
closed-store page before selecting and processing its next window.

### Publication and coverage

The runner watches consecutive new tag ordinals and appended gate journal bytes.
Tags present on its first successful look form the baseline. For a newly seen tag,
publication falls between the start of the last look without it and the end of the
first look with it. Confirmation requires the tag, a recorded publication verdict,
and a stamp matching the verified part of the session's window. An evicted or missing
frame stops that window's coverage before the affected operation. Confirmed contiguous
ranges extend the covered prefix from the first operation. A restore carries its
record in the tagged commit and resets the prefix to the nearest confirmed version
at or below the target. The runner also applies a restore record that arrives after
its version is observed.

The live runner runs ingestion and interleaved hygiene against the knowledge
repository. [Sleep consolidation](../contracts/curator.md#sleep-consolidation-sleep-consolidation2)
uses its own broker lane and publishes private Notes to the active lineage Notes head.

### Delivery to a running actor

The [live runner ledger](../contracts/curator.md#live-runner-status) links
the poll that chooses an ingestion window to its examined start. Its latest
coverage milestone records carry that evidence from confirmed publication
through export, driver list and the host's first request using the frontier.

When the package sets [`live_knowledge_updates`](../operations/campaign-run.md#live-knowledge-updates),
the [runner process](../../tools/curator_host/live_runner.py) looks once after each
poll that returned for a newly confirmed version. It exports the highest confirmed
publication that is not a restore and is above the last version it exported, restarts
included, as `delivered-knowledge/7` for the package's world, lineage and context, verifying the
full published tag chain via the batched repository reader just as the gate does. It writes the file whole
to `curator-runner/delivered/vN.json` (temporary name, sync, rename), so the driver
never sees a partial file. A failed export is reported on stderr once per version and
error and tried again at the next poll. The runner reads `live_knowledge_updates`
and the world only from a manifest whose bytes have the SHA-256 that the supervisor's
`campaign-watch-start/5` launch record names for the same session, the checks the
[trace projection](../../harness/trace/projection.py) makes before it reads labels.
After the corresponding `vN.json` is on disk, the runner atomically publishes
`curator-runner/delivered/covered-prefix.json` (`curator-covered-prefix/1`). It
names the session, actor directory and ID, final operation ID and version of the
[unbroken covered prefix](#publication-and-coverage). A gap holds the prefix in
place while later versions can still reach the actor. A restore publishes
`restored: true` with null actor, operation and version fields, invalidating the
prefix for the admission. Curation proceeds even when the runner cannot verify the
manifest or write the delivery files. The
[host contract](../contracts/player-host.md#a-newer-version-during-play) owns
adoption by the driver and the host.

## Failure, bounds and ownership

- **Close-out and the gate.** Execution failure, unknown cleanup or surviving processes
  prevents gating. Handled failures record an abort where writable; a later close-out error
  cannot undo an earlier atomic publication. Each gate publishes atomically or not at all.
- **Runner failure.** Two consecutive failed ingestion sessions (including two consecutive `provider-error` sessions) or three consecutive failed or over-bound snapshots stop the runner. A single `provider-error` session that published nothing retries the same window once without halving; one that published a validated prefix advances the cursor. Non-real-time capacity deferrals delay ingestion on regular polls with bounded exponential backoff and may trigger opt-in tier escalation at a session boundary. [Live runner configuration](../contracts/curator.md#live-runner-configuration). A missing store retries, a closing store ends the runner, and other read refusals stop it. Blind step halving on spend refusal is removed: the runner opens the window and invokes the host without a ledger preflight, and the spend broker enforces admission per request against the shared rolling envelope. A refused reservation without a gate-confirmed close-out publication leaves `covered_prefix` unchanged and stops cleanly as `spend-reservation-refused`, while a confirmed close-out publication advances `covered_prefix` before stopping as `spend-reservation-refused`. Interleaved text-only hygiene passes (`session_kind: "hygiene"`, `advanced: false`) run only when idle under configurable cadence, wall and request bounds (`min_windows`, `max_unexamined_steps`, `wall_seconds`, `max_requests`, `max_consecutive_failures`, with zero retries and a bounded output-token cap and no dollar sub-cap, because spend is drawn from the shared envelope; see [curator host defaults](../operations/curator-hosts.md#pi-curator-host-the-shadow-session-host)); `hygiene.max_consecutive_failures` (default `2`) consecutive hygiene failures disable hygiene for the rest of the run without halting ingestion. On ingestion windows, `broker-revoked`, `spend-reservation-refused`, and `cleanup-unconfirmed` stop the runner; on hygiene passes, `spend-reservation-refused` counts as a failed hygiene pass (toward `hygiene.max_consecutive_failures`) while `broker-revoked` and `cleanup-unconfirmed` stop the runner (`examined.jsonl` logs per-session stop reasons, `stopped.json` is written on state `stopped` to record why the runner stopped, and `status.json` carries current state — including `ended` on normal drain — and aggregate counts). [Runner process](../../tools/curator_host/live_runner.py), [offline cadence replay](../acceptance/2026-11-27-curation-cost-cadence-1027.md) and [guardian cleanup](../operations/campaign-supervision.md#failure-and-owned-cleanup)
- **The broker.** On every attempt, it computes a full-request hold from the request's worst-case charge across the reachable frozen price tiers and checks remaining headroom against the shared rolling envelope (leaving the finish-up reserve intact). It settles each hold at the reported cost, a token-based estimate when usage is present without a provider fee, or a zero-dollar diagnosed `missing_usage` row when usage is absent; missing usage never revokes the envelope or halts the runner. [Broker accounting](../operations/curator-hosts.md#pi-curator-host-the-shadow-session-host)
- **Knowledge and records.** Close-out retains session records and removes workspaces.
- **Ownership.** The lead owns this code.

## Assurance and evidence

- **Tests:** The sandbox escape suite checks the real listeners on macOS. The
  [documentation map](../documentation.md#from-code-to-its-documents) lists the suites.
- **Records:** the [probe baseline](../acceptance/2026-11-08-probe-baseline-449.md),
  the [shadow sessions](../acceptance/2026-11-08-curator-shadow-454.md), the
  [baseline and workbench outcome](../acceptance/2026-11-08-adr009-p0.md), the
  [prompt-cache stability record (#489)](../acceptance/2026-11-08-context-stability-489.md#follow-up-the-cause-found)
  and the curator memory study's
  [completion and registered no-go](../acceptance/2026-11-12-p1-descriptive-completion-178.md).
- **Standing:** The [first paid live run approval](../decisions/owner-decisions-archive.md#one-paid-live-curator-run)
  is used ([run record](../acceptance/2026-11-21-live-curator-run-859.md)); any further
  paid live play with the runner requires a new owner approval.
  Curator ownership of the store follows the
  [“Let's keep the dedicated curator” decision](../decisions/owner-decisions.md#curator-keeps-writing-memory).
  Any claim of benefit needs a fresh prospective protocol and owner decision and
  rests on campaign outcomes under the
  [“Live run, then campaigns” decision](../decisions/owner-decisions.md#memory-benefit-measured-in-campaigns).
- **CI coverage:** Linux CI runs the portable tests. The Seatbelt-lane tests, sandbox
  and real-host sessions, run only on macOS.

<a id="facts-articles-and-grooming"></a>

## Facts, articles and hygiene

The curator records durable claims as facts that cite frames, and groups them into
articles an actor can read (including world-bound articles). Hygiene sessions merge, narrow, retag, retire and refile published records under the gate’s hygiene rules. The
[curator contract](../contracts/curator.md) owns the record and submission shapes,
validation, the gate, sessions, drafts and restore; the
[frozen instructions](../../tools/curator_host/prompt.md#submission-contract-curator-submission3) restate the
submission shapes to the curator. [Host operations](../operations/curator-hosts.md) owns
adapter configuration and the zero-spend stand-in lane.

Admission keeps durable origins and completed milestones in dated facts and tracks replaceable
readings with keys scoped to their observation domains. Related view keys share an entity anchor
for discovery. Authoring details are in the [shared prompt](../../tools/curator_host/prompt.md).

[`hygiene.py`](../../harness/curator/hygiene.py) reads pinned facts and provenance to produce
slot-based contradiction witnesses, direct alias candidates, grouped review findings and
changed-reading cues. Its literal-reading parser and direct-identity matcher use English-only
patterns. The live runner uses its digest of actionable text work to schedule bounded hygiene
passes. The gate restricts live narrowing to keep world-bound, keyed or anchored facts out of the operation
and permits evidence-backed link repair of unkeyed game-wide facts. [Hygiene worklist and session authority](../contracts/curator.md#admission-and-hygiene)

A curator variant is scored on sealed development admissions by comparing its published
facts with later visible actions and re-observations
([method and limits](../acceptance/2026-11-13-curator-scoring.md#method)). Facts and
articles stay on immediate structural publication; later-trace gating is an approved
but unbuilt [prospective gate contract](../design/prospective-curator-gate.md) scoped
strictly to future curator-submitted programs and risk-class verification (awaiting the
coordinated `#465`/`#468`/`#469` cutover), paired with the
[bounded program interface brief](../design/bounded-program-interface.md).
