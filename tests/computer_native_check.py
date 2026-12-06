"""Actual independent SDL checks. Run only under the lead's native runtime turn.

This is test-side framing, not another product channel. Python owns canonical JSON;
Foundation's native parser does not independently reject duplicate object keys.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import select
import shlex
import signal
import socket
import struct
import subprocess
import time
import uuid

from harness.computer import protocol


def records(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def wait_for(predicate, seconds=10):
    end = time.monotonic() + seconds
    while not predicate():
        assert time.monotonic() < end, 'Fixture check timed out'
        time.sleep(.01)


def exclusion(path, held):
    with path.open('a') as candidate:
        try:
            fcntl.flock(candidate, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            assert held, 'Shared exclusion survived child exit'
        else:
            assert not held, 'Shared exclusion lost while child lives'


class Peer:
    """Bounded fixture reader; deliberately permits partial sends and slow reads."""
    def __init__(self, channel, session, pid):
        self.channel, self.session, self.pid = channel, session, pid
        self.buffer = bytearray()
        self.results = []
        self.target = None
        self.id_counter = 0

    def allocate_id(self):
        self.id_counter += 1
        return f'{self.id_counter:032x}'

    def request_packet(self, kind, value=None, *, identity=None, continue_seconds=None, expire_seconds=4):
        identity = self.allocate_id() if identity is None else identity
        expires = int((time.time() + expire_seconds) * 1000)
        continuation = expires if continue_seconds is None else int((time.time() + continue_seconds) * 1000)
        value = dict(schema=protocol.SCHEMA, id=identity, session=self.session, kind=kind,
                     expires_ms=expires, continue_ms=continuation, input=value)
        return identity, protocol.encode_packet('request', value)

    def request(self, kind, value=None, *, fragmented=False, identity=None, continue_seconds=None):
        identity, packet = self.request_packet(kind, value, identity=identity,
                                               continue_seconds=continue_seconds)
        if fragmented:
            for position in range(0, len(packet), 3):
                self.channel.sendall(packet[position:position + 3])
                time.sleep(.001)
        else:
            self.channel.sendall(packet)
        return identity

    def packet(self, timeout=10):
        end = time.monotonic() + timeout
        while True:
            if len(self.buffer) >= 4:
                size = struct.unpack('!I', self.buffer[:4])[0]
                assert 1 <= size <= protocol.MAX_HEADER_BYTES
                if len(self.buffer) >= 4 + size:
                    header = protocol.wire_header(protocol.decode_json(bytes(self.buffer[4:4 + size])))
                    total = 4 + size + header['payload_bytes']
                    if len(self.buffer) >= total:
                        png = bytes(self.buffer[4 + size:total])
                        del self.buffer[:total]
                        assert header['kind'] in ('state', 'receipt')
                        value = header['value']
                        if header['kind'] == 'state':
                            protocol.state(value, session=self.session, pid=self.pid)
                            self.target = value
                        else:
                            protocol.receipt(value, identity=value['id'], session=self.session)
                            assert bool(png) == (value['frame'] is not None)
                            if png:
                                assert png.startswith(b'\x89PNG\r\n\x1a\n')
                            self.results.append(value)
                        return header['kind'], value, png
            remaining = end - time.monotonic()
            assert remaining > 0 and select.select([self.channel], [], [], remaining)[0], 'No native packet'
            data = self.channel.recv(16384)
            assert data, 'Native channel closed unexpectedly'
            self.buffer.extend(data)
            assert len(self.buffer) <= protocol.MAX_FRAME_BYTES + protocol.MAX_HEADER_BYTES + 4

    def collect(self, identity):
        while True:
            kind, value, png = self.packet()
            if kind == 'receipt':
                assert value['id'] == identity, ('Receipt order/identity differs', value, identity)
                return value, png

    def execute(self, value=None, *, fragmented=False):
        identity = self.request('observe' if value is None else 'input', value, fragmented=fragmented)
        return self.collect(identity)

    def observe(self):
        # Binding precedes the first present; a no-capture refusal is retained.
        for _ in range(3):
            value, png = self.execute()
            if png:
                return value, png
            time.sleep(.05)
        raise AssertionError('Fixture never supplied a presented capture')


@contextmanager
def fixture(options, case, *, offscreen=False, noise=False, lifetime=8000, extra_args=()):
    case.mkdir(parents=True, exist_ok=False)
    shared = (case / 'user.lock').open('a')
    fcntl.flock(shared, fcntl.LOCK_EX | fcntl.LOCK_NB)
    parent, native = socket.socketpair()
    native.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
    session = uuid.uuid4().hex
    command = [str(options.fixture), str(case / 'events.jsonl'), '--hidden',
               '--exit-after-ms', str(lifetime), '--check-fd', str(shared.fileno()),
               '--check-fd', str(native.fileno()), '--check-socket', str(native.fileno())]
    if offscreen:
        command.append('--offscreen')
    if noise:
        command.append('--noise')
    command.extend(extra_args)
    script = case / 'launch.sh'
    script.write_text('export DYLD_INSERT_LIBRARIES="$ENACTIVE_COMPUTER_LIBRARY"\nexec ' + shlex.join(command) + '\n')
    env = dict(PATH=os.environ['PATH'], LANG='en_US.UTF-8',
               ENACTIVE_COMPUTER_LIBRARY=str(options.library),
               DYLD_FRAMEWORK_PATH=str(options.resources), DYLD_LIBRARY_PATH=str(options.resources),
               ENACTIVE_COMPUTER_FD=str(native.fileno()), ENACTIVE_COMPUTER_SESSION=session,
               ENACTIVE_COMPUTER_LOCK_FD=str(shared.fileno()), ENACTIVE_COMPUTER_LOCK_FILE=str(case / 'user.lock'),
               SDL_MAC_BACKGROUND_APP='1', SDL_WINDOW_NO_ACTIVATION_WHEN_SHOWN='1')
    console = (case / 'console.log').open('x')
    child = subprocess.Popen(['/bin/sh', str(script)], env=env, stdout=console, stderr=console,
                             pass_fds=(shared.fileno(), native.fileno()), start_new_session=True)
    native.close()
    peer = Peer(parent, session, child.pid)
    try:
        wait_for(lambda: any(r.get('fixture_ready') for r in records(case / 'events.jsonl')))
        shared.close()
        exclusion(case / 'user.lock', True)
        yield peer, child
        child.wait(timeout=lifetime / 1000 + 5)
        assert child.returncode == 0, ('Fixture did not exit normally', child.returncode)
    finally:
        parent.close()
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=5)
        shared.close()
        console.close()
        exclusion(case / 'user.lock', False)


def key(name, modifiers=None):
    return dict(type='key', key=name, modifiers=modifiers or [])


def click(frame):
    return dict(type='click', x=200, y=180, button='left',
                geometry={k: frame[k] for k in protocol.GEOMETRY_KEYS})


def key_mapping_checks(options):
    key_down, key_up, text_input = 768, 769, 771
    scancode_mask = 1 << 30
    # SDL_scancode and SDL_keymod values for left Shift, Control and Alt.
    shift, control, alt = (225, 1), (224, 64), (226, 256)
    cases = [
        (key('w'), ord('w'), 26, (), 'w'),
        (key('w', ['SHIFT']), ord('w'), 26, (shift,), 'W'),
        (key('W', ['SHIFT']), ord('w'), 26, (shift,), 'W'),
        (key('W'), ord('w'), 26, (shift,), 'W'),
        (key('W', ['CTRL']), ord('w'), 26, (control, shift), None),
        (key('W', ['CTRL', 'SHIFT']), ord('w'), 26, (control, shift), None),
        (key('W', ['ALT']), ord('w'), 26, (alt, shift), None),
        (key('/'), ord('/'), 56, (), '/'),
        (key('/', ['SHIFT']), ord('/'), 56, (shift,), '?'),
        (key('1', ['SHIFT']), ord('1'), 30, (shift,), '!'),
        (key('?', ['SHIFT']), ord('/'), 56, (shift,), '?'),
        (key('ESC'), 27, 41, (), None),
        (key('ENTER'), 13, 40, (), None),
        (key('SPACE'), 32, 44, (), None),
    ]
    punctuation = zip('!@#$%^&*()_+{}|:"<>?~', "1234567890-=[]\\;',./`",
                      (30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 45, 46, 47, 48, 49, 51, 52, 54, 55, 56, 53),
                      strict=True)
    cases.extend((key(symbol), ord(base), scan, (shift,), symbol) for symbol, base, scan in punctuation)

    for active in (True, False):
        case = options.output / ('text-input-active' if active else 'text-input-stopped')
        args = ['--keep-running-on-escape']
        if not active:
            args.append('--no-text-input')
        with fixture(options, case, lifetime=12000, extra_args=args) as (peer, child):
            peer.observe()
            seen = 0
            for action, code, scan, held, character in cases:
                expected = []
                mods = 0
                for modifier_scan, mask in held:
                    mods |= mask
                    expected.append((key_down, scancode_mask | modifier_scan, modifier_scan, mods))
                expected.append((key_down, code, scan, mods))
                if active and character is not None:
                    expected.append((text_input, character))
                expected.append((key_up, code, scan, mods))
                for modifier_scan, mask in reversed(held):
                    mods &= ~mask
                    expected.append((key_up, scancode_mask | modifier_scan, modifier_scan, mods))

                value, _ = peer.execute(action)
                assert value['disposition'] == 'delivered', (action, value)
                entries = [r for r in records(case / 'events.jsonl') if r['type'] in (key_down, key_up, text_input)]
                actual = []
                for event in entries[seen:]:
                    if event['type'] == text_input:
                        actual.append((text_input, event['text']))
                    else:
                        assert event['text_input_active'] is active, event
                        actual.append((event['type'], event['key'], event['scancode'], event['key_modifiers']))
                assert actual == expected, (action, active, actual, expected)
                assert value['emitted_events'] == len(expected), (action, value)
                seen = len(entries)


def mechanics(options, *, offscreen, terminal):
    case = options.output / ('offscreen-' if offscreen else 'default-') / terminal
    with fixture(options, case, offscreen=offscreen) as (peer, child):
        first, before = peer.observe()
        for action in (key('a'), dict(type='text', text='hé✓'), key('a', ['SHIFT'])):
            value, _ = peer.execute(action, fragmented=True)
            assert value['disposition'] == 'delivered', value
        value, _ = peer.execute(click(first['frame']))
        assert value['disposition'] == 'delivered', value
        peer.execute(key('r'))
        wait_for(lambda: any(r.get('window_event') == 6 for r in records(case / 'events.jsonl')))
        resized, image = peer.observe()
        assert resized['frame']['width'] == 800 and image != before
        stale, _ = peer.execute(click(first['frame']))
        assert stale['disposition'] == 'rejected' and stale['emitted_events'] == 0, stale
        current, _ = peer.execute(click(resized['frame']))
        assert current['disposition'] == 'delivered', current
        _, image2 = peer.observe()
        _, image3 = peer.observe()
        assert hashlib.sha256(image2).digest() == hashlib.sha256(image3).digest(), 'Unchanged pixels must remain observable'
        value, _ = peer.execute(key('d' if terminal == 'target-loss' else 't'))
        assert value['disposition'] == 'partial', value
        stopped, _ = peer.observe()
        while not peer.target or not peer.target['paused']:
            peer.packet()
        assert peer.target['takeover_generation'] == (terminal == 'takeover')
        refused, _ = peer.execute(key('RIGHT'))
        assert refused['disposition'] == 'rejected' and refused['emitted_events'] == 0
        if terminal == 'target-loss':
            again, _ = peer.observe()
            assert again['frame']['capture_id'] == stopped['frame']['capture_id'], 'Replacement target captured'
        entries = records(case / 'events.jsonl')
        texts = [r.get('text') for r in entries if r['type'] == 771]
        assert 'a' in texts and 'hé✓' in texts and 'A' in texts, texts
        clicks = [r for r in entries if r['type'] in (1025, 1026)]
        assert len(clicks) == 4 and all(r['position'] == [200, 180] for r in clicks)
        assert all(a['drain'] != b['drain'] for a, b in zip(clicks[::2], clicks[1::2]))
        assert clicks[0]['buttons'] & 1 and not clicks[1]['buttons'] & 1
        if offscreen:
            assert all(r['offscreen'] for r in clicks)
        if terminal == 'takeover':
            assert any(r.get('key') == 1073741882 for r in entries), 'Unowned physical queue event was lost'
        (case / 'check.json').write_text(json.dumps(dict(results=peer.results, stopped=peer.target), indent=2) + '\n')


def stall_checks(options):
    """#396: the fixture stalls 7 s after 's' key-down, past the 4 s start bound."""
    for name, continuation, expected in (('stall-continued', 12, 'delivered'), ('stall-expired', 5, 'partial')):
        case = options.output / name
        with fixture(options, case, lifetime=20000) as (peer, child):
            peer.observe()
            started = time.monotonic()
            value, _ = peer.collect(peer.request('input', key('s'), continue_seconds=continuation))
            elapsed = time.monotonic() - started
            assert value['disposition'] == expected and elapsed >= 6.5, (value, elapsed)
            entries = records(case / 'events.jsonl')
            downs = [r for r in entries if r['type'] == 768 and r.get('key') == 115]
            ups = [r for r in entries if r['type'] == 769 and r.get('key') == 115]
            assert len(downs) == 1 and len(ups) == 1, 'Stalled key was not released exactly once'
            if expected == 'delivered':
                # The release and the rest of the request followed the stall; input stays live.
                assert value['emitted_events'] == 3 and 's' in [r.get('text') for r in entries if r['type'] == 771]
                after, _ = peer.execute(key('a'))
                assert after['disposition'] == 'delivered', after
            else:
                # Same custody as before #396: owned release only, then permanent Pause.
                assert value['emitted_events'] == 2 and 'continuation' in value['reason'], value
                assert not any(r['type'] == 771 for r in entries), 'Undelivered text stage was emitted'
                while not peer.target or not peer.target['paused']:
                    peer.packet()
                refused, _ = peer.execute(key('RIGHT'))
                assert refused['disposition'] == 'rejected' and refused['emitted_events'] == 0, refused
            (case / 'check.json').write_text(json.dumps(dict(result=value, elapsed_seconds=elapsed,
                continue_seconds=continuation, scope='Fixture loop stall between key-down and key-up; not a game stall'),
                indent=2) + '\n')
    case = options.output / 'stall-pause'
    with fixture(options, case, lifetime=20000) as (peer, child):
        # Pause sent during a continuation stall still wins once the loop resumes.
        peer.observe()
        original = peer.request('input', key('s'), continue_seconds=12)
        time.sleep(3)
        # The Pause must still be current when the stalled loop reads it at about 7 s.
        pause, packet = peer.request_packet('pause', expire_seconds=5)
        peer.channel.sendall(packet)
        value, _ = peer.collect(original)
        assert value['disposition'] == 'partial' and value['emitted_events'] == 2, value
        ack, _ = peer.collect(pause)
        assert ack['disposition'] == 'delivered', ack
        entries = records(case / 'events.jsonl')
        assert not any(r['type'] == 771 for r in entries), 'Text stage emitted after Pause'
        assert sum(r['type'] == 769 and r.get('key') == 115 for r in entries) == 1, 'Owned key not released'
        (case / 'check.json').write_text(json.dumps(dict(original=value, pause=ack), indent=2) + '\n')
    case = options.output / 'stale-claim'
    with fixture(options, case, lifetime=8000) as (peer, child):
        # The game is busy before it reads a request: rejected with no events, input stays live.
        peer.observe()
        try:
            os.kill(child.pid, signal.SIGSTOP)
            pid, status = os.waitpid(child.pid, os.WUNTRACED)
            assert pid == child.pid and os.WIFSTOPPED(status), 'Fixture stop was not confirmed'
            original, packet = peer.request_packet('input', key('a'), expire_seconds=.5)
            peer.channel.sendall(packet)
            time.sleep(1)
        finally:
            if child.poll() is None:
                os.kill(child.pid, signal.SIGCONT)
        value, _ = peer.collect(original)
        assert value['disposition'] == 'rejected' and value['emitted_events'] == 0, value
        assert 'before claim' in value['reason'], value
        after, _ = peer.execute(key('b'))
        assert after['disposition'] == 'delivered', after
        assert not any(r['type'] == 768 and r.get('key') == 97 for r in records(case / 'events.jsonl'))
        (case / 'check.json').write_text(json.dumps(dict(stale=value, after=after), indent=2) + '\n')
    for name, change, error in (('refuse-request-3', dict(schema='computer-request/3'), 'Invalid native request'),
                                ('refuse-continuation', None, 'fifteen-second')):
        case = options.output / name
        with fixture(options, case, lifetime=3000) as (peer, child):
            # Unsupported versions and bounds refuse: protocol fault, permanent Pause, no event.
            peer.observe()
            identity = peer.allocate_id()
            value = dict(schema=protocol.SCHEMA, id=identity, session=peer.session, kind='input',
                         expires_ms=int(time.time() * 1000) + 4000, continue_ms=int(time.time() * 1000) + 20000,
                         input=key('RIGHT'))
            if change:
                value.update(change)
                value['continue_ms'] = value['expires_ms']
            peer.channel.sendall(protocol.encode_packet('request', value))
            while not peer.target or not peer.target['paused']:
                peer.packet()
            assert error in peer.target['error'], peer.target
            assert not any(r.get('key') == 1073741903 for r in records(case / 'events.jsonl'))
            assert not any(r['id'] == identity for r in peer.results)


