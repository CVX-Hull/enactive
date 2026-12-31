"""Supervisor-owned loopback spend broker (`spend-authorization/4`).

One local HTTP server shared by the foreground player and live curator/hygiene.
It holds the upstream provider credential and pins the upstream origin and routing; hosts receive only
scoped capability URLs (`http://127.0.0.1:<port>/cap/<token>`). Every request takes a hold from the
single rolling envelope (`tools/spend_authorization.py`), is forwarded over a revocable nonblocking
transport and settles best-effort: exact provider cost when reported, a token estimate when the
provider did not report dollars, otherwise a diagnosed `missing_usage` row. Nothing here ever wedges or revokes the
envelope because usage was missing.

Request order, which Emergency Pause (`revoke_all`) can interrupt at every step without a race:
validate token and correlation headers, check the persisted rate breaker, place the hold, check the
client is still there, then (under the short `_revoke_lock`, never doing blocking I/O) check revocation
and start a nonblocking connect whose handle Pause can cancel. TLS and the request/response multiplex
on `(socket, cancel pipe, client)`, so Pause or a client disconnect closes the upstream at once.
"""
from __future__ import annotations

from collections import deque
from collections.abc import Callable
from concurrent.futures import Future
import copy
from dataclasses import asdict, dataclass, field
from decimal import Decimal, DecimalException
import errno
from functools import partial
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import secrets
import select
import socket
import sqlite3
import ssl
import threading
import time
from urllib.parse import urlsplit

from harness.curator.proxy import (FORWARD_HEADERS, MAX_RESPONSE, READ_TIMEOUT, Price, Provider,
                                   ResponseTooLarge, body_token_bound, refusal, response_events, sse_event_kind,
                                   token_usage, usage_events)
from harness.finish_up import CAUSE_SPEND_RESERVE, read_finish_up_request, request_finish_up
from harness.money import format_usd, parse_usd
from tools.spend_authorization import LANES, CommitmentIncrease, DispatchRefused, Ledger, _usd_context

REFUSAL_HEADER = 'X-Enactive-Broker-Refusal'
DISPATCHED_HEADER = 'X-Enactive-Broker-Dispatched'
BROKER_MAX_BODY = 24 << 20
REFUSAL_DRAIN_SECONDS = 0.25
HAPPY_EYEBALLS_DELAY = 0.25
TLS_HANDSHAKE_TIMEOUT = 3.0
MAX_INFLIGHT_RESOLVES = 4
CONCURRENCY_RETRY_AFTER_SECONDS = 2
MAINTENANCE_SECONDS = 0.5
SHUTDOWN_CLEANUP_SECONDS = 2.0
ACTOR_HEADER = 'X-Enactive-Actor-Id'
REQUEST_HEADER = 'X-Enactive-Request-Id'
STATUS_PATH = '/v1/enactive/status'
RESPONSE_HEADERS = ('content-type', 'request-id', 'x-request-id', 'retry-after', 'retry-after-ms', 'x-should-retry')
CAPABILITY_PATH = re.compile(r'/cap/([0-9a-f]{64})')
_CORRELATION = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}')
_SSE_LINE_ENDING = re.compile(br'\r\n?|\n')
_PENDING_CONNECT = (0, errno.EINPROGRESS, errno.EWOULDBLOCK)
_REFUSAL_CLASSIFY_BYTES = 16 << 10


def _refusal_class(body: bytes) -> str:
    """Classify a small structured 403 without copying any upstream field into the log."""
    if len(body) > _REFUSAL_CLASSIFY_BYTES:
        return 'unknown'
    try:
        envelope = json.loads(body)
    except (ValueError, RecursionError):
        return 'unknown'
    error = envelope.get('error') if isinstance(envelope, dict) else None
    if not isinstance(error, dict):
        return 'unknown'
    metadata = error.get('metadata')
    metadata = metadata if isinstance(metadata, dict) else {}
    codes = {value.lower().replace('-', '_') for value in
             (error.get('code'), error.get('type'), metadata.get('error_type'), metadata.get('provider_code'))
             if isinstance(value, str)}
    if codes & {'insufficient_quota', 'insufficient_credits', 'credit_limit', 'credits_or_limit',
                'rate_limit_exceeded', 'spending_limit', 'spend_limit', 'budget_exceeded', 'quota_exceeded'}:
        return 'credits-or-limit'
    if (codes & {'moderation', 'content_filter', 'content_policy_violation', 'policy_violation', 'safety'}
            or metadata.get('flagged_input') is not None
            or isinstance(metadata.get('reasons'), list) and metadata['reasons']):
        return 'moderation'
    if codes & {'auth', 'authentication_error', 'authorization_error', 'forbidden', 'unauthorized',
                'permission_denied', 'permission_error', 'invalid_api_key'}:
        return 'auth'
    if (codes & {'upstream_provider', 'provider_error', 'provider_unavailable'}
            or isinstance(metadata.get('provider_name'), str) and metadata['provider_name'].strip()):
        return 'upstream-provider'
    return 'unknown'


def _flex_capacity_error(event: dict, *, http_429: bool = False) -> bool:
    error = event.get('error')
    if not isinstance(error, dict) or any(event.get(key) for key in ('choices', 'output', 'content', 'message', 'response')):
        return False
    metadata = error.get('metadata')
    if metadata is not None and not isinstance(metadata, dict):
        return False
    metadata = metadata or {}
    code = error.get('code')
    kinds = (error.get('type'), metadata.get('error_type'), metadata.get('provider_code'))
    capacity = (None, 'rate_limit_exceeded', 'provider_overloaded', 'provider_unavailable')
    return ((type(code) is int and code == 429 or http_429 and code is None)
            and all(kind in capacity for kind in kinds))


def _zero_usage(event: dict) -> bool:
    def zero(value):
        if isinstance(value, dict):
            return all(zero(item) for item in value.values())
        return type(value) in (int, Decimal) and value == 0

    return all(container.get('usage') is None or isinstance(container['usage'], dict) and zero(container['usage'])
               for container in (event, event.get('message'), event.get('response')) if isinstance(container, dict))


def validate_broker_url(url: str) -> tuple[str, int, str]:
    """Check a host's broker capability URL; return `(host, port, '/cap/<token>')`.

    Only loopback `127.0.0.1` over plain http, with no userinfo, query or fragment, is a broker."""
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise ValueError('Invalid broker URL') from exc
    if (parts.scheme != 'http' or parts.hostname != '127.0.0.1' or port is None or '@' in parts.netloc
            or parts.query or parts.fragment or ';' in parts.path):
        raise ValueError('Broker URL must be http://127.0.0.1:<port>/cap/<token>')
    path = parts.path.rstrip('/')
    if CAPABILITY_PATH.fullmatch(path) is None:
        raise ValueError('Broker URL must carry one /cap/<token> capability')
    return '127.0.0.1', port, path


def session_affinity(session: str, lane: str) -> str:
    """Derive the stable prompt-cache key from the lane and mechanical session ID."""
    return f'{lane}-' + hashlib.sha256(f'enactive-session-affinity/1:{lane}:{session}'.encode()).hexdigest()[:32]


@dataclass(frozen=True)
class ProviderRoute:
    """One pinned upstream: origin, credential, TLS context, frozen prices and deadlines."""
    name: str
    provider: Provider
    upstream: str
    key: str
    prices: dict[str, Price]
    ssl_context: ssl.SSLContext | None = None
    max_output_tokens: int = 64_000
    max_prompt_tokens: int | None = None
    betas: frozenset[str] = frozenset()
    routing: dict | None = None
    connect_timeout: float = 10.0
    tls_handshake_timeout: float = TLS_HANDSHAKE_TIMEOUT
    header_timeout: float = 60.0
    semantic_idle_timeout: float = 120.0
    absolute_timeout: float = 960.0
    happy_eyeballs_delay: float = HAPPY_EYEBALLS_DELAY

    def __post_init__(self):
        parts = urlsplit(self.upstream)
        if parts.scheme not in ('https', 'http') or not parts.hostname or parts.query or parts.fragment:
            raise ValueError('Upstream must be an http(s) origin with an optional base path')
        if not self.key or not self.prices:
            raise ValueError('A broker route needs a key and frozen prices')
        if not (self.tls_handshake_timeout > 0):
            raise ValueError('tls_handshake_timeout must be positive')
        if self.max_prompt_tokens is not None and (type(self.max_prompt_tokens) is not int or self.max_prompt_tokens <= 0):
            raise ValueError('max_prompt_tokens must be a positive integer')

    @property
    def parts(self):
        return urlsplit(self.upstream)

    @property
    def tls(self) -> bool:
        return self.parts.scheme == 'https'

    @property
    def host(self) -> str:
        return self.parts.hostname

    @property
    def port(self) -> int:
        return self.parts.port or (443 if self.tls else 80)

    def path(self, route_path: str) -> str:
        return self.parts.path.rstrip('/') + route_path


