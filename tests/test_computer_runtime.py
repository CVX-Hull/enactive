"""SQLite/control integration fixtures; these are not game/native qualification."""
import hashlib
import io
import json
import threading
import time
from unittest.mock import patch

from PIL import Image
import pytest

from harness.computer.protocol import ControlError, NoDispatch
from harness.computer.runtime import ComputerRuntime


def counts(store):
    with store.lock:
        operations = store.connection.execute('SELECT input_json FROM operations').fetchall()
        frames, size = store.connection.execute('SELECT count(*), coalesce(sum(bytes), 0) FROM sources').fetchone()
    inputs = sum(action['type'] != 'wait' for (actions,) in operations for action in (json.loads(actions) or []))
    return dict(inputs=inputs, requests=len(operations), frames=frames, frame_bytes=size)


class Process:
    pid = 123

    def poll(self):
        return None


class Channel:
    """Explicit receiver double; real SDL behavior has a separate native lane."""
    def __init__(self):
        self.stopped = threading.Event()
        self.stop_started_wall = None
        self.stop_reason = None
        self.fault = None
        self.calls = []
        self.id_counter = 0
        self.capture = 1
        self.unknown = False
        self.late = {}
        self.pending = {}
        self.times = {}
        self.before_request = None
        image = Image.new('RGB', (4, 4), 'red')
        out = io.BytesIO(); image.save(out, format='PNG'); self.png = out.getvalue()

    def target(self):
        return dict(window_id=1, paused=self.stopped.is_set())

    def stop(self, reason, *, automatic=False, preserve_automatic=False, cause='other'):
        if self.stop_started_wall is None:
            self.stop_started_wall,self.stop_reason=time.time(),reason
        self.stopped.set()
        return dict(stop_requested=True, native_pause_confirmed=False, reason=reason)

    def stop_status(self):
        return dict(stop_requested=self.stopped.is_set(), native_pause_confirmed=False)

    def stop_origin(self):
        return dict(requested_wall=self.stop_started_wall,reason=self.stop_reason)

    def allocate_id(self):
        self.id_counter += 1
        return f'{self.id_counter:032x}'

    def send_prepared(self, identity, kind, value, deadline):
        if self.before_request:
            self.before_request()
        self.calls.append((kind, value, deadline, identity))
        self.times[identity] = dict(receipt_received_wall=time.time(),receipt_received_monotonic=time.monotonic())
        if self.unknown:
            self.stopped.set()
            return dict(schema='computer-transport/2', id=identity, session='a'*32,
                disposition='unknown', emitted_events=None, reason='lost original receipt', frame=None), None
        frame = None
        if kind == 'observe':
            frame = dict(name=f'frame-{self.capture}.png', capture_id=self.capture, presented_ms=1000,
                width=4, height=4, window_width=4, window_height=4, viewport=[0, 0, 4, 4])
        value = dict(schema='computer-receipt/2', id=identity, session='a'*32,
            disposition='delivered', emitted_events=2 if kind == 'input' else 0,
            reason='delivered only', frame=frame), self.png if frame else None
        self.pending[identity] = value
        return value

    def timing(self, identity):
        return self.times.get(identity,{}).copy()

    def release(self, identity):
        self.late.pop(identity, None)
        self.pending.pop(identity,None)

    def collect(self, identity):
        return self.late.get(identity) or self.pending.get(identity)

    def close(self):
        self.stop('closed')


def make_runtime(tmp_path, **kwargs):
    channel = Channel()
    runtime = ComputerRuntime(tmp_path, 'a'*32, channel, Process(), **kwargs)
    actor = runtime.add_actor()
    assert actor['actor_id'] == 'actor-1'
    return runtime, channel, actor


def key(value='x'):
    return dict(type='key', key=value, modifiers=[])


