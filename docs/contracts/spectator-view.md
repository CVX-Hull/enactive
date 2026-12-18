---
owner: lead
review_trigger: Changes to view routes, forwarding or Pause advice in harness/viewer/, tools/campaign_watch.py, tools/campaign_supervision.py or web/
status: active
---

# Spectator view

This contract covers the control path, the read-only spectator API and the viewer's Pause conditions.
Every value the view shows is interpretive and none reaches the player
([evaluation record](evaluation-record.md)).

## Control path and viewer

**Control path.** The supervised gateway (`tools/campaign_watch.py`) keeps:
- Pause;
- the page origin and static files;
- the frame and status that the control strip shows.

The control strip reads those only from the custodian's `/api/status` and
`/api/source/<id>` routes: session, freshness line, source details and frame. A viewer
outage therefore cannot block the strip, a Pause or a run.

**Viewer.** The viewer is a separate read-only loopback process. The gateway forwards
`/api/view/*` to it under these rules:
- 2-second socket timeout for the request and headers, then a body deadline measured
  2 seconds from forwarding start, with a 4 MiB body cap;
- at most eight forwards at once;
- only `application/json` and `image/png` responses, never HTML or script;
- the viewer's `200`, `400`, `404`, `405`, `409` and `413` pass through unchanged, and any other
  status is a forwarding failure;
- the gateway's own security headers on every response.

A viewer response with a disallowed media type, invalid `Content-Length` or body over
the size cap returns `502` with `{"error": "Viewer response refused"}`. A refused
connection, timeout, unlisted viewer status or unavailable forwarding slot returns
`503` with `{"viewer": "unavailable"}`. The page polls and treats both as “viewer unavailable”.

