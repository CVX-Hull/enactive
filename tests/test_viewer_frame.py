"""Spectator operator sources and curator read-only projections."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from harness.contracts import SPECTATOR_VIEW
from harness.evaluation.core.pipeline import evaluate
from harness.evaluation.core.sources import MANIFEST_SCHEMA
from harness.viewer.app import MAX_BYTES, create_app
from harness.viewer.catalog import API, Catalog
from harness.viewer.frame import FrameSources
from harness.viewer import curator_runner
from tests.test_curator_gate import current_contracts  # noqa: F401  (an autouse fixture: the gate's contracts)
from tests.test_evaluation_core import FakeBinding, main_scenario
from tests.test_viewer_api import TestClient, data_directory, host_summary, snapshot
from tools.curator_host.runtime import telemetry

SESSION = 'a' * 32

def evaluate_frame_scenario(run: Path, root: Path, *, session: str, created_wall: float) -> None:
    main_scenario(run, session=session)
    package = run / 'manifest.json'
    document = json.loads(package.read_text())
    document['schema'] = MANIFEST_SCHEMA
    document['labels'] = dict(document.get('labels', {}), world=None)
    package.write_text(json.dumps(document))
    evaluate(run, FakeBinding(), root, created_wall=created_wall)


@pytest.fixture
def frame(tmp_path):
    runs = tmp_path / 'runs'
    evaluate_frame_scenario(runs / 'base1', tmp_path / 'root', session=SESSION, created_wall=1.0)
    catalog = Catalog(tmp_path / 'root', (runs,), data_dir=data_directory(tmp_path))
    sources = FrameSources()
    return TestClient(create_app(catalog, frame_sources=sources)), catalog, sources, tmp_path


def runner_status(**changes) -> dict:
    """A whole `curator-runner-status/3` document, `O(1)` in the length of the run."""
    base = dict(schema='curator-runner-status/3', session=SESSION, updated_wall=1500.0, state='polling',
                covered_prefix=dict(settled_through=30, end=dict(actor_id='actor-1', op_seq=25, operation='op-25'), restore=None),
                examined_ops=25, unconfirmed_ops=0, unexamined_ops=5, latest_version=1, publication_count=1,
                baseline_published=False, drain=None, hygiene=dict(state='waiting', last_version=None, pending_count=0),
                rate_breaker=dict(state='closed', failures=0, open_until_wall=None))
    return base | changes


def test_the_runner_status_of_a_selected_run_is_its_own(frame):
    """A configured status file belongs to the live run: a recorded run shows its own runner's file or none."""
    _, catalog, sources, tmp_path = frame
    configured = tmp_path / 'live-status.json'
    configured.write_text(json.dumps(runner_status(state='polling', publication_count=1)))
    client = TestClient(create_app(catalog, frame_sources=FrameSources(curator_runner_status=configured)))
    assert client.get(RUNNER_STATUS).json()['runner']['source_status'] == 'missing'
    own = tmp_path / 'runs' / 'base1' / 'curator-runner' / 'status.json'
    own.parent.mkdir()
    own.write_text(json.dumps(runner_status(state='ended', publication_count=7)))
    assert client.get(RUNNER_STATUS).json()['runner']['status']['publication_count'] == 7
    assert client.get('/api/view/run/nope/curator').status_code == 404


@pytest.mark.parametrize(('costs', 'amount', 'settled'), [
    ([0.0000001], '0.0000001', True),
    ([0.01, None], '0.01', False),
], ids=['canonical-small-cost', 'partial-cost'])
def test_curator_spend_requires_complete_attempt_pricing(frame, costs, amount, settled):
    client, _, _, tmp_path = frame
    rows = []
    for index, cost in enumerate(costs, 1):
        request_id = f'request-{index}'
        rows.extend([dict(type='request-start', request_id=request_id, monotonic_ms=0),
                     dict(type='request-end', request_id=request_id, cost=cost, stop_reason='stop')])
    rows.append(dict(type='host-end', reason='finished', ok=True))
    summary = host_summary('session-cost', None, **telemetry(rows))
    path = tmp_path / 'runs' / 'base1' / 'curator-runner' / 'sessions' / 'admission-a' / 'w1'
    path.mkdir(parents=True)
    (path / 'summary.json').write_text(json.dumps(summary))

    [session] = client.get('/api/view/run/base1/curator').json()['sessions']
    assert (session['cost_usd'], session['settled']) == (amount, settled)


