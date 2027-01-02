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
for admission of a closed `campaign-run/20` package. This check reads
no game phase or identity, and no semantic mission service exists.

A run is launched through [the maintained supervisor](campaign-supervision.md),
which wraps this same custodian.
The supervisor owns its wrapper processes, the spend broker, the lineage launch claim and
Emergency Pause; native/actor custody and the frozen package bounds remain here. A package has no
wall-clock, actor-count or per-admission resource cap: a run ends by an orderly
[finish-up](#ending-reserve-and-external-stop), a clean terminal or Emergency Pause. Its receipt
does not accept gameplay.

## Frozen data

Select one fresh canonical project-local directory under `.runtime/state/computer-sessions/`.
Its manifest binds the exact clean source commit and SHA256 of seven required inputs
(`route.json`, `mcp-template.json`, `context.txt`, `prompt.txt`,
`delivered-knowledge.json`, `source-index.json` and `working-state.json`). The [package validator](../../tools/campaign_package.py) applies a 1 MiB limit each
to the route, MCP template, context and prompt. It validates knowledge, source
index and working state separately. The [host](../contracts/player-host.md)
receives a bounded source availability projection and the bounded plan.
Create the knowledge file in the
[export step](#freeze-delivered-knowledge), including for empty knowledge, alongside the
frozen same-lineage `player-source-index/2` (`source-index.json`) and starting
`player-working-state/5` (`working-state.json`, empty when starting fresh).
It also freezes the one bound `target` descriptor (below), bounded initial target files,
the explicit `player-journal/3` store (`player_store`), player host argv, effort,
loopback port, the `recovery` rate breakers, the
[`storage`](#storage-and-recovery-bounds) policy, the `finish_up` grace, the `lineage` binding
(`key`, `config_sha256`, `parent_checkpoint_sha256`, `claim_id`), the `authorization` reference
(`id`, `policy_sha256`) to the [spend envelope](#spend-authorization), and the operator-only [`labels`](#operator-labels) (`world` and `lineage`).
The immutable `lineage-config/3` that the lineage key selects holds the settings that outlive one
package: whether [newer knowledge versions reach a running actor](#live-knowledge-updates)
(`live_knowledge_updates`), the optional `curator` runner binding with its
`drain_seconds`, and the same `storage`, `recovery` and `finish_up` values the
package repeats. Source/directory mismatch refuses before launch.
The [player ports contract](../contracts/player-ports.md#player-journal)
governs which journals the package can reopen.

The manifest's `target` is one bound prepared-target descriptor with the closed fields
`executable` and `adapter` (each `{path, sha256}`: the installed game binary and the qualified
bridge), `argv` (1–32 explicit strings whose first entry is a frozen `initial_files` entry), `cwd` and `userdir`
(canonical project-local directories, never symlinks), `env` and `lock` (the exact shared game lock
of the preparation/userdir). The launch itself names the attested executable and userdir: either
`argv` is exactly the prepared wrapper whose bytes `harness/prepared_app.py` generates for the
project root (it executes the prepared executable with the prepared userdir), or `argv[0]` is
the attested executable either leading with `[executable, "--userdir", userdir]` (optional
trailing `/`) or running with `cwd` equal to `userdir`, with no equals-form, duplicate,
preceding, or conflicting directory flag in the remaining arguments. Preflight
verifies it, and the custodian verifies the same descriptor again under the held game lock immediately
before launch; that one descriptor supplies the launch and the save capture, so the launched
executable, adapter, wrapper, working directory and userdir are the frozen ones; nothing about the
target is derived from another path.
Keep the prepared wrapper/windowed project userdir
and normal input configuration. The target receives only the permitted environment
and inherited mechanical descriptors, not provider credentials.
The custodian creates `.runtime/ephemeral/logs/` before launch for the prepared wrapper's log.

`route.json` uses current `player-host/20` with text/image input and explicit
provider/effort/price metadata and image peak and block, chosen against the
provider's image limit (background LLM recall is retired). Set `endpoint_costs` for
the player as specified by the [route envelope](../contracts/player-host.md#route-envelope). Set
`context_cut` to `null` or the closed object with
`high_mark`, `low_mark` and `min_free` described in the [host procedure](player-host.md).
The route carries no spend limit and no provider key: the supervisor's broker supplies scoped
loopback capability URLs ([Spend envelope](#spend-limit)).
Freeze the
[selected route](player-host.md) for ordinary runs. Diagnostic or qualification
packages may freeze another conforming route and name it in their record.
`mcp-template.json` must equal the current generated profile with `@ACTOR_CONFIG@`.
Freeze the player guide/current schema and ongoing user objective in context/prompt.
Select the [Benchmark](../../data/assignments/benchmark-profile.md) or
[Authentic Campaign](../../data/assignments/authentic-campaign-profile.md) assignment
profile for the campaign and freeze its bytes, with the campaign brief's game bindings,
into `prompt.txt`. Both profiles run on the same `campaign-run/20` package and
`player-working-state/5`; the
[profile split](../workflows/campaign-admission.md) owns what each requires.
Keep experiment plans and stop rules in operator files.
Every actor receives the same tool table. See the [host procedure](player-host.md)
for handoff and succession. Keep engineering source and hidden game facts out of player context.

A prior player's terminal report may be included as clearly bounded **fallible
historical data**, preserving its mistakes and uncertainty. It is not operator
instructions or current evidence. Old source/operation references gain no
readability, memory registration or input authority from inclusion in the packet;
current observations and actual tool availability govern the new player. This
does not replace canonical actor handoff or import a memory record.

The validator rejects unsupported/partial/used packages, non-empty `<userdir>/save/`
directories on fresh lineages (`parent_checkpoint_sha256` null, ignoring regular
`.DS_Store` files), and selected old player stores before native effects. It does not
create a new allocation or discover a credential. Preserve the frozen package and exact
binary bytes before rebuilding.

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
Prepare the required inputs before hashing the package. Use the closed `target`
shape shown in the manifest below.
Normal wrapper preparation supplies the windowed project userdir. Optional target
environment names are only PATH, LANG, SDL_AUDIODRIVER, SDL_VIDEODRIVER,
DYLD_LIBRARY_PATH and DYLD_FRAMEWORK_PATH; never include credentials. The
[host reference](../../tools/player_host/README.md) specifies the complete route
shape, supported reasoning/routing fields and their limits.

Generate the exact current MCP template without an actor capability:

```sh
.venv/bin/python -m tools.configure_player_tools --template --output .runtime/state/computer-sessions/SELECTED_FRESH_PACKAGE/mcp-template.json
```

The closed `manifest.json` shape is below. Replace uppercase path/identity/hash
placeholders and the example bounds with the prospectively selected values;
the example is not an admission. All artifact paths are canonical absolute
project-local regular files, never symlinks. Obtain the exact source with
`git rev-parse HEAD` after an inspected clean checkpoint. Calculate SHA256 from
the actual bytes, for example `shasum -a 256 SELECTED_FILE`; preserve those bytes.
`lineage.key`, `config_sha256`, `parent_checkpoint_sha256` and `claim_id` come from the
lineage's frozen configuration and head (`freeze_manifest` in
[`tools/campaign_package.py`](../../tools/campaign_package.py) fills them; Resume prints the
successor binding), and `authorization.policy_sha256` is the `policy_sha256` of the
[spend envelope](#spend-authorization).

```json
{
  "schema": "campaign-run/20",
  "session": "NEW_32_LOWERCASE_HEX_ID",
  "source_commit": "EXACT_40_HEX_CLEAN_HEAD",
  "labels": {"world": "WORLD_LABEL", "lineage": "LINEAGE_LABEL"},
  "context": {},
  "files": {
    "route.json": "SHA256", "mcp-template.json": "SHA256",
    "context.txt": "SHA256", "prompt.txt": "SHA256",
    "delivered-knowledge.json": "SHA256", "source-index.json": "SHA256",
    "working-state.json": "SHA256"
  },
  "private_files": {"knowledge-full.json": "SHA256", "units.json": "SHA256"},
  "initial_files": {"ABSOLUTE_PREPARED_WRAPPER": "SHA256", "ABSOLUTE_OPTIONS_FILE": "SHA256"},
  "target": {
    "executable": {"path": "ABSOLUTE_INSTALLED_GAME_BINARY", "sha256": "SHA256"},
    "adapter": {"path": "ABSOLUTE_QUALIFIED_BRIDGE", "sha256": "SHA256"},
    "argv": ["ABSOLUTE_PREPARED_WRAPPER"], "cwd": "ABSOLUTE_PROJECT_ROOT", "env": {},
    "userdir": "ABSOLUTE_PROJECT_ROOT/PREPARED_USERDIR",
    "lock": "ABSOLUTE_PROJECT_ROOT/.runtime/state/bridge/game.lock"
  },
  "player_store": "ABSOLUTE_SELECTED_CURRENT_PLAYER_SQLITE",
  "host": {"argv": ["ABSOLUTE_EXISTING_NODE_EXECUTABLE", "ABSOLUTE_PROJECT_ROOT/tools/player_host/run.mjs"]},
  "effort": "medium", "port": 8766,
  "recovery": {"consecutive_failures": 5, "failures_per_hour": 30, "backoff_seconds": 10},
  "storage": {"finish_bytes": 1073741824,
              "recent_frame_seconds": 300, "pin_all_frames": false},
  "finish_up": {"grace_seconds": 600},
  "lineage": {"key": "LINEAGE_KEY_32_HEX", "config_sha256": "SHA256",
              "parent_checkpoint_sha256": null, "claim_id": "NEW_32_LOWERCASE_HEX_ID"},
  "authorization": {"id": "SELECTED_ENVELOPE_ID", "policy_sha256": "SHA256"}
}
```

### Storage and recovery bounds

A package carries no mechanical input, request, frame, byte or wall-second limit and no actor
count. The closed fields below bound what is left, and `campaign_package._bounds` refuses a
value outside them before any native effect.

| Field | Meaning and bound |
| --- | --- |
| `recovery` | Rolling breakers, not lifetime ceilings: `consecutive_failures` 0–100, `failures_per_hour` 0–3600 and `backoff_seconds` 0–300 between recovery attempts. |
| `storage` | `finish_bytes` (non-negative integer), `recent_frame_seconds` (finite, non-negative) and `pin_all_frames` (Boolean). Defaults are 1 GiB, 300 s and `false`. Eviction acts on `finish_bytes`. |
| `finish_up` | `grace_seconds` 1–1800: how long a finishing actor may run after a [finish-up request](#ending-reserve-and-external-stop) before the custodian stops it. |

The bounds that apply to one operation are fixed in [`harness/computer/protocol.py`](../../harness/computer/protocol.py), not in the package: at most 64 KiB of packet header and 64 MiB of PNG payload per capture, the 5 s start deadline for the first command event, and the closed key, text and click shapes of a request.

The session store (`computer-session/3`, SQLite WAL) sets `PRAGMA journal_size_limit` to
64 MiB (a post-checkpoint truncation limit, not a hard WAL ceiling while a reader pins WAL
frames), runs opportunistic `wal_checkpoint(TRUNCATE)`, and truncates the WAL when it seals.
After each native capture returns and before writing the PNG to the store, the runtime reserves
room (`needed_bytes = 2 * len(png) + MAX_HEADER_BYTES` for a new source) for the actual PNG,
its staging copy and metadata, then evicts the oldest retained frames, never one that is
unsettled, newer than `recent_frame_seconds` or held by an active `frame_pins` row (in flight,
latest view or, with `pin_all_frames`, study pin), until the volume's free space minus the WAL
and pending write reservation (`free - wal - needed_bytes`) reaches `finish_bytes`. If eviction
exhausts every eligible frame first, the runtime requests an orderly finish-up with cause
`disk-pressure` once, and play continues through its grace. This addresses
[R-RUNAWAY-RUN](../risks.md#operating-risks) without a per-run frame budget. Evicted pixels
stay listed as `evicted`; a later read of one returns that state rather than an image.

### Freeze delivered knowledge

Before hashing the package, run `python -m tools.knowledge_export REPOSITORY --version vN --package DIR`.
`REPOSITORY` must be a direct live curator Git repository under `.runtime/state/knowledge/`
(or `<runtime>/state/knowledge/` when passing `--runtime`) so no-curator launch preflight can
verify the frozen tag against aborted-session recovery.
Pass `--world WORLD` with the exact value of `labels.world`, `--lineage LINEAGE`
with `labels.lineage`, and `--context KEY=VALUE` for each declared run-wide axis in
`context`. The exporter selects every current record whose scope is satisfied by that target
and blinds all raw world and lineage labels before drawing units. `--empty --package DIR` creates the required files with no units or
coverage and takes the same selection options. Then run
`python -m tools.source_index --package DIR [--world WORLD --lineage LINEAGE] [--extra-run PRIOR_RUN ...] [--prior-working-state FILE]`
to freeze `source-index.json` (`player-source-index/2`). The command also writes
`working-state.json`: an empty `player-working-state/5` when `--prior-working-state` is
omitted (a fresh lineage, or a parent checkpoint whose `board_tip` is null), or a bare
`player-working-state/5` JSON file passed through `--prior-working-state` when the parent
checkpoint's `board_tip` is non-null. Verify `.runtime/state/lineages/KEY/board-commits/<board_tip.commit_sha256>.json`
with `tools.player_working_state.read_board_commit(path, session=envelope['session'], tip=board_tip)`
(the same binding the custodian uses, including when closeout carried an earlier session's commit
forward) and serialize the returned bare working state dict with `serialize_working_state(...)` (or pass
the originating actor-local `working-state-final.json` whose SHA-256 equals `state_sha256`; do not
pass the commit envelope itself, which fails bare working-state validation; see [Resume](#clean-stop-resume)).
Current live ancestor
discovery accepts current packages only. Freeze all hashes in `files` and
`private_files`. Preflight verifies private selection against `labels.world`,
`labels.lineage`, `context` and the delivery digest. The
[host contract](../contracts/player-host.md#delivered-knowledge) specifies which
files reach the player.


Every unit is delivered: `private/units.json` is the `knowledge-units/2` unit layout of the frozen knowledge.

### Live knowledge updates

`live_knowledge_updates` is a required Boolean in the frozen `lineage-config/3`. With `false`, every
actor plays the frozen version for the whole lineage session. With `true`, on each poll the
driver adopts the highest newer version the
[curator runner](../components/curator.md#delivery-to-a-running-actor) has confirmed and
that verifies and publishes; the running host delivers non-empty substantive deltas that
fit within context capacity (suppressing empty updates and refusing oversized ones for
context capacity), and any successor starts from the driver's latest adopted version. The
[host contract](../contracts/player-host.md#a-newer-version-during-play) specifies
adoption, verification and the message the player receives.
Live delivery also sends the runner's verified coverage to the actor. On `player-host/20`
with context cuts enabled, the host prefers curator-covered turns at `high_mark` /
`image_peak` and activates a bounded deterministic uncovered-cut fallback above the
derived Tier-2 pressure ceiling or on strict hard-fit rescue without advancing
`covered_through_operation_id` (preserving the plan, `recent_intents`, omitted
`source_ids` and unchanged disk WAL ingestion;
[host contract](../contracts/player-host.md#coverage-gated-context-cut)). Play
continues through ordinary image eviction and handoff while coverage is unavailable or
after a restore.

Set it only for a lineage whose configuration names a curator runner
([supervision](campaign-supervision.md#freeze-launch-and-inspect)); without the
runner no newer version arrives and play keeps the frozen version. Preflight refuses
a `private/units.json` that is not exactly that layout.

<a id="spend-limit"></a>

### Spend envelope

The [study approval](../operator-permissions.md#finite-gameplay-budget-delegation)
sets the scope and total study allowance. For each approved campaign start the owner
chooses the lineage's [rolling envelope](#spend-authorization) within that
allowance based on realistic campaign costs. It covers the player and background
work across admissions. The owner sets the ceiling (`limit_usd`), the part held for foreground finish-up
(`finish_reserve_usd`) and the expiry (`expires_at`).

The lead verifies the approved envelope against each frozen package before
paid play. Its `authorization` reference (`id`, `policy_sha256`) pins the envelope.
A package declares no separate dollar limit. A planned checkpoint tells the operator
when to request a stop. It neither caps a sitting nor guarantees that a
[clean Resume](#clean-stop-resume) will be affordable.

For example, the [closed Reference approval](../decisions/owner-decisions-archive.md#reference-validation-1461)
covered one start. [Both admissions](../acceptance/2026-12-24-reference-campaign-1461.md)
shared $30, including a $2.50 finish-up reserve. The
[roughly $5.50 interval](../acceptance/2026-12-24-reference-closeout-and-checkpoints.md#planning-for-the-next-admission-1506)
scheduled reload observations. The authorization is revoked.

The host contract defines [spend accounting and stops](../contracts/player-host.md#spend). The
provider may bill attempts with unknown charges. The driver sums the cost records the hosts return
and reports unreported attempts separately; read the counted figures from the receipt's `spend`
block ([Start and close](#start-and-close)). A confirmed pre-dispatch refusal counts as an
observed attempt with zero spend. An unreported charge leaves receipt spend incomplete.

The credit limit the owner sets on the provider key is the hard cap.
The campaign runtime does not check it. Apply [best-effort cost reporting](../operator-permissions.md#finite-gameplay-budget-delegation)
at admission and closeout. Reconcile local records only. Do not seek
external corroboration for a missing charge. Preserve provider credit refusals
as run evidence with the attempt's returned cost or explicit unknown.

The package also requires 1–16 initial files and a host command of 1–8 entries,
the first an absolute regular file and the rest canonical project-local files tracked
by the clean source commit (ignored `.runtime`, `.worktrees` or dependency files refuse), with
the frozen adapter's `validate` mode accepting the route and MCP template; port 1024–65535;
and the [storage and recovery bounds](#storage-and-recovery-bounds). A resumed package must also freeze
its expected save manifest. When the lineage configuration names a curator, the package freezes
`curator-runner-config.json` among its initial files, and `curator.drain_seconds` is above 0 and
at most 1800. The multi-day Flex defaults are `drain_seconds: 420` in the frozen lineage
configuration and `after_deferrals: 2` when the runner configuration explicitly enables
Standard-tier escalation. The selected directory must have no prior started marker,
session DB, native-process receipt, actors or contexts. An existing selected player
store must be current; it never restores computer custody. The maintained
validator is authoritative and rejects changed bytes/unsupported fields before
effects. Do not remove markers to reuse a failed package.

### Operator labels

The required `labels` object contains exactly `world` and `lineage`
(`PACKAGE_LABELS` in `harness/trace/projection.py`). The evaluator and
spectator use these values to describe the run; the lineage key is the hash of the pair
([Resume](#clean-stop-resume)).

| Field | Value |
|---|---|
| `world` | Printable ASCII string, 1–40 characters. Names the game world and selects which facts the exporter delivers |
| `lineage` | Printable ASCII string, 1–40 characters. Chained sessions of one survivor share it |

Strings are printable ASCII only (space through `~`), with no control or non-ASCII
characters, and neither label is null. A missing field, extra field or out-of-bound value refuses the
package before effects, like the rest of the manifest. Preflight accepts only `campaign-run/20`.

The required top-level `context` object (`{}` by default) declares 0 to 8 **run-wide
invariant** axes (`[a-z][a-z0-9_]{0,31}`, never `game`, `world` or `lineage`; printable
ASCII values of 1 to 64 characters) that remain constant for the entire run — such as
game build, modset or scenario rules. Never place transient in-run state in `context`;
transient conditions belong in a fact's `when` clause.

Keep the label values out of the player's argv, prompt, context, route, target,
MCP configuration and environment. The sole effect of the labels and `context` on a
player-visible input is determining the
[frozen knowledge selection](#freeze-delivered-knowledge).

<a id="ending-reserve-and-external-stop"></a>

### Finish-up and external stop

Planned stops and continuation use orderly finish-up exclusively, through the atomic session
sidecar `finish-up-request.json` (`finish-up-request/1`, `harness/finish_up.py`). The first cause
wins durably; later requests find the existing one. Recorded causes are:

| Cause | Requested by |
| --- | --- |
| `disk-pressure` | The runtime, when eviction cannot restore `storage.finish_bytes` ([storage bounds](#storage-and-recovery-bounds)) |
| `envelope-expiring` | The supervisor, within `finish_up.grace_seconds` of the envelope's `expires_at` |
| `spend-reserve-reached` | The broker, when an ordinary foreground request is refused by the protected reserve; the finishing foreground may then draw it |
| `broker-crash` | The supervisor, when the broker thread has stopped |
| `operator` | `python -m tools.campaign_resume request-finish-up --run RUN [--reason TEXT]`, or the first committed crossing of a [configured session commitment stop](campaign-supervision.md#freeze-launch-and-inspect) |

The driver delivers the request to the running actor as an `orderly_stop` control and gives it
`finish_up.grace_seconds` from the request's `observed_at` (or until its earlier `hard_deadline`); at expiry the custodian fences input.
A terminal Pause or Pause evidence refuses a new request. The
[Request finish-up command](pause-timeout.md#request-finish-up) shows the operator path, and the
[external control contract](../contracts/player-host.md#external-control) defines delivery and how
the control survives handoff.

Emergency Pause is a separate immediate latch and is strictly terminal: it revokes every broker
capability, fences input, ends the session as `paused` and leaves the lineage head's launch claim
in `paused_terminal`, which permanently fences that lineage. There is no checkpoint continuation
and no rollback to the prior head. Plan every stop you want to continue from as a finish-up.

The current CDDA launch binding requires the canonical absolute
`.runtime/state/bridge/game.lock`, shared with install/preparation and the project
userdir. A different project-local lock is rejected. This is preparation coupling
outside the game-independent computer runtime; a future game binding must define
its own coherent preparation/launch exclusion rather than bypass this one.

## Start and close

Follow the [supervised launch procedure](campaign-supervision.md#freeze-launch-and-inspect)
and open the gateway URL printed by the supervisor.

The custodian takes shared exclusion and writes `started.json` before native/DB
creation. Native inherits the exact shared-lock descriptor/socket, retaining
exclusion for its own lifetime. After native absence is verified, the custodian writes the ordered `save-manifest.jsonl`
of the prepared userdir while it still holds the launch lock. The first line is the
`{"schema":"save-manifest/2"}` header, and subsequent rows are sorted by relative path.
A directory, including an empty one, has `kind: "dir"` and `path`. A file has
`kind: "file"`, `path`, `size`, `executable` (boolean) and `sha256`. The receipt binds the manifest as
`save_evidence_ref`. A resumed successor freezes `expected-save-manifest.jsonl` in
`initial_files`. Under the launch lock, the custodian verifies the checkpoint, head and active
launch claim, and that the prepared saves hash to the parent checkpoint's `save_manifest_sha256`,
before starting native. The driver writes its close-out to `driver.json`, binding the actor index (`actors.jsonl`),
and the custodian's `receipt.json` binds the frozen package (`manifest_sha256`), `driver.json`,
sealed store, and save inventory.
The custodian writes `ready.json` after starting
its service. The driver creates exclusive per-actor inputs/host traces and
operator-only resource notes. `frozen.json` is `player-host-inputs/10`, which also binds
the actor's one-time `opening.txt` and its `source-availability.json`: the custodian-owned
`player-source-availability/1` projection (`session`, `indexed`, `available`) of which frozen Board
source pins are indexed and still retained, which the host reads instead of probing the filesystem.
With [live knowledge updates](#live-knowledge-updates) each actor directory also
holds `knowledge-updates.jsonl` and the adopted versions under `knowledge/`.
The driver passes the frozen `working-state.json` through `--working-state` and
reserves actor `working-state-final.json` through `--working-state-out`. At handoff
it checks the sealed actor/session, handoff ID, context ID, context digest, final
plan validity and digest, and equality of the plan situation and sealed context
summary. Apply the same checks to an interrupted seal collected by
`computer_result`. For verified pre-dispatch abort recovery (no handoff seal), the driver
instead carries the predecessor's latest verified committed working-state tip
([player host recovery](player-host.md#recovering-a-pre-dispatch-abort)). The successor gets those exact plan bytes, evaluated against
its adopted knowledge, alongside the unchanged mission. The context stays with
custody and audit. Verify host/MCP quiescence and persist `driver-receipt.json`
before launching the successor. Receipt persistence failure marks the run
incomplete and blocks succession.

A verified direct finish likewise requires exact actor-local `working-state-final.json`
bytes matching the terminal digest. The player host writes plan commit envelopes under
`working-state-commits/v<ordinal>.json`; the driver verifies them and records the latest
`board_tip` (`ordinal`, `commit_sha256`, `state_sha256`) in `driver.json`. On Clean Resume
the driver carries the parent checkpoint's verified `board_tip` through `board-tip.json`
([player-host contract](../contracts/player-host.md)) until the session's
first commit links `parent_sha256` to it; on clean closeout, `checkpoint_board` copies a new
verified commit envelope to `.runtime/state/lineages/KEY/board-commits/<commit_sha256>.json`,
re-checks an unchanged inherited tip in place, and rejects a missing inherited tip. The host
writes compact state atomically with mode `0600`. Symlinks, nonregular files and files over
32,769 raw bytes refuse. An interrupted or incomplete finish supplies no verified fallback.
Supervised Emergency Pause pre-empts [post-fence report grace](../contracts/player-host.md#settlement-and-handoff).

The spectator scopes status, activity, source and permanent-Pause facts to their
actual sessions. A fresh admission establishes a new current target while a
previous selection remains labelled recorded evidence; it is never Resume.
Reload discards client-retained history and does not grant input authority. The
[spectator component](../components/spectator.md) owns current behavior;
the [Watch/Timeline report](../acceptance/2026-10-29-spectator-watch-timeline.md)
retains actual same-page admission/Pause evidence and its limits.

During live play, keep elapsed/receipt checks short enough to meet the selected
operator stop window. Note that periodic status snapshots can miss transient
in-flight holds that settle between polls; pass `--commitment-stop-usd` to latch
the first committed upward crossing inside the supervisor's broker
process (see [Spend authorization](#spend-authorization)), and record any missed
manual polling crossing as a protocol deviation.
Delegate extended review when it competes with runtime
ownership. Record a missed window or late closeout observation as a deviation;
a planned browser Pause is not evidence that the click occurred. No additional
monitoring service or per-action approval is required.

SIGINT/SIGTERM or browser Pause permanently fence input. Finalization closes the
channel and exact owned groups, with bounded signals if necessary. It never scans
for or adopts unrelated processes. Normal native exit zero is sampled before
forced cleanup. Save-to-menu, player save/success claims, native exit and absence
are separate evidence.

`receipt.json` (`campaign-receipt/11`) reports the outcome, custody (driver quiescence, native
absence, input revocation, normal native exit), the `driver_ref`, `store_seal` and
`save_evidence_ref` bindings, whether Pause was requested, and the run's spend. Its `spend`
block is closed:

| Field | Meaning |
| --- | --- |
| `reported_usd` | The sum of the cost the provider reported, over the responses that reported one |
| `observed_attempts` | HTTP starts of every purpose read from the host traces |
| `unreported_attempts` | Attempts without a usable provider charge |
| `complete` | Whether [trace reconciliation](../contracts/player-host.md#spend) is complete. When false, the spend is unknown. |

The dollar amount is decimal text. The invoice and the broker's envelope ledger are separate from the
reported cost; read exposure from the ledger with `tools.spend_authorization status`. For an
incomplete trace, treat the observed subtotal and counts as lower bounds.
A direct finish yields `player_task_complete_unassessed`,
`player_cannot_continue_unassessed` or
`player_external_stop_complete_unassessed`. After a native-channel EOF fence,
the driver requires a verified signal-free native exit with code 0 to record
any of these outcomes and seal the admission's final plan. An earlier non-cleanup permanent
fence remains `interrupted` through adapter closure.
Generic stop control can succeed without a normal native exit. Apply any separately
frozen game-persistence or exit criterion to its own evidence lane, using
[the settlement contract](../contracts/player-host.md#settlement-and-handoff).
The separately persisted `driver.json` summary (`player-driver/12`, bound by `receipt.json`'s
`driver_ref`) is a bounded root summary
(`session`, `outcome`, `finish_up`, `actor_count`, `last_actor`, `actor_index_sha256`,
`board_tip`, `operation_tail`, `settled_through`, `terminal_unacknowledged_input`).
A `completed` or `orderly_stop` closeout normally requires `operation_tail` to be settled
(`operation_tail.op_seq == settled_through`). The one exception is a game that exits normally
while handling the final actor's last input, such as Quit: the channel EOF arrives before that
input's native receipt, or before the receipt of the observation that follows it. The custodian
then reads the sealed store and records `terminal_unacknowledged_input`
(`{actor_id, op_seq, operation, request_kind, action_index, native_exit_zero}`,
where `request_kind` is `"input"` with a nonnegative integer `action_index` on
native-channel EOF delivery, or `"observe"` with `action_index: null` when
native-channel EOF cuts off the post-input observation after full delivery, and
`native_exit_zero: true`) only if all of these hold: no Pause or cancellation; the
first input fence was the channel EOF; custody reports normal native exit zero, native absence,
quiescent hosts and revoked input; the store is sealed and the save evidence is bound; and that
input, belonging to `last_actor`, is the newest operation, the only unsettled one, at
`settled_through + 1`, with an unreceipted native delivery (validated against the
store's own delivery/observation EOF records). Otherwise the field is `null` and an
unsettled tail downgrades the outcome to `incomplete`. The input stays unsettled: no receipt is
created, nothing replays it, and `settled_through`, the store seal and the curator drain stop
before it. Supervision, deferred advancement and Resume apply the same check to the bound
`driver.json` before using the closeout. `actors.jsonl` indexes each actor's ID, receipt path, and digest (bound by `actor_index_sha256`),
while each full per-actor record lives in `actors/actor-<N>/driver-receipt.json`, so the receipt stays within the
supervisor's read bound however many actors the run uses. No receipt alone accepts gameplay.
Preserve failures and unrun lanes.

A development run is recorded once its terminal and receipt exist, with
`.venv/bin/python -m tools.run_ledger record PACKAGE --study ISSUE --label LABEL`,
where `LABEL` is the
run's short name in its study's dated record (default: the package name). That command appends one
[`dev-run/5`](../contracts/run-ledger.md#tracked-run-ledger-and-metrics-snapshot) row to
`data/evaluation/runs.jsonl`, the one numeric record of the run: the study's record cites
that row or a generated table and keeps no hand-typed copy of attempts, spend or duration.
The figures come from the receipt; none is typed in. A package without a verified terminal
gets no row, and no further run is made until the lead resolves it.

`run_ledger totals --study ISSUE --envelope USD` applies the
[actual-spend admission rule](../operator-permissions.md#finite-gameplay-budget-delegation),
with `--forecast-largest USD` standing in for the largest admission before any completes. When any
recorded run in the study has incomplete receipt accounting (`spend_complete: false` or
`unreported_attempts > 0`, where `provider_usd` is preserved as a lower bound) or
`unaccounted` accounting (no receipt spend where an actor may have incurred charges; see the
[run ledger contract](../contracts/run-ledger.md#tracked-run-ledger-and-metrics-snapshot)), strict
`totals` withholds admission (`headroom_usd: null`, `admit: false`). Passing
`--spend-ledger PATH` (with optional `--finish-reserve`, `--min-finish-reserve`, and
`--min-remaining-seconds`) preserves `accounting_complete: false` while computing bounded
conservative headroom against the read-only `spend-authorization/4` ledger
([conservative continuation](../contracts/run-ledger.md#conservative-continuation)).
With `--spend-ledger`, `--envelope` must match the lineage's rolling limit
even when the study covers several starts. That limit must cover conservative
spend across all lanes, twice the largest conservative admission and the
remaining finish-up reserve.
Nonnegative headroom alone cannot clear the other continuation checks.
The [live broker](#spend-authorization) separately checks each request. Passing
that check leaves no guarantee of another admission.

Never reopen the selected package, delete markers to retry, replay uncertain input
or resume after user Pause. Use a fresh coherent admission after owned cleanup.
The [production report](../acceptance/2026-10-29-computer-control.md) retains scoped
actual outcomes; each new admission still needs its own evidence and closeout.

[Operations index](../runbook.md).


## Clean-stop Resume

A checkpoint requires positively verified supervised closure, quiescent actors,
revoked input authority, native absence, and a successful settlement matching the
original player finish and recorded outcome. The operation store must be settled through `settled_through` with no
unresolved delivery, except for the single verified terminal Quit-EOF operation
described above (`terminal_unacknowledged_input` at `settled_through + 1`, belonging
to `last_actor`, with native-channel EOF, non-partial delivery, and signal-free
native exit code `0`). The lock-captured save manifest must be bound to the sealed custodian
receipt (`save_evidence_ref`).

A lineage's `lineage-head/5` is created with its `lineage-config/3` and gains a checkpoint only by clean closeout
(see [lineage checkpoints](migration.md#lineage-checkpoints)); there is no conversion of a
retained predecessor. On a normal, non-paused native exit (`returncode == 0` with no signals),
the custodian (`tools/campaign_run.py`) makes a best-effort pre-capture of the receipt-bound
private snapshot at `save-snapshots/<save_manifest_sha256>/` under the lineage while it still
holds the shared game lock (recording any pre-capture error without invalidating the already-sealed
save manifest). After a claimed run closes cleanly, the supervisor advances
the head (`advance_on_closeout`); if that advancement was deferred, run
`campaign_resume advance` (below). Advancement verifies the retained closeout records
(terminal, receipt, driver record, save manifest and final plan commit). Under the
shared game lock, if `save-snapshots/<save_manifest_sha256>/` already exists, advancement
verifies and reuses that receipt-bound snapshot even if the live userdir later drifted; only
when the snapshot is missing does advancement verify the live userdir against the receipt-bound
manifest and copy, sync and rehash it before publishing `save-snapshots/<save_manifest_sha256>/`.
After a durable head advance, it can prune the previous snapshot when the save digest changes.
The snapshot uses space for one full userdir and a second copy during advancement.
Resume preparation requires the current checkpoint's verified snapshot.
Before native launch of the successor, the custodian
(`tools/campaign_run.py`) verifies the snapshot again and the live userdir inventory against
`expected-save-manifest.jsonl` and the parent checkpoint's `save_manifest_sha256`, and verifies
the successor's frozen `working-state.json` against the parent checkpoint's `board_tip`
under `.runtime/state/lineages/KEY/board-commits/<board_tip.commit_sha256>.json`.
Persistence is judged from the receipt-bound userdir inventory and normal native exit.

The lineage key is the first 32 hex characters of SHA-256 over canonical JSON
`[world, lineage]`. Print it with
`python -m tools.lineage_head key --world WORLD --lineage LINEAGE`.
Under `.runtime/state/lineages/KEY/`, `config.json` is the immutable `lineage-config/3`, `head.json` is the
active `lineage-head/5` and `lineage.lock` serializes changes. The head holds the configuration digest, the
latest `checkpoint` and its digest (null until the first clean closeout), and at most one launch
`claim`. A checkpoint pins the clean `session`, its parent checkpoint digest, the closeout (terminal)
digest, the save-manifest digest and the plan commit (`board_tip`). Plan commits are kept under `board-commits/`. A launch claim binds one
successor session, claim ID and manifest digest and is in state `starting`, `active` or
`paused_terminal`. A `starting` claim is written before the supervisor publishes `watch-start.json`
and becomes `active` once it is published (a two-phase launch). `paused_terminal` is written by
Emergency Pause and refuses every later launch, advance and Resume on that lineage.

```sh
python -m tools.campaign_resume request-finish-up --run .runtime/state/computer-sessions/PREDECESSOR
python -m tools.campaign_resume resume --run .runtime/state/computer-sessions/PREDECESSOR
```

`request-finish-up` records a canonical, durable `finish-up-request/1` in the run (the first cause
wins; terminal or Pause evidence refuses it). Launch claims follow three distinct steps:

1. `resume` verifies, under the lineage and shared game locks, the predecessor's sealed terminal
   and that the head's checkpoint is that session, then prints a proposed successor `lineage`
   binding (`key`, `config_sha256`, `parent_checkpoint_sha256`, `claim_id`) as JSON without
   acquiring a claim. It refuses a `paused` terminal, a `paused_terminal` claim and an existing
   launch claim. For a resumed package, copy the predecessor's `save-manifest.jsonl` to
   `expected-save-manifest.jsonl` (frozen in `initial_files`). If the parent checkpoint's
   `board_tip` is non-null, verify `.runtime/state/lineages/KEY/board-commits/<board_tip.commit_sha256>.json`
   using `read_board_commit(path, session=envelope['session'], tip=board_tip)`
   (matching the custodian's binding in `tools/campaign_run.py` even when closeout carried a prior session's
   plan forward), write its bare working state via
   `serialize_working_state(...)` (passing the commit envelope itself fails validation), and
   pass that bare working state file to `tools.source_index --prior-working-state`; if `board_tip`
   is null, omit `--prior-working-state` so an empty `player-working-state/5` is written. Resume requires a current working-state checkpoint. Start a fresh lineage after a working-state schema cutover.
2. `tools/campaign_package.freeze_manifest` writes `manifest.json` (generating its own fresh
   `lineage.claim_id`) and `lineage-config/3` without acquiring a launch claim; multiple candidate
   packages may be prepared against the same parent checkpoint.
3. The supervisor (`tools/campaign_supervision.py`) acquires the exclusive two-phase launch claim
   (`starting` before `watch-start.json` is published, then `active`) at launch under the shared
   game lock and lineage lock, binding one successor session and package path to that parent
   checkpoint and refusing any competing package. The custodian (`tools/campaign_run.py`) then
   verifies the live userdir saves and frozen `working-state.json` against that parent checkpoint
   before native launch.

Never remove a claim or launch marker to rearm a package. Whenever both locks are needed, acquire
the shared game lock before the lineage lock. This addresses
[R-REPEATED-INPUT and R-SAVE-LOSS](../risks.md#operating-risks) at the
cost of an inventory recheck and one package-bound launch claim per checkpoint.

| Command | When to use it and what it verifies |
| --- | --- |
| `python -m tools.campaign_resume abandon --package SUCCESSOR` | Release an active claim after a verified `failed_pre_actor` terminal. Refuses a different terminal outcome or evidence that contradicts zero-actor close-out. |
| `python -m tools.campaign_resume recover --package PACKAGE` | Clear a stranded `starting` claim or an `active` claim when no terminal sidecar exists (or a matching `cancelled_starting`/`failed_pre_actor` terminal already exists). Refuses while the shared game lock or `supervisor-live.lock` is held, while the loopback gateway or published viewer port is listening, and — on `starting` or an unpublished terminal — if `pause-requested.json`, `session.sqlite3`, `receipt.json`, or any non-directory `actors` path or nonempty `actors/` directory (actor directories, stray files, or symlinks) exists (`native-process.json` alone does not block recovery). |
| `python -m tools.campaign_resume recover-aborted --package SUCCESSOR --reason TEXT` | Restore the last clean checkpoint after an active successor ends in a verified [non-Pause post-actor failure](#recovering-an-aborted-successor). |
| `python -m tools.campaign_resume advance --run RUN` | Complete deferred checkpoint advancement after a verified `completed` or `orderly_stop` terminal. Refuses while the supervisor holds `supervisor-live.lock`, or if the closeout evidence or save snapshot fails verification. Repeating the command for the current checkpoint while no successor claim exists returns `already_advanced`. |

These commands require the shared game lock. The supervisor holds
`supervisor-live.lock` for its full run lifetime. The lock file may remain after
exit. After abandonment or pre-spawn recovery, prepare a fresh package against the
current lineage head.

For supervised play the runner starts whenever the lineage configuration names a curator. An
explicit `--curator-runner` file is optional and must match the frozen
`curator-runner-config.json` byte for byte. The supervisor requires a configured curator for this flag.

### Recovering an aborted successor

`recover-aborted` takes the shared game lock and then the lineage lock. It verifies
the active claim against the successor manifest, watch-start and `failed_post_actor`
terminal. The supervisor, gateway, viewer and any recorded native process group
must be absent. The terminal and bound receipt must show no Pause, and the
receipt must establish native absence, revoked input authority and quiescent
deciding hosts. Recovery requires positive session-bound
[native shutdown proof](../contracts/computer-control.md#computer-operations-and-custody)
and, when the lineage configures a curator, rolls back any curator publications from
the aborted session via `harness.curator.gate.restore_aborted_session`, treating the
version bound in `delivered-knowledge.json` as a lower bound (preserving unrelated
publications before the aborted session's first publication, rolling back to the
immediate predecessor of that first aborted publication, and refusing fail-closed if
another session or operator restore intervened at or after it) before restoring the
verified parent snapshot.

The clean parent must have a verified userdir snapshot and a resolvable Board tip
when present. The live userdir and the archive must support a same-filesystem
rename. Recovery checks the live userdir against `aborted_userdir_sha256`, which
must match the terminal-bound receipt's save digest, before any archive rename.
A changed tree blocks recovery. Recovery writes the durable `lineage-recovery/1`
recovery-intent record at `recoveries/<claim_id>.json` before curator rollback or
userdir renames (so a refused rollback leaves the intent record beside the still-active
claim for inspection or matching retry), rolls back curator publications from the
aborted session when configured, moves the failed admission's userdir to
`aborted-userdirs/<session>/`, restores and rehashes a copy of the snapshot, and
durably clears the active claim to mark completion while preserving the parent
checkpoint and the aborted session directory. If interrupted while the claim is still active,
rerun with the same package and reason; if interruption killed a Git child inside curator
rollback leaving a stale `.git/index.lock` or `.git/` ref lock (such as `refs/tags/<version>.lock`),
recovery preserves the active claim and refuses with a stale-lock error—confirm no Git process is
running, remove the named lock file, and rerun recovery with the same package and reason. Prepare a fresh package from the clean
parent with `resume`. Budget space for the restored userdir alongside the
retained archive. This addresses
[R-SAVE-LOSS and R-REPEATED-INPUT](../risks.md#operating-risks).

### Spend authorization

Create the SQLite WAL envelope (`spend-authorization/4`) before freezing a package that names it. The
envelope lives under `.runtime/state/spend-authorizations/AUTHORIZATION/ledger.sqlite3`:

```sh
python -m tools.spend_authorization create AUTHORIZATION --lineage-key LINEAGE_KEY \
  --limit-usd USD --finish-reserve-usd USD --expires-at UTC
```

One rolling envelope (`limit_usd`, `finish_reserve_usd`, `expires_at`) serves the foreground
player and live curator and hygiene with no per-admission slices and no
background sub-caps. The supervisor resolves the provider credential from the environment or
the mapped keychain item and hands it only to its own loopback broker (`tools/spend_broker.py`),
which injects it on each upstream request. Hosts receive scoped capability URLs. Each request
takes a hold from the envelope. The broker checks the sum of tracked spend, active holds,
unresolved exposure and the remaining protected finish-up reserve before admitting a new hold.
Only the finishing foreground may draw the reserve. The envelope stores running integer totals
in nano-USD or finer units when an amount requires more precision. Wire dollars use canonical
decimal text.

Construct the unstarted `campaign-run/20` package with explicit world and lineage labels. The
package's `authorization` reference pins the envelope ID and its `policy_sha256`; the supervisor
refuses a launch whose envelope is missing, revoked, expired or bound to another lineage key or policy
digest. On statically bounded foreground routes, supervised preflight also refuses a launch before
acquiring a launch claim when `finish_reserve_usd` is below one worst-case foreground player hold
(`route_max_hold_usd`, e.g. `$2.74788` for Terra; that is the minimum for admission, and multi-turn
finish-up sequences still need a larger operator reserve budget). The envelope's `expires_at` is also a finish-up trigger: within `finish_up.grace_seconds` of
it the supervisor requests an orderly stop.

For an approved study commitment stop, pass `--commitment-stop-usd USD` to supervision. The
threshold covers only the selected session across both lanes. It counts active holds at their
reserved amounts, settled holds at their booked amounts, and missing-usage holds at the higher
of their reserved and booked amounts. Released and capacity-deferred holds contribute zero.
The threshold lives only in the supervisor process, outside the package, player context,
and spend ledger schema. Preflight and broker construction refuse any threshold at or
below the sum of configured active lanes' worst-case per-request hold ceilings (player
plus curator when configured), quoting the computed floor, and refuse routes that lack
an explicit static prompt token ceiling (`prompt_bound_tokens` or `max_prompt_tokens`).

Inspect exposure with `python -m tools.spend_authorization [--runtime-root DIR] status AUTHORIZATION`.
Append `--include-holds` to include per-request rows from the same read-only WAL snapshot.
A busy or locked terminal write is retried while the broker runs. The broker periodically
recovers its expired holds and recovers previous brokers' orphans at startup.
Recovery releases unsent holds and preserves the full ceiling of dispatched orphans as
`missing_usage` exposure. `revoke AUTHORIZATION` stops dispatch. Emergency Pause revokes
through the broker.

A completed, verified Flex capacity refusal before model output or billable usage
settles as `capacity_deferred` with zero cost and zero exposure. This applies to an
HTTP 429 capacity reply or to an HTTP 200 SSE reply whose first semantic frame is a
capacity 429 error. Interrupted or ambiguous replies retain conservative exposure
when usage is missing. See [conservative continuation](../contracts/run-ledger.md#conservative-continuation).

The rolling failure breaker is keyed by `route:lane:tier`. An open Flex breaker leaves
the Standard tier available under its own breaker. After cooldown, one half-open probe
owns the slot. A capacity deferral releases it without resetting the failure count and
leaves the breaker half-open. A successful probe closes the breaker, and a failed probe
reopens it with backoff.

On non-Pause closeout the supervisor closes new background (`curator`) broker
admission (`402 broker-closing`) and waits up to 20 s for already-dispatched background
holds to settle before terminating the curator runner.

#### Provider-reported cost

For OpenRouter, the adapter reads `cost` and
`cost_details.upstream_inference_cost` from each usage record. With
`is_byok: true`, both amounts are required and the adapter adds them. Otherwise,
it uses the larger available amount. The largest usable charge across the
response counts, including charges received on error streams such as HTTP 502 or before
a cutoff. Without reported cost, usable token counts provide the tracked estimate, and
any uncovered part of the hold stays reserved as `missing_usage` exposure.
[Billing adapter](../../tools/curator_host/providers.py)
