---
owner: lead
review_trigger: Changes to events emitted by tools/player_host/, accounting in tools/campaign_player.py or the offline host reader in harness/evaluation/
status: active
---

# Player host telemetry

This contract covers [player host](player-host.md) JSONL events, accounting and context manifests.

## Knowledge delivery

Telemetry records `knowledge-delivery` with `kind` (`briefing` or `update`), explicit `outcome`, delivered schema (`delivered-knowledge/5`), version and receiving player request. Every `knowledge-delivery` event carries `outcome`:

- `delivered` (`briefing` or `update`): the logical player request carrying that placement reached a settled successful `response-complete` with usable provider-reported cost. Carries `receiving_player_request_id`, redacted `text`, `article_ids`, `fact_ids`, `index_ids`, `delivered_knowledge_schema` and `version` (plus `previous_version`, `coverage` and `removed_ids` on `kind: "update"`).
- `undelivered` (`briefing` or `update`): emitted on every other terminal outcome for a logical player request carrying that placement (including pre-header failure, terminal HTTP error, aborted stream, `cost-unreported`, or priced `length`/`deferred` failure). Carries the same placement fields for diagnostics without crediting player exposure.
- `empty-suppressed` (`update` only): emitted when a verified newer knowledge version produces an empty substantive delta relative to `lastAnnouncedKnowledge`; the host adopts the version silently without appending a user message. Carries `version`, `previous_version`, `coverage` and `delivered_knowledge_schema` with no `receiving_player_request_id` or `text`.
- `refused` (`update` only): pre-request refusal before placement; carries `version`, `previous_version`, `coverage` and `reason` with no `receiving_player_request_id`, `text` or `fact_ids`. `reason` is one of `invalid-entry` (the line failed both supported schemas, with null `version` and `coverage`), `not-newer`, `superseded` (a newer listed version verified), `repository-mismatch`, `file-unreadable`, `sha256-mismatch`, `invalid-delivered-knowledge`, `entry-mismatch`, `context-capacity`, or `update-check-failed` for an unexpected exception, with `error_name` (and null `version` and `coverage` outside per-entry request planning, or the entry's `version` and `coverage` during planning).

The telemetry projection retains selected current rows and their IDs.
`knowledge-undelivered` records unsent update text at actor end. Keep Board prose,
raw refs, edits, reflection input/output and historical bodies out of these events
and all request and tool projections. Current telemetry retires `player-agenda`.

## Telemetry

Stdout is JSONL telemetry version 14. The driver rejects other versions for live
accounting. Each line has `type`. The driver ignores event kinds it does not
account for, and observers project only known kinds.

| Event | Contract |
| --- | --- |
| `host-start` | Exactly once and first after admitted inputs, with `telemetry_version:14` and `schema:"player-host/14"`. It records `session_affinity_id` and the route's `spend_limit_usd`, `unpriced_request_usd` and `context_cut`, including null when cuts are disabled, and effective `reflection` configuration or null. `provider_routing` records the configured routing policy with one or two tags in both `only` and `order`, or null on a direct route. `endpoint_costs` records the frozen rates per declared endpoint on a two-endpoint route and is null otherwise. |
| `tail-notice` | One per request that actually placed a notice (`100%`, `50%`, `25%`, `12.5%` of the warning threshold; earlier notices stay in the history without a new event): `request_id`, `kinds` (`context-capacity`, `host-timeout`, `spend-limit`, `orderly_stop`, `spend-reserve-reached`) and the context `tokens` estimate. `working_state_version` and `working_state_sha256` are populated only when the notice includes the lifecycle Board projection; otherwise both are null. The driver ignores this event. |
| `spend-reserve-reached` | At most one per actor when ordinary-work spend admission fails while `spent < spend_limit`: `actor_id`, `spent_usd`, `spend_limit_usd`, `finish_reserve_usd`, `unpriced_bound_usd`. Consumed by the live driver to issue `orderly_stop` before the host's 2 s wait expires. |
| `request-start` | Every observed HTTP start, including retries and failures, with one contiguous sequence `request-1` onward and `purpose:"player"\|"reflection"`. Use the same purpose on completion. Reflection has no player context manifest or game tool call. |
| `context-cut` | One per triggered [cut decision](#context-cut) (edge-reported per `(reason, coverage_frontier)` state for holds), before the next player request's image projection. |
| `context-cut-overflow` | Additive evidence-only event ([S-MIGRATION](../standards/migration.md)) emitted immediately before that attempt's `request-start` on the first HTTP attempt carrying an applied cut whose `changes_since.overflow` is non-null: `request_id`, `from_version`, `to_version`, and `overflow` (exact `changes_since.overflow` `{omitted_count, read_ids}`). Omitted when the delta fit or if the cut stops before send; carries no working-state prose or flags. Older sealed traces may omit the event or carry `overflow: null`. |
| `context-manifest` | Exactly one per player HTTP attempt, retries included, after that attempt's `request-start` and before its `request-fetch-start`, with the same `request_id`. It is the exact ordered list of parts of the payload actually sent, as digests only, delta-encoded (below). For a sealed archive trace without this event, the evaluator reports the manifest as `absent`. |
| `provider-refusal` | A bounded player refusal diagnostic with `request_id`, HTTP `status` and `body_read`. Every failed stream start, including a terminal attempt, emits this event with `stream_start_error:true` and `body_read:true`. Stream-start diagnostics use the parsed first error object when available. `refusal_class` is `credits-or-limit`, `moderation`, `auth`, `upstream-provider` or `unknown`. `provider_name` is a sanitized label from refusal metadata or null. `error_type`, `error_code`, `provider_error_code`, `limit_source` and `reason` are sanitized identifiers or null. The event excludes raw messages, refusal bodies and credentials. Older archived traces can omit `refusal_class` and `provider_name`. |
| `response-complete` | One per HTTP attempt of either purpose, a failed or aborted one included. It carries the start's `request_id` and `purpose`. Top-level `reported_provider` is the first usable, sanitized `provider` label in the response stream, or null when unavailable. Player events also retain it in `response_progress`. `usage_available` distinguishes unknown usage. `usage.cost` is an estimate from the route's configured rates, labelled `cost_source:"configured-rates"`; it is not counted. `reported_cost_usd` is the cost the provider itself reported for the response, as decimal text in US dollars, or `null` when the response carried no usable cost; a missing or malformed cost stays unknown and is never estimated. `counted_cost_usd` matches the provider cost, or is `null` when the attempt has unknown cost. `cost_counted_as` is `provider-reported` or `unpriced`. `spent_usd` is the running provider subtotal. |
| `tool-result` | The MCP result as the host received it, with each image replaced by an `image_reference`. The operation payload follows the [tool server's result formats](player-ports.md#mcp-projection-and-envelopes). Readers take the full record from `structuredContent` when present and from JSON text otherwise, including for sealed traces with text-only records. |
| `working-state-commit` | One per applied state change or accepted lifecycle confirmation. Fields: `actor_id`, `cause` (`cut`, `reflection`, `handoff`, `finish`), `base_version`, `version`, `cut_count`, `active_count`, `tombstone_count`, `changed_nodes`, `working_state_sha256`, nullable `request_id` and `tool_call_id`. Keep the originating lifecycle tool ID on a collected seal. |
| `working-state-reflection` | One final outcome per attempted or budget-declined reservation. Fields: `actor_id`, nullable `request_id`, ordered `triggers`, `base_version`, `outcome` (`applied`, `unchanged`, `discarded`, `failed`, `skipped`), `reason` (null, `budget`, `timeout`, `provider`, `invalid_batch`, `stale`, `fenced`) and `reserved_usd`. A skip has null request ID and a `"0"` bound. |
| `working-state-reflection-diagnostic` | Additive private evidence-only event ([S-MIGRATION](../standards/migration.md)). Once after the terminal `discarded` outcome of a sent fork, with `type`, `wall_time`, `monotonic_ms`, `request_id` and `code` only. The code is one of the values below. The driver ignores it. Player-facing and curator and public trace projections exclude it. Offline host analysis reports codes when present and `not recorded` when absent, including for older telemetry version 14 traces. |
| `player-finish` | At most one accepted disposition/report/source references/control identity, mutually exclusive with accepted handoff. Includes `working_state_sha256`. |
| `handoff` | At most one originating actor/session/operation/context/digest issuance with `grants_authority:false`. Includes `working_state_sha256`. |
| `settled` | Last, with `ok`, reason, control identity where applicable, `requests` (both purposes), `player_requests` (foreground only), `spent_usd` and `unpriced_requests` (both purposes). A pre-start refusal emits only unsuccessful settlement with zero requests. |

Every event retains `type`, `monotonic_ms` and `wall_time`. The sole attempt
discriminator is `purpose`; `request_role` is retired. Before settlement, the host
closes a fenced or timed-out in-flight reflection with one cost record (explicitly
unpriced if unavailable) and one terminal reflection outcome. The driver reconciles
both purposes before accepting closure.

Failed stream starts without a usable charge retain the configured
`unpriced_request_usd` exposure, including when the host observes zero provider
events. See the [stream-start decision](../decisions/owner-decisions.md#player-stream-start-retry-and-diagnostics-1154).

Reflection diagnostic codes carry no response bodies, exception messages, IDs
other than the request ID, or Board or historical prose.

| Code | Rejection |
| --- | --- |
| `tool_output` | The fork returned a tool call. |
| `oversized_output` | The text or serialized batch exceeded 32,768 bytes. |
| `incomplete_stop` | The provider began a completion without an explicit `stop` finish reason. |
| `json_syntax` | Malformed JSON or duplicate object keys. |
| `wire_shape` | The batch violates the closed wire shape, including a copied host stamp or an oversized situation string. |
| `base_revs_footprint` | Missing, extra, duplicate or misordered node revision entries. |
| `unearned_ref` | A reference could not be pinned using the fork's evidence. |
| `board_stale` | The batch's base version or a revision is stale, or the host adopted a new knowledge epoch. |
| `invalid_board` | The edit would violate a Board invariant, including graph acyclicity. |
| `other_semantic` | The batch was otherwise rejected during validation or application, such as for an unknown endpoint or a Board capacity limit. |
| `fenced` | The host closed the sent fork under a lifecycle or external control fence. |

### Working-state commit evidence

In telemetry version 14, `working-state-commit.working_state_sha256` for a
`cut` or `reflection` hashes the exact canonical UTF-8 bytes in
`working-state-commits/v<version>.json`. An applied `context-cut` refers to
the same file through `working_state_version`, even if the next request stops
before fetch. A held cut writes no file. On a persistence failure, the host
settles with `working-state-persist-failed` before emitting the corresponding
commit or cut event. A failed reflection still closes its accounting and records
`outcome: "failed"` with `reason: null`; settlement carries the stop reason.
This private directory follows the [Strategic Board contract](player-host.md#strategic-board).
Evidence readers report absence in older telemetry version 14 runs as `not recorded`.

Terminal `working_state_sha256` is the 64-lowercase-hex SHA-256 of the exact compact
actor-final file. The terminal events copy verbatim into the actor driver receipt,
the run receipt and the watch-terminal custodian receipt. The
[Resume procedure](../operations/campaign-run.md#clean-stop-resume) verifies that binding.

For explicit historical `player_knowledge_read`, telemetry and the curator
journal projection use the same closed redactions. `tool-start.arguments` is
`{by}` and `tool-result.result` is `{history:{version,by,record_count,more,outcome}}`.
Preserve tool name and request/tool IDs. The count is 0–10 and `outcome` is
`ok` or `error`; errors use null version, zero count and false `more`. The decision
stream receives the full result. Handoff logs only sanitized forwarded fields,
and lifecycle Board arguments stay private.


Stop reasons the [host contract](player-host.md) adds to a failed settlement: `spend-limit`, `spend-reserve-timeout` and
`cost-unreported` ([Spend](player-host.md#spend)).

### Context cut

A `context-cut` event carries the next `request_id`, the `triggers` in order
(`high_mark`, `image_peak`), `covered_through_operation_id` (null without
eligible coverage), the adopted `knowledge_version`, `tokens_before` and
`images_before`, `working_state_version` and `working_state_cut_count` (both null on a refused cut). The request may still stop before fetch. Token fields are
approximate. `images_before` and `images_after` count images in the active
history before ordinary image eviction, while `tokens_before` and
`tokens_after` are estimated from the projected messages after ordinary image
eviction and any new tail notice.

- `outcome: "cut"` also reports `cut_result` (`target` when a prefix met both
  `low_mark` and the image target, `best_effort` when the full eligible or cuttable
  fallback ran, or `rescue` when strict-fit hard-capacity rescue ran), `removed_turns`,
  `uncovered_turns` (exact non-negative integer count of omitted turns not yet covered by
  `covered_through_operation_id`; `0` on covered cuts and healing toward `0` as coverage
  catches up),
  `cumulative_removed_turns`, `tokens_after`, `briefing_tokens`, `images_after`
  and `source_ids_count` for the cumulative distinct sources. The logical request
  carrying the cut gets a `knowledge-delivery` with `kind: "briefing"` and explicit
  `outcome` (`delivered` or `undelivered`), plus a `context-cut-overflow` event when
  its first HTTP attempt starts and `changes_since.overflow` is non-null.
- `outcome: "held-back"` also reports `reason`, `available_turns` and
  `min_free`. Holds are edge-reported once on entering a `(reason, coverage_frontier)`
  state while cut pressure remains armed (a restore clears cut pressure and emits no
  `held-back` event). The reason is `uncovered` when no surviving turn is eligible,
  `below-min-free` when eligible covered turns are below `min_free`,
  `insufficient-cover` when no candidate prefix meets targets and even the full covered
  prefix (`k = E`) does not fit and strictly reduce estimated tokens, or
  `working-state-cut-invalid` when advancing the Board's cut clock fails Board validation.
  `available_turns` is zero for `uncovered`, and the eligible turn count otherwise.

### Context manifest

`context-manifest` fields: `request_id`; `base_request_id` (the previous attempt's
manifest in this host, `null` for the first); `reused_prefix_parts`; `part_count`;
`parts`, only the parts after the reused prefix; and `omitted_image_indexes`, the
full list of part indexes whose image was omitted, present only when it differs from
the base manifest's (absent means unchanged; the first manifest's base is empty).

**Replay rule.** For a manifest M, `parts(M) = parts(base(M))[0:reused_prefix_parts] ++ M.parts`
and `omitted(M) = M.omitted_image_indexes` if present, else `omitted(base(M))`. Replay
every manifest of one host in trace order from its first; `len(parts(M))` equals
`part_count` and each part's `index` equals its position. A new host (handoff successor)
starts a fresh chain with `base_request_id:null`. A retry attempt resends the same body,
so its manifest has `reused_prefix_parts == part_count` and no `parts`. The prefix is
the longest run of leading parts equal in every field, so a request that only appends
costs its new parts. A cut starts a new message prefix in the same manifest chain.
An image eviction rewrites the parts after the oldest newly omitted image, because
omitted images change positions.

**Parts** follow the payload's message order; within a message: `reasoning`, then
text, then tool calls. Fields: `index`, `role` (`system`, `user`, `assistant` or
`tool`; the provider's `developer` role is `system`), `kind`, `bytes`, `sha256`.

| `kind` | `bytes` / `sha256` cover | Also |
| --- | --- | --- |
| `text` | the UTF-8 text of the system, user or assistant text part | |
| `reasoning` | the UTF-8 reasoning text returned to the provider | |
| `tool_call` | the compact JSON of the tool call as serialized | `tool_call_id`, `tool` |
| `tool_result_text` | the UTF-8 text of the tool message (with any omission marker) | `tool_call_id`, `tool` |
| `image` | the decoded image bytes | `state`, `tool_call_id`, `image_index`, `source_id` |

An image has `state:"sent"` (a part of the payload) or `"omitted"` (replaced by the
frozen omission marker inside its tool result's text; listed directly after that
`tool_result_text`). Its `sha256` equals the `image_reference` digest in `tool-result` and
the marker's `SHA256=`, and `bytes` is the decoded size. `tool_call_id`/`image_index`
match `context-image-projection`'s `omissions`, whose preview stays capped at 16; the
manifest lists every omitted image. `source_id` is present when the tool result has a
frame: `source.source_id` of its structured operation record, or of its JSON text where
the model reads the result whole (`computer_result`, `player_source`). Tool definitions are not parts; `payload_sha256` on
`request-start` covers the whole body.

Privacy: a manifest holds indexes, roles, kinds, sizes, SHA-256 digests and tool,
call and source identities. It never holds text, reasoning, tool arguments, image
bytes or data URLs, so the bodies stay unrecoverable from telemetry.

The CLI exits nonzero on a final report write failure. No event follows `settled`.
Partial lines, absent/repeated terminal events, a cost record the driver cannot
count or incomplete accounting charge the whole original host allocation, mark the
run's spend incomplete and admit no successor. Telemetry retains
bounded public narration, claims and original references, never credentials,
private reasoning or raw request/image histories.