def test_curator_frame_keeps_a_reported_cost_unsettled_without_a_completeness_flag(frame):
    client, _, _, tmp_path = frame
    summary = host_summary('session-cost', '0.01')
    del summary['host_cost_complete']
    path = tmp_path / 'runs' / 'base1' / 'curator-runner' / 'sessions' / 'admission-a' / 'w1'
    path.mkdir(parents=True)
    (path / 'summary.json').write_text(json.dumps(summary))

    url = '/api/view/run/base1'
    [session] = client.get(f'{url}/curator').json()['sessions']
    assert (session['cost_usd'], session['settled']) == ('0.01', False)
    spend = client.get(f'{url}/summary').json()['curator_spend']
    assert (spend['spent_usd'], spend['spend_complete']) == ('0.01', False)


@pytest.mark.parametrize('component', ['curator-runner', 'curator-runner/status.json'])
def test_the_runner_status_never_leaves_the_run_package_through_a_symlink(frame, component):
    _, catalog, sources, tmp_path = frame
    run = tmp_path / 'runs' / 'base1'
    own = run / 'curator-runner' / 'status.json'
    own.parent.mkdir()
    own.write_text(json.dumps(runner_status(state='ended', publication_count=7)))
    client = TestClient(create_app(catalog, frame_sources=FrameSources(curator_runner_status=own)))
    assert client.get(RUNNER_STATUS).json()['runner']['status']['publication_count'] == 7
    (run / component).rename(tmp_path / 'aside')
    (run / component).symlink_to(tmp_path / 'aside', target_is_directory=component == 'curator-runner')
    assert client.get(RUNNER_STATUS).json()['runner']['source_status'] == 'unreadable'
    assert curator_runner.status(own, 2000.0)['source_status'] == 'unreadable'


def test_retired_archive_routes_are_unavailable(frame):
    client, *_ = frame
    for route in ('archive/episodes', 'archive/containers', 'archive/containers/syn/base1'):
        assert client.get(f'/api/view/{route}').status_code == 404


def test_viewer_summary_projects_each_source_once(frame, monkeypatch):
    from harness.viewer import telemetry, views

    client, *_ = frame
    calls = []
    for module, name in [(views, 'summary'), (telemetry, 'summary'), (telemetry, 'read')]:
        original = getattr(module, name)

        def counted(*args, original=original, key=(module.__name__, name), **kwargs):
            calls.append(key)
            return original(*args, **kwargs)

        monkeypatch.setattr(module, name, counted)
    assert client.get('/api/view/run/base1/summary').status_code == 200
    assert len(calls) == len(set(calls)) == 3


def curator_row(**changes):
    row = dict(schema='curator-gate/3', operation='submission', operation_id='a' * 32,
               status='published', base_version='v1', restored_from=None, version='v2',
               submission='submission', session='session', from_drafts=[], diagnostics=[], restore=None)
    row.update(changes)
    return row


def gate_rows():
    """Valid and invalid `curator-gate/3` rows around every rule a restore record and a status carry."""
    restore = dict(operation='restore', submission=None, session=None, restored_from='v0', base_version='v1')
    record = dict(seq=2, wall=1500.5, target_version=0)
    rows = [curator_row(), curator_row(status='rejected', version=None), curator_row(status='unknown', version=None),
            curator_row(status='unchanged'), curator_row(restore=record), curator_row(session=' '),
            curator_row(**restore, status='published', restore=record), curator_row(**restore, status='published'),
            curator_row(**restore, status='unknown', restore=record), curator_row(**restore, status='unknown'),
            curator_row(**restore, status='unchanged'), curator_row(**restore, status='unchanged', restore=record),
            curator_row(**restore, status='rejected', version=None, restore=record),
            curator_row(**restore, status='published', restore=dict(record, target_version=1)),
            curator_row(**dict(restore, restored_from='v1'), status='published', restore=dict(record, target_version=1)),
            curator_row(**restore, status='published', restore=dict(record, seq=0)),
            curator_row(**restore, status='published', restore=dict(record, seq=2**53)),
            curator_row(**restore, status='published', restore=dict(record, wall=0)),
            curator_row(**restore, status='published', restore=dict(record, wall=True)),
            curator_row(**restore, status='published', restore=dict(record, target_version=2**53)),
            curator_row(**restore, status='published', restore=dict(record, extra=1)),
            curator_row(operation_id='A' * 32), curator_row(from_drafts=['Bad Draft']), curator_row(version='v01'),
            curator_row(**dict(restore, base_version=None), status='unchanged')]
    return rows


