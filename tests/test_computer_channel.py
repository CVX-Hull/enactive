"""Actual local sockets plus one injected partial-send fault; no native/game proof."""
import socket
import struct
import threading
import time
import sys

import pytest

from harness.computer.channel import NATIVE_EOF_REASON,NativeChannel
from harness.computer.protocol import NoDispatch,decode_json,encode_packet

FIRST_ID = f'{1:032x}'
SECOND_ID = f'{2:032x}'


def receive_packet(link):
    def take(size):
        data=b''
        while len(data)<size:
            part=link.recv(size-len(data))
            assert part
            data+=part
        return data
    size=struct.unpack('!I',take(4))[0]
    header=decode_json(take(size))
    payload=take(header['payload_bytes']) if header['payload_bytes'] else b''
    return header,payload


class Link:
    def __init__(self,link,*,interrupt=False,fragment=False):
        self.link=link;self.interrupt=interrupt;self.fragment=fragment
        self.sends=[];self.reads=0;self.shutdowns=[]
    def fileno(self):return self.link.fileno()
    def setblocking(self,value):self.link.setblocking(value)
    def recv(self,size):
        self.reads+=1
        return self.link.recv(min(size,3) if self.fragment else size)
    def send(self,data):
        if self.interrupt and self.sends:
            raise OSError('Injected interruption after documented partial send')
        sent=self.link.send(data[:7] if self.interrupt else data)
        self.sends.append(sent)
        return sent
    def shutdown(self,how):
        self.shutdowns.append(how);self.link.shutdown(how)
    def close(self):self.link.close()


def native_receipt(identity,**changes):
    return dict(dict(schema='computer-receipt/2',id=identity,session='a'*32,
        disposition='delivered',emitted_events=2,reason='fixture event handoff only',frame=None),**changes)


def test_interrupted_framing_half_closes_before_any_pause_packet():
    left,right=socket.socketpair();link=Link(left,interrupt=True)
    channel=NativeChannel(link,'a'*32,123)
    right.settimeout(1)
    try:
        result,_=channel.request('input',{'type':'key','key':'x','modifiers':[]},time.monotonic()+1)
        assert result['disposition']=='unknown' and channel.stopped.is_set()
        assert channel.first_fence()['cause'] == 'fault'
        assert len(right.recv(4096))==7
        assert right.recv(4096)==b''
        assert link.sends==[7] and socket.SHUT_WR in link.shutdowns
        with pytest.raises(NoDispatch):
            channel.request('input',{},time.monotonic()+1)
    finally:
        channel.close();right.close()


@pytest.mark.parametrize('seconds,start,continuation', [(12,5.,11.75),(3,2.75,2.75),(.6,.35,.35)])
def test_request_carries_start_and_continuation_bounds(seconds,start,continuation):
    """#396: the first event within 5 s; both bounds end 250 ms before the deadline."""
    left,right=socket.socketpair();channel=NativeChannel(left,'a'*32,123);result=[]
    try:
        before=time.time()
        thread=threading.Thread(target=lambda:result.append(channel.request('input',{},time.monotonic()+seconds)))
        thread.start();header,_=receive_packet(right)
        value=header['value']
        assert value['schema']=='computer-request/4'
        assert value['expires_ms']<=value['continue_ms']
        assert abs(value['expires_ms']/1000-before-start)<.1
        assert abs(value['continue_ms']/1000-before-continuation)<.1
        right.sendall(encode_packet('receipt',native_receipt(FIRST_ID)))
        thread.join(2);assert result[0][0]['disposition']=='delivered'
        channel.release(FIRST_ID)
    finally:
        channel.close();right.close()


def test_request_inside_collection_margin_is_refused_before_publication():
    left,right=socket.socketpair();channel=NativeChannel(left,'a'*32,123)
    try:
        right.settimeout(.2)
        with pytest.raises(NoDispatch,match='collection margin'):
            channel.request('input',{},time.monotonic()+.2)
        with pytest.raises(socket.timeout):right.recv(4096)
    finally:
        channel.close();right.close()


