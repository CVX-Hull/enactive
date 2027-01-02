"""Launch a campaign and arbitrate its terminal outcome and Emergency Pause."""
from __future__ import annotations

import argparse
from collections.abc import Callable
from decimal import Decimal
from enum import Enum, auto
from http.client import HTTPConnection, HTTPException
import hashlib
import json
import os
from pathlib import Path
import secrets
import signal
import shutil
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit

from harness.contracts import (
    COMPUTER_PAUSE, COMPUTER_READY, COMPUTER_STATUS, CURATOR_RUNNER_POLL, CURATOR_RUNNER_STATUS, PLAYER_DRIVER,
    SPECTATOR_VIEW,
)
from harness.computer.launch import close_group, group_alive
from harness.computer.protocol import read_json
from harness.curator.knowledge import Repository
from harness.curator.runner import COVERAGE_DELIVERY_FILE
from harness.finish_up import CAUSE_BROKER_CRASH, CAUSE_ENVELOPE_EXPIRY, CAUSE_OPERATOR, request_finish_up, sync_directory
from harness.jsonio import canonical, file_sha256
from harness.money import format_usd, parse_usd
from harness.trace.stores import DRAIN_REQUEST, read_drain_request
from harness.watch_terminal import (
    ADVANCE_ELIGIBLE_OUTCOMES, PAUSE_REQUESTED_FILE, RECEIPT_FILE, RECEIPT_SCHEMA, WATCH_START_FILE,
    WATCH_TERMINAL_FILE, WATCH_TERMINAL_SCHEMA, list_actor_dirs, validate_watch_terminal,
    verify_watch_terminal_on_disk,
)
from tools.campaign_package import ROOT, RUNNER_DIRECTORY, SAVE_MANIFEST, preflight, read_lineage_config
from tools.campaign_resume import (
    CLEAN_CUSTODY, atomic_sidecar, checkpoint_board, checkpoint_userdir, read_closeout_driver, target_userdir,
)
from tools.campaign_watch import UNSPECIFIED, gateway as watch_gateway
from tools.credentials import credential
from tools.lineage_head import SUPERVISOR_LAUNCH_SCHEMA, Lineage, hold_supervisor_live
from tools.spend_authorization import LIVE_STATES, CommitmentIncrease, Ledger, _usd_context
from tools.curator_host.providers import player_provider_spec
from tools.spend_broker import (
    ProviderRoute,
    SpendBroker,
    concurrent_hold_floor_usd,
    effective_prompt_ceiling,
    parse_commitment_stop_usd,
    validate_finish_reserve_usd,
)

PAUSE_REPLY_SECONDS = 1.5
REAP_GRACE_SECONDS = 15.0
BACKGROUND_QUIESCE_SECONDS = 20.0
GAME_LOCK_WAIT_SECONDS = 5.0
READINESS_TIMEOUT_SECONDS = 30.0
READINESS_POLL_SECONDS = 0.05
ADMISSION_RELEASE_FILE = 'admission-release.json'
# The fixed key a loopback stand-in receives; a real provider key is never read for it.
STAND_IN_KEY = 'local-stand-in'
PROBE_LIMIT = 4 * 1024 * 1024


class PreAdmissionFailure(Exception):
    """A pre-admission readiness probe failed; nothing was released to Actor 1."""


def loopback_origin(value: str | None) -> str | None:
    """Accept only None or an exact canonical `http://127.0.0.1:<port>` origin."""
    if value is None:
        return None
    parts = urlsplit(value) if type(value) is str else None
    try:
        port = parts.port if parts is not None else None
    except ValueError:
        port = None
    if parts is None or not port or value != f'http://127.0.0.1:{port}':
        raise ValueError('Upstream override must be an exact http://127.0.0.1:<port> origin')
    return value


def free_loopback_port() -> int:
    """A currently unused loopback port for the viewer (the viewer's bind decides the race)."""
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


class State(Enum):
    OPEN = auto()
    COMMITTING_CLEAN = auto()
    CLEAN_COMMITTED = auto()
    CLEAN_FAILED = auto()
    PAUSE_WON = auto()


