---
owner: lead
status: historical
kind: study
date: '2026-12-20'
scope: 'Owner Stage A viewing rejection closing #1471 as No-Go / Redesign, direct .mp4 playback audit, three-track forensic/craft/technical post-mortem, and registration of follow-up leaf #1475 (Story-First Radio Edit + Living Spatial Canvas + consistent illustrated panels + unified Keychain credential management)'
---

# Video storyboard Stage A rejection and Story-First video redesign (`#1471`)

## At a glance

- **Final `#1471` verdict — `No-Go / Redesign` (`#1471` administratively closed `Done` after merged-`main` validation per work-item rules; `#143` Chronicle / Video UI stays strictly parked):** Watching the rendered Stage A `.mp4` episodes ([PR `#1474`](https://github.com/CVX-Hull/enactive/pull/1474), `d10ea1fa`, `$0.00`), the owner refused to score them because they failed basic human watchability — disorienting visuals, objects teleporting out of nowhere, chopped atomic sentences, and no unifying storyline, controlling idea, or motives. The owner also explicitly corrected an implicit assumption from `#1467`: earlier prose chronicles were never truly entertaining ("text walls" that looked passable only relative to raw logs), and moving to video immediately exposed the deeper storytelling and multimedia defects.
- **Direct `.mp4` playback audit + three-track read-only post-mortem (`$0.00`, `0` repo edits):** Lead directly watched the rendered Morgan (`V1`/`V2`) and Synthetic Rail (`V1`/`V2`) `.mp4` files with audio and motion, paired with three parallel read-only explorers:
  - **Track 1 (`codex / gpt-6.2-sol / high`, `305 s`, SHA-256 `2cd342dc3d4e0944`):** Forensic autopsy of all six frozen EDLs, `verify_storyboard_edl.py`, `render_storyboard_videos.py`, and `render_cards.mjs`.
  - **Track 2 (`antigravity / gemini-4-neon / xhigh`, `390 s`, SHA-256 `5417b0c95734ba26`, no-shell):** Deep real-world documentary, cinema, and YouTube/Bilibili gameplay-to-video craft synthesis.
  - **Track 3 (`codex / gpt-6.3-astra / high`, timed out at `901 s` with empty final reply; partial `stdout.txt` experiments verified + Lead `Apple M4 Max · 64 GB` hardware check and 2025–2026 primary-source web synthesis):** Executed in-memory viewport-vs.-HUD frame differencing on two roadblock stills (`0.1299` → `0.02471` changed ratio) and synthetic two-pass `FFmpeg` `sidechaincompress`/`loudnorm` (`-16.05 LUFS`), while grounding proposed continuous-camera web animation and forced-alignment architectures in primary-source research (not yet executed locally).
- **Architectural pivot & new follow-up leaf [`#1475`](https://github.com/CVX-Hull/enactive/issues/1475) ([20 December `#1471` redesign owner decision](../decisions/owner-decisions.md#video-storyboard-1471-stage-a-rejection-and-story-first-redesign-2026-12-20)):**
  - Abandon `#1471` Stage A's shot-first `~90 s` / 26-event slide-deck EDL and `#1467`'s thread-completeness checklist as a golden source.
  - Register one bounded follow-up leaf **[`#1475`](https://github.com/CVX-Hull/enactive/issues/1475)** (`Ready` / `Important`, native child of `#143`, execution separately initiated) for a **Story-First Radio Edit + Living Spatial Canvas + Consistent Illustrated Panels** prototype (`2.5–3.5 min` Focused Single-Arc Episode, universal selective editing principle across all games `#191`):
    - **Stage 0:** Generalize Enactive's existing `.runtime/credentials.json` + macOS Keychain resolver (`tools/campaign_supervision.py`) into a consistent shared repository credential helper (`tools/credentials.py`, `R-KEY-LEAK`) supporting `ELEVENLABS_API_KEY` (`keychain_service: "elevenlabs"`, verified present in Keychain without reading secrets).
    - **Stage 1 (Hard Owner Audio Gate BEFORE rendering visuals):** Author ONE continuous spoken Radio-Edit script around ONE Central Dramatic Question + Controlling Idea (separating attested `MOTIVE_BECAUSE` intentional explanation from guarded `UNVERIFIED_OUTCOME_CAUSE`), synthesize continuous narration via ElevenLabs (with word-level timestamps, under a proposed small `$2.00` prototype spend ceiling pending separate `C-SPEND` execution authorization) + continuous sidechain-ducked soundtrack (`FFmpeg sidechaincompress`, `-16 LUFS`), and obtain owner approval on the audio story before rendering video.
    - **Stage 2:** Render **one unified Living Spatial Canvas** (continuous camera travel eliminating teleportation) + **Zero Unguided Raw Captures** (dimmed-surround `60–70%` spotlights + pointers + focal zooms using viewport-vs.-HUD registration) + **consistent illustrated story panels** (`DRAMATIZATION`) via built-in Antigravity `image-generator` (Nano Banana, `$0.00` extra image API spend; keeping paid image APIs optional unless needed), eliminating placeholder SVGs.
    - **Stage 3:** Mandatory direct `.mp4` playback QA (actually watching rendered videos with audio/motion) + paired two-family `SVHalluc` truth audit before owner viewing.
  - Keep `#143` Chronicle / Video UI strictly parked, `#1461` Stage 2 held at `$0.00`, and `#191` live second-game selection deferred.

[Issue #1471](https://github.com/CVX-Hull/enactive/issues/1471) · [Follow-up leaf #1475](https://github.com/CVX-Hull/enactive/issues/1475) · [Parent outcome #143](https://github.com/CVX-Hull/enactive/issues/143) · [`#1471` Stage A study (`PR #1474`)](2026-12-20-video-storyboard-edl-prototype-1471.md) · [`#1467` Stage B & Video Pivot](2026-12-20-four-layer-chronicle-stage-b-and-video-storytelling-pivot-1467.md) · [Owner decision (20 December 2026)](../decisions/owner-decisions.md#video-storyboard-1471-stage-a-rejection-and-story-first-redesign-2026-12-20)

---

## 1. Verbatim owner viewing reaction & strategic recalibration

The owner declined to submit numeric blind scores for `#1471` Stage A's `.mp4` episodes (leaving `.runtime/evaluations/video-storyboard-1471/sealed-key.json` unopened) and provided direct qualitative feedback:

> *"I'm not going to rate these videos because they're horrible. I don't really know what I'm supposed to be looking at through the video. For instance, the car just appeared out of nowhere. And then it also just feels like a collection of screenshots and sentences that doesn't really fit together in a cohesive way. The video is kind of chopped into those atomic units without no consistent storyline or any sort of idea or motives that ties the whole video together."*

The owner added three strategic clarifications that reshape Enactive's storytelling roadmap:
1. **Do not treat `#1467` prose chronicles as a golden source:** *"Honestly, none of them were that entertaining, and my suspicion is because we were writing the words instead of having actual multimedia videos when it comes to being able to automatically play games and so on. But I think now that we are in the video format, it actually makes a lot of the storytelling issues a lot more apparent, whereas before, in the literature format, it was just text wall. So, from my perspective, I was just like, okay."*
2. **Editing is universal across all games (`#191`):** *"For direction C I think it's a matter of editing and it applies to all games. We should have the interesting bits in the video instead of just having the entire footage. Even for fast paced games like CS:GO it's generally edited unless it's streamed."*
3. **Production tooling & unified credential hygiene:** Use ElevenLabs (verified Keychain entry `service: "elevenlabs"`, paired with consistent repository-wide API key management) for expressive narration, and combine the Living Spatial Canvas + spotlighted captures with built-in image generation (Nano Banana, `$0.00` extra API spend; GPT Image optional if needed) rather than placeholder SVGs or local image-model setup.

---

## 2. Direct `.mp4` playback audit & Track 1 forensic smoking guns

Watching the actual `.mp4` files (`morgan_cut_v1/v2`, `systemic_rail_cut_v1/v2`) alongside Track 1's forensic code audit (`2cd342dc3d4e0944`) pinpointed five concrete failure mechanisms — none of which `ffprobe` sync (`0.000000 s`) or static contact-sheet checks could detect:

| Observed viewer failure | Direct `.mp4` & Track 1 code evidence | Structural root cause |
| --- | --- | --- |
| **Chopped atomic sentences, zero motives or controlling idea** | Morgan packed `26` events across `4` threads into `86.6–90.1 s` of beats (**`3.33–3.46 s` and `~8 words` per event**); `allowed_causal_edges` was empty (`[]`) on **all `94` shots**, triggering a blanket `CAUSAL_TEXT` regex ban on `because`/`therefore`/`led to` (`verify_storyboard_edl.py:36,310,488`); `render_storyboard_videos.py:80,218` flattened acts and dropped `irony_counterpoint`. Rail stretched `9` facts into `16` repetitive disclaimer slides (`"not a chain of causes"`, `"not any single train's wait"`). | Shot-first EDL schema (`15–16` independent per-shot `voiceover_text` boxes per episode) + coarse truth regex lobotomized motivational continuity + `#1467` thread-checklist coverage pressure. |
| **"The car just appeared out of nowhere"** | Morgan V1 `00:15 → 00:16` hard-cut from Shelter A-23's bulletin board directly to a wireframe coupe (`19.6 L`, `24%`, `"Goal: return safely, coupe kept"`); all three cuts omitted the walk out and the excavator (`morgan_fabula.json:676`) and teleported again across roadblock → house → oven → western-branch zombies → socks → sapling. | Zero persistent spatial geography and no travel/setup bridges between locations. |
| **"I don't know what I'm supposed to be looking at"** | Raw `960 × 640` stills were shrunk to `724 × 482` (`render_cards.mjs:49`) with zero dimmed surround, focal spotlight, bounding box, or arrow; Morgan V1 `01:21–01:26` panned into empty black CDDA Pickup modal space (`"it in any pocket!"`); multi-capture shots displayed only one frozen still while narration moved on (`house_arrival` held during nighttime reading). | Unguided high-density screenshot dumps + blind Ken Burns pans with no focal ROI grounding. |
| **Jarring Franken-Aesthetic & placeholder clipart** | Random alternation among full-screen raw pixel tilesets, dark CAD wireframes, and crude SVG silhouettes (stick figures, an orange box for an oven, a black pickup truck sitting on train tracks in Rail V2, and fixed `91%`/`58%` harbor bars under `"no quantities shown"`). | No unified host visual design system; primitive geometric SVGs cannot stand in for illustrated storytelling. |
| **Robotic, hard-cut audio flashes** | Per-shot `/usr/bin/say` (Samantha) takes at `185–195 wpm` padded with `0.20 s` pre-roll + `≥ 0.35 s` post-roll (typical `0.55–0.58 s` dead gaps between adjacent Morgan V1 voiced shots, growing up to `1.49 s` where image holds exceed speech, `0` J/L-cuts; `4.08–5.26 s` narration holes in V2); every ambient bed label selected the **exact same filtered pink-noise generator freshly clicking on and off per shot** (`render_storyboard_videos.py:158,174`). | Per-shot TTS synthesis and per-shot audio restarting destroyed spoken prosody and cross-cut continuity. |

---

## 3. Craft & technical redesign pillars (Tracks 2 & 3 → `#1475`)

1. **Story-First Continuous "Radio Edit" + Hard Human Audio Gate (Track 2, `5417b0c95734ba26`):** Replace shot-first captions with a **Focused `2.5–3.5 min` Single-Arc Episode** (`~350–500` words, `6–10` beats across `3–4` scenes) built around **ONE Central Dramatic Question + ONE Controlling Idea** (pruning unrelated subplots). Separate **Intentional Explanation (`MOTIVE_BECAUSE`, grounded in attested commitments + observations)** from **Unverified Physical Causation (`UNVERIFIED_OUTCOME_CAUSE`)** so `P-TRUTH` guards never erase character or systemic motives. Synthesize ONE continuous ElevenLabs narration track with word-level timestamps, mix over a continuous sidechain-ducked audio bed (`FFmpeg sidechaincompress` + 2-pass `-16 LUFS` `loudnorm`, verified locally in Track 3 on `FFmpeg 9.1`), and pass a **Human Audio ("Podcast Test") Gate** before rendering video.
2. **Unified Living Spatial Canvas + Zero Unguided Raw Captures + Consistent Illustrated Panels (Tracks 2 & 3):**
   - Keep **one persistent oriented spatial/topology canvas** alive underneath the episode (continuous-camera HTML5 Canvas/SVG or `Motion Canvas`/`Remotion` rendered via Chrome + FFmpeg, driven by word timestamps with **J-cuts & L-cuts** `0.5–1.5 s`) so the camera physically travels across geography and discoveries never teleport.
   - Open every `raw_capture` inside **one unified host visual system** with a dimmed surround (`60–70%`), spotlight/pointer, and smooth push-in onto the verified focal ROI (Track 3 verified in memory on Morgan's roadblock stills that registering the central game viewport separately from the right-side HUD cut spurious pixel changes from `13.0%` to `2.5%`).
   - Replace placeholder SVGs with **consistent illustrated story panels** (`DRAMATIZATION`) via built-in Antigravity `image-generator` (Nano Banana, `$0.00` extra API spend), while keeping `Apple M4 Max · 64 GB` local neural TTS (`Kokoro-82M`/`mlx-audio`) and local `MLX FLUX` documented as offline fallbacks if ever needed.
3. **Consistent Repository Credential Management (`R-KEY-LEAK`):** Generalize `tools/campaign_supervision.py`'s existing `.runtime/credentials.json` + macOS Keychain lookup (`{"keychain_service": "..."}`) into a shared `tools/credentials.py` helper before calling ElevenLabs so every gameplay and offline media tool shares one zero-plaintext-on-disk credential contract.

---

## 4. Delegated post-mortem research accounting

| Track & scope | Delegate route (`data/evaluation/coding-agent-attempts.jsonl`) | Outcome | Wall time | Tokens (`in / cached / cw / out`) | Local artifact SHA-256 (16-char) |
| --- | --- | :---: | ---: | --- | --- |
| **Track 1** — Forensic `#1471` Stage A EDL, linter, renderer & audio autopsy | `codex / gpt-6.2-sol / high` (`explorer`) | `handed_back` (`used`) | `305 s` | `1,276,437 / 1,167,864 / 0 / 13,692` | `2cd342dc3d4e0944` (`27,392` B) |
| **Track 2 (attempt 1)** — Real-world gameplay-to-video & documentary craft | `claude-code / claude-opus-5-5 / high` (`explorer`) | `failed` (`not_used`, 5-hour quota limit) | `3 s` | `0 / 0 / 0 / 0` | `3ea3dfe0a8601c12` (`89` B error) |
| **Track 2 (attempt 2, no-shell)** — Real-world gameplay-to-video & documentary craft | `antigravity / gemini-4-neon / xhigh` (`explorer`) | `handed_back` (`used`) | `390 s` | `93,177 / 366,126 / null / 21,065` | `5417b0c95734ba26` (`46,358` B) |
| **Track 3** — 2025–2026 computational & Apple Silicon pipeline research | `codex / gpt-6.3-astra / high` (`explorer`) | `timed_out` (`not_used` reply; partial stdout experiments verified) | `901 s` | `null` | *(timed out before final reply; in-memory diff & `FFmpeg` ducking tests preserved in `stdout.txt`)* |

All runs used included subscription quota only (`$0.00` paid API spend, `0` live launches, `0` repo edits, `0` visual PNG inspections by explorers; Track 3 programmatically read `2` distinct roadblock PNGs into memory across `6` `read_bytes()` calls for in-memory pixel-differencing).