def test_native_eof_leaves_the_original_input_unknown_and_fences_new_input():
    left,right=socket.socketpair();channel=NativeChannel(left,'a'*32,123);results=[]
    right.settimeout(2)
    identity=FIRST_ID
    request=threading.Thread(target=lambda:results.append(channel.request(
        'input',dict(type='key',key='y',modifiers=[]),time.monotonic()+2)))
    try:
        request.start()
        header,_=receive_packet(right)
        assert header['value']['id']==identity
        right.close()
        request.join(2)
        assert not request.is_alive()
        receipt,png=results[0]
        assert receipt['id']==identity and receipt['disposition']=='unknown' and png is None
        assert receipt['reason']==channel.stop_origin()['reason']==NATIVE_EOF_REASON
        assert channel.collect(identity) is None and channel.stopped.is_set()
        with pytest.raises(NoDispatch,match='original collection only'):
            channel.request('input',{},time.monotonic()+1)
    finally:
        channel.close();right.close();request.join(2)


def test_pause_has_no_continuation():
    left,right=socket.socketpair();channel=NativeChannel(left,'a'*32,123)
    try:
        channel.stop('Operator Pause');header,_=receive_packet(right)
        value=header['value']
        assert value['kind']=='pause' and value['continue_ms']==value['expires_ms']
    finally:
        channel.close();right.close()


def test_first_stop_origin_survives_later_adapter_cleanup():
    left,right=socket.socketpair();channel=NativeChannel(left,'a'*32,123)
    try:
        before=time.monotonic()
        channel.stop('Operator Pause')
        origin=channel.stop_origin()
        channel.stop('Actor adapter closed')
        assert channel.stop_origin()==origin
        assert origin['reason']=='Operator Pause' and before<=origin['requested_monotonic']<=time.monotonic()
        assert channel.stopped.is_set()
    finally:
        channel.close();right.close()


def test_visible_fence_has_published_origin_before_later_cleanup():
    from tools.campaign_player import finish_interruption
    left,right=socket.socketpair();channel=NativeChannel(left,'a'*32,123)
    fenced,release=threading.Event(),threading.Event()
    def trace(frame,event,arg):
        if (event=='line' and frame.f_code is NativeChannel.stop.__code__
                and channel.stopped.is_set() and not fenced.is_set()):
            # Suspend after the fence and origin publication lock is released.
            if not channel._stop_origin_lock.locked():
                fenced.set();assert release.wait(2)
        return trace
    def pause():
        sys.settrace(trace)
        try:channel.stop('Operator Pause')
        finally:sys.settrace(None)
    worker=threading.Thread(target=pause)
    try:
        worker.start();assert fenced.wait(2)
        channel.stop('Actor adapter closed')
        assert finish_interruption(channel)['stop']['reason']=='Operator Pause'
    finally:
        release.set();worker.join(2);channel.close();right.close()
    assert not worker.is_alive()


@pytest.mark.parametrize('cause', ['takeover', 'partial', 'unknown'])
def test_native_fence_origin_survives_cleanup_and_late_collection(cause):
    from tools.campaign_player import finish_interruption
    from harness.player_client import ADAPTER_CLOSE_REASON
    left,right=socket.socketpair();channel=NativeChannel(left,'a'*32,123)
    request=None;result=[]
    reason='Native human takeover' if cause=='takeover' else 'Native delivery '+cause
    try:
        before=time.monotonic()
        if cause=='takeover':
            value=dict(schema='computer-target/2',session='a'*32,pid=123,
                window_id=1,paused=True,takeover_generation=1,latest_frame=None,error=reason)
            right.sendall(encode_packet('state',value))
        else:
            request=threading.Thread(target=lambda:result.append(
                channel.request('input',{},time.monotonic()+2)))
            request.start();receive_packet(right)
            value=native_receipt(FIRST_ID,disposition=cause,reason=reason)
            right.sendall(encode_packet('receipt',value))
        assert channel.stopped.wait(2)
        origin=channel.stop_origin()
        assert channel.first_fence()['cause'] == ('native_pause' if cause == 'takeover' else 'native_receipt_stop')
        assert origin['reason']==reason
        assert before<=origin['requested_monotonic']<=time.monotonic()
        assert origin['requested_wall'] is not None
        channel.stop(ADAPTER_CLOSE_REASON)
        assert channel.stop_origin()==origin
        assert finish_interruption(channel)['stop']==origin
        with pytest.raises(NoDispatch):
            channel.request('input',{},time.monotonic()+1)
        if request:
            request.join(2);assert not request.is_alive()
            assert result[0][0]==value and channel.collect(FIRST_ID)[0]==value
    finally:
        channel.close();right.close()
        if request:request.join(2)


