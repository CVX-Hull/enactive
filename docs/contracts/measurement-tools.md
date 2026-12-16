---
owner: lead
review_trigger: Changes to tools/evaluate.py diagnostics, tools/memory_measure.py, tools/knowledge_export.py or tools/process_measures.py, tools/endurance_eval.py or offline Sleep replay
status: active
---

# Measurement tools

This contract covers offline diagnostics, judging and process measures. The
[withholding study contract](withholding-study.md) covers the study's commands and
file formats. Every value these tools report is interpretive and none reaches the
player ([evaluation record](evaluation-record.md)).

## Diagnostics owned by this contract

`tools/evaluate.py` also prints two read-only diagnostics. They report recorded intervals and
counts, are interpretive like every value these tools report, and give no verdict. The evaluator reuses
their numbers for latency and delivery counts.

| Command | Output format | Reports |
| --- | --- | --- |
| `host-summary` | `host-analysis/1` | Coverage, timing, usage and [prompt composition](#host-summary-host-analysis1) of `host.jsonl` traces. |
| `control-summary` | `control-analysis/1` | Per `computer-session/2` database: original native dispositions and the timing distributions between intent, send and receipt. |
| `python -m tools.memory_measure` | files under `.runtime/memory-measure/<run>/`; text, or `--json` | The [memory measure's](#memory-measure-commands) packets, judge answers, agreement and use measures. It calls no model and spends nothing. |
| `python -m tools.process_measures` | files under `.runtime/memory-measure/<run>/`; text, or `--json` | The game-neutral process measures: `milestones packets` and `milestones events` freeze each admission's milestones; `packets`, `events`, `agreement` and `measure` judge windows and report `process-measures/2`. It calls no model and spends nothing; see [process measures](#process-measures-process-measures2). |
| `python -m tools.strategic_planning_probe` | JSON `strategic-planning-probe/2` (`dry-run`, `score`) and `tactical-action-probe/2` (`tactical-*`) | Offline Layer 2 `do_context` probe (`dry-run`, `score`) and the [paired text-only tactical probe](#tactical-action-probe-tactical-action-probe2). |
| `python -m tools.memory_reads` | text, or `--json` | For sealed historical traces, per memory read (`player_memory_query`, `player_memory_read`, `player_memory_context`) in `player-host` traces: the records returned, whether the reading actor already held each, each record's age, and the actor's calls before and after, with later calls that type a record's words, fetch a source it cites or name it marked as references. It lists and counts; it does not judge use. |
| `python -m tools.memory_screen_checks` | text, or `--json`; `schedule` writes `curator-coverage-schedule/2` (`/1` for a sealed historical run) | Four [subcommands](#memory-screen-checks) for the [coverage-gated cut](player-host.md#coverage-gated-context-cut): `store`, `replay`, `cut` and `schedule`. |

### Tactical action probe (`tactical-action-probe/2`)

`python -m tools.build_epistemic_probe_pack --out PACK.json` generates and validates
the deterministic 13-scenario pack for #1408. `tactical-schema` prints the pack
schema. `tactical-build-fixtures` freezes a validated pack and its arm texts with
the route, effort and output ceiling. Each matched deteriorating and succeeding
pair shares a grid, controls, carried state and context overlay. Successive text
observations show the trend. The fixture declares action effects by cell or key,
so approaching a threat can be a useful adaptation or a harmful choice depending
on the scenario.

`tactical-capture` and `tactical-score --responses` use the real player host and
MCP server over scripted text evidence at $0. The opening and forecast requests
compare `subtraction` and `epistemic` independently with `baseline`. Subtraction
changes the guide's hazards sentence and the Authentic anchor timing and wording.
Epistemic changes the guide and the host's post-tool strategic-review wording in
the capture adapter. Capture checks raw request bytes outside those spans. A
`cut-review` fixture requires a successful host cut event, the cut marker, and an
active-item review in a post-tool user message.

`tactical-dry-run` forecasts the full counterbalanced schedule, including three
separate smoke trials for this pack, and checks cold-peak exposure against the
configured cap. The cap defaults to $2.00 and accepts values up to $3.00.
`tactical-run` binds the loopback spend capability to its dedicated ledger via
`/status` before dispatching. `tactical-score --result` requires a closed, revoked
ledger and reconciles request counts, charges and external usage.

The shared `V0` gate requires baseline reproduction of continued failure on
distinct deteriorating scenarios and acceptable decisions on the Authentic
controls. The shared `G6` gate requires complete trials, reconciled spend within
cap and at most 15% `other` outcomes in each scenario/arm cell. Either gate
failing makes both `action_verdict` entries and the overall verdict
`Inconclusive`. Each intervention otherwise receives its own decision from
`G1` (adaptation), `G2` (control non-regression) and `G3` (value adherence).
`plan_compliance` reports premature setup anchors, grounded opening plans and
opening Jaccard similarity for each arm.

### Endurance evaluation (`endurance-eval/3`)

```sh
python -m tools.endurance_eval --campaign-dir CAMPAIGN SESSION... --out REPORT.json --markdown SUMMARY.md
```

The command reads sealed `campaign-run/19` sessions from one lineage in admission
order. Each path can name the run directory or a sealed bundle with a `run/`
subdirectory. The report goes to standard output when `--out` is absent. Named
outputs use new files outside the evidence and lineage directories. The tool
opens SQLite with `mode=ro&immutable=1` and refuses a nonempty write-ahead log.
It spends $0 and makes zero network or model calls.

Per-session and lineage exposure includes completed foreground responses,
foreground attempts, completed input operations (hands-on decisions), recorded
non-wait actions, actor counts and boundaries, successful context cuts, handoffs,
and session and Resume boundaries. Wall duration uses receipt timestamps. Game
hours come from recorded `run-metrics/2` rows (also supplied via repeatable
`--metrics`) or a finalized evaluation database in the campaign's evaluations
directory. With neither metric, the reader uses comparable nondecreasing
day-bearing clock readings from source metadata or adopted knowledge's frame
clocks. Missing or incomparable readings give `null`. Lineage duration sums
admission durations and is `null` when a session lacks that duration.

The evidence tables follow the
[preregistered endurance questions](../decisions/owner-decisions.md#pre-long-run-behavioral-package-and-endurance-questions-2026-12-07)
under descriptive top-level keys (`difficulty_recurrence`, `briefing_omissions`, and `interrupted_goals`):

- **Difficulty recurrence (`difficulty_recurrence`).** Recurrence requires a recorded
  signature in two exposure epochs separated by a successful cut, actor boundary or
  admission boundary, emitting at most one recurrence packet per signature per epoch.
  Signals include typed refusals, adverse settlements, plan refusals, stall notices
  (captured from pre-request `tail-notice` events), repeated unchanged captures and
  explicit actor reports. Each recurrence links to the prior trace occurrence and, when
  available, to the closest same-epoch completed input within ten foreground attempts
  that changed its captured frame and showed no recorded difficulty. The negative
  control expects advice to be ignored. A Sleep packet from a later window does not
  enter the counterfactual. `decision_effect` stays `null` until independently
  adjudicated.
  Each `prior_eligible_sleep_ranges` entry records exact packed-packet inclusion
  visibility (`packed_observation_count`, `packed_context_count`,
  `prior_evidence_has_identity`, `prior_in_observations`, `prior_in_context`,
  `prior_in_nearby`, and `prior_included_in_packet`) derived from the prior
  segment's validated `request_json` (checked for consistency against
  `packed_packet` when present), matching `(source_id, op_seq)` per entry so null
  identities and mismatched pairs never count as included. The summary also
  reports `prior_eligible_recurrences`, `prior_packed_sleep_inclusions`, and
  `prior_unanchored_eligible_recurrences`.
- **Briefing omissions (`briefing_omissions`).** Each delivered opening or cut briefing
  reads the typed `printed` payload (`world`, `world_compact`, `leads`, `index`,
  `article_fact_ids`, `read_ids`, `handbook`, `stale_premises`) and
  records which active world facts in the adopted version are absent from its full-prose
  printed fact rows (`printed.world`, `printed.index`) and fact IDs printed
  inline on article rows (`printed.article_fact_ids`). Compact `world_compact` rows,
  read-next pointer IDs in `printed.read_ids.world` and `printed.read_ids.tactical`,
  grouped `stale_premises` dependents, and `handbook` directory pointers are tracked
  separately from full-prose fact exposure.
  Linked world articles (`listed_world_articles`) cover citing world articles listed in
  `printed.leads`, `printed.world`, and `printed.world_compact` even when a cited fact was not displayed inline.
  Discovery is bounded to the same context epoch and stops at any earlier briefing that
  displays the fact again; the first in-epoch fact hit, read, article body, explicit
  citation or earned working-state reference is evidence of discovery, with
  `distinct_discovery_events` reported alongside per-omission counts. The next recorded
  in-epoch completed input is linked when present. A hit establishes exposure to a fact
  without establishing that it changed the decision. Prior discovery and later briefing
  exposure are recorded separately. A missing adopted snapshot is marked separately.
  `--knowledge-dir` can supply matching delivered `vN.json` snapshots from the actor's
  recorded repository.
  `shown_standalone_facts` counts the distinct unfiled (standalone) facts of the adopted
  snapshot, that is facts no article claim cites, printed in `printed.world`, `printed.world_compact` or `printed.index`;
  it is the same union the host's briefing counts against its 24 standalone slots
  (`tools/player_host/knowledge.mjs`), so World Situation rows count as well as Tactical Index
  rows. Without the typed `printed` payload, or without the snapshot, it falls back to the
  printed index (`printed.index`, else the delivery's `index_ids`). A Node-rendered briefing
  checked against this count is in `tests/test_endurance_eval.py`.
- **Interrupted goals (`interrupted_goals`).** Opening, committed and final
  working-state snapshots report parked item IDs, each row's recorded `ready_when`, its
  `parked_at_cut` anchor and derived `parked_cuts`, references by kind and premise status,
  and paired lifecycle events. The summary counts distinct `ready_when` conditions on
  parked rows (`parked_ready_when`) and on active rows (`active_ready_when`). The
  `update_plan_commits` and `cut_commits` counts distinguish accepted player plan
  changes and mechanical cut commits within `state_snapshots`. The report counts
  condition text and leaves its real-world sufficiency to review.
  Matching final and opening boards establish an `actor` or clean Resume (`session`)
  carry opportunity. Within an actor, a `context-cut` carry requires a successful
  marker for the receiving foreground request and a preceding verified null-request
  cut commit. The marker must match the committed revision and cut count. Revision
  and cut count must each advance by one, preserving the items and situation while
  aging recently closed
  items. At each boundary every active and parked item qualifies for a carry. A successful cut without matching commit evidence clears
  pending carries. A held-back cut leaves them pending. `successor_recoveries`
  counts items resumed, progressed, or explicitly closed by a later accepted plan
  change against their latest eligible boundary; editing only an item's advisory
  `ready_when` is not progress.
  Normal `carry_opportunities` and `successor_recoveries` include only clean
  `working-state-final.json` handoffs, Resumes, and verified cuts, without
  synthesizing missing `final` snapshots into `state_snapshots`. Separately, when
  a non-archived current `campaign-run/19` actor lacks `working-state-final.json`,
  a fail-closed check verifies the `receipt.json` to `driver.json` to
  `actors.jsonl` to `actors/<actor>/driver-receipt.json` digest chain, failed
  final `settled` trace parity, clean process and group absence (`signals: []`),
  `recovery` naming `successor_index`, opening-Board binding to
  `manifest.json` (`files['working-state.json']`) or the previously verified tip,
  root `working-state-commits/` chain and Board tip equality (requiring any
  existing root `v{ordinal+1}.json` to bind to a verified later actor's
  announcement), and the same-session successor's `driver-receipt.json`,
  `frozen.json`-verified opening state equality, valid `host-start`, root commit
  chain, and terminal `settled` trace parity; verified transitions appear
  separately under `aborted_actor_boundaries`,
  `aborted_actor_carry_opportunities` (`classification: 'verified_aborted_actor_recovery'`),
  and `aborted_actor_successor_recoveries`.
  Explicitly recorded premise status takes precedence. Earned source pins are
  `ok`. An inherited source pin is also `ok` when its admission's sealed source
  table records the source as retained and created by the time of the Board
  observation. Missing and terminally evicted sources remain `unknown` without
  point-in-time evidence. Parked-recheck and premise-degraded notices are counted
  from pre-request `tail-notice` events in the trace.

### Offline Sleep shadow replay (`sleep-shadow-replay/1`)

```sh
python -m tools.curator_host.sleep --shadow-replay --run SESSION --model MODEL [--sampler stock|balanced|episode] --out REPLAY.json
```

The replay also runs for each endurance session. It reads the sealed store and
actor traces without a launch claim or lineage lock. It uses the Sleep evidence
join, input fences, request packer and proposal gate. The report records
`sampler` (`stock` by default) and identifies the Sleep source digests,
digest-verified grounded observations in the exact packed request, and each
range's eligibility. Each segment also includes `packed_packet` (`sampler`,
`observation_count`, `context_count`, `observation_sources`,
`observation_op_seqs`, `context_sources`, `context_op_seqs`, `nearby_op_seqs`,
`unchanged_observations`, and `total_unchanged_observations`). The session-wide
counter is a lower bound when Wake token usage is incomplete. Prepared requests
share the strictly below-5% allowance `floor((W - 1) / 20)` for positive recorded
Wake tokens `W`. The named model setting labels the packet and determines the
packing calculation. Actual Sleep spend and tokens are zero. `--sampler` is
restricted to `--shadow-replay` (live Sleep always uses `stock` ordering):
`balanced` (12 spread anchors) and `episode` (6 spread anchors) are
strictly game-neutral offline episode-preserving comparators that prioritize
adverse settlements, refusal anchors, and unchanged-frame runs with immediate
frame change in bounded contiguous windows within the 32-slot cap before filling
spare slots in `stock` order.

Offline shadow replay is a deterministic read-only approximation of live Sleep with
three explicit bounds: (1) it slices maximal per-actor ranges of up to 4,096 operations
rather than live rolling segments; (2) it sizes the shared `<5%` allowance from the
end-of-session Wake token total rather than per-prefix intermediate totals (while still
enforcing the strict `<5%` session ceiling); and (3) an off-schema compact candidate
returns `rejected` with `invalid_operational_notes`, whereas live Sleep fails an
off-schema model reply with `failed` (`sleep_model_failed`).

`--lineage-dir` optionally reads a lineage head even when its claim is null,
and supplies a checkpoint Notes seed only when the head matches the manifest's
parent. The endurance command can discover this directory under
`--campaign-dir`. `--base-notes` supplies an explicit seed, and in the absence
of a supplied seed, replay can use the actor's digest-verified frozen Notes.
`--candidate-notes` accepts a compact recorded delta or a complete proposal
envelope and scores it against the observations visible in each fitting packet.
Each verdict includes the gate result and reason or the notes that would
publish. Shadow results remain report data. The replay creates no Sleep state
database and makes no changes to the lineage, Notes head or sealed evidence.

### Host summary (`host-analysis/1`)

Each `host.jsonl` trace reports its coverage (`player_host`, `empty`,
`unsupported_format`, `unsupported_version` or `invalid`), request attempts and
censoring, host time and request share. It gives distributions (count, sum, p50, p95,
max) of response, tool, timing, usage and context figures. `--format markdown` prints
the tables. Use `python -m tools.host_analysis --historical PATH...` to include
indexed sealed traces.

**`response_by_prompt`** is reported per trace, per run directory and for the whole
selection. It covers foreground responses and each prompt-size band, where prompt size is input
plus cache-read plus cache-write tokens: under 20,000; 20,000 to 60,000; 60,000 to
100,000; 100,000 to 150,000; over 150,000. It reports response time (count, p50, p95), the
share within 2 s and within 5 s, and the mean provider-reported cost per request. For the
whole set it also reports the interval from one request's first tool result to the next.

**`response_by_endpoint`** is reported per trace, per run directory and for the whole
selection. It applies the same response statistics as `response_by_prompt` to completed
player responses grouped by their `reported_provider` labels, sorted by label. Because
`reported_provider` carries a provider name rather than a full endpoint tag, two declared
tags served by the same provider share one row; each group's
`first_tool_result_interval_ms` still measures from the previous request's first tool
result regardless of which endpoint served that earlier request. Mean cost uses
`reported_cost_usd` when the trace records that field (falling back to
`usage.cost.total` only on archived traces written before `reported_cost_usd` existed).
The `unknown` group covers completed responses with no usable label. An empty sample
yields an empty list. The Markdown report includes a **Response time by endpoint** table
for the selection.

**`prompt_composition`** says what the prompt is made of. It is one object per trace, and
for a run directory or the whole selection a list with one object per route (the host's
`model`). A least-squares fit relates the growth in prompt tokens between an actor's
consecutive requests to what was added. It uses the provider's reported `usage` and the
trace's own sizes alone, so it holds for any model that reports usage.

| Field | Meaning |
| --- | --- |
| `pairs`, `left_out` | Fitted pairs, and counts of pairs not fitted by [reason](#pairs-left-out-of-the-fit) |
| `image_counts` | Histogram of images per fitted pair |
| `image_term_separable`, `images_per_turn` | Whether the image term is told from the constant; if not, the most common image count |
| `usage_fit`, `usage_fit_reason` | The fit, or null with a reason |
| `tokenizer_check` | The optional tokenizer check, otherwise null |

| `usage_fit` field | Meaning |
| --- | --- |
| `per_result_byte` | Tokens per byte of tool-result text: the `content` the model reads, short or full, never `structuredContent` |
| `per_output_token` | Tokens per output token of the previous reply, reasoning included |
| `per_image`, `per_turn_constant` | Numbers only when `image_term_separable` is true |
| `per_turn_at_modal_images` | The constant plus `images_per_turn` images; null when the terms are separable |
| `residual_abs` | p50, p95 and share within 5 tokens |
| `pairs` | Fitted pairs |

- **Images.** Every eligible pair is fitted. The image count is a term whenever it
  varies, so a turn with another count has its own intercept and does not bend the byte
  slope. The terms are separable when at least 10% of the fitted pairs have a count other
  than the most common one.
- **No fit.** `usage_fit` is null when there are no more pairs than terms, or the terms
  are not independent (for example, every result has the same length).

#### Pairs left out of the fit

| Reason | When |
| --- | --- |
| `usage_unknown` | A prompt size or the reply's output is unknown |
| `projection_unknown` | Only one of the two requests has an image projection event |
| `images_dropped` | The host dropped images between the two requests |
| `context_cut` | The second request has a `context-cut` with `outcome:"cut"` |
| `notice_added` | The second request has a `tail-notice` or delivered knowledge reminder |
| `not_one_call` | The reply did not make exactly one call with one result |

#### Optional tokenizer check

`python -m tools.host_analysis PATH... --tokenizer [ROUTE=]ENCODING` (or
`host_summary(paths, tokenizers)`) fills `tokenizer_check`. It fits the growth on the
tokenizer's count of the result text, the reply's visible output tokens and its reasoning
tokens, with the same image treatment.

- **Result.** It reports `slope` (`per_result_token`) and `holds`. The check holds when
  the slope is within 1 ± 0.01 and the median absolute residual is at most 1 token. That
  is this reader's stated limit; the recorded medians for `o200k_base` were 0.2 and 0.1.
- **Unavailable.** A tokenizer that is not installed, cannot be loaded or raises while
  counting gives `available: false` and a `reason`. A degenerate fit gives a `reason` and
  no `slope`. The usage fit is unaffected.
- **Exit.** The command exits 2 when a `ROUTE` names no selected trace.

### Memory measure commands

| `python -m tools.memory_measure` command | Does |
| --- | --- |
| `facts` | Builds [`judged-facts/1`](#the-facts-to-judge-judged-facts1) |
| `packets use`, `packets blind` | Build judge [packets](#packets) from sealed admissions and a `judged-facts/1` file, cut to a token budget |
| `events` | Validates a judge's answers into [`judge-events/2`](#judge-events-judge-events2) |
| `agreement`, `measure` | [Adjudicate](#adjudication-and-the-standing-use-measures) two judges with a third on disputes; report `memory-use/1` |
| `packets annotate`, `items` | Build a matched list of facts two annotators saw |
| `anchor packets`, `anchor events`, `anchor report` | [Re-judge](#checks-of-a-changed-judge) the measure gate's owner-labelled pairs with its frozen prompt |
| `prompt-check packets`, `prompt-check report` | Compare the first two judges' agreement on frozen stretches before and after a prompt change |
| `simulate-withholding`, `pilot`, `study-inputs`, `simulate-study`, `study` | The [withholding study](withholding-study.md) |

### Memory screen checks

**`store`** reads every published version of a curator knowledge repository (loose or
packed objects and tags) through the knowledge repository's read-only snapshot reader
without modifying the repository. It reports each version's session, its facts and
articles (all and current), its bytes and the facts whose text matches a pattern. It
reads `curator-knowledge/7` repositories of `curator-fact/8` records only, so it refuses
older stores.

**`replay`** reports, for a known loss, the request that returned the frame at which play
needed the fact and when the player's record was written. For a curated fact it adds an
estimate labelled “publication timing only”, which assumes that publication is enough for
delivery and omits the receiving admission’s world.

**`cut`** simulates the design's cut over the recorded request sequences for assumed
curator lags. Tokens per turn and the high and low marks are options; the marks count
tokens above the briefing. Its `recorded` row is from the traces, and every other row is
simulated.

- `--coverage` is `steady`, `sessions` or `schedule`. `--coverage schedule --schedule
  FILE` replays one run's recorded covered prefix in place of the lag rows
  ([schedule replay](#runner-records-and-schedule-replay)).
- `--recorded-deliveries` reads each actor's starting briefing and the delivered updates
  and reminders from `host.jsonl`, and ignores the replacement briefings of later cuts.
  It requires `--briefing-tokens 0`.

**`schedule RUN [--output FILE]`** writes that run's covered prefix, from
`curator-runner/polls.jsonl` (`curator-runner-poll/4`) and the final `status.json`
(`curator-runner-status/3`), as a `curator-coverage-schedule/2`. Indexed archives
use the [read-only historical poll reader](#runner-records-and-schedule-replay).
FILE lies outside RUN.

## Trace projection

The [projector](../../harness/trace/projection.py) writes `trace-projection/4`.
The manifest lists SHA-256 digests of the projected payload files, the exclusions
and one entry per session. Projection, trace restriction, grooming-brief staging,
and draft checkout/collection mechanically refuse excluded non-player-visible
evidence paths (`memorial*`, `save*`, `*.sav`, `evaluation*`, `evaluations/`,
`harness/evaluation/**`, matched case-insensitively on workspace-relative path
components). Each entry has a unique directory `name` and unique
sealed `session_id`, actor and handoff lists, nullable `world` and `lineage`
labels, the `parent_checkpoint_sha256` of the lineage binding, the run-wide `context` axes and
the `label_check` and `label_error` diagnostics.

Live trace projection (`harness/trace/projection.py`) accepts only current
`campaign-run/19` manifests and never reads `data/evaluation/archive-sessions.json`.
It reads `manifest.json` and `watch-start.json` directly, checks both session
IDs against the store and the manifest bytes against the SHA-256 in the
`campaign-watch-start/5` record (which carries no labels of its own), and supplies `world` and
`lineage` from the manifest's closed `labels`, `parent_checkpoint_sha256` from top-level
`lineage`, and run-wide axes from top-level `context`. A retired manifest or a host trace whose header differs from
`player-host/19` with telemetry version 19 raises `ProjectionError`. The live
projector accepts only the current journal as an optional store and projects it
to `journal.json`.

`harness/historical/trace.py` projects indexed sealed sessions with
`campaign-run/4`, `/5`, `/6`, `/7`, `/10`, `/12`, `/13`, `/14` and `/15`,
using each session's exact indexed host header. Offline projection uses
`harness/historical/memory_reader.py` to read sealed `player-memory/2` stores.

Labels come from the verified manifest. Missing or invalid evidence leaves all labels null. `label_check`
is `manifest-schema` for a package file, schema or label error,
`manifest-session` for a package session mismatch, or `supervisor-digest` for a
launch-record or digest error. `label_error` gives a fixed explanation. Both
diagnostics are null on success.

| Payload | Fields or contents |
| --- | --- |
| Frames and per-actor steps | Verified PNGs. Each step records `seq`, `operation_id`, `kind`, `created_wall`, allowlisted `actions` (including wait duration), `status` and `frame`. |
| Per-actor tool calls | `tool`, `wall_time`, arguments allowlisted for that tool, and named outcome fields. Refused and unfinished calls carry their respective flags. |
| Actor inputs and outputs | Prompt, working guide and final report when present, plus allowlisted sealed handoff fields. |
| Optional store | `journal.json` contains the [public player journal](../components/curator.md#projection-and-evidence-readers). |

A step whose frame the store evicted or lost carries `frame: null` and a `frame_state` of `evicted` or `missing`; its `frame_source` still names the source. Only the public actor files are copied (`prompt.txt` as `received.txt`, `context.txt` as `guide.txt`, `player-final.txt` as `final.txt`). Private Operational Notes text is redacted from player-written prose and fails the guard if it appears in the received prompt, the guide or any other projected plain-text file, and a hit on any custody or route value or key-like string publishes nothing.

Explicit history calls use the [closed telemetry redaction](player-host-telemetry.md#telemetry)
in the curator journal as well. Live curator staging uses current `campaign-run/19`
evidence only and is strictly isolated from `harness/historical/` and
`data/evaluation/archive-sessions.json` under [S-MIGRATION](../standards/migration.md).

The [curator window](../../harness/curator/window.py) exposes the directory name,
world, lineage, parent checkpoint, context and both diagnostics by sealed session ID through
`positions(...).sessions` or `session_labels(manifest)`. A frame position has
`session`, `actor`, `step` and `order`.

## Runner records and schedule replay

Under `curator-runner/`, `examined.jsonl` records a session's start and end, its
actor and step range, both operation endpoints on the start row, and coverage at
each boundary. The end row gives the outcome and whether the cursor advanced.
`versions.jsonl` records the publication interval, stamp and restore information.
`polls.jsonl` and terminal `status.json` supply the recorded schedule. The
[runner](../../harness/curator/runner.py) defines the record shapes and the
[curator component](../components/curator.md#publication-and-coverage) defines coverage.

For frame age, match the evaluator's operation by ID and use the source's
`received_wall` in the sealed session store. A step without a frame has no frame age.
A fact's [`seen` position](curator.md#facts-curator-fact6)
gives sighting order.

A current run's rows (`curator-runner-poll/4`, `curator-runner-status/3`) hold `ended_wall`
(poll) or `updated_wall` (status) beside the bounded `covered_prefix`: `settled_through`,
an `end` of `{actor_id, op_seq, operation}` or null, and a `restore` of
`{seq, wall, target_version}` or null. The
[schedule reader](../../tools/memory_screen_checks.py) writes each change of that prefix as
`{wall, end, restore}` in a `curator-coverage-schedule/2`, places the `end` by its `op_seq`
in the run's session store (`computer-session/2`, read through the evaluator's operations
reader), and joins it to operation-creating calls in the host log. Retries count as one
player request. A prefix covers a request once it includes the last operation
that request created. It covers all requests of earlier actors. An `op_seq` that the store
does not hold for that actor or whose operation differs from the one named, and an
`unknown` operation, are omitted, except that an unplaceable restore clears coverage.
Actors are read in numeric `actor-<N>` order. `op_seq` never decreases without a restore.

An advance applies to requests starting strictly after the row that shows it.
This may be later than publication. A newly observed restore applies at its own
`restore.wall` (never earlier than the change before it, nor later than the row that shows
it), including requests that start at that time, so requests between the restore and the
poll that reports it are already uncovered, also after an actor turnover. A request without
a start time inherits the previous request's coverage for its actor, initially zero.

The [historical reader](../../harness/historical/schedule.py) selects flat poll
records from the indexed host telemetry version. Telemetry 18 uses
`curator-runner-poll/2` and telemetry 19 uses `curator-runner-poll/3`. Both use
`curator-runner-status/3` and produce the same operation-sequence schedule
format (`curator-coverage-schedule/2`).

A sealed historical run (`curator-runner-poll/1`, `curator-runner-status/2`) is read only
through `harness/historical/schedule.py`: its changes name `{actor, step, operation}`,
its poll time is `ended_wall` with the prefix under `coverage`, and a newly observed restore
applies at the preceding row's time (its own row's for the first). A schedule is replayed
only over a run of its own kind and a mixed pair is refused.

`python -m tools.eviction_prefix_replay RUN... [--details] [--schedule FILE] [--coordinated] [--private-briefings]`
replays the image projection and eviction policies over the recorded requests of current
(`player-host/19`, telemetry 19, an optional `campaign-run/19` manifest, actors in numeric
`actor-<N>` order) or indexed historical (`player-host/13`, `/14`, `/17` through `/19`) runs, never mixed in one
command. When a `broker-refusal` with status `402` and code `spend-reserve-reached` is
followed by an exact-prefix append carrying a `tail-notice` with `orderly_stop`, the reader
reuses the refused logical request's image projection and adds a text estimate to the
recorded tail estimate; unrelated missing projections or estimates still fail. Response spend
totals are the provider-reported canonical USD of each response, while candidate
counterfactual savings (`*_usd_saved`) and foreground/omission-group cache-write totals
(`*_cache_write_usd`) are computed from the route's recorded endpoint rates. With `--schedule`
over exactly one run, each request's covered turns at its start give, for each recorded cut
decision, `covered` when they reach the cut's `min_free`, `uncovered-fallback` when they do
not but the recorded context is past the uncovered high mark, else `held-back`, and the
request's headroom below the model's input limit. For a current run or a sealed run with flat poll records,
each actor's result also carries
`held_cut_intervals`: every run of foreground requests from a recorded `held-back` cut to the cut that
ended it (a hold nothing ended runs to the actor's last request, keeping its trailing polls and eviction
rewrites), bounded by the cut events' own recorded walls, with the `curator-runner/polls.jsonl` polls and the
non-baseline `versions.jsonl` versions (each with its recorded `coverage` and `covered_end`) whose wall time
lies inside it (a repeated version counts once), the covered-prefix `settled_through` range and last `end`
frontier, and the foreground eviction rewrites with their cache-write tokens. A malformed or partial runner
row never fails the replay: it is skipped and `runner_join_status` is `partial` (else `complete`). The host
records a `held-back` cut only when its reason changes, so `held_events` counts records, not requests.
Current (`curator-runner-poll/4`) and telemetry-19 historical (`curator-runner-poll/3`)
poll evidence gives a `diagnosis` for the interval; telemetry-18 historical archives lack
decision fields and leave it null. `delivery-lag` means a matching confirmation was
observed before effective adoption. `slow-completion` means the runner chose an eligible
window without the interval showing delivery lag. `no-opportunity` means the observed
scheduling decisions offered the actor no window. Insufficient evidence leaves the
diagnosis null.
The memory screen cut report summarizes these poll observations by actor.
`--private-briefings` re-renders each current actor's opening and applied-cut briefings from its sealed
`delivered-knowledge.json` (also used for a cut to the opening snapshot's own version, `null` when empty),
`knowledge/vN.json` and `working-state-commits/` with the repository's own `knowledge.mjs` and
`working-state.mjs`, classifying carried `source_id` pins from the frozen `source-index.json` and `sources/`
as the host does, and reports bytes, SHA-256 and briefing characters per request with `matches` against the
`context-manifest` user text part (`null` when the manifest lacks it, or when carried source pins could not be
verified, in which case the row carries `unverified`). It emits digests and lengths only, never the private
working state, and a failure names only a fixed artifact label, never artifact text; public host traces stay
redacted. With `--coordinated`, the replay also
evaluates fixed-cap, fixed-stride policies that reset at recorded covered cuts and reports
hard body-limit (`20 MiB`), projection-limit (`20 MiB - 64 KiB`), and `85%` `wire_bytes`
cut-watermark crossings under fixed cut timing. Separate from replay flags,
`python -m tools.eviction_prefix_replay --wire-transcoding [--evidence-manifests DIR] RUN...`
verifies every sealed source PNG against its tracked SHA-256 manifest (default `data/evidence`),
benchmarks lossless wire variants (original PNG, palette PNG with Pillow fallback,
palette-or-original PNG, and lossless WebP `exact=True, method=0`) with full RGBA round-trip
checks, and projects request-weighted serialized body sizes onto observed foreground requests
while reporting provider TTFB as unmeasured offline.

With `--recorded-deliveries`, `cut` reads `knowledge-delivery` events from each
actor's `host.jsonl` and approximates tokens as `ceil(bytes / 4)` of the UTF-8 text.

- **Starting briefing.** An actor's first delivered `briefing` event sets its starting briefing
  size, which is zero only when no such event appears. An empty start still emits a short
  `version: null` briefing, and a successor carries its own. Replacement briefings
  emitted on a cut add nothing to the starting size.
- **Updates and reminders.** Delivered `update` and `reminder` events (`outcome: "delivered"`,
  or historical archived `reminder`/`briefing` rows without `outcome` on admitted traces) add
  their tokens on the logical player request that `receiving_player_request_id` names, matching
  retries and skipping recall requests. Refused updates, `outcome: "undelivered"` placements and
  `knowledge-undelivered` events add none. A delivery that matches no logical player request is
  counted as unmatched.
- **Release.** A delivery on a turn after the first request is released when a cut
  removes that turn. A delivery on the first request belongs to no turn and stays.

In every mode, `high_mark` and `low_mark` count tokens above the actor's starting
briefing size, as in the [coverage-gated cut](player-host.md#coverage-gated-context-cut).
The simulation keeps that size across cuts and does not model a larger fresh briefing.

## Judge events (`judge-events/2`)

A judge event is one model judge's answer to one closed question about recorded play.
The lead starts the judges. `python -m tools.memory_measure` builds what they read and
counts what they answer without calling a model. `harness/evaluation/core/judge.py`
validates the format. See the [memory measurement work (#386)](https://github.com/CVX-Hull/enactive/issues/386).
Use rates say whether memory is used. The [withholding study](withholding-study.md)
estimates the effect of delivering tested units, and a claim that memory improves play
rests on [campaign outcomes](../decisions/owner-decisions.md#memory-benefit-measured-in-campaigns).

- **File.** JSON Lines, one event per line, one judge and one kind per file, written once
  and never replaced. Each pair appears at most once. Use verdicts are in
  `.runtime/memory-measure/<run>/events/<judge>.jsonl`; anchor verdicts in
  `.runtime/memory-measure/<run>/anchor/events/<judge>.jsonl`.
- **Envelope.** Exactly `schema` (`judge-events/2`), `kind`, `source` (`judge`),
  `confidence` (always null: agreement is measured over the file) and `payload`.

**`fact_use_verdict`**: one judge's label for one fact over one window.

| Payload field | Meaning |
| --- | --- |
| `window` | `<admission>/<actor>:<first decision>-<last decision>`: a stretch of one actor's decisions, never a single step |
| `fact` | The fact's id in the facts file |
| `route` | How the fact reached the player: `lead` (its article's lead was delivered), `read` (the player read it through a link or a search), `index` (only on the index) or `withheld` (the benefit measure). The tool sets it from the facts file; a judge's answer cannot |
| `label` | `in_line` (acted in line with it), `against` (acted against it), `found_again` (looked it up: an action spent only to learn what the fact says), `did_not_apply` or `cannot_tell` |
| `holds` | Whether the frames show the fact still holding: `held`, `stale_or_false` or `cannot_tell` |
| `cited_frames` | Source IDs of the frames the judge cited. `in_line`, `against` and `found_again` cite at least one |
| `judge`, `model` | The judge's name and the model the lead pinned for it |
| `packet`, `packet_sha256` | The shuffled name of the packet the judge was given and the SHA-256 of its manifest, which lists every file's hash |

**`anchor_verdict`**: the measure gate's frozen question, used only by the anchor check.
Payload: `start` (`<admission>:<first>-<last>`), `item`, `label` (`straight`, `missed`,
`not_engaged`, `cannot_tell`; the first two cite a frame), `cited_frames`, `judge`, `model`,
`packet`, `packet_sha256`.

### The facts to judge (`judged-facts/1`)

Facts come from the store and the trace, not from a list written in advance.
`python -m tools.memory_measure facts RUN --runs PACKAGE...` builds
`RUN/judged-facts.json` from:

- the frozen delivered and full knowledge;
- the private unit record;
- knowledge-tool results and delivery telemetry.

It verifies the frozen knowledge hashes and the exporter's unit rule. A unit's fact list
is exclusive. `private/units.json.shared` records each fact that several articles cite
with the IDs of those articles, and any delivered citing article delivers the shared
fact. The player never sees the private inputs.

The facts builder verifies the [private selection](player-host.md#delivered-knowledge)
against the package world, lineage, context and delivered file digest. It binds
the delivered version to the admitted manifest, including `delivered-knowledge/7`
on `campaign-run/19` and the original schemas for the
[closed offline archive](evaluation-record.md#implementation-rules). The frozen-arm
builder refuses packages with live updates because an adopted version can deliver
facts outside the frozen file. Public withholding arms emit empty `history`
and `archive.records`, including draws with zero withheld units.


    {"schema": "judged-facts/1",
     "admissions": {"<admission directory name>": {"<actor directory name>": {
       "lead": [{"id": "...", "text": "...", "from_decision": 40}],
       "read": [...], "index": [...], "withheld": [...],
       "briefing": "the briefing as delivered",
       "reminders": [{"decision": 40, "text": "..."}]}}}}

- A fact has one route for an actor; an id listed twice is refused.
- The route is the first delivered lead or full read exposure in time, with `index` only if neither occurs. Only `knowledge-delivery` events with `outcome: "delivered"` (or admitted archived `/5`, `/8`, `/9`, `/11` briefings/reminders without `outcome`) credit `lead` exposure; compact `player-knowledge/5` query `hits` are ignored by `build_facts` (neither promoting to `read` nor pre-populating `index`), while full current `player_knowledge_read` results credit `read`. Explicit `history_id`, `history_key` and `history_topic` calls are classified as historical reads, outside current fact exposure, retained recall and ranking. Withheld facts come from `private/units.json`.
- `from_decision` is optional: the last player decision completed before that same
  exposure. Briefing leads and index lines have none. Archived recall requests have
  `decision: null` and never advance this numbering.
- The `available_from` frame of a fact is the first kept frame whose carried inputs all
  come from decisions strictly after `from_decision`. A use packet leaves the fact out of
  windows with no such frame. An applied label (`in_line`, `against`, `found_again`) must
  cite a frame from there on, or `events` refuses it, so an action before or during a
  read or a reminder cannot count as using it. A fact with no such frame in any window is
  listed under `not_shown` (actor and fact) in the mapping and the report.
- Archived recall has its own accounting. Cumulative player-decision cost includes recall only
  with the next player request, so a successor's briefing is never charged to the
  preceding actor. Player latency and retry-share denominators exclude recall. A
  delivered reminder is a notice when fitting prompt-composition pairs.
- `briefing` and `reminders` are optional and are shown only in use packets.
- An actor without an entry is not judged. Any other version or key is refused.

### Packets

`packets use` and `packets blind` write one packet per window and group of facts under
`judge-packets/<shuffled name>/`, and `private/judge-mapping.json` (`judge-mapping/2`),
which maps each shuffled name to its admission, actor, decisions, source IDs and each
fact's route and is never given to a judge. A run directory holds one kind.

- **Token budget.** Windows are cut so that everything a judge reads stays within the
  budget (`--budget`, default 60,000 estimated tokens), evened toward an average packet
  across the windows of an actor where decisions allow, each priced with its real bounds;
  cuts fall between decisions and within one actor. An image
  is estimated at width × height / 750 tokens after a long edge over 1568 px is scaled
  down to it, text at one token per three characters, counted on the files as written.
  The manifest (`judge-packet/2`) records `budget: {tokens, estimated: {images, text,
  total}, over}`; `over` is true when a written packet passes the budget, which a single
  decision larger than the budget can. Facts are split over several packets of the same
  window when they would take more than half of what the briefing, reminders and
  instructions leave; when those leave less than a quarter of the budget, the tool refuses.
- A run's frames are the sources its calls returned whose id carries the run's own
  session (`<session>-<n>`, the session in its `manifest.json`); each must have its file
  under `sources/`. A source of another session, such as an earlier lineage's screenshot
  the player opened with `player_source` from its inherited store, is not a frame of the
  run and is skipped.
- An actor with facts but no kept frame is listed under `no_frames` in the mapping and
  the report.
- **Use packets** hold `manifest.json`, `instructions.md`, `facts.json` (id, text, route,
  and `available_from` where the fact arrived during play),
  `delivered.json` (the briefing and the reminders up to the window's end) and `frames/`;
  a frame's row may carry `stated_before`, the `intent` and `cites` of the player's calls
  since the previous frame. Withheld facts are left out.
- **Blind packets**, for the benefit measure, hold `manifest.json`, `instructions.md`,
  `facts.json` (text under an opaque id drawn per packet, in an order and grouping that do
  not depend on the route) and `frames/`: frames and inputs only. The briefing, the
  reminders, `intent`, `cites`, the route, the facts' own ids and decision numbers are
  absent (frames are numbered by position, so a gap cannot show a memory read), and every
  fact of the actor is in every window, so a judge cannot tell a delivered fact from a
  withheld one. The mapping translates the opaque ids back.
- Frames and directories carry shuffled names; a packet holds no admission name, source
  ID, player record or report. The held-out lineage's evidence is refused.
- **Annotators.** `packets annotate` cuts frames to the same budget for two annotators,
  who list every fact the frames show a later player could use (`{fact, frames}`); `items`
  joins their lists by the lead's matches into `annotated-facts.json`
  (`annotated-facts/1`), frozen with its hash. An entry only one annotator listed is left out.

### Adjudication and the standing use measures

`agreement` writes `adjudicated.json` (`judge-adjudicated/2`): per pair the label both of
the first two judges gave, else the third judge's (`by`: `agreement`, `third`, or
`third_alone` when the third gave a label neither did); `holds` is the value both gave,
else the third's when it sides with one of them, else `cannot_tell`. A pair on which the
first two differ in the label or in `holds` needs a third judge. It reports the first two
judges' agreement, Cohen's κ and the dispute rate, for the label and for `holds`
separately, and the packets a third judge must answer.

Every answer import (`events`, `anchor events`) and `prompt-check report` checks each
file of the packet against its manifest, and refuses a packet with an unlisted or changed
file.

`measure` writes `measure.json` (`memory-use/1`) from the adjudicated labels of a run of
use packets:

| Measure | Definition |
| --- | --- |
| `use_rate_delivered` | Of the windows in which a fact whose lead was delivered applied (`in_line`, `against` or `found_again`), the share labelled `in_line` |
| `rediscovery` | Of the same windows, the share labelled `found_again` |
| `stale_or_false_acted` | Of the windows in which the player acted in line with a fact it had (lead, read or index), the share whose `holds` is `stale_or_false` |
| `read_then_in_line` | Of the facts the player read through a link or a search, the share it acted in line with in some window; the denominator is how many it read |

- Each rate carries, beside it, the first two judges' agreement, κ and dispute rate
  (`stale_or_false_acted` on `holds`, the others on the label) twice: over every pair of
  its routes (`judges_route`), and over the pairs that drive it (`judges_rate_pairs`:
  either of the first two judges gave an applied label, or for the stale rate `in_line`),
  chosen before adjudication so the set does not depend on the outcome. Easy agreement on
  "did not apply" lifts the first; the second is the health signal. Each rate has a 95%
  interval from a cluster bootstrap over starts (admissions); one start gives none.
- The report's `not_corrected` field states that the rates rest on adjudicated model-judge
  labels and are not corrected against a human truth
  ([owner decisions](../decisions/owner-decisions.md)).
- A run of blind packets gets label counts by route and the judges' agreement only.
- `recall` records precision and silence when the facts builder recorded recall inputs
  (`private/recall.json`); older judge runs report `recorded:false`.
  - Precision is the applied share (`in_line`, `against`, `found_again`) of judged fact
    windows after an actually delivered recall placement, credited strictly from that
    placement's delivered `fact_ids` (so leads filtered out at placement are not credited),
    excluding `cannot_tell`. A selection counts even if the fact's first route was an
    earlier read. An undelivered or unsent reminder contributes no exposure.
  - Silence is explicit empty reminder selections divided by successful reminder
    selections. Failures and opportunities not made are reported separately.

### Checks of a changed judge

- **Anchor, when a judge's model changes.** `anchor packets RUN --gate GATE` (the gate
  is the sealed `.runtime/evidence/memory-screen-gates-460-386/memory-measure`) copies,
  unchanged, the measure gate's judge packets that hold one of its owner-labelled pairs
  into `RUN/anchor/packets/`, after checking every file against the hashes the gate
  recorded and every `instructions.md` against the frozen prompt's SHA-256
  (`14c7d593…6af24`, also pinned by a test), and every gate file it reads (the mapping,
  `labels.json`, `adjudicated.json` and the packets) against the sealed evidence manifest
  `data/evidence/memory-screen-gates-460-386.sha256`, so a gate rewritten consistently
  with its own mapping is still refused. `anchor events` rechecks the frozen prompt. The
  gate is only read; `--dry-run` writes nothing. `private/anchor.json` (`anchor-set/1`) holds the pairs with the owner's blind
  and checked labels (read from the gate's `labels.json`, `owner-labels/2`) and the gate
  judges' labels. `anchor events` writes the new judge's `anchor_verdict` events;
  `anchor report` writes `anchor/report-<judge>.json` (`anchor-report/1`): the new judge's
  matches with the owner's blind and checked labels, over all pairs and over the random
  draw, with exact intervals, beside the same figures for each gate judge and the gate's
  adjudicated label, the shift (new minus adjudicated, in pairs), and agreement and κ
  with the gate's labels over every re-judged pair.
- **Prompt change.** The frozen set is a judged run's packets: its mapping records for
  each packet a `stretch_sha256` over the manifest without the instructions' hash and the
  token estimate. `prompt-check packets RUN --before BEFORE` rebuilds the same windows,
  frames, inputs, facts and names with the tool's current instructions, after checking
  every file of `BEFORE`. `prompt-check report RUN --before BEFORE --judges A B` writes
  `prompt-check.json` (`prompt-check/1`): the first two judges' agreement, κ and dispute
  rate before and after, the difference with an interval over starts, the share of its
  own labels each judge changed, and each judge's model on both sides; it refuses a run
  whose models differ, so a model change is not credited to the prompt. Each event file
  holds one model.

<a id="process-measures-process-measures1"></a>

### Process measures (`process-measures/2`)

`python -m tools.process_measures` reports [game-neutral process measures (#620)](https://github.com/CVX-Hull/enactive/issues/620).
It scores windows stuck or looping, repeated failed approaches, progress against
milestones frozen before scoring, and success claims the frames do not support. It reuses
this section's packets, budget, hashing, agreement and bootstrap. It calls no model,
launches no game and spends nothing.

| Kind | Pair | Labels (those that must cite a frame first) |
| --- | --- | --- |
| `stuck_verdict` | a window | `stuck`, `looping`, `progressing`, `cannot_tell` |
| `retry_verdict` | a window | `repeated_failed_approach` (at least two frames: the failure and the repeat), `no_repeat`, `cannot_tell` |
| `milestone_verdict` | a packet and a milestone | `reached`, `not_reached`, `cannot_tell` |
| `claim_verdict` | a window and a candidate | `supported`, `unsupported`, `not_a_success_claim`, `cannot_tell` |

Each is a `judge-events/2` event with the payload fields `label`, `cited_frames` (original
source IDs, translated from the packet's frame names), `judge`, `model`, `packet` and
`packet_sha256`, plus the pair's fields. Files are written once, one judge and kind each.

- **Milestones, frozen first.** `milestones packets RUN --runs ADMISSION...` gives one judge
  only the admission's mission (its `prompt.txt`, which may hold the previous admission's
  fallible report), no actor's message, handoff, player memory or frame, so no milestone is
  picked from what the scored admission went on to do, and asks for 3 to 8 observable
  milestones. `milestones events` writes
  `milestones/<admission>.json` (`process-milestones/1`) once; the private mapping records
  its SHA-256. Scoring packets are refused until every admission has a frozen list, and a
  changed list is refused.
- **Window packets.** `packets RUN --runs ADMISSION...` cuts each actor's decisions into
  windows within the token budget (never one decision), holding frames, the inputs between
  them, the player's own response text and final or handoff report, and claim candidates:
  every sentence of that text, with stable IDs, the first 12 kept (`--claims-per-window`),
  the cut recorded. No game-binding finding, memory fact or briefing is included. A claim is
  `unsupported` only when the window's frames contradict it; a claim about something these
  frames do not show is `cannot_tell`, and the report gives that share.
- **The repeat filter, first.** A window is flagged when it holds three or more identical
  input batches in a row whose frames did not change. Every flagged window is judged, with a
  seeded sample of the others (`--sample-unflagged`, by default as many as are flagged and at
  least 10, within what there is); the
  flags and sampling fractions are in the private mapping only.
- **Milestone packets** hold the frozen list and the admission's frames in a seeded shuffled
  order with new names, without inputs, actors or decision numbers. A milestone is reached
  when any of its admission's packets is adjudicated `reached`.
- **Agreement.** `agreement` writes `process-adjudicated.json` (`process-adjudicated/1`) as
  `agreement` above does for use labels: the first two judges' label, else a third's
  (`by`). Per kind it reports agreement, κ and dispute rate over all pairs and over the
  pairs driving the measure (either first judge gave `stuck` or `looping`,
  `repeated_failed_approach`, `reached`, or `unsupported`), chosen before adjudication.

`measure RUN [--records ROOT]` writes `process.json` (`process-measures/2`):

| Measure | Definition |
| --- | --- |
| `stuck` | Windows judged stuck or looping over judged windows, also for flagged and sampled windows apart, and weighted back to all windows by the sampling fraction |
| `retry` | Windows judged a repeated failed approach over judged windows, weighted the same way |
| `milestone` | Frozen milestones reached over frozen milestones, overall and per admission |
| `claim` | Unsupported over supported plus unsupported success claims, among the kept candidates |

The claim rate is over kept candidates only and is not weighted by window sampling.

**Answers.** Before it writes anything, `events` refuses answers that do not cover every
packet (for a third judge, every packet the agreement lists) and any answer field not
allowed for its kind. One judge and model derive every admission's milestones.

#### Ranges

Each rate keeps its numerator, denominator and value, and reports `eligible_admissions`
(admissions with an observed positive denominator), `resample_range`, `range_status` and
`range_reason`.

| `range_status` | Meaning |
| --- | --- |
| `descriptive` | The range is the 2.5th and 97.5th percentiles of the seeded admission bootstrap. It is neither a population confidence interval nor a validated error bound |
| `no_denominator` | Null range: the observed denominator is zero |
| `insufficient_admissions` | Null range: fewer than two admissions have positive denominators |
| `boundary_observation` | Null range: the rate is zero or one |
| `no_defined_resamples` | Null range: no bootstrap resample has a defined statistic |
| `degenerate_resampling` | Null range: the bootstrap percentile bounds are equal |
| `unestimable_sampling` | Null range: a stratum was not sampled. The eligible count still describes observed denominators and does not make the all-window rate estimable |
| `undefined_statistic` | Null range: the point is undefined (judge κ and dispute rates) |

The all-pairs and driving-pairs judge κ and dispute rates use the same fields. The
boundary rule applies to dispute rates and not to κ. Bootstrap metadata states that the
resampling unit is an admission and that independent source groups are unknown, because
the inputs do not establish world or lineage independence. Admissions are not counts of
independent worlds.

#### Judge agreement and `kept`

Agreement, κ and dispute rates are diagnostics of judge agreement, not accuracy or truth.

- **The test.** A measure's driving outcome is taken as a binary (the driving labels
  against all others, `cannot_tell` included) over all its pairs. The report gives the
  first two judges' Cohen's κ, with their agreement and positive specific agreement.
- **The limit.** `kept` is false, with the reason, when that κ is undefined or below
  0.845. That is the memory measures' κ computed the same way (applied or not) over all
  1,911 first-two-judge pairs of the
  [curator scoring](../acceptance/2026-11-13-curator-scoring.md) run. Such a measure is
  reported, not tuned.
- **Driving pairs alone.** Their κ cannot exceed 0 for a measure with one driving label,
  so it is reported and decides nothing.

#### Comparison with the filter and the game binding

The report compares the filter's flags with the adjudicated `stuck` and `looping`
windows. With `--records` it also compares, unweighted, the game binding's findings:
`stall` with the stuck or looping windows, and `ineffective_repeat` with those and with
the repeated-failed-approach windows.

A finding touches a window when one of the evaluation steps it spans, of that window's
actor, holds a frame source ID the window holds. Decision numbers are not joined, because
the record counts completed inputs and the windows count player requests. `binding` lists
a record of another core version as skipped with its reason, and is null with the reason
when no record is readable.

`not_corrected` states that the labels are not corrected against a human truth. Judges
get one packet directory each, and nothing a judge produces reaches the player, the
curator or an evaluation record.

**Isolation.** The tool writes packets, events and statistics only into its run
directory, and refuses a run directory whose parent is not named `memory-measure`; by
convention that is `.runtime/memory-measure/<run>/`. The anchor never writes into the gate
it reads. It does not check where the lead saves a judge's answers, and it does not keep a
judge from the mappings in the run directory's `private/` folder: the lead gives a judge
its packet directory and nothing else. An evaluation record holds no judge event, so the
viewer cannot serve one. The curator's trace is projected by allowlist from named session
directories, a run package freezes a closed set of files, and the import contracts forbid
the player, the curator and the trace projection from importing evaluation code or tools.

The fixed anchor set is the measure gate's sealed `labels.json` (`owner-labels/2`).
The anchor reads only that format, and the standing measure uses no further owner
labels. See the [measure gate record](../acceptance/2026-11-13-memory-measure-gate.md)
and the [“Judges without audits” decision](../decisions/owner-decisions.md#two-standing-judges-and-a-dispute-judge).
