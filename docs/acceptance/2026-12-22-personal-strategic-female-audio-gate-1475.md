---
owner: lead
status: historical
kind: study
date: '2026-12-22'
scope: '#1475 Stage 1 v3 personal, high-level strategic, female-voice Audio Gate upgrade: native audition of 7 ElevenLabs female voices (Bella selected), #1424 campaign/memory/Curator telemetry ground truth (morgan_v3_ground_truth.json), 4-chapter strategic rewrite, pre-synthesis paired two-family truth audits, continuous Bella v3 broadcast master with silence drops and archival-quote EQ, direct multimodal listening QA, and Stage 1 v3 Human Audio ("Podcast Test") Gate handoff'
---

# Personal, strategic female-voice Radio Edit and Stage 1 v3 Audio Gate (`#1475`)

## At a glance

- **Owner Stage 1 v2 feedback:** After listening to Stage 1 v2 (`PR #1478`, `738ed2c3`), the owner gave two clear directions: (1) make the storytelling feel more personal (closer to the Bilibili AI videos, dropping clinical `"the AI ... it ..."` distance) and switch to a strong **female voice**; (2) elevate beyond a chronological log of low-level events to **orient the viewer at a high level** — explaining the AI's overarching objectives, how the two-mind Player + Curator memory system behaves, and the game-level strategic arcs.
- **Native female voice audition (`0` TTS chars spent):** Downloaded the free premade voice previews for all seven female voices on the owner's ElevenLabs account (`Sarah`, `Laura`, `Alice`, `Matilda`, `Jessica`, `Bella`, `Lily`) and listened to all seven directly via multimodal `read_file`. Selected **`Bella - Professional, Bright, Warm`** (`hpp4J3VqNfWAUOO0d1Us`, Standard American) for warm, expressive, unhurried long-form podcast narration, noting **`Jessica - Playful, Bright, Warm`** (`cgSgspJ2msm6clMCkdW9`) as a livelier backup.
- **Expanded v3 ground truth (`build_v3_ground_truth.py` → `morgan_v3_ground_truth.json`, `SHA-256` `421d34d0a4b77db7`):** Extended `morgan_v2_ground_truth.json` to `231` verified facts, `84` commitments, and `15` system receipts by adding five campaign-level telemetry receipts (`sys:1424-ref-scale`, `sys:1424-ref-memory-architecture`, `sys:1424-ref-curator-stats`, `sys:1424-ref-p3-parked-lag`, `sys:1424-ref-strategic-reviews`) sourced verbatim from [the `#1424` Stage 2 measurement study](2026-12-17-multi-start-authentic-campaign-stage2-1424.md) and the sealed `#1424` adjudication report.
- **Four-chapter strategic rewrite & pre-synthesis paired truth audits:** Drafted via `claude-code / claude-opus-5-5 / high` (`589 s`, `0` deterministic verifier violations on first pass; honest self-report of one stray `/tmp/dummy_never_used` file subsequently deleted, `0` repo edits). Audited pre-synthesis by BOTH `codex / gpt-6.3-astra / medium` (`91 s`, `NEEDS_FIX`: `0` Blocking, `3` Important, `2` Minor) and `claude-code / claude-sonnet-5-5 / medium` (`129 s`, `NEEDS_FIX`: `0` Blocking, `5` Important, `8` Minor). Both judges confirmed all high-level campaign/Curator counts (`2,028` decisions, `57` in-game hours, `43` context resets, `32` articles, `69` updates, `111` queries, `0` deaths, `16` reminders), all `4/4` verbatim quotes, and `T1` `G1–G4` compliance. All confirmed Important findings (`3/3` Astra + `5/5` Sonnet) and spoken-text Minor polishes were resolved and verified (`15/15` pytest, `0` violations) **before** calling ElevenLabs, freezing `morgan_radio_edit_v3.json` (`SHA-256` `c60ae7cfba2ac02d`, `4` chapters, `9` beats, `680` verifier-counted words; no post-edit R2 truth-judge pass was re-run).
- **Stage 1 v3 continuous `Bella` master & clean stop at the Hard Owner Audio Gate:** Synthesized in one continuous `POST /v1/text-to-speech/hpp4J3VqNfWAUOO0d1Us/with-timestamps` call (`4,282` chars, `678` words aligned across `9` beats), mixed into `audio_v3/morgan_hale_the_blocked_road_v3_master.mp3` (`286.962 s` / `4 min 47.0 s`, `-16.3 LUFS` / `3.7 LU` LRA / `-1.7 dBFS` via `ebur128`, `SHA-256` `fb5bd9f991617883`) with four timestamp-locked hard silence drops and four archival-quote EQ windows, inspected end-to-end (`00:00`–`04:47`) via multimodal `read_file` playback (`lead-audio-qa-v3.md`), and packaged into a self-contained offline 3-way A/B player (`audio-gate-player-v3.html`). **`#1475` remains OPEN (`In progress`) and Stage 2 visuals remain BLOCKED until human owner listening approves Stage 1 v3.**

