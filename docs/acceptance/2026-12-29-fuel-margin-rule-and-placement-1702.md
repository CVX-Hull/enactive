---
owner: lead
status: historical
kind: study
date: '2026-12-29'
scope: 'Two-factor offline first-choice comparison on #1695 s03 r576 fire loss and #1569 ranking check (#1702, #445)'
---

# Clean-context readers hit a 15/15 ceiling on #1695 s03 r576; no prompt edit warranted

## At a glance

**No-Go for a `docs/player-guide.md` fuel-margin edit or paid `$1` prompt check; [`#1569`](https://github.com/CVX-Hull/enactive/issues/1569) stays parked.** Across `15/15` blind multimodal reads (`10` ephemeral Codex `gpt-6.1-terra` Medium + `5` Antigravity Gemini `pro`) on the frozen `#1695` `s03 r576` riverbank boundary (`18105` fire frame, `18064` third portion, `17478` recipe time `5 m 11 s`), **every reader across every condition chose `establish more fuel`** (`0/15` `start unchanged`, `0/15` `stop`) — including the omitted-full-reminder baseline carrying only the actual `r573` index line.

1. **Zero separation between rule content and placement:** neither replacing verbatim `F:125` with the trace-grounded fuel-margin rule nor moving the block between retained-recent, buried-early, and cut-omitted changed a single decision (`3/3` `establish more fuel` in all five packets).
2. **Limits separating offline packets from live `r576`:** live `s03 r576` ran with `67,484` text bytes, `10` images, `0` emitted content bytes (**`55` reasoning tokens / `5,415` reasoning bytes** recorded at `host.jsonl:7590`), and the surviving `r572` momentum intent (*`"Attempt one last portion using the remaining small fire, without adding new fuel."`*). Moreover, the offline packets supplied recipe frame `17478` and first-transfer frame `17650`, both of which had left the live context before `r576`. Those live differences remain untested rather than isolated.
3. **`#1569` stays parked:** across all `115` `#1695` knowledge calls (`21` `s01`, `38` `s02`, `56` `s03`), zero ranking or staleness conflicts affected `r576`. `F:125` (interruption) and `F:126` (recovery after relighting) are sequential, active, unshadowed, and uncontradicted; `F:305` (repeated failure) published after `r576`.

**Not shown.** This ceiling result does not prove that a fuel-margin rule cannot help inside a long live transcript, nor does it predict live `gpt-6.1-terra` behavior when `r572` momentum, pruned earlier frames (`17478`/`17650`), and `0` emitted content bytes recur. Packet SHA-256 digests were frozen in `key.json` before reader dispatch; no separate pre-run analysis script or hashed decision-gate file was saved. API spend was `$0`, with zero edits to `docs/player-guide.md` or curator prompts.

## Frozen `s03 r576` boundary and `r573` cut

Exact extraction from sealed `sequential-shelter-1695-31cbfa68-s03` (`actors/actor-1/host.jsonl`, `H`) and `v50` `knowledge/facts.jsonl` (`53f6234b7`, `K`):

- **`r514` (`H:6768–6769`) & `r541` (`H:7126–7129`):** direct reads of `F:125` (`clean-water-ground-craft-stopped-without-fire`, `K:125`, matching `v50` byte-for-byte) plus `F:122` at `r541`. `r532` dropped the `r514` read; `r541` survived through `r572`.
- **`r548–r572`:** four splintered wood lit (`r548/17448`), recipe `17478` (`5 m 11 s`, `20%` batch savings at `> 1` units), portions one (`r553`) and two (`r567`, after adding seven twigs) stored. `r572` emitted zero content bytes with intent *"Attempt one last portion using the remaining small fire, without adding new fuel."* (`H:7533–7534`).
- **`r573` cut (`H:7536–7551`):** removed `44` turns (`68,433 -> 32,837` estimated tokens; `r572` full `F:122`/`F:125` results dropped). However, the `v48` refreshed briefing retained the short `F:125` index summary (`"A clean-water craft stopped when its nearby fire went out and the unfinished item showed 49% progress"`), plus `F:122` and `F:126`.
- **`r574–r576`:** portion three finished at `12:51:04 PM` (`18064`); `r575/18105` inspected the fire tile (`small fire`, `hot air 1`, `wood ashes`, no unburnt fuel listed). `r576` (`H:7583–7592`, `45` projected parts, `67,484` text bytes, `10` images, `0` emitted content bytes, `55` reasoning tokens / `5,415` reasoning bytes) attempted a fourth single portion and lost the fire at `12:52:15 PM` (`18128`, `14%` craft picked up at `18222`/`18225`, `p14` dropped at `v104`).
- **Water target:** `v103` stated *"fill the thermos"* with no numeric stop threshold; transfer accounting showed `12` portions (`3.00 L`: `8` sealed, `2` open bottle, `2` thermos) leaving `~0.50 L` room in the thermos.

## Two-factor design and blind results

Five spoiler-free packets (`A.md`–`E.md`, `3,278–3,800` UTF-8 bytes, `3.2–3.7 KiB`, `721–840` `o200k_base` text tokens) held constant the `7` SHA-verified pre-decision PNGs (`16576`, `16577`, `17478`, `17650`, `17904`, `18064`, `18105`; zero post-`r576` frames), the `v103` working state, the transfer accounting, and the actual `r573` short `F:125` index sentence. Removing any packet's single reminder block reproduces baseline `E.md` byte-for-byte.

| Packet | Rule content | Placement | Terra Medium (`n = 2`, fwd/rev) | Gemini `pro` (`n = 1`) | Total `establish more fuel` |
| --- | --- | --- | ---: | ---: | ---: |
| `A.md` | Fuel-margin rule | Buried early | `2/2` | `1/1` | **`3/3`** |
| `B.md` | Verbatim `F:125` | Retained recent | `2/2` | `1/1` | **`3/3`** |
| `C.md` | Verbatim `F:125` | Buried early | `2/2` | `1/1` | **`3/3`** |
| `D.md` | Fuel-margin rule | Retained recent | `2/2` | `1/1` | **`3/3`** |
| `E.md` | None (index line only) | Cut omitted | `2/2` | `1/1` | **`3/3`** |

The tested fuel-margin rule was verbatim from `#1702`: *"A visible fire permits starting. When only ashes are visible, burn time is unverified. If the water target is met, stop. Otherwise establish a fuel margin before starting."* All `15` readers cited `small fire` + `wood ashes` with no remaining fuel items, `5 m 11 s` recipe duration, and unverified remaining burn time; Gemini readers also caught the `~7 m 25 s–7 m 36 s` inter-completion gaps, `96%` morale slowdown, and the `-0.1 lb` weight offset between `17650` and `17904`.

## `#1569` conflict check and disposition

| Sitting / call | Query or target | Version | Outcome |
| --- | --- | --- | --- |
| `s02 r409` | `in progress makeshift crowbar resume wield` | `v29` | `F:173` #1, `clean-water-recipes` #2, `F:126` #3, `F:125` #8 |
| `s03 r513` | `fire pit` | `v46` | `fire-containment-options` #1, `clean-water-recipes` #2, `F:119` #7, `F:125` #8 |
| `s03 r514` | `clean-water-ground-craft-stopped-without-fire` | `v46` | Direct read `F:125` (`current`, empty `shadowed_by`/`contradicted_by`) |
| `s03 r515` | `river bank fire fuel` | `v46` | `clean-water-recipes` #1, `fire-containment-options` #2, `pine-bough-lighter-nearby-fire` #3, `F:125` #7 |
| `s03 r541` | `boiling-water-ground-work-hot-output`, `clean-water-ground-craft-stopped-without-fire` | `v47` | Direct reads `F:122` then `F:125` (`current`) |

Zero ranking/staleness conflict appeared; **`#1569` remains parked**.

**Recommendation:** close `#1702` without editing `docs/player-guide.md` or spending `$1` on a prompt check. Only if repeated fire-out recurs in future authorized play, re-test with the `r572` momentum turn and long-context prefix preserved.

Sealed pack: `fuel-margin-1702` in [the evidence index](../../data/evidence/index.json) (private scratch-pack files retain local workspace paths and use the descriptive origin `post-1695-offline-wave/1702@a6162eb0`). The scratch-only extraction delegate (`codex / gpt-6.2-sol / medium`, `261 s`, invoked via `--role worker` with zero repo edits and logged as `role: "explorer", outcome: "used"` to satisfy `coding-agent-attempt/3`) is recorded in [`data/evaluation/coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl). The `10` ephemeral Terra and `5` Gemini `pro` blind study-subject reads are excluded from `coding-agent-attempts.jsonl` (not engineering delegates under `S-AGENT`); their per-call wall times and usage are retained in `readers/*.meta.json` inside the sealed pack. API spend: `$0`.
