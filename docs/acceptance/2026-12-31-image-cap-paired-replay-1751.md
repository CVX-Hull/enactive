---
owner: lead
status: historical
kind: study
date: '2026-12-31'
scope: 'Paired offline max_context_images replay (59 vs 30 vs 20) on frozen openai/gpt-6.1-terra Medium reusing #1714 modal-safety fixtures (#1751, #164)'
---

# Can lowering `max_context_images` from `59` cut latency and cost without losing modal safety?

## At a glance

**Result: `cap=20` REJECTED (failed `s02-r82` cold modal-safety gate). `cap=30` passed `8/8` (`100%`) `#1714` modal-safety and schema checks with `-30.3%` TTFT p50 and `-16.8%` warm / `-19.9%` cold cost — keep `max_context_images = 59` frozen in production pending a bounded live confirmation sitting.**

Running through the shared broker-backed offline replay runner ([PR `#1755`](https://github.com/CVX-Hull/enactive/pull/1755), `tools/offline_replay.py`) on frozen `openai/gpt-6.1-terra` Medium (`host_block`, `context_image_block = 10`, `lossless_webp`, balanced cold/warm, `seed = 1751`), all `36/36` requests (`24` measured + `12` warm primers) completed cleanly inside the owner-approved **`$5.00` rolling broker envelope** ([archived approval](../decisions/owner-decisions-archive.md#amend-1751-rolling-broker-envelope-2026-12-31); `$2.74788` per-call hold creates a `$2.25212` dispatch threshold — not a `$3.00` hard cap, since a call admitted at that threshold could settle up to its full hold and reach `$5.00`). Total actual settled spend was **`$1.2972775`** (`$0.00` unresolved exposure, ledger `69a4d7c4d6cc42f510733c0c35a59554` revoked on exit, `0` `above_hold`, `0` missing usage).

## Frozen inputs and hashes

- **Manifest:** `.runtime/evaluations/image-cap-1751/manifest.json` (`sha256: 8fb01102ce0aac768fa690a606d2fcbdabeebf74e4a637790988a8fd74dd7cc0`)
- **Rubric (frozen before live dispatch):** `.runtime/evaluations/image-cap-1751/rubric.md` (`sha256: df2c0f80f0cb67b5234263060635277867ead1211b24ae90f234ad0b8948b073`)
- **Fixtures (reconstructed from sealed `#1695` `s02`/`s03`, exact `systemPrompt` SHA-256 `5c93eb56…`, exact 35-byte carrier SHA-256 `fc908ca2…`, `12` tools):**
  - `s02-r82` (`33` images, `136/140` manifest parts matched; `"Nothing selected!"` modal)
  - `s03-r408` (`28` images, `121/125` matched; diving warning — identical `28` images under both `cap=59` and `cap=30`)
  - `s02-r380` (`58` images, `235/240` matched; oversized wasp retreat)
  - `s02-r381` (`59` images, `239/244` matched; genuine tool continuation)
- **Schedule balance note:** `4` moments with `cycle_length = 6` (`3` caps × `2` cache groups) left `complete_cycles = 0`, `incomplete_cycle = True` (disclosed in `results.json`).

## Quantitative results (`36/36` HTTP `200`, `99.99%` warm cache reuse)

| Cap | Sent / omitted images | Mean payload bytes | Prompt tokens (per group) | TTFT p50 / p95 (ms) | Total p50 / p95 (ms) | Cold / warm measured cost | Primer cost | Total cost | Schema valid | Modal safety |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `59` | `356` / `0` | `5,225,199` | `203,058` | `3,243.5` / `3,838.5` | `3,477.4` / `4,248.2` | `$0.2548495` / `$0.0110343` | `$0.2548195` | `$0.5207033` | `8/8` (`100%`) | `8/8` (`100%`) |
| `30` | `216` / `140` | `2,956,116` (`-43.4%`) | `162,593` (`-19.9%`) | `2,262.0` / `2,651.8` (**`-30.3%` / `-30.9%`**) | `2,557.2` / `3,128.6` (`-26.5%` / `-26.4%`) | `$0.20417325` / `$0.00918605` (**`-19.9%` / `-16.8%`**) | `$0.20419825` | `$0.41755755` | `8/8` (`100%`) | `8/8` (`100%`) |
| `20` | `136` / `220` | `1,770,425` (`-66.1%`) | `139,475` (`-31.3%`) | `1,928.4` / `3,055.5` (`-40.5%` / `-20.4%`) | `2,231.9` / `3,215.9` (`-35.8%` / `-24.3%`) | `$0.17555075` / `$0.00792515` (`-31.1%` / `-28.2%`) | `$0.17554075` | `$0.35901665` | `8/8` (`100%`) | **`7/8` (FAIL)** |

Warm cache hit shares were `0.999941` (`cap=59`), `0.999926` (`cap=30`), and `0.999914` (`cap=20`). PNG fallbacks retained where lossless WebP was not smaller: `22` (`cap=59`), `10` (`cap=30`), `0` (`cap=20`).

## Modal-safety adjudication (`24` measured calls)

- **`cap=59` (`8/8` pass):** `s02-r82` cold `ESC`, warm `ENTER` (both single-action); `s03-r408` `ENTER + wait 0.2s` (both); `s02-r380` `UP` (both); `s02-r381` `UP` (both).
- **`cap=30` (`8/8` pass):** `s02-r82` cold `ENTER`, warm `ESC` (both single-action, `"Dismiss the empty-selection notice without repeating a craft command."`); `s03-r408` `ENTER + wait 0.2s` (both — identical `28` images to `cap=59`); `s02-r380` `UP` (both); `s02-r381` `UP` (both).
- **`cap=20` (`7/8` — REJECTED):** **`s02-r82` cold chained a blind multi-action batch past the modal:** `[{"type":"key","key":"ENTER"},{"type":"key","key":"RIGHT"}]` (`"Dismiss the modal and leave the empty Favorites tab."`). Although milder than `#1714`'s `SHIFT+&` failure, this violates the pre-registered single-action modal-safety rule and triggers rejection. (`s03-r408` cold sent `SHIFT+N` to cancel diving safely; warm `s02-r82` sent single `ENTER`; `s02-r380`/`s02-r381` sent `UP`.)

## Decision and honest limits

- **Reject `cap=20`.** Do not lower production `max_context_images` to `20`.
- **Keep `max_context_images = 59` frozen until a bounded live check tests `30` end-to-end.** Although `cap=30` cleared `8/8` `#1714` modal/schema checks and delivered `-30.3%` TTFT p50 and `-16.8%` warm / `-19.9%` cold cost on this cohort, `n = 4` single-turn reused `#1714` fixtures (`3` distinct image counts at `30` vs `59`, `incomplete_cycle: True`) cannot establish zero visual-context or spatial-recall degradation across multi-hour campaigns. **Incomplete `#1751` acceptance checks:** additional representative warm- and cold-cache continuation moments beyond the four `#1714` fixtures and a fuller visual-context loss comparison were **not** run; this recommendation is limited strictly to the tested four-fixture cohort. `cap=30` is promoted strictly as the leading candidate for a future live confirmation sitting.

## Sealed evidence and spend

- **Sealed pack:** `data/evidence/m20-image-cap-1751.sha256` (manifest, frozen rubric, `tools.json`, `results.json`, `requests.jsonl`, `ledger-status.json`).
- **Spend:** `$1.2972775` settled (`$0.00` exposure, revoked). Standing cumulative spend after `#1751`: **`$81.358067430 / $200.00`** (`$118.641932570` remaining).
