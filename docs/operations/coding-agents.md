---
owner: maintainer
review_trigger: Supported coding-agent host, delegation, permission or MCP entry changes
status: active
---

# Coding-agent hosts

The lead's coding agent is engineering tooling. Project instructions, standards
and gameplay design are host-neutral; this page is the one place that maps them
to each supported coding agent. Codex, Claude Code and Antigravity may each lead
engineering and gameplay work, as the owner decided
([decision log](../decisions/owner-decisions.md#all-harnesses-on-auto-with-lightweight-accident-checks)),
and a lead on one may hand the role to a lead on another. None is a
deciding player host or a fallback for one: gameplay runs only through the
[player host contract](../contracts/player-host.md).

## Instructions

| | Codex | Claude Code | Antigravity |
| --- | --- | --- | --- |
| Reads | [`AGENTS.md`](../../AGENTS.md) | [`CLAUDE.md`](../../CLAUDE.md) | [`AGENTS.md`](../../AGENTS.md), loaded without being asked |
| Rule | Single instruction source. | Imports `@AGENTS.md`; adds no rules. | Single instruction source. |

Change instructions only in `AGENTS.md`, the documents it links and the shared role
instructions in `.agents/roles/`.

### Workflow skills

Host-neutral playbooks live under `docs/workflows/` as the single source of truth.
Where a workflow benefits from progressive-disclosure skill discovery across all three
coding agents, track regular-file thin `SKILL.md` wrappers (standard `name` and
`description` frontmatter only, pointing directly to the owning `docs/workflows/` page,
with no duplicated rules and no symlinks):

| Host | Discovered project skill path |
| --- | --- |
| Codex | `.agents/skills/<name>/SKILL.md` |
| Antigravity | `.agents/skills/<name>/SKILL.md` |
| Claude Code | `.claude/skills/<name>/SKILL.md` |

## The lead's duties on each coding agent

[S-AGENT](../standards/agents.md#the-leads-duties) assigns these duties to the lead.
The lead weighs the [delegate profiles](delegate-profiles.md) before choosing whom to
start. The Antigravity app's documented scope is one watched documentation leaf. Its
version and approval mode are unknown. [App evidence](../acceptance/2026-11-19-antigravity-lead-trial-810.md).

| Duty | Codex | Claude Code | Antigravity |
| --- | --- | --- | --- |
| Delegate with clean context | Start the named role with `fork_turns=none`. | Start the named role as a fresh agent. | Give the sub-agent the whole brief as its first message. For a clean review, use the route under [delegation roles](#delegation-roles). |
| Choose the delegate for the task | Run the [delegate call](#starting-a-delegate-on-any-coding-agent) from the lead's shell. | Run the delegate call from the lead's shell for any of the three hosts. | Run the delegate call from the lead's shell for any of the three hosts. |
| Keep one writer per checkout | Create the worker's worktree under `.runtime/ephemeral/worktrees/<leaf>` and name it in the brief. | Use `isolation: worktree` or a worktree the lead creates. | Create a worktree for the worker and name its owned paths in the brief. |
| Verify a delegated result from files and tests | Inspect the diff and verify the check under S-AGENT. | Inspect the diff and verify the check under S-AGENT. | Inspect the diff, verify the check under S-AGENT and verify each quoted passage against its file. The lead taking over or merging checks the session's report against the files. |
| Commit before review | Commit through the hook in the worktree and give the reviewer that commit. | Commit through the hook in the worktree and give the reviewer that commit. | Commit through the hook in the worktree and give the reviewer that commit. |
| Wait on CI | Watch in the waiting turn. | Start the watch in the background. | Watch in the waiting turn. The app and CLI have different [merge permissions](#waiting-on-ci). |
| Ask the owner a structured question | Use the host's [approval mechanism](#owner-approvals). | Use `AskUserQuestion`. | The app supports [structured questions](#owner-approvals). |
| Hold the runtime | One lead holds builds, installs and gameplay. | One lead holds builds, installs and gameplay. | One lead holds builds, installs and gameplay. Builds and installs are unverified. |
| Hand over through the issue | Replace the issue description with `gh`. | Replace the issue description with `gh`. | Use `gh`. Handover from an Antigravity lead is unverified. |

An Antigravity lead session may run unattended, by the owner's decision of
21 November 2026 in the [decision log](../decisions/owner-decisions.md#the-lead-trials-are-not-run). None has
run, so unattended approvals remain unverified.

## Delegation roles

[S-AGENT](../standards/agents.md) names roles; each host supplies the mechanism.
Role definitions are tracked in this repository, as the owner decided
([decision log](../decisions/owner-decisions.md)): one shared instruction per role in
`.agents/roles/`, and a thin wrapper per host that names the model and points to it, in
`.claude/agents/`, `.codex/agents/` and `.agents/agents/`. On Claude Code a project
definition takes precedence over a user's own definition of the same name. The
Antigravity CLI lists the wrappers from the main checkout. They are missing from
the listing in a worktree and in a scratch copy. The cause is unknown. No
Antigravity lead is on record starting a tracked wrapper. The
[role defaults](model-routing.md#roles-and-their-default-models) apply to native
starts. To name a different host, model or effort, use the
[delegate call](#starting-a-delegate-on-any-coding-agent).

The explorer role has two forms. Locating (where a file, rule or name is) runs on the
smallest model. Synthesis (a question answered from evidence across files) runs on a
larger one.

| Role | Codex | Claude Code | Antigravity |
| --- | --- | --- | --- |
| Explorer, locating | `agent_type` locator | `subagent_type` `locator` | The `locator` role file. |
| Explorer, synthesis | `agent_type` explorer | `subagent_type` `Explore` | The `explorer` role file. |
| Worker, owned paths | `agent_type` worker with `fork_turns=none` in a separate worktree | `subagent_type` worker, fresh agent, `isolation: worktree` | The `worker` role file in a worktree the lead creates. |
| Reviewer, clean context | `agent_type` reviewer with `fork_turns=none` | `subagent_type` reviewer, fresh agent | The native role is `reviewer`. Antigravity keeps summaries and a `brain` directory between conversations. Whether a later conversation reads them is unknown, so an Antigravity review counts only as a second family's view. For clean-context review, start a Codex or Claude Code reviewer through the [delegate call](#starting-a-delegate-on-any-coding-agent), use a fresh native reviewer on either host, or hand the leaf to a lead there. |

### Starting a delegate on any coding agent

A lead on any of the three coding agents starts a worker, a reviewer or an explorer on
any of the three with one call. This one starts a Codex worker; it runs from the main
checkout or a worktree, with the main checkout's Python
([environment facts](#environment-facts-for-agents)):

```sh
"$(git rev-parse --git-common-dir)/../.venv/bin/python" tools/delegate.py \
  --coding-agent codex --model gpt-6.2-sol --effort xhigh --role worker \
  --brief "$SCRATCH/brief.txt" --worktree "$WORKTREE" --out "$SCRATCH/worker-run" \
  --check "$ACCEPTANCE" --timeout 2400
```

`--coding-agent` is `codex`, `claude-code` or `antigravity`; `--role` is `worker`,
`reviewer`, `explorer` or `locator`; `--check`, `--timeout` and `--owned-paths` are optional.

- **The lead names the delegate; the call starts it.** The coding agent, model, effort
  and role have no default, and the call holds no preference among them
  ([choosing the delegate](../standards/agents.md#the-leads-duties)). `MODEL` and
  `EFFORT` are that coding agent's own names for them. `--list` prints every coding
  agent and role that can be named.
- **Brief and worktree.** `BRIEF_FILE` holds a brief from the
  [template](../standards/agents.md#brief-template), or is `-` for standard input.
  The call puts the role's instruction ahead of it: read and follow
  `.agents/roles/<role>.md`. `WORKTREE` is where the delegate works; a worker gets a
  worktree of its own that the lead created. `OUT` is a directory in the lead's scratch
  space, outside the checkout; the call writes the brief as sent, the reply, the run's
  output, `result.json` and a pre-filled `attempt-row-draft.json` (`coding-agent-attempt/3`
  with all run-known fields populated) there.
- **What comes back.** The call prints a result and then the hand-back, and exits with
  0 when there is a hand-back and 1 when there is none. The result names the delegate,
  its version, the wall time, the commits made in the worktree during the run, the paths
  left uncommitted there and one outcome: `handed_back`; `failed_start` (the command is missing or
  could not be run); `empty_reply` (exit code 0 and no reply, which is a failed run; its detail says when
  the output could not be read as the record the reply comes in);
  `refused` (a run that failed, reported a structured error or returned nothing, whose output carries a quota or
  sign-in message); `failed` (any other non-zero exit, or an exit-0 structured error such as `is_error: true` or a non-ok status/subtype);
  `timed_out` (the delegate and everything it started are stopped, or an exit-0 structured record reports a timeout such as `error_max_turns` or `print_timeout`);
  `unexpected_edits` (the post-run check found edits the role should not have made; see
  the accidental-edit checks below); or `unavailable` (the role is
  recorded as having no start that works on that coding agent). When `outcome` is not
  `handed_back`, any diagnostic reply text stays on disk in `reply.md` while `hand_back`
  is null. `unexpected_edits` exits 1 and the result lists `changed_paths`; the
  attempt-row draft records it as `failed`. After any outcome but the first the call
  starts nothing else: the lead decides what to try next.
- **Token use and the served model.** Each start turns on the coding agent's
  machine-readable output, and the result carries what that output reports: `usage`,
  with `input_tokens`, `cached_input_tokens`, `cache_write_input_tokens` and
  `output_tokens` summed over the run, and `models_reported`, the models the coding
  agent says it served. A name the coding agent does not report is null. Codex and
  Antigravity report no served model, and Antigravity reports no cache writes. Claude
  Code's `input_tokens` leaves cached tokens out, Codex's includes them, and
  Antigravity CLI `1.6.1` was observed reporting `cached_input_tokens > input_tokens`
  (`28,517` vs. `21,038` on `gemini-helium` Probe 2;
  [18 December Helium record](../acceptance/2026-12-18-gemini-helium-selector-and-routing-update-987.md)),
  showing `input_tokens` cannot be a superset containing all `cache_read_tokens` on
  `1.6.1` (exact Antigravity token-accounting semantics remain undocumented in headless
  CLI docs). Compare token counts within one coding agent, not across
  them. A coding agent prints its counts when a turn ends, so a run stopped at its time
  limit may report none. Name a Claude model by its full identifier and compare
  `models_reported` with it: the alias `haiku` is served by Claude Sonnet 5.5 on this
  host ([probes](../acceptance/2026-11-25-delegate-start-probes.md)), and
  `claude-opus-5-6` / `claude-sonnet-5-6` (served via Claude Code `2.1.341` with one
  non-fatal `unrecognized_model` `stderr` notice) can trigger server-side safeguard
  fallback to an earlier Claude model on sensitive cyber, crypto, bio, or (on Opus 5.6)
  LLM pretraining prompts ([22 December record](../acceptance/2026-12-22-claude-56-guardrails-and-routing-update-987.md)),
  making `models_reported` inspection mandatory on every `5.6` delegation (excluding
  `null`, downgraded, or ambiguous runs from `5.6` calibration and matched comparisons).
- **Assign acceptance once.** With `--check`, assign the final command to the
  wrapper. It executes in the worktree after hand-back and records both the
  result and what the worker observed during development. For a worker who
  left execution to the wrapper, the worker’s answer is `not run`.
  This is the lead’s independent execution under [S-AGENT](../standards/agents.md#the-leads-duties).
  The wrapper uses `--timeout` for acceptance unless `--check-timeout` overrides it.
  Without either limit it waits indefinitely. Pass explicit limits (`900 s` for primary reviews,
  `1500`–`1800 s` for small/medium Claude workers, `2400 s` for hard or broad UI/viewer
  workers) and inspect a timed-out Claude worktree before discarding edits.
- **Output parsing and concurrent checkouts.** Claude Code and Antigravity replies are
  parsed as a single JSON payload on `stdout`, so any non-JSON banner printed to `stdout`
  prevents reply and usage parsing (`usage: null`, while the final outcome may still be
  `refused`, `failed`, `timed_out`, or `empty_reply`). Avoid moving `HEAD` in a checkout
  while read-only delegates run inside it: the post-run Git snapshot changes a
  `handed_back` outcome to `unexpected_edits` (or adds detail to an already unsuccessful
  run; `#1089`).
- **The hand-back is a report.** The lead still reads the diff and checks quoted
  passages against the tree
  ([verify a delegated result](../standards/agents.md#the-leads-duties)). The call does
  not commit, merge or push.

[Delegate definitions](../../.agents/delegates.json) supply the starts below and say
how each coding agent's reply and usage are read. The [catalog inspection](../acceptance/2026-12-26-project-retrospective-and-engineering-routes-1565.md#catalog-and-public-comparison)
covers Codex CLI `0.178.0`, Claude Code `2.1.358` and Antigravity CLI `1.6.4`.
To inspect availability, use listed Codex model entries, expand **More models**
in Claude Code's `/model` picker without saving a selection, or run `agy models`.
Count distinct models separately from effort variants and aliases. The
[attempts ledger](../../data/evaluation/coding-agent-attempts.jsonl) holds outcomes
on repository tasks. Evidence recorded before this change came from earlier starts with
sandboxes, permission limits or file-only wrappers; it describes those starts, not these.

All three coding agents are configured to request automatic mode for every role, by the owner's
decision of 26 November 2026
([decision log](../decisions/owner-decisions.md#all-harnesses-on-auto-with-lightweight-accident-checks)).
On Antigravity CLI, shell execution has been observed across five versions: CLI `1.5.18`
passed a 6 s Hydrogen shell locator smoke check (`#1034`); on CLI `1.5.20`, `--mode auto`
warned that auto mode was unavailable for this account and fell back to default mode
while native wrapper probes still executed shell commands
([availability check](../acceptance/2026-11-30-antigravity-availability-and-pricing-1011.md));
later ledger runs through `1.5.21`–`1.5.23` record outcomes without re-probing shell
fallback; on CLI `1.5.27`, headless `agy --mode auto -p` auto-denied shell permission on
a `#1299` explorer run (`empty_reply` until re-run with a no-shell brief); on CLI
`1.5.30`, `2/2` read-only Hydrogen `locator` shell smoke checks passed (`7`–`9 s`, empty
`stderr` with no `--mode auto` warning;
[12 December selector check](../acceptance/2026-12-12-cli-version-selector-check-987.md));
and on CLI `1.6.1`, a read-only `gemini-helium` `low` `locator` shell smoke check passed
(`6 s`, `0 B` `stderr`;
[18 December Helium record](../acceptance/2026-12-18-gemini-helium-selector-and-routing-update-987.md)).
Broader shell execution remains unverified here beyond trivial read-only
locator commands; keep headless Antigravity briefs no-shell unless re-verified.

| Role | Codex | Claude Code | Antigravity |
| --- | --- | --- | --- |
| Worker | `codex exec --dangerously-bypass-approvals-and-sandbox` reads the brief on standard input. It runs checks and can commit through the hook or leave changes uncommitted, as the brief directs. | `claude -p --permission-mode auto` reads the brief on standard input. It runs checks and can commit through the hook. | `agy --mode auto -p BRIEF` edits files; headless shell commands auto-denied on CLI `1.5.27` (`#1299`), so avoid shell-dependent headless workers. |
| Reviewer | `codex exec --dangerously-bypass-approvals-and-sandbox --ephemeral` reads the brief on standard input and starts clean. | `claude -p --permission-mode auto --no-session-persistence` reads the brief on standard input and starts clean, with the default output style. | `agy --mode auto -p BRIEF` (use no-shell brief on `1.5.27+`). For clean context see [delegation roles](#delegation-roles). |
| Explorer and locator | Use the reviewer's start. | Use the reviewer's start. | Use the reviewer's start. |

- **Lightweight accidental-edit checks** ([R-DELEGATION-ERROR](../risks.md)): no start
  confines a read-only role, so after the run `tools/delegate.py` compares a Git worktree
  snapshot taken before it with one taken after (covering `HEAD`, new commits and every
  path each commit touches, tracked/untracked working-tree files, and staged index
  entries). Losing the starting repository root counts as an unexpected edit,
  even if Git discovers an enclosing checkout. On a reviewer, explorer or
  locator any Git-visible change is unexpected. On a
  worker, `--owned-paths` names the worktree-relative paths it may change and any path
  outside them (including in intermediate commits) is unexpected. The check is not
  adversarial and never reverts: it ignores gitignored paths (such as `.runtime/`,
  `.runtime/cache/` and `.venv/`), skips non-Git directories, and attributes any concurrent edit
  made in the same checkout during the run. The lead reads `changed_paths` and `reply.md`
  and decides. Cost: under 0.1 s of git per delegation.
- **Refusals.** When a run fails (non-zero exit or an exit-0 structured error such as
  `is_error: true`) or returns nothing, the call looks in its output — including any
  error reply text — for quota or sign-in wording listed for each coding agent in the
  definitions file. A successful hand-back's reply is never read for refusal wording,
  since a hand-back may discuss quotas. The call reports an Antigravity quota refusal as
  `refused`, with the time until the quota resets in its detail. Detection on Codex and
  Claude Code is unproven. A refusal worded differently is reported as `failed` or
  `empty_reply`, and one that arrives as an ordinary exit-0 reply without a structured
  error flag is handed back as text for the lead to read. Either way nothing else is
  started.
- **Claude Code settings.** A delegated run loads the user's settings as well as the
  project's. Every delegated role (worker, reviewer, explorer and locator) sets the
  default output style (`{"outputStyle": "default"}`), so the user's selected style
  does not carry into delegated hand-backs.
- **Antigravity role wrappers (native `--agent <role>` starts only).** Tracked wrappers
  under `.agents/agents/` apply to native wrapper starts and are not selected by
  `tools/delegate.py`'s `--mode auto` starts. The wrappers keep native aliases (`pro`,
  `flash_lite`) rather than full model identifiers, which break wrapper discovery
  (`agy agents`), and declare explicit `tools:` lists because an omitted `tools:` list
  leaves a native role with no tools (outside-repo observation on Antigravity CLI 1.5.13
  in private repository `CVX-Hull/Userspace`,
  `docs/field-notes/harnesses/how-each-harness-runs-a-delegated-model.md`, `M5`/`M8`).
  The worker lists `read_file`, `edit_file`, `write_file` and `run_command`; the
  read-only roles list `read_file` and `run_command`. The earlier file-only wrapper
  restriction was removed under `delegates/4`, though headless `agy -p` auto-denied shell
  permission on CLI `1.5.27` (`#1299`). Two details remain unverified on Enactive's live Antigravity CLI: whether
  additional read-only search tool names are supported in native wrapper `tools:` lists,
  and the exact JSON field names (`finish_reason` / `finishReason`) emitted on a live
  print-mode timeout (`outcome_checks` in `.agents/delegates.json`).
- **Credentials** ([R-KEY-LEAK](../risks.md)): the shell that starts the call holds no
  provider key, since a coding agent reads its whole environment and would hand the key
  to a third provider, or bill it in place of the subscription. The call also starts
  the delegate without the provider-key, base-URL, and cloud-billing override variables
  listed in `drop_environment` in `.agents/delegates.json`. Cost: none beyond starting it
  from a clean shell; the list covers only the names written in it.
- **Outside the project** each coding agent keeps its own state (sessions, logs,
  caches) under its home configuration directory, as it does when used by hand
  ([R-HOST-CHANGE](../risks.md)). The owner-approved settings for this project are
  under [per-user activation](#per-user-activation).

## Environment facts for agents

- **Python.** Use the main checkout's `.venv/bin/python`. There is no `python` on
  the path. From a worktree, use `"$(git rev-parse --git-common-dir)/../.venv/bin/python"`.
  A leaf that changes the Python lockfile builds and uses its own `.venv`
  ([work items](../workflows/work-items.md#ready-brief-and-execution-capacity)).
- **Checks.** The enabled pre-commit hook supplies the fast checkpoint on a
  matching working tree. It runs `tools/check.py --fast --quiet` using this
  checkout's `.venv` or the main checkout's. Run the fast check explicitly
  when the hook is absent or the relevant inputs differ. Never bypass it.
- **Worktrees** are project-local and git-ignored. The lead creates one under
  `.runtime/ephemeral/worktrees/<leaf>`; Claude Code's worktree isolation creates its own under
  `.claude/worktrees/`. Either is acceptable. A worktree that runs the Node, adapter,
  curator-host, or browser suites installs its own Node packages with `npm ci` at the
  three prefixes it exercises: repository root (`.`), `tools/player_host`, and
  `tools/curator_host` (using `--userconfig /dev/null --cache "$PWD/.runtime/cache/npm" --ignore-scripts --no-audit --no-fund`;
  [work items](../workflows/work-items.md#ready-brief-and-execution-capacity)). The
  browser suites look for Chrome under the checkout's `.runtime/cache/puppeteer`; from a
  worktree, set `PUPPETEER_CACHE_DIR` to the main checkout's for that command.
- **Identity.** Commits use the repository-local identity already configured. An agent
  does not change it.
- **Pull requests** use the repository's template, reference issues with `Refs`, and
  say that agent review is not human approval. A worker does not merge.
- **Nothing outside the project.** No global installs, and no home-directory files
  written by the task (a host's own state is the host's). Scratch
  files go in the host's scratch directory, not in the checkout.
- **Only the lead, or an operator the lead designates,** launches the game, uses the
  provider key or spends ([S-AGENT](../standards/agents.md#delegated-campaign-operation)).

## Owner approvals

[Requesting owner approval](../operator-permissions.md#requesting-owner-approval)
requires the host's structured question tool where one exists.

| | Codex | Claude Code | Antigravity |
| --- | --- | --- | --- |
| Mechanism | Use the available structured question tool. If none is available, ask one explicit question at the end of the turn. | Use `AskUserQuestion`, one decision at a time, with the recommendation first. | The app supports one structured question per decision with the recommendation marked. The tool's name is unrecorded. |

## Player MCP entry

A coding agent may attach the player MCP adapter only for engineering inspection of
an explicitly issued `player-adapter/2` actor: a fixture service, or an actor the
lead deliberately issued under the current custody procedure. It is not a deciding
host, and any input sent through it is a game input under the designation rules.
Unlike a player host's MCP child, which receives only `PATH` and `LANG`, a lead-side
server inherits the coding agent's environment; do not attach it in a shell that
holds a provider credential. Generate the entry from source; the tool list is always the current
[`tool_specs`](../../harness/player_tools.py):

```sh
.venv/bin/python -m tools.configure_player_tools --coding-agent-format mcp-servers-toml --actor-config ACTOR_JSON --output .codex/config.toml
.venv/bin/python -m tools.configure_player_tools --coding-agent-format mcp-servers-json --actor-config ACTOR_JSON --output .mcp.json
```

The first command writes Codex's entry and the second Claude Code's. Antigravity
has no recorded entry format. Route inspection to a Codex or Claude Code lead.

The outputs hold absolute machine paths and are ignored by Git. Regenerate them
after moving the checkout, changing tools or issuing a different actor; the
generator refuses to overwrite an existing file or leave the checkout.

## Waiting on CI

The host-neutral rule is in [minimum checks and escalation](../workflows/development.md#minimum-checks-and-escalation):
one watch command, `gh run watch <RUN> --exit-status`, which runs until the whole run
has ended, the required `controller` job included, and pinned auto-merge.
Hosts differ in how a session runs the wait, what re-invokes it and whether the host
lets the merge command run. Host permission prompts and refusals still apply.

| | Codex | Claude Code | Antigravity |
| --- | --- | --- | --- |
| The wait | Run the watch in the turn that waits on CI. | Start the watch with `run_in_background` before ending the turn. Its exit notifies the session once. A `/goal` stop check re-prompts the session while CI is pending. In the desktop app, Auto-fix wakes on CI failures, conflicts and review comments. A pass relies on the watch or pinned auto-merge ([incident](../acceptance/2026-11-09-moved-results.md#coding-agent-hosts-the-383-observation)). | In the app, find the run by commit and watch in the waiting turn. The CLI wait is unverified. |
| The merge | Use the pinned auto-merge command (or the pinned REST squash merge once CI passes) in the [standing delegation](../operator-permissions.md#engineering-decision-and-merge-delegation). | Use the same pinned merge command (CLI or REST). | An Antigravity lead may merge under the [owner's merge decision](../decisions/owner-decisions.md#third-coding-agent-may-merge-when-leading). The app can queue the pinned auto-merge or use the pinned REST squash merge once CI passes. The owner's user-wide CLI rule refuses `gh pr merge`. A CLI lead stops at the open pull request and another lead merges. |

A queued merge needs a head that contains the tip of `main`. If the branch falls
behind after the session ends, the incoming lead brings it up to date under the
[merge procedure](../workflows/development.md#minimum-checks-and-escalation).

## Per-user activation

Delegated starts through `tools/delegate.py` request automatic mode for all three coding agents (see [starting a delegate](#starting-a-delegate-on-any-coding-agent) for the Antigravity CLI `1.5.20` fallback warning);
interactive sessions use whatever approval mode the owner sets in each host. The repository
tracks no permission allowlists, and the project never edits user settings outside the
repository ([decision log](../decisions/owner-decisions.md#all-harnesses-on-auto-with-lightweight-accident-checks)).
Trust and activation are per user and are not automated here.

| | Codex | Claude Code | Antigravity |
| --- | --- | --- | --- |
| Project files load when | `.codex/config.toml` loads only for a checkout trusted in the user's Codex configuration. A nested clone needs its own trust. A `-c projects…trust_level` override does not enable project files. | `CLAUDE.md` is read without trust. The user is asked once before a project `.mcp.json` server starts. | `AGENTS.md` loads automatically. The trust step is unknown. For role-file discovery, see [delegation roles](#delegation-roles). |
| For one invocation | Pass the generated entry as an inline override (`-c 'mcp_servers.enactive_player={…}'`). | Pass `--mcp-config .mcp.json`. | No per-invocation option is recorded. See [player MCP entry](#player-mcp-entry) for actor inspection. |

[Operations index](../runbook.md).

## Episode review

For [hosted film review](../design/story-first-video-direction.md#hosted-review)
use the signed-in Antigravity CLI with Gemini Helium High. Check `agy usage`
and `agy models` first. Start in a clean shell. The reader also drops the
delegate launcher’s listed billing and key overrides. Plan mode still
advertises other tools. Check the trace for exactly one read of the named
file per turn. Any other action invalidates that run. A five-minute
turn timeout stops a hung provider and preserves partial evidence
(R-PROVIDER-FAILURE). Set `cut` to the release directory and `work` to a
private working directory. This sends the episode in chronological windows.
The delegate launcher handles a single handoff. Here the reader needs a
persistent conversation with timed requests and media tool receipts.

```sh
.venv/bin/python -m tools.story_video.hosted_review "$cut" "$work/new-review" \
  --host agy --model gemini-helium-high --route "Antigravity Gemini Helium High"
```

The [optional local route](../design/story-first-video-direction.md#local-model-pass)
uses the installed llama.cpp and libmtmd with Gemma 4 12B IT and its F16
audio and vision projector.
