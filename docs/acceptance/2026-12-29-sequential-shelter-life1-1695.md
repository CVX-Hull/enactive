---
owner: lead
status: historical
kind: run
date: '2026-12-29'
scope: 'Sequential Authentic Shelter Life 1 across three gated 60 m sittings on unchanged main 31cbfa68 (#1695, #445, #143, #164, #1690)'
---

# Irvin Darby boiled river water, crafted a hammer and left four clean-name lessons

## At a glance

**Life 1 completed all three authorized sittings cleanly on unchanged `main` (`31cbfa68`), with zero deaths, zero Pauses, zero actor replacements, and two verified post-reload investment payoffs.** Irvin Darby survived `4.937` in-game hours (`Spring day 61, 8:00:00 AM` → `12:56:12 PM`) in world `Yorkana` across three `orderly_stop` admissions (`s01`–`s03`), passing both the S1 (`t = 60 m`) and S2 (`t = 120 m`) sealed continuation gates.

1. **Cross-Resume follow-through (`E1`) passed on two locked investments:** `p4` (boiling-can water plan, locked in `s01`) produced and bottled hot clean river water in `s02` (`v39`), and `p9` (makeshift hammer plan, carried from `s02`) crafted and picked up a makeshift hammer in `s03` (`v92`). `p7` (fire ring) remained open with nine rocks staged and one carried.
2. **Same-life lesson reuse (`E2`) and `#1690` (`E3`) observations:** four of five individual raw `player_hint` (`kind: "lesson"`) records contained zero survivor, companion, or proper world/location names (`057f2f8b`, `e57da9ee`, `06a8b507`, `299cfc6e`), while the fifth (`2e67d79d`) named `Irvin`. However, published curator facts for both candidate triads still embed proper place names (`A-23` in `F:55`, `Rupert` in `F:78–79`), and both triads have confounds (position/light/strike changed together in the locker case; 186- vs. 67-portion stacks in the rock case). Both remain provisional candidates for offline `#1690` scoping review.
3. **EVSI decision-flipping matrix triggered two rows:** clean `p4`/`p9` payoffs retain the current player and prioritize a `$0` `#143` Watch comprehension comparison on this fresh trace; in `s03`, the survivor explicitly read the `s02` fire-loss lesson (`F:125`) before boiling and still let the fire go out during a fourth craft (`14%` retained), triggering an offline first-choice salience/attention comparison.
4. **Spend & anomalies:** the [run ledger](../../data/evaluation/runs.jsonl) records the three player-lane receipts (`unreported_attempts: 1` on `s03`, so strict `spend_complete` is `false`). On the revoked `$68` broker ledger (`auth-sequential-shelter-1695`), reported spend across both lanes totaled **`$11.236701475`** (within the `$12.92` P90 forecast), with **`$2.74788`** unresolved exposure from one Standard-tier OpenRouter admission-control HTTP `429` (`s03` `request-260`, `0` output/usage, retried cleanly), `0` `above_hold` breaches, and `0` active holds. No Life 2 is authorized or recommended automatically; Life 1 already settled the planned next actions.

**Not shown.** This single lineage does not establish survival repeatability, causal benefit of curated memory, `#164` 20% responsiveness gains (inconclusive — no matched five-per-side comparison), continuous Watch parity beyond three sampled `spectator-probe/2` windows, or live `#1690` cross-life transfer.

**Owner decision needed.** None to close `#1695`. Any Life 2, `#1690` transfer study, or live runtime change requires its own separate decision and scope.

## Preflight, freeze, and schedule

Before admission on `31cbfa68b839433f6460c8c3d1352d2c4c504556` (zero source edits; unchanged native build at `7a57aa42` and `bridge.dylib`), the lead verified:

