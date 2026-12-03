---
owner: lead
review_trigger: A change to study design, start rules, admission, metrics or lineage classification
status: active
---

# Development runs: method

Each development comparison pre-registers a targeted process metric, such as
routine pace, stall length or the rate of the failure it targets. Survival,
verified improvements, setup attempts and cost are descriptive guards. See the
[evaluator re-score and power check](acceptance/2026-11-06-development-loop.md#evaluator-re-score-and-power-check-383).

The [owner decision log](decisions/owner-decisions.md) records the owner's decisions.
The [acceptance index](acceptance/index.md) lists dated records. The
[evidence cadence](workflows/evidence-cadence.md) governs recording and review.

## Benchmark

In a fresh-start arm, each run starts from a fresh project-local userdir with only
normal windowed input options. It starts without a world, save, player memory or
predecessor report.
The previous run's userdir and game log are archived, never deleted. The player
creates a normal world with default rules and its own survivor through ordinary
visible menus, then pursues indefinite survival. The lead gives no class,
traits, location, tactic, target item or hint.

| Start | Assignment difference |
| --- | --- |
| Assigned Evacuee scenario (S1) | The player uses the default **Evacuee** scenario and chooses profession, traits and stats. |
| Player-chosen scenario (S2) | The player chooses every setup option, including the scenario. |

Each comparison freezes its own route, package limits and schedule in its dated
record. The [ceiling arm](acceptance/2026-11-06-development-loop.md) ran under
[this method as it stood at `38a94c4`](https://github.com/CVX-Hull/enactive/blob/38a94c40bb60c13c3aa0ac44bb1903645214bb82/docs/development-runs.md#benchmark),
which holds its route and limits; the [long-horizon arm](acceptance/2026-11-07-long-horizon-382.md)
states its own.

**Admission rule.** A run is admitted on actual provider-reported spend under the
[budget delegation](operator-permissions.md#finite-gameplay-budget-delegation) rule.
`python -m tools.run_ledger totals --study ISSUE --envelope USD` applies it to the
tracked ledger.

## Descriptive guards

Measured by the lead from original frames and receipts; an independent reviewer
samples the claims in each arm.

- **Survival hours:** in-game time from the first in-play clock to the
  last frame showing the survivor alive, or to the death screen.
- **Status:** died, alive at stop (budget, time or context capacity
  ended the run), or player finished. Dates are UTC.
- **Verified improvements:** distinct visible changes that improve needs (thirst,
  hunger, fatigue or pain reduced), supplies (new food, water or tools confirmed
  carried) or shelter (secured and used for rest). Claims without a confirming
  frame do not count.
- **Death cause**, if shown.
- **Cost:** record the provider-returned subtotal, attempts, setup attempts (until
  the first in-play frame) and wall seconds. A settled player or recall attempt
  without a usable charge remains observed with unknown cost and adds
  nothing to the subtotal. The [campaign procedure](operations/campaign-run.md#spend-limit)
  defines the in-flight and ending allowances and the separate
  [admission amount for an incomplete trace](operations/campaign-run.md#start-and-close).
  The [owner manages provider billing](operator-permissions.md#finite-gameplay-budget-delegation).
  Generated evaluator tables report [configured-rate dollars per decision](contracts/evaluation-record.md#metrics-version-1).

## Day-scale survival and pacing

Over a full in-game day, check whether needs, rest and supplies hold and whether
game time per decision rises when the player chooses to sleep, wait or travel.

### Lineage classification

Each lineage gets exactly one class, checked in this order:

1. **Continuity failure:** an admission does not resume the same survivor in the same
   world, or an admission starts a new episode (`lineage.elapsed.episode_changes`).
2. **Failed:** death, or a failed day check, before 24 elapsed hours.
3. **Day-viable:** alive at 24 elapsed hours with the day check passed.
4. **Slow:** alive under 24 elapsed hours when the decision cap or a stop rule ends it.

The [evaluator's `lineage.day_check`](contracts/evaluation-record.md#metrics-version-1) checks
day-scale survival with no severe thirst
("very thirsty", "dehydrated", "parched"), hunger ("very hungry", "famished", "near
starving", "starving") or rest ("dead tired", "exhausted"). The lead confirms every
boundary, day point and death from frames.

## Reusable starts

`python -m tools.starts create seven-day-end-01` copies the sealed seven-day lineage's
`user/` and `player-memory-sd1.sqlite3` without editing their contents. The tool
checks every copied path and hash against `data/evidence/397-seven-day.sha256`,
refuses missing, changed or extra files, and prints the `start-manifest/2` SHA-256. The sealed source store remains historical input;
reset prepares a fresh current journal in `work/`. Unsupported old active starts refuse.
Starts live in the main checkout's `.runtime/starts/<name>/`; `list` reports their
hashes and player-store paths. A run using a start cites its manifest hash and says
that the copied lineage is no longer held out. These copies do not establish a
held-out comparison. Every start of one source is a byte-identical, hash-verified copy.
`create NAME --from STUDY` takes another sealed study as the source: one whose files
hold a saved game under `user/save/` and the player store, laid out as a lineage
(`user/` and the store at the root) or as a disposed start (`start/`, `user/`, and the
store under `start/work/` or `start/`). The start manifest records `source_study` and
`source_manifest_sha256`; the default source stays `397-seven-day`. A new source's
copies are not known to load until a load check has used one of them.
A load check is a minimal custodian run that loads the save and reads the character and
time; it uses the start up, so the starts a study plays are fresh copies of a source
whose copies have loaded ([load checks](acceptance/2026-11-14-start-load-checks.md)). The record citing a start lists its disposal
study and the userdir archive path.

With the game closed, `python -m tools.starts install NAME` stages the start, then
copies the current `.runtime/user/` into `.runtime/archive/userdir-<timestamp>/`
and verifies every file by hash before installing the staged userdir. It prints
the archive location and `player_store`: the run package points that field at the reported absolute
path, the fresh journal under `.runtime/starts/NAME/work/` in the main checkout.
The tool holds the shared game lock and checks `ps` for any executable whose
basename starts with `cataclysm`, ignoring case, before install, restore or
disposal (R-SAVE-LOSS). Dispose the installed start before installing another.

Keep the run's traces and evaluation record under the start's `work/` directory
(or copy them there after all writers stop). After the game saves and closes,
`python -m tools.starts dispose NAME --seal STUDY --cited-by RECORD --note TEXT`
uses `tools.evidence.seal` to retain the start, working outputs, player store and
installed final userdir. It verifies that every working file is present by path
and hash in the sealed copy before removing the working start and installed
userdir (R-EVIDENCE-LOSS). Excluded files are refused before sealing; mismatched
files prevent removal. A seal receipt makes disposal resumable: retry with the
same study to verify the seal and finish removal, with the installed marker
removed last. If a seal fails verification, the lifecycle refuses removal and the
lead investigates the evidence store before any manual recovery step.
Restore also finishes a pending sealed disposal. An unused start
can be disposed of the same way. Archives remain outside the save tree.
`python -m tools.starts restore-userdir ARCHIVE` restores a reported archive path
or archive basename, verifies its hashes and archives any current userdir first.
No command opens the sealed source for writing or launches the game.

## Recording a run

Each admission gets one row in the [tracked ledger](../data/evaluation/runs.jsonl),
written by `tools/run_ledger.py record` ([campaign procedure](operations/campaign-run.md#start-and-close)).
That row is the one numeric record of the run. The study's dated record holds the
run's notes and presents its numbers through generated tables or by citing the ledger
(`python -m tools.run_ledger totals --study ISSUE` gives attempts, wall seconds,
the provider subtotal and separate amounts used for admission). The dated record
links to those values.
A short issue comment may announce the run and link its ledger row.
Evaluator headlines go into the [metrics snapshot](../data/evaluation/run-metrics.jsonl)
with `python -m tools.evaluate evaluate-table RECORDS --snapshot data/evaluation/run-metrics.jsonl`,
and a record's generated tables are regenerated with
`python -m tools.evaluate evaluate-table data/evaluation/run-metrics.jsonl --write RECORD`. The fast checks
validate every ledger row and reject stale generated tables.

## Fresh-world Wave 2 live validation (#1104)

The [dated record](acceptance/2026-12-01-wave2-live-validation-1104.md) scores
the five frozen checks across the two admissions at `65197882`. The opening
admission verified play, Board continuity and native exit. Resume carried the
Board exactly, then ended with zero game inputs and a Stop Rule 2 native closure
fault. The [run ledger](../data/evaluation/runs.jsonl) holds the admission totals.

<!-- evaluate-table study=1104 lineage=wave2-validation-1104 core=4 binding=cdda:3 -->
| Run | Arm | Start | End | Game h | Decisions | Setup | Routine pace | Long activities | Out of play | UI | Interruptions | Longest stall | $ / decision | Large rewrites |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| wave2-validation-1104-a01 | wave2-validation | S2 | budget | 6.78 | 504 | 38 | 2.7 | 5 · 5.42 h | 65% | 49% | 16% | 21 | 0.0079 | 39% |
| wave2-validation-1104-a02 | wave2-validation | S2 | — | — | 0 | 0 | — | 0 · 0.00 h | — | — | — | 0 | — | 0% |
<!-- /evaluate-table -->

## Fresh-world Wave 2 live validation (#1115)

The two admissions at `7978fe0d` verified Strategic Board transport, resumed
play at a zero-second reload gap and closed with native exit zero. The live
curator stayed at its baseline after an upstream rate limit on each admission.
[Acceptance record](acceptance/2026-12-01-wave2-live-validation-1115.md) · [Run ledger](../data/evaluation/runs.jsonl)

<!-- evaluate-table study=1115 lineage=wave2-validation-1115 core=4 binding=cdda:3 -->
| Run | Arm | Start | End | Game h | Decisions | Setup | Routine pace | Long activities | Out of play | UI | Interruptions | Longest stall | $ / decision | Large rewrites |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| wave2-validation-1115-a01 | wave2-validation | S2 | budget | 1.72 | 424 | 21 | 5.0 | 1 · 0.96 h | 50% | 42% | 8% | 21 | 0.0064 | 26% |
| wave2-validation-1115-a02 | wave2-validation | S2 | operator_stop | 0.95 | 171 | 2 | 6.5 | 0 · 0.00 h | 64% | 46% | 18% | 11 | 0.0065 | 26% |
<!-- /evaluate-table -->

## Fresh-world Wave 2 live validation (#1128)

The three admissions at `617a7cfe` ended Partial (`4` Pass, `1` Fail, `1`
Unverified): they verified live `curator-knowledge/6` publication (`v0`→`v19`,
`139` `curator-fact/7` records), nine covered `#1118` cuts (`uncovered_turns: 0`),
Strategic Board byte-for-byte transport across actor handoff and two `0 s` CLI
Resumes (with seven intermediate cut digests unverified independently), an
`ok`→`stale` delivered-knowledge premise transition with predecessor-blocker
reassessment, `23/23` usable live reflections with spend isolation, and
custody/provenance, while failing the `#1120` curator-hygiene row on two
exercised sub-checks (coarse `mara-vale` temporal alignment closing at exclusive
step `106` over step-85 frame `-3302` and one ungrounded cross-window synthesis
edge resolving `stale` with `needs_review: true`).
[Acceptance record](acceptance/2026-12-01-wave2-live-validation-1128.md) · [Run ledger](../data/evaluation/runs.jsonl)

<!-- evaluate-table study=1128 lineage=wave2-validation-1128 core=4 binding=cdda:3 -->
| Run | Arm | Start | End | Game h | Decisions | Setup | Routine pace | Long activities | Out of play | UI | Interruptions | Longest stall | $ / decision | Large rewrites |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| wave2-validation-1128-a01 | wave2-validation | S2 | operator_stop | 6.51 | 370 | 32 | 4.0 | 4 · 5.70 h | 70% | 55% | 15% | 22 | 0.0064 | 22% |
| wave2-validation-1128-a02 | wave2-validation | S2 | operator_stop | 15.93 | 164 | 1 | 3.0 | 8 · 15.51 h | 77% | 61% | 17% | 29 | 0.0084 | 16% |
| wave2-validation-1128-a03 | wave2-validation | S2 | operator_stop | 0.01 | 23 | 1 | 0.4 | 0 · 0.00 h | 77% | 64% | 14% | 8 | 0.0083 | 21% |
<!-- /evaluate-table -->

## Consolidated live curated Wave 4 validation (#1142)

Admission 1 at `077979ed` (Spry / Morgan Hale) halted cleanly under Stop Rules 2
and 4 (`2` Pass, `1` Fail, `3` Unexercised on the six required rows; optional
deferral row Pass; `#387` and `#136` required core stay open): it verified
`#1138` reflection efficiency (`94.69%` cache reuse, `$0.0061`/call mean),
`#1139` Board steering and setup filter recovery, `7/7` `#1141` intermediate
Board commit byte verification plus byte-identical inside-admission handoff,
two covered `#1118` cuts (`uncovered_turns: 0`), `21/21` pixel-accurate
`curator-fact/7` records across `v0`→`v4` with zero `#1120` regressions, and
live `#1125` capacity-deferral handling, while twin upstream stream-start
provider errors aborted Actor 002 (`normal_native_exit_zero: false`) and three
consecutive capacity deferrals stopped live curation before window 3 advanced
and before live `#1136` hygiene.
[Acceptance record](acceptance/2026-12-03-wave4-live-validation-1142.md) · [Run ledger](../data/evaluation/runs.jsonl)

<!-- evaluate-table study=1142 lineage=wave4-validation-1142 core=4 binding=cdda:3 -->
| Run | Arm | Start | End | Game h | Decisions | Setup | Routine pace | Long activities | Out of play | UI | Interruptions | Longest stall | $ / decision | Large rewrites |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| wave4-validation-1142-a01 | wave4-validation | S2 | infrastructure | 0.19 | 128 | 18 | 4.0 | 0 · 0.00 h | 55% | 48% | 6% | 13 | 0.0055 | 6% |
<!-- /evaluate-table -->

### Consolidated live curated Wave 6 re-validation (#1156)

Fresh unseen standard-build `S2` lineage (`wave6-validation-1156`, world
Waucousta, survivor Morgan Hale) at `dbb5f096` (`campaign-run/15`,
`player-host/14`, `curator-knowledge/6`, `delivered-knowledge/5`,
`curator-runner-config/3`, `spectator-view/4`), halted cleanly after Admission 1
under Stop Rule 2 (`2` Pass, `2` Fail, `2` Unexercised on required rows;
optional `/curator/session/<id>` Pass, `#1154` and `#1155`/`#1125` Unexercised
— `#387`, `#445`, and `#136` core stay open). Admission 1 survived `24.04`
in-game hours (`Spring day 61 8:00:00 AM` → `Spring day 62 8:02:22 AM`) with
`normal_native_exit_zero: true`, `0` unpriced attempts, `0` capacity deferrals
across `4/4` advancing curator windows (`v0`→`v6`), `4/4` covered `#1118` cuts
(`uncovered_turns: 0`), `14/14` `#1141` raw-byte Board commit verifications,
`#1138` reflection efficiency (`94.34%` cache reuse, `$0.00685`/call mean),
`#1139` Board steering (`5/5` earned pins, live setup filter recovery), and
`4/4` live spectator probes including `/curator/session/<id>`. Independent
pixel auditing caught one `#1120` covered-frame step-`153` flashlight-activation
alignment defect (`0` live `#1136` hygiene passes ran), and autonomous
`player_finish(disposition="cannot_continue")` after CDDA's unknown
quit-confirmation delivery caused `driver.outcome: "interrupted"` and clean
CLI Resume refusal.
[Acceptance record](acceptance/2026-12-03-wave6-live-validation-1156.md) · [Run ledger](../data/evaluation/runs.jsonl)

<!-- evaluate-table study=1156 lineage=wave6-validation-1156 core=4 binding=cdda:3 -->
| Run | Arm | Start | End | Game h | Decisions | Setup | Routine pace | Long activities | Out of play | UI | Interruptions | Longest stall | $ / decision | Large rewrites |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| wave6-validation-1156-a01 | wave6-validation | S2 | custody | 24.04 | 204 | 23 | 4.0 | 7 · 23.18 h | 57% | 34% | 23% | 13 | 0.0063 | 10% |
<!-- /evaluate-table -->
