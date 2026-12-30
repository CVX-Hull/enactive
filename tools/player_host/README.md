---
owner: lead
review_trigger: Adapter invocation, provider serialization, MCP integration or telemetry instrumentation changes
status: active
---

# Pi player host

This private package is the Pi-based adapter that implements the host-neutral
[player-host contract](../../docs/contracts/player-host.md) (`player-host/20`);
the campaign driver selects it only through the package's frozen `host.argv`.
The [player interface component](../../docs/components/player-interface.md) describes
the adapter's place in the run.
It uses Pi agent-core 1.4.0, AI serialization 1.4.0 and MCP 1.12.0 directly. It loads no coding
agent application, personal settings, sessions, shell/file tools or resources.
The campaign driver invokes the frozen `host.argv` followed by a mode word with
frozen provider/MCP/context inputs; no coding-agent launch or resumed-host fallback
is supported. Host choice
is independent of whether a particular model passes gameplay qualification.

## Invocation and settlement

See the [adapter procedure](../../docs/operations/player-host.md#install-and-test-the-adapter) for installation, tests and invocation with the required mode and flags (`validate` with `--config`, `--mcp-config`, `--model` and `--effort`, and `run` with those flags plus `--context`, `--prompt`, `--opening`, `--session`, `--actor-id`, `--pending-control-id`, `--delivered-knowledge`, `--working-state`, `--working-state-out`, `--source-availability`, `--source-availability-sha256` and `-o`. Optional flags are `--knowledge-updates` and `--parent-board-tip`).

The runner requires regular files of at most 1 MiB for the route, MCP table,
context and prompt. The delivered knowledge file has no text-size cap. Stdin
carries [finish-up control](../../docs/contracts/player-host.md#external-control),
including a successor's pending command when specified by `--pending-control-id`.
The driver exclusively reserves the final path; the runner writes that existing
path only with the report from successful direct `player_finish` settlement and leaves it unchanged after a
handoff or any failure. JSONL events go to stdout. A missing or unknown mode, or a
missing, repeated or unknown flag, settles `invalid-arguments` and exits one.
Exit zero requires direct finish or completed-handoff settlement below, no fatal
failure latch, successful owned MCP closure, and any required final-file write.
Ordinary terminal assistant text alone fails as `incomplete-terminal-response`.
`runHost(options)` is the
programmatic seam; tests inject `fetch` there.
No fake-provider CLI is exposed.

## Frozen route and serving tier

The closed route requires `schema: "player-host/20"`, `model`, `broker_url`,
`request_timeout_seconds`, `service_tier`, `max_context_images`,
`context_image_block`, `context_reserve_tokens`, `endpoint_costs`
and `context_cut`. The block is an integer in `[1, max_context_images]`. The
token reserve is a safe integer in `[model.maxTokens, model.contextWindow)`.
`context_cut` is null or a closed object with safe integers
`1 <= low_mark < high_mark < model.contextWindow` and `min_free >= 1`.

The adapter rejects other schema versions and missing or invalid fields.
`model` contains Pi's
explicit `id`, `name`, `api: "openai-completions"`, `provider`, `baseUrl`,
`reasoning`, `input`, `cost`, `contextWindow` and `maxTokens`; optional `type`,
`thinkingLevelMap` and the supported `compat` properties are validated in
`validateConfiguration`. Both text and image input are mandatory. URL userinfo,
query strings and fragments, arbitrary headers, other APIs and unknown fields
are refused. Model metadata and costs are configuration, not verified provider
capabilities or billing evidence.

Freeze `service_tier` as `default` or `priority`. Direct-provider default leaves the API field
unset; priority adds only `service_tier: "priority"` through Pi's maintained
`onPayload` hook. Verify support and pricing for the exact provider/model before
selection. For the tested DeepInfra route, requested priority uses all configured
rates at 1.5× standard. This is a
conservative configured estimate, separate from provider-reported cost,
actual applied-tier prices and invoices. DeepInfra may serve an unsupported
priority request at the default tier. There is no tier/model fallback or retry
triggered by the echo. `host-start.requested_service_tier` records selection;
`response-service-tier` records a parsed stream echo only for known
`default`/`priority`/`flex` values, once per value per HTTP attempt. Missing echo
remains unknown. Nonstream provider probes do not establish stream-echo support;
serving tier, cache counts and request spans do not qualify useful apparent latency.
See [DeepInfra's current contract](https://docs.deepinfra.com/chat/overview#service-tier).

## Request context and session affinity

Freeze the actual provider's image-part allowance explicitly as `max_context_images`,
the hard peak of pixel images per request; the host imposes no universal provider
limit (DeepInfra, for example, rejects more than 30). Pi's maintained
`transformContext` hook applies the [coordinated count and byte policy](../../docs/contracts/player-host.md#coverage-gated-context-cut).
The scheduling threshold can arm a cut before hard-peak evictions start. Count
pressure drops whole blocks where enough images are eligible, and byte pressure
drops individual oldest eligible images. Held omissions remain until a covered
cut refreshes the prefix, with surviving omissions preserved across any uncovered
cut.

The host lazily starts [a local encoder](image_wire.py) on the first eligible PNG.
It uses the MCP Python when named as such, then `ENACTIVE_TEST_PYTHON`, then the
project virtual environment. Requests cache lossless WebP or PNG fallback by PNG
digest for the lifetime of the actor. The helper's frame deadline and actor
cleanup bound encoder failures. Canonical and wire telemetry follow the
[manifest contract](../../docs/contracts/player-host-telemetry.md#context-manifest).
The host gives Pi one `sessionId` per mechanical session (a digest of the session
ID, shared by every actor of the session and recorded as
`host-start.session_affinity_id`), and Pi sends it as
`x-session-id` on every OpenRouter request (on a direct `api.openai.com` route Pi
would also send it as `prompt_cache_key`; none is configured); Pi enables that header for an OpenRouter
route by itself, so no compat key is needed, and the host fails closed
(`session-affinity-missing`) if a request would go out without it. In the
[#309 routing probe](../../docs/acceptance/2026-11-22-failover-routing-probe-309.md) and
[#896 seven-day campaign](../../docs/acceptance/2026-11-22-seven-day-campaign-896.md),
requests with `provider.order` sustained high prompt-cache reuse (97.4% on Azure in the
probe; 92.27% overall and 93.57% on deciding-player turns across 4,100 primary-served
responses in `#896-b`), though neither isolated `x-session-id` stickiness or `order`
precedence from OpenRouter's default routing or observed a live primary-to-secondary
failover. The entire latest assistant tool-call batch is protected,
including when its final result contains only text. If that group alone exceeds
the allowance, the host stops before another provider request or request charge.
Historical omitted image parts become explicit text markers with original message/
image provenance and hash: pixels were not forwarded in this request, and the
marker grants no source-read proof or authority. The marker names the frame's
`source_id` (from its tool result) and says to read it again with `player_source`;
the player can request the exact source again through its available tools. No tool is called automatically to restore an image.

Context-capacity notices step down as room decreases. A context cut resets
those steps. Lifecycle notices include the current plan revision and its situation guidance.
An accepted orderly stop carries its control ID and requires a
finish claim.
Every actor shares one system prompt and tool table. The ongoing user objective
survives actor turnover; the supervisor owns finish-up and spending policy. The adapter extracts `source_id` from the full MCP
operation record to label image omission markers. It sends the content defined
by the [player result projection](../../docs/contracts/player-ports.md#mcp-projection-and-envelopes)
to the model and keeps `structuredContent` in the trace.
The host reuses Pi's `estimateContextTokens` anchored on reported provider usage plus
trailing-message estimates, falling back to the full text/image heuristic before usage is
available, to request the existing sealed handoff before critical context
pressure. Known oversized context stops before fetch. A cut clears prior usage and uses a
fresh heuristic estimate until a response supplies usage for the new prefix.

Live agent messages retain the pixels needed by the provider. Original source
images stay in the mechanical/player stores. Telemetry stores image references
and the exact `request-start.payload_sha256`, sizes and counts, never the raw
projected body or private reasoning. Context projection events expose image
omissions, and `context-cut` records cut decisions. Qualification must include
actual continuation and apparent effects.

## Reasoning and broker transport

For nonreasoning models effort must be `off`. For reasoning models the selected
Pi effort (`off`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`) must have a
non-null explicit `thinkingLevelMap` entry, with
`compat.supportsReasoningEffort: true` and `compat.thinkingFormat: "openai"`
for direct routes or `"openrouter"` for OpenRouter.
Direct Pi streaming sends the declared mapping without its simple-stream effort
clamping. OpenRouter uses its maintained nested reasoning serializer as described
below. Other reasoning formats need conformance evidence before support.

Both capabilities must use the exact form
`http://127.0.0.1:<port>/cap/<64 lowercase hex digits>`. The host posts the
Pi-serialized request to the capability's `/chat/completions` endpoint
(`/api/v1/chat/completions` for the frozen OpenRouter broker route),
with `X-Enactive-Actor-Id` and `X-Enactive-Request-Id` on every attempt. The
actor ID uses `actor-<positive decimal ordinal>` and the request ID matches its
telemetry row. The broker owns upstream credentials, origin and routing. The host
strips SDK authorization headers and disables redirects.

The runner refuses `OPENAI_LOG`,
`OPENAI_CUSTOM_HEADERS`, `OPENAI_ORG_ID`, or `OPENAI_PROJECT_ID` in its environment
with `ambient-provider-configuration`: OpenAI SDK 7.19.0 reads these independently
of Pi's scoped environment and they can enable raw logging or inject headers.
Clear them only in the dedicated host child's environment; the package never
mutates the parent environment or a profile. No key values, headers or raw
provider exceptions are emitted. Pi cache retention is explicitly `short`, preserving the maintained default
while preventing an ambient `PI_CACHE_RETENTION` override.

## OpenRouter endpoint routing

For `model.provider: "openrouter"`, require a closed
`model.compat.openRouterRouting` object with exactly `only`, `order`,
`allow_fallbacks: false` and `require_parameters: true`. Put one or two distinct full
endpoint tags in `only` and the identical list in `order`, primary first. A tag
matches `^[a-z0-9][a-z0-9_./-]{0,127}$`. With two tags, OpenRouter may try the
second endpoint for the same model before the first token within one host HTTP
attempt. Model fallback and fallback to undeclared endpoints are unsupported.
Pi 1.4.0 serializes the routing policy and nested reasoning fields. OpenRouter
requires configured `service_tier: "default"` and sends that value explicitly to
exclude workspace tier defaults and priority pool admission. That does not prove
applied tier or performance. Refresh advertised full tags before each finite
freeze because base tags can match variants or regions and are not immutable
endpoint identities.
[Routing](https://openrouter.ai/docs/guides/routing/provider-selection) ·
[Tier semantics](https://openrouter.ai/docs/guides/features/service-tiers) ·
[Same-model failover probe](../../docs/acceptance/2026-11-22-failover-routing-probe-309.md)

With two tags, `endpoint_costs` is a closed object with the two declared tags as
its exact keys. Each value is a closed rate object with finite nonnegative
`input`, `output`, `cacheRead` and `cacheWrite` numbers in dollars per million
tokens. Each field of `model.cost` must equal the higher of the two corresponding
rates. These base rates feed the host's configured estimate. The supervisor
applies [campaign price coverage](../../docs/operations/player-host.md#campaign-price-coverage)
to the broker hold and missing-cost estimate.
Single-endpoint and direct routes set `endpoint_costs` to null. A direct route
omits `openRouterRouting`.

## HTTP attempts and retry

One logical player request admits up to four pre-output HTTP attempts, including
three retries shared across transient failures. Each sends the same declared endpoint order.
For failures before assistant output, the host uses Pi's abortable provider-retry
helper. The host alone decides eligibility. Its synthesized retry error carries no status, so Pi's
broader classifier (which also admits 408, 409 and 500) never widens the set. The
declared classes, recorded as `provider-retry.retry_class`, are:

- `server-error`: HTTP 502, 503 or 504. An explicit terminal error in a parsed
  body takes precedence. HTML or non-JSON bodies are eligible, as is a refusal
  body that fails or exceeds 16 KiB while being read.
- `pre-header-rejection`: a rejected fetch with no response headers. A request
  request timeout or cancellation latches first and is never retried.
- `provider-403-failover`: HTTP 403 classified as `upstream-provider` after a
  bounded JSON read. A sanitized provider label attributes the refusal upstream.
  The retry resends the same declared endpoint order so an aggregator can route
  around a failing upstream endpoint. On a single-endpoint route, it repeats the
  inference at that endpoint.
  Credit or limit, moderation, authorization and unknown refusals stay terminal.
- `rate-limit`: HTTP 429 whose classifier reads at most 16 KiB of a JSON error
  object; explicit authorization/invalid-request kinds, quota/billing/budget/credit
  limits, malformed or unrecognized errors stay terminal. A 429 whose metadata has
  `limit_source:openrouter_admission_control` is eligible even with no message or
  with account-balance wording (OpenRouter's transient admission hold, which clears
  when automatic refill lands); authorization, key, permission, malformed-request and
  context-length errors stay terminal.
- `stream-start-error`: an HTTP 2xx `text/event-stream` whose first `data:` event
  is an error object or `[DONE]`, or which ends or fails in transport before any
  `data:` event. The host reads it before anything reaches the SDK, until the first
  event or until about 64 KiB (checked per chunk). Keep-alive comments are skipped;
  once a normal event has been read the stream is replayed unchanged to the SDK,
  where only bounded `mid-stream-error` gateway failures below remain eligible for
  recovery. Abort and timeout cancel a stalled read, as for refusal bodies.
  The host cancels each failed stream start and records a refusal before deciding
  whether to retry. Upstream failures, temporary rate limits and unclassified
  failures without a terminal signal are eligible. Moderation, authorization,
  invalid requests (including error code 400), context-length errors and
  non-transient billing, credits, quota, payment, spend, account or key limits
  end the request immediately.
  A usable cost in the player's first error event or bounded JSON refusal is
  recorded on that attempt. The SDK can end a stream before exposing a later
  error event's usage. An attempt with no usable cost records null.
- `in-flight-budget`: HTTP 402 only when its metadata has both
  `limit_source:openrouter_in_flight_budget` and `reason:in_flight_budget_exhausted`
  (OpenRouter's documented [transient hold](https://openrouter.ai/docs/api-reference/limits))
  and its `Retry-After` header parses as seconds or an HTTP date. Every other 402,
  including `openrouter_credits`, a missing or mismatched source or reason, or a
  missing, empty or unparseable `Retry-After`, is terminal.

- `broker-transient-wait`: up to 8 pre-dispatch attempts (7 retries) within
  360 seconds of elapsed recovery time per logical request, when the local spend
  broker returns a verified pre-dispatch
  `5xx` transient refusal (`X-Enactive-Broker-Dispatched: 0` on HTTP `503`
  `rate-breaker-open` or `concurrency-limit`, `504` `upstream-stall`, or `502`
  `upstream-failed`). The host settles that unsent attempt at `$0`
  (`pre-dispatch-refusal`), waits outside `request_timeout_seconds` using the
  broker's `Retry-After` delay (falling back to 60 s for `rate-breaker-open`,
  2 s for `concurrency-limit`, or capped jittered backoff for transport
  refusals), and retries with a fresh request deadline and byte-identical
  payload inside the same warm actor. Orderly stop or cancellation interrupts
  the wait immediately; post-dispatch refusals (`X-Enactive-Broker-Dispatched: 1`)
  and `402` policy refusals never enter this path.

- `mid-stream-error`: up to twice per logical request, an HTTP 200 event stream
  that already delivered partial output (content, reasoning or tool arguments)
  terminates on a classified inline JSON error event (bound to the SDK's actual
  terminal event within a 16 KiB line and event cap) before any completion
  `finish_reason` or assistant refusal delta, with a retryable gateway code
  (`502`, `503`, `504`) or `error_type: provider_unavailable` when no explicit
  non-gateway code, `credits-or-limit` / terminal classification,
  `x-should-retry:false` header or server delay over 60 seconds overrides it
  (preserving same-event `finish_reason: "error"` while keeping completion
  finish reasons terminal). Because the host buffers the completed assistant
  turn before handing it to Pi, no partial or unconfirmed tool call from the
  failed stream can enter the conversation or reach MCP. The host normalizes any
  token usage and reported cost carried on that classified terminal error event,
  records `provider-refusal` (`mid_stream_error: true`), settles the failed
  attempt privately, waits an abortable bounded backoff, and retries with a new
  request deadline and byte-identical payload. A computer stop, pending handoff,
  accepted ending control or earlier computer input/observation without a
  confirmed completed operation receipt disables this recovery; an orderly stop
  arriving during ordinary backoff supersedes the unsent retry and starts a
  fresh finish-up request. Role-only streams, malformed-before-error streams,
  post-`[DONE]` errors, raw mid-stream transport resets, oversized (>16 KiB)
  error events and undeclared or overriding error codes (`500`, `429`, `400`,
  auth, moderation, credits/limits) stay terminal.

- `incomplete-stream-timeout`: once per actor, the first HTTP 200 event stream of
  a logical request reaches its request deadline after Pi has parsed content,
  reasoning or tool arguments and before a provider finish reason or error. The host aborts and settles that attempt privately. Pi receives only the
  final assistant result, so even a complete-looking tool call in the abandoned
  stream cannot enter the conversation or reach MCP. The same actor can make one
  fresh inference with a new request deadline and byte-identical payload. Its
  projected charge must leave the ending reserve intact.
  A computer stop, pending handoff or earlier computer input/observation without
  a confirmed completed operation receipt disables this recovery. Pending ending
  control and cancellation take precedence. The
  custodian still fences native input immediately on permanent Pause, including
  during the driver's [post-fence report grace](../../docs/contracts/player-host.md#settlement-and-handoff).

The pre-output retry budget is shared across the eligible classes. A provider
`x-should-retry:false` suppresses recovery for every class. HTTP 500, 408, 409 and
other undeclared statuses and partial-stream failures outside the bounded
`mid-stream-error` and `incomplete-stream-timeout` cases are terminal. The provider stream's own retries remain disabled, so there
is no nested retry loop or assistant-turn restart. Error text is neither traced nor
sent back as model context. Bounded diagnostic identifiers include OpenRouter
metadata error_type, provider_code, limit_source and reason when present; raw
metadata, remedy text and provider bodies are excluded.

Each actual provider fetch emits a start and a completion, including a retry.
A logical request's attempts send the same serialized context. The pre-output
classes share the original request timer across classification, backoff and
response reading. An accepted orderly stop supersedes any unsent ordinary body
or retry with a fresh logical request carrying the control.
The original request deadline covers retries. The helper rejects server delays
over 60 seconds. Without a valid server delay, the host waits 75–100% of 1, 2
and 4 seconds in sequence. Cancellation interrupts backoff and bounded error
reading. [Stream-start retry decision](../../docs/decisions/owner-decisions.md#player-stream-start-retry-and-diagnostics-1154)

The host checks `X-Enactive-Broker-Refusal` before classifying upstream errors.
It emits `broker-refusal` with `code`, `message`, `request_id`, `actor_id`, `purpose`
and `status`. Revocation stops the host immediately. Verified pre-dispatch `5xx`
transient refusals (`rate-breaker-open`, `concurrency-limit`, `upstream-stall`,
`upstream-failed` with `X-Enactive-Broker-Dispatched: 0`) enter bounded
`broker-transient-wait` recovery outside `request_timeout_seconds` inside the
same warm actor; exhausting that budget settles with the broker code. A
foreground `spend-reserve-reached` refusal settles that attempt and waits up to
two seconds, bounded by the configured request timeout, for the driver's
orderly-stop command. On receipt it sends a new logical request carrying the
accepted control ID. Without control it settles with the broker code.

## MCP tools and control

The MCP config is the driver's current flat server table, with explicit command,
args, cwd, enabled tools and finite startup/tool timeouts. `enabled` must be true;
`required`, if present, must be boolean. Missing allowlisted tools fail before
inference. The validator accepts `default_tools_approval_mode` as a string and
`tools` as a dictionary of option objects keyed by enabled tool names. This adapter
uses neither setting for dispatch or result projection.
The MCP child inherits only PATH and LANG. The maintained transport owns its
child/process group and performs closure; no native cleanup is implied.

Tool calls run sequentially. The adapter validates `computer_input` against the MCP
schema, whose `key` field shares the [runtime key grammar](../../docs/contracts/computer-control.md#computer-operations-and-custody).
The [player guide](../../docs/player-guide.md) describes bounded transition waits and
when to continue play or finish.
SDK argument coercion or optional-null removal is a
known zero-dispatch refusal; a later explicit correction can proceed. Full MCP
text and image content pass through `toLlmContent` once; returned `isError: true`
gets one explicit `MCP isError: true` text marker because the provider serializer
otherwise drops error metadata. A known error can lead to deliberate collection
or correction. A transport/client error, rejected call, timeout or cancellation
latches the first fatal reason, aborts the agent, closes the child and suppresses
remaining calls and inference. The bounded provider-only recovery above never
retries a tool/gameplay submission or grants reconnect, replay, fallback,
automatic compaction or session restoration.

The adapter validates the receipt as part of [custody handoff](../../docs/contracts/computer-control.md#computer-operations-and-custody).
It privately stages the plan candidate before forwarding only `summary`,
`intent` and optional `cites` to MCP. A matching successful seal commits the
plan, whether issued directly or collected from the original operation.
A definite refusal discards the candidate. Invalid successful receipts or
incoherent collections latch `invalid-handoff-receipt`.

Pi's `steer` method wakes the loop for an orderly stop. The host places the
labelled message in the request projection and associates each assistant reply
with its transmitted control ID. The `beforeToolCall` hook suppresses calls
that predate the control.

The adapter validates the [direct `player_finish` call](../../docs/contracts/player-host.md#settlement-and-handoff)
locally and persists the plan before accepting the finish claim.
`beforeToolCall` blocks subsequent dispatch in the batch. Pi's `finishTurn`
hook ends the turn after accepted finish or handoff, including batches with
ordinary tool results before the accepted call.

The host reserves at most one second (one quarter of short runs) from its total
budget for cleanup. Stdio closure uses at most 500 ms each for stdin grace and
post-SIGTERM wait. The provider request count and timeouts are finite. Setup and
cleanup share the host budget. SIGINT/SIGTERM use the same abort and closure path.

## Telemetry and accounting

Events carry UTC `wall_time`, host-relative `monotonic_ms`, request IDs and tool
call IDs where applicable. Telemetry version 16 retains request text/UTF-8 counts,
image/decoded-byte counts, message count, complete serialized payload byte count,
model/provider and logical request ID. `request-start.payload_sha256` hashes the
**exact** serialized Fetch `init.body`. No raw request payload, prompt, history,
private reasoning or image bytes are retained in events. The host checks the
complete serialized body against the [20 MiB ceiling](../../docs/contracts/player-host.md#delivered-knowledge-and-player-working-state-agenda)
before fetch. Local oversize failures settle as `body-size` without an HTTP attempt.

`tool-result` retains actual text, structured game JSON and `isError`, replacing
each image content block with `{type:"image_reference",media_type,bytes,sha256,
image_index}`. Indexes count images within that result. This evidence-only
projection preserves the result delivered to the agent. For explicit history,
events carry only the read mode, version, count, overflow flag and outcome.
Handoff and finish events bind the accepted plan file by SHA-256. Plan commits
carry metadata. Original tool text and raw PNG evidence are retained separately by
their owners; event image references avoid duplicate base64 histories.
`assistant-text` at assistant `message_end` records ordinary visible text parts
only, at most 8192 UTF-8 bytes per message, with explicit `omitted_bytes`. Thinking
parts are excluded. Final report file ownership stays with the runner. Headers,
API keys, private provider errors and private reasoning are excluded.

`response-first-chunk` is the first raw HTTP response-body chunk, including an
error body, before Pi parses it. `response-backend` reports the backend model ID
from parsed provider chunks. Each `response-complete` records
`reported_provider` from the first usable, sanitized SSE `provider` label, or
null if it is unavailable. Player completions also retain this label in
`response_progress`. A completion records the terminal stop reason and
available usage. Missing provider usage is `usage:null`
with `usage_available:false`; a reported complete input/output count enables
normalized usage. Its `usage.cost` is Pi's estimate from the route's configured rates,
which `cost_source:"configured-rates"` says; Pi discards any cost the provider reports.
A verified pre-dispatch broker refusal keeps usage unavailable and records zero
spend. HTTP 413 and broker `body-size` refusals are terminal.

### Reported cost

Each attempt records `reported_cost_usd` as canonical decimal text or null.
The grammar is `^(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?$` with full-string matching.
The cumulative reported `spent_usd` is an exact decimal sum using scaled
`BigInt` units. Missing cost does not prevent the host from using a successful
response. Every request reports `purpose: "player"`
on start and completion. Settlement counts all attempts in `requests` and
foreground attempts in `player_requests`.

HTTP refusal status is retained before SDK rejection. `tool-result`
text and structured data retain operation/source joins, with image references in
place of bytes. `tool-refused`, `abort` and `settled` retain refusal and failure outcomes. A pre-output refusal records its
`http_status` (null before headers). A stalled stream records its parsed progress
and aborted stop reason. Each attempt counts its own observed provider charge
or records a null cost. Backoff aborts and excessive-delay refusals do not duplicate that first
receipt. `provider-retry` marks eligibility with its `retry_class` and the
configured delay ceiling, then each retry-attempt start with the preceding request ID; monotonic intervals expose actual waiting without
inventing the SDK's planned delay. Internal blocked provider attempts create no
fabricated response-completion receipt. Model attention, provider inference start and
physical paint timestamps are unavailable and declared at `host-start`.

Player `abort` and `response-complete` events also snapshot constant-size `response_progress`
metadata for the last observed HTTP attempt, or null before any attempt. Its
`request_id` and `scope` distinguish the current attempt from a completed attempt
retained during tool work or backoff. Counters reset at
each actual fetch, including a retry; later traffic cannot mutate an emitted
snapshot. `body_bytes`/`body_chunks` count Fetch response-body data observed by the
existing stream transform, not compressed wire bytes or physical network arrival.
`provider_events` counts parsed OpenAI provider events; raw SSE heartbeats can
advance body counters without advancing parsed events.

For the first choice, `content_bytes`, `reasoning_bytes` and `tool_argument_bytes`
sum UTF-8 lengths of observed string fragments. Reasoning uses Pi 1.4.0's first
nonempty `reasoning_content`/`reasoning`/`reasoning_text` alias; tool arguments use
`tool_calls[].function.arguments`. These are neither token counts nor final
source lengths, and do not count opaque reasoning details or other representations.
`last_body_chunk_ms`, `last_provider_event_ms` and `last_field_delta_ms` use the
host's monotonic clock; the last field timestamp advances only for a nonempty
counted fragment. No generated text, reasoning or argument values are added to
these diagnostics. Missing diagnostics remain unknown. Zero observed bytes
does not establish absence of backend generation or explain a timeout. Recording
progress neither extends the active request deadline nor authorizes tool input.
The bounded timeout recovery requires observed assistant output before the deadline. Its observation overhead belongs in subsequent
live measurements.

Telemetry version 16 preserves first/last/max consecutive gaps for body chunks, parsed
provider events and nonempty reasoning/content/tool-argument fragments. Missing
first/last values stay null; max gaps exclude silence after the last fragment.
`provider-payload-ready`, `request-fetch-start`, projection/inspection timings
and the CLI's `settled.event_output` separate some local preparation and logging
costs from Fetch intervals. Output measurements cover synchronous callback,
serialization and enqueue time, bytes and backpressure signals **before** the
settled event; they do not measure disk durability or async drain. Library callers
without sink instrumentation retain null sink measurements. Observing overhead
still adds work and must be measured during subsequent play.

The adapter builds the [context manifest](../../docs/contracts/player-host-telemetry.md#context-manifest)
from the serialized player request just before Fetch.

`host-start` records the configured `provider_routing`, `endpoint_costs`,
`reasoning_format`, output cap, context window, effort mapping,
cut policy (`context_cut`) and image policy (`max_context_images`,
`context_image_block`, also repeated on each `context-image-projection`);
these are transmitted configuration, not backend effort attestation. Sanitized
bounded response/provider IDs and `x-request-id` permit later correlation when
reported. After bounded reading of an HTTP error response, `provider-refusal`
records its status, `body_read`, a closed `refusal_class`, and sanitized
`provider_name`, error type/code, provider code, `limit_source` and `reason`
when available, including terminal refusals. Every failed stream start emits
`provider-refusal` with `body_read:true` and `stream_start_error:true`, with
identifiers derived from its parsed error object when present. Missing,
malformed or unsafe identifiers remain null. A parsed HTTP 403 message can
produce a single-line, 256-byte `refusal_excerpt` in the local host trace.
The host redacts common credential forms, URLs, paths and 64-hex hashes
before truncating and omits excerpts on moderation refusals. Player requests
and spectator telemetry exclude the field. Moderation HTTP 403 events can record
`moderation_reasons` in the local trace when structured categories survive
sanitization. See the
[telemetry contract](../../docs/contracts/player-host-telemetry.md#telemetry).
A body-read failure prevents the event except for a 502/503/504, which records
`body_read:false` and null identifiers. `response-headers` adds the server's
requested delay and suppression for 402, 403, 429, 502, 503 and 504. Eligibility and the remaining
retry budget determine whether a failed attempt enters backoff. Use the existing
[offline evaluator](../../docs/measurement-guide.md#retained-host-and-browser-analysis)
to analyze traces; future telemetry versions are not silently interpreted.

## Knowledge delivery

Sighting order compares `[session_ordinal, actor_ordinal, op_seq]` numerically.
Every component must be a positive safe integer written as an integer literal.
The required `--delivered-knowledge` file is `delivered-knowledge/7`; it has no
text-size cap. `validateKnowledge` accepts only its closed forms (articles,
facts, `frame_clocks`, `history`, the eligible archive and aliased `sN` sessions, as the
[player host contract](../../docs/contracts/player-host.md#delivered-knowledge-and-player-working-state-agenda)
defines them) and refuses every other file. That includes a file whose revisions are
out of order, or whose derived fields (`cited_by_articles`, `backlinks`, `shadowed_by`,
`contradicted_by`, `lifecycle_state` and an article's inherited flags) disagree with
the links and citations they are derived from. The CLI and live update reader
use `parseDeliveredKnowledgeJson` to check the original integer tokens before
accepting a delivery.

The mission and tool prefix stays stable. Opening and cut briefings render the
Memory Map (`<= 12` topics per scope), working state, protected World Situation,
grouped `stale_premises`, flat `part_of` article `handbook` (`<= 8` hubs) and tactical leads, followed
by substantive tail deltas as knowledge changes. The briefing and folded deltas
share 24,000 serialized characters. The tactical view caps article leads at 64,
standalone facts at 24 and lead rows at 240 characters. Under pressure
`bm25_1hop` ranks by stopword-filtered plan text (`aim` plus item text and parked `ready_when`), current pins, recent intents
and current reads. Counts cover the exact omitted domains. Rows carry
`contested`, `unverified_branch` and `needs_review` status where applicable.

`player_knowledge_read` offers `history_id`, `history_key` and `history_topic`
for eligible original records. Browsing returns the newest eligible prefix
of up to ten records within 32,768 UTF-8 bytes. Historical references are
non-clickable. Explicit history is excluded from briefing ranking.

With `--knowledge-updates LIST`, an unref'd refresh in `runHost` (at start, every
`UPDATE_POLL_MS` and after each player response, one at a time) reads the driver's
list and its files through the isolated `update-reader.mjs` helper (terminated on
settlement so a stalled read never blocks CLI exit) and stages verified candidates
above its own (`updateEntry`, `validateKnowledge`, `updateDelivery` in
`knowledge.mjs`) and coverage lines (`coverageEntry`). Building a player request
jointly plans coverage, a possible cut, and knowledge delivery for candidate versions
from newest to oldest. Adoption requires the final projection to fit below the
context window with the configured token reserve. The
[update rules](../../docs/contracts/player-host.md#a-newer-version-during-play)
own what is checked and recorded. Nothing waits for the refresh, and it never stops the host.

With `context_cut` enabled, a `coverage-update-entry/1` line supplies the verified
operation boundary for that version, or permanently invalidates further cuts
for this actor after a restore. The host prefers whole-turn covered cuts through applicable coverage for adopted
knowledge, and falls back to bounded uncovered cuts only above the derived Tier-2
pressure ceiling (`min(max(high_mark, hard_limit - low_mark), ceil(high_mark * 5 / 3))`)
or on strict-fit hard-capacity rescue when covered turns are insufficient (never advancing
`covered_through_operation_id`, never dropping an unknown-transport turn, and still fenced
by restore or `orderly_stop`). Independent capacity rescue can remove fewer than
`min_free` turns. An MCP `player-error/2` with `submission: "none"` contributes
no operation to the turn. The new prefix carries a bounded briefing and a marker with
the omitted frames' sources, the last five distinct committed public intents,
and the outstanding `uncovered_turns` count. The replacement briefing carries the committed plan.
The
[cut contract](../../docs/contracts/player-host.md#coverage-gated-context-cut)
defines the boundaries, and the
[telemetry contract](../../docs/contracts/player-host-telemetry.md#context-cut)
defines the cut and holdback events.

Mid-segment updates append one bounded, version-labelled substantive delta
against the last successfully announced version. Cut markers include
`changes_since` against the last briefing boundary, budgeting that delta and
the replacement briefing together. Both prioritize corrections and lifecycle
changes, keyed readings, flag changes, new standalone facts and article claims.
Explicit overflow names omitted rows and supplies IDs for follow-up reads.
Cut projection retains earlier update notices unless their assertions are
represented in the new briefing or marker. Delivery telemetry records
`delivered` after a successful priced response (with typed `printed` briefing IDs on `kind: "briefing"`), `undelivered` on a terminal
delivery failure, `refused` for rejected input, and `empty-suppressed` for
version adoption with no player-facing changes. Host telemetry version is 20.

## Source availability

`--source-availability` names the custodian's frozen `player-source-availability/1`
projection of the Board's source pins: exactly `schema`, `session`, `indexed`
(pins the current store or frozen source index lists) and `available` (the
indexed pins whose pixels still verify). The host refuses a projection for
another session, with an unknown field, or with an available pin that is not
indexed (`invalid-source-availability`); it never opens a store or index itself.

## Working state

`--working-state` reads canonical `player-working-state/5` UTF-8 JSON up to
16,384 bytes with one optional final LF. `--working-state-out` names the fresh
final artifact. The host stages a candidate privately and writes the accepted
handoff or finish atomically at mode 0600. The accepted `summary` becomes the
state's `situation` and a clean closeout carries prose even with empty `items`.

The foreground player uses `update_plan({intent, aim?, situation, items, closed?, reaffirm_refs?})`
when a goal, premise or readiness condition changes. `aim` (`<= 320` UTF-8 bytes, nullable) carries
the overarching objective across cuts and lifecycle boundaries (omitting `aim` preserves it; `null` clears it).
The plan allows up to six items,
at most one `active`, an observable `ready_when` on every parked item (optional on the
active one), optional `abandon_when` on either status and host-owned per-item `progress: {decisions, rewrites, cuts}`, and up to six earned `refs` per item. A kept ID that keeps its status and omits a
condition retains its prior value; an explicit `null` clears `ready_when` on the active item and `abandon_when`
on either status. A status switch is stricter: parking needs `ready_when`, activating clears an omitted
`ready_when`, and every `active`/`parked` switch must send `abandon_when` (text or `null`). Both conditions are bounded to 160 UTF-8 bytes. The host
assigns IDs, writes each parked item's `parked_at_cut` anchor (kept while the item stays
parked), tracks per-item `progress` (flushed at commits and surfaced with live accrued delta in notices), shows the derived `parked_cuts` in the plan view, preserves the stamp of an unchanged
ref, keeps the newest six removed rows as `recent_closed`, and returns the
normalized view with per-ref premise status. The
[schema](../../schemas/player-working-state.schema.json) defines the wire shapes.
`player_handoff` and `player_finish` carry only `summary` and `intent` (plus the
finish report fields). The summary suffices when no item needs editing.

Before dispatching any call, the host inspects the whole response. `update_plan`
paired with `computer_input`, `player_handoff` or `player_finish`, in either
order, runs the plan update and refuses the paired call with `plan-update-barrier`.
Tools still run sequentially. Event notices append at the tail and repeat only when
their condition changes. They include `premise-degraded`, `parked-recheck`,
`resume-degraded`, `stall-detected`, `pre-cut-watermark` (token-growth gated, decoupled from `image_peak`),
`strategic-review` (no active item, at least two consecutive cuts with the active item unchanged, or every four cuts spanned by the same active ID since its last review, activation, or four-cut-aligned carried opening) and advisory `recurrence-cue` (multi-action cycle recurrence excluding single-key repeats). The watermark announces
a routine cut, calls for the same conditional plan update, and reminds the player to
review `parked_cuts`, close stale parked items it no longer intends to pursue and verify
`ready_when` before reactivating one. The host carries `active_unchanged_cuts` across handoff and
finish and resets it on active item edits, including reference reaffirmation. When the plan still captures the work, the player continues
normal play.

Each mutation writes a file `working-state-commits/v<ordinal>.json` in the
session directory. The record contains `session`, `actor`, `ordinal`,
`parent_sha256`, `cause` (`update_plan`, `cut`, `handoff` or `finish`),
`request_id`, `tool_call_id`, `state_sha256` and `state`. The file and commit
directory are fsynced before acknowledgement. `working-state-commit` and
`settled.board_tip` carry `commit_sha256`, `ordinal` and `state_sha256`; a
confirmation without a mutation reuses the tip. On Clean Resume,
`--parent-board-tip PATH` supplies the frozen checkpoint tip until the session
writes its own commit. The adapter verifies its ordinal and state digest against
the opening state and rejects a conflict with a local commit. Applied cuts age `recent_closed`.
Carried source pins stay fallible and non-clickable. Eligible source retrieval
stays with the mechanical service.
