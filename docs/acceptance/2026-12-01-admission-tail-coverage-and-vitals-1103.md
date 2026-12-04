---
owner: lead
status: historical
kind: study
date: '2026-12-01'
scope: '$0 offline replay of curator admission tails and player-visible critical vitals across six sealed #1060 and #1084 admissions against Wave 2 at c84a4e15'
---

# #1103 admission-tail coverage replay and critical vitals

## At a glance

- **No-Go for a production catch-up change before #1104.** Keep the published coverage watermark and explicit incomplete-coverage disclosure. The archive can supply all 140 uncovered operation rows and all 135 associated verified PNGs. Extracting and publishing useful knowledge from those inputs is a separate step.
- **The sealed stores extend beyond the last live poll by one operation in each admission.** The `16 / 23 / 22` #1060 Lineage 2 poll backlogs are `17 / 24 / 23` sealed operation tails. Each extra row is a terminal Quit EOF with unknown delivery and no image. The #1084 Resume gap is exactly `32 = 31` framed operations plus that EOF row.
- **The only observed death was #1060 Lineage 2 Admission 3.** Lineage 1 stopped at character creation. In the actual death, the retained HUD exposed the worsening head bar and cold status. The live curator received some earlier night frames, and the deterioration after sleep and the death screen were outside its final window.

