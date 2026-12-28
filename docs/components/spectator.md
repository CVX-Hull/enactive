---
owner: lead
review_trigger: Spectator control, viewer presentation or supervision changes
status: active
---

# Spectator, host operations and delivery

The spectator shows actual owned target images, mechanical resources/custody and
separately labelled player claims. It owns no actor capability. The operator's
Pause is an independent permanent stop. The spectator is two parts
([ADR008](../decisions/008-evaluation-and-spectator.md)): a minimal **control path**
that keeps Pause, status and the frame, and a **viewer** that shows interpreted
records and can fail without effect. [Architecture](../architecture.md) and
[current contract](../contracts/computer-control.md) own system/port guarantees.

```mermaid
flowchart LR
  accTitle: Spectator control path and read-only viewer
  accDescr: The browser talks only to the gateway. On the control path the gateway relays status and source reads and a verified Pause to the custodian and tells the guardian about a Pause. On the viewer path it forwards bounded read requests to an unsupervised viewer, which reads evaluator records and files of the run package, the host traces, delivered knowledge and curator runner files among them. The viewer has no route to the custodian, so its exit changes neither Pause nor the live frame.
  B["Browser page<br/>Served by the gateway"] -->|"Every read,<br/>Pause with a reason"| G["Gateway, campaign_watch.py<br/>Supervised"]
  subgraph P["Control path: keeps working if the viewer exits"]
    C["Custodian<br/>/api/status, /api/source/ID, /api/pause"]
    D["Guardian<br/>Records the Pause reason"]
  end
  subgraph R["Viewer path: read-only and unsupervised"]
    V["Viewer, harness.viewer"]
    E["Evaluator records"]
    S["Run package files<br/>actors/*/host.jsonl, delivered knowledge,<br/>curator-runner"]
  end
  G -->|"Relayed reads, verified empty POST /api/pause"| C
  G -->|"Pause datagram"| D
  G -->|"Bounded GET /api/view/*"| V
  V -->|"Reads"| E
  V -->|"Reads"| S
  V -->|"Reads"| L
```

