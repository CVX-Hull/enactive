"""Live runtime for the curator host: arms, frozen prices, host configuration, sandbox tool roots and `run_one`,
one curator session through a supervisor-owned spend broker.

The live runner, Sleep and lineage tools import this module. `tools/curator_host/shadow.py` is offline replay
tooling over sealed traces and imports from here, never the reverse.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, ''):
    sys.path.insert(0, str(ROOT))

from harness.curator import sandbox  # noqa: E402
from harness.curator.knowledge import Repository  # noqa: E402
from harness.curator.proxy import Price  # noqa: E402
from harness.curator.session import SessionConfig, run_session  # noqa: E402
from harness.curator.gate import VERDICT  # noqa: E402
from harness.curator.window import FULL, Window  # noqa: E402
from harness.money import format_usd, parse_provider_usd  # noqa: E402
from tools.spend_broker import validate_broker_url  # noqa: E402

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
HOST_SCHEMA = 'curator-host/3'
HOST_DIR = ROOT/'tools'/'curator_host'
# The only parts of the host package the sandboxed process may read: the Node host and its
# dependencies, its prompt, and `launch.py`, the one Python file the sandbox's argv runs. The runner,
# report and providers beside them stay unreadable to the curator.
HOST_READABLE = ('host.mjs', 'run.mjs', 'workspace-tools.mjs', 'prompt.md', 'package.json', 'launch.py', 'node_modules')
DEFAULT_PRICES = ROOT/'data'/'curator'/'openrouter-prices-2026-11-08.json'
GAME = 'cdda'
SERVICE_TIERS = ('default', 'flex')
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



def host_configuration(arm: Arm, prices: dict[str, Price], *, effort: str, max_requests: int, max_output_tokens: int,
                       request_timeout_seconds: int, wall_seconds: int, max_context_images: int,
                       workbench_timeout_seconds: int,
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
        service_tier=service_tier, text_only=bool(text_only),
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
    # Node checks the enclosing package metadata for the shared .js module's format.
    roots = (*node_roots, *((HOST_DIR/name).resolve() for name in HOST_READABLE),
             (ROOT/'web/app/contracts.js').resolve(), (ROOT/'web/package.json').resolve(),
             Path(sys.base_prefix).resolve(), *extra)
    for root in roots:
        refuse_broad_root(root)
    # node reads an OpenSSL configuration file at startup (under Homebrew, outside every root) and
    # aborts when it is refused; the host speaks plain http to the loopback broker, so none is needed.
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


MAX_TOOL_FAILURES = 16
TOOL_FAILURE_CHARS = 200
TOOL_FAILURE_KIND = re.compile(r'[a-z][a-z0-9-]{0,39}')
TRANSIENT_BROKER_REFUSALS = frozenset(('rate-breaker-open', 'concurrency-limit'))
RETRYABLE_GATEWAY_REFUSALS = frozenset(('upstream-failed', 'upstream-stall'))
MAX_BROKER_RETRY_AFTER_SECONDS = 3600.0


def has_policy_broker_refusal(rows: list[dict]) -> bool:
    """Return whether any logged broker-refusal event carried an HTTP 4xx policy refusal status."""
    return any(
        row.get('type') == 'broker-refusal'
        and type(row.get('status')) is int
        and 400 <= row['status'] < 500
        for row in rows
    )


def _parse_iso_wall(value: object) -> float | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.timestamp()


def broker_retry_after(rows: list[dict], *, now: float | None = None) -> float | None:
    """Return the remaining bounded Retry-After delay in seconds from the latest transient broker refusal."""
    for row in reversed(rows):
        if row.get('type') != 'broker-refusal' or row.get('code') not in TRANSIENT_BROKER_REFUSALS:
            continue
        value = row.get('retry_after')
        if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= MAX_BROKER_RETRY_AFTER_SECONDS:
            delay = float(value)
            if now is not None and type(now) in (int, float) and math.isfinite(now):
                refusal_wall = _parse_iso_wall(row.get('wall_time'))
                if refusal_wall is not None:
                    return max(0.0, min(delay, refusal_wall + delay - float(now)))
            return delay
        return None
    return None


def _tool_failure(call: dict) -> dict:
    """One failed `tool-call` event as a bounded summary row: which call, its classification and its reason."""
    text = lambda key, limit: call[key][:limit] if isinstance(call.get(key), str) else None  # noqa: E731
    kind = call.get('error_kind')
    return dict(request_id=text('request_id', 64), name=text('name', 64),
                kind=kind if isinstance(kind, str) and TOOL_FAILURE_KIND.fullmatch(kind) else 'unclassified',
                error=text('error', TOOL_FAILURE_CHARS))


def telemetry(rows: list[dict]) -> dict:
    """Digest of the host's JSON-lines telemetry."""
    start = next((r for r in rows if r.get('type') == 'host-start'), None)
    starts = [r for r in rows if r.get('type') == 'request-start']
    attempt_ends = [r for r in rows if r.get('type') == 'request-end']
    ends = [r for r in attempt_ends if not r.get('retry')]
    calls = [r for r in rows if r.get('type') == 'tool-call']
    end = next((r for r in reversed(rows) if r.get('type') == 'host-end'), None)
    total = lambda key: sum(r[key] for r in ends if isinstance(r.get(key), int))  # noqa: E731
    costs = []
    priced_attempts = set()
    for row in attempt_ends:
        value = row.get('cost')
        if type(value) not in (int, float):
            continue
        try:
            costs.append(parse_provider_usd(value))
        except ValueError:
            continue
        request_id = row.get('request_id')
        if isinstance(request_id, str) and not row.get('retry') and row.get('stop_reason') not in ('error', 'aborted'):
            priced_attempts.add(request_id)
    by_name: dict[str, int] = {}
    for call in calls:
        by_name[call['name']] = by_name.get(call['name'], 0) + 1
    failed = [call for call in calls if not call.get('ok')]
    finishes = [call for call in calls if call.get('name') == 'finish']
    applied_tiers = sorted({r['applied_service_tier'] for r in ends if isinstance(r.get('applied_service_tier'), str)})
    return dict(
        requests=len(starts), time_to_first_request_seconds=round(starts[0]['monotonic_ms'] / 1000, 3) if starts else None,
        first_request_prompt_tokens=next((r['prompt_tokens'] for r in ends if isinstance(r.get('prompt_tokens'), int)), None),
        requested_service_tier=start.get('requested_service_tier') if start else None,
        applied_service_tiers=applied_tiers,
        tokens=dict(prompt=total('prompt_tokens'), completion=total('completion_tokens'), cached=total('cached_tokens'),
                    cache_write=total('cache_write_tokens'), reasoning=total('reasoning_tokens')),
        host_reported_cost_usd=format_usd(sum(costs)) if costs else None,
        host_cost_complete=all(isinstance(r.get('request_id'), str) and r['request_id'] in priced_attempts for r in starts),
        tool_calls=dict(count=len(calls), failed=len(failed), by_name=by_name,
                        bytes=sum(c.get('bytes', 0) for c in calls)),
        tool_failures=[_tool_failure(call) for call in failed[-MAX_TOOL_FAILURES:]],
        finish_diagnostics=dict(calls=len(finishes), rejected=sum(1 for call in finishes if not call.get('ok')),
                                continuation_notes=sum(1 for r in rows if r.get('type') == 'continuation-note')),
        host_end=dict(reason=end.get('reason'), ok=end.get('ok')) if end else None,
        broker_refusals=[r['code'] for r in rows if r.get('type') == 'broker-refusal' and isinstance(r.get('code'), str)],
        model_status=sorted({r['status'] for r in ends if r.get('status') is not None}),
    )


