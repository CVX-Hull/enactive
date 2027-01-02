"""Own one continuous-play session and seal bounded custody evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import select
import signal
import stat
import sys
import threading
import time

from harness.application import Application
from harness.computer.channel import non_takeover_fence
from harness.computer.launch import NATIVE_DIAGNOSTICS_SCHEMA, OwnedTarget
from harness.computer.runtime import ComputerRuntime
from harness.finish_up import sync_directory
from harness.jsonio import file_sha256
from harness.player.journal import Journal
from harness.player.knowledge import Knowledge
from harness.player.source_index import SourceIndex
from harness.server import serve
from harness.trace.stores import DRAIN_REQUEST, drain_request, sealed
from harness.watch_terminal import ADVANCE_ELIGIBLE_OUTCOMES, RECEIPT_SCHEMA, is_hex64, read_watch_start
from tools.campaign_package import (
    DELIVERED_DIRECTORY, EXPECTED_SAVE_MANIFEST, ROOT, RUNNER_DIRECTORY, SAVE_MANIFEST, preflight, read_lineage_config,
    verify_fresh_save_root, verify_target, verify_userdir_isolated,
)
from tools.campaign_player import run_hosts
from tools.campaign_resume import (
    CLEAN_CUSTODY, _present, atomic_sidecar, read_lineage_board_commit, settled_closeout, staged_userdir,
    target_userdir, userdir_manifest, verified_checkpoint_snapshot, verify_terminal_input_in_store,
    verify_userdir_digest,
)
from tools.lineage_head import Lineage, _mkdir, supervisor_live_binding
from tools.source_index import board_source_pins, read_board
from tools.spend_broker import validate_broker_url
from tools.player_working_state import empty_working_state

ADMISSION_POLL_SECONDS = 0.05


def _save_evidence(directory, userdir):
    """Write ordered save evidence while the custodian still holds the game lock."""
    temporary = directory / f'.{SAVE_MANIFEST}.tmp'
    final = directory / SAVE_MANIFEST
    digest = hashlib.sha256()
    count = total = 0
    try:
        with temporary.open('xb') as stream:
            os.fchmod(stream.fileno(), 0o600)
            for entry, line in userdir_manifest(userdir):
                stream.write(line)
                digest.update(line)
                count += entry.get('kind') == 'file'
                total += len(line)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, final)
        sync_directory(directory)
    finally:
        temporary.unlink(missing_ok=True)
    return dict(ref=SAVE_MANIFEST, sha256=digest.hexdigest(), file_count=count, manifest_bytes=total)


def _require_launch(directory, profile, target, manifest_sha, lineage, root, admission_release_token: str):
    """Called under the game lock before starting native custody: the supervisor's launch claim, the
    lineage parent, the bound supervisor transaction and the bound prepared target.

    `target` is the one descriptor the launch and save capture consume; it must be the frozen one."""
    if file_sha256(directory / 'manifest.json') != manifest_sha or target != profile['target']:
        raise ValueError('Manifest or launch target changed after preflight')
    verify_target(target, profile['initial_files'], root=root)
    binding = profile['lineage']
    expected_token_sha = hashlib.sha256(admission_release_token.encode()).hexdigest()
    with lineage.locked():
        head, _ = lineage.read()
        claim = head['claim']
        read_watch_start(directory, expected_session=profile['session'], expected_manifest_sha256=manifest_sha,
                         expected_claim_id=binding['claim_id'])
        if claim is None or (claim['state'], claim['session'], claim['claim_id'], claim['manifest_sha256']) != (
                'active', profile['session'], binding['claim_id'], manifest_sha):
            raise ValueError('Custodian lacks an active launch claim')
        # The claim belongs to a live supervisor whose lifetime lock cryptographically binds
        # this session, claim, manifest and admission credential.
        bound = supervisor_live_binding(directory)
        if bound is None or (bound['session'], bound['claim_id'], bound['manifest_sha256'],
                             bound['admission_token_sha256']) != (
                profile['session'], binding['claim_id'], manifest_sha, expected_token_sha):
            raise ValueError('No supervisor holds the launch transaction for this claim')
        if (head['checkpoint_sha256'], head['config_sha256']) != (
                binding['parent_checkpoint_sha256'], binding['config_sha256']):
            raise ValueError('Lineage checkpoint changed before native launch')
        parent = head['checkpoint']
        lineage_config = lineage._read_config(head)
        lineage.verify_knowledge_not_invalidated(directory, lineage_config)
    knowledge_root = None
    if isinstance(lineage_config, dict) and lineage_config.get('curator') is not None:
        curator_cfg_path = directory / 'curator-runner-config.json'
        if curator_cfg_path.is_file() and not curator_cfg_path.is_symlink():
            curator_doc = json.loads(curator_cfg_path.read_text(encoding='utf-8'))
            if isinstance(curator_doc, dict) and isinstance(curator_doc.get('knowledge_root'), str):
                knowledge_root = curator_doc['knowledge_root']
    verify_userdir_isolated(target_userdir(target), root=root, player_store=profile.get('player_store'),
                            knowledge_root=knowledge_root, error_cls=ValueError)
    if parent:
        expected = directory / EXPECTED_SAVE_MANIFEST
        save_sha = parent['save_manifest_sha256']
        verified_checkpoint_snapshot(lineage, parent)
        verify_userdir_digest(target_userdir(target), save_sha)
        if file_sha256(expected) != save_sha:
            raise ValueError('Prepared saves differ from the frozen parent checkpoint')
        _, board = read_board(directory / 'working-state.json')
        if (tip := parent['board_tip']) is not None:
            if read_lineage_board_commit(lineage, tip) != board:
                raise ValueError('Frozen Board differs from the parent commit')
        elif board != empty_working_state():
            raise ValueError('Parent checkpoint without a Board tip requires an empty working state')
    else:
        verify_fresh_save_root(target)


def _drain(directory, session, watermark, deadline):
    with sealed(directory / 'session.sqlite3') as db:
        row = db.execute('SELECT actor, seq, id FROM operations WHERE seq=?', (watermark,)).fetchone()
    last = dict(zip(('actor_id', 'op_seq', 'operation'), row, strict=True)) if row is not None else None
    atomic_sidecar(directory / RUNNER_DIRECTORY / DRAIN_REQUEST,
                   drain_request(session, watermark, last, deadline), durable=True)


class _Cancellation:
    """Latch process cancellation without waiting on a channel lock in a signal handler.

    The supervisor's ownership pipe is the one bound channel from the supervisor: it carries exactly the
    admission token line once, then only EOF. EOF (or anything else) cancels custody; admission is the
    token arriving on that pipe, never a file another process could write."""

    def __init__(self, owner, supervisor_fd: int | None, admission_token: str | None = None):
        self.owner = owner
        self.supervisor_fd = supervisor_fd
        self.stopped = threading.Event()
        self.admitted = threading.Event()
        self._admission = (admission_token + '\n').encode() if admission_token else None
        self._received = b''
        self._causes: dict[str, str] = {}

    def reason(self) -> str | None:
        # After admission nothing but EOF is sent, so a readable ownership pipe fences even if
        # the waiter has not run yet. The same latch arbitrates EOF and operator signals.
        if (self.supervisor_fd is not None and self.admitted.is_set()
                and select.select([self.supervisor_fd], [], [], 0)[0]):
            self._causes.setdefault('stop', 'Campaign supervisor exited')
        return self._causes.get('stop')

    def _ownership(self) -> None:
        """Consume what the supervisor sent: the exact admission line once, otherwise a stop."""
        data = os.read(self.supervisor_fd, 4096)
        if not data:
            self._causes.setdefault('stop', 'Campaign supervisor exited')
        elif (self.admitted.is_set() or self._admission is None
              or not self._admission.startswith(self._received + data)):
            self._causes.setdefault('stop', 'Supervisor ownership channel sent an invalid admission')
        else:
            self._received += data
            if self._received == self._admission:
                self.admitted.set()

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
        while True:
            ready = select.select(watched, [], [])[0]
            if self.supervisor_fd in ready and self._read not in ready:
                self._ownership()
                if 'stop' not in self._causes:
                    continue
            break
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


def _await_admission(stopped: _Cancellation) -> None:
    """Hold Actor 1 until the supervisor sends admission over its ownership pipe; Pause, a signal
    or supervisor EOF can win first."""
    while not stopped.is_set():
        if stopped.admitted.wait(ADMISSION_POLL_SECONDS) and not stopped.is_set():
            return
    raise ValueError('Cancelled before actor admission')


def ownership_pipe(fd: object) -> int:
    """The supervisor's ownership channel must be an open pipe, not an arbitrary descriptor."""
    try:
        if type(fd) is not int or not stat.S_ISFIFO(os.fstat(fd).st_mode):
            raise ValueError
    except (OSError, ValueError):
        raise ValueError('Supervised campaign requires the supervisor ownership pipe') from None
    return fd


