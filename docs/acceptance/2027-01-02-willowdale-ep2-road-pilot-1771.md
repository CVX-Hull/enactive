---
owner: lead
status: historical
kind: study
date: '2027-01-02'
scope: 'Willowdale Episode 2 (s03-s06) source inventory and s04 road-encounter pilot QA cut with two passes and hosted AV reviews (#1771)'
---

# Willowdale Episode 2 (`s03`–`s06`) inventory and `s04` road-encounter pilot (`#1771`)

## At a glance

- **Verdict: `PROCEED` to `#1772` (full Willowdale Episode 2 production edit, subject to owner selection).**
- **Source coverage (`s03`–`s06`):** All `4` sealed Willowdale continuation sittings (`m16` `s03`, `m17` `s04`–`s06`, `29.6 h` to `155.764 h`, Gustavo Mueller) were inventoried with exact verbatim `intent:` / `commit:` quotes and frame IDs (`willowdale-ep2-inventory.md` in sealed evidence). All **`48/48`** unique PNGs in the `s04` Jacob Hsu road-encounter window (`13361`–`14972`, plus `15012`) are present on disk with zero missing captures.
- **Pilot QA cut (`59.5 s`, two rendered passes, `$0.00` gameplay API spend):**
  - Synthesized `7` turns (`54.55 s` speech) using existing Willowdale voices (`Genevieve` `QQdwP5hk1JyyWIo7BGvS` + `Enactive - Terra T1` `iD9toRjBXdHU2VTdeWfC`, `eleven_v4`) inside the standing ElevenLabs subscription pool (`205,425 -> 205,008` characters remaining; **`417` net chars**, `0.2%` of pool, `$0` extra cost). Pass 2 reused the exact frozen audio (`wav_sha256: 222cc5050e272ebbb5c7e1234720beedc003599ebffd496e2f085dff2ce9ff7c`) with zero new TTS calls.
  - Both passes cleared `audit_pre_render` (`0` hard failures, `0` advisories) and `audit_post_render` (`0` hard failures, `-16.17 LUFS`, `-1.80 dBTP`, `0` clipped samples; Pass 2 `moving_frame_pct: 83.2%`, `max_static_hold_s: 5.4 s`).
  - Independent hosted AV review (normal-speed video + sound under [standing episode-review permission](../operator-permissions.md#episode-review)) confirmed the road-encounter geography reads cleanly, verified all three Pass-1 picture-sync fixes landed in Pass 2, and surfaced concrete editing rules to apply upfront in `#1772`.
  - No full `#1772` Episode 2 edit was started.

## Source inventory (`s03`–`s06`, `29.6 h` → `155.764 h`)

The sealed inventory (`willowdale-ep2-inventory.md`) maps five documentary acts across `s03`–`s06`:

1. **Act I (`s03`, `29.6 h` → `70.0 h`):** Hydration recovery, indoor electric-blanket shelter loop, rain funnel setup, `60` boiled water portions (`v81` drained).
2. **Act II (`s04`, `70.0 h` → `94.0 h` — selected pilot scene):** West-road foray interrupted by armed bandit **Jacob Hsu** (`49 W`, Desert Eagle), sprint south-east into trees to break sight (`13361`–`14972`), walking toggle, red `N` danger marker on the overmap, and safe return to the road (`15012`). `48/48` unique PNGs verified intact.
3. **Act III (`s05`, `94.0 h` → `130.0 h`):** Multi-day shelter consolidation, foraging, tool/clothing upkeep, and north-west exploration.
4. **Act IV (`s06`, `130.0 h` → `155.764 h`):** Approach toward Day 7 (`155.764` game-h alive, `0` deaths), culminating in the honest non-death `op_seq: 298` unknown native delivery fence (`failed_post_actor`, zero replay, `cannot_continue`).

## Pilot renders, strict audits, and hosted AV reviews

| Pass | Render SHA-256 (`episode.mp4`, `59.5 s`) | Size (bytes) | Pre-audit | Post-audit | Audio (`master.wav`) | Hosted review destination & outcome |
| --- | --- | ---: | --- | --- | --- | --- |
| Pass 1 | `fd2af3eedf95211757c6d72559258f0210d9025b16b667a40d97ee832ec246fe` | `72,447,407` | Pass (`0` hard, `0` adv) | Pass (`0` hard, `7` brightness adv) | `-16.17 LUFS`, `-1.80 dBTP`, `0` clipped | Hosted Gemini AV review (`96.5 s`, `50,926` tokens, conv `f954356e-4204-4988-9406-a9a5cb60eb0d`): geography held; flagged 3 sync fixes (cut to Gustavo for *"spike on a stick"*, show walk toggle for *"eases back to a walk"*, drop uncaptured blank `Note:` dialog). |
| Pass 2 | `d5726c213616c5bea86febbd83198a2d74b3c35ed94ee09a2ff836f27b52666d` | `76,017,519` | Pass (`0` hard, `0` adv) | Pass (`0` hard, `8` brightness adv) | `-16.17 LUFS`, `-1.80 dBTP`, `0` clipped (reused frozen WAV, `$0`) | Hosted Gemini AV review (`96.0 s`, `49,813` tokens, conv `6619d08f-4093-bb14-e7844d950199`): confirmed all 3 Pass-1 fixes landed cleanly; recorded 3 concrete `#1772` editing lessons below. |

### Pass 2 fixes verified

1. Cut back to Gustavo (`13476`) at `t02+7.75 s` on *"Gustavo holds only a spike on a stick."*
2. Synced the walk toggle frame (`14304`) at `t05+7.40 s` on *"eases back to a walk."*
3. Removed the uncaptured blank `Note:` dialog (`14452`) where typing was not captured.

### Concrete `#1772` editing lessons surfaced by hosted AV review

1. **Action-before-callout ordering:** Show the move-mode menu *before* the `"You start running"` callout (`~23.5 s` vs `25.0 s`), and reveal the red `N` overmap marker *before* cutting back to the trees (`~51 s`), so voice and picture never invert cause and effect.
2. **Opening hold pacing & tooltip framing:** Trim static opening holds (`0–18.5 s`) and widen/re-center the `13475` Jacob Hsu crop so the bottom line of his tooltip is not clipped.
3. **Subtitles, closing beat, and pronunciation:** Reflow subtitles to avoid orphan two-word flashes (`"save stamina."` at `45.0 s`), finish on a deliberate closing narration beat over the steady overmap, and note that `eleven_v4` renders `"Hsu"` as `"Shu"` (add phonetic respelling if exact pronunciation matters in `#1772`).

## Quota, spend, and sealed evidence

- **Gameplay/replay API spend:** `$0.00` (standing `$200` cap untouched by `#1771`).
- **ElevenLabs pool:** `205,425 -> 205,008` characters remaining (`417` net chars used across `7` turns in `mix-input/FREEZE.json`, SHA-256 `bf20bbbf0fa71fb56fda20d372ec8c9401795232a6051605ce6ec16371819115`; zero overage).
- **Hosted review quota:** Two included-quota hosted AV reviews (`~100,739` total tokens combined; well within included weekly allowance, `$0` overage).
- **Sealed pack:** `data/evidence/m21-willowdale-ep2-road-pilot-1771.sha256` (source inventory, `build.py`, `direct.py`, `cut-script.json`, `editorial_plan.json`, `entity_registry.json`, `theme_pack.json`, `mix-input/` frozen turns, Pass 1 and Pass 2 `cut/` renders + `pre.json` / `post.json` + `hosted-review/`).