def test_native_fence_and_concurrent_cleanup_publish_one_origin_without_deadlock():
    from tools.campaign_player import finish_interruption
    from harness.player_client import ADAPTER_CLOSE_REASON
    left,right=socket.socketpair();channel=NativeChannel(left,'a'*32,123)
    fenced,release=threading.Event(),threading.Event()
    errors=[]
    def trace(frame,event,arg):
        if event=='return' and frame.f_code is NativeChannel._latch_stop.__code__:
            fenced.set()
            if not release.wait(2):errors.append('native receive did not resume')
        return trace
    value=dict(schema='computer-target/2',session='a'*32,pid=123,
        window_id=1,paused=True,takeover_generation=1,latest_frame=None,error='Native human takeover')
    def native_state():
        sys.settrace(trace)
        try:channel._accept(dict(kind='state',value=value),b'',time.time(),time.monotonic())
        finally:sys.settrace(None)
    receiver=threading.Thread(target=native_state)
    cleanup=threading.Thread(target=lambda:channel.stop(ADAPTER_CLOSE_REASON))
    try:
        receiver.start();assert fenced.wait(2)
        cleanup.start()
        assert finish_interruption(channel)['stop']['reason']=='Native human takeover'
    finally:
        release.set();receiver.join(2)
        if cleanup.ident is not None:cleanup.join(2)
        channel.close();right.close()
    assert not receiver.is_alive() and not cleanup.is_alive() and not errors
    assert channel.stop_origin()['reason']=='Native human takeover'


def test_fragmented_receipt_keeps_exact_identity_and_arrival_clock():
    left,right=socket.socketpair();link=Link(left,fragment=True)
    channel=NativeChannel(link,'a'*32,123);result=[]
    try:
        before=time.time()
        thread=threading.Thread(target=lambda:result.append(channel.request('input',{},time.monotonic()+2)))
        thread.start()
        header,_=receive_packet(right)
        assert header['value']['id']==FIRST_ID
        right.sendall(encode_packet('receipt',native_receipt(FIRST_ID)))
        thread.join(2)
        assert not thread.is_alive() and result[0][0]['id']==FIRST_ID
        timing=channel.timing(FIRST_ID)
        assert before<=timing['receipt_received_wall']<=time.time()
        assert timing['send_started_monotonic']<=timing['receipt_received_monotonic']
        assert link.reads>10
        channel.release(FIRST_ID)
    finally:
        channel.close();right.close()


def test_late_original_receipt_is_collectible_without_any_resubmission():
    left,right=socket.socketpair();channel=NativeChannel(left,'a'*32,123);result=[]
    try:
        thread=threading.Thread(target=lambda:result.append(channel.request('input',{},time.monotonic()+.4)))
        thread.start();header,_=receive_packet(right)
        thread.join(1)
        assert result[0][0]['disposition']=='unknown'
        pause,_=receive_packet(right)
        assert pause['value']['kind']=='pause'
        right.sendall(encode_packet('receipt',native_receipt(header['value']['id'])))
        end=time.monotonic()+1
        while channel.collect(FIRST_ID) is None and time.monotonic()<end:time.sleep(.001)
        assert channel.collect(FIRST_ID)[0]['disposition']=='delivered'
        assert channel.stopped.is_set()
        with pytest.raises(NoDispatch):channel.request('input',{},time.monotonic()+1)
    finally:
        channel.close();right.close()


def test_prepared_id_is_consumed_when_pause_overtakes_it():
    left, right = socket.socketpair()
    channel = NativeChannel(left, 'a' * 32, 123)
    right.settimeout(1)
    thread = None
    try:
        identity = channel.allocate_id()
        confirmations = []
        thread = threading.Thread(target=lambda: confirmations.append(channel.stop('Operator Pause')))
        thread.start()
        header, _ = receive_packet(right)
        pause_id = header['value']['id']
        assert identity == FIRST_ID and pause_id == SECOND_ID
        assert header['value']['kind'] == 'pause'
        right.sendall(encode_packet('receipt', native_receipt(pause_id, emitted_events=0)))
        thread.join(1)
        assert confirmations[0]['native_pause_confirmed']
        with pytest.raises(NoDispatch):
            channel.send_prepared(identity, 'input', {}, time.monotonic() + 1)
        assert channel.allocate_id() == f'{3:032x}'
        right.settimeout(.02)
        with pytest.raises(TimeoutError):
            right.recv(1)
    finally:
        channel.close()
        right.close()
        if thread is not None:
            thread.join(1)


