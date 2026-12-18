---
owner: lead
status: historical
kind: review
date: '2026-11-07'
scope: 'Retirement of the old raw run output under .runtime, cited and uncited, on the owner decision of 7 November 2026 (#425)'
---

# Retirement of old `.runtime` run output, 7 November 2026

## At a glance

On 7 November 2026 the owner decided to make `.runtime` pristine. All old raw run output
is retired: the 41 top-level entries that tracked records cite, and the 716 that nothing
cites ([#425](https://github.com/CVX-Hull/enactive/issues/425)). The alternative was to seal
the cited set first, which would copy 19.5 GB into the evidence store and add about 17 MB
of hash manifests to Git; the owner chose not to carry it.

The dated records that cite these paths keep their results and limits as written. Their
raw evidence is no longer available, and this record is where that is stated: a
`.runtime/<entry>` path named by any tracked record or asset, dated on or before
7 November 2026 or undated, that is neither one of the kept entries below nor the recorded
source of a sealed study refers to retired evidence. The seven studies already sealed in
`.runtime/evidence/` (#419, #420) are not affected.

## What was kept

Live infrastructure named by current code or [the environment](../environment.md):

- `Cataclysm.app`, `build-manifest.json`, `downloads/` and `toolchain/`: the prepared game, its build provenance and pinned downloads;
- `user/`: the project userdir and its saves;
- `evidence/`: the sealed evidence store;
- `credentials.json` and `logs/`: the operator credential reference and game logs;
- `worktrees/`: the empty worktree root;
- `bridge/game.lock`: the shared game lock (`harness/prepared_app.py`).

`computer-sessions/` and `evaluations/` are where current tools write new runs, so those
folders remain, empty; `bridge/` remains only to hold `game.lock`.

## Checks before retirement

- **Liveness:** no file in `campaigns/`, `missions/`, `computer-sessions/` or `research/` was written after 4 November 2026, and no game process or check run was active. Five retired entries were written on 7 November itself:
  - the `evaluations/` contents, the #383 re-score records, which can be rebuilt from the sealed `372-382-dev-loop` study and the tracked `data/evaluation/run-metrics.jsonl`;
  - `spectator-lane-3985a51/`, the raw lane behind `docs/acceptance/assets/spectator-383/summary.json`, and its copies `spectator-lane/` and `spectator-lane-final/`;
  - `spectator-shots/`, test output that the spectator suites recreate.
- **Secrets:** a scan of every small text file for API-key, token and private-key patterns found only false positives (`task-<hex>` identifiers and pip's vendored public CA bundle). `credentials.json` is a kept live file.
- **Citations:** every tracked file was searched for `.runtime/<entry>` paths. Paths named only by tests or by code as output locations are not citations.

## Cited entries retired

41 entries, 20.47 GB, 181,323 files. The citing records are those that named
`.runtime/<entry>` at the parent commit `c1ae593`, before this change edited the current
pages among them.

| Entry | Size | Files | Newest file | Citing records |
| --- | ---: | ---: | --- | --- |
| `campaigns` | 8.76 GB | 30,554 | 2026-10-28 | `docs/acceptance/2026-10-18-activity-distraction-manifest.json`, `docs/acceptance/2026-10-18-activity-distraction-stop-manifest.json`, `docs/acceptance/2026-10-18-campaign-operator-manifest.json`, `docs/acceptance/2026-10-18-campaign-operator.md` and 70 more |
| `missions` | 3.49 GB | 34,737 | 2026-10-28 | `docs/acceptance/2026-10-23-discovery-learning-seventh-attempt.md`, `docs/acceptance/2026-10-25-activity-continuation.md`, `docs/acceptance/2026-10-25-generic-host-qualification.json`, `docs/acceptance/2026-10-25-pi-configuration-pilot.json` and 10 more |
| `incidents` | 1.57 GB | 20,606 | 2026-10-27 | `docs/acceptance/2026-10-20-native-presentation.md`, `docs/acceptance/2026-10-27-rendered-markers.md`, `docs/acceptance/assets/native-markers-001/manifest.json`, `docs/changes/006-recovery-memory.md` |
| `computer-sessions` (contents) | 1.13 GB | 12,740 | 2026-11-04 | `docs/acceptance/2026-10-29-computer-control.md`, `docs/acceptance/2026-10-29-player-context.md`, `docs/acceptance/2026-10-29-spectator-watch-timeline.md`, `docs/acceptance/2026-10-31-capable-player.md` and 16 more |
| `research` | 1.04 GB | 4,457 | 2026-11-02 | `docs/acceptance/2026-10-18-memory-representations.md`, `docs/acceptance/2026-10-20-mission-observer.md`, `docs/acceptance/2026-11-01-transition-corpus.md`, `docs/acceptance/assets/corpus-320/summary.json` and 8 more |
| `iteration314` | 721.6 MB | 35,655 | 2026-11-01 | `docs/acceptance/2026-10-31-grounded-no-gain-diagnosis.md`, `docs/acceptance/2026-11-01-transition-corpus.md`, `docs/acceptance/assets/diagnosis-314/summary.json` |
| `campaign-closeout` | 710.9 MB | 2 | 2026-10-24 | `docs/acceptance/2026-10-24-fresh024-closeout.json`, `docs/acceptance/2026-10-24-independent-seven-day-twenty-fourth-attempt.md`, `docs/environment.md` |
| `computer-control-181-20261029` | 653.6 MB | 1,629 | 2026-10-29 | `docs/acceptance/2026-10-29-basic-computer-control.md`, `docs/acceptance/assets/basic-computer-control/summary.json` |
| `iteration329` | 456.3 MB | 7,304 | 2026-11-03 | `docs/acceptance/2026-11-03-adr007-status-quo.md` |
| `bridge` (contents except `game.lock`) | 368.9 MB | 3,010 | 2026-10-28 | `docs/acceptance/2026-10-19-seven-day-survival-manifest.json`, `docs/changes/070-computer-control-proof.md`, `docs/operations/campaign-run.md` |
| `sessions` | 251.3 MB | 289 | 2026-10-28 | `docs/acceptance/2026-10-17-mvp-manifest.json`, `docs/acceptance/2026-10-17-mvp.md`, `docs/acceptance/2026-10-18-integrated-player-manifest.json`, `docs/acceptance/2026-10-24-fresh024-execution-review.md` and 2 more |
| `procedure-library` | 214.7 MB | 1,522 | 2026-10-28 | `docs/changes/070-computer-control-proof.md` |
| `cutover-176-20261029` | 143.4 MB | 575 | 2026-10-29 | `docs/acceptance/2026-10-29-computer-control-development.md`, `docs/acceptance/2026-10-29-computer-control.md` |
| `repairs` | 109.4 MB | 90 | 2026-10-18 | `docs/acceptance/2026-10-18-ordinary-menus-manifest.json`, `docs/acceptance/2026-10-18-walk-reassessment-manifest.json` |
| `benchmarks` | 107.5 MB | 843 | 2026-10-23 | `docs/acceptance/2026-10-23-luna-responsiveness-eighth-attempt.md`, `docs/acceptance/2026-10-23-luna-responsiveness-fifth-attempt.md`, `docs/acceptance/2026-10-23-luna-responsiveness-fourth-attempt.md`, `docs/acceptance/2026-10-23-luna-responsiveness-seventh-attempt.md` and 1 more |
| `iteration270` | 98.3 MB | 1,071 | 2026-10-27 | `docs/acceptance/2026-10-27-historical-advisory-import.md` |
| `iteration264` | 91.5 MB | 1,191 | 2026-10-28 | `docs/acceptance/2026-10-25-program-breadth.md` |
| `iteration300` | 74.1 MB | 154 | 2026-10-30 | `docs/research-spatial-grounding.md` |
| `research-context-2026-10-26` | 72.1 MB | 111 | 2026-10-26 | `docs/research-context-engineering.md` |
| `pi-host235` | 71.5 MB | 12,164 | 2026-10-25 | `docs/acceptance/2026-10-25-pi-host-offline.md`, `docs/environment.md` |
| `iteration268` | 59.4 MB | 179 | 2026-10-27 | `docs/acceptance/2026-10-27-rendered-markers.md`, `docs/acceptance/assets/native-markers-001/manifest.json` |
| `operations` | 54.8 MB | 57 | 2026-10-24 | `docs/acceptance/2026-10-18-first-day-rehearsal-manifest.json`, `docs/acceptance/2026-10-18-native-direction-menu-manifest.json` |
| `spectator-lane-3985a51` | 51.0 MB | 371 | 2026-11-07 | `docs/acceptance/assets/spectator-383/summary.json` |
| `save-retirement` | 32.2 MB | 22 | 2026-10-22 | `docs/acceptance/2026-10-22-independent-seven-day-ninth-attempt.md`, `docs/acceptance/2026-10-22-native-observation-custody.md`, `docs/environment.md` |
| `iterations` | 28.7 MB | 485 | 2026-10-25 | `docs/acceptance/2026-10-24-execution-first-offline.md`, `docs/acceptance/2026-10-24-player-readiness.md`, `docs/acceptance/2026-10-24-proportional-ci.md`, `docs/acceptance/2026-10-24-request-receipts-offline.md` and 2 more |
| `evaluations` (contents) | 19.3 MB | 90 | 2026-11-07 | `docs/acceptance/2026-11-07-long-horizon-382.md`, `docs/components/observer-operations.md`, `docs/contracts/evaluation.md` |
| `native-observation-custody-001` | 18.5 MB | 116 | 2026-10-22 | `docs/acceptance/2026-10-22-native-observation-custody.md` |
| `openrouter-164-20261028` | 17.9 MB | 50 | 2026-10-28 | `docs/acceptance/2026-10-28-endpoint-gameplay.md` |
| `backlog-grooming` | 14.7 MB | 218 | 2026-10-18 | `docs/acceptance/2026-10-18-backlog-grooming.md`, `docs/acceptance/2026-10-18-survival-grooming.md` |
| `iteration293` | 8.0 MB | 95 | 2026-10-29 | `docs/acceptance/assets/spectator-293/summary.json` |
| `mission-requests` | 7.3 MB | 9,093 | 2026-10-28 | `docs/acceptance/2026-10-20-mission-ingress.md`, `docs/changes/070-computer-control-proof.md` |
| `player-stores` | 6.4 MB | 6 | 2026-11-01 | `docs/environment.md` |
| `iteration304` | 4.8 MB | 76 | 2026-10-31 | `docs/acceptance/2026-10-31-capable-player.md` |
| `iteration258` | 4.5 MB | 79 | 2026-10-26 | `docs/acceptance/2026-10-25-program-breadth.md` |
| `iteration260` | 3.8 MB | 187 | 2026-10-26 | `docs/acceptance/2026-10-25-program-breadth.md` |
| `iteration256` | 3.2 MB | 214 | 2026-10-26 | `docs/acceptance/2026-10-25-program-breadth.md` |
| `host-model236` | 2.3 MB | 136 | 2026-10-25 | `docs/acceptance/2026-10-25-pi-configuration-pilot.json`, `docs/acceptance/2026-10-25-pi-configuration-pilot.md` |
| `iteration262` | 2.1 MB | 55 | 2026-10-26 | `docs/acceptance/2026-10-25-program-breadth.md` |
| `telemetry-analysis-20261028` | 1.8 MB | 13 | 2026-10-28 | `docs/acceptance/2026-10-28-latency-diagnostics.md` |
| `iteration222` | 1.2 MB | 89 | 2026-10-26 | `docs/acceptance/2026-10-25-program-breadth.md` |
| `reflection-commands` | 1.0 MB | 988 | 2026-10-25 | `docs/changes/070-computer-control-proof.md` |

The retired saves are the archives in `save-retirement/` and `campaign-closeout/`, and the
uncited `preserved-saves/` and `save-archive/` below; the userdir's current saves are kept.

## Uncited entries retired

716 entries, 668.1 MB, 6,770 files: operator scratch (issue and PR drafts, check and CI
logs, Project read-backs), old builds, grooming snapshots, probe and test outputs, and
superseded copies such as `spectator-lane` and `spectator-lane-final`.

`advisory-export-tests`, `audit-resolution`, `audits`, `background-focus-issue.md`, `background-focus-regressions.log`, `background-launch-focused.log`, `backlog`, `backlog-issues.json`, `backlog-project.json`, `backlog-relations.json`, `backlog-ruleset.json`, `build-329-ending-3d1dc04`, `build-329-native-terminal`, `build-329-native-terminal-0f66ce2`, `build-329-native-terminal-r2`, `c7e98fc-ci.log`, `candidate-326`, `cleanup`, `computer-build-176-20261029`, `computer-control-build`, `computer-control-grooming-20261028`, `consume-discovery-fast.log`, `consume-inspection-baseline.log`, `consume-inspection-final-focused.log`, `consume-inspection-focused.log`, `consume-inspection-issue.md`, `coordinate-scope-ci-full.log`, `coordinate-scope-ci-issue138.md`, `coordinate-scope-ci-issue139.md`, `coordinate-scope-ci-issue140.md`, `coordinate-scope-ci-issue143.md`, `coordinate-scope-ci-issue144.md`, `coordinate-scope-ci-issue155.md`, `coordinate-scope-ci-issue156.md`, `coordinate-scope-ci-issue157.md`, `coordinate-scope-ci-issue164.md`, `coordinate-scope-ci-issue174.md`, `coordinate-scope-ci-pr.md`, `coordinate-scope-ci-result.json`, `coordinate-scope-ci-summary.json`, `coordinate-scope-ci-watch.log`, `coordinate-scope-corruption-diagnostic.log`, `coordinate-scope-fast-final.log`, `coordinate-scope-fast.log`, `coordinate-scope-focused-final.log`, `coordinate-scope-focused.log`, `coordinate-scope-handoff-diagnostic.log`, `coordinate-scope-integration-corrected.log`, `coordinate-scope-integration.log`, `coordinate-scope-issue138.md`, `coordinate-scope-issue139.md`, `coordinate-scope-issue140.md`, `coordinate-scope-issue143.md`, `coordinate-scope-issue144.md`, `coordinate-scope-issue155.md`, `coordinate-scope-issue156.md`, `coordinate-scope-issue157.md`, `coordinate-scope-issue164.md`, `coordinate-scope-issue174.md`, `coordinate-scope-negative-final.log`, `coordinate-scope-pm-receipt.json`, `coordinate-scope-pm.py`, `coordinate-scope-pr.md`, `coordinate-scope-race-final.log`, `coordinate-scope-reuse-final.log`, `coordinate-scope-source-summary.json`, `current-development-pm.md`, `current-mission-update.md`, `current-pr158.md`, `delivery-evidence-pilot-readback.json`, `demo`, `development-checkpoint-issue.md`, `development-first-activation-comment.md`, `development-first-ci-latest.json`, `development-first-ci.json`, `development-first-ci31ab-full.log`, `development-first-ci31ab-result.json`, `development-first-fast-final.log`, `development-first-fast.log`, `development-first-finish-issue.md`, `development-first-focused.log`, `development-first-issue144.md`, `development-first-issue155.md`, `development-first-issue156.md`, `development-first-issue157.md`, `development-first-issue168.md`, `development-first-issue75.md`, `development-first-latest-ci-watch.log`, `development-first-pm-before.json`, `development-first-pr158.md`, `development-first-protection.json`, `development-first-workflow-issue.md`, `direct-input`, `discovery-issues-created.json`, `discovery-learning`, `exact-e535-ci-full.log`, `exact-e535-ci-result.json`, `exact-e535-ci-watch.log`, `exit-fallback-clean.J2JtMM`, `exit-fallback-verified.dZL5Fm`, `exit-fallback-worker-build`, `fireworks-progress-280-20261028`, `focus-activation-note.md`, `gameplay-first-20261028`, `gameplay-tests`, `goal-326.md`, `groom-after258`, `groom-after260`, `groom-after262`, `groom-after295`, `groom-after298`, `groom-after300`, `groom-after302`, `groom-after304`, `groom-capability-20261030`, `grooming`, `grooming-20261029-after181`, `grooming-after-176-20261029`, `grooming-after-280`, `grooming-after-280-fields.json`, `grooming-after-280-hierarchy143.json`, `grooming-after-280-issues.json`, `grooming-after-280-project-meta.json`, `grooming-after-280-project.json`, `handoff-reference-baseline.log`, `handoff-reference-ci-full.log`, `handoff-reference-ci-list.json`, `handoff-reference-ci-result.json`, `handoff-reference-ci-summary.json`, `handoff-reference-ci-watch.log`, `handoff-reference-commit.log`, `handoff-reference-fast-final.log`, `handoff-reference-fast.log`, `handoff-reference-final.log`, `handoff-reference-focused.log`, `handoff-reference-issue138.md`, `handoff-reference-issue139.md`, `handoff-reference-issue140.md`, `handoff-reference-issue142-before.json`, `handoff-reference-issue142.md`, `handoff-reference-issue143.md`, `handoff-reference-issue144-before.json`, `handoff-reference-issue144-readback.json`, `handoff-reference-issue144.md`, `handoff-reference-issue155.md`, `handoff-reference-issue156.md`, `handoff-reference-issue157.md`, `handoff-reference-issue164-before.json`, `handoff-reference-issue164.md`, `handoff-reference-issue166.md`, `handoff-reference-issue174.md`, `handoff-reference-pm-final.log`, `handoff-reference-pm-receipt.json`, `handoff-reference-pm.log`, `handoff-reference-pm.py`, `handoff-reference-positive-final.log`, `handoff-reference-positive.log`, `handoff-reference-pr-before.json`, `handoff-reference-pr-readback.json`, `handoff-reference-pr.md`, `handoff-reference-review-boundaries.log`, `handoff-reference-roadmap-receipt.json`, `handoff-reference-roadmap176.md`, `handoff-reference-roadmap177.md`, `handoff-reference-roadmap178.md`, `handoff-reference-source-summary.json`, `handoff-source-baseline.log`, `handoff-source-ci-full.log`, `handoff-source-ci-result.json`, `handoff-source-ci-summary.json`, `handoff-source-ci-watch.log`, `handoff-source-fast-final.log`, `handoff-source-fast.log`, `handoff-source-final-boundaries.log`, `handoff-source-final-issue138.md`, `handoff-source-final-issue139.md`, `handoff-source-final-issue140.md`, `handoff-source-final-issue143.md`, `handoff-source-final-issue144.md`, `handoff-source-final-issue155.md`, `handoff-source-final-issue156.md`, `handoff-source-final-issue157.md`, `handoff-source-final-issue164.md`, `handoff-source-final-issue166.md`, `handoff-source-final-issue174.md`, `handoff-source-final-pr.md`, `handoff-source-focused-final.log`, `handoff-source-focused.log`, `handoff-source-issue138.md`, `handoff-source-issue139.md`, `handoff-source-issue140.md`, `handoff-source-issue143.md`, `handoff-source-issue144.md`, `handoff-source-issue155.md`, `handoff-source-issue156.md`, `handoff-source-issue157.md`, `handoff-source-issue164.md`, `handoff-source-issue166.md`, `handoff-source-issue174.md`, `handoff-source-pm-receipt.json`, `handoff-source-pm.py`, `handoff-source-positive.log`, `handoff-source-pr.md`, `handoff-source-source-summary.json`, `host-model240`, `identity-readmission-age-correction.log`, `identity-readmission-baseline.log`, `identity-readmission-ci-full.log`, `identity-readmission-ci-result.json`, `identity-readmission-ci-summary.json`, `identity-readmission-ci-watch.log`, `identity-readmission-fast-final.log`, `identity-readmission-fast.log`, `identity-readmission-final-boundaries.log`, `identity-readmission-focused-final.log`, `identity-readmission-focused.log`, `identity-readmission-negative.log`, `identity-readmission-positive.log`, `indep016-active-issue144.md`, `indep016-active-issue156.md`, `indep016-active-issue157.md`, `independent-attempts-017-cost-readback.json`, `independent-attempts-018-cost-readback.json`, `independent-attempts-019-cost-readback.json`, `independent-attempts-020-cost-readback.json`, `independent-attempts-021-cost-readback.json`, `independent-attempts-022-cost-readback.json`, `independent-attempts-023-cost-readback.json`, `independent-attempts-cost-readback.json`, `independent012-issue144-current.md`, `independent013-closed-issue144.md`, `independent013-issue144-current.md`, `issue144-clock-correction.md`, `issue144-e535-ci-passed.md`, `issue145-current-checkpoint.md`, `issue162-e535-ci-passed.md`, `issue173-current-checkpoint.md`, `issue173-e535-ci-passed.md`, `iteration176-load-menu`, `iteration251`, `iteration293-start-issue.json`, `iteration293-start-project.json`, `iteration295`, `iteration298`, `iteration302`, `iteration308-check-full.log`, `iteration308-check-full2.log`, `iteration308-close.md`, `iteration308-pr-body.md`, `iteration313`, `latency-closeout-20261022`, `latency-context-20261028`, `lifecycle-tests`, `main-menu-hover-issue.md`, `mcp-activation-blocked-audit.json`, `memory-tests`, `migration`, `missing-native-rows-baseline.log`, `missing-native-rows-bindings.log`, `missing-native-rows-fast.log`, `missing-native-rows-final-bindings.log`, `missing-native-rows-focused.log`, `missing-native-rows-integration-repeat.log`, `missing-native-rows-integration.log`, `missing-native-rows-reload-isolated.log`, `mission-foundation-pr-current.md`, `mission017-ruleset-readback.json`, `mission018-reloaded-issue138.md`, `mission018-reloaded-issue144.md`, `mission018-reloaded-issue155.md`, `mission018-reloaded-issue156.md`, `mission018-reloaded-issue157.md`, `mission018-reloaded-issue164.md`, `mission018-reloaded-pm.py`, `mission018-reloaded-pr.md`, `mission019-current-issue138.md`, `mission019-current-issue139.md`, `mission019-current-issue144.md`, `mission019-current-issue155.md`, `mission019-current-issue156.md`, `mission019-current-issue157.md`, `mission019-current-issue164.md`, `mission019-current-issue174.md`, `mission019-current-pr.md`, `mission019-roadmap-issue176.md`, `mission019-roadmap-issue177.md`, `mission019-roadmap-issue178.md`, `mission019-roadmap-readback.json`, `mission019-roadmap-reconciliation.py`, `mission020-ci-issue138.md`, `mission020-ci-issue139.md`, `mission020-ci-issue144.md`, `mission020-ci-issue155.md`, `mission020-ci-issue156.md`, `mission020-ci-issue157.md`, `mission020-ci-issue164.md`, `mission020-ci-issue174.md`, `mission020-ci-pr.md`, `mission020-current-issue138.md`, `mission020-current-issue139.md`, `mission020-current-issue144.md`, `mission020-current-issue155.md`, `mission020-current-issue156.md`, `mission020-current-issue157.md`, `mission020-current-issue164.md`, `mission020-current-issue174.md`, `mission020-current-pr.md`, `mission020-handoff-diagnostic-note.md`, `mission020-handoff-issue144-before.json`, `mission020-pm-readback.json`, `mission020-pm.py`, `mission021-readiness-issue145.json`, `mission024-*` (160 operator files: issue and PR drafts, Project read-backs, CI and check logs, rulesets and scripts), `model-alternatives-20261030`, `monitoring-fields.json`, `monitoring-issues.json`, `monitoring-items.json`, `monitoring-milestones.json`, `monitoring-tracking`, `mouse-config-focused.log`, `native-capture-preconditions-001`, `native-local-refusal-001`, `native-save-refresh-001`, `navigation-menu-*` (51 operator files of the same kinds), `next-round-issues.json`, `next-round-project.json`, `next-round-selection`, `observer-017-issue143-after.md`, `observer-017-issue143-before.json`, `organic-input-issue.md`, `organic-learning-issues-created.json`, `organic-proposal-checkpoint-fast.log`, `organic-proposal-fast.log`, `organic-proposal-final-fast.log`, `owned-activity-return-*` (34 operator files), `paused-identity-*` (18 operator files), `phase-budget-focused.log`, `player-context-280-20261029`, `player-procedure-learning-issue.md`, `popup-ack-*` (27 operator files), `popup-issue139-before.json`, `popup-issue174-before.json`, `pr158-e535-ci-passed.md`, `prepare-independent020.py`, `preserved-saves`, `privacy-review`, `probes`, `procedure-library-tests`, `prompt-budget-issue.md`, `reconcile-012-checkpoint.py`, `representation-*` (22 operator files), `retained-worktree-evidence`, `review-workflow-commit-message.txt`, `review-workflow-grooming`, `review-workflow-pr158.md`, `round008-accepted-29.json`, `round008-accepted-30.json`, `round008-accepted-31.json`, `round008-issues.json`, `round008-project.json`, `round008-tracking`, `save-archive`, `semantic-control-tests`, `seven-day-feasibility-502ca0f.json`, `skill-tests`, `source-policy-issue162.md`, `spectator-analysis-research-20261029`, `spectator-groom`, `spectator-groom-issues.json`, `spectator-groom-next-20261029`, `spectator-groom-project.json`, `spectator-lane`, `spectator-lane-final`, `spectator-shots`, `spectator-ux-research-20261029`, `stale-support-*` (9 logs), `standard-mcp-*` (20 operator files), `supervisor-tests`, `timeline-tests`, `visualizations`, `workflow-audit-20261027`, `worktree-retirement`, `world-finish-focused.log`.

## How it was done

The retired entries were moved out of the checkout to a folder in the macOS Trash, with a
list of what was moved; the folder held exactly the inventory less `bridge/game.lock`,
188,093 files and 21.139 GB. The owner emptied the Trash on 7 November 2026, so the retired evidence is
permanently deleted. No file was edited, and none was copied into Git.