**Delivery parity and startup readiness.** A working live spectator stream (control
strip, `/api/status` and the live frame) and the primary viewer tabs on current schemas
are a mandatory core delivery invariant, not deferred scope; new UX capabilities are
tracked separately. Under the [6 December 2026 spectator parity and check-efficiency
decision](../decisions/owner-decisions.md#spectator-parity-preadmission-gate-and-check-efficiency-2026-12-06),
supervised launch runs a bounded pre-admission readiness handshake covering the viewer,
the custodian status probe, and any configured curator before Actor 1 is admitted (`#1211`,
PR `#1219`); Emergency Pause still wins during the wait (`paused_terminal`), while any
child exit, probe failure or timeout before release ends startup as `failed_pre_actor` at
`$0`. See [supervision](../operations/campaign-supervision.md) for the launch behavior.
[ADR 008](../decisions/008-evaluation-and-spectator.md)'s mid-run fail-isolation does not
weaken either: once play is live, a viewer failure shows **viewer unavailable**
(`502`/`503`) and never stops play or blocks Pause.

**Launch and lifetime.**
- The supervisor starts `python -m harness.viewer` as an **unsupervised** child on a free
  loopback port with the live run directory and evaluation root (`.runtime/evaluations`).
  It can also pass completed current run directories, labelled curator draft directories, result and session files,
  and the configured runner's status file.
- Before admission release, a viewer launch failure or failed readiness probe ends startup as
  `failed_pre_actor` at `$0` (unless Pause wins first); once play is admitted, a viewer exit
  leaves the run running. The supervisor stops the viewer at
  the end and records its port in `campaign-watch-start/5` and its child entry in
  `campaign-watch-terminal/5`.
- The viewer evaluates the live run incrementally and writes only its `live` evaluation store.

- **View request rules:**
  - A `limit` outside 1–500 returns `400`.
  - The context route accepts `?actor=` and returns `409` when a request ID is ambiguous across actors.
  - The compare route accepts `horizon` in game hours, default 0.5. A horizon that is not a finite number above zero
    (`inf`, `-inf`, `nan`, zero or negative) returns `400 bad_horizon`.
  - Runs resolve by session ID or catalog run name. For an unavailable recorded
    package path, discovery checks each child of the configured run directories
    for a supported manifest at `<bundle>/manifest.json` or
    `<bundle>/run/manifest.json`. A recorded path binds a run's raw directory only
    when its supported manifest names that run's session; a path reused by another
    session is ignored, and a run with no matching directory keeps its record but reports
    its run directory unavailable.

<a id="spectator-view-api-spectator-view3"></a>
<a id="spectator-view-api-spectator-view5"></a>
<a id="spectator-view-api-spectator-view6"></a>

<a id="spectator-view-api-spectator-view12"></a>

## Spectator view API (`spectator-view/16`)

All viewer routes are read-only and use `GET`. Every JSON response from the viewer
under `/api/view/*`, including errors, carries `"schema": "spectator-view/16"`. The frame
route returns PNG on success. The 4 MiB cap applies to both formats. Use the session ID
for `<run>`. Paginated lists accept `after` and `limit` (1–500).

Unmatched paths under `/api/view/` return `404` with `error: "not_found"` and
`detail: "route not found"`. Unsupported methods on a matched view route return
`405` with `error: "method_not_allowed"` and `detail: "method not allowed"`. Both
use the viewer JSON error envelope and the viewer's `no-store` and
`nosniff` headers. Static routes keep their own responses.

| Route | Returns |
| --- | --- |
| `/api/view/runs` | One summary per known run: facts, state (`live` only for the run this viewer evaluates; `unfinished` for any other run whose store is still `live`, because its final pass never ran; otherwise `final`; `versions.state` and the summary's `state` stay the store's own `live` or `final`), outcome (hours, died, `censor_reason`), decisions, dollars, headline metrics, versions. Scans record stores read-only and caches the catalog. Skips stores with a non-current core. `skipped_non_current` counts sessions with older or otherwise non-current stores and no current Core 5 store. |
| `/api/view/run/<run>/summary` | Facts, evaluator outcome, recorded `custodian_receipt`, Pause conditions (below), game state with provenance, findings, ladder, metrics with `source`, `count`, `denominator`, `missing`, and reader coverage with held-out validation status. [`evaluator_freshness`, `latest_step_seq`, working-state lifecycle, `host_telemetry`, `curator_spend` and `sleep_consolidation`](#host-telemetry-and-curator-spend) |
| `/api/view/run/<run>/feed?after=&limit=` | The [story feed](#story-feed): steps, context cuts, coverage waits, knowledge deliveries, working-state events and findings in one order |
| `/api/view/run/<run>/telemetry` | The [request series](#request-telemetry), context cuts, coverage waits, costly requests, recent plan commits, curator sessions, handoffs, service tiers and spend |
| `/api/view/run/<run>/working-state` | [Verified working-state snapshots](#working-state-snapshots) in lifecycle order and differences between persisted revisions |
| `/api/view/run/<run>/working-state/events?after=&limit=` | Paginated `update_plan`, `cut`, `handoff` and `finish` commits in actor and trace order |
| `/api/view/run/<run>/delivered-knowledge?version=&q=&scope=&kind=&needs_review=&after=&limit=` | The [knowledge versions exported for the player](#delivered-knowledge) and one version's articles and facts |
| `/api/view/run/<run>/steps?after=&before=&source=&limit=` | Steps: `seq`, `decision`, `wall`, `kind`, `mode`, `game_time`, `source_id`, `frame_changed`, `dollars`, `keys`, `frame_availability`; the page also states the record's extent (`first_seq`, `last_seq`, `total`, kept in the record's metadata, never counted per page), `previous` and `amended_through`, all read in one read transaction of the record |
| `/api/view/run/<run>/frame-amendments?after=&limit=` | Steps whose frame an eviction amended after amendment `after`, with `next` and `amended_through`, read in one read transaction of the record. Watch brings a step page whose `amended_through` is older than the amendments it has applied up to them before showing it, so an evicted frame never reads as retained again |
| `/api/view/run/<run>/frame/<source_id>` | The [verified original PNG](#recorded-frames) (`image/png`) |
| `/api/view/run/<run>/tools` | Per-tool aggregates (calls, p50 and p95 latency, refused, errors, result bytes) and transitions `[from, to, n]` |
| `/api/view/run/<run>/calls?tool=&status=&after=&limit=` | Tool-call rows, each with the step it produced (and its frame) where one exists |
| `/api/view/run/<run>/requests?after=&limit=` | Request rows, plus eviction and handoff markers |
| `/api/view/run/<run>/context/<request_id>` | Ordered parts replayed from the foreground manifest (`exact: true`), or reconstructed foreground parts when absent (`exact: false`) |
| `/api/view/run/<run>/knowledge?actor=&request=&entry=&after=&limit=` | Actor/request selection, recorded knowledge selection/delivery, verified frozen snapshot entries, explicit reads and public reports, linked mechanical results and separately labelled evaluator outcome |
| `/api/view/run/<run>/handoffs` | Handoffs with position, decisions to resume, carry ratio, carry size and working-state continuation metadata |
| `/api/view/improve/changes` | Change records with per-run target, uptake and guard values for each arm, and bootstrap intervals |
| `/api/view/improve/failures` | Failure modes from derived events and human labels: occurrences, runs, decisions and dollars inside, source |
| `/api/view/compare?group=arm\|start&runs=` | Per group: n, deaths, censored, Kaplan–Meier with Greenwood bounds, median or `not_reached`, restricted mean to the stated horizon with a bootstrap interval, excluded runs, version facts |
| `/api/view/explore?arm=&start=&outcome=&metric=` | Cohort rows; the metric's n, median, IQR and bootstrap interval for the median (n ≥ 5); the 12 decisions before each death |
| `/api/view/run/<run>/curator` | [Runner status](#curator-runner-status), spend, compact sessions, Sleep consolidation summary and run-filtered gate verdicts and drafts |
| `/api/view/run/<run>/curator/session/<session_id>` | [Bounded session detail](#run-curator-sessions) from its session summary |
| `/api/view/archive/containers?after=&limit=`, `/api/view/archive/containers/<container_id>` | The [container inventory](#archive) and one manifest |
| `/api/view/archive/episodes` | The [tracked forgetting episodes](#archive) with anchors resolved against recorded runs |
| `/api/view/curator-sources/draft-sources?after=&limit=` | Configured draft source labels |
| `/api/view/curator-sources/drafts?source=&after=&limit=&snapshot=` | Paged active and archived [draft metadata](#curator-drafts) |
| `/api/view/curator-sources/result-sources?after=&limit=` | Configured result source labels |
| `/api/view/curator-sources/results?source=&after=&limit=&snapshot=` | One source's [submission and restore results](#recorded-curator-results) |
| `/api/view/curator-sources/session-sources?after=&limit=` | Configured session receipt labels |
| `/api/view/curator-sources/session?source=&after=&limit=&snapshot=` | One [terminal session receipt](#recorded-curator-sessions) and its paged gate results |

### Recorded frames

The frame route opens `sources/<source_id>.png` as a regular file rooted at the run
directory. Every path component, including the run directory, must be free of symlinks.
It verifies the bytes against the evaluator's recorded SHA-256 on each serve and returns
`Cache-Control: private, max-age=31536000, immutable`. Anchor availability checks cache
verification results by run directory, source ID, expected digest and file stat
(device, inode, modification time, change time and size). A changed file is checked again.

### Host telemetry and curator spend

The summary reports `latest_step_seq` (the maximum sequence in the store, or null)
and `evaluator_freshness` (`running`, `passes`, `last_seq`, `last_pass_wall`, `error`,
`finished`, or null when no evaluator status applies). For current runs the viewer
shows bounded working-state lifecycle metadata: the initial state, the latest commit and
final digest, `commits_count`, `commits_by_cause` (`update_plan`, `cut`, `handoff`,
`finish`) and `plan_notices`. Watch shows the recorded plan at the playhead. Current
handoffs show the recorded working-state digest. The handoff detail shows
recorded carry text when present and omits the empty text block when a plan
digest is available. Missing events remain unavailable.

### Working-state snapshots

The snapshot route reads canonical `player-working-state/5` bytes in the current
run format. `available` indicates a supported run manifest. `snapshots` lists
only readable, schema-valid states whose bytes match the recorded SHA-256. For
the admission opening and actor openings, the binding is the run manifest or
that actor's frozen inputs. An actor-final snapshot matches that actor's
handoff or finish event. State reads are rooted, bounded to 16 KiB plus an
optional newline and reject symlinks.

Each snapshot has `source` (`opening`, `actor-opening`, `commit` or `actor-final`),
the actor and its ordinal when applicable, `sealed_at`, a
`wall_time` when the trace recorded one, `commit` (null except for a `commit`
snapshot), `schema`, `revision`, `cut_count`, `active_unchanged_cuts`, `aim`, `situation`, flat `items`, `recent_closed` and the
`working_state_sha256` of the original bytes. Each item has `id`, `text`, `status`
(`active` or `parked`), `ready_when` (required on a `parked` item, nullable on an
`active` one), `abandon_when` (nullable for either status), the persisted
`parked_at_cut` anchor (null on an `active` item), the
derived `parked_cuts` (`cut_count - parked_at_cut` on every `parked` item, including `0`;
null on an `active` item), host-owned `progress: {decisions, rewrites, cuts}`, and its typed `refs`, each with the premise status evaluated
against the knowledge the actor held at that time. A state whose `parked` item lacks
`ready_when` or has an anchor above `cut_count`, whose `active` item has an anchor, or
that carries any other field is invalid and withheld. The viewer also withholds prior schema versions and states
whose `active_unchanged_cuts` exceeds `cut_count` or is nonzero without an active item.
Cut commits use the applied cut event's `knowledge_version`. Actor openings
use the actor's digest-bound frozen `delivered-knowledge.json`. Free text passes through the
viewer's host-path withholding. `diff_from_previous` identifies the earlier
snapshot with different bytes by `from_index` and lists added, removed (with
`closed_as`) and changed items with the changed persisted fields, plus newly closed rows.
`aim_changed`, `situation_changed`, and `active_unchanged_cuts_changed` indicate changes to those fields.
Copies with the same digest keep their individual source
labels. The comparison never reconstructs content: it compares persisted fields only, so a
cut compared to its immediate predecessor increments `progress.cuts` on every surviving item (including parked items), while a re-park's new `parked_at_cut`
is a changed field (across omitted pages, `diff_from_previous` compares against the
earlier surviving snapshot named by `from_index`). Watch renders `aim`, `active_unchanged_cuts`,
each item's `ready_when`, `abandon_when`, host-owned `progress` counters, and each `parked` item's
`parked_cuts` (`0 cuts parked`, `1 cut parked`, …).

A `commit` snapshot reads a session-level `working-state-commits/v<N>.json`
for a recorded `working-state-commit` event with cause `update_plan`, `cut`,
`handoff` or `finish`. The bounded, rooted read verifies both the commit and
its state against recorded digests. The snapshot carries
`commit` = `{revision, cause, digest, verification: "verified", wall_time}`. The list is in
story order: `opening`, then for each actor its `actor-opening`, its verified commits
by revision, and its `actor-final`. Commit snapshots
appear before any terminal event exists, so a live run shows its plan as it changes.

`commits` reports recorded plan commits with `total`, `shown`,
`omitted` (verified commits whose body is withheld to bound the response; at most the
newest 24 carry a body, and the serialized response stays within its byte budget below
the gateway's 4 MiB cap), and `statuses`, each row `{actor, actor_index, revision, cause,
working_state_sha256, commit_sha256, wall_time, status, included}` with `status` `verified`, `absent`
(no file) or `rejected` (a symlink, a digest mismatch or non-canonical or invalid bytes),
capped at 400 rows with `statuses_omitted`. Identical `(actor, revision, commit_sha256)`
repeats collapse to one row. Conflicting digests for the same actor and revision are each
checked against the file so a bad mark cannot hide verified bytes and the conflict stays
visible. When lifecycle snapshots alone still exceed the response byte budget, the oldest
lifecycle snapshots are omitted first, `snapshots_omitted` counts them, and diffs are
computed on the surviving list. Successor `actor-opening` snapshots carry the predecessor's terminal handoff wall time when present, or else the successor's earliest recorded trace wall time. `intermediate_commits_without_bytes`
counts commits that are `absent` or `rejected` and whose digest no verified snapshot
carries, or is null without a trace.

The route reads one page: actors by ordinal (`actor_after`, `actor_limit`; by default
the newest 64) and the commits of those actors in recorded order (`commit_after`,
`commit_limit`; by default the newest 24), with `actors` and `commits` stating
`previous` and `next` cursors. `actors` also states `total`, `shown` and `omitted`, the
earlier actors the page leaves out; their commits precede every shown one, so a page
can omit no commit of its own while earlier plans exist. `before_wall` selects the page
ending at the last actor active at or before that wall clock and includes only commits of
those actors recorded at or before it. Watch can read the verified plan at its playhead
even if the active actor has yet to record a commit.
Watch reads that page whenever the plan it needs may precede the newest page: commits
were omitted, or no loaded snapshot with a `wall_time` is at or before the wanted wall
while earlier actors were left out or any loaded snapshot is timed (untimed opening
snapshots place nothing in time). The commit index is built once per host projection,
and a page selects its commits from it without sorting the run's history. An invalid
cursor or wall is `400`.

The full event history uses offset paging and exposes `items`, `next` and
`total`. Each commit keeps its own event row with its `cause`, `request_id` and
`tool_call_id`.

### Trace and spend sources

`summary`, `feed` and `telemetry` project the run's `actors/*/host.jsonl` with the
evaluator's own [trace](player-host-telemetry.md) parser when a request needs them. The
[evaluation record](evaluation-record.md) stores none of it. A trace that is absent,
unsupported, damaged, exceeds the parser's per-line or line-count limits, is behind a
symlink, or belongs to another session is no source:
`host_telemetry` is `null`, and the other two routes use the evaluation record alone and
say so in `source` (`host_trace` or `evaluation_record`). A last line still being written
is ignored. The viewer parses the traces once for each state of the files.

**Files of a run package.** The host traces, the delivered knowledge, the runner's status
file and the curator sessions are opened from the run directory down, one path component
at a time. A symlink at any component, the run directory included, or anything but a
regular file, is unreadable. Whole-file JSON reads stop at 16 MiB; host traces stream
incrementally under the evaluator parser's per-line and line-count bounds. An
operator-named file is read under the same limits and may not itself be a symlink; its
directories are the operator's choice.

`host_telemetry` has:

- **Spend.** `reported_cost_usd` sums reported charges and
  `spent_usd` sums the host totals.
  Amounts are exact decimal strings or `null` when unavailable.
  The viewer reconciles using the declared `purpose`, actor and request ID.
  `player_requests` counts player request starts.
  For current traces, `unpriced_requests` counts the
  starts without a priced response; it is a count, never `null`,
  and a trace with no cost field counts every start. A settlement count above
  the observed total remains unattributed. The custodian receipt's `accounting`
  states the same gap as `unreported_attempts` of `observed_attempts`, which
  Diagnostics shows when no host trace is present.
  `spend_complete` is true only when every directory under `actors/` has a readable trace,
  every actor has settled, its settlement equals the events read, every start has a priced
  response and every response a start. Otherwise the cost is a subtotal. A trace that
  records no cost field has `null` completeness. The summary's
  `dollars` stays the configured-rate estimate. `spend_reserve_reached` has the
  event `count` and the `latest` event in actor and trace order, or `null`. The latest
  event has `actor`, recorded `actor_id`, `wall_time`, the refused `request_id` and
  its HTTP `status`; Diagnostics shows spent, limit and finish-reserve amounts only
  where an event states them.
- **Routing.** `response_by_endpoint` counts responses by `reported_provider`, with
  `unknown` for a response without a label. It is empty when the trace records none.
  `latest_provider` is the label of the response that completed last by its own time.
  Diagnostics labels an absent answering endpoint as not recorded and names the route provider when available.
- **Context.** `context_cuts` has `applied`, `held_back` and the `latest` applied cut.
  `uncovered_cuts` counts applied cuts with positive `uncovered_turns`.
  `uncovered_turns_total` sums those recorded turns across applied cuts.
  `by_result` counts applied cuts with each recorded result (`target`, `best_effort`
  and `rescue`). The latest cut includes the four result and count fields listed in
  [Story feed](#story-feed). `tail_notices.count` counts notice events and `by_kind`
  counts each recorded occurrence of `context-capacity`, `orderly_stop`,
  `premise-degraded`, `parked-recheck`, `resume-degraded`, `stall-detected`,
  `pre-cut-watermark`, `strategic-review` and `recurrence-cue`, including repeated kinds in one event. Traces without reserve or
  tail-notice events have zero counts.
  `token_summary` has the latest, median (`p50_prompt_tokens`) and largest prompt of the
  player's own requests. `cache_hit_share` covers every response with usage.
  It divides cache reads by prompt tokens (`input + cacheRead + cacheWrite`).
- **Knowledge.** `knowledge_updates` has the `count` of versions delivered during play and
  the `latest_version` the player holds. `knowledge_deliveries` summarizes the
  delivery kinds in the [story feed](#story-feed). `coverage_waits` summarizes
  recorded spans, active waits, longest duration and peak tokens. `service_tiers`
  gives player response counts and the latest recorded player tier.
  `published_knowledge_head` on the run summary gives the highest numbered
  publication in the run's versions ledger, including baseline `v0`, or null.

`curator_spend` sums the live curator sessions under `curator-runner/sessions/*/*` and is
`null` without a session directory. Each session's amount is the
`host_reported_cost_usd` of the `summary.json` the curator host writes when the session
ends (`tools/curator_host/runtime.py`): the reported cost of its completed requests. A
summary that started no request (`requests` is `0`) is a measured zero. A session is
settled when its amount is known, the summary explicitly records `host_cost_complete: true`,
and the host recorded its end (`host_end`) or started no request. A session without a
readable summary is unsettled and unpriced. No other
session file is read; the retired proxy close, start and ledger files are ignored.
`spent_usd` is null when there are no recorded amounts. `spend_complete` requires all
sessions settled and a readable inventory.
`ingestion_usd` covers recorded `admission` sessions. `hygiene_usd`
covers recorded `hygiene` sessions. `hygiene_share` divides the hygiene subtotal by recorded spend only when
`spend_complete` is true and every session and hygiene pass is priced (otherwise
`null`). When the spend share is unavailable, the page shows the recorded hygiene
session count over the total recorded session count.
`hygiene_failed` counts failed hygiene passes across all sessions before any list cap.
A terminal Flex capacity deferral with no published or unknown verdict is exempt.
`applied_tiers` counts sessions per applied tier, and `deferrals` totals recorded
flex deferrals (or `null` when none are recorded), with `deferrals_complete` stating
whether every session reported a count.

`sleep_consolidation` is what one operator-configured
[Sleep consolidation receipt](curator.md#sleep-consolidation-sleep-consolidation2) states.
Sleep runs after a closed non-overlapping Wake range ends and writes outside its run
packages, so the viewer reads only the file that `--sleep-consolidation FILE`
(`FrameSources.sleep_consolidation`) names, and looks in no other directory. Retired
`curator-boundary-grooming/2` receipts are rejected as `unsupported`. The receipt is
shown only when the run's session ID equals `wake_segment.session`. `source_status`
is `not_configured`, `available`, `other_run`, or why the file cannot be used
(`missing`, `unreadable`, `too_large`, `empty`, `malformed` or `unsupported`). The
object always has the same fields: `source_status`, `sleep_id`, `disposition`,
`reason`, `wake_segment`, `notes`, `pinned_inputs_sha256`, `tokens`, `spend_usd`,
`started_wall` and `ended_wall`; every field but `source_status` is null unless it is `available`.
When `available`, `disposition` is `published`, `abstained`, `rejected` or `failed`,
`reason` is a bounded identifier or null, and `wake_segment` is the closed segment
`{segment_id, session, op_seq_range, attempt_range}` (inclusive ranges; the attempt
range may be empty). `notes` is `{base_sha256, cursor_before, published_sha256}`, and
`pinned_inputs_sha256` is a digest or null. `tokens` holds the Wake foreground count
`wake_foreground_tokens` with its flag `wake_usage_complete`, the Sleep counts
`sleep_tokens`, `sleep_attempts`, `sleep_retries` and `sleep_rejections` with their
flag `sleep_usage_complete`, and the RSI Tax bound `rsi_tax_budget_tokens` and
`rsi_tax_limit_ratio`, the observed `rsi_tax_ratio` (null or a finite non-negative
number) and `rsi_tax_within_budget` (a boolean). `spend_usd` is the host-reported Sleep
cost as a canonical non-negative decimal string, or null when unavailable; it is shown
beside, never inside, the run's player + curator subtotal, because Sleep consolidates
across segments on the shared envelope. A receipt that omits `spend_usd`, or carries a
malformed one, is `unsupported`. `started_wall` and `ended_wall` are wall clocks, the end not
before the start. A receipt refused before Sleep began (its launch claim was superseded
or fenced) is `rejected` with a null `sleep_id`, null `tokens` and a null
`notes.cursor_before`; every other receipt carries all three. A receipt that breaks
any of these rules is `unsupported`. No filesystem path from the receipt is served,
and ADR 008 read-only isolation and the 4 MiB response cap apply.

### Story feed

The feed is one list, sorted and paginated by each item's integer `order`; `after` and
`next` are orders. An item's `id` is its identity and never depends on another item. A
step, cut, knowledge delivery or working-state lifecycle event has an integer ID derived from its
actor and trace line, or step number when there is no trace. A coverage wait uses
the actor index and opening trace line. A finding is identified by its kind, first step, source and
payload as text, because the evaluator renumbers its events on every pass; a stall, whose
payload grows while it lasts, by the first three. Findings that state exactly the same
thing are numbered. A finding the evaluator adds late can move the `order` of other items
but changes no `id`, and may appear behind a cursor. The page therefore re-reads the recent
part of a live feed, and the whole feed once when the run is no longer live. A page also
ends early at 3 MiB, with `next` set. `total` and `counts` (by `entry_kind`) cover the
whole feed.

Every item has `entry_kind`, `seq`, `exact_step`, `decision`, `step_decision`, `wall`,
`source_id`, `mode` and `game_time`. `exact_step` is false when the entry made no step of
its own; `seq` is then the latest step at or before that time, and `null` with the rest of
the step's values before the first one. `decision` is the entry's own recorded one: the
call's, as in the `calls` route, else its own step's, else `null`. `step_decision` is that
of the step `seq` names, which numbers completed inputs and so differs from a call's
request number; neither replaces the other.

| `entry_kind` | Further fields |
| --- | --- |
| `step` | `tool`, `intent` (`intent_source` is `player_claim`), `keys`, `status` (`ok`, `error`, `refused` or `pending`), `latency_ms`, `arguments_preview`, the request's `reported_provider`, `reported_cost_usd` and token counts, the identifiers, and `result` (mechanical status, reason and receipt dispositions). One request may issue several calls, each carrying the request's cost |
| `context_cut` | Applied cuts with `outcome: "applied"`, `triggers`, `knowledge_version`, tokens and images before and after, `removed_turns`, `uncovered_turns` and `reason`. They can also record `cut_result` (`target`, `best_effort`, `rescue`), `cumulative_removed_turns`, `briefing_tokens` and `source_ids_count`. Unrecorded values are null. |
| `coverage_wait` | A span opens on a held-back cut. A repeated reason and covered-operation edge extends the same wait. A different edge, an applied cut, actor settlement, a handoff to a successor actor or the end of the last actor's trace closes the observed span (`ended_by` is `superseded`, `cut`, `settled`, `handoff` or `trace_end`). It remains `active` only at `trace_end`. Fields include `start_request_id`, `end_request_id`, `duration_seconds`, `requests` and `peak_tokens`. |
| `knowledge_coverage` | A bounded [host milestone](player-host-telemetry.md#telemetry), with stage, actor, version, endpoint, milestone wall, and the adoption request and uncovered-operation count or refusal reason when present. |
| `knowledge_delivery` | `delivery_kind` is `opening_briefing`, `post_cut_briefing`, `update`, `empty_suppressed`, `refused` or `undelivered`. The row carries version and request IDs, outcome, lead/index counts, typed `printed_counts` (`world`, `world_compact`, `leads`, `index`, `article_fact_ids`, `read_ids_world`, `read_ids_tactical`, `handbook`, `stale_premises`, `stale_dependents`) on briefings, and recorded delta counts and preview. |
| `working_state` | `event` identifies a plan commit (`update_plan`, `cut`, `handoff` or `finish` cause), tail notice, handoff or finish. A commit includes its `ordinal` and digests. |
| `finding` | `finding_kind` (`stall`, `death`, `custody_stop`, `handoff` or `run_end`), `seq_end`, `source`, `payload` |

An applied cut joins a delivered post-cut briefing using the cut's request ID and
the briefing's `receiving_player_request_id` within the same actor. It exposes
`briefing` with a `delivery_id`, the delivery's trace line as `delivery_line`, and
the receiving attempt as `request_id`. The delivery keeps its own ID and points back with
`joined_cut_id`. Watch opens the lead and index rows from that actor and request's
recorded knowledge and selects the joined delivery by line. The viewer parses recorded delivery text (falling back to the event
delta) for the `DELTA_BUCKETS` `corrections`, `state_changes`, `flag_changes`,
`added_facts`, `claim_updates` and `article_changes`. Older updates can carry
`added`, `updated` and `removed`.

Intents are unverified player reports, at most 1,024 characters, with the omitted count.
Arguments are bounded JSON text (2,048 characters). A run without a trace has steps, tool
calls and findings only, with no intent, cost, cut or update.

### Request telemetry

`requests` lists each response with `purpose` (`player`), its `index`, `seq` (the latest step at or
before it, or `null` for an unplaced response), token counts,
`reported_cost_usd` and, separately, the configured-rate `estimated_dollars`. `cuts` lists
context cuts at the `index` of the request that carried each, with the cut fields from
the story feed. Over 2,000 requests the
series is thinned evenly, keeping the requests beside an applied cut;
`requests_omitted` and `cuts_omitted` say how many are left out. `spend_reserve_reached`
lists reserve events with the same actor and amount fields as the summary, plus
`wall` and the latest `seq` at or before that time, or `null`. Both event lists
keep up to the last 1,000 entries in actor and trace order. The reserve list reports
`spend_reserve_reached_omitted`. `tail_notices` repeats the summary counts, with zeros
when no trace is available. `working_state_events` lists the last 100 plan
commits in actor and trace order, with
`actor`, `line`, `wall` and `working_state_events_omitted` for the count left out.
`host_diagnostics` lists up to the last 1,000 recorded `provider-refusal` and
`context-cut-overflow` events in actor and trace order (bounded to identifiers,
allowlisted classes, refusal phase flags `stream_start_error` and
`mid_stream_error`, and counts, with `actor`, `line`, `wall`, `seq` and no body,
message or id list), with `host_diagnostics_omitted` for the count left out.
`spend` carries the player reported amount and unpriced count
(`player_reported_usd`), the limit and
the curator figures.
`top_costliest` ranks up to 15 requests before thinning, using reported cost or
the configured estimate when reported cost is unavailable. `coverage_waits` lists recent
spans and exposes `coverage_waits_omitted`. `curator_sessions` contains compact session
rows. `handoffs` marks actor transitions and `service_tiers` repeats the player tier
summary.

### Delivered knowledge

The route browses the run package's own `delivered-knowledge.json` (`initial`, the version
the run started with) and `curator-runner/delivered/vN.json`, in version order. It reads no
curator repository, private export, alias map or withheld-unit file and runs no Git command.
Files are bounded at 16 MiB. Each of `versions` has its counts, coverage stamp, the version
the file itself records, and `status`; a file that fails the versioned reader for its verified manifest
is listed with its status and no counts.

- `version` defaults to the latest readable one. An unknown version is
  `404 unknown_version`; one that cannot be read is `409 unsupported_knowledge`.
  Without any file, `source_status` is `unavailable`.
- `q` (at most 200 characters) matches case-insensitively in articles and facts (including
  tags, `statement_kind`, `anchor_display`, `when`, and exact `state_key`, with exact ID or
  `state_key` matches sorted first). `scope` is `all`, `world`, `game` or `unrecorded` and filters
  facts by delivered scope class (`world` key present vs absent, or missing scope), paging
  by `after` and `limit`. `kind` filters by exact `statement_kind`. `needs_review=true` filters both facts
  and articles by their recorded review flag before paging. Quality totals cover
  the whole export. Articles are bounded, with `articles_omitted`.
- Each record projects its delivered `scope` class (`world` or `game`), bounded non-world
  `scope_axes` (never exposing a world or lineage label), `tags`, `lifecycle_state`,
  `branch_relation`, review flags (`stale_citations`, `needs_review`,
  `unverified_branch`) and typed `links`/`backlinks` (`shadowed_by`, `contradicted_by`),
  plus clock labels (`clock_label` or tagged `prior_clock`) on position markers.
  Facts also project `statement_kind`, `state_key`, `anchor` (the kinematic
  `state_key`), `anchor_display`, `when` (string), `depiction_source_id`, `cited_by_articles`
  and `citation_source_ids`. The response includes `knowledge_schema`, `scope_counts`,
  `tag_counts` (with `tag_counts_omitted`), `statement_kind_counts`, `frame_clocks` for shown citations, and bounded `history`.
  `history.replaced` entries give `reason`, replacement IDs in `by`
  and the recorded `premise` (`ok`, `uncertain` or `stale`) when available.
- `frame_anchor` on facts, `anchor` on articles and `citation_anchors` resolve citations against the run's own steps and
  other admissions in the catalog. A local anchor gives `seq` and `source_id` for a verified frame. A cross-admission
  anchor also identifies the catalog run and session, and reports availability and
  the reason when the frame cannot be served. Anchor resolution uses the [frame verification cache](#recorded-frames).
- `version_chain` combines recorded publications, exports and deliveries. When a
  readable opening export (`delivered-knowledge.json`) records `vN` and no matching
  numbered export (`curator-runner/delivered/vN.json`) exists, `?version=vN` selects
  `initial` and that row carries `vN`'s publication and delivery evidence. Its
  `delivery_status` distinguishes `delivered`, `refused`, `empty_suppressed`,
  `undelivered`, `superseded`, `exported_not_delivered`, `published_only` and
  `trace_only`. The selected
  version's `delivery` projects recorded delta bucket counts and previews.
  A published-only version can be selected without an export. Usage & Claims
  continues to show the run's records at that selection.
- `state_groups` groups the returned facts by `state_key` with replacement history
  and omission counts. `anchor_groups` summarizes matching facts by location anchor.
  `quality` summarizes record, state and review counts and the coverage of `when`.
  Its `default_view` is `articles` if there are articles, then `state` if there are
  state keys, otherwise `facts`.

### The page: Mission Control

The page groups one selected run under **Watch**, **Memory**, **Curator** and
**Diagnostics**, with **All Runs** for Lineage, Compare, Explore, Changes, Failures
and Archive. The compact Mission Control bar keeps control status, run selection,
key run figures and Pause together. URL hashes support deep links to viewer sections.

The control path shows its own frame in full when the viewer is unavailable.
Watch may hide the duplicate only after painting the same capture of the same
session. A new undecoded capture, scrubbing, holding, or leaving the live view
brings the control frame back. Pause targets the live control session.

The spend figures distinguish player (reported charges), live
curator (host-reported session cost) and Sleep consolidation (its own host-reported `spend_usd` and observed RSI Tax, charged to
the shared envelope and never added to the loop subtotal).
Diagnostics shows the player priced subtotal, unpriced count and cache share, and
a costliest requests table. The loop figure identifies its components and marks
partial accounting when records are missing or unsettled.

### Recorded browser entry

The standalone viewer with `--recorded-page` serves the shared spectator page
at `/recorded/` and its allowlisted assets under `/app/` and `/vendor/`. The
page and existing viewer API stay on the same loopback origin. This mode reads
existing evaluation stores and recorded sources and opens Watch. Its
browser code makes viewer requests only. The supervised gateway owns live status,
native captures and Pause. See the [recorded viewer procedure](../operations/start-observe.md#recorded-browser-entry).

### Recorded custodian receipt

`custodian_receipt` projects the verified `campaign-watch-terminal/5` and, when
present, its bound `campaign-receipt/11` when the catalogued directory's current
manifest and terminal agree with the summary's session and source commit (a
verified terminal with no bound receipt still projects its outcome, reason and
`pause_requested`, with custody booleans and `accounting` set to `null`). A
missing, unreadable, unsupported or mismatched source yields `null`. The
projection contains `outcome` (the terminal lifecycle outcome: `completed`,
`orderly_stop`, `paused`, `cancelled_starting`, `failed_pre_actor` or
`failed_post_actor`), `reason`, `pause_requested`, and the custody booleans `normal_native_exit_zero`,
`native_absence_verified`, `deciding_hosts_quiescent` and
`input_authority_revoked`. Unavailable individual facts are `null`. The evaluator's outcome and Pause conditions use their existing
sources. Input acknowledgement, save persistence and wrapper cleanup each require
their own evidence.

`custodian_receipt.accounting` is `null` when receipt accounting is missing or
invalid. When present, the projection gives `reported_usd` (an exact decimal
string), `observed_attempts`, `unreported_attempts` (non-negative integers) and
`complete` (boolean). Diagnostics uses the host trace's figure and this one
where there is no trace, preserves receipt-reported gaps if a partial trace
reports fewer, treats `complete: false` as open, and shows a subtotal and the
unpriced counts when some charges remain unknown. The evaluator's `dollars`
field remains the configured-rate estimate.

### Recorded knowledge and public reports

The `knowledge` route is a pure viewer projection over the selected run. Without
`actor` it returns actor IDs from recorded requests; with `actor` it returns that
actor's request IDs, `events`, `snapshot_status`/`snapshot`, `calls`, `hints`,
`journal_available`, `finishes`, `context` and `outcome`. `request` filters
selection/delivery by its recorded player request IDs and calls by their
request ID; hints and finish claims remain actor-wide. An unknown actor/request is
`404`. `entry` selects an exact ID within the actor's snapshot, not a global store.

- `events` allowlist `knowledge-delivery` and
  `knowledge-undelivered` fields, selected article/fact/index IDs, delivery leads/index
  rows (including row `kind` and bounded article `fact_ids`)
  and original trace line (with `outcome: "undelivered"` rows labelled as attempted
  rather than delivered in the page). An update event also has `outcome`, `previous_version`,
  its coverage marker, its fitted `DELTA_BUCKETS` (`corrections`, `state_changes`, `flag_changes`,
  `added_facts`, `claim_updates`, `article_changes`) and `delta_ids` (older archived updates retain
  `removed_ids` and `added`/`updated`/`removed` rows). Selection, delivery and an explicit read are distinct.
  Missing delivery text or a missing join stays unavailable; proximity proves no use.
- `snapshot_status` is `verified`, `unavailable`, `hash_unavailable` or
  `hash_mismatch`. Entries are served only after the actor's version-matched
  `frozen.json` names this actor/session and its `delivered-knowledge.json` digest
  matches. Current `campaign-run/19` uses `player-host-inputs/9` with
  `delivered-knowledge/7`.
  Missing/mismatched bytes are never presented as the frozen contents.
  The snapshot is the version the actor started with, never one adopted during play.
  Typed snapshots expose only public article/fact fields (including
  scope class, non-world axes, `statement_kind`, `state_key`, `anchor`, `anchor_display`,
  `when`, `depiction_source_id`, `tags`, lifecycle/review flags, typed links/backlinks,
  `citation_source_ids`, coverage, `frame_clocks`, bounded `history` with recorded
  replacement premises, and confirmation markers
  in their recorded units) and support `entry` lookup by ID or `state_key`. It pages `items` with
  `total`, `limit` and `next`. An absent entry is unavailable, not proof of withholding.
  No private full export, withheld-unit file or curator repository is read.
- `calls` expose public intent/cites, knowledge query/read `returned_ids`, status and
  explicit operation/source/step IDs, allowlisted tool-result status/reason/delivery/resolution,
  and original operation status/receipt dispositions. `returned_hits` carries the first
  20 compact `player-knowledge/5` query hits with string IDs in returned order.
  `returned_hits_omitted` counts the rest. Each hit exposes bounded `id`, `kind`,
  `title`, `subject`, `via` (`match`, `hop` or `fuzzy`), `snippet`, `status`,
  `cited_by_articles` and current fact metadata (`statement_kind`, `state_key`, `anchor`,
  `anchor_display`, `when`, `depiction_source_id`).
  Explicit history calls expose the recorded `history.by`, `version`,
  `record_count`, `more` and `outcome`.
  Calls without compact hits have an empty list and zero omitted. Intent, hints and finish
  claims are unverified player reports; SDL delivery and evaluator outcome have
  their separate meanings. No expectation or private reasoning is inferred.
- `anchors` resolve only explicitly recorded source IDs through the existing
  catalog/frame digest verifier, including other catalog runs. Each has `run`,
  `source_id`, `available`, `reason`; missing catalog/source/digest support remains
  unavailable. Citation IDs are not reinterpreted as source IDs. Confirmation tuples
  without source IDs or comparable timestamps provide neither a source link nor an
  absolute age. Publication/coverage recency is not truth or measured curator lag.
- `context` exposes exactness, part count and missing-kind markers through the
  existing request-context reader, without transcript text or reasoning.
  `journal_available: false` is distinct from a readable journal with zero hints.
  Each hint carries `about` (up to 16 fact IDs or state keys) and nullable
  `kind`. `hint_resolutions` lists up to 100 matching editorial outcomes from
  the runner mirror or run session summaries. Editorial outcomes never grant
  authority. Briefing and index rows expose their ID, kind and fact IDs in the
  browser's structured row attributes as well as the delivery text.
- Actor/request lists cap at 500; event/call/hint/finish lists cap at 100. Text fields
  cap at 1,024 characters; identifiers over 512 characters are omitted instead of
  truncated into false identities. Nested body/lead/index/receipt/source lists have
  explicit bounds and omissions. `*_omitted`/`omitted_characters` disclose omitted
  items/characters. The common 4 MiB ceiling still returns `413 response_too_large`;
  select a request or narrower entry/page instead of treating that as empty data.

For a `player_source` call with a `player-source-read/3` result, the call projection
includes `player_alias`, `non_clickable` (true when the source is non-clickable,
false when clickable, or `null` when unrecorded), the recorded `origin` (`current` or
`ancestor`, from `origin.scope`) and the recall provenance: `captured_by` (the
`origin.actor` whose operation captured the frame, never the reader), `captured_op_seq`
(that operation's session order `origin.op_seq`) and `recalled` (true when the result
carried the fixed recall label). The page renders an attributed read as a recalled frame
captured by that actor at that operation in this or an earlier session, and falls back
to the alias only when no provenance was recorded. It labels clickability when recorded.
Exact `tail-notice` lines stay in restricted plan audit telemetry and are not projected. The separate
`anchors` array resolves a real source ID against its catalog admission and
reports whether the verified frame is available. An alias alone cannot supply a
frame link.

### Recorded curator results

The *Curator results* source reads only operator-configured result files. Repeat
`--curator-results LABEL=FILE` on the supervisor or standalone viewer CLI to select
existing `gate.jsonl` files or immutable snapshots. Labels are unique, match
`[A-Za-z0-9][A-Za-z0-9_.-]{0,127}` and are the only source selectors exposed to the
browser. The default has no sources. A label is operator-supplied identity, not
verification of game/fork identity or a link to a player run. The supervisor forwards
these arguments only to its unsupervised viewer child; they grant no input authority.

The result sources route pages `items: [{label}]` with
`total`, `next` and `limit`. The results route requires a configured `source` and
returns that label, `source_status`, `snapshot`, `items`, `total`, `next` and `limit`:

- `source_status` is `available`, `empty`, `missing`, `unreadable`, `too_large`,
  `unsupported` or `malformed`. A readable empty source differs from an absent one.
  Unsupported/mixed schemas, malformed JSON or a partial tail produce no result rows.
  A valid result whose status is `unknown` belongs to an `available` source.
- A successful read identifies its exact bytes with `snapshot: {sha256, bytes}`.
  The reader reads at most `MAX_JSON_FILE_BYTES + 1` (16 MiB plus one byte); excess
  is `too_large`, never a complete truncated journal. Regular result files are read
  without a writer lock, repository access, Git execution or a persistent history.
- `after > 0` requires the snapshot digest. A changed digest returns `409
  source_changed`; the page resets visibly instead of combining different reads.
  Bad paging/digests are `400`; an unknown configured-source label is `404`.
  The existing response ceiling remains `413 response_too_large`.
- Rows preserve journal order with an `index`, exact `operation_id`, `operation`,
  `status`, `base_version`, `restored_from`, `version`, `submission`, `session` and
  bounded `diagnostics`. When the gate records draft IDs, `from_drafts` lists the first
  100 in recorded order and `from_drafts_omitted` counts any excess. The same fields
  appear on session verdict rows. Only the exact [`curator-gate/3`](curator.md#gate-result-curator-gate3)
  shape and its operation, status and null conventions are accepted, with no alias or
  historical converter.
- Text, identifiers and lists use the existing bounded omission conventions. An overlong
  identifier is omitted, never shortened into another ID. Whole free-form references and
  diagnostics containing `/` or `\` are withheld as path-like detail, with
  `path_details_omitted` and identifier omission metadata. This also hides benign text
  with separators; the source stays available for local inspection.
- A row reports what the gate recorded. It shows neither semantic verification nor the
  repository's present head, and no delivery or use. Restore, unchanged and submission
  results stay distinct, null and unknown versions stay explicit, and nothing else is
  inferred: no time, pass rate, lag, age, health value or run.

The reader serves no raw paths, briefs, transcripts, submission bodies, drafts,
credentials or arbitrary repository files. It writes nothing, imports no curator runtime
and sends nothing to the player or curator. The page provides source selection,
result rows and detail with escaped content and keyboard controls. It reads no submission
text, draft contents or current draft states. A source change resets a stale selection; the control frame and Pause continue
on their own path. Fixture and rendered checks establish this reader's behavior only.

### Recorded curator sessions

Repeat `--curator-sessions LABEL=FILE` on the supervisor or standalone viewer to
configure individual current `close-out.json` receipts. The browser selects only
operator-supplied aliases, with the same label, bounded regular-file read, paging,
source status and snapshot rules as recorded results. JSON does not require a final
newline. A source change requires a fresh snapshot; no receipt is associated with a
run or a separate result journal. The reader accepts the current close-out object,
terminal curator-session `container-manifest/1` and current `curator-gate/3` results;
unsupported metadata and records yield no partial projection.
Required close-out lifecycle fields and prepared-session metadata must be present;
the producer's minimal preparation-abort receipt remains valid. Restricted windows
start at one and end no earlier than their first step.

The session route returns `header` and `drafts` alongside the paged result `items`.
The allowlisted header records inputs, pinned versions and digests, configured limits,
terminal lifecycle, resource measurements, `published_after` and bounded
`hint_resolutions` and `delayed_outcomes`; absent values are
unavailable. A USD cap is not measured spend, and wall timestamps do not represent
game time or live custody. Identifiers and free text use bounded path-like omission;
no host configuration, repository path or raw manifest is returned. `drafts: null`
means no collection report was recorded; a report with empty lists is distinct. These
collection events are historical, not current draft states or complete promotion
history. Empty verdicts establish no result, not zero publications or acceptance.
The reader uses no producer lock, writes no records and makes no Git or provider call.

### Curator drafts

Repeat `--curator-drafts LABEL=DIR` on the supervisor or standalone viewer to
configure curator state directories. Labels follow the [result-source rules](#recorded-curator-results)
and the supervisor forwards the arguments only to the viewer. The source list exposes
labels with `items`, `total`, `next` and `limit`. Drafts and gate records are separate
operator-selected views, independent of delivered knowledge and run selection.

The viewer reads only `drafts/<draft_id>/manifest.json` and
`drafts-archive/<draft_id>/manifest.json` beneath the configured directory. It opens
the configured directory and its entries without following symlinks, reads at most
16 MiB plus one byte per manifest, and uses no producer lock. It accepts
`container-manifest/1` for curator-owned drafts whose ID matches the directory name
and whose lifecycle state matches the bucket.

The response includes `source`, `source_status`, `snapshot`, `items`, `total`, `next`
and `limit`. Items are ordered by directory bucket and draft ID. Each item exposes
`id`, `bucket` (`active` or `archived`), `state` (`open`, `stale`, `promoted` or
`abandoned`), `untouched_sessions`, `created_by_session`, `last_touched_session`,
nullable `promoted_by_session`, `sessions`, `max_bytes` and `retention_policy`.
Text omits path-like or oversized values. `sessions` uses the bounded list shape
`{items, omitted, values_omitted}`. Draft bodies and raw manifest metadata stay private.

- `available` means valid manifests were read. `empty` means the readable directory
  had no manifests. `missing` means the configured directory is absent. `unreadable`
  covers directory or manifest I/O failures and symlinks refused along the read path.
  Oversized manifests are `too_large`, invalid JSON is `malformed`, and invalid schema,
  identity, lifecycle or metadata is `unsupported`. Failure statuses return no rows.
- `snapshot` is `null` for `missing` and `unreadable`. Otherwise its `sha256` hashes the
  sorted `(directory bucket, draft ID, manifest SHA-256, bytes read)` entries as compact
  JSON lines, and `bytes` sums manifest bytes read. An oversized manifest contributes
  only its bounded prefix to this fingerprint. Draft body changes do not affect it.
- Bad paging or digests return `400`. `after > 0` requires a `snapshot` digest.
  An unknown label returns `404 unknown_source` and a changed digest returns
  `409 source_changed`. The page offers a refresh from the first page.

### Curator runner status

The `runner` object from `GET /api/view/run/<run>/curator` reads the selected run's
`curator-runner/status.json` per request. Only the live run can fall back to the file
named by `--curator-runner-status FILE`, and only when its own status is missing.
The supervisor passes the live package's own status file when it starts a runner.
The runner replaces it atomically at polls and session boundaries. The file records
the curator's progress. Exports and actual deliveries are recorded separately in
[delivered knowledge](#delivered-knowledge) and the [story feed](#story-feed).

The reader returns `source_status` (`available`, `not_configured`, `other_run`, `missing`,
`unreadable`, `too_large`, `empty`, `malformed` or `unsupported`), `snapshot`
(`sha256` and `bytes` when available), `read_wall` and `status`. When the file
is unavailable, `status` is null. For a readable status, `status.status_schema`
projects the producer's `schema` field. Current files use
[`curator-runner-status/3`](curator.md#live-runner-status); older status schemas
are rejected as `unsupported`.

The projection includes `status_schema`, `session`, `state`, `updated_wall`,
`ended_wall` (omitted by `status.json` even when the runner ends and therefore
projected as `"unknown"` on live status, whereas poll rows and examined end rows
carry real `ended_wall` values), `covered_prefix` (`settled_through`, `end`,
`restore`), `examined_ops`, `unconfirmed_ops`, `unexamined_ops`,
`latest_version`, `publication_count`, `baseline_published`, `drain`, `hygiene`
(`state`, `last_version`, `pending_count`), and `rate_breaker` (`state`,
`failures`, `open_until_wall`). Explicit producer nulls stay `null`, while
missing or mistyped fields become `"unknown"`. Any string longer than `512`
characters or containing `/` or `\` is withheld as `null`, and its containing
object carries `omitted_characters` mapping withheld field names to original
character counts. Across the UI, the runner card renders state and
`examined_ops` / `unexamined_ops`, the Spend & tier card renders session-derived
spend and deferrals, the Hygiene health card renders `hygiene` (`state`,
`last_version`, `pending_count`, where `state` includes `cooldown` and `half-open`), hygiene failure totals and `rate_breaker`
(`state` and consecutive ingestion failures), and the full runner detail in run
records renders `baseline_published` alongside the runner status fields.

The Curator page also receives `latest_poll` with `source_status` and `status`.
It reads the last complete `curator-runner-poll/4` row from a bounded suffix of
the selected run's poll ledger and reports other poll schemas as `unsupported`.
It projects the poll ID, decision and
coverage delivery timestamps described in the [curator contract](curator.md#live-runner-status).
The Runner status disclosure shows these values. Session rows expose `poll_id`
when their matching `curator-runner-examined/3` start is in the bounded examined
suffix. The hint ledger view shows the latest outcome per hint. For `open` and
`deferred`, it renders the bounded excerpt as a quotation with world and source IDs.

### Run curator sessions

The viewer stat-caches compact rows for the selected run's
`curator-runner/sessions/<group>/<label>/summary.json` files. The curator response returns up to
500 recent rows in `sessions`, with `sessions_omitted`, `spend` and `sleep_consolidation`
(including `stale_records` when recorded). Compact rows give the stable `<group>:<label>` `key`, `summary_present`
(whether a readable, nonempty `summary.json` object is present),
recorded session kind, coverage window, `cost_usd` and `settled` (as
[`curator_spend`](#trace-and-spend-sources) defines them), `requested_service_tier`,
`applied_service_tiers`, nullable `escalation_reason`, deferrals, the summary's HTTP
`model_status`, verdict counts and draft counts. `flex_deferred` identifies a terminal capacity
deferral with no published or unknown verdict. When a session summary omits its
kind, the generated window and hygiene labels identify those session kinds.
Sealed hygiene sessions that exhaust requests count toward the failure total
when validation rejects current submission bytes or the gate rejects or cannot
confirm a validated submission.
The viewer withholds host paths.

The `hint_resolutions` and `delayed_outcomes` projections read the run's
`curator-runner/hint-resolutions.jsonl` and `curator-runner/delayed-outcomes.json`
without a producer lock. Each reports `source_status`, `items`, `total` and
`omitted`. The former counts each latest editorial outcome. The latter counts
open questions and resolved, dismissed and expired entries in the retained
history. Missing mirrors can fall back to bounded session summaries, which
provide queue counts without queue rows. The `#cur-hints` disclosure shows
both projections. Actor reports show the editorial outcome beside the hint.

`gate_verdicts` selects configured `gate.jsonl` rows whose `session` belongs to
this run. `drafts` selects drafts associated with those same session IDs through
recorded session provenance, creation, last touch or promotion. The viewer takes
the IDs from the run's session summaries and examined runner entries. Each result
has `filtered_to_run`, `total_lineage`, `items`, `total` and `omitted`.
The run also reports `session_verdicts` and `session_drafts` (created, renewed
and refused actions) from all session summaries, including sessions outside the
display cap. The page uses these counts for a panel whose source is unconfigured.
The full configured lineage sources are available at `/api/view/curator-sources/*`.

`GET /api/view/run/<run>/curator/session/<session_id>` accepts the recorded session
ID, `<group>:<label>` or a session label within the run. It returns `session` with
bounded tokens, tool calls, sandbox disposition, errors, refusals, verdicts, draft
events, the session's editorial rows and delayed-outcome counts, the spend broker's recorded `broker_refusals` codes and the same tier and
escalation fields as the list, all from that session's `summary.json`.
The drawer shows recorded draft identifiers and
links published verdict versions to Memory. `session.response_errors` contains the
classified `code` and `type` of structured errors in the session summary, including
stream errors within an HTTP 200 response; the classification withholds the response
body and error message. Host paths are withheld.

<a id="spectator-frame-spectator-frame1"></a>

### Archive

The Archive page shows the tracked container inventory and forgetting probes.
The container and probe roots default to `data/containers` and
`data/evaluation/probes`. Tests can override them with `create_app(frame_sources=)`.
The viewer's run routes read current `campaign-run/19` sessions. Explicit offline
tools use [the historical readers](measurement-tools.md#trace-projection) to inspect
indexed sealed runs.

- **Containers.** Every `data/containers/*.json` index (`container-index/1`), each manifest
  checked with `harness.trace.sidecar.validate`. The list pages like the run list: `items`
  (`id`, `kind`, `owner_role`, `lifecycle_state`, `retention_policy`, `evidence_study`,
  `index_study`), `total`, `kinds`. The detail route returns `container` (the manifest
  unchanged) and `index_study`; an unknown ID is `404 unknown_container`. An invalid
  manifest, index or repeated ID refuses the routes with `500 invalid_container` or
  `bad_data_file`; the inventory never lists a manifest that does not validate. Age is not
  reported, because a sealed manifest records no creation time.
- **Episodes.** `lineages`, one per `data/evaluation/probe-episodes/*/episodes.json`
  (`probe-episodes/2`, validated by `harness.evaluation.core.probes.episodes`), followed by
  the sealed `probe-episodes/1` lineages the isolated historical reader
  (`python -m harness.historical.probes --out FILE`) decoded into the file
  `--sealed-episodes FILE` names. The viewer never decodes `/1` itself.
  - **Each lineage** has `lineage`, `study`, `note`, `source` and its `episodes`.
  - **Each episode** has `id`, `title`, `fact`, `record` (a memory record ID prefix or null)
    and `lost_at`. It also has `probe` (`boundary`, `failing`, `costly`, and `annotation`,
    which is `blinded` or `adjudicated`), and the anchors `observed`, `needed` and
    `acted_without` (null when not recorded).
  - **Each anchor** has the recorded `run`, `actor`, `frame` and `text`, plus `source_id`
    (the frame), `container` (the manifest describing the frame's session, or null),
    `available`, `availability` (`retained`, `evicted` or `missing`) and `reason`.
  - **`run`** is the catalog run name for the frame's session. An anchor without a frame,
    or whose session is absent from the catalog, keeps its recorded run name.
  - **`available`** is true only when `/api/view/run/<run>/frame/<source_id>` would serve
    that frame now. Otherwise `reason` is one of:
    - `no_frame`;
    - `run_not_in_catalog`;
    - `ambiguous_run`: another session's run has the same name, and that route resolves the
      name to it;
    - that route's own error code. An unreadable store gives `record_unavailable` for that
      anchor rather than failing the route.

  The page opens anchors through the per-run views; frames are served only by that route.
  Anchor checks reuse the [frame verification cache](#recorded-frames).

The gateway forwards only the statuses listed under
[Control path and viewer](#control-path-and-viewer), so a `500` from these
routes reaches the page as "viewer unavailable".

## Pause conditions

The viewer computes these for the live run. They inform the owner and gate nothing.
Each has a value, a threshold, `met`, and the dollars per minute that continuing costs.

| Condition | Met when |
| --- | --- |
| Feed alive | No new operation for 300 s |
| Custody healthy | Any partial or unknown receipt, or a custody stop |
| Not looping | 30 or more decisions without `in_play` while game time does not advance |
| Spend inside allowance | Spend so far, or the one-hour projection, exceeds the run's spend allowance. Spend here is the configured-rate estimate, so it informs and is not the host's counted total |
| Not dead and still spending | A death event followed by further requests |

Game state (vitals, threat) is information only and never a Pause condition.

**Pause.** The gateway handles the operator's reason and stops automation independently of
the viewer under the [operator Pause contract](computer-control.md#passive-spectator-reads-and-operator-pause).