def partial_control_checks(options):
    """Fence before the first stage; this does not qualify mid-held-key timing."""
    for prefix in ('length', 'json'):
        for completion in ('pause', 'eof'):
            case = options.output / ('partial-' + prefix + '-' + completion)
            with fixture(options, case, lifetime=3500) as (peer, child):
                peer.observe()
                # Stop exactly this owned independent fixture, confirm the stop,
                # and place both packets before the next native callback. This
                # avoids assuming a sleep can catch a particular event stage.
                try:
                    os.kill(child.pid, signal.SIGSTOP)
                    pid, status = os.waitpid(child.pid, os.WUNTRACED)
                    assert pid == child.pid and os.WIFSTOPPED(status), 'Fixture stop was not confirmed'
                    baseline = max((r.get('heartbeat', 0) for r in records(case / 'events.jsonl')), default=0)
                    original, command = peer.request_packet('input', key('a', ['CTRL']))
                    pause, packet = peer.request_packet('pause')
                    split = 2 if prefix == 'length' else len(packet) - 1
                    peer.channel.sendall(command + packet[:split])
                finally:
                    # Resume even when setup/assertion fails: fixture cleanup must
                    # be able to terminate/reap the exact child without a stop.
                    if child.poll() is None:
                        os.kill(child.pid, signal.SIGCONT)
                wait_for(lambda: max((r.get('heartbeat', 0) for r in records(case / 'events.jsonl')), default=0) >= baseline + 30)
                entries = records(case / 'events.jsonl')
                assert not any(r['type'] in (768, 769, 771) for r in entries), 'Partial control packet permitted command events'
                assert child.poll() is None, 'Partial control packet blocked normal fixture execution'
                if completion == 'pause':
                    peer.channel.sendall(packet[split:])
                else:
                    peer.channel.shutdown(socket.SHUT_WR)
                result, _ = peer.collect(original)
                assert result['disposition'] == 'rejected' and result['emitted_events'] == 0, result
                if completion == 'pause':
                    ack, _ = peer.collect(pause)
                    assert ack['disposition'] == 'delivered', ack
                while not peer.target or not peer.target['paused']:
                    peer.packet()
                assert not any(r['type'] in (768, 769, 771) for r in records(case / 'events.jsonl'))
                (case / 'check.json').write_text(json.dumps(dict(results=peer.results,
                    stopped=peer.target, prefix=prefix, completion=completion,
                    scope='Partial control bytes fence before first command stage; not mid-held-key timing'), indent=2) + '\n')


