---
owner: lead
status: historical
kind: study
date: '2026-12-20'
scope: '#1475 Stage 0 shared repository Keychain credential helper (tools/credentials.py) and Stage 1 Story-First Continuous Radio Edit prototype, game-neutral 4-class truth verifier, ElevenLabs continuous narration with word-level timestamps, broadcast -16 LUFS audio mix, direct Lead listening QA, and Stage 1 Human Audio ("Podcast Test") Gate handoff'
---

# Story-First credentials and Stage 1 Human Audio Gate (`#1475`)

## At a glance

- **Stage 0 complete (`tools/credentials.py`, `C-SECRETS` / `R-KEY-LEAK`):** Generalized Enactive's existing `.runtime/credentials.json` + macOS Keychain resolver out of `tools/campaign_supervision.py` into a shared repository helper (`tools/credentials.py` + metadata-only `python -m tools.credentials check` CLI + `tests/test_credentials.py`), migrated `tools/campaign_supervision.py` to re-export it, added `ELEVENLABS_API_KEY` to `.agents/delegates.json` `drop_environment`, and updated [controls](../controls.md), [setup](../setup.md), [campaign supervision](../operations/campaign-supervision.md), and [documentation](../documentation.md) (`197` focused tests passed, `tools/check.py --fast` passed, `14/14` import-linter contracts kept).
- **Stage 1a–1b complete (Story-First Continuous Radio Edit + game-neutral 4-class verifier + pre-synthesis truth audit):** Mined Morgan Hale's full `#1424` Stage 2 `ref_ledger.json` into a verified spatial and motive ground-truth pack (`222` unique verified facts, `75` commitment milestones `ws:v1`–`ws:v122`, pre-prose `T1` contradiction quarantine, `clock3_tail_addendum`), authored ONE focused `3 min` single-arc continuous narration (**"The Blocked Road"**, `4` scenes, `10` beats, `493` words, `radio-edit-script/1`, SHA-256 `25f3202000851cc8`), and verified it with a game-neutral deterministic linter (`verify_radio_edit.py` + `12/12` pytest in `test_stage1_radio_edit.py` covering a synthetic systemic rail fixture, spatial-teleportation rejection, `MOTIVE_BECAUSE` / `CONSTRAINT_BUT` / `ENGINE_CAUSE` vs. forbidden `UNVERIFIED_OUTCOME_CAUSE`, `T1` quarantine, and UI/evidence-layer lexicon leaks).
- **Stage 1c complete (ElevenLabs Creator subscription synthesis + word-level timestamps + `-16.01 LUFS` continuous broadcast mix):** Resolved the owner's subscription-backed Keychain credential (`enactive-dev-elevenlabs`, Creator tier, `250,132` characters remaining before call; `$0.00` extra pay-as-you-go spend, `0` live game launches, `0` Stage 2 visuals generated) via `tools/credentials.py`, synthesized the entire `2,954`-character continuous narration in ONE `POST /v1/text-to-speech/JBFqnCBsd6RMkjVDRZzb/with-timestamps` call (`George - Warm, Captivating Storyteller`, `eleven_multilingual_v2`, `493/493` words aligned across all `10` beats, `187.014 s` dry narration, subscription counter delta `1,300` immediately post-call), and mixed a continuous D-minor atmospheric pad with `FFmpeg` `sidechaincompress` + 2-pass `loudnorm` (`191.714 s` master at `48 kHz` stereo, `-16.01 LUFS`, `-1.50 dBTP`, zero clicks/restarts).
- **Direct Lead audio listening QA + paired two-family truth audit (`0` Blocking findings):** Lead listened directly to the entire `3 min 11.7 s` broadcast master (`morgan_hale_the_blocked_road_master.mp3`) — natural storytelling cadence, clear spatial continuity from Evac Shelter A-23 through the Unity roadblock, Luxury Coupe discovery/turnaround, rural house, and Day 63 payoffs, and smooth ducking into pauses. Paired two-family truth audit (`codex / gpt-6.3-astra / medium` R1 caught `19` pre-synthesis nuances that were fixed before TTS, then confirmed `10/10` spoken beats clean in R2; `claude-code / claude-sonnet-5-5 / medium` independently confirmed `0` Blocking findings, `1` Important attribution nuance on `b05`'s reported second barricade line, and `5` Minor notes recorded transparently below for optional polish alongside any owner Stage 1 feedback).
- **Clean stop at the Hard Owner Audio ("Podcast Test") Gate:** `#1475` remains **OPEN (`In progress`)** on Project `#2`; Stage 2 visuals (Living Spatial Canvas, spotlighted `raw_capture` insets, and consistent illustrated panels) remain **blocked** until the owner listens and approves the continuous spoken story. `#143` Chronicle / Video UI stays parked, `#1461` Stage 2 stays held at `$0.00`, `#191` live second-game selection stays deferred, and `.runtime/evaluations/video-storyboard-1471/sealed-key.json` remains unopened.

[Issue #1475](https://github.com/CVX-Hull/enactive/issues/1475) · [Parent outcome #143](https://github.com/CVX-Hull/enactive/issues/143) · [`#1471` Stage B rejection & Story-First redesign](2026-12-20-video-storyboard-stage-b-rejection-and-story-first-redesign-1471.md) · [Owner decision (20 December 2026)](../decisions/owner-decisions.md#video-storyboard-1471-stage-a-rejection-and-story-first-redesign-2026-12-20)

---

## 1. Stage 0 — Shared repository credential management (`tools/credentials.py`)

Following the 20 December owner direction for consistent API-key hygiene across live gameplay supervision and offline media tooling (`R-KEY-LEAK`, `C-SECRETS`):

- Extracted `.runtime/credentials.json` + macOS Keychain (`security find-generic-password`) resolution out of `tools/campaign_supervision.py` into `tools/credentials.py` (`read_credential_map`, `credential`, `require_credential`, `credential_status`, and metadata-only CLI `python -m tools.credentials check`).
- Preserved fail-closed bounds (`64 KiB` regular JSON object, rejecting symlinks, directories, plaintext keys, or extra fields) and zero-secret-leakage diagnostics (`credential_status` inspects env keys and Keychain metadata without `-w` and never reads or prints passwords).
- Added `ELEVENLABS_API_KEY` to `.agents/delegates.json` `drop_environment` (`C-DELEGATION`) so delegated shells never inherit it.
- During Stage 1 setup, `tools/credentials.py` cleanly diagnosed that a pre-existing Keychain item (`service="elevenlabs"`, `acct="OAuth"`) held an expired OAuth JSON token (without printing any secret), after which the owner stored their subscription-backed API key under `enactive-dev-elevenlabs` and local git-ignored `.runtime/credentials.json` mapped `ELEVENLABS_API_KEY -> enactive-dev-elevenlabs`.

---

## 2. Stage 1 — Story-First Radio Edit, 4-class verifier & paired truth audit

Instead of `#1471`'s shot-first `~90 s` / 26-event slide deck, Stage 1 mined Morgan Hale's full `ref_ledger.json` (`4,632` verified events, `82` working-state declarations) to restore the physical journey and human motives that `#1471` had cut:

- **Central Dramatic Question:** *When a police roadblock separates Morgan Hale from the only shelter they know, can they turn a roadside Luxury Coupe and a rural house into a place to survive?*
- **Controlling Idea:** *Survival does not start when rescue shows up; it starts the moment you turn the car around and build from what is in front of you.*
- **Spatial Continuity (`7` nodes, `12` attested transitions, `0` teleportations):** `Evac Shelter A-23` → `North Road` (zombie) → `Unity Police Roadblock & Excavator` → `Roadside Luxury Coupe` (`19.6 L` gas, `24%` battery) → `Unity Roadblock` (barricades pushed, shelter walk for water/rations, return, reverse away from shelter) → `Rural House` (oven hauled outside onto dirt) → `Western-Branch House` (two zombies) / southern road → `Rural House` (fire under oven, empty refugee-center search, ankle socks unraveled for thread + wooden needle + bandana) → `Southern Settlement Field` (plank arm guards, zombie retreat) → `Rural House` (sapling twigs/leaves, western approach zombie, coupe trunk survival kit with `35` water purification tablets, young-tree debris long stick, **one** finished simple knife spear, `3` tablets purifying a jug of water).
- **Game-neutral deterministic verifier (`verify_radio_edit.py` + `test_stage1_radio_edit.py`):** Passed `12/12` pytest (`0` violations on `morgan_radio_edit.json` + synthetic systemic rail fixture + negative mutations rejecting spatial teleportation, forbidden `UNVERIFIED_OUTCOME_CAUSE`, unattested `"because"`, missing `MOTIVE_BECAUSE` commitment refs, quarantined `T1` refs/claims, UI/evidence-layer lexicon leaks, and `< 20`-word flashcard fragments).
- **Paired two-family semantic truth audit:**
  - **Pre-synthesis audit (`codex / gpt-6.3-astra / medium`, `152 s`):** Caught `19` subtle phrasing/certainty nuances BEFORE any TTS synthesis (roadblock gap vs. proven closure, sapling leaves+twigs, coupe trunk history, unfinished purification state, house wording, compass precision). All `19` were fixed prior to synthesis.
  - **R2 re-verification (`codex / gpt-6.3-astra / medium`, `65 s`):** Confirmed **`10/10` spoken beats clean** (`0` spoken Blocking/Important/Minor findings); `3` remaining JSON metadata items were resolved before freezing `morgan_radio_edit.json` (`25f3202000851cc8`).
  - **Independent second-family audit (`claude-code / claude-sonnet-5-5 / medium`, `130 s`):** Confirmed **`0` Blocking findings**, monotonic Day 61–63 chronology, zero spatial teleportation, strict `T1` quarantine, and clean spoken lexicon; flagged `1` Important attribution nuance on `b05` (the phrase *"another line and shallow pits lie beyond it"* rests on Morgan's `T2` reported-speech anchor rather than an independent visual observation beyond the widened gap) plus `5` Minor phrasing/metadata notes (`b02` *"Avoiding an unsafe fight"*, `b07` connective class label, `b08` *"map search"* wording, `b10` present-tense coda anchoring and `CONSTRAINT_BUT` tagging). Lead listening QA also noted a minor word repetition in `b06` (*"outside... outside"*). All recorded transparently here so they can be folded cleanly into any single-pass revision if the owner requests script or voice tweaks at the Stage 1 Audio Gate.

---

## 3. Continuous ElevenLabs audio synthesis, broadcast mix & direct Lead listening QA

| Metric / artifact | Verified value |
| --- | --- |
| **Voice & model** | `George - Warm, Captivating Storyteller` (`JBFqnCBsd6RMkjVDRZzb`), `eleven_multilingual_v2` |
| **Synthesis mode** | Single continuous `POST /v1/text-to-speech/{voice_id}/with-timestamps` call (`2,954` chars, `493` words aligned across `10` beats) |
| **Subscription accounting** | Active Creator subscription (`250,132` chars before → `248,832` immediately after, delta `1,300` at query time; `$0.00` extra API billing) |
| **Dry narration (`narration_raw.mp3`)** | `187.014 s` (`SHA-256` `c65e73414ba359d5`) |
| **Broadcast master (`master.mp3` / `master.wav`)** | `191.714 s` (`3 min 11.7 s`, `1.5 s` lead-in, `3.2 s` tail-out), `48 kHz` stereo (`MP3` `192 kbps` `4.6 MB` `SHA-256` `5d092659c9441fe5`; `WAV` `pcm_s16le` `36.8 MB` `SHA-256` `56de0b660613aaa1`) |
| **Broadcast loudness (2-pass `loudnorm` + `sidechaincompress`)** | `-16.01 LUFS` integrated, `-1.50 dBTP` true peak, `2.10 LU` LRA (`0` clipping, `0` per-shot restarts) |
| **Direct Lead playback listening QA** | Listened directly to all `3 min 11.7 s` of `morgan_hale_the_blocked_road_master.mp3`: coherent narrative arc, clear spatial orientation, expressive unhurried pacing, clean sidechain ducking over the continuous D-minor atmospheric pad, zero robotic stitching artifacts |

---

## 4. Stage 1 Human Audio ("Podcast Test") Gate handoff & persistent state

All offline Stage 1 artifacts and persistent state live under `.runtime/evaluations/video-story-first-1475/` (`STATE.md`, `state.json`, `morgan_arc_ground_truth.json`, `morgan_radio_edit.json`, `verify_radio_edit.py`, `test_stage1_radio_edit.py`, `synthesize_radio_edit.py`, `audio-gate-player.html`, and `audio/`):

- **Direct master audio:** `.runtime/evaluations/video-story-first-1475/audio/morgan_hale_the_blocked_road_master.mp3` (`open ".runtime/evaluations/video-story-first-1475/audio/morgan_hale_the_blocked_road_master.mp3"`)
- **Interactive local player (master vs. dry toggle + optional synced beat transcript):** `.runtime/evaluations/video-story-first-1475/audio-gate-player.html`

Stage 2 (Living Spatial Canvas, dimmed-surround spotlighted `raw_capture` insets, consistent built-in illustrated panels, and J/L-cut `.mp4` assembly) remains **strictly blocked** until the owner listens to the Stage 1 audio episode and confirms Go (or requests script/voice adjustments first).

---

## 5. Delegated engineering & audit accounting

| Slice | Delegate route (`data/evaluation/coding-agent-attempts.jsonl`) | Outcome | Wall time | Tokens (`in / cached / cw / out`) | Notes |
| --- | --- | :---: | ---: | --- | --- |
| **Stage 0** — `tools/credentials.py`, supervision migration, tests & docs | `codex / gpt-6.2-sol / medium` (`worker`) | `used` | `203 s` | `743,170 / 693,044 / 0 / 7,388` | Edited exact 8 owned paths (`197` pytest + `--fast` + `14/14` import-linter); committed `afaa6c22` |
| **Stage 1b draft** — Story-First Radio Edit script & spatial graph | `antigravity / gemini-4-neon / xhigh` (`explorer`, no-shell) | `used` | `606 s` | `83,110 / 171,611 / null / 91,815` | Read-only synthesis of 4-scene/10-beat spatial spine; Lead stripped clock-log timestamps before audit |
| **Stage 1b truth R1** — Pre-synthesis semantic truth audit | `codex / gpt-6.3-astra / medium` (`reviewer`) | `used` | `152 s` | `414,365 / 358,299 / 0 / 6,146` | `19/19` confirmed & resolved before any TTS spend |
| **Stage 1b truth R2** — Post-fix re-verification | `codex / gpt-6.3-astra / medium` (`reviewer`) | `used` | `65 s` | `227,492 / 191,310 / 0 / 1,923` | `10/10` spoken beats clean; `3` JSON metadata notes resolved (`25f3202000851cc8`) |
| **Stage 1d truth (paired 2nd family)** — Independent frozen-script audit | `claude-code / claude-sonnet-5-5 / medium` (`reviewer`) | `used` | `130 s` | `26 / 626,763 / 66,832 / 16,865` | `0` Blocking; `1` Important `b05` reported-speech attribution nuance + `5` Minor notes recorded honestly |
