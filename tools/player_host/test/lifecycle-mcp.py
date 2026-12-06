"""Use the shared mechanical double with the production handoff argument boundary."""
import json
import os
import runpy
import sys
import time
from pathlib import Path

# Publish process identity before startup can reach third-party imports.
pid = Path(sys.argv[2])
pid.write_text(str(os.getpid()))
pid.with_name(pid.name + '.env').write_text(json.dumps(dict(os.environ)))
if len(sys.argv) > 3:
    time.sleep(float(sys.argv.pop(3)))

from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult

_original_run = MCPServer.run


def run(server, *args, **kwargs):
    fixture_handoff = server._tool_manager.get_tool('player_handoff').fn
    fixture_handoff.__globals__['ACTOR'] = 'actor-3'
    record = fixture_handoff.__globals__['record']

    async def player_handoff(summary: str, intent: str, cites: list[str] | None = None) -> CallToolResult:
        arguments = dict(summary=summary, intent=intent)
        if cites is not None:
            arguments['cites'] = cites
        record(dict(forwarded_handoff=arguments))
        mode = intent.removeprefix('Fixture handoff mode: ') if intent.startswith('Fixture handoff mode: ') else 'complete'
        return await fixture_handoff(summary=summary, mode=mode, intent=intent, cites=cites)

    server.remove_tool('player_handoff')
    server.add_tool(player_handoff)
    return _original_run(server, *args, **kwargs)


MCPServer.run = run
runpy.run_path(str(Path(__file__).resolve().parents[3] / 'tests/fixtures/player_host_mcp.py'), run_name='__main__')
