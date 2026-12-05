"""Trace projection and the sealed-memory evidence reader (#452).

The synthetic fixture is portable. The real-evidence scan projects the sealed #397 lineage
and skips when the evidence store is absent from this checkout.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys

import pytest

from harness.historical import ARCHIVE_COMBINATIONS, archive_sessions, project_historical
from harness.historical import memory_reader
from harness.trace.projection import ProjectionError, _private_event, _result, project
from tests.curator_trace import SESSION_ID, archive_package, make_long_session, png, record_package as shared_record_package

ROOT = Path(__file__).resolve().parents[1]
# A worktree has no evidence store; ENACTIVE_EVIDENCE_ROOT points at a checkout's sealed store.
EVIDENCE = Path(os.environ.get('ENACTIVE_EVIDENCE_ROOT', ROOT/'.runtime'/'evidence'))/'397-seven-day'
TOKEN = 'secret-custody-token-0123456789abcdef'
BASE_URL = 'http://127.0.0.1:52341'
ROUTE_KEY = 'provider-route-key-should-never-appear'


def make_session(root: Path, name='s1', *, session_id=SESSION_ID) -> Path:
    session = root/name
    (session/'sources').mkdir(parents=True)
    (session/'contexts').mkdir()
    actor_dir = session/'actors'/'001'
    actor_dir.mkdir(parents=True)
    db = sqlite3.connect(session/'session.sqlite3')
    db.executescript('''
        CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE sources(id TEXT PRIMARY KEY, metadata TEXT NOT NULL, bytes INTEGER NOT NULL);
        CREATE TABLE operations(id TEXT PRIMARY KEY, actor TEXT NOT NULL, kind TEXT NOT NULL, created_wall REAL NOT NULL,
            deadline REAL NOT NULL, input_json TEXT NOT NULL, final_json TEXT);
        CREATE TABLE native_intents(id TEXT PRIMARY KEY, operation TEXT NOT NULL, receipt TEXT, source TEXT, timing TEXT NOT NULL);
        CREATE TABLE collections(native_id TEXT PRIMARY KEY, receipt TEXT NOT NULL, source TEXT);''')
    db.execute("INSERT INTO metadata VALUES('session', ?)", (json.dumps(session_id),))
    for i, color in ((2, 'red'), (3, 'blue')):
        sid = f'{session_id}-{i}'
        data = png(color)
        (session/'sources'/f'{sid}.png').write_bytes(data)
        db.execute('INSERT INTO sources VALUES(?,?,?)',
                   (sid, json.dumps(dict(source_id=sid, sha256=hashlib.sha256(data).hexdigest())), len(data)))
    db.execute('INSERT INTO operations VALUES(?,?,?,?,?,?,?)', ('op1', 'b'*32, 'observe', 1.0, 9.0, '[]',
               json.dumps(dict(status='completed', token=TOKEN))))
    db.execute('INSERT INTO operations VALUES(?,?,?,?,?,?,?)', ('op2', 'b'*32, 'input', 2.0, 9.0,
               json.dumps([dict(type='key', key='RIGHT', modifiers=[], secret=TOKEN)]), None))
    db.execute("INSERT INTO native_intents VALUES('n1','op1',NULL,?, 't')", (f'{session_id}-2',))
    db.execute("INSERT INTO native_intents VALUES('n2','op2',NULL,?, 't')", (f'{session_id}-3',))
    db.commit()
    db.close()
    (actor_dir/'actor.json').write_text(json.dumps(dict(token=TOKEN, base_url=BASE_URL, actor_id='b'*32)))
    (actor_dir/'route.json').write_text(json.dumps(dict(provider=dict(api_key=ROUTE_KEY, base_url=BASE_URL))))
    (actor_dir/'frozen.json').write_text(json.dumps(dict(actor_id='b'*32)))
    (actor_dir/'host-process.json').write_text(json.dumps(dict(pid=1, argv=['host', TOKEN])))
    (actor_dir/'prompt.txt').write_text('Play the game.')
    events = [
        dict(type='host-start', schema='player-host/14', telemetry_version=14),
        dict(type='tool-start', tool_call_id='c1', tool='computer_input',
             arguments=dict(actions=[dict(type='key', key='RIGHT', modifiers=[])], authorization=TOKEN)),
        dict(type='tool-result', tool_call_id='c1', tool='computer_input', wall_time='t',
             result=dict(isError=False, content=[dict(type='text', text=json.dumps(dict(
                 schema='player-computer-result/1', operation_id='op2', status='completed', token=TOKEN,
                 base_url=BASE_URL, source=dict(source_id=f'{session_id}-3'))))])),
        dict(type='response-complete', purpose='player', usage=dict(input=1), route=BASE_URL),
    ]
    (actor_dir/'host.jsonl').write_text('\n'.join(json.dumps(e) for e in events))
    (session/'contexts'/'ctx.json').write_text(json.dumps(dict(
        schema='player-handoff-context/1', context_id='ctx', summary='carry on', knowledge={}, token=TOKEN)))
    (session/'custodian-stdout.txt').write_text(TOKEN)
    return session


def all_bytes(root: Path) -> bytes:
    return b''.join(p.read_bytes() for p in root.rglob('*') if p.is_file())


def test_projection_omits_agenda_files_calls_and_telemetry(tmp_path):
    session = make_session(tmp_path)
    actor = session/'actors'/'001'
    private = ('frozen-agenda-text', 'final-agenda-text', 'private-ancestry', 'private-thread-text')
    files = (actor/'agenda.json', actor/'agenda-final.json', session/'source-index.json')
    for path, value in zip(files, private[:3], strict=True):
        path.write_text(json.dumps({'private': value}))
    events = [
        dict(type='tool-start', tool='player_agenda', tool_call_id='agenda-edit', arguments={'text': private[3]}),
        dict(type='tool-result', tool_call_id='agenda-edit', result={'structuredContent': {'id': private[3]}}),
        dict(type='tool-start', tool='player_agenda', tool_call_id='unfinished-agenda', arguments={'text': private[3]}),
        dict(type='tool-refused', tool='player_agenda', tool_call_id='refused-agenda', reason=private[3]),
        dict(type='player-agenda', threads=[private[3]]),
    ]
    with (actor/'host.jsonl').open('a') as stream:
        stream.write('\n' + ''.join(json.dumps(e) + '\n' for e in events))
    out = tmp_path/'trace'
    package = project([session], out)
    assert {'agenda.json', 'agenda-final.json', 'source-index.json'} <= set(package['never_projected'])
    data = all_bytes(out)
    assert all(value.encode() not in data for value in (*private, 'player_agenda', 'player-agenda', 'agenda-edit'))


def test_reflection_diagnostic_is_private_without_a_request_join(tmp_path):
    session = make_session(tmp_path)
    diagnostic = dict(type='working-state-reflection-diagnostic', request_id='request-2',
                      code='unearned_ref', monotonic_ms=10, wall_time='2026-12-01T00:00:00.000Z')
    assert _private_event(diagnostic, set(), set())
    with (session/'actors'/'001'/'host.jsonl').open('a') as stream:
        stream.write('\n' + json.dumps(diagnostic) + '\n')
    out = tmp_path/'trace'
    manifest = project([session], out)
    assert manifest['schema'] == 'trace-projection/3'
    assert manifest['secret_guard'] == 'passed'
    data = all_bytes(out)
    assert diagnostic['type'].encode() not in data
    assert diagnostic['code'].encode() not in data


def test_projection_keeps_what_the_actor_saw_and_drops_every_secret(tmp_path):
    session = make_session(tmp_path)
    out = tmp_path/'trace'
    manifest = project([session], out)
    data = all_bytes(out)
    for secret in (TOKEN, BASE_URL, ROUTE_KEY):
        assert secret.encode() not in data
    steps = [json.loads(line) for line in (out/'s1'/'001'/'steps.jsonl').read_text().splitlines()]
    assert [s['kind'] for s in steps] == ['observe', 'input'] and steps[1]['actions'] == [
        dict(type='key', key='RIGHT', modifiers=[])]
    assert steps[0]['status'] == 'completed' and steps[1]['frame'] == f'{"a"*32}-3'
    tool = json.loads((out/'s1'/'001'/'tools.jsonl').read_text())
    assert tool['arguments'] == dict(actions=[dict(type='key', key='RIGHT', modifiers=[])])
    assert tool['outcome'] == dict(error=False, schema='player-computer-result/1', operation_id='op2',
                                   status='completed', source_id=f'{"a"*32}-3')
    assert (out/'s1'/'001'/'received.txt').read_text() == 'Play the game.'
    assert 'summary' not in json.loads((out/'s1'/'handoffs'/'ctx.json').read_text())
    names = {p.name for p in out.rglob('*')}
    assert not names & {'actor.json', 'route.json', 'host-process.json', 'custodian-stdout.txt', 'host.jsonl'}
    assert manifest['sessions'][0]['actors'][0]['frames'] == 2
    for relative, digest in manifest['files'].items():
        assert hashlib.sha256((out/relative).read_bytes()).hexdigest() == digest


def no_output(tmp_path) -> bool:
    return not (tmp_path/'trace').exists() and not list(tmp_path.glob('.trace.partial-*'))


def test_a_short_result_projects_its_operation_and_frame_from_the_full_record_beside_it():
    frame = f'{"a"*32}-3'
    shown = dict(schema='player-computer-result/2', status='completed', source_id=frame, width=4, height=4)
    record = dict(schema='player-computer-operation/1', operation_id='op2', status='completed', token=TOKEN,
                  source=dict(source_id=frame), receipts=[dict(reason=TOKEN)])
    outcome = _result(dict(isError=False, content=[dict(type='text', text=json.dumps(shown))], structuredContent=record))
    assert outcome == dict(error=False, schema='player-computer-operation/1', operation_id='op2',
                           status='completed', source_id=frame)
    assert TOKEN not in json.dumps(outcome)


def test_a_frame_that_differs_from_its_sealed_hash_is_refused_and_leaves_nothing(tmp_path):
    session = make_session(tmp_path)
    (session/'sources'/f'{"a"*32}-3.png').write_bytes(png('green'))
    with pytest.raises(ProjectionError, match='SHA-256'):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)


@pytest.mark.parametrize('channel', ['final report', 'handoff knowledge',
                                     'error reason', 'key pattern'])
def test_the_secret_guard_fails_closed_on_free_text_channels(tmp_path, channel):
    session = make_session(tmp_path)
    actor = session/'actors'/'001'
    if channel == 'final report':
        (actor/'player-final.txt').write_text(f'Done. My token was {TOKEN}.')
    elif channel == 'handoff knowledge':
        (session/'contexts'/'ctx.json').write_text(json.dumps(dict(
            schema='player-handoff-context/1', context_id='ctx', summary='carry on',
            knowledge=dict(records=[dict(text=f'connect to {BASE_URL}')]))))
    elif channel == 'error reason':
        events = [json.loads(line) for line in (actor/'host.jsonl').read_text().splitlines()]
        events[2]['result']['content'][0]['text'] = json.dumps(dict(status='failed', reason=f'cannot reach {BASE_URL}'))
        (actor/'host.jsonl').write_text('\n'.join(json.dumps(e) for e in events))
    else:
        (actor/'player-final.txt').write_text('debug: Bearer abcdefghijklmnopqrstuvwxyz0123')
    with pytest.raises(ProjectionError, match='Secret guard'):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)


def test_historical_memory_projection_uses_the_same_secret_guard(tmp_path):
    entry = next(e for e in archive_sessions().values() if e.run == 'sd1a1')
    session = archive_package(make_session(tmp_path, entry.run, session_id=entry.session), entry)
    memory = tmp_path/'m.sqlite3'
    make_store(memory)
    db = sqlite3.connect(memory)
    db.execute('UPDATE records SET document=? WHERE id=?',
               (json.dumps(dict(actor_id='x', created_wall=1, text=TOKEN, data={})), 'r1'))
    db.commit()
    db.close()
    with pytest.raises(ProjectionError, match='Secret guard'):
        project_historical([session], tmp_path/'trace', memory=memory)
    assert no_output(tmp_path)


def test_wait_durations_input_sources_and_refused_or_unfinished_calls_are_kept(tmp_path):
    session = make_session(tmp_path)
    db = sqlite3.connect(session/'session.sqlite3')
    db.execute('INSERT INTO operations VALUES(?,?,?,?,?,?,?)', ('op3', 'b'*32, 'input', 3.0, 9.0,
               json.dumps([dict(type='wait', seconds=2.5)]), None))
    db.commit()
    db.close()
    actor = session/'actors'/'001'
    events = [json.loads(line) for line in (actor/'host.jsonl').read_text().splitlines()]
    events[1]['arguments']['source_id'] = f'{"a"*32}-2'
    events += [dict(type='tool-start', tool_call_id='c2', tool='computer_input', arguments=dict(actions=[])),
               dict(type='tool-refused', tool_call_id='c2', tool='computer_input', reason='orderly-stop'),
               dict(type='tool-start', tool_call_id='c3', tool='computer_observe', arguments={})]
    (actor/'host.jsonl').write_text('\n'.join(json.dumps(e) for e in events))
    project([session], tmp_path/'trace')
    steps = [json.loads(line) for line in (tmp_path/'trace'/'s1'/'001'/'steps.jsonl').read_text().splitlines()]
    assert steps[2]['actions'] == [dict(type='wait', seconds=2.5)]
    tools = [json.loads(line) for line in (tmp_path/'trace'/'s1'/'001'/'tools.jsonl').read_text().splitlines()]
    assert tools[0]['arguments']['source_id'] == f'{"a"*32}-2'
    assert tools[1]['outcome'] == dict(refused=True, reason='orderly-stop')
    assert tools[2]['tool'] == 'computer_observe' and tools[2]['outcome'] == dict(unfinished=True)


@pytest.mark.parametrize('damage', ['foreign frame id', 'symlinked prompt', 'no frozen inputs', 'bad event'])
def test_damaged_sealed_inputs_are_refused(tmp_path, damage):
    session = make_session(tmp_path)
    actor = session/'actors'/'001'
    if damage == 'foreign frame id':
        db = sqlite3.connect(session/'session.sqlite3')
        db.execute("UPDATE native_intents SET source='../../escape-2' WHERE id='n1'")
        db.commit()
        db.close()
    elif damage == 'symlinked prompt':
        (actor/'prompt.txt').unlink()
        (actor/'prompt.txt').symlink_to(actor/'actor.json')
    elif damage == 'no frozen inputs':
        (actor/'frozen.json').unlink()
    else:
        (actor/'host.jsonl').write_text('{"type": "tool-start"')
    with pytest.raises(ProjectionError):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)


def test_stray_files_in_the_actors_directory_are_ignored(tmp_path):
    session = make_session(tmp_path)
    (session/'actors'/'.DS_Store').write_bytes(b'x')
    manifest = project([session], tmp_path/'trace')
    assert [a['directory'] for a in manifest['sessions'][0]['actors']] == ['001']


def test_workbench_commands_over_a_projection(tmp_path):
    from harness.trace import workbench
    project([make_session(tmp_path)], tmp_path/'trace')

    def run(*args):
        out = io.StringIO()
        workbench.main([*args], out=out)
        return [json.loads(line) for line in out.getvalue().splitlines()]

    trace = str(tmp_path/'trace')
    assert [s['seq'] for s in run('steps', trace, '--kind', 'input')] == [2]
    frames = run('frames', trace, '--actor', 's1/001')
    assert [f['frame'] for f in frames] == [f'{"a"*32}-2', f'{"a"*32}-3']
    assert run('tools', trace, '--tool', 'computer_input')[0]['outcome']['status'] == 'completed'
    cells = run('diff', trace, frames[0]['frame'], frames[1]['frame'], '--grid', '2x2')
    assert len(cells) == 4 and all(c['changed_fraction'] == 1.0 for c in cells)
    assert [n['frame'] for n in run('similar', trace, frames[0]['frame'], '--k', '1')] == [frames[1]['frame']]
    for bad in (['diff', trace, '../manifest', frames[0]['frame']], ['similar', trace, '..']):
        with pytest.raises(SystemExit):
            run(*bad)


def test_workbench_entry_imports_from_the_curator_copy(tmp_path):
    workbench = tmp_path/'workbench'
    package = workbench/'harness'
    shutil.copytree(ROOT/'harness'/'trace', package/'trace', ignore=shutil.ignore_patterns('__pycache__'))
    (package/'__init__.py').write_text('')
    result = subprocess.run(
        [sys.executable, '-I', '-B', '-c', "import sys; sys.path.insert(0, '.'); "
         "from harness.trace import workbench; assert 'harness.trace.projection' not in sys.modules"],
        cwd=workbench, capture_output=True, text=True, timeout=15,
    )
    assert result.returncode == 0, result.stderr


def test_projection_never_overwrites_an_existing_target(tmp_path):
    session = make_session(tmp_path)
    (tmp_path/'trace').mkdir()
    with pytest.raises(ProjectionError, match='must not exist'):
        project([session], tmp_path/'trace')


def test_workbench_refuses_an_old_projection(tmp_path, capsys):
    from harness.trace import workbench

    trace = tmp_path/'trace'
    manifest = project([make_session(tmp_path)], trace)
    (trace/'manifest.json').write_text(json.dumps(dict(manifest, schema='trace-projection/2')))
    with pytest.raises(SystemExit) as caught:
        workbench.main(['steps', str(trace)])
    assert caught.value.code == 2
    assert 'Expected a trace-projection/3 manifest' in capsys.readouterr().err


@pytest.fixture
def labelled_sessions(tmp_path):
    sessions = []
    expected = []
    for name, session_id in [('pond', SESSION_ID), ('forest', 'b' * 32)]:
        session = make_long_session(tmp_path, name, steps=1, actors=('001',), session_id=session_id)
        labels = dict(world=name, lineage=f'{name} survivor', admission=3)
        record_package(session, session_id=session_id, labels=labels)
        sessions.append(session)
        expected.append(dict(name=name, session_id=session_id, **labels, label_check=None, label_error=None))
    return sessions[0], sessions[1], expected


def test_projection_records_verified_session_labels_from_two_worlds(tmp_path, labelled_sessions):
    first, second, expected = labelled_sessions
    out = tmp_path/'trace'
    manifest = project([first, second], out)
    assert manifest['schema'] == 'trace-projection/3'
    assert [{key: row[key] for key in expected[0]} for row in manifest['sessions']] == expected
    assert json.loads((out/'manifest.json').read_text()) == manifest
    assert not list(out.rglob('watch-start.json'))
    assert b'raw package sentinel' not in all_bytes(out)


@pytest.mark.parametrize('lineage,admission', [('pond survivor', 3), (None, None)])
def test_sealed_version_ten_package_supplies_no_world(tmp_path, lineage, admission):
    session_id = 'd16ea238c2794897a7839549df297a69'
    session = make_long_session(tmp_path, steps=1, actors=('001',), session_id=session_id)
    archive_package(session, archive_sessions()[session_id])
    record_package(session, schema='campaign-run/10', session_id=session_id, labels=dict(lineage=lineage, admission=admission))
    entry, = project_historical([session], tmp_path/'trace')['sessions']
    assert (entry['world'], entry['lineage'], entry['admission'], entry['label_check'], entry['label_error']) == (
        None, lineage, admission, None, None)


@pytest.mark.parametrize(('schema', 'indexed_sid', 'context'), [
    ('campaign-run/12', '49964eb42a7d4dabaef0c5ff6230a9be', None),
    ('campaign-run/13', '3bf4413b14c83ceff112ca69a99e2715', dict(phase='late')),
])
def test_archived_labels_require_closed_archive_index(tmp_path, schema, indexed_sid, context):
    indexed = make_long_session(tmp_path, 'indexed', steps=1, actors=('001',), session_id=indexed_sid)
    archive_package(indexed, archive_sessions()[indexed_sid])
    record_package(indexed, schema=schema, session_id=indexed_sid, context=context,
                   labels=dict(world='campground', lineage='survivor', admission=1))
    unindexed = make_long_session(tmp_path, 'unindexed', steps=1, actors=('001',), session_id='c' * 32)
    record_package(unindexed, schema=schema, session_id='c' * 32,
                   labels=dict(world='secret-world', lineage='secret-lineage', admission=1))
    ok, = project_historical([indexed], tmp_path/'trace')['sessions']
    assert (ok['world'], ok['lineage'], ok['admission'], ok['label_check']) == ('campground', 'survivor', 1, None)
    assert ok['context'] == (context or {})
    with pytest.raises(ProjectionError, match='not listed'):
        project_historical([unindexed], tmp_path/'refused')


def test_world_label_can_have_null_lineage_and_admission(tmp_path):
    session = make_long_session(tmp_path, steps=1, actors=('001',))
    labels = dict(world='pond', lineage=None, admission=None)
    record_package(session, labels=labels)
    entry, = project([session], tmp_path/'trace')['sessions']
    assert {key: entry[key] for key in labels} == labels
    assert entry['label_check'] is entry['label_error'] is None


def refresh_launch_digest(session: Path) -> None:
    launch = session/'watch-start.json'
    opening = json.loads(launch.read_bytes())
    opening['manifest_sha256'] = hashlib.sha256((session/'manifest.json').read_bytes()).hexdigest()
    launch.write_text(json.dumps(opening))


def record_package(session: Path, *, labels, schema='campaign-run/16', session_id=SESSION_ID, context=None):
    if schema != 'campaign-run/16':
        shared_record_package(session, labels=labels, schema=schema, session_id=session_id, context=context)
        return
    shared_record_package(session, labels=labels, schema=schema, session_id=session_id)
    path = session/'manifest.json'
    path.write_text(json.dumps(dict(json.loads(path.read_bytes()), context=context or {}, live_knowledge_updates=False)))
    refresh_launch_digest(session)


def assert_failed_labels(out: Path, labelled_sessions, check: str, diagnostic: str) -> None:
    first, second, expected = labelled_sessions
    entry, untouched = project([first, second], out)['sessions']
    assert entry['world'] is entry['lineage'] is entry['admission'] is None
    assert (entry['label_check'], entry['label_error']) == (check, diagnostic)
    assert entry['actors'][0]['frames'] == 1
    assert {key: untouched[key] for key in expected[1]} == expected[1]
    assert b'private-diagnostic-sentinel' not in all_bytes(out)


@pytest.mark.parametrize('labels,diagnostic', [
    pytest.param(None, 'run package manifest lacks its required labels', id='missing-labels'),
    pytest.param(dict(world='pond', admission=None), 'run package manifest lacks its required labels',
                 id='world-with-missing-lineage-field'),
    pytest.param(dict(world='private-diagnostic-sentinel\n', lineage='survivor', admission=3),
                 'run package manifest has an invalid world label', id='non-printable-world'),
    pytest.param(dict(world='pond', lineage='private-diagnostic-sentinel\n', admission=3),
                 'run package manifest has an invalid lineage label', id='non-printable-lineage'),
    pytest.param(dict(world='pond', lineage='survivor', admission=True),
                 'run package manifest has an invalid admission position', id='invalid-admission'),
    pytest.param(dict(world='pond', lineage='survivor', admission=0),
                 'run package manifest has an invalid admission position', id='admission-below-range'),
    pytest.param(dict(world='pond', lineage='survivor', admission=10001),
                 'run package manifest has an invalid admission position', id='admission-above-range'),
    pytest.param(dict(world='pond', lineage='s' * 41, admission=3),
                 'run package manifest has an invalid lineage label', id='lineage-too-long'),
    pytest.param(dict(world='pond', lineage=5, admission=3),
                 'run package manifest has an invalid lineage label', id='lineage-not-text'),
    pytest.param(dict(world='pond', lineage='survivor', admission=None),
                 'run package manifest must label lineage and admission together', id='lineage-without-admission'),
    pytest.param(dict(world='pond', lineage=None, admission=3),
                 'run package manifest must label lineage and admission together', id='admission-without-lineage'),
    pytest.param(dict(world=None, lineage='survivor', admission=3),
                 'run package manifest must label the world of a lineage', id='lineage-without-world'),
])
def test_unusable_label_shapes_keep_the_trace_and_no_labels(tmp_path, labelled_sessions, labels, diagnostic):
    session, _, _ = labelled_sessions
    package = session/'manifest.json'
    document = json.loads(package.read_bytes())
    if labels is None:
        del document['labels']
    else:
        document['labels'] = labels
    package.write_text(json.dumps(document))
    refresh_launch_digest(session)
    assert_failed_labels(tmp_path/'trace', labelled_sessions, 'manifest-schema', diagnostic)


@pytest.mark.parametrize('file,check,diagnostic', [
    ('manifest.json', 'manifest-schema', 'unsupported run package manifest schema'),
    ('watch-start.json', 'supervisor-digest', 'unsupported supervisor launch record schema'),
])
def test_label_evidence_that_is_not_an_object_keeps_the_trace_and_no_labels(
        tmp_path, labelled_sessions, file, check, diagnostic):
    session, _, _ = labelled_sessions
    (session/file).write_bytes(b'[]')
    assert_failed_labels(tmp_path/'trace', labelled_sessions, check, diagnostic)


@pytest.mark.parametrize('file,limit,check', [
    ('manifest.json', 1048576, 'manifest-schema'),
    ('watch-start.json', 65536, 'supervisor-digest'),
])
@pytest.mark.parametrize('damage,detail', [
    ('missing', 'missing or unreadable'),
    ('symlink', 'missing or unreadable'),
    ('oversize', 'exceeds its byte bound'),
    ('bad JSON', 'has invalid JSON'),
    ('duplicate key', 'has invalid JSON'),
])
def test_unusable_label_evidence_files_keep_the_trace_and_no_labels(
        tmp_path, labelled_sessions, file, limit, check, damage, detail):
    session, _, _ = labelled_sessions
    path = session/file
    if damage == 'missing':
        path.unlink()
    elif damage == 'symlink':
        target = path.rename(path.with_suffix('.original.json'))
        path.symlink_to(target)
    elif damage == 'oversize':
        path.write_bytes(path.read_bytes().ljust(limit + 1))
    elif damage == 'bad JSON':
        path.write_bytes(b'{')
    else:
        path.write_bytes(b'{"private-diagnostic-sentinel":0,"private-diagnostic-sentinel":0,' + path.read_bytes()[1:])
    if file == 'manifest.json' and path.is_file():
        refresh_launch_digest(session)
    assert_failed_labels(tmp_path/'trace', labelled_sessions, check, f'{file} {detail}')


@pytest.mark.parametrize('file,field,value,check,diagnostic', [
    ('manifest.json', 'session', 'private-diagnostic-sentinel', 'manifest-session',
     'manifest session differs from sealed session'),
    ('watch-start.json', 'schema', 'private-diagnostic-sentinel', 'supervisor-digest',
     'unsupported supervisor launch record schema'),
    ('watch-start.json', 'session', 'private-diagnostic-sentinel', 'supervisor-digest',
     'supervisor launch record session differs from sealed session'),
    ('watch-start.json', 'manifest_sha256', None, 'supervisor-digest',
     'manifest SHA-256 differs from supervisor launch record'),
    ('manifest.json', 'labels', dict(world='farm', lineage='pond survivor', admission=3), 'supervisor-digest',
     'manifest SHA-256 differs from supervisor launch record'),
])
def test_mismatched_label_evidence_keeps_the_trace_and_no_labels(
        tmp_path, labelled_sessions, file, field, value, check, diagnostic):
    session, _, _ = labelled_sessions
    path = session/file
    document = json.loads(path.read_bytes())
    if value is None:
        del document[field]
    else:
        document[field] = value
    path.write_text(json.dumps(document))
    if file == 'manifest.json' and check != 'supervisor-digest':
        refresh_launch_digest(session)
    assert_failed_labels(tmp_path/'trace', labelled_sessions, check, diagnostic)


@pytest.mark.parametrize('name,session_id,diagnostic', [
    ('s1', 'b' * 32, 'Two sessions share a name'),
    ('s2', SESSION_ID, 'Two session directories share a sealed identifier'),
])
def test_projection_requires_distinct_names_and_sealed_identifiers(tmp_path, name, session_id, diagnostic):
    first = make_long_session(tmp_path/'first', steps=1, actors=('001',))
    second = make_long_session(tmp_path/'second', name, steps=1, actors=('001',), session_id=session_id)
    with pytest.raises(ProjectionError, match=diagnostic):
        project([first, second], tmp_path/'trace')
    assert no_output(tmp_path)


def make_store(path: Path, schema='player-memory/2'):
    db = sqlite3.connect(path)
    db.executescript('''
        CREATE TABLE metadata (schema TEXT NOT NULL);
        CREATE TABLE sources (id TEXT PRIMARY KEY, metadata TEXT NOT NULL, png BLOB);
        CREATE TABLE programs (id TEXT PRIMARY KEY, document TEXT NOT NULL, parent_id TEXT);
        CREATE TABLE records (id TEXT PRIMARY KEY, document TEXT NOT NULL, kind TEXT NOT NULL, supersedes TEXT,
            program_id TEXT);
        CREATE TABLE record_sources (owner TEXT NOT NULL, target TEXT NOT NULL, PRIMARY KEY(owner,target));
        CREATE TABLE record_supports (owner TEXT NOT NULL, target TEXT NOT NULL, PRIMARY KEY(owner,target));''')
    db.execute('INSERT INTO metadata VALUES (?)', (schema,))
    db.execute('INSERT INTO records VALUES (?,?,?,?,?)', ('r1', json.dumps(dict(actor_id='x', created_wall=1,
               text='tank holds water', data={})), 'claim', None, None))
    db.execute('INSERT INTO records VALUES (?,?,?,?,?)', ('r2', json.dumps(dict(actor_id='y', created_wall=2,
               text='correction', data={})), 'correction', 'r1', None))
    db.execute("INSERT INTO record_supports VALUES ('r2','r1')")
    db.commit()
    db.close()


def test_evidence_reader_reads_a_sealed_store_without_writing_beside_it(tmp_path):
    make_store(tmp_path/'m.sqlite3')
    db = sqlite3.connect(tmp_path/'m.sqlite3')
    db.execute('PRAGMA journal_mode=WAL')  # a WAL store: a plain read-only open would create -shm
    db.close()
    before = sorted(p.name for p in tmp_path.iterdir())
    store = memory_reader.read(tmp_path/'m.sqlite3')
    assert [r['id'] for r in store['records']] == ['r1', 'r2']
    assert store['records'][1]['supersedes'] == 'r1' and store['records'][1]['supports'] == ['r1']
    assert sorted(p.name for p in tmp_path.iterdir()) == before


def test_evidence_reader_refuses_an_unchecked_write_ahead_log(tmp_path):
    make_store(tmp_path/'m.sqlite3')
    (tmp_path/'m.sqlite3-wal').write_bytes(b'unapplied rows')
    with pytest.raises(memory_reader.StoreError, match='write-ahead log'):
        memory_reader.read(tmp_path/'m.sqlite3')


@pytest.mark.parametrize('schema', ['player-memory/1', 'player-memory/3'])
def test_evidence_reader_refuses_other_schemas(tmp_path, schema):
    make_store(tmp_path/'m.sqlite3', schema)
    with pytest.raises(memory_reader.StoreError, match='expected player-memory/2'):
        memory_reader.read(tmp_path/'m.sqlite3')


def secrets_of(sessions) -> set[str]:
    secrets = set()
    for session in sessions:
        for path in session.glob('actors/*/actor.json'):
            value = json.loads(path.read_text())
            secrets |= {value['token'], value['base_url']}
        routes = list(session.glob('actors/*/route.json'))
        stack = [json.loads(path.read_text()) for path in routes]
        while stack:
            item = stack.pop()
            if isinstance(item, dict):
                stack.extend(item.values())
            elif isinstance(item, list):
                stack.extend(item)
            elif isinstance(item, str) and len(item) >= 12 and ('://' in item or 'key' in item.lower()):
                secrets.add(item)
    return secrets


# Development lineages only: #382's three lineages, stored as `lh1`–`lh3`, are held out and never projected here (owner
# decision, 8 November 2026). The #372 runs are the seeded sample of docs/design/probe-protocol.md.
SAMPLE_372 = ('aidB3', 'ceil09', 'ceil07', 'ceil05', 'aidB9', 'aidA5')
DEV_LOOP = EVIDENCE.parent/'372-382-dev-loop'


@pytest.mark.skipif(not (DEV_LOOP/'computer-sessions').is_dir(), reason='sealed #372 evidence not on this checkout')
@pytest.mark.parametrize('run', SAMPLE_372)
def test_real_372_projection_carries_no_token_route_or_key(tmp_path, run):
    session = DEV_LOOP/'computer-sessions'/run
    project_historical([session], tmp_path/'trace', memory=DEV_LOOP/f'player-memory-{run}.sqlite3')
    secrets = secrets_of([session])
    data = all_bytes(tmp_path/'trace')
    assert len(secrets) >= 2 and not [s for s in secrets if s.encode() in data]
    assert not re.search(rb'sk-[A-Za-z0-9_-]{16,}|Bearer [A-Za-z0-9]{16,}', data)


@pytest.mark.skipif(not (EVIDENCE/'computer-sessions').is_dir(), reason='sealed #397 evidence not on this checkout')
def test_real_397_projection_carries_no_token_route_or_key(tmp_path):
    out = tmp_path/'trace'
    sessions = sorted((EVIDENCE/'computer-sessions').glob('sd1a*'))
    manifest = project_historical(sessions, out, memory=EVIDENCE/'player-memory-sd1.sqlite3')
    secrets = secrets_of(sessions)
    data = all_bytes(out)
    assert len(secrets) > 14 and not [s for s in secrets if s.encode() in data]
    assert not re.search(rb'sk-[A-Za-z0-9_-]{16,}|Bearer [A-Za-z0-9]{16,}', data)
    assert len(manifest['sessions']) == 7 and len(memory_reader.read(EVIDENCE/'player-memory-sd1.sqlite3')['records']) == 11


from harness.trace import sidecar  # noqa: E402


def manifest(**changes):
    value = dict(schema='container-manifest/1', id='study/s1', kind='draft', owner_role='curator', inputs={},
                 pinned={}, budgets={}, lifecycle=dict(state='open'), provenance={}, retention={})
    value.update(changes)
    return value


@pytest.mark.parametrize('change', [dict(kind='cache'), dict(lifecycle=dict(state='published')),
                                    dict(schema='container-manifest/2'), dict(id=''), dict(inputs=[]),
                                    dict(extra=1)])
def test_container_manifests_are_validated(change):
    with pytest.raises(sidecar.ManifestError):
        sidecar.validate(manifest(**change))
    assert sidecar.validate(manifest())['kind'] == 'draft'


def test_sidecar_cli_writes_a_valid_index_without_secret_file_digests(tmp_path):
    study = tmp_path/'study'
    (study/'computer-sessions').mkdir(parents=True)
    session = make_session(study/'computer-sessions')
    (session/'actors'/'001'/'frozen.json').write_text(json.dumps(dict(
        actor_id='b'*32, files={'actor.json': 'a'*64, 'route.json': 'b'*64, 'prompt.txt': 'c'*64})))
    sidecar.main([str(study), '--study', 'study', '--out', str(tmp_path/'index.json')])
    index = json.loads((tmp_path/'index.json').read_text())
    assert index['schema'] == 'container-index/1' and len(index['containers']) == 1
    manifest = sidecar.validate(index['containers'][0])
    assert manifest['inputs']['actors'][0]['given_sha256'] == {'prompt.txt': 'c'*64}
    assert 'a'*64 not in json.dumps(index) and 'b'*64 not in json.dumps(index)


@pytest.mark.skipif(not (EVIDENCE/'computer-sessions').is_dir(), reason='sealed #397 evidence not on this checkout')
def test_tracked_397_sidecar_index_matches_the_sealed_sessions():
    tracked = json.loads((ROOT/'data'/'containers'/'397-seven-day.json').read_text())
    assert tracked['containers'] == sidecar.actor_sessions(EVIDENCE, '397-seven-day')
    text = json.dumps(tracked)
    assert 'actor.json' not in text and 'route.json' not in text


def test_current_public_arguments_are_allowlisted():
    from harness.trace.projection import _arguments

    assert _arguments('player_hint', dict(text='note', source_ids=['s'], intent='remember', cites=['c'],
                                          reasoning='private')) == dict(
        text='note', source_ids=['s'], intent='remember', cites=['c'])
    assert _arguments('unknown', dict(intent='private')) == {}


def make_journal(path):
    db = sqlite3.connect(path)
    db.executescript("""
        PRAGMA user_version=1;
        CREATE TABLE metadata(schema TEXT NOT NULL);
        CREATE TABLE sources(id TEXT PRIMARY KEY, metadata TEXT NOT NULL, png BLOB);
        CREATE TABLE calls(id TEXT PRIMARY KEY, actor TEXT NOT NULL, tool TEXT NOT NULL, args TEXT NOT NULL);
        CREATE TABLE hints(id TEXT PRIMARY KEY REFERENCES calls(id), document TEXT NOT NULL);
        INSERT INTO metadata VALUES ('player-journal/1');
    """)
    db.execute('INSERT INTO sources VALUES(?,?,?)', ('s1', json.dumps({'source_id': 's1'}), b'private png'))
    args = dict(text='out-of-window journal sentinel', source_ids=['s1'], intent='remember', cites=[], reasoning='private')
    db.execute('INSERT INTO calls VALUES(?,?,?,?)', ('h1', 'actor', 'player_hint', json.dumps(args)))
    hint = dict(schema='player-hint/1', id='h1', actor_id='actor', created_wall=1, text=args['text'],
                source_ids=['s1'], intent='remember', cites=[], reasoning='private')
    db.execute('INSERT INTO hints VALUES(?,?)', ('h1', json.dumps(hint)))
    db.commit()
    db.close()


def test_journal_projection_is_public_read_only_and_hashed(tmp_path):
    session = make_session(tmp_path)
    journal = tmp_path/'journal.sqlite3'
    make_journal(journal)
    before = journal.read_bytes()
    out = tmp_path/'trace'
    manifest = project([session], out, journal=journal)
    doc = json.loads((out/'journal.json').read_text())
    assert manifest['schema'] == 'trace-projection/3' and manifest['hints'] == 'journal.json and tool calls'
    assert doc['hints'][0]['text'] == 'out-of-window journal sentinel'
    assert doc['calls'][0]['arguments']['intent'] == 'remember'
    assert b'private' not in (out/'journal.json').read_bytes()
    assert manifest['files']['journal.json'] == hashlib.sha256((out/'journal.json').read_bytes()).hexdigest()
    assert journal.read_bytes() == before


def test_bad_journal_fails_without_partial_output(tmp_path):
    session = make_session(tmp_path)
    journal = tmp_path/'journal.sqlite3'
    make_journal(journal)
    db = sqlite3.connect(journal)
    db.execute('PRAGMA user_version=2')
    db.close()
    with pytest.raises(ProjectionError, match='user_version'):
        project([session], tmp_path/'trace', journal=journal)
    assert not (tmp_path/'trace').exists()
    assert not list(tmp_path.glob('.trace.partial-*'))


def test_secret_in_journal_fails_closed(tmp_path):
    session = make_session(tmp_path)
    journal = tmp_path/'journal.sqlite3'
    make_journal(journal)
    db = sqlite3.connect(journal)
    doc = json.loads(db.execute('SELECT document FROM hints').fetchone()[0])
    doc['text'] = TOKEN
    db.execute('UPDATE hints SET document=?', (json.dumps(doc),))
    db.commit()
    db.close()
    with pytest.raises(ProjectionError, match='Secret guard'):
        project([session], tmp_path/'trace', journal=journal)
    assert no_output(tmp_path)


@pytest.mark.parametrize('by', ('history_id', 'history_key', 'history_topic'))
def test_explicit_history_is_closed_in_trace_and_journal(tmp_path, by):
    session = make_session(tmp_path)
    actor = session/'actors'/'001'
    journal = tmp_path/'journal.sqlite3'
    make_journal(journal)
    private = 'historical private sentinel'
    args = dict(by=by, id_or_title=private, intent=private, cites=[private])
    result = dict(schema='player-knowledge/5', resolution='history', resolved_from=None, grants_authority=False,
                  by=by, version='v7', identity=private, records=[dict(text=private)], more=True)
    with sqlite3.connect(journal) as db:
        db.execute('INSERT INTO calls VALUES(?,?,?,?)', ('history-call', 'actor', 'player_knowledge_read', json.dumps(args)))
    events = [
        dict(type='tool-start', request_id='request-1', tool_call_id='history-call', tool='player_knowledge_read', arguments=args),
        dict(type='tool-result', request_id='request-1', tool_call_id='history-call', result=dict(structuredContent=result)),
        dict(type='request-start', request_id='request-2', purpose='reflection'),
        dict(type='tool-start', request_id='request-2', tool_call_id='private-reflection', tool='player_hint',
             arguments=dict(text=private)),
        dict(type='working-state-reflection', request_id='request-2', result=private),
    ]
    with (actor/'host.jsonl').open('a') as stream:
        stream.write('\n' + ''.join(json.dumps(event) + '\n' for event in events))
    out = tmp_path/'trace'
    project([session], out, journal=journal)
    calls = [json.loads(line) for line in (out/session.name/'001'/'tools.jsonl').read_text().splitlines()]
    call, = [call for call in calls if call['tool'] == 'player_knowledge_read']
    assert call['arguments'] == {'by': by}
    assert call['outcome'] == {'history': dict(version='v7', by=by, record_count=1, more=True, outcome='ok')}
    journal_call = json.loads((out/'journal.json').read_bytes())['calls'][-1]
    assert journal_call['arguments'] == {'by': by}
    assert private.encode() not in all_bytes(out)


def test_wave_two_archive_labels_require_explicit_offline_projection(tmp_path):
    session_id = 'f92b35a8c21d725d3a456da073f92b2b'
    session = make_long_session(tmp_path, steps=1, actors=('001',), session_id=session_id)
    archive_package(session, archive_sessions()[session_id])
    record_package(session, schema='campaign-run/14', session_id=session_id, context={},
                   labels=dict(world='sealed-world', lineage=None, admission=None))
    live = tmp_path/'live'
    with pytest.raises(ProjectionError, match='unsupported campaign-run/14'):
        project([session], live)
    assert not live.exists()
    offline, = project_historical([session], tmp_path/'offline')['sessions']
    assert offline['label_check'] is None and offline['world'] == 'sealed-world'
    assert list((tmp_path/'offline'/'frames').glob('*.png'))


def test_bare_computer_sessions_have_no_package_labels(tmp_path):
    session_id = 'f92b35a8c21d725d3a456da073f92b2b'
    session = make_long_session(tmp_path, steps=1, actors=('001',), session_id=session_id)
    live = tmp_path/'live'
    entry, = project([session], live)['sessions']
    assert entry['label_check'] == 'manifest-schema'
    assert entry['actors'][0]['frames'] == 1
    with pytest.raises(ProjectionError, match='historical manifest'):
        project_historical([session], tmp_path/'offline')


@pytest.mark.parametrize('schema,telemetry', [('player-host/14', 3), ('player-host/3', 14)])
def test_current_package_rejects_unsupported_host_telemetry(tmp_path, schema, telemetry):
    session = make_session(tmp_path)
    record_package(session, labels=dict(world=None, lineage=None, admission=None))
    host = session/'actors'/'001'/'host.jsonl'
    _, _, rest = host.read_text().partition('\n')
    host.write_text(json.dumps(dict(type='host-start', schema=schema, telemetry_version=telemetry)) + '\n' + rest)
    with pytest.raises(ProjectionError, match='unsupported host trace version'):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)


@pytest.mark.parametrize('combination', ARCHIVE_COMBINATIONS,
                         ids=lambda c: f"{c.versions['manifest']}-{c.versions['host']}-{c.versions['run_ending']}")
def test_historical_projection_requires_the_indexed_host_header(tmp_path, combination):
    entries = [e for e in archive_sessions().values() if e.combination == combination]
    entry = next((e for e in entries if e.run in ('sd1a1', 'aidB3')), entries[0])
    session = make_long_session(tmp_path, entry.run, steps=1, actors=('001',), session_id=entry.session)
    archive_package(session, entry)
    projected, = project_historical([session], tmp_path/'trace')['sessions']
    assert projected['session_id'] == entry.session
    assert projected['actors'][0]['tool_calls'] == 1

    host = session/'actors'/'001'/'host.jsonl'
    header, _, rest = host.read_text().partition('\n')
    header = dict(json.loads(header), telemetry_version=combination.versions['host_telemetry'] + 1)
    host.write_text(json.dumps(header) + '\n' + rest)
    with pytest.raises(ProjectionError, match='unsupported host trace version'):
        project_historical([session], tmp_path/'wrong-version')
    assert not (tmp_path/'wrong-version').exists()
