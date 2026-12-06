"""Loopback mechanical HTTP transport; composition is injected, never imported."""
from __future__ import annotations

import hmac
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
from urllib.parse import unquote, urlsplit

from .computer.protocol import ControlError, canonical, closed, decode_json
from .computer.runtime import request_identity
from .contracts import COMPUTER_PAUSE


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False
    allow_reuse_address = False


def serve(application, port: int, *, operator_stopped: threading.Event | None = None,
          fence_token: str | None = None,
          supervisor_pause_url: str | None = None) -> tuple[LocalServer, threading.Thread]:
    if (fence_token is None) != (supervisor_pause_url is None) or fence_token == '':
        raise ControlError('Supervised Pause requires both a fence token and a supervisor URL')
    supervisor = urlsplit(supervisor_pause_url) if supervisor_pause_url is not None else None
    if supervisor is not None and (
        supervisor.scheme != 'http' or supervisor.hostname != '127.0.0.1' or not supervisor.port
        or supervisor.netloc != f'127.0.0.1:{supervisor.port}' or supervisor.path != '/api/pause'
        or supervisor.query or supervisor.fragment
    ):
        raise ControlError('Supervisor Pause URL must select the loopback Pause route')
    pause_lock = threading.Lock()
    pause_result = None

    def fence() -> dict:
        nonlocal pause_result
        with pause_lock:
            if pause_result is None:
                if operator_stopped is not None:
                    operator_stopped.set()
                pause_result = dict(schema=COMPUTER_PAUSE, session=application.runtime.session,
                                    stop=application.stop('Operator Pause'))
            return pause_result

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(30)

        def log_message(self, *args):
            pass

        def _origin(self) -> None:
            expected = f'127.0.0.1:{self.server.server_port}'
            if self.headers.get('Host') != expected:
                raise ControlError('Only the selected loopback host is supported')
            origin = self.headers.get('Origin')
            if origin is not None and origin != 'http://' + expected:
                raise ControlError('Cross-origin access refused')

        def reply(self, status: int, data: bytes, media: str, *, immutable: bool = False):
            self.send_response(status)
            self.send_header('Content-Type', media)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'private,max-age=31536000,immutable' if immutable else 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def json_reply(self, status: int, value: object):
            self.reply(status, (canonical(value)+'\n').encode('utf-8'), 'application/json; charset=utf-8')

        def do_GET(self):
            try:
                self._origin()
                path = urlsplit(self.path)
                if path.query or path.fragment:
                    raise ControlError('Query/fragment routes are unsupported')
                if path.path == '/api/status':
                    self.json_reply(200, application.status())
                elif path.path.startswith('/api/source/'):
                    identity = unquote(path.path.removeprefix('/api/source/'))
                    # Public spectator reads only this mechanical session, not
                    # the selected player's historical knowledge store.
                    # The spectator verifies retained bytes without invoking
                    # actor-side source-failure fencing or issuing a source.
                    state, _, png = application.runtime.store.read_source_bytes(identity)
                    if state == 'retained':
                        self.reply(200, png, 'image/png', immutable=True)
                    else:
                        self.json_reply(410 if state == 'evicted' else 404, dict(state=state))
                else:
                    self.json_reply(404, dict(error='Unknown current route'))
            except (OSError, ValueError) as exc:
                self.json_reply(400, dict(schema='player-error/1', error=type(exc).__name__, reason=str(exc)[:600], submission='none'))

        def do_POST(self):
            identity = actor = None
            try:
                self._origin()
                if self.path == '/internal/fence':
                    if fence_token is None:
                        self.json_reply(404, dict(error='Unknown current route'))
                        return
                    supplied = self.headers.get('X-Enactive-Fence-Token', '')
                    if not hmac.compare_digest(supplied.encode('latin-1'), fence_token.encode('utf-8')):
                        self.json_reply(403, dict(error='Supervisor fence capability required'))
                        return
                if self.headers.get('Content-Type','').split(';')[0] != 'application/json':
                    raise ControlError('Only JSON mutations are supported')
                length = int(self.headers.get('Content-Length','0'))
                if not 0 < length <= 1048576:
                    raise ControlError('JSON body must be within 1 MiB')
                body = self.rfile.read(length)
                value = decode_json(body,1048576)
                if self.path == '/api/pause' and supervisor is not None:
                    self._forward_pause(body)
                    return
                if self.path in ('/internal/fence', '/api/pause'):
                    closed(value, set())
                    self.json_reply(200, fence())
                    return
                authorization = self.headers.get('Authorization','')
                if not authorization.startswith('Bearer '):
                    raise ControlError('Actor capability required')
                token = authorization.removeprefix('Bearer ')
                actor = application.runtime.authorize(token)
                if self.path == '/api/actor-retire':
                    closed(value,{'session'})
                    if value['session'] != application.runtime.session:
                        raise ControlError('Actor retirement belongs to another session')
                    self.json_reply(200,application.runtime.retire_actor(actor))
                    return
                if self.path == '/api/actor-stop':
                    closed(value,{'session','reason'})
                    if value['session'] != application.runtime.session or not isinstance(value['reason'],str):
                        raise ControlError('Actor stop belongs to another session')
                    self.json_reply(200,application.runtime.stop_actor(token,value['reason'][:600]))
                    return
                if self.path == '/api/player-source':
                    closed(value,{'source_id'})
                    try:
                        _, png = application.source(value['source_id'],actor)
                    except Exception as exc:
                        reason = getattr(exc, 'reason', None)
                        if isinstance(reason, str) and reason in ('unknown-or-out-of-scope', 'missing', 'integrity-failed', 'image-limit', 'evicted'):
                            self.json_reply(410 if reason == 'evicted' else 404,
                                            dict(schema='player-error/1', error='SourceUnavailable', reason=reason, submission='none'))
                            return
                        raise
                    self.reply(200,png,'image/png')
                    return
                if self.path != '/api/tool':
                    self.json_reply(404,dict(error='Unknown current route'))
                    return
                closed(value,{'operation_id','tool','arguments'})
                identity = request_identity(value['operation_id'])
                result, _ = application.call(token,value['tool'],value['arguments'],identity)
                # Images use a separate exact-source read; no base64 in HTTP.
                self.json_reply(200, dict(schema='player-response/1',value=result))
            except (OSError, ValueError, TypeError) as exc:
                self._failure(exc,actor,identity)
            except Exception as exc:
                self._failure(exc,actor,identity)

        def _forward_pause(self, body: bytes):
            connection = HTTPConnection('127.0.0.1', supervisor.port, timeout=4.5)
            try:
                connection.request('POST', supervisor.path, body, {'Content-Type': 'application/json'})
                response = connection.getresponse()
                status = response.status
                value = decode_json(response.read(1048577), 1048576)
            except (OSError, ValueError, HTTPException):
                self.json_reply(502, dict(error='Supervisor Pause response unavailable'))
            else:
                self.json_reply(status, value)
            finally:
                connection.close()

        def _failure(self, exc, actor, identity):
            submission = 'none'
            if identity and actor:
                try:
                    submission = application.submission_status(actor,identity)
                except Exception:
                    submission = 'uncertain'
            try:
                self.json_reply(400 if submission == 'none' else 409,
                    dict(schema='player-error/1',error=type(exc).__name__,reason=str(exc)[:600],
                         operation_id=identity,submission=submission))
            except (OSError,ValueError):
                pass

    server = LocalServer(('127.0.0.1',port),Handler)
    if supervisor is not None and supervisor.port == server.server_port:
        server.server_close()
        raise ControlError('Supervisor Pause URL cannot target the custodian')
    thread = threading.Thread(target=server.serve_forever,name='computer-http',daemon=True)
    thread.start()
    return server,thread
