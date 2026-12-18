"""The live and historical readers have independent inputs."""
import json
from pathlib import Path

import pytest


@pytest.fixture
def legacy_player_archive(tmp_path, monkeypatch):
    """Explicitly allow the two synthetic historical sessions for reader tests only."""
    from harness.historical import archive
    document = json.loads(archive.ARCHIVE_INDEX.read_text())
    versions = dict(manifest='campaign-run/7', receipt='campaign-receipt/5', driver='player-driver/5',
                    host='player-host/5', host_telemetry=5, run_ending='campaign-watch-terminal/4')
    for session in ('a'*32, 'c'*32):
        document['sessions'][session] = dict(study='historical-fixture', run='fixture', versions=versions)
    path = tmp_path/'historical-archive.json'
    path.write_text(json.dumps(document))
    monkeypatch.setattr(archive, 'ARCHIVE_INDEX', path)


@pytest.mark.parametrize('malformed', [False, True], ids=['missing', 'malformed'])
def test_live_readers_never_open_the_historical_index(tmp_path, monkeypatch, malformed):
    from pathlib import Path

    from harness import historical
    from harness.evaluation.core.pipeline import evaluate
    from harness.evaluation.core.sources import read_manifest, read_run
    from harness.trace.projection import project
    from harness.trace.snapshot import poll, stage_window
    from harness.viewer import telemetry, working_state
    from harness.viewer.app import create_app
    from harness.viewer.catalog import Catalog
    from tests.test_evaluation_core import F, FakeBinding, Run
    from tests.test_trace_snapshot import prepare_actor
    from tests.test_trace_stores import Run as StoreRun
    from tests.test_viewer_api import TestClient, data_directory

    index = tmp_path / historical.ARCHIVE_INDEX.name
    if malformed:
        index.write_text('{ broken JSON')
    monkeypatch.setattr(historical, 'ARCHIVE_INDEX', index)
    monkeypatch.setattr(historical.archive, 'ARCHIVE_INDEX', index)
    original_open = Path.open

    def guarded_open(path, *args, **kwargs):
        assert path.name != index.name, 'live readers must never open the archive index'
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', guarded_open)
    run = Run(tmp_path / 'runs' / 'current')
    actor = run.actor()
    run.step(actor, 'observe', [], F('in_play', 3600))
    directory = run.finish()
    assert read_manifest(directory)['schema'] == 'campaign-run/20'
    assert read_run(directory).actors == (actor,)
    root = tmp_path / 'evaluation'
    assert evaluate(directory, FakeBinding(), root).is_file()
    catalog = Catalog(root, (directory.parent,), data_dir=data_directory(tmp_path))
    info, = catalog.runs()
    assert telemetry.read(info) is not None
    assert working_state.snapshots(info)['available']
    with TestClient(create_app(catalog)) as client:
        for route in ('summary', 'feed', 'working-state', 'telemetry'):
            assert client.get(f'/api/view/run/{info.session}/{route}').status_code == 200

    attached = tmp_path / 'attached'
    attached.mkdir()
    live = StoreRun(attached)
    for _ in range(2):
        live.settle(frame=True)
    prepare_actor(live, operations=2)
    model = live.model()
    poll(live.directory, model)
    parent = tmp_path / 'snapshot'
    parent.mkdir()
    staged = stage_window(model, live.directory, parent, 'actor-1', 1, 2)
    session, = project([staged.directory], tmp_path / 'projection')['sessions']
    projected_actor, = session['actors']
    assert projected_actor['frames'] == 2
    live.store.connection.close()


@pytest.mark.parametrize('schema', ['campaign-run/18', 'campaign-run/17', 'campaign-run/16', 'campaign-run/15', 'campaign-run/14', 'campaign-run/10'])
def test_live_evaluation_and_projection_reject_old_manifests(tmp_path, schema):
    from harness.evaluation.core.pipeline import evaluate
    from harness.evaluation.core.sources import EvaluationError, read_manifest, read_run
    from harness.trace.projection import ProjectionError, project
    from tests.test_evaluation_core import FakeBinding
    from tests.test_trace_projection import make_long_session, record_package

    run = make_long_session(tmp_path, steps=1, actors=('actor-1',))
    record_package(run, schema=schema, labels=dict(world=None, lineage=None))
    for reader in (read_manifest, read_run):
        with pytest.raises(EvaluationError, match=schema):
            reader(run)
    with pytest.raises(EvaluationError, match=schema):
        evaluate(run, FakeBinding(), tmp_path / 'evals')
    with pytest.raises(ProjectionError, match=schema):
        project([run], tmp_path / 'projection')


