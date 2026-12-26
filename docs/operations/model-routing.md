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

Start with the least expensive configuration that can pass the independent
check for this task. A test that exercises only parsing cannot verify gameplay
interpretation. When the main risk is a bad decision, reserve capacity for design,
diagnosis or primary review. The [owner's rule](../decisions/owner-decisions.md#oracle-first-cheaper-tiers-and-bounded-worker-defaults)
and [review workflow](../workflows/review.md) govern scope and independence.

Use the [26 December evidence](../acceptance/2026-12-26-project-retrospective-and-engineering-routes-1565.md#what-the-delegates-actually-did)
for the local denominators and the [catalog](../acceptance/2026-12-26-project-retrospective-and-engineering-routes-1565.md#catalog-and-public-comparison)
for all listed starts and public tests. Numbers belong to a model, effort, host
and task. A successor inherits advice provisionally until observed. A reply
can fail acceptance. A timed-out worker can leave a passing diff.

## Route by kind of work

Sol means GPT-6.2 Sol and Terra means GPT-6.1 Terra throughout this table.
Astra versions are explicit. Claude choices use Claude Code and Gemini choices
use Antigravity. Use the [host instructions](coding-agents.md#starting-a-delegate-on-any-coding-agent)
for exact starts, clean context and served-model attribution.

| Kind of work here | Start here | When to switch or limit the claim |
| --- | --- | --- |
| Hard change across harness, protocol and bridge that must merge | Sol High for a delegate. An interactive lead may use Fable 5.2 High only with confirmed included eligibility. | Sol Extra-high for unresolved design. Opus 5.6 High is a provisional general alternative, Opus 5.5 High a calibrated alternative with substantial timeout risk. Keep independent cross-family review. Never delegate Fable headlessly. |
| Bounded implementation from a written brief | Sol Low for small deterministic edits, Sol Medium for broader checked work. Sonnet 5.5 Medium for a disjoint checked slice on the Claude pool. | Sonnet 5.6 Medium is the first visual challenger with a real rendering check and verified identity. Terra Medium has implementation evidence from Userspace M21 only, with no local worker rows. Without a sufficient check use Sol Extra-high or return the design to the lead. |
| Exploration that needs synthesis across files | Gemini 4 Neon Extra-high for no-shell synthesis. Terra Medium or Sonnet 5.5 Medium for a checkable inventory. | For shell-dependent judgment use Sol High, Opus 5.5 High or GPT-6.3 Astra High. Helium High or Extra-high can read a bounded no-shell brief. A partial inventory needs explicit exclusions. |
| Locating files and mechanical sweeps | Haiku 5.5 Low or Terra Medium | Prefer either to a large reviewer. Use a synthesis start if the answer requires inference. Avoid Luna Low on complete inventories. |
| Shell, checks and Python tooling | Sol Low or Medium when a command settles correctness | Neither Sonnet 5.5 Medium nor Terra Medium has local tooling rows. Consider Terra on Userspace M21 evidence or Sonnet on bounded work only when independently checked. Sol High for unresolved failures. Avoid relying on headless Antigravity shell access. |
| Reading run ledgers, logs and tables | Opus 5.5 Medium for [diagnosis](../acceptance/2026-11-26-run-evidence-diagnosis.md) (8/8), Sonnet 5.5 Medium for directly checkable extraction | GPT-6.3 Astra Medium for a conservative second reading. Both Claude starts [misread #445](../acceptance/2026-12-26-project-retrospective-and-engineering-routes-1565.md#where-the-averages-mislead). Recompute amounts and inspect publication boundaries. Separate observation from inferred cause. |
| Reading retained game frames | Terra Medium or Sonnet 5.5 Medium for text and buttons | Haiku 5.5 High or Hydrogen High on the same limited task. Map, temporal and occlusion judgments require their own evidence. |
| Standards and pull-request prose | Lead or author's family. Sol Medium for short reports, Opus 5.5 High for complex flow | Apply [reviewability guidance](../standards/documentation.md#writing-for-a-reviewer). A second author is rarely useful for a mechanical rewrite. |
| Acceptance and design records | Lead owns interpretation, verdict and integration | Opus 5.5 High can draft from fixed evidence. A returned draft cannot decide acceptance. |
| Research on outside systems | A capable start that can fetch the primary source, e.g. Sol High or GPT-6.3 Astra High | Neon Extra-high or Helium High when source access works without shell. If access fails, report the gap. Verify dates, versions and quoted claims at source. |
| Review of code | Clean context across families, Sol High or Extra-high, GPT-6.2 Astra High, or Opus 5.5 High | GPT-6.3 Astra High for a time-sensitive review. Opus 5.6 High is provisional. Sonnet 5.5 or 5.6 High for a secondary view. A zero-finding reply gives no recall guarantee. |
| Review of documents | Clean Sol Extra-high for contracts and migrations, Opus 5.5 High across families from Codex | GPT-6.3 Astra High or Extra-high, GPT-6.2 Astra High or Sol High. A second family can supply the one review where called for. Do not add a second review for a decision-log-only change. |

## Tiers by kind of work

The [delegate profiles](delegate-profiles.md#what-to-weigh) distinguish recall,
lookup, diagnosis, judging and verification. For fixed-key judging start with
Terra Medium or Sonnet 5.5 Medium. For checking supplied statements against
files, Sonnet 5.5 Medium or GPT-6.3 Astra Medium are good fits. The lead still
verifies. For audiovisual critique, GPT-6.3 Astra Medium and a Helium High
secondary reading have [episode evidence](../acceptance/2026-12-24-stage2-full-retrospective-closeout-and-cleanup-1475.md).
Only the owner can settle watchability.

A public coding index combines patch, terminal and repository questions. Favor
local matched evidence over a small aggregate gap. Keep Sol High ahead of
GPT-6.3 Astra High for hard changes. Favor High over Extra-high for routine
Astra 6.3 substitution when quota is tight. Avoid generalizing Helium Low
locator success to broad synthesis. Neither Max nor a longer reasoning mode is
an automatic escalation. Use [matched runs](matched-runs.md#matched-runs-on-this-repositorys-leaves)
for a consequential mergeable comparison and [ledger rules](#reading-the-ledger)
for moving a default.

## What each configuration costs and can do

| Constraint | Consequence for routing |
| --- | --- |
| Quota is per service and sometimes shared within it | Read the remaining window in the host. Two Gemini selectors can exhaust the same allowance. Changing from Claude Code to a Claude model on Antigravity also changes tools, attribution and review eligibility. |
| Public API cost and host subscription usage have different units | Use [public task time and effort](../acceptance/2026-12-26-project-retrospective-and-engineering-routes-1565.md#public-work-on-the-same-hosts) and [local wall time](../acceptance/assets/engineering-attempts-through-5549865e.csv) as planning evidence. Compare billed usage only within a known accounting scheme. |
| A selector may be listed but untested, renamed or retired | Keep legacy observations with their original identifiers. The [earlier availability check](../acceptance/2026-11-30-antigravity-availability-and-pricing-1011.md) covers retired Argon, 3.8 Flash and GPT-OSS. Orchestrator aliases and unobserved older models have no automatic place in the fallback order. |
| A service may substitute a model | Prefer Codex for security, sandbox, secrets, broker, redaction or pretraining-adjacent work. Use an explicit 5.5 identifier for a Claude family check there. On every 5.6 start inspect `models_reported`. Exclude absent, mixed or downgraded identities from 5.6 calibration and matched comparisons. See [host evidence](coding-agents.md#starting-a-delegate-on-any-coding-agent). |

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
the reason in the brief and pull request. The catalog records listed Codex selectors. A native role launch is a separate observation. The Antigravity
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
- **Use host readings for remaining quota.** Check `/status`, `/usage` or
  `agy usage` before a large delegation. Keep clean-context primary reviews
  and blind comparisons on Codex or Claude Code. Prefer a smaller checked
  slice to a large monolithic assignment.
- **Size the time allowance to the task.** Start at `--timeout 900` for
  primary review, 1500–1800 seconds for a small or medium Claude worker and
  2400 for hard or broad UI work. Even 2400 seconds can expire before a reply.
  Inspect the worktree after timeout and
  check any retained edits. The [December evidence](../acceptance/2026-12-26-project-retrospective-and-engineering-routes-1565.md#where-the-averages-mislead)
  shows why the timeout and acceptance fields must stay separate.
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
| Only the limit of Claude Fable 5.2 | Claude Code on Claude Opus 5.5, at High or above | Codex on GPT-6.2 Sol at Extra-high, then GPT-6.2 Astra at Extra-high | Opus accounts for more lead requests than Fable in the sampled transcripts on this host. Its lead effort is unknown. The order is a judgment about continuity. |
| The whole Claude window | Codex on GPT-6.2 Sol at Extra-high | Codex on GPT-6.2 Astra at Extra-high, then the Antigravity app on Gemini 4 Neon at High | Sol has local evidence across bounded implementation, hard changes and code/document review. Both Astra versions have local review evidence. GPT-6.3 Astra High is also a substitute for review and verification. Read actual quota in the host. Neon may come before Astra for a watched documentation leaf. Unattended leading remains unverified. |

- **Check which limit the session shows as spent first.** Each coding agent shows what
  remains in a session ([delegate profiles](delegate-profiles.md)).
- **Allow for the Codex lead's network requirements** when the leaf needs a delegate.
  See [the lead's duties on each host](coding-agents.md#the-leads-duties-on-each-coding-agent).
- **The duty to verify a delegated result does not change with the lead**
  ([the lead's duties](../standards/agents.md#the-leads-duties)).

## Reading the ledger

The [attempts ledger](../../data/evaluation/coding-agent-attempts.jsonl) holds one row
for each recorded delegated attempt. Each row names the worker,
reviewer, explorer or locator, the lead's reason for choosing it and the outcome. The lead adds the row in the pull request the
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

- **Use single attempts as case evidence.** For one configuration (coding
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
