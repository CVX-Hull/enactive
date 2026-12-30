---
owner: lead
status: historical
kind: run
date: '2026-12-30'
scope: 'Milestone #15 pre-dispatch broker TLS fallback (#1722, #164) and fresh Authentic Shelter Day 2 survival across clean Resumes (#1723, #445)'
---

# Pre-dispatch IPv6-to-IPv4 TLS fallback merged (`602b6037`); fresh Authentic Shelter lineage `m15-terra-shelter-445` passed Gate 1 and Gate 2, reaching Day 2 (`25.182` game-h, alive, `0` `503`s)

## At a glance

1. **`#1722` (`#164`, `$0`, [PR #1725](https://github.com/CVX-Hull/enactive/pull/1725), merged `602b6037`) — Pre-dispatch IPv6-to-IPv4 TLS fallback shipped before live play:**
   - `tools/spend_broker.py` now preserves all resolved address candidates across Happy Eyeballs TCP winners, retries remaining candidates on TLS timeout or non-certificate `OSError` under a bounded per-attempt budget (`TLS_HANDSHAKE_TIMEOUT = 3.0 s`, capped to `min(route.tls_handshake_timeout, remaining_total / 2.0)` while fallbacks remain inside the shared `10.0 s` connect deadline), deprioritizes TLS-failed families behind untried families, fails fast on `ssl.SSLCertVerificationError`, centralizes pre-dispatch cancel/EOF/closing handling at `_dispatch()` (`402 broker-revoked`, neutral EOF, `402 broker-closing` — zero breaker penalty), and records lossless `last_tcp_error` + `tls_fallbacks` diagnostics and correlated `tls-fallback` / `tls-fallback-succeeded` events.
   - Across `s01`–`s04` (`4,191` total holds: `3,373` player, `818` curator; `4,187` settled HTTP `200`, `4` released `$0.00` `deadline-before-dispatch`), all four live stalls walked all four resolved candidates (`ipv6` `3,005–3,010 ms` → `ipv4` `3,003–3,010 ms` → `ipv6` `1,986–1,995 ms` → `ipv4`) inside `10.0 s`, with **`0` `503 rate-breaker-open`**, **`0` `above_hold`**, and **`0` unresolved exposure** (`rate_breaker` closed throughout). Because all four stalls timed out across both families during those transient windows, **`0` single-family live recoveries (`tls-fallback-succeeded`) were observed** (`settled holds with tls_fallbacks: 0`).
2. **`#1723` (`#445`) — Gate 1 (`s01`–`s02`) and Gate 2 (`s03`–`s04`) passed across `3/3` clean Resumes on frozen `openai/gpt-6.1-terra` Medium (`auth-m15-terra-shelter-445` revoked):**
   - **Per-sitting receipt spend, attempt counts, and wall seconds live solely in [`data/evaluation/runs.jsonl`](../../data/evaluation/runs.jsonl)**; evaluator metrics (`core=6`, `binding=cdda:3`) live in [`data/evaluation/run-metrics.jsonl`](../../data/evaluation/run-metrics.jsonl). All four admissions ran with `--commitment-stop-usd 10.5`, unchanged [`docs/player-guide.md`](../player-guide.md), zero gameplay hints, and non-fullscreen windowing, and all four ended `orderly_stop` (`pause: false`, `reason: null`, all four custody flags `true`, `wal_bytes: 0`, normal status-`0` Quit-EOF collected, `100%` curator drain to `v95`, `0` silent plan drops across `213` commits, and `4/4` live `spectator-probe/2` `ok: true` with `bleed_pixels: 0`).
   - **Gate 1 (`s01`–`s02`) passed:** Cleo Weller crafted a wooden club (`p1`), boiled clean water (`p3`, `p8` `done`: `4` hot clean water at `v76`, expanding to carried bags of `3` and `7` clean water by `v112`), stocked protein rations (`p9` `done`), and surveyed a silo ladder (`p13` opened in `s02`, closed in `s03`).
   - **Gate 2 (`s03`–`s04`) passed (Day 2 `>24 h` replenishment, alive):** `s03` looted a hunting lodge (level-1-boiling teapot, glass bottle, food), boiled `2` more toilet-water portions (`p16`), read manuals, and slept overnight in a forest-approach cabin bed with drawn curtains (`v145`, woke `2:51 AM` Spring day 62; `6` long activities totaling `14.49 h`). `s04` looted a foldable wood stove (`v158`), deployed and lit it beside a water pump, boiled clean water into the glass bottle, extinguished and recovered the stove (`p33` `done`, `v161`), operated a campground 4x4 (`p39`, `p41`), and started, reversed, turned, and rode a campsite motorcycle (`p46`, `32%` fuel at stop). `evaluate-lineage` returned `lineage.day_check.passed: true` (`24.012 h` at `s04` `seq 265`, `0` deaths), total **`25.182` game-h (`90,654` s, `3,041` decisions, `29.81` s/decision, `14.755 h` / `58.6%` long activities)**, `3/3` zero clock gaps (`gap_seconds: 0`, `rewound: false`), `3/3` exact drained publication carry (`v22`, `v47`, `v71` → `v95`), and `same_identity: "unknown"` on all three boundaries (frame-reader limit).
   - **Cross-Resume `E1` payoffs verified:** Three plan IDs opened in an earlier sitting closed `done` in the next (`p13` carried verbatim: `s02/v94` → `s03/v97`, silo ladder survey; `p3` refined in place: `s01/v4` water/provisions → `s02/v76` clean-water batch; `p33` refined in place: `s03/v152` northern field scouting → `s04/v161` portable wood stove boiling), and two (`p4`: `s01` → `s02`; `p15`: `s03` → `s04`) were cleanly dropped without silent drops.
3. **Honest disclosure — `Marksville` reset-folder reuse:**
   - When Cary Acuna died in Milestone `#14` (`2026-12-30T01:00:09`), CDDA's default `DELETE_WORLD=reset` left the empty reset directory `.runtime/user/save/Marksville/` (`mods.json`, `world_timestamp.json`, `worldoptions.json` rewritten at `01:00`) while preserving Cary's records in `.runtime/user/graveyard/2026-12-30T01-00-09/`, `.runtime/user/memorial/Marksville/`, `.runtime/user/achievements/Cary Acuna-...`, and sealed `m14-terra-445-1297cd99-s05`. Because that empty directory was not moved outside `.runtime/user/save/` before launch, CDDA reused the folder name `Marksville` when creating fresh survivor **`Cleo Weller`** in a freshly generated `Atkinson` overmap with empty opening knowledge (`version: null`, `0` facts, `0` articles) and zero Cary state. `.runtime/user/save/Marksville/` now holds live Cleo Weller and is preserved intact.
4. **Final `v95` bleed screen & `#1690` readiness:**
   - Unrelated-world `published()` export of final drained `v95` (`197` facts, `27` articles, `3` archived restated records) had **`0` listed proper-name hits** across `15` terms (`Marksville`, `Cleo`, `Weller`, `Atkinson`, `Burt`, `Cary`, `Acuna`, `Killingly`, `Cindy`, `A-23`, `B-19`, `m15-terra`, `m14-terra`, `shelter-445`, `terra-445`) in facts, articles, and archive prose.
   - A **heuristic regex screen** (not a manual prose audit like [`#1718`](2026-12-30-marksville-death-504-attribution-and-v68-bleed-1717-1718-1719.md)) flagged `89/197` facts (`clock_px: 1` `held-zipper-bag-toilet-water-fill` at `(620, 199)`, `spatial: 23`, `snapshot: 59`, `episode: 11`; `108/197` unmatched) and `13/27` articles (`clock_px: 0`, `spatial: 3`, `snapshot: 9`, `episode: 1`; `14/27` unmatched). The corpus now covers Day 1→Day 2 boiling, portable stove, overnight bed sleep, silo ladders, and vehicles — sufficient to justify asking the owner whether to authorize a separate `#1690` vetting-and-transfer leaf once `#1718`'s criteria filter the flagged non-name bleed. `#1690` remains parked pending explicit owner cross-world reuse approval.
5. **Spend summary (against the `$200.00` standing cumulative ceiling):**
   - Revoked `auth-m15-terra-shelter-445` (`$45` limit, `$12` finish reserve, `finish_spent_or_held: $0.15281025`, `active_holds: 0`, `unresolved_exposure: $0.00`) settled `$15.32920435` player + `$4.2712907` curator = **`$19.60049505`**.
   - Cumulative standing API spend across Milestone `#14` (`$13.721244975`) + Milestone `#15` (`$19.60049505`) = **`$33.321740025 / $200.00`** (`16.66%` used; **`$166.678259975` remaining**, `$0.00` unresolved exposure).

**Not shown.** Single-family live TLS recovery (`tls-fallback-succeeded`) was not observed during `s01`–`s04` (all four stalls timed out on both IPv6 and IPv4); `same_identity` on the three Resume boundaries remains `"unknown"` due to the frame-reader identity gap; `v95` received only a heuristic regex bleed screen, not a manual prose audit or live cross-world transfer run; and multi-lineage repeatability or seven-day default-stat survival remains unqualified.

## `#1722` — Live broker TLS-fallback observations (`auth-m15-terra-shelter-445`)

All `4` released holds occurred before HTTP dispatch (`release: "deadline-before-dispatch"`, `state: "released"`, `settled_usd: "0"`). Each walked all four resolved candidates (`ipv6` `3,005–3,010 ms` → `ipv4` `3,003–3,010 ms` → `ipv6` `1,986–1,995 ms` → `ipv4`) inside the `10.0 s` connect deadline.

| Sitting / lane / actor | Request → Recovery | `elapsed_ms` | `tls_fallbacks` (all `TimeoutError`, `phase: "tls"`) | Recovery & logical time |
| --- | --- | ---: | --- | --- |
| `s02` curator (`actor-1-325-364-c28132b4`) | `request-5` → `request-6` | `10,011` | `ipv6 3005`, `ipv4 3010`, `ipv6 1992` | HTTP `200` in `4.29 s` (`15.33 s` logical; `11.04 s` start→retry) |
| `s02` player (`actor-1`) | `request-399` → `request-400` | `10,010` | `ipv6 3010`, `ipv4 3005`, `ipv6 1995` | HTTP `200` in `5.28 s` (`16.23 s` logical; `10.95 s` start→retry) |
| `s03` player (`actor-1`) | `request-865`, `866` → `request-867` | `10,001` / `10,002` | `ipv6 3005`, `ipv4 3008`, `ipv6 1986`; `ipv6 3006`, `ipv4 3003`, `ipv6 1991` | HTTP `200` in `2.97 s` (`25.68 s` logical; `0.882 s` / `1.810 s` backoffs) |

Separately, `s03` player `request-871` logged `aborted: "client-disconnect"` with HTTP `200` (settled `$0.00419955`). Both route breakers remained closed (`open_until_wall: 0.0`, `consecutive_opens: 0`; `curator:curator:flex` `1` failure wall, `player:player:default` `2` failure walls). `above_hold` count is `0`; `settled holds with tls_fallbacks` is `0`.

## `#1723` — Full `m15-terra-shelter-445` lineage summary (`s01`–`s04`, `602b6037`)

Per-sitting receipt spend, attempt counts, and wall seconds live solely in [`data/evaluation/runs.jsonl`](../../data/evaluation/runs.jsonl); headline evaluator metrics (`core=6`, `binding=cdda:3`) live in [`data/evaluation/run-metrics.jsonl`](../../data/evaluation/run-metrics.jsonl).

| Sitting | End | Game h | Decisions | Routine s/dec | Long activities | Out-of-play / UI | Frame loops | `$/decision` | Plan commits (`omitted`) | Curator drain (`op_seq`) & `v` | `spectator-probe/2` window (UTC) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| `m15-terra-shelter-445-s01` | `orderly_stop` | 0.63 | 652 | 3.0 | 0 · 0.00 h | 41% / 37% | 0 | `$0.0048` | `40` (`0`) | `drained` `653/653`, `v22` | `07:21:19.8Z`–`07:21:23.0Z` (`ok`, `9` colors) |
| `m15-terra-shelter-445-s02` | `orderly_stop` | 3.71 | 785 | 1.0 | 1 · 0.27 h | 53% / 40% | 0 | `$0.0051` | `55` (`0`) | `drained` `786/786`, `v47` | `08:24:45.5Z`–`08:24:50.8Z` (`ok`, `13` colors) |
| `m15-terra-shelter-445-s03` | `orderly_stop` | 17.96 | 821 | 2.5 | 6 · 14.49 h | 48% / 40% | 0 | `$0.0050` | `59` (`0`) | `drained` `822/822`, `v71` | `09:39:58.5Z`–`09:40:03.5Z` (`ok`, `11` colors) |
| `m15-terra-shelter-445-s04` | `orderly_stop` | 2.88 | 783 | 3.0 | 0 · 0.00 h | 51% / 43% | 0 | `$0.0052` | `59` (`0`) | `drained` `784/784`, `v95` | `10:59:06.9Z`–`10:59:12.0Z` (`ok`, `64` colors) |

Curator poll counts (`polls.jsonl`, `0` unexamined ops, `0` unconfirmed ops on all four): `s01`: `180` (`164` `below_threshold`, `15` `regular`, `1` `ended_tail`); `s02`: `208` (`188`, `19`, `1`); `s03`: `229` (`208`, `20`, `1`); `s04`: `230` (`210`, `19`, `1`). All four Quit-EOF operations collected cleanly (`op_seq`: `654`, `787`, `823`, `785`; `native_exit_zero: true`).

## `v95` unrelated-world bleed heuristic screen (supporting `#1690` decision)

Exported with `tools.knowledge_export --world __unrelated_audit_world__ --lineage __unrelated_audit_lineage__ --version v95` (`197` facts, `27` articles, `3` archived restated records). Prose fields scanned: `id`, `title`, `subject`, `when`, `text`, `lead`, `body[*].text`. Exact IDs and `evaluate-lineage` output are sealed in `m15-terra-shelter-445-602b6037-review`.

| Corpus slice | Proper-name hits (`15` terms) | `clock_px` | `spatial` | `snapshot` | `episode` | Any heuristic hit | Unmatched |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Facts (`197`) | `0` | `1` | `23` | `59` | `11` | `89` | `108` |
| Articles (`27`) | `0` | `0` | `3` | `9` | `1` | `13` | `14` |
| Archive (`3`) | `0` | — | — | — | — | — | — |

Representative transferable additions beyond `Marksville` `v68`: `clean-water-boiling-recipe-requirements`, `resume-in-progress-clean-water-batch`, `seven-clean-water-batch-fire-interruption`, `small-tin-can-boiling-and-pocket`, `teapot-boiling-quality`, `water-pump-fills-teapot-cold-water`, `portable-stove-splintered-wood-matchbook-fire`, `bed-sleep-confirmation-and-alarm`, `trouble-sleeping-continue-to-sleep`, `silo-ladder-two-level-descent-control`, `vehicle-action-menu-enter-inspection`, and `vehicle-controls-start-and-stop-engine`.

## Evidence packs

Sealed in [the evidence index](../../data/evidence/index.json):
- Sessions: `m15-terra-shelter-445-602b6037-s01`, `m15-terra-shelter-445-602b6037-s02`, `m15-terra-shelter-445-602b6037-s03`, `m15-terra-shelter-445-602b6037-s04`
- Review pack: `m15-terra-shelter-445-602b6037-review` (revoked `auth/ledger.sqlite3`, drained `v95` `knowledge/`, `probes/s0{1..4}-probe.json`, `audit/evaluate-lineage.json`, `audit/v95-bleed-audit.json`)
- Q4 pack: `m15-terra-shelter-445-q4-review`