def archive_package(session: Path, entry, *, schema=None, session_id=None, labels=None) -> Path:
    """The manifest, `campaign-watch-start/4` launch record and host headers of one indexed session."""
    from tests.test_trace_projection import record_package

    versions = entry.combination.versions
    record_package(session, schema=schema or versions['manifest'], session_id=session_id or entry.session,
                   labels=labels or dict(world=None, lineage=None, admission=None))
    launch = json.loads((session / 'watch-start.json').read_text())
    launch.pop('claim_id')
    (session / 'watch-start.json').write_text(json.dumps(dict(launch, schema='campaign-watch-start/4')))
    for path in session.glob('actors/*/host.jsonl'):
        _, _, events = path.read_text().partition('\n')
        header = dict(type='host-start', schema=versions['host'], telemetry_version=versions['host_telemetry'])
        path.write_text(json.dumps(header) + '\n' + events)
    return session


def test_historical_entry_points_require_the_indexed_manifest(tmp_path):
    from harness import historical
    from harness.evaluation.core.sources import EvaluationError
    from harness.trace.projection import ProjectionError
    from tests.legacy_player_store import rewrite_session_as_v1
    from tests.test_trace_projection import make_long_session

    sessions = historical.archive_sessions()
    assert len(sessions) == 196
    for session_id, run_id, telemetry in (
        ('d0895e9bf0bd45ac8bde22ce7978a84c', 'post-continuity-1339-691b9020-s01', 18),
        ('e706d0f1fc3e4f7381a330053344b5fd', 'post-continuity-1339-9264cf7f-s01', 18),
        ('e4f923d8bfbeeb56a3e85079ad0b382b', 'post-continuity-1339-c1fc460a-s01', 19),
    ):
        entry = sessions[session_id]
        assert entry.run == entry.study == run_id
        assert entry.combination.inputs == ('player-host-inputs/8', 'delivered-knowledge/7', 'player-knowledge/5')
        assert entry.combination.working_state == 'player-working-state/4'
        assert entry.combination.versions == dict(
            driver='player-driver/11', host=f'player-host/{telemetry}', host_telemetry=telemetry,
            manifest='campaign-run/19', receipt='campaign-receipt/11', run_ending='campaign-watch-terminal/5',
            # The player-host/19 combinations also name their plan version to tell the two apart.
            **(dict(working_state='player-working-state/4') if telemetry == 19 else {}),
        )
    assert historical.archived_manifests() == {
        name: entry.combination.versions['manifest'] for name, entry in sessions.items()
    }
    session = 'f92b35a8c21d725d3a456da073f92b2b'
    run = make_long_session(tmp_path, steps=1, actors=('actor-1',), session_id=session)
    rewrite_session_as_v1(run)
    archive_package(run, sessions[session], labels=dict(world='farm', lineage=None, admission=None))
    assert historical.archive_entry(historical.read_historical_manifest(run)) == sessions[session]
    row, = historical.project_historical([run], tmp_path / 'derived')['sessions']
    assert row['world'] == 'farm' and row['label_check'] is None

    for bad_session, schema, error in (('f' * 32, 'campaign-run/14', 'not listed'),
                                       (session, 'campaign-run/15', 'requires manifest')):
        archive_package(run, sessions[session], schema=schema, session_id=bad_session,
                        labels=dict(world='farm', lineage=None, admission=None))
        with pytest.raises(EvaluationError, match=error):
            historical.read_historical_manifest(run)
        with pytest.raises(ProjectionError, match='historical manifest'):
            historical.project_historical([run], tmp_path / 'refused')


def test_campaign_run_19_bound_terminal_archive_exports_its_actor_and_verified_labels(tmp_path):
    """`campaign-run/19` + `computer-session/2` + `campaign-watch-start/5` + `actor-1` (the #1424 shape)."""
    import sqlite3
    from contextlib import closing

    from harness import historical
    from tests.test_trace_projection import make_long_session, record_package

    session = 'c9937a7d0719435da06fe1c6a4527e4d'  # an indexed authentic #1424 `campaign-run/19` session
    entry = historical.archive_sessions()[session]
    versions = entry.combination.versions
    assert (versions['manifest'], versions['run_ending']) == ('campaign-run/19', 'campaign-watch-terminal/5')
    run = make_long_session(tmp_path, steps=2, actors=('actor-1',), session_id=session)
    with closing(sqlite3.connect(run / 'session.sqlite3')) as db, db:
        db.execute("UPDATE metadata SET value=? WHERE key='schema'", (json.dumps('computer-session/2'),))
        db.execute('PRAGMA user_version=2')
    # `record_package` writes the `campaign-watch-start/5` launch record bound to the manifest digest.
    record_package(run, schema='campaign-run/19', session_id=session,
                   labels=dict(world='authentic-world', lineage='authentic-lineage'))
    for path in run.glob('actors/*/host.jsonl'):
        _, _, events = path.read_text().partition('\n')
        header = dict(type='host-start', schema=versions['host'], telemetry_version=versions['host_telemetry'])
        path.write_text(json.dumps(header) + '\n' + events)
    row, = historical.project_historical([run], tmp_path / 'derived')['sessions']
    assert (row['world'], row['lineage'], row['label_check'], row['label_error']) == (
        'authentic-world', 'authentic-lineage', None, None)
    actor, = row['actors']
    assert actor['actor_id'] == 'actor-1' and actor['frames'] == 2
    # The combination selects its own launch version: a `/4` launch record no longer verifies its labels.
    launch = json.loads((run / 'watch-start.json').read_text())
    (run / 'watch-start.json').write_text(json.dumps(dict(launch, schema='campaign-watch-start/4')))
    row, = historical.project_historical([run], tmp_path / 'derived-old-start')['sessions']
    assert row['label_check'] == 'supervisor-digest' and row['world'] is None


