---
owner: lead
review_trigger: Changes to tools/evaluate.py diagnostics, tools/memory_screen_checks.py, tools/knowledge_export.py, tools/endurance_eval.py or offline Sleep replay
status: active
---

# Measurement tools

This contract covers offline diagnostics, the memory screen checks and Sleep replay.
Every value these tools report is interpretive and none reaches the player
([evaluation record](evaluation-record.md)).

## Diagnostics owned by this contract

`tools/evaluate.py` also prints two read-only diagnostics. They report recorded intervals and
counts, are interpretive like every value these tools report, and give no verdict. The evaluator reuses
their numbers for latency and delivery counts.

| Command | Output format | Reports |
| --- | --- | --- |
| `host-summary` | `host-analysis/1` | Coverage, timing, usage and [prompt composition](#host-summary-host-analysis1) of `host.jsonl` traces. |
| `control-summary` | `control-analysis/1` | Per `computer-session/2` database: original native dispositions and the timing distributions between intent, send and receipt. |
| `python -m tools.memory_screen_checks` | text, or `--json`; `schedule` writes `curator-coverage-schedule/2` (`/1` for a sealed historical run) | Four [subcommands](#memory-screen-checks) for the [coverage-gated cut](player-host.md#coverage-gated-context-cut): `store`, `replay`, `cut` and `schedule`. |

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
`player-host/20` with telemetry version 20 raises `ProjectionError`. The live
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

The projection never copies the actor's private plan audit telemetry: `update_plan` calls,
`working-state-commit` events and `tail-notice` events, whose exact host-authored `lines` can quote
player-authored plan conditions, stay in the restricted host trace and never reach the curator.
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
(`player-host/20`, telemetry 20, an optional `campaign-run/19` manifest, actors in numeric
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
