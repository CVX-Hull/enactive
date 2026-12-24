---
owner: lead
status: historical
kind: study
date: '2026-12-22'
scope: '#1475 Stage 1 v5 Multi-Format & Unhurried Series Episode 1 Audio Gate upgrade: lifting the single-length constraint via game-neutral FORMAT_PROFILES in verify_radio_edit.py (7 video forms), expanding Morgan Hale into an unhurried Series Episode 1 (b01 premise + b02 Day One morning), resolving pre-synthesis paired two-family truth audits, synthesizing the 4m 45s Bella v5 master, direct multimodal listening QA, and Stage 1 v5 Human Audio ("Podcast Test") Gate handoff'
---

# Multi-format video profiles and unhurried Series Episode 1 Audio Gate (`#1475` Stage 1 v5)

## At a glance

- **Owner Stage 1 v4 feedback (logged in [the 22 December multi-format & unhurried-opening decision](../decisions/owner-decisions-archive.md#video-story-first-1475-multi-format-and-unhurried-opening-2026-12-22)):** After listening to Stage 1 v4 (`PR #1480`, `54f6a278`, `3 min 45.1 s`), the owner gave two clear directions: (1) **the premise and start felt rushed** (v4 crammed the survival-show premise, two-mind setup, flashlight, shelter board, rations, `89%` water fire, club, north-road zombie, and western-road pivot into one `28`-second beat); and (2) **videos do not need to be forced into one short duration** — the pipeline should support multiple video forms (short highlights, standalone episodes, multi-episode playthrough series, long in-depth cuts, focused case studies, multi-start comparisons, and edited montages) across CDDA and future `#191` games.
- **Game-neutral multi-format verifier (`verify_radio_edit.py`, `18/18` pytest):** Upgraded `.runtime/evaluations/video-story-first-1475/verify_radio_edit.py` (`SHA-256` `4c87b0c48a58c7b8`) with seven explicit, game-neutral `FORMAT_PROFILES` while preserving backward-compatible defaults for v1–v4 scripts and identical `P-TRUTH`, spatial-continuity, and `G1–G4` guarded-contradiction checks (`test_stage1_radio_edit.py`, `SHA-256` `5e6486e743de2f14`, `18 passed in 0.05s`).
- **Unhurried `series_episode` rewrite & pre-synthesis paired truth audits:** Drafted `morgan_radio_edit_v5.json` (`format_profile: "series_episode"`, Episode One of *"Morgan Hale: An AI Survival Run"*, `series_meta` carrying five receipt-bound open threads) via `claude-code / claude-opus-5-5 / high` (`431 s`, `716` words within the `640–720` brief target and `[600, 760]` original draft verifier bounds, `0` verifier violations, `0` repo edits). Audited pre-synthesis by BOTH `codex / gpt-6.3-astra / medium` (`107 s`, verdict: **`NEEDS_FIX`** — `0` Blocking, `5` Important, `5` Minor) and `claude-code / claude-sonnet-5-5 / medium` (`180 s`, verdict: **`NEEDS_FIX (minor)`** — `0` Blocking, `1` Important, `9` Minor). Every confirmed finding from both judges was resolved **before** calling ElevenLabs, freezing `morgan_radio_edit_v5.json` (`SHA-256` `c81dec805cd403c0`, `4` scenes, `9` beats, `730` verifier-counted words, `target_word_count: [600, 780]`, `target_duration_s: [240, 340]`, `0` violations, `18/18` pytest; no post-edit R2 truth-judge pass was re-run).
- **Stage 1 v5 continuous `Bella` master & clean stop at the Hard Owner Audio Gate:** Synthesized in one continuous `POST /v1/text-to-speech/hpp4J3VqNfWAUOO0d1Us/with-timestamps` call (`Bella - Professional, Bright, Warm`, `eleven_multilingual_v2`, `4,277` chars submitted, `730` words aligned across `9` beats), mixed into `audio_v5/morgan_hale_the_blocked_road_v5_master.mp3` (`285.151 s` / `4 min 45.2 s`, squarely inside `[240, 340]`; `-16.3 LUFS` / `3.9 LU` LRA / `-1.6 dBFS` via `ebur128`, `SHA-256` `929eec52e1e3ce9f`) with four timestamp-locked hard silence drops and four archival-quote EQ windows, listened to end-to-end (`00:00`–`04:45`) via direct multimodal `read_file` playback (`lead-audio-qa-v5.md`), and paired with an offline five-edition (`v1`–`v5`) / six-track comparison player (`audio-gate-player-v5.html`, requiring the adjacent local audio directories). **`#1475` remains OPEN (`In progress`) and Stage 2 visuals remain BLOCKED until human owner listening approves Stage 1 v5.**

[Issue #1475](https://github.com/CVX-Hull/enactive/issues/1475) · [Parent outcome #143](https://github.com/CVX-Hull/enactive/issues/143) · [Owner decision (22 December 2026 — multi-format & unhurried opening)](../decisions/owner-decisions-archive.md#video-story-first-1475-multi-format-and-unhurried-opening-2026-12-22) · [Stage 1 v4 study](2026-12-22-survival-show-female-audio-gate-1475.md)

---

## 1. Game-neutral multi-format taxonomy (`FORMAT_PROFILES`)

`verify_radio_edit.py` (`4c87b0c48a58c7b8`) enforces explicit per-profile structural bounds (rejecting unknown non-null `format_profile` values with `FORMAT_PROFILE`, while treating omitted or `null` values as backward-compatible v1–v4 defaults) while keeping `P-TRUTH`, spatial-transition continuity, four-class connectives, UI-lexicon filtering, and `G1–G4` guarded-contradiction rules identical across every video form and game family (`#191`):

| `format_profile` | Scenes | Beats | Default word bounds | Intended use across CDDA and future `#191` games |
| --- | --- | --- | --- | --- |
| `short_highlight` | `1–3` | `2–6` | `100–340` | Tight single-moment clip or highlight reel (~`40–130 s`) |
| `standalone_episode` | `3–6` | `6–16` | `350–1,400` | Self-contained single-arc episode (~`2.5–9 min`) |
| `series_episode` | `3–8` | `6–22` | `450–2,400` | One chapter of a multi-episode playthrough series carrying receipt-bound `open_threads_carried_forward` (~`3–16 min`) — **prototyped here in v5** |
| `long_in_depth` | `4–14` | `10–48` | `1,200–7,500` | Deep multi-day documentary or extended session analysis (~`8–50 min`) |
| `case_study` | `2–8` | `4–20` | `450–2,200` | Focused examination of one mechanic, failure mode, or AI behavior arc (~`3–15 min`) |
| `multi_start_comparison` | `3–10` | `6–30` | `600–3,600` | Cross-start or cross-seed comparative episode (~`4–24 min`) |
| `edited_montage` | `2–8` | `4–24` | `250–1,500` | Selective highlight montage for action, logistics, or fast-paced runs (~`1.5–10 min`) |

---

## 2. Unhurried `series_episode` structure (`morgan_radio_edit_v5.json`)

- **Opening de-compression (`b01` + `b02`, `69.2 s` combined vs. `28 s` in v4):**
  - `b01_show_premise` (`00:01.5`–`00:33.1`, `31.6 s`, `87` words): Warm survival-show welcome, live player mind + quiet background field guide setup, Episode One framing, and Morgan's real starting kit in very dark Evac Shelter A-23 (`pocket knife`, `phone`, `matchbook`, `sealed bottle of frozen water`) — zero action checklist yet.
  - `b02_day1_shelter_basics` (`00:33.5`–`01:11.1`, `37.6 s`, `99` words): Unhurried Day One morning — flashlight revealing Bethann Burnette, shelter board refugee center filed away for later, three cold protein rations, outdoor pavement water fire quitting at `89%` and relit, wooden club, north-road zombie, and pullback to consider the western road.
- **Chronological survival arc + quiet Series Episode 1 close (`b03`–`b09`):** Preserves v4's strict Day 1 -> Day 2 -> Day 3 chronology, zero unmotivated stat dumps, zero closing moral, two small AI quirks (`p3` refugee center through `16` reminders + `G1–G4`-guarded `T1` double-spear contradiction), and five receipt-bound `series_meta.open_threads_carried_forward` (refugee center, purifying gallon jug, parked coupe & noted barricades/pits beyond Unity roadblock, southern settlement withdrawal, and Bethann Burnette's unnarrated software-retrieval request).

---

## 3. Pre-synthesis paired truth audits & resolution

Verdicts are reported verbatim; both judges ran **before** ElevenLabs synthesis:

- **`codex / gpt-6.3-astra / medium` (`107 s`, verdict: `NEEDS_FIX — Hold ElevenLabs synthesis`):** `0` Blocking, `5` Important (`I1` opening bottle size / `"no real weapon"` / `"no idea what's outside"`; `I2` uncertified `"no human coaching"` / `"makes every call"` autonomy phrasing; `I3` `"First stop"` vs. Bethann's opening request and unattested `"into a pocket"`; `I4` `"Along that western road"` inference vs. `"on a road southwest of Unity"`; `I5` `series_meta` missing `ws:v26` on Thread 3 and persistent zombie-guard claim on Thread 4), `5` Minor (`relight, batch completes at 8:32 AM`; `"egg breakfast"` -> `"a batch of boiled eggs"`; curly apostrophe in visual note; unlocated question-mark card over map for refugee center; supplementing `ws:v122` on Thread 5). Confirmed `4/4` verbatim quotes, `4/4` silence drops, exact `full_continuous_narration` parity, and `T1` closing chronology (`1:44:28 PM`–`5:25:02 PM`). **All `10/10` findings were confirmed and resolved prior to synthesis.**
- **`claude-code / claude-sonnet-5-5 / medium` (`180 s`, verdict: `NEEDS_FIX (minor)`):** `0` Blocking, `1` Important (`I1` `"egg breakfast"` contradicted by later `ws:v79` breakfast goal; its companion `"Also unverified"` query on `"Once the eggs finish"` was checked directly against `morgan_v3_ground_truth.json`, where `fact:three-bird-eggs-boiled-after-fire-interruptions` explicitly confirms `completed as boiled egg (hot) x 3` before `4:53:59 AM` and the `4:54:57 AM` oven inspection, matching Astra's confirmation), `9` Minor (`b02` `"files it away for later"`, `"With the water eighty-nine percent done"`, dropping `"into a pocket"`; `b03` `"western road"`; `b04` avoiding repeated `"Morgan"` + `"ends up at a rural house"`; `b06` `"boils three more eggs anyway"`; `b09` `"Morgan's own rule said to give it up"`; Thread 4 wording; and raising `target_duration_s` ceiling above `315 s` for Bella). Confirmed `G1–G4` (`4/4 PASS`), zero moralizing, and that **the opening now breathes**. **All `10/10` actionable findings (`1` Important + `9` Minor) were resolved prior to synthesis** (the `"Once the eggs finish"` sub-query was verified true from ground truth and retained).
- **Pre-synthesis ceiling adjustment & disclosure:** Applying the truth and spoken-register refinements expanded the frozen narration from `716` to `730` verifier-counted words, so Lead raised `target_word_count` from `[600, 760]` to `[600, 780]` and `target_duration_s` from `[240, 315]` to `[240, 340]` (per Sonnet Minor #9) before freezing `morgan_radio_edit_v5.json` (`c81dec805cd403c0`, `0` violations, `18/18` pytest in `0.05 s`). No post-edit R2 truth-judge pass was re-run.

---

## 4. Continuous `Bella` v5 audio telemetry & multimodal QA

| Metric / artifact | Verified value |
| --- | --- |
| **Voice & model** | `Bella - Professional, Bright, Warm` (`hpp4J3VqNfWAUOO0d1Us`, female, Standard American), `eleven_multilingual_v2` |
| **Synthesis call** | Single continuous `POST /v1/text-to-speech/hpp4J3VqNfWAUOO0d1Us/with-timestamps` (`4,277` chars submitted, `730` words aligned across `9` beats) |
| **Subscription counter** | Active Creator subscription via macOS Keychain `enactive-dev-elevenlabs` (`/v1/user/subscription` reported `6,168 -> 8,050` of `250,132` (`243,964 -> 242,082` remaining, delta `1,882` prior to full settlement; extra-billing invoice status unverified directly)) |
| **Dynamic mix cues** | `4` timestamp-driven hard silence drops (`-36 dB` bed hush: `88.0–90.1 s`, `163.9–166.0 s`, `217.0–220.0 s`, `260.2–263.2 s`) + `4` archival-quote EQ windows (`220–4200 Hz`, `+1.8 dB` @ `1.8 kHz`: `82.9–85.1 s`, `139.9–142.4 s`, `164.3–165.7 s`, `260.6–264.5 s`) |
| **Dry narration (`narration_raw.mp3`)** | `280.451 s` (`SHA-256` `5923e04531eb3c99`) |
| **Intermediate master WAV (`master.wav`)** | `285.151 s`, `48 kHz` stereo `pcm_s16le` (`SHA-256` `0f1f2cdf175329d8`); 2-pass `loudnorm` measured `-16.01 LUFS` integrated, `3.80 LU` LRA, `-1.50 dBTP` true peak |
| **Delivered master MP3 (`master.mp3`)** | `285.151 s` (`4 min 45.2 s`, squarely inside `[240, 340]`), `48 kHz` stereo `192 kbps` (`SHA-256` `929eec52e1e3ce9f`); `ffmpeg -af ebur128=peak=true`: **`-16.3 LUFS` integrated, `3.9 LU` LRA, `-1.6 dBFS` true peak** |
| **Multimodal Lead audio QA** | Direct multimodal `read_file` playback of full `00:00`–`04:45` `master.mp3` logged in `.runtime/evaluations/video-story-first-1475/lead-audio-qa-v5.md`; verified unhurried `31.6 s` premise + `37.6 s` Day One setup, clean chronological flow, crisp timing on all four silence drops and quote-EQ windows, consistent American `"coop"` pronunciation, quiet Episode One sign-off, and zero clipping/truncation (with one minor intonation note: slight upward inflection on `"sock yield"` at `03:01`–`03:03` flowing into `"Day Three"`, still clear and intelligible). Human owner listening remains required at the Stage 1 v5 Audio Gate. |

---

## 5. Stage 1 v5 Audio Gate handoff & delegated accounting

All untracked Stage 1 v1–v5 artifacts live under `.runtime/evaluations/video-story-first-1475/` with `do_not_resynthesize_without_owner_feedback: true`:

- **Direct `Bella` v5 master MP3:** `.runtime/evaluations/video-story-first-1475/audio_v5/morgan_hale_the_blocked_road_v5_master.mp3`
- **Offline comparison player (five editions `v1`–`v5`, six selectable tracks, works via `file://` alongside adjacent audio directories):** `.runtime/evaluations/video-story-first-1475/audio-gate-player-v5.html` (`SHA-256` `65f9ae28f4a20ccf`)

Stage 2 visuals remain **blocked** until human owner listening approves Stage 1 v5 (`#143` Chronicle/Video UI parked, `#1461` Stage 2 held at `$0.00`, `#191` live second-game selection deferred, `.runtime/evaluations/video-storyboard-1471/sealed-key.json` unopened).

All five `#1475` Stage 1 v5 delegated attempts (`claude-code / claude-opus-5-5 / high` unhurried `series_episode` draft, `codex / gpt-6.3-astra / medium` and `claude-code / claude-sonnet-5-5 / medium` pre-synthesis paired truth audits, clean-context opposite-family R1 document review `codex / gpt-6.3-astra / high`, `99 s`, `REQUEST_CHANGES`: `0` Blocking, `1` Important, `1` Minor — both confirmed and resolved — and R2 verification review `codex / gpt-6.3-astra / high`, `77 s`, **`APPROVE`** with `0` Blocking / `0` Important / `0` Minor) are recorded in [the coding-agent attempts ledger](../../data/evaluation/coding-agent-attempts.jsonl).
