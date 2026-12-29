---
owner: lead
status: historical
kind: study
date: '2026-12-29'
scope: 'Offline analysis of #1695 s02/s03 UI round trips, stalled hammer hunt, and retrieval bursts vs. #1637 wait bar (#1705, #164)'
---

# No-Go for #1637 wait reduction: grouping is already enabled and repeated knowledge payloads are 0.55% of wait

## At a glance

**No-Go for both candidate levers; keep [`#1637`](https://github.com/CVX-Hull/enactive/issues/1637) parked in Backlog.** Auditing the sealed `#1695` `s01`–`s03` traces (`1,834` attempts, `8,947.864 s` fetch wall, `10,015 s` receipt wall) against `#1637`'s `>= 20%` median wait bar and zero-safety-regression rule found **zero additional requests safely removable by input grouping** and **at most `0.55%` of total fetch wall (`1.35%` of the hammer hunt)** in repeated knowledge payloads.

1. **Input grouping is already used:** `computer_input` accepts `1–32` actions (`harness/player_tools.py:21–22`) and `1,115/1,625` completed inputs already grouped multiple basic actions. Preserving mandatory fresh-frame stops at dialogs, warnings, quantity prompts, hostile sightings, and dwindling fire leaves **`0%` demonstrated reduction**.
2. **Stalled hammer hunt was exploration, not query loops:** in `s03 r99–208` (`110` requests, `530.352 s` fetch wall), knowledge calls consumed `17.75%` (`94.145 s`); the two repeated payloads (`r155 -> r197`, `r160 -> r202`) had both left context before repetition and totaled **`7.148 s` (`1.35%`)**. Dropping every burst repeat across all three sittings saves at most `150.208 s` (`1.68%` of fetch wall) at the cost of losing distinct facts.
3. **Natural `>= 5` consecutive comparable opportunities/side is unestablished:** `#1695` yielded five single clean-water portions across varying fuel/container/interruption states and one hammer-binding hunt spanning sittings.

**Not shown.** This offline trace audit cannot bound what a different player model, faster provider route, or future repeated task class might save. It performs zero edits to `docs/player-guide.md`, `tools/player_host/`, or live settings. API spend was `$0`.

## Exact `#1695` trace windows audited

`H2`/`H3` denote sealed `s02`/`s03` `actors/actor-1/host.jsonl`, joined read-only to `session.sqlite3.operations` and verified PNG source IDs.

| Window | Requests | Fetch wall / first chunk / local tool (s) | Median / mean / IQR per request (s) | Key sequence |
| --- | ---: | ---: | ---: | --- |
| `H2:1018–1178` (`r77–89`) | `13` | `50.739 / 45.483 / 12.218` | `3.428 / 3.903 / 3.311–3.987` | `"Nothing selected!"` dialog (`r81` `stall-detected`, `ESC` cleared `r82`), then boil and bottle (`r89/op82/3620`; `r95/op86/3904` was later refuel) |
| `H3:1307–2741` (`r99–208`) | `110` | `530.352 / 417.712 / 56.036` | `4.446 / 4.821 / 3.731–5.644` | Stalled hammer-binding hunt: `4` reads + `15` queries (`94.145 s`), `40` move/retreat (`191.471 s`), `48` UI/survey/harvest (`218.012 s`), `3` `update_plan` (`26.723 s`) |
| `H3:4187–4293` (`r318–326`) | `9` | `45.651 / 35.551 / 7.596` | `5.335 / 5.072 / 4.198–5.427` | Malformed nearby-item filter (`Ctrl+u` / `BACKSPACE` persisted; `ESC r` reset at `r322`); hammer crafted later at `r351–357 / op314–320` (`43.238 s`) |
| `H3:7298–7470` (`r554–567`) | `14` | `69.876 / 52.553 / 9.727` | `4.438 / 4.991 / 4.052–5.099` | Fire inspection, `update_plan`, advanced-inventory twig transfers, second boil (`r567/op496/17847`) |

## Lever 1 — State-checked input grouping (`No-Go`)

Because `harness/computer/runtime.py:312` emits actions sequentially and captures only **after** the batch, interior dialogs cannot interrupt a batch and `tools/player_host/host.mjs:1602` compares only settled captures. Across all three sittings:

| Screened class | Windows (`s01`/`s02`/`s03`) | Requests | Fetch wall (s) | Demonstrated removable requests |
| --- | ---: | ---: | ---: | ---: |
| Adjacent split craft open / filter edit → submit | `4 / 4 / 3` | `22` | `95.275` | **`0`** |
| Nearby-item filter entry, edit, apply, reset | `0 / 0 / 5` | `15` | `69.378` | **`0`** |
| Multi-request pickup / drop / placement / transfer | `8 / 13 / 19` | `131` | `623.359` | **`0`** |
| Single-portion boil paths (incl. abort/recovery) | `0 / 3 / 4` | `47` | `194.521` | **`0`** |

The two failed-recovery counterfactuals (immediate `ESC` after `H2 r77` saving `17.200 s`; immediate `ESC r` after `H3 r318` saving `15.841 s`) occurred once each, required inspecting the failed screen to change the next decision, and totaled **`0.52%`** and **`0.47%`** of sitting receipt wall. Concrete fresh-frame stop traps included `H2 r77–82` blocking dialog, `H3 r318–326` stale filter text, `H3 r129–136` kreck sighting, `H2 r342–344` wasp interruption, `H3 r560–561` quantity/box transfer prompt, `H3 r575–576` dwindling fire, `H1 r460–463` fragile-item crush prompt, and `H3 r407–409` / `r487–490` deep-water item-destruction warnings.

## Lever 2 — Targeted retrieval vs. broad queries (`No-Go`)

Across all `115` knowledge calls (`112` distinct issuing requests, `586.069 s` issuing fetch wall, `389.941 ms` local tool time, `6` empty queries):

- **Exact payload repeats (`10` calls across all sittings — `9` reads and `1` query):** every earlier payload had already left request context before the repeat; deleting all `10` repeat-only requests saves at most **`48.954 s` (`0.55%` of fetch wall / `0.49%` of receipt wall)**.
- **Hammer hunt (`r99–208`):** `1` empty query (`r208` `willow`, `12.139 s`); `2` repeated payloads (`r155 -> r197`, `r160 -> r202`, `7.148 s`, `1.35%`); removing them keeps median request wait unchanged at **`4.446 s`**. Even keeping only `r99` drops median request wait only to **`4.436 s`** (`17.06%` total hunt fetch wall if every later retrieval were dispensable, which is false).
- **All `20` multi-request bursts (`s01`/`s02`/`s03`: `2/4/14`):** retaining only the first request cuts modeled median burst wait from `11.268 s` to `4.999 s` (`150.208 s`, **`1.68%` of total fetch wall**), while dropping distinct facts and visible-use hits.

## Disposition and evidence

**Verdict: `No-Go` for both levers; `#1637` stays parked in Backlog.** Revisit only when a repeated player-chosen task demonstrates dispensable intervening requests without sacrificing warning stops, or when `#445` settles memory/context enough to revisit smaller/faster player routes (`#25` / `#164`).

Sealed pack: `ui-round-trips-1705` in [the evidence index](../../data/evidence/index.json) (full `audit-reply.md`, `brief.txt`, and `audit-result.json`; private pack metadata retains local workspace paths and uses origin `post-1695-offline-wave/1705@a6162eb0`. Note: the audit's full per-row stdout dump was not persisted inside this three-file pack, so the summary tables in `audit-reply.md` rely on the sealed `s01`–`s03` traces for direct recomputation). Explorer delegate (`codex / gpt-6.2-sol / high`, `374 s`, `used`) is logged in [`data/evaluation/coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl). API spend: `$0`.
