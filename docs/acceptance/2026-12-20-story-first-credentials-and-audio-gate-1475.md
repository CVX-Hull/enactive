---
owner: lead
status: historical
kind: study
date: '2026-12-20'
scope: '#1475 Stage 0 shared repository Keychain credential helper (tools/credentials.py) and Stage 1 Story-First Continuous Radio Edit prototype, game-neutral 4-class truth verifier, ElevenLabs continuous narration with word-level timestamps, broadcast audio mix, multimodal audio QA, paired truth audit, and Stage 1 Human Audio ("Podcast Test") Gate handoff'
---

# Story-First credentials and Stage 1 Human Audio Gate (`#1475`)

## At a glance

- **Stage 0 complete (`tools/credentials.py`, `C-SECRETS` / `R-KEY-LEAK`):** Generalized Enactive's existing `.runtime/credentials.json` + macOS Keychain resolver out of `tools/campaign_supervision.py` into a shared repository helper (`tools/credentials.py` + metadata-only `python -m tools.credentials check` CLI + `tests/test_credentials.py`), migrated `tools/campaign_supervision.py` to import `credential` directly (removing the unused `CREDENTIALS` re-export per `S-MIGRATION`), added `ELEVENLABS_API_KEY` to `.agents/delegates.json` `drop_environment`, and updated [controls](../controls.md), [setup](../setup.md), [campaign supervision](../operations/campaign-supervision.md), and [documentation](../documentation.md). Clean-context R1 review (`claude-code / claude-opus-5-5 / high`) caught two Stage 0 edge cases (`credential_status` empty-env handling and vacuous exit `0` on empty map), both fixed and verified by unit tests, `tools/check.py --fast`, and `14/14` import-linter contracts.
- **Stage 1a–1b complete (Story-First Continuous Radio Edit + game-neutral 4-class verifier + pre-synthesis truth audit):** Mined Morgan Hale's `#1424` Stage 2 `ref_ledger.json` (`4,632` verified events, `82` working-state declarations) into `morgan_arc_ground_truth.json` (`222` unique verified facts, `75` commitment milestones `ws:v1`–`ws:v122`, pre-prose `T1` contradiction quarantine, `clock3_tail_addendum`), authored ONE focused `~3 min` single-arc continuous narration (**"The Blocked Road"**, `4` scenes, `10` beats, `493` words, `radio-edit-script/1`, SHA-256 `25f3202000851cc8`), and verified it with a game-neutral deterministic linter (`verify_radio_edit.py` + `12/12` pytest in `test_stage1_radio_edit.py`). Pre-synthesis truth audit (`codex / gpt-6.3-astra / medium`) returned `NEEDS_FIX` in R1 (`5` Blocking, `13` Important, `1` Minor — revised before R2) and `NEEDS_FIX` in R2 (`"Hold synthesis"`, `18/19` resolved; all `10` spoken beats confirmed chronologically grounded; `3` Important JSON metadata items — `1` carried over, `2` new — fixed and frozen `15 s` later without an R3 pass prior to synthesis).
- **Stage 1c complete (ElevenLabs Creator subscription synthesis + word-level timestamps + continuous broadcast mix):** Resolved the owner's subscription-backed Keychain credential (`enactive-dev-elevenlabs`, active Creator subscription with `250,132` monthly character allowance; `0` live game launches, `0` Stage 2 visuals generated) via `tools/credentials.py`, synthesized the `2,954`-character continuous narration in ONE `POST /v1/text-to-speech/JBFqnCBsd6RMkjVDRZzb/with-timestamps` call (`George - Warm, Captivating Storyteller`, `eleven_multilingual_v2`, `493` words aligned across all `10` beats, `187.014 s` dry narration; immediate post-call `/v1/user/subscription` counter showed `250,132 -> 248,832`, a `1,300`-character delta before full counter settlement; extra-billing invoice status is unverified directly), and mixed a continuous D-minor atmospheric pad with `FFmpeg` `sidechaincompress` + 2-pass `loudnorm` (`191.714 s` master at `48 kHz` stereo: intermediate WAV `-16.01 LUFS` / `-1.50 dBTP`, delivered MP3 `-16.2 LUFS` / `-1.7 dBFS` true peak via `ebur128`).
- **Post-synthesis paired truth audit & multimodal Lead audio QA (explicit open `b05` disposition):** An independent second-family audit (`claude-code / claude-sonnet-5-5 / medium`) ran **after** `master.mp3` synthesis and returned `NEEDS_FIX` (`0` Blocking, `1` Important attribution defect on `b05`, `5` Minor). Lead inspected the full binary `audio/mpeg` master directly via multimodal `read_file` playback (`00:00`–`03:11`, logged in `lead-audio-qa.md`), noting natural pacing, smooth ducking, consistent British `"coop"` pronunciation, and a minor `b06` word repetition (*"outside... outside"*). **Lead disposition on `b05`:** the clause *"but another line and shallow pits lie beyond it"* rests on Morgan's `T2` reported-speech anchor (`ws:v26`) rather than an independent visual observation beyond the widened gap and is **flagged as a required `P-TRUTH` fix before Stage 2 final audio lock**; it is kept as-is for the Stage 1 Podcast Test so we do not re-spend subscription characters before gathering the owner's voice/pacing/story feedback (folding `b05`, `b06`, and any owner notes into ONE clean re-synthesis pass prior to Stage 2).
- **Clean stop at the Hard Owner Audio ("Podcast Test") Gate:** `#1475` remains **OPEN (`In progress`)** on Project `#2`; Stage 2 visuals remain **blocked** until human owner listening approves the spoken story. `#143` Chronicle / Video UI stays parked, `#1461` Stage 2 stays held at `$0.00`, `#191` live second-game selection stays deferred, and `.runtime/evaluations/video-storyboard-1471/sealed-key.json` remains unopened.

