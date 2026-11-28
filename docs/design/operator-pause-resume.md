---
owner: lead
status: proposed
scope: 'Approved design for terminal Emergency Pause, CLI Request finish-up, and clean-stop CLI Resume across continuous play; runtime implementation is tracked in #1073'
review_trigger: 'Issue #1073 implements the CLI Request finish-up and Resume builder, or the campaign-run/14, player-host/13, or computer-control contracts change'
---

# Operator Pause and Resume continuation

## At a glance

- **Question.** How does an operator stop continuous long-horizon play and later resume cleanly—carrying over curated knowledge and `player_agenda`—without weakening `C-RUNTIME`, `C-SPEND`, ADR 008 spectator isolation, or `P-GENERALITY`?
- **Approved design.** Split emergency termination from planned stopping cleanly ([28 November 2026 decision](../decisions/owner-decisions.md#operator-pause-kill-and-clean-resume-1057)):
  1. **Emergency Pause (`POST /api/pause`) is a terminal kill.** It immediately fences automation, tears down supervision, closes the game, and retains evidence for inspection. There is no manual save window, no autosave recovery, and no same-lineage Resume after an Emergency Pause.
  2. **Planned Stop → Clean Resume is CLI-only and always launches a fresh admission.** A CLI command writes a one-shot request file (`operator-stop-request/1`) polled by the driver to trigger the existing `player-control/1` `orderly_stop` (`trigger: "operator"`). After clean quiescence, a CLI Resume builder verifies eligibility and an unchanged `userdir-fingerprint/1`, exports verified knowledge, builds a fail-closed `player-source-index/1`, carries `agenda-final.json`, and packages a fresh `campaign-run/14` admission.
- **Current enforced behavior.** None of the new CLI tooling (`operator-stop-request/1`, `userdir-fingerprint/1`, `tools/campaign_resume.py`, or fail-closed continuation plumbing) is built yet; implementation is tracked in [#1073](https://github.com/CVX-Hull/enactive/issues/1073). Today `POST /api/pause` already fences and kills the supervised game within ~5 s, `orderly_stop` fires only on reserve thresholds, and cross-admission packaging is assembled manually.
- **Schema impact.** **Zero schema bumps** (`campaign-run/14`, `curator-knowledge/5`, `player-agenda-continuation/1`, `player-control/1`, and `spectator-view/4` stay unchanged). Decision 4(b) mid-lineage rewind provenance ([knowledge-graph scoping decision](../decisions/owner-decisions.md#knowledge-graph-scoping-rfc-approved)) stays parked, keeping Pause/Resume decoupled from the `#996`/`#465` `campaign-run/15` cutover.

## Verified baseline constraints

Direct audit of the active code and `#1060` sealed evidence establishes five constraints this design obeys:

1. **Supervised `POST /api/pause` force-closes the target.** `harness/server.py` latches permanent stop immediately, `tools/campaign_supervision.py` exits with `operator_pause` within `0.75 s` and signals teardown, and `harness/computer/launch.py` closes the owned game process within ~5 s (`SIGTERM` then `SIGKILL`). Any procedure expecting a manual save window after supervised Pause is unreachable and causes implicit rewinds back to an older autosave.
2. **Existing `orderly_stop` already provides a one-shot finish-up channel.** `tools/campaign_player.py` records at most one `ending_request` per admission in `orderly-stop.json` and sends `player-control/1` `orderly_stop` over actor stdin. `harness/evaluation/core/sources.py` reads `ending_request.trigger` as a free string.
3. **Clean in-game Save & Quit does not guarantee OS exit code `0`.** In `#1060` Admissions 1 and 2, the player chose Save & Quit cleanly (`0 s` reload discrepancy on subsequent admissions), yet the game returned to its title screen before teardown closed the window (`normal_native_exit_zero: false`). Clean-stop eligibility therefore checks run/driver/quiescence facts rather than requiring `normal_native_exit_zero: true`.
4. **Silent rewind corrupts same-lineage memory even when citations verify.** Because `harness/curator/check.py` and `tools/knowledge_export.py` derive `valid_from`, `seen`, `changed`, and `ended` ordering from recorded trace positions, reloading an older save on the same lineage without a restore cut lets discarded future observations overwrite or suppress true earlier state in the opening briefing. Treating Emergency Pause as terminal avoids silent rewinds without requiring Decision 4(b).
5. **Three existing continuation gaps must be closed by `#1073`.** `tools/source_index.py` currently omits ineligible `--extra-run` directories silently while still validating `--prior-agenda`; `tools/player_host/host.mjs` does not emit `player-agenda` telemetry when a context cut advances `cut_count` and `tools/campaign_player.py` swallows `OSError` when writing `agenda-final.json`; and `tools/curator_host/groom.py` exits `2` when `last_admission` does not match a paused admission that published zero live versions.

## Two non-overlapping operator actions

| Operator action | Control surface | Mechanical behavior | Same-lineage Resume? |
| --- | --- | --- | --- |
| **Emergency Pause (Kill)** | Browser Pause button (`POST /api/pause` via `tools/campaign_watch.py`) | Immediate permanent mechanical fence (`C-RUNTIME`), guardian teardown, owned child termination, evidence retention. Unchanged. | **Never.** Terminal kill; no manual recovery or same-lineage continuation. |
| **Request finish-up** | CLI (`operator-stop-request/1` sidecar in run dir) | Polled by `tools/campaign_player.py` next to reserve checks; emits the existing one-shot `player-control/1` `orderly_stop` with `trigger: "operator"` and unchanged game-neutral prompt text. Emergency Pause remains live every millisecond. | **Yes**, once clean-stop eligibility and quiescence checks pass. |

**Why not "Orderly Pause" or a spectator Resume button?**
- Calling a soft finish-up "Pause" blurs `C-RUNTIME`'s emergency guarantee (`R-UNSTOPPABLE-INPUT`): **Pause** keeps one unambiguous meaning (immediate stop, zero further model input).
- Keeping Request finish-up and Resume CLI-only preserves [ADR 008](../decisions/008-evaluation-and-spectator.md) and the [computer-control contract](../contracts/computer-control.md#passive-spectator-reads-and-operator-pause): the per-run gateway accepts no mutation except Pause and adds no archive, collector, or authority-renewal API.
- Keeping the `orderly_stop` message game-neutral preserves `P-GENERALITY` and [no lead gameplay hints](../decisions/owner-decisions.md#no-lead-gameplay-hints): the harness never tells the player how or when to save.

## Clean-stop eligibility and quiescence gate

The CLI Resume builder (`tools/campaign_resume.py`, tracked in `#1073`) refuses same-lineage continuation unless **all** generic conditions hold for the selected predecessor admission:

1. **No kill or custody fault:** `watch-terminal.json` reports `reason != "operator_pause"`, `cleanup_verified: true`, `custodian_receipt_unchanged: true`, and `manifest_unchanged: true`.
2. **Closed custodian & quiescent actors:** `receipt.json` reports `ended_wall`, `input_authority_revoked: true`, `deciding_hosts_quiescent: true`, and `native_absence_verified: true`; `session.sqlite3` has no nonempty WAL; the launch lock is free; no curator runner or grooming process is active.
3. **Clean player wrap-up:** The driver receipt records an accepted `player_finish` (whether triggered by natural reserve limits, task completion, or CLI Request finish-up). Runs aborted by hard kill, host crash, or partial/unknown input delivery fail closed.
4. **Unchanged prepared userdir (`userdir-fingerprint/1`):** Packaging computes a sorted `(relpath, size, sha256)` manifest over the prepared userdir at clean admission close and re-verifies it immediately before packaging Resume (inside `tools/`, never `harness/computer/`, preserving `P-GENERALITY` with zero game-specific save parsing). Any out-of-band edit, manual play, or backup swap between close and Resume fails closed for same-lineage continuation.

## Continuation sequence and memory boundaries

Once eligibility passes, the Resume CLI assembles a fresh `campaign-run/14` admission in one deterministic pass:

1. **Knowledge pin:** Wait for curator writer closure, pin the latest verified `curator-knowledge/5` tag and commit, and run `tools.knowledge_export`. If boundary grooming is run, skip cleanly with an explicit diagnostic when `last_admission` did not advance during the paused admission (zero live publications).
2. **Disclosed tail gap (`$0` Resume):** Under supervision, the closing steps after the last live curator window (`16–23` steps in `#1060`) remain uncurated because teardown stops the runner before `store-closed`. Resume stays zero-spend on the verified publication and discloses the exact uncovered step range in the operator continuation summary rather than forcing paid catch-up on every stop. Optional terminal tail capture remains tracked separately under `#387` after `#1068`.
3. **Fail-closed source index:** Run `tools.source_index --before-admission N+1` verifying that the selected predecessor root is explicitly included (never silently dropped) and remains retained (preferring sealed evidence) so carried frames stay reachable.
4. **Agenda carryover:** Carry the validated run-level `agenda-final.json` (falling back to the last flushed `player-agenda` telemetry event or opening bytes only with explicit disclosure, after `#1073` fixes cut-advance telemetry emission and stops swallowing `agenda-final.json` write errors).
5. **Fresh `campaign-run/14` package:** Package and preflight with the next admission number, pinned knowledge export, frozen `player-source-index/1`, carried `player-agenda-continuation/1`, and frozen `curator-runner-config/2` bytes bound to the approval.

## Spend and authorization accounting (`C-SPEND` and `C-RUNTIME`)

- A paused or finished admission's spend is **final** from its receipts across all three lanes (player host `runs.jsonl`, live curator `proxy-ledger.jsonl`, and any boundary grooming receipt). Unused per-admission limits expire and never roll over.
- Resume is always a **new admission** with fresh `spend_limit_usd`, `host_seconds`, `wall_seconds`, and a fresh curator runner directory.
- Under an open owner-approved campaign envelope, Resume consumes one admission slot and must satisfy both actual-spend continuation inequalities before launch; without an open envelope (or once the envelope's admission cap or stop rule is reached), Resume requires a separate owner spending decision (`C-SPEND`).

## Schema impact and cutover handoff (`#996` / `#465`)

| Contract / artifact | Change under `#1057` / `#1073` | Cutover implication |
| --- | --- | --- |
| `campaign-run/14` | **Unchanged** (zero bump) | Completely decoupled from the `#996 + #465 + #468 + #469` `campaign-run/15` batch. |
| `curator-knowledge/5`, `delivered-knowledge/4`, `player-agenda-continuation/1`, `player-control/1`, `spectator-view/4` | **Unchanged** (zero bump) | No cross-component consumer migration needed. |
| New local sidecars | `operator-stop-request/1`, `userdir-fingerprint/1` | Packaging/driver sidecars under `tools/`; never read by `harness/computer/` or the spectator gateway. |
| `#925` Decision 4(b) rewind provenance | **Parked** | Not needed while Emergency Pause is terminal and out-of-band userdir changes are refused. |

## Implementation and documentation follow-up (`#1073`)

Issue [#1073](https://github.com/CVX-Hull/enactive/issues/1073) (`Ready / Important`, `$0`) implements this design and fixes the three verified doc/comment mismatches:
- [`docs/operations/pause-timeout.md`](../operations/pause-timeout.md): state plainly that supervised Emergency Pause is a terminal kill with no manual save window or same-lineage recovery, and point planned stops to CLI Request finish-up + Resume.
- [`docs/operations/campaign-run.md`](../operations/campaign-run.md): align the supervised teardown note where `SIGTERM` pre-empts the 30 s grace path, and document the CLI Request finish-up and Resume continuation workflow.
- `harness/curator/runner.py` docstring (serialized after `#1068`): remove the claim that `store-closed` runs during normal supervised teardown.
