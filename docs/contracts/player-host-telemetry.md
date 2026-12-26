---
owner: lead
review_trigger: Changes to events emitted by tools/player_host/, accounting in tools/campaign_player.py or the offline host reader in harness/evaluation/
status: active
---

# Player host telemetry

This contract covers [player host](player-host.md) JSONL events, accounting and context manifests.

## Knowledge delivery

Telemetry records `knowledge-delivery` with `kind` (`briefing` or `update`), explicit `outcome`, delivered schema (`delivered-knowledge/7`), version and receiving player request. Every `knowledge-delivery` event carries `outcome`:

- `delivered` (`briefing` or `update`): the logical player request carrying that placement reached a settled successful `response-complete` with usable provider-reported cost. Carries `receiving_player_request_id`, redacted `text`, `delivered_knowledge_schema`, `version` and `coverage`. On `kind: "briefing"`, carries the typed `printed` payload `{world, world_compact, leads, index, article_fact_ids, read_ids: {world, tactical}, handbook, stale_premises}` derived strictly from the final fitted `<= 24,000`-character briefing (replacing undifferentiated `article_ids`/`fact_ids`/`index_ids`). On `kind: "update"`, carries `previous_version`, `coverage`, and the fitted redacted `delta` object (`corrections`, `state_changes`, `flag_changes`, `added_facts`, `claim_updates`, `article_changes`, plus `overflow` when clipped; retired top-level `article_ids`/`fact_ids`/`index_ids`/`removed_ids` arrays are absent on live updates).
- `undelivered` (`briefing` or `update`): emitted on every other terminal outcome for a logical player request carrying that placement (including pre-header failure, terminal HTTP error, aborted stream, `cost-unreported`, or priced `length`/`deferred` failure). Carries the same placement fields for diagnostics without crediting player exposure.
- `empty-suppressed` (`update` only): emitted when a verified newer knowledge version produces an empty substantive delta relative to `lastAnnouncedKnowledge`; the host adopts the version silently without appending a user message. Carries `version`, `previous_version`, `coverage` and `delivered_knowledge_schema` with no `receiving_player_request_id` or `text`.
- `refused` (`update` only): pre-request refusal before placement; carries `version`, `previous_version`, `coverage` and `reason` with no `receiving_player_request_id`, `text` or `fact_ids`. `reason` is one of `invalid-entry` (the line failed both supported schemas, with null `version` and `coverage`), `not-newer`, `superseded` (a newer listed version verified), `repository-mismatch`, `file-unreadable`, `sha256-mismatch`, `invalid-delivered-knowledge`, `entry-mismatch`, `context-capacity`, or `update-check-failed` for an unexpected exception, with `error_name` (and null `version` and `coverage` outside per-entry request planning, or the entry's `version` and `coverage` during planning).

The telemetry projection retains selected current rows and their IDs.
`knowledge-undelivered` records unsent update text at actor end. Keep plan prose,
raw refs, `update_plan` arguments other than `intent` and historical bodies out of these events
and all request and tool projections. Current telemetry retires `player-agenda`.

## Telemetry

Stdout is JSONL telemetry version 20. The driver rejects other versions for live
accounting. Each line has `type`. The driver ignores event kinds it does not
account for, and observers project only known kinds.

| Event | Contract |
| --- | --- |
| `host-start` | Exactly once and first after admitted inputs, with `telemetry_version:20` and `schema:"player-host/20"`. It records `session_affinity_id` and the route's `context_cut`, including null when cuts are disabled. `provider_routing` records the configured routing policy with one or two tags in both `only` and `order`, or null on a direct route. `endpoint_costs` records the frozen rates per declared endpoint on a two-endpoint route and is null otherwise. |
| `tail-notice` | One per request that actually placed a notice (`100%`, `50%`, `25%`, `12.5%` of the warning threshold; earlier notices stay in the history without a new event): `request_id`, `kinds` (`context-capacity`, `orderly_stop`, `premise-degraded`, `parked-recheck`, `resume-degraded`, `stall-detected`, `pre-cut-watermark`, `strategic-review`, `recurrence-cue`), the context `tokens` estimate and `lines`, the exact host-authored notice text placed as `{kind, text}` rows in placement order (a `pre-cut-watermark` row includes any fenced `[id, ready_when, abandon_when]` plan tuples). Event notices deduplicate until their condition changes. The driver ignores this event. Because its lines can quote player-authored plan conditions, it is restricted audit evidence: the [trace projection](measurement-tools.md#trace-projection) never projects it, so it never reaches the curator. |
| `broker-refusal` | One per upstream request the spend broker refuses: `code` (the broker's refusal code, such as `spend-reserve-reached`, `broker-revoked`, `rate-breaker-open`, `concurrency-limit` or `unpriced-model`), a bounded `message`, `request_id`, `actor_id`, `purpose` and the HTTP `status` (`402` for policy refusals, `503` with `Retry-After` for transient admission refusals `rate-breaker-open` and `concurrency-limit`, `502`/`504` for upstream transport failures). A revoked capability (`broker-revoked`) stops the host. Consumed by the live driver to issue `orderly_stop` when ordinary-work admission fails before the host's 2 s wait expires; verified pre-dispatch `5xx` transient refusals (`X-Enactive-Broker-Dispatched: 0`) may enter bounded local `broker-transient-wait` recovery in the same warm actor. |
| `request-start` | Every observed HTTP start, including retries and failures, with one contiguous sequence `request-1` onward and `purpose:"player"`. Use the same purpose on completion. |
| `knowledge-coverage` | Bounded milestone with `stage` (`staged`, `adopted`, `refused`, or `restored`), `actor_id`, nullable `version` and `operation_id`, and `milestone_wall` in Unix seconds. A refusal carries an enumerated `reason`. Adoption carries the actual `request_id` and `ops_uncovered_at_request_start`. |
| `context-cut` | One per triggered [cut decision](#context-cut) (edge-reported per `(reason, coverage_frontier)` state for holds), before the next player request's image projection. |
| `context-cut-overflow` | Emitted before that attempt's `request-start` on the first HTTP attempt carrying an applied cut whose `changes_since.overflow` is non-null: `request_id`, `from_version`, `to_version`, and `overflow` (exact `changes_since.overflow` `{omitted_count, read_ids}`). Omitted when the delta fit or if the cut stops before send; carries no working-state prose or flags. Added under a now-retired additive evidence-only exception; older sealed traces may omit the event or carry `overflow: null`. |
| `context-manifest` | Exactly one per player HTTP attempt, retries included, after that attempt's `request-start` and before its `request-fetch-start`, with the same `request_id`. It is the exact ordered list of parts of the payload actually sent, as digests only, delta-encoded (below). For a sealed archive trace without this event, the evaluator reports the manifest as `absent`. |
| `provider-refusal` | A bounded player refusal diagnostic with `request_id`, HTTP `status` and `body_read`. Every failed stream start, including a terminal attempt, emits this event with `stream_start_error:true` and `body_read:true`. Every classified mid-stream inline error on the SDK's terminal event emits this event with `mid_stream_error:true` and `body_read:true`. Stream-start and mid-stream diagnostics use the parsed error object when available. `refusal_class` is `credits-or-limit`, `moderation`, `auth`, `upstream-provider` or `unknown`. `provider_name` is a sanitized label from refusal metadata or null. `error_type`, `error_code`, `provider_error_code`, `limit_source` and `reason` are sanitized identifiers or null. Older archived traces can omit `refusal_class`, `provider_name` and `mid_stream_error`. |
| `response-complete` | One per HTTP attempt, a failed or aborted one included. It carries the start's `request_id` and `purpose`. Top-level `reported_provider` is the first usable, sanitized `provider` label in the response stream, or null when unavailable. Player events also retain it in `response_progress`. `usage_available` distinguishes unknown usage. `usage.cost` is the estimate from the route's configured rates, labelled `cost_source:"configured-rates"`. The counted `reported_cost_usd` carries canonical decimal provider cost, verified `"0"` for an unsent refusal, or `null` for an unknown charge. `spent_usd` is the running subtotal. |
| `tool-result` | The MCP result as the host received it, with each image replaced by an `image_reference`. The operation payload follows the [tool server's result formats](player-ports.md#mcp-projection-and-envelopes). Readers take the full record from `structuredContent` when present and from JSON text otherwise, including for sealed traces with text-only records. |
| `working-state-commit` | One per applied state change or accepted lifecycle confirmation. Fields: `actor_id`, `cause` (`update_plan`, `cut`, `handoff`, `finish`), `ordinal` (the plan revision), `state_sha256`, `commit_sha256`, nullable `request_id` and `tool_call_id`. Keep the originating lifecycle tool ID on a collected seal. |
| `player-finish` | At most one accepted disposition/report/source references/control identity, mutually exclusive with accepted handoff. Includes `working_state_sha256`. |
| `handoff` | At most one originating actor/session/operation/context/digest issuance with `grants_authority:false`. Includes `working_state_sha256`. |
| `settled` | Last, with `ok`, reason, control identity where applicable, `requests`, `player_requests` and `spent_usd`. A pre-start refusal emits only unsuccessful settlement with zero requests. |

A readable HTTP 403 with a parsed non-moderation error message may carry
`refusal_excerpt` on the `provider-refusal` event. The excerpt is single-line
printable UTF-8, at most 256 bytes after redaction of known credential forms,
URLs, paths and 64-hex hashes. It stays in the local host trace. Player context
and spectator telemetry exclude it, the full refusal body and raw metadata.

An HTTP 403 classified as moderation may carry `moderation_reasons` in the local
host trace. The host takes categories from string entries in `metadata.reasons`
or from the `code`, `type` and `reason` fields of object entries. It accepts a
single entry or an array and keeps up to eight distinct identifiers in order.
Each identifier is at most 64 characters. The host discards values containing
the host's SDK credential placeholder or a 64-hex hash, and exact echoes of the trimmed flagged
input. It omits the field when no category survives. Player context and spectator
telemetry exclude the list.

The background reader timestamps verified staging and buffers the event in memory.
The host flushes it and update refusals during request preparation or actor close-out.
Restore records when the host applies the coverage fallback, or when the actor
closes with it pending. The first request using a new effective coverage endpoint
records adoption immediately after `request-start`. It counts creating operations
after that endpoint in canonical in-memory results, including uncertain operations,
and counts repeated collections of a verified operation once.

Every event retains `type`, `monotonic_ms` and `wall_time`. The sole attempt
discriminator is `purpose`, always `player`; `request_role` is retired. The driver
reconciles every request with its cost record before accepting closure.

Failed stream starts without a usable charge count no spend and record a null reported cost, including when the host observes zero provider
events. See the [stream-start decision](../decisions/owner-decisions.md#player-stream-start-retry-and-diagnostics-1154).

### Working-state commit evidence

In telemetry version 20, `working-state-commit.commit_sha256` is the SHA-256 of the
exact bytes of `working-state-commits/v<ordinal>.json`, and `state_sha256` is the
digest of the committed `player-working-state/5` state it holds. Each envelope names
its `cause` and its parent commit digest. On a persistence failure, the host settles
with `working-state-persist-failed` before emitting the commit event. Evidence readers
report absence in older runs as `not recorded`. The private directory follows the
[working-state contract](player-host.md#working-state).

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
and lifecycle `summary` stays private.


Stop reasons the [host contract](player-host.md) adds to a failed settlement: `spend-limit`, `spend-reserve-timeout` and
`cost-unreported` ([Spend](player-host.md#spend)).

### Context cut

A `context-cut` event carries the next `request_id`, the `triggers` in order
(`high_mark`, `image_peak`, `wire_bytes`), `covered_through_operation_id` (null without
eligible coverage), the adopted `knowledge_version`, `tokens_before` and
`images_before`, `working_state_revision` and `working_state_cut_count` (both null on a refused cut). The request may still stop before fetch. Token fields are
approximate. `images_before` and `images_after` count images in the active
history before ordinary image eviction, while `tokens_before` uses the pre-cut
context estimate (provider-anchored when prompt usage is available) and
`tokens_after` uses the post-cut heuristic estimate after ordinary image
eviction and any new tail notice until the next response reports usage.

- `outcome: "cut"` also reports `cut_result` (`target` when a prefix met the
  configured cut targets, `best_effort` when the full eligible or cuttable
  fallback ran, or `rescue` when strict-fit hard-capacity rescue ran), `removed_turns`,
  `uncovered_turns` (exact non-negative integer count of omitted turns not yet covered by
  `covered_through_operation_id`; `0` on covered cuts and healing toward `0` as coverage
  catches up),
  `cumulative_removed_turns`, `tokens_after`, `briefing_tokens`, `images_after`,
  `source_ids_count` for the bounded count of removed `source_ids` listed on the cut marker, and `continuity`: the exact
  mechanical JSON record of the [host continuity block](player-host.md#coverage-gated-context-cut)
  the cut delivered, so an offline replay can rebuild the cut's first user message. The logical request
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
  `working-state-cut-invalid` when advancing the plan's cut clock fails validation.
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
| `image` | decoded wire bytes for `sent`, original PNG bytes for `omitted` | `state`, `tool_call_id`, `image_index`, `source_id`; a transcoded send also includes `media_type`, `source_bytes`, `source_sha256` |

An image has `state:"sent"` (a part of the payload) or `"omitted"` (replaced by the
frozen omission marker inside its tool result's text; listed directly after that
`tool_result_text`). For sent WebP, `media_type` is `image/webp`, and
`source_bytes` and `source_sha256` match the original PNG `image_reference` in
`tool-result`. For sent PNG and omitted images these additive fields are absent.
An omission's `sha256` matches the original PNG digest printed in its marker.
`request-start.image_bytes` sums decoded bytes of sent images. `context-image-projection.projection_ms`
measures wire image projection and omission preparation for the request; if the local wire
encoder disables itself after an unexpected error or timeout, `context-image-projection`
also reports `wire_encoder_disabled` with the failure reason while subsequent frames fall
back to original PNG. `tool_call_id`/`image_index`
match `context-image-projection`'s `omissions`, whose preview stays capped at 16; the
manifest lists every omitted image. `source_id` is present when the tool result has a
frame: `source.source_id` of its structured operation record, or of its JSON text where
the model reads the result whole (`computer_result`, `player_source`). Tool definitions are not parts; `payload_sha256` on
`request-start` covers the whole body.

Privacy: a manifest holds indexes, roles, kinds, sizes, SHA-256 digests and tool,
call and source identities. It never holds text, reasoning, tool arguments, image
bytes or data URLs, so the bodies stay unrecoverable from telemetry.

### Accounting

The CLI exits nonzero on a final report write failure. No event follows `settled`.
On a broker refusal, `X-Enactive-Broker-Dispatched: 0` confirms that no upstream
request bytes were sent and that any hold created for the HTTP request ended
`released` at `$0` (the broker never hides a second upstream POST behind one
host request; pre-dispatch multi-address connect fallback stays inside that
single hold). A connection or TLS handshake may have started. The header is `1`
once upstream request bytes may have been sent.
The host records `upstream_dispatched:false`, `cost_source:"pre-dispatch-refusal"`
and `reported_cost_usd:"0"`. Readers require all three fields for verified zero.
The refusal counts as an observed attempt and leaves the spend subtotal and usage
gap count unchanged. An attempt with an unknown charge leaves spend accounting
incomplete even when its host trace reconciles to settlement.

Partial lines, absent or repeated terminal events, and cost records the driver
cannot reconcile leave host settlement unresolved. Telemetry retains
bounded public narration, claims and original references, never credentials,
private reasoning or raw request/image histories.