def run_campaign(directory: Path, *, capabilities: dict, fence_token: str, supervisor_pause_url: str,
                 admission_release_token: str, supervisor_fd: int, root: Path | None = None) -> dict:
    """The custodian half of the one supervised launch transaction (`tools.campaign_supervision`)."""
    directory = directory.resolve(strict=True)
    effective_root = ROOT if root is None else root.resolve(strict=True)
    manifest_sha = file_sha256(directory / 'manifest.json')
    profile, route, target = preflight(directory, root=root)
    config = read_lineage_config(profile, root=root)
    session = profile['session']
    if set(capabilities) != {'player'}:
        raise ValueError('Campaign lacks the selected broker capability')
    if (not fence_token or not supervisor_pause_url or not isinstance(admission_release_token, str)
            or len(admission_release_token) != 64 or not is_hex64(admission_release_token)):
        raise ValueError('Supervised campaign requires Pause and admission release credentials')
    ownership_pipe(supervisor_fd)
    for capability in capabilities.values():
        validate_broker_url(capability)
    if file_sha256(directory / 'manifest.json') != manifest_sha:
        raise ValueError('Manifest changed after preflight')
    lineage = Lineage(effective_root / '.runtime', profile['lineage']['key'])
    owner = OwnedTarget(directory, session, {key: target[key] for key in ('argv', 'cwd', 'env')},
                        Path(target['adapter']['path']), Path(target['lock']), storage=profile['storage'])
    runtime = memory = server = server_thread = None
    stopped = _Cancellation(owner, supervisor_fd, admission_release_token)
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

    def capture(cleanup):
        nonlocal save_ref
        if reserved:
            userdir = target_userdir(target)
            save_ref = _save_evidence(directory, userdir)
            native = cleanup.get('native', {}) if isinstance(cleanup, dict) else {}
            normal = (cleanup.get('normal_native_exit_zero') is True and native.get('returncode') == 0
                      and not native.get('signals'))
            closeout_takeover_free = getattr(owner, 'native_closeout_takeover_free', False) is True
            if normal and closeout_takeover_free and not stopped.is_set():
                # Best-effort pre-capture of the clean save snapshot while native custody lock is still
                # held so deferred closeout advancement is resilient to post-unlock userdir edits.
                # The receipt-bound save manifest is already sealed above; if snapshot publication hits
                # ENOSPC or permission errors, keep closeout clean so deferred `advance` can still retry.
                try:
                    snapshots = lineage.path / 'save-snapshots'
                    _mkdir(snapshots)
                    sync_directory(lineage.path)
                    save_sha = save_ref['sha256']
                    snap_target = snapshots / save_sha
                    if _present(snap_target):
                        verify_userdir_digest(snap_target, save_sha)
                    else:
                        with staged_userdir(userdir, snapshots / f'.stage-{save_sha}', save_sha) as stage:
                            stage.rename(snap_target)
                    sync_directory(snapshots)
                except Exception as exc:
                    diagnostics['save_snapshot_precapture_error'] = type(exc).__name__
                    print(
                        f'campaign_run: save_snapshot_precapture: {type(exc).__name__}: {str(exc)[:500]}',
                        file=sys.stderr,
                    )

    def close_native():
        cleanup = attempt('native_cleanup', lambda: owner.close(before_unlock=capture))
        if cleanup is None:
            return False
        native = cleanup.get('native', {})
        signals = list(native.get('signals') or ())
        normal = (cleanup['normal_native_exit_zero'] is True and native.get('returncode') == 0
                  and not signals)
        custody.update(native_absence_verified=cleanup['native_absence_verified'],
                       normal_native_exit_zero=normal)
        diagnostics['native_cleanup'] = dict(
            native_returncode=native.get('returncode'),
            native_signals=signals,
            normal_exit_zero_before_forced_signal=native.get('normal_exit_zero_before_forced_signal'),
            process_absent=native.get('process_absent'),
            group_absent=native.get('group_absent'),
            channel_cleanup_error=cleanup.get('channel_cleanup_error'),
            before_unlock_error=cleanup.get('before_unlock_error'),
        )
        takeover_free = owner.native_takeover_free_through_exit is True
        closeout_takeover_free = getattr(owner, 'native_closeout_takeover_free', takeover_free) is True
        diagnostics['native_takeover_free_through_exit'] = takeover_free
        diagnostics['native_closeout_takeover_free'] = closeout_takeover_free
        if 'before_unlock_error' in cleanup:
            custody['save_evidence_error'] = cleanup['before_unlock_error']
        return normal and closeout_takeover_free and not stopped.is_set()

    stopped.start()
    try:
        if stopped.is_set():
            raise ValueError('Cancelled before custody reservation')
        owner.reserve()
        reserved = True
        _require_launch(directory, profile, target, manifest_sha, lineage, effective_root,
                        admission_release_token)
        board_bytes, board = read_board(directory / 'working-state.json')
        if hashlib.sha256(board_bytes).hexdigest() != profile['files']['working-state.json']:
            raise ValueError('Frozen working state digest differs')
        player_path = Path(profile['player_store'])
        player_path.parent.mkdir(parents=True, exist_ok=True)
        memory = Journal(player_path)
        if stopped.is_set():
            raise ValueError('Cancelled before native launch')
        (effective_root / '.runtime' / 'ephemeral/logs').mkdir(parents=True, exist_ok=True)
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
                                  source_index=source_index, board_source_ids=pins['retrievable'])
        server, server_thread = serve(application, profile['port'], operator_stopped=stopped,
                                       fence_token=fence_token, supervisor_pause_url=supervisor_pause_url)
        atomic_sidecar(directory / 'ready.json', runtime.ready(profile['port']), durable=True)
        _await_admission(stopped)
        updates = directory / RUNNER_DIRECTORY / DELIVERED_DIRECTORY if config['live_knowledge_updates'] else None
        driver = run_hosts(directory, profile, route, application, capabilities, stopped, updates,
            native_exit_zero=close_native, board_bytes=board_bytes, lineage=lineage, diagnostics=diagnostics)
        outcome = driver['outcome']
    except (Exception, KeyboardInterrupt) as exc:
        custody['error'] = f'{type(exc).__name__}: {str(exc)[:500]}'
    finally:
        try:
            if runtime is not None:
                attempt('input_fence', lambda: runtime.stop(
                    'Custodian closeout', preserve_automatic=True, cause='custodian_closeout'))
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
                        'terminal_input', lambda: verify_terminal_input_in_store(
                            directory, driver, store_seal['settled_through']))
            if outcome in ADVANCE_ELIGIBLE_OUTCOMES and not (store_seal and save_ref and driver
                    and custody['deciding_hosts_quiescent'] and custody['normal_native_exit_zero']
                    and diagnostics.get('native_closeout_takeover_free') is True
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
                try:
                    first_fence = owner.channel.first_fence() if owner.channel is not None and hasattr(owner.channel, 'first_fence') else None
                    auto_pause_id = (
                        owner.channel.automatic_fence_pause_id()
                        if owner.channel is not None and hasattr(owner.channel, 'automatic_fence_pause_id') else None
                    )
                    if not isinstance(auto_pause_id, str):
                        auto_pause_id = None
                    native_diagnostics = dict(
                        schema=NATIVE_DIAGNOSTICS_SCHEMA,
                        session=session,
                        first_fence=first_fence,
                        automatic_fence_pause_id=auto_pause_id,
                        native_cleanup=diagnostics.get('native_cleanup'),
                        native_takeover_free_through_exit=(
                            diagnostics.get('native_takeover_free_through_exit') is True
                            and non_takeover_fence(first_fence)),
                        # The supervisor can classify any receipt as failed_post_actor.
                        # Capture its tree before releasing custody, regardless of reported outcome.
                        aborted_userdir_sha256=save_ref['sha256'] if save_ref else None,
                    )
                    atomic_sidecar(directory / 'native-diagnostics.json', native_diagnostics, durable=True)
                except Exception as exc:
                    try:
                        print(f'campaign_run: native_diagnostics: {type(exc).__name__}: {str(exc)[:500]}', file=sys.stderr)
                    except Exception:
                        pass
        finally:
            stopped.close()
    return receipt


def main(argv=None, *, root: Path | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    args = parser.parse_args(argv)
    # Only `tools.campaign_supervision` starts a custodian; every value below comes from it.
    supervisor_fd = int(os.environ['ENACTIVE_SUPERVISOR_FD'])
    os.set_inheritable(supervisor_fd, False)
    try:
        receipt = run_campaign(args.run, capabilities=json.loads(os.environ['ENACTIVE_CAMPAIGN_CAPABILITIES']),
            fence_token=os.environ['ENACTIVE_FENCE_TOKEN'], supervisor_pause_url=os.environ['ENACTIVE_PAUSE_URL'],
            admission_release_token=os.environ['ENACTIVE_ADMISSION_RELEASE_TOKEN'],
            supervisor_fd=supervisor_fd, root=root)
    finally:
        os.close(supervisor_fd)
    print(json.dumps(receipt))
    return 0 if receipt['outcome'] in ADVANCE_ELIGIBLE_OUTCOMES else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f'Campaign refused: {type(exc).__name__}: {exc}')
