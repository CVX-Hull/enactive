---
owner: lead
review_trigger: Changes to tools/run_ledger.py, evaluate-table in tools/evaluate.py or the dev-run and run-metrics schemas
status: active
---

# Run ledger and metrics snapshot

This contract covers the tracked development-run ledger, the metrics snapshot and the tables rendered from them.

## Tracked run ledger and metrics snapshot

Development-run quantities live as data in git, and pages render them or cite them
(S-EVIDENCE). Both files hold no local paths, ports or secrets.

| File | Format | Written by |
| --- | --- | --- |
| `runs.jsonl` | One [`dev-run/4`](../../schemas/dev-run.schema.json) row per admission with run identity, nullable experiment labels, outcome, wall seconds and receipt accounting when available | `tools/run_ledger.py record`, from the `campaign-run/20` manifest, verified terminal and any bound `campaign-receipt/11` |
| `run-metrics.jsonl` | One [`run-metrics/2`](../../schemas/run-metrics.schema.json) row per session and evaluator core and binding version: the headline metric values, copied verbatim from the evaluation record | `tools/evaluate.py evaluate-table RECORDS --snapshot data/evaluation/run-metrics.jsonl` |

- **Origin.** The run name is the package directory's name (a bounded identifier matching
  `^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$` in both `tools/campaign_package.py` and the ledger
  schema, with the payload name `run` additionally reserved by `tools/campaign_package.py`),
  or the bundle's name (also capped at 80 characters in `tools/evidence.py`) for a sealed
  `<bundle>/run`. The study's short label
  defaults to the run name. `arm` and `start` are always `null`: experiment overlays are retired,
  and a manifest whose `experiment_overlay` is not `null` is refused. See
  [evaluation records](evaluation-record.md#inputs).
- **Accounting.** Every bound `campaign-receipt/11` must include a `spend` key carrying either
  a closed spend object (`{reported_usd, observed_attempts, unreported_attempts, complete}`)
  or `null`. When `spend` is an object, `accounting_basis` is `receipt`: `provider_usd`
  copies `reported_usd` as a canonical decimal string, `attempts` copies `observed_attempts`,
  `unreported_attempts` copies `unreported_attempts`, and `spend_complete` copies `complete`.
  `spend_usd` equals `provider_usd` when reconciliation is complete and
  `unreported_attempts == 0`; otherwise `spend_usd` is `null` (preserving `provider_usd` as
  the lower bound) and strict `totals` withholds admission (`headroom_usd: null`, `admit: false`).
  When no receipt exists or `spend` is `null`, all five accounting fields are `null`:
  `accounting_basis` is `terminal-only` only for pre-actor endings (`failed_pre_actor`,
  `cancelled_starting`) with no driver receipt, and `unaccounted` whenever an actor may have
  incurred charges (which also withholds admission in strict `totals`). Rolling multi-lane spend
  accounting lives in `spend-authorization/4` and `tools/spend_broker.py`.
  See the [campaign procedure](../operations/campaign-run.md#start-and-close).
- **Historical rows.** The `192` rows recorded as `dev-run/3`, and their `run-metrics/1`
  rows, are kept untouched in `data/evaluation/runs-historical-v3.jsonl` and
  `data/evaluation/run-metrics-historical-v1.jsonl`, read only through
  `tools/evaluate.py --historical` and `harness/historical/`. The live files start fresh.
- **Rejection.** A row without `schema: dev-run/4`, a schema violation (a label is required),
  a repeated study and run, a repeated session, or an
  inconsistent spend split is an error naming the line. `record` refuses a package whose
  study and run, or whose session under any run name, is already recorded, before it
  writes anything. Snapshot rows are validated against
  their schema when read and before they are written.
- **Generated tables.** A `<!-- evaluate-table study=N [lineage=L] core=C binding=ID:V -->` …
  `<!-- /evaluate-table -->` block is the table of the snapshot rows for that study (and
  lineage), joined to the ledger on session, at those versions. Markers are whole lines and
  blocks do not nest; mismatched or malformed markers are an error before anything is
  written. `evaluate-table … --write` regenerates the blocks, and the fast checks run
  `--check`, which fails on a stale block. A table whose rows carry `mode.ui_share`
  (core 3) adds `UI` and `Interruptions` columns after `Out of play`; a table of earlier
  rows keeps its columns.
- **One numeric record.** The ledger is the one numeric record of a run. A dated record
  presents numbers through generated tables or by citing the ledger, and keeps no second
  hand-typed copy of attempts, spend or duration. `run_ledger check`, part of the fast
  checks, validates every ledger row; it reads no document. Four study records keep
  hand-scored tables (the [development loop](../acceptance/2026-11-06-development-loop.md),
  the [long-horizon arm](../acceptance/2026-11-07-long-horizon-382.md), the
  [seven-day lineage](../acceptance/2026-11-07-seven-day-397.md) and the
  [added held-out lineage](../acceptance/2026-11-09-held-out-lineage-522.md)); those tables
  are never rewritten (ADR008) and are not checked.


## Conservative continuation

`totals --study ISSUE --envelope USD --spend-ledger PATH` reads one
`spend-authorization/4` envelope and its holds from a read-only SQLite snapshot.
The envelope limit must match `--envelope`, and the envelope supplies the finish
reserve. Pass `--finish-reserve USD` to verify it against an independently
specified reserve, `--min-finish-reserve USD` to require
`remaining_finish_reserve_usd >= max(USD, largest_prior_finish_spend_usd)`, and
`--min-remaining-seconds SECONDS` to require `remaining_seconds > SECONDS`
(otherwise expiry requires `remaining_seconds > 0`). The envelope must be
unexpired and unrevoked, with zero active holds. Every incomplete admission must
have a player hold for its session in that envelope.

For each session, count exact settled amounts across all lanes, using the
receipt provider subtotal as a lower bound on the player lane, then add unresolved exposure.
Each `missing_usage` hold contributes `max(0, hold_usd - settled_usd)` to
`conservative_exposure_usd`, the same outstanding amount that live admission
reserves. A recovered dispatched orphan therefore retains its full hold ceiling.
An unsent release or a verified pre-output Flex refusal (`capacity_deferred`)
contributes zero spend and zero exposure. An error stream with provider-reported
cost retains the largest usable reported charge.

Sum the session amounts for conservative tracked
spend. Subtract it, twice the largest conservative session amount and the remaining
finish reserve from the envelope to get `conservative_headroom_usd`. Remaining
reserve is the configured reserve minus settled finish-up spend and unresolved
finish-up exposure, floored at zero.
The check admits at zero or positive conservative headroom once all envelope,
session, reserve-sufficiency and time-margin checks pass. Failed envelope,
reserve, time or session checks return null conservative headroom and `admit: false`.

This check preserves the original receipt totals, including
`accounting_complete: false`, `unreported_attempts` and null receipt headroom
when receipt accounting is incomplete. Without `--spend-ledger`, the strict
receipt rule governs admission.

Use `harness.historical.spend.read_spend_ledger` to inspect a frozen
`spend-authorization/3` SQLite snapshot. Continuation and live broker admission
require `spend-authorization/4`.
