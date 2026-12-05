---
owner: harness maintainer
review_trigger: Responsibility, supported behavior, interfaces or qualification change
status: active
---

# Continuous custody lease

One [campaign custodian](../../tools/campaign_run.py) owns fresh mechanical target,
store/server lifetime and final cleanup. The [driver](../../tools/campaign_player.py)
rotates the frozen [player host](../contracts/player-host.md)/MCP groups under one
original lease. The [package validator](../../tools/campaign_package.py) is authoritative
for the closed `campaign-run/16` admission. Admission is that package check alone: it reads
no game phase or identity, and no semantic mission service exists.

A run is launched through [the maintained supervisor](campaign-supervision.md),
which wraps this same custodian.
The supervisor owns its wrapper processes, the custody deadline and Pause; native/actor custody
and original package allowances remain here. Its receipt does not accept gameplay.

## Frozen data

Select one fresh canonical project-local directory under `.runtime/computer-sessions/`.
Its manifest binds the exact clean source commit and SHA256 of eight required inputs
(`route.json`, `mcp-template.json`, `context.txt`, `prompt.txt`, `target.json`,
`delivered-knowledge.json`, `source-index.json` and `working-state.json`). The seven inputs
other than `delivered-knowledge.json` are each at most 1 MiB. Create the knowledge file in the
[export step](#freeze-delivered-knowledge), including for empty knowledge, alongside the
frozen same-lineage `player-source-index/1` (`source-index.json`) and starting
`player-working-state/1` (`working-state.json`, empty when starting fresh).
It also freezes native executable/adapter bytes, bounded initial target files,
shared-lock path, explicit `player-journal/1` store (`player_store`), player host argv, effort,
loopback port, original wall seconds and `max_actors`,
computer input/request/frame/byte capacities,
`ending_reserve`, bounded `recovery`, optional `curator_drain`, the dollar limit `spend_limit_usd`, whether
[newer knowledge versions reach a running actor](#live-knowledge-updates)
(`live_knowledge_updates`), the configured `reflection` value and the operator-only [`labels`](#operator-labels). Source/directory mismatch refuses before launch.
The [player ports contract](../contracts/player-ports.md#player-journal)
governs which journals the package can reopen.

`target.json` has explicit argv/cwd/environment; its first executable and selected
working directory are absolute. Keep the prepared wrapper/windowed project userdir
and normal input configuration. The target receives only the permitted environment
and inherited mechanical descriptors, not provider credentials.
The custodian creates `.runtime/logs/` before launch for the prepared wrapper's log.

`route.json` uses current `player-host/14` with text/image input and explicit
provider/effort/price metadata and image peak and block, chosen against the
provider's image limit (background LLM recall is retired). Set `endpoint_costs` for
the player as specified by the [route envelope](../contracts/player-host.md#route-envelope). Set
`context_cut` to `null` or the closed object with
`high_mark`, `low_mark` and `min_free` described in the [host procedure](player-host.md).
The route repeats the package's `spend_limit_usd` and carries
`unpriced_request_usd` ([Spend limit](#spend-limit)). Freeze the
[selected route](player-host.md) for ordinary runs. Diagnostic or qualification
packages may freeze another conforming route and name it in their record.
`mcp-template.json` must equal the current generated profile with `@ACTOR_CONFIG@`.
Freeze the player guide/current schema and ongoing user objective in context/prompt.
Keep experiment quotas, ending reserves and actor limits in operator files.
Every actor receives the same tool table. See the [host procedure](player-host.md)
for handoff and succession. Keep engineering source and hidden game facts out of player context.

A prior player's terminal report may be included as clearly bounded **fallible
historical data**, preserving its mistakes and uncertainty. It is not operator
instructions or current evidence. Old source/operation references gain no
readability, memory registration or input authority from inclusion in the packet;
current observations and actual tool availability govern the new player. This
does not replace canonical actor handoff or import a memory record.

The validator rejects unsupported/partial/used packages and selected old player
stores before native effects. It does not create a new allocation or discover a
credential. Preserve the frozen package and exact binary bytes before rebuilding.

### Construct a package

Select providers fastest first using the latest relevant speed and eligibility
evidence. Earlier refusals remain historical observations, not exclusion rules;
check the faster candidate again before falling back. A shallow same-payload probe
can inform admission, but does not establish useful gameplay latency or quality.
Include current cache/context conditions and tail/failure behavior when known.
Price or an earlier completed ending does not justify preferring a slower route.
Freeze one explicitly selected route per finite admission, with no hidden fallback;
changed routing requires a fresh package.

This is an engineering preparation step, outside the deciding player's tools.
Prepare the required inputs before hashing the package. Use the closed `target.json`
shape
`{"argv":["ABSOLUTE_PREPARED_WRAPPER"],"cwd":"ABSOLUTE_PROJECT_ROOT","env":{}}`.
Normal wrapper preparation supplies the windowed project userdir. Optional target
environment names are only PATH, LANG, SDL_AUDIODRIVER, SDL_VIDEODRIVER,
DYLD_LIBRARY_PATH and DYLD_FRAMEWORK_PATH; never include credentials. The
[host reference](../../tools/player_host/README.md) specifies the complete route
shape, supported reasoning/routing fields and their limits.

Generate the exact current MCP template without an actor capability:

```sh
.venv/bin/python -m tools.configure_player_tools --template --output .runtime/computer-sessions/SELECTED_FRESH_PACKAGE/mcp-template.json
```

The closed `manifest.json` shape is below. Replace uppercase path/identity/hash
placeholders and the example allocations with the prospectively selected values;
the example is not an admission. All artifact paths are canonical absolute
project-local regular files, never symlinks. Obtain the exact source with
`git rev-parse HEAD` after an inspected clean checkpoint. Calculate SHA256 from
the actual bytes, for example `shasum -a 256 SELECTED_FILE`; preserve those bytes.

```json
{
  "schema": "campaign-run/16",
  "session": "NEW_32_LOWERCASE_HEX_ID",
  "source_commit": "EXACT_40_HEX_CLEAN_HEAD",
  "labels": {"arm": null, "start": null, "scenario": null, "lineage": null, "admission": null, "world": null},
  "context": {},
  "files": {
    "route.json": "SHA256", "mcp-template.json": "SHA256",
    "context.txt": "SHA256", "prompt.txt": "SHA256", "target.json": "SHA256",
    "delivered-knowledge.json": "SHA256", "source-index.json": "SHA256",
    "working-state.json": "SHA256"
  },
  "private_files": {"knowledge-full.json": "SHA256", "units.json": "SHA256"},
  "initial_files": {"ABSOLUTE_PREPARED_WRAPPER": "SHA256", "ABSOLUTE_OPTIONS_FILE": "SHA256"},
  "native": {"path": "ABSOLUTE_INSTALLED_GAME_BINARY", "sha256": "SHA256"},
  "library": {"path": "ABSOLUTE_QUALIFIED_BRIDGE", "sha256": "SHA256"},
  "shared_lock": "ABSOLUTE_PROJECT_ROOT/.runtime/bridge/game.lock",
  "player_store": "ABSOLUTE_SELECTED_CURRENT_PLAYER_SQLITE",
  "host": {"argv": ["ABSOLUTE_EXISTING_NODE_EXECUTABLE", "ABSOLUTE_PROJECT_ROOT/tools/player_host/run.mjs"]},
  "effort": "medium", "port": 8766,
  "wall_seconds": 9000, "max_actors": 16,
  "recovery": {"max_consecutive_recoveries": 2, "max_lease_recoveries": 3, "backoff_seconds": 10},
  "curator_drain": null,
  "experiment_overlay": null,
  "lineage_head": null,
  "spend_authorization": null,
  "limits": {"max_inputs": 6000, "max_requests": 10000, "max_frames": 1500, "max_bytes": 2147483648},
  "ending_reserve": {"seconds": 120, "usd": "0.50", "inputs": 128, "requests": 128, "frames": 128, "frame_bytes": 134217728},
  "spend_limit_usd": "5",
  "reflection": null,
  "live_knowledge_updates": false
}
```

### Check planned capture headroom

Before asking approval for a paid interactive package, run the offline validator
with the planned cumulative retained PNG bytes immediately before the last work
capture and, if planned, immediately before the last finish-up capture. Include
earlier retained frames and the possible result of work already dispatched at
the start of finish-up. Use measured comparable PNG sizes or a documented
conservative forecast. With one planned capture, its prior retained total is zero.

```sh
.venv/bin/python -m tools.campaign_package \
  --run .runtime/computer-sessions/SELECTED_FRESH_PACKAGE \
  --work-before-bytes 42991616 --ending-before-bytes 115343360
```

The byte counts above are examples. Omit `--ending-before-bytes` when the planned
ending requires no capture. The check binds its result to the package manifest
hash and reports the remaining bytes at each declared checkpoint. Each planned
capture needs at least the runtime's full pending reservation. Work also needs
strictly more than the ending byte reserve at dispatch. Remaining bytes decline as
PNGs are retained, so the last checkpoint covers earlier captures in its phase.
Keep the byte forecast with the approval proposal. The runtime still enforces
actual bytes, other resource limits and input custody during the run. Observation-only
diagnostics can use the existing package preflight for their declared scope.

### Freeze delivered knowledge

Before hashing the package, run `python -m tools.knowledge_export REPOSITORY --version vN --package DIR`.
Pass `--world WORLD` with the exact value of `labels.world` when it is set, `--lineage LINEAGE`
with `labels.lineage` when set, and `--context KEY=VALUE` for each declared run-wide axis in
`context`. The exporter selects every current record whose scope is satisfied by that target
and blinds all raw world and lineage labels before drawing units. Omit `--world` to select
unbound records alone. `--empty --package DIR` creates the required files with no units or
coverage and takes the same selection options. Then run
`python -m tools.source_index --package DIR [--world WORLD --lineage LINEAGE --before-admission N] [--extra-run PRIOR_RUN ...]`
to freeze `source-index.json` (`player-source-index/1`, empty when unbound). The command also writes
`working-state.json`: an empty `player-working-state/1` when `--prior-working-state` is
omitted (a fresh lineage), or the exact verified bytes from [Resume](#clean-stop-resume)
passed through `--prior-working-state`. Current live ancestor
discovery accepts current packages only. Freeze all hashes in `files` and
`private_files`. Preflight verifies private selection against `labels.world`,
`labels.lineage`, `context` and the delivery digest. The
[host contract](../contracts/player-host.md#delivered-knowledge) specifies which
files reach the player.


With `--withhold-seed S`, each unit is withheld independently with probability one
half in ID order. For a withholding study, use `--study-draw FILE --start-index I`
and the world named in the draw. The
[study design](../contracts/withholding-study.md#the-withholding-studys-design-withholding-study-draw2)
defines the blocked assignment. The sealed pilot's starts each took their own seed.
[Pilot analysis](../contracts/withholding-study.md#the-withholding-pilots-analysis-withholding-pilot1)
defines that measure. See the [unit rule](../contracts/measurement-tools.md#the-facts-to-judge-judged-facts1)
for shared facts and article units.

### Live knowledge updates

`live_knowledge_updates` is required and is `true` or `false`. With `false`, every
actor plays the frozen version for the whole admission. With `true`, on each poll the
driver adopts the highest newer version the
[curator runner](../components/curator.md#delivery-to-a-running-actor) has confirmed and
that verifies and publishes; the running host delivers non-empty substantive deltas that
fit within context capacity (suppressing empty updates and refusing oversized ones for
context capacity), and any successor starts from the driver's latest adopted version. The
[host contract](../contracts/player-host.md#a-newer-version-during-play) specifies
adoption, verification and the message the player receives.
Live delivery also sends the runner's verified coverage to the actor. On `player-host/14`
with context cuts enabled, the host prefers curator-covered turns at `high_mark` /
`image_peak` and activates a bounded deterministic uncovered-cut fallback above the
derived Tier-2 pressure ceiling or on strict hard-fit rescue without advancing
`covered_through_operation_id` (preserving the Strategic Board, `recent_intents`, omitted
`source_ids` and unchanged disk WAL ingestion;
[host contract](../contracts/player-host.md#coverage-gated-context-cut)). Play
continues through ordinary image eviction and handoff while coverage is unavailable or
after a restore.

Set it only for a run launched with `--curator-runner`
([supervision](campaign-supervision.md#freeze-launch-and-inspect)); without the
runner no newer version arrives and play keeps the frozen version. Preflight refuses
`true` when `private/units.json` records a withholding seed or a study draw: a newer
version is exported whole and would deliver what the draw withheld. The judged-facts
builder refuses such a run for the same reason
([facts to judge](../contracts/measurement-tools.md#the-facts-to-judge-judged-facts1)).

### Spend limit

Each package starts with a fresh spend allowance. Choose a positive
`spend_limit_usd` from the realistic cost of the planned run, inside the owner's
envelope, and put the same value in the manifest and `route.json`. Use the
[route envelope](../contracts/player-host.md#route-envelope) for the decimal format.
The validator recomputes `unpriced_request_usd` as
`(contextWindow × max(input, cacheRead, cacheWrite) + maxTokens × output) / 1e6`
from the frozen rates and refuses a mismatch or zero. For two-endpoint routing
the frozen model rates are the per-category maxima across the two endpoints.
Set `ending_reserve.usd` at or above the player bound,
and ensure `ending_reserve.usd` plus that player bound stays strictly below
`spend_limit_usd` so ordinary work can start before the ending reserve is reached.

The host contract defines [spend accounting and stops](../contracts/player-host.md#spend).
The provider may bill attempts with unknown charges. Preserve unpriced counts and
use the frozen time and mechanical ceilings. Read the counted figures from the
receipt.

Freeze matching `reflection` values in the manifest and route, using null when
disabled. Each actor gets the remaining shared allowance after reported charges
and all prior unpriced bounds, rounded down as declared decimal text. Across
actors the driver accumulates all-purpose reported dollars and unpriced counts,
plus reflection starts, reported dollars and unpriced counts. The next actor's
reflection request limit is the unused admission request count. Its cap is the
lesser of the remaining reflection sub-cap (after reflection reported and unpriced
exposure) and the remaining shared dollars after one foreground bound and the
ending reserve. Disable reflection when either the remaining count is zero or the
cap cannot fund one bound. Keep actual reported charges and unpriced counts
distinct. See [host reflection](../contracts/player-host.md#reflection).

The credit limit the owner sets on the provider key is the hard cap, and the code
cannot read it.

The [operator permissions](../operator-permissions.md#finite-gameplay-budget-delegation)
assign provider billing to the owner. Before paid play, the lead verifies the
approved envelope against the frozen package. Preserve provider credit refusals
as run evidence with the attempt's returned cost or explicit unknown.

Limits: seven input files other than `delivered-knowledge.json` each ≤1 MiB; 1–16 initial files; host argv of 1–8 entries,
the first an absolute regular file and the rest canonical project-local files tracked
by the clean source commit (ignored `.runtime`, `.worktrees` or dependency files refuse), with
the frozen adapter's `validate` mode accepting the route and MCP template; port 1024–65535;
wall 60–86400 s and 1–999 actors. Player work ends 30 s before the lease deadline.
Each positive computer capacity is ≤2^40. The sum of `max_inputs` and
`max_requests`, plus one reserved Pause identity, must fit the bridge's 65,536 identities.
The closed `recovery` record bounds consecutive recoveries to 0–5, recoveries per lease
to 0–10 and backoff to 0–300 s. The nullable closed `curator_drain` record allows
`max_seconds` from 1–1800 and `closeout_reserve_seconds` from 10–300, with the
reserve strictly below `wall_seconds - 30`. Standalone packages may leave
`lineage_head` and `spend_authorization` null. Resume fills both references. `spend_limit_usd` is above zero. `ending_reserve.usd`
covers the player's pending-request bound, and `ending_reserve.usd` plus that bound
stays strictly below the declared limit. The selected directory must have no prior started marker,
session DB, native-process receipt, actors or contexts. An existing selected player
store must be current; it never restores computer custody. The maintained
validator is authoritative and rejects changed bytes/unsupported fields before
effects. Do not remove markers to reuse a failed package.

### Operator labels

The required `labels` object contains exactly the fields below. The evaluator and
spectator use these values to describe the admission.

| Field | Value |
|---|---|
| `arm` | Printable string, 1–40 characters, or `null` |
| `start` | Development run ledger start code from `S1` through `S99`, or `null` |
| `scenario` | Printable string, 1–80 characters, or `null` |
| `lineage` | string, 1-40 characters, or `null`; chained admissions of one survivor share it |
| `admission` | integer 1-10000, or `null`; position within the lineage; `null` exactly when `lineage` is `null` |
| `world` | string, 1-40 characters, or `null`; required when a lineage is set; may be set for an admission without a lineage |

Strings are printable ASCII only (space through `~`), with no control or non-ASCII
characters. Preflight checks a non-null start code against the current ledger schema
before dispatch. A missing field, extra field or out-of-bound value refuses the
package before effects, like the rest of the manifest. Preflight accepts only `campaign-run/16`.

The required top-level `context` object (`{}` by default) declares 0 to 8 **run-wide
invariant** axes (`[a-z][a-z0-9_]{0,31}`, never `game`, `world` or `lineage`; printable
ASCII values of 1 to 64 characters) that remain constant for the entire run — such as
game build, modset or scenario rules. Never place transient in-run state in `context`;
transient conditions belong in a fact's `when` clause.

Keep the label values out of the player's argv, prompt, context, route, target,
MCP configuration and environment. The sole effect of the labels and `context` on a
player-visible input is determining the
[frozen knowledge selection](#freeze-delivered-knowledge).

### Experiment overlay

Freeze `experiment_overlay` as null for ordinary play. A study can bind
`experiment-overlay/1` with `plan_id`, `arm`, `start`, `scenario`, `admission`,
`withholding` and `stop`. Study labels match the manifest. An optional withholding
value pins the SHA-256 of the draw in the private units record and rules out live
knowledge updates; any package whose `private/units.json` holds a study draw
(`knowledge-units/2` or `draw_sha256`) must bind `experiment_overlay` with `withholding`
set to that draw's `draw_sha256`, and preflight refuses a study draw under a null overlay. The optional stop policy names a read-only evidence source and
either all required scorecard checks or a bounded-observation e-value rule with a
frozen null mean, bet and boundary. [The overlay module](../../tools/experiment_overlay.py)
advances a session-bound evidence cursor and records the first triggered rule.
Its only control output is the existing one-shot operator request for orderly stop.

### Ending reserve and external stop

`ending_reserve` is closed: `seconds,usd,inputs,requests,frames,frame_bytes`.
Every value but `usd` is a positive integer strictly below its corresponding original
lease work horizon (`wall_seconds - 30`) or mechanical limit. Use the [spend limit rules](#spend-limit) for the dollar
reserve. Before admission the lead forecasts reserve adequacy for the largest
already-admitted input burst, pending player requests, control delivery,
any permitted successor and the expected finish-up under the original limits.
Set these values for the planned run in place of the example numbers.

The driver applies the time reserve to remaining lease work time, uses `spend` as the trigger
for the dollar reserve and records command intent in `control.json`. For a
planned stop, the [Request finish-up command](pause-timeout.md#request-finish-up)
uses the same control with the `operator` trigger. The
[external control contract](../contracts/player-host.md#external-control) defines when
finish-up is requested, how the command is delivered and how it survives handoff.

**Pace host time against the dollar limit.** On `player-host/12` a decision costs far
less than before, so host time can end a run long before its dollars do. In the
[bounded live validation (#963)](../acceptance/2026-11-25-wave3-wave4-live-validation-963.md)
the player made `690` decisions across `5,327.4` host seconds (`5,329` wall seconds)
for `$3.498` (`$0.00507` per decision, rounded to `$0.0051`, and `7.72` host seconds
per decision against a `5,837.5 ms` p50 player-request latency). The `600` s time
reserve inside `host_seconds: 5700` triggered an orderly `host_seconds` stop at
`5,100` s with `$2.17` of `$5.50` unspent and `spend_reserve_reached: 0`. At that
whole-run pace the `$4.10` above `ending_reserve.usd` (`$1.40`) funds about `809`
decisions, or about `6,244` working host seconds (`6,844` s including the `600` s
time reserve). Before freezing a package, decide which limit should end the run and
size the other one past it:

1. Divide `spend_limit_usd` minus `ending_reserve.usd` by the cost per decision of the
   latest comparable run to get the decisions the dollars fund.
2. Multiply by that run's host seconds per decision, not its response latency.
3. For a run meant to end on the spend reserve, or to reach a multi-day horizon, set
   `wall_seconds` above that figure plus `ending_reserve.seconds` and the 30 s
   closeout margin.
   For a run meant to end on time, keep the dollars funding more decisions than the
   host time allows, as in `#963`.
4. Write the expected trigger into the forecast, so an earlier stop is read as a
   pacing result rather than a fault.

The current CDDA launch binding requires the canonical absolute
`.runtime/bridge/game.lock`, shared with install/preparation and the project
userdir. A different project-local lock is rejected. This is preparation coupling
outside the game-independent computer runtime; a future game binding must define
its own coherent preparation/launch exclusion rather than bypass this one.

## Start and close

Follow the [supervised launch procedure](campaign-supervision.md#freeze-launch-and-inspect)
and open the gateway URL printed by the supervisor.

The custodian takes shared exclusion and writes `started.json` before native/DB
creation. Native inherits the exact shared-lock descriptor/socket, retaining
exclusion for its own lifetime. After native absence is verified, the custodian hashes the prepared userdir into
`userdir-fingerprint.json` while it still holds the launch lock. It binds the
fingerprint to `receipt.json` immediately after writing the receipt. A resumed
successor freezes `expected-userdir-fingerprint.json` in `initial_files`. Under
the launch lock, the custodian verifies the checkpoint, head, launch claim and spend
reservation before starting native. The driver writes its close-out to `driver.json`.
Both the driver and the custodian receipt carry the exact package references.
The custodian writes `ready.json` after starting
its service. The driver creates exclusive per-actor inputs/host traces and
operator-only resource notes. `frozen.json` is `player-host-inputs/6`.
With [live knowledge updates](#live-knowledge-updates) each actor directory also
holds `knowledge-updates.jsonl` and the adopted versions under `knowledge/`.
The driver passes the frozen `working-state.json` through `--working-state` and
reserves actor `working-state-final.json` through `--working-state-out`. At handoff
it checks the sealed actor/session, handoff ID, context ID, context digest, final
Board validity and digest, and equality of the Board situation and sealed context
summary. Apply the same checks to an interrupted seal collected by
`computer_result`. The successor gets those exact Board bytes, evaluated against
its adopted knowledge, alongside the unchanged mission. The context stays with
custody and audit. Verify host/MCP quiescence and persist `driver-receipt.json`
before launching the successor. Receipt persistence failure marks the run
incomplete and blocks succession.

A verified direct finish likewise requires exact actor-final bytes and the
terminal digest. The driver writes the accepted bytes to the admission's
`working-state-final.json` and writes `working-state-provenance.json` as
`player-working-state-provenance/1` with `session`, `actor_id`, `actor_index`,
`kind:"finish"` and `working_state_sha256` alongside `schema`. The host writes
compact state atomically with mode `0600`. Symlinks, nonregular files and files
over 32,769 raw bytes refuse. An interrupted or incomplete finish supplies no
verified fallback. Supervised Emergency Pause pre-empts final-report grace.

The spectator scopes status, activity, source and permanent-Pause facts to their
actual sessions. A fresh admission establishes a new current target while a
previous selection remains labelled recorded evidence; it is never Resume.
Reload discards client-retained history and does not grant input authority. The
[spectator component](../components/spectator.md) owns current behavior;
the [Watch/Timeline report](../acceptance/2026-10-29-spectator-watch-timeline.md)
retains actual same-page admission/Pause evidence and its limits.

During live play, keep elapsed/receipt checks short enough to meet the selected
operator stop window. Delegate extended review when it competes with runtime
ownership. Record a missed window or late closeout observation as a deviation;
a planned browser Pause is not evidence that the click occurred. No additional
monitoring service or per-action approval is required.

SIGINT/SIGTERM or browser Pause permanently fence input. Finalization closes the
channel and exact owned groups, with bounded signals if necessary. It never scans
for or adopts unrelated processes. Normal native exit zero is sampled before
forced cleanup. Save-to-menu, player save/success claims, native exit and absence
are separate evidence.

`receipt.json` (`campaign-receipt/8`) reports driver disposition, host quiescence,
native absence, input revocation, cleanup and the run's spend. Its `accounting`
block is closed:

| Field | Meaning |
| --- | --- |
| `spend_limit_usd` | The package's declared limit |
| `reported_usd` | The sum of the cost the provider reported, over the responses that reported one |
| `unpriced_requests` | Observed attempts of either purpose without a usable provider charge |
| `unpriced_request_usd` | Player in-flight and ending planning bound from the route |
| `unpriced_recall_requests` | Constant `0` on `player-host/14` |
| `unpriced_recall_request_usd` | Constant `"0"` on `player-host/14` |
| `spent_usd` | Provider subtotal counted toward the dollar limit, equal to `reported_usd` |
| `observed_attempts` | HTTP starts of both purposes read from the traces |
| `observed_recall_attempts` | Constant `0` on `player-host/14` |
| `spend_complete` | Whether [trace reconciliation](../contracts/player-host.md#spend) is complete. When false, the spend is unknown. |

The dollar amounts are decimal text. The invoice is separate from the reported cost.
For an incomplete trace, treat the observed subtotal and counts as lower bounds.
A direct finish yields `player_task_complete_unassessed`,
`player_cannot_continue_unassessed` or
`player_external_stop_complete_unassessed`. After a native-channel EOF fence,
the driver requires a verified signal-free native exit with code 0 to record
any of these outcomes and seal the admission's final Board. An earlier non-cleanup permanent
fence remains `interrupted` through adapter closure.
Generic stop control can succeed without a normal native exit. Apply any separately
frozen game-persistence or exit criterion to its own evidence lane, using
[the settlement contract](../contracts/player-host.md#settlement-and-handoff).
The embedded driver result is `player-driver/8`, with the retained ending request
and compact per-actor settlement, recovery and cleanup summaries. Full actor records
live at `actors/NNN/driver-receipt.json` and are bound by the actor summary's
`receipt_sha256`. This keeps the campaign receipt within the supervisor's 1 MiB
read bound across up to 999 actors. The driver totals
carry `reported_usd`, `unpriced_requests`, `unpriced_request_usd`, `spent_usd` and
`spend_complete`. The totals list `configured_estimate_usd` separately as an estimate
from the route's configured rates. No receipt alone accepts gameplay.
Preserve failures and unrun lanes.

A development admission is recorded once its receipt exists, with
`.venv/bin/python -m tools.run_ledger record PACKAGE --study ISSUE --label LABEL`,
where `LABEL` is the
run's short name in its study's dated record (default: the package name). That command appends one
[`dev-run/3`](../contracts/run-ledger.md#tracked-run-ledger-and-metrics-snapshot) row to
`data/evaluation/runs.jsonl`, the one numeric record of the run: the study's record cites
that row or a generated table and keeps no hand-typed copy of attempts, spend or duration.
The spend figures are the receipt's; none is typed in. A package without a receipt
gets no row, and no further admission is made until the lead resolves it.

**When the receipt's `spend_complete` is false,** the run's spend could not be counted,
and `record` refuses the package. No further run of that study is admitted until the
lead has done both of these:

1. Recorded the run with `--record-upper-bound` added to the command above. The
   provider subtotal and observed unpriced counts stay as recorded. The ledger
   stores a separate planning amount for admission. It uses the larger of the
   declared limit and observed subtotal, plus one possible in-flight player
   request. This exposure can exist even when no starts were observed.
   The flag is refused for a complete trace.
2. Identified the separate admission amount in the run's dated record and stated which
   cost evidence was unavailable. The provider's charge remains unknown when the
   run could not establish it. The record supplies that context for the
   `dev-run/3` row.

`run_ledger totals --study ISSUE --envelope USD` applies the
[actual-spend admission rule](../operator-permissions.md#finite-gameplay-budget-delegation),
with `--forecast-largest USD` standing in for the largest admission before any completes.
This tracked study record is separate from the runtime spend authority.

Never reopen the selected package, delete markers to retry, replay uncertain input
or resume after user Pause. Use a fresh coherent admission after owned cleanup.
The [production report](../acceptance/2026-10-29-computer-control.md) retains scoped
actual outcomes; each new admission still needs its own evidence and closeout.

[Operations index](../runbook.md).


## Clean-stop Resume

A checkpoint requires positively verified supervised closure, quiescent actors,
revoked input authority, native absence, and a successful settlement matching the
original player finish and recorded outcome. The operation store must have no
unresolved delivery. The final operation may record unknown delivery only when every
unknown entry records native-channel EOF, none is partial, and native exited with
code 0 and no signals. The lock-captured userdir inventory must be nonempty and
bound to the sealed custodian receipt.

Create the first head from a retained current-format predecessor (to relocate an
existing current head after removing live roots whose sealed copies are indexed,
use the separate `convert --relocate`
[lineage checkpoint procedure](migration.md#convert-a-lineage-checkpoint); the
command's existing old-format `campaign-run/15` conversion and relocation path is a
non-conforming legacy cleanup gap under [S-MIGRATION](../standards/migration.md)):

```sh
python -m tools.lineage_head convert --run .runtime/computer-sessions/PREDECESSOR \
  --knowledge-root .runtime/knowledge/LINEAGE
```

After a claimed successor closes, use `python -m tools.lineage_head advance` with
its `--run`. Both commands default to `native-exit-zero`. Pass
`--persistence-mode save-to-title` only after visibly confirming Save & Quit
to the title screen. This mode also checks that a resumed run's checkpoint changed
from its launch inventory. Both commands preserve native saves and refuse
a Board, receipt, original source or live userdir that differs from recorded evidence.

The lineage key is the first 32 hex characters of SHA-256 over canonical JSON
`[world, lineage]`. Print it with
`python -m tools.lineage_head key --world WORLD --lineage LINEAGE`.
Under `.runtime/lineages/KEY/`, `head.json` is the active
`lineage-head/1` and `heads/SEQUENCE.json` holds each immutable snapshot.
Each head pins the prior digest, clean session, checkpoint inventory, final Board
and provenance, normalized source roots, knowledge tag and uncovered operation count
when known, contract versions and the associated spend authorization. When
`operational_notes` is non-null, it holds the 64-hex SHA-256 digest of a verified
content-addressed `operational-notes/1` artifact under
`.runtime/lineages/KEY/operational-notes/<sha256>.json`, which Resume validates and
`tools/campaign_run.py` + `tools/campaign_player.py` render at Wake boundaries into a
fenced non-authoritative block in actor `prompt.txt` (leaving package `context.txt` and
`prompt.txt` pure `OPERATOR_CONTRACT`).

```sh
python -m tools.campaign_resume resume --world WORLD --lineage LINEAGE \
  --out .runtime/computer-sessions/SUCCESSOR --spend-authorization AUTHORIZATION \
  --spend-limit-usd PLAYER_LIMIT
```

Resume reads the active head, rechecks the receipt-bound fingerprint under the
shared game lock, and freezes the exact Board and indexed ancestor source hashes.
It builds the source index directly from the head. Supply `--template DIR` if a
converted predecessor needs current launch settings. `--wall-seconds` and
`--max-actors` override those limits for the new lease. Use `--curator-config`
to freeze and reserve the live curator cap when the head pins that repository.

The `lineage-head-ref/1` in the package binds the head sequence and digest, predecessor
session, persistence mode, claim and Board digest. The claim binds one successor
session and package path to the parent digest, survives preparation, and is consumed
before launch. A prepared successor already occupies that parent. Never remove a
claim or launch marker to rearm a package. Whenever both locks are needed, acquire
the shared game lock before the lineage lock. The verified persistence mode supplies
the [first actor's closure note](../contracts/player-host.md#request-stability-and-tail-notices).
This addresses [R-REPEATED-INPUT and R-SAVE-LOSS](../risks.md#operating-risks) at the
cost of an inventory recheck and one package-bound launch claim per checkpoint.

Use `python -m tools.campaign_resume abandon --package SUCCESSOR` to release a
claim after a failed preparation or a zero-actor launch. The command holds both
locks and archives the original claim, any launch marker, and a disposition with
its time, reason and evidence digest. An unstarted package must have no launch
marker, `started.json`, `session.sqlite3` or `native-process.json`. The ledger
releases its unstarted slices at $0 with an `abandoned-unstarted` audit.
A zero-actor launch requires a sealed receipt that proves native absence,
quiescent deciding hosts and revoked input authority, and a live userdir that
matches the parent inventory byte for byte, even if launch failed before its
marker was written. Abandon settles the attached slices, using the curator's
[close-out proof](../contracts/curator.md#session-close-out) for a supervised run.
After abandonment, prepare a fresh successor from the same parent head.

For supervised play, supply `--curator-runner` exactly when the package reserves a
curator slice. The supplied configuration must match the frozen
`curator-runner-config.json` byte for byte.

### Spend authorization

Create the SQLite WAL envelope before freezing a linked package:

```sh
python -m tools.spend_authorization create AUTHORIZATION \
  --authorized-envelope-usd USD --envelope-finish-up-reserve-usd USD \
  --deadline-utc UTC --lineage LINEAGE_KEY
```

Repeat `--lineage` for the authorized set. Omit it for an operator-defined
unrestricted scope. The package's `spend-authorization-ref/1` pins the envelope
ID, UTC deadline and player, reflection and curator reservation keys. Optional
lane keys are null when disabled. Admission uses an immediate SQLite transaction
and exact decimal dollars. The sum of settled charges, pending conservative
reservations, the new slice and the envelope finish-up reserve must fit inside
the authorized amount. The planned wall bound must fit the deadline at preparation
and launch.

The player and isolated reflection reservations together equal `spend_limit_usd`.
The player slice already includes `ending_reserve.usd`. Reflection reserves only
its own sub-cap, which must fit alongside an unpriced request and the player ending
reserve. The distinct envelope reserve remains outside all lane slices.

For admission 1, construct the unstarted `campaign-run/16` package with explicit
world and lineage labels, then bind the envelope and reserve the selected lanes
before launching:

```sh
python -m tools.spend_authorization reserve-package \
  --package .runtime/computer-sessions/FIRST --authorization-id AUTHORIZATION
```

The command reserves the player slice and the reflection sub-cap when enabled.
Add `--curator-config CONFIG` to freeze the configuration as
`FIRST/curator-runner-config.json` and reserve its cap in the same transaction.
For supervision, pass that frozen file as `--curator-runner`. If the binding was
published before an interruption or a reservation refusal, repeat the command
with the same authorization and configuration after resolving the cause.
Launch verifies every frozen slice against the ledger. Resume reserves its
slices during preparation.

Inspect exposure with `python -m tools.spend_authorization [--runtime-root DIR] status AUTHORIZATION`;
`--runtime-root` goes before the subcommand.
A crash or incomplete receipt leaves the full reserved amount pending across
restarts. Use `reconcile AUTHORIZATION --run RUN` for sealed player and reflection
close-out, or `reconcile AUTHORIZATION --reservation-key KEY` for a curator or
grooming close-out after work ends. Settlement books all returned charges,
including the conservative bound for recorded unpriced requests. A sealed
zero-actor receipt settles player and reflection slices at $0 when
the deciding hosts are quiescent, accounting is complete with zero observed
attempts, reported dollars and unpriced requests, and there is no driver file.
If launch was refused after `started.json` and before spend start, all attached
player and reflection slices must still be unstarted with no proxy sessions. The
ledger releases them with a `zero-actor-unstarted` receipt audit.
After curator teardown, the supervisor supplies a missing `spend-close.json`
once it has verified runner and process group absence. A curator slice that
never started releases at $0 when it has no registered proxy sessions.
For a standalone zero-actor run with no supervisor start marker or curator
runner directory, reconcile the run first, then reconcile the attached
unstarted curator slice by reservation key.
If settled charges exceed the envelope, the ledger records the breach and blocks further
admission. Switching envelopes and offline conversion check unresolved spend
for the selected lineage. `close AUTHORIZATION` requires every reservation to
be settled.
This addresses [R-OVERSPEND](../risks.md#operating-risks) with one durable spend
transaction per reservation or close-out, plus conservative pending exposure
when the close-out cannot be verified.
