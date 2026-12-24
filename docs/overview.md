---
owner: maintainer
review_trigger: Responsibility, supported behavior, interfaces or qualification change
status: active
---

# Project overview

## What we are building

Enactive lets a designated agent play CDDA-class survival/roguelike games from
visible computer observations while a user watches and can stop automation. The
[charter](charter.md) owns purpose, the continuous long-horizon play target (with
operator-initiated pause and resume carrying over game knowledge and prior goals)
and the non-blocking latency constraints. Emergency Pause permanently fences automation
and terminates the supervised admission; it is strictly terminal and never resumes. CLI Request
finish-up (`finish-up-request/1`) asks the deciding player to wrap up. Clean-stop CLI Resume verifies the predecessor (either a fully settled tail or a verified Quit-EOF closeout whose sole unsettled operation is the final actor's terminal input cut off by a normal status-0 exit, never fabricating receipts and distinct from Emergency Pause) against the
lineage's atomic-CAS head under `.runtime/lineages/<key>/` (`lineage-head/4` beside its
`lineage-config/3`) and prints the proposed lineage binding for packaging a fresh run (with
verified checkpoint bytes, published knowledge and a receipt-bound
working state); at launch the supervisor acquires the exclusive two-phase launch claim,
runs a bounded pre-admission readiness handshake for the viewer, custodian and any configured
curator before releasing Actor 1 and opening broker dispatch (keeping ADR 008 mid-run isolation
once admitted), and draws on one rolling spend envelope in `.runtime/spend-authorizations/<id>/ledger.sqlite3`
(`spend-authorization/4`, settled by the supervisor-owned spend broker with no per-admission
slices or background sub-caps).
[Pause and timeout](operations/pause-timeout.md) ·
[Campaign procedure](operations/campaign-run.md#clean-stop-resume). CDDA is the first actual
target; no second game or unattended survival service is qualified.
The [glossary](glossary.md) defines the project's terms.

The current source uses a basic computer-control boundary. The harness provides
actual PNGs, mechanical window geometry, key/text/pointer/wait, exact operation
collection, one writer and bounded storage. It contains no game-phase, menu,
activity, item or character-identity eligibility checks. The playing system owns
all interpretation, save/load choices, plans, quantities, Work and success claims.
Curated knowledge and fallible player hints support continuity. The curator tracks
hint outcomes and delayed questions in its editorial state. Ordinary input remains
available when a hint fails and mechanical custody is healthy.

A separate [curator](components/curator.md) is the sole writer of durable long-term
memory: it reads what happened, publishes cited facts and articles through a gate,
and holds no custody. It works beside play without making the player wait, and
between runs. Each fact (`curator-fact/8`) carries an open scope map, a closed five-value
`statement_kind` (Kinds 1–5 only, with no recommendations or plans), optional `state_key`,
kinematic `anchor`, grounded `when`, `depiction_source_id` and typed links, so world-bound
and context-scoped knowledge is delivered only to matching runs. Player-owned ephemeral
working state and self-directed goals live in the host-owned flat plan
(`player-working-state/5`), which carries across cuts, verified handoffs and clean
Resume. Explicit history reads retrieve eligible original bodies from
`delivered-knowledge/7` as fallible provenance. The
[migration procedure](operations/migration.md) lists the live format versions.

## How it works

The [architecture diagram](architecture.md#scope-and-responsibilities) answers “Who
decides, who can stop input and how does curated knowledge reach the player?” Its boxes
are responsibilities, not separate required models. The player interprets pixels; the
custodian serializes basic actions through the SDL adapter; the game determines
effects. The user can Pause independently. Curated knowledge and hints never grant custody.

The player rewrites its flat plan itself with the foreground `update_plan` tool; no second model request runs.
[Host contract](contracts/player-host.md#working-state) · [Spend control](controls.md)

Each supervised session freezes one [player host](components/player-interface.md) adapter
behind the substitutable [player host contract](contracts/player-host.md); a session is a
bounded evaluation unit inside a longer lineage, not one of the product's
intended play interruptions ([decision](decisions/owner-decisions.md#continuous-long-horizon-play-and-broader-pace-scope)). The selected
route, model and effort are in [player host activation](operations/player-host.md); the
exact route, metadata, context and limits are frozen per run, and the selection is not a
claim of model quality or provider performance.

The player keeps an ongoing user objective. A package fixes no per-admission quota, time
or actor limit; the spend envelope, its finish-up reserve and the storage bounds stay
outside its supplied context. The original game process and
lease span verified handoffs and bounded recovery from pre-dispatch transport
abort. A separate control channel can offer bounded finish-up; direct `player_finish` reports the
player's disposition. User Pause, finish-up and owned cleanup stop automation
independently of a model reply, saving or Quit. Saving remains an ordinary game
action, and stopping automation certifies neither persistence nor a paused game.
The [host contract](contracts/player-host.md#external-control) owns this current
source behavior; real-play qualification is a separate claim.

Knowledge moves beside play in four steps, each optional for a run:

1. **Curate.** A lineage whose configuration names a curator has a
   [curator runner](components/curator.md#runner-windows) that takes bounded snapshots of
   the live write-ahead-log store and runs sandboxed sessions over windows of finished
   steps. Its failure or lag never stops play.
2. **Deliver.** With [`live_knowledge_updates`](operations/campaign-run.md#live-knowledge-updates),
   on each poll the driver adopts the highest newer confirmed version it can verify and
   publish for the application and any successor. Between requests, the running host
   delivers the newest verified update that fits within context capacity as one message
   (refusing an oversized one for context capacity), while a successor starts from the
   driver's latest adopted version. Otherwise every actor keeps the package's frozen
   version.
3. **Cut.** The `player-host/20` route can enable `context_cut`. The host then replaces
   older turns with a fresh deterministic briefing (zero background LLM recall, carrying
   the committed plan) and a cut marker carrying `recent_intents`, bounded removed
   `source_ids`, a bounded substantive `changes_since` delta, and `uncovered_turns`,
   preferring turns that the curator's confirmed
   [unbroken coverage](contracts/player-host.md#coverage-gated-context-cut) has reached.
   Under sustained curator lag above the secondary pressure ceiling or on hard-capacity
   rescue, the host applies a bounded deterministic uncovered-cut fallback without advancing
   `covered_through_operation_id` and while keeping disk WAL ingestion unchanged
   ([#1037](https://github.com/CVX-Hull/enactive/issues/1037)).
4. **Consolidate.** After a planned stop, the live runner can drain the sealed eligible tail. Inter-session Sleep and Operational Notes are retired on `campaign-run/20` ([decision](decisions/owner-decisions.md#grooming-post-1414-closeout-sleep-and-1424-stage1-2026-12-15)); sealed historical Sleep records remain readable only through `harness/historical/`.

No cheaper player model is adopted; the
[acceptance index](acceptance/index.md) holds each investigation and its limits.
Successful serving does not qualify useful cadence, and the player stays
self-sufficient: the lead gives no gameplay hints.

The [architecture](architecture.md) explains ownership, the
[player guide](player-guide.md) supplies compact working context, and the
[computer-control contract](contracts/computer-control.md) owns exact interfaces.

## What works and what the evidence means

| Boundary | Current scope and limit |
| --- | --- |
| Mechanical control | Actual CDDA key/text/pointer effects, useful stock, deliberate Save/new-child reload and separate normal exit are documented in the [production evidence](acceptance/2026-10-29-computer-control.md). Original uncertain exit ACKs remain unknown. |
| Player services | Curated knowledge is delivered to the player, at the start of an actor and during play, and hints are retained for curation. Benefit and safe-navigation guarantees are unclaimed. Player-authored programs are retired. |
| Player context | The [player guide](player-guide.md#play-from-observed-effects) works from observed effects. The player's spatial and search claims can exceed the evidence. No causal prompt benefit or general reliability is qualified. Live coverage-gated context cuts ran in the [seven-day campaign (#896)](acceptance/2026-11-22-seven-day-campaign-896.md); causal benefit on task outcome remains unqualified. |
| Actor replacement | Actual old host/MCP quiescence and immutable context preceded a fresh successor under the same lease. No game menu, save or identity condition grants authority. Real-play actor handoffs alongside the live curator ran in the [seven-day campaign (#896)](acceptance/2026-11-22-seven-day-campaign-896.md) (`A4`, `A9`). |
| Historical inspection | [`harness/historical/`](../harness/historical) reads exact indexed versions of sealed runs for offline evaluation and trace projection. |
| Spectator | The [spectator](components/spectator.md) separates a supervised control path (frame, status, Pause with a recorded reason) from a read-only viewer of the [run evaluator](contracts/evaluation-record.md), curator activity and editorial outcomes (`spectator-view/18`). It shows whether anything warrants a Pause, drills from every number to its instances, and tracks changes, failure modes and cross-run comparisons with provenance on every value. Reader accuracy is validated on held-out frames, with gaps in night clocks, popups, need labels, creature counting and death recall ([reader validation](acceptance/2026-11-06-development-loop.md#evaluator-re-score-and-power-check-383)). Human-usability efficacy remains unqualified. |
| Strategic Board | Live validation ([#1104](acceptance/2026-12-01-wave2-live-validation-1104.md), [#1115](acceptance/2026-12-01-wave2-live-validation-1115.md), [#1128](acceptance/2026-12-01-wave2-live-validation-1128.md), [#1142](acceptance/2026-12-03-wave4-live-validation-1142.md), [#1156](acceptance/2026-12-03-wave6-live-validation-1156.md)) covered curated-knowledge delivery with covered context cuts, Board transport across handoff and Resume, Board commit byte verification, reflection cache reuse, a 24-hour survival with a normal native exit and live SSE `429` deferral handling; each record holds its own figures. Full alignment of the Board's reflection, live hygiene, non-SSE `429` retry, session-boundary escalation, causal benefit and multi-lineage reliability remain unqualified. |
| Spend-reserve finish-up | A01 Actor 002 reached `spend-reserve-reached` and emitted `control-accepted` for `orderly_stop` 26 ms later in the sealed host trace. [Wave 2 live validation (#1104)](acceptance/2026-12-01-wave2-live-validation-1104.md) |
| Not yet qualified | Useful apparent cadence, causal learning benefit, general or default-stat seven-day survival beyond the single custom-character [#896](acceptance/2026-11-22-seven-day-campaign-896.md) lineage (bounded 1-to-3-day standard-build play is recorded in [#998](acceptance/2026-11-26-multi-day-standard-build-campaign-998.md), [#1267](acceptance/2026-12-09-endurance-continuous-play-0774dcaa-1267.md), [#1304](acceptance/2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md), [#1385 Attempt 3](acceptance/2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md), and [#1424 Stage 2](acceptance/2026-12-17-multi-start-authentic-campaign-stage2-1424.md)), causal effect of starting customization, second-game control, broader geometry, Unicode/IME and actual-human takeover are not qualified. |

### Qualification and evidence matrix

Each row names the records that own its numbers and limits; earlier attempts and retired
contract versions are in the [acceptance index](acceptance/index.md). “Live-verified” means it was observed in real play. “Offline or stand-in” means tests, replays or a
synthetic run. “No confirmed effect” means a study looked for a benefit and did not
confirm one. “Unqualified” means the evidence does not establish the outcome, or the
question is parked. The current live contracts are `campaign-run/20`, `player-host/20`,
`player-working-state/5`, `curator-knowledge/7`, `curator-fact/8`, `delivered-knowledge/7`
and `spectator-view/18`.

| Subject | Standing | What the evidence shows | What it does not show |
| --- | --- | --- | --- |
| Seven-day survival: [seven-day campaign (#896)](acceptance/2026-11-22-seven-day-campaign-896.md) | Live-verified, single lineage | Autonomous survival past seven full in-game days (`168 h 24 m 07 s`) across 10 supervised admissions with `86/86` settled live curator sessions and `0` manual inputs. | Default-stat or multi-seed survival (custom `12/12/12/12` `overpowered` Survivor) or a causal benefit of delivered memory. |
| Bounded multi-day standard-build play: [#998](acceptance/2026-11-26-multi-day-standard-build-campaign-998.md), [#1267](acceptance/2026-12-09-endurance-continuous-play-0774dcaa-1267.md), [#1304](acceptance/2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md), [#1385 Attempt 3](acceptance/2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md) | Live-verified, bounded | One-to-three-day lineages with clean Resume, orderly stops and a saved, separately quit session; #1385 Attempt 3 played `3,094` decisions (`51.70 h` in game, `3` admissions, `2` Clean Resumes, `0` deaths, `$26.51` settled). | Default-stat seven-day survival, a sustainable food supply, or causal benefit of curated memory. |
| Multi-start campaign: [#1424 Stage 1](acceptance/2026-12-16-multi-start-authentic-campaign-stage1-freeze-and-price-1424.md) and [Stage 2](acceptance/2026-12-17-multi-start-authentic-campaign-stage2-1424.md) | Live-verified, two separate starts; frozen overall `Fail` for both | Reference (`57.42 h`, `$16.99`) and Diverse Wilderness (`27.87 h`, `$19.70`) ran on one clean checkout (`$36.69` total, `0` deaths, `0` frame evictions, `6/6` curator drains, `229/229` retrieval parity). Diverse passed criteria `(a)`–`(e)`. | Causal attribution of starting customization or live post-`#1442` resolution of parked-`abandon_when` lag. |
| Live curation and clean Resume: [Wave 2 live validation (#1128)](acceptance/2026-12-01-wave2-live-validation-1128.md), [#1170](acceptance/2026-12-07-continuous-play-live-validation-bd781801-1170.md) | Live-verified, partial | Curator windows published and delivered during play, `9/9` covered context cuts, working-state transport across handoff and Resume, spend-reserve finish-up (`26 ms`) and `469/469` continuous-session holds. | Full live curator hygiene (`#1128` failed on coarse temporal alignment), non-real-time `429` deferral in play, or a delivery benefit. |
| Coverage-gated context cut: [#896](acceptance/2026-11-22-seven-day-campaign-896.md), [decision brief (#890)](acceptance/2026-11-22-context-cut-decision-brief-890.md) | Live-verified, unablated | `77` live cuts across 10 admissions with `92.27%` prompt cache share. | A paired with/without-cut comparison or a causal effect on survival. |
| Benefit of delivered memory: [withholding study (#651)](acceptance/2026-11-14-withholding-study.md) | No confirmed effect | Delivered facts are used: the player acted in line with a delivered lead in most windows where it applied. | A benefit. The frozen primary is not positive, and harm was not tested. |
| Retrieval ranking: [#1417 parity benchmark](acceptance/2026-12-15-retrieval-parity-7arm-benchmark-and-local-pilot-1417.md), [#1423 multi-lineage pilot](acceptance/2026-12-15-multi-lineage-heldout-hybrid-mlx-colbert-retrieval-pilot-1423.md) | Offline or stand-in | `220/220` Python/JS `bm25_1hop` parity; `779` held-out and `220` dev queries over `19` arms gave `No-Go` for any live semantic dependency. | Any retrieval benefit in live play. |
| Sleep consolidation: [#1418 simulation](acceptance/2026-12-15-aborted-actor-sleep-packet-inclusion-and-episode-sampler-simulation-1418.md) | Offline or stand-in | Verified aborted-actor attribution and a `4`-lineage simulation: `No-Go` for live Sleep, which is retired from the live system. | Live Sleep behavior or benefit. |
| Continuous custody, spend authorization and spectator: [boundary contracts](design/continuous-play-boundary-contracts.md), [PR #1198](https://github.com/CVX-Hull/enactive/pull/1198) | Offline, 72-hour synthetic scale and compiled SDL fixture qualified | Bounded readers, WAL and eviction, finish-up triggers, the spend broker, launch claims and strictly terminal Pause hold at synthetic scale (`262,144` operations, `1,024` actors). | Real provider billing under the broker, or 72 hours of real play. Paid play needs separate spend approval. |
| Offline Chronicle & video storytelling: [#1431](acceptance/2026-12-16-offline-retrospective-chronicle-synthesis-probe-1431.md)–[#1467](acceptance/2026-12-20-four-layer-chronicle-stage-b-and-video-storytelling-pivot-1467.md), [#1471 redesign](acceptance/2026-12-20-video-storyboard-stage-b-rejection-and-story-first-redesign-1471.md), [#1475 Stage 0/1](acceptance/2026-12-22-multi-format-series-episode-audio-gate-1475.md), [Stage 2 v7](acceptance/2026-12-23-stage2-v7-word-anchored-av-sync-and-unified-player-1475.md), [Stage 2 v8](acceptance/2026-12-23-stage2-v8-consistent-audio-and-four-bus-architecture-1475.md) | Offline; Stage 0/1 cleared, Stage 2 v8 remuxed & verified (`#143` UI parked) | Shared Keychain credential management (`tools/credentials.py`, `PR #1477`), multi-format script verification, offline Earned Narrative Transitions continuity checking, `entity-registry/1`, word-anchored audio-visual sync (`117/117` checks, `13/13` configured subtitle discovery gates), unified viewer-facing player framing, CDDA `game-theme-pack/1` styling, zero corner labels, real multi-frame gameplay clips, and Episode One v8 non-pumping instrumental underscore + real Foley broadcast mix (`0.98 dB` spread, `0.96 dB` pause delta, `16.3 dB` isolated separation, bit-identical `v7` video) with portable 4-bus `#191` audio interaction contract. | Owner Stage 3 viewing adjudication (`#1475`, awaiting owner review), multi-format or second-game (`#191`) video renders, or `#143` Chronicle/Video UI readiness (parked). |
| Not yet qualified | Unqualified | — | Useful apparent cadence, causal learning benefit, default-stat seven-day survival, causal effect of starting customization, second-game control, broader geometry, Unicode/IME and actual-human takeover. |

Delivered means SDL events were handed over. It does not mean the application
consumed them, saved a character or achieved an objective. Exact receipts,
original PNGs and player claims stay distinct. Unknown or partial input permanently
stops further input and is collected by its original ID without replay.

## How development reaches acceptance

[Development-first delivery](workflows/development.md#development-first-delivery)
uses focused checks and coherent committed checkpoints for authentic play.
Source tests, compiled native interoperability, actual game outcomes, independent
review and protected CI are separate evidence lanes. A fixture cannot substitute
for failed gameplay. Keep every failed or abandoned chain and its original limits.
The [acceptance index](acceptance/index.md) lists the evidence; GitHub owns execution
and remaining gates.

## Current direction and decisions

[ADR006](decisions/006-computer-control-boundary.md) explains the selected boundary;
[#164](https://github.com/CVX-Hull/enactive/issues/164) and
[#445](https://github.com/CVX-Hull/enactive/issues/445) own cadence and curated memory
and programs; the campaign outcome [#136](https://github.com/CVX-Hull/enactive/issues/136)
core closed on the [7 December 2026 owner decision](decisions/owner-decisions.md#accept-1170-bd781801-and-close-core-2026-12-07).
Independent survival campaigns beyond it are not implied by the boundary.
The [16 December 2026 strategic roadmap decision](decisions/owner-decisions.md#short-mid-long-term-roadmap-chronicle-and-frontier-recheck-2026-12-16)
([initial frontier study](acceptance/2026-12-16-strategic-roadmap-ai-velocity-and-emergent-narrative-research.md))
sets the short-, mid-, and long-term horizon gates and periodic frontier re-check rhythm,
which was subsequently re-checked in the post-`#1424` milestone
[frontier re-check (`#1456`)](acceptance/2026-12-18-post-1424-milestone-frontier-recheck-1456.md);
the [20 December `#1471` Stage A rejection and Story-First video redesign decision](decisions/owner-decisions.md#video-storyboard-1471-stage-a-rejection-and-story-first-redesign-2026-12-20)
(extending [the 20 December `#1467` Video Storytelling Pivot](decisions/owner-decisions.md#chronicle-1467-stage-b-video-storytelling-pivot-2026-12-20),
[the 19 December `#1460` Stage B decision](decisions/owner-decisions.md#chronicle-probe-1460-stage-b-literary-model-direction-2026-12-19),
[the 18 December `#1438` Stage B decision](decisions/owner-decisions.md#chronicle-probe-1438-stage-b-literary-craft-and-post-1442-staging-2026-12-18),
and [the 16 December `#1431` decision](decisions/owner-decisions.md#chronicle-probe-1431-human-adjudication-and-human-voice-rule-2026-12-16))
and its two 22 December refinements
([genre-fit, high-level orientation, native research viewing & anti-elevation](decisions/owner-decisions.md#video-story-first-1475-genre-fit-and-anti-elevation-2026-12-22)
and [multi-format profiles & unhurried openings](decisions/owner-decisions.md#video-story-first-1475-multi-format-and-unhurried-opening-2026-12-22))
settle `#1471` as `No-Go / Redesign`, keep `#143` Chronicle/Video UI parked, retire `#1467` prose
and shot-first slide-deck EDLs as baselines, and drive follow-up leaf `#1475` under `#143`:
Stage 0 (`tools/credentials.py`, `PR #1477`) and the Stage 1 v5 Multi-Format Series Episode 1
Human Audio Gate (`PR #1481`, [archived clearance](decisions/owner-decisions-archive.md#used-stage1-v5-audio-gate-and-d1-d3-rulings-1475-2026-12-22))
are complete, Stage 2 v8 delivery (consistent non-pumping instrumental underscore, real Foley cues, portable 4-bus `#191` audio interaction architecture, bit-identical `v7` word-anchored audio-visual synchronization with automated build-time sync and discovery-gate checks, unified viewer-facing player presentation, portable game-themed visual pack, zero top-right corner labels with preserved manifest provenance, zero-strobe deliberate transitions, rolling-window map motion, real multi-frame gameplay clips, pixel-art craft workbenches, expanded `entity-registry/1`, offline Earned Narrative Transitions continuity checking, and full 6-class visual/audio trust grammar, governed by
[the 22 December Stage 2 scope decision](decisions/owner-decisions.md#video-story-first-1475-stage2-visual-scope-and-model-routing-2026-12-22),
[the 22 December balanced-AI & game-analogous visuals decision](decisions/owner-decisions.md#video-story-first-1475-balanced-ai-and-game-analogous-visuals-2026-12-22),
[the 22 December story-native integration, model casting & entity registry decision](decisions/owner-decisions.md#video-story-first-1475-story-native-model-casting-and-entity-registry-2026-12-22),
[the 22 December Earned Narrative Transitions & continuity ledger decision](decisions/owner-decisions.md#video-story-first-1475-earned-narrative-transitions-and-continuity-ledger-2026-12-22),
[the 22 December craft-first audio & visual iteration decision](decisions/owner-decisions.md#video-story-first-1475-craft-first-audio-and-visual-iteration-2026-12-22),
[the 23 December deliberate pacing, transitions & gameplay clips decision](decisions/owner-decisions.md#video-story-first-1475-deliberate-pacing-transitions-and-gameplay-clips-2026-12-23),
[the 23 December game-themed visual system, zero corner labels & rich craft decision](decisions/owner-decisions.md#video-story-first-1475-game-theme-zero-corner-badges-and-rich-craft-2026-12-23),
[the 23 December word-anchored AV sync & unified player decision](decisions/owner-decisions.md#video-story-first-1475-word-anchored-av-sync-and-unified-player-2026-12-23),
and [the 23 December consistent background audio & 4-bus decision](decisions/owner-decisions.md#video-story-first-1475-consistent-background-audio-and-four-bus-architecture-2026-12-23))
is rendered and verified with direct native QA and opposite-family Stage 3 verification, and `#1475`
is stopped at the Stage 3 owner video viewing gate; meanwhile
paid post-`#1442` live validation (`#1461` Stage 2) stays held at `$0.00` and `#191` live
second-game selection stays deferred until live validation settles (open issue status and
execution staging live in GitHub Issues and [Project `#2`](https://github.com/users/CVX-Hull/projects/2),
reconciled in [the 20 December grooming decision](decisions/owner-decisions.md#grooming-post-1467-reconciliation-and-cleanup-2026-12-20)); and
the fulfilled
[Option A Stage 2 decision](decisions/owner-decisions-archive.md#approve-1424-stage2-option-a-envelope-2026-12-16)
([`#1424` Stage 2 measurement](acceptance/2026-12-17-multi-start-authentic-campaign-stage2-1424.md))
settled both starts (`$36.69` combined, both ledgers revoked, zero active spend envelopes).

Each development run freezes its route and configuration; the
[development-run method](development-runs.md) says how comparisons are measured and
recorded. The [run evaluator](contracts/evaluation-record.md) scores runs from recorded frames
and traces, and the [spectator](components/spectator.md) presents them.

## How you stay in control of the project

Use the [Project](https://github.com/users/CVX-Hull/projects/2) for priorities and open
work, the [acceptance index](acceptance/index.md) for evidence, and the [documentation map](documentation.md) for
review. The lead owns design, integration and verification; the deciding player
owns routine tactics and interpretation. [Setup](setup.md) and the
[runbook](runbook.md) explain project-local operation and exact cleanup.
