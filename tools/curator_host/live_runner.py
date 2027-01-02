"""Read settled campaign windows and run the curator through its supervisor-issued capability."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import time
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
if __package__ in (None, ''):
    sys.path.insert(0, str(ROOT))

from harness.evaluation.registry import BINDINGS, DEFAULT_BINDING
from harness.contracts import COVERAGE_REFUSAL_REASONS, coverage_delivery_key, wall_seconds  # noqa: E402
from harness.curator import hint_resolutions, hygiene as curator_hygiene  # noqa: E402
from harness.curator.gate import hold_repository_lock, journal, published_history  # noqa: E402
from harness.curator.knowledge import KnowledgeError, Repository  # noqa: E402
from harness.curator.runner import (  # noqa: E402
    COVERAGE_DELIVERY_FILE,
    FLEX_DEFERRED,
    FlexEscalation,
    SPEND_REFUSED,
    HygieneSettings,
    LiveReader,
    Outcome,
    Reading,
    Runner,
    RunnerError,
    Settings,
    SNAPSHOTS,
    TagLook,
)
from harness.curator.session import FLEX_DEFERRED_EXIT_CODE, REQUEST_LIMIT, REQUEST_LIMIT_REJECTED  # noqa: E402
from harness.curator.window import STAGED_SLICE, Window  # noqa: E402
from harness.evaluation.core.sources import MANIFEST_SCHEMA  # noqa: E402
from harness.jsonio import canonical  # noqa: E402
from harness.trace.projection import project, valid_context  # noqa: E402
from harness.watch_terminal import actor_id_ordinal, read_watch_start  # noqa: E402
from tools import knowledge_export  # noqa: E402
from tools.spend_broker import ProviderRoute, validate_broker_url  # noqa: E402
from tools.curator_host.providers import campaign_openrouter  # noqa: E402
from tools.campaign_package import DELIVERED_DIRECTORY, RUNNER_DIRECTORY, read_lineage_config  # noqa: E402
from tools.curator_host import runtime as host_runtime  # noqa: E402

CONFIG_SCHEMA = 'curator-runner-config/5'
REQUIRED = {'schema', 'knowledge_root', 'arm'}
SETTINGS = ('trigger_steps', 'ceiling_steps', 'poll_seconds', 'watch_seconds', 'op_page_limit', 'change_page_limit')
OPTIONAL = {'binding_id', 'service_tier', 'provider', 'flex_escalation', 'hygiene', 'upstream', 'prices', 'host', *SETTINGS}
HOST = ('effort', 'max_requests', 'max_output_tokens', 'request_timeout_seconds', 'wall_seconds',
        'max_context_images')
HYGIENE_FIELDS = ('enabled', 'min_windows', 'max_unexamined_steps', 'max_requests', 'wall_seconds',
                  'max_consecutive_failures')
ESCALATION_FIELDS = ('after_deferrals', 'cooldown_windows', 'cooldown_seconds')
FLEX_DEFAULT_TIMEOUT_SECONDS = 960
MAX_REQUEST_TIMEOUT_SECONDS = 1800
HYGIENE_MAX_OUTPUT_TOKENS = 8192
STOPPED, FAILED, INTERRUPTED = 1, 2, 130


class ConfigError(ValueError):
    """The runner's configuration cannot be used."""


def _path(value: object, name: str) -> Path:
    if not isinstance(value, str) or not value:
        raise ConfigError(f'{name} is a path')
    path = Path(value)
    return (path if path.is_absolute() else ROOT/path).resolve()


def _hygiene_settings(raw: object) -> HygieneSettings:
    if raw is None:
        return HygieneSettings()
    if not isinstance(raw, dict) or raw.keys() - set(HYGIENE_FIELDS):
        raise ConfigError(f'hygiene may have {list(HYGIENE_FIELDS)}')
    try:
        return HygieneSettings(**raw)
    except (ValueError, TypeError) as exc:
        raise ConfigError(str(exc)) from exc