- **Live route & pricing check (`$0`, lead-reported):** public and authenticated `GET /api/v1/models/openai/gpt-6.1-terra/endpoints` matched identically (`5` tags). Base and long-prompt (`>= 272,000`) token prices matched [`openrouter-prices-2026-11-08.json`](../../data/curator/openrouter-prices-2026-11-08.json) (`openai`/`azure` standard `1/5/0.05/1.25` and `2/7.50/0.10/2.50`; `openai/flex` half rates; `web_search: 0.01`, `discount: 0`, `status: 0`, `uptime_last_30m: 100`). Hold ceilings computed via `harness.curator.proxy.Price.reservation` stayed `$2.74788` (`16,384` output) and `$2.68644` (`8,192` hygiene output). Two non-price listing changes vs. `#1595` were noted: `overrides` moved under `pricing.overrides`, and `max_prompt_length` reported `None` (`context_length: 1,050,000` and `max_completion_tokens: 128,000` unchanged). `google-vertex/global` and `openai/fast` remained excluded by explicit `only`/`order: ["openai", "azure"]` and explicit `service_tier`.
- **Owner confirmation & dependency sync (lead-reported):** the owner confirmed `#1595` key, workspace, Standard plan, routing, provider restrictions, BYOK (unconfigured), plugins, guardrails/classifiers/automatic services unchanged with Web Search **Prevent overrides** OFF, and approved running `npm ci` at `.`, `tools/player_host`, and `tools/curator_host` to sync gitignored `node_modules/ws` from `8.22.0` to lockfile `8.23.4` (`PR #1692`).
- **Frozen inputs:** unmodified `docs/player-guide.md` (`context.txt`), unmodified `authentic-campaign-profile.md` + `#ordinary-survivor` binding + expiring Shelter setup (`prompt.txt`, matching `#1648` bytes), `player-host/20` OpenRouter `openai/gpt-6.1-terra` Medium (`context_cut` `60k/20k/10`, `max_context_images: 59`, `context_image_block: 20`, `pin_all_frames: true`, `recovery.consecutive_failures: 5` matching `#1558`/`#1627`/`#1638`), `curator-runner-config/5` Flex with escalation (`after_deferrals: 2`, `drain_seconds: 420`, hygiene enabled), empty initial board/knowledge, and prior `#1648` userdir archived intact at `.runtime/archive/prior-to-sequential-shelter-1695`. `--commitment-stop-usd` was omitted on all three sittings.
- **Authorization:** `auth-sequential-shelter-1695` (`spend-authorization/4`, `$68` limit, `$12` finish reserve, 8-hour window expiring `2026-12-30T01:55:47.565562+00:00`, lineage key `e0b8ef47c203657696c0535fd7f6678d`).

| Sitting | Invoked (UTC) | `request-finish-up` (UTC, from invocation) | Supervisor exit (UTC, from invocation) | Curator drain & final `v` | S-gate decision |
| --- | --- | --- | --- | --- | --- |
| `s01` | `17:56:05Z` | `18:51:06Z` (`55m01s`) | `18:52:38Z` (`56m33s`) | `drained` `564/564`, `v18` | **S1 PASS** → admit `s02` |
| `s02` | `18:54:07Z` | `19:49:09Z` (`55m02s`) | `19:51:25Z` (`57m18s`) | `drained` `518/518`, `v36` | **S2 PASS** → admit `s03` |
| `s03` | `19:52:06Z` | `20:47:08Z` (`55m02s`) | `20:48:48Z` (`56m42s`) | `drained` `546/546`, `v50` | Final sitting cap reached |

All three `s01`–`s03` admissions ended `orderly_stop` (`pause: false`, all four custody flags `true`, `store_seal` `wal_bytes: 0`, normal exit `0`, final Quit-EOF at ops `565`/`519`/`547`, `0` stderr bytes across all four logs). Elapsed times in the schedule table above are supervisor invocation-to-stop and invocation-to-exit wall intervals (distinct from receipt `wall_seconds` in [`data/evaluation/runs.jsonl`](../../data/evaluation/runs.jsonl); timestamps come from supervisor task logs, `finish-up-request.json`, and `watch-terminal.json`). At each Resume boundary, the lead ran `run_ledger totals` on a scratch ledger copy to keep `main` clean (lead-reported: both returned `admit: true` with `>= 21,827 s` remaining vs. `> 5,400 s`, not archived verbatim in the sealed bundles); final hold rows in `review/auth-final-with-holds.json` reproduce `0` active holds, `0` unresolved exposure, `0` `above_hold`, remaining reserves `>= $11.94` (floor `>= max($6, prior_finish)`), and conservative headroom `$44.366351750` (before `s02`) and `$40.655891575` (before `s03`).

## Evaluator table and lineage continuity

