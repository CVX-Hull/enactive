"""Own one continuous-play session and seal bounded custody evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import select
import signal
import sys
import threading
import time

from harness.application import Application
from harness.computer.channel import NATIVE_EOF_REASON
from harness.computer.launch import OwnedTarget
from harness.computer.protocol import read_json
from harness.computer.runtime import ComputerRuntime
from harness.finish_up import sync_directory
from harness.jsonio import canonical, file_sha256
from harness.player.journal import Journal
from harness.player.knowledge import Knowledge
from harness.player.source_index import SourceIndex
from harness.server import serve
from harness.trace.stores import DRAIN_REQUEST, drain_request, sealed
from harness.watch_terminal import ADVANCE_ELIGIBLE_OUTCOMES, RECEIPT_SCHEMA, read_watch_start
from tools.campaign_package import (
    DELIVERED_DIRECTORY, EXPECTED_SAVE_MANIFEST, ROOT, RUNNER_DIRECTORY, SAVE_MANIFEST, preflight, read_lineage_config,
)
from tools.campaign_player import run_hosts
from tools.campaign_resume import (
    CLEAN_CUSTODY, _userdir_entries, atomic_sidecar, prepared_userdir, read_lineage_board_commit,
    settled_closeout, verify_terminal_input_in_store,
)
from tools.lineage_head import Lineage
from tools.source_index import board_source_pins, read_board
from tools.spend_broker import validate_broker_url
from tools.player_working_state import empty_working_state

ADMISSION_POLL_SECONDS = 0.05


def _save_rows(userdir):
    for entry in _userdir_entries(userdir):
        yield (canonical(entry, sort_keys=True) + '\n').encode()


def _save_evidence(directory, userdir):
    """Write ordered save evidence while the custodian still holds the game lock."""
    temporary = directory / f'.{SAVE_MANIFEST}.tmp'
    final = directory / SAVE_MANIFEST
    digest = hashlib.sha256()
    count = total = 0
    try:
        with temporary.open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            for line in _save_rows(userdir):
                stream.write(line)
                digest.update(line)
                count += 1
                total += len(line)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, final)
        sync_directory(directory)
    finally:
        temporary.unlink(missing_ok=True)
    return dict(ref=SAVE_MANIFEST, sha256=digest.hexdigest(), file_count=count, manifest_bytes=total)


def _require_launch(directory, profile, manifest_sha, lineage, *, supervised):
    """Called under the game lock before starting native custody."""
    if file_sha256(directory / 'manifest.json') != manifest_sha:
        raise ValueError('Manifest changed after preflight')
    binding = profile['lineage']
    with lineage.locked():
        head, _ = lineage.read()
        claim = head['claim']
        if supervised:
            read_watch_start(directory, expected_session=profile['session'], expected_manifest_sha256=manifest_sha,
                             expected_claim_id=binding['claim_id'])
            if claim is None or (claim['state'], claim['session'], claim['claim_id'], claim['manifest_sha256']) != (
                    'active', profile['session'], binding['claim_id'], manifest_sha):
                raise ValueError('Custodian lacks an active launch claim')
        elif claim is not None:
            raise ValueError('Standalone custodian cannot use a claimed lineage')
        if (head['checkpoint_sha256'], head['config_sha256']) != (
                binding['parent_checkpoint_sha256'], binding['config_sha256']):
            raise ValueError('Lineage checkpoint changed before native launch')
        parent = head['checkpoint']
    if parent:
        expected = directory / EXPECTED_SAVE_MANIFEST
        digest = hashlib.sha256()
        for line in _save_rows(prepared_userdir(profile)):
            digest.update(line)
        if digest.hexdigest() != parent['save_manifest_sha256'] or file_sha256(expected) != digest.hexdigest():
            raise ValueError('Prepared saves differ from the frozen parent checkpoint')
        _, board = read_board(directory / 'working-state.json')
        if (tip := parent['board_tip']) is not None:
            if read_lineage_board_commit(lineage, tip) != board:
                raise ValueError('Frozen Board differs from the parent commit')
        elif board != empty_working_state():
            raise ValueError('Parent checkpoint without a Board tip requires an empty working state')


def _drain(directory, session, watermark, deadline):
    with sealed(directory / 'session.sqlite3') as db:
        row = db.execute('SELECT actor, seq, id FROM operations WHERE seq=?', (watermark,)).fetchone()
    last = dict(zip(('actor_id', 'op_seq', 'operation'), row, strict=True)) if row is not None else None
    atomic_sidecar(directory / RUNNER_DIRECTORY / DRAIN_REQUEST,
                   drain_request(session, watermark, last, deadline), durable=True)


def _terminal_input(directory, driver, settled_through):
    """Delegate to the shared sealed-store terminal Quit-EOF predicate."""
    return verify_terminal_input_in_store(directory, driver, settled_through)


class _Cancellation:
    """Latch process cancellation without waiting on a channel lock in a signal handler."""

    def __init__(self, owner, supervisor_fd: int | None):
        self.owner = owner
        self.supervisor_fd = supervisor_fd
        self.stopped = threading.Event()
        self._causes: dict[str, str] = {}

    def reason(self) -> str | None:
        # A readable ownership pipe (only EOF is sent) fences even if the waiter
        # has not run yet. The same latch arbitrates EOF and operator signals.
        if self.supervisor_fd is not None and select.select([self.supervisor_fd], [], [], 0)[0]:
            self._causes.setdefault('stop', 'Campaign supervisor exited')
        return self._causes.get('stop')

    def is_set(self) -> bool:
        return self.stopped.is_set() or self.reason() is not None

    def wait(self, timeout: float) -> bool:
        return self.is_set() or self.stopped.wait(timeout)

    def set(self) -> None:
        self.stopped.set()

    def _signal(self, _signum, _frame) -> None:
        self._causes.setdefault('stop', 'Operator signal cancellation')
        # A full pipe already has a wakeup queued. No channel or Event lock is taken.
        try:
            os.write(self._write, b's')
        except BlockingIOError:
            pass

    def _watch(self) -> None:
        watched = [self._read]
        if self.supervisor_fd is not None:
            watched.append(self.supervisor_fd)
        select.select(watched, [], [])
        if (reason := self.reason()) is not None:
            self.stopped.set()
            if (channel := self.owner.channel) is not None:
                channel.stop(reason)

    def start(self) -> None:
        self._read, self._write = os.pipe()
        os.set_blocking(self._write, False)
        self._previous = {sig: signal.signal(sig, self._signal) for sig in (signal.SIGINT, signal.SIGTERM)}
        self._waiter = threading.Thread(target=self._watch, name='custodian-cancellation', daemon=True)
        self._waiter.start()

    def close(self) -> None:
        for sig, handler in self._previous.items():
            signal.signal(sig, handler)
        os.close(self._write)
        self._waiter.join()
        os.close(self._read)


def _await_admission(path: Path, session: str, token: str, stopped: _Cancellation) -> None:
    """Hold Actor 1 until the supervisor releases admission; Pause or a signal can win first."""
    expected = dict(session=session, token=token)
    while not stopped.is_set():
        try:
            if read_json(path, 4096) == expected and not stopped.is_set():
                return
        except (OSError, ValueError):
            pass  # not yet published, or a symlink, oversize or malformed file that never releases
        stopped.wait(ADMISSION_POLL_SECONDS)
    raise ValueError('Cancelled before actor admission')


def run_campaign(directory: Path, *, capabilities: dict, fence_token: str | None = None,
                 supervisor_pause_url: str | None = None, admission_release_file: Path | None = None,
                 admission_release_token: str | None = None, supervisor_fd: int | None = None, root: Path | None = None) -> dict:
    directory = directory.resolve(strict=True)
    effective_root = ROOT if root is None else root.resolve(strict=True)
    manifest_sha = file_sha256(directory / 'manifest.json')
    profile, route, target = preflight(directory, root=root)
    config = read_lineage_config(profile, root=root)
    session = profile['session']
    if (set(capabilities) != {'player'}
            or (fence_token is None) != (supervisor_pause_url is None)):
        raise ValueError('Campaign lacks the selected broker or Pause capabilities')
    if ((admission_release_file is None) != (admission_release_token is None)
            or (admission_release_file is None) != (supervisor_pause_url is None)
            or (admission_release_file is None) != (supervisor_fd is None)):
        raise ValueError('Supervised campaign requires admission release credentials and a supervisor ownership pipe')
    for capability in capabilities.values():
        validate_broker_url(capability)
    if file_sha256(directory / 'manifest.json') != manifest_sha:
        raise ValueError('Manifest changed after preflight')
    lineage = Lineage(effective_root / '.runtime', profile['lineage']['key'])
    owner = OwnedTarget(directory, session, target, Path(profile['library']['path']),
                        Path(profile['shared_lock']), storage=profile['storage'])
    runtime = memory = server = server_thread = None
    stopped = _Cancellation(owner, supervisor_fd)
    reserved = False
    save_ref = driver_ref = store_seal = driver = None
    custody = dict(native_absence_verified=False, normal_native_exit_zero=False,
                   deciding_hosts_quiescent=True, input_authority_revoked=False)
    diagnostics = {}
    started = time.time()
    outcome = 'incomplete'

    def attempt(name, operation):
        try:
            return operation()
        except Exception as exc:
            custody[f'{name}_error'] = type(exc).__name__
            print(f'campaign_run: {name}: {type(exc).__name__}: {str(exc)[:500]}', file=sys.stderr)
            return None

    def capture(_cleanup):
        nonlocal save_ref
        if reserved:
            save_ref = _save_evidence(directory, prepared_userdir(profile))

    def close_native():
        cleanup = attempt('native_cleanup', lambda: owner.close(before_unlock=capture))
        if cleanup is None:
            return False
        native = cleanup.get('native', {})
        normal = (cleanup['normal_native_exit_zero'] is True and native.get('returncode') == 0
                  and not native.get('signals'))
        custody.update(native_absence_verified=cleanup['native_absence_verified'], normal_native_exit_zero=normal)
        if 'before_unlock_error' in cleanup:
            custody['save_evidence_error'] = cleanup['before_unlock_error']
        return normal and not stopped.is_set()

    stopped.start()
    try:
        if stopped.is_set():
            raise ValueError('Cancelled before custody reservation')
        owner.reserve()
        reserved = True
        _require_launch(directory, profile, manifest_sha, lineage, supervised=supervisor_pause_url is not None)
        board_bytes, board = read_board(directory / 'working-state.json')
        if hashlib.sha256(board_bytes).hexdigest() != profile['files']['working-state.json']:
            raise ValueError('Frozen working state digest differs')
        player_path = Path(profile['player_store'])
        player_path.parent.mkdir(parents=True, exist_ok=True)
        memory = Journal(player_path)
        if stopped.is_set():
            raise ValueError('Cancelled before native launch')
        (Path(profile['shared_lock']).parent.parent / 'logs').mkdir(parents=True, exist_ok=True)
        # The waiter may see EOF before start() has installed a channel or written
        # the process marker. This thread still owns the exact child and closes it.
        channel = owner.start()
        channel.cancel_reason = stopped.reason
        if stopped.is_set():
            channel.stop(stopped.reason() or 'Cancelled during native launch')
            raise ValueError('Cancelled during native launch')
        runtime = ComputerRuntime(directory, session, channel, owner.process, storage=profile['storage'])
        owner.wait_target()
        if stopped.is_set():
            raise ValueError('Cancelled before actor admission')
        source_index = SourceIndex.from_file(directory / 'source-index.json', root_dir=effective_root,
            expected_world=profile['labels']['world'], expected_lineage=profile['labels']['lineage'], check_labels=True)
        pins = board_source_pins(board, source_index, Knowledge(directory / 'delivered-knowledge.json').value,
                                 session=session)
        application = Application(runtime, memory, directory / 'contexts', knowledge=directory / 'delivered-knowledge.json',
                                  source_index=source_index, initial_agenda_refs=pins['retrievable'])
        server, server_thread = serve(application, profile['port'], operator_stopped=stopped,
                                       fence_token=fence_token, supervisor_pause_url=supervisor_pause_url)
        atomic_sidecar(directory / 'ready.json', runtime.ready(profile['port']), durable=True)
        if admission_release_file is not None:
            _await_admission(admission_release_file, session, admission_release_token, stopped)
        updates = directory / RUNNER_DIRECTORY / DELIVERED_DIRECTORY if config['live_knowledge_updates'] else None
        driver = run_hosts(directory, profile, route, application, capabilities, stopped, updates,
            native_exit_zero=close_native, board_bytes=board_bytes, lineage=lineage, diagnostics=diagnostics,
            standalone=supervisor_pause_url is None)
        outcome = driver['outcome']
    except (Exception, KeyboardInterrupt) as exc:
        custody['error'] = f'{type(exc).__name__}: {str(exc)[:500]}'
    finally:
        try:
            if runtime is not None:
                attempt('input_fence', lambda: runtime.stop('Custodian closeout'))
            if owner.receipt is None:
                close_native()
            custody['input_authority_revoked'] = bool(owner.channel and owner.channel.stopped.is_set()) or custody['native_absence_verified']
            custody['deciding_hosts_quiescent'] = diagnostics.get('deciding_hosts_quiescent', not (directory / 'actors').exists())
            if server is not None:
                attempt('server_shutdown', server.shutdown)
                attempt('server_close', server.server_close)
                server_thread.join(2)
            if runtime is not None:
                store_seal = attempt('store_seal', runtime.close)
            if memory is not None:
                attempt('player_store_close', memory.close)
            if stopped.is_set():
                outcome = 'interrupted'
            closeout = dict(custody=custody, pause=stopped.is_set(), store_seal=store_seal, save_evidence_ref=save_ref)
            if driver is not None and store_seal is not None:
                driver['settled_through'] = store_seal['settled_through']
                tail = driver['operation_tail']
                # Only a normal game exit after the first fence came from the channel EOF can
                # leave the final actor's last input without its receipt; it stays unsettled.
                if (outcome in ADVANCE_ELIGIBLE_OUTCOMES and save_ref and not stopped.is_set()
                        and all(custody[key] is True for key in CLEAN_CUSTODY)
                        and tail is not None and tail['op_seq'] != driver['settled_through']
                        and owner.channel.stopped_by_native_eof):
                    driver['terminal_unacknowledged_input'] = attempt(
                        'terminal_input', lambda: _terminal_input(directory, driver, store_seal['settled_through']))
            if outcome in ADVANCE_ELIGIBLE_OUTCOMES and not (store_seal and save_ref and driver
                    and custody['deciding_hosts_quiescent'] and custody['normal_native_exit_zero']
                    and settled_closeout(driver, closeout)):
                outcome = 'incomplete'
            if driver is not None:
                driver['outcome'] = outcome

                def seal_driver():
                    path = directory / 'driver.json'
                    atomic_sidecar(path, driver, durable=True)
                    return dict(ref=path.name, sha256=file_sha256(path), actor_count=driver['actor_count'])

                driver_ref = attempt('driver_seal', seal_driver)
                if driver_ref is None and outcome in ADVANCE_ELIGIBLE_OUTCOMES:
                    outcome = 'incomplete'
            if outcome in ADVANCE_ELIGIBLE_OUTCOMES and config['curator'] is not None:
                duration = config['curator']['drain_seconds']
                attempt('curator_drain', lambda: _drain(directory, session, store_seal['settled_through'],
                                                        time.time() + duration))
            receipt = dict(schema=RECEIPT_SCHEMA, session=session, manifest_sha256=manifest_sha,
                started_at=started, ended_at=time.time(), outcome='interrupted' if stopped.is_set() else outcome,
                custody=custody, pause=stopped.is_set(), driver_ref=driver_ref, store_seal=store_seal,
                save_evidence_ref=save_ref, spend=diagnostics.get('spend'))
            if reserved:
                atomic_sidecar(directory / 'receipt.json', receipt, durable=True)
        finally:
            stopped.close()
    return receipt


def main(argv=None, *, root: Path | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    args = parser.parse_args(argv)
    release = os.environ.get('ENACTIVE_ADMISSION_RELEASE_FILE')
    inherited = os.environ.get('ENACTIVE_SUPERVISOR_FD')
    supervisor_fd = int(inherited) if inherited is not None else None
    if supervisor_fd is not None:
        os.set_inheritable(supervisor_fd, False)
    try:
        receipt = run_campaign(args.run, capabilities=json.loads(os.environ['ENACTIVE_CAMPAIGN_CAPABILITIES']),
            fence_token=os.environ.get('ENACTIVE_FENCE_TOKEN'), supervisor_pause_url=os.environ.get('ENACTIVE_PAUSE_URL'),
            admission_release_file=Path(release) if release else None,
            admission_release_token=os.environ.get('ENACTIVE_ADMISSION_RELEASE_TOKEN') or None,
            supervisor_fd=supervisor_fd, root=root)
    finally:
        if supervisor_fd is not None:
            os.close(supervisor_fd)
    print(json.dumps(receipt))
    return 0 if receipt['outcome'] in ADVANCE_ELIGIBLE_OUTCOMES else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f'Campaign refused: {type(exc).__name__}: {exc}')
