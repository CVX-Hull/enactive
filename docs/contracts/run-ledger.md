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
| `runs.jsonl` | One [`dev-run/4`](../../schemas/dev-run.schema.json) row per admission: study issue, run (the package directory's name, or for a sealed bundle's `<bundle>/run` the bundle's name, as in [evaluation records](evaluation-record.md#inputs)), label (the run's short name in its study's dated record; by default the run), arm, start, lineage, session, source commit, UTC end, receipt outcome, observed attempts for current runs, wall seconds, and spend as decimal strings | `tools/run_ledger.py record`, from the package's `campaign-run/17` manifest and `campaign-receipt/9` alone |
| `run-metrics.jsonl` | One [`run-metrics/2`](../../schemas/run-metrics.schema.json) row per session and evaluator core and binding version: the headline metric values, copied verbatim from the evaluation record | `tools/evaluate.py evaluate-table RECORDS --snapshot data/evaluation/run-metrics.jsonl` |

- **Origin.** `record` accepts the current `campaign-run/17` and `campaign-receipt/9`
  pair, or a verified terminal without a receipt. It copies the receipt's settled spend
  (`spend_usd`), the provider-reported subtotal (`provider_usd`) and observed attempts, as
  canonical decimal USD. `accounting_basis` is `broker` for a row with a receipt and
  `terminal-only` for one without. A provider subtotal cannot exceed the recorded spend, and
  one without recorded spend is an error. The row carries no admission label and no
  planning or per-attempt unpriced amounts: the rolling envelope has no per-admission
  slices. See the [campaign procedure](../operations/campaign-run.md#start-and-close).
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