Generated from [`data/evaluation/run-metrics.jsonl`](../../data/evaluation/run-metrics.jsonl) joined to [`data/evaluation/runs.jsonl`](../../data/evaluation/runs.jsonl) (`study=1695`, `core=6`, `binding=cdda:3`; `<!-- evaluate-table -->` markers omitted because `tools/check.py --fast` checks marked blocks only against `--historical` ledgers). Per `S-EVIDENCE`, per-sitting attempt counts, player-lane reported spend, and wall seconds live solely in `data/evaluation/runs.jsonl`.

| Run | End | Game h | Decisions | Setup | Routine pace | Long activities | Out of play | UI | Interruptions | Longest unchanged run | Frame loops | $ / decision | Large rewrites |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| sequential-shelter-1695-s01 | operator_stop | 0.50 | 563 | 17 | 1.5 | 0 · 0.00 h | 52% | 46% | 5% | 2 | 0 | 0.0052 | 4% |
| sequential-shelter-1695-s02 | operator_stop | 1.60 | 517 | 3 | 2.0 | 1 · 0.50 h | 57% | 47% | 9% | 4 | 0 | 0.0057 | 6% |
| sequential-shelter-1695-s03 | operator_stop | 2.84 | 545 | 3 | 2.0 | 2 · 1.43 h | 63% | 56% | 6% | 2 | 0 | 0.0053 | 0% |

`tools.evaluate evaluate-lineage` (`core 6 / cdda:3`) reported:

- **Boundaries:** `s01 → s02` and `s02 → s03` both had `gap_seconds: 0`, `rewound: false`, `episode_changes: []` (`same_identity: "unknown"` automatically; confirmed directly from frames below).
- **Elapsed lineage totals:** `3` admissions, `1,625` decisions, `4.937` game-hours (`17,772 s`), `10.94` game-s/decision, `1.933` long-activity hours (`39.2%`).
- **Publication carry:** `2/2` matched (`v18` drained → frozen `v18`; `v36` drained → frozen `v36`; `missing: []`). Running-actor `knowledge_carry` reported `0/2` as expected because tail drains advanced `v16 → v18` and `v33 → v36` after each actor stopped.
- **Prompt cache & stalls:** `host.jsonl` recorded `96.91%` (`s01`), `96.83%` (`s02`), and `97.26%` (`s03`) cache share across the sittings' player traces (attempt counts live in `data/evaluation/runs.jsonl`), `74` context cuts (`25`/`24`/`25`), `0` upstream stalls, and **`1` gameplay `stall-detected` tail notice** (`s02` `request-81`, three consecutive unchanged `computer_input` captures; matches `"host.stall_notices": 1` in `run-metrics.jsonl`). `s02` also recorded one `resume-degraded` tail notice.
- **`#164` disposition:** **inconclusive** (descriptive only; no matched five-per-side comparison against a changed player model or runtime).

## Creation, reload identity, and E1 payoffs

All `1,625` `session.sqlite3.sources` rows (`562`/`518`/`545`) resolved on disk with matching SHA-256 digests. Selected frames were verified directly by pixel inspection:

- **Ordinary Survivor creation (`s01` `op 1..20`, `source 185` & `297`):** tab `POINTS` → `Survivor`, scenario `Evacuee`, profession `Survivor`, `Str 8 / Dex 8 / Int 8 / Per 8`, `Traits: None!`, `vehicles: 2`, eight skills at `1`, automatic Start Backgrounds (`Driving License`, `Simple Home Cooking`, `Computer Literate`, `Social Skills`, `High School Graduate`, `Mundane Survival`), `Lifestyle: underpowered`, `Knowledge/Offense/Defense/Social: average`, `Shelter – Open Floorplan`. Playable control opened at `Spring, day 61, 8:00:00 AM`, `evac shelter A-23`, companion `Kurt 'Best' Henson`; `op 21` (`source 347`) identified `Irvin Darby`.
- **Reload matches:** `s01` `18889` ↔ `s02` `178` (`8:30:01 AM`, wooded field recess, `138 murky water`, wooden club; byte-identical save manifests and `v34` board carryover) and `s02` `24071` ↔ `s03` `182` (`10:06:00 AM`, apple orchard east fence and road, wooden club; byte-identical save manifests and `v74` board carryover). `s03` closed cleanly at `12:56:12 PM`, river bank (`19062` / `19133`: `» Yorkana (1)`), full health (`|||||` on all six body parts).

