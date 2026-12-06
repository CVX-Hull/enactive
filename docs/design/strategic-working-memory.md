---
owner: lead
status: historical
replacement: docs/contracts/player-host.md
date: '2026-11-30'
scope: Strategic Board, lifecycle continuity, and the player reflection fork
---

# Strategic working memory

This completed design records the decisions leading to the Strategic Board migration. The [player host contract](../contracts/player-host.md#strategic-board) describes the implemented behavior.

## At a glance

- **Approved target.** One player-owned Strategic Board (`player-working-state`) carries a bounded prose situation summary alongside goals, blockers and their evidence across cuts, handoffs and clean resumes. The host derives the executable frontier and signals when evidence needs a recheck. Host-enforced lifecycle updates provide the guaranteed floor while keeping the harness Board-free. A same-context reflection fork updates the Board between those boundaries without delaying play.
- **Runtime at design time.** `player-host/13` and `campaign-run/14` carried the voluntary `player_agenda` separately from the harness's `player-handoff-context/2` prose handoff summary.
- **Delivery.** Fix briefing selection and replay it offline under the current schemas. Then migrate the host and campaign together to the Board on `player-host/14` and `campaign-run/15`. See the [owner decision](../decisions/owner-decisions-archive.md#strategic-working-memory-and-board-1088) and [strategic working memory research](../research-strategic-working-memory.md).

## Why the current surfaces change

- The `#1084` post-wave validation record reports zero voluntary `player_agenda` calls across 874 requests and zero threads carried through handoffs or resume. Its sealed prose handoffs did carry concrete prerequisites. The `#1060` behavioral audit likewise records no agenda updates and shows requests repeatedly reconstructing the starting-clock baseline. The current runtime transports working state when supplied. The failure is getting a useful write during play. [Post-wave validation](../acceptance/2026-11-29-post-wave-s2-live-validation-1084.md#verification-of-1084-criteria) · [Continuous-memory behavioral audit](../acceptance/2026-11-28-continuous-memory-behavioral-deep-dive-1060.md)
- In `knowledge.mjs`, the briefing skips standalone rows beyond the 24-fact limit. It reports an aggregate unlisted count, while the fact cap alone silently bypasses the overflow ranking branch. The character and article limits are 24,000 serialized characters and 64 articles. Below the ranking threshold, tier-1 game-wide index rows precede tier-2 world-bound index rows and can consume all available fact slots. Where `bm25_1hop` does run, `host.mjs` feeds it the long frozen mission prompt, whose terms can swamp recent intents. [Briefing formatter](../../tools/player_host/knowledge.mjs) · [Host assembly](../../tools/player_host/host.mjs)
- The `#1088` sealed-trace reader found that all 16 of 16 repeat reads across `#1060` Lineage 2 and `#1084` followed a cut, handoff or admission boundary. The latest briefing already named 15 of the 16 records. A thin lead still sometimes warrants a full read, especially after evidence changes. The result points to memory-map blindness and lost working context as design problems. It does not establish why each read recurred. [Sealed-trace recount](../research-strategic-working-memory.md#sealed-campaign-evidence)

## Ownership and control rates

The operator supplies the objective. The deciding player owns the Board and interprets observed game conditions, including its own stop cues. The curator publishes scoped descriptive knowledge and its revisions independently. The host validates, carries and renders working state, and evaluates only recorded dependencies. Board content is fallible data and grants no authority. Live same-scope observation takes precedence over memory. The Board stays outside the curator input and creates no new route to game inputs or hidden state. [Computer-control contract](../contracts/computer-control.md) · [Non-blocking latency decision](../decisions/owner-decisions.md#non-blocking-latency-contract-and-split-1026)

```mermaid
flowchart LR
  accTitle: Strategic working memory and control rates
  accDescr: The foreground player controls the game through basic input, with a faster bounded program and monitor layer where available. A slower reflection fork proposes Board edits from the player's own context. Curator publications supply fallible evidence to the six ordered prompt tiers.
  subgraph Prompt["Six prompt tiers"]
    direction TB
    Prefix["System, tools and objective"] --> Map["Memory Map"] --> Board["Strategic Board"] --> World["World Situation"] --> Tactical["Tactical Working Set"] --> Tail["Append-only tail deltas"]
  end
  Tail --> Player["Foreground player decisions"]
  Player -->|"Basic observation and input"| Game["Game"]
  Player -.->|"Bounded execution where qualified"| Reflex["Fast program and stop-only monitor"]
  Reflex -.-> Game
  Player -->|"Required lifecycle updates"| Board
  Player -.->|"Recent context and coalesced triggers"| Reflection["Slow asynchronous reflection"]
  Reflection -.->|"Version-checked edits"| Board
  Curator["Curator publications"] --> World
  Curator --> Tail
```

The three rates are bounded fast execution where separately qualified, foreground player decisions, and slower strategic reflection. The fast program and stop-only monitor belong to the [programs and monitor design](programs-and-monitor.md). The Board delivers strategic commitments and watches to the deciding player. It has no automated game-predicate evaluator or tactical dispatch path. A separate-context strategist stays deferred until multi-front play demonstrates saturation of same-context reflection and the Board's 24-active-node target cap (which replaces the current `AGENDA_MAX_ACTIVE = 8` limit)—for example, a grand-strategy or 4X campaign spanning 50 or more simultaneous fronts.

## Strategic Board state

`player-working-state` is the single host-owned continuation artifact. It carries both a bounded player-authored prose `situation` summary (preserving the prose handoff carry that worked in `#1084`) and the structured AND-OR Board. Fresh lineages start empty. Cuts render the latest committed Board and `situation`. Handoff and eligible same-lineage Resume carry the committed `player-working-state` with frozen provenance and re-evaluate references against the receiving snapshot. Terminal nodes leave compact host-maintained tombstones with their terminal status and cut age. Expiration is by applied cuts, so elapsed time or a handoff does not age them. Keep a bounded tombstone projection and retain a dropped-prerequisite cue until the dependent is repaired. A historical source pin follows the existing earned-source and lineage checks and remains `clickable: false` (cannot be targeted by `computer_input`).

The sparse AND-OR forest has at most three levels (goal, subgoal, step) and at most 24 active nodes across `open`, `in_progress` and `blocked`. A root can be a leaf. All game language is player-authored text. The host uses no game-specific enum, ontology, clock or action model.

| Field | Meaning |
| --- | --- |
| `id`, `title` | Stable short identifier and concise player-authored commitment. |
| `parent`, `join` | Optional parent ID and branch join `and` or `or`. Only leaves carry authored execution state. Branch completion is derived from children. |
| `after` | Predecessor IDs for sibling or cross-branch prerequisites. Each predecessor must be `done` before the dependent can proceed. |
| `status` | `open`, `in_progress`, `blocked`, `done` or `dropped`. Branch status reflects rollup and explicit removal of a branch. |
| `band`, `group` | Authored priority `critical > committed > opportunistic > deferred`. An optional free-form root `group` names a strategic front. The host derives `effective_band` independently of the group. |
| `refs` | Earned `fact_id`, `state_key` or `source_id` pins. The host stamps a keyed pin with the current reading revisions and substantive content at write time. The player supplies the reference, not its stamp. |
| `blocker` | Concise player-authored stop or recheck cue, verbatim or structured. Record what prevented progress and what observation would warrant a retry. |
| `rev` | Host-maintained per-node revision for optimistic compare-and-swap. |

### Premise evaluation

Evaluate references against the latest adopted delivered snapshot (`delivered-knowledge/5`, carrying pre-projection equivalence certification specified in [curator hygiene and temporal semantics](curator-hygiene-and-temporal-semantics.md#strategic-board-premise-equivalence-and-key-refinement)). Publication deltas can prompt reconsideration. Snapshot evaluation is authoritative for the Board label, including at resume and when a delta overflowed.

Map each transition chain via a monoid homomorphism into $(L, \sqcup, \text{ok})$ on the three-value chain `ok < uncertain < stale`, so multi-hop transition labels are order-independent and aligned with the delivered history rank:

| Current evidence or transition | Pin result |
| --- | --- |
| Current, in-scope fact or unchanged stamped `state_key`, with no uncertainty flags | `ok` |
| Pre-projection certified content- and support-preserving one-to-one `restated` chain | `ok` (follow transparently to the terminal reading; preserves an equivalent `state_key` stamp) |
| `narrowed`, `changed`, `contested`, `needs_review`, `unverified_branch`, N→1 `restated` merge, or uncertified one-to-one `restated` edit | `uncertain` for value-tracking pins (`fact_id` or value-stamped `state_key`), unless a `stale` condition applies. An existence-only `state_key` pin stays `ok` across ordinary `changed` transitions while the key still has an active reading. |
| `corrected`, `retracted`, `ended` with no active successor, missing, out of scope, or `state_key` with no active reading | `stale`. A newly present reading does not automatically refresh a prior value stamp. |
| Earned `source_id` remains eligible | `ok` as provenance (`clickable: false`). A historical frame provides no assertion about present state. An unavailable or out-of-scope source is `stale`. |

Own support is the maximum across pins, with `ok` for an empty set. Combine own support with the maximum child label for AND and the minimum live child label for OR, taking the maximum of own and child support. Dropped OR alternatives are excluded and an exhausted OR is `stale`. A completed route satisfies its contribution to the parent. Retain dropped AND requirements as unresolved with premise label `stale` (so the AND parent inherits `stale` until the player repairs the decomposition). This is monotone support evaluation within a fixed graph and snapshot. A new snapshot or a player edit can improve a label. A stale premise calls for review and never retracts an observation, reverses an actual game action or automatically drops a goal.

### Deterministic host computations

Each pass costs $O(|V| + |E|)$ with zero model calls. Here $V$ includes stored Board nodes and retained tombstones, and $E$ counts parent, precedence and reference incidences. Reference lookups use the adopted snapshot's ID and key indexes and shared restatement resolutions. Snapshot indexing and store-wide ranking are separate from the Board graph passes. Text fields and serialized projections have bounded size.

| Computation | Rule |
| --- | --- |
| Structural validation | On mutation, check unique IDs, valid links, owned fields, earned refs, depth, active-node cap and serialized size. Check cycles using an entry and completion vertex per node. Parent entry gates child entry, each node's entry gates its completion, child completion feeds parent completion, and predecessor completion gates dependent entry. This catches mixed cycles without copying ancestor prerequisites onto every leaf. |
| Premise propagation | Resolve each pin once per pass. Evaluate the three-value labels bottom-up using the AND and OR rules. |
| Readiness and frontier | Visit unfinished leaves under active branches. A leaf is ready when it has no active execution block and all `after` predecessors declared on the leaf or its ancestors are done. A dropped predecessor is an explicit blocker. Moot siblings of a completed OR route stay off the frontier. Uncertain or stale support is a recheck cue for the player. |
| Priority inheritance | Propagate the highest effective band strictly one-way from parents to their live children and from dependents to their `after` prerequisites (never from children to parents, avoiding sibling priority inflation). Use a bounded worklist, since a node can rise only through the four bands. A lower-band prerequisite for a critical goal inherits the higher priority; parent headings may carry a display-only `"contains critical"` cue without elevating siblings' `effective_band`. |
| Completion and rollback rollup | Derive AND completion when all required children are done and OR completion when any child is done. Recompute after structural edits or a player reopening a leaf, including loss of derived completion and changes to dependent readiness. Walk dependency order, preserving recorded terminal actions. |
| Board serialization | Use a stable topological traversal with four priority queues for eligible nodes and stable stored order within a band. Render active commitments, effective bands, frontier, staleness, blockers and cut-count tombstones within the Board character allocation. Clip display text and account for overflow while retaining IDs. |
| Retrieval seeds | Walk active refs, frontier titles and blocker text. Deduplicate exact IDs for World Situation pins and exact retrieval seeds. Supply bounded text and ID seeds to `bm25_1hop`. |

## Updates and concurrency

**Lifecycle updates and ADR006 boundary.** `harness/application.py` keeps `player_handoff(summary)` and `contexts/*.json` (`player-handoff-context/2`) unchanged as the harness's sealed actor-custody transition and evaluation audit record; the harness never parses or validates Strategic Board state ([computer-control contract](../contracts/computer-control.md)). Instead, the **player host** owns Board-argument validation for both lifecycle tools:

- On `player_handoff`, the player host wraps the model-facing tool schema to require structured `board` arguments (an itemized delta or explicit confirmation) alongside the bounded prose `summary`, validates and commits `player-working-state` (Board plus `situation` updated from `summary`) in the host, and strips `board` before forwarding `{summary, intent, cites}` to the harness `player_handoff` tool. When launching the successor actor, `tools/campaign_player.py` delivers only `player-working-state` rather than injecting `player-handoff-context/2` as a second competing predecessor prompt.
- On `player_finish` (host-local), the player host requires structured `board` arguments alongside the finish summary/report, commits `player-working-state` for eligible clean Resume, and keeps operator-facing finish reporting at its lifecycle boundary.

A flat set of commitments is valid. Whenever the host emits a lifecycle-triggering tail notice (`host-timeout`, `orderly_stop`, `spend-reserve-reached`), it appends the latest committed Board and current node `rev`s inside that tail notice (preserving KV-cache prefix stability) and immediately fences any in-flight reflection fork so no background commit can land during wrap-up. For unprompted player-initiated `player_handoff` or `player_finish`, **lifecycle commits win**: the host fences any in-flight fork immediately and applies the lifecycle update with lifecycle precedence (never rejecting a deadline handoff over a background fork race, while retaining non-conflicting fork-only additions).

**Same-context reflection.** Fork from the player's own recent frames, intents and working context, together with the adopted knowledge snapshot and current Board revisions. Coalesce work when a cut becomes pending, every configured `N` player decisions, or when a critical or committed frontier premise transitions from `ok` to `uncertain` or `stale`. Combine pending reasons for the latest context while a fork is in flight. Cuts and foreground input proceed with the latest committed Board, including when the fork is delayed, fails or reaches its budget.

The fork emits an **atomic batch** of itemized `add`, `update`, `complete`, `drop`, `reparent`, `re-band` and optional bounded `situation` update operations. Each node edit carries its base `rev` for touched nodes, including affected parents when moving a node. Keep ID and revision pairs unique across deletion and tombstone expiry. Validate the entire batch atomically against the current Board revisions and graph invariants; if any operation in the batch is stale or violates an invariant, discard the entire stale batch (the next coalesced trigger re-evaluates on fresh state if still needed) rather than committing a half-applied contradictory intent. The host serializes commits, fences an obsolete actor's writes at lifecycle transition, and advances revisions mechanically. A late fork cannot clobber a newer player or lifecycle update.

Reserve background exposure in an isolated `R-OVERSPEND` sub-cap inside the run budget before starting a fork. Include unsettled work and preserve foreground and ending reserves. A declined reservation skips background work without consuming foreground capacity. Routine and urgent decisions require zero mandatory working-state calls, and a cut requires zero foreground compaction calls. [Overspend risk](../risks.md) · [Latency contract](../decisions/owner-decisions.md#non-blocking-latency-contract-and-split-1026)

## Six-tier prompt

Build the briefing at actor start and replace its mutable segment at a context cut. Within a segment, keep the serialized prefix byte-identical. Allocate space for the Memory Map, Board and World Situation before filling tactical leads, and budget the replacement briefing and folded `changes_since` together under the existing 24,000-character envelope and 64-article limit. The implementation leaves set and verify individual allocations within that envelope. The system, tools, objective and retained turns use the normal host context limits.

| Tier | Content and budget rule |
| --- | --- |
| System, tools and mission objective | Stable KV-cache prefix. The immutable objective is available to the player and excluded from retrieval ranking. |
| Memory Map | A compact index that accounts for the entire store structure by scope and topic, with query, read and source routes. Bound visible index rows and show exact `N unlisted` counts for entries outside the view, including standalone-fact overflow. Reserve room for these counts even at high cut-delta pressure. |
| Strategic Board | Dedicated bounded projection of the active AND-OR frontier, effective priority bands, premise badges, blockers and recent cut-count tombstones. Keep critical watches visible as player cues. |
| World Situation | Protect a dedicated character budget from mechanics and tactical overflow. Pin world-bound state, relevant Board refs and active `contested`, `needs_review` and `unverified_branch` flags. Prefer exact pins, active flags and current world state and give explicit overflow IDs when the protected view cannot fit them all. |
| Tactical Working Set | Fit game-wide and remaining leads in the available allocation. When any limit binds, rank with deterministic `bm25_1hop` using Board frontier and blocker text, Board refs, recent validated intents and recent read IDs. Resolve exact IDs against the adopted snapshot. Clip row text to about 240 characters and report omitted counts with bounded overflow IDs. |
| Append-only tail deltas | Append only substantive version-labelled changes mid-segment, under the bounded delta policy. Coalesce pending updates and suppress empty ones. At a cut fold changes since the last briefing boundary into `BEGIN CONTEXT CUT`, retaining any earlier notice whose substantive correction would otherwise be lost. Reserve correction space before routine leads while preserving the protected World Situation allocation. |

The Board stays authoritative between cuts. Its next opening or cut projection—and any lifecycle-triggering tail notice (`host-timeout`, `orderly_stop`, `spend-reserve-reached`)—reflects the latest committed version. Context cuts keep the existing coverage and uncovered-cut safeguards, with the Board replacing agenda carry. See [post-cut delivery and lineage source rules](../decisions/owner-decisions.md#post-cut-deltas-retire-recall-and-lineage-source-index-1025).

## Rejected alternatives

| Alternative | Reason |
| --- | --- |
| Voluntary `player_agenda` or a mandatory per-turn scratchpad | Voluntary updates went unused in the cited campaigns. Per-turn writes would consume the latency and attention needed for routine and urgent decisions. |
| Separate pinned full-body read cache | Most audited repeats already had a visible lead. Old bodies can duplicate the briefing and preserve obsolete readings. Improve orientation and ranking, carry the commitment that used the evidence, and keep on-demand reads for detail. |
| Separate-context strategist | Split context loses immediate tactical grounding and duplicates briefing and coordination effort. Revisit only after demonstrated same-context saturation. |
| Unconstrained HTN or PDDL, full ATMS, temporal constraint networks, resource-flow or probabilistic/POMDP planning | These require domain operators, typed resources, clock and duration semantics, assumption environments or calibrated dynamics. None is needed for a bounded graph over declared commitments. |
| Curator schema bump | Current fact history, flags and keyed readings supply the evidence. The Board owns the stamp and working-state semantics. |

## Delivery and cutover

1. **Briefing repair and replay.** At `$0` and with zero schema bumps, fix fact overflow accounting, protect World Situation, remove the mission text from ranking, clip rows to about 240 characters and add the Memory Map count stub in `knowledge.mjs` and `host.mjs`, updating [the player-host contract](../contracts/player-host.md) for the changed briefing ranking, standalone-fact overflow and row-clipping rules. Use recent intents and read IDs with current working-state inputs where available. Full Board inputs arrive with the cutover. Replay sealed `#1060` and `#1084` version schedules and synthetic `v100`/`v200` briefings. Check exact omission counts, world pins and flags under pressure, ranking order, bounded serialization and prefix stability.
2. **Board and lifecycle cutover.** Implement the seven host computations, host-wrapped `player_handoff` / host-local `player_finish` Board arguments and asynchronous reflection, including atomic batch CAS, lifecycle precedence, trigger coalescing and spend isolation. Deliver the `campaign-run/15` and `player-host/14` changes together at `$0` through offline implementation checks. Migrate every live reader, writer and persisted continuation together under [S-MIGRATION](../standards/migration.md). Retire `player_agenda` and its continuation (moving `#player-working-state-agenda-1026` to the decision-log archive on merge). Keep `harness/application.py` and `contexts/*.json` (`player-handoff-context/2`) unchanged as the harness custody-sealing and evaluation audit record (no Board semantics in `harness/` or `player-ports.md` / `evaluation-record.md`), while `tools/campaign_player.py` stops injecting `player-handoff-context/2` as a second competing predecessor prompt in favor of `player-working-state`. Update package and frozen-input readers, source disclosure, resume provenance, telemetry, spectator and evaluator projections, curator filtering, fixtures and tests. Reject unsupported live schema versions with zero compatibility shims. Sealed historical material remains evidence at its frozen version. Update the [player guide](../player-guide.md), [player-host contract](../contracts/player-host.md) and [player interface](../components/player-interface.md) with the code.

Any paid live validation requires separate priced `C-SPEND` approval. Offline replay verifies delivery and continuity mechanics. Live benefit requires observing the player's use of the Board, including justified retries, goal resumption and the time to the next useful action.