class PauseArbiter:
    """Arbitrate before I/O and use the terminal rename as the clean commit point."""

    def __init__(self, directory: Path, session: str, teardown: Callable[[], None]):
        self.directory, self.session, self.teardown = directory, session, teardown
        self._arbiter_lock = threading.Lock()
        self.state = State.OPEN
        self.pause_seen_during_commit = False
        self.reason = None
        self._teardown_started = False
        self._resolved = threading.Event()
        self._durable_pause = threading.Event()
        self.paused = threading.Event()

    def _record_pause(self) -> None:
        try:
            atomic_sidecar(self.directory / PAUSE_REQUESTED_FILE,
                           dict(session=self.session, reason=self.reason, requested_at=time.time()),
                           durable=True)
        except OSError:
            return
        self._durable_pause.set()

    def request(self, reason: str) -> tuple[int, dict]:
        teardown = record = False
        with self._arbiter_lock:
            if self.state == State.COMMITTING_CLEAN:
                self.pause_seen_during_commit = True
            elif self.state in (State.OPEN, State.CLEAN_FAILED):
                self.state = State.PAUSE_WON
                record = True
            if self.state in (State.COMMITTING_CLEAN, State.PAUSE_WON) and not self._teardown_started:
                self._teardown_started = teardown = True
                self.reason = reason
            committing = self.state == State.COMMITTING_CLEAN
        if teardown:
            self.teardown()
        if record:
            self.paused.set()
            threading.Thread(target=self._record_pause, name='pause-marker', daemon=True).start()
        if committing:
            self._resolved.wait(PAUSE_REPLY_SECONDS)
        with self._arbiter_lock:
            state = self.state
        if state == State.CLEAN_COMMITTED:
            return 409, dict(error='already-terminated')
        if state == State.PAUSE_WON and self._durable_pause.wait(PAUSE_REPLY_SECONDS):
            return 200, dict(schema=COMPUTER_PAUSE, session=self.session, stop=dict(stop_requested=True))
        return 503, dict(error='Pause disposition is not yet durable')

    def won(self) -> bool:
        with self._arbiter_lock:
            return self.state == State.PAUSE_WON

    def admit(self, commit_admission: Callable[[], None], *, cancelled: Callable[[], bool] | None = None,
              check_ready: Callable[[], None] | None = None) -> bool:
        """Atomically arbitrate pre-admission release against Emergency Pause and cancellation."""
        cancel_won = teardown = False
        with self._arbiter_lock:
            if self.state == State.OPEN and check_ready is not None:
                check_ready()
            if self.state == State.OPEN and cancelled is not None and cancelled():
                self.state = State.PAUSE_WON
                self.reason = UNSPECIFIED
                cancel_won = True
                if not self._teardown_started:
                    self._teardown_started = teardown = True
            elif self.state != State.OPEN:
                return False
            else:
                commit_admission()
                return True
        if teardown:
            self.teardown()
        if cancel_won:
            self.paused.set()
            threading.Thread(target=self._record_pause, name='pause-marker', daemon=True).start()
        return False

    def publish_clean(self, value: dict, *, cancelled: Callable[[], bool] | None = None) -> bool:
        terminal = self.directory / WATCH_TERMINAL_FILE
        staged = terminal.with_suffix('.json.tmp')
        try:
            with staged.open('xb') as stream:
                stream.write((canonical(value) + '\n').encode())
                stream.flush()
                os.fsync(stream.fileno())
            cancel_won = False
            with self._arbiter_lock:
                if self.state == State.OPEN and cancelled is not None and cancelled():
                    self.state = State.PAUSE_WON
                    self.reason = UNSPECIFIED
                    cancel_won = True
                    aborted = True
                else:
                    aborted = self.state != State.OPEN
                    if not aborted:
                        self.state = State.COMMITTING_CLEAN
            if cancel_won:
                self.paused.set()
                threading.Thread(target=self._record_pause, name='pause-marker', daemon=True).start()
            if aborted:
                return False
            try:
                os.replace(staged, terminal)
            except OSError:
                with self._arbiter_lock:
                    record = self.pause_seen_during_commit
                    self.state = State.PAUSE_WON if record else State.CLEAN_FAILED
                if record:
                    self.paused.set()
                    threading.Thread(target=self._record_pause, name='pause-marker', daemon=True).start()
                self._resolved.set()
                if record:
                    return False
                raise
            with self._arbiter_lock:
                self.state = State.CLEAN_COMMITTED
            self._resolved.set()
            sync_directory(self.directory)
            return True
        finally:
            staged.unlink(missing_ok=True)

    def publish_paused(self, value: dict) -> None:
        if not self.won():
            raise ValueError('Pause has not won terminal arbitration')
        atomic_sidecar(self.directory / WATCH_TERMINAL_FILE, value, durable=True)
        self._durable_pause.set()


def _fence(port: int, token: str) -> None:
    connection = HTTPConnection('127.0.0.1', port, timeout=.75)
    try:
        connection.request('POST', '/internal/fence', b'{}',
                           {'Content-Type': 'application/json', 'X-Enactive-Fence-Token': token})
        response = connection.getresponse()
        if response.status != 200:
            raise OSError('Custodian refused the private fence')
        response.read(4096)
    finally:
        connection.close()


def _terminate(child) -> None:
    if child is not None and child.poll() is None:
        try:
            child.terminate()
        except ProcessLookupError:
            pass


def _reap(child, *, grace=0) -> None:
    if child is None:
        return
    if grace and child.poll() is None:
        try:
            child.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            pass
    result = close_group(child)
    if not (result['process_absent'] and result['group_absent']):
        raise ValueError('Owned process group has not been reaped')


def _reap_orphaned_native(directory: Path, session: str, receipt: dict | None) -> None:
    """If the custodian died before closing its native child group, reap the recorded group directly."""
    if receipt is not None and receipt.get('custody', {}).get('native_absence_verified') is True:
        return
    marker = directory / 'native-process.json'
    if not marker.exists():
        return
    record = read_json(marker, 65536)
    if (type(record) is not dict or record.get('schema') != 'computer-process/1'
            or record.get('session') != session):
        return
    pid, pgid = record.get('pid'), record.get('pgid')
    if type(pid) is not int or type(pgid) is not int or pgid <= 1 or pgid != pid or not group_alive(pgid):
        return
    for sig, wait in ((signal.SIGTERM, 2.0), (signal.SIGKILL, 2.0)):
        try:
            os.killpg(pgid, sig)
        except ProcessLookupError:
            return
        except PermissionError:
            break
        end = time.monotonic() + wait
        while time.monotonic() < end:
            if not group_alive(pgid):
                return
            time.sleep(.02)
    if group_alive(pgid):
        raise ValueError('Orphaned native process group has not been reaped')


def _no_credential(name: str) -> str:
    raise ValueError(f'A loopback upstream override never reads the {name} credential')


def _stand_in_player_route(route: dict) -> ProviderRoute:
    """Build the pinned foreground player route with a sentinel key (zero credential reads)."""
    model = route['model']
    provider, _key_name, upstream, routing, price = player_provider_spec(route)
    return ProviderRoute('player', provider, upstream, STAND_IN_KEY,
                         {model['id']: price}, routing=routing, max_output_tokens=model['maxTokens'],
                         absolute_timeout=route['request_timeout_seconds'])


