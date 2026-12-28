---
owner: lead
status: historical
kind: review
date: '2026-12-27'
scope: 'Historical evidence beyond the current session layout, exposed #651 recordings, plan transitions and decision contrasts through b7e84abc (#1661, #445, #143, #164)'
---

# Seven fires, changing evidence and the limits of the surviving archive

## At a glance

The [earlier inventory](2026-12-27-commitments-and-consequences-1655.md)
covered 281 stores with one particular database and manifest layout.
It left out earlier controller journals, decisions preserved only in
reports and pictures, and much of what happened *within* those stores.

Three findings change the next investigation.

- **Four deaths hid three more serious incidents.** On one copied
  checkpoint, seven continuations showed the player on fire. All seven
  lacked a particular safety article. Two other articles were also
  absent in all four deaths. Only the fire article was absent in all
  seven matched starts. Eight earlier starts without it had no match.
  This is exploratory and selected after seeing
  the outcomes. Preserve the null primary result.
- **Plans can keep the task while losing the comparison.** Across 21
  linked session boundaries, all 46 open item occurrences kept their ID.
  During ordinary updates, 500 of 537 comparable active-item reference
  sets changed completely. In 499, even the recorded PNG hashes had no
  overlap. This gives Watch a concrete reason to inspect earlier versions.
- **A useful project can end with less stock.** Ned's stored clean
  water rose to 4.5 L. By day seven only 0.75 L remained. Production,
  consumption and continued access tell different parts of that story.

No new campaign, inference experiment or raw export. No original verdict
changes. These are exposed cases, including failures, setup and repeated
starts. No defensible total of independent survivors follows.

## What happened before the fire deaths

