"""Windows of decisions (#460): what a session over a range of one actor's steps is given.

Portable: synthetic sealed sessions projected to a temporary directory; no sandbox, no provider.
"""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

import pytest

from harness.contracts import PLAYER_HINT
from harness.curator import session
from harness.curator.knowledge import Repository
from harness.curator.window import (FULL, Window, WindowError, coverage, grooming_context, hint_sources, opening_frames,
                                    positions, restrict, session_labels, window_hints)
from harness.trace.projection import ProjectionError, project
from tests.test_trace_projection import SESSION_ID, frame_id, make_long_session, record_package


def steps(out: Path, actor='actor-1', session='s1') -> list[dict]:
    return [json.loads(line) for line in (out/session/actor/'steps.jsonl').read_text().splitlines()]


def tools(out: Path, actor='actor-1', session='s1') -> list[dict]:
    return [json.loads(line) for line in (out/session/actor/'tools.jsonl').read_text().splitlines()]


def narrowed(tmp_path: Path, window: Window, **kw) -> tuple[Path, dict]:
    session = make_long_session(tmp_path/'evidence', **kw)
    out = tmp_path/'trace'
    return out, restrict(out, project([session], out), window)


def test_a_window_holds_only_its_steps_their_tool_calls_and_their_frames(tmp_path):
    out, manifest = narrowed(tmp_path, Window('s1', 'actor-1', 4, 6))
    assert [s['seq'] for s in steps(out)] == [4, 5, 6]
    frames = sorted(p.stem for p in (out/'frames').iterdir())
    assert frames == [frame_id(n) for n in (4, 5, 6)]
    assert [s['frame'] for s in steps(out)] == frames
    calls = tools(out)
    # three computer calls named by their operations, plus the memory read made just before step 6
    assert [c['tool'] for c in calls] == ['computer_input', 'computer_input', 'player_hint', 'computer_input']
    assert calls[2]['arguments']['text'] == 'hint at step 6'
    assert 'hint at step 3' not in (out/'s1'/'actor-1'/'tools.jsonl').read_text()
    assert [c['outcome'].get('operation_id') for c in calls if c['tool'] == 'computer_input'] == [
        'op-4', 'op-5', 'op-6']
    assert manifest['sessions'][0]['actors'] == [dict(directory='actor-1', actor_id='actor-1', steps=3, frames=3, tool_calls=4)]
    assert sorted(manifest['files']) == sorted(
        [f'frames/{f}.png' for f in frames] + ['s1/actor-1/steps.jsonl', 's1/actor-1/tools.jsonl', 's1/actor-1/received.txt'])


def test_the_manifest_says_what_the_window_is_and_what_it_dropped(tmp_path):
    out, manifest = narrowed(tmp_path, Window('s1', 'actor-1', 4, 6))
    assert manifest['window'] == dict(session='s1', actor='actor-1', first=4, last=6,
                                      steps_available=12)
    assert 'steps, tool calls and frames outside the window' in manifest['dropped']
    assert manifest['hints'] == 'in-window tool calls only'
    assert json.loads((out/'manifest.json').read_text()) == manifest
    for relative, digest in manifest['files'].items():
        assert hashlib.sha256((out/relative).read_bytes()).hexdigest() == digest


def test_a_window_drops_other_actors_handoffs_memory_and_the_final_report(tmp_path):
    out, manifest = narrowed(tmp_path, Window('s1', 'actor-2', 13, 14))
    assert sorted(p.name for p in (out/'s1').iterdir()) == ['actor-2']
    assert not (out/'s1'/'actor-2'/'final.txt').exists() and (out/'s1'/'actor-2'/'received.txt').exists()
    assert not (out/'memory.json').exists() and manifest['sessions'][0]['handoffs'] == []
    assert sorted(p.stem for p in (out/'frames').iterdir()) == [frame_id(13), frame_id(14)]


