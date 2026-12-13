---
owner: maintainer
review_trigger: Responsibility, supported behavior, interfaces or qualification change
status: active
---

# Coordinated migration

The [computer/player contract](../contracts/computer-control.md) is the current
production boundary. Unsupported formats and versions refuse before effects; there
is no compatibility shim, alternate backend or automatic reader.
The [computer-control boundary decision](../decisions/006-computer-control-boundary.md)
explains the rationale.

Before changing a deployment:

1. Close writers and verify exact owned native/host/MCP cleanup. Never migrate under a live actor/game.
2. Preserve original saves, SQLite/JSON/PNG, configuration, source checkpoint and binary bytes as inert evidence. Keep failed/abandoned chains intact.
3. Select current coherent source, current adapter/native bytes and normal project-local input settings. Freeze a fresh explicit `campaign-run/19` package under `.runtime/computer-sessions/`.
4. Use a fresh `computer-session/2` store and launch marker. A selected partial directory refuses even with no DB; do not delete markers to rearm it.
5. Select a `player-journal/3` store (`user_version=3`); a supported journal can span fresh native-child sessions. Unsupported or unrecognized nonempty stores are refused before native launch without conversion.
6. Requalify the affected native/gameplay boundary. Earlier test/demo results remain bound to their source and cannot qualify the replacement.

The cap-free continuous-play contracts deploy together: the player host, the spend
broker, the curator host and runner, the lineage lifecycle and the evaluator. Start a
fresh world, a fresh curator repository at `v0`, a fresh journal, an empty plan and a fresh
lineage. Preserve the previous stores and draws as sealed evidence. Build new exports and
`withholding-study-draw/2` draws through the
[knowledge export procedure](campaign-run.md#freeze-delivered-knowledge).

| Surface | Live versions |
| --- | --- |
| Admission and host | `campaign-run/19`, `player-host/19` with telemetry 19, `player-host-inputs/8` |
| Lineage, spend and finish-up | `lineage-head/3`, `lineage-config/2`, `operational-notes-head/1`, `spend-authorization/3` (rolling envelope held by the supervisor-owned `tools/spend_broker.py`), `finish-up-request/1` |
| Working state and Resume | `player-working-state/5` |
| Curator store and submissions | `curator-knowledge/7`, `curator-fact/8`, `curator-submission/5`, `curator-gate/3`, `operational-notes/2`, `sleep-consolidation/2` |
| Curator host and runner | `curator-window-store/1`, `curator-host/3`, `curator-runner-config/5`, `curator-drain-request/2`, `curator-runner-status/3`, `curator-runner-poll/4`, `curator-runner-examined/3` |
| Delivery and reads | `delivered-knowledge/7`, `player-knowledge/5`, `player-source-index/2`, `player-source-read/2`, `knowledge-update-entry/1`, `coverage-update-entry/1` |
| Editorial state | `player-hint/2`, `hint-resolution/2`, `curator-hint-resolutions/1`, `delayed-outcome-queue/1` |
| Computer boundary | `computer-session/2`, `computer-request/4`, `computer-operation/2`, `computer-start/2`, `computer-ready/2`, `computer-status/3`, `player-journal/3` |
| Closure and spectator | `campaign-receipt/11`, `player-driver/11`, `campaign-watch-start/5`, `campaign-watch-terminal/5`, `spectator-view/16`, `trace-projection/4` |
| Evaluation records | `dev-run/4`, `run-metrics/2`, `probe-episodes/2` |
| Actor projection | `player-computer-result/2`, `player-computer-operation/2`, `player-error/2`, `player-transport/2` |

Start Sleep with a fresh `sleep-state.sqlite3` per session. Preserve the retired JSON
state and older gate journals as evidence. The runner needs a fresh read model so
it can index the current actor logs from their original contents.

Use `--working-state` and `--working-state-out` for live host invocation.
The [Resume procedure](campaign-run.md#clean-stop-resume) requires exact
receipt-bound plan bytes. It removes `--allow-telemetry-agenda-fallback`.
Resume and lineage advance require `player-working-state/5`. Resume also validates
`curator-runner-config/5` (without `demand_steps`) and refuses frozen `/4` curator configs
before launch. Start a fresh lineage for older checkpoints and inspect their sealed
sessions through the read-only historical readers.
Isolated read-only [historical readers](../contracts/evaluation-record.md#implementation-rules)
(`harness/historical/`, invoked via `tools/evaluate.py --historical`)
accept only individually indexed sessions with their exact version tuples, including
sealed `player-journal/2` (`player-hint/1`) for the bound terminal and
Attempt 4 archives, frozen `player-working-state/4` plans for the three indexed
post-continuity sessions, and the six pre-Wave 2 `campaign-run/14` sessions and the nine `campaign-run/15` sessions
(seven Wave 2, one Wave 4, one Wave 6), with their sealed `player-host/13` and `/14`
traces, `computer-session/1` stores, `curator-runner-status/2` and `curator-runner-poll/1`
schedules. The 192 historical `dev-run/3` rows and their `run-metrics/1` rows are kept
untouched as `data/evaluation/runs-historical-v3.jsonl` and
`data/evaluation/run-metrics-historical-v1.jsonl`; the live ledger and metrics start fresh.
Live evaluation, trace projection, viewer, Resume, Sleep, ancestor discovery and curator
ingestion require current formats only and never read `archive-sessions.json`. For reads of
preserved evidence outside the index, use the original source and readers. Native wire,
`computer-source/1` and computer-session storage keep their independent versions.

Upstream saves are unchanged. Load them only through visible ordinary application
controls; the player judges identity/continuity from observations. The harness
certifies no save and imports no hidden game facts.

To go back, check out the earlier source after all writers close and start from
fresh stores as above. Never mix old and new readers, replay uncertain input or
renew the original run. Setup build manifests have their own version; unsupported
manifests are refused rather than converted
([Setup](../setup.md#build-metadata-migration)).

## Lineage checkpoints

There is no conversion of an older checkpoint. `python -m tools.lineage_head key --world W
--lineage L` prints a lineage's key. A lineage starts from a fresh `lineage-config/2` and
`lineage-head/3` under `.runtime/lineages/<key>/`, and the head moves by one compare-and-swap
per clean closeout (`advance_on_closeout`), only from a sealed `completed` or `orderly_stop`
terminal whose receipt, plan, knowledge and operational-notes tips verify. A head, receipt
(`campaign-receipt/8` and older), driver (`player-driver/8` and older) or manifest
(`campaign-run/16` and older) of a retired version is refused, never converted or upgraded.
Unsettled attached spend, unresolved delivery, missing checkpoint evidence or a hash mismatch
blocks the advance. Native saves and sealed evidence retain their original bytes. Resume reads
the head under the shared preparation lock; see the
[Resume procedure](campaign-run.md#clean-stop-resume).

[Operations index](../runbook.md).
