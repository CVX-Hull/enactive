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
| Does the task need network access, the whole suite, a commit or an enforced read-only review? | Configured starts request automatic mode on all three hosts (observed through Codex `0.178.0`, Claude Code `2.1.341`, Antigravity `1.6.1`), so no Codex or Claude start enforces read-only access, and workers can run checks and commit through the hook. Post-run checks report unexpected edits; see [starting a delegate](coding-agents.md#starting-a-delegate-on-any-coding-agent) for Antigravity shell observations (`1.5.18`–`1.6.1`). |
| Does the task need a game frame read? | Reviewer starts on Claude Opus 5.5, GPT-6.2 Sol, GPT-6.2 Astra, Gemini 4 Carbon ([probes](../acceptance/2026-11-25-delegate-start-probes.md#frame-reading)), and Gemini 4 Neon ([later start](../acceptance/2026-11-26-run-evidence-diagnosis.md#frame-reading-on-gemini-4-neon)) read text and a highlighted button correctly. Smaller models match in 9–52 s: Fable 5.2, Sonnet 5.5, Haiku 5.5, GPT-6.1 Terra, GPT-6 Luna, Gemini 4 Hydrogen, and retired consumer Antigravity routes (`Argon`, `3.8 Flash`). Retired `GPT-OSS 120B` and Antigravity Claude Opus 5.5 return no answers ([across tiers](../acceptance/2026-11-26-diagnosis-and-frame-reading-across-model-tiers.md#frame-reading)). Frame diffs and maps are untested. |
| Does the task only need a location? | On 14 fixed-tree lookups, Claude Haiku 5.5 (Low 17 s; Medium/High 32–156 s locally), Claude Sonnet 5.5, GPT-6.1 Terra (Medium 18 s), GPT-6 Luna High, and GPT-6.2 Sol Extra-high answer `14/14` with zero wrong locations. Luna Low and pre-auto Gemini 4 Neon/Hydrogen High miss one test-file class (Neon/Hydrogen took 355–509 s). Retired consumer Antigravity routes `Gemini 3.8 Flash` (`8/14` Low; 900 s timeout High) and `GPT-OSS 120B` (no answer) failed ([lookup set](../acceptance/2026-11-26-locator-lookups-across-model-tiers.md)). |
| Does the task need a cause read from run evidence? | On 8 diagnosed incidents, every replying explorer names the failing step with zero wrong causes (except Haiku High below). Where evidence shows a failure without stating its cause, Claude Opus 5.5 (`8/8` Med/High; Medium used `23.4%` fewer cached tokens) and Gemini infer the reason; GPT-6.2/6.3 stop at the failing step (`6/8`: Astra 6.2 13–36 s Med / 13–39 s High; Astra 6.3 11–38 s Med / 13–32 s High; Sol 6.2 Extra-high 16–64 s). Gemini 4 Carbon takes 197–474 s ([diagnosis study](../acceptance/2026-11-26-run-evidence-diagnosis.md), [#1322](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md)). |
| Can a smaller model read the cause? | On the same 8 incidents: Claude Fable 5.2 and retired `Gemini 4 Argon` state `8/8`; Claude Sonnet 5.5 `7/8` at High and Medium (Medium 9–33 s); GPT-6.3 Astra `6/8` Med/High (140 s total); GPT-6 Luna High `6/8`; Claude Haiku 5.5 High `5/8` (with 1 wrong cause in 86 answers plus unbriefed scratch writes); GPT-6.1 Terra `4–5/8`; Luna Low `1/8`. Only Fable and retired Argon solved the session-DB incident ([across tiers](../acceptance/2026-11-26-diagnosis-and-frame-reading-across-model-tiers.md)). |
| What quota and context are available? | Read quota in the host's session; `tools/delegate.py` prints token counts but no remaining balance. Profiles use [subscription evidence](../acceptance/2026-11-20-lead-succession-evidence-866.md) (owner plan tiers unrecorded) and [cost/limit rows](model-routing.md#what-each-configuration-costs-and-can-do). Published context windows are ~1M tokens (up to 512k for Gemini 4 Neon in Antigravity, 131k for retired `GPT-OSS 120B`; unverified locally and unpublished for Antigravity Claude). |
| What time limit, and one brief or several? | Pass `--timeout 900` for Codex/Claude primary reviews (zero December 2026 timeouts at 900 s; all 5 Dec timeouts occurred at 420–600 s; earlier on 27 Nov Opus High timed out once at 900 s on `#1025`, and Carbon exceeded 900 s on `9/18` handed-back reviews). Pass `--timeout 1500`–`1800` for small/medium Sonnet workers and `--timeout 2400` for hard/UI workers (two worker hand-backs exceeded 2,400 s: 2,939 and 4,024 s, plus Fable `#838` quota fail at 2,666 s). Inspect timed-out Claude worktrees before discarding (`6/7` post-`dd06634c` merged: `4` passed, `1` null, `1` failed; `1` discarded; [wall time](../acceptance/2026-11-25-delegate-wall-time-and-time-limits.md)). |
| What does a second reviewer add? | On 9 commits (16 defects, reference two-judge agreement): GPT-6.2 Sol Extra-high finds 10, GPT-6.2 Astra High 8 / Med 7, and Claude Opus 5.5 High 6 via pre-auto `dontAsk` (4 in retired plan mode; Med 2). In [#1322](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md) (indicative Terra/Sonnet judge pair), GPT-6.3 Astra found 8 at Extra-high / 7 at High (`3/6` code at both, `215/215` quotes verified). Opus High adds 2 defects to GPT-6.2 Astra (which adds 3–4 to Opus); all 6 Opus defects fell within Sol's 10 ([replay](../acceptance/2026-11-25-reviewer-recall-replay.md), [current start](../acceptance/2026-11-26-reviewer-recall-current-claude-code-start.md)). |
| Does a cheaper second reviewer add anything? | On the same nine commits, Claude Sonnet 5.5 at High and GPT-6.1 Terra at High each find 4 of the 16 defects, and not the same four. Sonnet adds one defect to GPT-6.2 Sol at Extra-high and three to GPT-6.2 Astra at High. Terra's four are all found by each GPT-6.2 reviewer; it adds three to Claude Opus 5.5 at High. Nine Terra reviews take 565 seconds against 1,105 to 3,979 for the others ([added reviewers](../acceptance/2026-11-26-reviewer-recall-replay-added-reviewers.md)). |
| Which model can judge? | On 18 replay packets (106 shared reference-judge verdicts, measuring inter-judge agreement rather than independent labels): GPT-6.1 Terra Medium gives `106/106` (873 s), and Claude Sonnet 5.5 Medium (703 s), GPT-6.2 Astra Medium, and Gemini 4 Neon High (3,391 s) give `104/106`; single-run High passes did not beat Medium on Terra or Sonnet. Haiku High gives `97/106` and Hydrogen High `97/105`; Luna departs on 1/15 High and 1/5 Low; Carbon timed out on `3/18` at 900 s; retired `GPT-OSS 120B` gave 0 readable verdicts ([judging](../acceptance/2026-11-26-judging-across-model-tiers.md)). |
| Can a cheaper model check a hand-back? | On 9 hand-backs (3 seeded false facts): GPT-6.3 Astra Medium (194 s) and High (230 s), Claude Sonnet 5.5 Medium (204 s), GPT-6.2 Astra Medium (346 s), Haiku High (393 s), Opus/Fable High, and Neon High catch all `3/3` with `0` plain-fact rejections. Tested Terra, Sol, and Astra verifiers reject unrecorded causal claims; Claude, Gemini, and GPT-6 Luna accept more. Luna misses a misread frame (`2/3`); Carbon times out `3/9` at 900 s ([verification](../acceptance/2026-11-26-hand-back-verification-across-model-tiers.md), [#1322](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md)). |
| How reliable is the hand-back? | Across 2,214 ledger rows (`3399ae4e`), 8 `false_report` rows exist: 6 on retired Antigravity `gpt-oss-120b` (`#993`, claimed existing role file unreadable), 1 on Codex `gpt-6.2-astra` High worker (`#873`, claimed unbriefed status edit was briefed), and 1 on retired Antigravity `gemini-4-argon` High explorer (`#968`, invented constant `LOOK_FAILURES`). GPT-6.3 Astra had `215/215` verified in-tree quotes (`#1322`). Only the Antigravity app has a lead session audited against its transcript. |

## Codex

Recorded selectors include `gpt-6.3-astra`, `gpt-6.2-sol`, `gpt-6.2-astra`, `gpt-6.1-terra` and
`gpt-6-luna`. Efforts range from `low` to `xhigh`. The
[selector measurements](../acceptance/2026-11-19-coding-agent-model-evidence.md#measured-here)
cover the earlier four selectors and leave the full model list unknown, and the
[GPT-6.3 Astra calibration](../acceptance/2026-12-12-gpt-6-3-astra-engineering-calibration-1322.md)
adds local evidence for `gpt-6.3-astra` on `codex-cli 0.177.1`.

| Role and configuration | What the evidence supports |
| --- | --- |
| Worker, GPT-6.2 Sol at Extra-high | 31 attempts across bounded implementation (17), prose (10), hard changes (3) and tooling (1). `31/31` handed back (`0` timeouts): 28 passed (20 without repair, 11 repairs), 2 failed, 1 unrecorded; 29 merged, 2 discarded. Matched runs favor Sol on code (`#834`) and Fable on prose (`#811`). |
| Worker, GPT-6.2 Sol at High | 75 attempts across hard changes (37), bounded implementation (37) and acceptance/design records (1). `73/75` handed back (`1` 2,400 s timeout `#1165`; `1` `failed` `#1210` that passed acceptance). Won both `#979` matched hard leaves blind (`#1315` vs GPT-6.3 Astra High; `#1327` vs Claude Opus 5.5 High, `1,685 s`, `0` worker repairs, full suite + scale pass; lead still repaired blind-judge edge cases before review), and handled `#1340` Continuity Cutover and `#1320` foreground visual economics workers. |
| Worker, GPT-6.2 Sol at Medium | 68 attempts: bounded implementation (63), acceptance/design records (3), prose (1), tooling (1). `68/68` handed back (`0` timeouts, med 412 s): 59 passed (47 without repair; 13 repairs on passed attempts, 17 across all 68), 6 failed, 3 unrecorded; 62 merged, 6 discarded. Native Codex worker default for bounded check-backed work. |
| Worker, GPT-6.2 Sol at Low | 8 attempts (7 bounded implementation, 1 Python tooling): `8/8` handed back, passed with `0` repairs and merged (med 184 s, avg 1.10M input). Supported for small check-backed work alongside `Userspace` `M21` (`30/30`). |
| Worker, GPT-6.2 Astra at Extra-high, High and Medium | 3 attempts (1 Extra-high prose, 1 High prose, 1 Medium Python tooling on `#914`). All 3 handed back and passed without repair; Extra-high dropped two citations the lead restored, and High recorded one false report (`#873`, unbriefed edit reverted by the lead). |
| Worker, GPT-6.3 Astra at High | 1 matched hard cross-boundary leaf (`#1315` vs GPT-6.2 Sol High, `codex-cli 0.177.1`): handed back in 735 s and passed focused acceptance checks with 0 repairs, but rated `not_preferred` blind and discarded because one requirement was a behavioral no-op and a retry edit widened an inline gateway boundary. |
| Reviewer, GPT-6.2 Sol at Extra-high | 95 reviews (`94/95` handed back; `1` 600 s timeout `#1170`), yielding 453 confirmed and 2 rejected findings (`0.44%`; med 290 s). Highest measured document/contract recall (`7/10`; `10/16` combined); all `Review of documents` rows give `47/48`, 226 confirmed/1 rejected (incl. 8 and 11 confirmed on `#1325`, 11 confirmed on `#1316`/PR `#1340`). |
| Reviewer, GPT-6.2 Sol at High and Medium | 163 reviews at High (`162/163` handed back; `1` 600 s timeout `#387`): 756 confirmed, 2 rejected (`0/191` rejected on live code reviews; med 247 s). 2 reviews at Medium (`2/2`, 4 confirmed, 0 rejected). |
| Reviewer, GPT-6.2 Astra at High | 87 reviews across documents (54), code (32) and run ledgers (1). `86/87` handed back (`1` 480 s timeout `#387`): 370 confirmed, 5 rejected (`121` confirmed, `0` rejected on code). |
| Reviewer, GPT-6.2 Astra at Medium | 63 reviews (47 document, 15 code, 1 frame reading). `63/63` handed back: 216 confirmed, 1 rejected. Exclude the two `#963` rows (`wall_seconds: 0`) from wall-time averages. |
| Reviewer, GPT-6.3 Astra at Extra-high, High and Medium | 36 calibration reviews (`#1322`, `codex-cli 0.177.1`), `36/36` handed back with `215/215` verified in-tree quotes: 9 Extra-high recall (`8/16` both, `3/6` code, 315 s med on the 5 code commits), 9 High recall (`7/16` both, `3/6` code, 184 s med / 2.09M mean in on the 5 code commits), plus 9 Medium (194 s) and 9 High (230 s) hand-back verifications in the strongest group. |
| Explorer, GPT-6.2 Sol at Extra-high, High and Medium | Extra-high: `84/84` handed back (80 used, med 110 s). High: `68/74` handed back (70 used; 4 timeouts 600–900 s, 2 `#1089` fast-forward `failed`). Medium: `16/16` handed back and used. |
| Explorer, GPT-6.2 Astra at High and Medium | High: `37/38` handed back and used (`1` 600 s timeout `#945`). Medium: `36/36` handed back and used. |
| Explorer, GPT-6.3 Astra at High and Medium | 20 explorations (`codex-cli 0.177.1`), `20/20` handed back: 4 High synthesis/critique (`#1312` ×2 at 638 s and 831 s; `#1325` ×2 at 325 s and 357 s) plus 8 High (140 s) and 8 Medium (140 s) run-evidence diagnosis replays (`6/8` full cause, `0` wrong). |
| Explorer / Reviewer / Locator, GPT-6.1 Terra at Medium and High | `119/119` handed back (`81` Medium, `38` High): 87 explorers, 22 reviewers (High 5 conf/0 rej; Med 0/0), 10 locators (`14/14` in 18 s at Medium; `106/106` judging at Medium; `4–5/8` diagnosis). `0` local worker rows. |
| Lead | The owner's account of 19 November 2026 in the [decision log](../decisions/owner-decisions.md) establishes prior use. The model, effort, work and verification are unknown. |

Read remaining quota with `/status` or on the account's usage page.

## Claude Code

Recorded models include `claude-fable-5-2`, `claude-opus-5-6`, `claude-opus-5-5`,
`claude-sonnet-5-6`, `claude-sonnet-5-5` and `claude-haiku-5-5`. Efforts range from
`low` to `max`. Name the full identifier in the delegate call
([token use and the served model](coding-agents.md#starting-a-delegate-on-any-coding-agent)).

| Role and configuration | What the evidence supports |
| --- | --- |
| Worker, Claude Fable 5.2 at High | 3 attempts (`0` since 22 Nov): 1 matched prose leaf (`#811`) passed and won blind; 1 hard change (`#838`) failed on Fable weekly quota at 2,666 s; 1 prose attempt (`#903`) failed immediately on quota. Avoid via `-p` (usage-credit billing risk). |
| Locator (smoke), Claude Opus 5.6 and Sonnet 5.6 at Low | Released `2026-12-21` (`$4/$20` and `$2/$10`, `1M` context, always-on adaptive thinking; served live on `claude 2.1.341` with one non-fatal `unrecognized_model` `stderr` notice; not yet on `agy 1.6.1`): `1/1` smoke each on `harness/contracts.py:1–30` (`9 s` Opus 5.6, `6 s` Sonnet 5.6, exact `models_reported`, `0` edits; [22 Dec record](../acceptance/2026-12-22-claude-56-guardrails-and-routing-update-987.md)). Worker, reviewer, diagnosis, frame, and judging calibration remain unmeasured locally. Conservative cyber/crypto/bio classifiers (plus LLM pretraining research on Opus 5.6) can trigger automatic server-side fallback to `5.5`/`5`/`4.8`; check `models_reported` on every run (excluding `null`, downgraded, or ambiguous runs from `5.6` calibration) and prefer Codex or `5.5` on security/sandbox/secrets/pretraining paths. |
| Worker, Claude Opus 5.5 at High | 40 attempts across bounded (19), hard changes (13), acceptance/design (4) and prose (4): `27/40` handed back, `12/40` (`30.0%`) timed out (480–2,400 s; `5/13` hard changes on `#1191`/`#1227`/`#1327`), `1` `unavailable` (`#950`). On `#1327` (`#979` `2/2`), Opus High timed out at `2,400 s` right before committing yet passed focused acceptance (`1` full-suite regression in `test_live_runner_export.py`), was rated `not_preferred` blind vs GPT-6.2 Sol High, and was discarded. Pass `--timeout 2400` and inspect timed-out worktrees. |
| Worker, Claude Opus 5.5 at Medium | 1 prose attempt (`#906`); handed back and passed after 1 repair. |
| Worker, Claude Sonnet 5.5 at Medium and High | Medium: 38 bounded attempts (`31/38` handed back, `7/38` `18.4%` timeouts at 420–2,400 s, med 556 s): 33 passed (26 without repair; 12 repairs on passed attempts, 14 across all 38), 1 failed, 4 unrecorded; 37 merged. Best used on small/medium disjoint slices (`--timeout 1500`–`1800`) when balancing pool load. High: 1 hard change timed out at 2,400 s (`#1191`), passed after 1 repair and merged. |
| Reviewer, Claude Opus 5.5 at High | 182 reviews (`175/182` handed back, `0` `empty_reply`; med 338 s): 741 confirmed, 7 rejected (`0.94%`; all `Review of code` rows `479/3`, or `473/3` excluding `#973`/`#986`/`#1013`/`#1322`). 5 timed out (420–900 s), 2 `failed` on quota (`#1090`, `#1105`). Pass `--timeout 900` and verify inspection scope on any 0-finding R1 review. |
| Reviewer, Claude Opus 5.5 at Medium | 19 reviews (13 code, 6 document); `19/19` handed back with 42 confirmed and 1 rejected findings (avoid for primary review). |
| Reviewer, Claude Sonnet 5.5 at High and Medium | High: `12/12` handed back (26 confirmed, 0 rejected; adds 1–3 defects as second reviewer to GPT-6.2). Medium: `10/10` handed back (verification/judging). |
| Explorer, Claude Opus 5.5 at High and Medium | `120/120` handed back (`100` High, `9` Medium, `11` unrecorded; 117 used): `62/62` synthesis at High; `8/8` run-evidence diagnosis at both Medium (`23.4%` fewer cached tokens than High) and High. |
| Explorer / Reviewer / Locator, Claude Haiku 5.5 | `65/65` handed back (44 exp, 13 rev, 8 loc; plus `1` `haiku` alias served by Sonnet): `14/14` lookups in 17 s at Low (`32–144 s` at High), `3/3` hand-back verification at High, `5/8` diagnosis with `1` wrong cause and unbriefed scratch writes at High. |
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
| Worker | One bounded documentation worker (`#995`, Gemini 4 Neon High, CLI `1.5.18`, no-command brief; handed back and merged unchanged). No repository code worker is recorded through the delegate call (the `#1011` native wrapper probe wrote a scratch script and ran its check on `1.5.20`; see [host note](coding-agents.md#starting-a-delegate-on-any-coding-agent) for `1.5.27`). The app's own worker edited two files on one watched documentation leaf. |
| Explorer, Gemini 4 Neon at Extra-high and High | Extra-high: `7/8` handed back (med 528 s; `4/4` synthesis `#861`/`#873`; `3/4` outside research with `1` `empty_reply` on CLI `1.5.27` shell denial `#1299`, resolved on the `#1299` no-shell retry). High: `39/43` explorers handed back (`2` empty diagnosis replies, `2` timeouts `#1128`). Suits no-shell synthesis and frame reading. |
| Reviewer & Explorer, Gemini 4 Carbon at High | Reviewer: `18/36` (`50%`) handed back (`9` quota refused, `5` pre-auto empty, `4` timed out 900–1,500 s; `9/18` handed-back `>900 s`, 29 conf/0 rej). Explorer: `37/40` handed back (`3` 900 s judging timeouts; 197–474 s `#977` diagnoses, up to 790 s across explorers; `8/8` causes). Avoid for reviews, judging, and verification; reserve for diagnosis fallback or low-hallucination outside research. |
| Explorer / Locator, Gemini Helium | Released `2026-12-18` succeeding Hydrogen at the same list price (`$1.50 / $7.50`, `1M` context, `agy 1.6.1` `low`/`medium`/`high` default/`xhigh`, Orchestrator executor): `2/2` `low` `locator` smoke probes handed back (`5 s` no-shell `harness/contracts.py` read, `6 s` read-only `git rev-parse --short HEAD`, `0 B` stderr, `0` edits; [18 Dec record](../acceptance/2026-12-18-gemini-helium-selector-and-routing-update-987.md)). Worker, reviewer, diagnosis, frame-reading, judging, and hand-back verification remain unmeasured locally. |
| Explorer / Reviewer / Locator, Gemini 4 Hydrogen | Succeeded by Gemini Helium (`2026-12-18`, still served on `agy 1.6.1`). `47/50` handed back at `3399ae4e` (`26` exp, `22` rev, `2` loc; `49/52` incl. `12 Dec` `locator` smoke probes; 2 pre-auto empty replies, 1 600 s reviewer timeout; see [host note](coding-agents.md#starting-a-delegate-on-any-coding-agent) for shell observations). Fast frame reading (`8/8` `<20 s`), middle group for judging (`97/105`) and verification. |
| Reviewer, print mode | Reviews accept a supplied diff in the brief (not clean-context primary review; [host guidance](coding-agents.md#delegation-roles)). Pre-auto Neon High handed back `1/17` without a no-command note vs `3/3` with one ([replay](../acceptance/2026-11-25-reviewer-recall-replay.md#the-gemini-starts), [start check](../acceptance/2026-11-26-reviewer-start-check.md)). Under `delegates/4` (`1.5.20`–`1.5.23`), Neon High handed back `24/24` live code reviews (23 conf/0 rej, med 530 s) and Antigravity Opus High handed back `13/17`. See [host note](coding-agents.md#starting-a-delegate-on-any-coding-agent) for `1.5.27`. |
| App lead, Gemini 4 Neon at High | The [watched documentation leaf](../acceptance/2026-11-19-antigravity-lead-trial-810.md) supports leading as far as a queued merge with the owner present. Verification was partial, the report overstated what was checked, and another lead completed the merge. There is no comparable evidence for source work. |
| Native roles (`locator`, `explorer`, `reviewer`, `worker`) | All four tracked `.agents/agents/` wrappers completed included-quota starts on CLI `1.5.20` (`22`–`58 s`, `4/4` `SUCCESS`; [availability check](../acceptance/2026-11-30-antigravity-availability-and-pricing-1011.md)). Structured JSON omits served models and logs show only `Gemini 4 Neon (High)`. See [host note](coding-agents.md#starting-a-delegate-on-any-coding-agent) for `--mode auto` fallback and `1.5.27` shell status. |

Antigravity has two quota groups, each with a weekly limit and, on the paid plans its
pages describe, a five-hour limit: the Gemini
models share one, so a refusal on Gemini 4 Neon can be followed by the same refusal on
Gemini 4 Carbon, and the Claude and GPT models it serves share the other. See
[retired consumer Antigravity routes](model-routing.md#what-each-configuration-costs-and-can-do)
for models removed from this account's `agy models` listing (`23` selectors active on CLI
`1.6.1` as of `2026-12-18`: `+4` `gemini-helium-{low,medium,high,xhigh}`, `-1` retired
`gemini-pro-orchestrator-argon`; [18 December Helium record](../acceptance/2026-12-18-gemini-helium-selector-and-routing-update-987.md)).
On CLI `1.6.1`, `agy usage` runs non-interactively and prints remaining weekly and
five-hour percentages for both quota groups (earlier `/usage`, `/quota` and `/credits`
slash commands remain interactive-only).

## Keeping this page current

Add attempts to the ledger. Change this page in the same pull request only when the
evidence changes a conclusion about a configuration, role, kind of work or limit.

[Operations index](../runbook.md).