def test_historical_projection_reads_only_computer_session_1_stores(tmp_path):
    from harness import historical
    from harness.trace.projection import ProjectionError
    from tests.test_trace_projection import make_long_session

    session = 'f92b35a8c21d725d3a456da073f92b2b'
    run = make_long_session(tmp_path, steps=1, actors=('actor-1',), session_id=session)  # a current /2 store
    archive_package(run, historical.archive_sessions()[session])
    with pytest.raises(ProjectionError, match='computer-session/1'):
        historical.project_historical([run], tmp_path / 'derived')


def test_evaluate_cli_requires_historical_selection(tmp_path, monkeypatch, capsys):
    from harness.viewer.catalog import Catalog
    from tests.test_evaluation_core import FakeBinding, SESSION, archive_of, archived_run
    from tools.evaluate import main

    archive_of(tmp_path, monkeypatch, {SESSION: dict(run='archived', arm='pilot')})
    run = archived_run(tmp_path / 'archived')
    root = tmp_path / 'evals'
    arguments = ['evaluate-run', str(run), '--root', str(root)]
    assert main(arguments, binding=FakeBinding()) == 1
    assert 'expected campaign-run/20' in capsys.readouterr().err
    assert main([*arguments, '--historical'], binding=FakeBinding()) == 0
    record = json.loads(capsys.readouterr().out)
    assert record['session'] == SESSION
    assert Catalog(root).runs() == []


def test_live_evaluation_ignores_retired_tools_and_fields(tmp_path):
    from pathlib import Path

    from harness.evaluation.core import pipeline
    from harness.evaluation.core.records import open_readonly, read_run_facts
    from tests.test_evaluation_core import FakeBinding, Run, events_of, metrics_of

    run = Run(tmp_path / 'run')
    actor = run.actor()
    run.request(actor)
    run.call(actor, 'player_agenda', {}, {})
    run.call(actor, 'player_memory_append', {}, {'id': 'old-record', 'kind': 'work'})
    run.call(actor, 'player_memory_read', {}, {'id': 'old-record'})
    run.call(actor, 'player_program_save', {}, {'id': 'old-program'})
    run.call(actor, 'player_program_run', {'program_id': 'old-program'}, {})
    record = pipeline.evaluate(run.finish(max_http_attempts=250), FakeBinding(), tmp_path / 'evals', state='live')
    metrics = metrics_of(record)
    assert 'agenda.calls' not in metrics
    assert metrics['knowledge.reads'].value == 0
    assert not any(row.name.startswith(('memory.', 'programs.')) for row in metrics.values())
    for kind in ('memory_write', 'memory_read', 'program_save', 'program_run'):
        assert events_of(record, kind) == []
    with open_readonly(record) as connection:
        assert 'max_http_attempts' not in read_run_facts(connection)

    core = Path(pipeline.__file__).parent
    retired_tools = ('player_memory_', 'player_program_', 'player_agenda')
    for path in core.rglob('*.py'):
        assert not any(tool in path.read_text() for tool in retired_tools), path


