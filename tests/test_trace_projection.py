"""Trace projection (`trace-projection/4`) over sealed `computer-session/2` stores, and the sealed-memory evidence reader.

The synthetic fixtures are portable and shared by the other trace and curator tests: `make_session`,
`make_long_session` and `record_package` build the shape a sealed run has now (canonical `operations.seq`,
numeric `actor-<N>` directories, `campaign-run/19` with `campaign-watch-start/5`). Historical `/1` stores,
packages and labels are read only under `harness/historical/` and are tested there.
"""
from __future__ import annotations

from contextlib import closing
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

from PIL import Image
import pytest

from harness.historical import memory_reader
from harness.trace.projection import ProjectionError, _private_event, tool_result, project, verified_world
from harness.trace.snapshot import _STAGED_SCHEMA
from harness.trace.stores import STAGED_SCHEMA

ROOT = Path(__file__).resolve().parents[1]
# A worktree has no evidence store; ENACTIVE_EVIDENCE_ROOT points at a checkout's sealed store.
EVIDENCE = Path(os.environ.get('ENACTIVE_EVIDENCE_ROOT', ROOT/'.runtime'/'evidence'))/'397-seven-day'
SESSION_ID = 'a' * 32
TOKEN = 'secret-custody-token-0123456789abcdef'
BASE_URL = 'http://127.0.0.1:52341'
ROUTE_KEY = 'provider-route-key-should-never-appear'
NOTES_SENTINEL = 'private operational note sentinel: press the amber latch twice'
PACKAGE = 'campaign-run/19'


@pytest.mark.parametrize(('labels', 'world'), [
    ({'label_check': None, 'world': 'A verified world'}, 'A verified world'),
    ({'label_check': None, 'world': ' '}, ' '),
    ({'label_check': None}, None),
    ({'label_check': None, 'world': None}, None),
    ({'label_check': 'manifest-schema', 'world': 'plausible'}, None),
    ({'label_check': 'manifest-session', 'world': 'plausible'}, None),
    ({'label_check': 'supervisor-digest', 'world': 'plausible'}, None),
    ({'world': 'unverified'}, None),
    ({'label_check': None, 'world': 'invalid\nworld'}, None),
    ({'label_check': None, 'world': 'x' * 41}, None),
    (None, None),
])
def test_verified_world_requires_successful_label_evidence(labels, world):
    assert verified_world(labels) == world


def png(color) -> bytes:
    stream = io.BytesIO()
    Image.new('RGB', (4, 4), color).save(stream, format='PNG')
    return stream.getvalue()


def frame_id(operation: int, session_id: str = SESSION_ID) -> str:
    return f'{session_id}-{operation}'


def record_package(session: Path, *, labels=None, schema: str = PACKAGE, session_id: str = SESSION_ID,
                   context: dict | None = None, parent: str | None = None) -> None:
    """The run package manifest and its atomic `campaign-watch-start/5` launch record."""
    package = json.dumps(dict(schema=schema, session=session_id, source_commit='c' * 40, context=context or {},
                              labels=dict(world=None, lineage=None) if labels is None else labels,
                              lineage=dict(key='k' * 8, config_sha256='d' * 64, parent_checkpoint_sha256=parent,
                                           claim_id='e' * 32),
                              private_files={'private-note': 'raw package sentinel'})).encode()
    (session/'manifest.json').write_bytes(package)
    (session/'watch-start.json').write_text(json.dumps(dict(
        schema='campaign-watch-start/5', session=session_id, claim_id='e' * 32,
        manifest_sha256=hashlib.sha256(package).hexdigest(), viewer_port=54321, source_commit='c' * 40)))


def refresh_launch_digest(session: Path) -> None:
    launch = session/'watch-start.json'
    opening = json.loads(launch.read_bytes())
    opening['manifest_sha256'] = hashlib.sha256((session/'manifest.json').read_bytes()).hexdigest()
    launch.write_text(json.dumps(opening))


def _store(session: Path, session_id: str) -> sqlite3.Connection:
    db = sqlite3.connect(session/'session.sqlite3')
    db.executescript(_STAGED_SCHEMA)
    db.executemany('INSERT INTO metadata VALUES(?,?)', [('schema', json.dumps(STAGED_SCHEMA)),
                                                        ('session', json.dumps(session_id))])
    return db


