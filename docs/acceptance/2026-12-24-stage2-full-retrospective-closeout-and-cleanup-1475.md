---
owner: lead
status: historical
kind: study
date: 2026-12-24
scope: "#1475 Stage 3 owner acceptance, four-track full retrospective (#1471 to Stage 2 v13), decision consolidation, and verified 3.25 GiB disk cleanup"
---

# `#1475` Stage 3 owner acceptance, full retrospective (`#1471` → Stage 2 v13), decision consolidation, and verified disk cleanup

## At a glance

- **Date:** 2026-12-24
- **Base commit:** `65d402073ae5c2e43c1c48dd75a9965d98225845` (`PR #1497`)
- **Issue:** [#1475](https://github.com/CVX-Hull/enactive/issues/1475) (child of [#143](https://github.com/CVX-Hull/enactive/issues/143))
- **Outcome:** Stage 3 Owner Video Viewing Gate **ACCEPTED** (`morgan_hale_episode1_terra_v13.mp4`, SHA-256 `ea795df9e4aa9d09fcdb35c7ab4ae9f2190eaa5a2b3ef3b09603788111118d3f`), `#1475` staged for closure (`Closes #1475` / Project `#2` `Done` upon merge and post-merge check), `16` intermediate `#1475` decision rows consolidated into `owner-decisions-archive.md#replaced` behind one standing Story-First Video Storytelling Standard, `3.25 GiB` (`3,490,671,864` B) offline scratch reclaimed with `68/68` engine tests and frozen-timeline reuse verified, and focus returned to the core playing system and backlog grooming.
- **Standing boundaries preserved:** `#143` Chronicle / Video UI stays parked; `#1461` Stage 2 stays held at `$0.00`; `#191` live second-game selection stays deferred; `.runtime/evaluations/video-storyboard-1471/sealed-key.json` (`0444`, `536` B) remains unopened; `0` live game launches; `0` edits to live runtime, player host, curator host, or `web/app/`.

## 1. Stage 3 owner video viewing gate acceptance

Following delivery of Stage 2 v13 (`PR #1497`, `65d40207`; [Stage 2 v13 study](2026-12-24-stage2-v13-natural-v4-voices-and-survival-opening-1475.md)), the owner watched `.runtime/evaluations/video-story-first-1475/video_stage2_v13/morgan_hale_episode1_terra_v13.mp4` (`5:48.967`, `1280 × 720`, `30 fps`, `74,676,833` bytes, SHA-256 `ea795df9e4aa9d09fcdb35c7ab4ae9f2190eaa5a2b3ef3b09603788111118d3f`) and accepted the prototype at the Stage 3 Owner Video Viewing Gate (“No this version seems good now.”), directing a full retrospective from `#1471` through Stage 2 v13 and then approving:

1. Closing `#1475` (`Done`) and persisting the full retrospective, consolidated standing video-storytelling standard ([owner decision](../decisions/owner-decisions.md#video-story-first-1475-stage3-acceptance-and-consolidated-standard-2026-12-24)), and `model-routing.md` evidence updates.
2. Executing the verified zero-loss offline disk cleanup reclaiming `3.25 GiB` while preserving every v13 runtime dependency, canonical media master, cited provenance directory, and `#1471` blind key ([archived cleanup ruling](../decisions/owner-decisions-archive.md#used-stage2-full-retrospective-and-disk-cleanup-1475-2026-12-24)).
3. Returning focus to the core playing system and full backlog grooming, including registering applicable retrospective and generalization future action items.

## 2. Four-track cross-family full retrospective (`#1471` → `#1475` Stage 2 v13)

All four read-only retrospective tracks ran on `main` `65d40207` with offline artifacts preserved under `.runtime/evaluations/video-story-first-1475/full-retrospective/`.

### Track 1 — Creative, storytelling & craft arc (`antigravity / claude-opus-5-5 / high`, `151 s`; fallback after `claude-code` 5h cap failed in `4 s`)

- **Five-chapter arc:** (A) `#1471` engineering-first shot-first slide-deck EDL (`26` events in `~90 s`, banned causal conjunctions, local `say` restarts) rejected at viewing; (B) Stage 1 v1–v5 continuous story-first audio (survival-show genre fit, selective AI context, zero moralizing, unhurried opening); (C) Stage 2 v1–v4 truth and grounding (balanced noteworthy AI framing, CDDA-analogous pixel art, model-name casting, `entity-registry/1`, Earned Narrative Transitions); (D) Stage 2 v5–v10 craft mechanics followed by literalist over-correction (word-anchored AV sync, zero corner chrome, single compiled timeline, music removal, 6-field pre-render panel brief gate); (E) Stage 2 v11–v13 artistic license and voice reset (Three-Tier Truth vs. Art contract, four `#191`-portable cinematic modes, fast Animatic Pillar A gate, clean chronological survival-stakes opening, natural-flow zero-tag `eleven_v4` voices with `Genevieve` + `Enactive - Terra T1`).
- **Six recurring failure modes that drove 13 visual iterations:** (1) memory-system-as-subject drift (`4` owner corrections across v5–v13); (2) five opening rewrites (v6, v10, v11, v12, v13); (3) engineering-first literalism swinging into over-correction (v10 reached `73.8%` unbacked flat cards and `82.1%` static `HOLD` shots despite earlier anti-PowerPoint rules); (4) PowerPoint relapse until hard live-backdrop floors and the 15-Second Mute Test landed; (5) generated panel drift from game captures (e.g., bricks under oven, water heater reused on indoor kitchen oven beat); and (6) voice over-engineering then over-acting before moving to `eleven_v4` natural flow.
- **Root systemic cause:** Through v10, every automated review checked truth and technical sync rather than watchability; a dedicated Cinema & Storytelling reviewer and fast Animatic Gate only arrived at v11, while sampled-frame QA still cannot substitute for uninterrupted 30 fps human viewing.
- **Six durable breakthroughs:** continuous story-first narration with an owner listening gate; genre-fit survival stakes without moralizing; game-grounded art + entity registry + pre-render physical-plausibility brief; single word-anchored compiled timeline; Three-Tier Truth vs. Art contract with four cinematic modes; natural pleasant two-voice polyphony with verbatim contestant quotes and music-free soundscape.
- **Likely-unnecessary ceremony to avoid repeating:** `#1471`'s `17` linter codes / `64` mutations / CSPRNG ballot before anyone watched a cut; `7` premature `FORMAT_PROFILES`; multi-bus audio contracts written while `#191` is deferred; per-subtype occupation/yohaku percentages; model-tier vocal-weight theory; manifest-flag review churn; and on-screen attestation corner chrome removed in v6.
- **Cheap polish & continuity items deferred to Episode Two (do not re-open v13):** fix `t25` tense slip (`"has been"` → `"had been"`), clean stale delivery notes in `episode1_script_v13.json` (`s04`/`t05`/`t16`/`t23`/`t32`), trim `t24` `"the guards are on"` repetition, carry Day-63 entity state and `audience_witnessed` recap rules (withholding Bethann; paying off or explicitly parking `"another line and pits"` and the refugee center), and probe provider model tiers at production start (`eleven_v4` lesson).

### Track 2 — Modular engine, `#191` portability & productionization gap (`codex / gpt-6.2-sol / high`, `168 s`)

- **What transfers today:** All nine shared modules under `.runtime/evaluations/video-story-first-1475/engine/` (`schema.py`, `timeline_compiler.py`, `audio_mixer.py`, `visual_compositor.py`, `gameplay_view.py`, `map_renderer.py`, `icon_library.py`, `surface_cards.py`, `audit_checks.py`) cleanly isolate the `cdda_binding.py` palette/atlas/HUD layer (`68/68` tests, `0` episode-token neutrality hits), giving source-level support for a second binding while `#191` cross-game runtime behavior remains unverified under `P-GENERALITY`.
- **Four layers needed before Episode Two or second-game (`#191`) generalization:**
  1. **Sealed-evidence adapter:** Resolve indexed captures, timed media, quotes, clocks, and entity states via `harness/historical/` instead of builder-hardcoded campaign paths.
  2. **Declarative editorial planning:** Author beats, claims, proof choices, word/occurrence anchors, shot intent, and Episode Two recap profiles as declarative data rather than `363` lines (`42%` of the `857`-line `build_episode1_v13.py`) of hand-coded Python.
  3. **Game presentation, asset preparation & timed native-game-audio contract:** Package viewport/proof geometry, optional map topology, sprites, diagram types, and artwork-hash manifests inside the game binding; carry sealed clip audio and source offsets into the timeline with speech priority, seam fades, duplicate Foley suppression, and baked-OST rules (`INTERFACE` and clip-audio ingest are currently unimplemented).
  4. **Repeatable media build & ID-keyed mixer gain planning:** Replace `build_episode1_v13.py`'s sample-count monkey-patch on `_level` (`+0.20 / +0.52 / +0.26 dB` for `t05`/`t15`/`t31`) with bounded ID-keyed gain planning inside `audio_mixer.py`, reuse completed stages by input hash, and route provider keys through tracked `tools/credentials.py` instead of an import-time Keychain lookup.
- **Promotion boundary:** Keep data flow strictly one-way from sealed evidence (`harness/historical/`) to offline video artifacts (`P-TRUTH`, `ADR 008`, `ADR 009`, `C-SPECTATOR`): promote schema, compiler, and mechanical audits first into a tracked offline package with a `tools/` CLI, then move renderers and the mixer behind that CLI once a second offline fixture exercises a distinct theme, HUD, and media shape, leaving `#143` live UI parked.

### Track 3 — Quantitative orchestration, quota & review audit (`codex / gpt-6.3-astra / high`, `214 s`)

Verified across all `182` `#1471`/`#1475` rows in `data/evaluation/coding-agent-attempts.jsonl` (`L2466–L2514, L2519–L2651` on `65d40207`; `13` `#1471` + `169` `#1475`):

- **Overall reliability & efficiency:** `174/182` hand-backs (`95.6%`), `173` used/merged (`32` merged, `141` used, `6` not_used, `3` discarded), `594` confirmed findings / `5` rejected, `5` repairs, **`0` recorded false reports**, `41,236 s` (`11h 27m 16s`) aggregate delegate wall time (median `155 s`; reviewers `45.0%` of wall time).
- **Pool balance:** Codex `123` (`67.6%`, `122/123` HB, `27,643 s`), Claude Code `41` (`22.5%`, `34/41` HB, `10,654 s`), Antigravity `18` (`9.9%`, `18/18` HB, `2,939 s`).
- **Configuration evidence (update evidence in `model-routing.md`, retain defaults):**
  - `gpt-6.2-sol / medium`: `26/26` hand-backs across `#1471`/`#1475` (`25/25` bounded workers: `3/3` `#1471` + `22/22` `#1475`, `0` timeouts, `24` merged, `23` without repairs, `1` 36 s gitignored-worktree authorization stop; plus `1/1` `#1475` explorer).
  - `gpt-6.3-astra`: `93/94` hand-backs across `#1471`/`#1475` (`385/0` findings; sole timeout was `901 s` broad outside research on `#1471`; `0` reviewer timeouts).
  - `claude-sonnet-5-6`: `12/14` hand-backs (`10/11` High reviews `49/0` findings; `2/3` Medium workers with `3/3` merged including the 314 s final-turn quota-cap compositor); only `L2519` and `L2529` explicitly attested `models_reported` in the ledger.
  - `gemini-helium`: `12/12` High secondary reviews (`44/0` findings, median `128.5 s`) plus `3/3` no-shell research explorations (`95 s` median).
  - **Claude five-hour quota cap** accounted for all `7` failed rows (`6` immediate failures totaling `17 s`, plus the `314 s` final-turn failure whose worktree still passed and merged); Antigravity absorbed quota failover cleanly with `0` failures.
- **Review-loop & documentation-churn finding:** Stage 1–3 audiovisual and PR reviews spanned `88` deduplicated attempts (`13,552 s`, `295` confirmed findings) and caught major truth/geometry defects (e.g., v11 panel-receipt bypass closed by 5 negative mutations; v12 B1 eastward-through-zombies retreat bug). Stage 2 PR R2 re-verification alone took `1,287 s` across 13 versions (`8` returned `0` findings; `5` returned `8` residual documentation findings). Track 3 proposed a 4-item pre-review reconciliation check inside existing review preparation (ledger receipts/counts, final-frame vs. rounded durations, closure tense/attribution, cited paths/labels).
- **Media consumption accounting:** `15,266` ElevenLabs subscription characters are directly evidenced across Track 3's selected raw receipts (`audio_v7–v10`, `audio_v13–v16`, and `v13` audition/showcase receipts: `5,524` in v13 alone, including `3,804` auditions/showcases + `1,720` final 33-turn synthesis; `~1,631` characters exposed to recasting 31 unchanged turns after discovering `eleven_v4` late). Earlier tracked studies separately record observed subscription deltas of `1,300` ([Stage 1 v1](2026-12-20-story-first-credentials-and-audio-gate-1475.md)), `1,882` ([Stage 1 v5](2026-12-22-multi-format-series-episode-audio-gate-1475.md)), and `2,064` ([Stage 2 v2](2026-12-22-stage2-v2-game-analogous-pixel-video-1475.md)) characters, whereas raw `FREEZE.json` receipts are absent for `audio_v1–v6` and `v12` audition counters are missing. Account balance moved `250,132 -> 215,287` (`34,845` account-level delta; attribution across the full period and `0`-delta `audio_v14`/`v15` reads remain unconfirmed for final settlement). Documented incremental image API spend stayed `$0.00` across v10–v13.

### Track 4 — Transcript hygiene, decision consolidation & drift audit (Lead + built-in `explorer` `76ad4708`, `123 s`)

- **Transcript audit (`5,468` lines, `53` unique user turns):** Caught `53` recurring inline `python -c` escaped-quote (`\"`) `SyntaxError`s (prevented going forward by writing scratch scripts via `write_file` instead of escaped inline quotes).
- **Decision-log consolidation:** `docs/decisions/owner-decisions.md` had accumulated `16` stacked `#1475` rows (`L47–L62`, `63.6 KB`). In this closeout PR, all `16` intermediate `#1475` iteration rows are moved intact into [owner-decisions-archive.md#replaced](../decisions/owner-decisions-archive.md#replaced) behind one consolidated standing [Story-First Video Storytelling Standard & `#1475` Stage 3 Acceptance](../decisions/owner-decisions.md#video-story-first-1475-stage3-acceptance-and-consolidated-standard-2026-12-24) row (zero deleted history; active-page fragments checked by `tools/check.py --fast` and all `77` relocated decision-anchor references across active and historical pages verified by explicit link sweep).
- **Stale tracker reconciliation:** Updated `docs/overview.md` (which had lagged at Stage 2 v8) in this closeout PR; `.runtime/evaluations/video-story-first-1475/STATE.md` (which had lagged at Stage 2 v12), GitHub `#1475` (`Closes #1475` / Project `#2` `Done`), and parent `#143` (recording `#1475` Stage 3 acceptance while keeping `#143` UI parked) reconcile upon merge.

## 3. Verified zero-loss offline disk cleanup (`3.25 GiB` reclaimed)

Executed and verified on `2026-12-24` via `/Users/shilongdai/.gemini/antigravity/brain/645e28c5-fc53-4b6b-ad24-47a88f68f59b/scratch/cleanup_1475_1471.py`:

| Directory | Before (`du -sh`) | After (`du -sh`) | Preserved |
| --- | ---: | ---: | --- |
| `.runtime/evaluations/video-story-first-1475/` | `3.1G` | `325M` | Canonical `video_stage2_v13/` (`morgan_hale_episode1_terra_v13.mp4` hardlinked to `episode.mp4`, SHA-256 `ea795df9…`), `audio_v16/`, `engine/`, `full-retrospective/`, all five hidden v13 runtime asset paths (`stage2_v3_assets/`, `stage2_v11_assets/morgan_portrait_single.jpg`, `audio_v11/foley/`, `audio_v12/ambience/`, `video_stage2_v10/shelter_concrete_air_gain.wav`), `video-direction-bible.md`, `episode1_script_v13.json`, `entity_registry_v12.json`, `build_episode1_v13.py`, `build_audio_v16_v4.py`, `STATE.md`, and cited provenance metadata |
| `.runtime/evaluations/video-storyboard-1471/` | `496M` | `55M` | Unopened `sealed-key.json` (`0444`, `536` B), `blind-media/`, `stage-a-hashes.json`, `blind-validator.html`, `media_receipt_index.json`, and frozen EDLs |
| **Total reclaimed** | | **`3,490,671,864` bytes (`3.25 GiB`)** | All `.runtime/evidence/`, `.runtime/Cataclysm.app`, `.runtime/archive/`, `.runtime/evaluations/{campaign-1461-stage1,chronicle-model-1467,chronicle-probe-1460,chronicle-probe-1438}`, and `.runtime/credentials.json` strictly untouched |

**Post-cleanup verification:**
- `compile_edit()` frozen-timeline check (`POST_CLEANUP_INTEGRITY_OK`): confirmed unchanged `4d8c62bb…` timeline digest and unchanged `ea795df9…` MP4 digest with zero missing runtime assets.
- `PYTHONPATH=. .venv/bin/pytest -q .runtime/evaluations/video-story-first-1475/engine/test_engine.py`: **`68/68` passed**.
- `.venv/bin/python -m tools.evidence verify --index-only`: consistent (`0` integrity errors).

## 4. Logged retrospective delegate attempts

All five retrospective delegate attempts on base commit `65d402073ae5c2e43c1c48dd75a9965d98225845` (plus this closeout PR's clean-context review attempts) are recorded in `data/evaluation/coding-agent-attempts.jsonl`:

| Track | Coding agent / model / effort | Role | Hand-back | Wall s | Outcome |
| --- | --- | --- | --- | ---: | --- |
| Track 1 (initial attempt — 5h cap) | `Claude Code / claude-opus-5-5 / high` | `explorer` | `failed` | `4` | `not_used` |
| Track 1 (creative & craft arc failover) | `Antigravity / claude-opus-5-5 / high` | `explorer` | `handed_back` | `151` | `used` |
| Track 2 (architecture & `#191` portability) | `Codex / gpt-6.2-sol / high` | `explorer` | `handed_back` | `168` | `used` |
| Track 3 (182-row orchestration & review audit) | `Codex / gpt-6.3-astra / high` | `explorer` | `handed_back` | `214` | `used` |
| Track 4 (transcript, drift & cleanup audit — built-in `76ad4708`) | `Antigravity / gemini-helium-tiered-xhigh / null` | `explorer` | `handed_back` | `123` | `used` |

## 5. Next hand-off

`#1475` is staged to close (`Closes #1475` / Project `#2` `Done`) upon PR merge and merged-`main` verification. Future retrospective and generalization action items (offline video-engine promotion & `#191` second-game generalization, Episode Two continuity polish, and `#987` routing/review checklist items) are being evaluated alongside the concurrent Core Playing System & Full Backlog Grooming pass for owner registration approval.
