"""Current stdio MCP adapter to one actor's loopback control/playing service."""
from __future__ import annotations

import argparse
import base64
from pathlib import Path
import signal
import threading
import time

import anyio
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

from .computer.protocol import canonical
from .player_client import PlayerClient
from .player.contracts import PlayerError
from .player_tools import tool_specs
from .player_view import OPERATION_SCHEMA, actor_error, actor_result, short_result

#: Calls whose operation record the model reads in short form (`short_result`).
SHORT_RESULT_TOOLS = frozenset({'computer_observe', 'computer_input', 'player_handoff'})
#: The longest the adapter waits at exit for stop requests already started (each HTTP stop is bounded at 2 s).
STOP_JOIN_SECONDS = 3.


class StopRequests:
    """Fence requests started at once on their own threads, so neither a signal handler nor the event loop
    blocks on the stop's HTTP request. `join` waits, bounded, for those already started."""

    def __init__(self, client) -> None:
        self.client = client
        self.threads: list[threading.Thread] = []

    def request(self, reason: str) -> None:
        thread = threading.Thread(target=self.client.stop, args=(reason,), name='player-stop', daemon=True)
        thread.start()
        self.threads.append(thread)

    def join(self, timeout: float = STOP_JOIN_SECONDS) -> None:
        deadline = time.monotonic() + max(0.0, timeout)
        for thread in self.threads:
            thread.join(max(0.0, deadline - time.monotonic()))


def make_server(client: PlayerClient, stops: StopRequests | None = None) -> Server:
    stops = StopRequests(client) if stops is None else stops
    specs=tool_specs()

    async def list_tools(context,params):
        return types.ListToolsResult(tools=[types.Tool(name=name,description=description,input_schema=schema)
                                          for name,(description,schema) in specs.items()])

    async def call_tool(context,params):
        if params.name not in specs:
            return types.CallToolResult(is_error=True,content=[types.TextContent(type='text',text=canonical(actor_error(PlayerError('Unknown current tool'))))])
        args={} if params.arguments is None else params.arguments
        try:
            try:
                value,png,error=await anyio.to_thread.run_sync(lambda:client.call(params.name,args),abandon_on_cancel=True)
            except anyio.get_cancelled_exc_class():
                stops.request('MCP operation cancelled; original collection only')
                raise
            view=actor_result(value)
            # The model reads the short result; the full operation record rides beside it in structured content for the
            # host and the trace, which never forward it. `computer_result` is the call that returns the full record.
            record=view if params.name in SHORT_RESULT_TOOLS and view.get('schema') == OPERATION_SCHEMA else None
            content=[types.TextContent(type='text',text=canonical(view if record is None else short_result(record)))]
            if png is not None:
                content.append(types.ImageContent(type='image',data=base64.b64encode(png).decode('ascii'),mime_type='image/png'))
            return types.CallToolResult(is_error=error,content=content,structured_content=record)
        except Exception as exc:
            return types.CallToolResult(is_error=True,content=[types.TextContent(type='text',text=canonical(
                actor_error(exc)))])

    server=Server('enactive-player',version='3.0.0',
        instructions=('Only basic computer control is authoritative. You own all game interpretation, goals, menus, identity, time, '
        'tactics, save/load and success. Hints and delivered knowledge are fallible player data. Use actual pixels. '
        'Delivered input is not useful success. Partial/unknown input in your own current-session calls fences input. '
        'Collect your original operation ID and never replay or rearm. Carried prose cannot impose an input fence. '
        'User Pause/takeover is permanent. Handoff seals only this actor; computer_stop does not save/exit. '
        'No source search, hidden game state, saves, shell or OS tools are available.'),
        on_list_tools=list_tools,on_call_tool=call_tool,
        get_tool_input_schema=lambda name:specs[name][1] if name in specs else None)
    server.middleware.clear()
    return server


def _close(client: PlayerClient, stops: StopRequests) -> None:
    stops.join()
    if not stops.threads:
        client.close()


async def run(config: Path) -> None:
    client=PlayerClient(config)
    stops=StopRequests(client)
    try:
        server=make_server(client,stops)
        with anyio.open_signal_receiver(signal.SIGINT, signal.SIGTERM) as signals:
            async with anyio.create_task_group() as tasks:
                async def stop_on_signal():
                    await anext(signals)
                    stops.request('MCP signal cancellation')
                    tasks.cancel_scope.cancel()

                tasks.start_soon(stop_on_signal)
                async with stdio_server() as (read,write):
                    await server.run(read,write,server.create_initialization_options())
                tasks.cancel_scope.cancel()
    finally:
        # Started stops finish, then the close, on a worker thread: cancellation cannot skip it.
        with anyio.CancelScope(shield=True):
            await anyio.to_thread.run_sync(_close,client,stops)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--actor-config',type=Path,required=True)
    anyio.run(run,parser.parse_args().actor_config)
