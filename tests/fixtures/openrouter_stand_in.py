"""One loopback OpenRouter stand-in for `$0` tests: real chat-completions shapes and a numeric `usage.cost`.

It serves `/api/v1/chat/completions` on `127.0.0.1:0`. A streamed request receives OpenRouter's server-sent
events: a `: OPENROUTER PROCESSING` comment, the tool-call or content delta, the finish chunk, a final chunk
with `usage` (whose `cost` is a JSON number) and `[DONE]`. A non-streamed request receives one completion
object. The usage records are the recorded pilot records in `tests/fixtures/provider-usage-cost.json`, so
the player host, the spend broker and the curator read the cost exactly as they read a real response.

Each request goes to one programmable lane:

- `sleep`: a non-streamed request (the Sleep consolidation call); the handler returns the proposal object.
- `player`: a request offering the player tools (`computer_*`, `player_*`); the handler returns tool calls.
- `curator`: any other streamed request; by default the scripted curator session in `tests.curator_stand_in`.

It makes no network request beyond loopback and spends nothing.
"""
from __future__ import annotations

import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
from typing import Callable

ROUTE = '/api/v1/chat/completions'
USAGE_CASES = Path(__file__).with_name('provider-usage-cost.json')
Calls = list[tuple[str, dict]] | None


def pilot_usage(name: str) -> dict:
    """A recorded OpenRouter usage record (numeric `cost`) from the shared provider-usage fixture."""
    cases = json.loads(USAGE_CASES.read_bytes())['cases']
    return copy.deepcopy(next(case['usage'] for case in cases if case['name'] == name))


TOOL_USAGE = 'pilot: tool call, streamed'
TEXT_USAGE = 'pilot: plain reply, streamed as the host sends it'
COMPLETION_USAGE = 'pilot: plain reply, not streamed'
CACHE_WRITE_USAGE = 'pilot: long prompt, first time (cache write), streamed'


def recorded_usage(kind: str, calls: Calls) -> dict:
    """The default record per lane: the pilot's non-streamed reply for Sleep, else its tool or text turn."""
    return pilot_usage(COMPLETION_USAGE if kind == 'sleep' else TOOL_USAGE if calls else TEXT_USAGE)


def message_text(message: dict) -> str:
    content = message.get('content')
    if isinstance(content, str):
        return content
    return ''.join(part.get('text', '') for part in content or [] if isinstance(part, dict))


def sse(chunks: list[dict]) -> bytes:
    return (b': OPENROUTER PROCESSING\n\n' + b''.join(b'data: ' + json.dumps(c).encode() + b'\n\n' for c in chunks)
            + b'data: [DONE]\n\n')


def stream(calls: Calls, usage: dict | None, turn: int, *, text: str = 'done') -> bytes:
    """One streamed assistant turn: tool calls (or `text`), the finish chunk and the usage chunk."""
    delta = dict(role='assistant')
    if calls:
        delta['tool_calls'] = [dict(index=i, id=f'call-{turn}-{i}', type='function',
                                    function=dict(name=name, arguments=json.dumps(arguments)))
                               for i, (name, arguments) in enumerate(calls)]
    else:
        delta['content'] = text
    head = dict(id=f'gen-{turn}', model='stand-in-backend', provider='stand-in')
    chunks = [dict(head, choices=[dict(index=0, delta=delta, finish_reason=None)]),
              dict(head, choices=[dict(index=0, delta={}, finish_reason='tool_calls' if calls else 'stop')])]
    if usage is not None:
        chunks.append(dict(head, choices=[], usage=usage))
    return sse(chunks)


def completion(content: str, usage: dict, turn: int = 0) -> bytes:
    """One non-streamed completion object."""
    return json.dumps(dict(id=f'gen-{turn}', model='stand-in-backend', provider='stand-in', object='chat.completion',
                           choices=[dict(index=0, finish_reason='stop',
                                         message=dict(role='assistant', content=content))],
                           usage=usage)).encode()


class LoopbackServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # A proxy that closes a kept-alive connection resets it; that is not a failure of the stand-in.
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def serve(handler: type[BaseHTTPRequestHandler]) -> tuple[LoopbackServer, str]:
    """Start a loopback server on an ephemeral port; return it and its exact origin."""
    server = LoopbackServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, name='openrouter-stand-in', daemon=True).start()
    return server, f'http://127.0.0.1:{server.server_port}'


def lane(body: dict) -> str:
    if not body.get('stream'):
        return 'sleep'
    names = {tool.get('function', {}).get('name', '') for tool in body.get('tools') or [] if isinstance(tool, dict)}
    return 'player' if any(name.startswith(('computer_', 'player_')) for name in names) else 'curator'


def _curator(body: dict) -> Calls:
    from tests.curator_stand_in import script
    return script(body['messages'])


class OpenRouterStandIn:
    """Programmable `player`, `curator` and `sleep` lanes behind one loopback origin.

    `player(body)` and `curator(body)` return tool calls (`[(name, arguments)]`) or None for a text turn;
    `sleep(body)` returns the proposal object (or None). `usage(lane, calls)` returns the usage record
    (default `recorded_usage`). `requests` records every request in arrival order.
    """

    def __init__(self, *, player: Callable[[dict], Calls] | None = None, curator: Callable[[dict], Calls] = _curator,
                 sleep: Callable[[dict], dict | None] | None = None,
                 usage: Callable[[str, Calls], dict] = recorded_usage):
        self.handlers = dict(player=player, curator=curator, sleep=sleep)
        self.usage_for = usage
        self.requests: list[dict] = []
        self.usage: list[dict] = []
        self.lock = threading.Lock()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def reply(self, status: int, media: str, data: bytes) -> None:
                self.send_response(status)
                self.send_header('content-type', media)
                self.send_header('content-length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['content-length'])))
                kind = lane(body)
                with outer.lock:
                    outer.requests.append(dict(path=self.path, lane=kind, body=body,
                                               headers={k.lower(): v for k, v in self.headers.items()}))
                handler = outer.handlers[kind]
                if self.path != ROUTE or handler is None:
                    self.reply(404, 'application/json', json.dumps(dict(error=dict(code=404))).encode())
                    return
                turn = sum(1 for m in body['messages'] if m.get('role') == 'assistant')
                if kind == 'sleep':
                    usage = outer.usage_for(kind, None)
                    data, media = completion(json.dumps(handler(body)), usage, turn), 'application/json'
                else:
                    calls = handler(body)
                    usage = outer.usage_for(kind, calls)
                    data, media = stream(calls, usage, turn), 'text/event-stream'
                with outer.lock:
                    outer.usage.append(dict(lane=kind, usage=usage))
                self.reply(200, media, data)

        self.server, self.origin = serve(Handler)

    def lane_requests(self, kind: str) -> list[dict]:
        with self.lock:
            return [request for request in self.requests if request['lane'] == kind]

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()
