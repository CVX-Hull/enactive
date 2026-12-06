"""Real spectator/gateway UI over labelled synthetic pixels; no game or provider.

This test-only manifest cannot pass the production campaign package validator.
The rehearsal exercises the page and an explicit browser Pause, not native effects.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import threading
import time
from contextlib import contextmanager
from secrets import token_hex

from PIL import Image, ImageDraw

from harness.application import Application
from harness.computer.protocol import DEFAULT_STORAGE_POLICY
from harness.computer.runtime import ComputerRuntime
from harness.player.journal import Journal
from harness.server import serve
from tests.test_computer_runtime import Channel, Process
from tools.campaign_supervision import PauseArbiter, _fence, free_loopback_port
from tools.campaign_watch import gateway
from tools.campaign_resume import atomic_sidecar
from harness.watch_terminal import write_watch_start_atomic

ROOT = Path(__file__).resolve().parents[1]
SESSION = 'a'*32


class FixturePixels(Channel):
    def __init__(self):
        super().__init__()
        pixels = Image.new('RGB', (640, 360), '#e8f3f8')
        ImageDraw.Draw(pixels).multiline_text((30, 120),
            'BROWSER UI FIXTURE - NO GAME\n\nSynthetic pixels. No player or provider running.', fill='#16364a')
        encoded = io.BytesIO(); pixels.save(encoded, format='PNG'); self.png = encoded.getvalue()

    def send_prepared(self, *args):
        value, png = super().send_prepared(*args)
        if value['frame'] is not None:
            value['frame'].update(width=640, height=360, window_width=640, window_height=360,
                                  viewport=[0, 0, 640, 360], presented_ms=int(time.time()*1000))
        return value, png


@contextmanager
def spectator(directory: Path, source: str, viewer_port: int):
    """Exercise the same gateway, token fence, and arbiter over synthetic pixels."""
    claim = '5' * 32
    manifest = dict(schema='campaign-run/17', session=SESSION, source_commit=source, lineage=dict(claim_id=claim),
                    labels=dict(world=None, lineage=None), context={}, fixture='synthetic-browser')
    atomic_sidecar(directory / 'manifest.json', manifest, durable=True)
    digest = hashlib.sha256((directory / 'manifest.json').read_bytes()).hexdigest()
    write_watch_start_atomic(directory, dict(schema='campaign-watch-start/5', session=SESSION, claim_id=claim,
        source_commit=source, manifest_sha256=digest, viewer_port=viewer_port))
    atomic_sidecar(directory / 'started.json', dict(schema='computer-start/2', session=SESSION,
        started_wall=time.time(), seq=0, settled_through=0, storage=DEFAULT_STORAGE_POLICY))
    channel = FixturePixels()
    runtime = ComputerRuntime(directory, SESSION, channel, Process())
    memory = Journal(directory / 'player.sqlite3')
    app = Application(runtime, memory, directory / 'contexts',
        knowledge=Path(__file__).with_name('fixtures') / 'empty-delivered-knowledge.json')
    actor = runtime.add_actor()
    runtime.observe(actor['actor_id'])
    native_port, fence_token = free_loopback_port(), token_hex(32)
    arbiter = PauseArbiter(directory, SESSION,
        lambda: threading.Thread(target=_fence, args=(native_port, fence_token), daemon=True).start())
    watch = gateway(directory, SESSION, source, native_port, arbiter.request, viewer_port=viewer_port)
    thread = threading.Thread(target=watch.serve_forever, daemon=True)
    thread.start()
    url = f'http://127.0.0.1:{watch.server_port}'
    service, serving = serve(app, native_port, fence_token=fence_token, supervisor_pause_url=url + '/api/pause')
    atomic_sidecar(directory / 'ready.json', runtime.ready(native_port))
    try:
        yield url + '/', arbiter, channel
    finally:
        watch.shutdown()
        watch.server_close()
        thread.join(2)
        service.shutdown()
        service.server_close()
        serving.join(2)
        runtime.close()
        memory.close()
        if arbiter.paused.is_set():
            arbiter.publish_paused(dict(schema='campaign-watch-terminal/5', session=SESSION, claim_id=claim,
                manifest_sha256=digest, outcome='paused', ended_at=time.time(), receipt_sha256=None, receipt_ref=None,
                pause_requested=True, reason=arbiter.reason))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, required=True)
    directory = parser.parse_args(argv).directory.resolve()
    if not directory.is_relative_to(ROOT / '.runtime'):
        raise ValueError('Select a fresh owned fixture directory under this checkout runtime')
    directory.mkdir(parents=True)
    source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    with spectator(directory, source, free_loopback_port()) as (url, arbiter, channel):
        scope = 'Real browser and service UI with synthetic pixels'
        result = dict(url=url, scope=scope, source_commit=source, fixture_pid=os.getpid(), gateway_pid=os.getpid())
        atomic_sidecar(directory / 'fixture-ready.json', result)
        print(json.dumps(result), flush=True)
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline and not (directory / 'finish-fixture').exists():
            time.sleep(.1)
        result.update(reason='operator_pause' if arbiter.paused.is_set() else 'fixture-ended',
                      pause_reason=arbiter.reason, synthetic_channel_stopped=channel.stopped.is_set())
    atomic_sidecar(directory / 'fixture-result.json', result)
    return 0 if result['reason'] == 'operator_pause' and result['synthetic_channel_stopped'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
