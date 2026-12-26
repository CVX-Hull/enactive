---
owner: lead
review_trigger: A row is added to the attempts ledger for a configuration, role or kind of work not described here, a coding agent's version or sandbox changes, or a limit below is found to have changed
status: active
---

# Delegate profiles

Before each delegation, the lead weighs the task against what each configuration
has shown here. The [attempts ledger](../../data/evaluation/coding-agent-attempts.jsonl)
holds individual outcomes, elapsed times, repairs and findings. Each sample is small
and depends on the task. [S-AGENT](../standards/agents.md#the-leads-duties) owns the
choice, and [model routing](model-routing.md#route-by-kind-of-work) gives advice by
kind of work.

## What to weigh

| Question about the task | What the lead can rely on |
| --- | --- |
| How much design or risk does the worker take on? | Matched comparisons cover one bounded code leaf (`#834`), one prose leaf (`#811`), and two hard cross-boundary leaves under `#979`: `#1315` (`gpt-6.2-sol` High preferred blind over `gpt-6.3-astra` High) and `#1327` (`gpt-6.2-sol` High preferred blind over `claude-opus-5-5` High). No delegated worker has a recorded result on a brief with open design. |
| Does the task need network access, the whole suite, a commit or an enforced read-only review? | See [configured starts and limits](coding-agents.md#starting-a-delegate-on-any-coding-agent). Auto mode and a post-run Git check do not enforce read-only access. |
| Does the task need a game frame read? | Reviewer starts on Claude Opus 5.5, GPT-6.2 Sol, GPT-6.2 Astra, Gemini 4 Carbon ([probes](../acceptance/2026-11-25-delegate-start-probes.md#frame-reading)), and Gemini 4 Neon ([later start](../acceptance/2026-11-26-run-evidence-diagnosis.md#frame-reading-on-gemini-4-neon)) read text and a highlighted button correctly. Smaller models match in 9–52 s: Fable 5.2, Sonnet 5.5, Haiku 5.5, GPT-6.1 Terra, GPT-6 Luna, Gemini 4 Hydrogen, and retired consumer Antigravity routes (`Argon`, `3.8 Flash`). Retired `GPT-OSS 120B` and Antigravity Claude Opus 5.5 return no answers ([across tiers](../acceptance/2026-11-26-diagnosis-and-frame-reading-across-model-tiers.md#frame-reading)). Frame diffs and maps are untested. |
| Does the task only need a location? | On 14 fixed-tree lookups, Claude Haiku 5.5 (Low 17 s; Medium/High 32–156 s locally), Claude Sonnet 5.5, GPT-6.1 Terra (Medium 18 s), GPT-6 Luna High, and GPT-6.2 Sol Extra-high answer `14/14` with zero wrong locations. Luna Low and pre-auto Gemini 4 Neon/Hydrogen High miss one test-file class (Neon/Hydrogen took 355–509 s). Retired consumer Antigravity routes `Gemini 3.8 Flash` (`8/14` Low; 900 s timeout High) and `GPT-OSS 120B` (no answer) failed ([lookup set](../acceptance/2026-11-26-locator-lookups-across-model-tiers.md)). |
| Does the task need a cause read from run evidence? | On 8 diagnosed incidents, every replying explorer names the failing step with zero wrong causes (except Haiku High below). Where evidence shows a failure without stating its cause, Claude Opus 5.5 (`8/8` Med/High; Medium used `23.4%` fewer cached tokens) and Gemini infer the reason; GPT-6.2/6.3 stop at the failing step (`6/8`: Astra 6.2 13–36 s Med / 13–39 s High; Astra 6.3 11–38 s Med / 13–32 s High; Sol 6.2 Extra-high 16–64 s). Gemini 4 Carbon takes 197–474 s ([diagnosis study](../acceptance/2026-11-26-run-evidence-diagnosis.md), [#1322](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md)). |
| Can a smaller model read the cause? | On the same 8 incidents: Claude Fable 5.2 and retired `Gemini 4 Argon` state `8/8`; Claude Sonnet 5.5 `7/8` at High and Medium (Medium 9–33 s); GPT-6.3 Astra `6/8` Med/High (140 s total); GPT-6 Luna High `6/8`; Claude Haiku 5.5 High `5/8` (with 1 wrong cause in 86 answers plus unbriefed scratch writes); GPT-6.1 Terra `4–5/8`; Luna Low `1/8`. Only Fable and retired Argon solved the session-DB incident ([across tiers](../acceptance/2026-11-26-diagnosis-and-frame-reading-across-model-tiers.md)). |
| What quota and context are available? | Read quota in the host's session; `tools/delegate.py` prints token counts but no remaining balance. Profiles use [subscription evidence](../acceptance/2026-11-20-lead-succession-evidence-866.md) (owner plan tiers unrecorded) and [cost/limit rows](model-routing.md#what-each-configuration-costs-and-can-do). Published context windows are ~1M tokens (up to 512k for Gemini 4 Neon in Antigravity, 131k for retired `GPT-OSS 120B`; unverified locally and unpublished for Antigravity Claude). |
| What time limit, and one brief or several? | Use the [routing allowances](model-routing.md#quota-and-spending). A narrow checked brief limits loss on timeout. [Wall-time study](../acceptance/2026-11-25-delegate-wall-time-and-time-limits.md). |
| What does a second reviewer add? | On 9 commits (16 defects, reference two-judge agreement): GPT-6.2 Sol Extra-high finds 10, GPT-6.2 Astra High 8 / Med 7, and Claude Opus 5.5 High 6 via pre-auto `dontAsk` (4 in retired plan mode; Med 2). In [#1322](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md) (indicative Terra/Sonnet judge pair), GPT-6.3 Astra found 8 at Extra-high / 7 at High (`3/6` code at both, `215/215` quotes verified). Opus High adds 2 defects to GPT-6.2 Astra (which adds 3–4 to Opus); all 6 Opus defects fell within Sol's 10 ([replay](../acceptance/2026-11-25-reviewer-recall-replay.md), [current start](../acceptance/2026-11-26-reviewer-recall-current-claude-code-start.md)). |
| Does a cheaper second reviewer add anything? | On the same nine commits, Claude Sonnet 5.5 at High and GPT-6.1 Terra at High each find 4 of the 16 defects, and not the same four. Sonnet adds one defect to GPT-6.2 Sol at Extra-high and three to GPT-6.2 Astra at High. Terra's four are all found by each GPT-6.2 reviewer; it adds three to Claude Opus 5.5 at High. Nine Terra reviews take 565 seconds against 1,105 to 3,979 for the others ([added reviewers](../acceptance/2026-11-26-reviewer-recall-replay-added-reviewers.md)). |
| Which model can judge? | On 18 replay packets (106 shared reference-judge verdicts, measuring inter-judge agreement rather than independent labels): GPT-6.1 Terra Medium gives `106/106` (873 s), and Claude Sonnet 5.5 Medium (703 s), GPT-6.2 Astra Medium, and Gemini 4 Neon High (3,391 s) give `104/106`; single-run High passes did not beat Medium on Terra or Sonnet. Haiku High gives `97/106` and Hydrogen High `97/105`; Luna departs on 1/15 High and 1/5 Low; Carbon timed out on `3/18` at 900 s; retired `GPT-OSS 120B` gave 0 readable verdicts ([judging](../acceptance/2026-11-26-judging-across-model-tiers.md)). |
| Can a cheaper model check a hand-back? | On 9 hand-backs (3 seeded false facts): GPT-6.3 Astra Medium (194 s) and High (230 s), Claude Sonnet 5.5 Medium (204 s), GPT-6.2 Astra Medium (346 s), Haiku High (393 s), Opus/Fable High, and Neon High catch all `3/3` with `0` plain-fact rejections. Tested Terra, Sol, and Astra verifiers reject unrecorded causal claims; Claude, Gemini, and GPT-6 Luna accept more. Luna misses a misread frame (`2/3`); Carbon times out `3/9` at 900 s ([verification](../acceptance/2026-11-26-hand-back-verification-across-model-tiers.md), [#1322](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md)). |
| How reliable is the hand-back? | [Observed failures](../acceptance/2026-12-26-project-retrospective-and-engineering-routes-1565.md#where-the-averages-mislead) include wrong counts, causal overreach and missed text. Verify the specific assertion even when similar attempts passed. |

## Codex

The [catalog and public tests](../acceptance/2026-12-26-project-retrospective-and-engineering-routes-1565.md#catalog-and-public-comparison)
cover the visible selector list. The [local matrix](../acceptance/assets/engineering-attempts-through-5549865e.csv)
groups every recorded task and role by exact requested identifier and effort
through 5549865e. Use the following limits when choosing among them.

- **GPT-6.2 Sol.** Strongest local basis for checked workers, hard integration and
  contract review. Low covers a small selected sample. Medium includes failed
  acceptance despite reliable replies. Extra-high has the best documented
  recall on the initial nine-commit replay but still missed defects.
- **GPT-6.3 Astra.** Useful for verification and independent review. Both High
  and Extra-high found three of six code defects in the calibration. High has
  broader synthesis experience. Its one hard matched change passed the check
  and lost blind preference. Do not extrapolate from episode judging.
- **GPT-6.2 Astra.** High is an established review substitute. Strong Medium
  agreement on fixed keys says little about unsupervised implementation.
  Its #873 prose report misstated the scope of an edit.
- **GPT-6.1 Terra and GPT-6 Luna.** Terra Medium fits retrieval of explicit
  locations, frame text, checkable inventories and fixed-key judging. Luna Low
  struggles with diagnosis even when a reply arrives. No local Terra worker
  series supports inferring implementation quality from these tasks.

Read quota with `/status`. The earlier Terra Medium tooling recommendation
draws on outside-repository evidence (Userspace M21, November 2026).

## Claude Code

- **Opus 5.5.** Medium fits diagnosis of recorded incidents. High has extensive
  cross-family review evidence. Hard workers can leave substantial edits without
  returning. Budget for inspection and acceptance. Missing context and a
  plausible explanation remain reasons to consult the actual receipt.
- **Sonnet 5.5.** Medium is useful for small checked changes and direct
  extraction. The [December review](../acceptance/2026-12-26-project-retrospective-and-engineering-routes-1565.md#where-the-averages-mislead)
  includes two misreadings on a single investigation. Reconstruct spend from
  settled entries, with attempts and completions distinguished.
- **Opus and Sonnet 5.6.** Opus has a local selector smoke only at the review
  cutoff. Sonnet adds video compositor and judging experience, with incomplete
  served-name evidence. The [vendor’s visual and spatial claims](../acceptance/2026-12-22-claude-56-guardrails-and-routing-update-987.md)
  motivate a checked layout comparison. A verified name is necessary but does not measure
  quality. See [attribution](coding-agents.md#starting-a-delegate-on-any-coding-agent).
- **Fable 5.2 and Haiku 5.5.** Fable won one blind prose comparison. Interactive
  eligibility and credit limits govern use. Name Haiku explicitly for lookup.
  Its fast frame answers do not establish incident diagnosis.

Read quota with `/usage`. Keep the [headless billing restriction](model-routing.md#quota-and-spending).

## Antigravity

- **Gemini 4 Neon.** Extra-high fits file-based synthesis. Earlier aggregate
  misses include different permission modes. A successful no-shell brief says
  nothing about subsequent shell access.
- **Gemini Helium and Hydrogen.** Helium High has secondary video evidence.
  Hydrogen High has a separate frame probe. The [Helium measurement](../acceptance/2026-12-18-gemini-helium-selector-and-routing-update-987.md)
  covers shell smoke and accounting limits. Neither a common quota pool nor
  similar terminal scores justify transferring calibration.
- **Gemini 4 Carbon.** Long waits, incomplete reviews and verification timeouts
  make it a poor fit for a time-limited primary task.
- **Claude models and native aliases.** Keep the host in the comparison.
  The [native alias probes](../acceptance/2026-11-30-antigravity-availability-and-pricing-1011.md)
  leave served resolution uncertain. Use a clean-context host for primary review.

Use `agy usage` for quota. See [host behavior](coding-agents.md#delegation-roles)
for wrapper discovery, review independence and headless permissions.

## Keeping this page current

Add attempts to the ledger. Change this page in the same pull request only when the
evidence changes a conclusion about a configuration, role, kind of work or limit.

[Operations index](../runbook.md).
