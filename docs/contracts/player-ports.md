---
owner: lead
review_trigger: Changes to journal or player tool formats in harness/player/, harness/player_view.py, harness/player_mcp.py or harness/player_tools.py
status: active
---

# Player ports

This contract covers the journal, the MCP projection and envelopes, player knowledge and the rules for composed operations on top of [computer control](computer-control.md).

## Player journal

The selected `player-journal/3` store
(SQLite `user_version=3`) may span fresh native-child sessions. A supported current
journal may be reopened; a nonempty unrecognized or unsupported store is refused
before native launch. The journal stores public calls, hints and referenced source
metadata and PNGs, not player-authored durable knowledge or programs.

## MCP projection and envelopes

At MCP serialization, [the actor projection](../../harness/player_view.py) returns
the operation record `player-computer-operation/2`: the operation identity, status,
original receipts, source and handoff stay intact. This covers immediate results, exact collection and
declared nested computer results in `player_result`. Native `computer-receipt/2`
contents remain original evidence.

**What the model reads of a computer call.** The [MCP adapter](../../harness/player_mcp.py)
projects the result for the model and retains the full operation record for the host
and trace.

| Call | The model reads | The host and the trace hold |
| --- | --- | --- |
| `computer_observe`, `computer_input`, `player_handoff` | `player-computer-result/2`, the short result below | The operation record, as the result's MCP `structuredContent`, which the host never forwards to the model |
| `computer_result` | The operation record itself: collecting an original operation is how the player sees its receipts, and it is called only after a result that was pending, partial or unknown | The same record as the result text |

