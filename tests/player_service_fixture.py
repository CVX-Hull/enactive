"""Current real HTTP/MCP composition over a receiver double; no game or API.

Used by the player-host adapter's synthetic provider tests. It cannot qualify native delivery,
actor succession across a live game, or gameplay outcomes.
"""
from pathlib import Path
import sys
import argparse

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

import json
import anyio

from harness.application import Application
from harness.computer.runtime import ComputerRuntime
from harness.player.journal import Journal
from harness.player.knowledge import empty
from harness.player_mcp import run
from harness.server import serve
from tests.test_computer_runtime import Channel, Process


def write_empty_knowledge(directory: Path) -> Path:
    path = directory / 'delivered-knowledge.json'
    path.write_text(json.dumps(empty()))
    return path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stdio',action='store_true',required=True)
    parser.add_argument('--actor-id', choices=('actor-1',))
    parser.add_argument('--knowledge', type=Path)
    parser.add_argument('--workspace',type=Path,required=True)
    args=parser.parse_args()
    directory=args.workspace
    channel=Channel()
    runtime=ComputerRuntime(directory, 'a'*32, channel, Process())
    memory=Journal(directory/'player.sqlite3')
    knowledge=args.knowledge if args.knowledge is not None else write_empty_knowledge(directory)
    application=Application(runtime,memory,directory/'contexts',knowledge=knowledge)
    server,thread=serve(application,0)
    actor=runtime.add_actor()
    assert actor['actor_id'] == 'actor-1'
    config=directory/'actor.json'
    config.write_text(json.dumps(dict(schema='player-adapter/2',base_url=f'http://127.0.0.1:{server.server_port}',
        session=runtime.session,**actor)))
    config.chmod(0o600)
    try:
        anyio.run(run,config)
    finally:
        server.shutdown();server.server_close();thread.join(2)
        runtime.close();memory.close()


if __name__ == '__main__':
    main()