def _commitment_stop_floor(route: dict, config: dict | None) -> Decimal:
    """Compute the concurrent active-lane hold floor without reading any credential."""
    routes = {'player': _stand_in_player_route(route)}
    if config is not None:
        from tools.curator_host.live_runner import broker_routes
        routes.update(broker_routes(config, lambda _name: STAND_IN_KEY))
    return concurrent_hold_floor_usd(routes)


def _active_envelope(profile: dict, *, root: Path) -> tuple[Ledger, dict]:
    """Load and verify the active authorized envelope bound to this campaign package."""
    ref = profile['authorization']
    ledger_path = Ledger.path_for(root / '.runtime', ref['id'])
    if not ledger_path.is_file():
        raise ValueError('Campaign does not bind an active authorized envelope')
    ledger = Ledger(ledger_path)
    envelope = ledger.status()
    if (envelope['policy_sha256'], envelope['lineage_key']) != (
            ref['policy_sha256'], profile['lineage']['key']) or envelope['revoked'] or envelope['expired']:
        raise ValueError('Campaign does not bind an active authorized envelope')
    return ledger, envelope


def _validate_finish_reserve(profile: dict, route: dict, *, root: Path) -> None:
    """Validate active envelope binding and finish-up reserve floor before acquiring a launch claim."""
    if not route or 'model' not in route:
        return
    _ledger, envelope = _active_envelope(profile, root=root)
    player = _stand_in_player_route(route)
    if effective_prompt_ceiling(player) is None:
        return
    validate_finish_reserve_usd(envelope['finish_reserve_usd'], player)


def _broker(profile, route, config, directory, *, root: Path = ROOT, upstream_override: str | None = None,
            commitment_stop_usd: str | None = None, notify_commitment_stop=None):
    ledger, envelope = _active_envelope(profile, root=root)
    model = route['model']
    provider, key_name, upstream, routing, price = player_provider_spec(route)
    secret = credential
    if loopback_origin(upstream_override) is not None:
        if config is not None and config['upstream'] != upstream_override:
            raise ValueError('Curator upstream differs from the loopback upstream override')
        secret = _no_credential
        upstream, key = upstream_override, STAND_IN_KEY
    else:
        key = credential(key_name)
    player = ProviderRoute('player', provider, upstream, key,
                           {model['id']: price}, routing=routing, max_output_tokens=model['maxTokens'],
                           absolute_timeout=route['request_timeout_seconds'])
    validate_finish_reserve_usd(envelope['finish_reserve_usd'], player)
    routes = {'player': player}
    if config is not None:
        from tools.curator_host.live_runner import broker_routes
        routes.update(broker_routes(config, secret))
    stop = None if commitment_stop_usd is None else (profile['session'], commitment_stop_usd)
    broker = SpendBroker(ledger, routes, hold_until_admitted=True, session_commitment_stop=stop,
                         notify_commitment_stop=notify_commitment_stop)
    broker.start()
    caps = {'player': broker.issue_token('player', profile['session'], session_dir=directory,
                                         route='player')['base_url']}
    if config is not None:
        caps['curator'] = broker.issue_token('curator', profile['session'], session_dir=directory,
                                             route='curator')['base_url']
    if 'curator-default' in routes:
        caps['curator_default'] = broker.issue_token('curator', profile['session'], session_dir=directory,
                                                      route='curator-default')['base_url']
    return broker, caps, envelope['expires_wall']


def _finish_trigger(broker, expires, directory, profile, clock) -> None:
    if not broker._thread.is_alive():
        request_finish_up(directory, profile['session'], CAUSE_BROKER_CRASH)
    elif clock.time() >= expires - profile['finish_up']['grace_seconds']:
        now = clock.time()
        request_finish_up(directory, profile['session'], CAUSE_ENVELOPE_EXPIRY, now, max(expires, now))


def _terminal(directory, profile, digest, receipt, outcome, reason, clock):
    binding = file_sha256(directory / RECEIPT_FILE) if receipt is not None else None
    return validate_watch_terminal(dict(schema=WATCH_TERMINAL_SCHEMA, session=profile['session'],
        claim_id=profile['lineage']['claim_id'], manifest_sha256=digest, outcome=outcome, ended_at=clock.time(),
        receipt_sha256=binding, receipt_ref=RECEIPT_FILE if binding else None,
        pause_requested=outcome == 'paused', reason=reason))


def _sum_usd(amounts) -> Decimal:
    total = Decimal(0)
    for amount in amounts:
        total = _usd_context(total, amount).add(total, amount)
    return total


def _short_usd(value: Decimal, limit: int = 48) -> str:
    text = format_usd(value)
    return text if len(text) <= limit else f'{text[:limit - 1]}…'


def _wait_session_holds_terminal(ledger, session: str, *, clock=time, timeout: float = 2.0) -> tuple[dict, bool]:
    """Wait briefly after broker shutdown for daemon handler threads to finish settling player holds.

    Returns `(ledger_status, timed_out)`. Each ledger read receives the remaining monotonic budget so a
    contended SQLite lock or long scan cannot stretch closeout past `timeout`."""
    import sqlite3
    deadline = clock.monotonic() + timeout
    remaining = deadline - clock.monotonic()
    if remaining <= 0:
        return dict(holds=[]), True
    try:
        status = ledger.status(include_holds=True, timeout=remaining)
    except sqlite3.OperationalError:
        return dict(holds=[]), True
    while any(hold['session'] == session and hold['lane'] == 'player'
              and hold['state'] in LIVE_STATES for hold in status['holds']):
        remaining = deadline - clock.monotonic()
        if remaining <= 0:
            return status, True
        clock.sleep(min(0.02, remaining))
        remaining = deadline - clock.monotonic()
        if remaining <= 0:
            return status, True
        try:
            status = ledger.status(include_holds=True, timeout=remaining)
        except sqlite3.OperationalError:
            return status, True
    return status, clock.monotonic() > deadline