def _write(path: Path, value: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=1, sort_keys=True, default=str) + '\n')
    return path


def run_one(*, arm_name: str, lineage: str, name: str, trace: Path, repo: Repository, host: dict,
            config_dir: Path, model_config: dict, broker_url: str, actor_id: str, out: Path,
            wall_seconds: int, window: Window = FULL, session_kind: str = 'admission',
            live_ingestion: bool = False, escalation_reason: str | None = None, projector=None) -> dict:
    """Run one sandboxed session using a capability issued by the owning supervisor."""
    _, port, _ = validate_broker_url(broker_url)
    session_dir = out/lineage/name
    session_dir.mkdir(parents=True)
    arm = ARMS[arm_name]
    summary = dict(schema=SCHEMA, kind='session', arm=arm_name, model=arm.model, effort=model_config['effort'],
                   lineage=lineage, trace_session=trace.name, session_kind=session_kind, window=window.record() or None,
                   published_before=repo.published(), started_wall=time.time(), escalation_reason=escalation_reason,
                   requested_service_tier=model_config['service_tier'], applied_service_tiers=[])
    started = time.monotonic()
    record = None
    try:
        with TemporaryDirectory(prefix='curator-host-', dir=config_dir) as directory:
            config_path = _write(Path(directory)/'host.json', dict(model_config, broker_url=broker_url, actor_id=actor_id))
            env = dict(host['env'], CURATOR_LIVE_INGESTION='1') if live_ingestion else host['env']
            config = SessionConfig(
                argv=host_argv(host, config_path),
                tools=(*host['roots'], config_path), limits=sandbox.Limits(wall_seconds=wall_seconds),
                proxy_port=port, extra_env=env, host=host_identity(host, model_config),
                grooming_brief=HOST_DIR/'grooming.md')
            record = run_session(repo, [trace], config, window=window, projector=projector,
                                 session_id=f'{name}-{uuid.uuid4().hex[:8]}', session_kind=session_kind)
        state = 'completed'
    except Exception as exc:  # noqa: BLE001 - a failed session is a result, not a crash of the run
        state = f'error: {type(exc).__name__}: {exc}'
    summary.update(run_state=state, wall_seconds=round(time.monotonic() - started, 3))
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
            hint_resolutions=record['hint_resolutions'], delayed_outcomes=record['delayed_outcomes'],
            published_after=record['published_after'],
            **telemetry(_lines(record_dir/'host-output.log')))
        reason = (summary['host_end'] or {}).get('reason')
        if reason in ('broker-refusal', 'broker-revoked'):
            summary['run_state'] = reason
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
