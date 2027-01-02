---
owner: lead
status: historical
kind: study
date: '2027-01-01'
scope: '$0 forensic diagnosis of Literberry s03 feral-human death (Owen Meyer, #1743 / #1777 / #445)'
---

# Literberry `s03` death forensics: chase tactics across `s02`/`s03`, no harness or bridge defect found in inspected records

## At a glance

**Verdict: Owen Meyer's death `146` game-seconds into `m19-wilderness-1743-678d4765-s03` (`Spring, day 62, 9:13:13 AM`, total survival `25.22` game-hours, `1` kill) followed an inherited chase, stamina exhaustion, and fatal pipe hit, with no harness, bridge, or context-cut defect found in the inspected records; that alternate tactics would have been survivable is inferred rather than tested.** Direct inspection of sealed `s03` databases, host traces, working-state commits, and `72` of `170` retained `sources/` PNG frames (`$0` API spend) shows:

1. **Inherited compromised chase state from `s02`:** `s03` opened (`op_seq 6`, `9:10:47 AM`) in a forest northeast of `Lunenburg` with full HP (`|||||`), `Str 8 / Dex 8 / Int 8 / Per 7`, `Wield: pointy stick` (non-reach), `Weight: 41.9/99.2 lbs` (`hiking backpack` + `messenger bag`, `39+10` torso encumbrance), three visible stamina bars (`Stam |||..`), `Move 0(R)` (shifting to `Move 124(W)` when walking at `ops 14–16`), and `feral mechanic 35 NE` / `zombie 34 NE` visible after an `s02` field-building approach; the pursuing `feral human` (`18 E` at `s02` close) reappeared at `19 E` on `op_seq 16`.
2. **Compounded tactical errors inside `s03`:**
   - **False tree-LOS mental model (`ops 17–20`, `47–52`, `92`, `120–125`, `132–139`):** Repeatedly detoured behind single trees despite `V` surveys printing `Can see to your current location` with dotted sightlines straight through tree sprites (`op 21` `-600`, `op 108` `-3548`, `op 119` `-4067`, `op 124` `-4301`, `op 134` `-4743`).
   - **Stamina cliff (`Your breath gives out!` at `op 146`):** Toggled run/walk 6–7 times without breaking pursuit and crossed slow grass/underbrush; by `op 155` stamina was too low to attempt to dodge (`Your stamina is too low to attempt to dodge`), followed by stepping onto a `young tree` (`op 156`, `Move 229(W)`) during rock and pipe exchanges.
   - **Premature Safe-Mode re-enable (`op 99–101`):** After the pursuers momentarily dropped out of sight on pre-toggle observation `-3218` (`op 98`, inferred FOV occlusion by trees behind Owen), toggled movement mode (`op 99`, `-3255` showing `Move 0(W)` and `You start walking.`), re-enabled Safe Mode (`op 100`, `"Re-enable safe mode while no monsters are in sight"`), and stepped north (`op 101`, `"Keep moving north away from the last known feral positions"`); the `feral human` reappeared at `9 S` by `op 108`.
   - **Unnecessary melee swing without dropping heavy packs (`op 144`):** Swung a non-reach `pointy stick` (`Melee 0`, `Distracting pain`, `41.9 lb` total carried weight with worn `hiking backpack` and `messenger bag` never dropped), missed, and took a pipe hit to the right hand.
3. **Harness, custody, and context-cut integrity held:** All `3` live-play context cuts (`request-55` `v88`, `request-92` `v89`, `request-136` `v91`) preserved active escape plan item `p38`. The `Safe: On` vs carried `Safe: Off` load mismatch was accurately noticed and filed via `player_hint` (`e342fc4ffe7946a28c5576cb8ab4a69b`). Post-death `player_finish` reported death honestly without starting a replacement life, and Quit exited cleanly (`normal_exit_zero_before_forced_signal: true`) with the terminal `op 172` (`Y` quit confirmation) left `unknown` (`terminal_unacknowledged_input` in `driver.json`) because the game closed before acknowledging the quit keypress.

**Not shown.** Counterfactual survivability inside `s03` alone (e.g., dropping worn packs or attempting an early 1v1 against `feral human` at `Melee 0`, `Str 8` before `feral mechanic` closed) is inferred, not tested. Exact numeric HP integers and full worn leg/foot encumbrance were not displayed (`@` and `i` were not opened in `s03`). API spend: `$0`.

## Key chronological turning points (`s03`)

| `op_seq` (`source`) | Game clock | Action | Observed screen state |
| ---: | --- | --- | --- |
| `6` (`-186`) | `9:10:47 AM` | Load complete | Full HP `\|\|\|\|\|`, `Stam \|\|\|..`, `Move 0(R)`, `Safe: On`, `Wield: pointy stick`, `41.9/99.2 lbs`. |
| `14–16` (`-429`, `-474`) | `9:10:50 AM` | Walk west, `V` | Walking `Move 124(W)`; `feral human 19 E` reappears (`Can see`, `faster than you`); `feral mechanic 32 NE`. |
| `98–108` (`-3218`, `-3255`..`-3548`) | `9:12:08 AM` | Toggle movement (`op 99`), re-enable Safe Mode (`op 100`), walk north (`op 101`) | Pursuers momentarily out of sight on pre-toggle observation `-3218` (`op 98`, inferred tree occlusion); `-3255` (`op 99`) shows `You start walking.`; `op 108` shows `feral human 9 S` reappearing with dotted sightline straight through two trees. |
| `133–140` (`-4702`..`-4958`) | `9:12:33–9:12:44` | Walk/retreat | First rock hits (`4`, `5`, `7`, `13` dmg); `messenger bag` and `hiking backpack` ripped; `TORSO \|\|\|..`, `Speed 92`. |
| `144–147` (`-5132`..`-5250`) | `9:12:51–9:12:52` | Melee swing `RIGHT`, brief sprint | Whiffs melee swing under pain; eats pipe hit; `Your breath gives out!` (`op 146`); `Speed 77`, `TORSO \|\|...`. |
| `154–160` (`-5534`..`-5942`) | `9:13:01–9:13:13` | Walk/step into `young tree` (`op 156`) | Dodge locked out by low stamina; `Move 229–230(W)`; fatal pipe hit to torso at `op 160` (`Structural Integrity` lost; all `.....`). |
| `161` (`-6071`) | `9:13:13 AM` | `wait` | Memorial: `Owen Meyer · Survived: 1d 1h 13m · Kills: 1`. |

## Findings from the third admission

- The inspected `s03` evidence shows no harness or bridge defect contributing to this death. Owen's survival in this run ended at `25.22` game-hours.
- The opening `delivered-knowledge.json` (`v86`) included `long-pointy-stick-recipe-and-reach`, which records that a wielded long pointy stick can make reach attacks. Owen wielded the non-reach `pointy stick` in `s03` and asked about reach at `request-155`.
- The export included general survey and movement-mode controls. It gave no specific guidance on tree line of sight or whether trees stop thrown rocks, diagonal movement keys (queried at `request-30`), or medical and painkiller items.

## Evidence and limits

Primary sealed evidence: `.runtime/evidence/m19-wilderness-1743-678d4765-s03/run/` (`data/evidence/m19-wilderness-1743-678d4765-s03.sha256`, `72` PNGs directly inspected alongside `session.sqlite3`, `player.sqlite3`, `host.jsonl`, `working-state-commits/v149–v156.json`, `delivered-knowledge.json`, `receipt.json`, and `native-diagnostics.json`). Related closeout: [Milestone `#19` closeout](2026-12-31-milestone-19-bridge-challenger-uptake-wilderness-1742-1690-1743.md).
