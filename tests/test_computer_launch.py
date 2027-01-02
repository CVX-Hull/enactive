"""Owned process cleanup and one-shot reservation; no game qualification."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
from unittest.mock import Mock, patch

import pytest

from harness.computer import launch
from harness.computer.launch import OwnedTarget, close_group
from harness.computer.protocol import DEFAULT_STORAGE_POLICY, ControlError, read_json


def owner(path):
    path.mkdir()
    return OwnedTarget(path, 'a'*32, dict(argv=[sys.executable, '-c', 'pass'],
        cwd=str(path), env={}), path/'bridge.dylib', path.parent/'shared.lock')


def write_stage_segment(path, *events):
    path.write_bytes(b''.join(b'enactive-bridge-stage ' + json.dumps(event, separators=(',', ':')).encode() + b'\n'
                              for event in events))


@pytest.mark.parametrize('fault', [None, 'unreaped', 'missing-shutdown', 'missing-segment', 'truncated',
                                   'drops', 'takeover', 'pause', 'unknown-fence', 'replaced-session'])
def test_close_requires_reaped_child_and_lossless_native_shutdown(tmp_path, monkeypatch, fault):
    selected = owner(tmp_path / 'launch')
    selected.reserve()
    selected.process = Mock()
    selected.channel = Mock()
    selected.channel.first_fence.return_value = dict(
        cause='other' if fault == 'unknown-fence' else 'receipt_timeout',
        reason='Receipt deadline expired',
        requested_wall=1700000000.0,
        requested_monotonic=10.0,
    )
    absent = fault != 'unreaped'
    monkeypatch.setattr(launch, 'close_group', lambda *_, **__: dict(
        process_absent=absent, group_absent=absent, normal_exit_zero_before_forced_signal=False))
    # Exercise rotation too. The sticky shutdown event covers overwritten segments.
    older = selected.directory / 'bridge-stage-1.log'
    newer = selected.directory / 'bridge-stage-0.log'
    write_stage_segment(older, dict(ev='segment', sequence=3, dropped=0),
                        dict(ev='rotated', sequence=3, dropped=int(fault == 'drops')))
    events = [dict(ev='segment', sequence=4, dropped=0),
              dict(ev='claim', id='1' * 32, kind='pause' if fault == 'pause' else 'input',
                   rem_ms=200, cont_ms=400, mono_ms=1, wall_ms=2),
              dict(ev='receipt_queued', id='1' * 32, disp='delivered', em=1, bytes=50, mono_ms=2, wall_ms=3)]
    if fault == 'takeover':
        events.append(dict(ev='takeover', id=None, gen=1, cause='input', mono_ms=3, wall_ms=4))
    if fault != 'missing-shutdown':
        events.append(dict(ev='shutdown', session='b' * 32 if fault == 'replaced-session' else selected.session,
                           takeover=0, gen=0, dropped=0, mono_ms=4, wall_ms=5))
    write_stage_segment(newer, *events)
    if fault == 'truncated':
        newer.write_bytes(newer.read_bytes()[:-1])
    if fault == 'missing-segment':
        older.unlink()
    receipt = selected.close()
    assert 'native_takeover_free_through_exit' not in receipt
    assert selected.native_takeover_free_through_exit is (fault is None)


def test_marker_precedes_launch_and_cannot_be_reopened(tmp_path):
    first=owner(tmp_path/'first')
    first.reserve()
    marker = read_json(first.directory / 'started.json')
    assert marker['schema'] == 'computer-start/2'
    assert marker['seq'] == marker['settled_through'] == 0
    assert marker['storage'] == DEFAULT_STORAGE_POLICY
    assert 'deadline_monotonic' not in marker
    assert not (first.directory/'session.sqlite3').exists()
    second=owner(tmp_path/'second')
    try:
        with pytest.raises(BlockingIOError):second.reserve()
        assert not (second.directory/'started.json').exists()
    finally:first.close();second.close()
    reopened=OwnedTarget(first.directory, 'b'*32, first.target, first.library,
        first.shared_lock)
    with pytest.raises(FileExistsError):reopened.reserve()
    assert reopened.process is None
    reopened.close()
    with pytest.raises(ControlError):first.reserve()


def test_prelaunch_failure_closes_socket_and_keeps_original_marker(tmp_path):
    selected=owner(tmp_path/'failed');selected.reserve()
    captured={}
    def fail(*args, **kwargs):
        captured.update(kwargs)
        # Actual inherited descriptors exist at the one launch boundary.
        assert all(os.fstat(fd) for fd in kwargs['pass_fds'])
        raise OSError('fixture launch failure')
    try:
        with patch.dict(os.environ, {'OPENROUTER_API_KEY':'fixture-secret','UNRELATED_SECRET':'fixture-secret'}):
            with patch('harness.computer.launch.subprocess.Popen', side_effect=fail):
                with pytest.raises(OSError):selected.start()
        assert not any('SECRET' in key or 'API_KEY' in key for key in captured['env'])
        assert captured['start_new_session'] is True and len(captured['pass_fds']) == 5
        for fd in captured['pass_fds'][1:]:
            with pytest.raises(OSError):
                os.fstat(fd)
        with pytest.raises(ControlError):selected.start()
    finally:selected.close()
    assert (selected.directory/'started.json').is_file()
    with selected.shared_lock.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)


@pytest.mark.parametrize('sync_target', ['marker-file', 'marker-directory'])
def test_marker_sync_failure_cancels_exec_and_releases_lock(tmp_path, monkeypatch, sync_target):
    selected = owner(tmp_path / 'failed')
    selected.target['argv'] = [sys.executable, '-c', "open('target-ran', 'x').close()"]
    selected.reserve()

    def fail_sync(_):
        raise OSError('injected marker sync failure')

    if sync_target == 'marker-file':
        monkeypatch.setattr(launch.os, 'fsync', fail_sync)
    else:
        monkeypatch.setattr(launch, 'sync_directory', fail_sync)
    try:
        with pytest.raises(OSError, match='injected marker sync failure'):
            selected.start()
        assert selected.process.wait(timeout=5) == 3
        assert not (selected.directory / 'target-ran').exists()
        assert (selected.directory / 'native-process.json').exists() == (sync_target == 'marker-directory')
    finally:
        receipt = selected.close()
        assert receipt['native_absence_verified']
        assert not receipt['normal_native_exit_zero']
    with selected.shared_lock.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)


def test_gate_execs_in_recorded_group_with_exact_target_environment(tmp_path, monkeypatch):
    selected = owner(tmp_path / 'normal')
    if sys.platform == 'darwin':
        # Use an already-loaded system library so dyld can honor the test environment.
        selected.library = Path('/usr/lib/libSystem.B.dylib')
    selected.target['argv'] = [sys.executable, '-c', r"""
