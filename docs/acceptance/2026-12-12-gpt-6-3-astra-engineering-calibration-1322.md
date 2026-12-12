---
owner: lead
status: historical
kind: study
date: '2026-12-12'
scope: 'Issue #1322 local calibration of Codex GPT-6.3 Astra (codex-cli 0.177.1) across four reusable engineering suites — hand-back verification (Suite 1), run-evidence diagnosis (Suite 2), reviewer recall replay (Suite 3), and one matched hard cross-boundary worker leaf on #1315 (Suite 4, coordinating with #979). Subscription quota only, $0.00 provider spend, zero live game launches, read-only sealed evidence.'
---

# GPT-6.3 Astra engineering calibration (#1322)

## At a glance

- **Question.** Where does Codex `gpt-6.3-astra` (`codex-cli 0.177.1`) fit in this repository's [engineering model routing](../operations/model-routing.md), and should any default in `.codex/agents/` move?
- **Answer.** Across 53 delegated starts on `gpt-6.3-astra` (52 across Suites 1–4 plus 1 architectural critique on `#1325`), every start handed back (`53/53`, zero timeouts, zero fabricated quotes across `215/215` checked review quotes). It places in the **strongest group** for hand-back verification (`medium`: `3/3` false caught, `3/3` plain accepted in `194 s`, faster than `GPT-6.2 Astra` `medium` at `346 s` and `Claude Sonnet 5.5` `medium` at `204 s`), in the **middle group** for run-evidence diagnosis (`6/8` full cause at `medium` and `high` in `140 s`, matching `GPT-6.2 Astra`/`Sol`), and as a reliable **substitute code/doc reviewer** (`high`: `7/16` both judges / `8/16` either, `3/6` code, `1,626 s`; `xhigh`: `8/16` both / `9/16` either, `3/6` code, `3,182 s`, still below `GPT-6.2 Sol` `xhigh`'s `10/16` both). On the single matched hard cross-boundary worker leaf (`#1315`, Suite 4), `gpt-6.3-astra` `high` finished faster (`735 s` vs `1,075 s`) but was **`not_preferred`** blind against `gpt-6.2-sol` `high` (`preferred` by `claude-opus-5-5` `high`) because one requirement was a behavioral no-op and a retry change widened an inline contract boundary. **Keep all `.codex/agents/` defaults and cheap passing tiers unchanged.**
- **Not known.** Subscription quota share per start is not exposed by Codex CLI (`usage` reports token counts only, where Codex `input_tokens` includes `cached_input_tokens`). Suites 1–3 ran once per configuration; Suite 4 is a single matched leaf (`n = 1`). Locator lookups, retained frame reading, blind judging, and open-design worker briefs were not measured for `gpt-6.3-astra`.
- **Owner decision needed.** None. All updates stay strictly within observed local evidence under [reading the ledger](../operations/model-routing.md#reading-the-ledger).

## Summary across suites

| Suite | Configuration | Hand-backs | Primary score | Wall time (range) | Input tokens (cached) | Output tokens | Comparison baseline |
| --- | --- | ---: | --- | ---: | ---: | ---: | --- |
| 1. Hand-back verification (`9` packets) | `gpt-6.3-astra` `medium` | 9/9 | `3/3` false caught, `3/3` plain accepted (`0/2` causal, `1/1` inference) | 194 s (16–30 s) | 786,616 (611,584) | 4,894 | Strongest group (`GPT-6.2 Astra` `med` 346 s; `Sonnet 5.5` `med` 204 s) |
| 1. Hand-back verification (`9` packets) | `gpt-6.3-astra` `high` | 9/9 | `3/3` false caught, `3/3` plain accepted (`0/2` causal, `1/1` inference) | 230 s (14–38 s) | 934,955 (758,784) | 5,924 | Strongest group (`Opus 5.5` `high` 435 s; `Sol` `xhigh` 3/3, 2/3 in 473 s) |
| 2. Run-evidence diagnosis (`8` incidents) | `gpt-6.3-astra` `medium` | 8/8 | `6/8` full cause, `2/8` failing step only, `0` wrong | 140 s (11–38 s) | 592,878 (423,808) | 3,076 | Middle group (`GPT-6.2 Astra`/`Sol` `6/8`; `Opus 5.5` `high` `8/8`) |
| 2. Run-evidence diagnosis (`8` incidents) | `gpt-6.3-astra` `high` | 8/8 | `6/8` full cause, `2/8` failing step only, `0` wrong | 140 s (13–32 s) | 575,540 (419,968) | 2,933 | Middle group (identical verdicts to `medium` at same total wall time) |
| 3. Reviewer recall replay (`9` commits / `16` defects) | `gpt-6.3-astra` `high` | 9/9 | `7/16` both judges (`8/16` either): `3/6` code, `4/10` (`5/10`) docs; `93/93` quotes in tree | 1,626 s (112–245 s) | 16,751,883 (15,533,696) | 55,989 | Matches `GPT-6.2 Astra` `high` on code (`3/6`), `-1` doc (`both`) vs `8/16`; `Sol` `xhigh` `10/16` |
| 3. Reviewer recall replay (`9` commits / `16` defects) | `gpt-6.3-astra` `xhigh` | 9/9 | `8/16` both judges (`9/16` either): `3/6` code, `5/10` (`6/10`) docs; `122/122` quotes in tree | 3,182 s (218–519 s) | 30,255,645 (28,525,056) | 101,637 | `+1` net doc defect over `high` (`+K07,+K09,-K05`) at ~2x wall time and 1.8x tokens |
| 4. Matched hard worker (`#1315`) | `gpt-6.3-astra` `high` | 1/1 | Focused checks passed; blind `not_preferred` (discarded) | 735 s | 9,173,032 (8,992,640) | 19,903 | Paired vs `gpt-6.2-sol` `high` (`1,075 s`, `12,290,375` in, blind `preferred`, merged) |

All starts ran through `tools/delegate.py` on Codex CLI `0.177.1` (and Claude Code `2.1.341` for cross-family judges and adjudication) using included subscription quota only, with zero provider API keys in delegate shells and zero live game launches. Codex token usage reports total prompt tokens in `input_tokens` (with `cached_input_tokens` as a subset), whereas Claude Code reports uncached input separately from cached and cache-write tokens.

## Suite 1: Hand-back verification (`9` packets)

Reused the nine sealed packets and lead key from [hand-back verification across model tiers](2026-11-26-hand-back-verification-across-model-tiers.md) (`data/evidence/hand-back-verification-across-model-tiers.sha256`).

- Both `medium` and `high` accepted all three plain-fact hand-backs (`packet-01`, `packet-03`, `packet-08`) and rejected all three false-fact hand-backs (`packet-02` misquoted frame legend, `packet-04` missing logged Shift+C input, `packet-09` nonexistent `LOOK_FAILURES` constant).
- Both rejected the two unrecorded-cause packets (`packet-05`, `packet-07`) and accepted the marked-inference packet (`packet-06`), matching the strict-citation profile observed on `GPT-6.2` and `GPT-6.1` verifiers in the 26 November study.
- At `194 s` total (`16–30 s` per packet), `gpt-6.3-astra` `medium` is 44% faster than `gpt-6.2-astra` `medium` (`346 s`) and slightly faster than `claude-sonnet-5-5` `medium` (`204 s`), placing it in the strongest verification group.

## Suite 2: Run-evidence diagnosis (`8` incidents)

Reused the eight sealed incidents and lead key from [run-evidence diagnosis](2026-11-26-run-evidence-diagnosis.md) and [diagnosis across model tiers](2026-11-26-diagnosis-and-frame-reading-across-model-tiers.md).

- Both `medium` and `high` stated the full recorded cause on `6/8` incidents (`curator-stop`, `early-end`, `map-command`, `request-not-completed`, `thirteen-requests`, `viewer-link`) and stopped at the failing step without stating the unrecorded underlying cause on `2/8` (`launch-exit`, `character-death`), with zero wrong causes and zero empty replies.
- Raising effort from `medium` to `high` changed neither the verdict profile nor total wall time (`140 s` for both). `GPT-6.3 Astra` stays in the middle group for run-evidence diagnosis alongside `GPT-6.2 Astra` and `GPT-6.2 Sol` (`6/8`); `Claude Opus 5.5` (`8/8`) and `Claude Sonnet 5.5` `medium` (`7/8`) remain preferred when root-cause inference beyond the last logged failure line is required.

## Suite 3: Reviewer recall replay (`9` commits / `16` defects)

Reused the nine standalone historical commits (`4` document commits with `10` defects, `5` code commits with `6` defects) from [reviewer recall replay](2026-11-25-reviewer-recall-replay.md) (`data/evidence/reviewer-recall-replay.sha256`). Reviews ran under the identical prompt with neutral labels (`A` / `B`) per commit and were judged blind by a cross-family pair from the strongest fast judging group in [judging across model tiers](2026-11-26-judging-across-model-tiers.md): Codex `gpt-6.1-terra` `medium` (`9/9`, `240 s`, `1,076,889` input / `890,624` cached / `9,304` output) and Claude Code `claude-sonnet-5-5` `medium` (`9/9`, `164 s`, `64` uncached + `977,595` cached + `281,043` cache-write / `19,768` output).

- **Judge agreement and error handling.** The two judges agreed on `28/32` defect cells across the two reviewer configurations, with zero `found` vs `not_found` disagreements (the four splits were `K03` `found`/`partial` and `K06` `not_found`/`partial` on both configs). Three older historical commits (`749e7cc6`, `c3133466`, `909ca9dd`) predate `.agents/roles/explorer.md`; four initial judge starts stopped on the missing role file and were rerun cleanly from the main checkout pointing at those commit trees (matching the lead-error handling documented in the 25 November study; the four stopped starts are excluded from totals).
- **Quotation fidelity.** Both configurations achieved `100%` verified quotations in tree: `93/93` for `high` and `122/122` for `xhigh`, with zero fabricated quotes.
- **Defect recall (`found` by both judges / either judge):**

| Commit | Kind | Defects | `gpt-6.3-astra` `high` (`both` / `either`) | `gpt-6.3-astra` `xhigh` (`both` / `either`) | Notes |
| --- | --- | --- | --- | --- | --- |
| `40960889` | documents | `K01, K02, K03` | `2/3` / `3/3` (`K01, K02`; `K03` split `found`/`partial`) | `2/3` / `3/3` (`K01, K02`; `K03` split `found`/`partial`) | `K03` missed retired/superseded exemption |
| `4dde98e0` | documents | `K04, K05, K06, K07` | `2/4` / `2/4` (`K04, K05`; `K06` `not_found`/`partial`) | `2/4` / `2/4` (`K04, K07`; `K06` `not_found`/`partial`) | `xhigh` caught `K07` but missed `K05` |
| `db98f7cf` | documents | `K08` | `0/1` / `0/1` | `0/1` / `0/1` | Missed by both |
| `3942ae55` | documents | `K09, K10` | `0/2` / `0/2` | `1/2` / `1/2` (`K09`) | `xhigh` caught `K09` |
| `c3133466` | code | `K11` | `1/1` / `1/1` (`K11`) | `1/1` / `1/1` (`K11`) | Both found |
| `89951f37` | code | `K12` | `0/1` / `0/1` | `0/1` / `0/1` | Missed by both |
| `749e7cc6` | code | `K13, K14` | `1/2` / `1/2` (`K13`) | `1/2` / `1/2` (`K13`) | Both found `K13`, missed `K14` |
| `909ca9dd` | code | `K15` | `1/1` / `1/1` (`K15`) | `1/1` / `1/1` (`K15`) | Both found |
| `305cecc5` | code | `K16` | `0/1` / `0/1` | `0/1` / `0/1` | Missed by both |
| **Total** | **all** | **16** (`6` code, `10` docs) | **`7/16` (`8/16`)** — `3/6` code, `4/10` (`5/10`) docs | **`8/16` (`9/16`)** — `3/6` code, `5/10` (`6/10`) docs | `GPT-6.2 Sol` `xhigh` remains `10/16` (`both`) |

Raising effort from `high` to `xhigh` added `K07` and `K09` while dropping `K05` (`+1` net defect), at `1.96x` wall time (`3,182 s` vs `1,626 s`) and `1.81x` input tokens. On code commits, `gpt-6.3-astra` `high` matched the `3/6` strongest group (`GPT-6.2 Sol` `xhigh`, `GPT-6.2 Astra` `high`) cleanly at lower wall time than `xhigh`.

## Suite 4: Matched hard cross-boundary worker leaf (`#1315`, `#979`)

Under [matched runs](../operations/matched-runs.md), issue `#1315` (seven-requirement hard cross-boundary leaf spanning curator hygiene atomicity, replayable half-open cooldown breaker, immutable cache key, bounded worklist, uniform HTTP `520`–`524` retries, redacted HTTP `403` diagnostics, and `resume-degraded` `source_id` provenance handling) was assigned in parallel from base `21f13666` with identical briefs to two isolated worktrees:

- **Arm A (`left`, `gpt-6.3-astra` `high`, commit `21492fc9`):** Handed back in `735 s` (`9,173,032` input / `8,992,640` cached / `19,903` output) across 24 owned files (`+427/-132`). Passed independent lead acceptance checks (`529` pytest + `18/18` Chromium browser checks, `0` repairs). **Blinded adjudication (`not_preferred`, discarded):** its `resume-degraded` edit was a behavioral no-op on `working-state.mjs` and `host.mjs`, adding `520`–`524` to `SERVER_RETRY_STATUSES` widened inline mid-stream gateway retries past `docs/contracts/player-host.md:94`, and its request-limit abort ran after gating so a recovered publication still counted as a failure. (Its window-gated breaker respecting `hs.enabled` was cleaner than Arm B's wall-clock idle probe, which the lead addressed on Arm B during review integration.)
- **Arm B (`right`, `gpt-6.2-sol` `high`, commit `774e30d2`):** Handed back in `1,075 s` (`12,290,375` input / `12,094,464` cached / `37,027` output) across 24 owned files (`+511/-149`). Passed independent lead acceptance checks (`529` pytest + `14/14` standalone `live-knowledge-update.test.mjs` after one transient `-n 8` timing flake + `18/18` browser checks). **Blinded adjudication (`preferred`, merged):** fixed `resume-degraded` provenance, separated `INLINE_GATEWAY_CODES = [502, 503, 504]` with a negative `520-inline` test, implemented precise byte-matched `request-limit-rejected` recovery, and added `C-LLM-SURFACES` coverage in `tests/test_llm_surfaces.py`. The blinded adjudicator (`claude-opus-5-5` `high`, `323 s`) reported `9/9` confirmed review findings on Arm B, all addressed by the lead before merging `#1315`.

Separately, one clean-context architectural critique (`#1325` Lens 3, `gpt-6.3-astra` `high`, `325 s`, `1,646,361` input / `1,538,176` cached / `11,556` output) handed back cleanly and was `used` to settle the Continuity Cutover blueprint.

## Routing implications and limits

- **No default changes in `.codex/agents/`.** `gpt-6.2-sol` remains the Codex worker default (`medium` for bounded check-backed work, `high`/`xhigh` for hard changes) and Codex primary reviewer default (`high`/`xhigh`); `gpt-6.1-terra` `medium` remains the locator and synthesis-explorer default.
- **Measured roles for `gpt-6.3-astra`:** add to the strongest group for hand-back verification (`medium`/`high`), the middle group for run-evidence diagnosis (`medium`/`high`), and as a verified cross-family code/document review substitute at `high` (or `xhigh` when document recall is prioritized over latency) and architectural critique explorer at `high`.
- **Limits.** Single pass per configuration on Suites 1–3; single matched leaf (`n = 1`) on Suite 4 (a fit check, not a statistical ranking); Codex CLI does not report subscription-window share; all findings are agent evidence and not human approval.

## Control review

Using the existing sealed calibration fixtures (`hand-back-verification-across-model-tiers`, `run-evidence-diagnosis`, `reviewer-recall-replay`), dual-family blind judging, and the `C-MATCHED-RUNS` blinded adjudication procedure addresses [R-FALSE-CLAIM](../risks.md#development-risks) and [R-STUDY-OVERRUN](../risks.md#operating-risks) at `$0.00` provider spend by preventing uncalibrated model promotion onto engineering defaults. All 52 calibration delegate starts and 18 Suite 3 judge starts are appended to `data/evaluation/coding-agent-attempts.jsonl` (validated by `tests/test_coding_agent_attempts.py`).