@dataclass(eq=False)
class _UpstreamHandle:
    cancelled: bool
    sock: socket.socket | None
    cancel_r: int
    cancel_w: int
    token: str = ''
    wrap_guard: socket.socket | None = None


@dataclass
class _Capability:
    token: str
    lane: str
    session: str
    route: str
    actor_id: str | None
    session_dir: Path | None
    revoked: bool = False


class _Cancelled(Exception):
    """Pause or token revocation closed this upstream."""


class _ClientGone(Exception):
    """The host closed its connection."""


@dataclass
class _Request:
    capability: _Capability
    route: ProviderRoute
    path: str
    body: bytes
    request: dict
    model: str
    hold_usd: str
    actor_id: str | None
    request_id: str
    headers: dict
    route_key: str
    deadline: float
    upstream_dispatched: bool = False


@dataclass
class _Attempt:
    id: str
    hold_id: str
    probe: bool
    dispatched: bool = False
    request_started: bool = False
    sent_headers: bool = False
    recorded: bool = False
    received: bytearray = field(default_factory=bytearray)
    status: int | None = None
    provider_error: dict | None = None
    capacity_deferred: bool = False
    failure_write: Future | None = None
    phase: str = 'admit'
    address_family: str | None = None
    dial_started: float | None = None
    tls_fallbacks: list[dict] = field(default_factory=list)
    terminal_error: dict | None = None
    _candidates: list[tuple] = field(default_factory=list, repr=False)
    _failed_candidates: set[tuple] = field(default_factory=set, repr=False)
    _winner_key: tuple | None = field(default=None, repr=False)
    _last_tcp_error: dict | None = field(default=None, repr=False)

    def transport_diagnostic(self):
        elapsed = round((time.monotonic() - self.dial_started) * 1000) if self.dial_started is not None else None
        result = dict(phase=self.phase, family=self.address_family, elapsed_ms=elapsed)
        if self.tls_fallbacks:
            result['tls_fallbacks'] = [dict(item) for item in self.tls_fallbacks]
        if self.terminal_error is not None:
            result['terminal_error'] = dict(self.terminal_error)
        if self._last_tcp_error is not None and self.terminal_error != self._last_tcp_error:
            result['last_tcp_error'] = dict(self._last_tcp_error)
        return result


class _Io:
    """Multiplexes one upstream socket with its cancel pipe and the client connection."""

    def __init__(self, handle: _UpstreamHandle, client: socket.socket, deadline: float):
        self.handle, self.client, self.monitor_client = handle, client, True
        self.deadline = deadline
        self.on_poll = None

    def client_gone(self) -> bool:
        if not self.monitor_client:
            return False
        try:
            if not select.select([self.client], [], [], 0)[0]:
                return False
            data = self.client.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT)
        except BlockingIOError:
            return False
        except (OSError, ValueError):
            return True
        if data == b'':
            return True
        self.monitor_client = False  # pipelined bytes; stop polling a permanently readable socket
        return False

    def check(self) -> None:
        if self.handle.cancelled:
            raise _Cancelled
        if self.client_gone():
            raise _ClientGone
        if time.monotonic() >= self.deadline:
            raise TimeoutError
        if self.on_poll is not None:
            self.on_poll()

    def wait(self, write: bool = False) -> None:
        """Block until the upstream is ready, `deadline` passes (TimeoutError), or a cancel/EOF arrives."""
        handle = self.handle
        while True:
            self.check()
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            reads = [handle.cancel_r] + ([self.client] if self.monitor_client else [])
            writes = []
            try:
                (writes if write else reads).append(handle.sock)
                ready = select.select(reads, writes, [], min(remaining, .05 if self.on_poll is not None else 1.0))
            except (OSError, ValueError):
                if handle.cancelled:
                    raise _Cancelled from None
                raise
            if handle.cancel_r in ready[0] or handle.cancelled:
                raise _Cancelled
            if self.client in ready[0] and self.client_gone():
                raise _ClientGone
            if handle.sock in ready[0] or handle.sock in ready[1]:
                self.check()
                return

    def connect_done(self) -> None:
        self.wait(write=True)
        error = self.handle.sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
        if error:
            raise OSError(error, os.strerror(error))

    def send_all(self, data: bytes, expires_wall: float, attempt: _Attempt) -> None:
        view = memoryview(data)
        while view:
            self.check()
            if len(view) == len(data) and time.time() >= expires_wall:
                raise DispatchRefused('envelope-expired', 'The spend envelope has expired')
            try:
                sent = self.handle.sock.send(view)
            except ssl.SSLWantWriteError:
                attempt.request_started = True  # TLS may have written part of a record.
                self.wait(write=True)
                continue
            except BlockingIOError:
                self.wait(write=True)
                continue
            except ssl.SSLWantReadError:
                attempt.request_started = True
                self.wait()
                continue
            except (OSError, ValueError):
                if self.handle.cancelled:
                    raise _Cancelled from None
                raise
            if not sent:
                raise OSError('Upstream socket closed during request write')
            attempt.request_started = True
            view = view[sent:]

    def handshake(self) -> None:
        while True:
            self.check()
            try:
                self.handle.sock.do_handshake()
                return
            except ssl.SSLWantReadError:
                self.wait()
            except ssl.SSLWantWriteError:
                self.wait(write=True)
            except (OSError, ValueError):
                if self.handle.cancelled:
                    raise _Cancelled from None
                raise

    def raw(self) -> io.RawIOBase:
        outer = self

        class Raw(io.RawIOBase):
            def readable(self):
                return True

            def readinto(self, buffer):
                while True:
                    outer.check()
                    try:
                        return outer.handle.sock.recv_into(buffer)
                    except (BlockingIOError, ssl.SSLWantReadError):
                        outer.wait()
                    except ssl.SSLWantWriteError:
                        outer.wait(write=True)
                    except (OSError, ValueError):
                        if outer.handle.cancelled:
                            raise _Cancelled from None
                        raise

        return Raw()


class _Shim:
    def __init__(self, reader):
        self._reader = reader

    def makefile(self, *_args, **_kwargs):
        return io.BufferedReader(self._reader, 65536)


def effective_prompt_ceiling(route: ProviderRoute) -> int | None:
    """Return the enforced static prompt-token ceiling (lower value when both are declared)."""
    ceilings = [c for c in (route.max_prompt_tokens, route.provider.prompt_bound_tokens) if c is not None]
    return min(ceilings) if ceilings else None


def route_max_hold_usd(route: ProviderRoute) -> Decimal:
    """Worst-case per-request hold ceiling for one pinned route."""
    prompt_ceiling = effective_prompt_ceiling(route)
    if prompt_ceiling is None:
        raise ValueError(
            f'Route hold floor requires an explicit static prompt token ceiling on route {route.name!r}'
        )
    return max(
        (price.reservation(prompt_ceiling, route.max_output_tokens) for price in route.prices.values()),
        default=Decimal(0),
    )


def validate_finish_reserve_usd(reserve_usd: str, player_route: ProviderRoute) -> Decimal:
    """Ensure a statically bounded foreground route's finish-up reserve covers at least one hold."""
    reserve = parse_usd(reserve_usd)
    if effective_prompt_ceiling(player_route) is None:
        return reserve
    floor = route_max_hold_usd(player_route)
    if reserve < floor:
        raise ValueError(
            f'Finish-up reserve {format_usd(reserve)} USD must cover at least one foreground '
            f'player hold ({format_usd(floor)} USD)'
        )
    return reserve


def _route_lane(name: str) -> str:
    # Escalation routes such as 'curator-default' share the single sequential 'curator' lane.
    return 'curator' if name.startswith('curator-') else name


def concurrent_hold_floor_usd(routes: dict[str, ProviderRoute]) -> Decimal:
    """Sum of worst-case per-request hold ceilings across configured active lanes."""
    by_lane: dict[str, Decimal] = {}
    for name, route in routes.items():
        lane = _route_lane(name)
        hold = route_max_hold_usd(route)
        by_lane[lane] = max(by_lane.get(lane, Decimal(0)), hold)
    total = Decimal(0)
    for hold in by_lane.values():
        total = _usd_context(total, hold).add(total, hold)
    return total


def parse_commitment_stop_usd(value: str, *, min_exclusive_usd: Decimal | None = None) -> Decimal:
    threshold = parse_usd(value)
    if threshold <= 0:
        raise ValueError('Commitment stop requires positive USD')
    if min_exclusive_usd is not None and threshold <= min_exclusive_usd:
        raise ValueError(
            f'Commitment stop {format_usd(threshold)} USD must exceed concurrent active-lane '
            f'hold floor {format_usd(min_exclusive_usd)} USD'
        )
    return threshold


