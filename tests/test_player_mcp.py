"""Signal cancellation for the stdio adapter without an HTTP service."""
from contextlib import asynccontextmanager
import os
import signal
from types import SimpleNamespace

import anyio
import pytest

from harness import player_mcp


@pytest.mark.parametrize('sig', [signal.SIGTERM, signal.SIGINT])
def test_signal_requests_actor_stop_outside_the_handler(tmp_path, monkeypatch, sig):
    seen = []
    client = SimpleNamespace(stop=seen.append, close=lambda: pytest.fail('signal must stop the actor'))

    @asynccontextmanager
    async def stdio():
        yield None, None

    async def serve(*_):
        os.kill(os.getpid(), sig)
        assert not seen
        await anyio.sleep_forever()

    server = SimpleNamespace(run=serve, create_initialization_options=lambda: None)
    monkeypatch.setattr(player_mcp, 'PlayerClient', lambda _: client)
    monkeypatch.setattr(player_mcp, 'stdio_server', stdio)
    monkeypatch.setattr(player_mcp, 'make_server', lambda *_: server)

    async def run():
        with anyio.fail_after(3):
            await player_mcp.run(tmp_path / 'actor.json')

    anyio.run(run)
    assert seen == ['MCP signal cancellation']