def test_sealed_probe_episodes_and_benchmark_projections_are_read_only_historical_derivations(tmp_path):
    """Pass 4 #11: only the registered sealed `probe-episodes/1` lineages decode, from the historical reader, into the
    derived file the recorded viewer takes; no live package names the historical decoders."""
    from harness.historical import probes
    from harness.viewer.frame import SEALED_EPISODES_SCHEMA, read_sealed_episodes

    tracked = probes.PROBES / '397' / 'episodes.json'
    before = tracked.read_bytes()
    documents = probes.sealed_documents()
    assert [document['schema'] for document in documents] == ['probe-episodes/1'] and tracked.read_bytes() == before
    root = tmp_path / 'probes'
    for lineage in ('397', '999'):
        (root / lineage).mkdir(parents=True)
        (root / lineage / 'episodes.json').write_bytes(before)    # an unregistered lineage is never read
    assert probes.sealed_documents(root) == documents
    out = tmp_path / 'sealed.json'
    assert probes.main(['--out', str(out), '--root', str(root)]) == 0
    assert probes.SEALED_EPISODES_SCHEMA == SEALED_EPISODES_SCHEMA
    assert read_sealed_episodes(out) == documents
    live = Path(__file__).resolve().parents[1] / 'harness'
    for package in ('viewer', 'evaluation', 'trace', 'player'):
        for path in (live / package).rglob('*.py'):
            text = path.read_text()
            assert 'harness.historical' not in text.replace('`python -m harness.historical.probes', ''), path


