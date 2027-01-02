---
owner: maintainer
review_trigger: Responsibility, supported behavior, interfaces or qualification change
status: active
---

# Current architecture

Enactive separates mechanical computer custody from player-owned interpretation.
The [overview](overview.md) owns capabilities and limits; the
[computer-control contract](contracts/computer-control.md) owns exact fields,
versions and failure behavior.

## Scope and responsibilities

```mermaid
flowchart TB
  accTitle: Current player and mechanical computer custody
  accDescr: Logical responsibilities, not separate required models. The player keeps the user's ongoing objective, interprets images and chooses basic controls. Hints and knowledge reads go through the composition and MCP tools. Beside play the curator reads bounded snapshots, publishes through a gate and leaves delivered versions and covered prefixes, which the driver hands to the host as live updates and cut coverage. Curated knowledge and player hints are fallible. The test controller and driver keep the spend envelope and storage bounds outside player context and can request bounded finish-up. The supervised gateway carries status, frame and Pause, and an unsupervised viewer only reads. User Pause and finish-up stop input without a model reply. The game determines effects, and no knowledge or claim grants custody.
  U["User<br/>Objective and independent Pause"] -->|"Ongoing objective"| P["Designated player in selected host<br/>Interpret pixels and choose actions"]
  U -->|"Watch, Pause with a reason"| Y["Supervised gateway<br/>Status, frame and Pause"]
  T["Test controller and driver<br/>Spend envelope, finish-up and storage bounds"] -->|"Optional finish-up, live updates,<br/>coverage for context cuts"| P
  T -->|"Finish-up grace and owned cleanup"| C
  P <-->|"Input, player_hint and reads<br/>Results without global countdowns"| A["Composition and MCP tools"]
  P -->|"Direct player_finish claim"| T
  A <-->|"Same computer port<br/>Original evidence and uncertainty"| C["One mechanical custodian<br/>Serialized writer and actor capabilities"]
  A -->|"Fallible hints and calls"| J["Public player journal"]
  Y -->|"Permanent stop, independent of writer<br/>Passive reads"| C
  Y -->|"Bounded view reads"| V["Unsupervised read-only viewer<br/>Evaluator and curator views"]
  C <-->|"SDL events over inherited socket<br/>Actual pixels and receipts"| G["Windowed game<br/>Determines outcomes"]
  subgraph L["Curator loop beside play: no custody, never blocks the actor"]
    S["Bounded snapshot reader<br/>Live write-ahead-log store"] --> R["Curator runner<br/>Sandboxed window sessions"]
    R -->|"Submission"| Q["Gate"]
    Q --> K["Knowledge repository"]
    K --> D["Delivered versions and<br/>covered-prefix.json"]
  end
  C -.->|"Shared-lock reads of committed rows"| S
  D -.->|"Fallible evidence"| T
```

