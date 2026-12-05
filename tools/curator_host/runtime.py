"""Live runtime for the curator host: arms, frozen prices, host configuration, sandbox tool roots and `run_one`,
one curator session through its own proxy.

The live runner, Sleep and lineage tools import this module. `tools/curator_host/shadow.py` is offline replay
tooling over sealed traces and imports from here, never the reverse.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, ''):
    sys.path.insert(0, str(ROOT))

from harness.curator import sandbox  # noqa: E402
from harness.curator.knowledge import Repository  # noqa: E402
from harness.curator.proxy import ModelProxy, Price, SseReleaseBudget  # noqa: E402
from harness.curator.session import SessionConfig, run_session  # noqa: E402
from harness.curator.gate import VERDICT  # noqa: E402
from harness.curator.window import FULL, Window  # noqa: E402
from tools.campaign_supervision import credential  # noqa: E402
from tools.curator_host.providers import OPENROUTER  # noqa: E402

SCHEMA = 'curator-shadow/2'


def verdict_summary(verdicts: list[dict]) -> dict:
    unresolved = any(v.get('schema') != VERDICT or v.get('operation') not in ('submission', 'restore')
                     or v.get('status') not in ('published', 'rejected', 'unchanged') for v in verdicts)
    submissions = [v for v in verdicts if v.get('schema') == VERDICT and v.get('operation') == 'submission']
    return dict(submissions=len(submissions), accepted=sum(v.get('status') == 'published' for v in submissions),
                rejected=sum(v.get('status') == 'rejected' for v in submissions), unresolved=unresolved,
                verdicts=[dict(operation=v.get('operation'), status=v.get('status'), submission=v.get('submission'),
                               version=v.get('version'), diagnostics=v.get('diagnostics')) for v in verdicts])


PRICES_SCHEMA = 'curator-prices/1'
HOST_SCHEMA = 'curator-host/2'
HOST_DIR = ROOT/'tools'/'curator_host'
# The only parts of the host package the sandboxed process may read: the Node host and its
# dependencies, its prompt, and `launch.py`, the one Python file the sandbox's argv runs. The runner,
# report and providers beside them stay unreadable to the curator.
HOST_READABLE = ('host.mjs', 'run.mjs', 'workspace-tools.mjs', 'prompt.md', 'package.json', 'launch.py', 'node_modules')
DEFAULT_PRICES = ROOT/'data'/'curator'/'openrouter-prices-2026-11-08.json'
OPENROUTER_ORIGIN = 'https://openrouter.ai'
GAME = 'cdda'
KEY_VARIABLE = 'OPENROUTER_API_KEY'
HOST_BUDGET_SHARE = Decimal('0.85')  # the host's budget as a share of its session's proxy cap
LOOPBACK_KEY = 'loopback-test-key'  # a local test upstream never receives the operator's key
SERVICE_TIERS = ('default', 'flex')
MIN_UPSTREAM_TIMEOUT_SECONDS = 960.0  # >= 15 min queueing tolerance for non-real-time flex tiers
# Defaults for the host's per-session limits (the live runner's `host` settings and the shadow parser share them).
HOST_DEFAULTS = dict(effort=None, max_requests=120, max_output_tokens=16384, request_timeout_seconds=240,
                     wall_seconds=1800, max_context_images=16)


class CuratorHostError(ValueError):
    """The run cannot start as asked."""


@dataclass(frozen=True)
class Arm:
    model: str
    name: str
    provider: str
    effort: str
    flex_provider: str | None = None


# The arms are tracked configuration beside the frozen prices: each arm's OpenRouter model, display
# name, provider pins, and effort.
ARMS_SCHEMA = 'curator-shadow-arms/1'
ARMS_FILE = ROOT/'data'/'curator'/'shadow-arms.json'


def load_arms(path: Path = ARMS_FILE) -> dict[str, Arm]:
    data = json.loads(Path(path).read_text())
    if data.get('schema') != ARMS_SCHEMA:
        raise CuratorHostError(f'{path}: not a {ARMS_SCHEMA} file')
    return {name: Arm(**row) for name, row in data['arms'].items()}


ARMS = load_arms()


def load_prices(path: Path) -> dict[str, Price]:
    """Load the frozen base rates and any recorded long-prompt tier."""
    data = json.loads(Path(path).read_text())
    if data.get('schema') != PRICES_SCHEMA:
        raise CuratorHostError(f'{path}: not a {PRICES_SCHEMA} file')
    fields = ('input', 'output', 'cache_write', 'cache_read')

    def rates(row):
        if not isinstance(row, dict) or any(not isinstance(row.get(field), str) for field in fields):
            raise CuratorHostError(f'{path}: prices must be decimal strings')
        try:
            values = {field: Decimal(row[field]) for field in fields}
        except InvalidOperation as exc:
            raise CuratorHostError(f'{path}: invalid decimal price') from exc
        if any(not value.is_finite() or value < 0 for value in values.values()):
            raise CuratorHostError(f'{path}: prices must be finite and nonnegative')
        return values

    prices = {}
    for model, row in data['models'].items():
        base = rates(row)
        long_prompt = None
        if 'long_prompt' in row:
            tier = row['long_prompt']
            if (not isinstance(tier, dict) or set(tier) != {*fields, 'min_prompt_tokens'}
                    or type(tier['min_prompt_tokens']) is not int or tier['min_prompt_tokens'] <= 0):
                raise CuratorHostError(f'{path}: invalid long-prompt tier')
            long_prompt = (tier['min_prompt_tokens'], Price(**rates(tier)))
        prices[model] = Price(**base, long_prompt=long_prompt)
    return prices



def checked_upstream(upstream: str) -> str:
    """The upstream, which may only be OpenRouter or a local http origin (for tests)."""
    if upstream != OPENROUTER_ORIGIN and not re.fullmatch(r'http://(127\.0\.0\.1|localhost):[0-9]{1,5}', upstream):
        raise CuratorHostError('--upstream may only be OpenRouter or a local http origin (for tests)')
    return upstream


def route_key(upstream: str, runtime_root: Path) -> str | None:
    """The key the proxy presents upstream. A local test upstream never receives the operator's key.
    Otherwise the campaign's own resolution: the variable, else the operator's keychain item mapped in
    the git-ignored credentials map beside the runtime this run uses (not beside this code: from a
    worktree, the code's own checkout has no .runtime/credentials.json). The value goes only to the proxy."""
    if upstream != OPENROUTER_ORIGIN:
        return LOOPBACK_KEY
    return credential(KEY_VARIABLE, mapping=Path(runtime_root)/'credentials.json')


def host_configuration(arm: Arm, prices: dict[str, Price], *, effort: str, max_requests: int, max_output_tokens: int,
                       request_timeout_seconds: int, wall_seconds: int, max_context_images: int,
                       workbench_timeout_seconds: int, budget_usd: float,
                       service_tier: str = 'default', text_only: bool = False,
                       provider: str | None = None) -> dict:
    if service_tier not in SERVICE_TIERS:
        raise CuratorHostError(f'service_tier must be one of {", ".join(SERVICE_TIERS)}')
    tier_provider = arm.flex_provider if service_tier == 'flex' else None
    route_provider = provider or tier_provider or arm.provider
    price = prices[arm.model]
    per = lambda value: float(value)  # noqa: E731 - the host's cost entries are informational numbers
    return dict(
        schema=HOST_SCHEMA, effort=effort, max_requests=max_requests, request_timeout_seconds=request_timeout_seconds,
        budget_usd=budget_usd, service_tier=service_tier, text_only=bool(text_only),
        wall_seconds=wall_seconds, max_context_images=0 if text_only else max_context_images,
        workbench_timeout_seconds=workbench_timeout_seconds,
        model=dict(id=arm.model, name=arm.name, reasoning=True, input=['text', 'image'],
                   cost=dict(input=per(price.input), output=per(price.output), cacheRead=per(price.cache_read),
                             cacheWrite=per(price.cache_write)),
                   contextWindow=262144, maxTokens=max_output_tokens, thinkingLevelMap={effort: effort},
                   compat=dict(supportsDeveloperRole=False, supportsStore=False, supportsUsageInStreaming=True,
                               supportsReasoningEffort=True, supportsStrictMode=False,
                               maxTokensField='max_completion_tokens', thinkingFormat='openrouter',
                               openRouterRouting=dict(only=[route_provider], order=[route_provider],
                                                      allow_fallbacks=False, require_parameters=True))))


def _libraries(binary: Path) -> list[tuple[Path, Path | None]]:
    """(resolved library, directory holding the symbolic link its install name goes through, if any)."""
    out = subprocess.run(['/usr/bin/otool', '-L', str(binary)], capture_output=True, text=True, check=True).stdout
    found = []
    for line in out.splitlines()[1:]:
        name = line.strip().split(' (')[0]
        if name and not name.startswith(('/usr/lib/', '/System/', '@')):
            link = next((a.parent.resolve() for a in reversed(Path(name).parents) if a.is_symlink()), None)
            found.append((Path(name).resolve(), link))
    return found


def _keg(path: Path) -> Path:
    parts = path.parts
    return Path(*parts[:parts.index('Cellar') + 3]) if 'Cellar' in parts else path.parent


def node_tool_roots(node: Path | None = None) -> tuple[Path, tuple[Path, ...]]:
    """The resolved node binary and the directories it needs to run in the sandbox.

    A Homebrew node links its libraries from other kegs through `/opt/homebrew/opt/<name>` links,
    so each keg is a read-only tool root, and so is the directory of links (it holds only links, and
    the kegs behind them stay unreadable unless listed). A statically linked node needs only its
    own installation.
    """
    node = Path(node or shutil.which('node') or '').resolve()
    if not node.is_file():
        raise CuratorHostError('Node.js is required for the curator host')
    roots = {node.parents[1]}
    queue = [node]
    while queue:
        for library, link in _libraries(queue.pop()):
            if link is not None:
                roots.add(link)
            if library.is_file() and (keg := _keg(library)) not in roots:
                roots.add(keg)
                queue.append(library)
    return node, tuple(sorted(roots))


def refuse_broad_root(root: Path) -> None:
    """A readable tool root must not expose the disk, the home directory or the project runtime."""
    home = Path.home().resolve()
    project = ROOT.resolve()
    if root == Path('/') or root == home or root in home.parents or root in project.parents or root == project \
            or (project/'.runtime') in (root, *root.parents) or root in (project/'.runtime').parents:
        raise CuratorHostError(f'refusing a tool root that would expose too much: {root}')


def host_tools(extra: tuple[Path, ...] = ()) -> dict:
    """Everything the curator host process needs as sandbox tool roots, resolved."""
    if not (HOST_DIR/'node_modules').is_dir():
        raise CuratorHostError('Install the curator host first: npm --userconfig /dev/null --cache .cache/npm ci '
                          '--ignore-scripts --no-audit --no-fund --prefix tools/curator_host')
    node, node_roots = node_tool_roots()
    python = Path(os.path.realpath(sys.executable))
    roots = (*node_roots, *((HOST_DIR/name).resolve() for name in HOST_READABLE), Path(sys.base_prefix).resolve(), *extra)
    for root in roots:
        refuse_broad_root(root)
    # node reads an OpenSSL configuration file at startup (under Homebrew, outside every root) and
    # aborts when it is refused; the host speaks plain http to the loopback proxy, so none is needed.
    return dict(node=node, python=python, roots=tuple(dict.fromkeys(roots)),
                env=dict(CURATOR_PYTHON=str(python), OPENSSL_CONF='/dev/null'))


def host_argv(tools: dict, config_path: Path) -> tuple[str, ...]:
    """The sandbox argv: node runs behind `launch.py`, which gives it a pipe for its output."""
    return (str(tools['python']), '-I', str(HOST_DIR/'launch.py'), str(tools['node']), str(HOST_DIR/'run.mjs'),
            '--config', str(config_path))


def _lines(path: Path) -> list[dict]:
    rows = []
    if path.is_file():
        for line in path.read_text(errors='replace').splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    return rows


def telemetry(rows: list[dict]) -> dict:
    """Digest of the host's JSON-lines telemetry."""
    start = next((r for r in rows if r.get('type') == 'host-start'), None)
    starts = [r for r in rows if r.get('type') == 'request-start']
    ends = [r for r in rows if r.get('type') == 'request-end' and not r.get('retry')]
    calls = [r for r in rows if r.get('type') == 'tool-call']
    end = next((r for r in reversed(rows) if r.get('type') == 'host-end'), None)
    total = lambda key: sum(r[key] for r in ends if isinstance(r.get(key), int))  # noqa: E731
    costs = [r['cost'] for r in ends if isinstance(r.get('cost'), (int, float))]
    by_name: dict[str, int] = {}
    for call in calls:
        by_name[call['name']] = by_name.get(call['name'], 0) + 1
    applied_tiers = sorted({r['applied_service_tier'] for r in ends if isinstance(r.get('applied_service_tier'), str)})
    return dict(
        requests=len(starts), time_to_first_request_seconds=round(starts[0]['monotonic_ms'] / 1000, 3) if starts else None,
        first_request_prompt_tokens=next((r['prompt_tokens'] for r in ends if isinstance(r.get('prompt_tokens'), int)), None),
        requested_service_tier=start.get('requested_service_tier') if start else None,
        applied_service_tiers=applied_tiers,
        tokens=dict(prompt=total('prompt_tokens'), completion=total('completion_tokens'), cached=total('cached_tokens'),
                    cache_write=total('cache_write_tokens'), reasoning=total('reasoning_tokens')),
        host_reported_cost_usd=str(sum(Decimal(str(c)) for c in costs)) if costs else None,
        tool_calls=dict(count=len(calls), failed=sum(1 for c in calls if not c.get('ok')), by_name=by_name,
                        bytes=sum(c.get('bytes', 0) for c in calls)),
        host_end=dict(reason=end.get('reason'), ok=end.get('ok')) if end else None,
        model_status=sorted({r['status'] for r in ends if r.get('status') is not None}),
    )


def _ledger(path: Path) -> dict:
    rows = _lines(path)
    refusals = [r for r in rows if r.get('refused')]
    money = lambda key: [Decimal(str(r[key])) for r in rows if r.get(key) is not None]  # noqa: E731
    return dict(entries=len(rows), charged_usd=str(sum(money('charged'), Decimal(0))),
                max_reserved_usd=str(max(money('reserved'), default=Decimal(0))), refusals=len(refusals), refusal_reasons=sorted({r['refused'] for r in refusals}),
                forwarded=sum(1 for r in rows if not r.get('refused')),
                cap_refused=any(r.get('refused') == 'spend cap reached' for r in refusals),
                usage_missing=sum(1 for r in rows if r.get('usage_missing')))


def _write(path: Path, value: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1, sort_keys=True, default=str) + '\n')
    return path


