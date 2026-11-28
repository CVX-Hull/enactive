---
owner: lead
status: active
scope: 'Approved design for terminal Emergency Pause, CLI Request finish-up, and clean-stop CLI Resume across continuous play; runtime implementation is tracked in #1073'
review_trigger: 'Issue #1073 implements the CLI Request finish-up and Resume builder, or the campaign-run/14, player-host/13, or computer-control contracts change'
---

# Operator Pause and Resume continuation

## At a glance

- **Question.** How does an operator stop continuous long-horizon play and later resume cleanly—carrying over curated knowledge and `player_agenda`—without weakening `C-RUNTIME`, `C-SPEND`, ADR 008 spectator isolation, or `P-GENERALITY`?
- **Approved design.** Split emergency termination from planned stopping cleanly ([28 November 2026 decision](../decisions/owner-decisions.md#operator-pause-kill-and-clean-resume-1057)):
  1. **Emergency Pause (`POST /api/pause`) is a terminal kill.** Its immediate guarantee is the permanent mechanical dispatch fence; supervision then tears down, closes the owned game process, and retains evidence for inspection. There is no manual save window, no autosave recovery, and no same-lineage Resume after an Emergency Pause.
  2. **Planned Stop → Clean Resume is CLI-only and always launches a fresh admission.** A CLI command writes a one-shot request file (`operator-stop-request/1`) polled by the driver to trigger the existing `player-control/1` `orderly_stop` (`trigger: "operator"`). After clean quiescence, a CLI Resume builder verifies positive clean-stop eligibility, latest-lineage continuity, and lock-bound `userdir-fingerprint/1`, exports verified knowledge, builds a fail-closed `player-source-index/1`, carries provenance-labelled `agenda-final.json`, and packages a fresh `campaign-run/14` admission.
- **Current enforced behavior.** None of the new CLI tooling (`operator-stop-request/1`, `userdir-fingerprint/1`, `tools/campaign_resume.py`, fail-closed continuation plumbing, or evaluator `operator`-trigger classification) is built yet; implementation is tracked in [#1073](https://github.com/CVX-Hull/enactive/issues/1073). Today `POST /api/pause` fences input and triggers supervised teardown, `orderly_stop` fires only on reserve thresholds, and cross-admission packaging is assembled manually.
- **Schema and consumer impact.** **Zero persisted schema bumps** (`campaign-run/14`, `curator-knowledge/5`, `player-agenda-continuation/1`, `player-control/1`, `player-driver/7`, and `spectator-view/4` stay unchanged). Adding `trigger: "operator"` in the driver receipt requires one coordinated evaluator classification update (`harness/evaluation/core/metrics.py` and tests) inside `#1073`. Decision 4(b) mid-lineage rewind provenance ([knowledge-graph scoping decision](../decisions/owner-decisions.md#knowledge-graph-scoping-rfc-approved)) stays parked, keeping Pause/Resume decoupled from the `#996`/`#465` `campaign-run/15` cutover.

## Verified baseline constraints

Direct audit of the active code and `#1060` sealed evidence establishes five constraints this design obeys:

1. **Supervised `POST /api/pause` fences input immediately and force-closes the target.** `harness/server.py` latches permanent stop immediately; `tools/campaign_supervision.py` uses a bounded `0.75 s` Pause-reply wait before exiting with `operator_pause` and signaling teardown; and `harness/computer/launch.py`'s native cleanup helper waits `1 s` then sends `SIGTERM` (`2 s`) and `SIGKILL` (`2 s`). Any procedure expecting a manual save window after supervised Pause is unreachable and risks an implicit rewind back to an older autosave.
2. **Existing `orderly_stop` provides a one-shot finish-up channel, with an evaluator classification dependency.** `tools/campaign_player.py` records at most one `ending_request` per admission in `orderly-stop.json` and sends `player-control/1` `orderly_stop` over actor stdin. `harness/evaluation/core/sources.py` reads `ending_request.trigger` as a free string, while `harness/evaluation/core/metrics.py` (`censor_reason`) currently classifies any clean `external_stop_complete` with an ending request as `'budget'`—so `#1073` must update evaluator classification for `trigger: "operator"` alongside the trigger itself.
3. **Save persistence must be verified independently of custody/driver disposition.** In `#1060`, both living Lineage 2 admissions (A01 and A02) closed with `normal_native_exit_zero: true` and driver outcome `interrupted` while still producing clean `0 s`-discrepancy saves, whereas `watch-terminal.json` can report `terminal_watch_unverified` and `player_finish` can report `cannot_continue` with persistence unverified (`docs/contracts/player-host.md`). Save-to-title followed by `player_finish` (where teardown later closes a title-screen window) is a distinct case from clean OS exit `0`; neither driver disposition nor OS exit code alone certifies game persistence.
4. **Silent rewind corrupts same-lineage memory even when citations verify.** Because `harness/curator/check.py` and `tools/knowledge_export.py` derive `valid_from`, `seen`, `changed`, and `ended` ordering from recorded trace positions, reloading an older save on the same lineage without a restore cut lets discarded future observations overwrite or suppress true earlier state in the opening briefing. Treating Emergency Pause as terminal avoids silent rewinds without requiring Decision 4(b).
5. **Existing continuation gaps to close in `#1073`.** `tools/source_index.py` silently omits ineligible `--extra-run` directories while still validating `--prior-agenda` and does not validate carried PNGs under an included root; `tools/player_host/host.mjs` does not update run-level agenda output when a context cut advances `cut_count` without a later clean `runHost` exit, `tools/campaign_player.py` swallows `OSError` writing `agenda-final.json` and does not record whether `agenda-final.json` came from actor final output or fallback; and `tools/curator_host/groom.py` exits `2` when `last_admission` does not match the paused admission.

## Two non-overlapping operator actions

| Operator action | Control surface | Mechanical behavior | Same-lineage Resume? |
| --- | --- | --- | --- |
| **Emergency Pause (Kill)** | Browser Pause button (`POST /api/pause` via `tools/campaign_watch.py`) | Immediate permanent mechanical dispatch fence (`C-RUNTIME`), guardian teardown, owned child termination, evidence retention. Unchanged. | **Never.** Terminal kill; no manual recovery or same-lineage continuation. |
| **Request finish-up** | CLI (`operator-stop-request/1` sidecar in run dir) | Polled by `tools/campaign_player.py` next to reserve checks; emits the existing one-shot `player-control/1` `orderly_stop` with `trigger: "operator"` and unchanged game-neutral prompt text. Emergency Pause remains live every millisecond. | **Yes**, once positive clean-stop, persistence, and fingerprint checks pass. |

**Why not "Orderly Pause" or a spectator Resume button?**
- Calling a soft finish-up "Pause" blurs `C-RUNTIME`'s emergency guarantee (`R-UNSTOPPABLE-INPUT`): **Pause** keeps one unambiguous meaning (immediate stop, zero further model input).
- Keeping Request finish-up and Resume CLI-only preserves [ADR 008](../decisions/008-evaluation-and-spectator.md) and the [computer-control contract](../contracts/computer-control.md#passive-spectator-reads-and-operator-pause): the per-run gateway accepts no mutation except Pause and adds no archive, collector, or authority-renewal API.
- Keeping the `orderly_stop` message game-neutral preserves `P-GENERALITY` and [no lead gameplay hints](../decisions/owner-decisions.md#no-lead-gameplay-hints): the harness never tells the player how or when to save.

## Clean-stop eligibility, persistence, and lock-bound fingerprint gate

The CLI Resume builder (`tools/campaign_resume.py`, tracked in `#1073`) refuses same-lineage continuation unless **all** conditions hold for the **latest** admission of that lineage:

1. **Latest-lineage & positive terminal coverage:** The predecessor is verified to be the latest recorded admission of the lineage (blocking reuse of an older clean admission after a subsequent Emergency Pause or kill). `watch-terminal.json` reports positive terminal coverage (`terminal_coverage_verified: true`, `reason: "custodian_finished"`, never `operator_pause` or `terminal_watch_unverified`), `cleanup_verified: true`, `custodian_receipt_unchanged: true`, and `manifest_unchanged: true`.
2. **Closed custodian & quiescent actors:** `receipt.json` reports `ended_wall`, `input_authority_revoked: true`, `deciding_hosts_quiescent: true`, and `native_absence_verified: true`; `session.sqlite3` has no nonempty WAL; no curator runner or grooming process is active.
3. **Successful driver settlement & independent persistence evidence:** The final actor settles cleanly (`external_stop_complete` with matching `control_id` for a requested finish-up/reserve stop, or `task_complete`—never `cannot_continue`, hard kill, host failure, or partial/unknown input delivery). Independent persistence evidence matches the game binding's clean-save case: either clean native exit `0` (`normal_native_exit_zero: true`) plus verified checkpoint bytes, or—for games whose Save & Quit returns to a title screen before teardown closes the window—explicit save-to-title `player_finish` paired with verified checkpoint persistence outside `harness/computer/`.
4. **Lock-bound `userdir-fingerprint/1` (closing check-to-use):** Inside `tools/` packaging/launch coordination (never `harness/computer/`, preserving `P-GENERALITY` with zero game-specific save parsing), capture a sorted `(relpath, size, sha256)` manifest over the prepared userdir **under custody right after native exit before releasing the launch lock**, bound to the predecessor session ID and terminal receipt digest. Verify it during Resume packaging and **re-verify it under the successor's launch lock immediately before native launch**. Any out-of-band edit, manual play, or backup swap fails closed for same-lineage continuation.

## Continuation sequence and memory boundaries

Once eligibility passes, the Resume CLI assembles a fresh `campaign-run/14` admission in one deterministic pass:

1. **Knowledge pin:** Wait for curator writer closure, pin the latest verified `curator-knowledge/5` tag and commit, and run `tools.knowledge_export`. If boundary grooming is separately authorized, handle non-matching `last_admission` explicitly (note that a `last_admission` mismatch alone does not establish zero publications; check the run's actual publication record before skipping grooming).
2. **Disclosed tail gap (`$0` Resume):** Under supervision, closing steps after the last live curator window remain uncurated (`16–23` steps in `#1060`'s last runner status snapshots; `17` and `24` operations beyond the covered prefix in the two living admissions' sealed final stores) because teardown stops the runner and `store-closed` itself exits without draining. Resume stays zero-spend on the verified publication and discloses the exact uncovered prefix gap rather than forcing paid catch-up on every stop. Optional terminal tail capture stays tracked separately under `#387` after `#1068`.
3. **Fail-closed source index & carried-reference verification:** Run `tools.source_index --before-admission N+1` refusing any silently dropped predecessor root, requiring retained/sealed roots, and verifying that every carried agenda `source_id` resolves to an existing, hash-valid PNG in `player-source-index/1`.
4. **Agenda carryover & provenance:** Persist cut-updated agenda state through the host's `--agenda-out` / driver-owned run-level continuation file (never relying on the evidence-only telemetry exception in [S-MIGRATION](../standards/migration.md) for admission inputs), stop swallowing `OSError` when writing `agenda-final.json`, and record explicit provenance (`actor-final`, `telemetry-fallback`, or `carried-initial`) in the continuation sidecar so fallback bytes are never presented silently as actor-final state.
5. **Fresh `campaign-run/14` package:** Package and preflight with the next admission number, pinned knowledge export, frozen `player-source-index/1`, carried `player-agenda-continuation/1`, and the exact approved `curator-runner-config/2` bytes.

## Spend and authorization accounting (`C-SPEND` and `C-RUNTIME`)

- Reuse existing reconciliation and admission-blocking rules ([campaign run](../operations/campaign-run.md#start-and-close), [operator permissions](../operator-permissions.md#finite-gameplay-budget-delegation)): a missing or incomplete player receipt blocks continuation rather than assuming settled spend, and live-curator exposure accounts conservatively for pending proxy reservations or the full started session cap when closure is missing (`tools/curator_host/live_runner.py`).
- Unused per-admission limits expire on admission close and never roll over. Any paid boundary grooming requires its own authorization within the approved scope.
- Resume is always a **new admission** with fresh `spend_limit_usd`, `host_seconds`, `wall_seconds`, and a fresh curator runner directory. Under an open owner-approved campaign envelope, Resume consumes one admission slot and must satisfy the active envelope's frozen continuation rules (for example, the actual-spend inequalities frozen for that campaign); without an open envelope or once the cap/deadline is reached, Resume requires a separate owner spending decision (`C-SPEND`).

## Schema impact and cutover handoff (`#996` / `#465`)

| Contract / artifact | Change under `#1057` / `#1073` | Cutover implication |
| --- | --- | --- |
| `campaign-run/14` | **Unchanged** (zero bump) | Completely decoupled from the `#996 + #465 + #468 + #469` `campaign-run/15` batch. |
| `curator-knowledge/5`, `delivered-knowledge/4`, `player-agenda-continuation/1`, `player-control/1`, `player-driver/7`, `spectator-view/4` | **Unchanged** (zero persisted schema bump) | Coordinated evaluator classification update in `harness/evaluation/core/metrics.py` (+ tests) for `ending_request.trigger == "operator"`. |
| New local sidecars | `operator-stop-request/1`, `userdir-fingerprint/1`, continuation provenance summary | Packaging/driver sidecars under `tools/`; never read by `harness/computer/` or the spectator gateway. |
| `#925` Decision 4(b) rewind provenance | **Parked** | Not needed while Emergency Pause is terminal and out-of-band userdir changes fail closed. |

## Implementation and documentation follow-up (`#1073`)

Issue [#1073](https://github.com/CVX-Hull/enactive/issues/1073) (`Ready / Important`, `$0`) implements this design, updates evaluator `trigger: "operator"` classification, and aligns three verified doc/comment mismatches:
- [`docs/operations/pause-timeout.md`](../operations/pause-timeout.md): state plainly that supervised Emergency Pause is a terminal kill with no manual save window or same-lineage recovery, and point planned stops to CLI Request finish-up + Resume.
- [`docs/operations/campaign-run.md`](../operations/campaign-run.md): align the supervised teardown note where `SIGTERM` pre-empts the 30 s grace path, and document the CLI Request finish-up and Resume continuation workflow.
- `harness/curator/runner.py` docstring (serialized after `#1068`): note that `store-closed` exits without draining and is unreachable under normal supervised teardown.