def make_session(root: Path, name='s1', *, session_id=SESSION_ID) -> Path:
    """One session, one actor (`actor-1`), two operations; the second names its frame."""
    session = root/name
    (session/'sources').mkdir(parents=True)
    (session/'contexts').mkdir()
    actor_dir = session/'actors'/'actor-1'
    actor_dir.mkdir(parents=True)
    db = _store(session, session_id)
    db.execute("INSERT INTO actors VALUES('actor-1', 1, 't', 'quiescent')")
    for i, color in ((2, 'red'), (3, 'blue')):
        sid = f'{session_id}-{i}'
        data = png(color)
        (session/'sources'/f'{sid}.png').write_bytes(data)
        db.execute('INSERT INTO sources VALUES(?,?,?,?,?,?)',
                   (sid, i - 1, float(i), json.dumps(dict(source_id=sid, sha256=hashlib.sha256(data).hexdigest())),
                    len(data), 'retained'))
    db.execute("INSERT INTO operations VALUES(1,'op1','actor-1','observe',1.0,9.0,'[]',?,'completed',1)",
               (json.dumps(dict(status='completed', token=TOKEN)),))
    db.execute("INSERT INTO operations VALUES(2,'op2','actor-1','input',2.0,9.0,?,NULL,'pending',0)",
               (json.dumps([dict(type='key', key='RIGHT', modifiers=[], secret=TOKEN)]),))
    db.execute("INSERT INTO native_intents VALUES('n1','op1',1,NULL,?, 't')", (f'{session_id}-2',))
    db.execute("INSERT INTO native_intents VALUES('n2','op2',2,NULL,?, 't')", (f'{session_id}-3',))
    db.commit()
    db.close()
    (actor_dir/'actor.json').write_text(json.dumps(dict(token=TOKEN, base_url=BASE_URL, actor_id='actor-1')))
    (actor_dir/'route.json').write_text(json.dumps(dict(provider=dict(api_key=ROUTE_KEY, base_url=BASE_URL))))
    (actor_dir/'frozen.json').write_text(json.dumps(dict(
        schema='player-host-inputs/9', actor_id='actor-1', files={'opening.txt': '0' * 64})))
    (actor_dir/'host-process.json').write_text(json.dumps(dict(pid=1, argv=['host', TOKEN])))
    (actor_dir/'prompt.txt').write_text('Play the game.')
    events = [
        dict(type='host-start', schema='player-host/20', telemetry_version=20),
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


def make_long_session(root: Path, name: str = 's1', steps: int = 12, actors: tuple[str, ...] = ('actor-1', 'actor-2'),
                      *, session_id: str = SESSION_ID, wall_steps_back: bool = False) -> Path:
    """Each actor has `steps` operations, one frame per operation and one `computer_input` tool call per
    operation. The canonical `seq` runs on across actors, in the order given. Every third operation is preceded
    by a `player_hint` call that names no operation. Each actor has a final report; the session has a handoff packet.
    `wall_steps_back` makes the wall clock decrease while `seq` increases."""
    session = root/name
    (session/'sources').mkdir(parents=True)
    (session/'contexts').mkdir()
    db = _store(session, session_id)
    seq = 0
    for number, directory in enumerate(actors, 1):
        actor_dir = session/'actors'/directory
        actor_dir.mkdir(parents=True)
        db.execute('INSERT INTO actors VALUES(?,?,?,?)', (directory, int(directory.split('-')[1]), 't', 'quiescent'))
        (actor_dir/'frozen.json').write_text(json.dumps(dict(
            schema='player-host-inputs/9', actor_id=directory, files={'opening.txt': '0' * 64})))
        (actor_dir/'prompt.txt').write_text(f'Play the game as {directory}.')
        (actor_dir/'player-final.txt').write_text(f'Actor {directory} report: everything, including the end.')
        events = [dict(type='host-start', schema='player-host/20', telemetry_version=20)]
        for step in range(1, steps + 1):
            seq += 1
            sid, op = frame_id(seq, session_id), f'op-{seq}'
            data = png((seq * 7 % 256, number * 40, 90))
            (session/'sources'/f'{sid}.png').write_bytes(data)
            db.execute('INSERT INTO sources VALUES(?,?,?,?,?,?)', (
                sid, seq, float(seq), json.dumps(dict(source_id=sid, sha256=hashlib.sha256(data).hexdigest())),
                len(data), 'retained'))
            wall = float(10000 - seq if wall_steps_back else seq)
            db.execute('INSERT INTO operations VALUES(?,?,?,?,?,?,?,?,?,1)', (
                seq, op, directory, 'input', wall, 9e9, json.dumps([dict(type='key', key='RIGHT', modifiers=[])]),
                json.dumps(dict(status='completed')), 'completed'))
            db.execute("INSERT INTO native_intents VALUES(?,?,?,NULL,?, 't')", (f'n-{seq}', op, seq, sid))
            if step % 3 == 0:
                events += [dict(type='tool-start', tool_call_id=f'm{seq}', tool='player_hint', arguments=dict(
                               text=f'hint at step {step}', source_ids=[], intent='remember', cites=[])),
                           dict(type='tool-result', tool_call_id=f'm{seq}', tool='player_hint', wall_time='t',
                                result=dict(isError=False, content=[dict(type='text', text=json.dumps(dict(
                                    schema='player-hint/2', id=f'h-{seq}', records=[])))]))]
            events += [dict(type='tool-start', tool_call_id=f'c{seq}', tool='computer_input',
                            arguments=dict(actions=[dict(type='key', key='RIGHT', modifiers=[])])),
                       dict(type='tool-result', tool_call_id=f'c{seq}', tool='computer_input', wall_time='t',
                            result=dict(isError=False, content=[dict(type='text', text=json.dumps(dict(
                                schema='player-computer-result/1', operation_id=op, status='completed',
                                source=dict(source_id=sid))))]))]
        (actor_dir/'host.jsonl').write_text('\n'.join(json.dumps(e) for e in events))
    db.commit()
    db.close()
    (session/'contexts'/'ctx.json').write_text(json.dumps(dict(
        schema='player-handoff-context/1', context_id='ctx', summary='carry on', knowledge={})))
    return session


def all_bytes(root: Path) -> bytes:
    return b''.join(p.read_bytes() for p in root.rglob('*') if p.is_file())


def test_projection_omits_plan_files_calls_and_telemetry(tmp_path):
    session = make_session(tmp_path)
    actor = session/'actors'/'actor-1'
    commits = session/'working-state-commits'
    commits.mkdir()
    files = (actor/'working-state.json', actor/'working-state-final.json',
             session/'working-state-provenance.json', commits/'v1.json')
    private = 'private plan sentinel'
    for path in files:
        path.write_text(json.dumps({'private': private}))
    events = [
        dict(type='tool-start', tool='update_plan', tool_call_id='plan-edit', arguments={'situation': private}),
        dict(type='tool-result', tool_call_id='plan-edit', result={'structuredContent': {'situation': private}}),
        dict(type='tool-start', tool='update_plan', tool_call_id='unfinished-plan', arguments={'situation': private}),
        dict(type='tool-refused', tool='update_plan', tool_call_id='refused-plan', reason=private),
        dict(type='working-state-commit', situation=private),
        # telemetry 20 logs the exact host-authored notice lines, fenced plan tuples included; never projected.
        dict(type='tail-notice', kinds=['pre-cut-watermark'], tokens=1,
             lines=[dict(kind='pre-cut-watermark', text=f'Review parked items.\n[["p2","{private}",null]]')]),
    ]
    assert all(_private_event(event, set()) for event in events if 'tool_call_id' not in event)
    with (actor/'host.jsonl').open('a') as stream:
        stream.write('\n' + ''.join(json.dumps(e) + '\n' for e in events))
    out = tmp_path/'trace'
    package = project([session], out)
    assert {'working-state.json', 'working-state-final.json', 'working-state-provenance.json',
            'working-state-commits'} <= set(package['never_projected'])
    data = all_bytes(out)
    assert all(value.encode() not in data for value in
               (private, 'update_plan', 'plan-edit', 'tail-notice'))


def test_projection_keeps_what_the_actor_saw_and_drops_every_secret(tmp_path):
    session = make_session(tmp_path)
    out = tmp_path/'trace'
    manifest = project([session], out)
    data = all_bytes(out)
    for secret in (TOKEN, BASE_URL, ROUTE_KEY):
        assert secret.encode() not in data
    steps = [json.loads(line) for line in (out/'s1'/'actor-1'/'steps.jsonl').read_text().splitlines()]
    assert [s['kind'] for s in steps] == ['observe', 'input'] and steps[1]['actions'] == [
        dict(type='key', key='RIGHT', modifiers=[])]
    assert steps[0]['status'] == 'completed' and steps[1]['frame'] == f'{"a"*32}-3'
    tool = json.loads((out/'s1'/'actor-1'/'tools.jsonl').read_text())
    assert tool['arguments'] == dict(actions=[dict(type='key', key='RIGHT', modifiers=[])])
    assert tool['outcome'] == dict(error=False, schema='player-computer-result/1', operation_id='op2',
                                   status='completed', source_id=f'{"a"*32}-3')
    assert (out/'s1'/'actor-1'/'received.txt').read_text() == 'Play the game.'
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
    outcome = tool_result(dict(isError=False, content=[dict(type='text', text=json.dumps(shown))], structuredContent=record))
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
    actor = session/'actors'/'actor-1'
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


def test_wait_durations_input_sources_and_refused_or_unfinished_calls_are_kept(tmp_path):
    session = make_session(tmp_path)
    db = sqlite3.connect(session/'session.sqlite3')
    db.execute("INSERT INTO operations VALUES(3,'op3','actor-1','input',3.0,9.0,?,NULL,'pending',0)",
               (json.dumps([dict(type='wait', seconds=2.5)]),))
    db.commit()
    db.close()
    actor = session/'actors'/'actor-1'
    events = [json.loads(line) for line in (actor/'host.jsonl').read_text().splitlines()]
    events[1]['arguments']['source_id'] = f'{"a"*32}-2'
    events += [dict(type='tool-start', tool_call_id='c2', tool='computer_input', arguments=dict(actions=[])),
               dict(type='tool-refused', tool_call_id='c2', tool='computer_input', reason='orderly-stop'),
               dict(type='tool-start', tool_call_id='c3', tool='computer_observe', arguments={})]
    (actor/'host.jsonl').write_text('\n'.join(json.dumps(e) for e in events))
    project([session], tmp_path/'trace')
    steps = [json.loads(line) for line in (tmp_path/'trace'/'s1'/'actor-1'/'steps.jsonl').read_text().splitlines()]
    assert steps[2]['actions'] == [dict(type='wait', seconds=2.5)]
    tools = [json.loads(line) for line in (tmp_path/'trace'/'s1'/'actor-1'/'tools.jsonl').read_text().splitlines()]
    assert tools[0]['arguments']['source_id'] == f'{"a"*32}-2'
    assert tools[1]['outcome'] == dict(refused=True, reason='orderly-stop')
    assert tools[2]['tool'] == 'computer_observe' and tools[2]['outcome'] == dict(unfinished=True)


@pytest.mark.parametrize('damage', ['foreign frame id', 'symlinked prompt', 'no frozen inputs', 'bad event'])
def test_damaged_sealed_inputs_are_refused(tmp_path, damage):
    session = make_session(tmp_path)
    actor = session/'actors'/'actor-1'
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


def test_a_stray_file_or_a_non_numeric_directory_in_the_actors_directory_is_refused(tmp_path):
    session = make_session(tmp_path)
    (session/'actors'/'.DS_Store').write_bytes(b'x')
    with pytest.raises(ProjectionError, match='unexpected non-directory'):
        project([session], tmp_path/'trace')
    (session/'actors'/'.DS_Store').unlink()
    (session/'actors'/'001').mkdir()
    with pytest.raises(ProjectionError, match='actor-<N>'):
        project([session], tmp_path/'trace2')


def test_workbench_commands_over_a_projection(tmp_path):
    from harness.trace import workbench
    project([make_session(tmp_path)], tmp_path/'trace')

    def run(*args):
        out = io.StringIO()
        workbench.main([*args], out=out)
        return [json.loads(line) for line in out.getvalue().splitlines()]

    trace = str(tmp_path/'trace')
    assert [s['seq'] for s in run('steps', trace, '--kind', 'input')] == [2]
    frames = run('frames', trace, '--actor', 's1/actor-1')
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
    (trace/'manifest.json').write_text(json.dumps(dict(manifest, schema='trace-projection/3')))
    with pytest.raises(SystemExit) as caught:
        workbench.main(['steps', str(trace)])
    assert caught.value.code == 2
    assert 'Expected a trace-projection/4 manifest' in capsys.readouterr().err


@pytest.fixture
def labelled_sessions(tmp_path):
    sessions = []
    expected = []
    for name, session_id in [('pond', SESSION_ID), ('forest', 'b' * 32)]:
        session = make_long_session(tmp_path, name, steps=1, actors=('actor-1',), session_id=session_id)
        labels = dict(world=name, lineage=f'{name} survivor')
        record_package(session, session_id=session_id, labels=labels, parent=('1' if name == 'pond' else '2') * 64)
        sessions.append(session)
        expected.append(dict(name=name, session_id=session_id, **labels, label_check=None, label_error=None,
                             parent_checkpoint_sha256=('1' if name == 'pond' else '2') * 64))
    return sessions[0], sessions[1], expected


def test_projection_records_verified_session_labels_from_two_worlds(tmp_path, labelled_sessions):
    first, second, expected = labelled_sessions
    out = tmp_path/'trace'
    manifest = project([first, second], out)
    assert manifest['schema'] == 'trace-projection/4'
    assert [{key: row[key] for key in expected[0]} for row in manifest['sessions']] == expected
    assert json.loads((out/'manifest.json').read_text()) == manifest
    assert not list(out.rglob('watch-start.json'))
    assert b'raw package sentinel' not in all_bytes(out)


def test_world_label_can_have_a_null_lineage_and_no_parent_checkpoint(tmp_path):
    session = make_long_session(tmp_path, steps=1, actors=('actor-1',))
    labels = dict(world='pond', lineage=None)
    record_package(session, labels=labels)
    entry, = project([session], tmp_path/'trace')['sessions']
    assert {key: entry[key] for key in labels} == labels
    assert entry['label_check'] is entry['label_error'] is None


def assert_failed_labels(out: Path, labelled_sessions, check: str, diagnostic: str) -> None:
    first, second, expected = labelled_sessions
    entry, untouched = project([first, second], out)['sessions']
    assert entry['world'] is entry['lineage'] is entry['parent_checkpoint_sha256'] is None
    assert (entry['label_check'], entry['label_error']) == (check, diagnostic)
    assert entry['actors'][0]['frames'] == 1
    assert {key: untouched[key] for key in expected[1]} == expected[1]
    assert b'private-diagnostic-sentinel' not in all_bytes(out)


@pytest.mark.parametrize('labels,diagnostic', [
    pytest.param(None, 'run package manifest lacks its required labels', id='missing-labels'),
    pytest.param(dict(world='pond'), 'run package manifest lacks its required labels', id='world-with-missing-lineage-field'),
    pytest.param(dict(world='pond', lineage='survivor', admission=3), 'run package manifest lacks its required labels',
                 id='the-retired-admission-label'),
    pytest.param(dict(world='private-diagnostic-sentinel\n', lineage='survivor'),
                 'run package manifest has an invalid world label', id='non-printable-world'),
    pytest.param(dict(world='pond', lineage='private-diagnostic-sentinel\n'),
                 'run package manifest has an invalid lineage label', id='non-printable-lineage'),
    pytest.param(dict(world='pond', lineage='s' * 41),
                 'run package manifest has an invalid lineage label', id='lineage-too-long'),
    pytest.param(dict(world='pond', lineage=5),
                 'run package manifest has an invalid lineage label', id='lineage-not-text'),
    pytest.param(dict(world=None, lineage='survivor'),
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
    ('watch-start.json', 'supervisor-digest',
     'unsupported supervisor launch record: Invalid campaign-watch-start/5 fields'),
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
     "unsupported supervisor launch record: Expected 'campaign-watch-start/5'"),
    ('watch-start.json', 'session', 'b' * 32, 'supervisor-digest',
     'supervisor launch record session differs from sealed session'),
    ('watch-start.json', 'manifest_sha256', 'f' * 64, 'supervisor-digest',
     'manifest SHA-256 differs from supervisor launch record'),
    ('manifest.json', 'labels', dict(world='farm', lineage='pond survivor'), 'supervisor-digest',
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
    first = make_long_session(tmp_path/'first', steps=1, actors=('actor-1',))
    second = make_long_session(tmp_path/'second', name, steps=1, actors=('actor-1',), session_id=session_id)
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
    (session/'actors'/'actor-1'/'frozen.json').write_text(json.dumps(dict(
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
        PRAGMA user_version=3;
        CREATE TABLE metadata(schema TEXT NOT NULL);
        CREATE TABLE sources(source_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL);
        CREATE TABLE calls(id TEXT PRIMARY KEY, actor TEXT NOT NULL, tool TEXT NOT NULL, args TEXT NOT NULL);
        CREATE TABLE hints(id TEXT PRIMARY KEY REFERENCES calls(id), document TEXT NOT NULL);
        INSERT INTO metadata VALUES ('player-journal/3');
    """)
    db.execute('INSERT INTO sources VALUES(?,?)', ('s1', hashlib.sha256(b'private png').hexdigest()))
    args = dict(text='out-of-window journal sentinel', source_ids=['s1'], intent='remember', cites=[], reasoning='private')
    db.execute('INSERT INTO calls VALUES(?,?,?,?)', ('h1', 'actor', 'player_hint', json.dumps(args)))
    hint = dict(schema='player-hint/2', id='h1', actor_id='actor', created_wall=1, text=args['text'],
                source_ids=['s1'], about=['cabinet'], kind='lesson', intent='remember', cites=[])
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
    assert manifest['schema'] == 'trace-projection/4' and manifest['hints'] == 'journal.json and tool calls'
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
    db.execute('PRAGMA user_version=1')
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
    actor = session/'actors'/'actor-1'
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
        dict(type='tool-start', request_id='request-2', tool_call_id='private-plan', tool='update_plan',
             arguments=dict(situation=private)),
        dict(type='working-state-commit', request_id='request-2', state=private),
    ]
    with (actor/'host.jsonl').open('a') as stream:
        stream.write('\n' + ''.join(json.dumps(event) + '\n' for event in events))
    out = tmp_path/'trace'
    project([session], out, journal=journal)
    calls = [json.loads(line) for line in (out/session.name/'actor-1'/'tools.jsonl').read_text().splitlines()]
    call, = [call for call in calls if call['tool'] == 'player_knowledge_read']
    assert call['arguments'] == {'by': by}
    assert call['outcome'] == {'history': dict(version='v7', by=by, record_count=1, more=True, outcome='ok')}
    journal_call = json.loads((out/'journal.json').read_bytes())['calls'][-1]
    assert journal_call['arguments'] == {'by': by}
    assert private.encode() not in all_bytes(out)


def test_bare_computer_sessions_have_no_package_labels(tmp_path):
    session_id = 'f92b35a8c21d725d3a456da073f92b2b'
    session = make_long_session(tmp_path, steps=1, actors=('actor-1',), session_id=session_id)
    live = tmp_path/'live'
    entry, = project([session], live)['sessions']
    assert entry['label_check'] == 'manifest-schema'
    assert entry['actors'][0]['frames'] == 1


def _source_read(schema: str) -> dict:
    """A `player_source` tool-result event whose text is a recalled frame of the given source-read version."""
    value = dict(schema=schema, status='available', source_id=f'{SESSION_ID}-2', recall='recalled earlier frame')
    if schema == 'player-source-read/3':
        value['origin'] = dict(scope='current-session', actor='actor-1', op_seq=1)
    return dict(type='tool-result', tool_call_id='s1', tool='player_source', wall_time='t',
                result=dict(isError=False, content=[dict(type='text', text=json.dumps(value))]))


@pytest.mark.parametrize('schema,accepted', [('player-source-read/3', True), ('player-source-read/2', False)])
def test_live_trace_readers_reject_a_retired_source_read_version(tmp_path, schema, accepted):
    """R1 #1445: a current `/20` trace carrying a `/2` source read fails both live readers; `/2` stays historical."""
    from harness.evaluation.core.records import EvaluationError
    from harness.evaluation.core.sources import iter_host
    session = make_session(tmp_path)
    record_package(session, labels=dict(world=None, lineage=None))
    host = session/'actors'/'actor-1'/'host.jsonl'
    start = dict(type='tool-start', tool_call_id='s1', tool='player_source', arguments=dict(source_id=f'{SESSION_ID}-2'))
    host.write_text(host.read_text() + '\n' + json.dumps(start) + '\n' + json.dumps(_source_read(schema)) + '\n')
    decoded = tmp_path/'decoded.jsonl'
    decoded.write_text('\n'.join(json.dumps(event) for event in (
        dict(type='host-start', schema='player-host/20', telemetry_version=20, actor_id='actor-1'),
        start, _source_read(schema))) + '\n')
    if accepted:
        assert [event.type for event in iter_host(decoded, 'actor-1')][-1] == 'tool-result'
        entry, = project([session], tmp_path/'trace')['sessions']
        assert entry['actors'][0]['directory'] == 'actor-1'
        return
    with pytest.raises(EvaluationError, match='expected source read schema player-source-read/3'):
        list(iter_host(decoded, 'actor-1'))
    # R2 I3: missing redundant tool label on tool-result still fails live decoding.
    unlabelled = dict(_source_read(schema))
    unlabelled.pop('tool', None)
    decoded_unlabelled = tmp_path/'decoded-unlabelled.jsonl'
    decoded_unlabelled.write_text('\n'.join(json.dumps(event) for event in (
        dict(type='host-start', schema='player-host/20', telemetry_version=20, actor_id='actor-1'),
        start, unlabelled)) + '\n')
    with pytest.raises(EvaluationError, match='expected source read schema player-source-read/3'):
        list(iter_host(decoded_unlabelled, 'actor-1'))
    decoded.unlink()
    with pytest.raises(ProjectionError, match="unsupported source read 'player-source-read/2'"):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)
    # Historical inspection decodes its own archived traces; the projection rule applies only to current ones.
    assert tool_result(_source_read(schema)['result'], 'player_source', current=False)['schema'] == schema


def test_current_projection_rejects_retired_v8_frozen_inputs_manifest(tmp_path):
    """R2 I6: live trace projection rejects player-host-inputs/8 frozen.json lacking opening.txt binding."""
    session = make_session(tmp_path)
    record_package(session, labels=dict(world=None, lineage=None))
    (session/'actors'/'actor-1'/'frozen.json').write_text(json.dumps(dict(
        schema='player-host-inputs/8', actor_id='actor-1', files={'prompt.txt': '0' * 64})))
    with pytest.raises(ProjectionError, match='expected current player-host-inputs/9 with opening.txt binding'):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)


@pytest.mark.parametrize('schema,telemetry', [('player-host/20', 3), ('player-host/19', 19), ('player-host/18', 18), ('player-host/17', 17), ('player-host/15', 15), ('player-host/14', 14)])
def test_current_package_rejects_unsupported_host_telemetry(tmp_path, schema, telemetry):
    session = make_session(tmp_path)
    record_package(session, labels=dict(world=None, lineage=None))
    host = session/'actors'/'actor-1'/'host.jsonl'
    _, _, rest = host.read_text().partition('\n')
    host.write_text(json.dumps(dict(type='host-start', schema=schema, telemetry_version=telemetry)) + '\n' + rest)
    with pytest.raises(ProjectionError, match='unsupported host trace version'):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)


# ------------------------------------------------------------------------------- #1191: order, identity, leakage


def steps_of(out: Path, session: str, actor: str) -> list[dict]:
    return [json.loads(line) for line in (out/session/actor/'steps.jsonl').read_text().splitlines()]


def test_steps_follow_the_canonical_seq_not_the_wall_clock_and_carry_it_as_their_number(tmp_path):
    session = make_long_session(tmp_path, steps=4, actors=('actor-1', 'actor-2'), wall_steps_back=True)
    project([session], tmp_path/'trace')
    first, second = steps_of(tmp_path/'trace', 's1', 'actor-1'), steps_of(tmp_path/'trace', 's1', 'actor-2')
    assert [s['seq'] for s in first] == [1, 2, 3, 4] and [s['seq'] for s in second] == [5, 6, 7, 8]
    assert [s['created_wall'] for s in first] == [9999.0, 9998.0, 9997.0, 9996.0]  # the wall clock ran backwards
    assert [s['operation_id'] for s in second] == ['op-5', 'op-6', 'op-7', 'op-8']


def test_actors_are_numeric_directories_ordered_by_their_number_never_lexically(tmp_path):
    session = make_long_session(tmp_path, steps=1, actors=('actor-2', 'actor-10', 'actor-1'))
    manifest = project([session], tmp_path/'trace')
    assert [a['directory'] for a in manifest['sessions'][0]['actors']] == ['actor-1', 'actor-2', 'actor-10']


def test_a_store_with_an_unsupported_version_is_refused(tmp_path):
    session = make_session(tmp_path)
    db = sqlite3.connect(session/'session.sqlite3')
    db.execute('PRAGMA user_version=99')
    db.close()
    with pytest.raises(ProjectionError, match='unsupported store'):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)


def test_an_evicted_or_missing_frame_is_never_projected_and_is_marked(tmp_path):
    session = make_long_session(tmp_path, steps=3, actors=('actor-1',))
    evicted, lost = frame_id(1), frame_id(2)
    db = sqlite3.connect(session/'session.sqlite3')
    db.execute("UPDATE sources SET state='evicted' WHERE id=?", (evicted,))
    db.commit()
    db.close()
    (session/'sources'/f'{evicted}.png').unlink()
    (session/'sources'/f'{lost}.png').unlink()  # no tombstone: lost bytes
    out = tmp_path/'trace'
    manifest = project([session], out)
    steps = steps_of(out, 's1', 'actor-1')
    assert [(s['frame'], s['frame_state'], s['frame_source']) for s in steps] == [
        (None, 'evicted', evicted), (None, 'missing', lost), (frame_id(3), 'present', frame_id(3))]
    assert [p.stem for p in (out/'frames').iterdir()] == [frame_id(3)]
    assert manifest['sessions'][0]['actors'][0]['frames'] == 1


def test_the_parent_checkpoint_is_a_label_from_the_manifests_lineage_binding(tmp_path):
    session = make_long_session(tmp_path, steps=1, actors=('actor-1',))
    record_package(session, labels=dict(world='pond', lineage='survivor'), parent='9' * 64)
    entry, = project([session], tmp_path/'trace')['sessions']
    assert entry['parent_checkpoint_sha256'] == '9' * 64 and entry['label_check'] is None
    document = json.loads((session/'manifest.json').read_bytes())
    document['lineage']['parent_checkpoint_sha256'] = 'not-a-digest'
    (session/'manifest.json').write_text(json.dumps(document))
    refresh_launch_digest(session)
    entry, = project([session], tmp_path/'bad')['sessions']
    assert entry['label_check'] == 'manifest-schema' and 'parent checkpoint digest' in entry['label_error']


def test_a_historical_package_schema_is_not_a_live_package(tmp_path):
    session = make_long_session(tmp_path, steps=1, actors=('actor-1',))
    record_package(session, schema='campaign-run/16')
    with pytest.raises(ProjectionError, match='unsupported campaign-run/16'):
        project([session], tmp_path/'trace')


@pytest.mark.parametrize('handoff', [False, True], ids=['initial-start', 'mid-lease-handoff'])
def test_operational_notes_never_reach_the_projected_trace_or_the_received_prompt(tmp_path, handoff):
    """The notes ride to the host beside the prompt, never in it: no projected file may hold them."""
    actors = ('actor-1', 'actor-2') if handoff else ('actor-1',)
    session = make_long_session(tmp_path, steps=2, actors=actors)
    notes = json.dumps(dict(schema='operational-notes/2', records=[dict(guidance=NOTES_SENTINEL)]))
    for directory in actors:
        for name in ('operational-notes.json', 'operational-notes-part-1.txt', 'operational-notes-rendered.txt'):
            (session/'actors'/directory/name).write_text(notes)
    (session/'operational-notes.json').write_text(notes)
    (session/'notes-head.json').write_text(notes)
    (session/'contexts'/'operational-notes.json').write_text(notes)
    if handoff:  # the mid-lease handoff packet's own files, beside its sealed packet
        (session/'contexts'/'ctx-notes.json').write_text(notes)
    out = tmp_path/'trace'
    manifest = project([session], out)
    assert NOTES_SENTINEL.encode() not in all_bytes(out)
    assert not [p for p in out.rglob('*') if 'operational-notes' in p.name or p.name == 'notes-head.json']
    for directory in actors:
        assert (out/'s1'/directory/'received.txt').read_text() == f'Play the game as {directory}.'
    assert 'operational-notes.json' in manifest['never_projected']
    assert {p.name for p in (out/'s1'/'actor-1').iterdir()} == {'steps.jsonl', 'tools.jsonl', 'received.txt', 'final.txt'}


SHORT_NOTE = 'Turn left'


def short_note_session(tmp_path: Path) -> Path:
    """A session whose private Notes hold one short instruction the player then typed, wrote and queried."""
    session = make_long_session(tmp_path, steps=3, actors=('actor-1',))
    notes = json.dumps(dict(schema='operational-notes/2', records=[dict(guidance=SHORT_NOTE, anchor='lineage-a')]))
    (session/'actors'/'actor-1'/'operational-notes.json').write_text(notes)
    typed = [dict(type='type', text=f'{SHORT_NOTE}!'), dict(type='key', key='RIGHT', modifiers=[])]
    with closing(sqlite3.connect(session/'session.sqlite3')) as db:
        db.execute("UPDATE operations SET input_json=? WHERE id='op-1'", (json.dumps(typed),))
        db.commit()
    events = [
        dict(type='tool-start', tool_call_id='short-1', tool='computer_input', arguments=dict(
            actions=[dict(type='type', text=SHORT_NOTE)], source_id=frame_id(1), intent=dict(text=f'so: {SHORT_NOTE}'))),
        dict(type='tool-result', tool_call_id='short-1', tool='computer_input', wall_time='t',
             result=dict(isError=False, content=[dict(type='text', text=json.dumps(dict(
                 schema='player-computer-result/1', operation_id='op-1', status='completed')))])),
        dict(type='tool-start', tool_call_id='short-2', tool='player_knowledge_query', arguments=dict(query=SHORT_NOTE.lower())),
        dict(type='tool-result', tool_call_id='short-2', tool='player_knowledge_query', wall_time='t',
             result=dict(isError=False, content=[])),
    ]
    with (session/'actors'/'actor-1'/'host.jsonl').open('a') as stream:
        stream.write('\n' + '\n'.join(json.dumps(e) for e in events))
    return session


def test_short_private_notes_are_redacted_from_every_nested_prose_field(tmp_path):
    """Pass 4 R2 #1: a private Note shorter than twelve characters is removed wherever prose carries it: a nested
    `computer_input.arguments.actions[].text`, a projected step action, a nested intent and the journal, while public
    identifiers stay as recorded and words that merely contain the Note are kept."""
    session = short_note_session(tmp_path)
    journal = tmp_path/'journal.sqlite3'
    make_journal(journal)
    with closing(sqlite3.connect(journal)) as db:
        args = dict(text=f'{SHORT_NOTE}, then wait', source_ids=['s1'], intent='remember', cites=[])
        db.execute('INSERT INTO calls VALUES(?,?,?,?)', ('h2', 'actor', 'player_hint', json.dumps(args)))
        db.execute('INSERT INTO hints VALUES(?,?)', ('h2', json.dumps(dict(schema='player-hint/2', id='h2', actor_id='actor',
                   created_wall=2, text=args['text'], source_ids=['s1'], about=[], kind=None, intent=SHORT_NOTE, cites=[]))))
        db.commit()
    out = tmp_path/'trace'
    project([session], out, journal=journal)
    assert SHORT_NOTE.encode() not in all_bytes(out)
    calls = [json.loads(line) for line in (out/'s1'/'actor-1'/'tools.jsonl').read_text().splitlines()]
    typed = next(call for call in calls if call['arguments'].get('source_id') == frame_id(1))
    assert typed['arguments'] == dict(actions=[dict(type='type', text='[redacted]')], source_id=frame_id(1),
                                      intent=dict(text='[redacted]'))
    query = next(call for call in calls if call['tool'] == 'player_knowledge_query')
    assert query['arguments']['query'] == 'turn left'       # matching is exact text, so another casing is the player's own
    step = steps_of(out, 's1', 'actor-1')[0]
    assert step['actions'] == [dict(type='type', text='[redacted]'), dict(type='key', key='RIGHT', modifiers=[])]
    document = json.loads((out/'journal.json').read_text())
    hint = next(row for row in document['hints'] if row['id'] == 'h2')
    assert (hint['text'], hint['intent'], hint['source_ids']) == ('[redacted]', '[redacted]', ['s1'])
    assert document['hints'][0]['text'] == 'out-of-window journal sentinel'


def test_the_guard_fails_closed_if_a_short_note_reaches_unredacted_prose(tmp_path):
    session = short_note_session(tmp_path)
    (session/'contexts'/'ctx.json').write_text(json.dumps(dict(schema='player-handoff-context/1', context_id='ctx',
        summary='carry on', knowledge=dict(text=f'{SHORT_NOTE} at the fork'))))   # handoff knowledge is copied, not redacted
    with pytest.raises(ProjectionError, match='private Notes text'):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)


def test_a_short_private_note_in_the_final_report_is_redacted_from_the_projected_text(tmp_path):
    """Pass 4 R3 #1: plain-text public files are prose too. A short Note repeated in the player's final report is
    redacted phrase by phrase, while public identifiers stay."""
    session = short_note_session(tmp_path)
    (session/'actors'/'actor-1'/'player-final.txt').write_text(
        f'{SHORT_NOTE}. Then {SHORT_NOTE} again at {frame_id(1)}.\n')
    out = tmp_path/'trace'
    project([session], out)
    assert SHORT_NOTE.encode() not in all_bytes(out)
    assert (out/'s1'/'actor-1'/'final.txt').read_text() == (
        f'[redacted]. Then [redacted] again at {frame_id(1)}.\n')


def test_a_short_private_note_in_a_received_input_file_fails_closed(tmp_path):
    session = short_note_session(tmp_path)
    (session/'actors'/'actor-1'/'prompt.txt').write_text(f'Play. {SHORT_NOTE}.')   # harness inputs never carry Notes
    with pytest.raises(ProjectionError, match='received.txt carries private Notes text'):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)


@pytest.mark.parametrize('note', ['Hold\rWait', 'Notes text', 'redacted'])
def test_a_short_private_rationale_is_removed_from_final_prose(tmp_path, note):
    session = short_note_session(tmp_path)
    actor = session/'actors'/'actor-1'
    (actor/'operational-notes.json').write_text(json.dumps(dict(
        schema='operational-notes/2', records=[dict(rationale=note)])))
    (actor/'player-final.txt').write_bytes(f'Finished.\r\nBefore: {note}.\r\nAfter.\r'.encode())
    out = tmp_path/'trace'
    project([session], out)
    final = (out/'s1'/'actor-1'/'final.txt').read_bytes()
    assert final.startswith(b'Finished.\r\nBefore: ') and final.endswith(b'.\r\nAfter.\r')
    assert note.encode() not in final


def test_a_short_private_rationale_with_a_carriage_return_is_detected_in_received_input(tmp_path):
    session = short_note_session(tmp_path)
    actor = session/'actors'/'actor-1'
    (actor/'operational-notes.json').write_text(json.dumps(dict(
        schema='operational-notes/2', records=[dict(rationale='Hold\rWait')])))
    (actor/'prompt.txt').write_bytes(b'Play. Hold\rWait.')
    with pytest.raises(ProjectionError, match='received.txt carries private Notes text'):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)


