---
owner: lead
status: historical
kind: measurement
date: '2026-12-22'
scope: 'Triggered Claude Opus 5.6 and Claude Sonnet 5.6 (2026-12-21) release, December 2026 safeguard/fallback guardrail policy analysis, local Claude Code 2.1.341 and Antigravity 1.6.1 selector check, and 2/2 bounded $0.00 tools/delegate.py locator smoke probes for #987; included subscription quota only, zero game launches'
---

# Claude Opus 5.6 / Sonnet 5.6 release, guardrail policies, and routing update (`#987`)

## At a glance

- **Trigger (`C-MODEL-EVIDENCE`, [keeping model routing current](../operations/model-routing.md#keeping-this-page-current)):** Anthropic launched **Claude Opus 5.6 (`claude-opus-5-6`)** and **Claude Sonnet 5.6 (`claude-sonnet-5-6`)** on `2026-12-21` alongside new conservative high-risk domain classifiers (`CB-2` on Opus 5.6; `CB-1` + first Sonnet-tier strict biology blocking on Sonnet 5.6) and automatic safeguard model-downgrade fallback (`fallback_credit`). On `2026-12-22`, the owner directed Lead to evaluate the latest Claude models and guardrail policies and adjust engineering model routing accordingly.
- **Primary-source specifications, benchmarks & pricing (`2026-12-21`–`2026-12-22`, public figures — uncalibrated locally):**
  - **List pricing unchanged vs. `5.5`:** `claude-opus-5-6` at **`$4.00 / $20.00`** per 1M input/output tokens; `claude-sonnet-5-6` at **`$2.00 / $10.00`** per 1M input/output tokens (`1M` context window, `128K` max output). Both models enable **adaptive thinking permanently** (toggling thinking off returns an error; Sonnet 5.6 defaults to `medium` effort vs. 5.5's `high`); Anthropic's announcement reports roughly `~10%` higher cost per task for **Sonnet 5.6** at default Claude Code settings, while **Opus 5.6** has similar or lower cost per task.
  - **Public capability leaps (uncalibrated locally):** On **FrontierCode 2.0**, `claude-opus-5-6` jumped to **`57.6%`** (vs. Opus 5.5 `47.3%`) and `claude-sonnet-5-6` jumped to **`52.1%`** (vs. Sonnet 5.5 `42.2%`, exceeding Opus 5.5 at half the list price). On **Terminal-Bench 4.1**, Opus 5.6 reached **`73.0%`** (vs. `69.2%`) and Sonnet 5.6 scored **`67.9%`** (vs. `68.8%`). Both models report substantial spatial, visual, dense-chart, and web front-end gains (Opus 5.6 completed Anthropic's virtual-mouse jigsaw puzzle evaluation `100%` vs. `0%` for Opus 5.5).
- **Guardrail & safeguard-fallback policy impact on Enactive engineering delegation:**
  - Conservative automated classifiers (targeting `< 0.5%` of sessions, with acknowledged false positives on benign developer/research workflows) monitor **cybersecurity** (offensive exploits, malware analysis, pentesting, sensitive security-boundary work), **cryptography/number theory**, **dual-use biology**, and **LLM pretraining research** (pretraining data, tokenizers, scaling laws on Opus 5.6).
  - When triggered on Claude.ai / Claude Code, the service **automatically falls back to an earlier, less restricted model** (`Opus 5.6 -> Opus 5.5 / Opus 5 / Opus 4.8`; `Sonnet 5.6 -> Sonnet 5.5 / Sonnet 5`). On API paths, pre-output refusals in `bio`, `frontier_llm`, and `reasoning_extraction` are billable (`stop_reason: "content_filter"` / `"refusal"`); when enrolled in the `fallback-credit-2026-07-01` beta, eligible refusals can return a 5-minute `fallback_credit_token` for cache-read retry discounts (or `null` when nothing qualifies for credit).
  - **Enactive observability (qualified):** `tools/delegate.py:251–258` extracts `modelUsage` keys into `result.json["models_reported"]` (permitting `null` when absent), and direct `claude -p --output-format json` probes returned `"fallback_credit": null` inside `usage`. Neither local smoke probe triggered a safeguard fallback, so actual downgrade reporting remains unexercised locally; when `modelUsage` reports served model(s), downgrades are inspectable via `models_reported`, and any `5.6` run with missing (`null`), downgraded, or ambiguous `models_reported` must be excluded from `5.6` calibration and matched comparisons.
- **Local verification (`2026-12-22`, `$0.00` spend, included Claude Code subscription, `2/2` smoke probes passed):**
  - Local `claude --version` is `2.1.341 (Claude Code)` and `agy models` still serves `23` selectors (`claude-opus-5-5-*` and `claude-sonnet-5-5-*` only; no `5.6` selectors on Antigravity yet).
  - Two bounded `tools/delegate.py` `locator` smoke probes at `low` effort on clean `main` (`e7d20878`) succeeded cleanly (`claude-opus-5-6`: **`9 s`**, `models_reported: ["claude-opus-5-6"]`; `claude-sonnet-5-6`: **`6 s`**, `models_reported: ["claude-sonnet-5-6"]`; exact `harness/contracts.py` constants/lines `L9`/`L21`/`L24`, `0` edits), emitting one non-fatal `stderr` line `[claude-code:unrecognized_model]` because CLI `2.1.341` predates the `2026-12-21` release.
- **Adjusted routing outcome (guardrail-aware & strictly evidence-bounded):**
  - Add `claude-opus-5-6` and `claude-sonnet-5-6` to [model routing](../operations/model-routing.md), [delegate profiles](../operations/delegate-profiles.md), and [coding-agent hosts](../operations/coding-agents.md) as **uncalibrated Claude Code substitutes** ahead of `5.5` for general bounded implementation, visual/spatial/HTML/SVG front-end work, storytelling, synthesis, and non-security reviews.
  - **Guardrail-aware routing rule:** On **security/sandbox/secrets/broker/redaction/pretraining-adjacent slices** (`harness/curator/sandbox.py`, `tools/credentials.py`, `tools/spend_broker.py`, `harness/trace/projection.py`, `C-SECRETS` / `C-SANDBOX` / `R-KEY-LEAK`, or LLM pretraining/tokenizer research), **prefer Codex (`gpt-6.2-sol` / `gpt-6.3-astra`) first** and pin explicit `claude-opus-5-5` / `claude-sonnet-5-5` when an opposite-family Claude pass is needed without mid-run safeguard fallback churn. Always verify `models_reported` on every `5.6` delegation; never attribute a downgraded run to `5.6` or count it as a valid `5.6` matched pair.
  - Keep `.claude/agents/` native defaults and calibrated first-choice rows on `5.5` / `gpt-6.2-sol` until local Enactive calibration or matched runs confirm `5.6` (`C-MODEL-EVIDENCE`).

[Model-tier outcome (#987)](https://github.com/CVX-Hull/enactive/issues/987) · [18 December Helium record](2026-12-18-gemini-helium-selector-and-routing-update-987.md) · [Model routing](../operations/model-routing.md) · [Delegate profiles](../operations/delegate-profiles.md) · [Coding-agent hosts](../operations/coding-agents.md)

---

## 1. Public specifications, benchmarks, and guardrail matrix (`2026-12-21`–`2026-12-22`)

Primary-source references accessed on `2026-12-22` (all benchmark and policy figures below are public vendor/release metrics, uncalibrated on Enactive leaves):
- Release announcement (`2026-12-21`, capabilities & benchmarks): `https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6`
- Claude Opus 5.6 model specification, pricing (`$4/$20`, `$0.20` cache read, `1M` context, `128K` output, always-on adaptive thinking, `30`-day default API retention): `https://platform.claude.com/docs/en/models/opus-5-6/overview`
- Claude Sonnet 5.6 model specification & pricing (`$2/$10`, `1M` context, `128K` output, always-on adaptive thinking, `medium` effort default): `https://platform.claude.com/docs/en/models/sonnet-5-6/overview`
- Claude Opus 5.6 & Sonnet 5.6 System Card (`CB-2`/`CB-1` thresholds, cyber/crypto/bio/pretraining classifiers & safeguard fallback behavior): `https://assets.claude.com/7996e9381a207d0a7254bfc3aa6d8a39cb4f5fa9.pdf`
- Fallback credit overview, beta enrollment & pricing (`fallback-credit-2026-07-01`, `fallback_credit_token`, `usage.fallback_credit`): `https://platform.claude.com/docs/en/build-with-claude/fallback-credit` and `https://platform.claude.com/docs/en/build-with-claude/fallback-credit/pricing`
- Billed refusal categories (`bio`, `frontier_llm`, `reasoning_extraction`): `https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/pricing`

| Metric / policy | `claude-opus-5-6` | `claude-sonnet-5-6` | Previous `5.5` baseline |
| --- | --- | --- | --- |
| **Release date & pricing** | `2026-12-21`, `$4.00 / $20.00` per 1M tokens (similar or lower cost per task reported vs. 5.5) | `2026-12-21`, `$2.00 / $10.00` per 1M tokens (~`10%` higher cost per task reported at default Claude Code settings) | Same list prices (`$4/$20`, `$2/$10`) |
| **Context / output / thinking** | `1M` context, `128K` max output, always-on adaptive thinking | `1M` context, `128K` max output, always-on adaptive thinking (`medium` default; thinking=off errors) | Opus 5.5 already required adaptive thinking; Sonnet 5.5 defaulted to `high` and allowed disabling up-front thinking via `between_tools` while rejecting fully disabled thinking |
| **FrontierCode 2.0 (Main)** | **`57.6%`** | **`52.1%`** (exceeds Opus 5.5) | Opus 5.5 `47.3%`; Sonnet 5.5 `42.2%` |
| **Terminal-Bench 4.1** | **`73.0%`** | `67.9%` | Opus 5.5 `69.2%`; Sonnet 5.5 `68.8%` |
| **Spatial / visual / front-end** | Major leap (`100%` virtual-mouse jigsaw vs. `0%` on 5.5; web front-ends, charts, simulations) | Near-zero layout errors on dense slide/layout edits | Lower spatial & layout fidelity |
| **Guardrail domain scope** | Cyber, cryptography/number theory, dual-use biology (`CB-2`), and LLM pretraining research | Cyber, cryptography, dual-use biology (`CB-1`, first Sonnet-tier strict bio block) | Less restrictive classifier triggers |
| **Safeguard fallback behavior** | Auto-fallback to `Opus 5.5` / `Opus 5` / `Opus 4.8`; API `content_filter`/`refusal` (+ optional 5-min `fallback_credit_token` when beta-enrolled and eligible, else `null`) | Auto-fallback to `Sonnet 5.5` / `Sonnet 5`; API `content_filter`/`refusal` (+ optional 5-min `fallback_credit_token` when beta-enrolled and eligible, else `null`) | No automatic `5.6 -> 5.5` downgrade chain |

---

## 2. Local CLI availability & `$0.00` `tools/delegate.py` smoke probes (`2026-12-22`)

Run on clean `main` (`e7d20878`) in isolated worktree `.runtime/worktrees/1475-stage2-and-claude56` via `tools/delegate.py --coding-agent claude-code --model <id> --effort low --role locator --timeout 120` (included Claude Code subscription, `ANTHROPIC_API_KEY` dropped):

| Probe | Model | Outcome | Wall time | `models_reported` | `stderr` | Usage (`in` / `cached` / `cw` / `out`) | Verified result |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| 1 | `claude-opus-5-6` (`low`) | `handed_back` (`exit 0`) | `9 s` | `["claude-opus-5-6"]` | `[claude-code:unrecognized_model]` (non-fatal, CLI `2.1.341`) | `6` / `81,722` / `27,470` / `678` | Exact `harness/contracts.py` constants (`L9`, `L21`, `L24`); `0` edits |
| 2 | `claude-sonnet-5-6` (`low`) | `handed_back` (`exit 0`) | `6 s` | `["claude-sonnet-5-6"]` | `[claude-code:unrecognized_model]` (non-fatal, CLI `2.1.341`) | `4` / `46,414` / `23,285` / `365` | Exact `harness/contracts.py` constants (`L9`, `L21`, `L24`); `0` edits |

Direct `claude -p --output-format json` verification additionally confirmed `usage.fallback_credit: null` on both models and `output_tokens_details.thinking_tokens: 30` on `claude-sonnet-5-6` at `--effort low` (confirming always-on adaptive thinking). Antigravity `agy 1.6.1` (`agy models`) remains at `23` selectors with `claude-opus-5-5-*` and `claude-sonnet-5-5-*` only (no `5.6` selectors). Both smoke probes are logged in [`data/evaluation/coding-agent-attempts.jsonl`](../../data/evaluation/coding-agent-attempts.jsonl) under `#987`.

---

## 3. Enactive routing adjustments (effective `2026-12-22`)

1. **Non-security visual, spatial, front-end, storytelling & bounded engineering slices (`#1475` Stage 2 and general leaves):** Prefer `claude-opus-5-6` (`High`) and `claude-sonnet-5-6` (`Medium`/`High`) as the primary **Claude-family substitutes** ahead of `5.5` (same list price, higher public coding/spatial capability), while keeping local calibration counts cleanly separated from `5.5` and keeping `.claude/agents/` native defaults unchanged until local Enactive matched/recall evidence lands.
2. **Security, sandbox, secrets, broker, redaction & LLM-pretraining-adjacent slices (`harness/curator/sandbox.py`, `tools/credentials.py`, `tools/spend_broker.py`, `harness/trace/projection.py`, `C-SECRETS`/`C-SANDBOX`/`R-KEY-LEAK`, pretraining/tokenizer research):** Prefer **Codex (`gpt-6.2-sol` / `gpt-6.3-astra`)** first to avoid conservative `5.6` classifier false positives and silent model downgrades; when an opposite-family Claude pass is needed on those paths, pin explicit `claude-opus-5-5` / `claude-sonnet-5-5` (or audit `models_reported` strictly).
3. **Mandatory `models_reported` verification on every `5.6` delegation:** Always inspect `result.json["models_reported"]` after a `claude-opus-5-6` or `claude-sonnet-5-6` run. If an automatic safeguard fallback substituted an older model (`5.5` / `5` / `4.8`) — or if `models_reported` is `null` or ambiguous (`tools/delegate.py:251–258`) — record the observed served-model state honestly in `coding-agent-attempts.jsonl` and exclude the run from `5.6` calibration and matched comparisons.
4. **No live gameplay/curator route change:** `#1461` baseline validation remains unchanged on `openai/gpt-6.1-terra` (`Stage 2` held at `$0.00`).