| Item | Lifecycle (`vN`) | Final status (`dec/rew/cut`) | Verified outcome & `E1` post-reload payoff |
| --- | --- | --- | --- |
| `p1` | `v1 A → v11 D` | `done` (`165/5/4`) | Shelter survey closed after shifting to defense. |
| `p2` | `v2 P → v25 X` | `dropped` (`0/0/9`) | Holy-symbol mission failed at `s01` `op 426`/`14277` (`8:23:17 AM`, cause unknown); explicitly dropped at `v25` (aged out of `recent_closed` at `v30`). |
| `p3` | `v6 P → v8 X` | `dropped` (`0/0/1`) | Quarterstaff merged into `p1`. |
| `p4` | `v11 A → v17 P → v18 A → v28 P → v33 A → v39 D` | `done` (`324/16/9`) | **`E1` PASS.** Boiling can (`s01` `12320`) carried across `s01 → s02`; `s02` rejected loose murky water (`299cfc6e`), gathered river water (`1754`), boiled on a bare-dirt pine-bough fire (`op 82`/`3620`, `8:42:05 AM`), and bottled hot clean water (`op 86`/`3904`). |
| `p5` | `v17 A → v18 D` | `done` (`0/0/0`) | Broke contact with garghoul (`s01`). |
| `p6` | `v28 A → v33 P → v39 A → v57 D` | `done` (`314/12/8`) | Post-reload crate smash (`s02` `op 276–277`/`12956`, `12982`) yielded 5 nails and 3 planks; former contents unknown. |
| `p7` | `v40 P → v93 A → v100 P → v104 A` | `active` (`188/8/23`) | Partial across `s02 → s03`: digging stick crafted; `6` then `+3` rocks staged (`s03` `18245`, `18601`) plus `1` carried (`v106`). `11` still needed. |
| `p8` | `v52 P` | `parked` (`0/1/19`) | Stall oven retained as parked alternative through `v106`; untested. |
| `p9` | `v57 A → v58 P → v64 A → v65 P → v66 A → v92 D` | `done` (`524/15/13`) | **`E1` PASS.** Hammer/binding search carried across `s02 → s03`; recovered 40 thread, crafted makeshift hammer (`s03` `op 318`/`13155`, `10:45:42 AM`), picked up (`op 320`/`13187`), confirmed hammering `>= 1` green in brazier recipe (`13270`). |
| `p10` | `v58 A → v60 P → v62 A → v64 D` | `done` (`36/2/3`) | `s02` makeshift crowbar (`op 377`/`17528`, `9:55:30 AM`); pried 5 crates, cached in `s03`. |
| `p11` | `v60 A → v62 D` | `done` (`24/0/1`) | Retreated north from wasp (`s02`). |
| `p12` | `v65 A → v66 D` | `done` (`0/0/0`) | Retreated east from hostiles (`s02`). |
| `p13` | `v92 A → v93 P` | `parked` (`11/1/5`) | Brazier recipe checked (`13269–13270`); missing sheet metal / bucket + pointed tool. |
| `p14` | `v100 A → v104 X` | `dropped` (`56/1/2`) | 3 clean-water portions finished; 4th lost fire at `12:52:15 PM` (`18128`), picked up at `14%` (`18222`/`18225`). Plan item dropped explicitly at `v104`; `14%` craft retained. |

Zero silent plan drops occurred across all `106` commits (`36` cuts).

## Same-life lessons (`E2`) and strict `#1690` (`E3`) check

All five `player.sqlite3.hints` entries were `kind: "lesson"`. Zero survivor/companion/world/proper-place names appeared in the first four; the fifth embedded `Irvin`.

