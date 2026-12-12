---
owner: lead
status: historical
kind: measurement
date: '2026-12-12'
scope: 'Triggered CLI-version, active model-selector, and Antigravity 1.5.30 headless shell recheck for #987 (Codex CLI 0.177.1, Claude Code 2.1.341, Antigravity CLI 1.5.30); $0 spend, included subscription quota only, no game launch'
---

# Coding-agent CLI version, model-selector, and shell recheck (`#987`)

## At a glance

- **Trigger (`C-MODEL-EVIDENCE`, [keeping model routing current](../operations/model-routing.md#keeping-this-page-current)):** The attempts ledger ([`coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl), `2,216` rows through `966efbd7`) recorded newer coding-agent CLI versions than the [4 December check](2026-12-04-cli-version-selector-check-1182.md) — Codex CLI `0.177.1` (up from `0.172.0`), Claude Code `2.1.339`/`2.1.341` (up from `2.1.332`), and Antigravity CLI `1.5.27` (where `#1299` hit a headless shell permission denial).
- **Local CLI and selector verification (`2026-12-12`, `$0` spend):** Local host checks observed `codex --version` → `codex-cli 0.177.1`, `claude --version` → `2.1.341 (Claude Code)`, and `agy --version` → `1.5.30`. Live `agy models` returned the exact same **`20` selectors** recorded on `2026-12-01` (`1.5.20`) and `2026-12-04` (`1.5.24`): zero additions, zero retirements.
- **Antigravity CLI `1.5.30` headless shell smoke checks (`2/2` passed, `$0` included quota):** Two read-only `locator` probes on `gemini-4-hydrogen` at `low` via `tools/delegate.py` (`agy --mode auto -p`) executed shell commands cleanly (`git rev-parse --short HEAD` → `966efbd7` in `9 s`; `printf 'SHELL_OK_%s\n' "$(uname -m)"` → `SHELL_OK_arm64` in `7 s`) with empty `stderr` (no `--mode auto` unavailable warning) and zero worktree edits. Broader shell execution on `1.5.30` remains unverified beyond these two trivial read-only locator commands.
- **Outcome:** Active `delegates/4` model selectors stay current (`20/20` live Antigravity selectors unchanged; `85` ledger rows handed back on `codex-cli 0.177.1` and `33` on Claude Code `2.1.341` — `20` `claude-opus-5-5`, `12` `claude-sonnet-5-5`, `1` `claude-haiku-5-5`); observed CLI versions and the `1.5.30` shell recheck are recorded in [coding-agent hosts](../operations/coding-agents.md), [model routing](../operations/model-routing.md), and [delegate profiles](../operations/delegate-profiles.md).

[Model-tier outcome (#987)](https://github.com/CVX-Hull/enactive/issues/987) · [4 December selector check](2026-12-04-cli-version-selector-check-1182.md) · [Model routing](../operations/model-routing.md) · [Coding-agent hosts](../operations/coding-agents.md) · [Delegate profiles](../operations/delegate-profiles.md)

## Observed local CLI versions and `agy models` listing (`2026-12-12`)

Version and selector commands run on clean `main` (`966efbd7`) with zero model invocations and `$0` spend:

```text
$ codex --version
codex-cli 0.177.1

$ claude --version
2.1.341 (Claude Code)

$ agy --version
1.5.30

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

Comparison against [4 December selector check](2026-12-04-cli-version-selector-check-1182.md): exact `20/20` selector match. For the other two hosts, the attempts ledger confirms active `delegates/4` starts on `codex-cli 0.177.1` (`85` rows) and Claude Code `2.1.341` (`33` rows: `20` `claude-opus-5-5`, `12` `claude-sonnet-5-5`, `1` `claude-haiku-5-5`, reporting their requested served models).

## Antigravity CLI `1.5.30` headless shell smoke checks (`2026-12-12`)

Two read-only `locator` probes (`tools/delegate.py --coding-agent antigravity --model gemini-4-hydrogen --effort low --role locator --timeout 90`) ran in an isolated worktree at `966efbd7`:

| Probe | Command requested | Outcome | Wall time | `stderr` | Observed reply |
| --- | --- | --- | ---: | --- | --- |
| 1 | `git rev-parse --short HEAD` | `handed_back` (`exit_code: 0`) | 9 s | empty | `966efbd7` |
| 2 | `printf 'SHELL_OK_%s\n' "$(uname -m)"` | `handed_back` (`exit_code: 0`) | 7 s | empty | `` `SHELL_OK_arm64` `` |

Both runs are appended to [`data/evaluation/coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl) under `#987`. Unlike CLI `1.5.20` ([availability check](2026-11-30-antigravity-availability-and-pricing-1011.md)), `agy --mode auto -p` emitted no fallback warning on `stderr`, and unlike the `1.5.27` `#1299` explorer denial, both read-only `locator` shell commands executed cleanly. Because only two trivial read-only `locator` commands were tested on `1.5.30`, broader shell execution on `1.5.30` remains unverified across roles.
