---
owner: maintainer
review_trigger: Responsibility, supported behavior, interfaces or qualification change
status: active
---

# Bounded player host activation

A deciding player runs only in the player host adapter frozen by its package, under
the [player host contract](../contracts/player-host.md). The current adapter is the
[Pi host](../../tools/player_host/README.md); install its locked project-local
dependencies through [setup](../setup.md#install-the-generic-gameplay-host). Activate a
host only through the [finite campaign custodian](campaign-run.md), not an old
mission-driver CLI. Freeze the Pi adapter as
`"host": {"argv": ["ABSOLUTE_EXISTING_NODE_EXECUTABLE", "ABSOLUTE_PROJECT_ROOT/tools/player_host/run.mjs"]}`.

The selected finite configuration is OpenRouter / pinned OpenAI provider /
`openai/gpt-6.1-terra`, medium effort, under the
[owner's decision of 16 November 2026](../decisions/owner-decisions.md#current-player-model-and-effort-stay). Freeze the verified
full endpoint tag and supported parameters in `route.json`. For a package that
declares same-model failover, freeze both verified endpoint tags in primary-first
order and record rates for each endpoint using the
[adapter's routing policy](../../tools/player_host/README.md#openrouter-endpoint-routing).
The current campaign accepts the explicit default
service tier. Configuration metadata/prices are not invoice, quality or latency
attestation. New live calls remain bounded by the shared rolling
`spend-authorization/4` envelope and the package's storage and recovery policy.

The package freezes `route.json` (`player-host/20`), `delivered-knowledge.json`, `source-index.json`,
`working-state.json`, `mcp-template.json`, `context.txt` and `prompt.txt`, with the bound target
descriptor carried in `manifest.json` (`campaign-run/20`). The route declares explicit model
text/image capabilities, context/output capacities, effort mapping, costs, request
timeout, loopback `broker_url`,
`service_tier`, `endpoint_costs`, image peak (`max_context_images`), eviction block (`context_image_block`) and
required `context_reserve_tokens` (at least `maxTokens`, below `contextWindow`).
The `player-host/20` route validator rejects obsolete per-admission spend fields (`spend_limit_usd`, `unpriced_request_usd`) and credential-variable fields.
Set `context_cut` to `null` to disable cuts, or supply the closed object
with `high_mark`, `low_mark` and `min_free`. The marks count tokens above the
briefing and `min_free` is the minimum number of turns a cut must free.
Keep the peak within the provider's image limit. For coverage-gated cuts on a route
that admits 59 images, use 59/20 to arm compaction above 39 active images and target
19 at a covered cut. A 30/10 route uses 20 and 10 respectively. A 39/20 route has a
single block of headroom from its 39-image trigger to its 19-image target. Follow the
[campaign route-selection procedure](campaign-run.md#construct-a-package).
Use a project Python with Pillow and WebP support to enable the
[lossless wire projection](#lossless-webp-wire-projection). The host keeps the
source PNG when the helper or codec is unavailable.
Pi sends a per-session `x-session-id` affinity value on the OpenRouter route. The host's
[request-stability rules](../contracts/player-host.md#request-stability-and-tail-notices)
govern the rest.
The [host reference](../../tools/player_host/README.md) owns exact closed fields.
Unsupported route and player-view configurations are rejected as executable inputs.

### Campaign price coverage

For supervised OpenRouter `openai/gpt-6.1-terra` requests the
[adapter](../../tools/curator_host/providers.py) checks the base rates
against the [shared tier table](../../data/curator/openrouter-prices-2026-11-08.json)
at broker construction. Both player endpoint rows must match when present.
The player uses explicit `default` on `openai`, `azure` or their ordered pair.
The curator uses the same table, including the long tier, even on Flex.
It pins one tag, `openai` or `azure` for default and `openai/flex` or
`openai` for Flex. The broker rejects a mismatched request tier or routing, or a
different curator price schedule for this model.

Hosts cannot supply plugins. After validation the broker adds
`"plugins":[{"id":"web","enabled":false}]` to each supervised Terra request,
including curator escalation and hygiene. This [disables inherited web search](https://openrouter.ai/docs/guides/features/plugins#disabling-a-default-plugin)
when the workspace permits overrides. It leaves messages and function tools intact.

The broker holds the cost of **1,050,000 prompt tokens** plus the requested
completion limit (at most 128,000), allowing every prompt token to cost
as much as the most expensive input or cache class. This uses the whole
advertised context even on short requests. Body bytes, image dimensions,
host estimates and cut targets do not determine billed tokens. Holds can
trigger early finish-up or prevent another attempt. Reported charges and
[missing-cost accounting](campaign-run.md#provider-reported-cost) remain
separate. The host's flat estimate can understate a long request.

At freeze, compare every eligible variant, tier, token limit and fee against
the [Terra endpoint listing](https://openrouter.ai/api/v1/models/openai/gpt-6.1-terra/endpoints)
or the matching challenger endpoint listing (`mistralai/mistral-5-flash`, `anthropic/claude-haiku-5.5`,
`google/gemini-helium`, `google/gemini-4-hydrogen`, or `moonshotai/kimi-k3.2-flash`)
and the exact source. All five pinned OpenRouter challenger routes enforce `allow_fallbacks: false`,
`require_parameters: true`, explicit `service_tier: "default"`, `maxTokensField: "max_tokens"` (rejecting
`max_completion_tokens`), `endpoint_costs: null`, caller-plugin rejection, and broker-injected
`"plugins":[{"id":"web","enabled":false}]`, holding their full context window plus requested output:

- `mistralai/mistral-5-flash` ([endpoints](https://openrouter.ai/api/v1/models/mistralai/mistral-5-flash/endpoints)): pins `only`/`order: ["mistral/zdr"]`, frozen rates `$0.21 / $0.60 / r:$0.025 / w:$0.21`, bounds `1,048,576` context / `262,144` max output (`$0.23003136` hold at `16,384` output).
- `anthropic/claude-haiku-5.5` ([endpoints](https://openrouter.ai/api/v1/models/anthropic/claude-haiku-5.5/endpoints)): pins `only`/`order: ["anthropic"]`, frozen base rates `$0.10 / $0.50 / r:$0.01 / w:$0.20` and `>= 100,000`-token long-prompt tier `$0.50 / $2.50 / r:$0.05 / w:$1.00`, bounds `1,000,000` context / `128,000` max output (`$1.04096` hold at `16,384` output, reserving at the long-prompt tier).
- `google/gemini-helium` ([endpoints](https://openrouter.ai/api/v1/models/google/gemini-helium/endpoints)) and `google/gemini-4-hydrogen` ([endpoints](https://openrouter.ai/api/v1/models/google/gemini-4-hydrogen/endpoints)): pin `only`/`order: ["google-ai-studio"]`, frozen rates `$1.50 / $7.50 / r:$0.075 / w:$1.875`, bounds `1,048,576` context / `65,536` max output (`$2.08896` hold each at `16,384` output).
- `moonshotai/kimi-k3.2-flash` ([endpoints](https://openrouter.ai/api/v1/models/moonshotai/kimi-k3.2-flash/endpoints)): pins `only`/`order: ["fireworks"]`, frozen rates `$0.30 / $1.20 / r:$0.006 / w:$0.30`, bounds `1,048,576` context / `943,718` max output (`$0.3342336` hold at `16,384` output).

Check [routing](https://openrouter.ai/docs/guides/routing/provider-selection)
and [tier selection](https://openrouter.ai/docs/guides/features/service-tiers).
For each credential in use, establish the following at freeze and on Resume.

- Match the [current key](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-api-key)
  workspace ID privately to the settings being inspected. Check model access,
  regions, provider restrictions and allowed tiers. Use the same credential
  resolution as supervision. Keep keys, account identifiers, raw responses
  and billing details out of the evidence.
- Check plan entitlements, private grants, routing overrides, shadow copies
  and [BYOK](https://openrouter.ai/docs/guides/overview/auth/byok) integrations.
  No private or BYOK path may apply. A public price match, zero past BYOK
  usage or an off BYOK-only switch cannot establish this.
- Verify Web Search **Prevent overrides** is off. Check workspace plugins,
  guardrails, classifiers and other automatic services for extra billing.
  A permitted server tool needs a request that enables it. Verify the host
  and broker still exclude it. Separate [credit purchase fees](https://openrouter.ai/pricing)
  from request charges. Usage can trigger an owner-managed automatic
  purchase outside the usage ceiling. Address it separately in the
  funding decision. Purchases grant no run allowance.

Stop on an unknown or uncovered path, changed
rates or an unexplained charge above a hold. At closeout before any
Resume, the operator checks `diagnostic_json` for `above_hold` in
`python -m tools.spend_authorization status AUTHORIZATION --include-holds`.
The flag records a breach of the assumed bound. It does not itself
stop dispatch or veto ledger admission. Reconcile it and re-establish
coverage before continuing. These C-SPEND checks cost a workspace and route
comparison per admission and a hold inspection at closeout (R-OVERSPEND). They cannot
guarantee provider behavior or replace the owner's hard cap. Other models
and direct routes need their own coverage evidence.

### Lossless WebP wire projection

The host transcodes eligible canonical PNG frames (`>= 1,024` bytes, 8-bit RGB/RGBA)
to lossless WebP (`data:image/webp;base64,...`) on the request wire only, keeping
canonical PNG bytes, SHA-256 digests, and click coordinates authoritative on disk
(`ADR 006`). Checked on 12 December 2026 (`$0.00` verification, no live probe spent):

- **OpenRouter multimodal overview** (`https://openrouter.ai/docs/guides/overview/multimodal/overview`): documents `image/webp` base64 data URLs alongside PNG, JPEG, and GIF.
- **OpenAI Images and Vision** (`https://developers.openai.com/api/docs/guides/images-vision`): documents static `.webp` inputs and `data:image/webp;base64,...` data URLs.
- **Azure OpenAI Vision Chat Completions** (`https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/gpt-with-vision`): documents `.webp` and base64 data URLs on vision chat deployments.
- **DeepInfra Vision Chat Completions** (`https://docs.deepinfra.com/chat/vision`): documents `webp` alongside `jpg` and `png` via base64 data URLs.
- **Local codec & broker checks:** `harness/curator/proxy.py` allowlists `image/webp`, and local Pillow (`libwebp 1.6.0`) verified `5,870/5,870` sealed Attempt 4 frames pixel-identical RGBA (`38.27%` PNG byte reduction, `36.91%` request-body reduction in [Attempt 4 visual compaction benchmark](../acceptance/2026-12-12-attempt-4-visual-compaction-and-transcoding-benchmark-1328.md)). Live TTFB and live serving-route confirmation remain for the next Stage 2 run ([#1339](https://github.com/CVX-Hull/enactive/issues/1339)).

The driver creates each actor's `player-adapter/2`, explicit MCP table, fixed
context, ongoing-objective/knowledge prompt, starting `working-state.json`,
`source-availability.json` (the custodian's `player-source-availability/1` projection of which frozen Board source pins are indexed and still retained), the one-time `opening.txt`, and `player-host-inputs/10` hashes.
With [live knowledge updates](campaign-run.md#live-knowledge-updates) it also passes
`--knowledge-updates`, and a successor starts from the latest version adopted in the
run ([host contract](../contracts/player-host.md#a-newer-version-during-play)).
The same list carries verified `coverage-update-entry/1` records after the named
version is adopted. Once the driver sees a restore, it seeds each successor's
list with the invalidation before the host starts.
Spend envelopes, finish-up reserves and recovery breakers remain outside player context. Pi loads no coding-agent
shell/file tools, personal settings, resource discovery or resumed history.
Every actor starts fresh under the same `campaign-run/20` custody lease.
The driver rewrites each actor's frozen `route.json` with the supervisor-issued loopback
`broker_url`. There is no per-actor dollar limit,
wall-clock deadline or actor-count ceiling: the supervisor-owned spend broker enforces the shared
rolling `spend-authorization/4` envelope and finish-up reserve per request. The
[request-stability contract](../contracts/player-host.md#request-stability-and-tail-notices)
defines which request fields stay fixed across actors and how images are omitted.
Handoff can seal any active actor and start a successor while the lease is healthy and not
stopping. A verified pre-dispatch abort can also start a fresh actor on the frozen route within
the package's rolling `recovery` breakers. The driver
retains the failed settlement and recovery provenance ([adapter selection](../contracts/player-host.md#adapter-selection),
[isolation](../contracts/player-host.md#isolation)).

Only the supervisor-owned loopback [spend broker](../../tools/spend_broker.py) holds provider
credentials. The driver starts each player host with an explicit minimal environment (`PATH` and
`LANG` only) and supplies scoped loopback capability URLs in `route.json`, never a raw key. Keep
keys out of files, argv, configured headers, URLs, and the MCP and native children. The host
rejects ambient SDK logging and header configuration. Leave global profiles untouched during
dedicated child cleanup.

Keep host stdin open through settlement and retain command intent before writing
as specified in the [external control contract](../contracts/player-host.md#external-control).

The adapter uses its maintained steering and turn hooks for finish-up,
pending-call suppression and direct finish settlement. The
[settlement contract](../contracts/player-host.md#settlement-and-handoff) defines
the `player_finish` signal and when the host accepts it. Forecast ending capacity
using the [campaign reserve procedure](campaign-run.md#ending-reserve-and-external-stop).

The adapter uses `estimateContextTokens` for the maintained estimate in the
[context-pressure rules](../contracts/player-host.md#route-envelope).

The host serializes tools. A successor needs no game save. The
[custody contract](../contracts/computer-control.md#computer-operations-and-custody)
defines handoff settlement and verified succession within the original limits.

Read host JSONL using the [telemetry contract](../contracts/player-host-telemetry.md#telemetry).
Forecast attempts using the [route's retry rules](../contracts/player-host.md#route-envelope).
Use the [spend contract](../contracts/player-host.md#spend) to read the subtotal
and interpret trace completeness. An incomplete trace retains the observed counts.
The host leaves tool rereads to the player and stops before inference if the
protected current image group is oversized.

A direct `player_finish` yields `player_task_complete_unassessed`,
`player_cannot_continue_unassessed` or `player_external_stop_complete_unassessed`.
Use the custodian's receipt to check normal native exit, owned absence and
authority revocation. Assess gameplay outcomes against their own evidence. The
player owns save and success claims. The
[production report](../acceptance/2026-10-29-computer-control.md) records bounded
useful play, program/knowledge/succession and Save/reload/normal ending evidence.
Whole-player cadence, causal learning and independent survival remain unqualified.

Use the current [player journal](../contracts/player-ports.md#player-journal)
for attached sessions. The host advertises optional `about` and `kind` on
`player_hint`. See the [player guide](../player-guide.md#calls-and-returned-evidence) for use.

## Install and test the adapter

From `tools/player_host/`, install and test with project-local dependencies:

```sh
npm --userconfig /dev/null --cache ../../.runtime/cache/npm ci --ignore-scripts --no-audit --no-fund
ENACTIVE_TEST_PYTHON=/absolute/project/.venv/bin/python npm test
```

Node >=22.19.0 and the repository's Python environment with MCP 2.x are required.
The tests invoke actual Pi provider serialization against synthetic SSE and local
HTTP fixtures, and official Python MCP servers (the shared double is
`tests/fixtures/player_host_mcp.py`), including current production
schema discovery. The adapter-agnostic contract suite
(`tests/test_player_host_contract.py`) drives this runner only through its argv,
files, environment and exit status; `tests/test_player_host_adapter.py` runs these
Node tests from pytest. They make no inference calls and start no game. Reported sample
timings include fixture process startup and cleanup; they do not measure model
latency, gameplay competence or a hardware-independent performance threshold.
The in-flight tool-deadline case uses a controlled Node timeout clock only after
observing actual fixture tool start; startup/signal cases and outer watchdogs
retain real time, and all cases retain actual child-closure assertions.

`node --test` runs each `test/*.test.mjs` file in its own process, several at a
time, and the cases inside one file one after another. Almost all the time is
Python MCP child startup, so the `runHost` cases are divided by responsibility
(route configuration, context projection, tool dispatch, provider requests, MCP
connection, the three retry files, control and finish, handoff) and share the
route, provider responses and `scenario` runner in `test/host-scenario.mjs`. Add
a case to the file that owns its responsibility, or to a new descriptively named
file, rather than growing one file until it sets the suite's wall time. Each
host run starts its own child in a fresh temporary directory, so the files share
no state.

## Validate and run from the project root

The runner requires a leading mode word. `validate` checks the route and MCP
table offline and exits zero only if both are accepted, writing nothing to stdout:

```sh
node tools/player_host/run.mjs validate \
  --config FROZEN/route.json --mcp-config FROZEN/mcp-template.json \
  --model MODEL --effort EFFORT
```

`run` hosts one actor. The driver invokes:

```sh
node tools/player_host/run.mjs run \
  --config ACTOR/route.json \
  --mcp-config ACTOR/mcp.json \
  --context ACTOR/context.txt --prompt ACTOR/prompt.txt \
  --delivered-knowledge ACTOR/delivered-knowledge.json \
  --working-state ACTOR/working-state.json \
  --working-state-out ACTOR/working-state-final.json \
  --inputs-manifest ACTOR/frozen.json \
  --session SESSION_32HEX --actor-id ACTOR_ID \
  --model MODEL --pending-control-id none --effort EFFORT \
  -o ACTOR/player-final.txt
```

The driver freezes the supervisor-issued `broker_url` in `ACTOR/route.json`. It verifies the final plan digest for handoff or
finish before using the output. See the
[lifecycle transaction](../contracts/player-host.md#settlement-and-handoff).

The driver passes `--source-availability ACTOR/source-availability.json`. In a run with
[live knowledge updates](campaign-run.md#live-knowledge-updates), it also passes
`--knowledge-updates ACTOR/knowledge-updates.jsonl`.

[Operations index](../runbook.md).

### Recovering a pre-dispatch abort

The driver can carry the plan into a new actor on the original lease after an
accounted `provider-error`, `request-timeout` or `incomplete-provider-stream`, or
an `upstream-stall` with a verified pre-dispatch refusal on the terminal request. It
checks paired tool starts/results, rejects uncertainty or executable arguments in
the terminal abort, verifies old host and MCP group absence, and requires the
retired writer, fully receipted lease and live native process. Every committed plan
file must match its telemetry version and digest. With zero commit events, the
driver carries the verified opening plan. The failed actor's exact settlement stays
in its own receipt, and the campaign records recovery and successor provenance.
The successor's opening notice identifies the verified pre-dispatch abort recovery,
the carried working state and zero pending uncertain operations.

Recovery is bounded by the package's rolling `recovery` breakers (`consecutive_failures`,
`failures_per_hour`, and `backoff_seconds`), with no per-admission dollar or wall-clock
floor; a successful foreground response (`stop_reason` in `stop`, `toolUse`, or `length`,
regardless of whether pricing was returned) or an accepted handoff resets the consecutive
failure counter. If finish-up is already pending when the recovery decision is evaluated,
recovery is refused and the driver ends; if finish-up arrives during the recovery backoff
wait, the wait ends early and a successor actor may still launch for the remaining finish-up
grace. The driver checks Pause during backoff and again before launch. An already sealed
handoff can carry a pending stop ID.