def test_tool_calls_that_name_no_step_follow_the_next_step_and_the_last_call_the_last_step(tmp_path):
    out, _ = narrowed(tmp_path, Window('s1', 'actor-1', 3, 3))
    assert [c['tool'] for c in tools(out)] == ['player_hint', 'computer_input']  # the read before step 3
    out2, _ = narrowed(tmp_path/'again', Window('s1', 'actor-1', 12, 12))
    assert [c['tool'] for c in tools(out2)] == ['player_hint', 'computer_input']
    out3, _ = narrowed(tmp_path/'third', Window('s1', 'actor-1', 7, 8))
    assert [c['tool'] for c in tools(out3)] == ['computer_input', 'computer_input']  # no read before 7 or 8


def test_a_window_past_the_end_is_clamped_and_one_that_starts_after_it_is_refused(tmp_path):
    out, manifest = narrowed(tmp_path, Window('s1', 'actor-1', 10, 40))
    assert [s['seq'] for s in steps(out)] == [10, 11, 12]
    assert manifest['window']['last'] == 12 and manifest['window']['steps_available'] == 12
    with pytest.raises(WindowError, match='starts at 13'):
        narrowed(tmp_path/'late', Window('s1', 'actor-1', 13, 20))


def test_a_window_must_fit_the_trace_it_is_given(tmp_path):
    with pytest.raises(WindowError, match='no actor'):
        narrowed(tmp_path/'a', Window('s1', '009', 1, 2))
    with pytest.raises(WindowError, match='exactly the one session'):
        narrowed(tmp_path/'b', Window('other', 'actor-1', 1, 2))


@pytest.mark.parametrize('arguments', [
    dict(session='s1'), dict(actor='actor-1'), dict(session='s1', actor='actor-1'),
    dict(session='s1', actor='actor-1', first=0, last=3), dict(session='s1', actor='actor-1', first=5, last=4),
    dict(session='s1', actor='actor-1', first=True, last=3), dict(session='s1', actor='actor-1', first=1.5, last=3),
    dict(first=2),
    dict(session='../x', actor='actor-1', first=1, last=3), dict(session='s 1', actor='actor-1', first=1, last=3),
    dict(session='', actor='actor-1', first=1, last=3), dict(session='s1', actor='a/b', first=1, last=3),
    dict(session='s1', actor='actor-1\n', first=1, last=3), dict(session=5, actor='actor-1', first=1, last=3),
    dict(session='s1', actor=['actor-1'], first=1, last=3), dict(session='s1', actor='actor-1', first='1', last=3),
    dict(session='s1', actor='actor-1', first=1, last=None)])
def test_a_window_with_a_bad_range_or_half_a_name_is_refused(arguments):
    with pytest.raises(WindowError):
        Window(**arguments)


def test_the_full_window_changes_nothing_and_takes_the_same_path(tmp_path):
    session = make_long_session(tmp_path/'evidence')
    plain = project([session], tmp_path/'plain')
    out = tmp_path/'full'
    full = restrict(out, project([session], out), FULL)
    assert full == plain and 'window' not in full and FULL.full and FULL.record() == {}
    assert sorted(p.name for p in (out/'s1').iterdir()) == ['actor-1', 'actor-2', 'handoffs']
    assert (out/'s1'/'actor-1'/'final.txt').exists() and len(list((out/'frames').iterdir())) == 24


def test_the_window_refuses_an_old_projection(tmp_path):
    out = tmp_path/'trace'
    manifest = project([make_long_session(tmp_path/'evidence')], out)
    manifest['schema'] = 'trace-projection/3'
    with pytest.raises(ProjectionError, match='Expected a trace-projection/4 manifest'):
        restrict(out, manifest, FULL)
    with pytest.raises(ProjectionError, match='Expected a trace-projection/4 manifest'):
        positions(out, manifest, {})
    with pytest.raises(ProjectionError, match='Expected a trace-projection/4 manifest'):
        coverage(FULL, ['s1'], manifest)
    with pytest.raises(ProjectionError, match='Expected a trace-projection/4 manifest'):
        session_labels(manifest)
    with pytest.raises(ProjectionError, match='Expected a trace-projection/4 manifest'):
        grooming_context(out, manifest, {frame_id(1)})