@pytest.mark.parametrize('number', [None, 1, 2, 3])
def test_the_viewer_accepts_exactly_the_gate_journal_rows_the_gate_accepts(number):
    """Pass 4 R2 #12: the viewer's `curator-gate/3` validator (which may not import the curator) agrees with the
    gate's on every row and journal position, including a restore whose `seq` is not its position or whose
    `target_version` is not the number of `restored_from`."""
    from harness.curator.gate import _validate_verdict
    from harness.viewer.curator import valid

    for row in gate_rows():
        try:
            _validate_verdict(row, number)
            accepted = True
        except ValueError:
            accepted = False
        assert valid(row, number) is accepted, row
    record = dict(seq=2, wall=1500.5, target_version=0)
    mismatched = curator_row(operation='restore', submission=None, session=None, restored_from='v1', status='published',
                             restore=record)
    assert not valid(mismatched, 2)
    assert not valid(curator_row(operation='restore', submission=None, session=None, restored_from='v0',
                                 status='published', restore=record), 3)


def test_a_gate_journal_whose_restore_sequence_is_not_its_line_is_unsupported(tmp_path):
    path = tmp_path / 'gate.jsonl'
    restored = curator_row(operation='restore', status='published', submission=None, session=None, restored_from='v0',
                           restore=dict(seq=2, wall=1500.5, target_version=0))
    client = TestClient(create_app(Catalog(tmp_path / 'root'), frame_sources=FrameSources(curator_results=(('alpha', path),))))
    url = '/api/view/curator-sources/results?source=alpha'
    path.write_text(json.dumps(curator_row()) + '\n' + json.dumps(restored) + '\n')
    assert client.get(url).json()['source_status'] == 'available'
    path.write_text(json.dumps(restored) + '\n' + json.dumps(curator_row()) + '\n')
    assert client.get(url).json()['source_status'] == 'unsupported'


def test_curator_sources_and_snapshot_pages(tmp_path):
    from harness.viewer.curator import parse_sources
    path = tmp_path / 'gate.jsonl'
    rows = [curator_row(), curator_row(status='rejected', version=None),
            curator_row(operation='restore', status='published', submission=None, session=None, restored_from='v0',
                        restore=dict(seq=3, wall=1500.5, target_version=0)),
            curator_row(operation='restore', status='unchanged', submission=None, session=None, restored_from='v0'),
            curator_row(status='unknown', version=None), curator_row(status='unknown', version='v3')]
    path.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    client = TestClient(create_app(Catalog(tmp_path / 'root'), frame_sources=FrameSources(curator_results=parse_sources([f'alpha={path}']))))
    assert client.get('/api/view/curator-sources/result-sources').json()['items'] == [{'label': 'alpha'}]
    url = '/api/view/curator-sources/results?source=alpha&limit=2'
    first = client.get(url).json()
    assert first['source_status'] == 'available' and first['total'] == 6 and first['next'] == 2
    assert first['items'][0]['operation_id'] == 'a' * 32 and 'from_drafts' not in first['items'][0]
    digest = first['snapshot']['sha256']
    assert client.get(url + '&after=2').status_code == 400
    page = client.get(url + '&after=2&snapshot=' + digest).json()
    assert [row['status'] for row in page['items']] == ['published', 'unchanged']
    assert [r['version'] for r in client.get(url + '&after=4&snapshot=' + digest).json()['items']] == [None, 'v3']
    path.write_text(path.read_text() + json.dumps(rows[0]) + '\n')
    changed = client.get(url + '&after=2&snapshot=' + digest)
    assert changed.status_code == 409 and changed.json()['error'] == 'source_changed'
    assert client.get(url + '&snapshot=invalid').status_code == 400
    assert client.get('/api/view/curator-sources/results?source=other').status_code == 404
    assert client.post(url).status_code == 405
    assert str(path) not in client.get(url).text