def _escalation_settings(raw: object, tier: str, provider: str | None, arm: host_runtime.Arm) -> FlexEscalation | None:
    if raw is None:
        return None
    if not isinstance(raw, dict) or raw.keys() - set(ESCALATION_FIELDS):
        raise ConfigError(f'flex_escalation may have {list(ESCALATION_FIELDS)}')
    if tier != 'flex' or provider is not None or not arm.flex_provider:
        raise ConfigError('flex_escalation requires service_tier flex, a Flex-capable arm and no provider override')
    try:
        return FlexEscalation(**raw)
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc


def read_config(path: Path, runtime: Path) -> dict:
    """The validated configuration, with paths resolved and defaults filled in."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as exc:
        raise ConfigError(f'{path}: unreadable configuration: {exc}') from exc
    if not isinstance(data, dict) or data.get('schema') != CONFIG_SCHEMA:
        raise ConfigError(f'{path}: not a {CONFIG_SCHEMA} file')
    if REQUIRED - data.keys() or data.keys() - REQUIRED - OPTIONAL:
        raise ConfigError(f'{path}: needs {sorted(REQUIRED)}; may have {sorted(OPTIONAL)}')
    binding_id = data.get('binding_id', DEFAULT_BINDING)
    if not isinstance(binding_id, str) or binding_id not in BINDINGS:
        raise ConfigError(f'unknown game binding {binding_id!r}')
    raw_val = data.get('knowledge_root')
    if not isinstance(raw_val, str) or not raw_val.strip():
        raise ConfigError('knowledge_root must be a non-empty string')
    raw_input = Path(raw_val)
    if '..' in raw_input.parts:
        raise ConfigError(f'knowledge_root must not contain parent traversal: {raw_val}')
    raw_boundary = Path(os.path.abspath(Path(runtime) / 'state/knowledge'))
    boundary = Path(runtime).resolve() / 'state/knowledge'
    raw_knowledge = Path(os.path.abspath(raw_input if raw_input.is_absolute() else ROOT / raw_input))
    if raw_knowledge.is_relative_to(raw_boundary):
        check_base = raw_boundary
    elif raw_knowledge.is_relative_to(boundary):
        check_base = boundary
    else:
        raise ConfigError(f'knowledge_root must be inside {boundary}')
    if raw_knowledge == check_base:
        raise ConfigError(f'knowledge_root must be inside {boundary}')
    cursor = check_base
    for part in raw_knowledge.relative_to(check_base).parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ConfigError(f'knowledge_root must not traverse symbolic links: {cursor}')
    knowledge = raw_knowledge.resolve()
    if boundary not in knowledge.parents:
        raise ConfigError(f'knowledge_root must be inside {boundary}')
    for directory in (knowledge, *knowledge.parents):
        if os.path.lexists(directory / '.git'):
            raise ConfigError(f'knowledge_root is inside a Git repository at {directory}')
        if directory == boundary:
            break
    game_dir = knowledge / binding_id
    state_dir = knowledge / f'{binding_id}.state'
    for candidate in (game_dir, state_dir):
        if candidate.is_symlink():
            raise ConfigError(f'{candidate} must not be a symlink')
    game_git = game_dir / '.git'
    if game_git.is_symlink() or (os.path.lexists(game_git) and not game_git.is_dir()):
        raise ConfigError(f'{game_git} must be a plain directory')
    if data['arm'] not in host_runtime.ARMS:
        raise ConfigError(f'unknown arm {data["arm"]!r}; choose one of {", ".join(sorted(host_runtime.ARMS))}')
    arm = host_runtime.ARMS[data['arm']]
    service_tier = data.get('service_tier', 'flex' if arm.flex_provider else 'default')
    if not isinstance(service_tier, str) or service_tier not in host_runtime.SERVICE_TIERS:
        raise ConfigError(f'service_tier must be one of {", ".join(host_runtime.SERVICE_TIERS)}')
    provider = data.get('provider')
    if provider is not None and (not isinstance(provider, str) or not provider.strip()):
        raise ConfigError('provider must be a non-empty string')
    escalation = _escalation_settings(data.get('flex_escalation'), service_tier, provider, arm)
    host_raw = data.get('host', {})
    if not isinstance(host_raw, dict) or host_raw.keys() - set(HOST):
        raise ConfigError(f'host may have {list(HOST)}')
    defaults = host_runtime.HOST_DEFAULTS
    host = {name: host_raw.get(name, defaults[name]) for name in HOST}
    if service_tier == 'flex' and 'request_timeout_seconds' not in host_raw:
        host['request_timeout_seconds'] = max(host['request_timeout_seconds'], FLEX_DEFAULT_TIMEOUT_SECONDS)
    for name in HOST[1:]:
        if type(host[name]) is not int or host[name] < 1:
            raise ConfigError(f'host {name} must be a positive integer')
    if host['request_timeout_seconds'] > MAX_REQUEST_TIMEOUT_SECONDS:
        raise ConfigError(f'host request_timeout_seconds must not exceed {MAX_REQUEST_TIMEOUT_SECONDS}')
    if host['effort'] is not None and not isinstance(host['effort'], str):
        raise ConfigError('host effort is a string')
    if host['wall_seconds'] <= 30:
        raise ConfigError('host wall_seconds must exceed 30')
    hygiene = _hygiene_settings(data.get('hygiene'))
    try:
        settings = Settings(**{name: data[name] for name in SETTINGS if name in data})
        upstream = data.get('upstream', 'https://openrouter.ai')
        parts = urlsplit(upstream)
        if (upstream != 'https://openrouter.ai' and
                not (parts.scheme == 'http' and parts.hostname == '127.0.0.1' and parts.port
                     and parts.netloc == f'127.0.0.1:{parts.port}' and not (parts.path or parts.query or parts.fragment))):
            raise ValueError('Select the OpenRouter origin or a loopback stand-in origin')
    except (ValueError, TypeError) as exc:
        raise ConfigError(str(exc)) from exc
    return dict(knowledge_root=knowledge, binding_id=binding_id, arm=data['arm'],
                service_tier=service_tier, provider=provider, flex_escalation=escalation, hygiene=hygiene, upstream=upstream,
                prices=_path(data['prices'], 'prices') if 'prices' in data else host_runtime.DEFAULT_PRICES,
                settings=settings, host=host)


def broker_routes(config: dict, credential) -> dict[str, ProviderRoute]:
    prices = host_runtime.load_prices(config['prices'])
    key = None
    selected = {'curator': None}
    if config['flex_escalation'] is not None:
        selected['curator-default'] = 'flex-deferred'
    routes = {}
    timeout = float(config['host']['request_timeout_seconds'])
    for name, escalation in selected.items():
        host = session_host_configuration(config, prices, escalation_reason=escalation)
        model = host['model']
        provider, price = campaign_openrouter(model, host['service_tier'], curator_price=prices[model['id']])
        if key is None:
            key = credential('OPENROUTER_API_KEY') if config['upstream'] == 'https://openrouter.ai' else 'local-stand-in'
        routes[name] = ProviderRoute(name, provider, config['upstream'], key, {model['id']: price},
            routing=model['compat']['openRouterRouting'], max_output_tokens=config['host']['max_output_tokens'],
            absolute_timeout=timeout,
            **({'header_timeout': timeout} if host['service_tier'] == 'flex' else {}))
    return routes


def session_host_configuration(config: dict, prices: dict, *,
                               text_only: bool = False, max_requests: int | None = None,
                               wall_seconds: int | None = None, max_output_tokens: int | None = None,
                               escalation_reason: str | None = None) -> dict:
    """Freeze host settings from a runner configuration for admission or hygiene."""
    host = config['host']
    arm = host_runtime.ARMS[config['arm']]
    effective_wall = wall_seconds if wall_seconds is not None else host['wall_seconds']
    return host_runtime.host_configuration(
        arm, prices, effort=host['effort'] or arm.effort,
        max_requests=max_requests if max_requests is not None else host['max_requests'],
        max_output_tokens=max_output_tokens if max_output_tokens is not None else host['max_output_tokens'],
        request_timeout_seconds=host['request_timeout_seconds'], wall_seconds=effective_wall - 30,
        max_context_images=0 if text_only else host['max_context_images'],
        workbench_timeout_seconds=60,
        service_tier='default' if escalation_reason else config['service_tier'], text_only=text_only,
        provider=config.get('provider'))


def _host_ran(summary: dict) -> bool:
    """The sandboxed host wrote output, so it was launched."""
    record = summary.get('record')
    log = Path(record)/'host-output.log' if record else None
    return log is not None and log.is_file() and log.stat().st_size > 0


def _flex_deferred(summary: dict) -> bool:
    return (summary.get('sandbox', {}).get('returncode') == FLEX_DEFERRED_EXIT_CODE
            or (summary.get('host_end') or {}).get('reason') == FLEX_DEFERRED)


def _host_log_rows(summary: dict) -> list[dict] | None:
    record = summary.get('record')
    if not record:
        return None
    log = Path(record)/'host-output.log'
    if not log.is_file():
        return None
    return host_runtime._lines(log)


def _outcome(summary: dict, *, now: float | None = None) -> Outcome:
    state = summary.get('session_state')
    error = summary['run_state'] if summary['run_state'] != 'completed' else None
    sandbox = summary.get('sandbox', {})
    stop = None
    refusals = set(summary.get('broker_refusals', ()))
    log_rows = _host_log_rows(summary)
    transient_refusal = bool(host_runtime.TRANSIENT_BROKER_REFUSALS & refusals)
    if log_rows is not None:
        policy_refusal = host_runtime.has_policy_broker_refusal(log_rows)
    else:
        policy_refusal = bool(
            refusals - host_runtime.TRANSIENT_BROKER_REFUSALS - host_runtime.RETRYABLE_GATEWAY_REFUSALS
        )
    host_reason = (summary.get('host_end') or {}).get('reason')
    transient = (
        transient_refusal and not policy_refusal
        and (error == 'broker-refusal' or host_reason == 'unvalidated-submissions')
    )
    if 'session_id' in summary and (sandbox.get('survivors') or
            sandbox.get('survivors') is None and _host_ran(summary)):
        stop = 'cleanup-unconfirmed'
    elif (error == 'broker-refusal' or (host_reason == 'unvalidated-submissions' and policy_refusal)) and not transient:
        stop = SPEND_REFUSED
    elif error == 'broker-revoked':
        stop = error
    elif _flex_deferred(summary):
        stop = FLEX_DEFERRED
    elif sandbox.get('stopped') in (REQUEST_LIMIT, REQUEST_LIMIT_REJECTED):
        stop = sandbox['stopped']
    retry_after = (
        host_runtime.broker_retry_after(log_rows, now=time.time() if now is None else now)
        if transient and stop is None and log_rows is not None
        else None
    )
    return Outcome(state=state, verdicts=tuple(summary.get('verdicts', ())), session_id=summary.get('session_id'),
        refused=transient and stop is None or state is None and bool(error and error.startswith('error: SessionError:')),
        stop=stop, error=error,
        provider_error=sandbox.get('stopped') == 'provider-error' or host_reason == 'provider-error',
        details={k: summary.get(k) for k in ('host_reported_cost_usd', 'requested_service_tier',
                                             'applied_service_tiers', 'escalation_reason')},
        retry_after_seconds=retry_after)


def _slice_projector(bounds: Window):
    """The trace projection, with the bounds of the staged operations recorded in its manifest."""
    def projector(sessions: list[Path], out: Path) -> dict:
        return dict(project(sessions, out), **{STAGED_SLICE: bounds.record()})
    return projector


class Sessions:
    """Run ingestion and hygiene windows with the same scoped curator capability."""

    def __init__(self, directory: Path, config: dict, repo: Repository, broker_url: str,
                 *, default_broker_url: str | None = None, reader: LiveReader | None = None):
        validate_broker_url(broker_url)
        if default_broker_url is not None:
            validate_broker_url(default_broker_url)
        if config['flex_escalation'] is not None and default_broker_url is None:
            raise ConfigError('Flex escalation requires a supervisor-issued default capability')
        self.config, self.repo, self.reader = config, repo, reader
        self.broker_url, self.default_broker_url = broker_url, default_broker_url
        self.directory = directory
        self.out, self.config_dir = directory / 'sessions', directory / 'host-config'
        self.config_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.prices = host_runtime.load_prices(config['prices'])
        self.tools = None

    def _run(self, read: Reading, window: Window, label: str, *, escalation_reason: str | None,
             drain_deadline: float | None = None, hygiene: bool = False,
             staged_slice: Window | None = None) -> Outcome:
        host = self.config['host']
        settings = self.config['hygiene']
        wall = settings.wall_seconds if hygiene else host['wall_seconds']
        if drain_deadline is not None:
            wall = min(wall, int(drain_deadline - time.monotonic()))
        # Reserve the host shutdown margin already included in model configuration.
        if wall <= 30:
            return Outcome(state=None, stop='deadline-reached')
        if self.tools is None:
            try:
                self.tools = host_runtime.host_tools()
            except (host_runtime.CuratorHostError, OSError, subprocess.CalledProcessError) as exc:
                return Outcome(state=None, stop=f'host-unavailable: {exc}')
        model_config = session_host_configuration(self.config, self.prices, text_only=hygiene, wall_seconds=wall,
            max_requests=settings.max_requests if hygiene else None,
            max_output_tokens=min(host['max_output_tokens'], HYGIENE_MAX_OUTPUT_TOKENS) if hygiene else None,
            escalation_reason=escalation_reason)
        summary = host_runtime.run_one(arm_name=self.config['arm'], lineage='hygiene' if hygiene else read.directory.name,
            name=label, trace=read.directory, repo=self.repo, host=self.tools, config_dir=self.config_dir,
            model_config=model_config, broker_url=self.default_broker_url if escalation_reason else self.broker_url,
            actor_id=label, out=self.out, wall_seconds=wall, window=window, live_ingestion=not hygiene,
            session_kind='hygiene' if hygiene else 'admission', escalation_reason=escalation_reason,
            projector=None if staged_slice is None else _slice_projector(staged_slice))
        if not hygiene and summary.get('delayed_outcomes') is not None:
            try:
                rows = list(hint_resolutions.latest_resolutions(self.repo.state).values())[-hint_resolutions.MIRROR_ROWS:]
                hint_resolutions.atomic_write(self.directory/hint_resolutions.LEDGER,
                                              ''.join(canonical(row) + '\n' for row in rows))
                queue = hint_resolutions.read_queue(self.repo.state)
                hint_resolutions.atomic_write(self.directory/hint_resolutions.QUEUE, canonical(queue) + '\n')
            except (OSError, ValueError, RecursionError) as exc:
                print(f'curator editorial mirror: {type(exc).__name__}: {exc}', file=sys.stderr, flush=True)
        return _outcome(summary)

    def __call__(self, read: Reading, window: Window, label: str, *, escalation_reason: str | None = None,
                 drain_deadline: float | None = None) -> Outcome:
        return self._run(read, window, label, escalation_reason=escalation_reason, drain_deadline=drain_deadline)

    def hygiene(self, read: Reading, label: str, *, escalation_reason: str | None = None) -> Outcome:
        provenance = self.repo.provenance()
        previous = provenance.get('last_admission')
        if self.reader is None or previous is None:
            return Outcome(state=None, refused=True)
        coverage = previous['coverage']
        actor, verified = coverage.get('actor'), coverage.get('last_step')
        if coverage['session'] != self.reader.run.name or actor is None or type(verified) is not int:
            return Outcome(state=None, refused=True)
        frames = provenance['frames']
        cited_steps = [
            pos['step'] for frame in previous['citations']
            if (pos := frames.get(frame)) is not None
            and pos['session'] == coverage['session'] and pos['actor'] == actor
        ]
        end = max([verified, *cited_steps])
        ceiling = self.config['settings'].ceiling_steps
        start = max(1, end - ceiling + 1)
        operations, _ = self.reader.model.window_rows(actor, start, end) if end >= 1 else ([], False)
        if not operations:
            # An unverified first frame stops verified coverage before this actor's first operation.
            actor_rows, _ = self.reader.model.window_rows(actor, max(1, verified + 1), self.reader.model.cursors()[0])
            if not actor_rows:
                return Outcome(state=None, refused=True)
            end = actor_rows[0]['seq']
            start = max(1, end - ceiling + 1)
            operations, _ = self.reader.model.window_rows(actor, start, end)
        with TemporaryDirectory(dir=self.out.parent / SNAPSHOTS) as staging:
            window = Window(self.reader.run.name, actor, start, end)
            staged = self.reader.stage(read, window, Path(staging))
            # Only this actor's operations are staged, so after a handoff the slice begins later than `start`.
            bounds = Window(window.session, actor, operations[0]['seq'], end)
            return self._run(staged, Window(), label, escalation_reason=escalation_reason, hygiene=True,
                             staged_slice=bounds)


VERSION_FILE = re.compile(r'v(0|[1-9][0-9]*)\.json')
SESSION_ID_RE = re.compile(r'[0-9a-f]{32}')
COVERED_PREFIX_FILE = 'covered-prefix.json'
COVERED_PREFIX_SCHEMA = 'curator-covered-prefix/2'


def delivery_target(run: Path, *, session_id: str | None = None, root: Path = ROOT) -> tuple:
    """Read delivery settings only after validating the atomic launch binding."""
    data = (run / 'manifest.json').read_bytes()
    manifest = json.loads(data)
    if not isinstance(manifest, dict) or manifest.get('schema') != MANIFEST_SCHEMA:
        raise ValueError(f'{run / "manifest.json"}: not a {MANIFEST_SCHEMA} manifest')
    session = manifest['session']
    opening = read_watch_start(run, expected_session=session if session_id is None else session_id,
        expected_claim_id=manifest['lineage']['claim_id'], expected_manifest_sha256=hashlib.sha256(data).hexdigest())
    if opening['session'] != session or opening['source_commit'] != manifest['source_commit']:
        raise ValueError('Watch start source or session differs from the manifest')
    if not valid_context(manifest.get('context')):
        raise ValueError('Invalid campaign context')
    config = read_lineage_config(manifest, root=root)
    world, lineage, context = knowledge_export.target_labels(
        manifest['labels']['world'], manifest['labels']['lineage'], manifest['context'])
    return config['live_knowledge_updates'], world, lineage, context, session


class Delivery:
    """Leaves confirmed versions and the unbroken covered prefix in `<runner directory>/delivered/`.

    The file is the version exported as `delivered-knowledge/7` for the package's target
    (`tools.knowledge_export.published`), written whole to a temporary name, synced and renamed, so the
    driver only ever sees a complete file. Only a version the runner has confirmed in this admission is
    exported (its tag was seen, an examined session reports it and its stamp is that window), never a
    restore, and only one above the last version exported, restarts included. A failed export is reported
    on stderr once per version and error and tried again at the next poll; it never ends the runner.
    """

    def __init__(self, directory: Path, repository: Path, world: str | None, session: str | None = None,
                 *, lineage: str | None = None, context: dict | None = None):
        self.directory, self.repository, self.world = Path(directory)/DELIVERED_DIRECTORY, repository, world
        self.lineage, self.context = lineage, context
        self.session = session
        self.last_prefix = None
        self.export_ready_wall = None
        self.relay = Path(directory)/COVERAGE_DELIVERY_FILE
        present = os.listdir(self.directory) if self.directory.is_dir() else []
        self.last = max((int(m[1]) for name in present if (m := VERSION_FILE.fullmatch(name))), default=-1)
        self.reported: dict[str, str] = {}

    def _write(self, name: str, value: dict) -> None:
        data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
        self.directory.mkdir(mode=0o700, exist_ok=True)
        temporary = self.directory/f'.{name}.tmp'
        with temporary.open('wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.directory/name)

    def _report(self, name: str, exc: Exception) -> None:
        report = f'{type(exc).__name__}: {str(exc)[:300]}'
        if report != self.reported.get(name):
            self.reported[name] = report
            print(f'curator_runner: delivery of {name} failed: {report}', file=sys.stderr, flush=True)

    def __call__(self, runner: Runner) -> None:
        version = 'a confirmed version'
        try:
            with runner.lock:
                number = max(runner.confirmed_numbers[-1] if runner.confirmed_numbers else -1,
                             runner.last_hygiene_version if runner.last_hygiene_version is not None else -1)
            if number > self.last:
                version = f'v{number}'
                self._write(f'{version}.json', knowledge_export.published(
                    self.repository, version, world=self.world, lineage=self.lineage, context=self.context))
                self.last = number
        except Exception as exc:  # noqa: BLE001 - delivery is beside curation: reported, retried, never fatal
            self._report(version, exc)

        try:
            prefix = self._prefix(runner)
            if prefix is not None and prefix != self.last_prefix:
                if prefix['restored'] or (self.directory/f"{prefix['version']}.json").is_file():
                    path = self.directory/COVERED_PREFIX_FILE
                    try:
                        previous = read_small_record(path)
                    except (OSError, ValueError, RecursionError):
                        previous = None
                    if previous == prefix:
                        self.export_ready_wall = path.stat().st_mtime
                    else:
                        self._write(COVERED_PREFIX_FILE, prefix)
                        self.export_ready_wall = runner.clock.time()
                    self.last_prefix = prefix
        except Exception as exc:  # noqa: BLE001 - delivery is beside curation: reported, retried, never fatal
            self._report(COVERED_PREFIX_FILE, exc)

    def snapshot(self, runner: Runner) -> dict | None:
        with runner.lock:
            prefix = runner.covered_prefix()
            restored = prefix['restore']
            end = prefix['end']
            number = runner.confirmed_numbers[-1] if end is not None and runner.confirmed_numbers else None
            version = f'v{number}' if number is not None else None
            confirmation = runner.confirmation
            confirmed_wall = confirmation[1] if confirmation and confirmation[0] == version else None
        try:
            relay = read_small_record(self.relay)
        except (OSError, ValueError, RecursionError):
            relay = {}
        if relay.get('session') != self.session:
            relay = {}
        if version is None and restored is None:
            return None
        restore_wall = (wall if restored and wall_seconds(wall := restored.get('wall')) else None)
        identity = dict(actor_id=end['actor_id'] if end else None, version=version,
                        operation_id=end['operation'] if end else None)
        snapshot = dict(identity, confirmed_wall=confirmed_wall,
                        export_ready_wall=None, driver_list_ready_wall=None, host_staged_wall=None,
                        host_adopted_wall=None, host_adopted_request_id=None, ops_uncovered_at_request_start=None,
                        restore_wall=restore_wall, restore_list_ready_wall=None,
                        host_restored_wall=None, host_refused_wall=None, host_refusal_reason=None)
        key = coverage_delivery_key(identity)
        if key is not None and self.last_prefix is not None and key == coverage_delivery_key(self.last_prefix):
            snapshot['export_ready_wall'] = self.export_ready_wall
        if key is not None and key == coverage_delivery_key(relay):
            for field in ('driver_list_ready_wall', 'host_staged_wall', 'host_adopted_wall', 'host_refused_wall'):
                wall = relay.get(field)
                if wall_seconds(wall):
                    snapshot[field] = wall
            request, count = relay.get('host_adopted_request_id'), relay.get('ops_uncovered_at_request_start')
            if (snapshot['host_adopted_wall'] is not None and isinstance(request, str)
                    and re.fullmatch(r'request-[1-9][0-9]{0,8}', request) and type(count) is int and 0 <= count < 10**9):
                snapshot.update(host_adopted_request_id=request, ops_uncovered_at_request_start=count)
            if relay.get('host_refusal_reason') in COVERAGE_REFUSAL_REASONS:
                snapshot['host_refusal_reason'] = relay['host_refusal_reason']
        if restored:
            for field in ('restore_list_ready_wall', 'host_restored_wall'):
                wall = relay.get(field)
                if wall_seconds(wall) and (restore_wall is None or wall >= restore_wall):
                    snapshot[field] = wall
        return snapshot

    def _prefix(self, runner: Runner) -> dict | None:
        if self.session is None or not SESSION_ID_RE.fullmatch(self.session):
            return None
        with runner.lock:
            prefix = runner.covered_prefix()
            if prefix['restore'] is not None:
                return dict(schema=COVERED_PREFIX_SCHEMA, session=self.session, actor_id=None,
                            operation_id=None, version=None, restored=True)
            end = prefix['end']
            if end is None or not SESSION_ID_RE.fullmatch(end['operation']) or not runner.confirmed_numbers:
                return None
            number = runner.confirmed_numbers[-1]
        actor_id_ordinal(end['actor_id'])
        if number > self.last:
            return None
        return dict(schema=COVERED_PREFIX_SCHEMA, session=self.session, actor_id=end['actor_id'],
                    operation_id=end['operation'], version=f'v{number}', restored=False)


def read_small_record(path: Path) -> dict:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('Expected a regular file')
        raw = stream.read(2049)
    value = json.loads(raw) if len(raw) <= 2048 else None
    if not isinstance(value, dict):
        raise ValueError('Expected a bounded object')
    return value


class DeliveringRunner(Runner):
    """The runner, with one look for a newly confirmed version to deliver after each poll that returned."""

    def __init__(self, *args, deliver: Delivery | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.deliver = deliver

    def status(self) -> dict:
        return dict(super().status(), session=self.drain_session)

    def coverage_delivery(self) -> dict | None:
        return self.deliver.snapshot(self) if self.deliver is not None else None

    def poll(self) -> bool:
        more = super().poll()
        if self.deliver is not None:
            self.deliver(self)
        return more


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--directory', required=True, type=Path)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--session', required=True)
    parser.add_argument('--runtime-root', type=Path, default=ROOT / '.runtime')
    args = parser.parse_args(argv)
    interrupted = []

    def interrupt(signum, _frame):
        if not interrupted:
            interrupted.append(signal.Signals(signum).name)
            raise KeyboardInterrupt

    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, interrupt)
    try:
        try:
            run = args.run.resolve(strict=True)
            config = read_config(args.config, args.runtime_root)
            directory = args.directory.resolve()
            if directory != run / RUNNER_DIRECTORY:
                raise ConfigError('Select the runner directory belonging to the supervised run')
            enabled, world, lineage, context, session = delivery_target(run, session_id=args.session,
                                                                         root=args.runtime_root.resolve().parent)
            repo = Repository(config['knowledge_root'], config['binding_id'])
            from harness.curator.knowledge import read_recovery_in_progress
            with hold_repository_lock(repo, shared=False, error_cls=KnowledgeError):
                in_progress = read_recovery_in_progress(repo.state)
                if in_progress is not None:
                    raise KnowledgeError(
                        f'aborted-session recovery rollback for session {in_progress["session_id"]} '
                        'is still in progress'
                    )
                journal(repo)
                hint_resolutions.validate_editorial_generation(repo.state)
                repo.ensure()
                published_history(repo)
            directory.mkdir(mode=0o700, exist_ok=True)
            reader = LiveReader(run, directory, config['settings'])
            sessions = Sessions(directory, config, repo, os.environ['ENACTIVE_CURATOR_BROKER_URL'],
                default_broker_url=os.environ.get('ENACTIVE_CURATOR_DEFAULT_BROKER_URL') or None, reader=reader)
            deliver = Delivery(directory, repo.path, world, session=session, lineage=lineage, context=context) if enabled else None

            def hygiene_check():
                version = repo.published()
                key = repo.tag_commit(version)
                return curator_hygiene.hygiene_trigger(repo.records(version), provenance=repo.provenance(version), key=key)

            runner = DeliveringRunner(directory, run.name, snapshot=reader, stage=reader.stage, session_call=sessions,
                hygiene_call=sessions.hygiene, hygiene_check=hygiene_check, hygiene_settings=config['hygiene'],
                flex_escalation=config['flex_escalation'], look=TagLook(repo), settings=config['settings'],
                run=run, deliver=deliver, drain_session=session)
        except (ConfigError, RunnerError, KnowledgeError, host_runtime.CuratorHostError, OSError, ValueError, KeyError, TypeError) as error:
            print(f'curator_runner: {error}', file=sys.stderr)
            return FAILED
        reason = runner.run()
    except KeyboardInterrupt:
        print(f'curator_runner: interrupted ({", ".join(interrupted) or "KeyboardInterrupt"})', file=sys.stderr)
        return INTERRUPTED
    print(f'curator_runner: {runner.state}: {reason}', flush=True)
    return 0 if runner.state == 'ended' else STOPPED


if __name__ == '__main__':
    raise SystemExit(main())