def reconcile_session_spend(ledger_status: dict, session: str, receipt: dict, *, timed_out: bool = False) -> dict:
    """Compare the broker's settled provider charges for the player lane with the custodian receipt's reported USD.

    The broker (Python `Decimal`) and player host (JS IEEE-754 double `JSON.parse`) read the same HTTP 200
    provider responses through separate parsers. Unsettled live holds or a timed-out ledger read fail
    reconciliation. Settled HTTP 200 player holds without `accounting_error` form a lower bound
    (`broker_comparable_usd`), and adding settled non-200 HTTP error holds (which the host counts when JSON
    and omits when SSE) forms an upper bound (`broker_comparable_max_usd`). Receipt `reported_usd` must lie
    within `[broker_comparable_usd - tol, broker_comparable_max_usd + tol]` (collapsing to exact equality
    within IEEE-754 double precision `1e-12` whenever there are no non-200 error charges), and any positive
    HTTP 200 charge beside a zero receipt always fails."""
    comparable, error_holds, non_200_holds, live_holds = [], [], [], 0
    for hold in ledger_status['holds']:
        if hold['session'] != session or hold['lane'] != 'player':
            continue
        if hold['state'] in LIVE_STATES:
            live_holds += 1
            continue
        if hold['state'] != 'settled':
            continue
        raw_diag = hold.get('diagnostic_json')
        diagnostic = json.loads(raw_diag) if isinstance(raw_diag, str) and raw_diag else (
            raw_diag if isinstance(raw_diag, dict) else {})
        amount = parse_usd(hold['settled_usd'])
        if 'accounting_error' in diagnostic:
            error_holds.append(amount)
        elif diagnostic.get('status') not in (None, 200):
            non_200_holds.append(amount)
        else:
            comparable.append(amount)
    broker_comparable = _sum_usd(comparable)
    broker_accounting_error = _sum_usd(error_holds)
    broker_non_200 = _sum_usd(non_200_holds)
    broker_comparable_max = _sum_usd((broker_comparable, broker_non_200))
    broker_total = _sum_usd((broker_comparable_max, broker_accounting_error))
    spend = receipt.get('spend')
    reported = Decimal(0) if spend is None else parse_usd(spend['reported_usd'])
    if timed_out:
        diverged = True
        reason = 'Spend reconciliation failed: ledger closeout read exceeded the settlement deadline'
    elif live_holds:
        diverged = True
        reason = f'Spend reconciliation failed: {live_holds} player broker hold(s) did not settle before closeout'
    elif spend is None:
        diverged = broker_comparable > 0
        reason = (f'Spend reconciliation failed: broker settled {_short_usd(broker_comparable)} USD '
                  'of comparable player charges with no receipt spend block')[:240] if diverged else None
    else:
        tol = Decimal('1e-12')
        low_bound = max(tol, _usd_context(broker_comparable, tol).multiply(broker_comparable, tol))
        high_bound = max(tol, _usd_context(broker_comparable_max, tol).multiply(broker_comparable_max, tol))
        below = _usd_context(broker_comparable, reported).subtract(broker_comparable, reported) > low_bound
        above = _usd_context(reported, broker_comparable_max).subtract(reported, broker_comparable_max) > high_bound
        diverged = (broker_comparable > 0 and reported == 0) or below or above
        reason = (f'Spend reconciliation failed: broker settled {_short_usd(broker_comparable)} USD '
                  f'(max {_short_usd(broker_comparable_max)}) vs receipt {_short_usd(reported)} USD')[:240] if diverged else None
    return dict(broker_actual_usd=format_usd(broker_total),
                broker_comparable_usd=format_usd(broker_comparable),
                broker_comparable_max_usd=format_usd(broker_comparable_max),
                broker_accounting_error_usd=format_usd(broker_accounting_error),
                broker_non_200_usd=format_usd(broker_non_200),
                unsettled_player_holds=live_holds,
                timed_out=timed_out,
                receipt_reported_usd=format_usd(reported),
                diverged=diverged, reason=reason)


def _receipt(directory, profile, digest):
    path = directory / RECEIPT_FILE
    if not os.path.lexists(path):
        return None
    receipt = read_json(path, 262144)
    if (receipt.get('schema'), receipt.get('session'), receipt.get('manifest_sha256')) != (
            RECEIPT_SCHEMA, profile['session'], digest):
        raise ValueError('Custodian receipt does not match launch')
    return receipt


def _planned(receipt, child, directory):
    if not receipt or child is None or child.returncode != 0 or receipt['outcome'] not in ADVANCE_ELIGIBLE_OUTCOMES:
        return False
    custody, save, seal = (receipt.get(key) for key in ('custody', 'save_evidence_ref', 'store_seal'))
    if (not isinstance(custody, dict) or not all(custody.get(key) is True for key in CLEAN_CUSTODY)
            or receipt.get('pause') is not False or not isinstance(seal, dict) or seal.get('sealed') is not True
            or not save or save.get('ref') != SAVE_MANIFEST):
        return False
    save_path = directory / save['ref']
    if save_path.is_symlink() or not save_path.is_file() or file_sha256(save_path) != save['sha256']:
        return False
    try:
        read_closeout_driver(directory, receipt, verify_save=True)
    except (OSError, ValueError):
        return False
    return True


def run_supervised(directory: Path, *, commitment_stop_usd: str | None = None, **options) -> dict:
    """Supervise one campaign while holding the run's lifetime lock, so recovery cannot race it."""
    if commitment_stop_usd is not None:
        parse_commitment_stop_usd(commitment_stop_usd)
    directory = directory.resolve(strict=True)
    with hold_supervisor_live(directory) as bind_launch:
        return _supervise(directory, bind_launch=bind_launch, commitment_stop_usd=commitment_stop_usd, **options)