def test_sealed_actor_stop_bypasses_quiescence_database_wait(tmp_path):
    runtime,channel,actor=make_runtime(tmp_path)
    identity='f'*32
    runtime.seal_actor(actor['actor_id'],identity,'e'*32,'d'*64)
    entered=threading.Event();errors=[]
    original=runtime.store.set_actor_stage
    def write(*args):entered.set();return original(*args)
    def confirm():
        try:runtime.confirm_quiescent(actor['actor_id'],identity,host_quiescent=True)
        except ControlError as exc:errors.append(exc)
    try:
        with patch.object(runtime.store,'set_actor_stage',side_effect=write):
            with runtime.store.lock:
                thread=threading.Thread(target=confirm);thread.start()
                assert entered.wait(1)
                started=time.monotonic()
                assert runtime.stop_actor(actor['token'],'Cancelled during quiescence')['stop_requested']
                assert channel.stopped.is_set() and time.monotonic()-started<.25
            thread.join(2)
        assert not thread.is_alive() and errors
        with pytest.raises(ControlError):runtime.add_actor()
    finally:runtime.close()


def test_original_id_duplicate_collects_without_charging_or_redispatch(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        identity = 'b'*32
        first, png = runtime.input(actor['actor_id'], [key()], operation_id=identity)
        assert first['status'] == 'completed' and png == channel.png
        count = len(channel.calls)
        input_count = counts(runtime.store)['inputs']
        second, png2 = runtime.input(actor['actor_id'], [key('z')], operation_id=identity)
        assert second == first and png2 == png
        assert len(channel.calls) == count
        assert counts(runtime.store)['inputs'] == input_count
        assert runtime.store.connection.execute('PRAGMA foreign_keys').fetchone()[0] == 1
    finally:
        runtime.close()


def test_each_receipt_precedes_next_input_and_unchanged_images_do_not_veto_keys(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        def prior_results_retained():
            rows = runtime.store.connection.execute('SELECT receipt FROM native_intents ORDER BY rowid').fetchall()
            assert all(r[0] is not None for r in rows[:-1])
        channel.before_request = prior_results_retained
        first, _ = runtime.observe(actor['actor_id'])
        second, _ = runtime.input(actor['actor_id'], [key(), key('y')])
        assert first['source']['source_id'] == second['source']['source_id']
        assert len([r for r in channel.calls if r[0] == 'input']) == 2
        assert counts(runtime.store)['frames'] == 1
    finally:
        runtime.close()


def test_complete_validation_precedes_all_events_with_no_session_caps(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        with pytest.raises(ControlError):
            runtime.input(actor['actor_id'], [key(), {'type':'key','key':'bad'}])
        assert channel.calls == []
        assert counts(runtime.store)['inputs'] == 0
        for _ in range(35):
            operation, png = runtime.input(actor['actor_id'], [key()])
            assert operation['schema'] == 'computer-operation/3'
            assert operation['status'] == 'completed' and png == channel.png
        assert counts(runtime.store)['inputs'] == 35
        assert operation['seq'] == operation['settled_through'] == 35
        assert 'remaining' not in operation and 'deadline_monotonic' not in operation
    finally:
        runtime.close()


def test_pointer_requires_actor_issued_source_and_original_geometry(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        click = dict(type='click', x=1, y=2, button='left')
        with pytest.raises(ControlError):
            runtime.input(actor['actor_id'], [click], source_id='not-issued')
        source, _ = runtime.observe(actor['actor_id'])
        runtime.input(actor['actor_id'], [click], source_id=source['source']['source_id'])
        assert channel.calls[-2][1]['geometry']['viewport'] == [0, 0, 4, 4]
        with pytest.raises(ControlError):
            runtime.input(actor['actor_id'], [dict(click,x=4)], source_id=source['source']['source_id'])
    finally:
        runtime.close()


def test_unknown_is_charged_late_collection_cannot_replay_or_restore(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        channel.unknown = True
        result, _ = runtime.input(actor['actor_id'], [key()])
        assert result['status'] == 'unknown' and counts(runtime.store)['inputs'] == 1
        identity = result['receipts'][0]['id']
        channel.late[identity] = (dict(schema='computer-receipt/2', id=identity, session='a'*32,
            disposition='delivered', emitted_events=2, reason='late original', frame=None), None)
        collected, _ = runtime.result(actor['actor_id'], result['operation_id'])
        assert collected['status'] == 'unknown'
        assert [r['schema'] for r in collected['receipts']] == ['computer-transport/2','computer-receipt/2']
        with pytest.raises(ControlError):
            runtime.input(actor['actor_id'], [key()])
        assert len(channel.calls) == 1
    finally:
        runtime.close()


def test_delivered_prefix_then_native_rejection_is_partial_and_fences_input(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        original = channel.send_prepared
        def reject_second_input(identity, kind, value, deadline):
            if kind == 'input' and sum(call[0] == 'input' for call in channel.calls) == 1:
                channel.calls.append((kind, value, deadline, identity))
                return dict(schema='computer-receipt/2', id=identity, session='a'*32,
                    disposition='rejected', emitted_events=0, reason='native rejected', frame=None), None
            return original(identity, kind, value, deadline)
        channel.send_prepared = reject_second_input
        result, _ = runtime.input(actor['actor_id'], [key(), key('y'), key('z')])
        assert result['status'] == 'partial'
        assert result['delivery'] == dict(actions=3, delivered=1, remaining='refused', reason='native rejected')
        assert channel.stopped.is_set() and 'partial' in channel.stop_reason
        calls = len(channel.calls)
        with pytest.raises(ControlError, match='fenced'):
            runtime.input(actor['actor_id'], [key()])
        assert len(channel.calls) == calls
        assert not runtime.lease_healthy()
    finally:
        runtime.close()


def test_refusal_before_any_delivery_keeps_custody_open(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        original = channel.send_prepared
        def reject_first(identity, kind, value, deadline):
            if kind == 'input' and not any(call[0] == 'input' for call in channel.calls):
                channel.calls.append((kind, value, deadline, identity))
                return dict(schema='computer-receipt/2', id=identity, session='a'*32,
                    disposition='rejected', emitted_events=0, reason='native rejected', frame=None), None
            return original(identity, kind, value, deadline)
        channel.send_prepared = reject_first
        result, _ = runtime.input(actor['actor_id'], [key(), key('y')])
        assert result['status'] == 'refused' and not channel.stopped.is_set()
        assert runtime.input(actor['actor_id'], [key()])[0]['status'] == 'completed'
    finally:
        runtime.close()


def test_handoff_changes_only_custody_and_keeps_original_resources(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        first, _ = runtime.observe(actor['actor_id'])
        count = counts(runtime.store)['requests']
        sealed = runtime.seal_actor(actor['actor_id'], 'b'*32, 'c'*32, 'd'*64)
        assert sealed['handoff']['grants_authority'] is False
        assert runtime.authorize(actor['token']) == actor['actor_id']
        with pytest.raises(ControlError):
            runtime.authorize(actor['token'], write=True)
        with pytest.raises(ControlError):
            runtime.add_actor()
        runtime.confirm_quiescent(actor['actor_id'], sealed['operation_id'], host_quiescent=True)
        successor = runtime.add_actor()
        assert counts(runtime.store)['requests'] == count + 1
        assert successor['actor_id'] == 'actor-2' and not channel.stopped.is_set()
        assert runtime.result(actor['actor_id'], first['operation_id'])[0] == dict(first, settled_through=2)
        with pytest.raises(ControlError):
            runtime.input(actor['actor_id'], [key()])
        with pytest.raises(ControlError):
            runtime.input(successor['actor_id'], [dict(type='click', x=1,y=1,button='left')],
                          source_id=first['source']['source_id'])
    finally:
        runtime.close()


def test_pause_and_smaller_deadline_cannot_become_handoff_or_renewal(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        limit = time.monotonic() + .5
        result, _ = runtime.observe(actor['actor_id'], deadline_monotonic=limit)
        assert channel.calls[0][2] == limit and 'deadline_monotonic' not in result
        runtime.stop('user')
        with pytest.raises(ControlError):
            runtime.seal_actor(actor['actor_id'], 'b'*32, 'c'*32, 'd'*64)
        with pytest.raises(ControlError):
            runtime.observe(actor['actor_id'])
    finally:
        runtime.close()


def test_current_source_corruption_stops_input_without_inventing_success(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        result, _ = runtime.observe(actor['actor_id'])
        metadata = result['source']
        assert metadata['sha256'] == hashlib.sha256(channel.png).hexdigest()
        (tmp_path/'sources'/f"{metadata['source_id']}.png").write_bytes(b'corrupt')
        with pytest.raises(ControlError):
            runtime.source(metadata['source_id'])
        assert channel.stopped.is_set()
    finally:
        runtime.close()


def test_failed_png_publication_keeps_ids_receipts_and_original_receive_time(tmp_path,monkeypatch):
    runtime,channel,actor=make_runtime(tmp_path)
    original=runtime._capture
    try:
        def fail(*args):
            raise OSError('controlled source publication failure')
        monkeypatch.setattr(runtime,'_capture',fail)
        first,_=runtime.input(actor['actor_id'],[key()])
        # The key was delivered; only the post-input observation is unresolved, and it never undoes delivery.
        assert first['status']=='completed'
        assert first['delivery']==dict(actions=1,delivered=1,remaining='none',reason=None)
        assert first['observation']['status']=='unresolved'
        assert len(first['receipts'])==2
        assert all(r['schema']=='computer-receipt/2' for r in first['receipts'])
        capture_id=channel.calls[-1][3]
        received=channel.timing(capture_id)['receipt_received_wall']
        monkeypatch.setattr(runtime,'_capture',original)
        collected,png=runtime.result(actor['actor_id'],first['operation_id'])
        assert len(channel.calls)==2 and png==channel.png
        assert len(collected['receipts'])==2 and collected['status']=='completed'
        assert collected['source']['received_wall']==received
        assert channel.stopped.is_set()
        with pytest.raises(ControlError):
            runtime.input(actor['actor_id'],[key()])
    finally:
        runtime.close()


def test_corrupt_pointer_source_refuses_before_any_new_effect(tmp_path):
    runtime,channel,actor=make_runtime(tmp_path)
    try:
        frame,_=runtime.observe(actor['actor_id'])
        source_id=frame['source']['source_id']
        (tmp_path/'sources'/f'{source_id}.png').write_bytes(b'corrupt')
        before=len(channel.calls)
        with pytest.raises(ControlError):
            runtime.input(actor['actor_id'],[dict(type='click',x=1,y=1,button='left')],source_id=source_id)
        assert len(channel.calls)==before and channel.stopped.is_set()
    finally:
        runtime.close()


class Clock:
    """Controlled monotonic source; sleeping advances it so waits never block."""
    def __init__(self):
        self.now = time.monotonic()

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds

    def time(self):
        return time.time()


@pytest.fixture
def clock(monkeypatch):
    value = Clock()
    monkeypatch.setattr('harness.computer.runtime.time', value)
    return value


def wait(seconds):
    return dict(type='wait', seconds=seconds)


def test_deadline_already_passed_refuses_without_dispatch(tmp_path, clock):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        with pytest.raises(NoDispatch, match='deadline expired before dispatch'):
            runtime.input(actor['actor_id'], [key()], deadline_monotonic=clock.now - 1)
        assert channel.calls == []
        assert counts(runtime.store)['inputs'] == 0
        assert runtime.status()['last_operation'] is None
        assert not channel.stopped.is_set()
    finally:
        runtime.close()


def test_operation_starting_inside_collection_margin_refuses_without_dispatch(tmp_path, clock):
    """#396 review: no fence and no empty 'completed' when nothing can be published."""
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        with pytest.raises(NoDispatch, match='deadline expired before dispatch'):
            runtime.input(actor['actor_id'], [key()], deadline_monotonic=clock.now + .2)
        with pytest.raises(ControlError, match='deadline expired before dispatch'):
            runtime.observe(actor['actor_id'], deadline_monotonic=clock.now + .2)
        assert channel.calls == [] and not channel.stopped.is_set()
        assert runtime.status()['last_operation'] is None
        later, _ = runtime.input(actor['actor_id'], [key()])
        assert later['status'] == 'completed'
    finally:
        runtime.close()


def test_wait_that_does_not_fit_deadline_is_partial_and_fences_input(tmp_path, clock):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        result, png = runtime.input(actor['actor_id'], [key(), wait(2), key('y')],
                                    deadline_monotonic=clock.now + 1)
        assert result['status'] == 'partial' and 'Wait does not fit' in result['reason']
        assert png is None and result['source'] is None
        assert [c[0] for c in channel.calls] == ['input']
        assert [r['schema'] for r in result['receipts']] == ['computer-receipt/2']
        assert channel.stopped.is_set()
        with pytest.raises(ControlError, match='fenced'):
            runtime.input(actor['actor_id'], [key()])
        with pytest.raises(ControlError):
            runtime.observe(actor['actor_id'])
        assert len(channel.calls) == 1
        collected, _ = runtime.result(actor['actor_id'], result['operation_id'])
        assert collected['status'] == 'partial' and len(collected['receipts']) == 1
    finally:
        runtime.close()


def test_input_delivered_inside_collection_margin_skips_capture_and_keeps_input(tmp_path, clock):
    """#396: a stall delivered near the deadline must not stop input through the capture."""
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        channel.before_request = lambda: setattr(clock, 'now', clock.now + 4.9)
        result, png = runtime.input(actor['actor_id'], [key()], deadline_monotonic=clock.now + 5)
        channel.before_request = None
        assert result['status'] == 'completed' and png is None and result['source'] is None
        assert [c[0] for c in channel.calls] == ['input']
        assert not channel.stopped.is_set()
        later, _ = runtime.input(actor['actor_id'], [key('y')])
        assert later['status'] == 'completed'
    finally:
        runtime.close()


def test_expiry_between_keys_is_partial_keeps_receipts_and_fences_input(tmp_path, clock):
    runtime, channel, actor = make_runtime(tmp_path)
    try:
        channel.before_request = lambda: setattr(clock, 'now', clock.now + 10)
        result, png = runtime.input(actor['actor_id'], [key(), key('y'), key('z')],
                                    deadline_monotonic=clock.now + 5)
        assert result['status'] == 'partial' and 'deadline exhausted' in result['reason']
        assert png is None and result['source'] is None
        assert [c[1]['key'] for c in channel.calls] == ['x']
        assert len(result['receipts']) == 1
        assert result['receipts'][0]['disposition'] == 'delivered'
        assert channel.stopped.is_set()
        with pytest.raises(ControlError, match='fenced'):
            runtime.input(actor['actor_id'], [key()])
        assert len(channel.calls) == 1
        collected, _ = runtime.result(actor['actor_id'], result['operation_id'])
        assert collected['status'] == 'partial' and len(collected['receipts']) == 1
        # Resubmitting the original ID collects or refuses; it never dispatches again.
        try:
            again, _ = runtime.input(actor['actor_id'], [key(), key('y'), key('z')],
                                     operation_id=result['operation_id'])
            assert again['status'] == 'partial'
        except ControlError:
            pass
        assert len(channel.calls) == 1
        with pytest.raises(ControlError):
            runtime.seal_actor(actor['actor_id'], 'b'*32, 'c'*32, 'd'*64)
    finally:
        runtime.close()


@pytest.mark.parametrize('case', ['verified', 'callback-error', 'unverified'])
def test_owned_target_before_unlock_runs_only_under_verified_exclusive_custody(tmp_path, case):
    import fcntl
    from harness.computer.launch import OwnedTarget

    path = tmp_path / 'target.lock'
    owner = OwnedTarget(tmp_path, 'a' * 32, {}, tmp_path / 'library', path)
    owner.reserve()
    owner.console = (tmp_path / 'console').open('w')
    seen = []
    if case == 'unverified':
        owner.process = Process()

    def before_unlock(result):
        assert owner.console.closed
        assert result['native_absence_verified'] is True
        with path.open('rb') as contender, pytest.raises(BlockingIOError):
            fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)
        seen.append(result)
        if case == 'callback-error':
            raise ValueError('fixture error')

    with patch('harness.computer.launch.close_group', return_value=dict(process_absent=False, group_absent=False,
                                                                       normal_exit_zero_before_forced_signal=False)):
        result = owner.close(before_unlock=before_unlock)
    assert seen == ([] if case == 'unverified' else [result])
    assert result.get('before_unlock_error') == ('ValueError' if case == 'callback-error' else None)
    assert owner.lock.closed
    with path.open('rb') as contender:
        fcntl.flock(contender, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert owner.close(before_unlock=lambda _: pytest.fail('cleanup repeated')) is result


def test_ready_and_status_report_seq_storage_and_typed_latest_source(tmp_path):
    runtime, channel, actor = make_runtime(tmp_path, free_bytes_fn=lambda _: 0)
    try:
        ready = runtime.ready(1234)
        assert ready['schema'] == 'computer-ready/3'
        assert ready['seq'] == ready['settled_through'] == 0
        value, png = runtime.observe(actor['actor_id'])
        assert png == channel.png
        status = runtime.status()
        assert status['schema'] == 'computer-status/4'
        assert status['seq'] == status['settled_through'] == value['seq'] == 1
        assert status['storage']['finish_up_id'] == value['storage']['finish_up_id']
        assert status['storage']['finish_up_id']
        assert status['latest_source']['state'] == 'retained'
        assert not channel.stopped.is_set()
    finally:
        runtime.close()


def test_pause_beats_blocked_durable_native_intent(tmp_path, monkeypatch):
    import socket

    from harness.computer.channel import NativeChannel
    from harness.computer.protocol import encode_packet
    from tests.test_computer_channel import receive_packet

    left, right = socket.socketpair()
    right.settimeout(2)
    channel = NativeChannel(left, 'a' * 32, Process.pid)
    runtime = ComputerRuntime(tmp_path, 'a' * 32, channel, Process())
    entered, resume = threading.Event(), threading.Event()
    results = []
    operation = pause = None
    original = runtime.store.native_intent

    def delayed(*args):
        entered.set()
        assert resume.wait(2)
        original(*args)

    try:
        right.sendall(encode_packet('state', dict(schema='computer-target/2', session=runtime.session,
            pid=Process.pid, window_id=1, paused=False, takeover_generation=0, latest_frame=None, error='')))
        end = time.monotonic() + 1
        while channel.target() is None and time.monotonic() < end:
            time.sleep(.001)
        actor = runtime.add_actor()
        monkeypatch.setattr(runtime.store, 'native_intent', delayed)
        operation = threading.Thread(target=lambda: results.append(runtime.input(actor['actor_id'], [key()])))
        operation.start()
        assert entered.wait(1)
        pause = threading.Thread(target=runtime.stop)
        pause.start()
        header, _ = receive_packet(right)
        assert header['value']['kind'] == 'pause'
        assert header['value']['id'] == f'{2:032x}'
        pause.join(1)
        assert not pause.is_alive() and operation.is_alive()
        resume.set()
        operation.join(1)
        assert results[0][0]['status'] == 'refused'
        assert results[0][0]['receipts'][0]['schema'] == 'computer-local/1'
        right.settimeout(.02)
        with pytest.raises(TimeoutError):
            right.recv(1)
    finally:
        resume.set()
        if operation is not None:
            operation.join(2)
        if pause is not None:
            pause.join(2)
        runtime.close()
        right.close()