| Hint ID (sitting) | Source(s) | Zero name leakage? | `#1690` triad assessment & later reuse |
| --- | --- | --- | --- |
| `057f2f8b` (`s01`) | `7879`, `8236` | **Yes** | Scoped recheck lesson (cloudy distant look appeared empty vs. bright close inspection found supplies; club strike clang left contents visible). `v15` shifted west on corrected stock; `s01` `request-515` read locker article. Fresh transfer of the lighting rule unverified. Published in `v7`. |
| `e57da9ee` (`s01`) | `13916` | **Yes** | Failure half (186 frozen murky water: `"You don't have the tools to crush frozen liquids."`). Carried in `v23`/`v25`; `s01` `request-567` later read fact. Published in `v13`. |
| `06a8b507` (`s01`) | `14518`, `14522`, `14673` | **Yes** | Recovery half (carrying rock enabled crush pickup of 4 from 67 frozen murky water; fragile-item warning). Paired with `e57da9ee`, forms a triad candidate (caveat: 186 vs. 67 stack, not same-stack before/after). `v26` pivoted to thawing/boiling; no second crush observed. Marked duplicate of `v13` fact. |
| `299cfc6e` (`s02`) | `558`, `568`, `567` | **Yes** | Partial standalone (loose murky water failed ordinary-water boiling requirement; recipes listed filter/tablets). Immediately drove `v36` pivot → `v37` river water → `v39` boil payoff; `s03` `requests 398, 475` retrieved fact. Published in `v19`. |
| `2e67d79d` (`s03`) | `7200`, `7201` | **No (`"Irvin"`)** | Fails strict `#1690` (embeds `"Irvin"`, no recovery inside hint). `v86–v92` subsequently succeeded with garment-recovered thread, without explicit hint citation. Published in `v41`. |

The [29 December modeling study](2026-12-29-empirical-run-modeling-and-sequential-sizing-445.md) reported `0/20` strict `#1690` triads across historical lives (`6` deeply audited). Measured on a different denominator here (individual raw `player_hint` texts), four of five raw hints carried no survivor, companion, or proper world/location names, while `2e67d79d` named `Irvin`. Crucially, the corresponding **published curator facts** still embed proper place names (`A-23` in `F:55`, `Rupert` in `F:78–79`), and `F:55` notes that position, illumination, and a locker strike changed together; **neither candidate triad has passed an independent `#1690` cross-life isolation/scoping audit**, so both remain provisional and `#1690` remains open.

## Curator coverage, hygiene, and Watch (`E4`)

- **Curator repository (`.runtime/knowledge/sequential-shelter-1695/cdda`):** `315` rows (`286` facts, `29` articles) across `v1`–`v50`, `3/3` `100%` drains (`564`/`518`/`546`), `0` unconfirmed or unexamined ops, `rate_breaker: closed` at every closeout. Zero rows literally named hint IDs or `pN` IDs; `11` facts shared hint source citations and editorial resolutions (`E:1–5`) linked `13` fact IDs.
- **Flex deferral & Standard escalation:** `s01` had `4` curator SSE `429` `rate_limit_exceeded` replies (`status: 200`, `capacity_deferred` at `$0`), triggering `4` Standard-tier `openai` escalation sessions (`42` `default` request ends). The other `41` curator sessions used Flex (`395` Flex request ends).
- **Hygiene:** `0` hygiene starts across `470` polls (`s01`: `148`, `s02`: `150`, `s03`: `172`; states: `224` `backlog`, `144` `no-work`, `51` `ingestion-due`, `51` `min-windows`).
- **Live Watch probes (`E4`):** `spectator-probe/2` passed `3/3` (`ok: true`, `problems: []`) against the printed gateways, including `--sibling-session` probes on `s02` and `s03`. Receipts are sealed in the `review` bundle (`review/probes/s0{1,2,3}-probe.json`). This confirms sampled live parity, not continuous coverage or human comprehension (fresh `#143` offline Watch comprehension on this trace is the next action).

## EVSI decision-flipping matrix verdict

From [the 29 December modeling study](2026-12-29-empirical-run-modeling-and-sequential-sizing-445.md):

| Matrix row | Verdict | Next action |
| --- | --- | --- |
| Accepted investment never enters `update_plan` or disposition | Untriggered | — |
| Captured, then silently dropped across revision/cut | Untriggered (`p2` dropped `v25`; `p14` dropped `v104`) | — |
| Preserved before save, missing on verified Resume | Untriggered (`2/2` exact save/board/clock matches) | — |
| Failure→repair→confirmation never published or absent from view | Untriggered in verified cases (`v7`, `v13`, `F:125–126`) | — |
| Delivered lesson ignored or mistake repeated | **Triggered (`s03` fire loss):** `request-541` read `F:125` (`s02` fire loss), boiled with 4 wood + twigs, then `requests 572, 576` attempted extra portions on the dwindling fire, which went out at `14%` (`18128`). | Freeze matched offline first-choice comparison for salience/attention. |
| Selected investment pays off cleanly | **Triggered (`p4` `v34→v39`, `p9` `v74→v92`)** | Retain current player; run `$0` `#143` Watch comprehension comparison on this fresh trace. |
| Death before payoff | Untriggered (alive at `s03` save) | — |

