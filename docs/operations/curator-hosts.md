---
owner: lead
status: active
review_trigger: A coding-agent host update, a change to the curator sandbox or the spend broker's curator route, or a new curator host
---

# Curator hosts under the sandbox

Host-specific facts for running a coding-agent curator inside the
[curator sandbox](../research-curator-sandbox.md) (ADR 009, #451). The design and
research pages stay host-neutral; this operator page names the hosts. The host versions checked
are in the [dated record](../acceptance/2026-11-08-moved-measurements.md#curator-hosts-versions-footprint-and-body-limit).

Run a shadow session with the [shadow-run procedure](curator-shadow-run.md).

## Claude Code (first host)

**Configuration.**
- **Bare mode.** `--bare` skips hooks, plugins, auto-memory, keychain reads and
  CLAUDE.md discovery, and takes its key only from `ANTHROPIC_API_KEY`. Sources: the
  local `--help` and the [headless docs](https://code.claude.com/docs/en/headless).
- **Broker.** `ANTHROPIC_BASE_URL` points it at a scoped capability URL of the supervisor's loopback
  [spend broker](../../tools/spend_broker.py), and the capability token goes in
  `ANTHROPIC_API_KEY`; the broker holds the real key ([gateway docs](https://code.claude.com/docs/en/llm-gateway-connect)).
- **Memory and network switches.** `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` and
  `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` are documented
  ([memory docs](https://code.claude.com/docs/en/memory)). Under the profile, network
  is denied anyway.
- **Temporary directory.** **`CLAUDE_CODE_TMPDIR` must point at the workspace's
  `scratch/`.** Without it the host opens a shared `/tmp/claude-<uid>`, which also holds
  other sessions' files. The profile refuses that path, and the host exits with `EPERM`.

**Probe under the profile (no spend).** The manual probe
[`tests/curator_host_probe.py`](../../tests/curator_host_probe.py) runs the host against a
local stand-in that answers in the Messages streaming shape, reached through a real spend broker
on a scratch envelope. The token counts and price are synthetic.
- **One turn.** It sends one upstream `/v1/messages` streaming request, and the broker
  swaps in the key.
- **Bash tool turn.** The stand-in asks for a command that writes `scratch/`, reads
  `.runtime/credentials.json` and lists `~/../..`; only the write may succeed.
- **Footprint.** A run leaves no surviving process.

The home contents, tool result, time and memory the probe observed are in
the [one-turn and shell-tool probes](../research-curator-sandbox.md#local-observations).

**What the host sends.** Five beta flags, all dropped by the broker unless frozen:
`claude-code-20250219`, `context-management-2025-06-27`, `effort-2025-11-24`,
`interleaved-thinking-2025-05-14` and `thinking-token-count-2026-05-13`. It also sends
a clearing `context_management` field, which the broker allows.

**Allowlist check.** Check a beta flag against the real API before adding it to
the broker's frozen allowlist. The check has no recorded run for this host.

**Run the probe:**

```bash
.venv/bin/python -m tests.curator_host_probe ~/.local/bin/claude /tmp/host-probe.json tool
```

## Codex CLI (second host)

**Configuration.**
- **Flags.** `codex exec` has `--ephemeral`, `--ignore-user-config` and
  `--ignore-rules` (local `--help`).
- **Settings.** The
  [configuration schema](https://github.com/openai/codex/blob/main/codex-rs/core/config.schema.json)
  defines a custom `model_providers.<id>.base_url` and the `memories.*` switches.
- **Unverified.** Whether `project_doc_max_bytes=0` disables instruction files.

**Status.** It has not been run under the profile, and the broker has no provider route for its
model API. Before any spend, a provider for that API is added to
[`tools/curator_host/providers.py`](../../tools/curator_host/providers.py) with its request
allowlist checked against a dated source, and the same probe runs with a stand-in of its shape.

## Pi curator host (the shadow-session host)

The [curator shadow study (#454)](../acceptance/2026-11-08-curator-shadow-454.md)
records this project-controlled host's sessions under the
[shadow-run cap and model decision](../decisions/owner-decisions-archive.md#cap-and-host-for-curator-shadow-sessions).
[`tools/curator_host`](../../tools/curator_host) is a private Node package
on `@earendil-works/pi-agent-core` and `pi-ai` 1.4.0, the versions the actor's
[`tools/player_host`](../../tools/player_host/README.md) uses. It has no MCP, no shell and no
coding-agent application. [`tools/curator_host/shadow.py`](../../tools/curator_host/shadow.py) runs it over
sealed traces.

**Install** (project-local, nothing global):
`npm --userconfig /dev/null --cache .cache/npm ci --ignore-scripts --no-audit --no-fund --prefix tools/curator_host`.
Node tests: `cd tools/curator_host && npm test`.

**What a session is.**
- `run.mjs --config FILE` runs in the workspace. The system prompt is
  [`prompt.md`](../../tools/curator_host/prompt.md); the first user message is `brief.md`.
  Both admission and interleaved hygiene use game-neutral instructions and treat facts as
  hypotheses. The host selects the hygiene instructions with
  `SessionConfig.grooming_brief`, pointing to
  [`grooming.md`](../../tools/curator_host/grooming.md) for `session_kind: "hygiene"`
  passes (retired `session_kind: "grooming"` is rejected). The
  [curator contract](../contracts/curator.md#admission-and-hygiene) owns session
  inputs, responsibilities and publication rules. The shadow CLI runs admission sessions
  and refuses retired `--groom`/`--groom-only` flags; live runs use the
  [live curator runner](campaign-run.md#live-knowledge-updates), and inter-session
  consolidation uses the Sleep runner below.
- The frozen configuration is `curator-host/3`: model, effort, `service_tier` (`default` or `flex`),
  optional `text_only` mode (for interleaved hygiene passes, omitting `view_frame` and using zero
  retries), request and wall limits, and image cap (`max_context_images`, up to `16`, with zero
  mid-session image eviction). Its `broker_url` is the loopback capability URL it uses as its only
  endpoint, and it holds no key.
- An interleaved hygiene pass clamps its request output limit to
  `min(host.max_output_tokens, 8,192)`. It sets no dollar cap: its spend is drawn from the shared
  rolling `spend-authorization/3` envelope, which the broker holds and settles. Configurable
  `hygiene` fields in `curator-runner-config/5` are `enabled`, `min_windows: 3`,
  `max_unexamined_steps: 25`, `max_requests: 8`, `wall_seconds: 150` (`120 s` host wall) and
  `max_consecutive_failures: 2`, the defaults of `HygieneSettings` in `harness/curator/runner.py`.
- The host reads its `broker_url` (must be `http://127.0.0.1:<port>/cap/<64 hex>`) from its frozen
  configuration and an `actor_id`. Anything else is refused at start, and telemetry never carries the URL.
- The tools are `list_dir`, `read_file`, `view_frame`, `write_file` (only `submissions/`,
  `drafts/`, `resolutions/`, `scratch/`; no `..`, absolute path or link), `run_workbench` and `finish`.
  The sandbox enforces the same limits, so the host's refusals are a courtesy to the model.
- The host stops after `finish`, the request limit, a provider error, the wall limit or
  context capacity. When the model replies without calling a tool while requests remain,
  the host appends a fixed continuation note at the tail (at most twice) before stopping
  with `ended-without-finish`. A session that ends without `finish` fails.
- A pre-header transport failure or HTTP 502–504 or 520–524 gets at most one retry after one
  second. HTTP 429 gets that same single retry only with a valid `Retry-After` of at
  most 60 seconds (seconds or a canonical HTTP date), unless `x-should-retry: false` suppresses
  it. A broker refusal (`X-Enactive-Broker-Refusal`) is classified before any retry and emitted as
  `broker-refusal` telemetry: `4xx` policy refusals (including `402 broker-closing`) and `503`
  transient admission refusals (`rate-breaker-open`, `concurrency-limit`) end the window cleanly
  without retrying, while `502`/`503`/`504` upstream transport refusals (`upstream-failed`,
  `upstream-unavailable`, `upstream-stall`) use the single bounded gateway retry path. The pinned SDK owns
  the cancellable wait; both attempts and backoff share the original request and wall
  limits. No resources are renewed. OpenRouter documents the
  [server retry instruction](https://openrouter.ai/docs/api_reference/errors-and-debugging#retry-after-header).
- Telemetry is JSON lines on stdout: `host-start`, `request-start`, `request-end` (tokens, cached,
  reasoning and the provider's reported `cost`), `tool-call` (name, ok, duration, bytes, plus
  `error_kind` and bounded `error` on failure), `continuation-note` and
  `host-end`. Failed requests add bounded `failure` diagnostics: a known SDK error signature
  or explicit unknown, stream phase/chunk count and an allowlisted finish reason. Raw HTTP
  error bodies and SDK/provider error messages are not emitted. The SDK consumes error events
  before its callback. The host inspects Flex HTTP 200 streams at the fetch boundary and
  defers the session on a typed SSE rate-limit error (integer code `429` or
  `metadata.error_type: "rate_limit_exceeded"`). It emits
  `failure: { kind: "flex-capacity-deferred", phase: "stream-error" }` and exits with code
  76 if capacity is still unavailable. Live ingestion may retry one HTTP 200 Flex SSE
  rate limit per session when it is the first data event and precedes any model output.
  The live launcher enables this through `CURATOR_LIVE_INGESTION`. The retry replays
  the same body after a cancellable 5–10 second jittered wait, with the original wall
  and request limits. An upstream `x-should-retry: false`, a local spend refusal,
  or insufficient time or request headroom precludes retry. Text-only hygiene retains
  zero retries. The broker records only a safe, allowlisted OpenRouter `error_type` and
  integer error code in the hold's diagnostic, when available ([documented envelope](https://github.com/OpenRouterTeam/docs/blob/main/api_reference/errors-and-debugging.mdx)).
  The first bounded `gen-` reference in streamed metadata is retained once per request as
  `provider-generation` for [read-only billing lookup](https://openrouter.ai/docs/api/api-reference/generations/get-generation),
  even if usage is lost later. The reference is private run metadata, not reported cost or
  proof of billing settlement; a failure before it arrives can still lack a lookup reference.
  Telemetry never carries the token or a header.

**Broker accounting.** The supervisor-owned broker is the only place a curator request is held and
settled, and its accounting lives in the envelope ledger, not in a per-session shutdown record.
- **Hold and settle.** Every request takes a hold from the shared envelope first and settles it
  best-effort: the provider's exact reported cost, else a token estimate (`missing_usage` with
  `estimated-from-tokens`), else a zero `missing_usage` row with a `no-usage` diagnostic. A request
  without usage never revokes the envelope or blocks later requests. A hold that never settles
  (a crashed broker or dropped stream) is freed by `tools.spend_authorization recover`, which leaves
  the envelope in force.
- **Refusals.** A broker refusal returns an `X-Enactive-Broker-Refusal` code (`402` for policy
  refusals such as `reserve-protected`, `spend-reserve-reached`, `broker-revoked` or
  `broker-closing`; `503` with `Retry-After` for transient admission refusals `rate-breaker-open`
  and `concurrency-limit`). The host ends cleanly on `402` policy refusals and `503` transient
  admission refusals without blind 1 s retries, and the runner treats `rate-breaker-open` and
  `concurrency-limit` as transient. A persisted route/lane breaker opens after three failures in
  five minutes.
- **Bounds.** A request body is at most 8 MiB (`MAX_BODY`), the response accounting buffer is capped
  at 32 MiB (`MAX_RESPONSE`), and the broker's output-token and upstream deadlines apply. Exceeding
  the response buffer aborts the request.
- **Client disconnects.** A client disconnect or Pause closes the upstream immediately and settles
  from the usage received. A bounded shutdown does not cancel remote billing or prove every upstream
  handler finished, so unknown exposure is preserved in the ledger rather than inferred from an invoice.
- **Runner stop.** On live broker sessions (`tools/curator_host/live_runner.py`), the adapter emits
  `broker-revoked`, `spend-reservation-refused`, or `cleanup-unconfirmed` as stop reasons (plus
  `flex-capacity-deferred` for non-real-time deferrals). `examined.jsonl` records each session's stop
  reason, `stopped.json` is written when the runner enters state `stopped` to record why it stopped,
  and `status.json` carries current state (including `ended` on a normal closeout/drain) and
  aggregate counts. An ingestion session stops the runner on `broker-revoked`,
  `spend-reservation-refused`, or `cleanup-unconfirmed`; a hygiene pass counts
  `spend-reservation-refused` as a failed hygiene pass (disabling hygiene after
  `hygiene.max_consecutive_failures` consecutive failures, default `2`) and stops the runner only on
  `HARD_STOP_REASONS` (`broker-revoked` and `cleanup-unconfirmed` from the live adapter).

**Two arms; each session pins one provider route with no fallback.**

| Arm | OpenRouter model | Pinned provider | Effort | Recorded base price per MTok (in / out / cache read / cache write) |
| --- | --- | --- | --- | --- |
| `terra` (`default`) | `openai/gpt-6.1-terra` | `openai` (as the actor) | medium | $1 / $5 / $0.05 / $1.25 |
| `terra` (`flex`) | `openai/gpt-6.1-terra` | `openai/flex` (`service_tier: "flex"`, verified 27 Nov 2026) | medium | $0.50 / $2.50 / $0.025 / $0.625 (long-prompt `>= 272k`: $1 / $3.75 / $0.05 / $1.25) |
| `opus` | `anthropic/claude-opus-5.5` | `anthropic` (not yet confirmed against the model's endpoint list) | medium | $4 / $20 / $0.20 / $8 (1-hour tier; 5-minute $5) |

Default reservation and fallback prices are in [`data/curator/openrouter-prices-2026-11-08.json`](../../data/curator/openrouter-prices-2026-11-08.json)
(`curator-prices/1`), read from OpenRouter's public model list (the file names the fetch date).
The `terra` (`flex`) rates listed above come from OpenRouter's public
[`openai/gpt-6.1-terra` endpoints card](https://openrouter.ai/api/v1/models/openai/gpt-6.1-terra/endpoints)
(queried 27 November 2026). The loader validates finite, nonnegative decimal-string rates and keeps
the base rates and any recorded `long_prompt` tier separately. The broker reserves conservatively at
the `default` price file's highest tier reachable by the request's prompt-token bound (on Terra:
`$1 / $5 / $0.05 / $1.25` per MTok below `272,000` tokens, and `$2 / $7.50 / $0.10 / $2.50` per
MTok at or above `272,000` tokens), and missing-cost fallback estimates from the response's actual token usage at the tier matching
its prompt tokens; when usage itself is absent, the broker records a zero-dollar `missing_usage`
row (`spend-authorization/3`), leaving the actual charge unknown rather than estimating from the
worst reachable tier. Reported actual fees remain
authoritative; old receipts are not repriced. The [#1047 `flex` probe](../acceptance/2026-11-27-flex-tier-probe-1047.md)
confirmed on 27 November 2026 that pinned `openai/flex` with `service_tier: "flex"` applies `flex`
on `20/20` base-tier (`< 272,000` prompt-token) requests and settles at exact `0.5000×` of `default`
rates (`$0.0000000` discrepancy, including `$0.625/M` cache writes; the long-prompt `flex` tier was
not exercised). Opus has no separate long-prompt tier, so its bounds equal its base row. Its
reasoning is mandatory and its listed default effort is high; `--effort` overrides.

Both arms use a 262,144-token comparison preset. The host checks the previous response's prompt
usage plus the output allowance before sending the next request; it does not tokenize the newly
appended messages. A tool result can therefore push one request beyond that preset and Terra's
272,000-token pricing threshold before the following check stops the session. The bounds include
that tier; the preset is not a hard pre-request token limit. The price file's `long_prompt_note`
states the same beside the rates.

**What differs from the actor's route.** The broker forwards a fixed field list, so the curator's
route sets `maxTokensField: max_completion_tokens` (the actor uses `max_tokens`); the curator route
refuses `max_tokens`. The curator explicitly requests its configured `service_tier` (`default` or
`flex`) via the pinned SDK's `onPayload` hook, records `requested_service_tier` at host start and
`applied_service_tier` per response, and the broker refuses an omitted or unlisted tier (default
upstream timeout `>= 960 s` accommodates `flex` queueing; upstream `flex` `429` capacity responses
yield exit code `76` for runner backoff). OpenRouter can fill an omitted tier from a
[workspace default](https://openrouter.ai/docs/guides/features/service-tiers#workspace-default-service-tier),
so a request that omitted the tier does not establish its applied tier. Requests and failures
recorded without the explicit tier retain their original provenance
([recovery amendment of the curator memory study](../design/curator-memory-study-protocol-revised.md#owner-gated-robustness-recovery-amendment)),
and scientific use requires an approved runtime freeze that includes the explicit tier.
Nothing else Pi sends may be refused: the broker allowlist and the ledger's refusal records are the check
(the [#454 record](../acceptance/2026-11-08-curator-shadow-454.md#isolation) holds the runs' result).

**Live route escalation.** A fresh session uses `curator-runner-config/5`, with
`flex_escalation` omitted or `null` by default. On a Flex-capable arm with the
Flex tier and its automatic provider pin, set `"flex_escalation": {}` to opt in.
The three closed keys let the operator set the deferral threshold (`after_deferrals`,
default 3) and shorten the cooldown (`cooldown_windows` and `cooldown_seconds`,
default and maximum 2 and 600). Each escalated session freezes the arm's
`default` route. This includes eligible interleaved hygiene.
[Live runner configuration](../contracts/curator.md#live-runner-configuration)

**Flex capacity deferral.** The host, not the broker, recognizes a Flex capacity limit: an HTTP 200 SSE
response whose first and only data event is a typed rate limit (integer code `429` or
`metadata.error_type: "rate_limit_exceeded"`) with no choices, delta, content or tool calls ends the
session with `flex-capacity-deferred` and exit code `76`. The broker settles that response like any
other, by its reported usage or a diagnosed `missing_usage` row; there is no reservation release, no
per-session or per-admission release allowance and no ledger-recovered count
([R-OVERSPEND](../risks.md#operating-risks)).

**Tool roots.** Node is a Homebrew build linked against about twenty kegs through
`/opt/homebrew/opt/<name>` links. The tool roots are the node keg, each keg its libraries live in
(read from `otool -L`), `/opt/homebrew/opt` (links only), the directory holding the frozen
configuration, and the Python base prefix for the workbench. From the host package the roots are
only `host.mjs`, `run.mjs`, `workspace-tools.mjs`, `prompt.md`, `package.json`, `node_modules` and
`launch.py` (`HOST_READABLE` in `tools/curator_host/runtime.py`), each as its own root, plus two
single-file roots for shared contract constants: `web/app/contracts.js` and `web/package.json`
(which Node reads to select ES module format; nothing else under `web/` is readable). The runner,
report, providers and any `__pycache__` beside them are not readable by the curator; `launch.py`
is the only Python file the sandbox's own argv runs. Two facts about running node under the
profile:
- **`OPENSSL_CONF=/dev/null`.** Node reads `/opt/homebrew/etc/openssl@4/openssl.cnf` at start and
  aborts when the profile refuses it. The host speaks plain http to the loopback broker, so no
  configuration is needed.
- **`launch.py`.** Node aborts at start when its standard output is a file the profile does not
  let it read (it calls `fstat` on descriptors 0 to 2, and the session record's `host-output.log`
  is outside the profile). A pipe is accepted. The sandbox argv is therefore
  `python -I launch.py <node> run.mjs --config FILE`, which relays node's output into the log. A
  sandbox that allowed metadata on its own output file would remove the relay.

The host's [observed footprint](../acceptance/2026-11-08-moved-measurements.md#curator-hosts-versions-footprint-and-body-limit)
is recorded; it leaves no surviving process. The check is the escape suite
(`tests/curator_adversary.py` through `tests/test_curator_sandbox.py`) run with these roots in
the layout; the [#454 record](../acceptance/2026-11-08-curator-shadow-454.md#isolation) holds its last result.

**Image cap, byte budget and cache stability.** On every attempt, the broker computes a full-request hold against the shared rolling envelope, counting each inline image as a bounded number of input tokens (`IMAGE_TOKENS`), not its base64 bytes, at the arm's highest reachable input price.
The host enforces a hard per-session cap of `--max-context-images` (default `16`) and a pre-append
serialized request-body guard (`REQUEST_BODY_BUDGET_BYTES = 7,500,000`, below the broker's 8 MiB
`MAX_BODY`), plus exact pixel-hash duplicate short-circuiting. Mid-session image eviction is
removed: once the image or byte cap is reached, additional `view_frame` requests return text-only
pointers so earlier images and the prompt-cache prefix stay byte-for-byte intact.
- **Reservation.** Pinned-route Terra 960×640 PNG frames (`PNG_960X640_PREFIX`) reserve
  `TERRA_FRAME_TOKENS` (3,000) input tokens at the request's reachable tier (`$0.06` per request at
  16 frames in the base cache-write tier, or `$0.12` in the long-prompt tier, before text or
  output) on both `openai` and `openai/flex`. Non-standard images, other models, or unpinned routes
  reserve `IMAGE_TOKENS` (10,000) at the highest reachable input price (`$1.28` at 16 images on
  Opus).
- **Body size.** The largest of the 1,932 frames in the sealed `397-seven-day` study (the
  [#397 lineage](../acceptance/2026-11-07-seven-day-397.md)) is 322,175 bytes, or 429,568 as
  base64, a design input. Sixteen such frames stay under the `7,500,000`-byte pre-append guard and
  the broker's 8 MiB request limit (`MAX_BODY`).

**Cache stability.** A prompt cache only helps when each request extends the last
byte for byte, so:
- **Affinity.** The broker derives one affinity value per session and lane (`session_affinity` in
  `tools/spend_broker.py`) and sets it on every request to a provider that has an affinity header. It is
  independent of the capability token, and the host's own header is never forwarded.
- **Budget note.** Each request ends with a new budget note.
  - **Kept in place.** Earlier notes stay in the history, unchanged, where they were first sent. A
    retry resends the same body below the note step, so it adds no note. Each request therefore
    extends the previous one byte for byte,
    which the provider's cache needs; replacing the note on every request defeats it
    ([#489 record](../acceptance/2026-11-08-context-stability-489.md#follow-up-the-cause-found)).
  - **Time.** The note includes the time used against the wall-clock limit, and warns past half and
    four fifths of it.
  - **Phase.** Request count (and text-only mode, which closes reading tools four requests before
    `maxRequests`) sets the phase that refuses reading tools; wall-clock time only warns.
  - **Context.** Once the prompt passes three quarters of the context window, every later note
    includes a context warning with the room left, before the capacity stop.
- **Proof.** All checks run with no provider call.
  - **Host tests.** The request-serialization tests in `tools/curator_host/test/host.test.mjs` check
    the prefix (notes included), the latest note and eviction.
  - **Broker test.** `tests/test_curator_openrouter.py` checks the affinity header the broker sets.
- **Note size.** Each note is about 40–80 tokens, so 120 requests add up to about 10k tokens,
  about 4% of the window, most of it read from the cache
  ([#489 record](../acceptance/2026-11-08-context-stability-489.md)).

## Claude Code and Codex CLI curator host rules

These rules apply to the Claude Code and Codex CLI hosts and exclude the Pi host.

- **Binaries.** Both are single native binaries linking only system libraries:
  `claude` under `~/.local/share/claude/versions/` and `codex` under the Homebrew Caskroom. The profile allows reads of the one binary each session uses.
- **Inner sandboxes stay off.** A nested `sandbox-exec` fails, so the outer profile is
  the only enforcement.
- **Version drift.** Each session records the host version and binary hash. After any
  update, re-run the probe and the escape suite.

## What the sandbox bounds

Editorial proposals go in `resolutions/hint-resolutions.json`. The
[editorial contract](../contracts/curator.md#hint-resolutions-and-delayed-outcomes)
defines close-out validation, the repository's state files and the bounded
mirrors read by the spectator.

These bounds apply to every host. The supervisor in
[`harness/curator/sandbox.py`](../../harness/curator/sandbox.py) checks them ten times a second
and stops the session's whole process tree when one is passed. The reason is
`lifecycle.stopped` in the session record and `sandbox.stopped` in a shadow summary.

| Bound | Default | Stop reason |
| --- | --- | --- |
| Resident memory of the session's process tree | 2 GiB | `memory limit` |
| Size of the session's own files: the workspace's `submissions/`, `drafts/`, `resolutions/` and `scratch/`, and its fresh home | 1 GiB | `disk limit` |
| Processes in the tree | 64 | `process limit` |
| Wall-clock time | 600 s for a session; the shadow runner passes `--wall-seconds` (default 1,800) | `wall-clock limit` |

The kernel also limits each process to 1,800 CPU seconds, 64 MiB per file and 256 open files.

**Disk: the session's own files and nothing else.**
- **Bounded.** The supervisor totals the allocated size of every file under the directories
  the profile lets the session write, without following links. The largest total seen is
  `provenance.peak_disk_bytes` in the session record. A tree it cannot measure, such as an
  unreadable directory or an over-long path, stops the session as `disk unmeasurable`.
- **Not bounded: the rest of the disk.** The sandbox does not read the volume's free space.
  Other programs' disk use does not stop a session, and the sandbox does not protect the
  disk from them. A disk that something else fills reaches a session only as failed writes,
  its own or the runner's.
- **Not counted.** A file the session deletes while holding it open keeps its space until
  the process ends, and the total does not see it; only the per-file and open-file limits
  bound it. The session's output log is in the session record, outside the workspace, under
  the per-file limit alone. Between two checks a session can pass the bound by what it
  writes in a tenth of a second.

<a id="post-admission-boundary-grooming"></a>

## Inter-session Sleep consolidation

Sleep consolidates rolling closed Wake segments of the session that holds the lineage's
active launch claim, producing or pruning lineage-pinned `operational-notes/2` records.
Each run claims one disjoint segment `{session, op_seq_range, attempt_range}`: operations
strictly below the store's `settled_through` (through it once the store is sealed), read
in short bounded pages, and the foreground attempts before the host's attempt frontier.
Boundary grooming (`tools/curator_host/groom.py`, `curator-boundary-grooming/2`),
`shadow.py --groom`/`--groom-only`, live `session_kind: "grooming"` and the retired
admission-list Sleep runner (`--runs RUN [RUN ...] --out OUT`) are gone; live interleaved
`hygiene` stays intact.

```sh
.venv/bin/python -m tools.curator_host.sleep --world WORLD --lineage LINEAGE \
  --run RUN --session SESSION [--evidence-dir RUN/actors] [--out PATH] \
  [--broker-url URL --model MODEL [--service-tier default|flex]] \
  [--candidate-notes FILE] [--runtime-root PATH]
```

- `RUN` is the session's store directory and `SESSION` its 32-hex session ID; the lineage
  head must hold an active launch claim for that session.
- `--evidence-dir` names the actor directory containing `actor-N/host.jsonl` (default
  `RUN/actors`). The worker derives the closed operation-to-attempt frontier and verified
  Wake observations directly from the settled store and incremental host-log byte offsets.
- `--out` writes the bounded `sleep-consolidation/2` summary JSON (default:
  `sleep-summary.json` in the lineage Sleep directory).
- A model-backed attempt needs `--broker-url` and `--model`. The model call goes through
  the supervisor's loopback spend broker, which charges the shared
  `spend-authorization/3` envelope under `lane: "sleep"`. The Sleep worker holds no
  provider key and no game or lineage lock while the model runs. Broker revocation or
  refusal ends the segment terminally without retrying.
- The model answers only a strict JSON Schema `sleep_proposal` (OpenRouter
  `response_format` with `strict: true`): `evidence_resolved`, `upserts` (`id`, `polarity`,
  `authority_tier`, `precondition`, `guidance`, `source_id`, `provenance`) and `prunes`
  (`id`, `source_id`, `provenance`). The host materializes that delta into the closed
  `notes`, `prunes`, `evidence_resolved` gate envelope: it copies every seed field and the
  rejection ledger, sets revisions, builds each `temporal_anchor` from the cited supplied
  observation, sets `model_id` and computes `token_count`. Citations must name a source the
  packet supplied as citable; any other source is refused as `unverified_source`. A reply
  off the schema fails the attempt as `sleep_model_failed`, and a pre-header socket timeout
  fails as `sleep_model_transport_timeout`; both retain the conservative token reservation and
  release the segment.
- Supervised model work uses the `sleep` broker capability (`private/sleep-broker-url`) bound to
  the non-Flex `player` route (omitted when the player route does not admit `/api/v1/chat/completions`),
  so `--model` must match the player route's priced model id. The CLI sets the HTTP socket timeout
  to `max(120, route.request_timeout_seconds + 30)` seconds so it never times out ahead of the
  route's broker deadline.
- The prompt packet lists the active records, citable grounded `observations`, and ungrounded
  `context` frames. Its at most 32 entries are sampled across the segment's sorted
  observations subject to the RSI budget (requiring at least one grounded observation
  and a completion allowance to fit), alternating distinct mechanical and fallible evidence.
- `--candidate-notes FILE` gates and publishes a prepared closed `notes`, `prunes`,
  `evidence_resolved` JSON envelope with no model call and `$0` spend, for deterministic
  offline verification.
- The CLI validates its mode and parses `--candidate-notes` before claiming any Wake segment:
  supplying neither (`--broker-url` + `--model`) nor `--candidate-notes` exits with status `2`
  without creating a segment or taking a lease.

Per-session state (claimed segments, leases, incremental host offsets, and cumulative
Wake and Sleep token totals) lives in a bounded SQLite WAL database at
`.runtime/lineages/<lineage_key>/sleep/<session>/sleep-state.sqlite3`, which recovers
expired or interrupted claims transactionally on restart. A computer tool result that
is a `player-error/2` refusal with `submission: "none"` names no stored operation, so it
never holds a Wake batch open; a submitted, uncertain or unsettled operation does. A
persisted `operational-notes/2` revision is at most 262,144 bytes; the publisher, Sleep's
reader and the player-host startup reader refuse a larger file. Before dispatching a model call,
admission checks the estimated attempt bound against remaining `RSI Tax < 5%` headroom
(`floor((W - 1) / 20)` over foreground Wake tokens `W`) and abstains if it would not fit;
after the call returns, reported tokens are booked into cumulative Sleep usage across
attempts, retries and rejections even on overshoot, and publication is rejected
(`rsi_tax_exceeded`) if cumulative Sleep tokens exceed that budget. Each publication is the six-field
`operational-notes-head/1` compare-and-swap; it never mutates the claimed parent checkpoint
in `lineage-head/3`. A worker that returns after close-out, a successor launch or Pause is
refused by that compare-and-swap.

The command prints the disposition (`published`, `abstained`, `rejected` or `failed`) with
its reason or Sleep ID, then the claimed `wake_segment` as JSON. Exit `0` reports
`published`, `abstained` or no closed segment. Exit `1` reports `rejected` or `failed`.
Exit `2` reports a preflight refusal. The `sleep-consolidation/2` summary that
`Sleep.consolidate` returns holds the following fields:

- `sleep_id`, `session`, `lineage_key` and `wake_segment`.
- The notes compare-and-swap: `notes_base`, `notes_cursor_before` and `notes_sha256`.
- `pinned_inputs_sha256` and the deterministic source-anchor and prune `gate` outcome.
- `tokens`: Sleep attempt, retry and rejection totals, foreground Wake tokens with
  completeness flags, and the `RSI Tax` budget.
- `started_wall` and `ended_wall`.

A summary refused before Sleep began has no `sleep_id` and no `tokens`. The viewer shows
one such summary with `--sleep-consolidation FILE`
([spectator contract](../contracts/spectator-view.md#host-telemetry-and-curator-spend)).

## Zero-spend Sleep and hygiene verification

`tests/test_operational_notes.py` and `tests/test_sleep_consolidation.py` verify
`operational-notes/2` validation, `<= 2,048`-token bounds, non-operator `authority_tier`
enforcement, Wake-boundary fenced prompt rendering, frozen-manifest hash checks, `RSI Tax`
budget boundaries, offline Wake Error Token Density unique joins and incomplete-coverage
suppression, deterministic source-anchor and prune probes, bounded rejection
ledgers, and loopback `lane: "sleep"` spend settlement at `$0`.
`tests/test_curator_host.py`, `tests/test_curator_runner.py`, and
`tests/test_live_path_dress_rehearsal.py` cover the real Node host, broker, gate, live
interleaved `hygiene`, Seatbelt sandbox, planned tail drain, and the `sleep-consolidation/2` spectator
projection using loopback fixtures and no real credentials. Native host unit tests run
with `npm test` in `tools/curator_host`. No paid run or store-size measurement is implied.
