---
owner: lead
status: historical
kind: measurement
date: '2026-11-30'
scope: 'Dated Antigravity CLI 1.5.20 model availability snapshots (2026-12-01T00:15Z and 00:43Z), raw fetch of Antigravity models and 1 December 2026 Gemini API list prices, and included-quota native role probes for issue #1011; operator-confirmed paid overflow off and $0 incremental spend, no game launch or input'
---

# Antigravity availability, native role probes, and Gemini API pricing refresh (`#1011`)

## At a glance

- **Antigravity CLI availability transition (`agy models` on CLI `1.5.20`):** Two snapshots on `2026-11-30` EST (`2026-12-01` UTC) captured the retirement transition directly. At `00:15Z` (`19:15 EST`), `agy models` returned `27` selectors including `gemini-4-argon-{low,medium,high}`, `gemini-3.8-flash-{low,medium,high}`, and `gpt-oss-120b-medium`. At `00:43Z` (`19:43 EST`), `agy models` returned **`20` selectors** with all seven of those selectors removed. Only `gemini-pro-orchestrator-argon` (`Orchestrator (Argon)`) remained listed among Argon-named entries (availability recheck kept open). Confirmed unavailable Antigravity routes (**Gemini 4 Argon**, **Gemini 3.8 Flash**, and **GPT-OSS 120B**) are removed from current Antigravity routing/cost tables while preserving historical evidence and coverage.
- **Antigravity docs plan restrictions (raw fetch of [`antigravity.google/docs/models`](https://antigravity.google/docs/models), `2026-12-01T00:18Z`, `206,103` bytes):** The docs page no longer lists `GPT-OSS 120B`, `Claude 4.6`, or the 30 November retirement notice. It lists `Gemini 4 Argon` and `Gemini 3.8 Flash` as **Enterprise-only** (`❌` on Free/Plus, Google AI Pro, and Google AI Ultra; `✅` on Enterprise only), matching their removal from this consumer account's live `agy models` listing at `00:43Z`.
- **1 December 2026 standard Gemini API list prices (raw fetch of [`aistudio.google.com/docs/pricing`](https://aistudio.google.com/docs/pricing), `2026-12-01T00:18Z`, `118,375` bytes):** **Gemini 4 Carbon** and **Gemini 4 Argon** both transition from `$2.00 / $10.00` (`$0.10` cached input) through 30 November 2026 to **`$4.00` input / `$20.00` output / `$0.20` cached input per million tokens** starting 1 December 2026—matching Claude Opus 5.5's `$4 / $20` list price. Argon's API repricing is recorded independently of its removal from consumer Antigravity. Gemini 4 Neon (`$3.00 / $15.00`), Gemini 4 Hydrogen (`$1.50 / $7.50`), and Gemini 3.8 Flash (`$0.75 / $3.75` through 31 December 2026; `$1.50 / $7.50` matching Hydrogen starting 1 January 2027) are unchanged.
- **Native Antigravity role starts (`agy --agent <role>`, operator-confirmed included quota with paid overflow off and `$0` incremental spend):** All four tracked wrappers under `.agents/agents/` (`locator` with `flash_lite`; `explorer`, `reviewer`, `worker` with `pro`) were discovered by `agy agents` from the main checkout and completed their probes (`4/4` `status: SUCCESS`, `22.0`–`57.9 s`, `git status` clean before and after). Every start warned that `--mode auto` is unavailable for this account and fell back to default mode. Structured CLI output (`--output-format json` and `stream-json`) emits no served-model identifier, and `--log-file` logs only the CLI's startup override (`label="Gemini 4 Neon (High)"`) across all four roles. This verifies four successful native starts; exact server-side `flash_lite` vs. `pro` served-model resolution remains explicitly open pending provider-reported model IDs.
- **Passthrough and controls:** [`.agents/delegates.json`](../../.agents/delegates.json) (`delegates/4`) passes `{model}` and `{effort}` through unchanged. No standing check or gate is added ([`R-CONTROL-BLOAT`](../risks.md)).
- **Owner decision needed:** None (all four native starts succeeded and no required active route broke).

[Issue #1011](https://github.com/CVX-Hull/enactive/issues/1011) · [Model-tier evidence outcome (#987)](https://github.com/CVX-Hull/enactive/issues/987) · [Model routing](../operations/model-routing.md) · [Delegate profiles](../operations/delegate-profiles.md) · [26 November evidence re-read](2026-11-26-coding-agent-model-evidence-reread.md)

## Live `agy models` transition (`2026-12-01T00:15Z` → `00:43Z`, CLI `1.5.20`)

Observed commands on the main checkout (`git status -sb` clean before and after):

```text
$ agy --version
1.5.20

$ agy agents
Available agents:
explorer
locator
reviewer
worker
```

At `2026-12-01T00:15Z` (`2026-11-30 19:15 EST`), `agy models` returned `27` selectors, including `gemini-4-argon-{low,medium,high}`, `gemini-3.8-flash-{low,medium,high}`, and `gpt-oss-120b-medium`. At `2026-12-01T00:43Z` (`2026-11-30 19:43 EST`), `agy models` returned the `20` selectors verbatim below (with all `7` Argon, Gemini 3.8 Flash, and GPT-OSS 120B selectors removed):

```text
gemini-4-neon-high             Gemini 4 Neon (High)
gemini-4-neon-xhigh            Gemini 4 Neon (XHigh)
gemini-4-neon-medium           Gemini 4 Neon (Medium)
gemini-4-neon-low              Gemini 4 Neon (Low)
gemini-4-carbon-medium         Gemini 4 Carbon (Medium)
gemini-4-carbon-high           Gemini 4 Carbon (High)
gemini-4-carbon-low            Gemini 4 Carbon (Low)
gemini-4-hydrogen-high         Gemini 4 Hydrogen (High)
gemini-4-hydrogen-xhigh        Gemini 4 Hydrogen (XHigh)
gemini-4-hydrogen-medium       Gemini 4 Hydrogen (Medium)
gemini-4-hydrogen-low          Gemini 4 Hydrogen (Low)
gemini-pro-orchestrator-neon   Orchestrator (Neon)
gemini-pro-orchestrator        Orchestrator (Carbon)
gemini-pro-orchestrator-argon  Orchestrator (Argon)
claude-opus-5-5-low            Claude Opus 5.5 (Low)
claude-opus-5-5-medium         Claude Opus 5.5 (Medium)
claude-opus-5-5-high           Claude Opus 5.5 (High)
claude-sonnet-5-5-low          Claude Sonnet 5.5 (Low)
claude-sonnet-5-5-medium       Claude Sonnet 5.5 (Medium)
claude-sonnet-5-5-high         Claude Sonnet 5.5 (High)
```

| Model family | `00:15Z` count | `00:43Z` count | Docs page (`00:18Z`) | Disposition |
| --- | ---: | ---: | --- | --- |
| `gemini-4-neon` | `4` | `4` | Paid Pro, Ultra, Enterprise | Active |
| `gemini-4-carbon` | `3` | `3` | Paid Pro, Ultra, Enterprise | Active |
| `gemini-4-hydrogen` | `4` | `4` | Free/Plus, Pro, Ultra, Enterprise | Active |
| `gemini-pro-orchestrator*` | `3` | `3` | Paid Pro, Ultra, Enterprise (`-argon` still listed in CLI) | Active; `Orchestrator (Argon)` availability recheck stays open |
| `claude-opus-5-5` / `claude-sonnet-5-5` | `6` | `6` | Paid Pro, Ultra, Enterprise | Active |
| `gemini-4-argon` | `3` | `0` | Enterprise-only (`❌ ❌ ❌ ✅`) | Confirmed unavailable on this account; removed from current Antigravity tables |
| `gemini-3.8-flash` | `3` | `0` | Enterprise-only (`❌ ❌ ❌ ✅`) | Confirmed unavailable on this account; removed from current Antigravity tables |
| `gpt-oss-120b-medium` | `1` | `0` | Absent from docs page | Confirmed unavailable on this account; removed from current Antigravity tables |
| **Total** | **`27`** | **`20`** | — | **7 selectors removed** |

## Standard Gemini API list prices (`2026-12-01T00:18Z`)

Raw fetch of `https://aistudio.google.com/docs/pricing` (`118,375` bytes), Standard Paid Tier per million tokens in USD:

| Model | Input | Output (incl. thinking) | Context caching | Effective date note |
| --- | ---: | ---: | ---: | --- |
| `gemini-4-carbon` | `$4.00` | `$20.00` | `$0.20` | `$2.00 / $10.00 / $0.10` through 30 Nov 2026; `$4.00 / $20.00 / $0.20` starting 1 Dec 2026 (matches Claude Opus 5.5) |
| `gemini-4-argon` | `$4.00` | `$20.00` | `$0.20` | `$2.00 / $10.00 / $0.10` through 30 Nov 2026; `$4.00 / $20.00 / $0.20` starting 1 Dec 2026 (independent of Antigravity availability) |
| `gemini-4-neon` | `$3.00` | `$15.00` | `$0.15` | Unchanged |
| `gemini-4-hydrogen` | `$1.50` | `$7.50` | `$0.075` | Unchanged |
| `gemini-3.8-flash` | `$0.75` | `$3.75` | `$0.075` | Through 31 Dec 2026; `$1.50 / $7.50 / $0.15` (matching Hydrogen) starting 1 Jan 2027 |

## Native Antigravity role starts

Each tracked wrapper under `.agents/agents/` ran once from the main checkout under operator-confirmed included subscription quota with paid overflow off (`$0` incremental spend, no provider key in shell): `agy --agent <role> --mode auto --output-format json -p …`, followed by a `--log-file` startup check on each role:

| Role | Wrapper `model` | Acceptance case | Status | Wall time | Tokens (`in / out / cache_read`) | Startup log override / served model |
| --- | --- | --- | --- | ---: | --- | --- |
| `locator` | `flash_lite` | 3 repository lookups (`uncoveredHighMark`, `R-CONTROL-BLOAT`, absent `NonExistentFooBar`) | `SUCCESS` (`3/3` exact) | `22.0 s` | `15,291 / 1,836 / 22,391` | JSON omits model; `--log-file` logs `label="Gemini 4 Neon (High)"` |
| `explorer` | `pro` | Cited synthesis of `tools/delegate.py` accidental-edit detection and `--owned-paths` | `SUCCESS` (verified) | `57.9 s` | `22,032 / 7,034 / 22,839` | JSON omits model; `--log-file` logs `label="Gemini 4 Neon (High)"` |
| `reviewer` | `pro` | Read-only check of commit `29c60e90` and `#1090` record front matter / `tools/documents.py` | `SUCCESS` (verified) | `41.7 s` | `36,031 / 3,084 / 91,278` | JSON omits model; `--log-file` logs `label="Gemini 4 Neon (High)"` |
| `worker` | `pro` | Bounded 5-line script write + `.venv/bin/python` execution in isolated scratch (`--add-dir`) | `SUCCESS` (`worker-probe-ok`, main clean) | `34.1 s` | `28,387 / 2,754 / 73,868` | JSON omits model; `--log-file` logs `label="Gemini 4 Neon (High)"` |

- **Observed CLI behavior and limits:** Every `--mode auto` start printed `warning: --mode auto is not available for this account; continuing in the default mode.` to stderr. Neither `--output-format json` nor `--output-format stream-json` emitted a server-reported model identifier; `--log-file` logged only the CLI's default `Gemini 4 Neon (High)` startup override across all four native wrappers. All four starts completed accurately with working shell and file tools and clean repository state before and after, while exact server-side resolution of `flash_lite` and `pro` stays open pending provider-reported model IDs.
- **Remaining open items:** Recheck `gemini-pro-orchestrator-argon` (`Orchestrator (Argon)`) if Orchestrator routing is later used, and verify `flash_lite` / `pro` served-model IDs if a future Antigravity CLI version emits them in structured output.