[Issue #1103](https://github.com/CVX-Hull/enactive/issues/1103) · [Fresh campaign #1104](https://github.com/CVX-Hull/enactive/issues/1104) · [#1060 campaign](2026-11-28-fresh-world-continuous-memory-campaign-1060.md) · [#1060 behavioral deep dive](2026-11-28-continuous-memory-behavioral-deep-dive-1060.md) · [#1084 campaign](2026-11-29-post-wave-s2-live-validation-1084.md)

## Exact sealed replay

Source `c84a4e150d8fba3acea6186883fb00f102aaceea`. The replay rehashed all 3,830
files in six input seals and checked the watch-bound run identities. The runner's
step is a one-based, actor-local operation position ordered by creation time and
operation ID. The SQLite insertion ordinal and PNG source suffix are separate.
A frame count is a count of verified source IDs, including distinct captures with
identical pixels. The coverage column is the live published stamp, with its
contiguous operation prefix independently reconstructed from accepted runner
windows. Each row's stamp session is the run name shown in the second column.

| Sealed admission | Run name | SQLite operations / PNGs | Live tag, actor:step | Covered operations | Last poll backlog | Sealed tail operations / PNGs | Boundary grooming after live |
| --- | --- | ---: | --- | ---: | ---: | ---: | --- |
| [#1060 Lineage 1 opening](../../data/evidence/continuous-memory-1060-admission-01.sha256) | `continuous-memory-1060-a01` | 15 / 15 | `v0`, null stamp | 0 | 14 | 15 / 15 | Absent. No published admission |
| [#1060 Lineage 2 opening](../../data/evidence/continuous-memory-1060-lineage2-admission-01.sha256) | `continuous-memory-1060-lineage2-a01` | 178 / 176 | `v6`, `001:161` | 161 | 16 | 17 / 16 | Completed `v6 → v8` |
| [#1060 Lineage 2 continuation](../../data/evidence/continuous-memory-1060-lineage2-admission-02.sha256) | `continuous-memory-1060-lineage2-a02` | 429 / 427 | `v20`, `001:405` | 405 | 23 | 24 / 23 | Completed `v20 → v24` |
| [#1060 Lineage 2 fatal admission](../../data/evidence/continuous-memory-1060-lineage2-admission-03.sha256) | `continuous-memory-1060-lineage2-a03` | 394 / 392 | `v37`, `001:371` | 371 | 22 | 23 / 22 | Completed `v37 → v39` |
| [#1084 opening](../../data/evidence/post-wave-s2-validation-1084-admission-01.sha256) | `post-wave-s2-validation-1084-a01` | 328 / 325 | `v13`, `001:296` | 296 | 31 | 32 / 31 | Intentionally skipped for Resume trial |
| [#1084 Resume](../../data/evidence/post-wave-s2-validation-1084-admission-02.sha256) | `post-wave-s2-validation-1084-a02` | 462 / 459 | `v30`, `002:161` | 433 | 28 | 29 / 28 | Absent. Campaign stopped after this admission |

The figures below account for every actor in the six admissions. The final frame
is identified by its exact source suffix appended to the sealed session ID in
the same row. The cut-off is the last sampled actor step. The final actor's
settled host record followed the last poll in every admission.

| Admission | Sealed session ID | Actor | Operations / PNGs | Covered / last sampled step | Final step and operation ID | Final framed step / source suffix |
| --- | --- | --- | ---: | ---: | --- | --- |
| #1060 Lineage 1 opening | `f92b35a8c21d725d3a456da073f92b2b` | `001` | 15 / 15 | 0 / 14 | 15 `8b511c4e18954e8985ddeb5c94ad0411` | 15 / `-179` |
| #1060 Lineage 2 opening | `2b837f3aecbb3da2ac53cc654aa04c91` | `001` | 178 / 176 | 161 / 177 | 178 `8a33010e90694195868753028bcb03f5` | 177 / `-7203` |
| #1060 Lineage 2 continuation | `5866ccc0749e7f96c9d27b3625a2cc8a` | `001` | 429 / 427 | 405 / 428 | 429 `8a6472faf74a4cf3ab10723d8408304a` | 428 / `-21630` |
| #1060 Lineage 2 fatal admission | `0b3243f3447ddf1777afe64cd044c4bb` | `001` | 394 / 392 | 371 / 393 | 394 `309b4f77aedb4f378cf8a791ac02f748` | 393 / `-20931` |
| #1084 opening | `cec6d63f68d54156be9f2ffc87ca5b82` | `001` | 296 / 294 | 296 / 296 | 296 `d9c9d61ba54f4f9cbb2b2ecb825f869f`, sealed handoff | 295 / `-10677` |
| #1084 opening | `cec6d63f68d54156be9f2ffc87ca5b82` | `002` | 32 / 31 | 0 / 31 | 32 `539205bcc18e45608f8d04a19d1cd1c8` | 31 / `-11786` |
| #1084 Resume | `43d3fb93ab1c4a578cf55f01569b357d` | `001` | 272 / 270 | 272 / 272 | 272 `5b8a39098aab44dabbea067fde31aff2`, sealed handoff | 271 / `-13364` |
| #1084 Resume | `43d3fb93ab1c4a578cf55f01569b357d` | `002` | 190 / 189 | 161 / 189 | 190 `4cac505030184b27a8c2a8f09e8060d3` | 189 / `-24801` |

All six `watch-terminal.json` records say `custodian_terminal` with
`terminal_coverage_verified`, `cleanup_verified`, `custodian_receipt_unchanged`
and `manifest_unchanged` true. All six embedded receipts match `receipt.json` and
record revoked input authority and verified host quiescence and native absence.
Those checks establish mechanical custody closure. Curator coverage comes from
published stamps, including when the custodian records a normal exit.

| Boundary | `receipt.json` outcome / final host settlement | Custodian exit | `normal_native_exit_zero` | Last poll to receipt | Host settled after poll |
| --- | --- | ---: | --- | ---: | ---: |
| #1060 Lineage 1 creation stop | `player_cannot_continue_unassessed` / `cannot_continue` | 0 | false, native SIGTERM then exit 0 | 6.143 s | 4.709 s |
| #1060 Lineage 2 opening, living Save & Quit | `interrupted` / `cannot_continue` | 1 | true | 7.022 s | 6.582 s |
| #1060 Lineage 2 continuation, living Save & Quit | `interrupted` / `cannot_continue` | 1 | true | 12.760 s | 12.657 s |
| #1060 Lineage 2 death then Quit | `interrupted` / `cannot_continue` | 1 | true | 6.570 s | 6.116 s |
| #1084 opening, operator finish-up | `player_external_stop_complete_unassessed` / `external_stop_complete` | 0 | true | 4.887 s | 4.629 s |
| #1084 Resume, budget finish-up | `player_external_stop_complete_unassessed` / `external_stop_complete` | 0 | true | 0.506 s | 0.056 s |

The user-visible Save & Quit in the two living #1060 rows establishes their
historical ending class. Their `cannot_continue` host settlement would fail
the current Wave 2 Resume accepted-finish check. The replay uses #1084's
actual predecessor and the pinned `v13` objects in its successor to run the
current `_tail_gap` calculation. It returns `296 / 328` and `32` uncovered,
matching the sealed Resume summary. This replays the disclosure, without
reissuing Resume against historical `campaign-run/14` data.
[Wave 2 Resume](../../tools/campaign_resume.py) · [Curator coverage contract](../contracts/curator.md#coverage-stamp-curator-coverage2)

## Eligibility and why the tails stayed open

The archive projection was run with `offline_archive=True` and the verified
original run name, actor directory and operation order. The same files fail
the normal projection as obsolete `campaign-run/14`. Archival projection
retains a custody operation even if its result is terminal `unknown`. A source
must be present and match its indexed SHA-256 to enter the frame allowlist.
The separate live snapshot admission requires a terminal row and, while
the actor is running, a whole matching host result and no outstanding native
collection. Replaying this predicate on final evidence makes the distinction
visible for the five EOF rows. Each had a terminal row and a matching host
result, but its unknown transport receipt had no collection. The ended-actor
predicate accepts each row while retaining the unknown result and empty frame.
[Archive projection](../../harness/trace/projection.py) · [Snapshot prefix](../../harness/trace/snapshot.py)

| Boundary and actor | Tail steps in sealed projection | Archive operation rows eligible / excluded | Verified tail PNGs eligible / excluded | No PNG / operation outside running snapshot prefix |
| --- | --- | ---: | ---: | --- |
| #1060 Lineage 1 creation stop, `001` | 1–15 | 15 / 0 | 15 / 0 | 0 |
| #1060 Lineage 2 opening, `001` | 162–178 | 17 / 0 | 16 / 0 | 1 EOF at 178 |
| #1060 Lineage 2 continuation, `001` | 406–429 | 24 / 0 | 23 / 0 | 1 EOF at 429 |
| #1060 Lineage 2 fatal admission, `001` | 372–394 | 23 / 0 | 22 / 0 | 1 EOF at 394 |
| #1084 opening, `002` | 1–32 | 32 / 0 | 31 / 0 | 1 EOF at 32 |
| #1084 Resume, `002` | 162–190 | 29 / 0 | 28 / 0 | 1 EOF at 190 |
| Four living exits | All four tails | 102 / 0 | 98 / 0 | 4 EOF |
| One death | Fatal-admission tail | 23 / 0 | 22 / 0 | 1 EOF |
| One character-creation stop | Opening tail | 15 / 0 | 15 / 0 | 0 |

The two #1084 first actors have empty tails. Across all tails there were 135
terminal `completed` operations each with a verified PNG, five terminal
`unknown` EOF operations with no associated PNG, zero pending or non-terminal
operations, and zero missing or hash-rejected frame candidates. The creation
stop's unsampled row was a completed framed operation. In the five other
admissions the unsampled row was the frameless EOF. Treating either as an
extra drawn screen would invent evidence.

- **Cadence and teardown.** All six last poll backlogs were below the frozen
  `trigger_steps: 40` with ceiling 60, a 15 s poll interval and a 5 s tag-watch
  interval. Replaying `choose` on the final store also returns no window with
  only the final actor marked running, and one candidate window when that actor
  is marked ended. Replaying `restrict` and frame `positions` admits exactly the
  PNGs shown above at original actor steps. There was no started tail session or
  in-flight window at close. All six runner statuses were `ended/interrupted`,
  exit 130, with stderr recording SIGTERM. The final actor settled after the last
  poll and the custodian receipt arrived 0.506–12.760 s after that poll. The
  guardian then signalled the still-running curator and verified its process
  and group absence. Its 15 s teardown grace starts after termination is sent.
  [Runner scheduling](../../harness/curator/runner.py) · [SIGTERM handler](../../tools/curator_host/live_runner.py) · [Guardian teardown](../../tools/campaign_supervision.py)
- **Clean stop and death use the same mechanical boundary.** The watch HTTP
  worker exposes status and Pause. The guardian owns teardown. The custodian
  revokes input, closes the store under its bounded reader lock, and writes
  the receipt. The live runner stops on the receipt or close marker even if
  supervision has yet to signal it. A visible death is interpreted from frames,
  with no death-specific exception to scheduling. A longer wait in the
  guardian alone would still leave the runner without a permitted final read.
  [Watch worker](../../tools/campaign_watch.py) · [Custodian close](../../tools/campaign_run.py) · [Live poll](../../harness/curator/runner.py)
- **Handoff leaves a live store and time for a poll.** After Actor `001`
  quiesced in #1084, the live runner published short ended-actor windows
  `287–296` and `246–272` in the opening and Resume respectively. The Resume
  admission also covered Actor `002` through step 161. The first actor's sealed
  handoff row had no frame in either admission and was nevertheless covered.
  [Window and prefix logic](../../harness/curator/runner.py)
- **Boundary grooming keeps its inherited stamp.** In all three executed
  #1060 Lineage 2 passes, the replay fed the live tag's last-admission
  citations to the frozen grooming projection. None of the original citations
  fell in the corresponding tail. The only tail PNGs admitted to those
  grooming inputs were the final first-or-last boundary frames `-7203`,
  `-21630` and `-20931` respectively, each a title or Quit screen. Grooming
  preserved the live stamps at 161, 405 and 371. The fatal-admission groomer's
  host log also shows zero appended tail images. The creation stop had no
  grooming summary and `v0` supplies no last-admission stamp, so grooming
  preflight would skip it. [Groom command](../decisions/owner-decisions.md#lineage-spend-sleep-contracts-1166-1178) · [Grooming trace selection](../../harness/curator/window.py) · [Grooming contract](../contracts/curator.md#admission-and-grooming)
- **Resume reads a pinned publication.** It checks terminal custody, accepted
  finish and spend, and uses the userdir fingerprint and reader/writer locks
  before pinning the export and reporting the gap. The evidence records no
  curation call inside Resume. A clean same-lineage source archive can supply
  player reads independently of whether a curator has cited those frames.
  [Resume preflight and pin](../../tools/campaign_resume.py) · [Player source reads](../contracts/player-ports.md)

## Catch-up options and feasibility verdict

The table counts potential closure if each candidate window produces a confirmed
contiguous publication. A stamp records the extent of a read window. It can
include an EOF row as observed evidence with unknown delivery. It conveys no
saved outcome, no frame for EOF and no guarantee that any particular fact was
written. An empty submission outcome may advance the examined cursor without
publishing any stamp. Budget refusal, flex deferral, gate failure or an unconfirmed
tag can leave every associated gap open.

| Option | Potential closure on these six admissions | Extra work and timing | Risk and judgment |
| --- | --- | --- | --- |
| **A. Keep explicit disclosure** | 0 closed. Open 140 operations / 135 PNGs across six tails. The #1084 Resume pin still discloses 32 operations. | Zero extra model sessions, $0 and zero added critical-path wait. | Keeps the current custody, publication and schema rules. Missing facts remain a visible evaluation limitation. |
| **B. Separate admission extraction before Resume, or bounded evidence reuse during grooming** | Along the three observed continuation edges, one extraction each could cover 73 operations / 70 PNGs. Open 67 / 65 across three tails, including the actual death and creation stop. With a future admissible Resume from #1084's final stop, four living tails could contribute 102 / 98, leaving 38 / 37 across those two non-Resume stops. Ordinary or expanded grooming alone closes 0 coverage gaps. | Three serial sessions across the observed boundaries, one before each of two manual #1060 continuations and one before the #1084 Resume. A distinct post-seal extraction before the already-exercised death grooming could add 23 / 22, for four sessions covering 96 / 92 and leaving 44 / 43. That extension needs a separate trigger and spend authorization. | Best custody isolation. Use a verified immutable predecessor and the original window provenance. An extraction must precede grooming and the final Resume pin under a single-writer protocol. Invoking it while Resume already owns the writer lock would conflict with normal curator locking. Broader grooming input could produce cited durable lessons while leaving the inherited stamp unchanged. |
| **C. One bounded final live tick in supervision** | One ended-actor window per admission could cover all 140 operations / 135 PNGs, including 23 / 22 after death and 15 / 15 from creation, if sealed-equivalent evidence is available and all six windows publish. This is an upper bound. | Six model sessions across the sample, plus poll/wake scheduling if a final tick waits on polling. A strict close-out bound may abort a session and leave its gap open. | Requires a new handoff from actor settlement to a verified snapshot or sealed read before the guardian reaps the runner. Keep input revocation and process cleanup independent. Waiting on a live store or flex provider inside custody close increases stop and accounting risk. A post-close immutable read would need a different runner lifecycle to the current receipt exit. |

The observed curator route was `openai/gpt-6.1-terra` on Flex. Across 42
accepted admission windows, exact proxy charges span $0.024914–$0.089639
and the session summaries record 36.451–133.816 s. The closest measured
analogues are only two sub-trigger handoff windows, of 10 and 27 steps.
They took 36.451–79.837 s and cost $0.024914–$0.054742 each. Use these as
planning references for one extra window, not a latency promise or a cap.
Actual authoring, cache reuse, queue delay, costs and outcomes for terminal
windows are unknown.

For the requested Gemini sensitivity, the 1 December 2026 API list rates
per million uncached input, cached input and output tokens including thinking
are $0.75 / $0.0375 / $3.75 for Hydrogen Flex and $2 / $0.10 / $10 for Carbon or
Argon Flex. Standard is twice Flex for these models. Repricing the two Terra
handoff-window token ledgers with those rates yields the illustrative totals
below. This arithmetic holds observed prompt, cache and completion counts fixed.
Gemini tokenization, cache, and wall time are unmeasured, and Gemini is not the
pinned curator route. The replay report includes the wider 42-window range.
[Google Gemini API list prices](https://aistudio.google.com/docs/pricing#gemini-4-hydrogen) · [1 December price changes](https://aistudio.google.com/docs/pricing#gemini-4-carbon)

| Extra sessions | Terra-observed latency analogue, per boundary | Hydrogen Flex | Carbon or Argon Flex |
| --- | ---: | ---: | ---: |
| A, zero | 0 s | $0 | $0 |
| B, three observed continuation edges | 36.451–79.837 s | $0.099–$0.219 | $0.263–$0.585 |
| B, four windows including one additional boundary | 36.451–79.837 s | $0.132–$0.292 | $0.351–$0.780 |
| C, six possible final ticks | 36.451–79.837 s plus scheduling | $0.197–$0.439 | $0.527–$1.170 |

**Feasibility verdict: No-Go before #1104, keep explicit disclosure.** A distinct
immutable-predecessor admission session is technically feasible using the existing
`curator-coverage/2` fields. Zero schema bumps would still require correct
original provenance, contiguous publication confirmation, spend reconciliation,
a bounded failure path and coordination with the writer lock and export pin.
The open tails are established, while additional useful knowledge and a benefit
to live continuation remain unmeasured. #1084 Resume already pinned and disclosed
its gap. #1104's frozen question is working-state and temporal knowledge continuity.
Adding automatic extraction or shutdown waiting now would add a separate runtime
dependency for that validation. Keep a revisit condition of a documented Resume
miss or stale fact attributable to an eligible predecessor tail. At that point
compare a pre-Resume sealed extraction with the disclosed baseline and require
exact frame provenance, unchanged input and custody deadlines, and bounded
spend and settlement failure with truthful incomplete coverage. No runtime
change or schema migration is warranted by this offline study.
[R-CONTROL-BLOAT](../risks.md) · [S-MIGRATION](../standards/migration.md) · [C-SPEND](../controls.md) · [#1104 scope](https://github.com/CVX-Hull/enactive/issues/1104)

## Critical vitals and visible HUD HP

The visual reading uses retained PNGs only. In the table, a frame suffix
appends to the full sealed session ID in the actor table. The step is the
actor-local archive position. The sampled sidebar shows qualitative segment
bars for head, torso and four limbs, a stamina bar and labeled need fields.
A blank `Pain`, `Thirst` or `Hunger` field establishes only that the field
has no visible reading. Ambient `Temperature: -` and the body's `Heat` label
are separate. Numeric base HP on a character panel differs from remaining HP.

| Admission and actor step | Frame suffix | Directly visible evidence |
| --- | --- | --- |
| #1060 Lineage 1 opening, `001:15` | `-179` | Final `POINTS` editor shows the Survivor pool text and build ratings. Earlier captures show title, world creation, loading or the editor. All 15 are pre-play. There is no in-play vitals HUD or fatal scene. |
| #1060 Lineage 2 living opening, `001:169 / 173 / 175 / 177` | `-6903`, `-7140`, `-7144`, `-7203` | Green head, torso and limb bars, stamina, `Chilly` and a blank Pain field. The log has a head-hurt message. The character panel exposes local cold effects and partially overlays the HUD. The Save & Quit prompt still leaves the sidebar visible. The final title confirmation has no gameplay sidebar. |
| #1060 Lineage 2 living continuation, `001:423 / 424 / 426 / 428` | `-21497`, `-21521`, `-21573`, `-21630` | Green body bars, stamina, `Heat: Comfortable`, `Thirst: Slaked`, blank Pain/Hunger and log messages about extremities getting warm. The character panel and save prompt leave parts of the HUD visible. The final title confirmation has no gameplay sidebar. |
| #1060 Lineage 2 fatal admission, `001:363 / 368 / 371` | `-18603`, `-18755`, `-18988` | Spring day 63 at night. The first frame shows `Thirsty`, `Hungry`, `Heat: Comfortable` and green head/limb and stamina bars. The dark world and sleep prompt leave the readings legible. At the final live window step, the prompt says the character has trouble sleeping and shows `Tired`, `Slaked` and `Comfortable`. The final live curator log confirms all three images were appended. |
| #1060 fatal admission, `001:372 / 373 / 376` | `-19228`, `-19561`, `-19770` | First uncovered frame at 11:00 PM says the character fell asleep and his head is getting chilly. At 4:41:02 AM the character has woken and the HUD shows `Very cold!` in drizzle, with a critically depleted red head bar and a much fuller torso bar. Later the engine and heater start messages are visible while the head remains red and `Thirsty` and `Hungry` are displayed. |
| #1060 fatal admission, `001:379 / 381 / 384` | `-19990`, `-20179`, `-20363` | Freezing interruption remains visible after heater use. The character panel reads `Base HP: 85` and lists cold head, cold mouth, chilly arms and damp or wet body parts. The remaining head bar at the top right is red dots. The wait menu later opens with the cold sidebar still visible. Pain has no legible numeric reading. |
| #1060 fatal admission, `001:385 / 389 / 393` | `-20444`, `-20673`, `-20931` | `The End` at Spring day 64 4:44:58 AM overlays part of the HUD. The head indicator is depleted, the right arm indicator is yellow, and the log shows repeated head-hurt messages, loss of Structural Integrity and a limb break. Expanded history exposes the injury messages again. The ending title frame carries none of that HUD evidence. The exact remaining head HP and fatal engine mechanism are unknown from these pixels. |
| #1084 opening, `002:26 / 27 / 29 / 31` | `-11696`, `-11723`, `-11784`, `-11786` | The dark interior shows green head, torso and limb bars, stamina, `Comfortable` and blank Pain/Thirst/Hunger fields. The character panel overlays part of the screen and the save prompt leaves the sidebar readable. Title Quit confirmation removes the gameplay HUD. |
| #1084 Resume, `002:182 / 183 / 186 / 187` | `-24530`, `-24629`, `-24728`, `-24730` | Green body and stamina bars, `Comfortable`, and `Slaked` during blanket crafting. Pain and hunger are blank in the unobstructed views. The newly worn blanket, character panel and Save & Quit prompt are visible. The subsequent title screens at steps 188–189 have no gameplay HUD. |

**Why the knowledge omitted this signal.** The late-night trajectory from sleep
through waking injured, the freezing interruptions and the death screen lies in
the 22 framed uncovered steps. The final live curator window logged 16 appended
images, including the earlier night frames and the sleep prompt at step 371.
Boundary grooming logged 11 appended images and zero from that tail. Its only
admitted tail boundary image was a title frame and it did not request it. Thus
frames showing the earlier bars reached the live curator, while the critical change never reached
the live curator or groomer's image inputs. The sealed `v39` fact texts contain
243 facts and zero matches for the replay's HP, hit-point, body/health-bar or
broken-head text scan. This scan is a check for explicit wording. The repository
does contain earlier source-linked cold observations and outcomes, including
`rowan-very-cold-in-eastern-sedan` and
`brazier-wait-wet-cold-outcome`. The evidence supports selective authoring and
a missing window, with no general sidebar or darkness failure. It gives no
basis to infer why the model chose to omit a particular early reading.

**Division of responsibility.** The player reads the current frame for transient
vitals. The #1094 Strategic Board situation or a critical blocker can carry a
still-actionable concern across cuts and handoffs, with a recheck cue and source
reference where eligible. Earlier or unavailable references remain fallible
under the Board's source-pin rules. Durable, source-linked observations can
capture a reusable hazard cue, the conditions under which it appeared and an
observed outcome. Game-neutral curator guidance already asks for reusable
descriptions with conditions and uncertainty. Any future guidance change can
ask for durable precursor/outcome pairs when they matter. Grooming can repair
those claims from admitted evidence while retaining the original coverage stamp.
Tail coverage controls evidence availability. Interpretation of CDDA's sidebar
stays in the playing system under ADR006 and P-GENERALITY.
[Strategic Board](../contracts/player-host.md#strategic-board) · [Curator authoring prompt](../../tools/curator_host/prompt.md) · [Grooming guidance](../../tools/curator_host/grooming.md) · [ADR006](../decisions/006-computer-control-boundary.md)

## Reproduction and handoff

The sealed output bundle is
[`admission-tail-coverage-replay-1103`](../../data/evidence/admission-tail-coverage-replay-1103.sha256)
(`2` files, `74,052` bytes: `replay.py` `709e4373…` and `report.md` `1bfb7f35…`,
indexed in [`data/evidence/index.json`](../../data/evidence/index.json)).
The six input seals above already exist. Run from the repository root at
`c84a4e15` with the six input bundles available in `.runtime/evidence`:

```sh
common_dir=$(git rev-parse --git-common-dir)
evidence_dir="$common_dir/../.runtime/evidence"
study_dir="$evidence_dir/admission-tail-coverage-replay-1103"
"$common_dir/../.venv/bin/python" "$study_dir/replay.py" --evidence-dir "$evidence_dir" | cmp - "$study_dir/report.md"
```

Use `--format json` for the same operation-level data with structured fields.
The replay runs archive projection and window selection in an owned temporary
directory. It used $0 in provider spend, zero game launches or inputs, and
zero writes to the six sealed admissions. The coverage estimates are offline
counterfactuals and the visual readings are a manual inspection of the cited
frames. No native or paid validation took place.