def test_the_guard_fails_closed_if_the_notes_text_reaches_a_copied_public_file(tmp_path):
    session = make_long_session(tmp_path, steps=1, actors=('actor-1',))
    notes = json.dumps(dict(schema='operational-notes/2', records=[dict(guidance=NOTES_SENTINEL)]))
    (session/'actors'/'actor-1'/'operational-notes.json').write_text(notes)
    (session/'actors'/'actor-1'/'prompt.txt').write_text(f'Play. {NOTES_SENTINEL}')  # a leak through a public file
    with pytest.raises(ProjectionError, match='Secret guard'):
        project([session], tmp_path/'trace')
    assert no_output(tmp_path)


def test_a_real_sealed_computer_session_2_store_projects_in_canonical_order(tmp_path):
    from tests.test_trace_stores import Run

    run = Run(tmp_path)
    for wall in (30., 20., 10.):
        run.settle(frame=True, wall=wall)
    run.store.seal_and_close()
    directory = run.directory
    actor = directory/'actors'/'actor-1'
    actor.mkdir(parents=True)
    (actor/'frozen.json').write_text(json.dumps(dict(
        schema='player-host-inputs/9', actor_id='actor-1', files={'opening.txt': '0' * 64})))
    (actor/'prompt.txt').write_text('Play.')
    manifest = project([directory], tmp_path/'trace')
    steps = steps_of(tmp_path/'trace', 'run', 'actor-1')
    assert [(s['seq'], s['operation_id'], s['frame_state']) for s in steps] == [
        (1, 'op-1', 'present'), (2, 'op-2', 'present'), (3, 'op-3', 'present')]
    assert manifest['schema'] == 'trace-projection/4'