def _probe_json(port: int, path: str, timeout: float) -> dict | None:
    """One bounded loopback GET; any failure is "not ready yet"."""
    connection = HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        connection.request('GET', path)
        response = connection.getresponse()
        data = response.read(PROBE_LIMIT + 1)
        if response.status != 200 or len(data) > PROBE_LIMIT:
            return None
        value = json.loads(data)
        return value if type(value) is dict else None
    except (OSError, HTTPException, ValueError):
        return None
    finally:
        connection.close()


def _ready_marker(directory: Path, session: str, port: int) -> bool:
    """The custodian has published a valid bounded `computer-ready/3` marker for this session and port."""
    try:
        ready = read_json(directory / 'ready.json', 65536)
    except (OSError, ValueError):
        return False
    return (type(ready) is dict and ready.get('schema') == COMPUTER_READY
            and ready.get('session') == session
            and ready.get('viewer_url') == f'http://127.0.0.1:{port}/')


def _runner_polled(directory: Path, session: str, *, min_began_wall: float = 0.0) -> bool:
    """The curator runner is live for this session and has recorded one fresh successful store read."""
    try:
        status = read_json(directory / 'status.json', 1048576)
        polls = directory / 'polls.jsonl'
        if polls.is_symlink() or not polls.is_file() or polls.stat().st_size > PROBE_LIMIT:
            return False
        rows = polls.read_bytes().splitlines()
    except (OSError, ValueError):
        return False
    if (type(status) is not dict or status.get('schema') != CURATOR_RUNNER_STATUS
            or status.get('session') != session or status.get('state') in ('stopped', 'ended')):
        return False
    for line in rows:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        began = row.get('began_wall') if type(row) is dict else None
        if (type(row) is dict and row.get('schema') == CURATOR_RUNNER_POLL and row.get('outcome') == 'read'
                and type(row.get('poll_id')) is int and row['poll_id'] > 0
                and type(began) in (int, float) and began >= min_began_wall):
            return True
    return False


