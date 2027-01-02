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

from .channel import NativeChannel
from .protocol import DEFAULT_STORAGE_POLICY, START_SCHEMA, ControlError, canonical, validate_storage_policy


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

    def wait_target(self) -> None:
        if self.channel is None or self.process is None:
            raise ControlError('Owned target has not started')
        end=time.monotonic()+60
        while time.monotonic()<end:
            if self.process.poll() is not None or self.channel.stopped.is_set() or self.channel.fault:
                raise ControlError('Owned native launch exited or refused control')
            target=self.channel.target()
            if target and target['window_id']>0:
                return
            time.sleep(.02)
        raise ControlError('Owned mechanical target did not establish within original launch bound')

    def close(self, before_unlock: Callable[[dict[str, Any]], Any] | None = None) -> dict[str, Any]:
        if self._closed:
            return self.receipt
        self._closed=True
        result=dict(schema='computer-cleanup/1',session=self.session,
                    native_absence_verified=self.process is None,normal_native_exit_zero=False)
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