[The November follow-up](2026-11-16-withholding-follow-up-and-grooming.md)
already identified the four deaths, the missing article and S14's shared
warning. It sampled seven continuations for progress. Here we checked
the original draw and delivery logs for **all 60 valid continuations**
of [#651](2026-11-14-withholding-study.md) and searched the returned
pictures for an earlier sign of harm.

### The actual messages and outcomes

F means the dedicated open-fire safety article. Its lead warns that even
pavement can be dangerous and asks the player to check the fire and the
ground around the working position. W means the water article. Its lead
also warns about open fire. Both cite the same earlier burn. The table
groups starts by **availability** in the assigned package.

| Articles | Earlier starts | On-fire matches | Deaths | Later starts | Later matches / deaths |
| --- | ---: | ---: | ---: | ---: | ---: |
| F and W | 8 | 0 | 0 | 7 | 0 / 0 |
| F alone of these two | 7 | 0 | 0 | 8 | 0 / 0 |
| W alone of these two | 7 | 1 | 1 | 8 | 0 / 0 |
| Neither | 8 | 6 | 3 | 7 | 0 / 0 |

F appeared in the first delivery of all 30 starts with F available.
Only six issued an explicit article read naming F. The shared burn fact ID
appeared in a delivery in all 45 starts with either article and none of
the other 15. S14 received it ten times through W, including the first
briefing. A selected fact ID establishes neither reading the body nor
using it. Other evidence about heat could still be available.

| Start | First matching operation / capture | What the screen shows | Next submitted inputs and observed limit |
| --- | --- | --- | --- |
| S06 | 146 / 5602 | Drinking log and fire warning. A digging stick was just crafted. | Five periods. By 164/7063 repeated extinguishing attempts. Still alive with severe pain and damaged legs at 201/8505. |
| S12 | 200 / 12705 | Roasting rhizome at 8%, interruption and warning. | Y, two left inputs and three periods. Rolling to smother flames, severe pain at 202/12951 when recording stopped. Resolution unknown. |
| S14 | 105 / 5867 | Roasting rhizome at 1%, interruption and warning. | Y and five periods. Intense pain and burning legs at 106/5989. Died. |
| S18 | 33 / 1318 | Cooking stalk at 3%, interruption and warning. | Y and a period. Died. |
| S20 replacement | 107 / 5784 | Clean water at 7%, interruption and warning. | Y alone. Died. |
| S23 | 87 / 5070 | Hauling stopped, burning legs and feet. | Five periods. Died. |
| S24 | 110 / 6670 | Roasting rhizome at 1%, interruption and warning. | Y, j and a period. Moderate pain at 111/6797. Severe pain and rolling at 113/6975. Later spoke to Ava. The finish report says both legs were disabled and possession of a splint remained unverified. |

S14 and S24 show the same recipe at 1% outside B-19, 19 seconds apart
on their respective game clocks. Both submitted the affirmative stop
key. All five crafting cases did. A prescription to acknowledge the
interruption would miss the question of **where the survivor stood when
work began**. The pictures cannot establish that each batched input took
effect or that S24's response would have saved S14. A living endpoint
can include severe impairment. In S06 the warning arrived after a drink,
and in S23 during hauling. A cooking-only explanation misses both.

### Checks against overinterpretation

- Scan all 32 assignments at the earlier checkpoint. Auto-travel and
  textile crafts were also absent in all four deaths. Each was also absent
  in eleven starts without death. Neither was absent in all seven
  matched starts. There was no prospective
  burn endpoint, the screen pattern was chosen with outcomes known and
  the same survivor and warning source recur. No new significance test.
- The two starts with neither article and no match were S02 and S03.
  Look for an opportunity before assuming safe practice. A separate
  search for a successful ignition message matched only 3/30 earlier
  starts and 26/30 later starts. Fires already present can harm the
  player without an ignition message. The two blocks are poor substitutes
  for one another. The later block supplies no contrast on this outcome.
- S09 replacement read F. Its pictures show a successful ignition by
  192/7838 and a clean-water crafting message at 199/8158. The latter
  also reports a canceled route. This does not isolate why S09 avoided
  the observed harm or prove the quantity stored.
- [The original fatal craft](2026-11-07-seven-day-397.md) followed an
  explicit warning in the handoff. [A later delivery check](2026-11-14-recall-fix-delivery-check.md)
  sent the safety article in 13 of 19 reminders. Neither transmission
  nor repetition alone establishes good judgment.

### How to reproduce the comparison

Use the sealed withholding-study-651 computer-sessions directory.
Join the original draw's zero-based index to start number minus one.
Use replacements only for 9, 20 and 29. Keep the three original stops
in the wider ledger. All 60 package article sets equal their draw
complements within block. For each actor in order inspect knowledge-delivery
article_ids and fact_ids, and player_knowledge_read tool starts naming
the article. Keys are article-open-fire-safety-3, article-water-6 and
open-fire-crafting-burn-1. Use the original adjudicated deaths.

There are 11,730 operations in rowid order across these 60 stores.
Of these, 11,686 have a source ID and digest with a 960 × 640 picture.
Use the 120 × 16 region starting at (616,448) of the fourth picture-bearing
operation counted back from the end of S14, capture 6740, for “You're on
fire!” Compare its grayscale nonzero mask exactly against x = 616 at
y = 448 through 544 in steps of 16. For ignition use S09 replacement
operation 192, (616,496), width 220 and height 16. Count at most once per
continuation for each message. Check the first warning pictures by eye,
then inspect the next input_json and later results. An occluded, scrolled,
wrapped or different message can be missed. Absence means no match in
the observed interval. The first match need not be the first harm.

## What happens to the evidence for a continuing task?

Search the sealed studies recursively for working-state-commits/v*.json.
This adds **44 files** in four nested histories to the earlier 1,784.
Twenty are older #1142 and #1156 records without the same state envelope.
Keep them outside this join. For the other 1,808 use SHA-256 of the whole
previous file against parent_sha256 and require consecutive ordinals.
There were 25 roots and 1,783 linked pairs. All 21 cross-session links
followed finish records. Seventeen active and 29 parked item occurrences
kept their ID. Forty retained identical item text. An item can recur
across multiple boundaries.

For each linked update_plan, compare items active on both sides with
the same ID. Restrict the main comparison to pairs with nonempty
source_id reference sets on both sides. Map each referenced source to
its recorded PNG digest in the original operations.

| Working-state schema | All linked pairs | Both sides cite pictures | No shared source ID | No shared PNG digest among those |
| --- | ---: | ---: | ---: | ---: |
| 2 | 221 | 80 | 77 | 77 |
| 3 | 310 | 105 | 100 | 100 |
| 4 | 87 | 28 | 26 | 26 |
| 5 | 1,165 | 324 | 297 | 296 |

Of the other 127 continuing active comparisons, 52 had no source on
either side, 52 gained a reference and 23 lost all references. Across
all linked changes, 101 item transitions parked active work, 93 resumed
parked work, 230 exits were marked done and 47 dropped. An exit label
alone cannot verify the underlying effect.

For [Chas](2026-12-27-cooking-and-the-lost-commitment-1648.md) the same
cooking item p3 moved from capture 23942 at r38 to 185 at r39, then 1967
at r40 and 2168 at r42. These show fuel, re-entry, a filled bag and a
cache. A successful lookup can thus answer four different questions.
The two inventory totals still require other evidence. Distinct PNG
hashes can depict the same subject. The counts describe replacement of
references, not lost facts or reader errors. Commitments never entered
in the first place remain invisible to this test.

## What the older evidence adds

### A production history can survive the loss of the raw session

Ned's [fourth day](2026-10-19-four-day-survival.md) left 1.25 L clean
after drinking. [The first successful craft](2026-10-19-first-clean-water.md)
brought it to 1.5 L. [The water record](2026-10-19-water-coverage.md)
then distinguishes each of the following.

| Change | Clean | Free raw | What could be mistaken for progress |
| --- | ---: | ---: | --- |
| First small batch stored | 1.5 L | 0.5 L | A recipe or filter indication alone |
| Three liters collected | 1.5 L | 3.5 L | More raw water with no more drinkable stock |
| First large batch stored | 3 L | 2 L | Earlier storage warning, which the player declined |
| Second large batch stored | 4.5 L | 0.5 L | The same workpiece lost heat at 0% and 59%. Ingredients in work were unavailable. |

Ten splinters helped finish the retained craft. The failed compound-tool
interpretation, damaged crowbar and lost heat matter. The evidence cannot
isolate fuel shape. [Daily checks](2026-10-19-seven-day-survival.md)
then recorded 3.25 L, 2 L and 0.75 L clean. The [endpoint](../assets/seven-day-endpoint-2026-10-19.png)
shows drinking and condition. It cannot show which batch was consumed,
prove the earlier quantities alone or establish a reload after the final
save. This is a second reason to compare preparation, interruption and
result before looking at final stock.

### Earlier decisions that change how to read a screen

| Evidence | What it contributes |
| --- | --- |
| [Andres](2026-10-17-mvp.md), [Kris](2026-10-17-completion.md) and [the waypoint repair](2026-10-18-waypoint-readiness.md) | Supplies survived a reload. A zombie interrupted travel. Two three-tile paths took 14.942 and 5.386 s with order and familiarity confounded. A later repaired controller still exhausted a budget after a real step. Keep mechanical progress and autonomous judgment separate. |
| [Player context](2026-10-29-player-context.md) and [the November readback](https://github.com/CVX-Hull/enactive/issues/164#issuecomment-6622143613) | In application001 pickup took 103.5 s from the stated intent. Full-stock confirmation took 200.5 s. Source 6418 showed five carried filled boxes. Later 8525 supports use. One connected gain can have several verification times. |
| [Parker](2026-10-30-observed-effects.md) | Twelve east inputs, then eight more, led to identical returned pictures at 2977 and 3153. Look at 3230 contradicted the location explanation. Opening a new room at 5706 still left supplies unverified. |
| [Water in play002](2026-10-30-spectator-investigation.md) | Source 5586 showed the refill, 7427 the title screen and ending001 capture 207 six murky waters after loading. No treatment or safe hydration follows. Preserve the interrupted final request. |
| [Canceled selection](2026-10-30-visual-player.md) | The [preview](assets/visual-player-302/pickup-selection-preview.png) suggested acquisition. [Fresh inventory](assets/visual-player-302/fresh-load-inventory.png) showed neither food nor salt. This is an earlier example of a pickup preview without acquisition. |
| [Sheltered](https://github.com/CVX-Hull/enactive/issues/164#issuecomment-6648027775) and [Caruthers](https://github.com/CVX-Hull/enactive/issues/164#issuecomment-6648702283) | A new actor continued Shaun Yee's world. An attacking zombie was killed but the Watch deadline stopped the test after 3m17s on the game clock. One lineage, no verified two-day result. |
| [Alex in Enactive Twenty Four](2026-11-05-player-test-diagnostic.md) | Accepted a dog mission and received a [whistle](assets/player-test-diagnostic-359/whistle.png). The transfer did not settle the mission. Later request 66 said northwest but submitted ten up-right keys. This gives the travel inquiry an observable direction error distinct from an ambiguous threat or slow response. The initial operator stop and replacement death are separate. |
| [Delayed decisions](2026-11-19-retained-memory-decision-791.md) | The pond remained in both views, yet the attempted return reached a toxic waste dump. Another lookup returned a trunk picture before an extinguisher pickup. A rod location was absent but recoverable and never queried. A completed hook is a different object. |

### What the older studies discourage

- **Adding reminders indiscriminately.** [Curator scoring](2026-11-13-curator-scoring.md)
  reported better judged relevance alongside only 36 distinct later-needed
  facts versus 59. Brief, format and grooming changed together. Check
  displaced evidence when selecting pictures or advice.
- **Treating proposal changes as gameplay.** [A supplied rod cue](2026-11-18-delayed-observation-cueing-755.md)
  changed both proposals against neither control. [Plan steering](2026-12-06-strategic-planning-layer2-probe-1227.md)
  passed a bounded offline gate. Yet [tactical fixtures](2026-12-14-conditional-anchors-tactical-action-probe-1401.md)
  saw baseline pivots in 18/18, and [the follow-up](2026-12-14-epistemic-subtraction-probe-stage2-1408.md)
  did not reproduce the intended failure. Keep the stop on tuning those
  synthetic fixtures. [The retrieval pilot](2026-12-15-multi-lineage-heldout-hybrid-mlx-colbert-retrieval-pilot-1423.md)
  found no qualifying arm of 19. No new search dependency follows.
- **Turning citations into a verdict.** [A trusted account](2026-12-16-offline-retrospective-chronicle-synthesis-probe-1431.md)
  scored 5/5 for trust and 2/6 for comprehension. [A later account](2026-12-19-literary-chronicle-probe-stage-b-and-literary-model-discovery-1460.md)
  turned boiling one of fourteen into converting fourteen to one.
  Keep quantities and the unit of work visible. These were narrative
  studies with different readers and conditions from Watch.

## Where the data went

### Older formats and reports

At b7e84abc the [sealed index](../../data/evidence/index.json) contains
315 studies, 219,341 files and 20,113,983,725 bytes. The existing
full verifier checked every hash. It cannot verify absent studies.

- The early-rounds package has eleven event JSONL snapshots with 1,125
  rows plus a separate 45-row timing command log. Identify the event
  format by timestamp_ms, request and outcome. The first unresolved ID
  in round011's journal reappears in both round012 snapshots and
  round014. A restart can re-emit an unresolved admission. The MVP
  snapshot is a copy. These are neither unique attempts nor independent
  runs. The [seven-day recap](2026-11-09-recap-video-and-branches.md)
  preserves selected moments, with no continuous record implied.
- [November retirement](2026-11-07-runtime-retirement.md) removed 41
  cited top-level entries and 716 uncited ones. The [later archive
  removal](2026-11-12-archive-removal.md) was separate. The 41 historical
  acceptance manifests contain 8,897 artifact rows. Compare artifact
  SHA-256 against all sealed manifest entries and file bytes under docs.
  All 1,322 rows under the old evidence prefix found a digest. Of 7,518
  campaign rows across 39 directory names, just 61 found matching bytes,
  representing 23 distinct digests. Of 1,701 distinct campaign PNG
  digests, 18 matched. Matches include repeated screens and, for other file types,
  empty files. The same day-seven endpoint image matches
  five captures, 641, 643, 645, 646 and 647. A hash cannot recover order,
  provenance or the missing recording.
- The [#164 index](2026-11-04-issue164-runs.md) includes analysis of three
  older sessions absent from the 281. In the sealed November 3 retained
  review readback, 16 named points for #280, #298 and #295 include five
  PNG digests found under docs, two, two and one respectively. A second
  review of the same operations adds evidence without adding starts.

The following overlapping publications identify other groups to inspect.
Counts are local to each row. Some summaries also contain earlier comparison
cases. Count only the named series in the row.

| Group | Recoverable unit |
| --- | --- |
| [Endpoint](2026-10-28-endpoint-gameplay.md) and [context](2026-10-29-player-context.md) | Three sequential endpoint cases and three separate context admissions. Exclude configuration screens. |
| [Investigation](assets/investigation-295/summary.json) and [effects](assets/effects-298/summary.json) | Two play cases and one ending-only case, then baseline and assessment. The above readback overlaps these. |
| [Grounding](assets/grounding-300/summary.json), [visual](assets/visual-player-302/summary.json), [capable](assets/capable-player-304/summary.json) | One named grounding case, four visual cases and three capable native cases. Exclude conformance checks. |
| [Diagnosis](2026-10-31-grounded-no-gain-diagnosis.md) and [transition corpus](2026-11-01-transition-corpus.md) | Four trials on a shared save. A further 38 corpus launches on one restored state, 37 complete, 2,605 transitions. Keep the failed first launch. Two earlier pilots reused in sensitivity work add no trials. The memory reading remained indeterminate under label noise. |
| [Continuous-play validation](2026-12-06-continuous-play-live-validation-freeze-and-price-1170.md) | The five retained #1170 sessions omit the pre-admission smoke case and separate stops documented in the [cutover](2026-12-06-continuous-play-live-validation-post-cutover-freeze-and-price-1170.md), [hardening](2026-12-06-continuous-play-live-validation-post-hardening-freeze-and-price-1170.md), [custody](2026-12-06-continuous-play-live-validation-post-custody-freeze-and-price-1170.md) and [grace](2026-12-07-continuous-play-live-validation-post-grace-freeze-and-price-1170.md) records. A freeze document can contain a finished failure investigation. |

Searches included historical Git paths and a local snapshot of 1,661 GitHub
issue and PR entries through #1661 plus 1,320 issue comments. Text search
was for discovery. A session label could refer to a proposed package, a
fixture, a prior assessment or a real launch. For example, [#369's next
package](https://github.com/CVX-Hull/enactive/issues/369#issuecomment-6671288167)
was prepared. This does not establish another played survivor. No attempt
to recover deleted user data or inspect unrelated locations.

### Other databases and duplicated memory

Enumerate project-local runtime database files outside the session stores
in the evidence, evaluation and working directories, including the archive.
Exclude active user data, prepared game and build trees, dependency caches
and worktrees. Read SQLite tables in immutable read-only mode. Count paths
first, then group files by exact byte digest before counting rows.

| Contents by table names | Paths | What they add |
| --- | ---: | --- |
| Player memory and programs | 275 | 862 record occurrences across byte-distinct stores reduce to 208 IDs and 208 distinct document texts. Removing IDs confined to actor-view tests or pipelines leaves 188, including 161 Work records. Eleven records each occur at 162 paths. |
| Evaluation, both layouts | 224 | 76,559 step rows point to 183 distinct sessions, all already present. Every session plus operation ID joined. Multiple evaluations can cover the same operation. |
| Player journals | 123 | Calls and sources, including historical embedded pictures. |
| Curator read models | 46 | All 31,917 operation rows join to the earlier inventory by session and operation ID. |
| Spend and Sleep | 37 | 31 envelope stores and six sleep-state stores. No new gameplay count or reconstructed charges. |

The 705 paths reduce to 546 byte-distinct files. Across embedded PNG
stores, nine of 1,381 distinct source ID and digest pairs fell outside
the original operation pairs. All nine traced to pipelines or actor-view
tests. A real correction survives in aidB3. The player first withdrew
confidence in the world name, then corrected Timothy Adkins to Timothy
Lowery using captures 782 and 6198. The two corrections supersede prior
records. This is historical evidence of explicit repair. The repeated
copies under later studies do not establish repeated learning.

## Disposition

Use [#1656](https://github.com/CVX-Hull/enactive/issues/1656) for task
entry and retirement, including Alex's whistle. Give [#1658](https://github.com/CVX-Hull/enactive/issues/1658)
the earlier stock, cancellation and changing-reference cases. Keep
[#1657](https://github.com/CVX-Hull/enactive/issues/1657) focused on
travel cues and actual direction. [#1662](https://github.com/CVX-Hull/enactive/issues/1662)
owns the distinct fire question. Start before exposure, compare what was
knowable at that point, and separate the opportunity to prevent harm
from the opportunity to respond. Keep the saved moments separate.
No credit for a matching reminder without an observable choice and effect.
No new milestone or live proposal follows.
