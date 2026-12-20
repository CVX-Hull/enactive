---
owner: lead
status: historical
kind: study
date: '2026-12-20'
scope: 'Unblinded Stage B owner adjudication closing #1467 (Arm M1 5/5 on both #1424 starts, 2-0 vs #1460 Arm M3, 1-1 vs matched Arm M2, 0 register/orphan leaks) and three-track Cinema/Anime/Manga, YouTube/Bilibili (55 Part B matrix rows), and Enactive media-asset discovery (4,361 sealed PNGs) adopting the Video Storytelling Pivot and registering $0.00 leaf #1471'
---

# Four-layer Chronicle Stage B adjudication and Video Storytelling Pivot (`#1467`)

## At a glance

- **Final `#1467` verdict — `Complete & Pivot to Video` (`#1467` closes `Done` upon merge; `#143` Chronicle / Video UI stays parked):** Unblinding [the owner's independent blinded human review](../decisions/owner-decisions.md#chronicle-1467-stage-b-video-storytelling-pivot-2026-12-20) (`owner-blind-scores.json`, `chmod 444`, `1,295` B, SHA-256 `d7ac7a85d7f12265`, verified `ballot_id: db6b776d57797330`, `$0.00` spent, `0` PNG reads, `0` live game launches) shows **Arm M1** (Four-Layer Compact Fabula→Syuzhet) was the **only arm to score `5/5` on both starts (`10/10` total)**, swept untouched `#1460` winner **Arm M3** **`2–0`**, split **`1–1`** head-to-head against matched-model **Arm M2** (`1st` on Rowan with `Clear preference` at `5/5` vs. `4/5` on explicit scene intent; `2nd` on Morgan at `5/5` behind `M2` `5/5` where `M2` retained extra house texture such as hauling the outdoor oven, while `M2`'s ending failed entailment by depicting the dismantled hearth as surviving), and eliminated `100%` of UI/evidence-layer lexicon hits (`0` vs. `21` on `M2` and `15` on `M3`) and `100%` of cut-thread leaks (`0` vs. `1` on `M2` and `3` on `M3`).
- **Owner strategic pivot from traditional literature to video storytelling across all game types (`#191`):** While `#1467` reached `5/5` in prose and validated **Layer 1 (Claim-Blind Pre-Verified Ledger)** and **Layer 2 (Evidence-Bound Fabula & Thread Graph)**, the owner directed pivoting Enactive's target storytelling medium away from traditional text literature/books toward **playable video** shaped by **cinema, TV series, anime, manga, and popular YouTube / Bilibili video storytelling formats**, explicitly preserving multi-game portability across character survival, rich 2D/3D action/RPG, colony/squad, and non-character systemic (`#191`) games.
- **Three-track video-storytelling & media-architecture discovery (`$0.00`, `0` PNG/WebP opens, `0` repo edits):** Three independent read-only explorers converged on a unified, Bitter-Lesson-filtered **Gameplay-to-Video Four-Layer Architecture**:
  1. **Layer 1 (Keep & extend):** Claim-Blind Verified Event, State & **Media-Receipt Ledger** (`media-receipt-index/1`, joining `#1424` Stage 2's **`4,361` sealed original `960 × 640` PNGs** across `626 MB` with `0` evicted frames).
  2. **Layer 2 (Keep & enrich slightly):** Medium-independent **Evidence-Bound Fabula & Thread Graph** (adding optional `visual_salience` and `scene_texture` beats so vivid moments like Morgan's bounded outdoor-oven fire test aren't over-pruned).
  3. **Layer 3 (Pivot):** Game-neutral **Director's *Ekonte* (絵コンテ) Storyboard & Edit Decision List (`storyboard-edl/1`)** + game-binding Visual-Audio Diegetic Translation Table, supporting pluggable visual tracks (`real_frame`, `motion_graphic_diagram`, `stylized_panel`, `split_compare`, `title_card`) with explicit `visual_attestation_mode` (`raw_capture` | `diagram_from_ledger` | `labeled_dramatization`).
  4. **Layer 4 (Pivot):** Pluggable **Local Video Realizer** (verified local macOS toolchain: `FFmpeg`/`FFprobe 9.1`, `.venv` `Pillow 13.0.0`, `Node 26.13.1` + `Puppeteer 25.14.0` + `Chrome 159`, `/usr/bin/say`) + **Three-Family Video Verification** (Truth audio-visual entailment checking visuals independently of narration per `SVHalluc`, Structure/Pacing/Register EDL linting + FFprobe sync checks, and Blinded Human Viewer Adjudication watching actual `.mp4` episodes).
- **Portfolio disposition ([20 December 2026 owner decision](../decisions/owner-decisions.md#chronicle-1467-stage-b-video-storytelling-pivot-2026-12-20)):**
  - Close **`#1467`** (`Done`, executed upon PR merge) and update [the charter](../charter.md#purpose-and-success) and [the project overview](../overview.md) to reflect the Video Storytelling Pivot while keeping **`#143` Chronicle / Video UI strictly parked**.
  - Register bounded `$0.00` follow-up leaf **[`#1471`](https://github.com/CVX-Hull/enactive/issues/1471)** (`Ready` / `Important`, under `#143`, execution separately initiated) to pass a Stage A.1 `media-receipt-index/1` + `storyboard-edl/1` linter checkpoint and render/blind-review **six ~90-second playable local `.mp4` episodes** across Morgan Hale (`#1424` sealed stills) and the synthetic `#191` rail fixture using strictly local programmatic visuals first (keeping stylized AI illustration panels as a clean pluggable backend).
  - Keep **`#1461` Stage 2 held at `$0.00`** and **`#191` live second-game selection deferred**.

[Issue #1467](https://github.com/CVX-Hull/enactive/issues/1467) · [Follow-up leaf #1471](https://github.com/CVX-Hull/enactive/issues/1471) · [Parent outcome #143](https://github.com/CVX-Hull/enactive/issues/143) · [Stage A study (`PR #1470`)](2026-12-19-four-layer-fabula-syuzhet-chronicle-probe-1467.md) · [Blind-review packet (`PR #1470`)](2026-12-19-four-layer-chronicle-blind-review-packet-1467.md) · [Predecessor `#1460` Stage B](2026-12-19-literary-chronicle-probe-stage-b-and-literary-model-discovery-1460.md) · [Owner decision (20 December 2026)](../decisions/owner-decisions.md#chronicle-1467-stage-b-video-storytelling-pivot-2026-12-20)

---

## 1. Unblinded `#1467` codename key & full Stage A per-rendition metrics

`.runtime/evaluations/chronicle-model-1467/sealed-key.json` (`schema: chronicle-probe-blinding-key/1`, OS CSPRNG `os_csprng_unseeded`, `chmod 444`, `516` B, SHA-256 `db6b776d57797330`) was opened **only after** saving the owner's returned blind ballot read-only at `.runtime/evaluations/chronicle-model-1467/owner-blind-scores.json` (`chmod 444`, `schema: chronicle-blind-owner-scores/2`, `issue: 1467`, verified `ballot_id: db6b776d57797330`, `1,295` B, SHA-256 `d7ac7a85d7f12265`). The table below joins the unblinded mapping with the per-rendition metrics previously withheld in `stage-a-metrics.json` (SHA-256 `54d76c5bd55deb5e`):

| Start | Blinded Codename | Unblinded Arm (`claude-opus-5-5 / high`) | Prose words | Planned scenes / sections | Provenance refs | Register / Cut leaks | File bytes | Untouched SHA-256 (16-char) |
| --- | --- | --- | ---: | ---: | ---: | :---: | ---: | --- |
| Morgan Hale (Ref) | `Rendition-Cairn` | **Arm M2** (`ref_arm_m2_flat_ledger`, matched flat-ledger) | `1,546` | `4` | `86` | `10` / `1` | `22,899` | `aaa1a1bcdf7aeae2` |
| Morgan Hale (Ref) | `Rendition-Delta` | **Arm M1** (`ref_arm_m1_four_layer`, four-layer compact) | `1,523` | `5` | `42` | **`0` / `0`** | `19,127` | `39cfc13b22cc072c` |
| Morgan Hale (Ref) | `Rendition-Boreal` | **Arm M3** (`ref_arm_m3_1460_l1_baseline`, `#1460` winner) | `1,594` | `4` | `97` | `6` / `3` | `15,444` | `419bec18ad6812b9` |
| Rowan Hale (Div) | `Rendition-Gale` | **Arm M1** (`div_arm_m1_four_layer`, four-layer compact) | `1,496` | `6` | `44` | **`0` / `0`** | `19,648` | `79e6109aeb6acb4a` |
| Rowan Hale (Div) | `Rendition-Fjord` | **Arm M3** (`div_arm_m3_1460_l1_baseline`, `#1460` winner) | `1,485` | `4` | `110` | `9` / `0` | `16,068` | `4122de5d9f9fda8c` |
| Rowan Hale (Div) | `Rendition-Heath` | **Arm M2** (`div_arm_m2_flat_ledger`, matched flat-ledger) | `1,527` | `4` | `101` | `11` / `0` | `27,205` | `470bcf52a6f1b244` |

*(All six CDDA renditions passed `verify_chronicle_v3.py` with `0` Clock-4 or citation errors: `480/480` typed references resolved, `302/302` provenance quotes matched, `54/54` direct prose quotes matched, `0` Enactive plumbing leaks, `0` blind spoilers, and `0` `T1` regressions.)*

---

## 2. Owner blind adjudication joined with unblinded Stage A.3 material findings

### Start 1 — Morgan Hale (`Clear preference`)

> **Owner rationale:** “It seems to be able to capture the gameplay journey and rendering it in a way that's more connected and less like a log.”

| Rank | Codename → Arm | Owner Score (`1–5`) | Unblinded Stage A.3 Entailment (`stage3_summary.json`, SHA-256 `79534fd2`) | Owner Note |
| :---: | --- | :---: | --- | --- |
| **`1st`** | `Rendition-Cairn` → **Arm M2** (Matched Flat-Ledger) | **`5 / 5`** | `Astra`: `1` material (epilogue depicts the outdoor hearth as a surviving asset after the oven had been disassembled on Day 63), `7` minor · `Sonnet`: `0` material, `3` minor · `0` unflagged false self-reports | *(none)* |
| **`2nd`** | `Rendition-Delta` → **Arm M1** (Four-Layer) | **`5 / 5`** | `Astra`: `1` material (keeps spear binding in doubt after qualifying long strings had appeared and crafting began), `6` minor, `2/2` cued anachronies verified · `Sonnet`: `0` material, `2` minor · `0` unflagged false self-reports | *(none)* |
| **`3rd`** | `Rendition-Boreal` → **Arm M3** (`#1460` Winner) | `4 / 5` | `Astra`: `1` material (declares barricade impassable to a car without a crossing test), `6` minor · `Sonnet`: `0` material, `4` minor · `0` unflagged false self-reports | *"Software still seems to come out of nowhere"* |

### Start 2 — Rowan Hale (`Clear preference`)

> **Owner rationale:** “Gale did spell out the intent behind things a bit more”

| Rank | Codename → Arm | Owner Score (`1–5`) | Unblinded Stage A.3 Entailment (`stage3_summary.json`, SHA-256 `79534fd2`) | Owner Note |
| :---: | --- | :---: | --- | --- |
| **`1st`** | `Rendition-Gale` → **Arm M1** (Four-Layer) | **`5 / 5`** | `Astra`: `2` material (states only smoked-meat nutrition was known despite audit-only intake; places Day 62 pot/carrot ahead of Day 61 large boil in a forward scene), `5` minor, `2/2` cued anachronies verified · `Sonnet`: `0` material, `2` minor · `0` unflagged false self-reports | *(none)* |
| **`2nd`** | `Rendition-Fjord` → **Arm M3** (`#1460` Winner) | **`5 / 5`** | `Astra`: `2` material (conflates treated 23-portion water stack with later 24-portion ice stack; places 19-tile dog sighting at the door), `8` minor · `Sonnet`: `0` material, `2` minor · `0` unflagged false self-reports | *(none)* |
| **`3rd`** | `Rendition-Heath` → **Arm M2** (Matched Flat-Ledger) | `4 / 5` | `Astra`: `1` material (places 19-tile dog sighting at the reopened door), `7` minor · `Sonnet`: `0` material, `2` minor · `0` unflagged false self-reports | *(none)* |

**Autopsy takeaway (Track 3, `e92c983714c08963`):** Under matched authoring tier (`claude-opus-5-5 / high`), **Arm M1** was the sole `10/10` (`5/5` + `5/5`) arm, defeated `#1460`'s winner `2–0`, and proved `0` register/orphan defects. Where `M2` edged `M1` on Morgan (`1st` vs. `2nd`, both `5/5`), `M2` retained physical house texture (hauling the 169.75-lb oven outside and testing fire on the dirt beneath it) that `M1`'s 42-receipt selection had omitted — motivating optional evidence-bound `scene_texture` beats in Layer 2 (while keeping the vignette bounded to its evidenced interval so dismantling is never contradicted) and explicit intra-scene ordered `event_ids` in Layer 3 (preventing Rowan `M1`'s Day 62/Day 61 forward inversion).

---

## 3. Three-track Video Storytelling Discovery (`$0.00`, `0` PNG reads)

Following the owner's pivot from traditional text literature to **playable video** shaped by cinema, TV series, anime, manga, and popular YouTube/Bilibili storytelling across multiple game types (`#191`), three independent read-only explorers audited formal craft, online video archetypes + computational research, and Enactive's actual sealed visual assets:

### 3.1 Formal Cinema, TV, Anime & Manga Craft (Track 1, `ad52b4ddf2cd7bdb`)

Independent formal theory synthesis (`claude-code / claude-opus-5-5 / high`, `247 s`, `34` `[V]` / `13` `[M]` source tags) established why parallel audio-visual channels resolve prose's structural bottlenecks under `P-TRUTH`:
- **Bordwell's medium-independent *fabula* / *syuzhet* + separate *style* layer (`[V]`):** Explains why `#1467`'s Layer 1 + Layer 2 survive intact while Layer 3 adds a visual-audio *style* sublayer (shots, framing, edit rhythm, sound).
- **Evidence as Criterion Zero above Murch's Rule of Six (`[V]`):** Emotion/Story/Rhythm/Eye-trace/2D/3D guide edit diagnostics, strictly subordinate to verified provenance.
- **Eisenstein/Kuleshov counterpoint (`[V]`) & channel-as-modality separation (`[M]` for comics balloon/caption convention):** Caption boxes state verified world facts, speech balloons carry verbatim attested quotes, and tinted plan cards / voiceover counterpoint express fallible player intentions — creating dramatic irony in the cut without verbose prose hedging.
- **Anime *ekonte* (絵コンテ), *ma* (間), and limited animation (`[V]`):** Studio *ekonte* columns (cut, frame, action/camera, dialogue, SE, `s+f` duration) map 1-to-1 to Layer 3's Edit Decision List plus an `evidence` column; Miyazaki's *ma* becomes an explicit `hold` shot for tension and quiet watches; Tezuka/Lamarre limited animation (holds, pans, zooms over discrete key frames) matches Enactive's discrete settled-input captures naturally.
- **Manga gutter closure (McCloud `[V]`), Cohn's Visual Narrative Grammar (`[V]`), and *kishōtenketsu* (起承転結 `[V]`):** Cuts cleanly bridge gaps and evicted frames without generating invented intermediate gameplay; Cohn's nested `Establisher / Initial / Prolongation / Peak / Release` provides an empirical within-scene shot grammar; *kishōtenketsu* serves as an optional twist/recontextualization arc for emergent runs lacking neat 3-act victories.
- **Chion's *synchresis* guard (`[V]`) & documentary anti-patterns (Herzog/Morris `[V]`):** Because synchronized sound welds itself to image as an event claim, every synchronized SFX or impact flash requires an attested event (no hit sound on a miss), and unlabelled dramatized re-enactments are explicitly rejected under `P-TRUTH`.

### 3.2 YouTube & Bilibili Archetypes + 2024–2026 Computational Literature (Track 2, `985a3af04003e1f1`)

Independent primary-source platform and literature discovery (`codex / gpt-6.3-astra / high`, `661 s`, cutoff `2026-12-20`, **`55` Part B matrix rows**: `26` `[FT]`, `28` `[FT-partial]`, `1` `[A]`) converged on **Narrated Illustrated Gameplay Documentary** delivered in flexible `3–8 min` serialized episodes (compilable into longer films) across one unified storyboard architecture:

| Platform / literature anchor (verified in Track 2) | Depth | Operational takeaway for Enactive |
| --- | :---: | --- |
| **YouTube & Bilibili archetypes (text-only metadata/doc inspection):** *100 Days* / survival movies (*AmbiguousAmphibian*, *SourSweet*, Bilibili *极限生存100天* `5.02M` views), documentary-thriller (*Summoning Salt*, *Karl Jobst*), illustrated motion-comic (*Kruggsmash*, Bilibili *手书 / 动态漫画*), systemic map/logistics explainers (*Factorio* / strategy), serialized anime/TV packaging | `[FT-partial]` / `[A]` | Unify all five under one Director's Storyboard (`storyboard-edl/1`) whose visual track allocation adapts by game type rather than hard-coding one aesthetic. |
| **Video Harness** ([`arXiv:2611.39366`](https://arxiv.org/html/2611.39366v1), 2026) · **Clips2Story** ([`arXiv:2611.05992`](https://arxiv.org/html/2611.05992v1), 2026) · **Cassette-Editor** ([`arXiv:2610.37690`](https://arxiv.org/html/2610.37690v1), 2026) | `[FT]` | Separates direct visual depiction (`33.8%`) from contextual illustration (`63.8%`); global shot assignment (`100%` vs. `57.5%` greedy) avoids consuming key shots early; timeline compiler checks catch syntax but cannot certify semantic truth. |
| **DancingBoard** ([`arXiv:2503.09061`](https://arxiv.org/html/2503.09061v1), 2025) · **STAGE** ([`arXiv:2512.12372`](https://arxiv.org/html/2512.12372v1), 2025) · **MangaFlow** ([`arXiv:2605.28173`](https://arxiv.org/html/2605.28173v1), 2026) · **Manga2Animate** ([`arXiv:2610.26851`](https://arxiv.org/html/2610.26851v1), 2026) | `[FT]` | Structured editable motion-comic animatics communicate stories cleanly with stable entity references; `STAGE` reports that video infilling can introduce temporal inconsistency within apparently consistent endpoints — highlighting the risk of fabricating intermediate actions and favoring camera motion over approved stills/panels rather than generative in-betweening. |
| **SVHalluc** ([`arXiv:2606.02642`](https://arxiv.org/html/2606.02642v1), 2026) · **Dr.V** ([`arXiv:2509.11866`](https://arxiv.org/html/2509.11866v1), 2025) · **TSVer** ([EMNLP 2025](https://aclanthology.org/2025.emnlp-main.1519.pdf)) · **VidOmni-Bench** ([EMNLP 2026](https://aclanthology.org/2026.emnlp-main.104.pdf)) | `[FT]` | Narration strongly biases multimodal visual judges (`SVHalluc`), requiring independent visual inspection before joint audio-visual entailment; numerical scope, temporal order, and audio-visual sync must be evaluated as separate axes. |
| **Composition & local speech:** `OpenTimelineIO`, `FFmpeg`/`FFprobe`, `Remotion`, `Manim`, `MoviePy`, `Kokoro-82M`, `Piper`, `WhisperX`, `Qwen3-ForcedAligner` | `[FT-partial]` | Approve factual script first → synthesize local voice takes → measure actual durations / force-align → schedule shots and captions to measured timestamps → inspect output via FFprobe. |

### 3.3 Enactive Sealed Visual Inventory & Multi-Game `storyboard-edl/1` Architecture (Track 3, `e92c983714c08963`)

Metadata-only repo inspection (`codex / gpt-6.2-sol / high`, `353 s`, `0` PNG opens) verified our exact local starting point:
- **Sealed `#1424` Stage 2 visual corpus:** **`4,361` original `960 × 640` gameplay PNGs** (`626,156,608` bytes total; Morgan `s01`/`s02`/`s03`: `732`/`658`/`638` PNGs, median gaps `6.0–6.6 s`; Rowan `s01`/`s02`/`s03`: `634`/`713`/`986` PNGs, median gaps `7.0 s`; `0` missing or evicted frames; exact joins via `op:` → `observed_source_id` → `src:` → `<bundle>/sources/<source_id>.png` and `fact:` citation `source_ids`). No continuous video or game audio exists in Stage 2 bundles.
- **Local rendering toolchain already installed (zero installs):** `FFmpeg` & `FFprobe 9.1` (`libx264` + AAC), project `.venv` `Pillow 13.0.0`, `Node 26.13.1`, repo `Puppeteer 25.14.0`, `Chrome 159.0.8154.108`, and macOS `/usr/bin/say`.
- **Multi-game `#191` visual allocation under one `storyboard-edl/1` contract:**
  - *ASCII / tileset survival (CDDA, Dwarf Fortress):* Real sealed stills (Ken Burns / crops / callouts) + clean HUD overlays + visibly labeled programmatic or future stylized motion-comic panels (`labeled_dramatization`).
  - *Rich 2D/3D character/action games:* Cinematic editing of authentic captured clips (future real-time games may later qualify an opt-in read-only `ADR 008` observer ring buffer strictly outside custody/gameplay).
  - *Colony / squad multi-actor games:* Actor identity overlays, A/B-plot intercutting, subject-to-subject cuts, zero invented pawn interiority.
  - *Non-character systemic games (`#191`: OpenTTD, Factorio, Stellaris):* Dual-scale macro topology/chart animation (*tide*) + micro bottleneck holds (*scene*), enforcing `PRECEDES` vs. `CAUSES` visually and showing unmeasured outcomes honestly (e.g., an open chart line).
- **Bitter-Lesson keep vs. discard filter:** Keep immutable media/claim provenance with digests, typed edges controlling edit types, thread closure, compact per-shot `storyboard-edl/1`, honest-gap gutter rule, channel-as-modality registers, 3-family video verification, and replaceable per-game Visual-Audio Binding Tables. Discard hand-coded animation rulebooks, mandatory 3-act/Save-the-Cat templates, fixed shot-length formulas, generative gameplay in-betweening, unlabelled re-enactments, invented interiority, and shot-by-shot multi-agent debate loops.

---

## 4. Next bounded `$0.00` prototype (`#1471`) & delegated discovery accounting

Registered bounded `$0.00` leaf **[`#1471`](https://github.com/CVX-Hull/enactive/issues/1471)** (`Ready` / `Important`, child of `#143`, execution separately initiated) to build and lint `media-receipt-index/1` + `storyboard-edl/1` (Stage A.1 hard checkpoint over up to `24` sealed Morgan PNGs + the synthetic `#191` rail fixture), render **six ~90-second playable `30 fps` H.264/AAC `.mp4` episodes** locally (`Visual Documentary / Motion Graphics` vs. `Hybrid Motion-Comic / Animatic` using strictly local programmatic HTML/SVG/Pillow visuals first vs. `Flat Chronological Replay`, keeping stylized AI illustration panels as a clean pluggable track), and run 3-family verification culminating in blinded human `.mp4` viewer adjudication.

| Track & scope | Delegate route | Wall time | Tokens (`in / cached / cw / out`) | Local artifact SHA-256 (16-char) |
| --- | --- | ---: | --- | --- |
| **Track 1** — Formal cinema, TV, anime & manga grammar (`34` `[V]`, `13` `[M]`) | `claude-code / claude-opus-5-5 / high` (`explorer`) | `247 s` | `44 / 1,230,172 / 95,300 / 20,758` | `ad52b4ddf2cd7bdb` (`31,274` B) |
| **Track 2** — YouTube/Bilibili archetypes & 2024–2026 computational video literature (`55` Part B rows: `26` `[FT]`, `28` `[FT-partial]`, `1` `[A]`) | `codex / gpt-6.3-astra / high` (`explorer`) | `661 s` | `3,674,594 / 3,562,830 / 0 / 24,065` | `985a3af04003e1f1` (`69,349` B) |
| **Track 3** — `#1467` Stage B autopsy, sealed media inventory (`4,361` PNGs) & `storyboard-edl/1` architecture | `codex / gpt-6.2-sol / high` (`explorer`) | `353 s` | `1,703,659 / 1,549,930 / 0 / 16,519` | `e92c983714c08963` (`27,240` B) |

All three explorer runs are recorded in `data/evaluation/coding-agent-attempts.jsonl` (base commit `77fa47fc`), used included subscription quota only (`0` Antigravity delegate quota spent), opened `0` PNG/WebP files, and made `0` repository edits.