def test_curator_states_and_bounded_projection(tmp_path):
    from harness.evaluation.core.sources import MAX_JSON_FILE_BYTES
    from harness.viewer.curator import parse_sources
    path = tmp_path / 'gate'
    client = TestClient(create_app(Catalog(tmp_path / 'root'), frame_sources=FrameSources(curator_results=(('x', path),))))
    def state():
        return client.get('/api/view/curator-sources/results?source=x').json()
    assert state()['source_status'] == 'missing'
    path.write_bytes(b'')
    assert state()['source_status'] == 'empty'
    path.write_text(json.dumps(curator_row()))
    assert state()['source_status'] == 'malformed'
    path.write_text(json.dumps(curator_row()) + '\n{')
    assert state()['source_status'] == 'malformed' and state()['items'] == []
    path.write_text(json.dumps(curator_row()) + '\n' + json.dumps(curator_row(schema='old')) + '\n')
    assert state()['source_status'] == 'unsupported' and state()['items'] == []
    path.write_text(json.dumps(curator_row(status='pending')) + '\n')
    assert state()['source_status'] == 'unsupported'
    path.write_text(json.dumps(curator_row(submission='x' * 513, diagnostics=['<script>' + 'x' * 1024] * 101)) + '\n')
    item = state()['items'][0]
    assert item['submission'] is None and item['omitted_characters']['submission'] == 513
    assert len(item['diagnostics']) == 100 and len(item['diagnostics'][0]) == 1024 and item['diagnostics_omitted'] == 1
    path.write_bytes(b'x' * (MAX_JSON_FILE_BYTES + 1))
    assert state()['source_status'] == 'too_large' and state()['snapshot']['bytes'] == MAX_JSON_FILE_BYTES + 1
    path.unlink()
    path.mkdir()
    assert state()['source_status'] == 'unreadable'
    for values in (['=x'], ['a='], ['bad label=x'], ['a=x', 'a=y']):
        with pytest.raises(ValueError):
            parse_sources(values)
    assert parse_sources(['a=x=y'])[0][1] == Path('x=y')


def test_curator_projection_of_gate_and_restore_producer_results(tmp_path):
    from harness.curator.gate import restore
    from tests.test_curator_gate import fact, make_repo, run, submission
    repo = make_repo(tmp_path)
    published = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact())]))
    rejected = run(repo, submission(tmp_path, [], name='stale', base_version='v0'))
    changed = restore(repo, expected_base='v1', target='v0')
    unchanged = restore(repo, expected_base='v2', target='v0')
    client = TestClient(create_app(Catalog(tmp_path / 'root'), frame_sources=FrameSources(
        curator_results=(('fixture', repo.state / 'gate.jsonl'),))))
    result = client.get('/api/view/curator-sources/results?source=fixture').json()
    assert result['source_status'] == 'available'
    assert [(r['operation'], r['status'], r['base_version'], r['restored_from'], r['version']) for r in result['items']] == [
        ('submission', 'published', 'v0', None, 'v1'), ('submission', 'rejected', 'v0', None, None),
        ('restore', 'published', 'v1', 'v0', 'v2'), ('restore', 'unchanged', 'v2', 'v0', 'v2')]
    assert [r['operation_id'] for r in result['items']] == [r['operation_id'] for r in (published, rejected, changed, unchanged)]


def test_curator_omits_path_details_from_real_producer_failure(tmp_path):
    from harness.curator.knowledge import Repository
    from tests.test_curator_gate import fact, run, submission
    repo = Repository(tmp_path / 'private-repository-location', 'cdda')
    result = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact())]))
    assert result['status'] == 'rejected' and str(repo.path) in result['diagnostics'][0]
    source = repo.state / 'gate.jsonl'
    before = source.read_bytes()
    client = TestClient(create_app(Catalog(tmp_path / 'root'), frame_sources=FrameSources(
        curator_results=(('fixture', source),))))
    response = client.get('/api/view/curator-sources/results?source=fixture')
    item = response.json()['items'][0]
    assert item['status'] == 'rejected' and item['path_details_omitted'] == 1
    assert item['diagnostics'] == [] and str(tmp_path) not in response.text
    assert source.read_bytes() == before
    source.write_text(json.dumps(curator_row(submission='/private/a', session='C:\\private\\b')) + '\n')
    item = client.get('/api/view/curator-sources/results?source=fixture').json()['items'][0]
    assert item['submission'] is None and item['session'] is None and item['path_details_omitted'] == 2
    assert item['omitted_characters'] == {'submission': 10, 'session': 12}