class SpendBroker:
    def __init__(self, ledger: Ledger, routes: dict[str, ProviderRoute] | ProviderRoute, *,
                 host: str = '127.0.0.1', port: int = 0, instance_id: str | None = None, max_events: int = 2000,
                 hold_until_admitted: bool = False, session_commitment_stop: tuple[str, str] | None = None,
                 notify_commitment_stop: Callable[[CommitmentIncrease], None] | None = None):
        if isinstance(routes, ProviderRoute):
            routes = {routes.name: routes}
        if not routes:
            raise ValueError('A broker needs at least one pinned route')
        if host != '127.0.0.1':
            raise ValueError('The spend broker binds loopback 127.0.0.1 only')
        if (session_commitment_stop is None) != (notify_commitment_stop is None):
            raise ValueError('A session commitment stop requires a threshold and a notifier')
        self.ledger, self.routes = ledger, dict(routes)
        self._study_session, self._study_threshold = None, None
        if session_commitment_stop is not None:
            self._study_session, usd = session_commitment_stop
            self._study_threshold = parse_commitment_stop_usd(
                usd, min_exclusive_usd=concurrent_hold_floor_usd(self.routes))
        self._study_notify = notify_commitment_stop
        self._study_lock = threading.Lock()
        self._study_crossing: CommitmentIncrease | None = None
        self._study_notifying = self._study_notified = False
        self._study_last_notify_error: str | None = None
        self._stop_observing = None
        self.host, self._port = host, port
        self.instance_id = instance_id or 'broker-' + secrets.token_hex(8)
        self.events: deque[dict] = deque(maxlen=max_events)
        self._tokens: dict[str, _Capability] = {}
        self._admitted = threading.Event()
        if not hold_until_admitted:
            self._admitted.set()
        self._revoked = False
        self._background_closed = False
        self._revoked_tokens: dict[str, _Capability] = {}
        self._revoke_lock = threading.Lock()
        self._background_gate = threading.Lock()
        self._active_upstreams: set[_UpstreamHandle] = set()
        self._resolve_lock = threading.Lock()
        self._resolutions: dict[tuple[str, int], tuple[Future, float]] = {}
        self._resolve_inflight: dict[tuple[str, int], int] = {}
        self._stopping = threading.Event()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._maintenance_thread: threading.Thread | None = None
        self._hold_lock = threading.Lock()
        self._active_holds: set[str] = set()
        self._active_attempts = 0
        self._pending_cleanup: deque[tuple] = deque()
        self._cleanup_retry_lock = threading.Lock()
        self._capability_expiry = 0.0
        # Deterministic fault-injection points; None in production.
        self._before_connect_lock_hook = None
        self._during_tls_handshake_hook = None
        self.recovered: list[dict] = []

    # -- lifecycle ------------------------------------------------------------------------
    def start(self) -> int:
        self._capability_expiry = self.ledger.expires_wall()
        self.recovered = self.ledger.recover_orphaned_holds(self.ledger.envelope_id,
                                                            active_broker_instance_id=self.instance_id)
        for row in self.recovered:
            self._event('hold-recovered', hold_id=row['hold_id'], broker_instance_id=row['broker_instance_id'])
        broker = self

        class Handler(_Handler):
            pass

        Handler.broker = broker
        self._server = ThreadingHTTPServer((self.host, self._port), Handler)
        self._server.daemon_threads = True
        if self._study_session is not None:
            self._stop_observing = self.ledger.observe_session_commitment(self._study_session, self._observe_commitment)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        self._maintenance_thread = threading.Thread(target=self._maintain, name='spend-broker-maintenance', daemon=True)
        self._maintenance_thread.start()
        return self._server.server_port

    @property
    def port(self) -> int:
        return self._server.server_port

    def shutdown(self) -> None:
        self.revoke_all()
        if self._stop_observing is not None:
            self._stop_observing()
            self._stop_observing = None
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._thread.join(5)
        self._stopping.set()
        if self._maintenance_thread is not None:
            self._maintenance_thread.join(MAINTENANCE_SECONDS)
        # Revocation fences new attempts, but finishing handlers can still queue writes.
        deadline = time.monotonic() + SHUTDOWN_CLEANUP_SECONDS
        while time.monotonic() < deadline:
            retried = self._retry_pending_cleanup(deadline=deadline)
            with self._revoke_lock:
                if retried and not self._active_attempts and not self._pending_cleanup:
                    return
            time.sleep(min(MAINTENANCE_SECONDS, max(0.0, deadline - time.monotonic())))
        self._event('shutdown-cleanup-incomplete')

    def _maintain(self) -> None:
        while not self._stopping.wait(MAINTENANCE_SECONDS):
            try:
                self._retry_pending_cleanup()
                self._prune_tokens()
                with self._hold_lock:
                    now = time.time()
                    active = frozenset(self._active_holds)
                try:
                    recovered = self.ledger.expire_broker_holds(self.ledger.envelope_id, self.instance_id,
                                                                now=now, active_hold_ids=active)
                except sqlite3.Error as exc:
                    self._event('ledger-write-failed', operation='expire-holds', error=type(exc).__name__)
                    continue
                for row in recovered:
                    self._event('hold-recovered', hold_id=row['hold_id'], broker_instance_id=self.instance_id)
            except Exception as exc:
                self._event('maintenance-failed', error=type(exc).__name__)

    def _retry_pending_cleanup(self, *, deadline: float | None = None) -> bool:
        if not self._cleanup_retry_lock.acquire(blocking=False):
            return False
        try:
            for _ in range(len(self._pending_cleanup)):
                if deadline is not None and time.monotonic() >= deadline:
                    return False
                write, fields = self._pending_cleanup.popleft()
                try:
                    self._cleanup_write(write, **fields)
                except Exception as exc:
                    self._event('ledger-write-failed', error=type(exc).__name__, **fields)
            return True
        finally:
            self._cleanup_retry_lock.release()

    def _cleanup_write(self, write, **fields) -> None:
        try:
            write()
        except sqlite3.Error as exc:
            self._pending_cleanup.append((write, fields))
            self._event('ledger-write-failed', error=type(exc).__name__, **fields)

    def _prune_tokens(self) -> None:
        if time.time() >= self._capability_expiry:
            with self._revoke_lock:
                self._tokens.clear()
                # Already-revoked jobs can still be unwinding. Until then they remain fenced
                # by their capability record, independently of the lookup tables.
                self._revoked_tokens.clear()

    # -- capabilities and revocation ---------------------------------------------------------
    def issue_token(self, lane: str, session: str, *, actor_id: str | None = None, session_dir: Path | None = None,
                    route: str | None = None) -> dict:
        if lane not in LANES:
            raise ValueError(f'Unsupported lane {lane!r}')
        if route is None:
            if len(self.routes) != 1:
                raise ValueError('Name the broker route for this capability')
            route = next(iter(self.routes))
        if route not in self.routes:
            raise ValueError('Unknown broker route')
        token = secrets.token_hex(32)
        with self._revoke_lock:
            if time.time() >= self._capability_expiry:
                raise ValueError('The spend envelope has expired')
            self._tokens[token] = _Capability(token, lane, session, route, actor_id,
                                              None if session_dir is None else Path(session_dir))
        return dict(token=token, base_url=f'http://{self.host}:{self.port}/cap/{token}', lane=lane, session=session)

    def _cancel(self, handle: _UpstreamHandle) -> None:
        """Called under `_revoke_lock`; every operation is nonblocking."""
        handle.cancelled = True
        try:
            os.write(handle.cancel_w, b'1')
        except OSError:
            pass
        if handle.wrap_guard is not None:
            # TLS wrapping may have detached handle.sock before returning its replacement.
            try:
                handle.wrap_guard.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            handle.wrap_guard.close()
        if handle.sock is not None:
            try:
                handle.sock.close()
            except OSError:
                pass

    def revoke_token(self, token: str) -> None:
        with self._revoke_lock:
            capability = self._tokens.pop(token, None)
            if capability is not None:
                capability.revoked = True
                self._revoked_tokens[token] = capability
            for handle in self._active_upstreams:
                if handle.token == token:
                    self._cancel(handle)

    def revoke_all(self) -> None:
        with self._revoke_lock:
            self._revoked = True
            for handle in self._active_upstreams:
                self._cancel(handle)

    def close_background_admission(self, *, deadline: float | None = None, cancelled=None) -> bool:
        """Fence new curator dispatches immediately and wait boundedly for any in-flight transition."""
        self._background_closed = True
        while True:
            if cancelled is not None and cancelled():
                return False
            wait = 0.05 if deadline is None else min(0.05, deadline - time.monotonic())
            if wait <= 0:
                if self._background_gate.acquire(blocking=False):
                    self._background_gate.release()
                    return True
                return False
            if self._background_gate.acquire(timeout=wait):
                self._background_gate.release()
                return True

    def open_admission(self) -> None:
        """Allow capability requests to proceed once pre-admission readiness has committed."""
        self._admitted.set()

    def _capability(self, token: str) -> _Capability | None:
        with self._revoke_lock:
            return self._tokens.get(token) or self._revoked_tokens.get(token)

    def _is_revoked(self, capability: _Capability) -> bool:
        return self._revoked or capability.revoked

    def _background_refused(self, capability: _Capability) -> bool:
        return capability.lane != 'player' and self._background_closed

    def _event(self, event: str, **fields) -> None:
        self.events.append(dict(event=event, time=time.time(), **fields))

    def _observe_commitment(self, event: CommitmentIncrease) -> None:
        threshold = self._study_threshold
        if not parse_usd(event.previous_usd) < threshold <= parse_usd(event.committed_usd):
            return
        with self._study_lock:
            if self._revoked or self._study_crossing is not None:
                return
            self._study_crossing = event
            self._study_notifying = True
            stop, self._stop_observing = self._stop_observing, None
            self._event('study-commitment-threshold-crossed', threshold_usd=format_usd(threshold), **asdict(event))
        if stop is not None:
            # First crossing is latched; stop scanning envelope holds inside SQLite write transactions.
            stop()
        self._notify_commitment_stop(event)

    def retry_commitment_stop(self) -> None:
        """Retry the first crossing's notification without holding custody or ledger locks."""
        with self._study_lock:
            event = self._study_crossing
            if event is None or self._revoked or self._study_notifying or self._study_notified:
                return
            self._study_notifying = True
        self._notify_commitment_stop(event)

    def _notify_commitment_stop(self, event: CommitmentIncrease) -> None:
        notified = False
        error_name = None
        try:
            if not self._revoked:
                self._study_notify(event)
                notified = True
        except Exception as exc:
            error_name = type(exc).__name__
        finally:
            with self._study_lock:
                self._study_notifying = False
                self._study_notified = notified
                if error_name is not None and error_name != self._study_last_notify_error:
                    self._study_last_notify_error = error_name
                    self._event('study-stop-notify-failed', session=event.session, error=error_name)

    # -- one request ---------------------------------------------------------------------------
    def serve_request(self, handler: '_Handler') -> None:
        start = time.monotonic()
        refuse = handler.refuse
        match = re.fullmatch(r'/cap/([0-9a-f]{64})(/.*)', handler.path.split('?', 1)[0])
        capability = self._capability(match.group(1)) if match else None
        if capability is None:
            return refuse(401, 'unknown-capability', 'Unknown broker capability')
        if self._is_revoked(capability):
            return refuse(402, 'broker-revoked', 'This broker capability is revoked')
        if not self._admitted.is_set():
            return refuse(403, 'admission-pending', 'Broker dispatch is closed until admission is released')
        route = self.routes[capability.route]
        deadline = start + route.absolute_timeout
        path = match.group(2)
        if path not in route.provider.routes:
            return refuse(404, 'route-not-allowed', 'Route not allowed')
        request_id = handler.headers.get(REQUEST_HEADER)
        actor_id = handler.headers.get(ACTOR_HEADER)
        if actor_id is None:
            actor_id = capability.actor_id
        if (request_id is None or _CORRELATION.fullmatch(request_id) is None
                or (actor_id is not None and _CORRELATION.fullmatch(actor_id) is None)):
            return refuse(400, 'bad-correlation', f'{REQUEST_HEADER} (and a valid {ACTOR_HEADER}) are required')
        if handler.headers.get('transfer-encoding'):
            return refuse(411, 'length-required', 'A content length is required')
        try:
            length = int(handler.headers.get('content-length', '-1'))
        except ValueError:
            length = -1
        if not 0 <= length <= BROKER_MAX_BODY:
            return refuse(413, 'body-size', 'Body length missing or too large')
        body = bytearray()
        while len(body) < length:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return refuse(408, 'client-timeout', 'Client request body did not arrive before its deadline')
            handler.connection.settimeout(min(READ_TIMEOUT, remaining))
            try:
                chunk = handler.rfile.read1(length - len(body))
            except TimeoutError:
                return refuse(408, 'client-timeout', 'Client request body did not arrive before its deadline')
            if not chunk:
                break
            body.extend(chunk)
        if len(body) != length:
            return refuse(400, 'incomplete-body', 'Incomplete body')
        try:
            request = json.loads(body)
            if isinstance(request, dict) and route.routing is not None:
                supplied = request.get('provider')
                if supplied is not None and not _exact_json_equal(supplied, route.routing):
                    return refuse(400, 'request-not-allowed', 'provider routing must be the pinned routing')
                request['provider'] = copy.deepcopy(route.routing)
            reason = refusal(route.provider, request)
            if reason:
                return refuse(400, 'request-not-allowed', reason)
            request.update(route.provider.fixed_fields)
            body = json.dumps(request, separators=(',', ':')).encode()
        except (ValueError, TypeError, RecursionError):
            return refuse(400, 'malformed-body', 'Body must be well-formed JSON')
        model = request.get('model')
        price = route.prices.get(model) if isinstance(model, str) else None
        limit = request.get(route.provider.output_field)
        if price is None:
            return refuse(400, 'unpriced-model', f'model {model!r} has no frozen price')
        if type(limit) is not int or not 0 < limit <= route.max_output_tokens:
            return refuse(400, 'output-limit', f'output limit must be between 1 and {route.max_output_tokens}')
        tokens = (route.provider.prompt_bound or body_token_bound)(model, body, request)
        if (prompt_ceiling := effective_prompt_ceiling(route)) is not None and tokens > prompt_ceiling:
            return refuse(400, 'prompt-limit', f'prompt bound must not exceed {prompt_ceiling}')
        passed = FORWARD_HEADERS | route.provider.forward_headers
        headers = {k: v for k, v in handler.headers.items() if k.lower() in passed}
        provider = route.provider
        if provider.beta_header:
            listed = [b.strip() for b in (handler.headers.get(provider.beta_header) or '').split(',') if b.strip()]
            kept = [b for b in listed if b in route.betas]
            if kept:
                headers[provider.beta_header] = ','.join(kept)
        name, value = provider.auth(route.key)
        headers[name] = value
        if provider.affinity_header:
            headers[provider.affinity_header] = session_affinity(capability.session, capability.lane)
        tier = request.get('service_tier', 'default')
        if tier not in ('default', 'flex', 'priority'):
            return refuse(400, 'request-not-allowed', 'Unsupported service tier')
        job = _Request(capability, route, path, body, request, model, format_usd(price.reservation(tokens, limit)),
                       actor_id, request_id, headers, f'{route.name}:{capability.lane}:{tier}', deadline)
        try:
            with self._revoke_lock:
                if self._is_revoked(capability):
                    raise _Cancelled
                self._active_attempts += 1
            try:
                self._attempt(handler, job)
            finally:
                with self._revoke_lock:
                    self._active_attempts -= 1
        except _ClientGone:
            handler.close_connection = True
        except _Cancelled:
            self._refuse(handler, job, 402, 'broker-revoked', 'The broker is revoked')
        except sqlite3.Error as exc:
            self._event('ledger-write-failed', operation='admit', request_id=job.request_id, error=type(exc).__name__)
            self._refuse(handler, job, 503, 'ledger-unavailable', 'Spend ledger is temporarily unavailable',
                         retry_after=CONCURRENCY_RETRY_AFTER_SECONDS)
        except TimeoutError:
            handler.refuse(504, 'upstream-stall', 'Request deadline expired', dispatched=job.upstream_dispatched)

    def _check_pending(self, handler, job):
        if self._is_revoked(job.capability):
            raise _Cancelled
        if _peer_closed(handler.connection):
            raise _ClientGone
        if time.monotonic() >= job.deadline:
            raise TimeoutError

    def _attempt(self, handler: '_Handler', job: _Request) -> None:
        ledger, capability = self.ledger, job.capability
        self._check_pending(handler, job)
        if self._background_refused(capability):
            self._refuse(handler, job, 402, 'broker-closing', 'Background admission is closed for shutdown')
            return
        expires_wall = time.time() + (job.deadline - time.monotonic())
        attempt_id = secrets.token_hex(16)
        admitted = ledger.rate_breaker_admit(job.route_key, attempt_id, expires_wall, self.instance_id)
        if not admitted:
            if admitted.code != 'rate-breaker-open':
                self._refuse(handler, job, 402, admitted.code, admitted.message)
                return
            self._refuse(handler, job, 503, admitted.code, admitted.message,
                         retry_after=admitted.retry_after_seconds)
            return
        attempt = None
        try:
            finish_up = False
            if capability.lane == 'player' and capability.session_dir is not None:
                try:
                    finish_up = read_finish_up_request(capability.session_dir, capability.session) is not None
                except (OSError, ValueError):
                    finish_up = False
            decision = ledger.place_hold(
                ledger.envelope_id, capability.session, capability.lane, job.hold_usd, self.instance_id,
                expires_wall, actor_id=job.actor_id, request_id=job.request_id, finish_up=finish_up)
            if not decision.admitted:
                if decision.code == 'concurrency-limit':
                    self._refuse(handler, job, 503, decision.code, decision.message,
                                 retry_after=CONCURRENCY_RETRY_AFTER_SECONDS)
                    return
                if decision.code == 'spend-reserve-reached' and capability.session_dir is not None:
                    try:
                        now = time.time()
                        request_finish_up(capability.session_dir, capability.session, CAUSE_SPEND_RESERVE, now,
                                          max(self._capability_expiry, now),
                                          reason='Foreground spend reached protected finish-up reserve')
                    except (OSError, ValueError) as exc:
                        self._event('finish-up-request-failed', error=type(exc).__name__, session=capability.session)
                self._refuse(handler, job, 402, decision.code, decision.message)
                return
            attempt = _Attempt(attempt_id, decision.hold_id, admitted.probe)
            with self._hold_lock:
                self._active_holds.add(decision.hold_id)
            try:
                self._dispatch(handler, job, attempt)
            finally:
                with self._hold_lock:
                    self._active_holds.discard(decision.hold_id)
        finally:
            if admitted.probe and attempt is None:
                self._release_probe(job, attempt_id)

    def _release_probe(self, job, attempt_id):
        self._cleanup_write(partial(self.ledger.rate_breaker_finish, job.route_key, attempt_id),
                            operation='release-probe', request_id=job.request_id)

    def _refuse(self, handler, job, status, code, message, *, retry_after: int | None = None):
        self._event('broker-refusal', code=code, lane=job.capability.lane, session=job.capability.session,
                    actor_id=job.actor_id, request_id=job.request_id, status=status, retry_after=retry_after)
        handler.refuse(status, code, message, dispatched=job.upstream_dispatched, retry_after=retry_after)

    @staticmethod
    def _interleave_addresses(infos: list[tuple]) -> list[tuple]:
        seen: set[tuple] = set()
        buckets: dict[int, list[tuple]] = {}
        order: list[int] = []
        for info in infos:
            key = (info[0], info[4])
            if key in seen:
                continue
            seen.add(key)
            family = info[0]
            if family not in buckets:
                buckets[family] = []
                order.append(family)
            buckets[family].append(info)
        interleaved: list[tuple] = []
        index = 0
        while True:
            added = False
            for family in order:
                items = buckets[family]
                if index < len(items):
                    interleaved.append(items[index])
                    added = True
            if not added:
                break
            index += 1
        return interleaved

    def _resolve(self, handler, job, deadline):
        """Share one pending OS lookup per origin, interleave families, and bound stalled lookups."""
        route = job.route
        key = route.host, route.port
        now = time.monotonic()
        with self._resolve_lock:
            entry = self._resolutions.get(key)
            stale = (entry is not None and not entry[0].done()
                     and now - entry[1] >= route.connect_timeout
                     and self._resolve_inflight.get(key, 0) < MAX_INFLIGHT_RESOLVES)
            if entry is None or entry[0].done() or stale:
                future: Future = Future()
                self._resolutions[key] = (future, now)
                self._resolve_inflight[key] = self._resolve_inflight.get(key, 0) + 1

                def resolve():
                    try:
                        infos = socket.getaddrinfo(*key, type=socket.SOCK_STREAM)
                        ordered = self._interleave_addresses(infos)
                        if not ordered:
                            raise OSError('No upstream addresses resolved')
                        future.set_result(ordered)
                    except (OSError, IndexError, UnicodeError) as exc:
                        future.set_exception(exc)
                    finally:
                        with self._resolve_lock:
                            self._resolve_inflight[key] = max(0, self._resolve_inflight.get(key, 1) - 1)

                try:
                    threading.Thread(target=resolve, daemon=True).start()
                except Exception as exc:
                    self._resolve_inflight[key] = max(0, self._resolve_inflight.get(key, 1) - 1)
                    if self._resolutions.get(key) == (future, now):
                        self._resolutions.pop(key, None)
                    raise OSError(f'Failed to start DNS resolver thread: {exc}') from exc
            else:
                future = entry[0]
        while not future.done():
            self._check_pending(handler, job)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            try:
                future.result(timeout=min(remaining, 0.05))
            except TimeoutError:
                continue
        self._check_pending(handler, job)
        if time.monotonic() >= deadline:
            raise TimeoutError
        return future.result()

    @staticmethod
    def _family_label(family: int) -> str:
        if family == socket.AF_INET6:
            return 'ipv6'
        if family == socket.AF_INET:
            return 'ipv4'
        return str(family)

    def _start_candidate(self, job, info, deadline) -> tuple[_UpstreamHandle, bool]:
        with self._revoke_lock:
            if self._is_revoked(job.capability):
                raise _Cancelled
            if self._background_refused(job.capability):
                raise DispatchRefused('broker-closing', 'Background admission is closed for shutdown')
            if time.monotonic() >= deadline:
                raise TimeoutError
            sock = socket.socket(info[0], socket.SOCK_STREAM)
            try:
                cancel_r, cancel_w = os.pipe()
            except OSError:
                sock.close()
                raise
            handle = _UpstreamHandle(False, sock, cancel_r, cancel_w, job.capability.token)
            try:
                sock.setblocking(False)
                os.set_blocking(cancel_r, False)
                os.set_blocking(cancel_w, False)
                error = sock.connect_ex(info[4])
                if error not in _PENDING_CONNECT:
                    raise OSError(error, os.strerror(error))
            except OSError:
                sock.close()
                os.close(cancel_r)
                os.close(cancel_w)
                raise
            self._active_upstreams.add(handle)
            return handle, error == 0

    def _check_cancel_or_closing(self, handler, job, handle: _UpstreamHandle | None = None) -> None:
        if (handle is not None and handle.cancelled) or self._is_revoked(job.capability):
            raise _Cancelled from None
        if _peer_closed(handler.connection):
            raise _ClientGone from None
        if self._background_refused(job.capability):
            raise DispatchRefused('broker-closing', 'Background admission is closed for shutdown')

    @staticmethod
    def _remaining_candidates(attempt: _Attempt, failed_tls_families: set[str]) -> list[tuple]:
        untried = [info for info in attempt._candidates
                   if (info[0], info[4]) not in attempt._failed_candidates]
        if not failed_tls_families:
            return untried
        return sorted(untried, key=lambda info: SpendBroker._family_label(info[0]) in failed_tls_families)

    def _connect(self, handler, job, attempt: _Attempt, deadline) -> _UpstreamHandle:
        attempt.phase = 'dns'
        attempt.dial_started = time.monotonic()
        candidates = self._resolve(handler, job, deadline)
        attempt._candidates = list(candidates)
        attempt._failed_candidates.clear()
        attempt._winner_key = None
        attempt._last_tcp_error = None
        if self._before_connect_lock_hook is not None:
            self._before_connect_lock_hook()
        self._check_pending(handler, job)
        return self._connect_candidates(handler, job, attempt, candidates, deadline)

    def _connect_candidates(self, handler, job, attempt: _Attempt, candidates: list[tuple],
                            deadline) -> _UpstreamHandle:
        attempt.phase = 'tcp'
        attempt._winner_key = None
        active: list[tuple[_UpstreamHandle, str, tuple]] = []
        next_index = 0
        next_start = time.monotonic()
        last_error: OSError | None = None
        last_error_family: str | None = None
        delay = max(0.0, job.route.happy_eyeballs_delay)

        def close_all(except_handle: _UpstreamHandle | None = None) -> None:
            kept: list[tuple[_UpstreamHandle, str, tuple]] = []
            while active:
                item, fam, key = active.pop()
                if item is except_handle:
                    kept.append((item, fam, key))
                else:
                    self._close_upstream(item)
            active.extend(kept)

        def raise_timeout():
            if attempt._last_tcp_error is not None:
                attempt.terminal_error = dict(attempt._last_tcp_error)
            raise TimeoutError

        try:
            while active or next_index < len(candidates):
                try:
                    self._check_pending(handler, job)
                except TimeoutError:
                    raise_timeout()
                if self._background_refused(job.capability):
                    raise DispatchRefused('broker-closing', 'Background admission is closed for shutdown')
                now = time.monotonic()
                if now >= deadline:
                    raise_timeout()
                if next_index < len(candidates) and (not active or now >= next_start):
                    info = candidates[next_index]
                    next_index += 1
                    family = self._family_label(info[0])
                    key = (info[0], info[4])
                    attempt.address_family = family
                    try:
                        handle, connected = self._start_candidate(job, info, deadline)
                    except TimeoutError:
                        raise_timeout()
                    except OSError as exc:
                        attempt._failed_candidates.add(key)
                        last_error = exc
                        last_error_family = family
                        attempt._last_tcp_error = dict(phase='tcp', family=family, error=type(exc).__name__)
                        next_start = time.monotonic()
                        continue
                    if connected:
                        close_all()
                        attempt.address_family = family
                        attempt._winner_key = key
                        return handle
                    active.append((handle, family, key))
                    next_start = time.monotonic() + delay
                    continue
                wait_until = min(deadline, next_start) if next_index < len(candidates) else deadline
                remaining = wait_until - time.monotonic()
                if remaining <= 0:
                    continue
                read_fds = [handler.connection, *(h.cancel_r for h, _, _ in active)]
                write_fds = [h.sock for h, _, _ in active]
                try:
                    ready_r, ready_w, _ = select.select(read_fds, write_fds, [], min(0.05, remaining))
                except (OSError, ValueError):
                    if any(h.cancelled for h, _, _ in active):
                        raise _Cancelled from None
                    self._check_cancel_or_closing(handler, job)
                    raise
                if any(h.cancelled or h.cancel_r in ready_r for h, _, _ in active):
                    raise _Cancelled
                if handler.connection in ready_r and _peer_closed(handler.connection):
                    raise _ClientGone
                if not ready_w:
                    continue
                for item in list(active):
                    handle, family, key = item
                    if handle.sock not in ready_w:
                        continue
                    try:
                        err = handle.sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                    except OSError as exc:
                        if handle.cancelled:
                            raise _Cancelled from None
                        err = exc.errno or 1
                    if err == 0:
                        active.remove(item)
                        close_all()
                        attempt.address_family = family
                        attempt._winner_key = key
                        return handle
                    active.remove(item)
                    self._close_upstream(handle)
                    attempt._failed_candidates.add(key)
                    last_error = OSError(err, os.strerror(err))
                    last_error_family = family
                    if not isinstance(last_error, TimeoutError):
                        attempt._last_tcp_error = dict(phase='tcp', family=family, error=type(last_error).__name__)
                    next_start = time.monotonic()
            self._check_cancel_or_closing(handler, job)
            if time.monotonic() >= deadline:
                raise_timeout()
            if last_error_family is not None:
                attempt.address_family = last_error_family
            if isinstance(last_error, TimeoutError) and attempt._last_tcp_error is not None:
                attempt.terminal_error = dict(attempt._last_tcp_error)
            raise last_error or OSError('No reachable upstream address')
        except BaseException:
            close_all()
            raise

    def _establish(self, handler, job, attempt: _Attempt, connect_deadline: float) -> _UpstreamHandle:
        try:
            return self._establish_candidates(handler, job, attempt, connect_deadline)
        except TimeoutError:
            if attempt.terminal_error is None and attempt._last_tcp_error is not None:
                attempt.terminal_error = dict(attempt._last_tcp_error)
            raise

    def _establish_candidates(self, handler, job, attempt: _Attempt, connect_deadline: float) -> _UpstreamHandle:
        route = job.route
        first = True
        failed_tls_families: set[str] = set()
        last_timeout: TimeoutError | None = None
        last_timeout_phase: str | None = None
        last_timeout_family: str | None = None

        def restore_timeout(exc: OSError | TimeoutError) -> TimeoutError:
            if attempt.phase == 'tcp' and attempt._last_tcp_error is not None:
                attempt.terminal_error = dict(attempt._last_tcp_error)
            elif not isinstance(exc, TimeoutError):
                attempt.terminal_error = dict(phase=attempt.phase, family=attempt.address_family,
                                              error=type(exc).__name__)
            if last_timeout_phase is not None:
                attempt.phase = last_timeout_phase
            if last_timeout_family is not None:
                attempt.address_family = last_timeout_family
            return last_timeout

        while True:
            if first:
                first = False
                try:
                    handle = self._connect(handler, job, attempt, connect_deadline)
                except (OSError, TimeoutError):
                    self._check_cancel_or_closing(handler, job)
                    raise
            else:
                remaining = self._remaining_candidates(attempt, failed_tls_families)
                if not remaining:
                    self._check_cancel_or_closing(handler, job)
                    raise last_timeout or OSError('No reachable upstream address')
                try:
                    handle = self._connect_candidates(handler, job, attempt, remaining, connect_deadline)
                except (OSError, TimeoutError) as exc:
                    self._check_cancel_or_closing(handler, job)
                    if last_timeout is not None and (not isinstance(exc, TimeoutError)
                                                     or attempt._last_tcp_error is not None):
                        raise restore_timeout(exc) from exc
                    raise
            try:
                self._check_cancel_or_closing(handler, job, handle)
            except BaseException:
                self._close_upstream(handle)
                raise
            if not route.tls:
                return handle
            family = attempt.address_family
            winner_key = attempt._winner_key
            if winner_key is not None:
                attempt._failed_candidates.add(winner_key)
            remaining = self._remaining_candidates(attempt, failed_tls_families)
            tls_started = time.monotonic()
            remaining_total = connect_deadline - tls_started
            if remaining_total <= 0:
                self._close_upstream(handle)
                self._check_cancel_or_closing(handler, job, handle)
                if attempt._last_tcp_error is not None:
                    attempt.terminal_error = dict(attempt._last_tcp_error)
                if last_timeout is not None:
                    if last_timeout_phase is not None:
                        attempt.phase = last_timeout_phase
                    if last_timeout_family is not None:
                        attempt.address_family = last_timeout_family
                    raise last_timeout
                raise TimeoutError()
            if remaining:
                tls_budget = min(route.tls_handshake_timeout, remaining_total / 2.0)
                tls_deadline = tls_started + tls_budget
            else:
                tls_deadline = connect_deadline
            io_ = _Io(handle, handler.connection, tls_deadline)
            try:
                attempt.phase = 'tls'
                self._tls(handle, route, io_)
                if attempt.tls_fallbacks:
                    elapsed_ms = (round((time.monotonic() - attempt.dial_started) * 1000)
                                  if attempt.dial_started is not None else None)
                    self._event('tls-fallback-succeeded', hold_id=attempt.hold_id, request_id=job.request_id,
                                family=attempt.address_family, elapsed_ms=elapsed_ms,
                                tls_fallbacks=[dict(item) for item in attempt.tls_fallbacks])
                return handle
            except (_Cancelled, _ClientGone):
                self._close_upstream(handle)
                raise
            except ssl.SSLCertVerificationError:
                self._close_upstream(handle)
                self._check_cancel_or_closing(handler, job, handle)
                raise
            except (TimeoutError, OSError) as exc:
                self._close_upstream(handle)
                self._check_cancel_or_closing(handler, job, handle)
                if isinstance(exc, TimeoutError):
                    last_timeout = exc
                    last_timeout_phase = attempt.phase
                    last_timeout_family = family
                if not remaining or time.monotonic() >= connect_deadline:
                    if last_timeout is not None and not isinstance(exc, TimeoutError):
                        raise restore_timeout(exc) from exc
                    raise (last_timeout or exc)
                elapsed_ms = round((time.monotonic() - tls_started) * 1000)
                if family is not None:
                    failed_tls_families.add(family)
                attempt.tls_fallbacks.append(
                    dict(family=family, phase='tls', error=type(exc).__name__, elapsed_ms=elapsed_ms))
                self._event('tls-fallback', hold_id=attempt.hold_id, request_id=job.request_id,
                            failed_family=family, error=type(exc).__name__, elapsed_ms=elapsed_ms,
                            remaining_candidates=len(remaining))
            except BaseException:
                self._close_upstream(handle)
                raise

    def _close_upstream(self, handle):
        with self._revoke_lock:
            self._active_upstreams.discard(handle)
            handle.sock.close()
            os.close(handle.cancel_r)
            os.close(handle.cancel_w)

    def _exchange(self, handler, job, attempt):
        route = job.route
        connect_deadline = min(time.monotonic() + route.connect_timeout, job.deadline)
        handle = self._establish(handler, job, attempt, connect_deadline)
        io_ = _Io(handle, handler.connection, connect_deadline)
        try:
            self._check_cancel_or_closing(handler, job, handle)
            io_.check()
            payload = self._http_request(job)
            attempt.phase = 'send'
            if job.capability.lane != 'player':
                with self._background_gate:
                    if self._is_revoked(job.capability):
                        raise _Cancelled
                    if self._background_closed:
                        raise DispatchRefused('broker-closing', 'Background admission is closed for shutdown')
                    attempt.dispatched = True
                    expires_wall = self.ledger.mark_dispatched(attempt.hold_id, diagnostic=attempt.transport_diagnostic())
            else:
                with self._revoke_lock:
                    if self._is_revoked(job.capability):
                        raise _Cancelled
                attempt.dispatched = True
                expires_wall = self.ledger.mark_dispatched(attempt.hold_id, diagnostic=attempt.transport_diagnostic())
            io_.deadline = min(time.monotonic() + route.connect_timeout + 5, job.deadline)

            io_.send_all(payload, expires_wall, attempt)
            attempt.phase = 'headers'
            io_.deadline = min(time.monotonic() + route.header_timeout, job.deadline)
            with http.client.HTTPResponse(_Shim(io_.raw()), method='POST') as response:
                response.begin()
                attempt.status = response.status
                attempt.phase = 'stream'
                sse_200 = response.status == 200 and response.headers.get_content_type() == 'text/event-stream'
                forward, truncated, capacity_candidate = self._stream(handler, job, attempt, response, io_)
        except (DispatchRefused, _Cancelled, _ClientGone):
            raise
        except (TimeoutError, OSError, ValueError):
            if not attempt.dispatched:
                self._check_cancel_or_closing(handler, job, handle)
            if handle.cancelled:
                raise _Cancelled from None
            raise
        finally:
            # Upstream is closed before any terminal accounting, including client EOF/write errors.
            self._close_upstream(handle)
            if attempt.failure_write is not None:
                attempt.failure_write.result()
        if truncated is None:
            # A complete pre-output Flex refusal is neutral. Ambiguous or charged 429s remain failures.
            attempt.capacity_deferred = capacity_candidate
            if not attempt.capacity_deferred:
                if attempt.status == 429 or attempt.provider_error is not None:
                    self._record_outcome(job, attempt, False)
                else:
                    self._record_outcome(job, attempt, True)
            if self._is_revoked(job.capability):
                raise _Cancelled
            try:
                forward()
            except (OSError, _ClientGone):
                return
            return
        self._check_pending(handler, job)
        if not attempt.sent_headers and attempt.failure_write is None and sse_200:
            raise truncated
        forward()
        # Keep the provider headers and buffered payload, and leave the downstream body incomplete.
        raise truncated

    def _dispatch(self, handler, job: _Request, attempt: _Attempt) -> None:
        diagnostic = {}
        release = 'pre-dispatch-abort'
        refused = None
        retry_after = None
        complete = False
        try:
            try:
                self._exchange(handler, job, attempt)
            except (DispatchRefused, _Cancelled, _ClientGone):
                raise
            except (TimeoutError, OSError, http.client.HTTPException, ValueError, IndexError):
                if not attempt.dispatched:
                    self._check_cancel_or_closing(handler, job)
                raise
            complete = True
        except DispatchRefused as exc:
            release = exc.code
            diagnostic = dict(aborted=exc.code)
            refused = (402, exc.code, str(exc))
        except (_Cancelled, _ClientGone) as exc:
            reason = 'revoked' if isinstance(exc, _Cancelled) else 'client-disconnect'
            release = 'revoked-before-dispatch' if reason == 'revoked' else 'client-closed-before-dispatch'
            diagnostic = dict(aborted=reason)
            self._event('upstream-aborted', reason=reason, dispatched=attempt.request_started, request_id=job.request_id)
            if not attempt.capacity_deferred and (attempt.status == 429 or attempt.provider_error is not None):
                self._record_outcome(job, attempt, False)
            if reason == 'revoked':
                refused = (402, 'broker-revoked', 'The broker is revoked')
        except TimeoutError:
            release = 'deadline-before-dispatch'
            transport = attempt.transport_diagnostic()
            diagnostic = dict(stall='deadline', **transport)
            self._record_outcome(job, attempt, False)
            self._event('upstream-stall', hold_id=attempt.hold_id, request_id=job.request_id, **transport)
            refused = (504, 'upstream-stall', 'Upstream produced no output before its deadline')
        except sqlite3.Error as exc:
            release = 'ledger-unavailable'
            diagnostic = dict(accounting_error=type(exc).__name__)
            self._event('ledger-write-failed', operation='dispatch', hold_id=attempt.hold_id,
                        request_id=job.request_id, error=type(exc).__name__)
            refused = (503, 'ledger-unavailable', 'Spend ledger is temporarily unavailable')
            retry_after = CONCURRENCY_RETRY_AFTER_SECONDS
        except (OSError, http.client.HTTPException, ValueError, IndexError) as exc:
            release = 'connect-failed'
            transport = attempt.transport_diagnostic()
            diagnostic = dict(transport=type(exc).__name__, **transport)
            self._record_outcome(job, attempt, False)
            self._event('upstream-failed', hold_id=attempt.hold_id, request_id=job.request_id,
                        error=type(exc).__name__, **transport)
            refused = (502, 'upstream-failed', type(exc).__name__)
        finally:
            job.upstream_dispatched |= attempt.request_started
            handler.close_connection = True
            try:
                self._finish_attempt(job, attempt, diagnostic, release=release)
            finally:
                if attempt.probe:
                    self._release_probe(job, attempt.id)
        if refused is not None and not attempt.sent_headers:
            self._refuse(handler, job, *refused, retry_after=retry_after)
        elif complete and not self._is_revoked(job.capability):
            try:
                handler.end_chunks()
            except OSError:
                pass

    def _record_outcome(self, job, attempt, success):
        if not attempt.recorded and (not success or attempt.probe):
            attempt.recorded = True
            try:
                self.ledger.rate_breaker_record(job.route_key, attempt.id, success)
            except sqlite3.Error as exc:
                self._event('ledger-write-failed', operation='record-breaker', error=type(exc).__name__,
                            request_id=job.request_id, hold_id=attempt.hold_id)

    def _record_failure_while_streaming(self, job, attempt):
        # Keep reading upstream and watching for client EOF while the ledger's writer is busy.
        pending = attempt.failure_write = Future()

        def record():
            try:
                self._record_outcome(job, attempt, False)
            except Exception as exc:
                pending.set_exception(exc)
            else:
                pending.set_result(None)

        threading.Thread(target=record, name='broker-failure-record', daemon=True).start()

    def _finish_attempt(self, job, attempt, diagnostic, *, release):
        if attempt.request_started:
            self._settle(job, attempt, diagnostic)
        else:
            release_hold = self.ledger.release_unsent if attempt.dispatched else self.ledger.release_pre_dispatch
            self._cleanup_write(partial(release_hold, attempt.hold_id, reason=release,
                                        diagnostic=attempt.transport_diagnostic() | diagnostic),
                                operation='release-hold', hold_id=attempt.hold_id, request_id=job.request_id)

    def _tls(self, handle: _UpstreamHandle, route: ProviderRoute, io_: _Io) -> None:
        context = route.ssl_context or ssl.create_default_context()
        with self._revoke_lock:
            if handle.cancelled:
                raise _Cancelled
            raw = handle.sock
            handle.wrap_guard = raw.dup()
        try:
            wrapped = context.wrap_socket(raw, server_hostname=route.host, do_handshake_on_connect=False)
            with self._revoke_lock:
                if handle.cancelled:
                    wrapped.close()
                    raw.close()
                    raise _Cancelled
                handle.sock = wrapped
        finally:
            with self._revoke_lock:
                handle.wrap_guard.close()
                handle.wrap_guard = None
        if self._during_tls_handshake_hook is not None:
            self._during_tls_handshake_hook()
        io_.handshake()

    @staticmethod
    def _http_request(job: _Request) -> bytes:
        route = job.route
        headers = dict(job.headers)
        headers.update({'Host': route.parts.netloc.rsplit('@', 1)[-1], 'Accept-Encoding': 'identity',
                        'Content-Length': str(len(job.body)), 'Connection': 'close'})
        head = f'POST {route.path(job.path)} HTTP/1.1\r\n' + ''.join(f'{k}: {v}\r\n' for k, v in headers.items())
        return head.encode('latin-1') + b'\r\n' + job.body

    def _stream(self, handler, job, attempt, response, io_: _Io):
        route = job.route
        sse = response.headers.get_content_type() == 'text/event-stream'
        identity = (response.getheader('content-encoding') or 'identity').lower() == 'identity'
        if not identity:
            raise ValueError('Upstream returned an unsupported content encoding')
        pending = bytearray()
        partial = bytearray()
        frame = bytearray()
        last = time.monotonic()
        semantic_output = False
        flex = job.request.get('service_tier') == 'flex'
        capacity_error = False
        ambiguous = False
        trailing_cr = False
        truncated = None

        def forward():
            failure = attempt.failure_write
            if failure is not None:
                if not failure.done():
                    return
                failure.result()
                io_.on_poll = None
            if not attempt.sent_headers:
                self._begin_response(handler, job, attempt, response)
            if pending:
                self._write_chunk(handler, job, pending)
                pending.clear()

        def record_failure():
            self._record_failure_while_streaming(job, attempt)
            io_.on_poll = forward

        # This also counts gateway 520–524 like 502–504; the caller owns HTTP retries.
        if response.status >= 500 or response.status == 429 and not flex:
            record_failure()
        while True:
            if response.isclosed() or (not response.chunked and response.length == 0):
                break
            io_.deadline = min(last + route.semantic_idle_timeout, job.deadline)
            io_.check()
            try:
                chunk = response.read1(65536)
            except http.client.IncompleteRead as exc:
                # read1 already returned the body bytes. Any exc.partial here is chunk framing.
                truncated = exc
                break
            if not chunk:
                if response.length:
                    truncated = http.client.IncompleteRead(b'', response.length)
                break
            if len(attempt.received) + len(chunk) > MAX_RESPONSE:
                raise ResponseTooLarge('upstream response exceeded its byte limit')
            attempt.received += chunk
            progress = not sse
            if sse:
                # CR terminates a line immediately. Skip its LF if it arrives in the next read.
                data = chunk[1:] if trailing_cr and chunk.startswith(b'\n') else chunk
                trailing_cr = chunk.endswith(b'\r')
                *lines, tail = _SSE_LINE_ENDING.split(data)
                if lines and partial:
                    partial.extend(lines[0])
                    lines[0] = partial
                    partial = bytearray()
                partial.extend(tail)
                for item in lines:
                    if item:
                        frame.extend(item + b'\n')
                    elif frame:
                        kind = sse_event_kind(frame)
                        if kind == 'progress':
                            ambiguous = True
                        if flex and not ambiguous:
                            event = next(response_events(frame, strict=True), None)
                            data_lines = [line[5:].strip() for line in frame.splitlines() if line.startswith(b'data:')]
                            if event is None:
                                ambiguous |= bool(data_lines) and data_lines != [b'[DONE]']
                            else:
                                ambiguous |= not _zero_usage(event)
                            if kind == 'error':
                                capacity_error = (not semantic_output and not progress and not ambiguous
                                                  and event is not None and _flex_capacity_error(event))
                        progress |= kind is not None
                        if kind == 'error' and response.status == 200 and attempt.provider_error is None:
                            attempt.provider_error = (route.provider.response_error(bytes(frame))
                                                      or {'kind': 'provider-error-event'})
                            if ambiguous or not capacity_error:
                                record_failure()
                        frame.clear()
            if progress:
                semantic_output = True
                last = time.monotonic()
            pending += chunk
            if response.isclosed() or (not response.chunked and response.length == 0):
                break
            if semantic_output or response.status == 429 or attempt.failure_write is not None:
                forward()
        if (truncated is None and sse and response.status == 200 and not semantic_output
                and not any(usage_events(attempt.received))):
            raise TimeoutError
        capacity_candidate = flex and response.status == 200 and capacity_error and not ambiguous and not (frame or partial)
        if flex and response.status == 429 and not sse:
            body = attempt.received.strip()
            event = next(response_events(body, strict=True), None)
            capacity_candidate = (not body or event is not None and body.startswith(b'{')
                                  and _flex_capacity_error(event, http_429=True) and _zero_usage(event))
        return forward, truncated, capacity_candidate

    @staticmethod
    def _limit_client_write(handler, job):
        remaining = job.deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError
        handler.connection.settimeout(min(READ_TIMEOUT, remaining))

    def _begin_response(self, handler, job, attempt, response):
        self._limit_client_write(handler, job)
        attempt.sent_headers = True
        handler.begin_response(response)

    def _write_chunk(self, handler, job, pending):
        self._limit_client_write(handler, job)
        handler.write_chunk(bytes(pending))

    def _settle(self, job: _Request, attempt: _Attempt, diagnostic: dict | None = None) -> None:
        job.upstream_dispatched |= attempt.request_started
        route = job.route
        diagnostic = dict(diagnostic or {}, request_id=job.request_id, actor_id=job.actor_id, status=attempt.status)
        if attempt.tls_fallbacks:
            diagnostic.setdefault('family', attempt.address_family)
            diagnostic.setdefault('tls_fallbacks', [dict(item) for item in attempt.tls_fallbacks])
        if attempt._last_tcp_error is not None and attempt.terminal_error != attempt._last_tcp_error:
            diagnostic.setdefault('last_tcp_error', dict(attempt._last_tcp_error))
        if attempt.provider_error is not None:
            diagnostic['response_error'] = attempt.provider_error
        fields = dict(operation='settle-hold', hold_id=attempt.hold_id, request_id=job.request_id)
        if attempt.capacity_deferred:
            self._cleanup_write(partial(self.ledger.defer_capacity, attempt.hold_id, diagnostic=diagnostic), **fields)
            return
        if attempt.status == 403:
            refusal_class = _refusal_class(attempt.received)
            diagnostic['refusal_class'] = refusal_class
            self._event('upstream-refusal', request_id=job.request_id, status=403, refusal_class=refusal_class)
        records = list(usage_events(attempt.received))
        cost = None
        if route.provider.usage_cost is not None:
            for record in records:
                try:
                    reported = route.provider.usage_cost(record)
                    if reported is not None:
                        cost = reported if cost is None else max(cost, reported)
                except (ValueError, DecimalException) as exc:
                    diagnostic['accounting_error'] = type(exc).__name__
        estimate = None
        if cost is None:
            try:
                estimate = route.provider.estimate(route.prices[job.model], token_usage(records))
            except (ValueError, DecimalException) as exc:
                diagnostic['accounting_error'] = type(exc).__name__
        amount = cost if cost is not None else estimate
        if amount is not None and amount > Decimal(job.hold_usd):
            diagnostic['above_hold'] = True
        self._cleanup_write(partial(self.ledger.settle_hold, attempt.hold_id, cost, estimated_usd=estimate,
                                    diagnostic=diagnostic), **fields)


