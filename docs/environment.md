---
owner: lead
review_trigger: Setup, dependency installation, owned resources or cleanup changes
status: active
---

# Environment ownership and retained evidence

Use [setup](setup.md) for installation, [evidence cleanup](operations/evidence-cleanup.md#evidence-retention-and-cleanup)
for retention and removal, and the [overview](overview.md) for supported scope.
This page maps every owned local resource: what it holds, who writes it and when it
goes. Dated records own individual build, run and cleanup receipts; the
[environment history](acceptance/2026-11-08-environment-history.md) holds the earlier
dated exceptions, which are not precedent for new changes.

## Owned resources

The [storage decision](decisions/owner-decisions.md#runtime-storage-cutover-2027-01-01)
gives each checkout one `.runtime/` root. Paths passed as a runtime root
name that directory. Live writers use `state/`, repeatable installations use
`cache/` and working files use `ephemeral/`. The main checkout owns
`evidence/`, `assets/` and `releases/`. Run campaigns that read sealed ancestors
there because player source indexes require real paths inside that checkout.
Use [the storage commands](operations/evidence-cleanup.md#managing-working-files)
to inspect usage, run disposable work and publish media.

| Resource | What it holds, and its lifecycle |
| --- | --- |
| `.venv/`, `.runtime/cache/` | Project Python environment, development tools and caches (pip, npm, Ruff, Puppeteer's browser). Dependency locks and setup own versions and install steps. No global package installation. |
| `.runtime/cache/Cataclysm.app`, `.runtime/cache/downloads/` | The prepared Tiles app and the pinned downloads setup builds it from (`tools/setup.py --download` refetches them). Use the wrapper with an explicit project userdir and windowed mode. |
| `.runtime/state/build-manifest.json` and its owned temporary workspace | Current build provenance, exact source and configuration, and the ownership marker. The recorded workspace may be outside the checkout because upstream Make does not reliably accept spaces. Verify the marker before removal; do not infer ownership from a path prefix. |
| `.runtime/state/lineages/`, `.runtime/state/spend-authorizations/` | Admission heads and spend ledgers. Keep closed and failed histories with their authorizations. |
| `.runtime/state/archive/`, `.runtime/state/replays/` | Preserved worlds and private replay inputs and results. Keep with their receipts. |
| `.runtime/state/campaigns/`, `.runtime/state/curator-configs/` | Operator configuration and campaign inputs. Preserve with the corresponding run. |
| `.runtime/state/user/` | Project configuration and saves. Preserve accepted checkpoints; archive and member-hash verify stale failed or technical worlds before removing active copies. No save editing or restoration to manufacture success. |
| `.runtime/state/computer-sessions/`, `.runtime/state/evaluations/`, `.runtime/state/bridge/` | Where current runs write frozen admissions, immutable PNGs, original ledgers and host traces, and evaluator records; `bridge/game.lock` is the shared game lock. Sealed into the evidence store before removal when a record cites them. Closed stores never restore authority. |
| `.runtime/state/knowledge/` | The knowledge repositories that curator sessions curate. Sealed into the evidence store before removal when a record cites them. |
| `.runtime/cache/computer-builds/` | Owned native adapter builds and their receipts, built fresh per [setup](setup.md). |
| `.runtime/ephemeral/logs/` | The prepared wrapper's game log (`game.log`), and earlier setup, build and check logs, kept by the [retirement record](acceptance/2026-11-07-runtime-retirement.md). |
| `.runtime/state/credentials.json` | The operator's credential reference: the name of a keychain item or environment variable, never a key. |
| `.runtime/ephemeral/worktrees/<leaf>` | One worktree per implementation leaf, with its own npm installs ([work items](workflows/work-items.md#ready-brief-and-execution-capacity)). Removed with its local branch when the leaf is Done and `git status` shows nothing uncommitted. |
| `.runtime/ephemeral/jobs/`, `.runtime/ephemeral/evidence-staging/` | Command-owned scratch and campaign evidence staging. Each producer cleans up its own work under the retention procedure. |
| `.runtime/assets/`, `.runtime/releases/` | Named relative links to sealed inputs and finished deliveries. The main checkout owns the targets and links. |
| `.runtime/evidence/` | The sealed, read-only evidence store, the only copy; [evidence cleanup](operations/evidence-cleanup.md) owns sealing, verification and removal. This clone's local Git configuration records that it holds the store. |
| `.runtime/state/config-backups/` | Owned by the lead. A copy of a coding-agent configuration file taken before it was replaced. Not read by any code; deleted only on the owner's direction. |
| `.runtime/ephemeral/checks/`, `.runtime/ephemeral/spectator-shots/` | Checker command output, [retained pytest fixtures](testing.md) and spectator screenshots (rewritten by each run); routine local output, prunable whenever no check runs. |
| `dist/` | Git-ignored local export output; seal an export into the evidence store when a record cites it. |
| `tools/player_host/node_modules/`, `tools/curator_host/node_modules/` | Locked dependencies of the player and curator host adapters; the npm cache stays in `.runtime/cache/npm`. No model or API credential belongs here. [Host setup](setup.md#install-the-generic-gameplay-host) and [curator hosts](operations/curator-hosts.md) own install and support limits. |
| `.codex/`, `.claude/`, `CLAUDE.md`, repository-local Git configuration and hooks | Project role definitions and public identity; no permission allowlists are tracked. Generated `.codex/config.toml`, `.mcp.json` and `.claude/settings.local.json` are machine-local and ignored. See [host activation](operations/coding-agents.md#per-user-activation). |

A new run writes only to the locations above or to a path its admission names.

Existing Python, Node, Xcode/Clang, uv and ffmpeg may be reused without modifying
their installations. New dependencies, caches and outputs remain project-local or in
explicitly recorded owned temporary builds. No broad Homebrew or cache cleanup,
profile edits, unrelated process termination or global service configuration.
A manifest describes a recorded artifact; inspect live state before cleanup.
Private runtime artifacts are ignored by Git and are verified only where the evidence
store holds them.