The short result is closed JSON: `schema`, `status`; `source_id`, `width` and
`height` (the frame's size in the image pixels a click uses) when the operation has a
frame, and `image_unavailable:true` when its pixels were not returned; `operation_id`
while the status is `pending`, `partial` or `unknown`; and `reason`, which says what to
do next, for every status but `completed` and `sealed`. Completed with a frame:
`{"schema":"player-computer-result/2","status":"completed","source_id":"<session>-<n>","width":1280,"height":720}`.
An input with no frame omits those three fields. A partial or unknown delivery adds
`operation_id` and `reason` ("input is stopped and never replayed; call
`computer_result` with this `operation_id`"). A refused operation adds its `reason`
and its `operation_id` too: a refusal can follow a batch that was delivered in part,
and `computer_result` shows which actions were. The full operation record retains
the session, actor, kind, creation time, receipts, source record and handoff
issuance. The host reads `source_id` and the full handoff issuance from that record.

Model-facing errors and transport uncertainty use
`player-error/2` and `player-transport/2`, preserving correction/control facts and
original collection identity without experiment countdowns. Unknown mechanical
versions fail with a bounded unsupported-result error, never raw pass-through.
Player-authored text, code, interpretation and state are opaque; keys named
`remaining` or `requests` inside them are not deleted. Canonical
`computer-operation/2`, internal HTTP/client errors and operator accounting remain
unchanged; the actor projection is not a database migration. An operation's
`receipts` hold `computer-receipt/2`, `computer-local/1` or `computer-transport/2`
values (see the [native channel table](computer-control.md#native-channel)).

Internal service envelopes, below the actor projection, are `player-response/1`,
`player-error/1` and `player-transport/1` ([service](../../harness/server.py),
[client](../../harness/player_client.py)), plus the per-tool results
`player-service-result/2` and `player-source-read/3`. [The actor projection](../../harness/player_view.py)
is their authority. It maps the internal error and transport envelopes to
`player-error/2` and `player-transport/2` for the model.

**Source retrieval (`player_source`, `player-source-index/2`, `player-source-read/3`).**
Each `campaign-run/19` package freezes a read-only `player-source-index/2` (`source-index.json`)
listing verified same-`(world, lineage)` ancestor session roots (`sealed-evidence` or
verified `closed-session` checkpoints, never copying PNGs or opening live WAL stores).
`player_source` resolves current-session frames directly and resolves ancestor frames only
when the `source_id` is both eligible in the frozen index and disclosed to the player via
delivered knowledge (`citation_source_ids` / `depiction_source_id`) or the verified continuation source-ID allowlist (rejecting other worlds/lineages and undisclosed ancestor frames identically as
`unavailable` without exposing raw paths or stopping input custody). `player-source-read/3` returns closed JSON with `schema`, `source_id`, `status`
(`available` or `unavailable`) and `read_wall`:
- When `status` is `available`: `source` (`computer-source/1`), an authoritative `origin`
  (exactly `{session, actor, op_seq, scope}`: the frame's session, the actor whose operation
  captured it, never the reader, and that operation's session order `op_seq`, a positive
  integer; `scope` is `current-session` or `ancestor-session`, with zero raw world/lineage
  labels), the fixed `recall` label (`SOURCE_RECALL_NOTE` in
  [the contract constants](../../harness/contracts.py): a recalled frame captured at
  `origin.op_seq` by `origin.actor`, not a new observation of the current screen),
  `clickable` (`true` exactly when `scope` is `current-session`) and optional `clock_label`
  from `delivered-knowledge/7`. A current-session frame's origin comes from the store's
  source-to-operation join; one whose capturing operation cannot be joined reads as
  `unavailable` with `integrity-failed`. An ancestor frame's origin comes from the frozen
  lineage source index.
- When `status` is `unavailable`: closed `reason` (`unknown-or-out-of-scope`, `missing`,
  `integrity-failed` or `image-limit`). Ancestor I/O, missing-file, symlink, size-limit or
  digest failures return a clean `unavailable` result and never trip `runtime.stop`.

## Player knowledge and executable proposals

The player receives curated knowledge through the delivered-knowledge tools (`player-knowledge/5`) and
may submit a fallible `player_hint`. `player_knowledge_read` returns `"records": [...]` (trying exact ID/revision/history first, then delivered `state_key`s with `resolution: "state_key"`, then exact literal title, then casefolded title in delivered order when `by` is `"any"`; history replacements use `restated`, `narrowed`, `corrected`, or `changed`); `player_knowledge_query` returns `"resolution": "query", "hits": [...]` (up to 10 compact hits ordered by `bm25_1hop`, or zero-hit-only char-trigram fallback with `via: "fuzzy"`, with closed per-kind fields `{id, kind: "article", revision, title, snippet, tags, via, status?}` and `{id, kind: "fact", subject, statement_kind, scope, snippet, cited_by_articles, via, when?, state_key?, anchor?, anchor_display?, depiction_source_id?, status?}`, snippets clipped to 240 characters (selecting the highest-overlap body claim on an article hit when it matches strictly more query terms than `lead`, otherwise `lead`), `status` from `contested`/`unverified_branch`/`needs_review`, and `cited_by_articles` capped to 3 sorted distinct IDs; follow up with `player_knowledge_read` for full body claims, links or text). The journal is public trace and hint storage;
it is separate from the curator's assertions and cannot publish facts. Every
public player tool call, including host-local `player_finish`, requires `intent`:
nonempty one-line text of at most 512 characters. Optional `cites` contains at
most 16 unique nonempty IDs of at most 128 characters each. These are public
reports, not provider reasoning or input eligibility. The application and host
validate the metadata; only semantic arguments reach the mechanical runtime.

The read arguments are `{id_or_title,intent,?by,?cites}`. The default `any` and
existing `id` resolve current records and public redirects. Explicit history reads
use only the eligible `delivered-knowledge/7` archive:

| `by` | Meaning of `id_or_title` |
| --- | --- |
| `history_id` | Original fact ID or exact article revision. At most one record. |
| `history_key` | Exact valid historical fact `state_key`. |
| `history_topic` | Nonblank topic of at most 200 Unicode scalar values. Match all normalized tokens exactly against original text, subject, title, lead, tags or key, without fuzzy matching or graph expansion. |

History returns `{schema,version,grants_authority:false,identity,resolution:"history",resolved_from:null,by,records,more}`.
Key and topic order by decreasing original observation order, then ascending ID.
Take the leading prefix within 10 rows and 32,768 serialized bytes. `more` signals
eligible overflow. An undisclosed or unknown valid ID returns an empty result and
false `more`, as does a null version. Malformed arguments return the ordinary tool
error. Historical sources carry literal `clickable:false` and grant no source
retrieval or click authority. The full result goes to the decision stream and
ages out with the ordinary turns. The
[telemetry contract](player-host-telemetry.md#telemetry) specifies the redacted
host and curator journal projections.

`player_hint` requires `text` (1–8,192 characters) and `intent`. Optional
`source_ids` accepts up to 16 unique known sources. Optional `about` accepts up to
16 unique fact IDs or state keys matching `^[a-z0-9][a-z0-9-]{0,63}$`. Optional
`kind` accepts `dispute`, `question` or `lesson`. A supplied null kind is invalid.
The closed `player-hint/2` record contains `schema`, `id`, `actor_id`,
`created_wall`, `text`, `source_ids`, `about`, `kind`, `intent` and `cites`.
Omitted `about` is stored as an empty list and omitted `kind` as null.
A hint is a fallible public report. A dispute never automatically marks a fact
`contested`. The [editorial ledger](curator.md#hint-resolutions-and-delayed-outcomes)
records curator outcomes. Referenced images establish availability and source reads
verify their digests. Failure to retain a hint leaves ordinary input available
when custody is healthy.

The journal records public operation ID, actor, tool and arguments and refuses
conflicting reuse. Hint authoring is atomic and idempotent. `player_result`
collects only the actor's original hint as `player-service-result/2`, with
`operation_id`, `actor_id`, `kind:player_hint`, `status:completed`, `value` and
`grants_authority:false`. A metadata row alone does not establish submission;
uncertainty depends on a native operation or stored hint. Mechanical operations
keep their original collection and no-replay rules.

`player_handoff` accepts only a summary and common metadata. Its immutable
`player-handoff-context/2` contains `context_id`, `session`, `actor_id`, `summary`,
`created_wall`, `grants_authority:false` and `summary_is_hint:true`; it has no
record roots or player knowledge graph. ADR006 keeps `harness/application.py`
and this custody/audit record free of working-state semantics. The
[host wrapper](player-host.md#settlement-and-handoff) owns lifecycle working state. Sealing revokes the actor's writer. The driver checks original
lease capacity and actual quiescence before admitting a successor.

## Composed operations and telemetry

Native intent/send/receipt timestamps retain their original wall/monotonic values.
Late collection never renews a source's `received_wall`. The host records public
calls and evidence references in [host telemetry](player-host-telemetry.md#telemetry).
Stable frozen system context and the ongoing user objective are reused across actors.
Experiment quotas, actor limits and ending reserves remain in operator
accounting, outside the player prompt and tool views. Host decision-time and
custodian horizons stay distinct.
