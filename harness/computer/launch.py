"""Exact owned target/process groups and inherited mechanical descriptors."""
from __future__ import annotations

import fcntl
import os
from pathlib import Path
import signal
import socket
import stat
import subprocess
import sys
from tempfile import NamedTemporaryFile
import time
from typing import Any, Callable

from harness.finish_up import sync_directory
from harness.jsonio import strict_loads

from .channel import NativeChannel, non_takeover_fence
from .protocol import DEFAULT_STORAGE_POLICY, START_SCHEMA, ControlError, canonical, validate_storage_policy

NATIVE_DIAGNOSTICS_SCHEMA = 'native-diagnostics/2'
_STAGE_LIMIT = 2 * 1024 * 1024
_STAGE_PREFIX = b'enactive-bridge-stage '
_STAGE_FIELDS = {
    'claim': {'kind', 'rem_ms', 'cont_ms'},
    'emit': {'i', 'n', 'em', 'type', 'clean'},
    'receipt_queued': {'disp', 'em', 'bytes'},
    'receipt_flushed': {'bytes'},
    'fault': {'sending', 'tx_off', 'tx_len'},
}


def _stage_segment(
    path: Path, session: str, *, allowed_pause_id: str | None = None, require_lossless: bool = True,
) -> tuple[int, str, int | None, int | None, int | None, int | None] | None:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('Expected a regular stage segment')
        data = stream.read(_STAGE_LIMIT + 1)
    if not data:
        return None  # The second segment is empty until the first rotation.
    if len(data) > _STAGE_LIMIT or not data.endswith(b'\n'):
        raise ValueError('Truncated or oversized stage segment')
    sequence = None
    last = None
    first_mono: int | None = None
    last_mono: int | None = None
    first_dropped: int | None = None
    last_dropped: int | None = None
    for line in data.split(b'\n')[:-1]:
        if len(line) >= 256 or not line.startswith(_STAGE_PREFIX):
            raise ValueError('Invalid stage line')
        row = strict_loads(line[len(_STAGE_PREFIX):])
        if not isinstance(row, dict) or last in ('rotated', 'shutdown'):
            raise ValueError('Invalid stage chronology')
        event = row.get('ev')
        if sequence is None or event == 'rotated':
            dropped = row.get('dropped')
            valid_dropped = (type(dropped) is int and (dropped == 0 if require_lossless else dropped >= 0))
            if (event != ('segment' if sequence is None else 'rotated')
                    or set(row) != {'ev', 'sequence', 'dropped'}
                    or type(row['sequence']) is not int or row['sequence'] < 0
                    or sequence not in (None, row['sequence'])
                    or not valid_dropped):
                raise ValueError('Invalid or lossy stage marker')
            if last_dropped is not None and dropped < last_dropped:
                raise ValueError('Non-monotonic stage drop counter')
            if first_dropped is None:
                first_dropped = dropped
            last_dropped = dropped
            sequence = row['sequence']
        else:
            if any(type(row.get(key)) is not int or row[key] < 0 for key in ('mono_ms', 'wall_ms')):
                raise ValueError('Missing stage timestamps')
            mono = row['mono_ms']
            if last_mono is not None and mono < last_mono:
                raise ValueError('Non-monotonic stage timestamp')
            if first_mono is None:
                first_mono = mono
            last_mono = mono
            if event == 'shutdown':
                dropped = row.get('dropped')
                valid_dropped = (type(dropped) is int and (dropped == 0 if require_lossless else dropped >= 0))
                if (set(row) != {'ev', 'session', 'takeover', 'gen', 'dropped', 'mono_ms', 'wall_ms'}
                        or row['session'] != session
                        or any(type(row[key]) is not int or row[key] != 0 for key in ('takeover', 'gen'))
                        or not valid_dropped):
                    raise ValueError('Shutdown does not establish a takeover-free session')
                if last_dropped is not None and dropped < last_dropped:
                    raise ValueError('Non-monotonic stage drop counter')
                last_dropped = dropped
            else:
                fields = _STAGE_FIELDS.get(event)
                common = {'ev', 'id', 'mono_ms', 'wall_ms'}
                if event == 'claim' and row.get('stale') is True:
                    common.add('stale')
                allowed_claim = (
                    row.get('kind') in ('observe', 'input')
                    or (row.get('kind') == 'pause' and allowed_pause_id is not None and row.get('id') == allowed_pause_id)
                )
                if (fields is None or set(row) != common | fields
                        or (event == 'claim' and not allowed_claim)):
                    raise ValueError('Unexpected or disqualifying stage event')
                identity = row['id']
                if not (event == 'fault' and identity is None) and (
                        not isinstance(identity, str) or len(identity) != 32
                        or any(char not in '0123456789abcdef' for char in identity)):
                    raise ValueError('Invalid stage request ID')
                if any(type(row[key]) is not (str if key in ('kind', 'disp') else int) for key in fields):
                    raise ValueError('Invalid stage event fields')
        last = event
    return sequence, last, first_mono, last_mono, first_dropped, last_dropped


