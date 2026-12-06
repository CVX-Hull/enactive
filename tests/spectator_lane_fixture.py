"""Graphical-lane rehearsal: the real control path plus the real viewer over a replayed run.

The custodian, server, gateway and supervisor are the production modules, serving labelled
synthetic pixels (no game, provider or player). The viewer reads a copy of an archived run that
`tests/spectator_replay.py` advances at its original pace, so the page shows a moving run. Stop
the fixture by Pause or by creating `finish-fixture` in its directory. Kill the viewer at any
time to check that the control strip and Pause keep working.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import shutil

from harness.computer.launch import close_group
from tests.campaign_watch_browser_fixture import spectator
from tests.spectator_replay import prepare, replay
from tools.campaign_resume import atomic_sidecar
from tools.campaign_supervision import free_loopback_port

ROOT = Path(__file__).resolve().parents[1]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True, help='archived run directory to replay')
    parser.add_argument('--runs', type=Path, required=True, help='directory of archived runs for cross-run views')
    parser.add_argument('--records', type=Path, required=True, help='evaluation root holding final records')
    parser.add_argument('--instant-until', type=float, default=1200.0)
    parser.add_argument('--seconds', type=float, default=600.0, help='fixture lifetime')
    options = parser.parse_args(argv)
    directory = options.directory.resolve()
    if not directory.is_relative_to(ROOT/'.runtime'):
        raise ValueError('Select a fresh owned fixture directory under this checkout runtime')
    directory.mkdir(parents=True, exist_ok=False)
    source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    # The replayed run and a private evaluation root (final records are copied in, never modified).
    replayed = directory/'replay'
    prepare(options.source.resolve(), replayed)
    records = directory/'evaluations'
    shutil.copytree(options.records.resolve(), records)
    # The replay keeps the archived session ID; a final record of it would (correctly) block the live store.
    session = json.loads((replayed/'manifest.json').read_text())['session']
    if (records / session).is_dir():
        shutil.rmtree(records / session)
    pacing = threading.Thread(target=replay, args=(options.source.resolve(), replayed),
        kwargs=dict(instant_until=options.instant_until, speed=1.0, stop_after=options.seconds), daemon=True)
    pacing.start()
    viewer_port = free_loopback_port()
    with (directory / 'viewer-stdout.txt').open('w') as out, (directory / 'viewer-stderr.txt').open('w') as err:
        viewer = subprocess.Popen([sys.executable, '-m', 'harness.viewer', '--run', str(replayed), '--root', str(records),
            '--runs', str(options.runs.resolve()), '--port', str(viewer_port), '--host', '127.0.0.1'], cwd=ROOT,
            stdout=out, stderr=err, start_new_session=True)
    result = {}
    try:
        with spectator(directory, source, viewer_port) as (url, arbiter, channel):
            result = dict(url=url, scope='Synthetic custodian and replayed viewer data', viewer_pid=viewer.pid,
                          viewer_port=viewer_port, gateway_pid=os.getpid(), replay=str(replayed))
            atomic_sidecar(directory / 'fixture-ready.json', result)
            print(json.dumps(result), flush=True)
            deadline = time.monotonic() + options.seconds
            while time.monotonic() < deadline and not (directory / 'finish-fixture').exists() and not arbiter.paused.is_set():
                arbiter.paused.wait(.1)
            if arbiter.paused.is_set():
                channel.stopped.wait(2)
            result.update(reason='operator_pause' if arbiter.paused.is_set() else 'fixture-ended',
                          pause_reason=arbiter.reason, synthetic_channel_stopped=channel.stopped.is_set())
    finally:
        result['viewer_cleanup'] = close_group(viewer)
        atomic_sidecar(directory / 'fixture-result.json', result)
    return 0 if result['reason'] == 'operator_pause' and result['synthetic_channel_stopped'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
