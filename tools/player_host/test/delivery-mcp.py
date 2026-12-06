"""Real application/MCP over the existing receiver stand-in, with frozen knowledge."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tests import player_service_fixture as fixture

knowledge = sys.argv.pop(1)
if '--unknown-input' in sys.argv:
    sys.argv.remove('--unknown-input')

    class UnknownInputChannel(fixture.Channel):
        def send_prepared(self, identity, kind, value, deadline):
            self.unknown = kind == 'input'
            return super().send_prepared(identity, kind, value, deadline)

    fixture.Channel = UnknownInputChannel
if knowledge != '-':
    sys.argv.extend(['--knowledge', knowledge])
fixture.main()
