"""Rehearse the real campaign driver, host inputs, Board commits, and trace projection."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import threading

import pytest

from harness.application import Application
from harness.computer.runtime import ComputerRuntime
from harness.finish_up import CAUSE_OPERATOR, request_finish_up
from harness.jsonio import file_sha256
from harness.player.journal import Journal
from harness.server import serve
from harness.trace.projection import project
from tests.test_campaign_run import CAPS, CLAIM, COMMIT, SESSION, package, write_manifest
from tests.test_computer_runtime import Channel, Process
from tests.test_operational_notes import document, record
from tools.campaign_player import run_hosts
from tools.campaign_resume import atomic_sidecar
from tools.campaign_supervision import free_loopback_port
from tools.curator_host.sleep import pinned_inputs, read_binding, store_notes
from tools.lineage_head import Lineage

ROOT = Path(__file__).resolve().parents[1]
REPLAY = ROOT / 'tests/fixtures/combined_rehearsal_replay.mjs'
NODE = shutil.which('node')
PLAYER_HOST_READY = NODE is not None and (ROOT / 'tools/player_host/node_modules').is_dir()


@pytest.mark.skipif(not PLAYER_HOST_READY, reason='requires Node and the player-host dependencies')
@pytest.mark.parametrize('scenario', ['handoff-with-new-notes', 'turnover', 'recover', 'finish-up'])
def test_campaign_rehearsal_uses_private_notes_and_bounded_actor_settlements(tmp_path, monkeypatch, scenario):
    run, profile = package(tmp_path, world='World', lineage='Active')
    route = json.loads((run / 'route.json').read_bytes())
    profile['host']['argv'] = [NODE, str(REPLAY)]
    compiled = dict(actors=13 if scenario == 'turnover' else 2, failActors=[1] if scenario == 'recover' else [])
    atomic_sidecar(run / 'fixture-rehearsal.json', compiled)
    profile['port'] = free_loopback_port()
    write_manifest(run, profile)
    lineage = Lineage(tmp_path / '.runtime', profile['lineage']['key'])
    lineage.launch_start_two_phase(run, session=SESSION, manifest_sha256=file_sha256(run / 'manifest.json'),
                                   viewer_port=12345, source_commit=COMMIT, claim_id=CLAIM)
    runtime = ComputerRuntime(run, SESSION, Channel(), Process(), profile['storage'], free_bytes_fn=lambda _: 2**40)
    memory = Journal(run / 'player.sqlite3')
    app = Application(runtime, memory, run / 'contexts', knowledge=run / 'delivered-knowledge.json')
    server, thread = serve(app, profile['port'])
    labels = profile['labels']
    first_text = 'Private initial notes sentinel.'
    next_text = 'Private successor notes sentinel.'
    first_doc = document(labels['world'], labels['lineage'], records=[record(guidance=first_text)])
    initial = store_notes(lineage, first_doc)
    binding, _ = read_binding(lineage, SESSION)
    pin = pinned_inputs(binding)

    def publish(digest, before, cursor):
        return lineage.publish_operational_notes(session_id=SESSION, claim_id=CLAIM, parent_checkpoint_sha256=None,
            notes_base=before, expected_cursor=cursor - 1, pinned_inputs_sha256=pin,
            new_notes_sha256=digest, new_notes_cursor=cursor, expected_pinned_inputs_sha256=pin)
    publish(initial, None, 1)
    if scenario == 'handoff-with-new-notes':
        successor = document(labels['world'], labels['lineage'], parent=initial, revision=2,
                             records=[record(revision=2, guidance=next_text)])
        updated = store_notes(lineage, successor)
        confirm = runtime.confirm_quiescent

        def handoff(*args, **kwargs):
            confirm(*args, **kwargs)
            publish(updated, initial, 2)

        monkeypatch.setattr(runtime, 'confirm_quiescent', handoff)
    else:
        updated = initial
    if scenario == 'finish-up':
        request_finish_up(run, SESSION, CAUSE_OPERATOR, reason='Rehearsal finish-up')
    diagnostic = {}
    try:
        driver = run_hosts(run, profile, route, app, CAPS, threading.Event(), lineage=lineage, diagnostics=diagnostic)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)
        runtime.close()
        memory.close()
    assert driver['schema'] == 'player-driver/9' and driver['actor_count'] == compiled['actors']
    assert driver['outcome'] == ('orderly_stop' if scenario == 'finish-up' else 'completed')
    assert driver['actor_index_sha256'] == file_sha256(run / 'actors.jsonl')
    assert diagnostic['deciding_hosts_quiescent'] is True
    assert len(json.dumps(driver)) < 1500
    index = [json.loads(line) for line in (run / 'actors.jsonl').read_bytes().splitlines()]
    assert [row['actor_id'] for row in index] == [f'actor-{n}' for n in range(1, compiled['actors'] + 1)]
    for row in index:
        assert row['sha256'] == file_sha256(run / row['ref'])
    assert driver['last_actor'] == index[-1]
    if scenario == 'recover':
        assert json.loads((run / index[0]['ref']).read_bytes())['recovery']['successor_index'] == 2
        assert driver['board_tip'] is None
    else:
        assert driver['board_tip']['ordinal'] == compiled['actors'] - 1
        assert driver['operation_tail']['op_seq'] == driver['settled_through'] == compiled['actors'] - 1
    if scenario == 'finish-up':
        control = [json.loads((run / 'actors' / row['actor_id'] / 'control.json').read_bytes()) for row in index]
        assert {row['id'] for row in control} == {driver['finish_up']['finish_up_id']}
    out = tmp_path / 'curator-projection'
    project([run], out)
    for actor, expected in [('actor-1', initial), ('actor-2', updated)]:
        directory = run / 'actors' / actor
        frozen = json.loads((directory / 'frozen.json').read_bytes())
        assert frozen['schema'] == 'player-host-inputs/7' and frozen['operational_notes_sha256'] == expected
        assert file_sha256(directory / 'operational-notes.json') == expected
        proof = json.loads((directory / 'notes-proof.json').read_bytes())['rendered_sha256']
        assert isinstance(proof, str) and len(proof) == 64
        # The same initial or successor file is visible only to the host.
        public_prompt = (directory / 'prompt.txt').read_bytes()
        received = (out / run.name / actor / 'received.txt').read_bytes()
        assert public_prompt == received
        assert all(text.encode() not in received for text in (first_text, next_text))
    for file in out.rglob('*'):
        if file.is_file():
            assert all(text.encode() not in file.read_bytes() for text in (first_text, next_text))
    assert not list(out.rglob('operational-notes.json'))


@pytest.mark.skipif(not PLAYER_HOST_READY, reason='requires Node and the player-host dependencies')
def test_player_host_handoff_reflection_and_broker_refusal_scenarios():
    completed = subprocess.run(
        [NODE, '--test', 'tools/player_host/test/reflection.test.mjs', 'tools/player_host/test/handoff.test.mjs',
         'tools/player_host/test/spend-notice.test.mjs'],
        cwd=ROOT, capture_output=True, text=True, timeout=90,
        env=dict(PATH=f'{Path(NODE).parent}:/usr/bin:/bin', LANG='en_US.UTF-8', ENACTIVE_TEST_PYTHON=sys.executable),
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


@pytest.mark.skipif(sys.platform != 'darwin' or not (ROOT / 'tools/curator_host/node_modules').is_dir(),
                    reason='requires macOS Seatbelt and the curator-host dependencies')
def test_real_curator_keeps_its_broker_capability_after_the_custodian_exits(tmp_path):
    from tests.live_curator_stand_in_run import rehearse

    report = rehearse(tmp_path / 'live-stand-in', actors=2, steps=2, pace=0)
    assert report['outcome'] == 'orderly_stop'
    assert report['custodian_reaped'] and report['curator_reaped']
    assert report['tail_brokered_requests'] > 0 and report['lanes'] == ['curator']
    status = report['curator_status']
    assert status['schema'] == 'curator-runner-status/3' and status['session'] == SESSION
    assert status['drain']['state'] == 'drained' and status['drain']['target_settled_through'] == 5


def test_six_sealed_wave1_admissions_read_at_their_original_versions(tmp_path):
    from harness.evaluation.core import sources
    from harness import historical
    from harness.historical.evaluation import _opening_knowledge
    from harness.jsonio import file_sha256
    from tools.evidence import default_store, read_index, read_manifest
    from tools.campaign_package import preflight

    archives = {session: entry for session, entry in historical.archive_sessions().items()
                if entry.combination.versions['manifest'] == 'campaign-run/14'}
    assert {entry.run for entry in archives.values()} == {
        'continuous-memory-1060-admission-01',
        *(f'continuous-memory-1060-lineage2-admission-0{i}' for i in (1, 2, 3)),
        *(f'post-wave-s2-validation-1084-admission-0{i}' for i in (1, 2)),
    }
    evidence = default_store()
    if not all((evidence / entry.run / 'run').is_dir() for entry in archives.values()):
        pytest.skip('requires the six sealed #1060 and #1084 evidence bundles')
    index = ROOT / 'data/evidence'
    rows = read_index(index)['studies']
    for session, entry in archives.items():
        assert entry.combination.inputs == ('player-host-inputs/5', 'delivered-knowledge/4', 'player-knowledge/4')
        run = evidence / entry.run / 'run'
        seal = index / f'{entry.run}.sha256'
        assert file_sha256(seal) == rows[entry.run]['manifest_sha256']
        hashes = read_manifest(seal)
        paths = [run / name for name in ('manifest.json', 'receipt.json', 'watch-terminal.json',
                                          'delivered-knowledge.json')]
        traces = sorted(run.glob('actors/*/host.jsonl'))
        for trace in traces:
            paths.extend([trace, trace.with_name('frozen.json')])
        for path in paths:
            assert hashes[path.relative_to(run.parent).as_posix()] == file_sha256(path)
        manifest = historical.read_historical_manifest(run)
        assert historical.archive_entry(manifest) == entry
        assert _opening_knowledge(run, manifest, entry)[1] == manifest['files']['delivered-knowledge.json']
        assert historical.read_historical_end_facts(run, manifest).outcome == json.loads((run / 'receipt.json').read_bytes())['outcome']
        for trace in traces:
            with pytest.raises(sources.HostTraceUnsupported):
                sources.read_host(trace, trace.parent.name)
            _, events = historical.read_historical_host(trace, trace.parent.name, entry, session=session)
            assert events[0].fields['schema'] == 'player-host/13' and events[0].fields['telemetry_version'] == 13
        with pytest.raises(sources.EvaluationError):
            historical.archive_entry(dict(manifest, schema='campaign-run/16'))

    # Same bytes are refused by the live package reader at its entry point.
    from unittest.mock import patch
    from tools import campaign_package
    live = tmp_path / '.runtime/computer-sessions/current'
    live.mkdir(parents=True)
    shutil.copyfile(run / 'manifest.json', live / 'manifest.json')
    with patch.object(campaign_package, 'ROOT', tmp_path), pytest.raises(ValueError, match='Unsupported campaign package'):
        preflight(live)
