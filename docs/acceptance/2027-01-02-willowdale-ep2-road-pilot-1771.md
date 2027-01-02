---
owner: lead
status: historical
kind: study
date: '2027-01-02'
scope: 'Willowdale Episode 2 (s03-s06) source inventory and s04 road-encounter pilot QA cut with two passes, hosted narrated AV reviews, and independent muted video-only review (#1771)'
---

# Willowdale Episode 2 (`s03`–`s06`) inventory and `s04` road-encounter pilot (`#1771`)

## At a glance

- **Verdict: `PROCEED` to `#1772` (full Willowdale Episode 2 production edit, subject to owner selection), applying both the narrated and muted-review visual fixes upfront.**
- **Source coverage (`s03`–`s06`):** All `4` sealed Willowdale continuation sittings (`m16` `s03`, `m17` `s04`–`s06`, spanning **`21.033 h` → `155.764 h`** with zero gap from `s02`'s close at `5288520`, Gustavo Mueller, `0` deaths) were inventoried with exact verbatim `intent:` / `commit:` quotes and frame IDs (`willowdale-ep2-inventory.md` in sealed evidence). All **`48/48`** unique PNGs in the `s04` Jacob Hsu road-encounter window (`13361`–`14972`) plus **`15012`** as the **`49th` unique frame** (closing overmap with red `N` marker) are present on disk with zero missing captures.
- **Pilot QA cut (`59.5 s`, two rendered passes, `$0.00` gameplay API spend):**
  - Synthesized `7` turns (**`54.14 s`** / `54.1394 s` frozen speech in `mix-input/FREEZE.json`) using existing Willowdale voices (`Genevieve` `QQdwP5hk1JyyWIo7BGvS` + `Enactive - Terra T1` `iD9toRjBXdHU2VTdeWfC`, `eleven_v4`). Operator-observed ElevenLabs pool balance moved from `205,425` to `205,008` characters remaining (**`417` net chars**, `0.2%` of pool, `$0` extra cost). Pass 2 reused the exact frozen audio (`wav_sha256: 222cc5050e272ebbb5c7e1234720beedc003599ebffd496e2f085dff2ce9ff7c`) with zero new TTS calls.
  - Both passes cleared `audit_pre_render` (`0` hard failures, `0` advisories) and `audit_post_render` (`0` hard failures, `-16.17 LUFS`, `-1.80 dBTP`, `0` clipped samples; Pass 2 `moving_frame_pct: 83.2%`, `max_static_hold_s: 5.4 s`).
  - Independent hosted reviews under [standing episode-review permission](../operator-permissions.md#episode-review) — **two narrated normal-speed AV reviews** (Pass 1 and Pass 2) plus **one independent muted video-only review** of Pass 2 (`hosted-review-muted/`) — verified that Pass 2 landed all three Pass-1 picture-sync fixes, rated muted picture legibility *"mostly legible, with gaps"*, and surfaced concrete AV and visual-only editing rules to apply upfront in `#1772`.
  - No full `#1772` Episode 2 edit was started.

## Source inventory (`s03`–`s06`, `21.033 h` → `155.764 h`)

The sealed inventory (`willowdale-ep2-inventory.md`) records zero gameplay gap from `s02`'s close (`5288520`, Spring day 62 `05:02:00 AM`, `21.033 h`) across four sealed continuation sittings:

- **`s03`** (`21.033 h` → `70.004 h`, `48.971 h`, `703` decisions; `lineage.day_check` flagged `s03` `seq 91` at `29.587 h` waking `very thirsty`)
- **`s04`** (`70.004 h` → `103.284 h`, `33.280 h`, `642` decisions; contains the selected road-encounter pilot scene)
- **`s05`** (`103.284 h` → `130.032 h`, `26.748 h`, `622` decisions)
- **`s06`** (`130.032 h` → `155.764 h`, `25.732 h`, `296` decisions; `op_seq: 298` `failed_post_actor` unknown delivery cutoff)

Across `s03`–`s06`, `willowdale-ep2-inventory.md` maps **five verified narrative arcs**:

1. **Water independence (`s03`–`s05`):** Boiled toilet/trailhead/cabin water (`60` boiled portions by `v81`), makeshift rain funnel over a casserole pot east of the south doorway (`s03` `v149`–`v153`), and chlorine-tablet purification of murky bathtub water (`s05` `v226`–`v248`).
2. **Cabins, rural house & carrying capacity (`s03`–`s06`):** Shotgun and buckshot haul from the northwest cabin (`s03` `v120`–`v122`), zombie miner cancellation (`s03` `v154`–`v157`), west-of-Darien pantry cabin and phone drain (`s04` `v161`–`v170`), northern farm cabin bookcase correction and net backpack crafting (`s05` `v205`–`v219`), foraging, bandaging practice (`Wound Care`), and pantry consolidation (`s05`–`s06`).
3. **Road encounter (`s04` `v172`–`v175`, Spring day 65 `9:20:02`–`9:29:25 AM`; selected pilot footage `9:20:02`–`9:20:42 AM`):** West-road foray interrupted by armed bandit **Jacob Hsu** (`49 W`, Desert Eagle pistol+1), sprint south-east into trees to break sight (`13361`–`14972`, `48/48` unique PNGs verified intact), walking toggle, red `N` danger marker on the overmap, and safe return to the road (`15012`, `49th` unique frame).
4. **Tool & weapon progression (`s03`–`s06`):** Crafted `spike on a stick` (`s03` `v125`), snapped it smashing a chair and replaced it with a `long pointy stick`, `wooden needle`, `pouch`, and pine-bough `torches` (`s04` `v185`–`v201`), upgraded to a `fire-hardened wooden spear` (`s05` `v246`–`v247`), and crafted a `distaff and spindle`, `wooden billet`, and `stone adze` (`s06` `v277`–`v286`).
5. **Unresolved `s06` `op_seq: 298` non-death cutoff (`155.764 h`, `0` deaths):** Honest `failed_post_actor` unknown native delivery fence on `ENTER` while bagging fresh curry in the dark kitchen (`13433.png` last captured frame; zero replay, `cannot_continue`, `game_persistence` and `native_exit` unverified).

## Pilot renders, strict audits, and hosted AV + muted reviews

| Pass / Review | Render SHA-256 (`episode.mp4`, `59.5 s`) | Size (bytes) | Pre-audit | Post-audit | Audio (`master.wav`) | Hosted review destination & outcome |
| --- | --- | ---: | --- | --- | --- | --- |
| Pass 1 (narrated AV) | `fd2af3eedf95211757c6d72559258f0210d9025b16b667a40d97ee832ec246fe` | `72,447,407` | Pass (`0` hard, `0` adv) | Pass (`0` hard, `7` brightness adv) | `-16.17 LUFS`, `-1.80 dBTP`, `0` clipped | Hosted Gemini AV review (`96.5 s`, `50,926` tokens, conv `f954356e-4204-4988-9406-a9a5cb60eb0d`): geography held; flagged 3 sync fixes (cut to Gustavo for *"spike on a stick"*, show walk toggle for *"eases back to a walk"*, drop uncaptured blank `Note:` dialog). |
| Pass 2 (narrated AV) | `d5726c213616c5bea86febbd83198a2d74b3c35ed94ee09a2ff836f27b52666d` | `76,017,519` | Pass (`0` hard, `0` adv) | Pass (`0` hard, `8` brightness adv) | `-16.17 LUFS`, `-1.80 dBTP`, `0` clipped (reused frozen WAV, `$0`) | Hosted Gemini AV review (`96.0 s`, `49,813` tokens, conv `6619d08f-061c-4093-bb14-e7844d950199`): confirmed all 3 Pass-1 fixes landed cleanly; recorded 3 concrete AV editing lessons below. |
| Pass 2 (muted video-only) | `d5726c213616c5bea86febbd83198a2d74b3c35ed94ee09a2ff836f27b52666d` | `76,017,519` | — (same Pass 2 render) | — (same Pass 2 render) | Muted (`3` × `16 s` + `1` × `11.5 s` silent windows, `0`–`59.5 s`) | Independent hosted Gemini muted video-only review (`90.2 s` total / `74.2 s` post-window, `45,574` tokens, conv `87d28aa2-6b84-4b1c-bb15-a7eefd19ea5d`): rated *"Mostly legible, with gaps"* — Gustavo leaving road into trees and returning + Jacob as armed threat read visually, while threat spacing and final return rely on captions/overmap cuts; surfaced 3 visual-only fixes below. |

### Pass 2 fixes verified

1. Cut back to Gustavo (`13476`) at `t02+7.75 s` on *"Gustavo holds only a spike on a stick."*
2. Synced the walk toggle frame (`14304`) at `t05+7.40 s` on *"eases back to a walk."*
3. Removed the uncaptured blank `Note:` dialog (`14452`) where typing was not captured.

### Concrete `#1772` editing lessons surfaced by hosted AV and muted reviews

**From narrated AV reviews (`hosted-review/`):**

1. **Action-before-callout ordering:** Show the move-mode menu *before* the `"You start running"` callout (`~23.5 s` vs `25.0 s`), and reveal the red `N` overmap marker *before* cutting back to the trees (`~51 s`), so voice and picture never invert cause and effect.
2. **Opening hold pacing & tooltip framing:** Trim static opening holds (`0–18.5 s`) and widen/re-center the `13475` Jacob Hsu crop so the bottom line of his tooltip is not clipped.
3. **Subtitles, closing beat, and pronunciation:** Reflow subtitles to avoid orphan two-word flashes (`"save stamina."` at `45.0 s`), finish on a deliberate closing narration beat over the steady overmap, and note that `eleven_v4` renders `"Hsu"` as `"Shu"` (add phonetic respelling if exact pronunciation matters in `#1772`).

**From independent muted video-only review (`hosted-review-muted/`):**

4. **Shared opening geography (`0.0–19.0 s`):** Add a brief wide shot or inset map linking Gustavo, Jacob Hsu, and the road/tree distance — tight crops keep sprites and text crisp but hide shared geography until the late overmap (`0.0–5.0 s` modal dialog also hides Gustavo).
5. **Overmap red `N` timing & alignment (`48.0–51.5 s`):** Show the red `N` danger marker pinning on the overmap before leaving the map at `51.5 s`, and align the cursor brackets with it (Pass 2 showed blue brackets one tile east of the red `N` at `55.5 s`).
6. **Continuous return & visual clutter (`42.5–56.0 s`):** Keep Gustavo's `55.0 s` return onto the asphalt road continuous rather than jump-cutting onto the edge, and either clarify or frame out the unlabeled prone roadside corpse (`42.5–46.0 s`, `51.5–54.5 s`) and brief eastern yellow `N` (`55.5–56.0 s`).

## Quota, spend, and sealed evidence

- **Gameplay/replay API spend:** `$0.00` (standing `$200` cap untouched by `#1771`).
- **Independently verifiable sealed pack:** `data/evidence/m21-willowdale-ep2-road-pilot-1771.sha256` (`80` files, `230,369,861` bytes, manifest SHA-256 `cf0041bd43904c63c0340c060084b5d53089e3ed39daebd440d5e8024b3f6bc4`: source inventory, `build.py`, `direct.py`, `cut-script.json`, `editorial_plan.json`, `entity_registry.json`, `theme_pack.json`, `mix-input/` frozen turns totaling `54.1394 s` in `FREEZE.json` SHA-256 `bf20bbbf0fa71fb56fda20d372ec8c9401795232a6051605ce6ec16371819115`, Pass 1 and Pass 2 `cut/` renders + `pre.json` / `post.json` + narrated `hosted-review/` + muted `hosted-review-muted/`).
- **Operator-observed external quota notes (not independently verifiable from the sealed pack files alone):**
  - ElevenLabs subscription character balance observed at run time: `205,425 -> 205,008` characters remaining (`417` net chars across the `7` turns, `$0` extra overage).
  - Hosted review quota observed at run time: three included-quota hosted reviews (`50,926 + 49,813 + 45,574 = 146,313` total tokens recorded in sealed `events.jsonl`, within included weekly allowance, `$0` overage).