def test_probes_module_entry_point_runs_as_a_script(tmp_path):
    """Pass 4 R2 #13: `python -m harness.historical.probes` defines its readers before its entry point runs, so the
    command writes the decoded sealed lineages instead of failing on a name defined below the guard."""
    import subprocess
    import sys

    from harness.historical import probes
    from harness.viewer.frame import read_sealed_episodes

    out = tmp_path / 'sealed.json'
    root = Path(__file__).resolve().parents[1]
    done = subprocess.run([sys.executable, '-m', 'harness.historical.probes', '--out', str(out)], cwd=root,
                          capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert read_sealed_episodes(out) == probes.sealed_documents()


def test_six_sealed_wave1_admissions_read_at_their_original_versions(tmp_path):
    import shutil
    from unittest.mock import patch

    from harness.evaluation.core import sources
    from harness import historical
    from harness.historical.evaluation import _opening_knowledge
    from harness.jsonio import file_sha256
    from tools import campaign_package
    from tools.campaign_package import preflight
    from tools.evidence import default_store, read_index, read_manifest

    root = Path(__file__).resolve().parents[1]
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
    index = root / 'data/evidence'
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
    live = tmp_path / '.runtime/computer-sessions/current'
    live.mkdir(parents=True)
    shutil.copyfile(run / 'manifest.json', live / 'manifest.json')
    with patch.object(campaign_package, 'ROOT', tmp_path), pytest.raises(ValueError, match='Unsupported campaign package'):
        preflight(live)


V2_VERSIONS = dict(manifest='campaign-run/18', receipt='campaign-receipt/11', driver='player-driver/11',
                   host='player-host/16', host_telemetry=16, run_ending='campaign-watch-terminal/5')


def v2_state(revision: int, *, cut_count: int = 0, parked: bool = True) -> dict:
    """A canonical `player-working-state/2` plan: an active item and, optionally, a parked one with its recheck."""
    items = [dict(id='p1', text='Cross the river.', status='active', recheck_when=None, stop_when=None, refs=[])]
    if parked:
        items.append(dict(id='p2', text='Map the ridge.', status='parked', recheck_when='The fog lifts.',
                          stop_when='The ridge path is washed out.', refs=[dict(kind='fact_id', id='fact-ridge')]))
    return dict(schema='player-working-state/2', cut_count=cut_count, revision=revision, next_id=3,
                situation='At the river.', items=items, recent_closed=[])


def v2_session(tmp_path, monkeypatch, session='e' * 32, *, listed=True) -> Path:
    """One sealed-shaped `campaign-run/18` session with `/2` plans: the run's opening, the actor's bound opening and
    final plan and two chained commit records, listed (or not) in an index of its own."""
    import hashlib

    from harness.historical import archive
    from harness.jsonio import canonical

    document = json.loads(archive.ARCHIVE_INDEX.read_text())
    if listed:
        document['sessions'][session] = dict(study='endurance', run='endurance', versions=V2_VERSIONS)
    tmp_path.mkdir(parents=True, exist_ok=True)
    index = tmp_path / 'archive-sessions.json'
    index.write_text(json.dumps(document))
    monkeypatch.setattr(archive, 'ARCHIVE_INDEX', index)
    run = tmp_path / 'endurance'
    actor = run / 'actors' / 'actor-1'
    actor.mkdir(parents=True)
    encode = lambda value: canonical(value).encode('utf-8')  # noqa: E731
    opening = encode(v2_state(0, parked=False))
    digest = hashlib.sha256(opening).hexdigest()
    (run / 'working-state.json').write_bytes(opening)
    (actor / 'working-state.json').write_bytes(opening)
    (actor / 'frozen.json').write_text(json.dumps(dict(schema='player-host-inputs/8', actor_id='actor-1', session=session,
                                                       files={'working-state.json': digest})))
    (run / 'manifest.json').write_text(json.dumps(dict(schema='campaign-run/18', session=session, context={},
                                                       files={'working-state.json': digest})))
    commits, parent = run / 'working-state-commits', None
    commits.mkdir()
    host_events = [dict(type='host-start', schema='player-host/16', telemetry_version=16, session=session, actor_id='actor-1')]
    final_state_sha = digest
    for ordinal, cause, cuts in ((1, 'update_plan', 0), (2, 'cut', 1)):
        state = v2_state(ordinal, cut_count=cuts)
        state_sha = hashlib.sha256(encode(state)).hexdigest()
        record = encode(dict(session=session, actor='actor-1', ordinal=ordinal, parent_sha256=parent, cause=cause,
                             request_id=f'request-{ordinal}', tool_call_id=None,
                             state_sha256=state_sha, state=state))
        (commits / f'v{ordinal}.json').write_bytes(record)
        commit_sha = hashlib.sha256(record).hexdigest()
        host_events.append(dict(type='working-state-commit', actor_id='actor-1', ordinal=ordinal, cause=cause,
                                commit_sha256=commit_sha, state_sha256=state_sha,
                                request_id=f'request-{ordinal}', tool_call_id=None))
        parent = commit_sha
        final_state_sha = state_sha
    host_events.append(dict(type='player-finish', actor_id='actor-1', working_state_sha256=final_state_sha))
    (actor / 'host.jsonl').write_text(''.join(json.dumps(ev) + '\n' for ev in host_events))
    (actor / 'working-state-final.json').write_bytes(encode(v2_state(2, cut_count=1)) + b'\n')
    return run


def test_the_historical_working_state_reader_reads_indexed_v2_plans_only(tmp_path, monkeypatch):
    import hashlib

    from harness import historical
    from harness.evaluation.core.sources import EvaluationError
    from harness.jsonio import canonical
    from harness.viewer.telemetry import valid_state

    assert not hasattr(historical, 'read_historical_working_state')
    run = v2_session(tmp_path, monkeypatch)
    plans = historical.read_historical_plans(run)
    assert [(plan.source, plan.actor, plan.state['revision']) for plan in plans] == [
        ('opening', None, 0), ('actor-opening', 'actor-1', 0), ('actor-final', 'actor-1', 2),
        ('commit', 'actor-1', 1), ('commit', 'actor-1', 2)]
    assert plans[-1].commit['cause'] == 'cut' and plans[-1].sha256 == plans[2].sha256
    parked = plans[-1].state['items'][1]
    assert (parked['recheck_when'], parked['stop_when']) == ('The fog lifts.', 'The ridge path is washed out.')
    # A `/2` plan is never a current plan: the live viewer's validator refuses it.
    assert not any(valid_state(plan.state) for plan in plans)

    def refused(match, path, data):
        original = path.read_bytes()
        path.write_bytes(data)
        try:
            with pytest.raises(EvaluationError, match=match):
                historical.read_historical_plans(run)
        finally:
            path.write_bytes(original)

    current = dict(v2_state(2, cut_count=1), schema='player-working-state/3')
    final = run / 'actors/actor-1/working-state-final.json'
    refused('unsupported working state version', final, canonical(current).encode())
    refused('invalid player-working-state/2', final, canonical(dict(v2_state(2), cut_count=3)).encode())
    refused('canonical', final, json.dumps(v2_state(2)).encode())
    refused('bound digest', final, canonical(v2_state(2, cut_count=0)).encode())
    refused('bound digest', run / 'working-state.json', canonical(v2_state(0)).encode())
    second = run / 'working-state-commits/v2.json'
    record = json.loads(second.read_bytes())
    refused('commit digest', second, canonical(dict(record, parent_sha256='0' * 64)).encode())
    refused('commit digest', second, canonical(dict(record, session='d' * 32)).encode())
    stale = dict(record, state=v2_state(2, cut_count=0))
    refused('commit digest', second, canonical(stale).encode())
    # Recomputing a tampered commit's digest in host.jsonl still fails on boolean ordinal, invalid actor or missing revision.
    host_path = run / 'actors/actor-1/host.jsonl'
    orig_host = host_path.read_text()
    try:
        bad_actor_rec = canonical(dict(record, actor='bogus')).encode()
        bad_actor_sha = hashlib.sha256(bad_actor_rec).hexdigest()
        second.write_bytes(bad_actor_rec)
        lines = [json.loads(line) for line in orig_host.splitlines()]
        lines[2]['commit_sha256'] = bad_actor_sha
        host_path.write_text(''.join(json.dumps(ev) + '\n' for ev in lines))
        with pytest.raises(EvaluationError, match='actor|commit record'):
            historical.read_historical_plans(run)

        bool_ord_rec = canonical(dict(record, ordinal=True)).encode()
        bool_ord_sha = hashlib.sha256(bool_ord_rec).hexdigest()
        second.write_bytes(bool_ord_rec)
        lines[2]['commit_sha256'] = bool_ord_sha
        host_path.write_text(''.join(json.dumps(ev) + '\n' for ev in lines))
        with pytest.raises(EvaluationError, match='ordinal|commit record'):
            historical.read_historical_plans(run)
    finally:
        second.write_bytes(canonical(record).encode())
        host_path.write_text(orig_host)

    # Missing revision gap is refused.
    saved_v2 = second.read_bytes()
    second.unlink()
    try:
        with pytest.raises(EvaluationError, match='differ from recorded revisions'):
            historical.read_historical_plans(run)
    finally:
        second.write_bytes(saved_v2)

    # Symlinked commit directory, actors directory, manifest and final plan are all refused.
    commits_dir = run / 'working-state-commits'
    real_commits = tmp_path / 'real-commits'
    commits_dir.rename(real_commits)
    commits_dir.symlink_to(real_commits, target_is_directory=True)
    try:
        with pytest.raises(EvaluationError, match='symlinked|directory'):
            historical.read_historical_plans(run)
    finally:
        commits_dir.unlink()
        real_commits.rename(commits_dir)

    actors_dir = run / 'actors'
    real_actors = tmp_path / 'real-actors'
    actors_dir.rename(real_actors)
    actors_dir.symlink_to(real_actors, target_is_directory=True)
    try:
        with pytest.raises(EvaluationError, match='symlinked|directory'):
            historical.read_historical_plans(run)
    finally:
        actors_dir.unlink()
        real_actors.rename(actors_dir)

    manifest_path = run / 'manifest.json'
    real_manifest = tmp_path / 'real-manifest.json'
    manifest_path.rename(real_manifest)
    manifest_path.symlink_to(real_manifest)
    try:
        with pytest.raises(EvaluationError, match='regular file'):
            historical.read_historical_plans(run)
    finally:
        manifest_path.unlink()
        real_manifest.rename(manifest_path)

    final.unlink()
    final.symlink_to(run / 'working-state.json')
    with pytest.raises(EvaluationError, match='regular file'):
        historical.read_historical_plans(run)
    final.unlink()
    assert [plan.source for plan in historical.read_historical_plans(run)][:3] == ['opening', 'actor-opening', 'commit']
    assert hashlib.sha256((run / 'working-state.json').read_bytes()).hexdigest() == plans[0].sha256


def test_bound_historical_ending_requires_terminal_and_verifies_driver_ref(tmp_path, monkeypatch, sealed_digest_journal):
    import hashlib

    from harness import historical
    from harness.evaluation.core.sources import EvaluationError
    from tests.test_evaluation_core import F, Run

    run = v2_session(tmp_path, monkeypatch)
    manifest = json.loads((run / 'manifest.json').read_bytes())
    manifest['lineage'] = dict(claim_id='c' * 32)
    manifest['player_store'] = str(sealed_digest_journal)
    stored = Run(run, session=manifest['session'])
    actor = stored.actor()
    stored.step(actor, 'observe', [], F('in_play', 3600))
    stored.store.seal_and_close()
    events = stored.host[actor]
    events[0].update(schema=V2_VERSIONS['host'], telemetry_version=V2_VERSIONS['host_telemetry'])
    (run / 'actors' / actor / 'host.jsonl').write_text(''.join(json.dumps(event) + '\n' for event in events))
    stored.context(actor, [])
    (run / 'manifest.json').write_text(json.dumps(manifest))
    manifest_sha = hashlib.sha256((run / 'manifest.json').read_bytes()).hexdigest()
    # Missing watch-terminal.json is refused for a sealed campaign-run/18 session.
    with pytest.raises(EvaluationError, match='missing or symlinked watch-terminal'):
        historical.read_historical_end_facts(run, manifest)

    driver_doc = dict(schema='player-driver/11', session=manifest['session'], actor_count=1,
                      outcome='completed', board_tip=None)
    driver_bytes = json.dumps(driver_doc).encode()
    (run / 'driver.json').write_bytes(driver_bytes)
    receipt_doc = dict(
        schema='campaign-receipt/11', session=manifest['session'], outcome='completed',
        manifest_sha256=manifest_sha,
        started_at=1_700_000_000.0, ended_at=1_700_000_060.0,
        custody=dict(native_absent=True, host_absent=True, input_revoked=True, normal_exit_zero=True),
        pause=dict(paused=False, reason=None),
        spend=dict(spent_usd='0.00', spend_complete=True, reported_usd='0.00', unpriced_requests=0),
        store_seal=dict(settled_through=1), save_evidence_ref=None,
        driver_ref=dict(ref='driver.json', sha256=hashlib.sha256(driver_bytes).hexdigest(), actor_count=1),
    )

    def write_ending():
        (run / 'receipt.json').write_text(json.dumps(receipt_doc))
        terminal_doc = dict(
            schema='campaign-watch-terminal/5', session=manifest['session'], claim_id='c' * 32,
            manifest_sha256=manifest_sha, outcome='completed', ended_at=1_700_000_060.0,
            receipt_sha256=hashlib.sha256((run / 'receipt.json').read_bytes()).hexdigest(),
            receipt_ref='receipt.json', pause_requested=False, reason=None,
        )
        (run / 'watch-terminal.json').write_text(json.dumps(terminal_doc))

    write_ending()
    facts = historical.read_historical_end_facts(run, manifest)
    assert facts.outcome == 'completed'
    inputs = historical.read_historical_run(run)
    assert inputs.actors == (actor,) and len(inputs.operations) == 1
    assert inputs.memory.hints[0]['id'] == 'h1'

    # Tampered driver.json bytes are refused.
    (run / 'driver.json').write_bytes(json.dumps(dict(driver_doc, outcome='aborted')).encode())
    with pytest.raises(EvaluationError, match='driver_ref digest'):
        historical.read_historical_end_facts(run, manifest)

    # Wrong driver schema (even with matching digest) is refused.
    wrong_driver = json.dumps(dict(driver_doc, schema='player-driver/12')).encode()
    (run / 'driver.json').write_bytes(wrong_driver)
    receipt_doc['driver_ref']['sha256'] = hashlib.sha256(wrong_driver).hexdigest()
    write_ending()
    with pytest.raises(EvaluationError, match="expected 'player-driver/11'"):
        historical.read_historical_end_facts(run, manifest)


def test_the_historical_working_state_reader_refuses_unlisted_and_non_v2_sessions(tmp_path, monkeypatch):
    from harness import historical
    from harness.evaluation.core.sources import EvaluationError

    unlisted = v2_session(tmp_path / 'unlisted', monkeypatch, listed=False)
    with pytest.raises(EvaluationError, match='not listed for historical inspection'):
        historical.read_historical_plans(unlisted)
    # A listed session of a combination that records no `/2` plans is refused too.
    board = 'f6a80b3d215fc5021688b56605cdf5aa'
    run = v2_session(tmp_path / 'board', monkeypatch, listed=False)
    manifest = json.loads((run / 'manifest.json').read_text())
    (run / 'manifest.json').write_text(json.dumps(dict(manifest, schema='campaign-run/15', session=board)))
    assert historical.archive_sessions()[board].combination.working_state is None
    with pytest.raises(EvaluationError, match='not listed with supported working-state plans'):
        historical.read_historical_plans(run)
    # A current run is never read by the historical reader.
    (run / 'manifest.json').write_text(json.dumps(dict(manifest, schema='campaign-run/19')))
    with pytest.raises(EvaluationError, match='campaign-run/19'):
        historical.read_historical_plans(run)


def test_the_sealed_v2_plans_read_without_changing_the_sealed_store():
    import hashlib
    import os

    from harness import historical
    from tools.evidence import default_store

    store = default_store()
    names = ('endurance-continuous-play-1267-r2-e0aadb65-s01', 'endurance-continuous-play-1267-r2-e0aadb65-s02',
             'endurance-continuous-play-1267-r2-e0aadb65-s03', 'endurance-continuous-play-1267-r3-0774dcaa-s01')
    if not all((store / name / 'manifest.json').is_file() for name in names):
        pytest.skip('the sealed #1267 endurance sessions are not on this checkout')

    def state(run):
        rows = {}
        for path in sorted(p for p in run.rglob('*') if 'working-state' in p.name or p.parent.name == 'working-state-commits'):
            info = path.lstat()
            rows[path] = (info.st_mtime_ns, info.st_size, info.st_mode,
                          hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None)
        return rows, sorted(os.listdir(run))

    for name in names:
        run = store / name
        before = state(run)
        plans = historical.read_historical_plans(run)
        assert before == state(run)
        commits = [plan for plan in plans if plan.source == 'commit']
        final = next(plan for plan in plans if plan.source == 'actor-final')
        assert commits and final.sha256 == commits[-1].sha256
        assert {plan.state['schema'] for plan in plans} == {'player-working-state/2'}


def test_attempt_four_current_manifest_dispatches_into_archive(tmp_path):
    from harness.evaluation.core.sources import EvaluationError
    from harness.historical import read_historical_manifest, run_archive_entry

    session = '0d9d75a35ff8e906c12d6b9390a2df9d'
    manifest = dict(schema='campaign-run/19', session=session, context={})
    path = tmp_path / 'manifest.json'
    path.write_text(json.dumps(manifest))
    archive = run_archive_entry(tmp_path)
    assert archive.run == 'post-1285-multi-day-validation-1304-r4-aa0683c3-s02'
    assert archive.combination.versions['host_telemetry'] == 17
    assert archive.combination.working_state == 'player-working-state/3'
    assert read_historical_manifest(tmp_path) == manifest
    path.write_text(json.dumps(dict(manifest, session='a' * 32)))
    with pytest.raises(EvaluationError, match='not listed for historical inspection'):
        run_archive_entry(tmp_path)  # campaign-run/19 is archive-only
    path.write_text(json.dumps(dict(manifest, schema='campaign-run/20', session='a' * 32)))
    assert run_archive_entry(tmp_path) is None


def test_sealed_attempt_three_reads_v4_commits_only_through_history():
    from harness.historical import read_historical_plans, run_archive_entry
    from harness.viewer.telemetry import valid_state
    from tools.evidence import default_store
    from tools.player_working_state import parse_working_state

    run = default_store() / 'post-continuity-1339-c1fc460a-s01'
    if not (run / 'manifest.json').is_file():
        pytest.skip('sealed Attempt 3 is not on this checkout')
    assert run_archive_entry(run).session == 'e4f923d8bfbeeb56a3e85079ad0b382b'
    plans = read_historical_plans(run)
    assert {plan.state['schema'] for plan in plans} == {'player-working-state/4'}
    commits = {plan.state['revision']: plan for plan in plans if plan.commit}
    assert set(commits) == set(range(1, 35))
    active = next(item for item in commits[24].state['items'] if item['status'] == 'active')
    for revision in range(25, 33):
        assert commits[revision].commit['cause'] == 'cut'
        item = next(row for row in commits[revision].state['items'] if row['status'] == 'active')
        assert item['id'] == active['id'] and item['progress']['cuts'] == active['progress']['cuts'] + revision - 24
    assert not any(valid_state(plan.state) for plan in plans)
    with pytest.raises(ValueError, match='invalid-working-state'):
        parse_working_state((run / 'working-state.json').read_bytes())


@pytest.fixture
def sealed_digest_journal(tmp_path):
    import sqlite3

    from harness.historical import journal
    from tests.test_trace_projection import make_journal

    path = tmp_path / 'sealed-journal'
    make_journal(path)
    with sqlite3.connect(path) as db:
        hint = json.loads(db.execute('SELECT document FROM hints').fetchone()[0])
        del hint['about'], hint['kind']
        hint['schema'] = 'player-hint/1'
        db.execute('UPDATE hints SET document = ?', (json.dumps(hint),))
        db.execute('UPDATE metadata SET schema = ?', (journal.SCHEMA_V2,))
        db.execute('PRAGMA user_version=2')
    return path


def test_sealed_digest_journal_decodes_only_through_historical_reader(sealed_digest_journal):
    import sqlite3

    from harness.contracts import PLAYER_JOURNAL
    from harness.evaluation.core.sources import EvaluationError, read_player_store
    from harness.historical import journal
    from harness.historical.evaluation import read_historical_journal_v2
    from harness.player.contracts import PlayerError
    from harness.player.journal import Journal
    from harness.trace import journal_reader

    path = sealed_digest_journal
    sealed_bytes = path.read_bytes()
    data = journal.read_v2(path)
    hint, = data['hints']
    assert hint['schema'] == 'player-hint/1' and hint['id'] == 'h1'
    assert data['sources'][0]['source_id'] == 's1'
    assert read_historical_journal_v2(path).hints == (hint,)
    with pytest.raises(journal.StoreError, match='expected player-journal/1'):
        journal.read(path)
    with pytest.raises(PlayerError, match='Unsupported player store'):
        Journal(path)
    with pytest.raises(EvaluationError, match='player-journal/3'):
        read_player_store(path)
    assert path.read_bytes() == sealed_bytes

    with sqlite3.connect(path) as db:
        db.execute('UPDATE metadata SET schema = ?', (PLAYER_JOURNAL,))
        db.execute('PRAGMA user_version=3')
    with pytest.raises(journal_reader.StoreError, match='unsupported schema'):
        journal_reader.read(path)
    with pytest.raises(journal.StoreError, match='expected player-journal/2'):
        journal.read_v2(path)