def test_windows_are_read_from_rows_and_unknown_keys_are_refused():
    assert Window.read(dict(session='s1', actor='actor-1', first=1, last=20)) == Window('s1', 'actor-1', 1, 20)
    with pytest.raises(WindowError):
        Window.read(dict(session='s1', actor='actor-1', first=1, last=20, extra=1))
    with pytest.raises(WindowError):
        Window.read([1, 2])


def test_coverage_names_the_session_actor_and_last_step_read(tmp_path):
    out, manifest = narrowed(tmp_path, Window('s1', 'actor-1', 10, 40))
    assert coverage(Window('s1', 'actor-1', 10, 40), ['s1'], manifest) == {
        'schema': 'curator-coverage/2', 'session': 's1', 'actor': 'actor-1', 'last_step': 12}
    whole = coverage(FULL, ['sd1a1', 'sd1a2'], manifest)
    assert whole == {'schema': 'curator-coverage/2', 'session': 'sd1a1,sd1a2', 'actor': None, 'last_step': None}


def test_opening_review_keeps_fourth_frame_before_later_samples(tmp_path):
    out, manifest = narrowed(tmp_path, Window('s1', 'actor-1', 3, 12))
    frames = positions(out, manifest, {})
    reversed_frames = dict(reversed(list(frames.items())))
    opening = opening_frames(reversed_frames)
    assert [(frame, pos['step']) for frame, pos in opening] == [
        (frame_id(seq), seq) for seq in range(3, 7)]
    repo = Repository(tmp_path/'knowledge', 'test-game')
    repo.ensure()
    brief_lines = session.brief(repo, 'v0', manifest, [], window_frames=reversed_frames).splitlines()
    start = brief_lines.index(OPENING_TITLE) + 1
    assert brief_lines[start:start + 5] == [*(f'- Step {seq}: `{frame_id(seq)}`' for seq in range(3, 7)), '']


OPENING_TITLE = 'Inspect these opening frames in order before spending the image budget on other steps:'


def _positions(*sequences):
    return {f'{"a" * 32}-{n}': dict(session='s', actor='actor-1', step=n, order=[1, 1, n]) for n in sequences}


def _captures(opening):
    return [int(frame.rsplit('-', 1)[1]) for frame, _ in opening]


def test_hint_cited_frames_enter_the_opening_batch_without_displacing_the_earliest():
    frames = _positions(1734, 1791, 1846, 1889, 1894, 2810, 2811, 2907)
    def cited(*numbers):
        return [f'{"a" * 32}-{n}' for n in numbers]

    assert _captures(opening_frames(frames, hint_frames=cited(2810))) == [1734, 1791, 1846, 2810]
    assert _captures(opening_frames(frames, hint_frames=cited(1894, 2810, 2811, 2907))) == [1734, 1894, 2810, 2811]
    # The earliest frame, a repeat and a frame outside the window take no hint slot.
    assert _captures(opening_frames(frames, hint_frames=cited(1734, 2810, 2810, 9, 2811))) == [1734, 1791, 2810, 2811]
    assert opening_frames({}, hint_frames=cited(2810)) == []