def test_curator_oversize_response_can_be_narrowed_without_truncating_history(tmp_path):
    source = tmp_path / 'gate.jsonl'
    source.write_text((json.dumps(curator_row(diagnostics=['x' * 1024] * 100)) + '\n') * 45)
    client = TestClient(create_app(Catalog(tmp_path / 'root'), frame_sources=FrameSources(
        curator_results=(('fixture', source),))))
    url = '/api/view/curator-sources/results?source=fixture'
    assert client.get(url).status_code == 413
    narrowed = client.get(url + '&limit=1').json()
    assert narrowed['source_status'] == 'available' and narrowed['total'] == 45 and narrowed['next'] == 1
    assert len(narrowed['items']) == 1


def test_curator_session_receipts_and_failures(tmp_path):
    path = tmp_path / 'close-out.json'
    manifest = dict(schema='container-manifest/1', id='session-1', kind='curator-session', owner_role='curator',
                    inputs=dict(session_kind='admission', trace_sessions=['trace-1'], window_frames=4, window={},
                                coverage=dict(schema='curator-coverage/2', session='trace-1', actor=None, last_step=None), drafts=['draft-1']),
                    pinned=dict(knowledge_version='v1', trace_manifest_sha256='a' * 64, brief_sha256='b' * 64, host={'private': '/secret'}),
                    budgets=dict(wall_seconds=60, memory_bytes=100, disk_bytes=200, cap_usd='2.50'),
                    lifecycle=dict(state='sealed', started_wall=1.0, ended_wall=2.0, stopped=None, returncode=0,
                                   survivors=[], errors=['private /secret'], refused=[]),
                    provenance=dict(repository='/secret/repo', seconds=1.0, peak_memory_bytes=5, peak_disk_bytes=6), retention={})
    report = dict(created=['draft-1'], renewed=[], aged=[], stale=[], abandoned=[], refused=[dict(id='/secret', reason='bad /secret')])
    receipt = dict(manifest=manifest, verdicts=[curator_row(), curator_row(status='unknown', version=None)], drafts=report, published_after='v2', hint_resolutions=[], delayed_outcomes=None)
    client = TestClient(create_app(Catalog(tmp_path / 'root'), frame_sources=FrameSources(curator_sessions=(('receipt', path),))))
    url = '/api/view/curator-sources/session?source=receipt&limit=1'
    assert client.get('/api/view/curator-sources/session-sources').json()['items'] == [{'label': 'receipt'}]
    assert client.get(url).json()['source_status'] == 'missing'
    path.write_text(json.dumps(receipt))
    before = path.read_bytes()
    response = client.get(url)
    data = response.json()
    assert data['source_status'] == 'available' and data['total'] == 2 and data['next'] == 1
    assert data['header']['lifecycle']['survivor_count'] == 0 and data['drafts']['created']['items'] == ['draft-1']
    assert '/secret' not in response.text and path.read_bytes() == before
    digest = data['snapshot']['sha256']
    assert client.get(url + '&after=1').status_code == 400
    assert client.get(url + '&after=1&snapshot=' + digest).json()['items'][0]['status'] == 'unknown'
    manifest['lifecycle']['state'] = 'aborted'
    manifest['lifecycle']['survivors'] = None
    manifest['lifecycle'].pop('started_wall')
    manifest['inputs'] = {}; manifest['pinned'] = {}; manifest['budgets'] = {}; manifest['provenance'] = {}
    receipt['drafts'] = {}; receipt['verdicts'] = []; receipt['published_after'] = None
    path.write_text(json.dumps(receipt))
    assert client.get(url + '&snapshot=' + digest).status_code == 409
    minimal = client.get(url).json()
    assert minimal['header']['lifecycle']['survivor_count'] is None and minimal['drafts'] is None and minimal['total'] == 0
    manifest['kind'] = []
    path.write_text(json.dumps(receipt))
    assert client.get(url).json()['source_status'] == 'unsupported'
    manifest['kind'] = 'curator-session'; manifest['inputs'] = {'trace_sessions': 'bad'}
    path.write_text(json.dumps(receipt))
    assert client.get(url).json()['source_status'] == 'unsupported'
    path.write_text('{')
    assert client.get(url).json()['source_status'] == 'malformed'
    assert client.post(url).status_code == 405