This current diagram answers “Who decides, who can stop input and how does curated
knowledge reach the player?” Boxes identify logical responsibilities; solid arrows
identify requests, results or user control. Dashed arrows cross between play and the
curator loop as files read at best effort. The driver also serves an adopted version to
the player's knowledge reads, and a package's frozen export supplies the first briefing.
The host contract owns
[live updates](contracts/player-host.md#a-newer-version-during-play) and
[context cuts](contracts/player-host.md#coverage-gated-context-cut).
The text equivalent is below.

| Responsibility | Owned state and authority | Component |
| --- | --- | --- |
| Deciding player / player host | Ongoing user objective, visual interpretation, game choices and fallible claims; direct finish reports, explicit provider/context/tools; the host adopts knowledge updates and applies coverage-gated context cuts between requests | [Player interface](components/player-interface.md) |
| Test controller / driver | Operator-only spend envelope and finish-up triggers, external finish-up request, verified succession, adoption of delivered versions and exact owned process cleanup; no game-save guarantee | [Campaign procedure](operations/campaign-run.md) |
| Working state | Host-owned `player-working-state/5`: a flat capped plan (with optional `aim` and per-item `abandon_when`, host-owned per-item `progress` and an unchanged-active cut count) the player rewrites with foreground `update_plan`, plus a `situation` carried by `summary` at handoff and finish | [Host contract](contracts/player-host.md#working-state) |
| Player journal and knowledge | Public calls, hints, source provenance and curated delivery; no custody | [Memory and learning](components/player-interface.md#journal-and-knowledge) |
| Composition service | Connects player proposals to the computer port; retains service requests and context snapshots | [Execution](components/execution.md) |
| Computer custodian | Exact child/socket/lock handles, serialized operations, the session store and actor capabilities | [Native control](components/native-control.md) |
| Observer / operator | Supervised control path (status, frame, independent permanent Pause with a recorded reason) and an unsupervised read-only viewer of interpretive evaluation; active schema IDs and stdlib-only contract-value predicates live in the shared leaf [`harness/contracts.py`](../harness/contracts.py) (permitted across all isolation boundaries) and its generated [`web/app/contracts.js`](../web/app/contracts.js) mirror | [Spectator](components/spectator.md) |
| Historical inspection | Read-only readers in [`harness/historical/`](../harness/historical) use exact indexed versions for sealed-run evaluation and trace projection | [Measurement tools](contracts/measurement-tools.md#trace-projection) |
| Offline replay | [`tools/offline_replay.py`](../tools/offline_replay.py) replays frozen moments from sealed runs (`offline-replay-manifest/2`) against pinned provider routes through `tools/spend_broker.py` with no live game process or custody | [Offline replay](contracts/measurement-tools.md#offline-replay-offline-replay-manifest2) |
| Offline story-video compiler | Read-only consumer in [`tools/story_video/`](../tools/story_video) reading current `campaign-run/20` sessions via [`harness/evaluation/core/sources.py`](../harness/evaluation/core/sources.py) and indexed legacy sessions via [`harness/historical/`](../harness/historical); lazy synthesis credentials via [`tools/credentials.py`](../tools/credentials.py); no custody, player or curator access. The separate [hosted review](design/story-first-video-direction.md#hosted-review) sends edited copies with sound under [standing permission](operator-permissions.md#episode-review). | [Story-First Video direction](design/story-first-video-direction.md) |
| Run evaluator | Interpretive records and metrics from retained evidence with a game binding; never player-visible, gates nothing | [Evaluation contract](contracts/evaluation-record.md) |
| Curator | Sandboxed sessions over bounded live snapshots or sealed traces, and a gate-only knowledge repository that scopes facts and articles by world and declared context axes and tracks lineages; frozen exports and live versions reach the player; no custody | [Curator and trace workbench](components/curator.md) |
| Game | Consumes ordinary SDL input and determines outcomes | Windowed prepared CDDA; no semantic engine bridge |

## Runtime and state

`tools/campaign_run.py` is the sole custodian. It validates a fresh frozen
run package and reserves exclusion before launch. `OwnedTarget` keeps
exact subprocess handles and passes an inherited shared-lock descriptor and a
nonblocking Unix socket to the SDL adapter. Native retains the shared lock for
its lifetime, including after the custodian loses its own reference.

The computer receive thread decodes bounded packets without writing files or
SQLite. The serialized runtime records intent and capacities before publication;
the custodian publishes PNGs/SQLite outside the native event loop. Failure at the
authoritative computer-store/source boundary permanently stops input;
restart cannot reconstruct custody from history. Passive observer read failures
instead report unavailable evidence and cannot change custody.
The source modules are [launch](../harness/computer/launch.py),
[channel](../harness/computer/channel.py), [runtime](../harness/computer/runtime.py)
and [store](../harness/computer/store.py).

The loopback [HTTP server](../harness/server.py) exposes passive status and
source reads, independent Pause and authenticated per-actor tools; it serves no
page. Under supervision the [gateway](../tools/campaign_watch.py) serves the page and
forwards view reads to a separate read-only viewer
([spectator](components/spectator.md)).
The [application](../harness/application.py)
composes the computer port with journal and delivered-knowledge services. A
project-local stdio MCP adapter owns no writer, native child or provider key.
The selected [player host](contracts/player-host.md) owns model calls; the campaign
driver owns exact host/MCP group cleanup. The custody lease spans verified actor rotation on the owned game process.
The driver sends bounded JSONL control
through host stdin; the initial prompt is a frozen file. Pending stop identity
survives actor turnover and gates a successor before MCP/fetch. Player-facing
MCP projection excludes global deadline/remaining fields while canonical
operator records retain them. No game-specific save or Quit step gates stopping.

An optional [test supervisor](operations/campaign-supervision.md) wraps
the custodian. Nobody is required to watch: an orderly finish-up or the operator's Pause
stop a run. Before admitting Actor 1 or opening broker dispatch, it runs a bounded
pre-admission readiness handshake verifying viewer reads through the gateway, custodian
readiness and `/api/status`, and any configured curator runner's first fresh store poll,
then commits admission release atomically against Pause; once admitted, ADR 008 mid-run
isolation governs viewer and curator exits. It owns the loopback spend broker, the lineage launch claim and exact newly
launched child groups; a separate gateway
forwards spectator reads and the Pause request. It adds no player input
producer or native custody. Supervision, host settlement and game outcomes stay
separate; source fixtures do not qualify actual play or human attention.
The [process diagram](operations/campaign-supervision.md#process-ownership-and-credentials)
shows each process group and which processes hold a key.

When the lineage configuration names a curator, the supervisor also starts an unsupervised
[curator runner](components/curator.md#runner-windows). It reads the live store in one
bounded transaction under a shared lock, runs sandboxed window sessions and publishes
through the gate. When the lineage configuration sets
[`live_knowledge_updates`](operations/campaign-run.md#live-knowledge-updates), on each
poll the driver adopts the highest newer confirmed version it can verify and publish for
the application and any successor, and forwards version and coverage lines to the host.
Between requests, the host delivers the newest verified update that fits within context
capacity and applies coverage lines internally to govern cuts. On a route with
`context_cut` enabled, the host can then replace covered turns with a fresh briefing.
Neither the runner's exit nor a missing update stops
play. Inter-session Sleep consolidation and Operational Notes are retired from the live
system on `campaign-run/20` ([decision](decisions/owner-decisions.md#grooming-post-1414-closeout-sleep-and-1424-stage1-2026-12-15)):
no Sleep worker, `'sleep'` spend lane, Sleep supervision stage, lineage `notes_tip` or
player Notes input remains. Sealed historical records stay readable only through `harness/historical/`.

Fresh session stores live under `.runtime/state/computer-sessions/`. A selected player
journal may span fresh native-child sessions.

The campaign tools keep the active clean checkpoint and its immutable
`lineage-head/5` history (beside its `lineage-config/3`) under `.runtime/state/lineages/<key>/`.
The active non-genesis checkpoint binds a verified userdir snapshot for Resume or
aborted successor recovery.
Preparing or releasing a successor claim uses the shared game lock before the lineage lock. A
separate SQLite WAL ledger at `.runtime/state/spend-authorizations/<id>/ledger.sqlite3` holds the single
rolling `spend-authorization/4` envelope, which the supervisor-owned `tools/spend_broker.py`
draws on by transient holds for every lane. A frozen package binds the envelope and, for a
successor, the claimed parent head.
See [clean-stop Resume](operations/campaign-run.md#clean-stop-resume) and
[spend authorization](operations/campaign-run.md#spend-authorization).

## Action and recovery views

### What happens when the agent acts?

The client assigns an operation ID before HTTP submission. The custodian validates
the entire basic sequence and serializes dispatch. The adapter reports exact delivery
and captures actual presented pixels, after which the custodian computes the write
reservation, evicts oldest unpinned frames if needed, and persists the capture. Keys and
text have no image-age, equality or game-phase predicate. Pointer actions bind
mechanical geometry and a source actually issued to that actor. Delivered input
is not game success.

```mermaid
sequenceDiagram
  accTitle: Current basic input and original collection
  accDescr: The client assigns an original ID before HTTP submission. One writer validates the complete basic sequence, dispatches to the adapter, and after receiving actual pixels reserves storage (evicting oldest unpinned frames if needed) before persisting the capture. Delivery is not game success. Unknown or partial input permanently stops further input; collection preserves original IDs without replay. Pause bypasses the writer.
  participant P as Player and client
  participant C as Mechanical custodian
  participant N as SDL adapter
  participant G as Windowed game
  P->>C: Original ID and basic actions
  C->>C: Validate sequence
  C->>N: Original native IDs and expiry
  Note over C,N: Keys and text have no image or game-phase gate<br/>Pointer binds issued-source geometry
  N->>G: Bounded SDL event handoff
  G-->>N: Actual presented pixels
  N-->>C: Exact receipt and capture
  C->>C: Reserve storage, evict unpinned frames if needed, persist capture
  C-->>P: Projected result, original evidence and source<br/>No global deadline or remaining resources
  Note over P,G: Delivered is not consumed or successful
  alt Partial or unknown input
    C->>C: Permanently stop new input
    P->>C: Collect original ID
    C-->>P: Available original receipts, never replay
  end
  Note over C,N: Independent user Pause latches before writer waits
```

This current diagram answers “What happens between an action the player chooses and the
result it reads?” Columns are logical participants, not separate required processes.
Solid arrows are requests or events, dashed arrows are results, and the framed part
happens only after partial or unknown input. The
[custody contract](contracts/computer-control.md#computer-operations-and-custody) owns
the fields.

### How do I recover control?

An optional orderly-stop request offers bounded player-chosen finish-up. Only a
direct `player_finish` tool invocation settles its report; ordinary narration
does not. The controller retains the session's finish-up request across handoff;
the first of disk pressure, envelope expiry, the spend reserve, a broker crash, an
operator request or an experiment stop rule wins durably. This opportunity is separate
from the immediate mechanical fence below. Neither a report nor stopped input
certifies persistence, a paused game or normal native exit.

Pause sets the permanent stop event before executor/DB work and sends through a
separate bounded path; failure to send closes the write side to signal EOF.
Real native input takes precedence and fences automation. Partial or unknown
input remains charged and unreplayed; collect the original result. There is no
Resume/rearm or phase-based recovery. Native manual interaction can still recover
the application. [Pause procedure](operations/pause-timeout.md).

## Observation and deployment boundaries

The supported deployment is a local Mac with a prepared windowed CDDA app and
project userdir. Captures preserve the actual presentation and its original
geometry and time. The [native channel contract](contracts/computer-control.md#native-channel)
defines the limits of keeping file publication outside the game callbacks.

## Game-family portability

The computer package imports no game interpretation. Shared player hints and context consume only the computer port and explicit player data.
CDDA-specific preparation stays outside that package. This separation is a source
boundary. Actual portability to a second game remains unqualified. The
[owner direction](decisions/owner-decisions.md#game-local-control-and-assistance)
guides [game-local control research](design/game-local-control.md). The
[computer contract](contracts/computer-control.md) still covers one backend.

Current coupling. None of it is in the shared player code. The entries inside
`harness/computer/` are platform coupling (macOS, SDL and dyld injection), not game coupling:

| Coupling | Where | Owner |
| --- | --- | --- |
| CDDA prepared launch script and app paths (`Cataclysm.app`, `cataclysm-tiles`) | [`harness/prepared_app.py`](../harness/prepared_app.py) | [Setup](setup.md) |
| Game download, verification, patching and installing the built adapter | [`tools/setup.py`](../tools/setup.py), [`tools/patch_game.py`](../tools/patch_game.py), [`tools/prepare_game.py`](../tools/prepare_game.py) | [Setup](setup.md) |
| CDDA screen readers and the only registered evaluation binding | [`harness/evaluation/cdda/`](../harness/evaluation/cdda), [binding registry](../harness/evaluation/registry.py) | [Evaluation contract](contracts/evaluation-record.md) |
| A single survivor identity and lifecycle in the shared evaluation core | [`harness/evaluation/core/binding.py`](../harness/evaluation/core/binding.py), [`harness/evaluation/core/lineage.py`](../harness/evaluation/core/lineage.py), [`harness/evaluation/core/derive.py`](../harness/evaluation/core/derive.py) | [Evaluation contract](contracts/evaluation-record.md) |
| macOS SDL adapter loaded into the game process | [`harness/computer/native/`](../harness/computer/native) | [Native control](components/native-control.md) |
| Adapter injection through `DYLD_INSERT_LIBRARIES` | [`harness/computer/launch.py`](../harness/computer/launch.py) | [Native control](components/native-control.md) |
| CDDA-specific play guidance | [Player guide](player-guide.md) | Player guide |
| Curator and supervision: the bound curator runner configuration selects a game binding ID as its knowledge repository namespace | [`harness/curator/knowledge.py`](../harness/curator/knowledge.py), [`tools/curator_host/live_runner.py`](../tools/curator_host/live_runner.py), [`tools/campaign_supervision.py`](../tools/campaign_supervision.py) | [Curator](components/curator.md) |

## Separate recovery and memory boundaries

The curator records hint resolutions and delayed-outcome questions in its
locked editorial state outside the published knowledge tree. The spectator
reads bounded run-local mirrors from completed admission sessions. See the
[curator editorial contract](contracts/curator.md#hint-resolutions-and-delayed-outcomes).

Referenced sources, hints and old process IDs never restore custody. Curated
knowledge and player hints are fallible. A hint failure leaves basic input
available if mechanical custody is healthy. Mechanical Pause or uncertainty
cannot become a resumable handoff.

## Run ownership and operator takeover

The host carries the working state across cuts, custody handoffs and verified
Resume. The harness application and `player-handoff-context/2` retain their
mechanical custody and audit responsibilities under ADR006. The host wraps
handoff and verifies the plan locally. The driver verifies actor-final bytes
against the terminal digest and persists the receipt before succession.
The host holds no second model request: `update_plan` is the only writer between cuts. [Host contract](contracts/player-host.md#settlement-and-handoff)

Handoff persists a canonical bounded context, then seals the actor. A sealed token
can collect originals and read retained knowledge, but cannot capture anew or
mutate. Only the driver, after canonical issuance/context verification and actual
old host/MCP group quiescence, can mint a successor under the same lease. It
requires no save, menu or identity check. [Run procedure](operations/campaign-run.md).

```mermaid
flowchart TB
  accTitle: Current actor custody and permanent stop
  accDescr: One custodian keeps the same native process and serialized writer across actors. A handoff seals the writer. An idle adapter can retire its writer. Verified succession requires an absent old host and MCP group and verified plan bytes. The broker admits model calls against one shared envelope. A durable finish-up request carries one control ID through a sealed handoff. Pause revokes broker capabilities and permanently fences input. A failed successor can release its claim only after verified non-Pause custody, takeover-free native shutdown, completion or verification of curator rollback when configured, and archival of the unchanged closeout tree followed by restoration of the verified parent snapshot.
  C["One custodian<br/>Exact target and session"] --> A["One active actor capability"]
  A -->|"Basic input"| W["One serialized mechanical writer"]
  A -->|"Handoff"| H["Persist canonical context<br/>Seal actor"]
  A -->|"Idle adapter EOF"| R["Retire writer if deliveries are settled"]
  H --> Q{"Verified handoff or pre-dispatch abort<br/>Verified plan and absent old group?"}
  R -->|"Pre-dispatch abort"| Q
  Q -->|"Custody remains healthy"| N["Fresh successor capability<br/>Verified plan and latest adopted knowledge"]
  A -->|"Model call via scoped capability"| M["Loopback spend broker<br/>Shared envelope and protected finish-up reserve"]
  M -->|"Foreground reaches reserve"| T["Durable finish-up request<br/>One retained control ID and bounded grace"]
  T -->|"If handoff already sealed"| B["Successor gate before MCP or fetch<br/>Receive matching inherited control"]
  N --> B
  B -->|"No pending stop, or matching control delivered"| A
  T -->|"Bounded finish-up request"| A
  A -->|"Direct player_finish"| F["Player report and host settlement<br/>No save or game-success certificate"]
  F -->|"Settled tail or verified Quit-EOF closeout"| C2["Clean checkpoint with verified snapshot<br/>Eligible for fresh Resume"]
  Q -->|"No"| S["Stop without succession"]
  U["User Pause, uncertainty or failed closure"] -->|"Permanent fence"| S
  S -->|"Failed successor after actor admission"| X{"Non-Pause custody, takeover-free shutdown,<br/>matching closeout tree and verified parent snapshot?"}
  X -->|"Explicit recovery"| Y["Complete or verify curator rollback (if configured)<br/>Archive failed tree, restore parent snapshot<br/>Release failed successor claim"]
  Y --> C2
  P["Emergency Pause"] -->|"Revoke capabilities and close upstreams"| M
  W -->|"Exact receipts and actual pixels"| A
```

The driver retains one stop ID and gates a handoff successor before MCP/fetch.
A verified pre-dispatch abort may also admit a successor when the idle writer retired,
the native process and custody remain healthy, and the shared envelope can admit
another model call. Any pending finish-up ends transport recovery.
The same plan and knowledge rules apply to both succession paths.
The separate [aborted successor recovery](operations/campaign-run.md#recovering-an-aborted-successor)
transition restores a checkpoint for a fresh admission. The failed admission's
input authority remains permanently fenced.
[Exact host control](contracts/player-host.md#external-control) and the
[recovery procedure](operations/player-host.md#recovering-a-pre-dispatch-abort)
own those checks.

## Coordinated change

Change producers and consumers together across the boundaries in the
[contract index](protocol.md#contract-navigation). The [migration procedure](operations/migration.md)
governs storage, preservation of evidence and coherent rollback.

## Change boundaries and verification

### Responsibility assurance

| Changed boundary | Evidence to inspect and limit |
| --- | --- |
| Packet/input/custody | Strict schema, socket/backpressure, writer/deadline and uncertainty assertions over the `computer-session/3` store (settled prefix, append-only `changes`, request kind and action ordinal recorded before dispatch, separate delivery and observation facts, frame pins and oldest-unpinned eviction); [native control](components/native-control.md#assurance-and-evidence) adds compiled behavior. |
| Journal and hints | Player and composition assertions for provenance, hint isolation and original IDs; [memory](components/player-interface.md#journal-and-knowledge). |
| Host/driver | Contract conformance and adapter/MCP fixtures, origin-bound handoff, attempt accounting, process-group quiescence, live knowledge adoption, plan continuation, whole-response `update_plan` gating, current-session and same-lineage `player-source-read/3` recall provenance, `spend-reserve-reached` handshake and `context_cut` decisions with the host continuity record; `#896` (`77` cuts, `A4`/`A9` handoffs on `/11`), `#963` (`26` cuts on `/12`) and `#998` (four admissions on `/12`) ran live on older schemas. The current `campaign-run/20`, `player-host/20` (`player-host-inputs/10`), `player-driver/12`, `campaign-receipt/11` and `lineage-head/5` continuous-play boundary, with model requests through the `spend-authorization/4` loopback spend broker, needs its own live handoff, finish-up and `spend-reserve-reached` evidence ([player interface](components/player-interface.md#assurance-and-evidence)). |
| Spectator/operation | Control-path checks and Pause independent of the viewer, `campaign-watch-start/5` and `campaign-watch-terminal/5` binding, capability revocation on Pause, provenance labels and viewer-unavailable behaviour; [spectator](components/spectator.md#assurance-and-evidence). |
| Evaluator/viewer | Synthetic-run evaluator tests, including a live pass that reads only appended host-trace bytes and touches no derived row on an idle or eviction-only tick, held-out reader validation, `spectator-view/18` viewer API tests (typed frame availability, eviction amendments and bounded step pages), sandboxed browser tests of the real gateway, custodian, viewer and bounded step window over temporary test runs; [evaluation contract](contracts/evaluation-record.md). |
| Curator, live and shadow | Sandbox escape suite (macOS), projection secret guards, gate/close-out negative tests, spend-broker capability and settlement tests, snapshot staging, runner windows, live delivery and cut coverage; [#889](acceptance/2026-11-22-live-validation-run-889.md) and [#896](acceptance/2026-11-22-seven-day-campaign-896.md) cover `curator-knowledge/3`, while [#963](acceptance/2026-11-25-wave3-wave4-live-validation-963.md) and [#998](acceptance/2026-11-26-multi-day-standard-build-campaign-998.md) cover one-actor `curator-knowledge/4`; sealed `#1060` and `#1084` evidence uses `curator-knowledge/5` and `delivered-knowledge/4`. The current `curator-knowledge/8`, `delivered-knowledge/7`, `curator-runner-config/5` and `curator-host/3` boundary needs its own live evidence; [curator](components/curator.md#assurance-and-evidence). |

The [testing guide](testing.md) selects lanes. [Production outcome evidence](acceptance/2026-10-29-computer-control.md)
covers actual basic input, useful stock, conditional scouting, succession and
Save/new-child reload/normal ending. Source fixtures alone cannot qualify those
effects; useful cadence, general safe navigation and survival remain separate.
