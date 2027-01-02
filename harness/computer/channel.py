"""One owned native socket, bounded packet collection and independent stop.

The receive thread never publishes files or touches SQLite. Native SDL callbacks
therefore do not wait on the custodian's evidence storage.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import select
import socket
import struct
import threading
import time
from typing import Any

from .protocol import (COLLECTION_MARGIN_SECONDS, ControlError, NoDispatch, MAX_FRAME_BYTES,
                       MAX_HEADER_BYTES, SCHEMA, START_SECONDS, decode_json, encode_packet,
                       receipt, state, validate_native_id, wire_header)

PAUSE_SEND_SECONDS = .25
NATIVE_EOF_REASON = 'Native receive failed: Native channel EOF'
TAKEOVER_REASONS = (
    'Physical input takeover',
    'Physical drag takeover',
    'Bound window closing',
    'Application quit',
)


NON_TAKEOVER_FENCE_CAUSES = frozenset({
    'native_eof', 'receipt_timeout', 'native_receipt_stop', 'operation_incomplete', 'fault', 'custodian_closeout',
})
_FENCE_REQUIRED = frozenset({'cause', 'reason', 'requested_wall', 'requested_monotonic'})
_FENCE_ALLOWED = _FENCE_REQUIRED | {'native_takeover_observed'}


def _finite_number(value: object, *, positive: bool = False) -> bool:
    if type(value) is float:
        return math.isfinite(value) and (value > 0 if positive else value >= 0)
    if type(value) is int:
        try:
            finite = math.isfinite(float(value))
        except OverflowError:
            return False
        return finite and (value > 0 if positive else value >= 0)
    return False


def non_takeover_fence(fence: object) -> bool:
    """Screen the channel observation before consulting positive native exit evidence."""
    if not isinstance(fence, dict):
        return False
    keys = set(fence)
    if not (_FENCE_REQUIRED <= keys <= _FENCE_ALLOWED):
        return False
    cause = fence['cause']
    reason = fence['reason']
    return (
        isinstance(cause, str)
        and cause in NON_TAKEOVER_FENCE_CAUSES
        and fence.get('native_takeover_observed', False) is False
        and isinstance(reason, str)
        and bool(reason)
        and reason not in TAKEOVER_REASONS
        and _finite_number(fence['requested_wall'], positive=True)
        and _finite_number(fence['requested_monotonic'], positive=False)
    )


@dataclass
class _Pending:
    reply: dict[str, Any] | None = None
    png: bytes | None = None
    timing: dict[str, float] = field(default_factory=dict)


class NativeChannel:
    """A normal request plus one independent, permanent Pause request.

    Unknown delivery retains its slot for late original collection. No reconnect,
    replay or new native writer is supported.
    """

    def __init__(self, connection: socket.socket, session: str, pid: int) -> None:
        self.connection = connection
        self.connection.setblocking(False)
        self.session, self.pid = session, pid
        self.stopped = threading.Event()
        self.cancel_reason = lambda: None
        self.closed = threading.Event()
        self._write_closed = threading.Event()
        self._condition = threading.Condition()
        # Writers take send -> ID -> condition. Allocation alone drops the ID
        # lock before the caller makes its durable intent or waits for the sender.
        self._send_lock = threading.Lock()
        self._id_lock = threading.Lock()
        self._id_counter = 0
        self._last_published_id = ''
        self._stop_origin_lock = threading.Lock()
        self._pending: dict[str, _Pending] = {}
        self._normal: str | None = None
        self._pause_id: str | None = None
        self._pause_automatic: bool = False
        self._target: dict[str, Any] | None = None
        self._native_takeover_observed = False
        self._fault: str | None = None
        self.stop_reason: str | None = None
        self._stop_cause: str | None = None
        self.stop_started_wall: float | None = None
        self._stop_started_monotonic: float | None = None
        self._reader = threading.Thread(target=self._receive, name='native-pixels', daemon=True)
        self._reader.start()

    def target(self) -> dict[str, Any] | None:
        with self._condition:
            return self._target.copy() if self._target is not None else None

    @property
    def fault(self) -> str | None:
        with self._condition:
            return self._fault

    def allocate_id(self) -> str:
        with self._id_lock:
            if self._id_counter == (1 << 128) - 1:
                raise ControlError('Native 128-bit identity space exhausted')
            self._id_counter += 1
            return f'{self._id_counter:032x}'

    def _write(self, data: bytes, deadline: float, *, pause: bool = False) -> None:
        """Write one frame while holding the sender lock."""
        offset = 0
        try:
            while offset < len(data):
                if self._write_closed.is_set():
                    raise NoDispatch('Native write half already closed')
                if not offset and not pause and (self.stopped.is_set() or self.cancel_reason() is not None):
                    raise NoDispatch('Stop preceded native publication')
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError('Original native publication deadline exhausted')
                try:
                    count = self.connection.send(memoryview(data)[offset:])
                    if count == 0:
                        raise ConnectionError('Native channel closed during publication')
                    offset += count
                except BlockingIOError:
                    select.select([], [self.connection], [], min(.05, remaining))
        except BaseException as exc:
            if offset:
                # A partial frame must be followed by EOF, never by a Pause header.
                self._write_half_close()
                if isinstance(exc, NoDispatch):
                    raise ConnectionError('Native write half closed during publication') from exc
            raise

    def _write_half_close(self) -> None:
        self._write_closed.set()
        try:
            self.connection.shutdown(socket.SHUT_WR)
        except OSError:
            pass

    def _latch_stop(self, reason: str, *, cause: str = 'other') -> None:
        """Publish the first cause before fencing; no condition lock or I/O.

        Native receipt/state handlers may already hold the condition. This short
        lock is released before any caller takes that condition or sends Pause.
        """
        with self._stop_origin_lock:
            if self._stop_started_monotonic is None:
                if (cancel_reason := self.cancel_reason()) is not None:
                    reason, cause = cancel_reason, 'other'
                self._stop_started_monotonic = time.monotonic()
                self.stop_started_wall = time.time()
                self.stop_reason = reason[:600]
                self._stop_cause = cause
            self.stopped.set()

    @property
    def stopped_by_native_eof(self) -> bool:
        """True only when the receive-thread EOF branch latched the first fence."""
        with self._stop_origin_lock:
            return self._stop_cause == 'native_eof'

    def stop(self, reason: str, *, automatic: bool = False, preserve_automatic: bool = False,
             cause: str = 'other') -> dict[str, Any]:
        """Fence first; never wait on the executor, evidence store or reader."""
        self._latch_stop(reason, cause=cause)
        deadline = time.monotonic() + PAUSE_SEND_SECONDS
        if not self._send_lock.acquire(timeout=PAUSE_SEND_SECONDS):
            self._write_half_close()
            return self.stop_status()
        pending = None
        try:
            if self._pause_id is None and not self.closed.is_set() and not self._write_closed.is_set():
                identity = self.allocate_id()
                with self._stop_origin_lock:
                    first_cause = self._stop_cause
                effective_automatic = bool(automatic) or (
                    bool(preserve_automatic)
                    and first_cause in NON_TAKEOVER_FENCE_CAUSES
                    and self.cancel_reason() is None
                )
                with self._condition:
                    self._pause_id = identity
                    self._pause_automatic = effective_automatic
                    pending = self._pending[identity] = _Pending()
                    self._condition.notify_all()
                expires = int(time.time() * 1000) + 5000
                packet = dict(schema=SCHEMA, id=identity, session=self.session, kind='pause',
                              expires_ms=expires, continue_ms=expires, input=None)
                self._write(encode_packet('request', packet), deadline, pause=True)
                self._last_published_id = identity
        except (OSError, ValueError):
            self._write_half_close()
            pending = None
        finally:
            self._send_lock.release()
        # A reader detecting EOF/fault cannot wait for itself to collect a receipt.
        if pending is not None and threading.current_thread() is not self._reader:
            with self._condition:
                self._condition.wait_for(
                    lambda: pending.reply is not None or self.closed.is_set() or self._fault is not None,
                    timeout=max(0., deadline - time.monotonic()))
        return self.stop_status()

    def stop_status(self) -> dict[str, Any]:
        with self._condition:
            pause = self._pending.get(self._pause_id)
            return dict(stop_requested=self.stopped.is_set(),
                        native_pause_confirmed=bool((self._target and self._target['paused'])
                            or (pause and pause.reply and pause.reply['disposition'] == 'delivered')),
                        reason=self.stop_reason, grants_authority=False)

    def stop_origin(self) -> dict[str, Any]:
        """Operator chronology only; does not delay the independent input fence."""
        with self._stop_origin_lock:
            return dict(requested_wall=self.stop_started_wall,requested_monotonic=self._stop_started_monotonic,reason=self.stop_reason)

    def first_fence(self) -> dict[str, Any] | None:
        """Operator-only first fence cause and chronology; None until input is fenced."""
        with self._condition, self._stop_origin_lock:
            if self._stop_started_monotonic is None:
                return None
            fence = dict(cause=self._stop_cause, reason=self.stop_reason,
                         requested_wall=self.stop_started_wall,
                         requested_monotonic=self._stop_started_monotonic)
            if self._native_takeover_observed:
                fence['native_takeover_observed'] = True
            return fence

    def automatic_fence_pause_id(self) -> str | None:
        """Exact wire pause ID issued by an automatic safety fence (send provenance), never operator Pause."""
        with self._condition, self._stop_origin_lock:
            if (self._pause_automatic and not self._native_takeover_observed
                    and self._stop_cause in NON_TAKEOVER_FENCE_CAUSES):
                return self._pause_id
            return None

    def _fail(self, reason: str, *, cause: str = 'fault') -> None:
        with self._condition:
            if self._fault is None:
                self._fault = reason[:600]
            # A waiting request can now report this fault. Publish its fence
            # before the request can latch its fallback stop reason.
            self._latch_stop(reason, cause=cause)
            self._condition.notify_all()
        self.stop(reason, automatic=True)

    def request(self, kind: str, value: dict[str, Any] | None, deadline: float
                ) -> tuple[dict[str, Any], bytes | None]:
        """Convenience for clients that do not persist native intent."""
        return self.send_prepared(self.allocate_id(), kind, value, deadline)

    def send_prepared(self, identity: str, kind: str, value: dict[str, Any] | None, deadline: float
                      ) -> tuple[dict[str, Any], bytes | None]:
        validate_native_id(identity)
        pending = None
        try:
            with self._send_lock:
                if (self.stopped.is_set() or self.cancel_reason() is not None
                        or self.closed.is_set() or self._write_closed.is_set()):
                    raise NoDispatch('Native input fenced; original collection only')
                with self._id_lock:
                    if identity <= self._last_published_id or not 0 < int(identity, 16) <= self._id_counter:
                        raise NoDispatch('Native publication requires a newer allocated ID')
                wall, edge = time.time(), deadline - COLLECTION_MARGIN_SECONDS - time.monotonic()
                if edge <= 0:
                    raise NoDispatch('Original deadline leaves no native collection margin')
                edge = min(15., edge)
                packet = dict(schema=SCHEMA, id=identity, session=self.session, kind=kind,
                              expires_ms=int((wall + min(START_SECONDS, edge)) * 1000),
                              continue_ms=int((wall + edge) * 1000), input=value)
                data = encode_packet('request', packet)
                with self._condition:
                    if self._normal is not None:
                        raise NoDispatch('Original native request remains outstanding')
                    self._normal = identity
                    pending = self._pending[identity] = _Pending()
                try:
                    pending.timing.update(send_started_wall=time.time(), send_started_monotonic=time.monotonic())
                    self._write(data, deadline)
                    self._last_published_id = identity
                    pending.timing.update(send_finished_wall=time.time(), send_finished_monotonic=time.monotonic())
                except NoDispatch:
                    with self._condition:
                        del self._pending[identity]
                        self._normal = None
                    raise
            with self._condition:
                while pending.reply is None and not self.stopped.is_set() and self._fault is None:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    self._condition.wait(min(.05, remaining))
                if pending.reply is not None:
                    return pending.reply, pending.png
        except NoDispatch:
            raise
        except (OSError, ValueError) as exc:
            self._fail('Native publication/collection failed: ' + type(exc).__name__)
        self._latch_stop('Native delivery unresolved; original collection only', cause='receipt_timeout')
        self.stop('Native delivery unresolved; original collection only', automatic=True)
        return dict(schema='computer-transport/2', id=identity, session=self.session,
                    disposition='unknown', emitted_events=None,
                    reason=self.fault or self.stop_reason or 'Original native receipt deadline exhausted',
                    frame=None), None

    def collect(self, identity: str) -> tuple[dict[str, Any], bytes | None] | None:
        with self._condition:
            pending = self._pending.get(identity)
            if pending is None or pending.reply is None:
                return None
            return pending.reply, pending.png

    def timing(self, identity: str) -> dict[str, float]:
        with self._condition:
            pending=self._pending.get(identity)
            return pending.timing.copy() if pending else {}

    def release(self, identity: str) -> None:
        """Release only a terminal receipt already retained by the session store."""
        with self._condition:
            pending = self._pending.get(identity)
            if pending is None or pending.reply is None:
                raise ControlError('Cannot discard unresolved native delivery')
            if identity == self._pause_id:
                return
            del self._pending[identity]
            if self._normal == identity:
                self._normal = None

    def _accept(self, header: dict[str, Any], png: bytes, received_wall: float, received_monotonic: float) -> None:
        kind, value = header['kind'], header['value']
        if kind == 'state':
            value = state(value, session=self.session, pid=self.pid)
            with self._condition:
                self._target = value
                if value['takeover_generation'] > 0 or value['error'] in TAKEOVER_REASONS:
                    self._native_takeover_observed = True
                if value['paused']:
                    self._latch_stop(value['error'] or 'Native Pause', cause='native_pause')
                self._condition.notify_all()
            return
        if kind != 'receipt':
            raise ControlError('Native sent an unexpected request packet')
        identity = validate_native_id(value.get('id'))
        value = receipt(value, identity=identity, session=self.session)
        if bool(value['frame']) != bool(png):
            raise ControlError('Native capture receipt/image differs')
        if png and not png.startswith(b'\x89PNG\r\n\x1a\n'):
            raise ControlError('Native image is not PNG')
        with self._condition:
            if identity == self._pause_id and (png or value['emitted_events'] != 0):
                raise ControlError('Pause receipt cannot carry a capture or game events')
            pending = self._pending.get(identity)
            if pending is None or pending.reply is not None:
                raise ControlError('Native receipt is unsolicited or repeated')
            pending.reply, pending.png = value, png or None
            if value['reason'] in TAKEOVER_REASONS:
                self._native_takeover_observed = True
            pending.timing.update(receipt_received_wall=received_wall,receipt_received_monotonic=received_monotonic)
            if value['disposition'] in ('partial', 'unknown'):
                self._latch_stop(value['reason'], cause='native_receipt_stop')
            self._condition.notify_all()

    def _receive(self) -> None:
        buffer = bytearray()
        header = None
        try:
            while not self.closed.is_set():
                ready, _, _ = select.select([self.connection], [], [], .1)
                if not ready:
                    continue
                try:
                    chunk = self.connection.recv(65536)
                except BlockingIOError:
                    continue
                if not chunk:
                    if not self.closed.is_set():
                        self._fail(NATIVE_EOF_REASON, cause='native_eof')
                    return
                buffer.extend(chunk)
                if len(buffer) > MAX_FRAME_BYTES + MAX_HEADER_BYTES + 65540:
                    raise ControlError('Native receive byte capacity exceeded')
                while True:
                    if header is None:
                        if len(buffer) < 4:
                            break
                        length = struct.unpack('!I', buffer[:4])[0]
                        if not 1 <= length <= MAX_HEADER_BYTES:
                            raise ControlError('Native header length outside bound')
                        if len(buffer) < 4 + length:
                            break
                        header = wire_header(decode_json(bytes(buffer[4:4 + length])))
                        del buffer[:4 + length]
                    length = header['payload_bytes']
                    if len(buffer) < length:
                        break
                    png = bytes(buffer[:length])
                    del buffer[:length]
                    self._accept(header, png, time.time(), time.monotonic())
                    header = None
        except (OSError, ValueError) as exc:
            if not self.closed.is_set():
                self._fail('Native receive failed: ' + str(exc)[:400])
        finally:
            with self._condition:
                self._condition.notify_all()

    def close(self) -> None:
        self.stop('Custodian closed; no rearm', preserve_automatic=True)
        self.closed.set()
        try:
            self.connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.connection.close()
        if threading.current_thread() is not self._reader:
            self._reader.join(1.)