def _peer_closed(connection: socket.socket) -> bool:
    try:
        if not select.select([connection], [], [], 0)[0]:
            return False
        return connection.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT) == b''
    except BlockingIOError:
        return False
    except (OSError, ValueError):
        return True


def _exact_json_equal(a: object, b: object) -> bool:
    """Compare decoded JSON values strictly by type so 0/1 never match False/True."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_exact_json_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_exact_json_equal(x, y) for x, y in zip(a, b, strict=True))
    return a == b


class _Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    timeout = READ_TIMEOUT
    broker: SpendBroker

    def log_message(self, *_args):
        pass

    def refuse(self, status: int, code: str, message: str, *, dispatched: bool = False,
               retry_after: int | None = None) -> None:
        data = json.dumps(dict(error=dict(type='broker_refusal', code=code, message=message))).encode()
        self.close_connection = True
        try:
            self.send_response(status)
            self.send_header('content-type', 'application/json')
            self.send_header('content-length', str(len(data)))
            self.send_header(REFUSAL_HEADER, code)
            self.send_header(DISPATCHED_HEADER, '1' if dispatched else '0')
            if retry_after is not None:
                self.send_header('retry-after', str(retry_after))
            if code == 'body-size':
                self.send_header('x-should-retry', 'false')
            self.send_header('connection', 'close')
            self.end_headers()
            self.wfile.write(data)
            self.wfile.flush()
            if code == 'body-size':
                # Closing with an unread upload can turn a delivered 413 into a
                # client write error. Give the client time to receive the refusal.
                self.connection.shutdown(socket.SHUT_WR)
                deadline = time.monotonic() + REFUSAL_DRAIN_SECONDS
                while (remaining := deadline - time.monotonic()) > 0:
                    self.connection.settimeout(remaining)
                    if not self.rfile.read1(64 << 10):
                        break
        except OSError:
            pass

    def begin_response(self, response) -> None:
        try:
            self.send_response(response.status)
            for name in RESPONSE_HEADERS:
                value = response.headers.get(name)
                if value is not None:
                    self.send_header(name, value)
            self.send_header('transfer-encoding', 'chunked')
            self.send_header('connection', 'close')
            self.end_headers()
        except OSError as exc:
            raise _ClientGone from exc

    def write_chunk(self, data: bytes) -> None:
        if not data:
            return
        try:
            self.wfile.write(b'%x\r\n%s\r\n' % (len(data), data))
        except OSError as exc:
            raise _ClientGone from exc

    def end_chunks(self) -> None:
        try:
            self.wfile.write(b'0\r\n\r\n')
        except OSError:
            pass
        self.close_connection = True

    def do_GET(self):
        match = re.fullmatch(CAPABILITY_PATH.pattern + STATUS_PATH, self.path)
        if match is None:
            return self.refuse(404, 'route-not-allowed', 'Route not allowed')
        token = match.group(1)
        capability = self.broker._capability(token)
        if capability is None:
            return self.refuse(401, 'unknown-capability', 'Unknown broker capability')
        if self.broker._is_revoked(capability):
            return self.refuse(402, 'broker-revoked', 'This broker capability is revoked')
        route = self.broker.routes[capability.route]
        self.close_connection = True
        self.send_response(204)
        self.send_header('connection', 'close')
        self.send_header('X-Enactive-Envelope-Id', self.broker.ledger.envelope_id)
        self.send_header('X-Enactive-Route-Lane', capability.lane)
        self.send_header('X-Enactive-Model-Ids', ','.join(sorted(route.prices)))
        self.end_headers()

    def do_POST(self):
        self.close_connection = True
        self.broker.serve_request(self)