def _supervise(directory: Path, *, runs: Path | None = None, popen=subprocess.Popen,
                   clock=time, viewer_port: Callable[[], int] = free_loopback_port, curator_results=(),
                   curator_sessions=(), curator_drafts=(), curator_runner: Path | None = None,
                   root: Path | None = None, upstream_override: str | None = None,
                   readiness_timeout_seconds: float = READINESS_TIMEOUT_SECONDS,
                   readiness_poll_seconds: float = READINESS_POLL_SECONDS,
                   background_quiesce_seconds: float = BACKGROUND_QUIESCE_SECONDS,
                   commitment_stop_usd: str | None = None,
                   bind_launch=None) -> dict:
    if commitment_stop_usd is not None:
        parse_commitment_stop_usd(commitment_stop_usd)
    directory = directory.resolve(strict=True)
    effective_root = ROOT if root is None else root.resolve(strict=True)
    runtime = effective_root / '.runtime'
    loopback_origin(upstream_override)
    profile, route, target = preflight(directory, root=root)
    lineage = Lineage(runtime, profile['lineage']['key'])
    settings = read_lineage_config(profile, root=root)
    config = None
    if settings['curator'] is not None:
        from tools.curator_host.live_runner import read_config
        config_path = directory / 'curator-runner-config.json'
        if curator_runner is not None and file_sha256(curator_runner) != file_sha256(config_path):
            raise ValueError('Selected curator runner differs from the frozen configuration')
        config = read_config(config_path, runtime)
        state = Repository(config['knowledge_root'], config['binding_id']).state
        if not any(value.startswith('live=') for value in curator_drafts):
            curator_drafts = (*curator_drafts, f'live={state}')
        if not any(value.startswith('live=') for value in curator_results):
            curator_results = (*curator_results, f'live={state / "gate.jsonl"}')
    elif curator_runner is not None:
        raise ValueError('Lineage has no frozen curator configuration')
    if commitment_stop_usd is not None:
        parse_commitment_stop_usd(commitment_stop_usd, min_exclusive_usd=_commitment_stop_floor(route, config))
    _validate_finish_reserve(profile, route, root=effective_root)
    digest = file_sha256(directory / 'manifest.json')
    port = viewer_port()
    with lineage.game_locked():
        lineage.launch_start_two_phase(directory, session=profile['session'], manifest_sha256=digest,
            claim_id=profile['lineage']['claim_id'], source_commit=profile['source_commit'], viewer_port=port)
    broker = child = viewer = runner = wake = gateway = gateway_thread = None
    token = secrets.token_hex(32)
    interrupted = False
    ownership_write = None
    stopped_broker = None
    broker_shutdown_lock = threading.Lock()
    teardown_started = threading.Event()

    def shutdown_broker():
        nonlocal stopped_broker
        with broker_shutdown_lock:
            if broker is not None and stopped_broker is None:
                stopped_broker = threading.Thread(target=broker.shutdown, name='campaign-broker-close', daemon=True)
                stopped_broker.start()
            return stopped_broker

    def teardown():
        if broker is not None:
            broker.revoke_all()
            shutdown_broker()

        def fence():
            try:
                _fence(profile['port'], token)
            except (HTTPException, OSError):
                _terminate(child)

        threading.Thread(target=fence, name='pause-fence', daemon=True).start()
        teardown_started.set()
        try:
            _terminate(runner)
        except OSError:
            pass  # exact cleanup is checked by the owning supervisor

    arbiter = PauseArbiter(directory, profile['session'], teardown)
    commitment_stop_closed = threading.Event()

    def notify_commitment_stop(event: CommitmentIncrease) -> None:
        if (broker._revoked or arbiter.won() or teardown_started.is_set() or commitment_stop_closed.is_set()
                or interrupted or (directory / PAUSE_REQUESTED_FILE).exists()):
            return
        request_finish_up(directory, profile['session'], CAUSE_OPERATOR, event.observed_at, reason='Planned study stop')

    def interrupt(_signum, _frame):
        nonlocal interrupted
        interrupted = True

    previous = {sig: signal.signal(sig, interrupt) for sig in (signal.SIGINT, signal.SIGTERM)}
    env = dict(PATH=os.environ.get('PATH', '/usr/bin:/bin'), LANG='en_US.UTF-8')

    def launch(name, argv, extra=None, *, pass_fds=()):
        with (directory / f'{name}-stdout.txt').open('xb') as output, (directory / f'{name}-stderr.txt').open('xb') as errors:
            return popen(argv, cwd=ROOT, env=env | (extra or {}), stdout=output, stderr=errors,
                         start_new_session=True, pass_fds=pass_fds)

    receipt = None
    reason = None
    admission_file = directory / 'private' / ADMISSION_RELEASE_FILE
    admission_token = secrets.token_hex(32)
    deadline = None

    def check_owned(description, owned):
        for name, handle in owned:
            if handle is None or handle.poll() is not None:
                raise PreAdmissionFailure(f'{name} exited before readiness ({description})')
        if clock.monotonic() >= deadline:
            raise PreAdmissionFailure(f'Pre-admission readiness timed out ({description})')

    def ready(description, probe, owned):
        """Wait for one readiness probe under the shared pre-admission deadline; False if Pause won."""
        while True:
            if interrupted:
                arbiter.request(UNSPECIFIED)
            if arbiter.paused.is_set() or teardown_started.is_set():
                return False
            check_owned(description, owned)
            remaining = max(0.05, min(readiness_poll_seconds + 1, deadline - clock.monotonic()))
            if probe(remaining):
                if interrupted:
                    arbiter.request(UNSPECIFIED)
                if arbiter.paused.is_set() or teardown_started.is_set():
                    return False
                check_owned(description, owned)
                return True
            if clock.monotonic() >= deadline:
                raise PreAdmissionFailure(f'Pre-admission readiness timed out ({description})')
            teardown_started.wait(min(readiness_poll_seconds, max(0.0, deadline - clock.monotonic())))

    def viewer_ready(timeout):
        value = _probe_json(gateway.server_port, '/api/view/runs', timeout)
        return value is not None and value.get('schema') == SPECTATOR_VIEW

    def custodian_ready(timeout):
        if not _ready_marker(directory, profile['session'], profile['port']):
            return False
        value = _probe_json(gateway.server_port, '/api/status', timeout)
        if value is None or (value.get('schema'), value.get('session')) != (COMPUTER_STATUS, profile['session']):
            return False
        stop = value.get('stop')
        target = value.get('target')
        return ('native_returncode' in value and value['native_returncode'] is None
                and type(stop) is dict and stop.get('stop_requested') is False
                and type(target) is dict and type(target.get('window_id')) is int and target['window_id'] > 0)

    staged_admission = admission_file.with_suffix('.json.tmp')
    try:
        broker, caps, expires = _broker(profile, route, config, directory, root=effective_root,
                                        upstream_override=upstream_override, commitment_stop_usd=commitment_stop_usd,
                                        notify_commitment_stop=(notify_commitment_stop
                                                                if commitment_stop_usd is not None else None))
        gateway = watch_gateway(directory, profile['session'], profile['source_commit'], profile['port'],
                                arbiter.request, viewer_port=port)
        gateway_thread = threading.Thread(target=gateway.serve_forever, name='campaign-watch', daemon=True)
        gateway_thread.start()
        url = f'http://127.0.0.1:{gateway.server_port}'
        print(f'Campaign spectator: {url}/', flush=True)
        if config is not None:
            (directory / RUNNER_DIRECTORY).mkdir(mode=0o700, exist_ok=False)
        # Pre-admission readiness (ADR 008 governs only after release): one bounded deadline before Actor 1.
        deadline = clock.monotonic() + readiness_timeout_seconds
        viewer = launch('viewer', [sys.executable, '-m', 'harness.viewer', '--run', str(directory),
            '--root', str(runtime / 'state/evaluations'), '--port', str(port), '--host', '127.0.0.1',
            *(['--runs', str(runs)] if runs is not None else []),
            *(['--binding', config['binding_id']] if config is not None else []),
            *[arg for value in curator_results for arg in ('--curator-results', value)],
            *[arg for value in curator_sessions for arg in ('--curator-sessions', value)],
            *[arg for value in curator_drafts for arg in ('--curator-drafts', value)],
            *(['--curator-runner-status', str(directory / RUNNER_DIRECTORY / 'status.json')] if config else [])])
        released = ready('viewer', viewer_ready, [('Viewer', viewer)])
        if released:
            if bind_launch is not None:
                bind_launch(dict(
                    schema=SUPERVISOR_LAUNCH_SCHEMA, session=profile['session'],
                    claim_id=profile['lineage']['claim_id'], manifest_sha256=digest,
                    admission_token_sha256=hashlib.sha256(admission_token.encode()).hexdigest()))
            # The writer stays with this supervisor alone. EOF cancels custody
            # even if this process dies in Popen before admission or native readiness.
            ownership_read, ownership_write = os.pipe()
            try:
                child = launch('custodian', [sys.executable, '-m', 'tools.campaign_run', '--run', str(directory)],
                    dict(ENACTIVE_CAMPAIGN_CAPABILITIES=json.dumps({'player': caps['player']}),
                         ENACTIVE_PAUSE_URL=url + '/api/pause', ENACTIVE_FENCE_TOKEN=token,
                         ENACTIVE_ADMISSION_RELEASE_TOKEN=admission_token,
                         ENACTIVE_SUPERVISOR_FD=str(ownership_read)), pass_fds=(ownership_read,))
            finally:
                os.close(ownership_read)
            released = ready('custodian status', custodian_ready, [('Custodian', child), ('Viewer', viewer)])
        if released and config is not None:
            runner_started = clock.time()
            runner = launch('curator-runner', [sys.executable, '-m', 'tools.curator_host.live_runner',
                '--run', str(directory), '--directory', str(directory / RUNNER_DIRECTORY),
                '--config', str(config_path), '--session', profile['session'], '--runtime-root', str(runtime)],
                dict(ENACTIVE_CURATOR_BROKER_URL=caps['curator'],
                     ENACTIVE_CURATOR_DEFAULT_BROKER_URL=caps.get('curator_default', '')))
            released = ready('curator store poll',
                             lambda _timeout: _runner_polled(directory / RUNNER_DIRECTORY, profile['session'],
                                                             min_began_wall=runner_started),
                             [('Curator runner', runner), ('Custodian', child), ('Viewer', viewer)])
            if released:
                released = ready('custodian status recheck', custodian_ready,
                                 [('Curator runner', runner), ('Custodian', child), ('Viewer', viewer)])
        admitted = False
        if released:
            admission_file.parent.mkdir(parents=True, exist_ok=True)
            payload = (canonical(dict(session=profile['session'], token=admission_token)) + '\n').encode()
            fd = os.open(staged_admission, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            owned_all = [('Custodian', child), ('Viewer', viewer)] + ([('Curator runner', runner)] if config is not None else [])
            released = ready('post-stage custodian status', custodian_ready, owned_all)

            def commit_admission():
                # Open the broker immediately before exposing release so Actor 1 never races into
                # 403 admission-pending, and revoke it if the record or the release fails. The
                # custodian is admitted only by the token on its bound ownership pipe; the file is
                # this supervisor's durable record of the commit.
                if hasattr(broker, 'open_admission'):
                    broker.open_admission()
                try:
                    os.replace(staged_admission, admission_file)
                    release = (admission_token + '\n').encode()
                    if os.write(ownership_write, release) != len(release):
                        raise OSError('Admission release was not written whole to the ownership pipe')
                except BaseException:
                    broker.revoke_all()
                    raise

            try:
                if released:
                    admitted = arbiter.admit(commit_admission, cancelled=lambda: interrupted,
                                             check_ready=lambda: check_owned('admission release', owned_all))
                if admitted:
                    sync_directory(admission_file.parent)
            finally:
                try:
                    staged_admission.unlink(missing_ok=True)
                except OSError:
                    pass
        if admitted:
            if Path('/usr/bin/caffeinate').is_file():
                wake = launch('wake', ['/usr/bin/caffeinate', '-di', '-w', str(child.pid)])
        else:
            _terminate(child)
        finish_triggered = False
        while child is not None and child.poll() is None and not teardown_started.wait(.1):
            if interrupted:
                arbiter.request(UNSPECIFIED)
                break
            if not finish_triggered and (not broker._thread.is_alive() or
                    clock.time() >= expires - profile['finish_up']['grace_seconds']):
                _finish_trigger(broker, expires, directory, profile, clock)
                finish_triggered = True
            if commitment_stop_usd is not None and not arbiter.won():
                broker.retry_commitment_stop()
        commitment_stop_closed.set()
        _reap(child, grace=REAP_GRACE_SECONDS if teardown_started.is_set() else 0)
        try:
            receipt = _receipt(directory, profile, digest)
        except (OSError, ValueError) as exc:
            receipt = None
            reason = reason or f'Receipt read failed: {str(exc)[:240]}'
        if runner is not None and not teardown_started.is_set() and _planned(receipt, child, directory):
            request = read_drain_request(directory / RUNNER_DIRECTORY / DRAIN_REQUEST, profile['session'])
            if request is not None:
                bound = settings['curator']['drain_seconds']
                remaining = bound if request['drain_deadline_wall'] is None else request['drain_deadline_wall'] - clock.time()
                deadline = clock.monotonic() + min(bound, remaining)
                while (runner.poll() is None and clock.monotonic() < deadline
                       and not teardown_started.wait(.1)):
                    if interrupted:
                        arbiter.request(UNSPECIFIED)
                        break
    except Exception as exc:
        commitment_stop_closed.set()
        reason = f'{type(exc).__name__}: {str(exc)[:240]}'
        _terminate(child)
    paused_recorded = False
    try:
        try:
            _reap(child, grace=REAP_GRACE_SECONDS)
        except (OSError, ValueError) as exc:
            reason = reason or f'Custodian cleanup failed: {str(exc)[:240]}'
        try:
            receipt = _receipt(directory, profile, digest)
        except (OSError, ValueError) as exc:
            receipt = None
            reason = reason or f'Receipt read failed: {str(exc)[:240]}'
        try:
            _reap_orphaned_native(directory, profile['session'], receipt)
        except (OSError, ValueError) as exc:
            reason = reason or f'Native cleanup failed: {str(exc)[:240]}'
        if broker is not None and not teardown_started.is_set() and not arbiter.won() and not interrupted:
            import sqlite3
            try:
                quiesce_deadline = clock.monotonic() + background_quiesce_seconds
                closed = broker.close_background_admission(
                    deadline=quiesce_deadline,
                    cancelled=lambda: teardown_started.is_set() or arbiter.won() or interrupted,
                )
                while (closed and not teardown_started.is_set() and not arbiter.won()
                       and not interrupted and clock.monotonic() < quiesce_deadline):
                    remaining = quiesce_deadline - clock.monotonic()
                    if remaining <= 0:
                        break
                    try:
                        live = broker.ledger.session_live_holds(
                            profile['session'], lanes=('curator',), timeout=min(1.0, remaining))
                    except sqlite3.OperationalError as exc:
                        if any(token in str(exc).lower() for token in ('locked', 'busy', 'interrupted')):
                            teardown_started.wait(min(0.05, max(0.0, quiesce_deadline - clock.monotonic())))
                            continue
                        raise
                    if not live:
                        break
                    teardown_started.wait(min(0.05, max(0.0, quiesce_deadline - clock.monotonic())))
                if interrupted and not arbiter.won():
                    arbiter.request(UNSPECIFIED)
            except Exception as exc:
                print(f'campaign_supervision: background quiescence ended early: {type(exc).__name__}: {exc}',
                      file=sys.stderr, flush=True)
        try:
            _terminate(runner)
            _reap(runner, grace=2)
            if runner is not None:
                try:
                    shutil.rmtree(directory / RUNNER_DIRECTORY / 'snapshots')
                except FileNotFoundError:
                    pass
                try:
                    (directory / RUNNER_DIRECTORY / COVERAGE_DELIVERY_FILE).unlink(missing_ok=True)
                except OSError as exc:
                    print(f'campaign_supervision: curator relay cleanup failed: {type(exc).__name__}', file=sys.stderr, flush=True)
        except (OSError, ValueError) as exc:
            reason = reason or f'Curator cleanup failed: {str(exc)[:240]}'
        try:
            shutdown = shutdown_broker()
            if shutdown is not None:
                shutdown.join(5)
                if shutdown.is_alive() and not arbiter.won():
                    reason = reason or 'Spend broker shutdown did not complete'
        except (OSError, ValueError) as exc:
            reason = reason or f'Broker shutdown failed: {str(exc)[:240]}'
        try:
            receipt = _receipt(directory, profile, digest)
        except (OSError, ValueError) as exc:
            receipt = None
            reason = reason or f'Receipt read failed: {str(exc)[:240]}'
        if interrupted and not arbiter.won():
            arbiter.request(UNSPECIFIED)
        if not arbiter.won():
            planned = reason is None and _planned(receipt, child, directory)
            if planned and broker is not None:
                try:
                    ledger_status, timed_out = _wait_session_holds_terminal(broker.ledger, profile['session'], clock=clock)
                    spend = reconcile_session_spend(ledger_status, profile['session'], receipt, timed_out=timed_out)
                    if spend['diverged']:
                        planned, reason = False, spend['reason']
                except Exception as exc:
                    planned, reason = False, f'Spend reconciliation error ({type(exc).__name__}): {str(exc)[:180]}'
            outcome = receipt['outcome'] if planned else (
                'failed_post_actor' if list_actor_dirs(directory) else 'failed_pre_actor')
            terminal = _terminal(directory, profile, digest, receipt, outcome, reason, clock)
            if interrupted and not arbiter.won():
                arbiter.request(UNSPECIFIED)
            if not arbiter.won():
                try:
                    committed = arbiter.publish_clean(terminal, cancelled=lambda: interrupted)
                except OSError:
                    if arbiter.state == State.CLEAN_COMMITTED:
                        raise  # the reader must sync the directory before advancement
                    arbiter.paused.wait(PAUSE_REPLY_SECONDS)
                    if not arbiter.won():
                        raise
                    committed = False
                if committed and planned:
                    _, bound = verify_watch_terminal_on_disk(directory, expected_session=profile['session'],
                        expected_claim_id=profile['lineage']['claim_id'], expected_manifest_sha256=digest)
                    driver = read_closeout_driver(directory, bound, expected_outcome=terminal['outcome'], verify_save=True)
                    with lineage.game_locked(timeout=GAME_LOCK_WAIT_SECONDS):
                        board_tip = checkpoint_board(lineage, directory, profile['session'], driver)
                        save_sha = checkpoint_userdir(lineage, directory, target_userdir(target), bound)
                        lineage.advance_on_closeout(directory, closeout_sha256=file_sha256(directory / WATCH_TERMINAL_FILE),
                            save_manifest_sha256=save_sha, board_tip=board_tip)
        if arbiter.won():
            terminal = _terminal(directory, profile, digest, receipt, 'paused', arbiter.reason, clock)
            try:
                arbiter.publish_paused(terminal)
            finally:
                lineage.record_paused_terminal(directory, reason=arbiter.reason)
                paused_recorded = True
        return terminal
    finally:
        try:
            if arbiter.won() and not paused_recorded:
                lineage.record_paused_terminal(directory, reason=arbiter.reason)
        finally:
            cleanup_errors = []
            if ownership_write is not None:
                os.close(ownership_write)
            if gateway is not None:
                try:
                    if gateway_thread is not None:
                        gateway.shutdown()
                        gateway_thread.join(2)
                    gateway.server_close()
                except Exception as exc:
                    cleanup_errors.append(exc)
            for sig, handler in previous.items():
                signal.signal(sig, handler)
            for path in (admission_file, staged_admission):
                try:
                    path.unlink(missing_ok=True)
                except OSError as exc:
                    cleanup_errors.append(exc)
            for handle in (wake, viewer):
                try:
                    _reap(handle, grace=0)
                except Exception as exc:
                    cleanup_errors.append(exc)
            if cleanup_errors:
                raise cleanup_errors[0]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--runs', type=Path)
    parser.add_argument('--curator-results', action='append', default=[])
    parser.add_argument('--curator-sessions', action='append', default=[])
    parser.add_argument('--curator-drafts', action='append', default=[])
    parser.add_argument('--curator-runner', type=Path)
    parser.add_argument('--commitment-stop-usd', help='Positive canonical USD for a planned session commitment stop')
    options = parser.parse_args(argv)
    result = run_supervised(options.run, runs=options.runs, curator_results=options.curator_results,
                            curator_sessions=options.curator_sessions, curator_drafts=options.curator_drafts,
                            curator_runner=options.curator_runner, commitment_stop_usd=options.commitment_stop_usd)
    print(json.dumps(result))
    return 0 if result['outcome'] in ADVANCE_ELIGIBLE_OUTCOMES else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f'Supervision refused: {type(exc).__name__}: {exc}')