import fcntl, json, os, stat
with open('native-process.json') as marker:
    record = json.load(marker)
assert record['pid'] == os.getpid() == os.getsid(0)
assert record['pgid'] == os.getpgrp()
assert os.path.exists('marker-directory-synced')
for key, value in record['environment'].items():
    assert os.environ.get(key) == value, key
assert os.environ['FIXTURE_TARGET'] == 'exact target value'
assert 'OPENROUTER_API_KEY' not in os.environ
assert stat.S_ISREG(os.fstat(int(os.environ['ENACTIVE_COMPUTER_LOCK_FD'])).st_mode)
assert stat.S_ISSOCK(os.fstat(int(os.environ['ENACTIVE_COMPUTER_FD'])).st_mode)
for segment in range(2):
    fd = int(os.environ[f'ENACTIVE_COMPUTER_STAGE_FD_{segment}'])
    info = os.fstat(fd)
    assert stat.S_ISREG(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o600
    assert not fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_APPEND
    assert os.path.samestat(info, os.stat(f'bridge-stage-{segment}.log'))
    os.write(fd, f'fixture segment {segment}\n'.encode())
"""]
    selected.target['env']['FIXTURE_TARGET'] = 'exact target value'
    monkeypatch.setenv('OPENROUTER_API_KEY', 'fixture-secret')
    popen, sync_directory = launch.subprocess.Popen, launch.sync_directory

    def spawn(*args, **kwargs):
        assert 'DYLD_INSERT_LIBRARIES' not in kwargs['env']
        assert 'FIXTURE_TARGET' not in kwargs['env']
        return popen(*args, **kwargs)

    def sync_marker(path):
        assert path == selected.directory
        sync_directory(path)
        (path / 'marker-directory-synced').touch()

    monkeypatch.setattr(launch.subprocess, 'Popen', spawn)
    monkeypatch.setattr(launch, 'sync_directory', sync_marker)
    selected.reserve()
    try:
        channel = selected.start()
        assert selected.process.wait(timeout=5) == 0, (selected.directory / 'native-console.log').read_text()
        marker = read_json(selected.directory / 'native-process.json')
        assert marker['pid'] == marker['pgid'] == selected.process.pid == channel.pid
        assert marker['environment']['DYLD_INSERT_LIBRARIES'] == str(selected.library)
        for segment in range(2):
            assert (selected.directory / f'bridge-stage-{segment}.log').read_text() == f'fixture segment {segment}\n'
    finally:
        selected.close()


def test_normal_exit_is_distinct_from_forced_owned_cleanup(tmp_path):
    normal=subprocess.Popen([sys.executable,'-c','pass'],start_new_session=True)
    normal.wait(timeout=5)
    receipt=close_group(normal,native=True)
    assert receipt['normal_exit_zero_before_forced_signal'] and receipt['signals']==[]
    live=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'],start_new_session=True)
    try:
        receipt=close_group(live,native=True)
        assert receipt['process_absent'] and receipt['group_absent']
        assert receipt['signals'] and not receipt['normal_exit_zero_before_forced_signal']
    finally:
        if live.poll() is None:live.kill();live.wait(timeout=5)


def test_stage_takeover_free_allows_wire_pause_claim_and_rejects_takeover(tmp_path):
    session = 'a' * 32
    req_id = 'b' * 32
    (tmp_path / 'bridge-stage-0.log').write_text(
        'enactive-bridge-stage {"ev":"segment","sequence":0,"dropped":0}\n'
        f'enactive-bridge-stage {{"ev":"claim","id":"{req_id}","kind":"pause","rem_ms":5000,"cont_ms":15000,"mono_ms":10,"wall_ms":20}}\n'
        f'enactive-bridge-stage {{"ev":"shutdown","session":"{session}","takeover":0,"gen":0,"dropped":0,"mono_ms":30,"wall_ms":40}}\n',
        encoding='utf-8',
    )
    (tmp_path / 'bridge-stage-1.log').write_text('', encoding='utf-8')
    # Unexpected or operator pause claim (not matching automatic fence ID) is rejected.
    assert launch.stage_takeover_free_through_exit(tmp_path, session) is False
    assert launch.stage_takeover_free_through_exit(tmp_path, session, allowed_pause_id='c' * 32) is False
    # Exact automatic receipt-timeout fence pause ID is accepted when shutdown proves takeover=0.
    assert launch.stage_takeover_free_through_exit(tmp_path, session, allowed_pause_id=req_id) is True

    (tmp_path / 'bridge-stage-0.log').write_text(
        'enactive-bridge-stage {"ev":"segment","sequence":0,"dropped":0}\n'
        f'enactive-bridge-stage {{"ev":"takeover","id":"{req_id}","gen":1,"cause":"input","mono_ms":15,"wall_ms":25}}\n'
        f'enactive-bridge-stage {{"ev":"shutdown","session":"{session}","takeover":1,"gen":1,"dropped":0,"mono_ms":30,"wall_ms":40}}\n',
        encoding='utf-8',
    )
    assert launch.stage_takeover_free_through_exit(tmp_path, session, allowed_pause_id=req_id) is False


def test_sync_stage_logs_rejects_fifo_without_blocking(tmp_path):
    os.mkfifo(tmp_path / 'bridge-stage-0.log')
    (tmp_path / 'bridge-stage-1.log').write_text('', encoding='utf-8')
    assert launch._sync_stage_logs(tmp_path) is False


def test_custodian_closeout_preserves_automatic_fence_pause_but_operator_pause_does_not():
    import socket
    from harness.computer.channel import NativeChannel

    def make_channel(cancel=lambda: None):
        left, right = socket.socketpair()
        channel = NativeChannel(left, 'a' * 32, 12345)
        channel.cancel_reason = cancel
        return channel, left, right

    # 1. Automatic fence latched first, then custodian closeout wins the send lock.
    ch, left, right = make_channel()
    try:
        ch._latch_stop('Native receive failed: broken pipe', cause='fault')
        ch.stop('Custodian closeout', preserve_automatic=True)
        pause_id = ch.automatic_fence_pause_id()
        assert pause_id is not None and len(pause_id) == 32
    finally:
        left.close()
        right.close()

    # 2. Operator Pause after an automatic fence must NOT be attributed as automatic.
    ch2, left2, right2 = make_channel()
    try:
        ch2._latch_stop('Native receive failed: broken pipe', cause='fault')
        ch2.stop('Operator Pause')
        assert ch2.automatic_fence_pause_id() is None
    finally:
        left2.close()
        right2.close()

    # 3. Custodian closeout when cancellation is active must NOT be attributed as automatic.
    ch3, left3, right3 = make_channel(cancel=lambda: 'Operator Pause')
    try:
        ch3._latch_stop('Native receive failed: broken pipe', cause='fault')
        ch3.stop('Custodian closeout', preserve_automatic=True)
        assert ch3.automatic_fence_pause_id() is None
    finally:
        left3.close()
        right3.close()


@pytest.mark.parametrize('has_segment', [True, False])
def test_wait_target_requires_current_bridge_stage_log_header(tmp_path, monkeypatch, has_segment):
    import threading
    from unittest.mock import MagicMock

    selected = owner(tmp_path / 'run')
    selected.process = MagicMock()
    selected.process.poll.return_value = None
    selected.channel = MagicMock()
    selected.channel.stopped = threading.Event()
    selected.channel.fault = None
    selected.channel.target.return_value = dict(window_id=7, paused=False)
    stage0 = selected.directory / 'bridge-stage-0.log'
    if has_segment:
        write_stage_segment(stage0, dict(ev='segment', sequence=0, dropped=0))
    else:
        stage0.write_bytes(b'')
    clock = [0.0]

    def fake_monotonic():
        clock[0] += 35.0
        return clock[0]

    monkeypatch.setattr(launch.time, 'monotonic', fake_monotonic)
    monkeypatch.setattr(launch.time, 'sleep', lambda _s: None)
    if has_segment:
        selected.wait_target()
    else:
        with pytest.raises(ControlError, match='rotating stage log'):
            selected.wait_target()
