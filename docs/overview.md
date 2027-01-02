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
lineage's atomic-CAS head under `.runtime/state/lineages/<key>/` (`lineage-head/5` beside its
`lineage-config/3`) and prints the proposed lineage binding for packaging a fresh run (with
verified checkpoint snapshot, published knowledge and a receipt-bound
working state); at launch the supervisor acquires the exclusive two-phase launch claim,
runs a bounded pre-admission readiness handshake for the viewer, custodian and any configured
curator before releasing Actor 1 and opening broker dispatch (keeping ADR 008 mid-run isolation
once admitted), and draws on one rolling spend envelope in `.runtime/state/spend-authorizations/<id>/ledger.sqlite3`
(`spend-authorization/4`, settled by the supervisor-owned spend broker with no per-admission
slices or background sub-caps).
An explicit aborted-successor recovery can restore that snapshot after a verified
takeover-free native exit when the live userdir still matches failed closeout.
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
4. **Consolidate.** After a planned stop, the live runner can drain the sealed eligible tail. Inter-session Sleep and Operational Notes are retired on `campaign-run/20` ([decision](decisions/owner-decisions.md#approve-clean-slate-refactor-sleep-retirement-and-purge-1442-2026-12-17)); sealed historical Sleep records remain readable only through `harness/historical/`.

No cheaper player model is adopted; the
[acceptance index](acceptance/index.md) holds each investigation and its limits.
Successful serving does not qualify useful cadence, and the player stays
self-sufficient: the lead gives no gameplay hints.

The [architecture](architecture.md) explains ownership, the
[player guide](player-guide.md) supplies compact working context, the
[measurement tools contract](contracts/measurement-tools.md) owns offline diagnostics and
`offline-replay-manifest/2` replays, and the
[computer-control contract](contracts/computer-control.md) owns exact interfaces.

## What works and what the evidence means

| Boundary | Current scope and limit |
| --- | --- |
| Mechanical control | Actual CDDA key/text/pointer effects, useful stock, deliberate Save/new-child reload and separate normal exit are documented in the [production evidence](acceptance/2026-10-29-computer-control.md). Original uncertain exit ACKs remain unknown. |
| Player services | Curated knowledge is delivered to the player, at the start of an actor and during play, and hints are retained for curation. Benefit and safe-navigation guarantees are unclaimed. Player-authored programs are retired. |
| Player context | The [player guide](player-guide.md#play-from-observed-effects) works from observed effects. The player's spatial and search claims can exceed the evidence. No causal prompt benefit or general reliability is qualified. Live coverage-gated context cuts ran in the [seven-day campaign (#896)](acceptance/2026-11-22-seven-day-campaign-896.md); causal benefit on task outcome remains unqualified. |
| Actor replacement | Actual old host/MCP quiescence and immutable context preceded a fresh successor under the same lease. No game menu, save or identity condition grants authority. Real-play actor handoffs alongside the live curator ran in the [seven-day campaign (#896)](acceptance/2026-11-22-seven-day-campaign-896.md) (`A4`, `A9`). |
| Historical inspection | [`harness/historical/`](../harness/historical) reads exact indexed versions of sealed runs for offline evaluation and trace projection. |
| Spectator | The [spectator](components/spectator.md) separates a supervised control path (frame, status, Pause with a recorded reason) from a read-only viewer of the [run evaluator](contracts/evaluation-record.md), curator activity and editorial outcomes (`spectator-view/18`). It drills from numbers to instances, surfaces plan refs, knowledge-read targets, numbered inputs, turning-point jumps and allowlisted `tail-notice` text ([PR #1708](https://github.com/CVX-Hull/enactive/pull/1708), [PR #1713](https://github.com/CVX-Hull/enactive/pull/1713)), and tracks changes and cross-run comparisons with provenance. Hardened Watch (`#1710`) was verified on `#1695` recordings and accepted by the owner ([decision](decisions/owner-decisions-archive.md#watch-ui-owner-acceptance-2026-12-29)). Reader accuracy is validated on held-out frames with known gaps ([validation](acceptance/2026-11-06-development-loop.md#evaluator-re-score-and-power-check-383)); broader multi-participant usability remains unqualified. |
| Working state | Live validation ([#1104](acceptance/2026-12-01-wave2-live-validation-1104.md)–[#1156](acceptance/2026-12-03-wave6-live-validation-1156.md), [#1558](acceptance/2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md), [#1695](acceptance/2026-12-29-sequential-shelter-life1-1695.md), [`Marksville` & scope separation](acceptance/2026-12-30-scope-separation-and-authentic-shelter-445.md)) verified covered-cut delivery, handoff/reload carryover, commit verification, cache reuse, 24 h survival, SSE `429` deferral, post-expiry anchor hygiene, cross-Resume payoffs with zero silent drops (`#1695`), and live admission-time scope separation (see matrix below). Full reflection alignment, live hygiene publication, non-SSE `429` retry, session-boundary escalation, non-name bleed, causal benefit and multi-lineage reliability remain unqualified. |
| Spend-reserve finish-up | A01 Actor 002 reached `spend-reserve-reached` and emitted `control-accepted` for `orderly_stop` 26 ms later in the sealed host trace. [Wave 2 live validation (#1104)](acceptance/2026-12-01-wave2-live-validation-1104.md) |
| Not yet qualified | Useful apparent cadence, causal learning benefit, general or default-stat seven-day survival beyond the single custom-character [#896](acceptance/2026-11-22-seven-day-campaign-896.md) lineage (bounded 1-to-3-day standard-build play is recorded in [#998](acceptance/2026-11-26-multi-day-standard-build-campaign-998.md), [#1267](acceptance/2026-12-09-endurance-continuous-play-0774dcaa-1267.md), [#1304](acceptance/2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md), [#1385 Attempt 3](acceptance/2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md), and [#1424 Stage 2](acceptance/2026-12-17-multi-start-authentic-campaign-stage2-1424.md)), causal effect of starting customization, second-game control, broader geometry, Unicode/IME and actual-human takeover are not qualified. |

### Qualification and evidence matrix

Each row names the records that own its numbers and limits; earlier attempts and retired
contract versions are in the [acceptance index](acceptance/index.md). “Live-verified” means it was observed in real play. “Offline or stand-in” means tests, replays or a
synthetic run. “No confirmed effect” means a study looked for a benefit and did not
confirm one. “Unqualified” means the evidence does not establish the outcome, or the
question is parked. The current live contracts are `campaign-run/20`, `player-host/20`,
`player-working-state/5`, `curator-knowledge/8`, `curator-fact/8`, `delivered-knowledge/7`
and `spectator-view/18`.

| Subject | Standing | What the evidence shows | What it does not show |
| --- | --- | --- | --- |
| Seven-day survival: [seven-day campaign (#896)](acceptance/2026-11-22-seven-day-campaign-896.md) | Live-verified, single lineage | Autonomous survival past seven full in-game days (`168 h 24 m 07 s`) across 10 supervised admissions with `86/86` settled live curator sessions and `0` manual inputs. | Default-stat or multi-seed survival (custom `12/12/12/12` `overpowered` Survivor) or a causal benefit of delivered memory. |
| Bounded multi-day standard-build play: [#998](acceptance/2026-11-26-multi-day-standard-build-campaign-998.md), [#1267](acceptance/2026-12-09-endurance-continuous-play-0774dcaa-1267.md), [#1304](acceptance/2026-12-12-post-1285-multi-day-validation-aa0683c3-1304.md), [#1385 Attempt 3](acceptance/2026-12-15-first-authentic-campaign-attempt3-a09e8060-1385.md) | Live-verified, bounded | One-to-three-day lineages with clean Resume, orderly stops and a saved, separately quit session; #1385 Attempt 3 played `3,094` decisions (`51.70 h` in game, `3` admissions, `2` Clean Resumes, `0` deaths, `$26.51` settled). | Default-stat seven-day survival, a sustainable food supply, or causal benefit of curated memory. |
| Multi-start campaign: [#1424 Stage 1](acceptance/2026-12-16-multi-start-authentic-campaign-stage1-freeze-and-price-1424.md) and [Stage 2](acceptance/2026-12-17-multi-start-authentic-campaign-stage2-1424.md) | Live-verified, two separate starts; frozen overall `Fail` for both | Reference (`57.42 h`, `$16.99`) and Diverse Wilderness (`27.87 h`, `$19.70`) ran on one clean checkout (`$36.69` total, `0` deaths, `0` frame evictions, `6/6` curator drains, `229/229` retrieval parity). Diverse passed criteria `(a)`–`(e)`. | Causal attribution of starting customization or live post-`#1442` resolution of parked-`abandon_when` lag (subsequently verified in `#1461`). |
| Reference campaign after current-contract cutover: [#1461](acceptance/2026-12-24-reference-campaign-1461.md) | Live-verified, mixed (`3 Pass / 2 Fail`) | Clean Resume, parked-condition behavior (`37/37` notices), and first-pass Q4 evidence packaging passed across `1,707` decisions (`26.328 h`, `0` deaths). | Second-sitting normal application exit, final drain (`20` unexamined ops), and the frozen `/1` spectator-probe criterion failed; the failed lineage remains terminal. |
| Broker TLS fallback & Authentic Shelter Day 2 (`#1723`): [Milestone 15 closeout](acceptance/2026-12-30-broker-tls-fallback-and-cleo-day2-shelter-1722-1723.md) | Live-verified (`#1722` `602b6037`; Day 2 alive at `25.182` h, gate departure recorded) | Pre-dispatch IPv6-to-IPv4 TLS fallback shipped (`TLS_HANDSHAKE_TIMEOUT = 3.0 s`, `_dispatch()` chokepoint, lossless `last_tcp_error`/`tls_fallbacks`). `Cleo Weller` reused reset `Marksville` (`6` shared folder files, fresh `Atkinson` overmap, empty `s01` knowledge; `s02` rest site unverified, departure noted) across `s01`–`s04`: `3/3` clean Resumes (`gap_seconds: 0`, `3/3` drained carry, `same_identity: "unknown"`), `3,041` dec., `25.182` h (`day_check` pass; `s04/v188` RV refill), `0` drops, `v95` drained (`0` name hits; regex `89/197`, `13/27`), `4/4` probes `ok`, `4` dual-family TLS timeouts `$0` (`0` `503`s), `$19.6005` (`$0` exp.; `$33.3217/$200.00`). | `"NOT Marksville"` folder rule, verified `s02` rest site, single-family TLS recovery (`0`), manual bleed vetting/`#1690` transfer, or 7-day survival. |
| Guardrails, curator bleed fix & clean `Willowdale` `70 h` (`#1727`–`#1729`): [Milestone 16 closeout](acceptance/2026-12-30-guardrails-curator-bleed-fix-and-willowdale-70h-1727-1728-1729.md) | Live-verified (`#1727` `4ce0e9de`, `#1728` `e4960724`; `70.004` game-h alive, zero departures) | Empty fresh-save + concurrent-hold commitment-stop guardrails and curator prompt/gate scope separation shipped. Fresh `Willowdale` (`Gustavo Mueller`, empty save/knowledge, zero hints) passed Gate 1 (`17` boiled portions, indoor electric-blanket sleep) and stopped cleanly after `s03`: `2/2` clean Resumes (`gap_seconds: 0`, `2/2` drained carry), `2,228` dec., `70.004` h (`60` boiled portions, rain funnel, `0` deaths, `0` drops, `3/3` probes `ok`), `v81` drained (manual bleed `65/158` = `41.14%` incl. `23` non-claim caveats vs. `v95` `62.94%`; `0` pixel/offset/name, `1` Pure Episode), `$15.4113` (`$0` exp.; `$48.7330/$200.00`). | Strict `day_check` (`false`: waking `very thirsty` at `29.587` h), `#457` residual single-attempt phrasing, `#1690` live transfer, or 7-day survival. |
| Player-host MCP update & `Willowdale` `155.76 h` (`#1683`, `#1734`): [Milestone 17 closeout](acceptance/2026-12-30-player-host-mcp-update-and-willowdale-156h-1683-1734.md) | Live-verified (`#1683` `ae0cf6af`; `155.764` h alive, `0` deaths; `168 h` not achieved) | Player-host MCP updated (`1.12.0`, `cross-spawn 7.1.2`, zero overrides). `Willowdale` `s04`–`s06` reached `155.764` game-h (`3,788` dec., `5/5` zero-gap drained carries to `v132`, `0%` retries/`1,885` reqs, `0` drops/`132` commits, `0` `above_hold`, `3/3` probes `ok`). Unknown native delivery (`op_seq: 298`) fenced input and ended `s06` (`failed_post_actor`, zero replay, `cannot_continue`, auth revoked `$12.0583`, `$60.7913/$200.00` cum.). Drained `v132` regex: `0/272` (`228` facts/`28` articles/`16` archive). | Default-stat `168 h` survival (`12.24` h short, final sitting), `s06` `unknown`-delivery root cause, save persistence and native exit zero on `s06`, `v144` drain (`13` ops), manual `v132` audit, strict `day_check` (`false`), and Windows runtime. |
| Governance, bridge diagnostics, challenger `No-Go`, uptake pilot & `Wilderness` lineage (`#1740`–`#1743`, `#1690`): [Milestone 19 closeout](acceptance/2026-12-31-milestone-19-bridge-challenger-uptake-wilderness-1742-1690-1743.md) | Live-verified (`#1741` `678d4765`; `#1690` unexercised; `#1743` died at `25.22` h); `#1742` offline `No-Go` | Governance trimmed and `C-BOUNDARY` prose regex dropped (`#1740` `ba5ae54b`). Detached `enactive-bridge-stage` logging (`4 MiB` cap) + `native-diagnostics/1` shipped (`#1741`, `51,315` rows across `#1743` `s01`–`s03`, `0` faults, `4 MiB` cap hit cleanly on `s02`). Offline challenger 4-request screen failed `s02-r381` (missing `intent`, strict binary `No-Go`, `$0.0187`). Single-sitting `#1690` pilot delivered clean `v1` fact in `3` briefings with zero leakage (`0` encounters, `$3.0106`, `2` documented setup defects). Fresh `#1519` `Wilderness` `Literberry` (`8/8/8/8`, `s01`–`s03`) passed strict `day_check` (`24.057` h) with `2/2` drained carries (`v32`, `v86`; final drain `v93`), `93/93` `update_plan`, `3/3` probes `ok`, `normal_native_exit_zero: true`, and stopped cleanly on `s03` feral-human death at `25.22` game-h (`$16.2401`, `$80.0608/$200.00` cum.). | Default-stat `168 h` survival (`NOT REACHED`), causal cross-world memory benefit (`#1690` unexercised), challenger route replacement, `Willowdale` `s06` timeout root cause, and `same_identity` verification. |
| Admission-time scope separation & Authentic Shelter `Marksville` (`s01`–`s05`): [scope separation record](acceptance/2026-12-30-scope-separation-and-authentic-shelter-445.md), [Milestone 14 closeout](acceptance/2026-12-30-marksville-death-504-attribution-and-v68-bleed-1717-1718-1719.md) | Live-verified (`Marksville` ended in `s05` death; `5/5` `504`s attributed) | `PR #1715` achieved `0` listed proper-name hits across `v15`/`v55`/`v68`; `#1718` cataloged non-name bleed and `P-GENERALITY` vetting criteria. `Marksville` (`s01`–`s05`) ran `4/4` custody-verified Resumes (`gap_seconds: 0`, `4/4` drained carry, evaluator `same_identity: "unknown"`), `2,005` decisions, `2.699` game-h, `0` silent plan drops, `v68` drained, `$12.3562` settled (`$0.00` exposure), ending in `s05` mi-go death (`2 h 41 m`, recorded departure after `s04` operator stop). All `5/5` `504`s stalled in IPv6 TLS (`s05` `503` breaker once, `98.21 s` logical `269→273`). | Boiled water, viable rest site, Day 2 survival, TLS IPv4 fallback (`#164`), or live cross-world transfer (`#1690` parked). |
| Challenger player-route qualification (`#1714`): [challenger screen & live comparison](acceptance/2026-12-30-mistral-flash-screen-and-live-comparison-1714.md) | Offline screen `No-Go`; descriptive live trial (`2/2` `orderly_stop`) | Four-request offline screen (`$0.0189543` settled; `98.76%` implicit cache reuse on `s02-r381` with `59` inline images on its local serializer stand-in; `0` safety-critical reversals) failed `s02-r82` (`3/4`, blind 5-action modal batch), triggering its frozen `No-Go` rule. Two lead-initiated exploratory live sittings (`484` decisions, `0.311` game-h, `$1.2758` settled, `1` recovered broker `504`, `1` zero-cost curator `429` deferral; recorded as a departure from the frozen stop rule) are retained strictly as descriptive evidence; default player route remains frozen. | Safe modal handling, equivalent-progress speedup, or lower joint cost per game-hour (`#164` remains inconclusive). |
| Sequential Authentic Shelter Life 1: [#1695](acceptance/2026-12-29-sequential-shelter-life1-1695.md), [forensic review](acceptance/2026-12-29-post-1695-forensic-review-and-wave-plan-445.md) | Live-verified, single lineage (`3/3` `orderly_stop`) | Default ordinary Survivor survived `4.937` game-h (`0` deaths, `0` Pauses, `0` silent plan drops across `106` commits, `3/3` `100%` curator drains to `v50`, `3/3` sampled `spectator-probe/2` passes), with verified cross-Resume payoffs on boiling clean water (`p4`) and crafting a makeshift hammer (`p9`); `$11.236701475` reported settled across both lanes plus `$2.74788` unresolved exposure on one Standard HTTP `429` admission-control reply (`s03 request-260`, `0` output/usage; authorization revoked). | Multi-lineage repeatability, causal memory benefit ([#1702](acceptance/2026-12-29-fuel-margin-rule-and-placement-1702.md) found no difference across tested fuel reminders/placements), `#164` wait reduction (`No-Go` in [#1705](acceptance/2026-12-29-ui-round-trips-and-stalled-hunt-wait-1705.md)), broader multi-participant watchability (shipped Watch was hardened and verified on real `#1695` traces in [#1710](acceptance/2026-12-29-shipped-watch-hardening-and-1695-review-1710.md) and accepted by the owner), or clean cross-life transfer (`0/4` admissible candidates, `F:105` leakage, and `No-Go` for deterministic `#1704` guard in [#1703](acceptance/2026-12-29-cross-life-admissibility-and-leakage-1703.md)). |
| Wilderness clean reload: [#1548](acceptance/2026-12-25-cdda-wilderness-clean-reload-campaign-1548.md), [#1558](acceptance/2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md) ([diagnosis](acceptance/2026-12-26-wilderness-clean-reload-diagnosis-445.md)) | Live-verified (`#1558`: `4 Pass / 0 Fail`; `#1548`: `2 Pass / 2 Fail`) | `#1558` (`5a3956be`) passed all four frozen surfaces across `1,080` decisions (`20.9786 h` in-game, `0` deaths): expiring setup & post-expiry anchor autonomy (`67/67` commits clean), automatic `--commitment-stop-usd` stopping & normal exit zero (`2/2` verified Quit-EOF), `100%` curator drain & contiguous coverage (`v17`, `v35`) with `$7.254595400` reconciled to `$0` residual, matching clean reload (`gap_seconds: 0`, byte-identical `v17` carryover), `2/2` live `spectator-probe/2` windows, first-pass Q4 packaging (`1,080/1,080`), and all seven `#164` cadence measures (`615.13` decisions/active hour). | Live HTTP `403` moderation reason capture (`0` occurrences), live non-real-time `429` deferral (`0` occurrences), live Q4 recovered-actor path (offline-verified only), live hygiene publication (`0` starts across `89` `no-work` polls), useful decision latency, default-stat multi-day compounding, and second-game portability (`#191`). |
| Live curation and clean Resume: [Wave 2 (#1128)](acceptance/2026-12-01-wave2-live-validation-1128.md), [#1170](acceptance/2026-12-07-continuous-play-live-validation-bd781801-1170.md), [#1548](acceptance/2026-12-25-cdda-wilderness-clean-reload-campaign-1548.md), [#1558](acceptance/2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md) | Live-verified, partial | Live curator windows published and delivered across cuts, verified pre-dispatch recovery, and clean Resumes (`#1548` and `#1558` achieved `100%` drain and contiguous coverage across both admissions with `0` open breaker trips). | Live curator hygiene publication (`#1128` failed coarse alignment; `#1548` had `137` and `#1558` had `89` `no-work` polls with `0` starts), briefing saturation (`#1558`: `22/26` briefings at the `24`-fact cap, `149/210` disconnected facts), non-real-time `429` deferral under `spend-authorization/4`, or a causal delivery benefit. |
| Coverage-gated context cut: [#896](acceptance/2026-11-22-seven-day-campaign-896.md), [decision brief (#890)](acceptance/2026-11-22-context-cut-decision-brief-890.md) | Live-verified, unablated | `77` live cuts across 10 admissions with `92.27%` prompt cache share. | A paired with/without-cut comparison or a causal effect on survival. |
| Benefit of delivered memory: [withholding study (#651)](acceptance/2026-11-14-withholding-study.md) | No confirmed effect | Delivered facts are used: the player acted in line with a delivered lead in most windows where it applied. | A benefit. The frozen primary is not positive, and harm was not tested. |
| Retrieval ranking: [#1417 parity benchmark](acceptance/2026-12-15-retrieval-parity-7arm-benchmark-and-local-pilot-1417.md), [#1423 multi-lineage pilot](acceptance/2026-12-15-multi-lineage-heldout-hybrid-mlx-colbert-retrieval-pilot-1423.md) | Offline or stand-in | `220/220` Python/JS `bm25_1hop` parity; `779` held-out and `220` dev queries over `19` arms gave `No-Go` for any live semantic dependency. | Any retrieval benefit in live play. |
| Sleep consolidation: [#1418 simulation](acceptance/2026-12-15-aborted-actor-sleep-packet-inclusion-and-episode-sampler-simulation-1418.md) | Offline or stand-in | Verified aborted-actor attribution and a `4`-lineage simulation: `No-Go` for live Sleep, which is retired from the live system. | Live Sleep behavior or benefit. |
| Continuous custody, spend authorization and spectator: [boundary contracts](design/continuous-play-boundary-contracts.md), [PR #1198](https://github.com/CVX-Hull/enactive/pull/1198), [#1461](acceptance/2026-12-24-reference-campaign-1461.md), [#1548](acceptance/2026-12-25-cdda-wilderness-clean-reload-campaign-1548.md), [#1558](acceptance/2026-12-26-cdda-wilderness-clean-reload-campaign-1558.md) | Offline 72-hour synthetic scale plus bounded live-provider checks | Synthetic soak (`262,144` ops, `1,024` actors) passed offline; `#1461`, `#1548`, and `#1558` exercised real-provider rolling-envelope billing, `spend-authorization/4` revocation, and sampled `spectator-probe/2` windows live (`#1558` reconciled `$7.254595400` to `$0` residual and exercised automatic `--commitment-stop-usd` stopping; `#1461` and `#1558` passed first-pass Q4 packaging, while `#1548` failed first-pass Q4 on recovered `actor-1`). | 72 hours of real play, live non-real-time `429` deferral settlement, concurrent commit-order reconstruction in final spend ledgers, or whole-session spectator coverage beyond sampled windows. Paid play requires separate spend approval. |
| Offline Chronicle and video storytelling from [#1431](acceptance/2026-12-16-offline-retrospective-chronicle-synthesis-probe-1431.md) through [Morgan Hale](acceptance/2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md), [Willowdale v2](acceptance/2026-12-31-willowdale-episode-two-v2-day-one-render-1749.md) and the [Day One house and narration review](acceptance/2027-01-01-willowdale-house-and-voice-1749.md) | The owner accepted Morgan Hale. The [Willowdale Episode 1 cut](acceptance/2027-01-01-willowdale-sightlines-1749.md) applies the [camera studies](acceptance/2027-01-01-willowdale-av-review-1749.md) and has a full hosted review with sound. Normal-speed model input remains unverified for this cut. The [owner’s acceptance of Day One](decisions/owner-decisions-archive.md#willowdale-day-one-accepted-2027-01-01) uses the former project-wide label “Episode Two.” | The [offline compiler](design/story-first-video-direction.md) in `tools/story_video/` combines selected campaign observations, camera registration, verbatim contestant decisions, narration and occasional illustrations. The Day One cut covers s01–s02 and passed the strict production checks and native playback. | Continuous game recording, [Willowdale Episode 2](design/story-first-video-direction.md#episode-numbering) (s03–s06), second-game video (#191), native game audio or Chronicle and Video UI readiness (#143). |
| Milestone `#20` offline replay, memory audit & portability check (`#1748`–`#1752`): [`#1750` audit](acceptance/2026-12-31-unexposed-memory-moments-audit-1750.md), [`#1751` image-cap replay](acceptance/2026-12-31-image-cap-paired-replay-1751.md), [`#1752` OpenTTD check](acceptance/2026-12-31-openttd-16-macos-feasibility-1752.md) | Shared replay runner merged (`PR #1755`); `#1750` stopped at `$0`; `#1751` `cap=20` rejected / `cap=30` candidate; `#1752` `PREREQUISITE` | Broker-backed offline replay runner (`tools/offline_replay.py`) verified with `36/36` HTTP `200` on frozen player route (`$1.2972775` settled, `$0.00` exposure; `$81.3581/$200.00` cum.). `#1750` stopped at `$0` (`5 < 6` unique unexposed moments). `#1751` rejected `cap=20` (modal batching on `s02-r82` cold) and measured `cap=30` at `8/8` modal/schema safety (`-30.3%` TTFT p50, `-16.8%` warm / `-19.9%` cold cost); live default remains `59`. `#1752` static inspection of official macOS OpenTTD `16.0` (`$0`, project-local) identified four prerequisites (non-SDL Cocoa/OpenGL bridge, base graphics set, hover/scroll/drag/modified-click primitives, and CDDA coupling cleanup). | Live `cap=30` long-horizon confirmation sitting, `>= 6` clean unexposed moments for `#1750`, OpenTTD implementation or launch (`#191`), or RimWorld deployment (deferred). |
| Milestone `#21` cut-churn simulation & four-challenger screen (`#1776`): [`#1776` screen](acceptance/2027-01-02-cut-churn-and-broad-challenger-screen-1776.md) | `30/10` `$0` `No-Go`; `3/4` challengers `GO`, `1/4` `No-Go` | Offline 12-sitting simulation on `b46fc1c6` (`9,129` boundaries, `183/183` cuts, `$0.00` spend error on `59/20`) showed `30/10` triggers `490` eviction rewrites (`61.25×`) and `+42.32%` spend (`$60.7197` vs `$42.6635`). Live four-challenger screen on `8eb92631` (`16/16` HTTP `200`, `$0.664229228` settled, `$0` exposure, `$82.0223/$200` cum.) cleared three challengers at `4/4` modal safety (one `9.2×` cheaper cold, `2.90 s` p50, `0%` observed cache reuse; two `97.3%` warm cache, `5.2–5.6 s` p50) and disqualified one at `1/4` (failed `s02-r82` first at `$0.0094236` via blind modal chaining; the batch dispatched all `3` remaining calls totaling `$0.020642328` before post-hoc adjudication, with `$0.030065928` retained and `NO-GO` preserved). | Live multi-hour challenger play, untested explicit cache-breakpoint support, or changing the frozen production route or `max_context_images = 59`. |
| Milestone `#21` Willowdale Episode 2 inventory & `s04` road-encounter pilot (`#1771`): [`#1771` pilot](acceptance/2027-01-02-willowdale-ep2-road-pilot-1771.md) | `PROCEED` to `#1772` (owner selection required) | Inventoried `s03`–`s06` (`21.033`–`155.764 h`, `5` arcs, `48/48` `s04` road-encounter PNGs + `15012` verified) and passed two `59.5 s` pilot cuts (`0` hard failures, `-16.17 LUFS`, `54.14 s` frozen speech, `$0` gameplay API). Narrated AV reviews confirmed Pass 2 sync fixes; independent muted video-only review (`90.2 s` elapsed / `74.2 s` review, `45,574` tokens) rated the cut *"mostly legible, with gaps"* and flagged three upfront `#1772` fixes: shared opening geography (`0–19 s`), earlier overmap red `N` timing, and keeping the return to the road at `55 s` continuous. | Full `#1772` Willowdale Episode 2 production edit, owner viewing, or independent verification of operator-observed external quota balances. |
| Not yet qualified | Unqualified | — | Useful apparent cadence, causal learning benefit, default-stat seven-day survival, causal effect of starting customization, second-game control, broader geometry, Unicode/IME and actual-human takeover. |

Delivered means SDL events were handed over. It does not mean the application
consumed them, saved a character or achieved an objective. Exact receipts,
original PNGs and player claims stay distinct. Unknown or partial input permanently
stops further input and is collected by its original ID without replay.

## How development reaches acceptance

[Development-first delivery](workflows/development.md#development-first-delivery)
uses focused checks and coherent committed checkpoints for authentic play.
The [required controller](workflows/ci-profiles.md) accepts the matching complete
local profile or runs it on the hosted runner. Independent review, compiled native
interoperability and actual game outcomes each need their own evidence. A fixture cannot substitute
for failed gameplay. Keep every failed or abandoned chain and its original limits.
The [acceptance index](acceptance/index.md) lists the evidence; GitHub owns execution
and remaining gates.

## Current direction and decisions

The goal is [continuous, self-directed play](charter.md#purpose-and-success).
A player can reload the right knowledge and still act on an older sighting.
The [project retrospective](acceptance/2026-12-26-project-retrospective-and-engineering-routes-1565.md)
explains what the campaigns established about continuity and how to distinguish
delivery from an improvement in play.

[Ordinary computer control](decisions/006-computer-control-boundary.md) leaves
game decisions with the player. A fresh Authentic Campaign uses an
[expiring setting](decisions/owner-decisions.md#expiring-campaign-setting).
A [second deployment](decisions/owner-decisions.md#defer-rimworld-deployment)
and any new paid study need [separate authorization](operator-permissions.md).
The [Story-First standard](design/story-first-video-direction.md) applies to
offline storytelling. Narrative aims never enter the player's objectives.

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