def channel_checks(options):
    partial_control_checks(options)
    case = options.output / 'backpressure'
    with fixture(options, case, noise=True, lifetime=12000) as (peer, child):
        first, initial_png = peer.observe()
        # Drain the first capture's passive state before witnessing the next
        # receipt header with MSG_PEEK. The image stays entirely unread below.
        while not peer.target or peer.target['latest_frame'] != first['frame']:
            peer.packet()
        original = peer.request('observe', fragmented=True)
        witness = {}

        def pending_image():
            if not select.select([peer.channel], [], [], 0)[0]:
                return False
            data = peer.channel.recv(protocol.MAX_HEADER_BYTES + 4, socket.MSG_PEEK)
            assert data, 'Fixture channel closed before pending image witness'
            if len(data) < 4:
                return False
            size = struct.unpack('!I', data[:4])[0]
            assert 1 <= size <= protocol.MAX_HEADER_BYTES
            if len(data) < 4 + size:
                return False
            header = protocol.wire_header(protocol.decode_json(data[4:4 + size]))
            assert header['kind'] == 'receipt' and header['value']['id'] == original, header
            assert header['payload_bytes'] > 262144, 'Image did not exceed the constrained send buffer'
            witness.update(header)
            return True

        wait_for(pending_image)
        pause_wall = int(time.time() * 1000)
        pause = peer.request('pause', fragmented=True)
        before = max((r.get('heartbeat', 0) for r in records(case / 'events.jsonl')), default=0)
        # No socket receive/collection occurs until an actual later loop witness.
        # This is a finite liveness check, not a cadence/performance threshold.
        wait_for(lambda: max((r.get('heartbeat', 0) for r in records(case / 'events.jsonl')), default=0) > before)
        after = max((r.get('heartbeat', 0) for r in records(case / 'events.jsonl')), default=0)
        assert child.poll() is None, 'Fixture ended before pending image collection'
        result, png = peer.collect(original)
        assert result == witness['value'] and len(png) == witness['payload_bytes'], 'Pending receipt/image changed'
        assert hashlib.sha256(png).digest() == hashlib.sha256(initial_png).digest(), 'Pending image bytes changed'
        assert result['disposition'] == 'delivered' and len(png) > 262144, 'Did not exercise partial image send'
        assert result['frame']['presented_ms'] <= pause_wall, 'Pending frame timestamp was renewed'
        ack, _ = peer.collect(pause)
        assert ack['disposition'] == 'delivered'
        refused, _ = peer.execute(key('RIGHT'))
        assert refused['disposition'] == 'rejected' and refused['emitted_events'] == 0
        assert not any(r.get('key') == 1073741903 for r in records(case / 'events.jsonl'))
        (case / 'check.json').write_text(json.dumps(dict(original=result, pause=ack, refused=refused,
            heartbeat_before=before, heartbeat_after=after, payload_bytes=len(png),
            payload_sha256=hashlib.sha256(png).hexdigest()), indent=2) + '\n')
    case = options.output / 'half-close'
    with fixture(options, case, lifetime=2500) as (peer, child):
        peer.observe()
        original = peer.request('input', key('a', ['CTRL']))
        peer.channel.shutdown(socket.SHUT_WR)
        result, _ = peer.collect(original)
        assert result['disposition'] in ('rejected', 'partial'), result
        time.sleep(.3)
        assert child.poll() is None and any('heartbeat' in r for r in records(case / 'events.jsonl'))
    case = options.output / 'peer-close'
    with fixture(options, case, noise=True, lifetime=12000) as (peer, child):
        peer.observe()
        peer.request('observe')
        peer.channel.close()
        before = max((r.get('heartbeat', 0) for r in records(case / 'events.jsonl')), default=0)
        wait_for(lambda: max((r.get('heartbeat', 0) for r in records(case / 'events.jsonl')), default=0) > before)
        assert child.poll() is None, 'Fixture ended before peer-close loop witness'
    for case_name in ('duplicate', 'decreasing', 'uppercase', 'short'):
        case = options.output / case_name
        with fixture(options, case, lifetime=2500) as (peer, child):
            peer.observe()
            peer.id_counter = 65535
            original = peer.request('input', key('a'))
            assert original == f'{65536:032x}'
            peer.collect(original)
            next_id = peer.request('input', key('b'))
            assert next_id > original and peer.collect(next_id)[0]['disposition'] == 'delivered'
            invalid = {'duplicate': next_id, 'decreasing': original,
                       'uppercase': 'F' * 32, 'short': 'f' * 31}[case_name]
            peer.request('input', key('RIGHT'), identity=invalid)
            while not peer.target or not peer.target['paused']:
                peer.packet()
            error = 'did not strictly increase' if case_name in ('duplicate', 'decreasing') else 'Invalid native request'
            assert error in peer.target['error']
            time.sleep(.2)
            assert not any(r.get('key') == 1073741903 for r in records(case / 'events.jsonl'))
            assert sum(r['id'] == invalid for r in peer.results) == int(case_name in ('duplicate', 'decreasing'))


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('fixture', 'library', 'resources', 'output'):
        parser.add_argument('--' + name, type=lambda p: Path(p).resolve(), required=True)
    return parser.parse_args()


def check(options):
    options.output.mkdir(parents=True, exist_ok=False)
    key_mapping_checks(options)
    for offscreen in (False, True):
        for terminal in ('takeover', 'target-loss'):
            mechanics(options, offscreen=offscreen, terminal=terminal)
    stall_checks(options)
    channel_checks(options)
    (options.output / 'check.json').write_text(json.dumps(dict(passed=True,
        scope='Actual independent SDL; synthetic unowned takeover, not real human/game qualification'), indent=2) + '\n')


if __name__ == '__main__':
    check(arguments())