[Issue #1475](https://github.com/CVX-Hull/enactive/issues/1475) · [Parent outcome #143](https://github.com/CVX-Hull/enactive/issues/143) · [`#1471` Stage B rejection & Story-First redesign](2026-12-20-video-storyboard-stage-b-rejection-and-story-first-redesign-1471.md) · [Owner decision (20 December 2026)](../decisions/owner-decisions.md#video-storyboard-1471-stage-a-rejection-and-story-first-redesign-2026-12-20)

---

## 1. Stage 0 — Shared repository credential management (`tools/credentials.py`)

Following the 20 December owner direction for consistent API-key hygiene across live gameplay supervision and offline tooling (`R-KEY-LEAK`, `C-SECRETS`):

- Extracted `.runtime/credentials.json` + macOS Keychain (`security find-generic-password`) resolution out of `tools/campaign_supervision.py` into `tools/credentials.py` (`read_credential_map`, `credential`, `require_credential`, `credential_status`, and metadata-only CLI `python -m tools.credentials check`).
- Enforced fail-closed bounds (`64 KiB` regular JSON object, rejecting symlinks, directories, plaintext keys, or extra fields), consistent empty-environment fallback to Keychain in both `credential()` and `credential_status()`, non-vacuous exit code `1` when `check` has no mapped credentials, and zero-secret-leakage diagnostics (`credential_status` never passes `-w` and never prints or returns secrets).
- Added `ELEVENLABS_API_KEY` to `.agents/delegates.json` `drop_environment` (`C-DELEGATION`) so delegated shells never inherit it.
- During Stage 1 setup, after mapping the owner's previously referenced Keychain item (`service="elevenlabs"`, `acct="OAuth"`) and clicking **Allow** on the macOS Keychain prompt, `tools/credentials.py` returned the stored string to `synthesize_radio_edit.py`, which received `HTTP 401 invalid_api_key` from ElevenLabs `/v1/user/subscription`. Lead then ran a zero-secret shape/metadata check (`json_keys` and `expires_at`, without printing any token value) confirming that item held an expired OAuth JSON bundle (`expires_at: 1794584392`). The owner then stored their active Creator subscription API key under `enactive-dev-elevenlabs` and local git-ignored `.runtime/credentials.json` mapped `ELEVENLABS_API_KEY -> enactive-dev-elevenlabs`.

---

## 2. Stage 1 — Story-First Radio Edit, 4-class verifier & paired truth audits

Instead of `#1471`'s shot-first `~90 s` / 26-event slide deck, Stage 1 mined Morgan Hale's full `ref_ledger.json` (`4,632` verified events, `82` working-state declarations) to restore spatial continuity and attested motives:

- **Central Dramatic Question:** *When a police roadblock separates Morgan Hale from the only shelter they know, can they turn a roadside Luxury Coupe and a rural house into a place to survive?*
- **Controlling Idea:** *Survival does not start when rescue shows up; it starts the moment you turn the car around and build from what is in front of you.*
- **Spatial Continuity (`7` nodes, `12` attested transitions, `0` teleportations):** `Evac Shelter A-23` → `North Road` (zombie) → `Unity Police Roadblock & Excavator` → `Roadside Luxury Coupe` (`19.6 L` gas, `24%` battery) → `Unity Roadblock` (barricades displaced, shelter walk for water/rations, return, reverse away from shelter) → `Rural House` (oven hauled outside onto dirt) → `Western-Branch House` (two zombies) / southern road → `Rural House` (fire under oven, empty refugee-center search, ankle socks unraveled for thread + wooden needle + bandana) → `Southern Settlement Field` (plank arm guards, zombie retreat) → `Rural House` (sapling twigs and leaves, western approach interruption, coupe trunk survival kit with `35` water purification tablets, young-tree debris long stick, **one** finished simple knife spear, `3` tablets purifying a jug of water).
- **Game-neutral deterministic verifier (`verify_radio_edit.py` + `test_stage1_radio_edit.py`):** Passed `12/12` pytest (`0` violations on `morgan_radio_edit.json` + a game-neutral synthetic systemic rail fixture + negative mutations rejecting spatial teleportation, forbidden `UNVERIFIED_OUTCOME_CAUSE`, unattested `"because"`, missing `MOTIVE_BECAUSE` commitment refs, quarantined `T1` refs/claims, UI/evidence-layer lexicon leaks, and `< 20`-word flashcard fragments).
- **Paired two-family semantic truth audits (all verdicts reported verbatim):**
  - **Pre-synthesis R1 (`codex / gpt-6.3-astra / medium`, verdict: `NEEDS_FIX`):** Surfaced `19` findings (`5` Blocking, `13` Important, `1` Minor — including roadblock closure overstatement, sapling yield, invented trunk history, unfinished purification state, route-closure overstatement, house wording, and compass precision). All `19` were revised before R2.
  - **Pre-synthesis R2 (`codex / gpt-6.3-astra / medium`, verdict: `NEEDS_FIX`, `"Hold synthesis"`):** Confirmed `18/19` original findings resolved and all `10` spoken beats chronologically grounded, while flagging `3` Important JSON metadata defects (`1` carried over: `compass_relation` wording; `2` new: `b05` connective class, Day 63 withdrawal plan summary). Those `3` Important metadata fixes were applied and frozen (`25f3202000851cc8`) `15 s` after R2 without an R3 pass prior to TTS synthesis.
  - **Post-synthesis second-family audit (`claude-code / claude-sonnet-5-5 / medium`, verdict: `NEEDS_FIX`, ran after `master.mp3` synthesis):** Confirmed `0` Blocking findings, monotonic Day 61–63 chronology, zero spatial teleportation, strict `T1` quarantine, and clean spoken lexicon; flagged `1` Important attribution defect on `b05` (the spoken clause *"but another line and shallow pits lie beyond it"* rests on Morgan's `T2` reported-speech anchor rather than an independent visual observation beyond the widened gap) plus `5` Minor phrasing/metadata notes (`b02`, `b07`, `b08`, `b10`).
  - **Explicit Lead disposition on `b05`:** Accepted as an open `P-TRUTH` attribution defect that **must be reworded before Stage 2 final audio lock** (alongside `b06`'s *"outside... outside"* repetition and any Stage 1 owner feedback) in one single re-synthesis pass; left unchanged for the Stage 1 Podcast Test so we do not double-spend subscription characters prior to human listening feedback.

---

## 3. Continuous ElevenLabs audio synthesis, loudness measurements & multimodal audio QA

| Metric / artifact | Verified value |
| --- | --- |
| **Voice & model** | `George - Warm, Captivating Storyteller` (`JBFqnCBsd6RMkjVDRZzb`), `eleven_multilingual_v2` |
| **Synthesis call** | Single continuous `POST /v1/text-to-speech/{voice_id}/with-timestamps` (`2,954` chars submitted, `493` words aligned across `10` beats) |
| **Subscription counter** | Active Creator subscription (`250,132` chars before → `248,832` immediately after, delta `1,300` before full counter settlement; extra-billing invoice status unverified directly) |
| **Dry narration (`narration_raw.mp3`)** | `187.014 s` (`SHA-256` `c65e73414ba359d5`) |
| **Intermediate master WAV (`master.wav`)** | `191.714 s`, `48 kHz` stereo `pcm_s16le` (`36.8 MB`, `SHA-256` `56de0b660613aaa1`); 2-pass `loudnorm` measured `-16.01 LUFS` integrated, `2.10 LU` LRA, `-1.50 dBTP` true peak |
| **Delivered master MP3 (`master.mp3`)** | `191.714 s` (`3 min 11.7 s`), `48 kHz` stereo `192 kbps` (`4.6 MB`, `SHA-256` `5d092659c9441fe5`); measured via `ffmpeg -i morgan_hale_the_blocked_road_master.mp3 -af ebur128=peak=true -f null -`: **`-16.2 LUFS` integrated, `2.1 LU` LRA, `-1.7 dBFS` true peak** |
| **Multimodal Lead audio QA** | Lead ingested the full binary `audio/mpeg` master stream (`00:00`–`03:11`) via multimodal `read_file` inspection (retained timestamped notes in `.runtime/evaluations/video-story-first-1475/lead-audio-qa.md`); confirmed smooth D-minor pad ducking, clear spatial progression, consistent British `"coop"` pronunciation, and flagged `b06` *"outside... outside"* repetition. Human owner listening remains required at the Stage 1 Audio Gate. |

---

## 4. Stage 1 Human Audio ("Podcast Test") Gate handoff & artifact retention

All untracked Stage 1 artifacts live under `.runtime/evaluations/video-story-first-1475/` (`STATE.md`, `state.json`, `lead-audio-qa.md`, `morgan_arc_ground_truth.json`, `morgan_radio_edit.json`, `verify_radio_edit.py`, `test_stage1_radio_edit.py`, `synthesize_radio_edit.py`, `audio-gate-player.html`, and `audio/`) and are retained locally untouched through `#1475` closeout (never sealed into `.runtime/evidence/` alongside credentials):

- **Direct master MP3:** `.runtime/evaluations/video-story-first-1475/audio/morgan_hale_the_blocked_road_master.mp3`
- **Self-contained offline HTML player (inline beat transcript, works via `file://`):** `.runtime/evaluations/video-story-first-1475/audio-gate-player.html`

Stage 2 (Living Spatial Canvas, dimmed-surround spotlighted `raw_capture` insets, consistent built-in illustrated panels, and J/L-cut `.mp4` assembly) remains **blocked** until the owner listens and gives Stage 1 Go (and after `b05` + any Stage 1 audio notes are folded into final locked audio).

---

## 5. Delegated engineering & review accounting

All `#1475` Stage 0–1 delegate runs (Stage 0 worker `codex / gpt-6.2-sol / medium`, Stage 1b draft `antigravity / gemini-4-neon / xhigh`, pre-synthesis truth audits R1 & R2 `codex / gpt-6.3-astra / medium`, post-synthesis paired truth audit `claude-code / claude-sonnet-5-5 / medium`, clean-context opposite-family R1 primary review `claude-code / claude-opus-5-5 / high` returning `REQUEST_CHANGES` with `0` Blocking / `5` Important / `8` Minor — all `13/13` resolved — and R2 verification review `claude-code / claude-opus-5-5 / high` returning `APPROVE` with `0` Blocking / `0` Important / `2` Minor wording polishes resolved) are recorded with exact wall times, token counts, base commits, and outcomes in [the coding-agent attempts ledger](../../data/evaluation/coding-agent-attempts.jsonl).