[Issue #1475](https://github.com/CVX-Hull/enactive/issues/1475) · [Parent outcome #143](https://github.com/CVX-Hull/enactive/issues/143) · [Stage 1 v2 Dual-Layer study](2026-12-22-dual-layer-ai-behavior-audio-gate-1475.md) · [`#1424` Stage 2 measurement](2026-12-17-multi-start-authentic-campaign-stage2-1424.md)

---

## 1. High-level 4-chapter strategic structure (eliminating chronological log feel)

Instead of narrating micro-actions sequentially, `morgan_radio_edit_v3.json` (`680` verifier-counted words, `9` beats) organizes every low-level vignette inside a high-level orientation or strategic theme while referring naturally to **Morgan** (no gendered pronouns, matching the unattested record):

1. **Orientation — Meet Morgan & The Two-Mind System (`b01`–`b02`):** Introduces Morgan Hale in Evac Shelter A-23 and immediately explains the split AI architecture (`2,028` decisions across `57` in-game hours and `43` context resets carrying starting rules like avoiding unnecessary fights, paired with a background Curator publishing `32` field-guide articles across `69` updates that Morgan queries `111` times — with `0` deaths), plus first-morning survival priorities and the parked Refugee Center lead.
2. **Strategic Personality — Careful to a Fault (`b03`–`b04`):** Frames Morgan's risk-averse temperament via the diesel excavator (`"without committing to a dangerous approach"` -> starts engine, shuts it off without moving) and the Luxury Coupe strategic pivot (`19.6 L` gas, `24%` battery, parking short of barricades, widening a gap, reported-speech note on pits beyond, leaving the coupe parked to protect it, shelter resupply, `4 mph` steering turn, rural-house base).
3. **Ingenuity, Memory & Driveway Surprise (`b05`–`b07`):** Contrasts literal problem-solving (hauling a `169.75 lb` kitchen oven outdoors for a `"contained, ventilated cooking fire"` -> `"There's nothing to light there."` -> dirt fire + three eggs), zombie retreats, ankle-sock `35`-thread bandana craft + Curator `v48` field-guide entry, and the Day 3 coupe-cargo surprise (`93` L cargo listed, empty first trunk, loaded second compartment with `35` water purification tablets).
4. **Defense Shift & Two Real Memory Seams (`b08`–`b09`):** Covers Day 3's strategic pivot to defense (plank arm guards with hampered melee, southern scout and retreat, reach-weapon goal), **Memory Seam #1** (the Refugee Center parked at `v67`, rechecked at `v74`/`v75`, re-parked, and left parked across `16` straight context-reset reminders despite a satisfied abandon condition), and **Memory Seam #2** (two-tree long-stick swap, single simple knife spear, three tablets purifying water, and the `G1–G4` guarded `T1` post-cut self-report vs. single-craft execution ledger).

---

## 2. Pre-synthesis paired truth audits & resolution

Verdicts are reported verbatim; both judges ran **before** ElevenLabs synthesis:

- **`codex / gpt-6.3-astra / medium` (`91 s`, verdict: `NEEDS_FIX` — `"Hold ElevenLabs synthesis"`):** `0` Blocking, `3` Important (`b04` coupe parking placed before barricade widening + `4 mph` visual note scoped to initial steering; `b07` two-day fire losses scoped to `"water and cook eggs"`; `b08` `"returned no results"` + `v67`/`v74`/`v75` re-parking order), `2` Minor (`"context resets"` precision over `"memory resets"`; `"starts purifying"` clarity on `b09`). Confirmed all eight campaign/Curator counts exact, `4/4` verbatim quotes, `186/186` receipt refs, and `T1` `G1–G4` (`4/4 PASS`).
- **`claude-code / claude-sonnet-5-5 / medium` (`129 s`, verdict: `NEEDS_FIX`):** `0` Blocking, `5` Important (`b08` `"returned no results"`; `b08` `v67`/`v75` park/re-park sequence + drop `"untouched"`; `b07` `"ninety-three liters of cargo"` clarity; `b07` drop unsupported `"finally"`/`"blind spot"` inference; `b01` `"carrying its starting rules"` instead of `"every move live"` / `"always keeping"`), `8` Minor (`b02` `"priorities"` + narrator checklist label; `b04` parking order & `"boils water and collects rations"`; `b05` egg-to-oven transition & `"a nearly hundred-and-seventy-pound oven"`; `b06` steady caution transition & drop `"quietly"`; `b08` `"Earlier on day three"` chronology & status phrasing; `b09` `"states"` instead of `"insists"`). Confirmed all campaign counts, `4/4` verbatim quotes, and `G1–G4` sound.
- **Pre-synthesis resolution:** All `3/3` Astra Important, `2/2` Astra Minor, `5/5` Sonnet Important, and all spoken-text Sonnet Minor findings were resolved in `morgan_radio_edit_v3.json` (`c60ae7cfba2ac02d`, `680` verifier-counted words, `0` violations, `15/15` pytest in `0.04 s`) before calling ElevenLabs. No post-edit R2 truth-judge pass was re-run.

---

## 3. Continuous `Bella` v3 audio telemetry & multimodal QA

| Metric / artifact | Verified value |
| --- | --- |
| **Voice & model** | `Bella - Professional, Bright, Warm` (`hpp4J3VqNfWAUOO0d1Us`, female, Standard American), `eleven_multilingual_v2` |
| **Synthesis call** | Single continuous `POST /v1/text-to-speech/hpp4J3VqNfWAUOO0d1Us/with-timestamps` (`4,282` chars submitted, `678` words aligned across `9` beats) |
| **Subscription counter** | Active Creator subscription via macOS Keychain `enactive-dev-elevenlabs` (`/v1/user/subscription` reported `2,780 / 250,132` (`247,352` remaining) immediately before and after call — counter unsettled at query time; extra-billing invoice status unverified directly) |
| **Dynamic mix cues** | `4` timestamp-driven hard silence drops (`-36 dB` bed hush: `78.1–80.0 s`, `148.8–150.8 s`, `201.4–204.5 s`, `260.5–263.5 s`) + `4` archival-quote EQ windows (`220–4200 Hz`, `+1.8 dB` @ `1.8 kHz`: `73.2–75.3 s`, `136.5–138.8 s`, `149.1–150.5 s`, `260.9–264.7 s`) |
| **Dry narration (`narration_raw.mp3`)** | `282.262 s` (`SHA-256` `7131b0be1e6be7b7`) |
| **Intermediate master WAV (`master.wav`)** | `286.962 s`, `48 kHz` stereo `pcm_s16le` (`SHA-256` `7beebb1903b02804`); 2-pass `loudnorm` measured `-16.02 LUFS` integrated, `3.60 LU` LRA, `-1.50 dBTP` true peak |
| **Delivered master MP3 (`master.mp3`)** | `286.962 s` (`4 min 47.0 s`), `48 kHz` stereo `192 kbps` (`SHA-256` `fb5bd9f991617883`); `ffmpeg -af ebur128=peak=true`: **`-16.3 LUFS` integrated, `3.7 LU` LRA, `-1.7 dBFS` true peak** |
| **Multimodal Lead audio QA** | Direct multimodal `read_file` playback of full `00:00`–`04:47` `master.mp3` logged in `.runtime/evaluations/video-story-first-1475/lead-audio-qa-v3.md`; verified warm conversational pacing, clear high-level orientation, crisp silence drops and archival-quote EQ shifts, consistent American `"coop"` pronunciation, and clean fade-out with zero clipping. Human owner listening remains required at the Stage 1 v3 Audio Gate. |

---

## 4. Stage 1 v3 Audio Gate handoff & delegated accounting

All untracked Stage 1 v1/v2/v3 artifacts live under `.runtime/evaluations/video-story-first-1475/` with `do_not_resynthesize_without_owner_feedback: true`:

- **Direct `Bella` v3 master MP3:** `.runtime/evaluations/video-story-first-1475/audio_v3/morgan_hale_the_blocked_road_v3_master.mp3`
- **Offline 3-way A/B player (`v3 Bella` vs `v3 Dry` vs `v2 George` vs `v1 George`, works via `file://`):** `.runtime/evaluations/video-story-first-1475/audio-gate-player-v3.html`

Stage 2 visuals remain **blocked** until human owner listening approves Stage 1 v3 (`#143` Chronicle/Video UI parked, `#1461` Stage 2 held at `$0.00`, `#191` live second-game selection deferred, `.runtime/evaluations/video-storyboard-1471/sealed-key.json` unopened).

All three `#1475` Stage 1 v3 authoring and pre-synthesis audit attempts (`claude-code / claude-opus-5-5 / high` 4-chapter strategic rewrite, `codex / gpt-6.3-astra / medium` and `claude-code / claude-sonnet-5-5 / medium` pre-synthesis paired truth audits) are recorded in [the coding-agent attempts ledger](../../data/evaluation/coding-agent-attempts.jsonl).
