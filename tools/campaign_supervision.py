"""Mac finite-test spectator supervision around the existing campaign custodian.

This engineering entry point grants no player authority and certifies no game
outcome. The guardian never performs HTTP work; only the custodian child receives
the selected credential environment variable.
"""
from __future__ import annotations

import argparse
from collections.abc import Callable
import hashlib
import json
import math
import os
from pathlib import Path
import select
import shutil
import signal
import socket
import subprocess
import sys
import time
import traceback

from harness.computer.launch import close_group
from harness.computer.protocol import read_json
from harness.curator.knowledge import Repository
from harness.evaluation.core.sources import RECEIPT_SCHEMA
from harness.prepared_app import game_lock_path
from harness.trace.stores import CURATOR_READ_LOCK, DRAIN_REQUEST, PLANNED_OUTCOMES, read_drain_request
from tools import lineage_head, spend_authorization
from tools.campaign_package import RUNNER_DIRECTORY, preflight  # the curator runner's own files, in the run directory
from tools.campaign_player import write_new
from tools.campaign_watch import PAUSE_RECORDED, UNSPECIFIED

ROOT = Path(__file__).resolve().parents[1]
PAUSE_REPLY = .75
CURATOR_RUNNER_TEARDOWN_GRACE_SECONDS = 15.0
MARKERS = ('watch-start.json', 'watch-terminal.json')
# Optional, git-ignored map from a credential variable to the operator's own
# macOS keychain item: {"<KEY_VARIABLE>": {"keychain_service": "NAME"}}.
CREDENTIALS = ROOT/'.runtime'/'credentials.json'


