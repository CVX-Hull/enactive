"""Windows staged from the bounded reader's read model, beside a real custodian store (#837, #1191).

`stage_window` builds one actor's operations `[first, last]` from the read model and the run directory, and the
projection reads it through `sealed()` unchanged. The paging, cursors and pixel re-check are in
`tests/test_trace_stores.py`. No game, no provider.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import threading
import time

import pytest

from harness.trace import snapshot
from harness.trace.projection import project
from harness.trace.snapshot import SnapshotError, poll, stage_window
from harness.trace.stores import READ_HOLD_BOUND_SECONDS
from tests.test_trace_projection import record_package
from tests.test_trace_stores import Run


def test_scrub_log_withholds_current_cut_plan_revision():
    public = dict(type='context-cut', outcome='cut', knowledge_version='v2')
    event = dict(public, working_state_revision=7, working_state_cut_count=2)
    [(line, cleaned)] = snapshot._scrub_log([(json.dumps(event) + '\n', event)])
    assert cleaned == json.loads(line) == public


def prepare_actor(run: Run, actor_id: str = 'actor-1', *, operations: int = 6, frames: bool = True) -> Path:
    """The driver's files for one actor, and the host's log naming each operation's result."""
    directory = run.directory/'actors'/actor_id
    directory.mkdir(parents=True, exist_ok=True)
    (directory/'prompt.txt').write_text('Play the game.')
    (directory/'opening.txt').write_text('Actor opening: fixture.')
    (directory/'context.txt').write_text('A working guide.')
    (directory/'actor.json').write_text(json.dumps(dict(token='custody-token-0123456789', actor_id=actor_id)))
    (directory/'route.json').write_text(json.dumps(dict(provider=dict(api_key='route-key-never-appears'))))
    (directory/'working-state.json').write_text(json.dumps(dict(private='working state thread')))
    names = ('actor.json', 'route.json', 'context.txt', 'prompt.txt', 'opening.txt', 'working-state.json')
    (directory/'frozen.json').write_text(json.dumps(dict(
        schema='player-host-inputs/9', actor_id=actor_id, session=run.session,
        files={n: hashlib.sha256((directory/n).read_bytes()).hexdigest() for n in names})))
    events = [dict(type='host-start', schema='player-host/20', telemetry_version=20, actor_id=actor_id)]
    for number in range(1, operations + 1):
        events += [dict(type='tool-start', tool_call_id=f'c{number}', tool='computer_input', arguments=dict(actions=[])),
                   dict(type='tool-result', tool_call_id=f'c{number}', tool='computer_input', wall_time='t',
                        result=dict(isError=False, content=[dict(type='text', text=json.dumps(dict(
                            schema='player-computer-result/1', operation_id=f'op-{number}', status='completed')))]))]
    (directory/'host.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in events))
    record_package(run.directory, session_id=run.session, labels=dict(world=None, lineage=None))
    return directory


@pytest.fixture
def live(tmp_path):
    run = Run(tmp_path)
    for _ in range(6):
        run.settle(frame=True)
    prepare_actor(run)
    model = run.model()
    poll(run.directory, model)
    yield run, model, tmp_path
    run.store.connection.close()


def stage(run, model, tmp_path, first, last, actor='actor-1'):
    parent = tmp_path/'staging'
    parent.mkdir(exist_ok=True)
    return stage_window(model, run.directory, parent, actor, first, last)


def test_a_staged_window_holds_only_its_operations_frames_and_cut_host_log_and_projects_in_canonical_order(live):
    run, model, tmp_path = live
    staged = stage(run, model, tmp_path, 3, 5)
    assert staged.directory.name == 'run' and [o['seq'] for o in staged.operations] == [3, 4, 5]
    assert {p.name for p in staged.directory.iterdir()} == {'session.sqlite3', 'sources', 'actors', 'manifest.json',
                                                            'watch-start.json'}
    assert sorted(p.stem for p in (staged.directory/'sources').iterdir()) == [f'{run.session}-{n}' for n in (3, 4, 5)]
    log = (staged.directory/'actors'/'actor-1'/'host.jsonl').read_text()
    assert 'op-5' in log and 'op-6' not in log  # cut after the last included operation's answer
    out = tmp_path/'trace'
    manifest = project([staged.directory], out)
    steps = [json.loads(line) for line in (out/'run'/'actor-1'/'steps.jsonl').read_text().splitlines()]
    assert [(s['seq'], s['operation_id'], s['frame_state']) for s in steps] == [
        (3, 'op-3', 'present'), (4, 'op-4', 'present'), (5, 'op-5', 'present')]
    assert manifest['sessions'][0]['actors'][0]['frames'] == 3


def test_the_staged_directory_never_holds_custody_private_state_or_the_actors_secret_values(live):
    run, model, tmp_path = live
    staged = stage(run, model, tmp_path, 1, 6)
    directory = staged.directory/'actors'/'actor-1'
    assert not (directory/'working-state.json').exists()  # private working state is never staged
    assert (directory/'actor.json').exists()  # custody files are, as the projection's guard inputs
    out = tmp_path/'trace'
    project([staged.directory], out)
    data = b''.join(p.read_bytes() for p in out.rglob('*') if p.is_file())
    assert b'custody-token-0123456789' not in data and b'route-key-never-appears' not in data
    assert b'working state thread' not in data


def test_private_plan_events_are_scrubbed_from_the_staged_host_log(live):
    run, model, tmp_path = live
    secret = 'private-plan-situation'
    path = run.directory/'actors'/'actor-1'/'host.jsonl'
    header, _, rest = path.read_text().partition('\n')
    with path.open('w') as stream:
        stream.write(header + '\n')
        stream.writelines(json.dumps(e) + '\n' for e in [
            dict(type='tool-start', tool='update_plan', tool_call_id='plan-edit', arguments={'text': secret}),
            dict(type='tool-result', tool_call_id='plan-edit', result={'structuredContent': {'id': secret}}),
            dict(type='working-state-commit', state={'situation': secret}),
            dict(type='tail-notice', kinds=['pre-cut-watermark'], text=secret),
            dict(type='knowledge-delivery', kind='briefing', version='v1',
                 text='BEGIN FALLIBLE KNOWLEDGE\n' + json.dumps({'leads': [], 'working_state': {'situation': secret}})
                      + '\nEND FALLIBLE KNOWLEDGE')])
        stream.write(rest)
    staged = stage(run, model, tmp_path, 1, 6)
    log = (staged.directory/'actors'/'actor-1'/'host.jsonl').read_text()
    assert 'op-6' in log and all(v not in log for v in (secret, 'plan-edit', 'update_plan', 'working-state-commit', 'tail-notice'))
    assert 'knowledge-delivery' in log


def test_an_evicted_frame_is_marked_in_the_window_and_never_covered(live):
    run, model, tmp_path = live
    victim = f'{run.session}-4'
    run.evict(victim)
    poll(run.directory, model)  # the change cursor marks the already-paged frame evicted
    staged = stage(run, model, tmp_path, 3, 5)
    assert staged.evicted == (victim,) and staged.missing == () and victim not in staged.frames
    assert sorted(p.stem for p in (staged.directory/'sources').iterdir()) == [f'{run.session}-{n}' for n in (3, 5)]
    out = tmp_path/'trace'
    project([staged.directory], out)
    steps = [json.loads(line) for line in (out/'run'/'actor-1'/'steps.jsonl').read_text().splitlines()]
    assert [(s['seq'], s['frame_state']) for s in steps] == [(3, 'present'), (4, 'evicted'), (5, 'present')]
    assert steps[1]['frame'] is None and not (out/'frames'/f'{victim}.png').exists()


def test_a_frame_tombstoned_after_the_last_poll_is_rechecked_against_the_committed_row(live):
    run, model, tmp_path = live
    victim, lost = f'{run.session}-3', f'{run.session}-5'
    run.evict(victim)  # the model still says retained: the file is gone, the committed row says evicted
    (run.directory/'sources'/f'{lost}.png').unlink()  # gone with no tombstone at all
    staged = stage(run, model, tmp_path, 3, 5)
    assert (staged.evicted, staged.missing) == ((victim,), (lost,))
    out = tmp_path/'trace'
    project([staged.directory], out)
    steps = [json.loads(line) for line in (out/'run'/'actor-1'/'steps.jsonl').read_text().splitlines()]
    assert [s['frame_state'] for s in steps] == ['evicted', 'present', 'missing']


def test_a_window_past_the_op_cursor_or_without_operations_is_refused_and_leaves_nothing(live):
    run, model, tmp_path = live
    with pytest.raises(SnapshotError, match='op cursor'):
        stage(run, model, tmp_path, 5, 7)
    with pytest.raises(SnapshotError, match='no operation'):
        stage(run, model, tmp_path, 1, 6, actor='actor-2')
    assert not list((tmp_path/'staging').iterdir())


@pytest.mark.parametrize('damage', ['frame digest', 'frozen digest', 'opening digest', 'unbound working state',
                                    'unbound opening', 'retired inputs schema', 'existing target'])
def test_damaged_inputs_fail_the_whole_window(live, damage):
    run, model, tmp_path = live
    directory = run.directory/'actors'/'actor-1'
    frozen = json.loads((directory/'frozen.json').read_text())
    if damage == 'frame digest':
        (run.directory/'sources'/f'{run.session}-4.png').write_bytes(b'not the recorded pixels')
    elif damage == 'frozen digest':
        (directory/'prompt.txt').write_text('changed after freezing')
    elif damage == 'opening digest':
        (directory/'opening.txt').write_text('changed after freezing')
    elif damage in ('unbound working state', 'unbound opening'):
        del frozen['files']['working-state.json' if damage == 'unbound working state' else 'opening.txt']
        (directory/'frozen.json').write_text(json.dumps(frozen))
    elif damage == 'retired inputs schema':
        # `player-host-inputs/8` lacks the opening binding; only historical inspection reads it.
        (directory/'frozen.json').write_text(json.dumps(dict(frozen, schema='player-host-inputs/8')))
    else:
        (tmp_path/'staging'/'run').mkdir(parents=True)
    with pytest.raises(SnapshotError):
        stage(run, model, tmp_path, 3, 5)
    assert not list(p for p in (tmp_path/'staging').iterdir() if p.name != 'run')


def test_a_read_admitted_before_the_closing_marker_is_waited_for_and_the_store_then_seals(tmp_path, monkeypatch):
    run, outcome = Run(tmp_path), {}
    for _ in range(3):
        run.settle()
    inside, real = threading.Event(), snapshot._read_transaction

    def slow(*args):
        rows = real(*args)
        inside.set()
        time.sleep(.4)
        return rows

    monkeypatch.setattr(snapshot, '_read_transaction', slow)
    reader = threading.Thread(target=lambda: outcome.update(page=snapshot.read_page(run.directory)))
    reader.start()
    assert inside.wait(5)
    began = time.monotonic()
    seal = run.store.seal_and_close()  # writes the marker, then waits at most the hold bound for the exclusive lock
    reader.join()
    assert time.monotonic() - began < READ_HOLD_BOUND_SECONDS + 1
    assert len(outcome['page'].operations) == 3 and outcome['page'].hold_seconds < READ_HOLD_BOUND_SECONDS
    assert seal['wal_bytes'] == 0 and not (run.directory/'store-closing.json').exists()
    assert snapshot.read_page(run.directory, closed_store=True).sealed


def test_staged_handoff_filters_private_note_echo_and_keeps_public_identifiers(tmp_path):
    from tests.test_trace_projection import NOTES_SENTINEL

    run = Run(tmp_path)
    run.settle(frame=True)
    run.store.set_actor_stage('actor-1', 'quiescent')
    _, operation, frame = run.settle('actor-2', frame=True)
    actor = prepare_actor(run, 'actor-2', operations=1)
    shared = 'public-survivor-lineage'
    record_package(run.directory, session_id=run.session, labels=dict(world='world', lineage=shared))
    notes = dict(schema='operational-notes/2', lineage=shared, records=[
        dict(guidance=NOTES_SENTINEL, temporal_anchor=dict(source_id=frame, session=run.session))])
    note_file = actor/'operational-notes.json'
    note_file.write_text(json.dumps(notes))
    frozen = actor/'frozen.json'
    inputs = json.loads(frozen.read_text())
    inputs['files'][note_file.name] = hashlib.sha256(note_file.read_bytes()).hexdigest()
    frozen.write_text(json.dumps(inputs))

    path = actor/'host.jsonl'
    header, _, log = path.read_text().partition('\n')
    hint = dict(type='tool-start', tool='player_hint', tool_call_id='hint',
                arguments=dict(text=f'Quote: {NOTES_SENTINEL}', source_ids=[frame]))
    answer = dict(type='tool-result', tool='player_hint', tool_call_id='hint', result={})
    path.write_text(header + '\n' + json.dumps(hint) + '\n' + json.dumps(answer) + '\n'
                    + log.replace('op-1', operation))
    model = run.model()
    try:
        poll(run.directory, model)
        staged = stage(run, model, tmp_path, 2, 2, 'actor-2')
        out = tmp_path/'trace'
        manifest = project([staged.directory], out)
        projected = (out/'run'/'actor-2'/'tools.jsonl').read_text()
        assert json.loads(projected.splitlines()[0])['arguments']['source_ids'] == [frame]
        assert NOTES_SENTINEL not in projected
        assert manifest['sessions'][0]['lineage'] == shared
        assert (out/'frames'/f'{frame}.png').is_file()
        assert not list(staged.directory.rglob('operational-notes.json'))
        assert not list(out.rglob('*notes*'))
    finally:
        model.close()
        run.store.connection.close()


def test_successive_windows_resume_from_the_prior_host_byte_offset_after_restart(live, monkeypatch):
    run, model, tmp_path = live
    path = run.directory/'actors'/'actor-1'/'host.jsonl'
    lines = path.read_bytes().splitlines(keepends=True)
    first = b''.join(lines[:7])
    path.write_bytes(first)
    stage(run, model, tmp_path, 1, 3)
    with path.open('ab') as stream:
        stream.writelines(lines[7:])
    boundary = len(first)
    assert model.db.execute('SELECT offset FROM host_offsets').fetchone() == (boundary,)
    model.close()
    model = run.model()
    parsed = []
    original = snapshot._host_event

    def track(line, path, offset):
        parsed.append(offset)
        return original(line, path, offset)

    monkeypatch.setattr(snapshot, '_host_event', track)
    parent = tmp_path/'next'
    parent.mkdir()
    try:
        staged = stage_window(model, run.directory, parent, 'actor-1', 4, 6)
        log = (staged.directory/'actors'/'actor-1'/'host.jsonl').read_text()
        assert 'op-3' not in log and 'op-4' in log and 'op-6' in log
        assert len(parsed) == 13 and all(not offset or offset >= boundary for offset in parsed)
    finally:
        model.close()


def test_the_projection_store_cannot_be_read_as_a_live_computer_session(live):
    from harness.trace.stores import STAGED_SCHEMA, STAGED_USER_VERSION, sealed

    run, model, tmp_path = live
    staged = stage(run, model, tmp_path, 2, 4)
    with sealed(staged.directory/'session.sqlite3') as db:
        assert db.execute('PRAGMA user_version').fetchone() == (STAGED_USER_VERSION,)
        assert db.execute("SELECT value FROM metadata WHERE key='schema'").fetchone() == (json.dumps(STAGED_SCHEMA),)
    with pytest.raises(SnapshotError, match=r'unsupported store .*curator-window-store/1'):
        snapshot.read_page(staged.directory, closed_store=True)


def test_a_pending_result_is_kept_and_the_later_terminal_collection_settles_the_window(live):
    """Pass 4 R2 #5: an operation answered `pending` and then by a completed `computer_result` is indexed at the
    terminal collection: the staged window ends after the completed result and keeps the earlier pending call."""
    run, model, tmp_path = live
    path = run.directory/'actors'/'actor-1'/'host.jsonl'
    lines = path.read_text().splitlines(keepends=True)

    def answer(tool, call, status):
        return json.dumps(dict(type='tool-result', tool_call_id=call, tool=tool, wall_time='t', result=dict(
            isError=False, content=[dict(type='text', text=json.dumps(dict(
                schema='player-computer-result/1', operation_id='op-3', status=status)))]))) + '\n'

    pending = lines.index(next(line for line in lines if 'op-3' in line and 'tool-result' in line))
    lines[pending] = answer('computer_input', 'c3', 'pending')
    collect = json.dumps(dict(type='tool-start', tool_call_id='r3', tool='computer_result',
                              arguments=dict(operation_id='op-3'))) + '\n'
    lines[pending + 1:pending + 1] = [collect, answer('computer_result', 'r3', 'completed')]
    path.write_text(''.join(lines))
    staged = stage(run, model, tmp_path, 1, 3)
    log = (staged.directory/'actors'/'actor-1'/'host.jsonl').read_text()
    assert '\\"pending\\"' in log and '"r3"' in log
    assert log.endswith(answer('computer_result', 'r3', 'completed'))
    assert model.db.execute('SELECT terminal FROM host_answers WHERE op_seq=3').fetchone() == (1,)
    parent = tmp_path/'next'
    parent.mkdir()
    log = (stage_window(model, run.directory, parent, 'actor-1', 4, 6).directory/'actors'/'actor-1'/'host.jsonl').read_text()
    assert '"r3"' not in log and 'op-4' in log      # the next window starts after the terminal collection


def result_line(call: str, tool: str, operation: str, status: str) -> str:
    return json.dumps(dict(type='tool-result', tool_call_id=call, tool=tool, wall_time='t', result=dict(
        isError=False, content=[dict(type='text', text=json.dumps(dict(
            schema='player-computer-result/1', operation_id=operation, status=status)))]))) + '\n'


def answer_pending(run: Run, number: int) -> Path:
    """The host has logged only a `pending` answer for `op-<number>`, though the custodian settled it."""
    path = run.directory/'actors'/'actor-1'/'host.jsonl'
    lines = path.read_text().splitlines(keepends=True)
    index = lines.index(next(line for line in lines if f'"op-{number}' in line and 'tool-result' in line))
    lines[index] = result_line(f'c{number}', 'computer_input', f'op-{number}', 'pending')
    path.write_text(''.join(lines))
    return path


def collect(path: Path, number: int) -> None:
    with path.open('a') as stream:
        stream.write(json.dumps(dict(type='tool-start', tool_call_id=f'r{number}', tool='computer_result',
                                     arguments=dict(operation_id=f'op-{number}'))) + '\n')
        stream.write(result_line(f'r{number}', 'computer_result', f'op-{number}', 'completed'))


def test_a_live_actors_run_stops_before_an_operation_answered_only_pending_until_its_terminal_collection(live):
    """Pass 4 R3 #5: the custodian settled `op-4` before the host logged its terminal collection. A live actor's
    run, so its window and the examined cursor, stops before `op-4`; once the terminal collection is logged (here
    after the later operations' answers) the run reaches it and its window carries the terminal result."""
    run, model, tmp_path = live
    path = answer_pending(run, 4)
    assert not model.actor_ended('actor-1')
    assert [o['op_seq'] for o in model.next_run(0, 10)] == [1, 2, 3]
    assert [o['op_seq'] for o in model.next_run(0, 10)] == [1, 2, 3]   # still pending: still deferred
    collect(path, 4)
    assert [o['op_seq'] for o in model.next_run(0, 10)] == [1, 2, 3, 4, 5, 6]
    log = (stage(run, model, tmp_path, 1, 6).directory/'actors'/'actor-1'/'host.jsonl').read_text()
    assert log.endswith(result_line('r4', 'computer_result', 'op-4', 'completed'))


def test_an_ended_actors_pending_answer_is_the_final_evidence_its_window_includes(live):
    """Pass 4 R3 #5: once the store is sealed the actor's log is complete, so an operation whose only answer is
    `pending` is included, with that pending answer as its final available evidence."""
    run, model, tmp_path = live
    answer_pending(run, 6)
    assert [o['op_seq'] for o in model.next_run(0, 10)] == [1, 2, 3, 4, 5]
    run.store.seal_and_close()
    poll(run.directory, model, closed_store=True)
    assert model.actor_ended('actor-1')
    assert [o['op_seq'] for o in model.next_run(0, 10)] == [1, 2, 3, 4, 5, 6]
    log = (stage(run, model, tmp_path, 1, 6).directory/'actors'/'actor-1'/'host.jsonl').read_text()
    assert log.endswith(result_line('c6', 'computer_input', 'op-6', 'pending'))
    assert model.db.execute("SELECT terminal FROM host_answers WHERE actor='actor-1' AND op_seq=6").fetchone() == (0,)


def test_a_live_actors_run_waits_for_its_first_missing_host_answer(live):
    run, model, _ = live
    path = run.directory/'actors'/'actor-1'/'host.jsonl'
    lines = path.read_text().splitlines(keepends=True)
    op2 = result_line('c2', 'computer_input', 'op-2', 'completed')
    lines.remove(op2)
    path.write_text(''.join(lines))

    assert model.operation(2) is not None and not model.actor_ended('actor-1')
    assert [op['op_seq'] for op in model.next_run(0, 6)] == [1]
    assert model.db.execute('SELECT terminal FROM host_answers WHERE op_seq=2').fetchone() is None
    with path.open('a') as stream:
        stream.write(op2)
    assert [op['op_seq'] for op in model.next_run(0, 6)] == [1, 2, 3, 4, 5, 6]