def _sync_stage_logs(directory: Path) -> bool:
    """Fsync both rotating bridge stage segments and their parent directory before recording proof."""
    try:
        for name in ('bridge-stage-0.log', 'bridge-stage-1.log'):
            fd = os.open(directory / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    return False
                os.fsync(fd)
            finally:
                os.close(fd)
        dir_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
        return True
    except OSError:
        return False


def stage_takeover_free_through_exit(
    directory: Path, session: str, *, allowed_pause_id: str | None = None, require_lossless: bool = True,
) -> bool:
    """Verify the retained stage segments and the native process's final, sticky proof.

    `require_lossless=True` (default, used for aborted-session recovery) demands zero dropped
    best-effort trace rows across every segment; `require_lossless=False` (used for clean
    closeout / Quit-EOF custody attestation) still requires intact segment chronology, zero
    disqualifying retained events, and the sticky in-process shutdown attestation (`takeover=0`,
    `gen=0`, matching `session`)."""
    try:
        first, second = (_stage_segment(directory / f'bridge-stage-{index}.log', session,
                                        allowed_pause_id=allowed_pause_id, require_lossless=require_lossless)
                         for index in range(2))
        if first is not None and first[:2] == (0, 'shutdown') and second is None:
            return True
        if first is None or second is None or first[0] % 2 != 0 or second[0] % 2 != 1:
            return False
        older, newer = sorted((first, second), key=lambda item: item[0])
        if older[3] is not None and newer[2] is not None and newer[2] < older[3]:
            return False
        if older[5] is not None and newer[4] is not None and newer[4] < older[5]:
            return False
        return older[1] == 'rotated' and newer[:2] == (older[0] + 1, 'shutdown')
    except (OSError, ValueError, TypeError):
        return False


def group_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid,0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        # Signal zero may be denied for an existing group. It cannot prove
        # absence; retain the group and let exact cleanup report any denial.
        return True


def close_group(child: subprocess.Popen, *, native: bool = False) -> dict[str, Any]:
    """Close only the process group created with this exact Popen handle."""
    signals=[]
    before=child.poll()
    if native and before is None:
        try:
            child.wait(timeout=1.)
        except subprocess.TimeoutExpired:
            pass
    normal_before_signal=child.poll()==0
    sequence=((signal.SIGTERM,2.),(signal.SIGKILL,2.)) if native else (
        (signal.SIGINT,3.),(signal.SIGTERM,2.),(signal.SIGKILL,2.))
    for sig,seconds in sequence:
        if not group_alive(child.pid):
            break
        try:
            os.killpg(child.pid,sig)
            signals.append(sig.name)
        except ProcessLookupError:
            break
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            child.poll()
            if not group_alive(child.pid):
                break
            time.sleep(.02)
    try:
        child.wait(timeout=.2)
    except subprocess.TimeoutExpired:
        pass
    return dict(pid=child.pid,pgid=child.pid,returncode=child.poll(),signals=signals,
                normal_exit_zero_before_forced_signal=normal_before_signal,
                process_absent=child.poll() is not None,group_absent=not group_alive(child.pid))


class OwnedTarget:
    """Reserve once, then launch once; no adoption from existing files or PIDs."""
    def __init__(self, directory: Path, session: str, target: dict[str, Any], library: Path,
                 shared_lock: Path, storage: dict[str, Any] | None = None) -> None:
        self.directory,self.session,self.target=directory,session,target
        self.library,self.shared_lock=library,shared_lock
        self.storage=validate_storage_policy(DEFAULT_STORAGE_POLICY if storage is None else storage)
        self.lock=None
        self.process: subprocess.Popen | None=None
        self.channel: NativeChannel | None=None
        self.console=None
        self._reserved=False
        self._started=False
        self._closed=False
        self.receipt=None
        self.native_takeover_free_through_exit=False
        self.native_closeout_takeover_free=False

    def reserve(self) -> None:
        if self._reserved or self._started or self._closed:
            raise ControlError('Owned launch is one-shot')
        self.shared_lock.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(self.shared_lock,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_CLOEXEC,0o600)
        self.lock=os.fdopen(fd,'a')
        try:
            if not stat.S_ISREG(os.fstat(self.lock.fileno()).st_mode):
                raise ControlError('Shared lock must be a regular file')
            fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            # The marker survives even a failure before any session DB exists.
            with (self.directory/'started.json').open('x') as stream:
                stream.write(canonical(dict(schema=START_SCHEMA,session=self.session,
                    started_wall=time.time(),seq=0,settled_through=0,storage=self.storage))+'\n')
            self._reserved=True
        except BaseException:
            self.lock.close();self.lock=None
            raise

    def start(self) -> NativeChannel:
        if not self._reserved or self._started or self._closed:
            raise ControlError('Only this reserved fresh owner may launch')
        self._started=True
        parent,child=socket.socketpair()
        base=dict(PATH=os.environ.get('PATH','/usr/bin:/bin'),LANG='en_US.UTF-8')
        base.update(self.target['env'])
        env=dict(base,ENACTIVE_COMPUTER_LIBRARY=str(self.library),DYLD_INSERT_LIBRARIES=str(self.library),
            ENACTIVE_COMPUTER_FD=str(child.fileno()),ENACTIVE_COMPUTER_SESSION=self.session,
            ENACTIVE_COMPUTER_LOCK_FD=str(self.lock.fileno()),ENACTIVE_COMPUTER_LOCK_FILE=str(self.shared_lock))
        stage_fds = []
        try:
            self.console=(self.directory/'native-console.log').open('x')
            for segment in range(2):
                fd = os.open(self.directory / f'bridge-stage-{segment}.log',
                             os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                stage_fds.append(fd)
                env[f'ENACTIVE_COMPUTER_STAGE_FD_{segment}'] = str(fd)
            gate_read, gate_write = os.pipe()
            with os.fdopen(gate_write, 'wb') as gate:
                try:
                    helper = Path(__file__).with_name('launch_gate.py').resolve()
                    self.process = subprocess.Popen([sys.executable, '-I', '-S', str(helper), str(gate_read)],
                        cwd=self.target['cwd'], env={}, stdin=subprocess.DEVNULL,
                        stdout=self.console, stderr=self.console,
                        pass_fds=(self.lock.fileno(), child.fileno(), gate_read, *stage_fds), start_new_session=True)
                finally:
                    os.close(gate_read)
                self._record_process(env)
                self.channel = NativeChannel(parent, self.session, self.process.pid)
                # Closing the pipe before sending the payload cancels the launch.
                gate.write(canonical(dict(argv=self.target['argv'], env=env)).encode('utf-8'))
            return self.channel
        except BaseException:
            if self.channel is None:
                parent.close()
            raise
        finally:
            child.close()
            for fd in stage_fds:
                os.close(fd)

    def _record_process(self, env: dict[str, str]) -> None:
        record = dict(schema='computer-process/1', pid=self.process.pid, pgid=self.process.pid,
                      session=self.session, argv=self.target['argv'], cwd=self.target['cwd'],
                      environment=env, provider_credentials_inherited=False)
        with NamedTemporaryFile(dir=self.directory, prefix='.native-process-') as stream:
            stream.write((canonical(record) + '\n').encode('utf-8'))
            stream.flush()
            os.fsync(stream.fileno())
            os.link(stream.name, self.directory / 'native-process.json')
        sync_directory(self.directory)

    def _stage_log_initialized(self) -> bool:
        path = self.directory / 'bridge-stage-0.log'
        try:
            if path.is_symlink() or not path.is_file():
                return False
            with path.open('rb') as stream:
                line = stream.readline(4096)
        except OSError:
            return False
        if not line.startswith(_STAGE_PREFIX) or not line.endswith(b'\n'):
            return False
        try:
            event = strict_loads(line[len(_STAGE_PREFIX):])
        except (UnicodeDecodeError, ValueError):
            return False
        return (type(event) is dict and event.get('ev') == 'segment'
                and type(event.get('sequence')) is int and event['sequence'] == 0
                and type(event.get('dropped')) is int and event['dropped'] >= 0)

    def wait_target(self) -> None:
        if self.channel is None or self.process is None:
            raise ControlError('Owned target has not started')
        end=time.monotonic()+60
        saw_window = False
        while time.monotonic()<end:
            if self.process.poll() is not None or self.channel.stopped.is_set() or self.channel.fault:
                raise ControlError('Owned native launch exited or refused control')
            target=self.channel.target()
            if target and target['window_id']>0:
                saw_window = True
                if self._stage_log_initialized():
                    return
            time.sleep(.02)
        if saw_window:
            raise ControlError('Owned native bridge did not initialize rotating stage log')
        raise ControlError('Owned mechanical target did not establish within original launch bound')

    def close(self, before_unlock: Callable[[dict[str, Any]], Any] | None = None) -> dict[str, Any]:
        if self._closed:
            return self.receipt
        self._closed=True
        result=dict(schema='computer-cleanup/1',session=self.session,
                    native_absence_verified=self.process is None,normal_native_exit_zero=False)
        self.native_takeover_free_through_exit=False
        self.native_closeout_takeover_free=False
        try:
            if self.channel is not None:
                try:
                    self.channel.close()
                except Exception as exc:
                    result['channel_cleanup_error']=type(exc).__name__
            if self.process is not None:
                cleanup=close_group(self.process,native=True)
                result['native']=cleanup
                result['native_absence_verified']=cleanup['process_absent'] and cleanup['group_absent']
                result['normal_native_exit_zero']=cleanup['normal_exit_zero_before_forced_signal']
                auto_pause_id = None
                if self.channel is not None and hasattr(self.channel, 'automatic_fence_pause_id'):
                    candidate = self.channel.automatic_fence_pause_id()
                    if isinstance(candidate, str):
                        auto_pause_id = candidate
                base_ok = (
                    result['native_absence_verified'] and self.channel is not None
                    and 'channel_cleanup_error' not in result
                    and non_takeover_fence(self.channel.first_fence())
                    and _sync_stage_logs(self.directory)
                )
                self.native_closeout_takeover_free = (
                    base_ok and stage_takeover_free_through_exit(
                        self.directory, self.session, allowed_pause_id=auto_pause_id, require_lossless=False))
                self.native_takeover_free_through_exit = (
                    self.native_closeout_takeover_free and stage_takeover_free_through_exit(
                        self.directory, self.session, allowed_pause_id=auto_pause_id, require_lossless=True))
        finally:
            try:
                if self.console is not None:
                    self.console.close()
                if before_unlock is not None and self.lock is not None and result['native_absence_verified']:
                    try:
                        before_unlock(result)
                    except Exception as exc:
                        result['before_unlock_error']=type(exc).__name__
            finally:
                if self.lock is not None:
                    # Close this reference, never unlock the child's shared lock.
                    self.lock.close()
                self.receipt=result
        return result
