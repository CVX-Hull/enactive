---
owner: lead
status: historical
kind: measurement
date: '2026-12-18'
scope: 'Triggered Gemini Helium (2026-12-18) release, CLI-version (codex-cli 0.178.0, claude 2.1.341, agy 1.6.1), 23-selector agy models diff, non-interactive agy usage check, and 2/2 bounded $0.00 gemini-helium locator smoke probes for #987; included subscription quota only, zero game launches'
---

# Gemini Helium release, CLI selector check, and routing update (`#987`)

## At a glance

- **Trigger (`C-MODEL-EVIDENCE`, [keeping model routing current](../operations/model-routing.md#keeping-this-page-current)):** Google DeepMind launched **Gemini Helium (`gemini-helium`)** on `2026-12-18` as the successor to `gemini-4-hydrogen`, local CLIs updated to `codex-cli 0.178.0` and `agy 1.6.1` (`claude 2.1.341` unchanged), and `agy models` changed from `20` to **`23` active selectors** (`+4` `gemini-helium-{low,medium,high,xhigh}`, `-1` retired `gemini-pro-orchestrator-argon`).
- **Primary-source specifications & pricing (`2026-12-18`):** `gemini-helium` matches `gemini-4-hydrogen`'s API pricing at **`$1.50` input / `$7.50` output** per 1M tokens (`$0.075` implicit cache read; explicit caching unsupported; **`$0.75 / $3.75`** Batch & Flex with `$0.0375` cache read; `$2.70 / $13.50` Priority), with a **`1,048,576`-token** unified context window (`65,536` API default sync output / up to `1M` background), five API thinking levels (`minimal`, `low`, `medium`, `high` default, `xhigh`; four in Antigravity: `low`, `medium`, `high` default, `xhigh`), and native Computer Use (documented on Gemini API). It is live on the Gemini API (`gemini-helium`), Antigravity (`agy 1.6.1`), and OpenRouter (`google/gemini-helium`, including live `google-ai-studio/flex` at `$0.75 / $3.75` and `google/gemini-helium:batch`).
- **Local verification (`2026-12-18`, `$0.00` spend, `2/2` smoke probes passed):** `agy usage` now runs non-interactively in `agy 1.6.1` (reporting remaining Gemini and Claude/GPT weekly & 5-hour quota percentages). Two bounded `tools/delegate.py` `locator` probes on `gemini-helium` at `low` (`agy --mode auto -p`) succeeded in **`5 s`** (no-shell file read on `harness/contracts.py`) and **`6 s`** (read-only shell `git rev-parse --short HEAD` → `96036809`) with `0`-byte `stderr` and zero edits. Probe 2 reported `cached_input_tokens: 28,517 > input_tokens: 21,038`, showing that Antigravity `1.6.1` `usage.input_tokens` cannot be a superset containing all `cache_read_tokens` (exact accounting semantics remain undocumented in Antigravity headless CLI docs).
- **Routing outcome (strict evidence boundaries):** `Gemini Helium` is added to [model routing](../operations/model-routing.md), [delegate profiles](../operations/delegate-profiles.md), and [coding-agent hosts](../operations/coding-agents.md) as the faster Antigravity successor to `Gemini 4 Hydrogen` and a pool-balancing substitute for bounded check-backed implementation and cross-file synthesis (public figures cited; **local worker, reviewer, diagnosis, frame-reading, judging, and hand-back calibration remain unmeasured**). First-choice defaults (`gpt-6.2-sol`, `claude-opus-5-5`, `claude-sonnet-5-5`, `claude-haiku-5-5`, `gpt-6.1-terra`, `gemini-4-neon`) and `#1461` baseline gameplay/curator routes (`openai/gpt-6.1-terra`) do **not** move without local calibration or `C-SPEND` comparison, while **`gemini-helium` Flex (`$0.75 / $3.75`)** is noted as a concrete future `#1367` contingency candidate.

[Model-tier outcome (#987)](https://github.com/CVX-Hull/enactive/issues/987) · [12 December selector check](2026-12-12-cli-version-selector-check-987.md) · [Model routing](../operations/model-routing.md) · [Delegate profiles](../operations/delegate-profiles.md) · [Coding-agent hosts](../operations/coding-agents.md)

## Primary-source Gemini Helium specifications and benchmarks (`2026-12-18`)

Verified directly against primary pages on `2026-12-18`:
- Gemini API model reference: `https://ai.google.dev/gemini-api/docs/models/gemini-helium`
- Gemini API changelog (`2026-12-18` GA entry): `https://ai.google.dev/gemini-api/docs/changelog`
- Google DeepMind Model Card: `https://deepmind.google/models/model-cards/gemini-helium/`
- Antigravity model documentation: `https://antigravity.google/docs/models.md`
- Antigravity Helium announcement (`2026-12-18`): `https://antigravity.google/blog/gemini-helium-in-google-antigravity`
- OpenRouter live models & endpoints API (`2026-12-18`): `https://openrouter.ai/api/v1/models` and `https://openrouter.ai/api/v1/models/google/gemini-helium/endpoints` (`google/gemini-helium`, `google-ai-studio/flex`, `google/gemini-helium:batch`, `~google/gemini-helium-latest`)

### Pricing and API capabilities

| Tier / surface | Input (per 1M) | Output incl. thinking (per 1M) | Context cache read (per 1M) | Notes |
| --- | ---: | ---: | ---: | --- |
| Gemini API Standard & OpenRouter (`google/gemini-helium`) | `$1.50` | `$7.50` | `$0.075` | Implicit caching only (explicit caching unsupported); `1,048,576` unified context; `65,536` API default sync output (`128K` noted on model card, up to `1M` background) |
| Gemini API Flex & Batch, and OpenRouter (`google-ai-studio/flex`, `google/gemini-helium:batch`) | `$0.75` | `$3.75` | `$0.0375` | `50%` discount; live on Gemini API and exposed on OpenRouter via `google-ai-studio/flex` (local curator/broker provider validation still unbuilt) |
| Gemini API Priority | `$2.70` | `$13.50` | `$0.135` | Priority serving tier |
| Antigravity (`agy 1.6.1`) | Included quota | Included quota | Included quota | Shared Gemini weekly & 5-hour quota pool; `low`, `medium`, `high` (default), `xhigh`; default on Free/Plus/Pro-trial and supported as Orchestrator executor |

### Primary DeepMind Model Card benchmarks (public figures; uncalibrated locally)

Verbatim from Google DeepMind's Gemini Helium Model Card (`https://deepmind.google/models/model-cards/gemini-helium/`, accessed `2026-12-18`):

| Category | Benchmark | Notes | Gemini Helium | Gemini Hydrogen | GPT-6.1 Terra | Claude Sonnet 5.5 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| General capabilities | AA Index v5.1 | — | **55** | 50 | 47 | 52 |
| Agentic coding | SWE-sweep | `mini-SWE` | **9.1%** | 5.3% | 6.2% | 6.1% |
| Agentic coding | SWE-sweep | Antigravity CLI | **18.9%** | 13.5% | — | — |
| Agentic coding | Terminal-Bench 4.1 | Cheating adjusted | **60.0%** | 59.7% | 53.3% | 63.9% |
| Knowledge work | Agents' Last Exam v1.1 | ALE Claw | **74.3%** | 67.3% | 65.0% | 68.8% |
| Knowledge work | AutomationBench v1.5 | `Pass^5` | **52.0%** | 44.0% | 24.0% | 35.0% |
| Multimodal understanding | MKA | Climb WSR | **53.8%** | 53.4% | 43.8% | 52.0% |
| Multimodal understanding | Video-MME-v2 | Group score | **64.6%** | 64.1% | 56.7% | 49.0% |
| Long context | GraphWalks | `256k` to `1M`, BFS (`F1`) | **86.8%** | 58.5% | 76.0% | 77.9% |
| Science and reasoning | Terminal-Bench Science | Native harness | **61.0%** | 52.9% | 58.3% | 59.9% |
| Science and reasoning | HLE-Diamond | — | **64.7%** | 58.8% | 47.3% | 53.3% |

Antigravity's `2026-12-18` announcement additionally reports `>40%` fewer output tokens at default settings vs. Hydrogen, up to `2×` faster single-turn coding at `xhigh` in internal tests, and `54%` fewer repeat file reads in internal coding evaluations. All figures above are vendor/public benchmarks and are **not** substitutes for local Enactive matched runs or recall replays.

## Observed local CLI versions, `agy models`, and `agy usage` (`2026-12-18`)

Run on clean `main` (`96036809`) with zero spend:

```text
$ codex --version
codex-cli 0.178.0

$ claude --version
2.1.341 (Claude Code)

$ agy --version
1.6.1

$ agy models
gemini-4-neon-high            Gemini Neon (High)
gemini-4-neon-xhigh           Gemini Neon (XHigh)
gemini-4-neon-medium          Gemini Neon (Medium)
gemini-4-neon-low             Gemini Neon (Low)
gemini-4-carbon-medium        Gemini Carbon (Medium)
gemini-4-carbon-high          Gemini Carbon (High)
gemini-4-carbon-low           Gemini Carbon (Low)
gemini-helium-high            Gemini Helium (High)
gemini-helium-xhigh           Gemini Helium (XHigh)
gemini-helium-medium          Gemini Helium (Medium)
gemini-helium-low             Gemini Helium (Low)
gemini-4-hydrogen-high        Gemini Hydrogen (High)
gemini-4-hydrogen-xhigh       Gemini Hydrogen (XHigh)
gemini-4-hydrogen-medium      Gemini Hydrogen (Medium)
gemini-4-hydrogen-low         Gemini Hydrogen (Low)
gemini-pro-orchestrator-neon  Orchestrator (Neon)
gemini-pro-orchestrator       Orchestrator (Carbon)
claude-opus-5-5-low           Claude Opus 5.5 (Low)
claude-opus-5-5-medium        Claude Opus 5.5 (Medium)
claude-opus-5-5-high          Claude Opus 5.5 (High)
claude-sonnet-5-5-low         Claude Sonnet 5.5 (Low)
claude-sonnet-5-5-medium      Claude Sonnet 5.5 (Medium)
claude-sonnet-5-5-high        Claude Sonnet 5.5 (High)
```

Diff vs. [12 December selector check](2026-12-12-cli-version-selector-check-987.md) (`20` → **`23`** active selectors):
- **Added (`+4`):** `gemini-helium-high`, `gemini-helium-xhigh`, `gemini-helium-medium`, `gemini-helium-low`.
- **Removed (`-1`):** `gemini-pro-orchestrator-argon` (`Orchestrator (Argon)`).
- **Retained:** `gemini-4-hydrogen-{low,medium,high,xhigh}` remains served alongside `gemini-helium`. Display labels dropped the `4` generation number (`Gemini Neon`, `Gemini Carbon`, `Gemini Hydrogen`), while the CLI selector IDs for Neon/Carbon/Hydrogen retain the `gemini-4-*` prefix.
- **Non-interactive quota command (`agy usage`):** On `agy 1.6.1`, `agy usage` succeeds non-interactively (exit `0`), reporting remaining `Weekly Limit Remaining` and `Five Hour Limit Remaining` percentages plus reset timestamps for both the `Gemini Models` and `Claude and GPT models` pools (`12%` weekly / `86%` 5-hour Gemini remaining at check time; `8%` weekly / `100%` 5-hour Claude/GPT remaining).

## Bounded `$0.00` local `gemini-helium` smoke probes (`2026-12-18`)

Two read-only `locator` probes (`tools/delegate.py --coding-agent antigravity --model gemini-helium --effort low --role locator --timeout 120`) ran in isolated worktree `.runtime/worktrees/helium-routing-987` at `96036809`:

| Probe | Task | Outcome | Wall time | `stderr` | Usage (`in` / `cached` / `out`) | Verified result |
| --- | --- | --- | ---: | --- | --- | --- |
| 1 | No-shell read of `harness/contracts.py:1–30` (`CAMPAIGN_RUN`, `PLAYER_HOST`, `SPECTATOR_VIEW`) | `handed_back` (`exit 0`) | `5 s` | `0 B` | `19,295` / `13,968` / `379` | Exact values and line numbers (`L9`, `L21`, `L24`); `0` worktree edits |
| 2 | Read-only shell command `git rev-parse --short HEAD` | `handed_back` (`exit 0`) | `6 s` | `0 B` | `21,038` / `28,517` / `258` | Exact `96036809`; `0` worktree edits |

Both runs are logged in [`data/evaluation/coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl) under `#987`. Two observations follow:
1. **`delegates/4` selector compatibility:** `--model gemini-helium --effort low` resolves cleanly on `agy 1.6.1` with zero `stderr` warnings.
2. **Antigravity token-accounting clarification:** Probe 2 returned `cached_input_tokens: 28,517 > input_tokens: 21,038`, showing that Antigravity `1.6.1`'s `usage.input_tokens` cannot be a superset containing all `cache_read_tokens` (exact accounting semantics remain undocumented in Antigravity headless CLI docs).

## Routing and strategic implications (with explicit evidence limits)

1. **Engineering coding-agent routing (`#987`):**
   - **Use `gemini-helium` ahead of `gemini-4-hydrogen` on Antigravity** (same list price, higher public coding/long-context/automation scores, supported Orchestrator executor, `5–6 s` local smoke latency).
   - **Pool-balancing substitute only until calibrated:** `gemini-helium` (`high`/`xhigh`) is added as an uncalibrated Antigravity substitute for bounded check-backed implementation and cross-file synthesis when Codex/Claude quotas tighten (checking remaining Gemini weekly quota via `agy usage` first, and keeping non-trivial headless shell execution unverified beyond trivial `locator` commands).
   - **Unchanged first choices:** Clean-context primary reviews stay strictly Codex (`gpt-6.2-sol`, `gpt-6.3-astra`) and Claude Code (`claude-opus-5-5`); hard cross-boundary workers stay `gpt-6.2-sol` High; verified fast locators stay `claude-haiku-5-5` Low (`17 s`) and `gpt-6.1-terra` Medium (`18 s`); `gemini-4-hydrogen`'s earlier local rows stay attributed to Hydrogen rather than silently transferred to Helium.
2. **Gameplay / Curator / `#1367` frontier note (no live route change):**
   - `#1461` post-`#1442` baseline validation remains on `openai/gpt-6.1-terra` (`$1.00 / $5.00` Standard, `$0.50 / $2.50` OpenAI Flex — `33%` lower input/output list price than Helium's `$1.50 / $7.50` Standard and `$0.75 / $3.75` Gemini Flex; Helium lacks explicit caching and neither OpenRouter `google-ai-studio/flex` nor a direct Gemini Flex route has been validated in `tools/curator_host/`).
   - If OpenAI Flex retires (`#1367`), **Gemini Helium Flex (`$0.75 / $3.75`, `$0.0375` cached — live on both Gemini API and OpenRouter `google-ai-studio/flex`)** is now a strong seconds-scale contingency candidate priced below `gpt-6.1-terra` Standard (`$1.00 / $5.00`) with higher public long-context (`86.8%` vs `76.0%`) and multimodal (`53.8%` vs `43.8%`) scores; similarly, `google/gemini-helium` on OpenRouter (`minimal`–`xhigh`, Gemini API native Computer Use) is a stronger future non-OpenAI player comparator than `gemini-4-hydrogen` if real-play output-token savings offset its higher list rate.
