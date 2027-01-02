---
owner: maintainer
review_trigger: Responsibility, supported behavior, interfaces or qualification change
status: active
---

# Local setup and checks

Run from the repository root. Keep dependencies, apps, saves, caches and evidence
project-local. Setup does not install global packages or launch a game. Use an
existing Python 3.12+ and Node.js 22.19+ runtime; the checked configuration uses
Python 3.14/macOS and hosted portable CI uses Python 3.14/Node22. Other hosts need
separate qualification. Native preparation requires macOS/Xcode command-line tools.

```sh
python3 tools/setup.py
python3 tools/setup.py --help
python3 tools/setup.py --venv
```

No flags prints read-only status. The optional `.venv` uses the selected existing
interpreter. [Requirements](../requirements.in) and the hashed
[development lock](../requirements-dev.lock) pin runtime and check dependencies.

## Install development controls locally

### Choose an explicit Git identity

Configure only this checkout with your intended public identity:

```sh
git config --local user.useConfigOnly true
git config --local user.name "YOUR_PUBLIC_NAME"
git config --local user.email "YOUR_GITHUB_NOREPLY_ADDRESS"
git var GIT_AUTHOR_IDENT
git var GIT_COMMITTER_IDENT
```

Never infer a public identity from the Mac account. Inspect author/committer and
full messages, including co-author trailers, before publication.

### Install pinned packages

With an existing `uv` executable:

```sh
UV_CACHE_DIR="$PWD/.runtime/cache/uv" UV_PYTHON_DOWNLOADS=never uv pip install --no-config --default-index https://pypi.org/simple --python .venv/bin/python --require-hashes -r requirements-dev.lock
```

Or bootstrap pip inside the local environment:

```sh
.venv/bin/python -m ensurepip
.venv/bin/python -m pip --isolated install --index-url https://pypi.org/simple --cache-dir "$PWD/.runtime/cache/pip" --require-hashes -r requirements-dev.lock
```

Installation needs network; checks never install dependencies.

### Install the generic gameplay host

Install the selected player host adapter from its pinned npm lock.

```sh
npm --userconfig /dev/null --cache "$PWD/.runtime/cache/npm" --prefix tools/player_host ci --ignore-scripts --no-audit --no-fund
```

For the pinned route, its credential variable and dedicated host configuration,
see [player host operations](operations/player-host.md).

The shared repository resolver for supervised gameplay and offline tooling is
`tools/credentials.py`. It checks the environment first,
then looks up a mapped item in the macOS Keychain. Keep plaintext keys out of
files, arguments and logs. Store the key as a generic password
(`security add-generic-password -s YOUR_ITEM -a "$USER" -w` prompts for it).
Map the credential variable in the frozen `route.json` to your item in the checkout's
git-ignored `.runtime/state/credentials.json`.

```json
{"YOUR_ROUTE_KEY_VARIABLE": {"keychain_service": "YOUR_ITEM"}}
```

Create this map in the worktree you run from. The map stores only service names.
Use this metadata-only command to check all mapped credential names.

```sh
.venv/bin/python -m tools.credentials check
```

## Configure the structured player tools

Inspect the current MCP schemas without creating a runtime.

```sh
.venv/bin/python -m tools.configure_player_tools --describe
```

The campaign driver creates each actor's adapter and MCP configuration.
For a separately selected actor configuration, the generator uses
explicit project-local paths and refuses to overwrite the output:

```sh
.venv/bin/python -m tools.configure_player_tools --actor-config /absolute/project/actor.json --output /absolute/project/mcp.json
```

[Player tools](../harness/player_tools.py) own tool arguments; the
[player guide](player-guide.md) explains use.

## Install the viewer test browser

```sh
npm --userconfig /dev/null --cache "$PWD/.runtime/cache/npm" ci --ignore-scripts --no-audit --no-fund
node_modules/.bin/puppeteer browsers install chrome
```

The npm lock pins Puppeteer; `.puppeteerrc.cjs` keeps the browser download and
profiles under `.cache`. The viewer and investigation suites launch that browser;
a denied launch is a failed check. Do not use global installs or an unpinned `npx`
fallback. Diagrams are Mermaid blocks in their pages and need no local tool:
[Visual requirements](standards/documentation.md#visual-explanations) say how to
preview and review them.

## Explicit native stages

Prepare the project-local CDDA application and pinned upstream source separately
from the mechanical SDL adapter:

```sh
.venv/bin/python tools/setup.py --download
.venv/bin/python tools/setup.py --extract
.venv/bin/python tools/setup.py --app
.venv/bin/python tools/setup.py --build --jobs 6
.venv/bin/python tools/setup.py --install
```

Stages are opt-in; install only after the owned game exits. Existing app/build
outputs are preserved/refused rather than silently replaced. The
[upstream manifest](../native/upstream.json) owns source/app checksums.
Extraction records a uniquely owned temporary build and manifest because the
upstream build does not reliably support paths with spaces. Preserve existing
binary bytes and build receipts before rebuilding; remove only a verified owned
workspace for a fresh extraction.

The [preparation tool](../tools/prepare_game.py) creates a fixed wrapper and explicit
project userdir with `FULLSCREEN=no` and normal `ENABLE_MOUSE=true`. The computer
layer does not know or override game input settings. Never launch fullscreen or
an unprepared stock app. The wrapper preserves the inherited lock/socket and
restores the selected library path across macOS shell launch.

Build the sole current adapter with the prepared local frameworks and a fresh
project-local output directory:

```sh
.venv/bin/python tools/build_computer.py --resources "$PWD/.runtime/cache/Cataclysm.app/Contents/Resources" --output "$PWD/.runtime/cache/computer-builds/SELECTED_FRESH_BUILD"
```

This builds `bridge.dylib` and the native fixture, retaining commands/source/output
hashes in `build.json`. It is not a gameplay pass. Launch only through the frozen
[current campaign custodian](operations/campaign-run.md).

## Common checks and local hook

```sh
.venv/bin/python tools/check.py --fast
.venv/bin/python tools/check.py
```

`--fast` is a checkpoint check; run relevant focused tests before development
play. The default is full portable regression. Protected profiles and selection
are owned by [CI policy](workflows/ci-profiles.md#protected-ci-profiles), with exact
membership in [tools/ci.py](../tools/ci.py). [Testing](testing.md) explains scope.
For a reviewed, pushed branch the maintainer can run
`.venv/bin/python tools/ci.py --publish-local` before opening the PR.
The controller uses [that result or hosted execution](workflows/ci-profiles.md#jobs-of-the-check).
Checks do not compile the adapter or qualify actual game behavior.

Enable the optional fast-check hook with `git config --local core.hooksPath .githooks`.
The hook satisfies the fast checkpoint for that working tree and uses the current checkout's `.venv`, with
the main checkout's `.venv` as a fallback. Inspect the staged diff separately
before committing.

## Build metadata migration

Setup build manifests and current campaign/session stores have separate versions.
Unsupported versions refuse without rewriting. Preserve old artifacts and choose
fresh explicit outputs; [migration](operations/migration.md) owns data treatment.

## Evidence and releases

Commit and inspect a coherent checkpoint before native/gameplay qualification.
Record exact source/tree, external inputs, binaries, configuration, limits,
outcomes and unrun lanes. Independent review and the appropriate protected CI
profile precede formal acceptance/merge; broad source changes require full
regression. No setup command authorizes paid calls, publication or another run.