def test_curator_session_reads_actual_minimal_close_out(tmp_path):
    from harness.curator.session import _close_out

    class Repository:
        def published(self):
            return 'v0'

    record = _close_out(Repository(), 'aborted-session', tmp_path, tmp_path, None, None,
                        ['pre-host failure'], {}, None, None, None)
    path = tmp_path / 'close-out.json'
    assert not path.read_bytes().endswith(b'\n')
    client = TestClient(create_app(Catalog(tmp_path / 'root'), frame_sources=FrameSources(curator_sessions=(('abort', path),))))
    result = client.get('/api/view/curator-sources/session?source=abort').json()
    assert result['source_status'] == 'available' and result['header']['id'] == record['manifest']['id']
    assert result['header']['lifecycle']['state'] == 'aborted' and result['drafts'] is None
    assert result['header']['lifecycle']['survivor_count'] is None and result['total'] == 0
    for key in ('ended_wall', 'stopped', 'returncode', 'survivors', 'errors', 'refused'):
        value = record['manifest']['lifecycle'].pop(key)
        path.write_text(json.dumps(record))
        assert client.get('/api/view/curator-sources/session?source=abort').json()['source_status'] == 'unsupported'
        record['manifest']['lifecycle'][key] = value
    record['manifest']['lifecycle']['state'] = 'sealed'
    path.write_text(json.dumps(record))
    assert client.get('/api/view/curator-sources/session?source=abort').json()['source_status'] == 'unsupported'


def test_curator_session_hygiene_metadata_validation_and_bounds(tmp_path):
    from harness.evaluation.core.sources import MAX_JSON_FILE_BYTES
    path = tmp_path / 'receipt'
    manifest = dict(schema='container-manifest/1', id='groom', kind='curator-session', owner_role='curator',
                    inputs=dict(session_kind='hygiene', trace_sessions=['s'], window_frames=0, window={},
                                coverage=dict(schema='curator-coverage/2', session='s', actor=None, last_step=None), drafts=[]),
                    pinned=dict(knowledge_version='v1', trace_manifest_sha256='a'*64, brief_sha256='b'*64, grooming_sha256='c'*64),
                    budgets=dict(wall_seconds=60, memory_bytes=100, disk_bytes=200, cap_usd='1E+2'),
                    lifecycle=dict(state='aborted', started_wall=1, ended_wall=2, stopped='timeout', returncode=-9,
                                   survivors=[42], errors=[], refused=[]),
                    provenance=dict(seconds=1, peak_memory_bytes=5, peak_disk_bytes=6), retention={})
    report = dict(created=[], renewed=[], aged=[], stale=[], abandoned=[], refused=[])
    receipt = dict(manifest=manifest, verdicts=[curator_row(status='unknown', version=None)], drafts=report, published_after=None, hint_resolutions=[], delayed_outcomes=None)
    client = TestClient(create_app(Catalog(tmp_path / 'root'), frame_sources=FrameSources(curator_sessions=(('groom', path),))))
    url = '/api/view/curator-sources/session?source=groom'
    def get():
        path.write_text(json.dumps(receipt))
        return client.get(url).json()
    data = get()
    assert data['source_status'] == 'available' and data['drafts']['created']['items'] == []
    assert data['header']['inputs']['coverage']['schema'] == 'curator-coverage/2'
    assert data['header']['budgets']['cap_usd'] == '1E+2' and data['header']['lifecycle']['survivor_count'] == 1
    receipt['published_after'] = 'v' + '9' * 1000
    bounded = get()['header']
    assert bounded['published_after'] is None and bounded['omitted_characters']['published_after'] == 1001
    receipt['published_after'] = None
    for section, key in (('inputs', 'coverage'), ('pinned', 'brief_sha256'),
                         ('pinned', 'grooming_sha256'), ('budgets', 'wall_seconds')):
        value = manifest[section].pop(key)
        assert get()['source_status'] == 'unsupported'
        manifest[section][key] = value
    manifest['lifecycle']['state'] = 'sealed'
    manifest['lifecycle'].update(stopped=None, returncode=0)
    assert get()['source_status'] == 'available'
    value = manifest['provenance'].pop('peak_disk_bytes')
    assert get()['source_status'] == 'unsupported'
    manifest['provenance']['peak_disk_bytes'] = value
    manifest['lifecycle']['state'] = 'aborted'
    manifest['lifecycle'].update(stopped='timeout', returncode=-9)
    for first, last in ((0, 0), (2, 1)):
        manifest['inputs']['window'] = dict(session='s', actor='actor-1', first=first, last=last)
        assert get()['source_status'] == 'unsupported'
    manifest['inputs']['window'] = dict(session='s', actor='actor-1', first=1, last=2)
    assert get()['source_status'] == 'available'
    manifest['inputs']['window'] = {}
    manifest['lifecycle']['survivors'] = ['42']
    assert get()['source_status'] == 'unsupported'
    manifest['lifecycle']['survivors'] = []
    manifest['budgets']['wall_seconds'] = 10**1000
    assert get()['source_status'] == 'unsupported'
    manifest['budgets']['wall_seconds'] = 60
    manifest['inputs']['coverage']['schema'] = 'old'
    assert get()['source_status'] == 'unsupported'
    manifest['inputs']['coverage']['schema'] = 'curator-coverage/2'
    receipt['verdicts'][0]['schema'] = 'old'
    assert get()['source_status'] == 'unsupported'
    path.write_bytes(b'x' * (MAX_JSON_FILE_BYTES + 1))
    assert client.get(url).json()['source_status'] == 'too_large'
    path.unlink(); path.mkdir()
    assert client.get(url).json()['source_status'] == 'unreadable'


