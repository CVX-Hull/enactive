"""The live and historical readers have independent inputs."""
import json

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
    from harness.trace.snapshot import stage
    from harness.viewer import telemetry, working_state
    from harness.viewer.app import create_app
    from harness.viewer.catalog import Catalog
    from tests.curator_trace import record_package
    from tests.test_evaluation_core import F, FakeBinding, Run
    from tests.test_trace_snapshot import LiveWriter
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
    assert read_manifest(directory)['schema'] == 'campaign-run/16'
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

    with LiveWriter(tmp_path / 'attached') as writer:
        record_package(writer.run, labels=dict(world=None, lineage=None, admission=None))
        writer(op='new_actor', frozen=True)
        writer(op='step')
        parent = tmp_path / 'snapshot'
        parent.mkdir()
        snapshot = stage(writer.run, parent)
        session, = project([snapshot.directory], tmp_path / 'projection')['sessions']
        projected_actor, = session['actors']
        assert projected_actor['frames'] == 1


@pytest.mark.parametrize('schema', ['campaign-run/15', 'campaign-run/14', 'campaign-run/10'])
def test_live_evaluation_and_projection_reject_old_manifests(tmp_path, schema):
    from harness.evaluation.core.pipeline import evaluate
    from harness.evaluation.core.sources import EvaluationError, read_manifest, read_run
    from harness.trace.projection import ProjectionError, project
    from tests.curator_trace import make_long_session, record_package
    from tests.test_evaluation_core import FakeBinding

    run = make_long_session(tmp_path, steps=1, actors=('001',))
    record_package(run, schema=schema, labels=dict(world=None, lineage=None, admission=None))
    for reader in (read_manifest, read_run):
        with pytest.raises(EvaluationError, match=schema):
            reader(run)
    with pytest.raises(EvaluationError, match=schema):
        evaluate(run, FakeBinding(), tmp_path / 'evals')
    with pytest.raises(ProjectionError, match=schema):
        project([run], tmp_path / 'projection')


def test_historical_entry_points_require_the_indexed_manifest(tmp_path):
    from harness import historical
    from harness.evaluation.core.sources import EvaluationError
    from harness.trace.projection import ProjectionError
    from tests.curator_trace import archive_package, make_long_session, record_package

    sessions = historical.archive_sessions()
    assert len(sessions) == 180
    assert historical.archived_manifests() == {
        name: entry.combination.versions['manifest'] for name, entry in sessions.items()
    }
    session = 'f92b35a8c21d725d3a456da073f92b2b'
    run = make_long_session(tmp_path, steps=1, actors=('001',), session_id=session)
    archive_package(run, sessions[session])
    labels = dict(world='farm', lineage=None, admission=None)
    record_package(run, schema='campaign-run/14', session_id=session, labels=labels)
    assert historical.archive_entry(historical.read_historical_manifest(run)) == sessions[session]
    row, = historical.project_historical([run], tmp_path / 'derived')['sessions']
    assert row['world'] == 'farm'

    for bad_session, schema, error in (('f' * 32, 'campaign-run/14', 'not listed'),
                                       (session, 'campaign-run/15', 'requires manifest')):
        record_package(run, schema=schema, session_id=bad_session, labels=labels)
        with pytest.raises(EvaluationError, match=error):
            historical.read_historical_manifest(run)
        with pytest.raises(ProjectionError, match='historical manifest'):
            historical.project_historical([run], tmp_path / 'refused')


def test_evaluate_cli_requires_historical_selection(tmp_path, monkeypatch, capsys):
    from harness.viewer.catalog import Catalog
    from tests.test_evaluation_core import FakeBinding, SESSION, archive_of, archived_run
    from tools.evaluate import main

    archive_of(tmp_path, monkeypatch, {SESSION: dict(run='archived', arm='pilot')})
    run = archived_run(tmp_path / 'archived')
    root = tmp_path / 'evals'
    arguments = ['evaluate-run', str(run), '--root', str(root)]
    assert main(arguments, binding=FakeBinding()) == 1
    assert 'expected campaign-run/16' in capsys.readouterr().err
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
