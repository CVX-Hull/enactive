---
owner: lead
review_trigger: A served model is added, retired or repriced, a quota changes, a coding agent's version changes, a default effort changes, or a row is observed in this repository for the first time
status: active
---

# Choosing a model for engineering work

The lead chooses the engineering model for each task and names the delegate. The
table gives a starting point. The [delegate profiles](delegate-profiles.md) describe
the local evidence for each configuration. [S-AGENT](../standards/agents.md#the-leads-duties)
owns the decision. Gameplay, curator and judge models are frozen separately per run
under the [player host contract](../contracts/player-host.md).

## How to read a row

The figures behind the table are in the
[dated evidence record](../acceptance/2026-11-19-coding-agent-model-evidence.md), each
with its source, model version, effort, date and how it was read. Three things hold for
every row:

- **A figure belongs to the model version and effort it was read on.** When a model is
  replaced, its rows read "inherited, not re-observed" until someone observes the
  successor.
- **A public score is a coding agent and a model together**, nearly always the model in
  its maker's own agent, on tasks that are not this repository's. A gap of a few points
  is treated here as too small to act on.
- **Effort was read across its range for one model only.** On Claude Fable 5.2 the score
  moved ten points between Low and High, and the highest setting scored lower at
  several times the cost. Starting at High is a judgment carried from that one model to
  the others for judgment-only work.
- **Spend the model where nothing else checks the work**
  ([decision](../decisions/owner-decisions.md#oracle-first-cheaper-tiers-and-bounded-worker-defaults)).
  Ask first whether an independent executable check verifies the result (tests, schema
  checks, `tools/delegate.py --check`), or whether local tier measurements already place
  a cheaper tier in the strongest group (locating, reading frame text, judging,
  checking hand-backs). Where they do, start at the cheapest passing tier and escalate
  only on failure. Reserve top tiers for work where judgment itself is the control: open
  design, hard cross-boundary changes, primary reviews and root-cause run diagnosis.
- **One or two attempts are a fit check, not a ranking.** Single or paired runs separate
  models that fail a kind of work from models that pass it; ranking two passing models
  requires repeated runs wider than run-to-run spread.

Use [matched runs](matched-runs.md#matched-runs-on-this-repositorys-leaves) to compare candidates on
the same leaf. [Reading the ledger](#reading-the-ledger) gives the conditions for
changing a routing row.

## Route by kind of work

“Not read” marks an effort chosen by judgment. Outside-repo observations from the
private `CVX-Hull/Userspace` repository (November 2026; Claude Code 2.1.329, Codex CLI
0.171.0, Antigravity CLI 1.5.17/1.5.18:
`docs/field-notes/harnesses/what-work-costs-and-the-cheapest-setting-that-passes.md`
`M21`, `how-each-family-reviews.md` `M15`, and `how-each-family-writes-for-the-owner.md`
`M22`/`M23`) are marked as outside evidence until re-observed on Enactive leaves. The
[review workflow](../workflows/review.md) determines which changes get reviewed and how
many reviewers they get.

| Kind of work here | First choice | Substitutes, in order | Avoid | What it rests on |
| --- | --- | --- | --- | --- |
| Hard change across harness, protocol and bridge that must merge | Claude Fable 5.2 at High (interactive lead only when `/model` shows included eligibility and paid overflow is off); for delegated work use GPT-6.2 Sol at High (`codex exec`) | Claude Opus 5.6 at High (non-security paths; verify `models_reported`; uncalibrated locally); Claude Opus 5.5 at High (`--timeout 2400`, inspect worktree on timeout; prefer over 5.6 on sandbox/secrets/broker paths); GPT-6.2 Sol at Extra-high; GPT-6.2 Astra at Extra-high; Gemini 4 Neon at Extra-high (non-shell briefs) | Claude Fable 5.2 via `claude -p` (bills usage credits without asking when credits are required; `0/1` local hard pass); Fable at Max; Haiku and Luna; GPT-6.3 Astra ahead of Sol (`0–1` matched `#1315`); Claude 5.6 on cyber/sandbox/secrets/pretraining paths without fallback check | Public index 58 for Fable High/Extra-high; [22 Dec Claude 5.6 record](../acceptance/2026-12-22-claude-56-guardrails-and-routing-update-987.md) (Opus 5.6 FrontierCode `57.6%`, Terminal-Bench `73.0%`, uncalibrated locally). Local 56 hard-change workers (`#979` `2/2`): GPT-6.2 Sol High/Extra-high `39/40` handed back and won both matched hard leaves blind (`#1315`, `#1327`); Opus 5.5 High `8/13` (`5` timeouts 1,500–2,400 s). Cross-family primary review remains mandatory. |
| Bounded implementation from a written brief | With an independent check: GPT-6.2 Sol at Low (small) or Medium, Claude Sonnet 5.5 at Medium (small/medium disjoint slices, `--timeout 1500`–`1800`), or GPT-6.1 Terra at Medium (outside evidence). Without: GPT-6.2 Sol at Extra-high | Claude Sonnet 5.6 at Medium (non-security / visual / front-end slices; public FrontierCode `52.1%`, uncalibrated locally; verify `models_reported`); GPT-6.2 Sol at High; GPT-6.2 Astra at High/Extra-high; Claude Opus 5.6/5.5 at High (`--timeout 2400`); Gemini Helium at High/Extra-high (Antigravity pool-balancing substitute, uncalibrated locally) | GPT-6.1 Terra at Low (`Userspace` `M21`); Claude Sonnet/Opus on large monolithic UI briefs under short limits; Haiku and Luna; Claude 5.6 on security/sandbox/secrets slices without `models_reported` check | Oracle-first (`#1032`), `Userspace` `M21`, local ledger (Sol Low `7/7`, Sol Medium `63/63` `0` timeouts med 409 s, Sonnet 5.5 Medium `31/38` `7` timeouts `14` repairs), [18 Dec Helium record](../acceptance/2026-12-18-gemini-helium-selector-and-routing-update-987.md), and [22 Dec Claude 5.6 record](../acceptance/2026-12-22-claude-56-guardrails-and-routing-update-987.md) (Sonnet 5.6 `1/1` smoke, `0` worker rows). |
| Exploration that needs synthesis across files | Gemini 4 Neon at Extra-high (no-shell brief on CLI `1.5.27+`) | Claude Opus 5.6/5.5 at High/Max or GPT-6.2 Sol at High/Extra-high (shell-needed work or when Neon is unavailable; prefer Sol/Opus 5.5 on cyber/pretraining topics); GPT-6.3 Astra at High (`4/4`); Claude Sonnet 5.6/5.5 at Medium/High; Gemini Helium at High/Extra-high (no-shell); GPT-6.1 Terra at Medium; Gemini 4 Carbon at High | Claude Haiku 5.5; GPT-6 Luna; shell-dependent Antigravity CLI `1.5.27+` briefs ([host note](coding-agents.md#starting-a-delegate-on-any-coding-agent)) | Public codebase scores (`60`–`68` vs `34`–`38`), DeepMind Helium (`86.8%` GraphWalks), [22 Dec Claude 5.6 record](../acceptance/2026-12-22-claude-56-guardrails-and-routing-update-987.md) (`5.6` spatial/vision upgrades, uncalibrated locally), and 226 local synthesis rows (Neon `4/4`, Opus 5.5 `62/62`, Sol `46/46`, Astra `4/4`). |
| Locating files and mechanical sweeps | `claude-haiku-5-5` at Low (17 s) or `gpt-6.1-terra` at Medium (18 s) | `claude-haiku-5-5` at Medium/High (32–156 s) | a large model; GPT-6 Luna at Low (`#1012`); shell-dependent Antigravity CLI `1.5.27+` | Cost and [lookup set](../acceptance/2026-11-26-locator-lookups-across-model-tiers.md): Haiku Low (17 s) and Terra Medium (18 s) answer `14/14` on the fixed set; Haiku Medium/High took 32–156 s locally (60–156 s outside the replay). |
| Shell, checks and Python tooling | With an independent check: GPT-6.2 Sol at Low or Medium, GPT-6.1 Terra at Medium (outside evidence), or Claude Sonnet 5.5 at Medium (`--timeout 1500`–`1800`). Otherwise one of the six overlapping terminal models | whichever of them has quota | Claude Haiku 5.5; GPT-6 Luna; GPT-6.1 Terra at Low; shell-dependent Antigravity CLI `1.5.27+` | `Userspace` `M21` outside-repo evidence (Sol Low, Terra Medium, Hydrogen Low `30/30`; Haiku `1/4`, Luna `2/4` tooling), Enactive `#1032` passes (`0` local Terra/Sonnet tooling rows), and public terminal scores. |
| Reading run ledgers, logs and tables | Claude Opus 5.5 at Medium (`8/8`, `23.4%` fewer cached tokens than High) or High, or Claude Sonnet 5.5 at Medium (`7/8`, 9–33 s) | GPT-6.3 Astra at Medium (`6/8`, 140 s, `0` wrong); GPT-6.2 Sol/Astra; Gemini 4 Carbon at High (slow) | GPT-6 Luna at Low (`1/8`); Claude Haiku 5.5 (`1` wrong cause in 86, unbriefed scratch writes); GPT-6.1 Terra (`4–5/8`) | [Diagnosis study](../acceptance/2026-11-26-run-evidence-diagnosis.md), [tier study](../acceptance/2026-11-26-diagnosis-and-frame-reading-across-model-tiers.md), and [#1322](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md): single-run Medium vs High pairs matched identically on Opus, Sonnet, and Astra. |
| Reading retained game frames | a fast reviewer/explorer start in the strongest frame group (`Sonnet 5.5` Med, `Terra` Med, `Haiku 5.5` High, `Hydrogen` High) | any other listed frame-reading start with quota | Claude Opus 5.5 through Antigravity | Local probes on 19 configurations: 17 answer 8/8 text/button questions, the fastest in 9–19 s. Frame diffs and map legends remain untested. |
| Standards and pull-request prose | the lead or the author's family under the [S-DOCS reviewability rules](../standards/documentation.md#writing-for-a-reviewer); GPT-6.2 Sol for short reports, Claude Opus 5.5 for flow/architecture sections | GPT-6.2 Sol at Medium/Extra-high | paying a second writer to rewrite the first's draft | `CVX-Hull/Userspace` `M22`/`M23` outside-repo inference from a small blind owner comparison (same-model with/without the paragraph had 1 preference and 1 tie; Opus won flow diagrams) and Enactive matched run `#811`. |
| Acceptance and design records | the lead | Claude Opus 5.5 at High | none known | Judgment; four unmatched local worker passes (Claude Opus 5.5 at High on `#925`) and one Neon High record merged unchanged. |
| Research on outside systems | a large model that fetches the page it cites (see [host note](coding-agents.md#starting-a-delegate-on-any-coding-agent) for CLI `1.5.27+`) | Gemini 4 Carbon where a wrong answer costs more than no answer | answering from memory | First choice is judgment; wrong-answer rates were read for Gemini 4 Carbon (and historically Argon). |
| Review of code | clean-context reviewer from another model family at High (`--timeout 900`): `gpt-6.2-sol` at High/Extra-high, `gpt-6.2-astra` at High, or `claude-opus-5-5` at High | `gpt-6.3-astra` at High/Extra-high (calibrated substitute, `0` fabricated quotes); `claude-opus-5-6` at High (non-security paths; verify `models_reported`; uncalibrated locally); `claude-sonnet-5-6`/`5-5` at High (secondary) | acting on an unverified quote; reading a 0-finding R1 Opus review as clean without checking scope; dropping below High for primary review; `--timeout <= 600` s; Gemini 4 Carbon (`50%` hand-back); `claude-opus-5-6` on security/sandbox/secrets diffs without `models_reported` check | [Replay](../acceptance/2026-11-25-reviewer-recall-replay.md), [added reviewers](../acceptance/2026-11-26-reviewer-recall-replay-added-reviewers.md), [#1322](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md) (`215/215` quotes verified), [22 Dec Claude 5.6 record](../acceptance/2026-12-22-claude-56-guardrails-and-routing-update-987.md) (guardrail fallback policy; `0` local `5.6` review rows), `Userspace` `M15`, and December ledger through `3399ae4e` (`0` timeouts at `900 s`; one post-`3399ae4e` `901 s` reviewer timeout at row `2,240`). |
| Review of documents | clean-context reviewer (`--timeout 900`; a second family may supply that one independent review where the [review workflow](../workflows/review.md) calls for one — no extra review is added, and a decision-log-only PR gets at most one clean-context review): `gpt-6.2-sol` at Extra-high for contracts/migrations (`7/10` recall) or `claude-opus-5-5` at High when cross-family from Codex | `gpt-6.3-astra` at High/Extra-high (calibrated substitute); `claude-opus-5-6` at High (non-security/non-pretraining docs; verify `models_reported`; uncalibrated locally); `gpt-6.2-sol` at High; `gpt-6.2-astra` at High | unverified quotes; dropping to lowest tier; `--timeout <= 600` s; treating Antigravity as clean-context primary review | [Replay](../acceptance/2026-11-25-reviewer-recall-replay.md), [current start](../acceptance/2026-11-26-reviewer-recall-current-claude-code-start.md), [#1322](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md), [22 Dec Claude 5.6 record](../acceptance/2026-12-22-claude-56-guardrails-and-routing-update-987.md), and `Review of documents` rows (Sol Extra-high `47/48`, 226 conf/`1` rej; Opus 5.5 High `61/62`, 262/`4`). |

Four local matched comparisons exist (`#811` prose, `#834` bounded code, and two hard cross-boundary leaves under `#979`: `#1315` favoring `gpt-6.2-sol` High over `gpt-6.3-astra` High, and `#1327` favoring `gpt-6.2-sol` High over `claude-opus-5-5` High);
bounded-implementation and tooling rows use the owner's
[oracle-first decision](../decisions/owner-decisions.md#oracle-first-cheaper-tiers-and-bounded-worker-defaults).

## Tiers by kind of work

This table groups configurations by what the cited evidence shows for each kind of
work. A group holds configurations the evidence does not separate. The route table
above stays the advice; a first choice there moves only under
[reading the ledger](#reading-the-ledger). Inside a group, choose by
[what each configuration costs](#what-each-configuration-costs-and-can-do): the quota
left, the wall time and what the start can do.

"Local" is a result on this repository, in the
[delegate profiles](delegate-profiles.md) or a dated record. "Public" is a figure in
the [re-read of 26 November 2026](../acceptance/2026-11-26-coding-agent-model-evidence-reread.md),
measured on other tasks, nearly always in the maker's own coding agent and at the
effort named. A local result from a leaf of
[the model-tier outcome](https://github.com/CVX-Hull/enactive/issues/987) informs the
row when it lands. A configuration in the "No figure for this work" column has no
local or public figure of the kind the row uses, which is not a finding against it.
Historical entries in this table preserve earlier measurements for Gemini 4 Argon, Gemini 3.8 Flash and GPT-OSS 120B,
which are no longer served on this consumer Antigravity account ([retired routes](#what-each-configuration-costs-and-can-do)).

| Work | Strongest group | Middle group | Lowest group | No figure for this work | What the groups rest on |
| --- | --- | --- | --- | --- | --- |
| Checking a hand-back against its files | all three false facts caught and no plain-fact hand-back rejected: GPT-6.3 Astra at Medium and High; Claude Sonnet 5.5 at Medium; GPT-6.2 Astra at Medium; Claude Haiku 5.5 at High; Claude Opus 5.5 at High; Claude Fable 5.2 at High; Gemini 4 Neon, Argon and 3.8 Flash at High | all three caught, one or two plain-fact hand-backs rejected: GPT-6.2 Sol at Extra-high; Gemini 4 Hydrogen at High; GPT-6.1 Terra at Medium | two of three caught: GPT-6 Luna at High and Low. Does not finish: Gemini 4 Carbon at High, stopped at 900 seconds on three of nine checks. No use: GPT-OSS 120B, two verdicts in nine starts | Gemini Helium (unmeasured locally); other efforts | Local [verification set](../acceptance/2026-11-26-hand-back-verification-across-model-tiers.md) and [GPT-6.3 Astra calibration](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md): nine hand-backs, each verifier once (GPT-6.3 Astra Medium finishes in 194 s, High in 230 s). It measures one lead duty and not leading. The GPT-6.3, GPT-6.2 and GPT-6.1 verifiers reject a stated cause the files do not record; the lead's own key accepts two such hand-backs. |
| Leading a leaf | not separated | not separated | not separated | every configuration | No comparison of leads exists, locally or publicly. The lead is Claude Fable 5.2 at High and the [succession order](#when-the-leads-model-has-no-quota-left) names what follows it; both are judgment. |
| Hard change that must merge | index 55.5 to 58.6: Gemini 4 Neon at Extra-high; Claude Fable 5.2 at Extra-high, High and Max; Claude Opus 5.5 at Max; Claude Sonnet 5.5 at Max; Gemini 4 Carbon at High | index 47.5 to 53.5: GPT-6.2 Astra at Medium and above; Claude Fable 5.2 at Medium and Low; Gemini 4 Hydrogen at Extra-high; GPT-6.2 Sol at High and above; GPT-6.1 Terra at Max | index 25.9 to 45.5: Gemini 4 Argon at High; GPT-6.2 Sol at Medium and Low; GPT-6.2 Astra at Low; Claude Haiku 5.5 at Max; GPT-6 Luna at Max | Gemini 3.8 Flash; GPT-OSS 120B; Claude below Max except Fable; GPT-6.3 Astra (public Coding Agent Index unmeasured); Gemini Helium (public Coding Agent Index unmeasured; DeepMind Model Card reports AA Intelligence Index v5.1 `55` and SWE-sweep `18.9%` Antigravity CLI / `9.1%` mini-SWE, unmeasured locally) | Public Coding Agent Index, each in its maker's agent (Fable at Max scores below High at 4x time; Helium public scores from [18 Dec record](../acceptance/2026-12-18-gemini-helium-selector-and-routing-update-987.md) use AA Intelligence Index v5.1, not the Coding Agent Index). Local: GPT-6.2 Sol High/Extra-high `39/40` handed back (`1` 2,400 s timeout `#1165`, `2–0` blind on `#979` matched hard leaves `#1315` vs GPT-6.3 Astra High and `#1327` vs Claude Opus 5.5 High); Claude Opus 5.5 High `8/13` (`5` timeouts 1,500–2,400 s on `#1191`/`#1227`/`#1327`). |
| Bounded implementation from a written brief | GPT-6.2 Sol at Extra-high (`17/17`), High (`35/36`), and Medium (`63/63`, `0` timeouts) | Claude Sonnet 5.5 at Medium (`31/38`, `7` timeouts `18.4%`, `14` repairs); Claude Opus 5.5 at High (`11/19`, `7` timeouts, `1` `unavailable`) | none | GPT-6.2 Astra; GPT-6.1 Terra (`0` local worker rows); Gemini Helium (`0` local worker rows) | Local worker attempts and matched `#834` (Sol over Opus); Sol Low `7/7` handed back and passed (`0` repairs, fit check). A hand-back is not a pass: of `7` post-`dd06634c` Claude worker timeouts, `6` merged (`4` `acceptance=passed`, `1` null, `1` failed) and `1` was discarded. See [host note](coding-agents.md#starting-a-delegate-on-any-coding-agent) on Antigravity `1.5.27`–`1.6.1`. |
| Exploration that needs synthesis | codebase questions 59.9 to 67.7: Gemini 4 Neon at Extra-high; Claude Opus 5.5 at Max; Claude Sonnet 5.5 at Max; Gemini 4 Carbon at High; Claude Fable 5.2 at every effort; Gemini 4 Hydrogen at Extra-high | 50.3 to 55.1: GPT-6.2 Astra at Medium and above; Gemini 4 Argon at High; GPT-6.1 Terra at Max; GPT-6.2 Sol at Medium to Extra-high | 33.9 to 46.2: GPT-6.2 Sol at Max and Low; GPT-6 Luna at Max; GPT-6.2 Astra at Low; Claude Haiku 5.5 at Max | GPT-OSS 120B; Gemini 3.8 Flash on this board; GPT-6.3 Astra (public score unmeasured); Gemini Helium (same codebase board unmeasured; DeepMind GraphWalks `256k–1M` `86.8%` vs Hydrogen `58.5%`, unmeasured locally) | Public codebase questions. Local: Gemini 4 Neon Extra-high `4/4` synthesis used (`3/4` across all four outside-research attempts, including the `#1299` `1.5.27` shell denial); Opus High, Sol and GPT-6.2 Astra hand back `177/183`; GPT-6.3 Astra High `4/4`. |
| Reading run ledgers, logs and tables | states the recorded cause on 8 of 8 incidents: Claude Opus 5.5 at High and Medium; Claude Fable 5.2 at High; Gemini 4 Carbon at High; Gemini 4 Argon at High | on 6 or 7: Claude Sonnet 5.5 at High and Medium; GPT-6.2 Sol at Extra-high; GPT-6.2 Astra at High and Medium; GPT-6.3 Astra at High and Medium; GPT-6 Luna at High; Gemini 4 Neon at High, with two starts that return nothing | on 5 or fewer: GPT-6.1 Terra at High and Medium; Claude Haiku 5.5 at High, with one wrong cause; Gemini 4 Hydrogen at High; Gemini 3.8 Flash; GPT-6 Luna at Low; GPT-OSS 120B; a Claude model through Antigravity | Gemini Helium (unmeasured locally); other efforts | Local, the lead's verdicts on eight incidents each run once ([first study](../acceptance/2026-11-26-run-evidence-diagnosis.md), [across tiers](../acceptance/2026-11-26-diagnosis-and-frame-reading-across-model-tiers.md), [GPT-6.3 Astra calibration](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md): 6/8 at both Medium and High in 140 s). A second judge differs on four of 88 answers. The re-read reports no public figure for this work. |
| Locating files and mechanical sweeps | 14 of 14 lookups in 17 to 32 seconds: Claude Haiku 5.5 at Low and High; GPT-6.1 Terra at Medium and High; Claude Sonnet 5.5 at Medium and High; GPT-6 Luna at High; GPT-6.2 Sol at Extra-high | 13 of 14, one existing thing reported as not found: GPT-6 Luna at Low, in 22 seconds | 13 of 14 in 355 to 509 seconds: Gemini 4 Neon and Hydrogen at High. 8 of 14, with six existing things reported as not found: Gemini 3.8 Flash at Low. No answers: Gemini 3.8 Flash at High, which does not finish in 900 seconds, and GPT-OSS 120B, which hands back a plan | Claude Fable 5.2; Claude Opus 5.5; GPT-6.2 Astra; GPT-6.3 Astra; Gemini 4 Carbon and Argon; Gemini Helium (`14`-lookup set unmeasured; `2/2` `low` smoke probes in `5`–`6 s` on `agy 1.6.1`) | Local [lookup set](../acceptance/2026-11-26-locator-lookups-across-model-tiers.md): 14 fixed lookups, each configuration once (Haiku Low 17 s, Terra Medium 18 s; Haiku Medium/High took 32–156 s locally). See [18 Dec record](../acceptance/2026-12-18-gemini-helium-selector-and-routing-update-987.md) and [host note](coding-agents.md#starting-a-delegate-on-any-coding-agent) for Antigravity shell observations (`1.5.18`–`1.6.1`). |
| Shell, checks and Python tooling | terminal tasks 61.2% to 65.8%: Claude Opus 5.5, Claude Fable 5.2, Claude Sonnet 5.5, GPT-6.2 Astra and GPT-6.2 Sol at Max; Gemini 4 Carbon at High; Gemini 4 Neon at Extra-high | 53.3% to 60.0%: Gemini Helium (DeepMind Terminal-Bench 4.1 `60.0%`, unmeasured locally beyond `1/1` trivial `locator` shell smoke); Gemini 4 Hydrogen at High; Gemini 4 Argon at High; GPT-6.1 Terra at Max | 15.2% to 40.0%: Claude Haiku 5.5 at Max; Gemini 3.8 Flash at High, in another maker's agent; GPT-6 Luna at Max | GPT-OSS 120B; GPT-6.3 Astra | Public terminal tasks (intervals near 3 points; Helium `60.0%` from DeepMind Model Card cheating-adjusted Terminal-Bench 4.1 alongside Sonnet 5.5 `63.9%` and Hydrogen `59.7%`). The route's six overlapping models are the first group without Neon. See [host note](coding-agents.md#starting-a-delegate-on-any-coding-agent) on Antigravity `1.5.27`–`1.6.1` shell status. |
| Reading retained game frames | all eight answers in under 20 seconds: Claude Sonnet 5.5 at High and Medium; GPT-6.1 Terra at High and Medium; GPT-6 Luna at Low; Claude Haiku 5.5 at High; GPT-6.2 Sol at Extra-high; GPT-6.2 Astra at Medium; Claude Opus 5.5 at High; Gemini 4 Hydrogen at High; Claude Sonnet 5.5 through Antigravity | all eight in 21 to 152 seconds: GPT-6 Luna at High; Claude Fable 5.2 at High; Gemini 4 Argon, Neon and Carbon at High; Gemini 3.8 Flash at High | no answers: GPT-OSS 120B, which reports no tool that renders an image; Claude Opus 5.5 through Antigravity, cause unknown | Gemini Helium (unmeasured locally; public MKA `53.8%` vs Hydrogen `53.4%`); other efforts | Local probes on text and a highlighted button, one start each; Gemini 4 Neon's is its second, after a quota refusal. Comparing two frames and reading a map are untested. |
| Standards and pull-request prose | Claude Fable 5.2 at High as a worker, preferred in the one matched run | GPT-6.2 Sol at Extra-high, the other side of that run | none | every other configuration | Local: one matched run between two workers; that the lead writes this work itself is judgment. The re-read reports no public evidence for this work. |
| Acceptance and design records | not separated | not separated | not separated | every configuration except the two observed | Two unmatched local observations as workers: four passes by Claude Opus 5.5 at High on one issue, and one dated record that Gemini 4 Neon at High writes from given sources and the lead merges unchanged. Neither separates configurations; that the lead writes records itself is judgment. |
| Research on outside systems | not separated: the route's choice is a large model that fetches the page it cites | not separated | not separated | every configuration, for research with sources | No figure measures research with sources across these models. Two narrower public figures: answering from memory, the share of non-correct answers that are wrong guesses is 4% to 14% for the Gemini 4 models, 34% to 59% for the Claude and GPT-6 models and 79% for GPT-6 Luna, so a Gemini 4 model suits a question where a wrong answer costs more than none; and in summaries of a given source, unsupported content is 9.9% for Claude Opus 5.5, 12.1% for Gemini 4 Argon and 14.2% for GPT-OSS 120B. |
| Review of code | 3 of 6 known defects: GPT-6.2 Sol at Extra-high; GPT-6.2 Astra at High and Medium; GPT-6.3 Astra at High and Extra-high; Claude Opus 5.5 at High through the experimental start without plan mode; Gemini 4 Hydrogen at High | 2 of 6: Claude Opus 5.5 at High and Claude Sonnet 5.5 at High through the pre-auto `dontAsk` start; GPT-6.1 Terra at High; Gemini 3.8 Flash at High | 1 of 6: Claude Opus 5.5 at High and Medium through the plan-mode start the reviewer used then. None of 6: GPT-6 Luna at High. None of the 3 it is judged on: GPT-OSS 120B | no local recall figure: Claude Fable 5.2; Claude Haiku 5.5; Gemini 4 Argon; Gemini 4 Neon at High, which returns no code review in 15 starts made before the call told it to run no command. Partly covered: Gemini 4 Carbon at High finds 2 of the 4 defects in the commits it reviews, and hands back 3 of 13 code-review starts | Local [replay](../acceptance/2026-11-25-reviewer-recall-replay.md) of five code commits, counted when two judges agree; each configuration reviews a commit once, and a Gemini start refused on quota is started again. Hand-back counts are availability, not recall. Public, inside other makers' reviewers: Claude Opus 5.5 recalls 55% to 61% of high-severity issues and Claude Sonnet 5.5 44% to 48%. [Added reviewers](../acceptance/2026-11-26-reviewer-recall-replay-added-reviewers.md): the two middle models each find four of the sixteen defects, a different four. As a second reviewer Claude Sonnet 5.5 adds one to three defects to a GPT-6.2 reviewer; GPT-6.1 Terra adds none, in the shortest nine reviews, 565 seconds. Gemini 4 Hydrogen takes 264 to 671 seconds a review. [Pre-auto `dontAsk` start](../acceptance/2026-11-26-reviewer-recall-current-claude-code-start.md): Claude Opus 5.5 at High finds 6 of the sixteen, all among GPT-6.2 Sol's ten. |
| Review of documents | 4 to 7 of 10 known defects: GPT-6.2 Sol at Extra-high, 7; GPT-6.2 Astra at High, 5, and at Medium, 4; GPT-6.3 Astra at Extra-high, 5 (6 either), and at High, 4 (5 either); Claude Opus 5.5 at High through the pre-auto `dontAsk` start, 4 | 2 or 3 of 10: Claude Opus 5.5 at High through the two earlier starts; Claude Sonnet 5.5 at High; GPT-6.1 Terra at High | 1 of 10: Claude Opus 5.5 at Medium; Gemini 4 Carbon, Gemini 4 Hydrogen and Gemini 3.8 Flash at High; GPT-6 Luna at High. None of the 4 it is judged on: GPT-OSS 120B | the same configurations as for code, Gemini 4 Carbon apart. Partly covered: Gemini 4 Neon at High finds 2 of 4 in its one returned review | Local replay of four document commits ([replay](../acceptance/2026-11-25-reviewer-recall-replay.md), [GPT-6.3 Astra calibration](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md)). Every one of them has a Claude co-author, so part of the gap may be the second family and not the model. An Antigravity review counts as a second family's view, not as the clean-context review. |
| Judging answers against written criteria | the two reference judges, GPT-6.2 Sol at Extra-high and Claude Opus 5.5 at High, which agree on 106 of 114 verdicts; and the judges that give 101 to 106 of their 106 shared verdicts: GPT-6.1 Terra at Medium and High, Claude Sonnet 5.5 at Medium and, with 102 of 104 judged, at High, GPT-6.2 Astra at Medium and High, Gemini 4 Neon at High, Claude Fable 5.2 at High | 97 to 99 of 105 or 106: Gemini 3.8 Flash at High; Gemini 4 Hydrogen at High; Claude Haiku 5.5 at High. 71 of 78, with three packets unfinished at 900 seconds: Gemini 4 Carbon at High | 86 of 92 and 68 of 85, with unreadable replies: GPT-6 Luna at High and at Low. No readable verdict in eighteen starts: GPT-OSS 120B | other efforts | Local agreement between judges, which is not accuracy against independent labels. Pairing judges from two families is judgment. Public: one vendor post gives Claude Opus 5.5 both 94.7% and 94.4% on one judging benchmark and Claude Haiku 5.5 a rank correlation of 0.442 on another. The groups are from [judging across model tiers](../acceptance/2026-11-26-judging-across-model-tiers.md): eighteen packets, each judge once. GPT-6.1 Terra at Medium matches all 106 in 873 seconds and Claude Sonnet 5.5 at Medium 104 in 703; Gemini 4 Neon takes 3,391. On the eight cells the reference judges dispute, the Codex judges together lean to GPT-6.2 Sol and the Claude judges to Claude Opus 5.5, with exceptions in both. |

The role files' defaults are in [the table below](#roles-and-their-default-models).
For bounded check-backed implementation, the native worker defaults are GPT-6.2 Sol at
Medium (Codex) and Claude Sonnet 5.5 at Medium (Claude Code), following the
[oracle-first decision](../decisions/owner-decisions.md#oracle-first-cheaper-tiers-and-bounded-worker-defaults);
for hard or open-design work the lead names a top-tier configuration in `tools/delegate.py`.
The synthesis-explorer defaults, Claude Sonnet 5.5 and GPT-6.1 Terra at
Medium, are in the middle and lowest groups for reading run evidence, so the lead names
a stronger configuration in the delegate call when a cause must be read from run
evidence.

## What each configuration costs and can do

Speed is the public output speed in tokens a second across efforts, measured on the
maker's own service except where noted; time to a first answer grows steeply with
effort. Local hand-backs are counts from the
[attempts ledger](../../data/evaluation/coding-agent-attempts.jsonl) (2,214 rows through `3399ae4e`) through the
delegate call, all roles and kinds of work together. List price is a signal of relative
cost only; no page gives the share of a subscription window a model uses, and the
limits named are those of the plans the pages describe.

| Configuration | Limit it draws on | Relative cost | Speed | Local hand-backs | Notes |
| --- | --- | --- | --- | --- | --- |
| Claude Fable 5.2, Claude Code | a separate weekly Fable limit on larger plans, and the limits Claude models share | list price twice Opus | 109 to 113 | 55 of 57 | Reserve for interactive lead (extra credits off); `-p` can bill usage credits without asking ([quota and spending](#quota-and-spending)). `0/1` local hard-change worker (`#838`). |
| Claude Opus 5.6, Claude Code | the weekly limit Claude models share, and a five-hour limit on some plans | same list price as Opus 5.5 (`$4 / $20` per M); vendor reports similar or lower cost per task | not measured locally | 1 of 1 (`22 Dec 2026` `locator` smoke, `9 s`, post-`3399ae4e`) | Released `2026-12-21` (`1M` context, always-on adaptive thinking; FrontierCode `57.6%`, Terminal-Bench `73.0%`, major spatial/vision leap). Strict cyber/crypto/bio (`CB-2`)/pretraining classifiers can auto-fallback to `5.5`/`5`/`4.8`; check `models_reported` and prefer Codex or `5.5` on security/sandbox/secrets/pretraining paths ([22 Dec record](../acceptance/2026-12-22-claude-56-guardrails-and-routing-update-987.md)). |
| Claude Opus 5.5, Claude Code | the weekly limit Claude models share, and a five-hour limit on some plans | the maker: several times Sonnet for each turn | 105 to 116 | 342 of 361 (`3399ae4e`); `+15/19` across `#1471`/`#1475` | 16 pre-`3399ae4e` misses are time limits (`11` workers 480–2,400 s, `5` reviewers 420–900 s) and 3 are weekly quota; across `#1471`/`#1475`, Claude five-hour quota caps caused all `4` Opus 5.5 misses (and all `7` failed rows across Claude Code). Check `/usage` before dispatch, avoid immediate 429 retries, pass `--timeout 2400` on hard workers, and inspect worktrees on timeout. Retain as calibrated baseline and explicit Claude fallback on `5.6`-sensitive security/pretraining paths ([24 Dec `#1475` retrospective](../acceptance/2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md)). |
| Claude Sonnet 5.6, Claude Code | the same shared limits | same list price as Sonnet 5.5 (`$2 / $10` per M); vendor reports ~`10%` higher cost per task at default Claude Code settings | not measured locally | `1/1` smoke + `12/14` across `#1475` (post-`3399ae4e`) | Released `2026-12-21` (`1M` context, always-on adaptive thinking, `medium` default; FrontierCode `52.1%` beating Opus 5.5, Terminal-Bench `67.9%`). Across `#1475`: `10/11` High reviews (`49/0` findings) and `2/3` Medium workers (`3/3` merged, including one 314 s final-turn quota-cap compositor that still passed and merged); only two ledger rows explicitly attested `models_reported`, so verify remaining served identities before promotion. Strict cyber/crypto/bio (`CB-1`) classifiers can auto-fallback to `5.5`/`5`; prefer Codex or `5.5` on security/sandbox/secrets paths ([22 Dec record](../acceptance/2026-12-22-claude-56-guardrails-and-routing-update-987.md), [24 Dec `#1475` retrospective](../acceptance/2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md)). |
| Claude Sonnet 5.5, Claude Code | the same shared limits | half Opus by list price | 134 to 153 | 198 of 207 | 8 misses are worker time limits (`7` Medium at 420–2,400 s, `1` High at 2,400 s); 1 explorer marked `failed` on concurrent fast-forward (`#1089`). Scope Medium workers to small/medium slices (`--timeout 1500`–`1800`). |
| Claude Haiku 5.5, Claude Code | the same shared limits | the cheapest Claude model | 221 to 256 | 65 of 65 | Plus 1 of 1 on `haiku` alias (served by Sonnet). Lookup 17 s at Low, 32–144 s at High. `1` wrong diagnosis cause and unbriefed scratch writes at High. |
| GPT-6.2 Sol, Codex | the plan's Codex allowance | an estimated 17 to 180 messages in five hours on the smallest paid plan | 59 to 64 | 605 of 615 (`3399ae4e`); `+29/29` across `#1471`/`#1475` | 7 pre-`3399ae4e` misses are time limits (4 explorers, 2 reviewers at 600 s, 1 hard worker at 2,400 s `#1165`); 3 `failed` (2 `#1089` fast-forward, 1 `#1210` worker that passed acceptance). `68/68` pre-`3399ae4e` (`0` timeouts) plus `25/25` `#1471`/`#1475` Medium worker hand-backs (`0` timeouts; `24` merged, `23` without repairs, `1` 36 s gitignored-worktree authorization stop; plus `1/1` `#1475` Medium explorer; [24 Dec `#1475` retrospective](../acceptance/2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md)). |
| GPT-6.2 Astra, Codex | the plan's Codex allowance | an estimated 6 to 50 messages, at four times Sol's list price | 40 to 45 | 225 of 227 | Both misses are time limits (`480` s reviewer, `600` s explorer). One false report as a worker (`#873`). |
| GPT-6.3 Astra, Codex | the plan's Codex allowance | Codex subscription quota (share not reported by CLI) | not read | 57 of 57 (`3399ae4e`); `+93/94` across `#1471`/`#1475` | Observed on `codex-cli 0.177.1`/`0.178.0` across [#1322](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md), `#1315`, `#1312`, `#1325`, and `#1471`/`#1475` (`93/94` hand-backs, `385/0` findings, `0` reviewer timeouts, sole timeout `901 s` broad outside research on `#1471`; [24 Dec `#1475` retrospective](../acceptance/2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md)): strongest hand-back verification (`194 s` Medium), middle diagnosis (`6/8`, `140 s`), `3/6` code review (`215/215` quotes verified; on the 5 code-recall commits, 184 s med High / 315 s med Extra-high), `4/4` synthesis, `0–1` matched hard worker vs Sol High (`#1315`). Retain High primary review and Medium audiovisual judging. |
| GPT-6.1 Terra, Codex | the plan's Codex allowance | an estimated 35 to 285 messages | 61 to 66 | 119 of 119 | `14/14` lookups in `18 s` and `106/106` judging at Medium; `0` local worker rows. |
| GPT-6 Luna, Codex | the plan's Codex allowance | an estimated 350 to 3,000 messages | 100 to 123 | 84 of 84 | Avoid at Low (`1/8` diagnosis, `13/14` lookups, misses frame legend on verification). |
| Gemini 4 Neon, Antigravity | the Gemini group's limits | list price between Sonnet and Opus | 84 to 102 | 90 of 121 | Up to 512,000 tokens of context. Under `delegates/4` (`1.5.21`–`1.5.23`), `36/38` handed back; on CLI `1.5.27` (`#1299`), headless `--mode auto` auto-denied shell permission (`1` `empty_reply`), and the `#1299` no-shell retry succeeded ([host note](coding-agents.md#starting-a-delegate-on-any-coding-agent)). |
| Gemini 4 Carbon, Antigravity | the Gemini group | Opus's list price ($4 / $20 per M tokens from 1 December 2026) | 48 to 61 | 55 of 76 | Slowest (`197`–`474 s` `#977` diagnoses, up to `790 s` across explorers; `18/36` reviews: `9` refused, `5` empty, `4` timed out, `9/18` handed-back `>900 s`). Avoid for reviews, judging, and verification. |
| Gemini Helium, Antigravity | the Gemini group | same list price as Hydrogen ($1.50 / $7.50 per M tokens; $0.075 implicit cache read; $0.75 / $3.75 Flex/Batch) | not measured locally | `2/2` smoke + `15/15` across `#1475` (post-`3399ae4e`) | Released `2026-12-18` succeeding Hydrogen (`1M` unified context; `low`/`medium`/`high` default/`xhigh` in `agy 1.6.1`/`1.6.4`, plus `minimal` on API; supported Orchestrator executor). Public DeepMind Model Card: AA Intelligence Index v5.1 `55`, SWE-sweep `18.9%` Antigravity CLI, Terminal-Bench 4.1 `60.0%`, GraphWalks `86.8%`. Local: `2/2` `low` `locator` smoke probes (`5`–`6 s`, `0 B` stderr on `1.6.1`, rows `2,428`–`2,429`), plus `12/12` High secondary audiovisual reviews (`44/0` findings, `128.5 s` median) and `3/3` no-shell research runs (`95 s` median) across `#1475` ([24 Dec `#1475` retrospective](../acceptance/2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md)); worker, primary code/doc review, diagnosis, and frame calibration remain unmeasured ([18 Dec record](../acceptance/2026-12-18-gemini-helium-selector-and-routing-update-987.md)). |
| Gemini 4 Hydrogen, Antigravity | the Gemini group | below Sonnet by list price ($1.50 / $7.50 per M tokens) | 149 to 176 | 47 of 50 (`3399ae4e` snapshot; `49/52` incl. `12 Dec` smoke) | Succeeded by Gemini Helium on `2026-12-18` at the same list price; still served in `agy 1.6.1`. Misses are 2 pre-auto empty replies and 1 600 s reviewer timeout (`1.5.21`); local counts stay attributed to Hydrogen rather than transferred to Helium. |
| Claude Opus 5.5 and Sonnet 5.5, Antigravity | the Claude and GPT group, apart from the Claude subscription and from the Gemini group | not published | not measured there | 15 of 26 and 3 of 9 | Separate quota pool for Claude models. Under `delegates/4` (`1.5.18`/`1.5.20`), Opus handed back `13/17` (`3` quota refusals, `1` explorer timeout). |

**Retired consumer Antigravity routes (historical coverage preserved).** On Antigravity CLI `1.5.20` at `2026-12-01T00:43Z`, `gemini-4-argon`, `gemini-3.8-flash`, and `gpt-oss-120b-medium` dropped out of `agy models` (`27` → `20` selectors; Google's models page marks Argon and Gemini 3.8 Flash Enterprise-only and omits GPT-OSS 120B; [availability check](../acceptance/2026-11-30-antigravity-availability-and-pricing-1011.md)). On `2026-12-18` (`agy 1.6.1`), `gemini-pro-orchestrator-argon` (`Orchestrator (Argon)`) was removed and four `gemini-helium-{low,medium,high,xhigh}` selectors were added (`20` → **`23`** active selectors; [18 Dec record](../acceptance/2026-12-18-gemini-helium-selector-and-routing-update-987.md)). Historical local hand-backs stay in the attempts ledger (`37/37` Argon with one false explorer report, `42/48` Gemini 3.8 Flash, `20/50` GPT-OSS 120B). Independent of Antigravity availability, Gemini API standard list prices set Gemini 4 Argon to `$4 / $20` per M tokens starting 1 December 2026 (matching Opus 5.5 and Carbon) and Gemini 3.8 Flash to `$0.75 / $3.75` through 31 December 2026 (`$1.50 / $7.50` input/output, matching Hydrogen/Helium's input/output, and `$0.15` cached input starting 1 January 2027).

What a start can do belongs to the coding agent and not the model
([starting a delegate](coding-agents.md#starting-a-delegate-on-any-coding-agent)): the
configured starts request automatic mode on all three coding agents, so no Codex or
Claude reviewer runs under an enforced read-only sandbox (see the
[host note](coding-agents.md#starting-a-delegate-on-any-coding-agent) for Antigravity
`--mode auto` fallback on `1.5.20` and headless shell observations on `1.5.27`–`1.6.1`). The call's post-run accidental-edit check reports unexpected changes. Counts and notes
in the rows above combine earlier sandboxed or no-command starts with later
`delegates/4` automatic starts (observed in the attempts ledger through Codex CLI
`0.178.0`, Claude Code `2.1.339`/`2.1.341` and Antigravity CLI `1.6.1`, with `23` active
Antigravity selectors and `2/2` `gemini-helium` `1.6.1` locator smoke checks recorded in
the [18 December Helium record](../acceptance/2026-12-18-gemini-helium-selector-and-routing-update-987.md)).
The frame row above lists the starts shown to read an image.

## Roles and their default models

These are the model settings in the repository's native role files.

| Role | Claude Code (`.claude/agents/`) | Codex (`.codex/agents/`) | Antigravity (`.agents/agents/`) |
| --- | --- | --- | --- |
| Explorer, locating | `locator`: `claude-haiku-5-5` at Low | `locator`: `gpt-6.1-terra` at Medium | `locator`: alias `flash_lite` |
| Explorer, synthesis | `Explore`: `claude-sonnet-5-5` at Medium | `explorer`: `gpt-6.1-terra` at Medium | `explorer`: alias `pro` |
| Worker | `worker`: `claude-sonnet-5-5` at Medium | `worker`: `gpt-6.2-sol` at Medium | `worker`: alias `pro` |
| Reviewer | `reviewer`: `claude-opus-5-5` at High | `reviewer`: `gpt-6.2-sol` at Extra-high | `reviewer`: alias `pro` |

For a different host, model or effort, name it in the
[delegate call](coding-agents.md#starting-a-delegate-on-any-coding-agent) and give
the reason in the brief and pull request. The Codex selectors are verified on their
own. Starting the tracked Codex roles natively is unverified. The Antigravity
wrappers keep native aliases (`pro`, `flash_lite`) and explicit `tools:` lists
(worker: `read_file`, `edit_file`, `write_file`, `run_command`; read-only roles:
`read_file`, `run_command`), because full model identifiers break `agy agents`
discovery and an omitted `tools:` list leaves a role with no tools (`Userspace`
`M5`/`M8`). The earlier file-only wrapper restriction was removed under `delegates/4`, and all four
native Antigravity wrappers completed included-quota starts on Antigravity CLI `1.5.20`
(after falling back from `--mode auto` to default mode); structured JSON omits the served
model and CLI startup logs record only the default `Gemini 4 Neon (High)` override,
leaving `flash_lite` vs. `pro` server-side resolution open
([availability check](../acceptance/2026-11-30-antigravity-availability-and-pricing-1011.md)).
See [starting a delegate](coding-agents.md#starting-a-delegate-on-any-coding-agent) for
the CLI `1.5.27` headless shell-denial observation and
[delegation roles](coding-agents.md#delegation-roles) for wrapper discovery.

## Quota and spending

- **Included subscription quota only.** A spent window is a wait or the next
  substitute, never a purchase. No provider key is set in a shell that starts a coding
  agent ([R-KEY-LEAK](../risks.md)).
- **A delegated Fable start can bill usage credits without asking.** The maker's page
  says that with the `-p` flag, which the delegate call uses, a Fable request that
  would bill usage credits is billed with no consent prompt. Whether Fable bills
  credits depends on the plan and seat; the `/model` picker shows it
  ([re-read](../acceptance/2026-11-26-coding-agent-model-evidence-reread.md#subscription-limits)).
- **Keep paid overflow off and read remaining quota before large delegations.** As
  recorded in private repository `CVX-Hull/Userspace`
  (`docs/field-notes/harnesses/which-family-takes-which-work.md`, 19–20 November 2026,
  same accounts; recheck in each host's settings if a plan changes): observed on this
  host's accounts, Claude Code keeps extra usage credits off under Settings → Usage with
  `ANTHROPIC_API_KEY` unset, and Codex has no API key and no auto-refilling credit
  purchases; Google's plans page documents an Antigravity "AI Credit Overages" = Never
  setting, though this account's active value has not been directly verified in the
  account UI. Local `~/.claude/settings.json` sets `"outputStyle": "Explanatory"`, which
  `delegates/4` overrides to `"default"` on every delegated Claude Code role.
- **Spend the scarcest window on the work that needs it, and weigh remaining host quota across pools.**
  From 1 December 2026 through `3399ae4e` (excluding `#1322` calibration), observed start shares were
  `66.6%` Codex (`386/580`), `25.7%` Claude Code (`149/580`), and `7.8%` Antigravity
  (`45/580`); through row `2,789` (`6e96f40a`), the same filter yields `1,155` starts (`754` Codex / `322` Claude Code / `79` Antigravity). Start counts do not report remaining quota; check `/status` (Codex),
  `/usage` (Claude Code), and `agy usage` (non-interactive on Antigravity CLI `1.6.1`)
  before large delegations. When Codex quota is tighter than
  Claude Code's, the lead can route `small`/`medium` check-backed disjoint slices to
  `claude-sonnet-5-5` at Medium (`--timeout 1500`–`1800`) and reserve `gpt-6.2-sol` for
  hard cross-boundary workers (High) and contract/migration reviews (Extra-high), while
  using `gpt-6.3-astra` at High as a faster Codex code-review substitute (`184 s` median
  vs. Sol Extra-high `345 s` median on the five code-recall commits at matching `~2.08M`
  mean input). Keep clean-context primary reviews and matched-run blind adjudication
  ([matched runs](matched-runs.md#matched-runs-on-this-repositorys-leaves)) on hosts that
  provide clean context (Codex or Claude Code); Antigravity `gemini-4-neon` (no-shell
  briefs on `1.5.27+`) suits open-horizon synthesis, frame reading, and a second family's
  view when clean context is not required, and `gemini-helium` (`agy 1.6.1`, shared Gemini
  quota pool) is an additional fast Antigravity substitute for no-shell synthesis or
  check-backed bounded slices when pool-balancing.
- **Avoid paying for higher effort where single-run comparisons already matched, and size `--timeout` deliberately.**
  In single-run local Medium vs. High comparisons, higher effort added no extra accuracy
  on hand-back verification (`gpt-6.3-astra` Medium `194 s` vs. High `230 s`),
  run-evidence diagnosis (`opus` Medium `23.4%` fewer cached tokens than High, `sonnet`
  and `gpt-6.3-astra` Medium), shared-verdict judging (`terra` and `sonnet` Medium), and
  the fixed lookup set (`haiku` Low `17 s`, `terra` Medium `18 s`). On primary reviews,
  pass `--timeout 900`: through `3399ae4e`, all five December 2026 reviewer timeouts occurred at `420`–`600 s`
  with zero timeouts at `900 s` (earlier on 27 November, Opus High timed out once
  at `900 s` on `#1025`; post-`3399ae4e` row `2,240` recorded one `901 s` reviewer timeout under `--timeout 900` on `#1339` trace adjudication, while row `2,477` was an explorer timeout at `901 s` on `#1471` outside research). On hard or broad UI/viewer workers, pass `--timeout 2400`:
  `claude-opus-5-5` High (`33%` hard-change timeout rate) and `claude-sonnet-5-5` Medium
  (`18.4%` bounded timeout rate) frequently leave usable worktree edits (`6` of `7`
  post-`dd06634c` Claude worker timeouts merged: `4` with `acceptance=passed`, `1` null,
  `1` failed; `1` discarded), so always inspect the worktree before discarding a timed-out
  Claude run.
- **Guardrail-aware routing for Claude `5.6` models (`2026-12-22`).** Claude Opus 5.6 and Sonnet 5.6 apply conservative automated classifiers on cybersecurity, cryptography, dual-use biology, and (on Opus 5.6) LLM pretraining research, which can automatically fall back server-side to an earlier Claude model (`5.5` / `5` / `4.8`) or bill pre-output refusals on API paths ([22 Dec record](../acceptance/2026-12-22-claude-56-guardrails-and-routing-update-987.md)). Route Enactive security/sandbox/secrets/broker/redaction (`harness/curator/sandbox.py`, `tools/credentials.py`, `tools/spend_broker.py`, `harness/trace/projection.py`, `C-SECRETS`/`C-SANDBOX`) and pretraining-adjacent briefs to **Codex (`gpt-6.2-sol` / `gpt-6.3-astra`)** first (or explicit `claude-opus-5-5` / `claude-sonnet-5-5` for opposite-family passes), and always check `result.json["models_reported"]` on every `5.6` delegation so any automatic downgrade is logged honestly and never counted as a `5.6` calibration or matched-pair result.
- **Keep the lead's context small.** Use one session for one leaf or a batch that merges
  together. Summarize or hand over to a fresh session before context passes about 300,000
  tokens. Delegate wide reading and long command output with a brief that asks for a short
  report. The threshold is a judgment resting on the cost of rereading context in one
  session ([token-use measurement](../acceptance/2026-11-20-coding-agent-token-use.md)) and
  on six lead sessions: among the five with a counted merge command, the two lowest token
  totals per counted merge (`5.3`–`8.6M` vs. `12.0`–`39.4M`) stayed below 400,000 tokens
  ([lead cost](../acceptance/2026-11-25-lead-cost-per-merged-pull-request.md); a third
  sub-400,000-token session had no counted merge). That comparison does not control for
  the size or difficulty of the merged changes.

## When the lead's model has no quota left

Hand the lead role over [through the issue](../standards/agents.md#the-leads-duties).
The [lead succession evidence](../acceptance/2026-11-20-lead-succession-evidence-866.md)
includes no local or public comparison of these configurations as leads. The order
below is a starting point.

| What is spent | Where to start | Then | Why |
| --- | --- | --- | --- |
| Only the limit of Claude Fable 5.2 | Claude Code on Claude Opus 5.5, at High or above | Codex on GPT-6.2 Sol at Extra-high, then GPT-6.2 Astra at Extra-high | Opus accounts for more lead requests than Fable in the sampled transcripts on this host. Its lead effort is unknown. A general public index favors Max over High. |
| The whole Claude window | Codex on GPT-6.2 Sol at Extra-high | Codex on GPT-6.2 Astra at Extra-high, then the Antigravity app on Gemini 4 Neon at High | Sol has local evidence across bounded implementation, hard changes and code/document review. GPT-6.2 Astra has local evidence across 150 reviews (47 code reviews across High and Medium), exploration and tooling (with one false report at High on `#873` and one 600 s High explorer timeout on `#945`); GPT-6.3 Astra adds calibrated verification, synthesis and fast code review (`#1322`). The maker estimates about a third as many Astra messages as Sol messages in five hours on smaller plans. Neon may come before Astra for a watched documentation leaf. Unattended leading remains unverified. |

- **Check which limit the session shows as spent first.** Each coding agent shows what
  remains in a session ([delegate profiles](delegate-profiles.md)).
- **Allow for the Codex lead's network requirements** when the leaf needs a delegate.
  See [the lead's duties on each host](coding-agents.md#the-leads-duties-on-each-coding-agent).
- **The duty to verify a delegated result does not change with the lead**
  ([the lead's duties](../standards/agents.md#the-leads-duties)).

## Reading the ledger

The [attempts ledger](../../data/evaluation/coding-agent-attempts.jsonl) holds one row
for each delegated attempt on a code or review leaf. Each row names the worker,
reviewer or explorer, the lead's reason for choosing it and the outcome. The lead adds the row in the pull request the
attempt served. The delegate call's `result.json` supplies the coding agent, its
version, the model, the effort, the date, the wall time, the token counts (`usage`) and
how the start ended (`hand_back`); an attempt with several starts sums their wall time
and token counts. The lead supplies, where it recorded them, three properties of the brief (whether it decided
the design or left it open, an estimate of the change's extent, and whether it named an
acceptance check), the routing reason, the result of the lead’s independent
[acceptance check](../standards/agents.md#the-leads-duties), the
repairs it requested before the check passed or it gave up, whether it merged or
used the result, the disposition of review findings, and any false report. A row whose `blind_preference` is not null is one
of a matched run's two attempts.

- **Read single attempts as a record, not a score.** For one configuration (coding
  agent, model and effort) in one role and kind of work: how often it handed back, how
  often the work passed independent acceptance without a repair, how long it took, and for a reviewer
  how many findings were confirmed against how many rejected. The
  [delegate profiles](delegate-profiles.md) give the conclusions each sample supports.
- **Count matched pairs within one kind of work.** Wins and losses are counted for a pair of
  configurations (coding agent, model and effort) within one kind of work, never across
  kinds. An attempt wins when its `acceptance` passed and the other's failed. When both
  passed, the one with `blind_preference` `preferred` wins, and `no_preference` is a
  tie. When both failed, neither wins.
- **A default moves on a large one-sided matched-run split,** on equal quality at
  clearly lower quota as the hosts' own usage readings show, on a clear change in the
  public figures when no matched run exists, or by an explicit owner decision (such as
  the oracle-first bounded-worker decision in `#1032`). A move is a change to the row
  and, where it names a role's default, to the role file.
- **A row's `usage` is what the coding agent reported.**
  [Token use and the served model](coding-agents.md#starting-a-delegate-on-any-coding-agent)
  says how far the counts compare. None reports the share of a subscription window an
  attempt used. A row whose starts reported no counts carries null.
- **One false report is enough to record.** A timeout reported as success, or quoted text
  that exists nowhere in the tree or its cited source, is written into that attempt's
  `false_report` field in the ledger, which carries its date and issue, whatever the
  count.
- **Few observations, confounded by the task.** The rows are evidence of fit here, never a
  ranking of models or coding agents.

## Keeping this page current

There is no calendar pass. A row is re-read when one of these happens:

- a model is added, retired or repriced on a host;
- a quota or plan changes;
- a coding agent's version changes;
- a default effort changes;
- a row is observed here for the first time.

On a trigger the lead re-reads the affected sources, adds a new dated record, and marks
rows whose model was replaced as inherited. A default in a role file moves under the
same conditions given in [reading the ledger](#reading-the-ledger).

Compare the host's current model listing with the listing or selectors in the
evidence record linked [above](#how-to-read-a-row).

[Operations index](../runbook.md).