# The curator runner's status file. Against R-FALSE-CLAIM: a spectator watching the paid live run must never read
# a missing or half-written status as a curator that has caught up (zero lag, zero backlog).
RUNNER_STATUS = '/api/view/run/base1/curator'


def test_the_runner_status_file_shows_how_far_the_curator_trails_play(tmp_path):
    from tests.test_curator_runner import World
    world = World(tmp_path / 'run' / 'curator-runner')
    world.play(1, 30)
    runner = world.runner()
    world.outcomes = ['accepted']
    runner.poll()  # one session over operations 1-30, which publishes v1 stamped with that window
    world.play(1, 5)
    runner.poll()  # play has reached operation 35; five operations wait below the trigger
    path = world.directory / 'status.json'
    before = path.read_bytes()
    body = curator_runner.status(path, 2000.0)
    assert path.read_bytes() == before and not any(p.name.startswith('.') for p in world.directory.iterdir())
    assert body['source_status'] == 'available' and body['read_wall'] == 2000.0
    assert body['snapshot']['bytes'] == len(before)
    status = body['status']
    assert status['status_schema'] == 'curator-runner-status/3' and status['session'] == 'run'
    assert status['state'] == 'polling'
    assert status['covered_prefix'] == dict(settled_through=35, restore=None,
                                            end=dict(actor_id='actor-1', op_seq=30, operation='op-30'))
    assert (status['examined_ops'], status['unconfirmed_ops'], status['unexamined_ops']) == (30, 0, 5)
    assert (status['latest_version'], status['publication_count'], status['baseline_published']) == (1, 1, False)
    assert status['drain'] is None and status['hygiene']['state'] == 'disabled'
    assert status['rate_breaker'] == dict(state='closed', failures=0, open_until_wall=None)
    # Only the bounded wire shape is projected: nothing retired, nothing per actor, no list that grows.
    assert set(status) == {'status_schema', 'session', 'state', 'updated_wall', 'ended_wall', 'covered_prefix',
                           'examined_ops', 'unconfirmed_ops', 'unexamined_ops', 'latest_version',
                           'publication_count', 'baseline_published', 'drain', 'hygiene', 'rate_breaker'}
    assert str(tmp_path) not in json.dumps(body)
    poll = curator_runner.latest_poll(world.directory.parent)
    assert poll['source_status'] == 'available'
    assert poll['status']['status_schema'] == curator_runner.POLL_SCHEMA
    assert poll['status']['poll_id'] == 2


