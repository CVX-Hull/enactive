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
3. Select current coherent source, current adapter/native bytes and normal project-local input settings. Freeze a fresh explicit `campaign-run/16` package under `.runtime/computer-sessions/`.
4. Use a fresh `computer-session/1` store and launch marker. A selected partial directory refuses even with no DB; do not delete markers to rearm it.
5. Select a `player-journal/1` store (`user_version=1`); a supported journal can span fresh native-child sessions. Unsupported or unrecognized nonempty stores are refused before native launch without conversion.
6. Requalify the affected native/gameplay boundary. Earlier test/demo results remain bound to their source and cannot qualify the replacement.

Wave 2 deploys the player host and temporal knowledge producer together. Start
a fresh world, a fresh curator repository at `v0`, a fresh journal and an
empty Board. Preserve the previous stores and draws as sealed evidence. Build
new exports and `withholding-study-draw/2` draws through the
[knowledge export procedure](campaign-run.md#freeze-delivered-knowledge).

| Surface | Live versions |
| --- | --- |
| Admission and host | `campaign-run/16`, `player-host/14` with telemetry 14, `player-host-inputs/6` |
| Strategic Board and Resume | `player-working-state/1`, `player-working-state-provenance/1`, `lineage-head/1`, `spend-authorization/1` |
| Curator store and submissions | `curator-knowledge/6`, `curator-fact/7`, `curator-submission/4`, `curator-gate/2`, `operational-notes/1`, `sleep-consolidation/1` |
| Delivery and reads | `delivered-knowledge/5`, `player-knowledge/5`, `player-source-index/1`, `player-source-read/2`, `knowledge-update-entry/1`, `coverage-update-entry/1` |
| Closure and spectator | `campaign-receipt/8`, `player-driver/8`, `campaign-watch-terminal/4`, `spectator-view/6`, `computer-status/2` |
| Actor projection | `player-computer-result/2`, `player-computer-operation/1`, `player-error/2`, `player-transport/2` |

Use `--working-state` and `--working-state-out` for live host invocation.
The [Resume procedure](campaign-run.md#clean-stop-resume) requires exact
receipt-bound Board bytes. It removes `--allow-telemetry-agenda-fallback`.
Offline evaluator and spectator [archive readers](../contracts/evaluation-record.md#implementation-rules)
accept only individually indexed sessions with their exact version tuples, including
the six pre-Wave 2 `campaign-run/14` sessions and the nine `campaign-run/15` sessions
(seven Wave 2, one Wave 4, one Wave 6); [trace projection](../contracts/measurement-tools.md#trace-projection)
has its own admission and manifest-version rules. Live Resume, ancestor discovery and
curator ingestion require the current formats. For evaluator and spectator reads of
preserved evidence outside the index, use the original source and readers. Native wire, canonical
`computer-operation/1`, `computer-source/1` and computer-session storage keep
their independent versions.

Upstream saves are unchanged. Load them only through visible ordinary application
controls; the player judges identity/continuity from observations. The harness
certifies no save and imports no hidden game facts.

To go back, check out the earlier source after all writers close and start from
fresh stores as above. Never mix old and new readers, replay uncertain input or
renew the original run. Setup build manifests have their own version; unsupported
manifests are refused rather than converted
([Setup](../setup.md#build-metadata-migration)).

## Convert a lineage checkpoint

With all affected writers closed, run `python -m tools.lineage_head convert --run
RUN` against a selected retained current-format (`campaign-run/16`) predecessor to
create its first lineage head. Add `--knowledge-root ROOT` to pin the verified
publication, and `--archive-refusal` to record a failed check in the lineage's
archive directory. The immutable snapshots and their digest links remain available
for inspection.

The command verifies the sealed terminal and receipt, final Board and provenance,
retained source index and closed source store, and the current userdir inventory
under the shared preparation lock. Unsettled attached spend, unresolved delivery,
missing checkpoint evidence or a hash mismatch blocks head creation. Native saves
and sealed evidence retain their original bytes. *(Existing legacy cleanup gap:
`tools/lineage_head.py convert` currently also still accepts retained
`campaign-run/15` predecessors—including under `--relocate` when the head carries
current contract pins—and upgrades an existing head's older supporting contracts
offline; that standing old-format conversion and relocation path does not conform to
[S-MIGRATION](../standards/migration.md)'s one-off conversion rule and is distinct
from current-format head creation and relocation.)*

When a live source root has been removed after sealing, relocating a current head
uses its session ID to find the indexed copy at `.runtime/evidence/BUNDLE/run` and
verifies the indexed SHA-256 manifest and retained image hashes. For a current head,
use `python -m tools.lineage_head convert --relocate --run RUN` with the sealed copy
of the last clean run, or the same run if only ancestor roots moved. Use the head's
existing persistence mode. Relocation requires the same session, manifest, receipt,
watch terminal, Board, and checkpoint inventory. The head advances one generation
and one sequence in a single compare-and-swap.

[Operations index](../runbook.md).