def run_one(*, arm_name: str, lineage: str, name: str, trace: Path, repo: Repository, memory: Path | None,
            memory_note: str, host: dict, config_path: Path, config_dir: Path, model_config: dict, prices: dict[str, Price],
            key: str, upstream: str, cap: Decimal, out: Path, wall_seconds: int, max_output_tokens: int,
            window: Window = FULL, session_kind: str = 'admission', live_ingestion: bool = False,
            escalation_reason: str | None = None, sse_release_budget: SseReleaseBudget | None = None) -> dict:
    """One curator session through its own proxy. Returns the `curator-shadow/2` session summary."""
    session_dir = out/lineage/name
    session_dir.mkdir(parents=True)
    arm = ARMS[arm_name]
    upstream_timeout = max(MIN_UPSTREAM_TIMEOUT_SECONDS, float(model_config['request_timeout_seconds']) + 60.0)
    proxy = ModelProxy(provider=OPENROUTER, upstream=upstream, key=key, prices={arm.model: prices[arm.model]},
                       cap_usd=cap, ledger=session_dir/'proxy-ledger.jsonl', max_output_tokens=max_output_tokens,
                       routing=model_config['model']['compat']['openRouterRouting'],
                       upstream_timeout=upstream_timeout, sse_release_budget=sse_release_budget)
    # A killed runner may leave a billed request without a settlement receipt.
    # Hold this session's entire cap across a restart until its closure is recorded.
    _write(session_dir/'proxy-start.json', dict(cap_usd=str(cap)))
    # The host's own budget sits below the proxy cap, so its write and finish phases begin while
    # the proxy still admits requests (the proxy refuses on worst-case reservations, not spend).
    budget = float(cap * HOST_BUDGET_SHARE)
    session_config = _write(config_dir/f'{name}.json', dict(model_config, budget_usd=budget))
    summary = dict(schema=SCHEMA, kind='session', arm=arm_name, model=arm.model, effort=model_config['effort'],
                   lineage=lineage, trace_session=trace.name, session_kind=session_kind, window=window.record() or None,
                   memory=dict(passed=memory is not None, note=memory_note),
                   cap_usd=str(cap), host_budget_usd=budget, published_before=repo.published(),
                   started_wall=time.time(), escalation_reason=escalation_reason,
                   requested_service_tier=model_config['service_tier'], applied_service_tiers=[])
    started = time.monotonic()
    record = None
    pending = None
    port = proxy.start()
    try:
        env = dict(host['env'], CURATOR_LIVE_INGESTION='1') if live_ingestion else host['env']
        config = SessionConfig(
            argv=host_argv(host, session_config),
            tools=(*host['roots'], config_dir.resolve()),
            limits=sandbox.Limits(wall_seconds=wall_seconds), proxy=proxy, proxy_port=port,
            extra_env=env, host=host_identity(host, model_config), grooming_brief=HOST_DIR/'grooming.md')
        record = run_session(repo, [trace], config, window=window, memory=memory, session_id=f'{name}-{uuid.uuid4().hex[:8]}',
                             session_kind=session_kind)
        state = 'completed'
    except Exception as exc:  # noqa: BLE001 - a failed session is a result, not a crash of the run
        state = f'error: {type(exc).__name__}: {exc}'
    except BaseException as exc:
        pending = exc
        raise
    finally:
        try:
            closure = proxy.close()
            _write(session_dir/'proxy-close.json', closure)
        except Exception as exc:  # noqa: BLE001 - preserve an existing interruption/failure
            if pending is None:
                raise
            pending.add_note(f'Proxy shutdown failed: {type(exc).__name__}')
            try:
                _write(session_dir/'cleanup-failed.json', dict(error=type(exc).__name__))
            except OSError as failure:
                pending.add_note(f'Could not retain proxy shutdown failure: {type(failure).__name__}')
        wall = time.monotonic() - started
    ledger = _ledger(session_dir/'proxy-ledger.jsonl')
    summary.update(run_state=state, wall_seconds=round(wall, 3), cost_usd=closure['spent_snapshot_usd'],
                   proxy={**ledger, **{key: value for key, value in closure.items()
                                      if key not in ('schema', 'spent_snapshot_usd')}}, stopped_by_cap=ledger['cap_refused'])
    if record is not None:
        life = record['manifest']['lifecycle']
        record_dir = repo.state/'sessions'/record['manifest']['id']
        verdicts = record['verdicts']
        drafts = record['drafts']
        summary.update(
            session_id=record['manifest']['id'], record=str(record_dir), session_state=life['state'],
            coverage=record['manifest']['inputs'].get('coverage'),
            sandbox=dict(stopped=life.get('stopped'), returncode=life.get('returncode'), survivors=life.get('survivors'),
                         seconds=record['manifest']['provenance'].get('seconds'),
                         peak_memory_bytes=record['manifest']['provenance'].get('peak_memory_bytes')),
            errors=life.get('errors', []), refused=life.get('refused', []),
            **verdict_summary(verdicts),
            drafts=dict(created=drafts.get('created', []), renewed=drafts.get('renewed', []),
                        refused=drafts.get('refused', [])),
            published_after=record['published_after'],
            **telemetry(_lines(record_dir/'host-output.log')))
        if summary['requested_service_tier'] is None:
            summary['requested_service_tier'] = model_config['service_tier']
    _write(session_dir/'summary.json', summary)
    return summary


def host_identity(host: dict, model_config: dict) -> dict:
    package = json.loads((HOST_DIR/'package.json').read_text())
    node_version = subprocess.run([str(host['node']), '--version'], capture_output=True, text=True, check=True).stdout.strip()
    return dict(name=package['name'], version=package['version'], schema=HOST_SCHEMA, node=node_version,
                prompt_sha256=hashlib.sha256((HOST_DIR/'prompt.md').read_bytes()).hexdigest(),
                model=model_config['model']['id'], effort=model_config['effort'], max_requests=model_config['max_requests'])