def test_a_missing_partly_written_or_foreign_status_file_is_shown_as_such_never_as_zero(tmp_path):
    path = tmp_path / 'curator-runner' / 'status.json'
    get = lambda: curator_runner.status(path, 2000.0)
    assert get() == dict(source_status='missing', snapshot=None, read_wall=2000.0, status=None)
    path.parent.mkdir()
    whole = json.dumps(runner_status())
    path.write_text(whole[:len(whole) // 2])  # a status read while partly written
    partial = get()
    assert partial['source_status'] == 'malformed' and partial['status'] is None and partial['snapshot']['bytes']
    path.write_text(json.dumps(dict(runner_status(), schema='curator-runner-status/2')))
    assert get()['source_status'] == 'unsupported' and get()['status'] is None
    path.write_text('')
    assert get()['source_status'] == 'empty'
    path.unlink(); path.mkdir()
    assert get()['source_status'] == 'unreadable'
    unconfigured = curator_runner.status(None, 2000.0)
    assert unconfigured['source_status'] == 'not_configured' and unconfigured['status'] is None


def test_an_absent_or_unknown_runner_value_is_unknown_and_a_path_is_withheld(tmp_path):
    path = tmp_path / 'status.json'
    path.write_text(json.dumps(dict(schema='curator-runner-status/3', state='listening', examined_ops=-1,
        unexamined_ops='many', latest_version=1.5, baseline_published='no',
        covered_prefix=dict(end=None, restore=dict(seq=3, wall='then', target_version=3)),
        drain=dict(state='/Users/someone/private', target_last_operation=dict(actor_id='actor-1', op_seq=2)),
        hygiene='none', rate_breaker=dict(state='closed', failures=True))))
    status = curator_runner.status(path, 2000.0)['status']
    assert status['state'] == status['session'] == status['updated_wall'] == 'unknown'
    assert status['examined_ops'] == status['unexamined_ops'] == status['unconfirmed_ops'] == 'unknown'
    assert status['latest_version'] == status['publication_count'] == status['baseline_published'] == 'unknown'
    assert status['covered_prefix']['settled_through'] == 'unknown' and status['covered_prefix']['end'] is None
    assert status['covered_prefix']['restore'] == dict(seq=3, wall='unknown', target_version=3)
    assert status['hygiene'] == 'unknown' and status['rate_breaker']['failures'] == 'unknown'
    assert status['rate_breaker']['state'] == 'closed' and status['rate_breaker']['open_until_wall'] == 'unknown'
    assert '/Users' not in json.dumps(status)
    assert status['drain']['target_last_operation'] == dict(actor_id='actor-1', op_seq=2, operation='unknown')
    assert status['drain']['omitted_characters'] == {'state': 22}


def test_invalid_runner_values_never_break_the_projection(tmp_path):
    path = tmp_path / 'status.json'
    path.write_text(json.dumps(runner_status(updated_wall=1e20, examined_ops=10**30, drain=[], hygiene=None,
                                             covered_prefix=dict(settled_through=3, end='op-3', restore=None))))
    status = curator_runner.status(path, 2000.0)['status']
    # A finite wall time far out of range is passed on as recorded; the page shows it as unknown.
    assert status['updated_wall'] == 1e20
    assert status['examined_ops'] == 10**30  # an integer count is a count, however large
    assert status['drain'] == 'unknown' and status['hygiene'] is None
    assert status['covered_prefix'] == dict(settled_through=3, end='unknown', restore=None)
    poll = curator_runner.projection(dict(runner_status(), schema='curator-runner-poll/4', ended_wall=1600.0,
                                          outcome='read'))
    assert poll['status_schema'] == 'curator-runner-poll/4' and poll['outcome'] == 'read' and poll['ended_wall'] == 1600.0
    with pytest.raises(ValueError, match='unsupported curator runner schema'):
        curator_runner.projection(dict(runner_status(), schema='curator-runner-status/2'))


def test_latest_poll_rejects_the_previous_schema(tmp_path):
    directory = tmp_path / 'curator-runner'
    directory.mkdir()
    poll = dict(runner_status(), schema='curator-runner-poll/3', poll_id=1,
                decision=dict(disposition='regular'), demand=dict(disposition='absent'))
    (directory / 'polls.jsonl').write_text(json.dumps(poll) + '\n')
    assert curator_runner.latest_poll(tmp_path) == dict(source_status='unsupported', status=None)


def test_editorial_resolutions_filters_unsafe_source_ids():
    from harness.contracts import HINT_RESOLUTION
    from harness.viewer import curator

    rows = curator.resolution_rows([dict(
        schema=HINT_RESOLUTION, hint_id='hint-1', about=[], publication_version=None, fact_ids=[],
        outcome='open', session_id='session-1', recorded_wall=100.0, excerpt='Check water source.',
        source_ids=['safe-source-1', '/Users/private/secret/frame.png', 'safe-source-2'], world='field')])
    assert rows[0]['source_ids'] == ['safe-source-1', 'safe-source-2']