## Spend reconciliation, anomalies, and revocation

The player-lane receipt totals (attempts, player-lane reported USD, `spend_complete`, `unreported_attempts`, and `wall_seconds`) live solely in [`data/evaluation/runs.jsonl`](../../data/evaluation/runs.jsonl). Because `s03` had one unreported attempt, `run_ledger totals --study 1695 --envelope 68` returned `admit: false` (`accounting_complete: false`, `incomplete_admissions: 1`) as required. The revoked broker ledger (`auth-sequential-shelter-1695`, sealed at `spend-auth/ledger.sqlite3` and `review/auth-final-with-holds.json`, `revoked: true`, `active_holds: "0"`, `above_hold: 0`) accounts across **both** lanes:

| Sitting / lane | Settled holds | Lane / aggregate settled USD | Non-settled holds |
| --- | ---: | --- | --- |
| `s01` player | `617` | See `runs.jsonl` (`sequential-shelter-1695-s01`) | `2` `released` (`request-321`, `request-566`; IPv6 TLS `10 s` `deadline-before-dispatch`, `$0`) |
| `s01` curator | `141` | `$0.972864500` | `4` `capacity_deferred` (Flex SSE `429` `rate_limit_exceeded`, `$0`) |
| `s02` player | `589` | See `runs.jsonl` (`sequential-shelter-1695-s02`) | `0` |
| `s02` curator | `158` | `$0.786403425` | `0` |
| `s03` player | `625` | See `runs.jsonl` (`sequential-shelter-1695-s03`) | `1` `missing_usage` (`request-260`, HTTP `429` `credits-or-limit`, `openrouter_admission_control`, `0` output/usage; **`$2.74788` unresolved exposure**) |
| `s03` curator | `138` | `$0.747174400` | `0` |
| **Both lanes (`2,275` holds)** | **`2,268`** | **`$11.236701475`** (all-lane `tracked_spend`) | **`$2.74788` unresolved exposure** (`$0.09037925` finish spend included in settled total) |

Conservative accounted total (`tracked_spend + unresolved_exposure`): **`$13.984581475`** against the `$68` envelope. Notably, `s03` `request-260` showed why the `$68` (`u = 2`) envelope and omitted `--commitment-stop-usd` mattered: an OpenRouter Standard-tier admission-control `429` with zero body output (`345` bytes, `provider_events: 0`) does not qualify for Flex-only `capacity_deferred`, so it retained `$2.74788` exposure; the retry (`request-261` at `20:14:24.974Z`) succeeded cleanly. Remaining `4` `tool-refused` host events were `3` undispatched `computer_input` calls after `orderly-stop` (`s01` `request-612`, `s02` `request-582`, `s03` `request-619`) and `1` undispatched `update_plan` (`s02` `request-306`, `invalid-plan-item-id`; fixed by `request-307` committing `v57`).

Zero stale Enactive processes remain and `.runtime/bridge/game.lock` is free.

## Evidence retention and delegates

All raw evidence is sealed under `.runtime/evidence/` and indexed in [`data/evidence/index.json`](../../data/evidence/index.json) (private visibility, full SHA-256 verification passed via `tools.evidence verify --full`):

- `sequential-shelter-1695-31cbfa68-s01`, `-s02`, `-s03` (sealed session directories)
- `sequential-shelter-1695-31cbfa68-campaign` (Q4 `frame-pair-reconciliation/1`, `trace-projection-4-receipt/1`, `sessions-verify-full.txt`)
- `sequential-shelter-1695-31cbfa68-review` (`spectator-probe/2` receipts, revoked spend-authorization ledger snapshot, final `v50` knowledge repo, and audit extract)

Post-run read-only audit delegations are recorded in [`data/evaluation/coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl): an initial Codex `gpt-6.1-terra` Medium explorer returned early as incomplete (`21 s`, `not_used`), escalated per [model routing](../operations/model-routing.md) to Codex `gpt-6.2-sol` High (`293 s`, `used`, cross-checked directly against frames by the lead).
