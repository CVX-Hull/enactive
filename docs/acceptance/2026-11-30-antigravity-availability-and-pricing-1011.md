---
owner: lead
status: historical
kind: measurement
date: '2026-11-30'
scope: 'Post-boundary Antigravity CLI 1.5.20 model availability listing, raw fetch of Antigravity models and Gemini API 1 December 2026 list prices, and included-quota native role acceptance probes for issue #1011; $0 provider spend, paid overflow off, no game launch or input'
---

# Antigravity availability, native role probes, and Gemini API pricing refresh (`#1011`)

## At a glance

- **Antigravity CLI availability (`agy models` on CLI `1.5.20`, checked `2026-11-30` EST / `2026-12-01T00:15Z`):** All three models scheduled to leave on 30 November 2026—**Gemini 4 Argon**, **Gemini 3.8 Flash**, and **GPT-OSS 120B** (`gpt-oss-120b-medium`)—are **still listed** in live `agy models` (`26` selectors total). A raw fetch of [`antigravity.google/docs/models`](https://antigravity.google/docs/models) (`2026-12-01T00:18Z`) no longer lists `GPT-OSS 120B`, `Claude 4.6`, or the 30 November retirement notice, while still listing `Gemini 4 Argon` and `Gemini 3.8 Flash`. Because none of the three tracked CLI selectors is confirmed unavailable yet, no current Antigravity route is removed and the availability recheck remains explicitly open.
- **1 December 2026 standard Gemini API list prices (raw fetch of [`aistudio.google.com/docs/pricing`](https://aistudio.google.com/docs/pricing), `2026-12-01T00:18Z`):** **Gemini 4 Carbon** and **Gemini 4 Argon** both transition from `$2.00 / $10.00` (`$0.10` cached input) through 30 November 2026 to **`$4.00` input / `$20.00` output / `$0.20` cached input per million tokens** starting 1 December 2026—matching Claude Opus 5.5's `$4 / $20` list price. Argon's API repricing is recorded independently of its Antigravity availability. Gemini 4 Neon (`$3.00 / $15.00`), Gemini 4 Hydrogen (`$1.50 / $7.50`), and Gemini 3.8 Flash (`$0.75 / $3.75` through 31 December 2026; `$1.50 / $7.50` starting 1 January 2027) are unchanged.
- **Native Antigravity role probes (`agy --agent <role>`, included quota only, paid overflow off):** All four tracked wrappers under `.agents/agents/` (`locator` with `flash_lite`; `explorer`, `reviewer`, `worker` with `pro`) were discovered by `agy agents` from the main checkout and passed their acceptance probes (`4/4` `status: SUCCESS`, `22.0`–`57.9 s`, zero unintended repository edits, zero broken defaults). Structured CLI output (`--output-format json` and `stream-json`) emits no served-model field, `--mode auto` warns that auto mode is unavailable for this account and falls back to the default mode, and `--log-file` logs `Propagating selected model override to backend: label="Gemini 4 Neon (High)"` at startup for all four roles—so distinct server-side resolution of `flash_lite` vs. `pro` cannot be confirmed from CLI output alone.
- **Passthrough and controls:** [`.agents/delegates.json`](../../.agents/delegates.json) (`delegates/4`) passes `{model}` and `{effort}` through unchanged. No standing check or gate is added ([`R-CONTROL-BLOAT`](../risks.md)).
- **Owner decision needed:** None (zero confirmed breaks in an active default or required route).

[Issue #1011](https://github.com/CVX-Hull/enactive/issues/1011) · [Parent #987](https://github.com/CVX-Hull/enactive/issues/987) · [Model routing](../operations/model-routing.md) · [Delegate profiles](../operations/delegate-profiles.md) · [26 November evidence re-read](2026-11-26-coding-agent-model-evidence-reread.md)

## Live `agy models` listing (`2026-12-01T00:15Z`, Antigravity CLI `1.5.20`)

Observed command: `agy --version && agy agents` (`1.5.20`; agents: `explorer`, `locator`, `reviewer`, `worker`) and `agy models` (`26` entries):

| Selector | Label | Retirement status at check |
| --- | --- | --- |
| `gemini-4-neon-{low,medium,high,xhigh}` | Gemini 4 Neon (Low / Medium / High / XHigh) | Active |
| `gemini-4-carbon-{low,medium,high}` | Gemini 4 Carbon (Low / Medium / High) | Active |
| `gemini-4-argon-{low,medium,high}` | Gemini 4 Argon (Low / Medium / High) | Scheduled 30 Nov; still listed in `agy models` and docs page (recheck open) |
| `gemini-4-hydrogen-{low,medium,high,xhigh}` | Gemini 4 Hydrogen (Low / Medium / High / XHigh) | Active |
| `gemini-pro-orchestrator{-neon,,-argon}` | Orchestrator (Neon / Carbon / Argon) | Active |
| `gemini-3.8-flash-{low,medium,high}` | Gemini 3.8 Flash (Low / Medium / High) | Scheduled 30 Nov; still listed in `agy models` and docs page (recheck open) |
| `claude-opus-5-5-{low,medium,high}` | Claude Opus 5.5 (Low / Medium / High) | Active |
| `claude-sonnet-5-5-{low,medium,high}` | Claude Sonnet 5.5 (Low / Medium / High) | Active |
| `gpt-oss-120b-medium` | GPT-OSS 120B (Medium) | Scheduled 30 Nov; absent from docs page, still listed in `agy models` (recheck open) |

- **Raw docs fetch (`2026-12-01T00:18Z`):** `curl -fsSL https://antigravity.google/docs/models` (`205,774` bytes) contains zero occurrences of `GPT-OSS`, `Claude 4.6`, or the `"leaving on November 30, 2026"` text recorded on 26 November, and still lists `Gemini 4 Argon` and `Gemini 3.8 Flash` alongside the Gemini 4 and Claude 5.5 entries.

## Standard Gemini API list prices (`2026-12-01T00:18Z`)

Raw fetch of `https://aistudio.google.com/docs/pricing` (`118,360` bytes), Standard Paid Tier per million tokens in USD:

| Model | Input | Output (incl. thinking) | Context caching | Effective date note |
| --- | ---: | ---: | ---: | --- |
| `gemini-4-carbon` | `$4.00` | `$20.00` | `$0.20` | `$2.00 / $10.00 / $0.10` through 30 Nov 2026; `$4.00 / $20.00 / $0.20` starting 1 Dec 2026 (matches Claude Opus 5.5) |
| `gemini-4-argon` | `$4.00` | `$20.00` | `$0.20` | `$2.00 / $10.00 / $0.10` through 30 Nov 2026; `$4.00 / $20.00 / $0.20` starting 1 Dec 2026 (independent of Antigravity availability) |
| `gemini-4-neon` | `$3.00` | `$15.00` | `$0.15` | Unchanged |
| `gemini-4-hydrogen` | `$1.50` | `$7.50` | `$0.075` | Unchanged |
| `gemini-3.8-flash` | `$0.75` | `$3.75` | `$0.075` | Through 31 Dec 2026; `$1.50 / $7.50 / $0.15` starting 1 Jan 2027 (unchanged) |

## Native Antigravity role acceptance probes

Each tracked wrapper under `.agents/agents/` ran once from the main checkout under included subscription quota with paid overflow off (`agy --agent <role> --mode auto --output-format json -p …`), followed by a `--log-file` startup check on each role:

| Role | Wrapper `model` | Acceptance case | Status | Wall time | Tokens (`in / out / cache_read`) | Startup log override / served model |
| --- | --- | --- | --- | ---: | --- | --- |
| `locator` | `flash_lite` | 3 repository lookups (`uncoveredHighMark`, `R-CONTROL-BLOAT`, absent `NonExistentFooBar`) | `SUCCESS` (`3/3` exact) | `22.0 s` | `15,291 / 1,836 / 22,391` | JSON omits model; `--log-file` logs `label="Gemini 4 Neon (High)"` |
| `explorer` | `pro` | Cited synthesis of `tools/delegate.py` accidental-edit detection and `--owned-paths` | `SUCCESS` (verified) | `57.9 s` | `22,032 / 7,034 / 22,839` | JSON omits model; `--log-file` logs `label="Gemini 4 Neon (High)"` |
| `reviewer` | `pro` | Read-only check of commit `29c60e90` and `#1090` record front matter / `tools/documents.py` | `SUCCESS` (verified) | `41.7 s` | `36,031 / 3,084 / 91,278` | JSON omits model; `--log-file` logs `label="Gemini 4 Neon (High)"` |
| `worker` | `pro` | Bounded 5-line script write + `.venv/bin/python` execution in isolated scratch (`--add-dir`) | `SUCCESS` (`worker-probe-ok`, main clean) | `34.1 s` | `28,387 / 2,754 / 73,868` | JSON omits model; `--log-file` logs `label="Gemini 4 Neon (High)"` |

- **Observed CLI warnings and limits:** Every `--mode auto` start printed `warning: --mode auto is not available for this account; continuing in the default mode.` to stderr. Neither `--output-format json` nor `--output-format stream-json` emitted a server-reported model identifier; `--log-file` showed the CLI propagating its default `Gemini 4 Neon (High)` override at startup for all four native wrappers. All four roles executed shell commands cleanly and passed without error, so no active default or required route is broken.
- **Limits:** Availability reflects the moment of check (`2026-12-01T00:15Z`, still late evening 30 November EST); if Google removes `gemini-4-argon`, `gemini-3.8-flash`, or `gpt-oss-120b-medium` after US-Pacific end-of-day, a follow-up check removes confirmed unavailable entries. Neither `agy` JSON output nor the CLI log confirms whether the server overrides `flash_lite` differently from `pro` inside agent execution.