This diagram answers “Why can the viewer fail without affecting Pause or the live
frame?” Boxes are processes or files and arrows are requests or reads. The two paths
share only the page and the gateway: no arrow runs from the viewer to the custodian, so
its exit leaves status, frames and Pause unchanged. The
[custodian routes](#control-path) and the
[viewer contract](../contracts/spectator-view.md#control-path-and-viewer) own the detail.

## Internal responsibilities

| Part | Owns |
| --- | --- |
| [Server](../../harness/server.py) | Selected `127.0.0.1` host/origin checks, bounded JSON, passive `/api/status` and `/api/source/ID` routes, independent Pause and the actor tool routes. It serves no page and no derived view. |
| [Gateway](../../tools/campaign_watch.py) | The page origin and static files, relayed status and source reads, Pause with a reason, and bounded forwarding of view reads. Its exit ends supervision, so it stays minimal. |
| [Page](../../web/) | Source presentation, labels, resource status, Pause feedback and the viewer's views. Served by the gateway. |
| Viewer (`harness/viewer`) | Read-only evaluator views, projections of the run package's host traces, delivered knowledge and curator runner files, and operator-selected curator records ([contract](../contracts/spectator-view.md#spectator-view-api-spectator-view18)). |
| [Supervisor](../../tools/campaign_supervision.py) | Starts and stops the custodian, gateway, keep-awake and viewer children; the guardian owns the custody deadline and the Pause receipt ([procedure](../operations/campaign-supervision.md)). |
| [Custodian](../../tools/campaign_run.py) | Frozen admission validation, exact native target, store/server lifetime and final cleanup/accounting receipt. |
| [Preparation](../../tools/prepare_game.py) | Project-local windowed options, normal mouse input, wrapper/userdir and shared exclusion before changes. |
| [Build](../../tools/build_computer.py) | Current mechanical SDL adapter/fixture plus source/output provenance; no gameplay claim. |

## Control path

**Custodian routes.** `GET /api/status` is passive `computer-status/4`; the status
bar shows its `seq`, `settled_through`, `storage` (evicted frames, free disk, log size), active
`actors` and `last_operation`, and no allowance fields (the custodian has none);
`/api/source/ID` serves current session PNGs with retained identity/digest
verification. A failed spectator image read reports unavailable without calling
actor-side source-failure fencing, so it never affects actor capture or input integrity.
Browser reads do not select a player store or create observations.
Under **Source → Record and storage**, a finish-up ID means storage saw a
request under pressure. Without an ID the request state is unknown. An
[operator request](../operations/pause-timeout.md#request-finish-up) can exist
without storage pressure. An ID does not prove delivery or completion.
`POST /api/pause` accepts `{}` and bypasses actor/executor/DB waits. Its
`computer-pause/1` response identifies the actual receiving session and original
stop facts. Authenticated actor tools use `/api/tool`; source reads use
`/api/player-source`. No CORS/public exposure, semantic recovery controls or
browser-issued actor handoff exists.

**Gateway.** It binds `127.0.0.1` on a free port, checks `Host` and `Origin`, and
serves only `index.html`, `web/app/*` and `web/vendor/*`, unchanged, with its
own security headers (`default-src 'self'`, `nosniff`, `no-store`). It relays only
`/api/status` and `/api/source/<session>-<n>` from the custodian, and accepts no
mutation except Pause.
- **Watching.** The page asks for no acknowledgement and nobody is required to watch:
  an unwatched run continues until a run limit or Pause stops it
  ([procedure](../operations/campaign-supervision.md)). The control strip takes the
  frame and status only from the two relayed routes, so a viewer outage cannot blank it.
- **Pause.** The page sends the operator's reason to the gateway under the
  [operator Pause contract](../contracts/computer-control.md#passive-spectator-reads-and-operator-pause).

**Failure.** Report stop-requested separately from native-confirmed Pause. A stale
image or retained launch receipt is historical evidence, not current liveness. Player
claims are fallible, separately labelled data. Delivered events, process absence and
host completion do not certify a save or objective. Unknown input remains stopped.
The custodian holds one continuous lease across actors and retains exact owned
process/group handles. It distinguishes normal native exit before forced cleanup from
exceptional termination, and fences the lease when custody cannot be established
([custody](../contracts/computer-control.md#computer-operations-and-custody)).
Failure to verify absence stays unknown. No unrelated process scan/adoption is supported.

## Viewer

The viewer can fail independently of the run under the
[launch and lifetime rules](../contracts/spectator-view.md#control-path-and-viewer).

The viewer lists its own active run as `live`. It lists other runs with live
evaluation stores as `unfinished`, and the page follows the active run by default.

The [Mission Control](../contracts/spectator-view.md#the-page-mission-control)
bar keeps run selection, essential run figures, control status and Pause in a
compact row. Four run tabs organize one selected run:

- **Watch** aligns the screen, four-lane continuity timeline and working-state dock with the
  [story feed](../contracts/spectator-view.md#story-feed), including player intent,
  mechanical results, context cuts, coverage waits, deliveries, plan commits
  (`update_plan`, cut, handoff and finish), tail notices and findings. The dock follows the
  playhead. It also opens the
  persisted working-state reader on the newest verified plan recorded no later than the
  frame on screen, so a later commit is never paired with an earlier frame; a plan
  commit in Continuity opens its own plan. Mid-actor commits appear as verified
  snapshots as they are written, and absent or rejected commit files are named. The stage
  labels a retained frame whose step differs from the selected one. The reader shows the situation, the
  active and parked items with their `ready_when`, `abandon_when`, `parked_cuts` and `progress` fields and per-ref
  premise status, the player's `aim`, consecutive cuts with the active item unchanged, recently closed
  items and changes between verified snapshots. A Context Cut
  card opens the recorded lead and index text for its joined briefing in place.
  **Catch up** reads the opening and a bounded page of verified plan changes
  when displayed. It opens by default at the latest view of a finished run
  with opening items. On the recorded page, each opening item offers its
  own citations. The cited session must be final in the catalog and summary,
  with matching world and lineage, a matching finish and opening plan digest,
  and a step between its start and finish before this return. That supports
  the plan association alone. The [source query](../contracts/spectator-view.md#recorded-picture-lookup)
  keeps all candidates within its bounds. Watch shows the opening choice,
  a page of changes, the pictures, recorded inputs, then-active plans and
  later claims alongside all remaining work, including replacement IDs.
  It makes no automatic project choice. Missing earlier support stays visible
  when comparing two updates from this return.
  Candidate buttons name the citing item and revision on either side
  of a change, including closed work, or identify the contextual step.
  A missing host call leaves the picture inspectable with unverified
  attribution. A missing finish on this return leaves its final plan
  unavailable while earlier verified updates still bound their own steps.
  A change matches the trace commit by state and commit digests, actor,
  revision and time. Multiple exact calls leave the update's action ambiguous.
  The separate numbered step controls still move the playhead. The comparison
  leaves it alone and never opens over live controls.
- **Memory** browses [exported knowledge](../contracts/spectator-view.md#delivered-knowledge),
  world-state groups with recorded replacement premises, deliveries and citations
  that can open a verified frame. The review count filters articles and facts.
  Usage & Claims remains available for every version and shows the run's
  recorded reads, public reports and handoffs. The plan reader opens on the
  matching actor-final snapshot for a selected handoff when the bytes verify.
- **Curator** shows runner progress, the stop reason, last read error, consecutive
  Flex deferrals and the unexamined tail as of the runner's last read. It also shows
  [spend, sessions and run-filtered
  gate results and drafts](../contracts/spectator-view.md#run-curator-sessions).
  Session drawers show proxy accounting, draft actions and links to recorded
  published versions in Memory. While the run is live and the curator runner is
  not `stopped`, `ended`, `failed` or `error`, an open drawer polls when the
  session is unsettled or lacks a summary. Without a recorded window, a missing
  summary reads "window pending" while the run is live, the runner is active and
  the session is unsettled, and "summary missing" otherwise; an unsettled
  session with a summary reads "window pending" while live and active and
  "window unrecorded" once the run or runner has stopped (a settled session with
  a summary and no window reads "text only").
  Runner Flex fields shown are the recorded ones; an escalation or cooldown policy
  the status does not record is labelled "not recorded". Links name their run.
- **Diagnostics** shows Pause conditions, player spend and cache
  share, persisted plan progression, tail notice counts and expandable commit details.
  Top costliest requests lists the priciest recorded requests. Provider refusals and context-cut
  overflows recorded in the host trace are listed by class, code and count only, and each
  finding links to its step. The tab also shows routing, findings and
  [custodian receipt facts](../contracts/spectator-view.md#recorded-custodian-receipt)
  alongside the evaluator's outcome.

**All Runs** holds Lineage, Compare, Explore, Changes, Failures and Archive.
Lineage names the player version when recorded and otherwise identifies the latest
recorded publication.
The page supports deep links to tabs, runs, steps, versions and curator sessions through URL hashes.

**The control path's frame is never lost to the viewer.** The bar shows its own frame in
full by default. The viewer page may make it small, and may hide it only while Watch has
painted the same capture; a newer capture that Watch has not decoded, any outage, failed
page module, scrub, hold or other tab brings it back. Pause is coloured by a met condition
and otherwise unchanged by the viewer.

See [recorded browser entry](../operations/start-observe.md#recorded-browser-entry) and [playback and live relay](../operations/start-observe.md#playback-and-live-relay) for the command and controls.


The gateway forwards `GET /api/view/*` under the
[viewer forwarding limits and failure rules](../contracts/spectator-view.md#control-path-and-viewer).

**Recorded sources.** *Delivery by request* shows knowledge selection and
delivery for an actor and request, digest-verified snapshot entries, explicit
reads and public reports. Source links use recorded IDs and frame verification.
See the [recorded knowledge contract](../contracts/spectator-view.md#recorded-knowledge-and-public-reports).
The [Archive page](../contracts/spectator-view.md#archive) presents configured lineage-wide curator sources.

Configured lineage-wide [drafts](../contracts/spectator-view.md#curator-drafts),
[session receipts](../contracts/spectator-view.md#recorded-curator-sessions) and
[gate results](../contracts/spectator-view.md#recorded-curator-results) are
available through the Curator Sources API. The selected run's Curator endpoint
filters drafts and verdicts using its own session IDs.

## Assurance and evidence

The [testing guide](../testing.md) routes the HTTP boundary, gateway/forwarding,
guardian and compiled-native tests. Proven by fixture: forwarding refuses HTML, script
and oversize bodies; a viewer killed mid-run leaves status, frames and Pause
working; Pause with a reason forwards `{}` and records the reason; viewer exit does not
end supervision. A reference test checks that the player driver and host never name the
evaluator or viewer.

Limits:
- The viewer port is chosen before launch and recorded, not bound by the supervisor,
  so another loopback service could take it; the media and size rules still bound what
  the page accepts, but the answer is not proven to come from the viewer.
- The Pause receiver check is the Mac-specific `lsof` socket binding. It qualifies
  neither another OS nor a hostile local process.
- The page shows retained evidence. Human attention, physical paint and useful game
  effects are separate, and nothing records whether anyone watched.
- Actual browser/native visual inspection is separate from parser, hash and HTTP
  checks. [Operations](../runbook.md) route launch, Pause and cleanup; the
  [production report](../acceptance/2026-10-29-computer-control.md) retains
  native/player qualification.
