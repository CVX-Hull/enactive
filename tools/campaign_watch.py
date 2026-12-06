"""Private HTTP worker for campaign_supervision; no provider credentials or game inputs."""
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import threading
import time
from urllib.parse import urlsplit

from harness.computer.protocol import decode_json
from harness.evaluation.core.sources import MANIFEST_SCHEMA
from harness.watch_terminal import read_watch_start
from harness.spectator_assets import PAGE_POLICY, WEB, static_file

PAGES = {'/api/status'}
MAX_BODY = 4 * 1024 * 1024
# Owner Pause reasons (ADR008 item 5). The reason is recorded; the custodian never sees it. A Pause is
# never refused over its reason: a missing or unknown one is recorded as `unspecified`.
PAUSE_REASONS = ('loop', 'fault', 'spend', 'other')
UNSPECIFIED = 'unspecified'
PAUSE_RECORDED = (*PAUSE_REASONS, UNSPECIFIED)
# The viewer is read-only and outside supervision: bounded, typed, never trusted.
VIEW_TIMEOUT = 2.
VIEW_MEDIA = {'application/json', 'image/png'}
VIEW_STATUSES = {200, 400, 404, 405, 409, 413}  # The viewer contract's pass-through statuses.
VIEW_SLOTS = 8
VIEW_PATH = re.compile(r"/api/view/[A-Za-z0-9_./=&?%,|:+~!'()*-]*")


class ViewerRefused(Exception):
    """The viewer answered, but not with something this gateway may pass on."""


def gateway(package: Path, session: str, source_commit: str, upstream: int, pause,
            *, viewer_port: int, web: Path = WEB, connection_factory=HTTPConnection) -> ThreadingHTTPServer:
    """Bind the spectator ingress to the supervisor's own Pause arbiter."""
    with (package/'manifest.json').open('rb') as stream:
        manifest_bytes = stream.read(1048577)
    manifest = decode_json(manifest_bytes, 1048576)
    if (type(manifest) is not dict or manifest.get('schema') != MANIFEST_SCHEMA
            or manifest.get('session') != session or manifest.get('source_commit') != source_commit):
        raise ValueError('Worker has no current exclusively reserved supervision')
    manifest_sha256 = sha256(manifest_bytes).hexdigest()
    opening = read_watch_start(package, expected_session=session,
                               expected_manifest_sha256=manifest_sha256,
                               expected_claim_id=manifest['lineage']['claim_id'])
    if opening['viewer_port'] != viewer_port or opening['source_commit'] != source_commit:
        raise ValueError('Worker has no current exclusively reserved supervision')
    source_pattern = re.compile(re.escape(session)+r'-[0-9]+')
    view_slots = threading.BoundedSemaphore(VIEW_SLOTS)

    def relay(path):
        connection = connection_factory('127.0.0.1', upstream, timeout=2)
        try:
            connection.request('GET', path)
            response = connection.getresponse()
            data = response.read(MAX_BODY+1)
            if len(data) > MAX_BODY:
                raise ValueError('Spectator body exceeds this launcher limit')
            return response.status, data, response.getheader('Content-Type')
        finally:
            connection.close()

    def forward_view(path):
        """GET one viewer route under a total deadline and size cap; JSON and PNG only."""
        end = time.monotonic()+VIEW_TIMEOUT
        connection = connection_factory('127.0.0.1', viewer_port, timeout=VIEW_TIMEOUT)
        try:
            connection.request('GET', path)
            response = connection.getresponse()
            media = (response.getheader('Content-Type') or '').split(';')[0].strip().lower()
            declared = response.getheader('Content-Length')
            if response.status not in VIEW_STATUSES:
                raise OSError(f'Viewer returned HTTP {response.status}')
            if media not in VIEW_MEDIA:
                raise ViewerRefused('Viewer response type is not allowed')
            if declared is not None and (not declared.isdigit() or int(declared) > MAX_BODY):
                raise ViewerRefused('Viewer response exceeds the size cap')
            data = bytearray()
            while len(data) <= MAX_BODY:
                remaining = end-time.monotonic()
                if remaining <= 0:
                    raise TimeoutError('Viewer response exceeded the deadline')
                if connection.sock is not None:
                    connection.sock.settimeout(remaining)
                chunk = response.read1(65536)
                if not chunk:
                    break
                data += chunk
            if len(data) > MAX_BODY:
                raise ViewerRefused('Viewer response exceeds the size cap')
            return response.status, bytes(data), media
        finally:
            connection.close()

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(4)

        def log_message(self, *args):
            pass

        def reply(self, status, data, media):
            self.send_response(status)
            for key, value in {'Content-Type': media or 'application/octet-stream',
                'Content-Length': str(len(data)), 'Cache-Control': 'no-store',
                'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': PAGE_POLICY}.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

        def reply_json(self, status, **value):
            self.reply(status, json.dumps(value).encode(), 'application/json')

        def scoped(self):
            host = f'127.0.0.1:{self.server.server_port}'
            origin = self.headers.get('Origin')
            return self.headers.get('Host') == host and origin in (None, 'http://'+host)

        def do_GET(self):
            if not self.scoped():
                self.send_error(403); return
            if self.path.startswith('/api/view/'):
                self.view(); return
            if self.path in PAGES or (self.path.startswith('/api/source/')
                    and source_pattern.fullmatch(self.path[12:])):
                try:
                    status, data, media = relay(self.path)
                except (OSError, ValueError):
                    self.reply_json(503, error='Original spectator unavailable'); return
            else:
                found = static_file(web, urlsplit(self.path).path)
                if found is None:
                    self.send_error(404); return
                status, (data, media) = 200, found
            self.reply(status, data, media)

        def view(self):
            # Own connection and bounded slots: a slow viewer cannot delay Pause or status.
            if VIEW_PATH.fullmatch(self.path) is None or '..' in self.path:
                self.send_error(404); return
            if not view_slots.acquire(blocking=False):
                self.reply_json(503, viewer='unavailable'); return
            try:
                status, data, media = forward_view(self.path)
            except ViewerRefused:
                self.reply_json(502, error='Viewer response refused'); return
            except (OSError, ValueError):
                self.reply_json(503, viewer='unavailable'); return
            finally:
                view_slots.release()
            self.reply(status, data, media)

        def pause_reason(self):
            """The reason as given when valid, else `unspecified`; a bad body never refuses the stop."""
            try:
                length = int(self.headers.get('Content-Length') or 0)
                form = json.loads(self.rfile.read(length)) if 0 < length <= 512 else None
            except (OSError, TypeError, ValueError, OverflowError):
                return UNSPECIFIED
            reason = form.get('reason') if type(form) is dict and set(form) == {'reason'} else None
            return reason if type(reason) is str and reason in PAUSE_REASONS else UNSPECIFIED

        def do_POST(self):
            if (not self.scoped() or self.path != '/api/pause'
                    or self.headers.get('Content-Type') != 'application/json'):
                self.send_error(403); return
            status, result = pause(self.pause_reason())
            self.reply_json(status, **result)

    class GatewayServer(ThreadingHTTPServer):
        # Browsers open many parallel ES module connections on initial load; avoid socketserver's backlog=5 drops.
        request_queue_size = 128

    return GatewayServer(('127.0.0.1', 0), Handler)
