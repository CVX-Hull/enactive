"""Supervisor-owned loopback spend broker (`spend-authorization/2`).

One local HTTP server shared by the foreground player, reflection, live curator/hygiene and Sleep.
It holds the upstream provider credential and pins the upstream origin and routing; hosts receive only
scoped capability URLs (`http://127.0.0.1:<port>/cap/<token>`). Every request takes a hold from the
single rolling envelope (`tools/spend_authorization.py`), is forwarded over a revocable nonblocking
transport and settles best-effort: exact provider cost when reported, a token estimate when the
stream was cut, otherwise a diagnosed `missing_usage` row. Nothing here ever wedges or revokes the
envelope because usage was missing.

Request order, which Emergency Pause (`revoke_all`) can interrupt at every step without a race:
validate token and correlation headers, check the persisted rate breaker, place the hold, check the
client is still there, then (under the short `_revoke_lock`, never doing blocking I/O) check revocation
and start a nonblocking connect whose handle Pause can cancel. TLS and the request/response multiplex
on `(socket, cancel pipe, client)`, so Pause or a client disconnect closes the upstream at once.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from decimal import Decimal, DecimalException
import errno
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
import ssl
import threading
import time
from urllib.parse import urlsplit

from harness.curator.proxy import (FORWARD_HEADERS, MAX_BODY, MAX_RESPONSE, READ_TIMEOUT, Price, Provider,
                                   ResponseTooLarge, body_token_bound, is_sse_semantic_event, refusal, usage_of)
from harness.finish_up import CAUSE_SPEND_RESERVE, read_finish_up_request, request_finish_up
from harness.money import format_usd
from tools.spend_authorization import Ledger

REFUSAL_HEADER = 'X-Enactive-Broker-Refusal'
ACTOR_HEADER = 'X-Enactive-Actor-Id'
REQUEST_HEADER = 'X-Enactive-Request-Id'
RESPONSE_HEADERS = ('content-type', 'request-id', 'x-request-id', 'retry-after', 'retry-after-ms', 'x-should-retry')
CAPABILITY_PATH = re.compile(r'/cap/([0-9a-f]{64})')
_CORRELATION = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}')
_PENDING_CONNECT = (0, errno.EINPROGRESS, errno.EWOULDBLOCK)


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
    """Stable per-session prompt-cache key; the player and its reflection share one, so successor
    actors keep cache locality. Derived from the mechanical session id, never random."""
    family = 'player' if lane in ('player', 'reflection') else lane
    return f'{family}-' + hashlib.sha256(f'enactive-session-affinity/1:{family}:{session}'.encode()).hexdigest()[:32]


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
    betas: frozenset[str] = frozenset()
    routing: dict | None = None
    connect_timeout: float = 10.0
    header_timeout: float = 60.0
    semantic_idle_timeout: float = 120.0
    absolute_timeout: float = 960.0
    retry_backoff: float = 0.5

    def __post_init__(self):
        parts = urlsplit(self.upstream)
        if parts.scheme not in ('https', 'http') or not parts.hostname or parts.query or parts.fragment:
            raise ValueError('Upstream must be an http(s) origin with an optional base path')
        if not self.key or not self.prices:
            raise ValueError('A broker route needs a key and frozen prices')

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


@dataclass(frozen=True)
class _Capability:
    token: str
    lane: str
    session: str
    route: str
    actor_id: str | None
    session_dir: Path | None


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
    route_key: str = ''
    is_sse: bool = field(default=False)


class _Io:
    """Multiplexes one upstream socket with its cancel pipe and the client connection."""

    def __init__(self, handle: _UpstreamHandle, client: socket.socket):
        self.handle, self.client, self.monitor_client = handle, client, True
        self.deadline = time.monotonic() + 60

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

    def wait(self, write: bool = False) -> None:
        """Block until the upstream is ready, `deadline` passes (TimeoutError), or a cancel/EOF arrives."""
        handle = self.handle
        while True:
            if handle.cancelled:
                raise _Cancelled
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            reads = [handle.cancel_r] + ([self.client] if self.monitor_client else [])
            writes = []
            try:
                (writes if write else reads).append(handle.sock)
                ready = select.select(reads, writes, [], min(remaining, 1.0))
            except (OSError, ValueError):
                if handle.cancelled:
                    raise _Cancelled from None
                raise
            if handle.cancel_r in ready[0] or handle.cancelled:
                raise _Cancelled
            if self.client in ready[0] and self.client_gone():
                raise _ClientGone
            if handle.sock in ready[0] or handle.sock in ready[1]:
                return

    def connect_done(self) -> None:
        self.wait(write=True)
        error = self.handle.sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
        if error:
            raise OSError(error, os.strerror(error))

    def send_all(self, data: bytes) -> None:
        view = memoryview(data)
        while view:
            try:
                sent = self.handle.sock.send(view)
            except (BlockingIOError, ssl.SSLWantWriteError):
                self.wait(write=True)
                continue
            except ssl.SSLWantReadError:
                self.wait()
                continue
            except (OSError, ValueError):
                if self.handle.cancelled:
                    raise _Cancelled from None
                raise
            view = view[sent:]

    def handshake(self) -> None:
        while True:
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


class SpendBroker:
    def __init__(self, ledger: Ledger, routes: dict[str, ProviderRoute] | ProviderRoute, *,
                 host: str = '127.0.0.1', port: int = 0, instance_id: str | None = None, max_events: int = 2000):
        if isinstance(routes, ProviderRoute):
            routes = {routes.name: routes}
        if not routes:
            raise ValueError('A broker needs at least one pinned route')
        if host != '127.0.0.1':
            raise ValueError('The spend broker binds loopback 127.0.0.1 only')
        self.ledger, self.routes = ledger, dict(routes)
        self.host, self._port = host, port
        self.instance_id = instance_id or 'broker-' + secrets.token_hex(8)
        self.events: deque[dict] = deque(maxlen=max_events)
        self._tokens: dict[str, _Capability] = {}
        self._revoked = False
        self._revoked_tokens: set[str] = set()
        self._revoke_lock = threading.Lock()
        self._active_upstreams: set[_UpstreamHandle] = set()
        self._stopping = threading.Event()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        # Deterministic fault-injection points; None in production.
        self._before_connect_lock_hook = None
        self._during_tls_handshake_hook = None
        self.recovered: list[dict] = []

    # -- lifecycle ------------------------------------------------------------------------
    def start(self) -> int:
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
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self._server.server_port

    @property
    def port(self) -> int:
        return self._server.server_port

    def shutdown(self) -> None:
        self._stopping.set()
        self.revoke_all()
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._thread.join(5)

    # -- capabilities and revocation ---------------------------------------------------------
    def issue_token(self, lane: str, session: str, *, actor_id: str | None = None, session_dir: Path | None = None,
                    route: str | None = None) -> dict:
        if lane not in ('player', 'reflection', 'curator', 'sleep'):
            raise ValueError(f'Unsupported lane {lane!r}')
        if route is None:
            if len(self.routes) != 1:
                raise ValueError('Name the broker route for this capability')
            route = next(iter(self.routes))
        if route not in self.routes:
            raise ValueError('Unknown broker route')
        token = secrets.token_hex(32)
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
        if handle.sock is not None:
            try:
                handle.sock.close()
            except OSError:
                pass

    def revoke_token(self, token: str) -> None:
        with self._revoke_lock:
            self._revoked_tokens.add(token)
            for handle in self._active_upstreams:
                if handle.token == token:
                    self._cancel(handle)

    def revoke_all(self) -> None:
        with self._revoke_lock:
            self._revoked = True
            for handle in self._active_upstreams:
                self._cancel(handle)

    def _is_revoked(self, token: str) -> bool:
        return self._revoked or token in self._revoked_tokens

    def _event(self, event: str, **fields) -> None:
        self.events.append(dict(event=event, time=time.time(), **fields))

    # -- one request ---------------------------------------------------------------------------
    def serve_request(self, handler: '_Handler') -> None:
        refuse = handler.refuse
        match = re.fullmatch(r'/cap/([0-9a-f]{64})(/.*)', handler.path.split('?', 1)[0])
        capability = self._tokens.get(match.group(1)) if match else None
        if capability is None:
            return refuse(401, 'unknown-capability', 'Unknown broker capability')
        if self._is_revoked(capability.token):
            return refuse(402, 'broker-revoked', 'This broker capability is revoked')
        route = self.routes[capability.route]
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
        if not 0 <= length <= MAX_BODY:
            return refuse(413, 'body-size', 'Body length missing or too large')
        body = handler.rfile.read(length)
        if len(body) != length:
            return refuse(400, 'incomplete-body', 'Incomplete body')
        try:
            request = json.loads(body)
            reason = refusal(route.provider, request)
            if reason is None and route.routing is not None and request.get('provider') != route.routing:
                reason = 'provider routing must be the pinned routing'
            body = json.dumps(request, separators=(',', ':')).encode()
        except (ValueError, TypeError, RecursionError):
            return refuse(400, 'malformed-body', 'Body must be well-formed JSON')
        if reason:
            return refuse(400, 'request-not-allowed', reason)
        model = request.get('model')
        price = route.prices.get(model) if isinstance(model, str) else None
        limit = request.get(route.provider.output_field)
        if price is None:
            return refuse(400, 'unpriced-model', f'model {model!r} has no frozen price')
        if type(limit) is not int or not 0 < limit <= route.max_output_tokens:
            return refuse(400, 'output-limit', f'output limit must be between 1 and {route.max_output_tokens}')
        tokens = (route.provider.prompt_bound or body_token_bound)(model, body, request)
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
        job = _Request(capability, route, path, body, request, model, format_usd(price.reservation(tokens, limit)),
                       actor_id, request_id, headers, route_key=f'{route.name}:{capability.lane}')
        stalled: list[str] = []
        try:
            for attempt in (0, 1):
                if attempt and (self._stopping.wait(route.retry_backoff) or self._is_revoked(capability.token)):
                    break
                if self._attempt(handler, job, stalled, final=attempt == 1) != 'retry':
                    break
        finally:
            self._settle_stalled(stalled)

    def _attempt(self, handler: '_Handler', job: _Request, stalled: list[str], *, final: bool) -> str:
        ledger, capability, route = self.ledger, job.capability, job.route
        now = time.time()
        if not ledger.rate_breaker_admit(job.route_key, now):
            self._refuse(handler, job, 402, 'rate-breaker-open', 'The route failure-loop breaker is open')
            return 'done'
        outcome = None
        try:
            finish_up = False
            if capability.lane == 'player' and capability.session_dir is not None:
                try:
                    finish_up = read_finish_up_request(capability.session_dir, capability.session) is not None
                except (OSError, ValueError):
                    finish_up = False
            decision = ledger.place_hold(
                ledger.envelope_id, capability.session, capability.lane, job.hold_usd, self.instance_id,
                now + route.absolute_timeout + 60, actor_id=job.actor_id, request_id=job.request_id,
                finish_up=finish_up, now=now)
            if not decision.admitted:
                if decision.code == 'spend-reserve-reached' and capability.lane == 'player' \
                        and capability.session_dir is not None:
                    try:
                        request_finish_up(capability.session_dir, capability.session, CAUSE_SPEND_RESERVE, now,
                                          max(ledger.expires_wall(), now),
                                          reason='Foreground spend reached protected finish-up reserve')
                    except (OSError, ValueError) as exc:
                        self._event('finish-up-request-failed', error=type(exc).__name__, session=capability.session)
                self._refuse(handler, job, 402, decision.code, decision.message)
                return 'done'
            hold_id = decision.hold_id
            self._settle_stalled(stalled)  # the retry's hold exists now; the stalled attempt is closed upstream
            if _peer_closed(handler.connection):
                ledger.release_pre_dispatch(hold_id, reason='client-closed-before-dispatch')
                handler.close_connection = True
                return 'done'
            result, outcome = self._dispatch(handler, job, hold_id, final)
            if result == 'retry':
                stalled.append(hold_id)
            return result
        finally:
            if outcome == 'recorded':
                pass
            elif outcome is None:
                ledger.rate_breaker_cancel_probe(job.route_key)
            else:
                ledger.rate_breaker_record(job.route_key, outcome)

    def _settle_stalled(self, stalled: list[str]) -> None:
        while stalled:
            self.ledger.settle_hold(stalled.pop(), None, diagnostic=dict(stall='no-output-before-deadline'))

    def _refuse(self, handler, job, status, code, message):
        self._event('broker-refusal', code=code, lane=job.capability.lane, session=job.capability.session,
                    actor_id=job.actor_id, request_id=job.request_id)
        handler.refuse(status, code, message)

    def _dispatch(self, handler, job: _Request, hold_id: str, final: bool) -> tuple[str, bool | None]:
        """Returns (`done` | `retry`, breaker outcome: True success, False failure, None neither)."""
        ledger, route, capability = self.ledger, job.route, job.capability
        try:
            info = socket.getaddrinfo(route.host, route.port, type=socket.SOCK_STREAM)[0]
            family, address = info[0], info[4]
        except OSError as exc:
            ledger.release_pre_dispatch(hold_id, reason='resolve-failed')
            ledger.rate_breaker_record(job.route_key, False)
            handler.refuse(502, 'upstream-unreachable', type(exc).__name__)
            return 'done', 'recorded'
        if self._before_connect_lock_hook is not None:
            self._before_connect_lock_hook()
        handle = None
        connect_error = 0
        with self._revoke_lock:
            if not self._is_revoked(capability.token):
                sock = socket.socket(family, socket.SOCK_STREAM)
                sock.setblocking(False)
                cancel_r, cancel_w = os.pipe()
                os.set_blocking(cancel_r, False)
                os.set_blocking(cancel_w, False)
                handle = _UpstreamHandle(False, sock, cancel_r, cancel_w, capability.token)
                self._active_upstreams.add(handle)
                connect_error = sock.connect_ex(address)
        if handle is None:
            ledger.release_pre_dispatch(hold_id, reason='revoked-before-dial')
            self._refuse(handler, job, 402, 'broker-revoked', 'The broker is revoked')
            return 'done', None
        io_ = _Io(handle, handler.connection)
        state = dict(dispatched=False, sent=False, received=bytearray(), status=None)
        try:
            if connect_error not in _PENDING_CONNECT:
                raise OSError(connect_error, os.strerror(connect_error))
            io_.deadline = time.monotonic() + route.connect_timeout
            io_.connect_done()
            if route.tls:
                self._tls(handle, route, io_)
            if handle.cancelled:
                raise _Cancelled
            if io_.client_gone():
                raise _ClientGone
            ledger.mark_dispatched(hold_id)
            state['dispatched'] = True
            start = time.monotonic()
            absolute = start + route.absolute_timeout
            io_.deadline = min(start + route.connect_timeout + 5, absolute)
            io_.send_all(self._http_request(job))
            io_.deadline = min(time.monotonic() + route.header_timeout, absolute)
            response = http.client.HTTPResponse(_Shim(io_.raw()), method='POST')
            response.begin()
            state['status'] = response.status
            return self._stream(handler, job, hold_id, response, io_, state, absolute, final)
        except TimeoutError:
            if not state['sent'] and not final:
                self._event('upstream-stall', hold_id=hold_id, request_id=job.request_id, retry=True)
                return 'retry', False
            self._settle(hold_id, job, state, complete=False, diagnostic=dict(stall='deadline'))
            ledger.rate_breaker_record(job.route_key, False)
            if not state['sent']:
                handler.refuse(504, 'upstream-stall', 'Upstream produced no output before its deadline')
            handler.close_connection = True
            return 'done', 'recorded'
        except _Cancelled:
            return self._aborted(handler, job, hold_id, state, 'revoked'), None
        except _ClientGone:
            return self._aborted(handler, job, hold_id, state, 'client-disconnect'), None
        except (OSError, ssl.SSLError, http.client.HTTPException, ResponseTooLarge, ValueError) as exc:
            if handle.cancelled:
                return self._aborted(handler, job, hold_id, state, 'revoked'), None
            if not state['dispatched']:
                ledger.release_pre_dispatch(hold_id, reason='connect-failed')
            else:
                self._settle(hold_id, job, state, complete=False, diagnostic=dict(transport=type(exc).__name__))
            ledger.rate_breaker_record(job.route_key, False)
            if not state['sent']:
                handler.refuse(502, 'upstream-failed', type(exc).__name__)
            handler.close_connection = True
            return 'done', 'recorded'
        finally:
            with self._revoke_lock:
                self._active_upstreams.discard(handle)
                for descriptor in (handle.cancel_r, handle.cancel_w):
                    try:
                        os.close(descriptor)
                    except OSError:
                        pass
                try:
                    if handle.sock is not None:
                        handle.sock.close()
                except OSError:
                    pass

    def _aborted(self, handler, job, hold_id, state, reason) -> str:
        if state['dispatched']:
            self._settle(hold_id, job, state, complete=False, diagnostic=dict(aborted=reason))
        else:
            self.ledger.release_pre_dispatch(hold_id, reason=reason)
        self._event('upstream-aborted', reason=reason, dispatched=state['dispatched'], request_id=job.request_id)
        if reason == 'revoked' and not state['sent']:
            self._refuse(handler, job, 402, 'broker-revoked', 'The broker is revoked')
        handler.close_connection = True
        return 'done'

    def _tls(self, handle: _UpstreamHandle, route: ProviderRoute, io_: _Io) -> None:
        context = route.ssl_context or ssl.create_default_context()
        raw = handle.sock
        try:
            wrapped = context.wrap_socket(raw, server_hostname=route.host, do_handshake_on_connect=False)
        except (OSError, ValueError):
            if handle.cancelled:
                raise _Cancelled from None
            raise
        with self._revoke_lock:
            if handle.cancelled:
                wrapped.close()
                raise _Cancelled
            handle.sock = wrapped
            if handle.cancelled:  # defensive: the flag only changes under the lock
                raise _Cancelled
        if self._during_tls_handshake_hook is not None:
            self._during_tls_handshake_hook()
        io_.deadline = time.monotonic() + route.connect_timeout
        io_.handshake()

    @staticmethod
    def _http_request(job: _Request) -> bytes:
        route = job.route
        headers = dict(job.headers)
        headers.update({'Host': route.parts.netloc.rsplit('@', 1)[-1], 'Accept-Encoding': 'identity',
                        'Content-Length': str(len(job.body)), 'Connection': 'close'})
        head = f'POST {route.path(job.path)} HTTP/1.1\r\n' + ''.join(f'{k}: {v}\r\n' for k, v in headers.items())
        return head.encode('latin-1') + b'\r\n' + job.body

    def _stream(self, handler, job, hold_id, response, io_: _Io, state, absolute, final):
        route = job.route
        sse = (response.headers.get_content_type() == 'text/event-stream')
        encoding = (response.getheader('content-encoding') or 'identity').lower()
        received = state['received']
        pending = bytearray()
        line = b''
        last = time.monotonic()
        sent = False
        while True:
            io_.deadline = min(last + route.semantic_idle_timeout, absolute)
            if time.monotonic() >= io_.deadline:
                raise TimeoutError  # keepalive bytes keep arriving but no semantic progress
            chunk = response.read1(65536)
            if not chunk:
                break
            if len(received) + len(chunk) > MAX_RESPONSE:
                raise ResponseTooLarge('upstream response exceeded its byte limit')
            received += chunk
            progress = not sse
            if sse:
                line += chunk
                *lines, line = line.split(b'\n')
                progress = any(is_sse_semantic_event(item) for item in lines)
            if progress:
                last = time.monotonic()
            pending += chunk
            if progress or sent:
                if not sent:
                    handler.begin_response(response)
                    sent = state['sent'] = True
                handler.write_chunk(bytes(pending))
                pending.clear()
        if response.length:
            raise http.client.IncompleteRead(b'', response.length)
        failure = response.status >= 500 or response.status == 429
        self._settle(hold_id, job, state, complete=encoding == 'identity', clean_status=response.status)
        self.ledger.rate_breaker_record(job.route_key, not failure)
        if not sent:
            handler.begin_response(response)
            sent = state['sent'] = True
            handler.write_chunk(bytes(pending))
        handler.end_chunks()
        return 'done', 'recorded'

    def _settle(self, hold_id, job: _Request, state, *, complete: bool, diagnostic: dict | None = None,
                clean_status: int | None = None) -> None:
        route, received = job.route, bytes(state['received'])
        price = route.prices[job.model]
        diagnostic = dict(diagnostic or {})
        diagnostic.update(request_id=job.request_id, actor_id=job.actor_id, status=state['status'])
        usage = usage_of(received) if received else None
        cost = None
        if usage is not None:
            try:
                cost = route.provider.cost(price, usage, received)
            except (ValueError, TypeError, AttributeError, KeyError, DecimalException, RecursionError):
                cost = _token_estimate(price, usage)
            if cost is not None and (not cost.is_finite() or cost < 0):
                cost = None
        elif clean_status is not None and clean_status >= 400 and complete:
            cost = Decimal(0)  # an error status without usage was refused before generation
        if cost is not None and cost > Decimal(job.hold_usd):
            diagnostic['above_hold'] = True
        if cost is not None and complete:
            self.ledger.settle_hold(hold_id, cost, diagnostic=diagnostic)
        else:
            self.ledger.settle_hold(hold_id, None, estimated_usd=cost, diagnostic=diagnostic)


def _token_estimate(price: Price, usage: dict) -> Decimal | None:
    prompt = usage.get('prompt_tokens')
    if prompt is None:
        prompt = sum(usage.get(name, 0) for name in ('input_tokens', 'cache_creation_input_tokens',
                                                     'cache_read_input_tokens'))
    output = usage.get('completion_tokens', usage.get('output_tokens'))
    if not isinstance(prompt, int) or not isinstance(output, int) or prompt < 0 or output < 0:
        return None
    return price.at(prompt).charge(prompt, output)


def _peer_closed(connection: socket.socket) -> bool:
    try:
        if not select.select([connection], [], [], 0)[0]:
            return False
        return connection.recv(1, socket.MSG_PEEK | socket.MSG_DONTWAIT) == b''
    except BlockingIOError:
        return False
    except (OSError, ValueError):
        return True


class _Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    timeout = READ_TIMEOUT
    broker: SpendBroker

    def log_message(self, *_args):
        pass

    def refuse(self, status: int, code: str, message: str) -> None:
        data = json.dumps(dict(error=dict(type='broker_refusal', code=code, message=message))).encode()
        self.close_connection = True
        try:
            self.send_response(status)
            self.send_header('content-type', 'application/json')
            self.send_header('content-length', str(len(data)))
            self.send_header(REFUSAL_HEADER, code)
            self.send_header('connection', 'close')
            self.end_headers()
            self.wfile.write(data)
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
        self.refuse(404, 'route-not-allowed', 'Route not allowed')

    def do_POST(self):
        self.close_connection = True
        self.broker.serve_request(self)
