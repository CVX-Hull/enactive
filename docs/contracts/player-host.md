---
owner: lead
review_trigger: Driver/host invocation, route envelope, telemetry, settlement, isolation or adapter changes
status: active
---

# Player host contract

`player-host/15` is the current boundary between the
[campaign driver](../../tools/campaign_player.py) and the program hosting a
deciding player. The host owns the model/tool loop, player context and ephemeral
Strategic Board. The finite test driver owns original limits, process-group
closure and verified succession.
The player receives its user objective and actual tool interface; experiment
countdowns and actor limits stay outside its context.

The [adapter reference](../../tools/player_host/README.md) owns provider-specific
serialization. The [conformance suite](../../tests/test_player_host_contract.py)
drives listed adapters only through this contract. No component name makes all
its behavior either player logic or test scaffolding.

## Adapter selection

The [campaign package](../operations/campaign-run.md#frozen-data) freezes
`host:{"argv":[...]}` with 1 to 8 strings.
The first is an absolute existing executable/interpreter regular file; later
entries are canonical project-local regular files tracked by the clean source.
The driver supports only the explicit frozen invocation.

## Modes

`ARGV validate --config ROUTE --mcp-config MCP --model ID --effort EFFORT`
accepts only the current route/MCP configuration, exits zero without credentials
or network within ten seconds and writes nothing to stdout. The validator gives
it only `PATH` and `LANG`.

`ARGV run --config ROUTE --mcp-config MCP --context CONTEXT --prompt PATH --session SESSION --actor-id ACTOR --pending-control-id none|ID --delivered-knowledge KNOWLEDGE --model ID --effort EFFORT --timeout-seconds S -o FINAL --working-state STATE --working-state-out STATE_OUT [--knowledge-updates LIST]`
hosts one actor. Required flags occur exactly once. `--knowledge-updates` is optional
and applies only to [live delivery](#a-newer-version-during-play). Unknown, missing
or repeated flags refuse. Frozen regular files other than knowledge are at most 1 MiB
each, subject to the tighter Board limit below. Delivered text has no hard cap.
Session IDs are 32 lowercase hexadecimal characters. Actor IDs are
`actor-<positive decimal ordinal>`, with no leading zero. Successful direct
reports write the reserved `FINAL` path. `--working-state` supplies the frozen Board
and `--working-state-out` names its verified lifecycle output.


The driver starts a new session with project cwd, stdout JSONL, bounded stderr
and a minimal process environment. The frozen route carries the host's loopback
capability URL. `S` is the original host allowance. SIGINT/SIGTERM and hard
deadlines stop independently of a model
reply. The driver's stdin pipe remains open for control until settlement. Exit
zero requires successful settlement, owned MCP closure and any final-file write.

## Route envelope

The closed route has `schema:"player-host/15"`, `model`, `broker_url`,
`max_context_images`, `context_image_block`, `context_reserve_tokens`,
`context_cut`, `request_timeout_seconds`, `service_tier`, `endpoint_costs`
and required [`reflection`](#reflection). An enabled reflection lane also
requires a distinct `reflection_broker_url`. The adapter validates these URLs
as scoped loopback HTTP capabilities and owns the closed `model` fields.
The image block is a positive integer no larger than the image peak.
`context_reserve_tokens` is a safe integer at least `model.maxTokens` and less
than `model.contextWindow`. The required `context_cut` is null to disable cuts or
a closed object with the safe integers `low_mark`, `high_mark` and `min_free`.
The marks satisfy `1 <= low_mark < high_mark < model.contextWindow` for the
player model, and `min_free` is at least one turn. The host rejects unsupported
route versions.

Each role declares one model. For a route that supports ordered endpoint failover,
the adapter validates a list of one or two distinct endpoint tags. The routing
provider may try the second declared endpoint before the first token within the
same HTTP attempt. The same model serves both endpoints. Model fallback and
fallback outside the declared endpoint list are unsupported.

Each role sets `endpoint_costs` to null on a direct or single-endpoint route.
On a two-endpoint route, it is a closed object keyed by the two declared tags.
Each value has finite nonnegative `input`, `output`, `cacheRead` and `cacheWrite`
rates in dollars per million tokens. For each field, that role's `model.cost`
equals the higher of the two endpoint rates.

Dollar amounts on the spend and telemetry wire use canonical plain decimal USD,
such as `"0.4096"`. The provider's billing numbers are decoded as decimals when
available. [Spend](#spend) defines admission and settlement.

A logical foreground request can make up to four pre-output HTTP attempts.
The initial attempt and up to three shared retries use the same declared endpoint order.
Once per actor, an initial HTTP 200 stream may reach its request deadline after
producing content, reasoning or tool arguments and before a provider finish reason. After aborting and accounting for that attempt, the adapter may
make one inference with a fresh request deadline from the identical serialized
context. Only a completed reply reaches the agent or its tools. The broker admits
the next attempt against the same spend envelope and reserve.
A prior computer stop, unconfirmed computer operation, pending handoff, accepted
ending control, cancellation or host timeout prevents recovery. The custodian
permanently fences native input on Pause, including during final-report grace. Actor,
session and custody deadlines stay fixed. Missing charges remain unknown. The
[adapter reference](../../tools/player_host/README.md) defines the eligible failures.
The original request deadline covers pre-output classification, backoff and all
retries. The default waits use jittered exponential backoff with base delays of
1, 2 and 4 seconds. Accepted orderly stop supersedes an unsent ordinary retry.
Actor time and custodian mechanical resources are separate.
An HTTP 403 is eligible for retry only when its redacted diagnostic
class is `upstream-provider` and the response permits retry. The
`provider-403-failover` retry resends the same declared endpoint order so an
aggregator can route around a failing upstream endpoint. On a single-endpoint
route, it repeats the inference at that endpoint. Credit or limit, moderation, authorization
and unknown 403 refusals stop after that attempt.
[Stream-start decision](../decisions/owner-decisions.md#player-stream-start-retry-and-diagnostics-1154) · [Pre-output retry contract](https://github.com/CVX-Hull/enactive/issues/308) · [Live refusal evidence](../acceptance/2026-11-19-joanna-campground-memory-803.md) · [Backoff review and the unsaved-stop tradeoff](../acceptance/2026-11-19-request-deadline-during-provider-backoff-805.md).
These operator counts do not enter the assignment, repeated model messages or
actor tool results.

The current adapter anchors its context estimate on the latest reported provider usage
for the active prefix plus a heuristic delta for trailing messages, falling back to the
full text/image heuristic before usage is available (including immediately after a cut),
to warn before capacity becomes critical. With `player_handoff`
enabled and no accepted orderly stop, the context-capacity notice
offers a handoff within the admission for fresh context without a save or quit. They direct the
player to `player_finish` if the handoff reports no successor, play is complete, or
the player cannot continue.
An accepted orderly stop or disabled handoff produces ending
guidance for the whole admission and directs the player to `player_finish`.
Known excessive context stops before another fetch. Before checking capacity the
host may [cut a curator-covered prefix](#coverage-gated-context-cut) from the
request. The token estimates are approximate.
The finite diagnostic must exercise its envelope, including missing usage and
oversized results, before admission.

### Spend

The supervisor owns the [loopback spend broker](../../tools/spend_broker.py).
It holds the raw provider credential, the pinned origin and frozen routing. Player,
reflection, curator and Sleep hosts receive scoped loopback capability URLs.
The broker applies its frozen routing when the request omits it and refuses requests
that supply different routing. Pause revokes the capabilities and closes in-flight
upstreams. A client disconnect closes its own upstream immediately.

The broker uses one SQLite WAL `spend-authorization/2` envelope across all four
lanes. The envelope declares `limit_usd`, `finish_reserve_usd` and `expires_at`.
Before dispatch, the broker reserves the bound from the request and frozen prices.
Ordinary holds must fit alongside recorded spend, active holds and the protected
part of the ending reserve. Dispatch rechecks expiry and revocation.

- An ordinary foreground request blocked by the reserve receives HTTP 402
  `spend-reserve-reached`. The broker publishes the durable finish-up request.
  The host waits up to two seconds for `orderly_stop` if it has yet to accept the
  control. If the wait expires, the host settles with `spend-reserve-reached`.
  The finishing foreground lane can draw the reserve within the overall limit.
- Reflection, curator and Sleep requests blocked by the reserve receive HTTP 402
  `reserve-protected`. This refusal leaves the reserve for foreground finish-up.
- The host classifies the broker refusal header before provider retries and
  emits `broker-refusal`. Actor and request IDs link host telemetry to the
  broker's hold and settlement records.

The broker settles any usable authoritative provider cost, including cost-only
usage and a cost received before a cutoff. The selected adapter interprets the
provider's usage records. The largest usable charge across the response counts.
Without an authoritative charge, the broker settles a usable token-based estimate
or records a diagnosed `missing_usage` settlement. The host's reported-cost
telemetry records provider charges and explicit unknowns. The broker ledger
supplies spend admission.
([R-OVERSPEND](../risks.md#operating-risks),
[adapter billing rules](../operations/campaign-run.md#provider-reported-cost)).

The broker bounds upstream work with header, semantic-idle and absolute
deadlines. Player, reflection and curator requests may retry one pre-output stall
under the original absolute deadline, with a new hold after the first connection
closes and its hold settles. A Sleep call makes at most one upstream attempt so
Sleep can account for every attempt in its token budget. The
persisted route/lane breaker opens after three failures in five minutes and admits
one probe when its cooldown ends.

The driver reconciles each `request-start` with its cost record and sums returned
charges. A trace is complete when every attempt has a cost record, including
explicit unknowns, and settlement agrees on the subtotal and unpriced
count. A lost terminal record or a mismatch marks the trace incomplete and
admits no successor. The observed subtotal still records only provider charges.

<a id="delivered-knowledge-and-player-working-state-agenda"></a>

### Delivered knowledge

Every `campaign-run/17` package carries `delivered-knowledge.json` (`delivered-knowledge/6`),
`source-index.json` (`player-source-index/2`) and `working-state.json` (`player-working-state/1`),
including empty files of those formats when no prior knowledge, ancestor frames or Board exist.
`private_files` is a closed manifest map of `knowledge-full.json` and `units.json` hashes; neither private file is given to the host or application. The application requires the delivered file; every caller supplies it, including an explicit empty file when there is no knowledge. The driver copies the exact bytes of `delivered-knowledge.json` and `working-state.json` into the actor's frozen inputs (`player-host-inputs/7`).

`delivered-knowledge/6` has exactly `schema`, `version`, `commit`, `repository_id`,
`coverage`, `frame_clocks`, `articles`, `facts`, `history` and `archive`. `commit` is the 40-hexadecimal commit of
the published version's tag. `repository_id` is the commit of the repository's first
version `v0`, which every later version of that repository shares. The exporter writes
both; the empty file has `null` for `version`, `commit` and `repository_id` and `{}` for
`frame_clocks`. A version is
`vN`. No raw `world` or `lineage` label appears anywhere in the delivered bytes
(including aliased session identifiers and coverage stamps). Its records have the closed
forms the exporter writes, and both readers (the host and the application) refuse any
other:

- `coverage` is null or exactly `schema` (`curator-coverage/2`), `session` (blinded
  session alias `s01`…), `actor` (null or non-empty text) and `last_step` (null or an
  integer).
- `frame_clocks` maps only directly observed `frame_source_id` keys present in delivered
  facts' `citation_source_ids` to verbatim clock/phase labels (`{}` when empty or unlabelled).
- Position objects (`seen`, `last_confirmed`) carry `session`, `actor`, `step`, `order`, plus
  optional directly observed `clock_label` or tagged `prior_clock: {label, step_offset}` carry-forward.
- An article has `id` (the stable slug), `revision` (`<slug>@v<N>`), `title`, `lead`,
  `body` (non-empty list of `{text, facts}` claims), `tags`, `scope` (`game`, optional
  `world: null` for world-bound articles, and declared non-world axes),
  `branch_relation` (`null` for unbound records, else `same`, `inherited` or `unknown`,
  with `unknown` requiring `unverified_branch: true`), `lifecycle_state` (`active` or
  `contested`), `stale_citations`, `needs_review`,
  `unverified_branch`, `links`, `backlinks`, `shadowed_by`, `contradicted_by` and
  `last_confirmed` (aliased position object).
- A fact has `id`, `statement_kind` (`observation`, `state`, `outcome`, `inference`, `synthesis`),
  `tags`, `text`, `scope` (`game`, optional `world: null` when world-bound, and declared non-world axes),
  `branch_relation`, `lifecycle_state`, `stale_citations`, `needs_review`,
  `unverified_branch`, `links`, `backlinks`, `shadowed_by`,
  `contradicted_by`, `cited_by_articles`, `citation_source_ids` and `seen`, with
  optional `subject`, `when` (string), `state_key`, `anchor`, `anchor_display`, and `depiction_source_id`.
- `history` holds exactly `{replaced, ended, retracted}`. Each `replaced` value has
  `reason` (`restated`, `narrowed`, `corrected` or `changed`), sorted public terminal
  IDs in `by` and the producer-verified `premise` (`ok`, `uncertain` or `stale`).
  Delivered `stale_citations` lists only eligible historical record IDs.
- `archive` is exactly `{records:[...]}`, ordered by original ID and disjoint from the
  current IDs and revisions. Rows keep the eligible original fact or article body, blinded
  position and scope, disposition, public current successor IDs and optional provenance via
  `sources` entries of `{source_id,clickable:false}`. The [delivery boundary](curator.md#delivery-boundary)
  owns producer eligibility. Both live validators check the closed shape and cross-references.
  Historical bodies are capped at 30,720 canonical UTF-8 bytes per row and are available only via [explicit reads](player-ports.md#player-knowledge-and-executable-proposals).
  The empty delivery and withholding arms have empty history and `archive.records`.


`player-host-inputs/7` (`actors/NNN/frozen.json`) has `schema`, `actor_id`,
`session`, `operational_notes_sha256`, `files` (the SHA-256 of `actor.json`,
`route.json`, `mcp.json`, `context.txt`, `prompt.txt`, `delivered-knowledge.json`,
`working-state.json` and `operational-notes.json` when present), and `knowledge_updates`: `"knowledge-updates.jsonl"` in a run that delivers newer
versions, else `null`.

`private/knowledge-full.json` holds the full selected facts, articles, history and archive before
withholding, plus a closed top-level `selection` object with exactly six keys: `world`
(the selected label or null), `lineage` (the selected lineage or null), `context` (the
package's declared context map), `delivered_sha256` (the SHA-256 of the delivered file),
`session_aliases` (the private map from blinded `s01`… aliases to sealed session IDs)
and `excluded_unknown_axis` (count of candidate records excluded because a scope axis
was absent from `context`). The delivered knowledge is the one player-visible input
whose contents depend on [operator labels and context](../operations/campaign-run.md#operator-labels).
Preflight requires the private file to be `delivered-knowledge/6` and checks that
`selection` has those six keys and matches `labels.world`, `labels.lineage`, `context`
and the verified digest of `delivered-knowledge.json`.
The delivered file carries the selected content without the selection object.

Unless the package sets `live_knowledge_updates`, the host uses the same frozen
version throughout the admission, including handoffs. A
later admission can package a newer publication.
The [withholding unit rule](measurement-tools.md#the-facts-to-judge-judged-facts1)
defines the export layout. Version changes follow the [migration standard](../standards/migration.md).
The [journal and knowledge component](../components/player-interface.md#journal-and-knowledge)
describes application reads and evaluation. The [delivery rationale](../design/player-context.md)
records the prompt measurements and alternatives.

### Six-tier briefing

The host assembles the opening and cut briefing deterministically. Its serialized
briefing and folded `changes_since` share a 24,000 JavaScript-character ceiling.
The briefing lists up to 64 articles and 24 standalone facts and reports exact
omissions within each counting domain.

| Tier | Placement and selection |
| --- | --- |
| System, tools and mission objective | Stable prefix. The mission text stays outside retrieval ranking. |
| Memory Map | Allow 1,200 characters for envelope, map and overflow routing. Count game-wide and world-bound topics separately, and distinguish unlisted articles, standalone facts and filed facts. A citation alone does not list a fact. |
| Strategic Board | Reserve 4,000 characters for active commitments, frontier, priority bands, badges, blockers and recent tombstones. Preserve editable IDs and revisions in the bounded view. |
| World Situation | Protect at least 800 characters with a 6,000-character target. Prefer exact Board pins, exception flags and current world readings ahead of mechanics. Use ID-only rows and explicit overflow when prose cannot fit. |
| Tactical Working Set | Fill remaining space with leads and standalone index rows. Under pressure use deterministic `bm25_1hop` with current Board refs, frontier and blocker text, recent validated intents and current read IDs. Clip row text to 240 characters and deduplicate overflow IDs. |
| Append-only tail deltas | Coalesce substantive changes and suppress empty updates. At a cut, give corrections first use of flexible space while preserving protected tiers. |

The envelope labels its contents fallible and grants no authority. The [player guide](../player-guide.md#delivered-knowledge-and-working-state)
owns screen-versus-memory precedence. Historical reads and archive bodies contribute
no pins, retrieval seeds, automatic placements or reflection input. Opening, cut
and lifecycle notices expose the latest committed Board without replaying a notice
during retry. Image limits, selection, projection, accounting, eviction and the
provider image envelope follow the policy retained by [#1102](https://github.com/CVX-Hull/enactive/issues/1102).

### Strategic Board

The host owns `player-working-state/1`, replacing `player_agenda`. The closed state
holds `schema`, `cut_count`, `version`, `next_id`, `situation`, `situation_rev`,
`nodes` and `tombstones`. The situation is up to 2,048 UTF-8 bytes. Authored
mutations fit 32,000 compact UTF-8 JSON bytes, leaving mechanical cut headroom
under the 32,768-byte hard cap (32,769 with an optional final LF). The AND-OR goal
forest has depth at most 3, at most 24 active nodes, 48 total nodes and 24 tombstones.
Each node holds up to eight references and eight live plus retained prerequisites.
Titles and group labels are bounded to 120 and 48 Unicode scalar values. A blocked
leaf needs `stop_when` and `recheck_when` cues of up to 240 scalar values each.
Root groups are display-only. Priority bands are `critical`, `committed`,
`opportunistic` and `deferred`.
Each parent holds up to 24 live plus retained child edges. Node IDs increase
monotonically and are never reused. The host increments the document generation
on each applied cut or modifying commit and increments revisions on affected
nodes and structural incidences. Situation has its own revision.

For `player-host/15`, the host writes intermediate `cut` and `reflection`
commits to `working-state-commits/v<version>.json` beside `--working-state-out`.
The directory is created with mode `0700` and each file with mode `0600`. Each
file holds the exact compact canonical `player-working-state/1` UTF-8 bytes
without a trailing LF. The host publishes the file atomically, once per version,
before changing the Board or emitting commit or applied-cut telemetry. A write
failure, including a symlink at the output parent or commit directory or an
existing target, stops the host with `working-state-persist-failed`.
`working-state-final.json` is the sole lifecycle Board output for handoff and
finish, including same-version confirmations.

The intermediate directory serves only as private evidence. Admission, driver,
control and player paths do not read it, and curator snapshots and projections
exclude it. Evidence readers report its absence in older `player-host/15` runs
as `not recorded`. See the [telemetry binding](player-host-telemetry.md#working-state-commit-evidence).

Terminal nodes carry integer `terminal_cut` (null when unfinished or reopened),
even when their tombstones have been evicted. Applied cuts are the age clock.
Starting at two cuts old, prune expired terminal nodes bottom-up and carry their
done or dropped contributions to surviving parent and prerequisite edges. A
derived-terminal branch with unfinished OR alternatives retains its structural
age and can reopen through a retained node. Unfinished moot alternatives still
count against the active cap. Retained done prerequisites satisfy their edges;
retained drops require an explicit rewrite.

Seven deterministic passes are linear in Board nodes and incidences: structural
validation (including mixed parent/prerequisite cycles), premise propagation,
readiness and frontier, one-way priority inheritance, completion and rollback,
bounded serialization, and retrieval seeds. The [graph rules](../design/strategic-working-memory.md#deterministic-host-computations)
define their ordering and propagation. A badge prompts rechecking and cannot drop
a goal or authorize an action. `fact_id` pins and value-stamped `state_key` pins
use the same transparent equivalence test as delta suppression: a replacement
requires producer `premise:"ok"`, with endpoint flags evaluated separately.
A value stamp matches the complete current eligible reading set one to one by
exact reading/digest or certified replacement with matching digest. The stamp
keeps up to eight sorted reading IDs and SHA-256 digests of compact, sorted-key
UTF-8 JSON over `statement_kind`, `text`, `subject`, `when`, `state_key`, `anchor`,
`scope` and sorted `citation_source_ids`. Missing optional values are null. An existence
pin survives ordinary value changes while a qualifying reading remains. Contested
or unverified support is uncertain; missing, corrected or withdrawn support with
no qualifying reading is stale.

A new `source_id` pin must be earned through a successful ordinary source or
computer result or a verified continuation. Classify carried source pins in
three tiers:

1. Retain every stored pin in the Board.
2. Verify provenance against the current mechanical session or frozen same-lineage
   source index. A previous-session pin also requires a citation by an eligible
   current same/inherited world-bound record. Render fallible provenance with
   `clickable:false` and badge unavailable pins stale.
3. Authorize retrieval via the existing source-ID-only `initial_agenda_refs`
   parameter only for eligible pins whose PNG exists in the frozen index. A
   missing PNG leaves the pin in place with a stale badge.

### Reflection

The closed route and package both require identical configured `reflection`
values at preflight, either null or `{every_decisions,max_requests,timeout_seconds}`.
The integer bounds are 1–1,000 decisions, 1–100 attempts and 1–120 seconds.
The route carries a distinct capability for the reflection lane.

At most one asynchronous fork uses the same authorized model, route and effort,
with no retry, tool execution or game input. The host coalesces triggers in order
`cut_pending`, `decision_interval`, `premise_degraded`. Decisions count completed
logical foreground responses entering the loop. Starting a `cut_pending` request
resets the decision count and clears any queued interval from the preceding
cadence. A skipped cut reflection leaves the count intact. Premise degradation
triggers when a critical or committed ready frontier moves from ok to uncertain
or stale.

The fork sees a recent same-context foreground prefix, an immutable Board
snapshot, and a compact reference index of the adopted knowledge. The index lists
delivered fact IDs, state keys, short fact labels and status markers, and older
fact IDs with a delivered replacement. When there are no delivered facts or the
index exceeds available context capacity, the fork uses the opening briefing.
The fork returns one structured `player-working-state-reflection/1` batch. The
prompt asks for a no-op unless nodes or a material strategic posture or constraint
change. It guides the fork to decompose distinct subgoals with prerequisite edges,
record verified blockers with stop and recheck cues, and attach earned references
to the goals that rely on them, including goals already on the Board. The
prompt gives the exact no-op JSON with the snapshot version substituted for
`base_version`. For example, at version 7 it gives
`{"schema":"player-working-state-reflection/1","base_version":7,"base_revs":[],"ops":[],"situation":null}`.
This returns `unchanged` even if the current situation has advanced. A situation
object uses the snapshot `base_rev` and up to 2,048 UTF-8 bytes of `text`. Echoing
the same text with a matching situation revision and empty `ops` also returns
`unchanged`.

`base_revs` lists exactly the existing nodes in the edit footprint, in numeric ID
order (`b1`, `b2`, …, `b10`). It includes edited or dropped nodes, affected
parents and `after` prerequisite endpoints, and unfinished descendants and
affected dependents of a subtree drop. Omit untouched nodes and temporary IDs.
Use an empty list for no-ops, situation-only edits, and new roots without existing
endpoints. New or replacement references use `ref_input` fields (`kind`, `id` and
`track` for a state key) and only evidence earned by the snapshot. The host
supplies the stored Board reference stamp.

The host requires a provider `stop` completion with one JSON batch, unique JSON
object keys, no tool calls, and at most 32,768 output bytes. It applies the batch
atomically against the actor and knowledge epoch and the exact touched revisions,
including a situation revision only when a situation object is supplied. Valid
disjoint edits can coexist. A discarded sent fork emits a bounded private code
for offline diagnosis under the [telemetry contract](player-host-telemetry.md#telemetry).

The request caps output, including reasoning, at the lesser of 4,096 tokens and
the route's output limit. The broker prices the hold against the shared envelope
and protects the ending reserve. Reflection records its reported charge or an
explicit unknown in host telemetry.
Foreground input and cuts proceed independently. Lifecycle calls, accepted
orderly stop, spend reserve, wrap-up, timeout, Pause and takeover fence reflection
commits immediately. Before `settled`, abort any in-flight attempt and emit its
final cost and reflection outcome. No events follow settlement. See the
[telemetry projection](player-host-telemetry.md#telemetry).

### A newer version during play

A package with `live_knowledge_updates: true` delivers versions the curator
publishes during the admission to the actor that is running. Nothing in this path
waits, and no failure in it stops play: an actor that receives no update plays on
with the version it holds. The [package rules](../operations/campaign-run.md#live-knowledge-updates)
say when a package may set the field.

| Step | Owner | Rule |
| --- | --- | --- |
| Export | [Curator runner](../components/curator.md#delivery-to-a-running-actor) | After a poll in which it confirmed a version, it writes that version as `delivered-knowledge/6` for the package's world, lineage and context to `RUN/curator-runner/delivered/vN.json`, whole (temporary name, sync, rename). It exports a confirmed publication only, never a restore, and only above the last version it exported. |
| Adoption | [Driver](../../tools/campaign_player.py) | A thread of its own looks at `RUN/curator-runner/delivered` every tenth of a second, so no read there delays the driver's deadline checks, settlement or handoff. It takes the highest `vN.json` above the version it holds that is `delivered-knowledge/6`, names version `vN` and has the `repository_id` of the version held (any repository after the empty file). For a running actor it copies the bytes to `actors/NNN/knowledge/vN.json`, writes the update list with one more line to a temporary file, synced, and renames it over `actors/NNN/knowledge-updates.jsonl`; only then does the application serve the version and the driver hold it. A version prepared for an actor that has since stopped is decided again. A version that does not verify or cannot be written is reported on the custodian's stderr and never tried again; the list, the application and the next actor stay on the version held. |
| Reads | Application | `player_knowledge_read` and `player_knowledge_query` answer from the adopted version as `player-knowledge/5` from then on (full records on read with `state_key` and exact-title-first casefolded fallback; compact hits on query with zero-hit fuzzy fallback). Each result names its `version`. |
| Delivery | Host | A refresh beside play, at start, every second and after each player response, reads the whole unread lines of `--knowledge-updates` and their files in an isolated helper (bounded per read so one stalled file never blocks later updates or CLI exit) and stages verified candidates above its own. Building a player request reads no file: it adopts the newest staged candidate that fits within context capacity, if any, so a stalled read never delays a request. |
| Successor | Driver | A successor's `delivered-knowledge.json` is the latest version adopted in the run, taken from memory, or the package's file when none was. Its update list starts empty. |

The append-only JSONL list carries two closed line schemas. A
`knowledge-update-entry/1` line has exactly `schema`, `version` (`vN`), `commit`,
`repository_id`, `file` (`knowledge/vN.json`, relative to the list), `sha256`
of that file and its `coverage` stamp.

The host verifies a knowledge entry before it adopts it: the line is a closed entry; the
version number is above the adopted one; `repository_id` is the adopted version's,
unless that is the empty file; the file's SHA-256 is the entry's; the file is
`delivered-knowledge/6` in its closed form; and its `version`, `commit`,
`repository_id` and `coverage` are the entry's. It tries unread entries newest first
and stages every candidate that verifies, deciding each on its own, so one malformed
or oversized entry never hides an older valid one. When the next request is built,
the host evaluates staged candidates newest first jointly with context-cut planning
(as specified below), adopting the newest candidate that fits within context capacity
and refusing the rest (`context-capacity` for oversized newer ones, `superseded` for
older ones).
An entry that fails, an older one and one passed over
for a newer are each recorded as refused with a reason when the next request is
built (or when the actor ends), and the adopted version stays.

An adopted version is the host's version for every later delivery of that actor.
The host maintains two baselines: `lastAnnouncedKnowledge` (updated on every delivered
mid-segment update or context cut) and `boundaryKnowledge` (`vB`, updated on each
context cut). Between cuts, the host computes a bounded claim-level substantive delta
from `lastAnnouncedKnowledge` to the newer version across five priority buckets
(`corrections`, `state_changes`, `flag_changes`, `added_facts`, and `claim_updates` /
`article_changes`, comparing article body claims even when `lead` is unchanged, while
ignoring tag/link/coverage churn and producer-certified equivalent restatements):

- **Zero empty updates.** When the substantive delta is empty, the host adopts the newer
  version silently, emits `knowledge-delivery` with `outcome: "empty-suppressed"`, and
  appends no user message (preserving the prompt cache prefix).
- **Non-empty mid-segment updates.** The host states the bounded substantive delta in one
  tail message delimited `BEGIN FALLIBLE KNOWLEDGE UPDATE (vN)` and
  `END FALLIBLE KNOWLEDGE UPDATE (vN)` around one JSON line, labelled as fallible data
  granting no authority, with explicit `overflow` (`omitted_count`, `read_ids`) if clipped.
  When the delta overflows its budget, changes matching active Board references
  are considered first across buckets, followed by the usual bucket and row order.
  From an empty store the line carries `index`, budgeted under the same 24,000-character
  tiered cap as an actor-start briefing.

The message costs no extra model request. It is appended at the next request boundary as
its own message (coalescing any earlier unsent mid-segment update). At each request boundary,
update adoption and context cutting are planned jointly (side-effect-free, newest staged
version first): a newer version is admitted only when its final projected candidate request
satisfies both strict hard fit and the existing `context_reserve_tokens` update
capacity-warning threshold, committing version, cut, placements and telemetry atomically;
otherwise it is refused with reason `context-capacity` and the driver's next actor starts
from that version.

### Coverage-gated context cut

A `coverage-update-entry/1` line has exactly `schema`, `session`, `actor_id`,
`operation_id`, `version` and `restored`. The session is 32 lowercase hexadecimal
characters. A publication sets `restored:false` and names an `actor_id` of the form
`actor-<positive decimal ordinal>`, a 32-character lowercase hexadecimal `operation_id`,
and a version `vN` with positive safe integer `N`. A restore sets `restored:true`
and sets the actor, operation and version to null. The refresh stages these lines
from the same list. The request builder applies them between requests. The host
ignores another session's entry and publications for another actor.

The host uses the operation from the highest coverage version at or below its
adopted knowledge version. The latest line for that version supplies its operation.
An undelivered newer version leaves eligible older coverage available. A restore
permanently disables further cuts by the actor and leaves its last cut in effect.
An accepted orderly stop also prevents any further cuts and sends its control
instruction in the surviving request history.

The host arms cut pressure when the post-image-projection token estimate above the
current briefing exceeds `high_mark`, or when image block eviction would omit more images
from the active history than it omitted from the previous request (`image_peak`). Holds
are edge-reported once on entering each `(reason, coverage_frontier)` state while cut
pressure remains armed, and re-evaluated when coverage, eligibility or adopted version
changes. A turn is one assistant message and its contiguous tool results. The coverage
operation must be the last creating operation in its turn for the host to remove that
turn. Earlier complete turns are eligible, and the latest turn always survives. When cut
pressure is armed and eligible covered turns `E >= min_free`, the host evaluates every
prefix `k` from `min_free` through `E` and selects the smallest `k` satisfying `low_mark`
above the fresh briefing, at most `max_context_images - context_image_block` images, and
strict hard fit (`estimatedTokens + maxTokens < contextWindow`). If no `k` meets both
targets, it applies the owner-approved best-effort fallback at `k = E` provided `R_E`
satisfies strict hard fit and strictly reduces total estimated tokens
([decision](../decisions/owner-decisions.md#context-cut-best-effort-fallback-949));
otherwise it holds back with reason `insufficient-cover`. Under sustained curator lag
([decision](../decisions/owner-decisions.md#uncovered-cut-fallback-1037)), if no covered cut
resolves pressure and post-briefing estimated tokens exceed the derived Tier-2 pressure ceiling
`min(max(high_mark, hard_limit - low_mark), ceil(high_mark * 5 / 3))` (where
`hard_limit = contextWindow - maxTokens`), the host applies a bounded deterministic
uncovered-cut fallback over complete turns before the surviving latest turn (still fenced
before any turn containing an unknown `player-transport/2` operation), choosing the smallest
prefix `k >= max(min_free, E + 1)` meeting `low_mark`, image target and strict hard fit, or
the largest fitting reducing prefix as best effort. Independently of `high_mark`
and `min_free` (under the same three guards: cuts enabled, no restore, no accepted
orderly stop), whenever the uncommitted candidate request fails strict hard fit, the host
searches covered turns `k` from `1` through `E` first, and if none suffices searches uncovered
turns `k` from `E + 1` through the cuttable prefix for the smallest strict-fit prefix that
strictly reduces tokens before falling back to a `context-capacity` stop. Uncovered cuts keep
`covered_through_operation_id` strictly at the curator's actual verified coverage frontier
(never advancing `covered_prefix`), preserve the Board, `recent_intents` and all omitted
`source_ids`, and leave curator disk WAL and `host.jsonl` ingestion unchanged. Image block
eviction still applies after each decision.

The cut preserves the system prompt and tools. It replaces the first user
message with the frozen mission prompt and a fresh fallible briefing from the adopted
version. The briefing and the marker's serialized `changes_since` field share the
24,000-character envelope. Within the delta, changes matching active Board
references are considered first across buckets, followed by the usual bucket and row order.
The marker's `changes_since.overflow` carries the exact `omitted_count` and a bounded
list of `read_ids` usable with `player_knowledge_read`.
The following user message is delimited by `BEGIN CONTEXT CUT` and
`END CONTEXT CUT` (its header notes `(some not yet curator-covered)` whenever
`uncovered_turns > 0`). Its JSON line contains `grants_authority:false`, the cumulative
`removed_turns`, `uncovered_turns` (exact non-negative count of omitted turns not yet
covered by `covered_through_operation_id`; `0` on covered cuts and healing back toward `0`
as later curator coverage catches up),
`covered_through_operation_id`, the coverage `knowledge_version`,
`recent_intents` (the last 5 distinct validated public `intent` strings from committed,
non-refused actor tool calls in removed turns, excluding `player_finish`, clipped to 160
characters with the most recent occurrence at the tail),
distinct `source_ids` in their original order across the removed turns (with
contiguous same-prefix numeric runs losslessly compacted as `start..end` and the
dominant shared prefix (`>= 2` matching IDs) factored into `source_id_prefix` when no
verbatim numeric ID would collide with stripped suffixes, leaving other IDs verbatim),
optional `changes_since` (bounded substantive delta since the previous cut boundary `vB`,
omitted when empty), and the bounded Board projection after cut aging and pruning.
The marker directs the player to `player_source` for those frames. Both
messages stay byte-identical within the segment until the next cut. Earlier mid-segment knowledge update notices
before the cut boundary are dropped when represented by the replacement briefing or
`changes_since`, and any unrepresented notice survives at most one cut before being
retired on the following cut; `tail-notice` messages before the cut boundary
and all `context-capacity` notice lines and step tracking reset on a cut (while
`orderly_stop` notices at or after the
cut boundary stay intact), the token estimate disregards pre-cut provider usage, and
capacity warnings are re-evaluated against the new request.
[Cut telemetry](player-host-telemetry.md#context-cut) records the decision.

```mermaid
flowchart TB
  accTitle: What the player host does on each request
  accDescr: Between requests, the host projects knowledge updates and context cuts before applying image and context bounds. The broker admits the model call against shared spend. A foreground reserve refusal waits for orderly stop. Pause, uncertain input and the driver's deadlines are independent of this loop.
  R["Request boundary<br/>Apply coverage and restore lines<br/>Plan staged updates newest-first jointly with cuts"] --> Q{"Cuts enabled, no restore seen,<br/>and no orderly stop accepted?"}
  Q -->|"No"| V
  Q -->|"Yes"| T{"Cut trigger armed, or<br/>uncut request fails hard fit?"}
  T -->|"No"| V
  T -->|"Yes"| L{"Covered prefix meets target,<br/>best-effort k = E, or<br/>covered strict-fit rescue?"}
  L -->|"Yes"| K["Cut applied (target, best_effort, or rescue)<br/>Fresh briefing, cut marker, surviving turns"]
  L -->|"No"| U{"Above Tier-2 ceiling or hard-fit<br/>and an uncovered prefix qualifies?"}
  U -->|"Yes"| K
  U -->|"No (when armed)"| H["Held back (edge-reported)<br/>History unchanged, reason recorded"]
  H --> V
  K --> V["Image-block eviction &amp; tail notices<br/>(context-capacity)"]
  V --> P{"Projected estimate leaves room<br/>for the reply?"}
  P -->|"No"| X["Host stops<br/>No further model call"]
  P -->|"Yes"| D{"Broker admits the hold?"}
  D -->|"Other refusal"| X
  D -->|"Foreground reserve reached"| S{"orderly_stop<br/>received within 2 s?"}
  S -->|"Yes: project orderly stop"| R
  S -->|"No: spend-reserve-reached"| X
  D -->|"Yes"| M["Model call"]
  M -->|"Completed reply"| C["Sequential tool calls"]
  C -->|"Otherwise"| Y["Next request boundary"]
  C -->|"Sealed player_handoff"| E["Host settles<br/>No save or success certificate"]
  C -->|"Accepted player_finish"| E
  I["User Pause or uncertain input"] -.->|"Custodian fences input"| C
  W["Driver deadline or signal"] -.->|"Ends the host without a model reply"| X
```

This diagram answers “What happens inside the player host on each request, when is a
context cut applied or held back, and what stops the actor?” Boxes are steps of one
host process, diamonds are its decisions and solid arrows give their order. Dashed
arrows are stops that act from outside the loop at any point. A refused image group
and other host faults also stop the actor; the sections above and
[settlement](#settlement-and-handoff) own the exact rules.

### Request stability and tail notices

A provider's prompt cache helps only when each request extends the previous one
byte for byte. The host therefore keeps these rules, which the offline
request-serialization tests prove for consecutive requests, a retried request, a
handoff successor and a new admission's first actor, with no provider call:

- **Prefix.** A request's messages begin with all of the previous request's messages,
  its notices included, because the provider's cache reuses a request only when a later
  one extends it
  ([context stability and prompt-cache findings (#489)](../acceptance/2026-11-08-context-stability-489.md#follow-up-the-cause-found)).
  A coverage-gated cut starts a new message prefix. Image eviction can also
  rewrite history when a whole block of the oldest pixels first becomes
  omission markers; a cut for images is considered only at that request, so an
  applied cut replaces the eviction rather than following it. Both projections preserve the system prompt, tool table,
  limits and routing.
- **System prompt and tool table.** The system prompt is the frozen context plus the
  MCP server instructions, and holds no per-actor identity. Every actor of a package
  gets the same system prompt and the same tool table, so they are byte-identical
  across actors. An actor's own session and
  actor IDs (audit data granting no authority) are in the first user message.
- **Verified Resume closure.** After [locked launch verification](../operations/campaign-run.md#clean-stop-resume),
  the driver adds one note to the new admission's first actor prompt before
  hashing the actor inputs. The note distinguishes independently verified
  native exit zero without a forced signal from explicit operator attestation
  of save-to-title persistence. Both modes report the verified userdir
  fingerprint match. The note scopes predecessor-only shutdown tasks and
  unknown quit-delivery blockers on the carried Strategic Board to the closed
  admission. It forbids replay of prior input and directs the actor to observe
  the current screen, reassess actionable survival goals, and update the Board
  through its ordinary lifecycle. The package prompt stays byte-identical and
  the Board carries over byte for byte. Later actors in the same admission
  receive their own handoff context and Board. Current-session delivery and
  stop rules apply throughout the admission.
- **Session affinity.** The host gives its provider serializer one session identifier
  per mechanical session, a digest of the session ID that every actor of the session
  shares, recorded as `session_affinity_id` in `host-start`. For a route whose provider takes a
  session-affinity header (the adapter reference names it) the serializer sends it on
  every request, retries included; a request that would go out without it fails
  closed (`session-affinity-missing`) before any charge. It is not a credential. A
  serializer may also derive a provider prompt-cache key from it on routes that take
  one (the adapter reference names them).
- **Omission markers** carry the omitted frame's `source_id` (when its tool result
  has one) and name `player_source` as the way to read it again.
- **Notices** go at the end of the request in which they are first sent, and then stay
  in the retained history there unchanged. A retry resends the same body below the notice step,
  so it adds no notice. Each notice kind (`context-capacity`)
  is emitted only when remaining room crosses fixed halving steps (`100%`, `50%`, `25%`,
  `12.5%`) of its warning threshold, combining simultaneous crossings into one user
  message and emitting no further notice below `12.5%`. The first context
  notice explains how to wrap up. Later step crossings state the remaining figures.
  The context threshold is `context_reserve_tokens` before the hard
  stop, and a cut resets the context step tracker and re-evaluates against the post-cut
  projection. `orderly_stop` carries admission-ending
  guidance. A lifecycle tail adds the latest
  Board version and editable revisions with the same edit guidance as the handoff
  and finish tool descriptions, and fences reflection before exposure.
  The accepted control carries its ID and one finish obligation, defined once in the host:
  follow the frozen assignment's ending actions when authority and time permit, then finish
  with `player_finish` (`external_stop_complete`, echoing `control_id`). Ordinary tools remain
  available unless another active gate bars them, such as an uncertain input; a refusal for
  an uncertain input takes precedence over the stop refusal. The control never certifies
  persistence or native exit.

## External control

Stdin carries newline-delimited closed `player-control/1` objects containing
`schema,id,session,actor_id,type`. Type is `orderly_stop`. IDs are 32 lowercase
hexadecimal characters. Each line is bounded to 4,096 UTF-8 bytes before a newline.
The pipe is separate from MCP's stdin. Identical duplicates are idempotent.
Conflicts, malformed/oversized control, wrong identity/version or unexpected EOF
fail and close owned MCP safely. The driver retains command intent before writing.

The host acknowledges valid control in operator telemetry and queues a fixed
labelled finish-up-and-stop message through its model loop. It includes command identity but
no experiment countdown, game target or tactic. Unsent calls
from a pre-control assistant turn (several of a batch may be refused) are explicitly withheld; dispatched input is
not canceled/replayed merely to deliver text. New handoff is refused before
sealing once stop is pending.

The driver retains pending stop for the whole admission. If an in-flight handoff
already seals, it may deliver the same command to a verified successor before
ordinary action under original resources, or record incomplete ending. The required
`--pending-control-id` is `none` for an actor without inherited control, otherwise
the pending 32-character hexadecimal command ID. In the latter case the host waits for that matching
control before MCP connection or provider fetch; a wrong ID or unexpected EOF
fails. Neither sealing nor exit erases the admission's stop request.

The first cause publishes a durable `finish-up-request/1` sidecar. The driver
delivers its ID as the orderly-stop control and bounds the work by the request's
observation time plus the frozen `finish_up.grace_seconds`, reduced to any earlier
hard deadline in the request. The broker publishes the request when foreground
spend reaches the protected envelope reserve, which only the finishing foreground
lane can draw. The native identity preflight reserves a separate Pause identity.
Hard limits, Pause and delivery uncertainty remain independent.
[Finish-up triggers](../operations/campaign-run.md#ending-reserve-and-external-stop)

Orderly finish-up is optional game work under finite authority. Immediate Pause
fences automation without awaiting a reply or saving. Stopping input does not
promise a paused game, persisted progress or application exit. The finite test
custodian closes its owned processes under its frozen policy; a user-owned game
need not close merely because a product player stops.

## Settlement and handoff

The host reserves `player_finish` beside the frozen MCP table and rejects an MCP
tool with that name. The closed arguments require `disposition`, `report`,
`source_ids`, `control_id`, `intent`, `summary` and `board`. They allow optional `cites` under the
[common player tool rules](player-ports.md#player-knowledge-and-executable-proposals).
The report is at most 8,192 characters. `source_ids` contains up to 16 unique
references of 1 to 128 characters each. Disposition is `task_complete`,
`cannot_continue` or `external_stop_complete`. The external disposition sets
`control_id` to the directly received command's ID. Other dispositions require
null. The report and references remain fallible claims.

The host validates and atomically persists the actor-final Board before accepting
finish, and refuses while a handoff is unresolved. Only direct validated tool
execution accepts this signal. Remembered text,
nested results and arbitrary tool JSON cannot impersonate it. No later tool or
provider request dispatches after acceptance. Ordinary terminal assistant text
remains narration and does not by itself end the player's task.

Successful settlement reasons are the three finish dispositions or `handoff`.
Failures have `ok:false` and a bounded reason. Finish settlement retains its
control identity; `accepted_control_id` separately records any latched command.
Player claims, host settlement, stopped automation, game persistence, normal
native exit and owned absence remain separate facts.

**Lifecycle transaction.** The host wraps the discovered MCP `player_handoff`
schema as `{summary,board,intent,?cites}`. Both lifecycle tools use `summary`
(up to 2,048 UTF-8 bytes, blank allowed) as the Board situation. The separate
finish `report` stays operator-facing. `board` either confirms a displayed
`base_version` or submits an atomic edit with `base_version`, `base_revs` and
1–24 operations (`add`, `update`, `complete`, `drop`, `reparent`, `re-band`).
Edit batches fit 32,768 serialized bytes. New nodes use batch-local temporary
IDs to refer to prior adds within that batch.
The same edit grammar applies to reflection, which can also update situation.
Revisions cover exactly the existing read/write footprint, including affected
parents and prerequisite endpoints and all unfinished descendants and affected
dependents of a subtree drop. The host owns allocated IDs, ages and stamps.

The host validates lifecycle edits against the snapshot shown to the player.
Lifecycle wins on overlapping node, edge and situation footprints. Preserve
valid disjoint reflection work where caps allow, reconcile cuts by stable IDs
and retained edges, and reject stale lifecycle or custody changes. Allocate
from the current ID high-water mark. A race with an unseen reflection alone
cannot refuse an otherwise legal handoff.

The host fences reflection and persists a pending Board before forwarding only
`{summary,intent,?cites}` to MCP. It commits on the exact matching successful seal
from the direct result or existing `computer_result` collection. A definite
refusal discards the pending Board. Uncertain transport keeps it bound to the
original operation for collection. The mechanical `player-handoff-context/2`
remains a custody and audit record. The driver verifies its original context
hash and summary, actor and seal identities, quiescence and actor-final Board
digest, and persists the actor receipt before succession. See [campaign close](../operations/campaign-run.md#start-and-close).

## Isolation

No coding-agent application prompt, shell/file tools, personal settings, ambient
resource discovery, replay, reconnect, restore, compaction or model fallback is
loaded. The host receives a scoped loopback capability and the broker holds the
raw provider key. MCP receives only locale and executable lookup. Game input
stays within sequential actor tools.

## Conformance

The contract suite uses scripted local provider/MCP fixtures, the real driver's
accounting reader, cancellation/EOF/identity cases, direct finish origin,
pending-call suppression, observed-attempt accounting, the dollar limit and actual
child closure.
Production HTTP/MCP composition retains a controlled synthetic actor binding.
These tests establish interfaces, not model quality, actual saving, useful
cadence, unattended reliability or cross-game support. Real play remains a
separately frozen lane.
