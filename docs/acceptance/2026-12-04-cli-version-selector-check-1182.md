---
owner: lead
status: historical
kind: measurement
date: '2026-12-04'
scope: 'Triggered CLI-version and active model-selector check for #1182 and #987 (Codex CLI 0.172.0, Claude Code 2.1.332, Antigravity CLI 1.5.21-1.5.23 in ledger and 1.5.24 locally); $0 spend, zero model calls, no game launch'
---

# Coding-agent CLI version and model-selector check (`#1182`)

## At a glance

- **Trigger (`C-MODEL-EVIDENCE`, [keeping model routing current](../operations/model-routing.md#keeping-this-page-current)):** The attempts ledger ([`coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl), `1,778` rows through `9063fe4f`) recorded newer coding-agent CLI versions — Claude Code `2.1.332` (up from `2.1.329`) and Antigravity CLI `1.5.21`–`1.5.23` (up from `1.5.18`/`1.5.20`), while Codex CLI remained `0.172.0`.
- **Local CLI and selector verification (`2026-12-04`, `$0` spend, zero model calls):** Local host checks observed `claude --version` → `2.1.332 (Claude Code)`, `codex --version` → `codex-cli 0.172.0`, and `agy --version` → `1.5.24`. Live `agy models` returned the exact same **`20` selectors** recorded on `2026-12-01T00:43Z` on CLI `1.5.20` ([30 November availability check](2026-11-30-antigravity-availability-and-pricing-1011.md#live-agy-models-transition-2026-12-01t0015z--0043z-cli-1520)): zero additions, zero retirements.
- **Outcome:** Active routing recommendations in [model routing](../operations/model-routing.md) stay unchanged; only local hand-back counts, miss-cause notes, and observed CLI versions were synced to the ledger and this selector check.

[Issue #1182](https://github.com/CVX-Hull/enactive/issues/1182) · [Model-tier outcome (#987)](https://github.com/CVX-Hull/enactive/issues/987) · [Model routing](../operations/model-routing.md) · [Coding-agent hosts](../operations/coding-agents.md) · [Delegate profiles](../operations/delegate-profiles.md)

## Observed local CLI versions and `agy models` listing (`2026-12-04`)

Commands run on clean `main` (`9063fe4f`) with zero model invocations and `$0` spend:

```text
$ claude --version
2.1.332 (Claude Code)

$ codex --version
codex-cli 0.172.0

$ agy --version
1.5.24

$ agy models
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

Comparison against [30 November availability check](2026-11-30-antigravity-availability-and-pricing-1011.md): exact `20/20` selector match (`gemini-4-neon-{high,xhigh,medium,low}`, `gemini-4-carbon-{medium,high,low}`, `gemini-4-hydrogen-{high,xhigh,medium,low}`, `gemini-pro-orchestrator-{neon,carbon,argon}`, `claude-opus-5-5-{low,medium,high}`, `claude-sonnet-5-5-{low,medium,high}`). Claude Code and Codex selectors in `.agents/delegates.json` (`delegates/4`) remain active: `claude-sonnet-5-5` reported `claude-sonnet-5-5` served on `2.1.332`, and attempts requesting `gpt-6.2-sol` and `gpt-6.1-terra` handed back on `codex-cli 0.172.0` (Codex reports no served model).