def test_publish_checks_order_and_generates_ids_past_former_ceiling():
    left, right = socket.socketpair()
    channel = NativeChannel(left, 'a' * 32, 123)
    right.settimeout(1)
    try:
        ids = [channel.allocate_id() for _ in range(65538)]
        assert ids == [f'{n:032x}' for n in range(1, 65539)]
        results = []
        worker = threading.Thread(target=lambda: results.append(channel.send_prepared(
            ids[-1], 'observe', None, time.monotonic() + 1)))
        worker.start()
        header, _ = receive_packet(right)
        assert header['value']['id'] == ids[-1]
        right.sendall(encode_packet('receipt', native_receipt(ids[-1], emitted_events=0)))
        worker.join(1)
        assert results[0][0]['id'] == ids[-1]
        channel.release(ids[-1])
        for identity in ids[-2:]:
            with pytest.raises(NoDispatch, match='newer allocated ID'):
                channel.send_prepared(identity, 'input', {}, time.monotonic() + 1)
        assert not channel.stopped.is_set()
    finally:
        channel.close()
        right.close()


@pytest.mark.parametrize('fault', ['sender-held', 'write-failed'])
def test_pause_half_closes_even_when_no_pause_bytes_are_written(fault, monkeypatch):
    left, right = socket.socketpair()
    link = Link(left)
    channel = NativeChannel(link, 'a' * 32, 123)
    right.settimeout(1)

    def fail(_):
        raise OSError('Injected Pause write failure')

    if fault == 'sender-held':
        channel._send_lock.acquire()
    else:
        monkeypatch.setattr(link, 'send', fail)
    try:
        before = time.monotonic()
        assert channel.stop('Operator Pause')['stop_requested']
        assert time.monotonic() - before < .5
        assert right.recv(1) == b''
        assert socket.SHUT_WR in link.shutdowns and not link.sends
    finally:
        if fault == 'sender-held':
            channel._send_lock.release()
        channel.close()
        right.close()


def test_first_fence_reports_cause_and_chronology_without_widening_stop_origin():
    left, right = socket.socketpair()
    channel = NativeChannel(left, 'a' * 32, 123)
    try:
        assert channel.first_fence() is None
        right.close()
        assert channel.stopped.wait(2)
        fence = channel.first_fence()
        origin = channel.stop_origin()
        assert fence is not None
        assert fence['cause'] == 'native_eof'
        assert fence['reason'] == origin['reason'] == NATIVE_EOF_REASON
        assert fence['requested_wall'] == origin['requested_wall']
        assert fence['requested_monotonic'] == origin['requested_monotonic']
        assert set(origin) == {'requested_wall', 'requested_monotonic', 'reason'}
        channel.stop('Custodian closeout')
        assert channel.first_fence() == fence
    finally:
        channel.close()


def test_receipt_timeout_latches_before_pause_and_keeps_original_collection():
    left, right = socket.socketpair()
    channel = NativeChannel(left, 'a' * 32, 123)
    right.settimeout(2)
    try:
        result, _ = channel.request('input', {}, time.monotonic() + .4)
        assert result['disposition'] == 'unknown'
        assert receive_packet(right)[0]['value']['id'] == FIRST_ID
        assert receive_packet(right)[0]['value']['kind'] == 'pause'
        first = channel.first_fence()
        assert first['cause'] == 'receipt_timeout'
        right.sendall(encode_packet('receipt', native_receipt(FIRST_ID)))
        with channel._condition:
            assert channel._condition.wait_for(lambda: channel.collect(FIRST_ID) is not None, timeout=2)
        assert channel.first_fence() == first
        takeover = dict(schema='computer-target/2', session='a' * 32, pid=123, window_id=1, paused=True,
                        takeover_generation=1, latest_frame=None, error='Physical input takeover')
        right.sendall(encode_packet('state', takeover))
        with channel._condition:
            assert channel._condition.wait_for(lambda: channel.target() == takeover, timeout=2)
        assert channel.first_fence() == dict(first, native_takeover_observed=True)
        later_state = dict(takeover, paused=False, takeover_generation=0, error='')
        right.sendall(encode_packet('state', later_state))
        with channel._condition:
            assert channel._condition.wait_for(lambda: channel.target() == later_state, timeout=2)
        assert channel.first_fence() == dict(first, native_takeover_observed=True)
    finally:
        channel.close()
        right.close()
        right.close()