def credential(name: str, *, environ=os.environ, mapping: Path = CREDENTIALS, run=subprocess.run) -> str | None:
    """Return the route credential from the environment, else from the mapped keychain item.

    The value is returned only to the caller; it is never printed, logged or written.
    """
    if environ.get(name):
        return environ[name]
    if not mapping.is_file():
        return None
    try:
        entries = read_json(mapping, 65536)
    except ValueError as exc:
        raise ValueError(f'Credential map {mapping} is not a bounded regular JSON file') from exc
    if type(entries) is not dict:
        raise ValueError(f'Credential map {mapping} must be a JSON object')
    if name not in entries:
        return None
    entry = entries[name]
    service = entry.get('keychain_service') if type(entry) is dict and set(entry) == {'keychain_service'} else None
    if type(service) is not str or not service or len(service) > 256:
        raise ValueError(f'Invalid credential map entry for {name}; use {{"keychain_service": "NAME"}}')
    try:
        # Allow time for a locked keychain's unlock dialog.
        found = run(['/usr/bin/security', 'find-generic-password', '-s', service, '-w'],
                    capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        raise ValueError(f'Keychain item {service!r} for {name} timed out; unlock the keychain') from None
    value = found.stdout.rstrip('\n') if found.returncode == 0 else ''
    if not value:
        raise ValueError(f'Keychain item {service!r} for {name} is unavailable')
    return value


def free_loopback_port() -> int:
    """A currently unused loopback port for the viewer (the viewer's bind decides the race)."""
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        return probe.getsockname()[1]


def finite(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def terminal_coverage(receipt: dict, *, session: str, source_commit: str, ready_wall: float | None,
                      ready_at: float | None, started_wall: float, native_pid: int | None,
                      custody_end: float) -> bool:
    """The custodian's receipt is the current one for this owned run and ended before the custody deadline."""
    try:
        cleanup = receipt['cleanup']
        native = cleanup['native']
        if (receipt['schema'] != RECEIPT_SCHEMA or receipt['session'] != session
                or receipt['source_commit'] != source_commit
                or ready_wall is None
                or not finite(custody_end)
                or not all(finite(receipt[k]) for k in ('started_wall', 'ended_wall', 'elapsed_seconds'))
                or not started_wall <= receipt['started_wall'] <= ready_wall <= receipt['ended_wall']
                or receipt['elapsed_seconds'] < 0
                or abs(receipt['ended_wall'] - receipt['started_wall'] - receipt['elapsed_seconds']) > 1
                or any(receipt[k] is not True for k in ('native_absence_verified',
                    'deciding_hosts_quiescent', 'input_authority_revoked'))
                or cleanup['schema'] != 'computer-cleanup/1' or cleanup['session'] != session
                or cleanup['native_absence_verified'] is not True
                or type(cleanup['normal_native_exit_zero']) is not bool
                or native['pid'] != native_pid or native['pgid'] != native_pid
                or type(native['returncode']) is not int
                or native['process_absent'] is not True or native['group_absent'] is not True):
            return False
        # Readiness maps the receipt's wall-clock end onto the guard's monotonic clock.
        return ready_at + receipt['ended_wall'] - ready_wall < custody_end
    except (KeyError, TypeError, ValueError):
        return False


def supervise(package: Path, profile: dict, child: subprocess.Popen, gateway: subprocess.Popen,
              wake: subprocess.Popen, stops: socket.socket,
              interrupted: Callable[[], bool], result: dict, *, clock=time,
              curator: subprocess.Popen | None = None) -> str:
    """Guard the original custody clock and Pause datagrams, independently of the gateway worker."""
    ready, started, receipt = (package/name for name in ('ready.json', 'started.json', 'receipt.json'))
    custody_end = result['started_monotonic'] + profile['wall_seconds']
    stops.setblocking(False)
    ready_at = ready_wall = None
    have_started = False
    draining = False
    drain_end = None

    def receive_stop():
        try:
            message = stops.recv(128)
        except OSError:
            message = b''
        if not message:
            # The gateway closed its end: a dead gateway reads as reset or end of stream, never as a Pause.
            return 'supervision_lost'
        fields = message.decode(errors='replace').split(':')
        if fields[0] != 'pause' or len(fields) != 3:
            return 'invalid_pause_message'
        try:
            pause_at = float(fields[1])
        except ValueError:
            return 'invalid_pause_clock'
        if not finite(pause_at) or not result['started_monotonic'] <= pause_at <= clock.monotonic():
            return 'invalid_pause_clock'
        reason = fields[2] or UNSPECIFIED  # a missing reason is recorded; it never refuses the stop
        if reason not in PAUSE_RECORDED:
            return 'invalid_pause_reason'
        result['pause_requested'] = pause_at
        result['pause_reason'] = reason
        if draining and curator.poll() is None:
            try:
                curator.terminate()  # runner unwinds the owned sandbox's separate process group
            except ProcessLookupError:
                pass
        if draining:
            result['terminal_coverage_verified'] = False
        now = clock.monotonic()
        if now >= custody_end:
            return 'custody_deadline'
        if select.select([stops], [], [], min(PAUSE_REPLY, custody_end-now))[0]:
            try:
                result['pause_reply_forwarded'] = stops.recv(128) == b'pause-replied'
            except OSError:
                pass  # The gateway died after sending Pause; the stop stands and no reply was forwarded.
        return 'operator_pause'

    while True:
        # Pause wins a simultaneous terminal race and never extends custody.
        if select.select([stops], [], [], 0)[0]:
            return receive_stop()
        child_exited = child.poll() is not None
        wake_code = wake.poll()
        if (interrupted() or gateway.poll() is not None
                or (wake_code is not None and (not child_exited or wake_code != 0))):
            return 'supervision_lost'
        if child_exited:
            if draining:
                if curator.poll() is not None or clock.monotonic() >= drain_end:
                    if select.select([stops], [], [], 0)[0]:
                        return receive_stop()
                    return 'custodian_terminal'
                if select.select([stops], [], [], min(.1, max(0., drain_end-clock.monotonic())))[0]:
                    result['terminal_coverage_verified'] = False
                    return receive_stop()
                continue
            if not receipt.is_file():
                return 'custodian_receipt_missing'
            report = read_json(receipt, 1048576)
            result['custodian_receipt'] = report
            covered = have_started and terminal_coverage(report, session=profile['session'],
                source_commit=profile['source_commit'], ready_wall=ready_wall,
                ready_at=ready_at, started_wall=result['started_wall'], native_pid=result.get('native_pid'),
                custody_end=custody_end)
            result['terminal_coverage_verified'] = bool(covered)
            if select.select([stops], [], [], 0)[0]:
                result['terminal_coverage_verified'] = False
                return receive_stop()
            drain = profile.get('curator_drain')
            if (covered and drain is not None and report.get('outcome') in PLANNED_OUTCOMES
                    and curator is not None and curator.poll() is None):
                request = read_drain_request(package/RUNNER_DIRECTORY/DRAIN_REQUEST, profile['session'])
                if request is not None:
                    drain_end = min(custody_end-drain['closeout_reserve_seconds'],
                        clock.monotonic()+min(drain['max_seconds'], request['drain_deadline_wall']-clock.time()))
                    draining = True
                    continue
            return 'custodian_terminal' if covered else 'terminal_watch_unverified'
        if not have_started and started.is_file():
            try:
                opening = read_json(started)
            except json.JSONDecodeError:
                # Current producers expose the pathname before their buffered
                # write closes. Retry incomplete JSON under the original clock.
                pass
            except (OSError, ValueError):
                return 'invalid_custodian_start'
            else:
                if type(opening) is not dict:
                    return 'invalid_custodian_start'
                end = opening.get('deadline_monotonic')
                wall = opening.get('started_wall')
                now = clock.monotonic()
                if (opening.get('schema') != 'computer-start/1' or opening.get('session') != profile['session']
                        or not finite(end) or not finite(wall)
                        or not result['started_wall'] <= wall <= clock.time()
                        or not now < end <= now + profile['wall_seconds']
                        or abs(end - (result['started_monotonic'] + wall - result['started_wall']
                                      + profile['wall_seconds'])) > 1):
                    return 'invalid_custodian_start'
                custody_end = end
                result['custody_deadline_monotonic'] = end
                have_started = True
        if have_started and ready_at is None and ready.is_file():
            try:
                target = read_json(ready)
            except json.JSONDecodeError:
                pass
            except (OSError, ValueError):
                return 'invalid_custodian_ready'
            else:
                if type(target) is not dict:
                    return 'invalid_custodian_ready'
                wall = target.get('ready_wall')
                if (target.get('schema') != 'computer-ready/1' or target.get('session') != profile['session']
                        or target.get('viewer_url') != f"http://127.0.0.1:{profile['port']}/"
                        or type(target.get('pid')) is not int or target['pid'] <= 0 or not finite(wall)
                        or not opening['started_wall'] <= wall <= clock.time()):
                    return 'invalid_custodian_ready'
                ready_wall = wall
                ready_at = clock.monotonic() - (clock.time() - wall)
                result.update(ready_wall=ready_wall, ready_monotonic=ready_at, native_pid=target['pid'])
                print(f"Exact spectator ready: {result.get('gateway_url')} ({profile['session']})", flush=True)
        if select.select([stops], [], [], max(0, min(.1, custody_end-clock.monotonic())))[0]:
            return receive_stop()
        if clock.monotonic() >= custody_end:
            return 'custody_deadline'


def run_supervised(directory: Path, *, runs: Path | None = None, popen=subprocess.Popen,
                   clock=time, viewer_port: Callable[[], int] = free_loopback_port, curator_results=(), curator_sessions=(),
                   curator_drafts=(), curator_runner: Path | None = None) -> dict:
    directory = directory.resolve(strict=True)
    if any((directory/name).exists() or (directory/name).is_symlink() for name in MARKERS):
        raise ValueError('Selected package has prior/partial supervision; never rearm it')
    runner_config = None
    if curator_runner is not None:
        if any(os.path.lexists(directory/name) for name in (CURATOR_READ_LOCK, RUNNER_DIRECTORY)):
            raise ValueError('Selected package already holds a curator read lock or runner directory; never rearm it')
        runner_config = Path(curator_runner).resolve(strict=True)
        if not runner_config.is_file():
            raise ValueError('The curator runner configuration must be a regular file')
        from tools.curator_host import live_runner, runtime as curator_runtime

        try:
            config = live_runner.read_config(runner_config, ROOT/'.runtime')
        except (live_runner.ConfigError, OSError, ValueError) as exc:
            raise ValueError(f'The curator runner configuration is invalid: {exc}') from exc
    profile, route, _ = preflight(directory)
    is_resumed = profile.get('lineage_head') is not None
    spend = profile.get('spend_authorization')
    if spend is not None and (spend['curator_reservation_key'] is not None) != (runner_config is not None):
        raise ValueError('Supply the curator runner exactly when the package reserves its slice')
    if runner_config is not None:
        if is_resumed or spend is not None:
            frozen_config = directory / 'curator-runner-config.json'
            if frozen_config.is_symlink() or not frozen_config.is_file():
                raise ValueError('Resumed package has no frozen curator-runner-config.json; refusing unbudgeted --curator-runner')
            if runner_config.read_bytes() != frozen_config.read_bytes():
                raise ValueError('Supplied --curator-runner differs from the resumed package frozen curator-runner-config.json')
        if spend is not None:
            lineage = lineage_head.lineage_key(profile['labels']['world'], profile['labels']['lineage'])
            ledger = spend_authorization.Ledger(ROOT / '.runtime', spend['authorization_id'])
            row = spend_authorization.curator_request(directory, directory / RUNNER_DIRECTORY, profile, config, lineage)
            ledger.verify([row], deadline=spend['deadline_utc'], wall_seconds=profile['wall_seconds'])
        # The lineage's gate state directory; the gate creates it lazily after launch, so it need not exist yet.
        state = Repository(config['knowledge_root'], curator_runtime.GAME).state
        if not any(value.startswith('live=') for value in curator_drafts):
            curator_drafts = (*curator_drafts, f'live={state}')
        if not any(value.startswith('live=') for value in curator_results):
            curator_results = (*curator_results, f'live={state/"gate.jsonl"}')
    secret = credential(route['api_key_env'])
    if not secret:
        raise ValueError('Selected provider credential is unavailable; supply its environment variable '
                         'or map it to a keychain item in .runtime/credentials.json')
    manifest_path = directory / 'manifest.json'
    with manifest_path.open('rb') as stream:
        manifest_sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    port = viewer_port()
    result = dict(schema='campaign-watch-terminal/4', session=profile['session'],
        source_commit=profile['source_commit'], manifest_sha256=manifest_sha,
        started_wall=clock.time(), started_monotonic=clock.monotonic(),
        viewer_port=port, children={}, cleanup={}, gateway_url=None, pause_reason=None,
        pause_reply_forwarded=False, terminal_coverage_verified=False, reason='startup_failed')
    # Exclusive reservation before any child. Even a partial reservation is inert forever.
    opening = {**{k: result[k] for k in ('session', 'source_commit',
        'manifest_sha256', 'started_wall', 'started_monotonic', 'viewer_port')},
        'schema': 'campaign-watch-start/4'}
    if profile.get('labels', {}).get('admission') == 1:
        # Share the launch-publication boundary with admission-1 reserve-package.
        game = game_lock_path(ROOT / '.runtime')
        game.parent.mkdir(parents=True, exist_ok=True)
        with lineage_head.exclusive_lock(game, create=True):
            if spend_authorization.read_proof(manifest_path) != (profile, manifest_sha):
                raise ValueError('Manifest changed before supervised launch')
            write_new(directory / 'watch-start.json', opening)
    else:
        write_new(directory / 'watch-start.json', opening)
    interrupted = False
    previous = {}
    handles = {}
    # The viewer and the curator runner are outside supervision: their exit never counts as loss,
    # so they are kept apart from `handles`, which the startup wait and guard treat as supervised children.
    viewer = {}
    runner = {}
    def stop(signum, frame):
        nonlocal interrupted
        interrupted = True
        result['signal'] = signal.Signals(signum).name
    try:
        for sig in (signal.SIGINT, signal.SIGTERM):
            previous[sig] = signal.signal(sig, stop)
        env = dict(PATH=os.environ.get('PATH', '/usr/bin:/bin'), LANG='en_US.UTF-8')
        # One datagram channel from the gateway: its listening port first, then Pause.
        stops, stop_tx = socket.socketpair(type=socket.SOCK_DGRAM)
        with stops, stop_tx:
            with (directory/'custodian-stdout.txt').open('xb') as stdout, (directory/'custodian-stderr.txt').open('xb') as stderr:
                def launch(name, argv, **kwargs):
                    if interrupted:
                        raise ValueError('Launch cancelled before '+name)
                    handle = popen(argv, start_new_session=True, **kwargs)
                    handles[name] = handle
                    result['children'][name] = dict(pid=handle.pid, pgid=handle.pid,
                                                   created_process_group=True, argv=argv)
                    return handle
                if runner_config is not None:
                    # The read admission lock exists before the custodian starts and is never created
                    # by it, nor replaced while the session is live (docs/operations/campaign-supervision.md#freeze-launch-and-inspect).
                    os.close(os.open(directory/CURATOR_READ_LOCK, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600))
                    (directory/RUNNER_DIRECTORY).mkdir(mode=0o700)
                child = launch('custodian', [sys.executable, '-m', 'tools.campaign_run', '--run', str(directory)],
                    cwd=ROOT, env={**env, route['api_key_env']: secret}, stdout=stdout, stderr=stderr)
                del secret
                try:
                    with (directory/'viewer-stdout.txt').open('xb') as viewer_out, \
                            (directory/'viewer-stderr.txt').open('xb') as viewer_err:
                        argv = [sys.executable, '-m', 'harness.viewer', '--run', str(directory),
                                '--root', str(ROOT/'.runtime'/'evaluations'),
                                *(['--runs', str(runs)] if runs is not None else []),
                                '--port', str(port), '--host', '127.0.0.1',
                                *[arg for value in curator_results for arg in ('--curator-results', value)],
                                *[arg for value in curator_sessions for arg in ('--curator-sessions', value)],
                                *[arg for value in curator_drafts for arg in ('--curator-drafts', value)],
                                *(['--curator-runner-status', str(directory/RUNNER_DIRECTORY/'status.json')]
                                  if runner_config is not None else [])]
                        handle = popen(argv, start_new_session=True, cwd=ROOT, env=env,
                                       stdout=viewer_out, stderr=viewer_err)
                        viewer['handle'] = handle
                        result['children']['viewer'] = dict(pid=handle.pid, pgid=handle.pid, port=port,
                                                            created_process_group=True, argv=argv, supervised=False)
                except OSError as exc:
                    result['children']['viewer'] = dict(port=port, supervised=False, launch_error=type(exc).__name__)
                if runner_config is not None:
                    try:
                        with (directory/RUNNER_DIRECTORY/'stdout.txt').open('xb') as runner_out, \
                                (directory/RUNNER_DIRECTORY/'stderr.txt').open('xb') as runner_err:
                            argv = [sys.executable, '-m', 'tools.curator_host.live_runner', '--run', str(directory),
                                    '--directory', str(directory/RUNNER_DIRECTORY), '--config', str(runner_config),
                                    '--session', profile['session']]
                            if spend is not None:
                                argv.extend(('--spend-authorization', spend['authorization_id']))
                            # No route credential: the runner resolves its own provider key (HOME for the keychain).
                            handle = popen(argv, start_new_session=True, cwd=ROOT,
                                           env={**env, **{k: os.environ[k] for k in ('HOME',) if k in os.environ}},
                                           stdout=runner_out, stderr=runner_err)
                        runner['handle'] = handle
                        result['children']['curator_runner'] = dict(pid=handle.pid, pgid=handle.pid,
                                                                    created_process_group=True, argv=argv, supervised=False)
                    except OSError as exc:
                        result['children']['curator_runner'] = dict(supervised=False, launch_error=type(exc).__name__)
                gateway = launch('gateway', [sys.executable, '-m', 'tools.campaign_watch', str(directory),
                    profile['session'], profile['source_commit'], str(profile['port']), str(child.pid),
                    str(stop_tx.fileno()), '--viewer-port', str(port)], cwd=ROOT, env=env,
                    pass_fds=(stop_tx.fileno(),), stdout=stdout, stderr=stderr)
                stop_tx.close()
                wake = launch('wake', ['/usr/bin/caffeinate', '-di', '-w', str(child.pid)], env=env,
                              stdout=stdout, stderr=stderr)
                # Bounded startup remains interruptible and observes all owned handles.
                end = clock.monotonic()+8
                while not select.select([stops], [], [], .1)[0]:
                    if interrupted or any(h.poll() is not None for h in handles.values()) or clock.monotonic() >= end:
                        raise ValueError('Spectator gateway failed to start or launch cancelled')
                opening = json.loads(stops.recv(4096))
                if (type(opening) is not dict or set(opening) != {'port'} or type(opening['port']) is not int
                        or not 1024 <= opening['port'] <= 65535):
                    raise ValueError('Invalid gateway startup')
                result['gateway_url'] = f"http://127.0.0.1:{opening['port']}/"
                result['reason'] = supervise(directory, profile, child, gateway, wake, stops,
                                             lambda: interrupted, result, clock=clock, curator=runner.get('handle'))
    except (Exception, KeyboardInterrupt) as exc:
        result['error'] = f'{type(exc).__name__}: {str(exc)[:400]}'
        result['reason'] = 'launch_or_supervision_error'
    finally:
        result['guard_terminal_monotonic'] = clock.monotonic()
        # Request the original custodian stop and remove HTTP service immediately,
        # before waiting for the custodian's bounded independent closeout.
        termination = {}
        for name in ('custodian', 'gateway'):
            if name in handles and handles[name].poll() is None:
                try:
                    handles[name].terminate()
                    termination[name] = dict(termination_requested=True)
                except ProcessLookupError:
                    pass
                except OSError as exc:
                    termination[name] = dict(termination_error=type(exc).__name__)
        # close_group is only used for handles launched here with start_new_session.
        # The unsupervised children are waited for last, after the custodian's own bounded wait.
        unsupervised = dict(viewer=viewer, curator_runner=runner)
        early = {}
        for name, entry in unsupervised.items():
            if 'handle' in entry:
                early[name] = entry['handle'].poll()
                if early[name] is None:
                    try:
                        entry['handle'].terminate()
                    except OSError:
                        pass
        for name in ('gateway', 'custodian', 'wake', 'viewer', 'curator_runner'):
            if name in unsupervised:
                if name == 'curator_runner' and runner_config is None:
                    continue
                if 'handle' not in unsupervised[name]:
                    result['cleanup'][name] = dict(launched=False)
                    continue
                exited = dict(exited_before_teardown=early[name] is not None) if name == 'curator_runner' else {}
                try:
                    handle = unsupervised[name]['handle']
                    graceful = {}
                    if name == 'curator_runner' and handle.poll() is None:
                        try:
                            handle.wait(timeout=CURATOR_RUNNER_TEARDOWN_GRACE_SECONDS)
                        except subprocess.TimeoutExpired:
                            graceful['grace_expired'] = True
                    result['cleanup'][name] = dict(launched=True, **exited, **graceful, **close_group(handle))
                except BaseException as exc:
                    result['cleanup'][name] = dict(launched=True, **exited, process_absent=False, group_absent=False,
                        error=type(exc).__name__, error_message=str(exc)[:400])
                if name == 'curator_runner':
                    # A runner killed mid-poll can leave a staged snapshot, which holds custody copies.
                    try:
                        shutil.rmtree(directory/RUNNER_DIRECTORY/'snapshots', ignore_errors=False)
                        result['cleanup'][name]['snapshots_removed'] = True
                    except FileNotFoundError:
                        result['cleanup'][name]['snapshots_removed'] = True
                    except BaseException as exc:
                        result['cleanup'][name]['snapshots_removed'] = False
                        result['cleanup'][name]['snapshots_error'] = type(exc).__name__
                continue
            if name not in handles:
                result['cleanup'][name] = dict(launched=False)
                continue
            try:
                handle = handles[name]
                graceful = termination.get(name, {})
                if name in {'custodian', 'gateway'} and handle.poll() is None:
                    # Preserve the original bounded custodian closeout opportunity;
                    # its own native/host cleanup remains authoritative.
                    try:
                        handle.wait(timeout=60 if name == 'custodian' else 5)
                    except subprocess.TimeoutExpired:
                        graceful['grace_expired'] = True
                result['cleanup'][name] = dict(launched=True, **graceful, **close_group(handle))
            except BaseException as exc:
                result['cleanup'][name] = dict(launched=True, process_absent=False, group_absent=False,
                    error=type(exc).__name__, error_message=str(exc)[:400],
                    error_traceback=traceback.format_exc(limit=8))
        for sig, handler in previous.items():
            signal.signal(sig, handler)
        # Capture custodian disposition separately even when supervision failed.
        if 'custodian' in handles and (directory/'receipt.json').is_file():
            try:
                final_receipt = read_json(directory/'receipt.json', 1048576)
                result['custodian_receipt_unchanged'] = (
                    'custodian_receipt' not in result or result['custodian_receipt'] == final_receipt)
                if not result['custodian_receipt_unchanged']:
                    result['terminal_coverage_verified'] = False
                    result['custodian_receipt_after_cleanup'] = final_receipt
                else:
                    result['custodian_receipt'] = final_receipt
            except (OSError, ValueError) as exc:
                result['custodian_receipt_error'] = type(exc).__name__
                result['terminal_coverage_verified'] = False
        elif 'custodian' in handles:
            result['custodian_receipt_missing_after_cleanup'] = True
            result['terminal_coverage_verified'] = False
        result['cleanup_verified'] = all(v.get('process_absent') is True and v.get('group_absent') is True
            for v in result['cleanup'].values() if v['launched'])
        if runner_config is not None and spend is not None:
            cleanup = result['cleanup']['curator_runner']
            if not cleanup['launched'] or all(cleanup.get(field) is True for field in ('process_absent', 'group_absent')):
                runner_dir = directory / RUNNER_DIRECTORY
                try:
                    runner_dir.mkdir(mode=0o700, exist_ok=True)
                    result['curator_spend_settled'] = live_runner.finish_runner_spend(
                        runner_dir, (ledger, spend['curator_reservation_key'], profile['session']))
                except OSError as exc:
                    result['curator_spend_close_error'] = type(exc).__name__
        result['ended_wall'] = clock.time(); result['ended_monotonic'] = clock.monotonic()
        try:
            with (directory/'manifest.json').open('rb') as stream:
                result['manifest_unchanged'] = hashlib.file_digest(stream, 'sha256').hexdigest() == manifest_sha
        except OSError as exc:
            result['manifest_unchanged'] = False
            result['manifest_error'] = type(exc).__name__
        if not result['manifest_unchanged']:
            result['terminal_coverage_verified'] = False
        write_new(directory/'watch-terminal.json', result)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--runs', type=Path, default=None,
        help='directory of archived run directories for the viewer to list beside the live run')
    parser.add_argument('--curator-results', action='append', default=[], metavar='LABEL=FILE')
    parser.add_argument('--curator-sessions', action='append', default=[], metavar='LABEL=FILE')
    parser.add_argument('--curator-drafts', action='append', default=[], metavar='LABEL=DIR')
    parser.add_argument('--curator-runner', type=Path, default=None, metavar='CONFIG',
        help='start the curator runner beside the custodian with this curator-runner-config/3 file')
    options = parser.parse_args(argv)
    result = run_supervised(options.run, runs=options.runs, curator_results=options.curator_results,
                            curator_sessions=options.curator_sessions, curator_drafts=options.curator_drafts,
                            curator_runner=options.curator_runner)
    print(json.dumps(result))
    return 0 if (result['reason'] == 'custodian_terminal' and result['terminal_coverage_verified']
        and result['cleanup_verified'] and result['manifest_unchanged']
        and result['cleanup']['custodian']['returncode'] == 0) else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f'Supervision refused: {type(exc).__name__}: {exc}')
