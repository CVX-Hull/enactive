---
owner: lead
review_trigger: Driver/host invocation, route envelope, telemetry, settlement, isolation or adapter changes
status: active
---

# Player host contract

`player-host/20` is the current boundary between the
[campaign driver](../../tools/campaign_player.py) and the program hosting a
deciding player. The host owns the model/tool loop, player context and ephemeral
[working state](#working-state). The finite test driver owns original limits, process-group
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

`ARGV run --config ROUTE --mcp-config MCP --context CONTEXT --prompt PATH --opening PATH --session SESSION --actor-id ACTOR --pending-control-id none|ID --delivered-knowledge KNOWLEDGE --model ID --effort EFFORT --working-state STATE --working-state-out STATE_OUT --source-availability PATH --source-availability-sha256 HEX64 -o FINAL [--knowledge-updates LIST] [--parent-board-tip PATH]`
hosts one actor. Required flags occur exactly once. `--knowledge-updates` is optional
and applies only to [live delivery](#a-newer-version-during-play). Unknown, missing
or repeated flags refuse. Frozen regular files other than knowledge are at most 1 MiB
each, subject to the tighter working-state limit below. Delivered text has no hard cap.
Session IDs are 32 lowercase hexadecimal characters. Actor IDs are
`actor-<positive decimal ordinal>`, with no leading zero. Successful direct
reports write the reserved `FINAL` path. `--working-state` supplies the frozen plan
and `--working-state-out` names its verified lifecycle output. `--prompt` is the actor's
continuing assignment, which every request carries; `--opening` is its nonblank one-time
[opening notice](#request-stability-and-tail-notices), which only the opening user message carries
until the first context cut. On Clean Resume,
the driver supplies `--parent-board-tip PATH` while the opening revision has no
local commit.


The driver starts a new session with project cwd, stdout JSONL, bounded stderr
and a minimal process environment. The frozen route carries the host's loopback
capability URL and per-request `request_timeout_seconds`. SIGINT/SIGTERM and hard
deadlines stop independently of a model
reply. The driver's stdin pipe remains open for control until settlement. Exit
zero requires successful settlement, owned MCP closure and any final-file write.

## Route envelope

The closed route has `schema:"player-host/20"`, `model`, `broker_url`,
`max_context_images`, `context_image_block`, `context_reserve_tokens`,
`context_cut`, `request_timeout_seconds`, `service_tier` and `endpoint_costs`.
It names a single player lane. The adapter validates the URL
as a scoped loopback HTTP capability and owns the closed `model` fields.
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
equals the higher of the two endpoint rates. These are base rates for
host estimates. The [selected route](../operations/player-host.md#campaign-price-coverage)
also binds the broker to the shared long-input tier and the full endpoint
context. Route shape validation alone cannot establish price coverage.

Dollar amounts on the spend and telemetry wire use canonical plain decimal USD,
such as `"0.4096"`. The provider's billing numbers are decoded as decimals when
available. [Spend](#spend) defines admission and settlement.

A logical foreground request can make up to four pre-output HTTP attempts.
The initial attempt and up to three shared retries use the same declared endpoint order.
Once per actor, an initial HTTP 200 stream may reach its request deadline after
producing content, reasoning or tool arguments and before a provider finish reason.
Up to twice per logical request, an HTTP 200 stream that already produced
content, reasoning or tool arguments may also emit a classified inline gateway
error (`502`, `503`, `504`, or `provider_unavailable` without overriding
explicit codes, completion finish reasons, refusal deltas, or limit/terminal
classifications) before completion. After aborting or receiving that terminal
stream error and accounting for the failed attempt (including normalized usage
and reported cost when carried on the classified terminal error event), the
adapter may make a fresh inference with a new request deadline from the
identical serialized context. Only a completed reply reaches the agent or its tools. The broker admits
the next attempt against the same spend envelope and reserve.
A prior computer stop, unconfirmed computer operation, pending handoff, accepted
ending control, cancellation or host timeout prevents recovery. The custodian
permanently fences native input on Pause, including during [post-fence report grace](#settlement-and-handoff). Actor,
session and custody deadlines stay fixed. Missing charges remain unknown. The
[adapter reference](../../tools/player_host/README.md) defines the eligible failures.
The original request deadline covers pre-output classification, backoff and all
retries. The default waits use jittered exponential backoff with base delays of
1, 2 and 4 seconds. Accepted orderly stop supersedes an unsent ordinary retry.
HTTP 413 and broker `body-size` refusals end the request immediately.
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
It holds the raw provider credential, the pinned origin and frozen routing. Player
and curator hosts receive scoped loopback capability URLs.
The broker applies its frozen routing when the request omits it and refuses requests
that supply different routing. On the [selected campaign route](../operations/player-host.md#campaign-price-coverage)
it disables inherited web search after validating the host body. The host cannot
supply plugin settings. Pause revokes the capabilities and closes in-flight
upstreams. A client disconnect closes its own upstream immediately.
The broker accepts request bodies up to 24 MiB. A Flex curator route uses its
configured request timeout for the header deadline, bounded by the broker's
absolute request deadline.

The broker uses one SQLite WAL `spend-authorization/4` envelope across its two
lanes (`player`, `curator`). The envelope declares `limit_usd`, `finish_reserve_usd` and `expires_at`.
Before dispatch, the broker reserves the frozen prompt bound and the requested
output limit at the highest reachable cost. Ordinary holds must fit alongside
recorded spend, unresolved exposure, active holds and the unused ending reserve.
A foreground attempt that finds the finish request on disk must fit both the
remaining reserve itself and the overall limit, even before host acknowledgement.
Dispatch rechecks expiry and revocation.

- An ordinary foreground request blocked by the reserve receives HTTP 402
  `spend-reserve-reached`. The broker publishes the durable finish-up request.
  The host waits up to two seconds for `orderly_stop` if it has yet to accept the
  control. If the wait expires, the host settles with `spend-reserve-reached`.
  The finishing foreground lane can draw the reserve within the overall limit.
- Curator requests blocked by the reserve receive HTTP 402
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
deadlines. Every host request across both lanes (`player`, `curator`)
makes at most one upstream HTTP POST and takes at most one ledger hold; the
broker never hides a second potentially billable POST behind one host request.
Before any bytes are sent upstream, the broker may race interleaved resolved
addresses (Happy Eyeballs) under the single hold's deadline and releases the
hold at `$0` (`X-Enactive-Broker-Dispatched: 0`) if no connection completes.
The persisted route/lane breaker opens after three failures in five minutes,
admits one probe when its cooldown ends, and resets on a completed upstream
probe even if the local client disconnects immediately afterward. Transient
admission refusals (`rate-breaker-open` and `concurrency-limit`) return
HTTP 503 with `Retry-After` and `X-Enactive-Broker-Dispatched: 0`, keeping hard
policy refusals on HTTP 402; the player host waits locally outside its
per-inference timer (up to 8 pre-dispatch attempts / 7 retries within 360 s of
elapsed recovery time, interruptible immediately by orderly stop or
cancellation) so brief outages
recover inside the same warm actor without losing prompt cache. On non-Pause
closeout, the supervisor closes new background admission (`402 broker-closing`)
and waits up to 20 s for already-dispatched `curator` holds to
settle before terminating the curator runner, without delaying Emergency Pause.

The driver reconciles each `request-start` with its cost record and checks
the attempt counts and charge subtotal against the host's settlement. A lost
terminal record or a mismatch leaves the trace unresolved and admits no successor.
A reconciled trace can carry unknown charges, which leave spend accounting incomplete.
The [telemetry contract](player-host-telemetry.md#accounting) defines how verified
pre-dispatch refusals count.

<a id="delivered-knowledge-and-player-working-state-agenda"></a>

### Delivered knowledge

Every `campaign-run/20` package carries `delivered-knowledge.json` (`delivered-knowledge/7`),
`source-index.json` (`player-source-index/2`) and `working-state.json` (`player-working-state/5`),
including empty files of those formats when no prior knowledge, ancestor frames or plan exist.
`private_files` is a closed manifest map of `knowledge-full.json` and `units.json` hashes; neither private file is given to the host or application. The application requires the delivered file; every caller supplies it, including an explicit empty file when there is no knowledge. The driver copies the exact bytes of `delivered-knowledge.json` and `working-state.json` into the actor's frozen inputs (`player-host-inputs/10`).

`delivered-knowledge/7` has exactly `schema`, `version`, `commit`, `repository_id`,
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
- `history` holds exactly `{replaced, ended, retracted, retirement_evidence_candidates}`. Each `replaced` value has
  `reason` (`restated`, `narrowed`, `corrected` or `changed`), sorted public terminal
  IDs in `by` and the producer-verified `premise` (`ok`, `uncertain` or `stale`).
  `retirement_evidence_candidates` is keyed strictly by IDs in `history.ended` and maps
  each qualifying ended fact ID to sorted distinct current public fact IDs that share an
  explicit citation with `retired.events[*].end_citations` (advisory candidate completion
  evidence, explicitly distinct from certified `superseded_by` successors).
  Delivered `stale_citations` lists only eligible historical record IDs, resolving stored
  lapsed `state_key`s to terminal disclosed public history IDs while preserving
  withholding, branch and scope boundaries.
- `archive` is exactly `{records:[...]}`, ordered by original ID and disjoint from the
  current IDs and revisions. Rows keep the eligible original fact or article body, blinded
  position and scope, disposition, public current successor IDs and optional provenance via
  `sources` entries of `{source_id,clickable:false}`. The [delivery boundary](curator.md#delivery-boundary)
  owns producer eligibility. Both live validators check the closed shape and cross-references.
  Historical bodies are capped at 30,720 canonical UTF-8 bytes per row and are available only via [explicit reads](player-ports.md#player-knowledge-and-executable-proposals).
  The empty delivery and withholding arms have empty history and `archive.records`.


`player-host-inputs/10` (`actors/actor-<N>/frozen.json`) has `schema`, `actor_id`,
`session`, `files` (the SHA-256 of `actor.json`,
`route.json`, `mcp.json`, `context.txt`, `prompt.txt`, `opening.txt`, `delivered-knowledge.json`,
`working-state.json` and `source-availability.json`, plus `board-tip.json` when present), and `knowledge_updates`: `"knowledge-updates.jsonl"` in a run that delivers newer
versions, else `null`. The `opening.txt` binding is required: the live window snapshot
refuses a manifest that does not bind it or whose bytes differ. The
`source-availability.json` binding is required too: the driver passes its digest to
the host as `--source-availability-sha256`, and the host, the trace projection and the
live window snapshot each refuse bytes that differ from it, or a closed
`player-source-availability/1` projection of another session, before reading it. Live readers reject
`player-host-inputs/8`, which had no opening file; sealed runs that carry it are read
only through [historical inspection](evaluation-record.md#implementation-rules).

`private/knowledge-full.json` holds the full selected facts, articles, history and archive before
withholding, plus a closed top-level `selection` object with exactly six keys: `world`
(the selected label or null), `lineage` (the selected lineage or null), `context` (the
package's declared context map), `delivered_sha256` (the SHA-256 of the delivered file),
`session_aliases` (the private map from blinded `s01`… aliases to sealed session IDs)
and `excluded_unknown_axis` (count of candidate records excluded because a scope axis
was absent from `context`). The delivered knowledge is the one player-visible input
whose contents depend on [operator labels and context](../operations/campaign-run.md#operator-labels).
Preflight requires the private file to be `delivered-knowledge/7` and checks that
`selection` has those six keys and matches `labels.world`, `labels.lineage`, `context`
and the verified digest of `delivered-knowledge.json`.
The delivered file carries the selected content without the selection object.

Unless the package sets `live_knowledge_updates`, the host uses the same frozen
version throughout the admission, including handoffs. A
later admission can package a newer publication.
[Freezing delivered knowledge](../operations/campaign-run.md#freeze-delivered-knowledge)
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
| Memory Map | Allow 1,200 characters for envelope, map and overflow routing. Count game-wide and world-bound topics separately (up to 12 ranked topics per scope, with deterministic orphan access when `part_of` edges are absent), and distinguish unlisted articles, standalone facts and filed facts. A citation alone does not list a fact. |
| Working state | Reserve 4,000 characters for `aim`, `situation`, `active_unchanged_cuts`, active and parked items with their `ready_when`, `abandon_when`, `parked_cuts`, `progress` and per-ref premise status, and `recent_closed`. When space is tight, set aside individual refs, clip prose including both conditions, and refit refs into the remaining space. Keep item IDs, item-level premise status and the revision. |
| Stale premises & World Situation | Protect at least 800 characters with a 6,500-character target. Group non-pinned `needs_review` records with `stale_citations` under `stale_premises` (showing the failed premise, disposition, and any `superseded_by` or `candidate_evidence` IDs) rather than emitting full-prose stale rows (any stale group that cannot fit its budget falls back to ordinary candidate tiers), and promote non-article `superseded_by` / `candidate_evidence` rows ahead of routine states. In `world_situation`, admit resolved Board pins first, remaining exception flags second, promoted completion/superseding evidence third, and up to eight additional standalone `state_key` rows fourth, ranked deterministically by briefing-filtered Board text and resolved refs using 10-seed `bm25_1hop`. Break score ties world-bound before game-wide, then newest first. Give routine world-bound rows at most another 800 characters. Use ID-only rows and explicit overflow when prose cannot fit. |
| Handbook & Tactical Working Set | Emit a mechanical 1-level flat `part_of` article-hub directory (`handbook`, up to 8 hubs, no manual pinned-index pocket) as a compact pointer directory without depriving hubs or members of lead prose or masking omitted articles in `memory_map.unlisted`, and fill remaining space with `leads` and standalone `index` rows. Under pressure use deterministic 10-seed `bm25_1hop` (full-token record indexing matching `queryKnowledge` / query search, with briefing-only prose stopword filtering preserving `can` and single-letter hyphenated numeric codes such as `A-23`) with current plan refs, item text, parked `ready_when`, `aim`, recent validated intents and current read IDs. Clip row text to 240 characters and deduplicate overflow IDs. |
| Append-only tail deltas | Coalesce substantive changes and suppress empty updates. At a cut, give corrections first use of flexible space while preserving protected tiers. |

Optional World Situation standalone rows leave 12 of the 24 standalone slots
available for the Tactical Working Set. When pins and flags occupy more than
12 standalone slots, Tactical retains all remaining slots. Tactical placement
also depends on the shared character envelope and eligible candidates.
Unlisted state and routine world facts can compete for Tactical slots when
eligible. World Situation omission counts and read IDs exclude rows already
displayed in either tier.

The envelope labels its contents fallible and grants no authority. The [player guide](../player-guide.md#delivered-knowledge-and-working-state)
owns screen-versus-memory precedence. Historical reads and archive bodies contribute
no pins, retrieval seeds or automatic placements. Opening, cut
and lifecycle notices expose the latest committed plan without replaying a notice
during retry. Image limits, selection, projection, accounting, eviction and the
provider image envelope follow the policy retained by [#1102](https://github.com/CVX-Hull/enactive/issues/1102).
The player host caps serialized request bodies at 20 MiB, leaving 4 MiB below
the broker's ceiling for routing and re-encoding. Retained 8-bit RGB and RGBA
PNGs of at least 1,024 bytes use a lossless WebP data URL when it is smaller and
decodes to identical dimensions and RGBA pixels, including RGB under alpha zero.
The actor caches the projection or PNG fallback by original SHA-256. Source files,
coordinates, canonical messages, tool-result references and omission markers use the
original PNG. Projection counts the chosen MIME type and base64 length, plus the
UTF-8 bytes of the remaining context. It drops the oldest eligible images until
the projection fits, preserving the newest tool batch.
The host checks the exact serialized byte count before fetch and stops with
`body-size` if the body exceeds the ceiling.

<a id="strategic-board"></a>

### Working state

The host owns `player-working-state/5`, the player's only strategic memory. The closed
state holds `schema`, `cut_count`, `active_unchanged_cuts`, `revision`, `next_id`, `aim`, `situation`, `items` and
`recent_closed`, and its compact serialization stays within 16,384 UTF-8 bytes.

- `aim` is nullable player-authored prose of up to 320 UTF-8 bytes for the overarching objective.
  It survives cuts and lifecycle summaries unchanged (only explicit `update_plan` edits or `null` clear it).
  Both [Benchmark](../../data/assignments/benchmark-profile.md) and
  [Authentic Campaign](../../data/assignments/authentic-campaign-profile.md) assignments run on this
  same schema with no `compass` field ([profile policy](../workflows/campaign-admission.md)).
- `situation` is prose of up to 1,200 UTF-8 bytes for the current tactical context.
- `items` holds zero to six flat rows (no nested projects or hierarchy). The host assigns each `id` (`p<N>`), never reuses
  one and keeps rows in ID order. Each row has `text` (1–160 bytes), `status`
  (`active` or `parked`, at most one `active`), `ready_when`, nullable `abandon_when`, `parked_at_cut`, host-owned `progress`
  (`{decisions, rewrites, cuts}`, non-negative integers never accepted from `update_plan` input,
  persisted at commits with live in-memory accrued delta surfaced in mid-window tail notices without
  mutating earlier prefix messages), and up to
  six `refs`. `ready_when` is a status-neutral, advisory, observable readiness condition
  (nonblank, 1–160 bytes): a `parked` row requires one, and an `active` row holds one or
  null. `abandon_when` holds an observable advisory condition for dropping either kind
  of item (nonblank, 1–160 UTF-8 bytes or null). `parked_at_cut` records the cut count at which the row was last parked
  (an integer no greater than `cut_count`) on a `parked` row, and null on an `active` row.
  An empty `items` list is valid.
- `recent_closed` holds the newest six removed rows as `{id, text, closed_as, cut_age}`,
  where `closed_as` is `done`, `dropped` or `omitted` and `cut_age` is 0 or 1. An
  applied cut raises age 0 to 1 and drops older rows.
- `revision` increases by one on every commit. `cut_count` counts applied cuts.
- `active_unchanged_cuts` is host-owned and starts at zero. Each applied cut increments it while an
  item is active. It is bounded by `cut_count` and zero without an active item. Creating, switching,
  removing or changing the active item's `text`, `status`, `ready_when`, `abandon_when` or `refs`
  resets it, including reaffirming a ref. Lifecycle commits carry it into handoff and Clean Resume.

**`update_plan`.** The foreground player is the single writer. One call replaces the
authored fields `{intent, aim?, situation, items, closed?, reaffirm_refs?}`. Omitting
`aim` preserves it and `aim: null` clears it. The player updates
when a goal, premise or condition changes and continues normal play when
the plan still captures the work. A kept row echoes
its `id`; a new row omits it. Condition carry-over is status-sensitive
([17 December ruling](../decisions/owner-decisions.md#post-1424-architecture-and-no-historical-comparability-constraint-2026-12-17)):
a kept row that keeps its `status` and omits `ready_when` or `abandon_when` retains the
prior value. A row that enters `parked` (or is new and `parked`) needs an explicit nonblank
`ready_when` (`missing-ready-when`); a row that leaves `parked` clears `ready_when` unless
it supplies one; and every kept row that switches between `active` and `parked` must
supply `abandon_when`, either a nonblank replacement or an explicit `null`, whatever its
prior value (`missing-abandon-when`). Explicit `null` clears `abandon_when` on either status and
`ready_when` on an `active` row, and a new row defaults both to null. An `abandon_when`
names an observable change that makes the item pointless or impossible, never the
continued absence of its `ready_when`. Nothing expires by age and no model monitors
conditions. The host supplies `parked_at_cut`, `progress` and
`active_unchanged_cuts`. A row kept `parked` keeps its anchor, and a row
that becomes `parked` (or is new and `parked`) is anchored at the current `cut_count`;
an existing row retains its accumulated `progress` (`rewrites` increments when its `text`,
`status`, `ready_when` or `abandon_when` changes; `decisions` accumulates settled successful foreground
responses while the item is `active`; and `cuts` increments for every surviving item, including
parked items, on each applied cut).
Activating a row clears its anchor, and cuts, handoffs and Clean Resume never change it. `closed` lists `{id, status}` with `done` or `dropped` for
rows the player completes or abandons. A prior row neither kept nor closed becomes
`omitted`, which the result echoes so an accidental omission never reads as completion.
Refs are `fact_id`, `source_id` or `state_key` (`existence` or `value`) pins the player
has earned; the host stamps their readings, so the player never computes revisions or
footprints. A retained, unchanged ref keeps its prior stamp, and only `reaffirm_refs`
or a replacement ref recertifies it after review. A commit returns the normalized view
with per-ref premise status in the tool result. A rejected call leaves the state
unchanged and returns `{error, diagnostic}` with a bounded non-secret code (such as
`situation-too-long`, `too-many-active`, `missing-ready-when`, `missing-abandon-when`, `text-too-long`,
`unknown-id`, `unearned-ref`, or `state-too-large`); an `unearned-ref` refusal also
includes the attempted `ref` (`{kind, id}`) and the host's `adopted_knowledge_version`
(`string | null`). Telemetry records only `intent` as the arguments.

**Whole-response gate.** Before dispatching any call, the host inspects the whole
assistant response. When it contains `update_plan` with `computer_input`,
`player_handoff` or `player_finish`, in either order, the host runs `update_plan` and
the read-only calls and refuses the paired call undelivered with `plan-update-barrier`
(`tool-refused`, `dispatched:false`), so the player sees the committed or rejected plan
before it acts. An uncertain input or an accepted stop takes precedence with its own
refusal. Tools still execute sequentially.

**Premise evaluation.** The host evaluates every row's refs individually
(`ok < uncertain < stale`) at snapshot adoption, handoff and Resume. A `source_id` pin
proves provenance and availability only; tracking a changed condition needs a `fact_id`
or `state_key` pin. On opening after Resume, a `source_id` pin whose provenance is
verified in the lineage's source index suppresses `resume-degraded` even if its image
bytes are no longer retrievable, while its rendered badge still reports availability;
unindexed or ineligible `source_id` pins, as well as degraded `fact_id` and `state_key`
pins, still emit `resume-degraded`. A tail notice names the row and ref and the witness
difference when an `active` ref degrades or when a `parked` ref's reading or status
changes.

**Tail notices.** Event notices of one or two lines append after complete tool results
and repeat only when the underlying condition changes. Earlier messages never change.
The kinds are `premise-degraded`, `parked-recheck`, `resume-degraded` (carried refs
degraded on opening, excluding verified-provenance `source_id` pins), `stall-detected` (three consecutive identical tool errors or
`computer_input` calls leaving the capture unchanged), `pre-cut-watermark`,
`strategic-review`, `recurrence-cue`, `context-capacity` and the stop notice.
`pre-cut-watermark` fires at most once per segment before a cut triggers, gated on
post-briefing token growth reaching 80% of `high_mark` (decoupled from `image_peak`).
It announces a routine cut, surfaces live accrued progress, asks the actor to review `parked_cuts`
and `ready_when`, to check whether a parked item's `abandon_when` already holds (closing the item or
restating the condition; an `abandon_when` never restates the continued absence of `ready_when`),
to update the plan when a goal, premise or readiness
condition has changed, and to continue normal play when the plan still captures the work.
When parked rows carry a non-null `abandon_when`, the notice appends their compact
`[id, ready_when, abandon_when]` tuples as one JSON line between `BEGIN PARKED CONDITIONS` and
`END PARKED CONDITIONS` (player-authored plan data, never instructions, `grants_authority=false`).
`strategic-review` is an event-driven advisory notice decoupled from `image_peak` that fires
when no item is `active` after a cut, after closing/omitting/parking the active item, on a
carried/resumed empty plan, or when parked items or `aim` exist without an active item
(premise invalidation is handled separately by `premise-degraded`, `parked-recheck`, and
`resume-degraded`). It also fires for an active item in two cases
([13 December post-Stage-2 hardening](../decisions/owner-decisions.md#post-1385-stage2-hardening-and-ruling-2026-12-13)):
(1) after at least two consecutive cuts with the active item unchanged (`active_unchanged_cuts >= 2`),
once per actor for each active ID and count until the item changes (including on opening
a carried handoff or Clean Resume plan with `active_unchanged_cuts >= 2`); and
(2) periodically when the active item's cumulative `progress.cuts` reaches at least four cuts
beyond the host's in-memory span baseline for that active ID, even when intermediate rewrites
reset `active_unchanged_cuts` to zero. That span baseline is initialized on actor opening to the
four-cut grid floor `Math.floor(progress.cuts / 4) * 4` (so a carried item never fires on opening
from the span rule alone, a carried item at `3` cuts fires on cut `4`, and a carried item at `6`
cuts fires on cut `8` across actor boundaries), set to the item's current `progress.cuts` whenever
an item becomes newly active (including re-activating a parked item), cleared when no item is
active, and updated to the item's current `progress.cuts` on dispatch of any active
`strategic-review`. When both conditions hold on the same turn, the host emits one
`strategic-review` notice and updates both deduplication markers on dispatch. It reports the
active item, the count, live progress and its `abandon_when`, and prompts reassessment of
observed capability gains, obstacles, alternatives and fit with the aim. It is non-blocking.
`recurrence-cue` is a strictly advisory, non-blocking,
game-neutral multi-action cycle recurrence notice (requiring at least two distinct non-`wait`
actions per batch, excluding single-repeated-key travel runs with or without wall-time waits,
with per-segment cooldown) that reports repeated input shapes and live accrued progress so the
actor can check observed progress and decide whether to change course.
`context-capacity` is the sole capacity-based handoff signal. A request that crosses a
threshold directly cuts without a stale warning. Cuts, handoffs and clean Resume fold
the latest plan into the opening briefing. The briefing and tool-result plan view omit
`parked_at_cut` and show each `parked` row's derived `parked_cuts` (`cut_count -
parked_at_cut`), including `0`; an `active` row has no `parked_cuts`.

**Lifecycle floor.** `player_handoff` and `player_finish` carry `summary` of continuing
game state and open work (up to 1,200 bytes, blank allowed), `intent` and no item edits.
The summary suffices for working-state continuity when no item needs editing.
Mechanical closeout, end-of-stream and delivery status belong in the finish `report`
and operation records. The host writes `summary` into
`situation` and flushes accrued `progress` as a `handoff` or `finish` commit. It carries `aim` and
`active_unchanged_cuts` forward, so prose continuity survives even with
empty `items`; if a `summary` within 1,200 bytes would push the combined canonical state
over the 16,384-byte cap, the host refuses locally with `working-state-capacity` without
mutating state so the actor can retry with a shorter `summary`. The finish `report` stays operator-facing. The host persists the pending
commit and forwards only `{summary, intent, ?cites}` to MCP. It commits on the exact
matching successful seal from the direct result or `computer_result`. A definite refusal
discards the pending commit, and an uncertain transport keeps it bound to the original
operation for collection. The mechanical `player-handoff-context/2` remains a custody
and audit record that never carries plan items. The driver verifies its context hash and
summary, the seal and actor identities, quiescence and the actor-final plan digest, then
persists the actor receipt before succession. See [campaign close](../operations/campaign-run.md#start-and-close).

**Commit evidence.** Every commit writes one immutable envelope to
`working-state-commits/v<revision>.json` beside `--working-state-out` before the host
changes state or emits telemetry. The directory has mode `0700`, each file `0600`, and
the host syncs them. The envelope holds `session`, `actor`, `ordinal`, `parent_sha256`,
`cause` (`update_plan`, `cut`, `handoff` or `finish`), `request_id`, `tool_call_id`,
`state_sha256` and `state`. A write failure, symlink or existing target settles the host
with `working-state-persist-failed`. Successors locate their predecessor's `board_tip` at
the revision of the frozen plan. On Clean Resume the driver verifies the lineage checkpoint
commit and freezes its `ordinal`, `commit_sha256` and `state_sha256` as `board-tip.json`.
The host binds the tip to the opening state, uses its commit digest as the first new
commit's parent, and preserves the tip in settlement if there are no new commits.
Curator snapshots and projections exclude the
directory, `update_plan` and plan notices. Evidence readers report its absence in older
runs as `not recorded`. See the [telemetry binding](player-host-telemetry.md#working-state-commit-evidence).

**Retrieval seeds.** `boardSeeds()` takes the earned `fact_id` and `state_key` ref IDs of the
rows (never `source_id`), the active row first, and `text` from every
row's `text`, each `parked` row's `ready_when`, and `aim` (falling back to `situation` when those
are empty). Both `world_situation` and tactical `bm25_1hop` ranking use the unified 10-seed
full-token record index matching query search and apply briefing-only prose stopword filtering to
query seed text while preserving `can` and single-letter hyphenated numeric codes such as `A-23`.

A premise status prompts rechecking and cannot drop a row or authorize an action.
`fact_id` pins and value-stamped `state_key` pins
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

A `fact_id` pin is eligible when the fact exists in the host's adopted publication or
resolves via its replacement chain to a current fact there (no prior `player_knowledge_read`
is required). A `state_key` pin is eligible when the key has readings in the host's adopted
publication, with `track:"value"` accepting at most eight current readings. Because
application-served `player_knowledge_read` and `player_knowledge_query` answer from the
driver's latest adopted version while `update_plan` validates against the host's adopted
publication, an ID seen in a query/read can be refused until the host adopts that version
(or remains unavailable if the host declined it for `context-capacity`).

A new `source_id` pin must be earned through a successful ordinary source or
computer result or a verified continuation. Classify carried source pins in
three tiers:

1. Retain every stored pin in the plan.
2. Verify provenance against the current mechanical session or frozen same-lineage
   source index. A previous-session pin also requires a citation by an eligible
   current same/inherited world-bound record. Render fallible provenance with
   `clickable:false` and badge unavailable pins stale.
3. Authorize retrieval only for eligible pins the custodian's bound
   `source-availability.json` lists as `available`: a current-session pin only
   after custody's digest-verified source read returns its pixels, an earlier pin
   only when its PNG exists in the frozen index. A pin that is not available stays
   in place with a stale badge.

### A newer version during play

A package with `live_knowledge_updates: true` delivers versions the curator
publishes during the admission to the actor that is running. Nothing in this path
waits, and no failure in it stops play: an actor that receives no update plays on
with the version it holds. The [package rules](../operations/campaign-run.md#live-knowledge-updates)
say when a package may set the field.

| Step | Owner | Rule |
| --- | --- | --- |
| Export | [Curator runner](../components/curator.md#delivery-to-a-running-actor) | After a poll in which it confirmed a version, it writes that version as `delivered-knowledge/7` for the package's world, lineage and context to `RUN/curator-runner/delivered/vN.json`, whole (temporary name, sync, rename). It exports a confirmed publication only, never a restore, and only above the last version it exported. |
| Adoption | [Driver](../../tools/campaign_player.py) | A thread of its own looks at `RUN/curator-runner/delivered` every tenth of a second, so no read there delays the driver's deadline checks, settlement or handoff. It takes the highest `vN.json` above the version it holds that is `delivered-knowledge/7`, names version `vN` and has the `repository_id` of the version held (any repository after the empty file). For a running actor it copies the bytes to `actors/NNN/knowledge/vN.json`, writes the knowledge line plus any changed coverage line to a temporary file, synced, and renames it over `actors/NNN/knowledge-updates.jsonl`; only then does the application serve the version and the driver hold it. A version prepared for an actor that has since stopped is decided again. A version that does not verify or cannot be written is reported on the custodian's stderr and never tried again; the list, the application and the next actor stay on the version held. |
| Reads | Application | `player_knowledge_read` and `player_knowledge_query` answer from the adopted version as `player-knowledge/5` from then on (full records on read with `state_key` and exact-title-first casefolded fallback; compact hits on query with zero-hit fuzzy fallback). Each result names its `version`. |
| Delivery | Host | A refresh beside play runs at start, on update-list changes, every second and after each player response. It reads the whole unread lines of `--knowledge-updates` and their files in an isolated helper (bounded per read so one stalled file never blocks later updates or CLI exit). It stages verified candidates above its own. Building a player request reads no file and adopts the newest staged candidate that fits within context capacity, if any. |
| Successor | Driver | A successor's `delivered-knowledge.json` is the latest version adopted in the run, taken from memory, or the package's file when none was. Its update list starts empty. |

The driver timestamps the paired list rename and relays validated host
[`knowledge-coverage` milestones](player-host-telemetry.md#telemetry) through the
runner's small atomic `coverage-delivery.json` sidecar. The curator samples it at
poll time. The host assembles requests from memory.

The append-only JSONL list carries two closed line schemas. A
`knowledge-update-entry/1` line has exactly `schema`, `version` (`vN`), `commit`,
`repository_id`, `file` (`knowledge/vN.json`, relative to the list), `sha256`
of that file and its `coverage` stamp.

The host verifies a knowledge entry before it adopts it: the line is a closed entry; the
version number is above the adopted one; `repository_id` is the adopted version's,
unless that is the empty file; the file's SHA-256 is the entry's; the file is
`delivered-knowledge/7` in its closed form; and its `version`, `commit`,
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
  When the delta overflows its budget, changes matching active plan references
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
current briefing exceeds `high_mark`, when the active images excluding held
omissions exceed the cut trigger (`image_peak`), or when the byte budget newly
omits an image or the projection reaches 85% of the byte ceiling (`wire_bytes`).
The cut trigger is `max_context_images - context_image_block` when the maximum
exceeds two blocks and `max_context_images` otherwise. The cut image target sits
one block below that trigger. For 59/20, pressure begins above 39 active images,
up to 59 can be sent while coverage is pending, and the cut targets at most 19.
When the hard peak is exceeded, the host omits a whole block of oldest eligible
images, limited by latest-batch protection. A protected batch larger than the hard
peak blocks the request. Holds
are edge-reported once on entering each `(reason, coverage_frontier)` state while cut
pressure remains armed, and re-evaluated when coverage, eligibility or adopted version
changes.
A turn is one assistant message and its contiguous tool results. The coverage
operation must be the last creating operation in its turn for the host to remove that
turn. Earlier complete turns are eligible, and the latest turn always survives. When cut
pressure is armed and eligible covered turns `E >= min_free`, the host evaluates every
prefix `k` from `min_free` through `E` and selects the smallest `k` satisfying `low_mark`
above the fresh briefing, the cut image target, and
strict hard fit (`estimatedTokens + maxTokens < contextWindow`). When `wire_bytes`
is armed, the target also requires a projection at or below 70% with no byte-driven eviction.
If no `k` meets the targets, it applies the owner-approved best-effort fallback at
`k = E` provided `R_E` satisfies strict hard fit and reduces estimated tokens or
relieves armed byte pressure by reducing projected bytes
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
(never advancing `covered_prefix`), preserve the plan, `recent_intents` and all omitted
`source_ids`, and leave curator disk WAL and `host.jsonl` ingestion unchanged.
Count and byte omissions are held by image slot until a covered cut starts a fresh
projection. On an uncovered cut, only the omission entries for removed turns are
discarded.

The cut preserves the system prompt and tools. It replaces the first user
message with the frozen mission prompt, a host continuity block and a fresh fallible
briefing from the adopted version; it never repeats the actor's one-time opening notice.
The continuity block is a mechanical record between `BEGIN HOST CONTINUITY` and
`END HOST CONTINUITY` whose JSON line carries `grants_authority:false`,
`same_session:true`, the `actor_id`, the cut ordinal `cut`, `reload_or_resume:false`,
`handoff:false`, `curator_covered_through` (the verified covered `operation_id` with its
session order `op_seq`, or null when no coverage exists), `retained_op_seq` (the
`[first, last]` session order of operations whose turns survive, or null),
`situation_revision` with `situation_written_after_op_seq` (the plan revision whose
`situation` the player last wrote, and the newest session operation it had seen then, null
when carried in) and `plan_revision`. "Seen" is fixed when the authoring response settles,
before any of its tools run, so an observation earlier in the same response never
advances it; it counts the actor's operation records from observe and input results and
the full records that `computer_result` returns as text. A fixed line follows: the cut is a routine context cut
in the same actor and session with no reload, Resume, handoff or input, the plan and
briefing may be newer than the first retained turn, and `player_source` results recall
earlier frames, never the current screen. Every value comes from the host's own
bookkeeping; the block counts toward the cut's briefing tokens.
The briefing and the marker's serialized `changes_since` field share the
24,000-character envelope. Within the delta, changes matching active plan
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
distinct `source_ids` in their original order across the removed turns, bounded to the
newest 64 across all cuts of the actor (with
contiguous same-prefix numeric runs losslessly compacted as `start..end` and the
dominant shared prefix (`>= 2` matching IDs) factored into `source_id_prefix` when no
verbatim numeric ID would collide with stripped suffixes, leaving other IDs verbatim),
`older_source_ids_unlisted`, the exact count of distinct removed frames currently left out
of that list (an ID that re-enters the list stops counting; present only when positive;
`player_source` reads such a frame by `source_id` while it is still retained), and
optional `changes_since` (bounded substantive delta since the previous cut boundary `vB`,
omitted when empty). The marker carries no plan: the bounded plan projection after cut
aging and pruning is the refreshed briefing's `working_state` in the first user message.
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
  L -->|"Yes"| K["Cut applied (target, best_effort, or rescue)<br/>Assignment + host continuity record + fresh briefing<br/>(no opening notice), cut marker, surviving turns"]
  L -->|"No"| U{"Above Tier-2 ceiling or hard-fit<br/>and an uncovered prefix qualifies?"}
  U -->|"Yes"| K
  U -->|"No (when armed)"| H["Held back (edge-reported)<br/>History unchanged, reason recorded"]
  H --> V
  K --> V["Image-block eviction &amp; tail notices<br/>(context-capacity and event notices)"]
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
  rewrite history when the count or byte ceiling first replaces old pixels with
  omission markers. Between those boundaries, held markers and retained wire images
  stay byte-identical. Both projections preserve the system prompt, tool table, limits
  and routing.
- **System prompt and tool table.** The system prompt is the frozen context plus the
  MCP server instructions, and holds no per-actor identity. Every actor of a package
  gets the same system prompt and the same tool table, so they are byte-identical
  across actors. The first user message contains the actor's continuing assignment
  (`--prompt`): the session and actor IDs as audit data and a custody notice for every
  actor, including successors. The notice scopes
  uncertain-input barriers and `computer_result` collection to the actor's own
  current-session calls. Carried working state, delivered knowledge and operational
  notes are fallible game context and cannot impose an input fence.
- **Opening notice and cuts (message lifetime).** The driver writes each actor's one-time
  admission facts to a separate opening file (`--opening`): the actor opens with zero
  pending uncertain operations and identifies the admission's first actor, its verified
  clean Resume, or its verified successor transition (handoff or pre-dispatch abort
  recovery). The recovery notice describes the carried working state and asks the
  successor to observe before acting. The host appends it once to the actor's opening
  user message, between the assignment and the opening briefing, and never to the
  assignment (`--prompt`) itself. Every request of the opening segment re-sends that same
  message, so they share one cached prompt prefix and the notice costs no cache rewrite
  before the first cut. Every context cut replaces the opening message with the assignment
  and the [host continuity block](#coverage-gated-context-cut) and never repeats the notice,
  so a routine cut never reads as a reload, Resume or handoff.
- **Verified Resume closure.** After [locked launch verification](../operations/campaign-run.md#clean-stop-resume),
  the driver adds one note to the new admission's first actor's opening notice before
  hashing the actor inputs. The note reports verified normal native exit zero
  without a forced signal and the verified save-manifest fingerprint match.
  The note scopes predecessor-only shutdown tasks and
  unknown quit-delivery blockers on the carried plan to the closed
  admission. It forbids replay of prior input and directs the actor to observe
  the current screen, reassess active goals, and update the plan
  with `update_plan`. The package prompt stays byte-identical and
  the plan carries over byte for byte. Later actors in the same admission
  receive the successor opening notice and the carried plan. Current-session delivery and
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
  plan revision and its `situation` guidance, matching the handoff and finish tool descriptions.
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

After an input fence or native exit, the driver gives the host a report window
of two × the route's `request_timeout_seconds`. A request, tool, pending tool
dispatch, or terminal settlement still in flight at the end of that window can
finish within an additional `request_timeout_seconds` plus 10 seconds. During
finish-up, the finish-up hard deadline always caps the window and any extension.
Emergency Pause pre-empts the window immediately.

The host reserves `player_finish` beside the frozen MCP table and rejects an MCP
tool with that name. The closed arguments require `disposition`, `report`,
`source_ids`, `control_id`, `intent` and `summary`. They allow optional `cites` under the
[common player tool rules](player-ports.md#player-knowledge-and-executable-proposals).
The report is at most 8,192 characters. `source_ids` contains up to 16 unique
references of 1 to 128 characters each. Disposition is `task_complete`,
`cannot_continue` or `external_stop_complete`. The external disposition sets
`control_id` to the directly received command's ID. Other dispositions require
null. The report and references remain fallible claims. A finite custodian forcibly
closes an owned game left open at `player_finish` without saving, whatever the
disposition. The tool directs the actor to attempt ordinary save and quit while
input custody is usable, unless blocked.

The host validates and atomically persists the actor-final plan before accepting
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
schema as `{summary,intent,?cites}` and `player_finish` with the same `summary` and
`intent`. Neither carries item edits; the [lifecycle floor](#working-state) defines how
`summary` becomes `situation`, how the pending commit is bound to the seal and what the
driver verifies before succession.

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
