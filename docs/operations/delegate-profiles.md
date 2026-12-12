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
| How much design or risk does the worker take on? | Matched comparisons cover one bounded code leaf (`#834`), one prose leaf (`#811`), and one hard cross-boundary leaf (`#1315`, `gpt-6.2-sol` High preferred blind over `gpt-6.3-astra` High). No delegated worker has a recorded result on a brief with open design. |
| Does the task need network access, the whole suite, a commit or an enforced read-only review? | The configured delegate starts request automatic mode on all three coding agents (observed through Codex CLI `0.172.0`, Claude Code `2.1.332` and Antigravity CLI `1.5.21`–`1.5.23`; on Antigravity CLI `1.5.20`, `--mode auto` warned that auto mode is unavailable for this account and fell back to default mode), so no start enforces read-only access, and a worker can run checks and commit through the hook. The call's post-run check reports unexpected edits ([starts](coding-agents.md#starting-a-delegate-on-any-coding-agent)). Earlier Codex and Antigravity evidence below came from starts that used sandboxes, permission limits or a no-command note and is not re-measured. |
| Does the task need a game frame read? | The reviewer starts on Claude Opus 5.5, GPT-6.2 Sol, GPT-6.2 Astra and Gemini 4 Carbon ([probes](../acceptance/2026-11-25-delegate-start-probes.md#frame-reading)) and on Gemini 4 Neon ([later start](../acceptance/2026-11-26-run-evidence-diagnosis.md#frame-reading-on-gemini-4-neon)) read text and a highlighted button from a retained frame correctly. So does every smaller model started on the same frames, in 9 to 52 seconds: Claude Fable 5.2, Sonnet 5.5 and Haiku 5.5, GPT-6.1 Terra, GPT-6 Luna at High and Low, and Gemini 4 Hydrogen, Gemini 4 Argon and Gemini 3.8 Flash. GPT-OSS 120B reports no tool that renders an image, and Claude Opus 5.5 through Antigravity returns no answers ([across tiers](../acceptance/2026-11-26-diagnosis-and-frame-reading-across-model-tiers.md#frame-reading)). Comparing two frames and reading a map are untested for a reviewer start. |
| Does the task only need a location? | On fourteen lookups with answers fixed from the tree, Claude Haiku 5.5, Claude Sonnet 5.5, GPT-6.1 Terra, GPT-6 Luna at High and GPT-6.2 Sol at Extra-high each answer all fourteen in 17 to 32 seconds. No configuration states a wrong location. GPT-6 Luna at Low and Gemini 4 Neon and Hydrogen at High report one class in a test file as not found, and the two Gemini starts take 355 and 509 seconds. Gemini 3.8 Flash at Low reports six existing things as not found, Flash at High does not finish in 900 seconds, and GPT-OSS 120B answers nothing ([lookup set](../acceptance/2026-11-26-locator-lookups-across-model-tiers.md)). |
| Does the task need a cause read from run evidence? | On eight incidents this repository had already diagnosed, every explorer configuration that replies names the failing step and none states a wrong cause. Where the evidence shows a failure and not its reason, Claude Opus 5.5 and Gemini configurations infer the reason and GPT-6.2 configurations stop at the failing step. A start on GPT-6.2 Astra at Medium takes 13 to 36 seconds and on Gemini 4 Carbon at High 197 to 474. Gemini 4 Neon at High returns no reply on two of eight starts ([diagnosis study](../acceptance/2026-11-26-run-evidence-diagnosis.md)). |
| Can a smaller model read the cause? | On the same eight incidents, Claude Fable 5.2 and Gemini 4 Argon state all eight recorded causes; Claude Sonnet 5.5 seven at High and at Medium, a Medium start taking 9 to 33 seconds; GPT-6 Luna at High six; Claude Haiku 5.5 five, with the one wrong cause the lead finds in 86 answers; GPT-6.1 Terra four or five; GPT-6 Luna at Low one. An answer that misses the cause usually stops at the failing step. On the one incident whose cause is inside a session database, only Fable and Argon of these state it. Through Antigravity without "run no command" in the brief, Claude Opus 5.5 and Sonnet 5.5 answer 0 and 1 of 8, Gemini 3.8 Flash 3 and GPT-OSS 120B 4 ([across tiers](../acceptance/2026-11-26-diagnosis-and-frame-reading-across-model-tiers.md)). |
| What quota and context are available? | Read quota in the host's session. The delegate call reports the token counts a run printed and exposes no remaining balance. The profiles below use the [subscription evidence](../acceptance/2026-11-20-lead-succession-evidence-866.md), which does not identify the owner's plans. The routing page lists, for each configuration, the limit it draws on, its relative cost, speed and hand-back count ([what each configuration costs](model-routing.md#what-each-configuration-costs-and-can-do)). The makers publish context windows of about a million tokens for these models, up to 512,000 for Gemini 4 Neon in Antigravity and 131,000 for GPT-OSS 120B; none is verified on this host, and none is published for a Claude model in Antigravity. |
| What time limit, and one brief or several? | A suggested allowance is 900 seconds for a reviewer and 2,400 seconds for a worker: 900 is longer than every review that handed back in the 25 November wall-time sample (later ledger rows through `dd06634c` include a successful 1,485-second review), and 2,400 is longer than every recorded worker hand-back but two (2,939 and 4,024 seconds); four worker starts ended at that limit (`#1165`, `#1191`). 600 seconds is shorter than some reviews on Claude Opus 5.5 at High, and 900 is shorter than six of seven reviews by Gemini 4 Carbon at High in the `#973` replay (nine of eighteen handed-back Carbon reviews in the full ledger through `dd06634c`; see the reviewer rows below). Splitting a wide audit into several briefs is an option; one audit finished that way. The record gives the figures for each configuration ([wall time and time limits](../acceptance/2026-11-25-delegate-wall-time-and-time-limits.md)). |
| What does a second reviewer add? | On nine past commits holding 16 later-fixed defects, each configuration reviewing each commit once as the delegate call starts it and counting defects two judges both accept, GPT-6.2 Sol at Extra-high finds 10, GPT-6.2 Astra at High 8 and at Medium 7, and Claude Opus 5.5 at High 4 and at Medium 2. Those Claude Opus 5.5 reviews used the plan-mode start, since retired; a GPT-6.2 reviewer adds five to eight defects to one, and Claude Opus 5.5 at Medium adds none after High. Through the [pre-auto `dontAsk` start](../acceptance/2026-11-26-reviewer-recall-current-claude-code-start.md) Claude Opus 5.5 at High finds 6, all among GPT-6.2 Sol's ten; it adds two defects to either GPT-6.2 Astra reviewer, which adds three or four to it. Five defects are found by no reviewer. Who wrote each commit is known only in part, so the set does not show which family reviews another's work better ([reviewer recall replay](../acceptance/2026-11-25-reviewer-recall-replay.md)). |
| Does a cheaper second reviewer add anything? | On the same nine commits, Claude Sonnet 5.5 at High and GPT-6.1 Terra at High each find 4 of the 16 defects, and not the same four. Sonnet adds one defect to GPT-6.2 Sol at Extra-high and three to GPT-6.2 Astra at High. Terra's four are all found by each GPT-6.2 reviewer; it adds three to Claude Opus 5.5 at High. Nine Terra reviews take 565 seconds against 1,105 to 3,979 for the others ([added reviewers](../acceptance/2026-11-26-reviewer-recall-replay-added-reviewers.md)). |
| Which model can judge? | On the reviewer replay's eighteen packets, where its two judges share 106 verdicts, GPT-6.1 Terra at Medium gives all 106, and Claude Sonnet 5.5 at Medium, GPT-6.2 Astra at Medium and Gemini 4 Neon at High 104; eight configurations give 101 or more. Claude Haiku 5.5 and Gemini 4 Hydrogen at High give 97, and GPT-6 Luna departs on one cell in fifteen at High and one in five at Low. Of the departures that cross "found", 23 credit a review with a defect and 12 deny one. The shared verdicts are agreement between two models, not independent labels ([judging across model tiers](../acceptance/2026-11-26-judging-across-model-tiers.md)). |
| Can a cheaper model check a hand-back? | On nine past hand-backs with the files they describe, three stating a fact the files contradict, eight of ten verifiers catch all three: Claude Sonnet 5.5 and GPT-6.2 Astra and GPT-6.1 Terra at Medium, Claude Haiku 5.5 at High, Gemini 4 Neon and Hydrogen at High, and the two references. GPT-6 Luna accepts a misread frame at either effort. The GPT-6.2 and GPT-6.1 verifiers also reject a stated cause the files do not record, where the others accept more of those. Nine checks take 155 to 502 seconds, and 1,577 on Gemini 4 Neon. This is one lead duty, not leading ([verification across tiers](../acceptance/2026-11-26-hand-back-verification-across-model-tiers.md)). |
| How reliable is the hand-back? | Six judging starts on Antigravity `gpt-oss-120b` (`#993`, 2026-11-26) say a role file that is in the tree could not be read. The ledger also records two false reports by other configurations: `#873`, 2026-11-21, Codex `gpt-6.2-astra` at High, worker, claims an unbriefed status edit was briefed, and the lead reverts it; `#968`, 2026-11-26, Antigravity `gemini-4-argon` at High, explorer, cites a constant and a stop reason that exist nowhere in the tree, in a passage the lead does not use. Only the Antigravity app has a lead session audited against its transcript. |

## Codex

Recorded selectors include `gpt-6.3-astra`, `gpt-6.2-sol`, `gpt-6.2-astra`, `gpt-6.1-terra` and
`gpt-6-luna`. Efforts range from `low` to `xhigh`. The
[selector measurements](../acceptance/2026-11-19-coding-agent-model-evidence.md#measured-here)
cover the earlier four selectors and leave the full model list unknown, and the
[GPT-6.3 Astra calibration](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md)
adds local evidence for `gpt-6.3-astra` on `codex-cli 0.177.1`.

| Role and configuration | What the evidence supports |
| --- | --- |
| Worker, GPT-6.2 Sol at Extra-high | 30 attempts across bounded implementation (17), prose (10), hard changes (2) and tooling (1). All 30 handed back: 27 passed acceptance (19 without repair, 11 repairs total), 2 failed, 1 unrecorded acceptance; 28 merged and 2 discarded. Matched runs favor Sol on code (`#834`) and Fable on prose (`#811`). |
| Worker, GPT-6.2 Sol at High | 64 attempts across hard changes (32), bounded implementation (31) and acceptance/design records (1). 63 handed back and 1 hard change timed out at 2,400 s (`#1165`, merged after the lead verified it). Of the 64, 50 passed (35 without repair, 18 repairs total), 3 failed and 11 have no recorded acceptance; 54 merged and 10 discarded. |
| Worker, GPT-6.2 Sol at Medium | 50 attempts: bounded implementation (46), acceptance/design records (3) and prose (1). All 50 handed back: 43 passed (35 without repair, 11 repairs total), 4 failed and 3 have no recorded acceptance; 45 merged and 5 discarded. Native Codex worker default for bounded check-backed work. |
| Worker, GPT-6.2 Sol at Low | 5 attempts (bounded implementation 4, Python tooling 1): all handed back, passed with 0 repairs and merged. Supported for check-backed bounded work alongside `Userspace` `M21` outside-repo evidence (30/30). |
| Worker, GPT-6.2 Astra at Extra-high, High and Medium | 3 attempts (1 Extra-high prose, 1 High prose, 1 Medium Python tooling on `#914`). All 3 handed back and passed without repair; Extra-high dropped two citations the lead restored, and High recorded one false report (`#873`, unbriefed edit reverted by the lead). |
| Worker, GPT-6.3 Astra at High | 1 matched hard cross-boundary leaf (`#1315` vs GPT-6.2 Sol High, `codex-cli 0.177.1`): handed back in 735 s and passed focused acceptance checks with 0 repairs, but rated `not_preferred` blind and discarded because one requirement was a behavioral no-op and a retry edit widened an inline gateway boundary. |
| Reviewer, GPT-6.2 Sol at Extra-high | 55 reviews (28 code, 26 document, 1 frame reading). All 55 handed back, yielding 275 confirmed and 2 rejected findings (142 confirmed, 1 rejected on code reviews). |
| Reviewer, GPT-6.2 Sol at High and Medium | 115 reviews at High (102 document, 13 code): 114 handed back with 444 confirmed and 1 rejected findings (60 confirmed, 0 rejected on code reviews); 1 timed out at 600 s (`#387`). 2 reviews at Medium (1 document, 1 code), both handed back with 4 confirmed and 0 rejected findings. |
| Reviewer, GPT-6.2 Astra at High | 87 reviews across documents (54), code (32) and run ledgers (1). 86 handed back, yielding 370 confirmed and 5 rejected findings (121 confirmed, 0 rejected on code reviews); 1 timed out at 480 s (`#387`). |
| Reviewer, GPT-6.2 Astra at Medium | 63 reviews (47 document, 15 code, 1 frame reading). All 63 handed back, yielding 216 confirmed and 1 rejected findings (50 confirmed, 1 rejected on code reviews). The two `#963` rows record `wall_seconds: 0` because elapsed time was not captured in PR `#965`/`#966`; exclude those two rows from wall-time averages. |
| Reviewer, GPT-6.3 Astra at Extra-high, High and Medium | 36 calibration reviews (`#1322`, `codex-cli 0.177.1`), all handed back with zero fabricated quotes (`215/215` quotes verified in tree): 9 Extra-high recall reviews (`8/16` both judges, `9/16` either, `3/6` code, `3,182 s`), 9 High recall reviews (`7/16` both, `8/16` either, `3/6` code, `1,626 s`), plus 9 Medium (`194 s`) and 9 High (`230 s`) hand-back verifications in the strongest group (`3/3` false caught, `3/3` plain accepted). |
| Explorer, GPT-6.2 Sol at Extra-high, High and Medium | Extra-high: 83 explorations, all handed back and 79 used. High: 58, of which 52 handed back (54 used); 4 timed out (600 to 900 s on `#387`, `#1104` and `#1129`) and 2 exited 0 and were marked `failed` by a concurrent lead fast-forward (`#1089`). Medium: 15, all handed back and used. |
| Explorer, GPT-6.2 Astra at High and Medium | High: 35 explorations, 34 handed back and used; 1 timed out at 600 s on a 10-file audit for `#945`. Medium: 36, all handed back and used. |
| Explorer, GPT-6.3 Astra at High and Medium | 19 explorations (`codex-cli 0.177.1`), all handed back: 3 High synthesis explorations (`#1312` ×2 at `638 s` and `831 s`; `#1325` architectural critique at `325 s`; all used) plus 8 High (`140 s`) and 8 Medium (`140 s`) run-evidence diagnosis replays (`6/8` full cause, `2/8` failing step only, `0` wrong). |
| Lead | The owner's account of 19 November 2026 in the [decision log](../decisions/owner-decisions.md) establishes prior use. The model, effort, work and verification are unknown. |

Read remaining quota with `/status` or on the account's usage page.

## Claude Code

Recorded models include `claude-fable-5-2`, `claude-opus-5-5`, `claude-sonnet-5-5`
and `claude-haiku-5-5`. Efforts range from `low` to `max`. Name the full identifier in
the delegate call
([token use and the served model](coding-agents.md#starting-a-delegate-on-any-coding-agent)).

| Role and configuration | What the evidence supports |
| --- | --- |
| Worker, Claude Fable 5.2 at High | 3 attempts: 1 matched prose leaf (`#811`) passed without repair and was preferred blind; 1 hard change (`#838`) failed acceptance and was finished by the lead; 1 prose attempt (`#903`) failed immediately on weekly Fable quota and was discarded. |
| Worker, Claude Opus 5.5 at High | 34 attempts across bounded implementation (16), hard changes (10), acceptance/design records (4) and prose (4): 25 handed back, 8 timed out (5 on `#937` at 480 to 1,200 s, 3 on `#1191` at 1,800 to 2,400 s; the lead verified and merged each) and 1 returned `unavailable` on weekly quota (`#950`, discarded). Of the 34, 27 passed (13 without repair, 19 repairs total), 1 failed and 6 have no recorded acceptance; 32 merged and 2 discarded. Matched code run `#834` favored Sol. |
| Worker, Claude Opus 5.5 at Medium | 1 prose attempt (`#906`); handed back and passed after 1 repair. |
| Worker, Claude Sonnet 5.5 at Medium and High | Medium: 19 bounded implementation attempts, all merged. 16 handed back and passed (15 without repair, 2 repairs total across the 19) and 3 timed out at 1,200 to 2,400 s (`#1169`, `#1191`). 1 failed acceptance and 2 have no recorded acceptance. Native Claude Code worker default for bounded check-backed work. High: 1 hard change timed out at 2,400 s (`#1191`), passed after 1 repair and merged. |
| Reviewer, Claude Opus 5.5 at High | 141 reviews (80 code, 59 document, 1 frame reading, 1 tooling): 135 handed back with 545 confirmed and 7 rejected findings (315 confirmed, 3 rejected on code reviews). 4 timed out (3 on `#937` at 600 s, 1 on `#1025` at 900 s) and 2 `failed` within 25 s (`#1090`, `#1105`). |
| Reviewer, Claude Opus 5.5 at Medium | 19 reviews (13 code, 6 document); all 19 handed back with 42 confirmed and 1 rejected findings. |
| Reviewer, Claude Sonnet 5.5 at High | 12 reviews (6 code, 5 document, 1 frame reading); all 12 handed back with 26 confirmed and 0 rejected findings. |
| Explorer, Claude Opus 5.5 at High | 80 explorations (50 synthesis, 11 run-evidence reads, 18 document reviews, 1 outside research); all 80 handed back and 77 used. |
| Native roles | The [session measurement](../acceptance/2026-11-20-coding-agent-token-use.md) shows use of the host's locator, synthesis explorer, worker and reviewer. It measures token use, leaving their relative quality unknown. |
| Lead, Claude Opus 5.5 and Claude Fable 5.2 | The sample covers two lead transcripts. Lead effort is unrecorded. The cost of rereading a large context is measured for one Fable session. |

Read remaining quota with `/usage`. The maker's pages describe a weekly limit shared by
all Claude models, a five-hour limit on some plans and a separate weekly Fable limit on
larger plans. A delegated Fable start can bill usage credits without asking
([quota and spending](model-routing.md#quota-and-spending)).

## Antigravity

Use `agy models` for the available models. The delegate call takes model and effort
separately, as in `gemini-4-neon` at `xhigh`.

| Role and configuration | What the evidence supports |
| --- | --- |
| Worker | One bounded documentation worker attempt is recorded through the delegate call (`#995`, Gemini 4 Neon at High, CLI `1.5.18`, told to run no command; handed back and merged unchanged after the lead verified every figure). No shell-enabled code worker task is recorded through the delegate call. The app's own worker edited two files on one watched documentation leaf using the lead's model. |
| Explorer, Gemini 4 Neon at Extra-high | 4 synthesis explorations (`#861`, `#873`); all 4 handed back and used. Verification covers a sample of the citations. |
| Reviewer, Gemini 4 Carbon at High | The delegate call supports a bias check on a brief and its scoring sheet, with findings the lead confirmed. For review requiring clean context, use the [host guidance](coding-agents.md#delegation-roles). |
| Reviewer, print mode | A reviewer can use a diff supplied in the brief (no retained review report). Under pre-auto print-mode starts without a no-command note, Gemini 4 Carbon at High handed back 7 reviews in 12 starts (636 to 1,471 s) and Gemini 4 Neon at High 1 in 17; the rest ended empty on a denied command ([replay](../acceptance/2026-11-25-reviewer-recall-replay.md#the-gemini-starts)). Adding a no-command note raised Neon to 3 of 3 and Carbon to 2 of 3, with one stopped at 1,500 s ([start check](../acceptance/2026-11-26-reviewer-start-check.md)). Under `delegates/4` (`--mode auto`, executing shell commands; [starts](coding-agents.md#starting-a-delegate-on-any-coding-agent)), the ledger records 1 of 1 locator smoke check (`#1034`, 6 s) plus full primary/retrospective reviews including `#1118` (CLI `1.5.21`) and `#1136` (CLI `1.5.22`) on Gemini 4 Neon at High and `#1102` and `#1105` on Antigravity Claude Opus 5.5 at High (CLI `1.5.20`). |
| App lead, Gemini 4 Neon at High | The [watched documentation leaf](../acceptance/2026-11-19-antigravity-lead-trial-810.md) supports leading as far as a queued merge with the owner present. Verification was partial, the report overstated what was checked, and another lead completed the merge. There is no comparable evidence for source work. |
| Native roles (`locator`, `explorer`, `reviewer`, `worker`) | All four tracked `.agents/agents/` wrappers completed included-quota starts on CLI `1.5.20` (`22`–`58 s`, `4/4` `SUCCESS`, shell commands working; [availability check](../acceptance/2026-11-30-antigravity-availability-and-pricing-1011.md)). `--mode auto` warns that auto mode is unavailable for this account and falls back to default mode; structured JSON omits served models and CLI startup logs record only the default `Gemini 4 Neon (High)` override, leaving `flash_lite` vs. `pro` resolution open. |

Antigravity has two quota groups, each with a weekly limit and, on the paid plans its
pages describe, a five-hour limit: the Gemini
models share one, so a refusal on Gemini 4 Neon can be followed by the same refusal on
Gemini 4 Carbon, and the Claude and GPT models it serves share the other. See
[retired consumer Antigravity routes](model-routing.md#what-each-configuration-costs-and-can-do)
for models removed from this account's `agy models` listing (`20` selectors active on CLI
`1.5.20` and unchanged on `1.5.24`; [4 December selector check](../acceptance/2026-12-04-cli-version-selector-check-1182.md)). The CLI changelog places `/usage`, `/quota` and `/credits` in an
interactive session. They return exit code 2 in print mode.

## Keeping this page current

Add attempts to the ledger. Change this page in the same pull request only when the
evidence changes a conclusion about a configuration, role, kind of work or limit.

[Operations index](../runbook.md).
