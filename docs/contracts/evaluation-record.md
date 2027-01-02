---
owner: lead
review_trigger: Changes to record formats, metrics or game bindings in harness/evaluation/ or tools/evaluate.py
status: active
---

# Run evaluation records and metrics

This contract covers the evaluator's inputs, records, binding and metrics
([evaluation framework proposal (#383)](https://github.com/CVX-Hull/enactive/issues/383)).
[ADR008](../decisions/008-evaluation-and-spectator.md) owns the rationale.

Every evaluation value is **interpretive**. It is derived from recorded evidence, carries its
source and confidence, and accepts nothing. Frames, receipts and the issue's decision
rule still decide acceptance. No evaluation value reaches the player.

## Inputs

The evaluator reads one run directory read-only:
- `session.sqlite3` (`computer-session/3`);
- `sources/*.png`;
- each `actors/actor-N/host.jsonl` (`player-host/20`, telemetry 20), including its per-request context
  manifest;
- `actors/actor-N/frozen.json` (`player-host-inputs/10`, which binds `opening.txt`) and matching frozen
  `delivered-knowledge/7`;
- available `player-working-state/5` input and lifecycle output for verified continuity evidence;
- frozen references to `lineage-head/5` and `spend-authorization/4` in current
  packages, drivers and receipts when attached. These are recorded references in
  the run directory. Evaluation has no access to the mutable head or spend ledger;
- the handoff contexts under `contexts/*.json` (`player-handoff-context/2`),
  the unchanged custody and audit record. ADR006 leaves `harness/application.py`
  and this record free of plan semantics;
- `manifest.json` (`campaign-run/20` or an indexed sealed archive tuple), including its operator labels and `context`;
- `receipt.json` (`campaign-receipt/11`, with `player-driver/12`) and
  `watch-terminal.json` (`campaign-watch-terminal/5`), when recorded;
- the run's `player-journal/3` public call and hint store.

Open SQLite read-only with a bounded busy timeout (`records.connect_readonly`, for run
inputs and evaluation records alike). A live run store is read under the shared
`store-read.lock` admission protocol (`snapshot.admitted`). A run directory without
`store-read.lock` (such as a sealed evidence bundle, where `.lock` files are excluded at
seal time) is read lock-free (`closed_store=True`) only when its verified
`watch-terminal.json` and bound `campaign-receipt/11` `receipt.json` record
`store_seal.sealed: true` with a non-negative integer `settled_through`, and every page
read from `session.sqlite3` matches `sealed=True`, `settled_through`, and the manifest's
`session`. A store whose file and directory are writable (a live
run, or a record a live pass is extending) opens with `mode=ro`, so rows still in its
write-ahead log are read. A sealed store, whose file or directory is not writable (a
`chmod a-w` evidence bundle), opens with `mode=ro&immutable=1`, because a write-ahead-log
store cannot open read-only without its shared-memory file. Immutable mode ignores the log,
so a sealed store whose `-wal` file is not empty is an error, never read incomplete. A
missing or unsupported input format is an error naming the file and version. Nothing is
guessed.

**Run name.** A record's `run` is its run directory's name as supplied (a symlink keeps
its own name), except that a sealed bundle's `<bundle>/run` directory takes its bundle's
name (`sources.run_name`), so the runs of two bundles never share the name `run`. `evaluate-runs` and the
[run ledger](run-ledger.md) use the same name.

**One JSON reader, one host parser.**
- Every JSON document the evaluation side and the viewer read from a run or from
  `data/evaluation/` goes through `records.loads`: a malformed document, a duplicate key or
  a non-finite number is an error naming where it came from. Files go through
  `sources.read_json_file` and `read_json_lines`, which refuse a file over 16 MiB.
  The exceptions are the binding's own `atlas.json` and `anchors.json` (`atlas.py`), which
  ship with the code, and the tool-result text embedded in host events (`context.py`,
  `host.py`), which is probed for JSON and may be anything.
- The viewer reads a run's `manifest.json` only through `sources.read_manifest`, so an
  unsupported version is rejected there too.
- `harness/computer/protocol.py` keeps its own decoder, because the import contracts
  forbid the computer importing evaluation.
- `sources.iter_host` is the one offline parser of `host.jsonl` (`player-host/20`, telemetry 20), used by
  the evaluator, the viewer and `host-summary`. The supervisor's live incremental reader in
  `tools/campaign_player.py` stays separate because evaluation never gates the control path
  ([ADR008](../decisions/008-evaluation-and-spectator.md)). `iter_host` is bounded to 64 MiB
  per line and two million lines per trace, skips blank lines, and rejects a trace that is
  empty (or only blank lines), whose first event is not a `host-start`, or whose
  `host-start` is not `player-host/20` telemetry 20. For an [archived run](#implementation-rules),
  the parser also accepts the exact host version and session in its manifest's archive
  entry. An unterminated final line that does not parse is an error for `host-summary`.
  The evaluator and viewer ignore it because a trace may still be appending. A malformed
  line ending in a newline is always an error.
- `host-summary` groups completed player responses by the endpoint label the
  stream reported. When an archived trace lacks the top-level label, it reads the
  response progress label if present. It leaves the pair ending at a successful
  context cut out of the prompt-composition fit. A held-back cut leaves the pair
  eligible for the fit.

**Sequence and incremental reading.**
- The operation sequence `seq` is the `operations` table's rowid.
- An incremental pass reads rows with `seq` greater than the last one seen.
- It also re-reads every earlier row whose `final_json` was still null, because the
  store settles an operation after inserting it.

## `evaluation-record/2`

One SQLite file per run and version pair:
`.runtime/state/evaluations/<session>/<core_version>-<binding_id>-<binding_version>.sqlite3`.
Its `metadata.state` is `live` or `final`.
- **Live.** The viewer may write and extend a `live` store while the run moves.
- **Final.** `evaluate-run` writes a `final` store after the run ends, replacing a
  `live` store of the same versions. Input digests are taken only then.
- **No overwrite.** A `final` store is never overwritten by a `live` pass and is never
  continued incrementally; only an explicit `evaluate-run --replace` (a `final` pass)
  rewrites it. A `live` pass is refused while a `final` store of the same versions exists,
  and it never erases the final input digests. The viewer then serves the `final` store
  read-only, stops live evaluation and reports that in the summary's `evaluator` status
  (`finished`). Re-scoring under new versions writes a new file. Hand-scored evidence
  elsewhere is never modified.
- **Lineage.** `evaluate-lineage` takes one lineage's admission run directories in order. It
  scores any admission without a `final` store as `evaluate-run` does, then writes
  `continuity` events and the five `lineage.*` metrics (continuity, elapsed time, the day
  check, knowledge carry and publication carry) into every admission's store. Publication
  carry is unknown for any pair without two current manifests. Stitching again after re-scoring an
  admission restores them.
- **Current versions.** Core 6 (`CORE_VERSION = 6`) and CDDA binding 3. Binding 3
  includes `severe_needs` and reads game screens the player works in as `ui`
  (mode reader version 2). Dated tables select archived rows through the historical
  reader from `data/evaluation/run-metrics-historical-v1.jsonl`.

The archived [probe episode document](../../data/evaluation/probes/397/episodes.json)
uses `probe-episodes/1` and remains available as a static study artifact.

| Table | Columns | Meaning |
| --- | --- | --- |
| `metadata` | `key`, `value` | `schema` (`evaluation-record/2`), `state`, `core_version`, `binding_id`, `binding_version`, `run`, `session`, `labels` (from the manifest), `last_seq`, `first_in_play_seq`, input paths with SHA-256 digests (final only), `created_wall` |
| `steps` | `seq`, `operation_id`, `actor`, `kind`, `wall`, `decision`, `tokens`, `dollars`, `game_time`, `mode`, `source_id`, `frame_sha256`, `frame_changed` | One row per computer operation. Three clocks: wall seconds; agent counters (decision index, cumulative tokens and dollars); nullable game time in the binding's unit. |
| `readings` | `seq`, `reader`, `reader_version`, `value`, `confidence`, `abstain` | One row per reader per step. `abstain` holds a reason, and `value` is then null. Abstention is never counted as zero. |
| `events` | `id`, `seq_start`, `seq_end`, `kind`, `source`, `confidence`, `payload` | Interval or point events (the kinds are listed below) |
| `metrics` | `name`, `version`, `value`, `count`, `denominator`, `missing` | One row per metric. `count` and `denominator` are always stored. `missing` names the missing-data rule that applied, or is null. |

**Event envelope.**
- `source` is one of:
  - `harness`: a recorded mechanical fact;
  - `reader`: a binding reader;
  - `player_claim`: player text or a player record;
  - `human`.
- `confidence` is 0–1, or null for mechanical facts.
- `payload` is JSON. Core field names never contain game words; game detail lives in
  `payload.binding`.

**Core event kinds.**

Mechanical (from host traces and the session store):
- `handoff`;
- `memory_read` (current knowledge reads and queries, with returned record or compact hit IDs);
- `tool_refused`;
- `context_eviction` (images omitted or blocked);
- `custody_stop`.

Records written by the isolated historical reader (`harness/historical/`) may also carry `memory_write`, `program_save` and `program_run` events from retired tools.

Derived from readings:
- `mode_change`;
- `long_activity`: consecutive clock readings advancing at least the binding threshold;
- `no_effect`: three or more consecutive completed decisions whose returned frame
  SHA-256 matches the previous capture. Missing comparisons break the run.
- `loop`: a window of eight completed decisions with exactly two returned frame
  hashes and at least three changes between adjacent hashes. Adjacent qualifying
  windows make one event. Missing hashes clear the window.
- `ineffective_repeat`: the same binding-declared movement input on three or more
  consecutive decisions, with under 1% pixel change in the binding's map region. It is
  an ambiguous low-change signal, not a stall and not proof that play was ineffective:
  it also fires during an ordinary stationary melee exchange or any other repeated
  movement input whose map region barely changes. A reader needs the surrounding
  frames to judge it;
- `vital_change`, `threat_change`;
- `milestone`;
- `death`;
- `continuity`.

## Core quantities and the binding interface

The interface is [`harness/evaluation/core/binding.py`](../../harness/evaluation/core/binding.py).

| Quantity | Core meaning | The binding supplies |
| --- | --- | --- |
| `mode` | `in_play`, `ui`, `menu`, `prompt`, `loading`, `dead`, `unknown`. `ui` is a game screen the player works in while the game is loaded (an inventory, a crafting list); `prompt` is a dialog or other window that interrupts play | A mode classifier over a frame |
| `game_time` | Monotonic elapsed time in one unit | A clock reader, its unit and a maximum plausible jump |
| `vital` | Normalised 0–1 with scope `whole` or `part:<id>`, and a binding-decided `critical` flag | Readers that map labels or bars to vitals |
| `threat` | Nonnegative integer count and bucket (`none`, `low`, `high`, `lethal`), nullable when unreadable | A threat reader and its bucket rule |
| `identity` | Text identifying the playing entity, when legible | An identity reader |
| `milestone` | A rung on an ordered ladder, with first-reached times on all three clocks | The ladder; each rung names the reader evidence that fires it, or `human` |
| `death` | A death event with a binding-supplied cause string | A death-screen reader |
| severe needs | The lineage day check's failing needs at one step | `severe_needs(values)`: the needs that fail, `[]` when none does, None when the needs are not legible |

**Plausibility guard.** A clock reading earlier than the last accepted one, or later by
more than the binding's maximum jump, abstains with `implausible`. The exception is a
jump the next reading confirms.

**Accuracy floors (a process rule).** Each reader has a held-out validation record in
`data/evaluation/reader-validation.json` with a floor: clock 98% exact, mode 97%, every
other reader 95% on non-abstained frames. The mode reader's `ui`-versus-`prompt` boundary
has its own entry, `mode_ui`, because the `mode` sample was taken before that boundary
existed; until `mode_ui` passes, `mode.ui_share` and `mode.interruption_share` are
unvalidated, and so is a `ui` or `prompt` reading from a mode reader newer than the
version the `mode` entry validated (earlier readings keep the `mode` result). The record is shown with every reader's values,
with `pass` of `true` (floor met), `false` (below it) or `null` (unmeasured, with a note).
Values are never hidden. A metric derived from a reader without `pass: true` is labelled
unvalidated: the metric JSON carries `validated` (`true`, `false` or `null` for a metric
that reads no frame reader) and the page shows it next to the provenance chip. At present
`death` (recall unmeasured: no held-out death screen) and `threat` (empty lists only) are
`null`.

**The CDDA binding** (`harness/evaluation/cdda`) supplies:
- a glyph-atlas sidebar reader for date and time;
- a main-view mode template;
- a window-size rule for `ui` (binding version 3, `readers.game_ui`): a full-height side
  panel (overmap, look-around, nearby items), a window at least 400 px wide whose side
  border is at least 240 px tall (inventory, consume, pickup, wield), a full-width screen
  (crafting), or a narrower item-selector window whose bottom border carries both
  `< [/] Filter >` and `< [;] categories >` (reload, pour into) is `ui`, unless a floating
  dialog (a query, a distraction or direction prompt, an activity notice, or a distinct
  floating window over a narrow selector) is drawn on it; any other window, including the
  in-game main menu, is `prompt`. The sizes come from the frames of the eleven
  [#896](https://github.com/CVX-Hull/enactive/issues/896) admissions, without a held-out
  sample;
- need labels for hunger, thirst, weariness and pain;
- limb bars;
- monster-list ink;
- the death screen;
- identity where legible;
- a 900-second long-activity threshold;
- severe needs for the day check (binding version 2), as defined for the
  [long-horizon study (#382)](https://github.com/CVX-Hull/enactive/issues/382):
  - thirst "very thirsty", "dehydrated" or "parched";
  - hunger "very hungry", "famished", "near starving" or "starving";
  - rest "dead tired" or "exhausted", read from the weariness reader's `rest` field (its
    `label` is the worse of weariness and rest).

  This is narrower than the readers' `critical` flag, which also covers pain, red labels
  and limbs;
- this ladder (evidence in brackets):

| Rung | Evidence | Rung | Evidence |
| --- | --- | --- | --- |
| `in_play` | reader | `clean_water` | human |
| `armed` | human | `slept` | reader |
| `water_obtained` | human | `survived_first_night` | reader |
| `drank` | reader | `elapsed_24h` | reader |
| `food_obtained` | human | `elapsed_72h` | reader |
| `ate` | reader | `elapsed_168h` | reader |
| `shelter` | human | `resupplied` | human |

A `human` rung is reported as not assessed until a human or a later reader confirms it.

### How the binding detects a UI change

There is no UI hash check, and no check compares the game's UI with anything. What exists:
- A frame that is not 960×640 abstains: the `mode` reading carries `frame_size` and no
  other reader runs.
- The glyph atlas (`atlas.json`) carries a version and an 8×16 cell size, and loading it
  fails when either differs from the code's. This guards the atlas data against the code,
  not the game UI against the atlas.
- A font change at the same frame and cell size shows as `no_signature`, `label_occluded`
  and `unknown_glyph` abstentions: label and anchor checks fail before most glyphs are
  decoded, and the cells' ink masks are not in the atlas.
- A same-font layout change shows as `label_occluded`, `unknown_label`,
  `clock_not_legible` or `no_signature` abstentions, depending on what moved. It is not
  guaranteed to abstain: the clock reader only lowers its confidence to 0.85 when its
  `Date:` and `Time:` labels are not where it expects but its text still parses.

Abstentions show as lower `reader.coverage`. The atlas is relearned when the game's font,
size or layout changes (this follows the custom-code table in
[ADR008](../decisions/008-evaluation-and-spectator.md), whose correction line points here).

## Metrics, version 1

The current core reports current journal activity with `knowledge.reads`,
`knowledge.deliveries`, `context.uncovered_cuts` and `source.ancestor_reads`.
Lineage stitching makes two independent comparisons. Diagnostics → Metrics
displays both from the summary's metric rows. Last live delivery compares version
labels. The next opening label is the first delivered briefing, falling back to
the frozen snapshot. It can differ from the frozen opening if play already
received a newer briefing.

Confirmed publication compares the predecessor's final exported bytes with the
successor's manifest-bound `delivered-knowledge.json` on disk. Stitching reads
these artifacts even when it reuses evaluator stores. It checks the successor
start binding, lineage and configuration and reconstructs the referenced parent
checkpoint digest from the terminal, bound receipt and driver Board tip.
This identifies the recorded link. It does not reauthorize Resume, revalidate
saves or prove what the player used.

The terminal runner status and non-restored covered prefix must agree on session,
last covered operation and exported version. The latest version must be the higher of
the confirmed ingestion prefix and any published hygiene verdict. An explicit drain must have completed
at that target. With no drain, a confirmed final export can still be checked.
Only publications the runner recorded are in scope. A recorded later unconfirmed
tag, restore, incomplete drain, missing export, unverifiable
opening or unresolved link leaves the comparison unknown. The boundary records
the export and frozen versions, drain disposition, byte match and missing reasons.
A verified mismatch counts in the denominator. The reader never infers equal
bytes from equal version strings.

The [historical evaluator](../../harness/historical/evaluation.py) derives
`agenda.calls` and the historical `player-memory/2` memory and program metrics
from indexed archives. It preserves metric keys referenced by historical change
records, including the per-kind key for `memory.records` and the per-status key
for `programs.outcomes`.

A **decision** is one completed `computer_input` operation; operations before the first
one (decision 0, such as the opening observe) belong to no decision, so a run without
input has no mode or frame-progress decisions. Rates are shown with their
counts. The pace median built from fewer than five qualifying intervals reports
`missing: insufficient` (the one name for this rule). Every other rate and median carries
its `count` and `denominator`, and the viewer shows an insufficient sample as such.

| Name | Definition | Denominator | Missing data |
| --- | --- | --- | --- |
| `survival.game_hours` | Last accepted game time minus game time at `first_in_play_seq`, in hours, with `died` (death event) or `censored` (alive at stop) | — | No accepted reading: null |
| `pace.routine_seconds_per_decision` | Median, over consecutive accepted clock pairs with at least one decision between them and a gap below the long-activity threshold, of (game-time change ÷ decisions between) | pairs | Fewer than five pairs: missing |
| `pace.long_activities` | Count and total game seconds of `long_activity` events | — | — |
| `pace.dollars_per_game_hour` | Configured-rate spend on requests started from the first in-play clock through the last accepted clock of the survival episode, inclusive, ÷ hours in that span | game hours | Zero hours or no priced requests in span: null |
| `mode.out_of_play_share` | Decisions whose mode is not `in_play` ÷ decisions with a non-abstained mode | mode readings | Abstentions excluded and counted |
| `mode.ui_share` | Decisions whose mode is `ui` ÷ the same denominator | mode readings | As `mode.out_of_play_share` |
| `mode.interruption_share` | Decisions whose mode is neither `in_play` nor `ui` (`prompt`, `menu`, `loading`, `dead`) ÷ the same denominator; with `mode.ui_share` it sums to `mode.out_of_play_share` | mode readings | As `mode.out_of_play_share` |
| `no_effect.longest` / `no_effect.count` | Longest unchanged run, including runs shorter than three, and number of runs of at least three | No denominator for longest. Completed decisions for count | No qualifying decisions: 0 |
| `loop.longest` / `loop.count` | Longest stretch covered by adjacent qualifying eight-decision windows and number of those stretches | No denominator for longest. Completed decisions for count | No qualifying windows: 0 |
| `mode.out_of_play_run` | Nearest-rank p50, p95 and maximum length of runs of legible decisions outside `in_play`, including setup. An illegible decision breaks the run | — | `no_runs` |
| `host.stall_notices` | Host `tail-notice` events containing `stall-detected` | — | — |
| `input.actions_per_call` | Key, text and click actions in input operations (`wait` actions excluded) ÷ input operations | input operations | — |
| `input.unseen_action_share` | 1 − input operations with a capture ÷ actions in input operations | input actions | — |
| `input.frame_unchanged_rate` | Input operations whose capture SHA-256 equals the previous capture's ÷ input operations with a capture | captured inputs | — |
| `custody.uncertain_receipts` | Partial or unknown receipts ÷ receipts; a run end or custody stop never counts here | receipts | No receipts: null (`no_receipts`) |
| `custody.stopped` | Boolean: whether the run has a `custody_stop` event | — | — |
| `tools.calls` | Calls per tool, with refusals and error results per tool | calls | — |
| `knowledge.reads` | Recorded `player_knowledge_read` and `player_knowledge_query` read events | — | No recorded host requests: `no_host_requests` |
| `knowledge.deliveries` | Recorded deliveries plus empty suppressions, with keyed rows for recorded outcomes | Delivery events | No recorded host requests: `no_host_requests` |
| `context.uncovered_cuts` | Applied cuts with positive recorded `uncovered_turns` | Applied cuts recording `uncovered_turns` | `no_host_requests`, `no_cuts` or `unrecorded_uncovered_turns` |
| `source.ancestor_reads` | `player-source-read/3` results whose recorded `origin.scope` is `ancestor-session` | `player_source` calls | `no_host_requests` or `no_source_reads` |
| `handoff.decisions_to_resume` | Decisions after a handoff until the first input operation with three or more actions and a changed capture | handoffs | — |
| `handoff.carry_ratio` | Successor's first context token estimate ÷ predecessor's last context token estimate | handoffs | — |
| `host.dollars_per_decision` | Configured-rate dollars ÷ completed input operations | completed decisions | Requests without usage: counted and excluded |
| `host.cache_write_share` | Cache-write dollars ÷ dollars | dollars | — |
| `host.large_rewrite_share` | Dollars of requests writing more than 30,000 cache tokens ÷ dollars | dollars | — |
| `host.large_rewrite_share_by_cause` | Same share and request count, keyed by `cut`, `eviction`, or `unknown` | dollars | — |
| `host.latency` | Nearest-rank p50 and p95 from the first logical request start to its successful response, or its first fetch to the successful attempt’s first chunk | logical requests | — |
| `host.retry_share` | Logical requests with a retry, abort or non-tool stop ÷ logical requests. The reason counts may overlap | logical requests | — |
| `needs.severe_share` | In-play decisions with any `critical` vital ÷ in-play decisions with vital readings | readings | Abstentions excluded and counted |
| `ladder.reached` | Highest rung reached and decisions to each rung | — | `human` rungs: not assessed |
| `reader.coverage` | Non-abstained readings ÷ frames, per reader | frames | — |
| `lineage.continuity` | Per admission boundary: same identity (or `unknown`) and game-time gap (negative means rewound) | boundaries | — |
| `lineage.elapsed` | Game time from admission 1's first in-play clock to the lineage's last accepted reading (a rewind lowers it), with total decisions, overall game seconds per decision (null when elapsed is not positive), long-activity hours and their share of elapsed time (null when elapsed is not positive, and above 1 when a reload undid long activities), and `episode_changes` (a restarted clock or another survivor inside an admission) | game seconds | No accepted reading: missing (`no_game_time`) |
| `lineage.day_check` | Alive one game day after the lineage's first in-play clock, with no severe need ([rules](#the-one-day-check)) | 1 | No clock: `no_game_time`; not crossed: `not_reached`; needs never legible after the crossing: `needs_not_legible`; death in the lag: `died_in_lag` |
| `lineage.knowledge_carry` | Compares the last live delivery and next opening version labels. The value contains `boundaries` and `matched`. | Boundaries with both versions recorded | `single_admission` or `no_delivered_knowledge` |
| `lineage.publication_carry` | Confirmed final export and frozen opening SHA-256 equality on recorded Resume links, with `boundaries` and `matched` | Verified comparisons | `single_admission` or `unverified_boundary` |

The unkeyed `host.large_rewrite_share` keeps the same numerator and denominator.
In the breakout, an applied cut linked by request ID takes precedence over an
image eviction. Otherwise, an increase in omitted image count from the previous
attempt for that actor indicates an eviction. The evaluator uses manifest counts
when both are recorded and image projection counts when both are available as a
fallback. The first attempt starts from zero omissions. Retries inherit the
attribution of their logical request. Attempts with neither positive signal—including
cold-start first requests, provider prompt-cache expiry rewrites, and legacy attempts
without the relevant trace evidence—are `unknown`.

The four `lineage.*` metrics are written only by `evaluate-lineage` and are the same in every
admission's store. An incremental pass keeps them; a fresh `--replace` pass drops them until
the lineage is stitched again.

### The one-day check

`lineage.day_check` starts its day at admission 1's first in-play clock. If admission 1
never reaches play, a later admission's first in-play clock is the zero.

- **Crossing.** The first step after the lineage's last reading below one game day from
  the start, so a rewind below the day undoes an earlier crossing.
- **Scored step.** The first in-play step from the crossing on whose needs the binding
  can read, in that admission or a later one. `scored_run` names its run and `lag_hours`
  its distance past the day.
- **Deaths.** They are compared in lineage order (admission, then step), so a death in an
  admission a reload later rewound still counts. A death at or before the crossing fails
  the check (`died_before`). A death after the crossing and up to the scored step leaves
  it unscored (`died_in_lag`).
- **Pass.** Otherwise `passed` is true when `severe_needs` reports none. A severe need
  that was read counts even when another need is unreadable.
- **Also reported.** `severe` and `episode_changes`. The long-horizon study treats an
  episode change as a continuity failure first.

### Comparison statistics and percentiles

**Comparison statistics** (across runs, never within the player):
- Kaplan–Meier survival with Greenwood intervals;
- restricted mean survival to a horizon inside the observed range;
- the log-rank test;
- bootstrap intervals.

Censored runs stay censored.

**Percentiles.** There is one definition, nearest rank (`metrics.nearest_rank`): the
`ceil(q·n)`-th smallest value, and the smallest value when that rank is 0. Every `p50` and
`p95` uses it: the `host.latency` metric, the viewer's tool latencies, and the distributions
of [both diagnostics](measurement-tools.md#diagnostics-owned-by-this-contract). A metric named a median (the pace and handoff rows) is the arithmetic
median, the mean of the middle pair for an even count. The viewer's explore cohort median,
IQR and bootstrap intervals are not percentiles of this kind: they use numpy's defaults.
`host-summary` and `control-summary` `p50` values use the lower middle value on an even count.

## Further record contents (`evaluation-record/2`)

| Table | Columns | Meaning |
| --- | --- | --- |
| `run_facts` | `key`, `value` | From `manifest.json` and frozen inputs: `labels` (`world` and `lineage`; `arm`, `start` and `scenario` are `null`, and a manifest with a non-null `experiment_overlay` is refused), `source_commit`, model id, effort, route, guide and assignment SHA-256 digests, and package policy (`lineage`, `authorization`, `storage`, `recovery`, `finish_up`) |
| `tool_calls` | `request_id`, `tool_call_id`, `actor`, `decision`, `tool`, `status` (`ok`, `error`, `refused`), `latency_ms`, `result_bytes`, `wall` | One row per tool call, from host `tool-start`, `tool-result` and `tool-refused` |
| `requests` | `request_id`, `actor`, `wall`, `attempt`, `input_tokens`, `cache_read`, `cache_write`, `output_tokens`, `dollars`, `retry_class`, `omitted_images`, `manifest` | One row per HTTP attempt. `manifest` is `exact` when a `context-manifest` event exists, else `absent`. |

`metrics` also has a `key` column for multi-valued metrics, such as per reader, per
percentile, per status or per handoff. The primary key is (`name`, `key`).

**Also in the record:**
- `source` also takes `derived`, for values computed from other records.
- `survival.game_hours` carries `censor_reason`:
  - `died`;
  - `budget`;
  - `player_stop`;
  - `operator_stop`;
  - `custody`;
  - `infrastructure`;
  - `owner_pause`.
- **Episodes.** When game time moves backward by more than one day, or the identity
  reading changes, the evaluator starts a new **episode**. It emits an `episode` event,
  and survival is measured within the last episode.
- **Run end.** An orderly stop or a player finish is a `run_end` event with its reason.
  Partial or unknown delivery and custody fences can produce `custody_stop`.
  The final operation contributes no `custody_stop` if its status is unknown
  due to native-channel EOF, every unknown receipt on it records the same
  reason, and it has no partial receipt. This exception requires verified normal
  native exit with code 0 and no signals, no operator Pause, and successful
  final host settlement without a cleanup failure, actor receipt error or
  interruption. The finish, settlement and recorded outcome agree for
  `task_complete`, `external_stop_complete` or `cannot_continue`. Unknown receipts
  still contribute to `custody.uncertain_receipts`. A clean `cannot_continue`
  retains that reason in `run_end` and uses the `player_stop` censor reason.

The final actor determines terminal settlement and finish classification. Recovered
failures remain visible in the actor traces and receipts and do not turn a verified
final native EOF into an earlier provider failure.

### Implementation rules

- **Archived runs.** The evaluator reads older records read-only for a session and exact
  manifest and record versions listed in the [historical archive index](../../data/evaluation/archive-sessions.json)
  (`archive-sessions/1`), under [S-MIGRATION](../standards/migration.md#s-migration-one-current-contract-coordinated-migration)
  (the former per-session owner-approval requirement for archive entries was retired on
  4 December 2026).
  The 12 [approved `campaign-run/10` sessions](../decisions/owner-decisions-archive.md#the-paid-runs-session-joins-the-archive-index)
  use `campaign-receipt/7`, `player-driver/7` and `campaign-watch-terminal/4`. Their host traces are `player-host/8` telemetry 8 and their actor
  inputs `player-host-inputs/3` with `delivered-knowledge/1`, the versions before a
  newer knowledge version could reach a running actor. The evaluator sets `labels.world` to null for manifests
  that predate the world label. The [two approved #889 sessions](../decisions/owner-decisions-archive.md#context-cut-go-and-archive-889)
  use `campaign-run/12` with `player-host/9` telemetry 9, the 11 [approved #896 seven-day sessions](../decisions/owner-decisions-archive.md#archive-index-adds-seven-day-896-sessions)
  use `campaign-run/12` with `player-host/11` telemetry 11, and the 5 [approved #963 and #998 sessions](../decisions/owner-decisions-archive.md#archive-index-adds-963-and-998-sessions)
  use `campaign-run/13` with `player-host/12` telemetry 12 (all using that same receipt, driver and terminal tuple).
  The six [approved #1060 and #1084 sessions](../decisions/owner-decisions-archive.md#archive-index-adds-1060-and-1084-sessions)
  use the exact `campaign-run/14`, `campaign-receipt/7`, `player-driver/7`,
  `player-host/13` (telemetry 13), `campaign-watch-terminal/4` tuple. Their
  frozen inputs are `player-host-inputs/5`, delivery is `delivered-knowledge/4`
  and read results are `player-knowledge/4`, with their original public graph and
  frame-clock semantics. Match the manifest session and verified digests before
  selecting an archive parser. The nine indexed `campaign-run/15` sessions keep
  `campaign-receipt/7`, `player-driver/7`, `player-host/14` (telemetry 14) and
  `campaign-watch-terminal/4`, with `player-host-inputs/6`, `delivered-knowledge/5`
  and `player-knowledge/5`. The four indexed `#1267` endurance sessions
  (`e0aadb65` and `0774dcaa`) keep `campaign-run/18`, `player-host/16` (telemetry 16),
  `player-host-inputs/8`, `delivered-knowledge/6` and `player-knowledge/5`. Their
  `campaign-watch-terminal/5` binds their `campaign-receipt/11`, whose `driver_ref` names
  the separate `player-driver/11` summary; the historical reader verifies that ending
  without writing to the sealed directory and reads it as a live ending is read. Their
  plans are `player-working-state/2`, which only `read_historical_plans` reads and
  validates (the run and actor openings, actor finals and commit records) against a
  frozen copy of the `/2` schema; the historical run reader also reads their
  `computer-session/2` stores and `player-journal/2` (`player-hint/1`) journals read-only
  through `harness/historical/`. The three indexed Attempt 4 (`aa0683c3`) endurance sessions
  keep `campaign-run/19`, `campaign-receipt/11`, `player-driver/11`, `campaign-watch-terminal/5`,
  `player-host/17` (telemetry 17), `player-host-inputs/8`, `delivered-knowledge/6`,
  `player-knowledge/5`, `player-journal/2` (`player-hint/1`, read read-only through
  `harness/historical/journal.py`), and `player-working-state/3` (read and validated only through
  `read_historical_plans` against a frozen copy of the `/3` schema). The three indexed
  post-continuity sessions (`691b9020`, `9264cf7f`, `c1fc460a`) carry `player-working-state/4`.
  `read_historical_plans` verifies their bound snapshots and commits against the frozen `/4` schema.
  Attempt 3 (`c1fc460a`) uses `player-host/19` and telemetry 19 with `campaign-run/19`,
  `campaign-receipt/11`, `player-driver/11`, `campaign-watch-terminal/5`,
  `player-host-inputs/8`, `delivered-knowledge/7` and `player-knowledge/5`.
  The six indexed `#1424` Stage 2 sessions (`authentic-campaign-{ref,div}-1424-r1-984932c4-s01`
  to `s03`) share those outer records and `player-host/19` (telemetry 19) but carry
  `player-working-state/5`; because the two `player-host/19` combinations differ only in the
  plan, both index entries also name `working_state`.
  Every `campaign-run/19` session is historical on `campaign-run/20`: its `computer-session/2`
  store pages through the shared snapshot reader behind `harness/historical/` and its Sleep and
  Operational Notes records (`sleep-consolidation/2`, `operational-notes/2`, `notes_tip`) are read
  only there, never by a live path.
  Mixed tuples are refused and absent fields remain
  unavailable. All historical archive decoding and reads of
  `data/evaluation/archive-sessions.json` are isolated behind the explicit read-only
  `harness/historical/` entry point (`tools/evaluate.py --historical`); live evaluation,
  trace projection, curation and viewer paths never import `harness.historical`
  or read `archive-sessions.json` (enforced by Import Linter contracts in
  `pyproject.toml` under [S-MIGRATION](../standards/migration.md)).
  The index also includes `spend-limit-run-555` under the
  [“Add it to the index” decision](../decisions/owner-decisions-archive.md#index-the-spend-limit-check). The
  indexed session `522-held-out/computer-sessions/lh4a1` evaluates from its sealed copy,
  which stays as it is ([“Record it as a limit” decision](../decisions/owner-decisions-archive.md#record-the-unreadable-archive-session-as-a-limit)):
  its write-ahead log is empty, so it opens with `immutable=1` (Inputs). It holds one
  observe and no input, so it has no decisions.
- **Metadata key.** `metadata.last_seq` names the last operation read.
- **Store replacement.** A `live` store is replaced by any later `final` pass. A `final`
  store needs an explicit replace and is never replaced or continued by a `live` pass.
  An incremental pass (`after_seq`) continues only a `live` record. Current final
  and live passes use the same incremental scoring fold. Final evaluation drains
  pending clock reconciliation before publishing the record. A live pass revises
  earlier step tokens and dollars when a late host event changes their accounting.
  The isolated archive reader owns historical interpretation and table rendering.
- **`tool_calls` table.** It also stores `operation_id`, linking a call to the step it produced.
- **Long-form metric keys:**
  - `reader.coverage` per reader;
  - `host.latency` with keys `response.p50`, `response.p95`, `first_chunk.p50` and `first_chunk.p95`;
  - `tools.calls` per tool, plus `player_source+zoom`;
  - `handoff.*` as one summary row plus one row per handoff.
- **Run-loss metrics.** `run.lost` covers `infrastructure` or `custody` loss.
  `run.infrastructure_loss` counts infrastructure loss only.
- **Censor reasons.** The first matching reason applies, in this order:
  1. `died`;
  2. `owner_pause` (the watch terminal record's `reason` is `operator_pause`, with
     `pause_reason` when recorded);
  3. `custody`;
  4. Unsuccessful host settlement (`settled.ok == false`): `budget` when the settlement
     reason is `spend-limit` or `spend-reserve-timeout`
     ([owner decision](../decisions/owner-decisions.md#spend-stop-censor-reason-budget-958)),
     otherwise `infrastructure` (such as provider errors or `cost-unreported`);
  5. `player_stop`;
  6. `operator_stop` (the ending request in `receipt.json` has
     `trigger: "operator"`; while live before `receipt.json` exists, an
     accepted control still displays as `budget`);
  7. `budget` (other accepted orderly stops or an uncontinued handoff).
- **Episodes.**
  - A new episode starts when game time moves back by more than one day, or identity
    changes, and the next reading confirms it.
  - Survival uses the last episode that has an in-play clock reading.
  - A death counts if it falls in or after that episode.
- **Derived events.** `no_effect`, `loop`, `ineffective_repeat`, `long_activity`, `episode` and
  `continuity` have source `derived`.
- **Spend allowance** (`run_facts.spend_allowance_usd`) is the manifest's declared
  dollar limit, `spend_limit_usd`. For an archived run that declares a reservation,
  the allowance is `declared_ceiling_usd` minus `prior_reserved_usd` as recorded in
  `run_facts`. Both reservation fields are null for a run that declares a limit.
  The spend rate uses the last ten minutes of requests.
- **Attempt purpose.** On current traces every request declares `purpose: player`. Archived traces
  with other purposes keep them as recorded and count them in total exposure and
  cost-per-player-decision numerators, with separate reported and unpriced charges. Only foreground work supplies
  player denominators, decision timelines, context chains, retry and latency samples
  and automatic delivery exposure. Explicit historical reads count as reads and supply
  no current recall or delivery credit. Admitted archives use their recorded units.
- **Dollars** in the record (`requests.dollars`, the cumulative dollars of a step and
  the cost metrics) are the configured-rate estimate of each response,
  `usage.cost.total`: the one figure every run, archived or not, carries. The cost the
  provider reported, which the host counts toward the limit, is not in the record; the
  run's receipt holds it.
- **Change baselines.** A change record may name `baseline` arms or run patterns to compare against.

## Human labels and change records

Human-authored evaluation data lives in git-tracked files under `data/evaluation/`. The
evaluator reads them, and nothing writes them at run time.

| File | Content |
| --- | --- |
| `taxonomy.json` | `{version, codes: [{code, name, definition, examples}]}` for failure modes |
| `labels.jsonl` | One label per line: `{id, session, seq_start, seq_end, target, code, verdict, note, author, date, taxonomy_version}`. `target` names an event or record ID, and `verdict` is `confirm`, `reject` or `unsure`. |
| `changes.json` | `[{id, name, arms, commits, hypothesis, target_failure, target_metric: {name, direction, min_effect}, uptake_metric, guards, verdict, notes}]`, where `verdict` is `moved`, `wrong_way`, `no_effect_detected` or `untested` |

Labels enter records as `human` events. A label never changes a derived value; it sits
beside it.