def test_hint_sources_take_each_answered_calls_first_frame_before_any_second(tmp_path):
    frames = _positions(*range(1, 10))

    def call(*numbers, tool='player_hint', outcome=dict(error=False, schema=PLAYER_HINT, id='h-1')):
        return dict(tool=tool, outcome=outcome, arguments=dict(source_ids=[f'{"a" * 32}-{n}' for n in numbers]))

    directory = tmp_path/'s'/'actor-1'
    directory.mkdir(parents=True)
    rows = [
        call(5, 6),
        call(7, tool='player_source'),
        call(8, outcome=dict(error=True)),
        call(3, outcome=dict(refused=True, reason='blocked')),
        call(4, outcome=dict(unfinished=True)),
        call(9, outcome=None),
        # A transport whose delivery is unknown is never an answered report, whatever its version.
        call(1, outcome=dict(schema='player-transport/2', status='unknown')),
        call(1, outcome=dict(schema='player-transport/1', status='unknown')),
        call(99, 2, 5),
        dict(tool='player_hint', outcome=dict(error=False, schema=PLAYER_HINT, id='h-empty'), arguments={}),
        dict(tool='player_hint', outcome=dict(error=False, schema=PLAYER_HINT, id='h-bad-ids'), arguments=dict(source_ids=[['nested'], 42, None])),
        dict(tool='player_hint', outcome=dict(error=False, schema=PLAYER_HINT, id='h-int-ids'), arguments=dict(source_ids=123)),
        'not-a-dict',
    ]
    (directory/'tools.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))
    manifest = dict(sessions=[
        dict(name='s', actors=[dict(directory='actor-1'), dict(directory='missing-actor')]),
    ])
    assert [source.rsplit('-', 1)[1] for source in hint_sources(tmp_path, manifest, frames)] == ['5', '2', '6']
    # Corrupt JSON does not crash advisory hint extraction.
    (directory/'tools.jsonl').write_text('{bad json\n')
    assert hint_sources(tmp_path, manifest, frames) == []


def test_window_hints_require_the_direct_player_hint_projection(tmp_path):
    """R1 #1445: a completed `player-transport/1` envelope or bare operation ID never becomes a hint."""
    directory = tmp_path/'s'/'actor-1'
    directory.mkdir(parents=True)
    arguments = dict(text='Is the door locked?', kind='question', about=['door'])
    rows = [
        dict(tool='player_hint', arguments=arguments, outcome=dict(
            error=False, schema='player-transport/1', operation_id='op-transport', status='completed')),
        dict(tool='player_hint', arguments=arguments, outcome=dict(error=False, operation_id='op-bare', status='completed')),
        dict(tool='player_hint', arguments=arguments, outcome=dict(error=False, id='hint-unversioned')),
        dict(tool='player_hint', arguments=arguments, outcome=dict(error=False, schema=PLAYER_HINT, id='hint-current')),
    ]
    (directory/'tools.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))
    manifest = dict(sessions=[dict(name='s', actors=[dict(directory='actor-1')])])
    assert [hint['hint_id'] for hint in window_hints(tmp_path, manifest)] == ['hint-current']


def test_projected_session_window_opens_on_its_hinted_frames(tmp_path):
    """End-to-end projection -> restrict -> hint_sources -> opening_frames on a current campaign-run/19 trace."""
    trace = make_long_session(tmp_path/'evidence', steps=8, actors=('actor-1',))
    host_path = trace/'actors'/'actor-1'/'host.jsonl'
    events = [json.loads(line) for line in host_path.read_text().splitlines()]
    # Attach explicit in-window source_ids to the existing player_hint at step 6 and add a second hint at step 8.
    for ev in events:
        if ev.get('type') == 'tool-start' and ev.get('tool') == 'player_hint' and ev.get('arguments', {}).get('text') == 'hint at step 6':
            ev['arguments'] = dict(ev['arguments'], source_ids=[frame_id(6), frame_id(7)])
    last_wall = events[-1]['wall_time']
    events.extend([
        dict(type='tool-start', wall_time=last_wall, request_id='r-hint-8', tool_call_id='call-hint-8',
             tool='player_hint', arguments=dict(text='hint at step 8', source_ids=[frame_id(8)])),
        dict(type='tool-result', wall_time=last_wall, request_id='r-hint-8', tool_call_id='call-hint-8',
             tool='player_hint', result=dict(isError=False, content=[dict(type='text', text=json.dumps(dict(
                 schema='player-hint/2', id='h-8')))])),
    ])
    host_path.write_text(''.join(json.dumps(ev) + '\n' for ev in events))
    out = tmp_path/'trace'
    manifest = restrict(out, project([trace], out), Window('s1', 'actor-1', 2, 8))
    frames = positions(out, manifest, {})
    hinted = hint_sources(out, manifest, frames)
    assert hinted == [frame_id(6), frame_id(8), frame_id(7)]
    opening = opening_frames(frames, hint_frames=hinted)
    assert [(pos['step'], frame) for frame, pos in opening] == [
        (2, frame_id(2)), (6, frame_id(6)), (7, frame_id(7)), (8, frame_id(8))]


def test_gate_input_keeps_session_labels_separate_from_the_four_frame_position_keys(tmp_path):
    second_id = 'b' * 32
    first = make_long_session(tmp_path, 'pond', steps=1, actors=('actor-1',))
    second = make_long_session(tmp_path, 'forest', steps=1, actors=('actor-1',), session_id=second_id)
    pond = dict(world='pond', lineage='first survivor')
    forest = dict(world='forest', lineage='second survivor')
    record_package(first, labels=pond)
    record_package(second, session_id=second_id, labels=forest)
    out = tmp_path/'trace'
    manifest = restrict(out, project([first, second], out), FULL)
    gate_input = positions(out, manifest, {})
    assert gate_input.sessions == {
        SESSION_ID: dict(name='pond', **pond, parent_checkpoint_sha256=None, session_ordinal=1, context={},
                         label_check=None, label_error=None),
        second_id: dict(name='forest', **forest, parent_checkpoint_sha256=None, session_ordinal=2, context={},
                        label_check=None, label_error=None),
    }
    assert gate_input == {
        frame_id(1): dict(session='pond', actor='actor-1', step=1, order=[1, 1, 1]),
        frame_id(1, second_id): dict(session='forest', actor='actor-1', step=1, order=[2, 1, 1]),
    }


def test_session_labels_are_available_from_the_manifest_after_copying_positions(tmp_path):
    first = make_long_session(tmp_path, 'pond', steps=1, actors=('actor-1',))
    second_id = 'b' * 32
    second = make_long_session(tmp_path, 'forest', steps=1, actors=('actor-1',), session_id=second_id)
    record_package(second, session_id=second_id, labels=dict(world='forest', lineage='survivor'))
    out = tmp_path/'trace'
    manifest = project([first, second], out)
    frame_positions = positions(out, manifest, {})
    read = session_labels(manifest)
    assert read == {
        SESSION_ID: dict(name='pond', world=None, lineage=None, parent_checkpoint_sha256=None, context={},
                         label_check='manifest-schema', label_error='manifest.json missing or unreadable'),
        second_id: dict(name='forest', world='forest', lineage='survivor', parent_checkpoint_sha256=None, context={},
                        label_check=None, label_error=None),
    }
    # The positions add the one thing the manifest cannot know: each session's repository-wide ordinal.
    assert frame_positions.sessions == {sid: dict(row, session_ordinal=ordinal)
                                        for ordinal, (sid, row) in enumerate(read.items(), 1)}
    for copy in (dict(frame_positions), frame_positions | {}, json.loads(json.dumps(frame_positions))):
        assert copy == frame_positions
        assert not hasattr(copy, 'sessions')


def test_sightings_follow_trace_order_even_when_windows_are_replayed_backwards(tmp_path):
    trace = make_long_session(tmp_path/'evidence')
    labels = dict(world='pond', lineage='survivor')
    record_package(trace, labels=labels)
    later = tmp_path/'later'
    later_manifest = restrict(later, project([trace], later), Window('s1', 'actor-1', 7, 9))
    known = positions(later, later_manifest, {})
    earlier = tmp_path/'earlier'
    earlier_manifest = restrict(earlier, project([trace], earlier), Window('s1', 'actor-1', 2, 4))
    added = positions(earlier, earlier_manifest, known)
    assert added[frame_id(4)]['order'] < known[frame_id(7)]['order']
    assert positions(later, later_manifest, known | added) == known
    assert added[frame_id(2)] == dict(session='s1', actor='actor-1', step=2, order=[1, 1, 2])
    assert added.sessions == known.sessions == {SESSION_ID: dict(
        name='s1', **labels, parent_checkpoint_sha256=None, session_ordinal=1, context={}, label_check=None, label_error=None)}


@pytest.mark.parametrize('recorded_step', [3, 5])
def test_a_window_preserves_the_recorded_position_of_a_repeated_frame(tmp_path, recorded_step):
    out, manifest = narrowed(tmp_path, Window('s1', 'actor-1', 4, 4))
    frame = frame_id(4)
    recorded = dict(session='s1', actor='actor-1', step=recorded_step, order=[1, 1, recorded_step])
    assert positions(out, manifest, {frame: recorded}) == {frame: recorded}


def test_a_new_frame_uses_its_earliest_position_when_it_repeats_in_one_window(tmp_path):
    trace = make_long_session(tmp_path/'evidence', steps=2, actors=('actor-1',))
    frame = frame_id(1)
    with closing(sqlite3.connect(trace/'session.sqlite3')) as db, db:
        db.execute('UPDATE native_intents SET source = ? WHERE operation = ?', (frame, 'op-2'))
    out = tmp_path/'trace'
    manifest = restrict(out, project([trace], out), Window('s1', 'actor-1', 1, 2))
    assert [step['frame'] for step in steps(out)] == [frame, frame]
    assert positions(out, manifest, {}) == {frame: dict(session='s1', actor='actor-1', step=1, order=[1, 1, 1])}


def test_grooming_projection_keeps_cited_frames_and_actor_boundaries(tmp_path):
    trace = make_long_session(tmp_path/'evidence')
    record_package(trace, labels=dict(world='pond', lineage='survivor'))
    out = tmp_path/'trace'
    from tests.test_trace_projection import make_journal

    journal = tmp_path/'journal.sqlite3'
    make_journal(journal)
    manifest = project([trace], out, journal=journal)
    assert (out/'journal.json').exists()
    cited = {frame_id(3), frame_id(17)}
    boundaries = {frame_id(seq) for seq in (1, 12, 13, 24)}
    reduced = grooming_context(out, manifest, cited)
    assert {p.stem for p in (out/'frames').iterdir()} == cited | boundaries
    assert [s['seq'] for s in steps(out)] == [1, 3, 12]
    assert [s['seq'] for s in steps(out, 'actor-2')] == [13, 17, 24]
    assert not (out/'s1'/'actor-1'/'received.txt').exists()
    assert not (out/'s1'/'handoffs').exists()
    assert not (out/'journal.json').exists()
    assert [c['arguments'].get('text') for c in tools(out) if c['tool'] == 'player_hint'] == ['hint at step 3']
    assert 'hint at step 6' not in (out/'s1'/'actor-1'/'tools.jsonl').read_text()
    assert reduced['grooming_citations'] == sorted(cited)
    assert reduced['grooming_boundary_frames'] == sorted(boundaries)
    gate_input = positions(out, reduced, {})
    assert gate_input.keys() == cited | boundaries
    assert gate_input.sessions == {
        SESSION_ID: dict(name='s1', world='pond', lineage='survivor', parent_checkpoint_sha256=None, session_ordinal=1,
                         context={}, label_check=None, label_error=None),
    }
    with pytest.raises(WindowError, match='missing from trace'):
        grooming_context(out, reduced, {'absent'})


def test_window_removes_entire_journal_and_keeps_only_in_range_hints(tmp_path):
    from tests.test_trace_projection import make_journal

    trace = make_long_session(tmp_path/'evidence')
    journal = tmp_path/'journal.sqlite3'
    make_journal(journal)
    out = tmp_path/'trace'
    manifest = restrict(out, project([trace], out, journal=journal), Window('s1', 'actor-1', 4, 6))
    assert not (out/'journal.json').exists() and 'journal.json' not in manifest['files']
    assert [c['arguments']['text'] for c in tools(out) if c['tool'] == 'player_hint'] == ['hint at step 6']
    assert 'out-of-window journal sentinel' not in ''.join(p.read_text() for p in out.rglob('*.json*'))


# ------------------------------------------------------------------------------- #1191: ordinals and numeric order


def test_steps_are_numbered_by_the_stores_canonical_seq_across_actors_even_when_the_wall_clock_steps_back(tmp_path):
    session = make_long_session(tmp_path/'evidence', steps=3, wall_steps_back=True)
    out = tmp_path/'trace'
    manifest = restrict(out, project([session], out), Window('s1', 'actor-2', 4, 5))
    assert [s['seq'] for s in steps(out, 'actor-2')] == [4, 5] and manifest['window']['steps_available'] == 3
    assert coverage(Window('s1', 'actor-2', 4, 9), ['s1'], manifest)['last_step'] == 5


def test_a_new_session_takes_the_next_ordinal_above_every_one_ever_reserved_and_an_old_one_keeps_its_own(tmp_path):
    first = make_long_session(tmp_path, 'pond', steps=1, actors=('actor-1',))
    second_id = 'b' * 32
    second = make_long_session(tmp_path, 'forest', steps=1, actors=('actor-1',), session_id=second_id)
    out = tmp_path/'trace'
    manifest = project([first, second], out)
    reserved = dict(sessions={'c' * 32: dict(name='dropped-by-a-restore', world=None, lineage=None,
                                              parent_checkpoint_sha256=None, session_ordinal=7, context={})},
                    branches={}, restores=[])
    allocated = positions(out, manifest, {}, reserved)
    assert [row['session_ordinal'] for row in allocated.sessions.values()] == [8, 9]
    assert [pos['order'][0] for pos in allocated.values()] == [8, 9]
    reserved['sessions'][SESSION_ID] = dict(reserved['sessions']['c' * 32], name='pond', session_ordinal=3)
    again = positions(out, manifest, {}, reserved)  # pond keeps 3; forest takes the next above the highest, 7
    assert [row['session_ordinal'] for row in again.sessions.values()] == [3, 8]


def test_actor_10_orders_after_actor_2_in_a_window_over_numeric_directories(tmp_path):
    session = make_long_session(tmp_path/'evidence', steps=2, actors=('actor-2', 'actor-10'))
    out = tmp_path/'trace'
    manifest = project([session], out)
    found = positions(out, manifest, {})
    low, high = found[frame_id(2)], found[frame_id(3)]
    assert (low['actor'], high['actor']) == ('actor-2', 'actor-10')
    assert low['order'] == [1, 2, 2] and high['order'] == [1, 10, 3] and low['order'] < high['order']


def test_an_evicted_cited_frame_is_dropped_from_hygiene_context_and_never_covered(tmp_path):
    trace = make_long_session(tmp_path/'evidence', steps=4, actors=('actor-1',))
    db = sqlite3.connect(trace/'session.sqlite3')
    db.execute("UPDATE sources SET state='evicted' WHERE id=?", (frame_id(2),))
    db.commit()
    db.close()
    (trace/'sources'/f'{frame_id(2)}.png').unlink()
    out = tmp_path/'trace'
    manifest = project([trace], out)
    reduced = grooming_context(out, manifest, {frame_id(2), frame_id(3)})
    assert reduced['grooming_unavailable_citations'] == [frame_id(2)]
    assert reduced['grooming_citations'] == [frame_id(3)]
    assert frame_id(2) not in {p.stem for p in (out/'frames').iterdir()}
    with pytest.raises(WindowError, match='missing from trace'):
        grooming_context(out, reduced, {'a' * 32 + '-99'})


@pytest.mark.parametrize('evicted', [2, 3], ids=['first-frame', 'middle-frame'])
def test_verified_coverage_stops_before_the_first_evicted_frame(tmp_path, evicted):
    run = make_long_session(tmp_path, steps=6, actors=('actor-1',))
    with closing(sqlite3.connect(run/'session.sqlite3')) as db, db:
        db.execute("UPDATE sources SET state='evicted' WHERE id=?", (frame_id(evicted),))
    out, window = tmp_path/'trace', Window('s1', 'actor-1', 2, 6)
    manifest = restrict(out, project([run], out), window)
    assert manifest['window']['last'] == 6
    assert coverage(window, ['s1'], manifest)['last_step'] == evicted - 1
    assert steps(out)[-1]['frame'] == frame_id(6)


# ------------------------------------------------------------------------------- #1280: bounded hygiene slices


def _staged_slice(tmp_path):
    """Operations 3 and 4 of a four-step actor as a bounded hygiene input, with every frame's recorded position."""
    trace = make_long_session(tmp_path/'evidence', steps=4, actors=('actor-1',))
    whole = tmp_path/'whole'
    recorded = dict(positions(whole, project([trace], whole), {}))
    out, bounds = tmp_path/'trace', Window('s1', 'actor-1', 3, 4)
    manifest = restrict(out, project([trace], out), bounds)
    manifest['staged_slice'] = bounds.record()
    return out, manifest, recorded


def _lose(out: Path, manifest: dict, frame: str, *, step: bool) -> None:
    """Drop a frame's pixels from the projection without a tombstone, and with `step` the step that names it."""
    (out/'frames'/f'{frame}.png').unlink()
    del manifest['files'][f'frames/{frame}.png']
    if step:
        path = out/'s1'/'actor-1'/'steps.jsonl'
        path.write_text(''.join(line for line in path.read_text().splitlines(keepends=True) if frame not in line))


def test_a_staged_slice_leaves_out_citations_recorded_before_it(tmp_path):
    out, manifest, recorded = _staged_slice(tmp_path)
    reduced = grooming_context(out, manifest, {frame_id(1), frame_id(2), frame_id(4)}, recorded)
    assert reduced['grooming_citations'] == [frame_id(4)]
    assert reduced['grooming_unavailable_citations'] == []


def test_a_trace_that_is_not_a_staged_slice_must_hold_every_citation(tmp_path):
    out, manifest, recorded = _staged_slice(tmp_path)
    del manifest['staged_slice']
    with pytest.raises(WindowError, match='missing from trace'):
        grooming_context(out, manifest, {frame_id(1), frame_id(4)}, recorded)


@pytest.mark.parametrize('step', [True, False], ids=['step-and-pixels', 'pixels-only'])
def test_an_in_slice_citation_missing_from_the_projection_is_still_refused(tmp_path, step):
    out, manifest, recorded = _staged_slice(tmp_path)
    _lose(out, manifest, frame_id(4), step=step)
    with pytest.raises(WindowError, match=f"missing from trace: \\['{frame_id(4)}'\\]"):
        grooming_context(out, manifest, {frame_id(1), frame_id(4)}, recorded)


def test_a_source_a_slice_step_names_is_required_even_when_first_recorded_before_the_slice(tmp_path):
    out, manifest, recorded = _staged_slice(tmp_path)
    recorded[frame_id(4)] = recorded[frame_id(1)]
    _lose(out, manifest, frame_id(4), step=False)
    with pytest.raises(WindowError, match='missing from trace'):
        grooming_context(out, manifest, {frame_id(4)}, recorded)


@pytest.mark.parametrize('position', [None, dict(session='other', actor='actor-1', step=1, order=[1, 1, 1]),
                                      dict(session='s1', actor='actor-1', step=5, order=[1, 1, 5])],
                         ids=['unrecorded', 'another-session', 'after-the-slice'])
def test_a_staged_slice_leaves_out_only_citations_known_to_precede_it(tmp_path, position):
    out, manifest, recorded = _staged_slice(tmp_path)
    absent = 'a' * 32 + '-99'
    if position is not None:
        recorded[absent] = position
    with pytest.raises(WindowError, match='missing from trace'):
        grooming_context(out, manifest, {absent}, recorded)


def test_synthetic_transport_outcome_is_ignored_by_both_window_hints_and_hint_sources(tmp_path):
    """R2 I4: only direct player-hint/2 outcomes supply hints or hint_sources."""
    from harness.curator.window import hint_sources, window_hints

    out = tmp_path / 'trace'
    actor = out / 's1' / 'actor-1'
    actor.mkdir(parents=True)
    frame = 'a' * 32 + '-1'
    (actor / 'tools.jsonl').write_text(json.dumps(dict(
        tool='player_hint',
        arguments=dict(text='synthetic', source_ids=[frame], about=[], kind='lesson'),
        outcome=dict(schema='player-transport/1', status='completed', operation_id='op-1'),
    )) + '\n', encoding='utf-8')
    manifest = dict(sessions=[dict(directory='s1', actors=[dict(directory='actor-1')])])
    assert window_hints(out, manifest) == []
    assert hint_sources(out, manifest, {frame: dict(frame=frame)}) == []
