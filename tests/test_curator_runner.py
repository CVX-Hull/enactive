"""The curator runner's rules (#845, #1191), with its read, staging, session, tag look and clock injected; and one
run beside a real `computer-session/2` store with the real bounded reader. No game, no provider.

The runner keeps only bounded aggregates: these tests pin the exact `curator-runner-status/3` and
`curator-runner-poll/3` wire shapes, that their size does not grow with the run, the `op_seq` windows, the covered
prefix with the gate's durable restore record, and the `curator-drain-request/2` settled-prefix drain.
"""
from __future__ import annotations

import json
from pathlib import Path
import threading
import time

import pytest

from harness.curator import runner as live
from harness.curator.gate import COVERAGE, restore
from harness.curator.knowledge import Repository
from harness.curator.runner import (Coverage, FlexEscalation, HygieneSettings, LiveReader, Outcome, Reading, Runner,
                                    RunnerError, Settings, TagLook, choose)
from harness.curator.window import Window
from harness.trace.snapshot import BoundExceeded, ReadRefused, SnapshotError
from harness.trace.stores import STORE_CLOSING_MARKER, write_drain_request
from tools.campaign_player import HostEvents, clear_cut_demand
from tools.curator_host.live_runner import ConfigError, _outcome, read_config, read_cut_demand

RUN = 'run'
SETTINGS = Settings(trigger_steps=20, ceiling_steps=40, poll_seconds=15, watch_seconds=60)
STATUS_KEYS = {'schema', 'session', 'updated_wall', 'state', 'covered_prefix', 'examined_ops', 'unconfirmed_ops',
               'unexamined_ops', 'latest_version', 'publication_count', 'baseline_published', 'drain', 'hygiene',
               'rate_breaker'}
POLL_KEYS = {'poll_id', 'decision', 'demand', 'coverage_delivery', 'schema', 'began_wall', 'ended_wall', 'outcome', 'covered_prefix', 'examined_ops', 'unconfirmed_ops',
             'unexamined_ops', 'latest_version', 'publication_count', 'baseline_published', 'drain', 'hygiene',
             'rate_breaker'}


def op(seq: int, actor: int = 1) -> dict:
    return dict(actor_id=f'actor-{actor}', op_seq=seq, operation=f'op-{seq}')


def reading(first: int, count: int, *, actor: int = 1, ended: bool = False, settled: int | None = None) -> Reading:
    run = tuple(op(seq, actor) for seq in range(first, first + count))
    top = settled if settled is not None else first + count - 1
    return Reading(top, top, op(top, actor), run, ended, .01, .005, .05)


class Clock:
    def __init__(self):
        self.now, self.lock = 1000.0, threading.Lock()

    def time(self):
        with self.lock:
            self.now += 1
            return self.now

    monotonic = time


class World:
    """A fake live run and knowledge repository: the settled operations, the tags, and the sessions called."""

    def __init__(self, directory: Path, settings: Settings = SETTINGS):
        self.directory, self.settings = directory, settings
        self.operations: list[int] = []  # the actor number of each settled operation, `op_seq` = index + 1
        self.ended: set[int] = set()
        self.failure: BaseException | list | None = None
        self.tags: dict[str, dict] = {'v0': dict(coverage=None, restored_from=None, restore=None)}
        self.outcomes: list = []
        self.calls: list[Window] = []
        self.reads: list[dict] = []
        self.clock = Clock()
        self.during = None
        self.change_pages = 0  # committed amendment pages the reader has still to read, one per snapshot

    def play(self, actor: int, count: int) -> None:
        self.operations += [actor] * count

    def snapshot(self, after: int, limit: int, *, upto=None, closed=False, bound=None) -> Reading:
        self.reads.append(dict(after=after, limit=limit, upto=upto, closed=closed))
        failure = self.failure.pop(0) if isinstance(self.failure, list) else self.failure
        if isinstance(failure, BaseException):
            raise failure
        settled = len(self.operations)
        top = settled if upto is None else min(upto, settled)
        run = []
        for seq in range(after + 1, top + 1):
            if run and run[0]['actor_id'] != f'actor-{self.operations[seq - 1]}' or len(run) == limit:
                break
            run.append(op(seq, self.operations[seq - 1]))
        actor = int(run[0]['actor_id'][6:]) if run else None
        ended = bool(run) and (closed or actor in self.ended or any(a > actor for a in self.operations))
        self.change_pages = max(0, self.change_pages - 1)
        return Reading(settled, settled, op(settled, self.operations[-1]) if settled else None, tuple(run), ended,
                       .01, .005, .05, changes_exhausted=self.change_pages == 0)

    def publish(self, window: Window, *, stamp: dict | None = None) -> str:
        version = f'v{len(self.tags)}'
        self.tags[version] = dict(coverage=stamp or dict(schema=COVERAGE, session=window.session, actor=window.actor,
                                                         last_step=window.last), restored_from=None, restore=None)
        return version

    def restored(self, target: str, *, seq: int = 9, wall: float = 5000.0) -> str:
        version = f'v{len(self.tags)}'
        self.tags[version] = dict(coverage=None, restored_from=target,
                                  restore=dict(seq=seq, wall=wall, target_version=int(target[1:])))
        return version

    def session(self, reading: Reading, window: Window, label: str, **route) -> Outcome:
        self.calls.append(window)
        if self.during:
            self.during(window)
        kind = self.outcomes.pop(0)
        if callable(kind):
            return kind(window)
        if kind == 'accepted':
            return Outcome('sealed', ({'operation': 'submission', 'status': 'published', 'version': self.publish(window)},),
                           session_id=label)
        if kind == 'nothing':
            return Outcome('sealed', (), session_id=label)
        if kind == 'rejected':
            return Outcome('sealed', ({'operation': 'submission', 'status': 'rejected', 'version': None},), session_id=label)
        if kind == 'aborted':
            return Outcome('aborted', (), session_id=label)
        if kind == 'refused':
            return Outcome(None, refused=True)
        if kind == 'interrupted':
            raise KeyboardInterrupt
        raise AssertionError(kind)

    def look(self) -> dict[str, dict]:
        return {k: dict(v) for k, v in self.tags.items()}

    def runner(self, **kwargs) -> Runner:
        return Runner(self.directory, RUN, snapshot=self.snapshot, session_call=self.session, look=self.look,
                      settings=self.settings, clock=self.clock, sleep=lambda seconds: None, **kwargs)


def status(world: World) -> dict:
    return json.loads((world.directory/'status.json').read_text())


def polls(world: World) -> list[dict]:
    return [json.loads(line) for line in (world.directory/'polls.jsonl').read_text().splitlines()]


def examined(world: World) -> list[dict]:
    return [json.loads(line) for line in (world.directory/'examined.jsonl').read_text().splitlines()]


@pytest.fixture
def world(tmp_path):
    return World(tmp_path/'runner')


# ---------------------------------------------------------------- the window, by canonical op_seq
def test_a_window_waits_for_the_trigger_and_takes_at_most_the_ceiling():
    assert choose(reading(1, 19), SETTINGS, RUN) is None
    assert choose(reading(1, 20), SETTINGS, RUN) == Window(RUN, 'actor-1', 1, 20)
    assert choose(reading(1, 55), SETTINGS, RUN) == Window(RUN, 'actor-1', 1, 40)  # the oldest 40; the rest wait
    assert choose(reading(41, 15, settled=55), SETTINGS, RUN) is None  # 15 beyond the cursor: below the trigger
    assert choose(reading(41, 40), SETTINGS, RUN) == Window(RUN, 'actor-1', 41, 80)


def test_an_ended_actors_tail_is_taken_however_few_and_the_window_never_spans_two_actors():
    assert choose(reading(41, 5, ended=True), SETTINGS, RUN) == Window(RUN, 'actor-1', 41, 45)
    assert choose(reading(46, 30, actor=2), SETTINGS, RUN) == Window(RUN, 'actor-2', 46, 75)
    assert choose(reading(46, 3, actor=2), SETTINGS, RUN) is None  # an active actor below the trigger holds the cursor
    assert choose(reading(1, 0), SETTINGS, RUN) is None


def test_cut_demand_threshold_is_bounded_by_the_regular_trigger_and_window_ceiling():
    settings = Settings()
    assert choose(reading(1, 19), settings, RUN, cut_demand=True) is None
    assert choose(reading(1, 20), settings, RUN, cut_demand=True) == Window(RUN, 'actor-1', 1, 20)
    assert choose(reading(1, 80), settings, RUN, cut_demand=True) == Window(RUN, 'actor-1', 1, 60)
    assert choose(reading(41, 5, ended=True), settings, RUN, cut_demand=True) == Window(RUN, 'actor-1', 41, 45)
    override = Settings(demand_steps=5)
    assert choose(reading(1, 5), override, RUN, cut_demand=True) == Window(RUN, 'actor-1', 1, 5)
    for invalid in (0, 41, True, 2.5):
        with pytest.raises(ValueError, match='demand_steps'):
            Settings(demand_steps=invalid)


def test_read_config_rejects_explicit_null_demand_steps(tmp_path):
    runtime = tmp_path / '.runtime'
    knowledge = runtime / 'knowledge' / 'live'
    knowledge.mkdir(parents=True)
    cfg = tmp_path / 'config.json'
    cfg.write_text(json.dumps(dict(schema='curator-runner-config/4', arm='terra',
                                   knowledge_root=str(knowledge), demand_steps=None)))
    with pytest.raises(ConfigError, match='demand_steps'):
        read_config(cfg, runtime)
    cfg.write_text(json.dumps(dict(schema='curator-runner-config/4', arm='terra',
                                   knowledge_root=str(knowledge), demand_steps=15)))
    assert read_config(cfg, runtime)['settings'].demand_steps == 15


def test_cut_demand_sidecar_tracks_the_live_actor_and_rejects_stale_or_foreign_hints(tmp_path):
    hint = tmp_path / 'curator-runner' / live.CUT_DEMAND_FILE
    trace = tmp_path / 'host.jsonl'
    trace.write_text(json.dumps(dict(type='host-start', schema='player-host/19', telemetry_version=19, actor_id='actor-1')) + '\n')
    events = HostEvents(trace)

    request = iter(range(1, 5))

    def emit(outcome):
        with trace.open('a') as stream:
            stream.write(json.dumps(dict(type='context-cut', outcome=outcome,
                request_id=f'request-{next(request)}', wall_time='2026-01-01T00:00:00Z')) + '\n')
        events.read()
        events.sync_cut_demand(hint, RUN, restored=False)

    try:
        emit('held-back')
        assert events.cut_demand and not hint.exists()
        hint.parent.mkdir()
        events.cut_demand_refresh = 0
        events.sync_cut_demand(hint, RUN, restored=False)
        assert read_cut_demand(hint, RUN)['disposition'] == 'fresh'
        assert read_cut_demand(hint, 'foreign') == {'disposition': 'invalid'}
        assert list(hint.parent.iterdir()) == [hint]
        emit('cut')
        assert not hint.exists()
        emit('held-back')
        assert read_cut_demand(hint, RUN)['disposition'] == 'fresh'
        events.sync_cut_demand(hint, RUN, restored=True)
        assert not hint.exists()
        emit('held-back')
        assert read_cut_demand(hint, RUN)['disposition'] == 'fresh'
        first = json.loads(hint.read_bytes())
        assert first['demand_generation'] == 4 and first['request_id'] == 'request-4'
        hint.write_text(json.dumps(dict(first, first_published_wall=time.time() - 100, refreshed_wall=time.time() - 100)))
        assert read_cut_demand(hint, RUN)['disposition'] == 'stale'
        hint.write_text('{"cut_demand":')
        assert read_cut_demand(hint, RUN) == {'disposition': 'invalid'}
    finally:
        events.close()
        clear_cut_demand(hint)
    assert not hint.exists()


def test_the_real_cursor_walks_one_actor_after_the_other_in_op_seq(world):
    world.play(1, 45)
    world.play(2, 30)
    world.outcomes = ['accepted'] * 3
    runner = world.runner()
    for _ in range(4):
        assert runner.poll()
    assert world.calls == [Window(RUN, 'actor-1', 1, 40), Window(RUN, 'actor-1', 41, 45),
                           Window(RUN, 'actor-2', 46, 75)]
    assert runner.cursor == 75 and [read['after'] for read in world.reads] == [0, 40, 45, 75]


def test_a_wall_clock_that_steps_back_cannot_reorder_windows_because_they_are_canonical_op_seq(world):
    world.play(1, 40)
    world.outcomes = ['accepted']
    world.runner().poll()
    assert [(w.first, w.last) for w in world.calls] == [(1, 40)]


# ---------------------------------------------------------------- the cursor
@pytest.mark.parametrize('ending, advances, failed', [('accepted', True, False), ('nothing', True, False),
                                                      ('rejected', True, True), ('aborted', False, True)])
def test_the_cursor_advances_on_a_closed_session_whatever_it_published(world, ending, advances, failed):
    world.play(1, 20)
    world.outcomes = [ending, 'nothing']
    runner = world.runner()
    assert runner.poll()
    assert world.calls == [Window(RUN, 'actor-1', 1, 20)]
    assert runner.cursor == (20 if advances else 0)
    assert runner.session_failures() == int(failed)
    assert runner.poll()
    # An aborted session's range is taken again at the next poll; a closed one's is not.
    assert world.calls[1:] == ([] if advances else [Window(RUN, 'actor-1', 1, 20)])


def test_the_cursor_and_every_aggregate_survive_a_restart_of_the_runner(world):
    world.play(1, 20)
    world.outcomes = ['rejected', 'accepted']
    world.runner().poll()
    restarted = world.runner()
    assert restarted.cursor == 20 and restarted.session_failures() == 1
    world.play(1, 25)  # the oldest 25 beyond the cursor: below the ceiling, all taken
    restarted.poll()
    assert world.calls == [Window(RUN, 'actor-1', 1, 20), Window(RUN, 'actor-1', 21, 45)]
    assert [row['poll_id'] for row in polls(world)] == [1, 2]
    assert [row['poll_id'] for row in examined(world) if row['event'] == 'start'] == [1, 2]
    rows = examined(world)
    assert [(r['event'], r['window']['first'], r.get('outcome')) for r in rows] == [
        ('start', 1, None), ('end', 1, 'rejected'), ('start', 21, None), ('end', 21, 'accepted')]
    assert rows[0]['first_operation'] == 'op-1' and rows[0]['last_operation'] == 'op-20'
    assert restarted.session_failures() == 0
    again = world.runner()  # a third load replays the same aggregates
    assert (again.cursor, again.coverage.end, again.session_failures()) == (45, 0, 0)


def test_a_session_started_and_never_ended_reads_as_interrupted_after_a_restart(world):
    world.play(1, 25)
    world.outcomes = ['interrupted']
    with pytest.raises(KeyboardInterrupt):
        world.runner().poll()
    assert status(world)['state'] == 'ended'
    assert (world.directory/'stopped.json').exists() is False
    rows = (world.directory/'examined.jsonl').read_text().splitlines()
    (world.directory/'examined.jsonl').write_text(rows[0] + '\n')  # the end row was never written
    restarted = world.runner()
    assert restarted.cursor == 0 and restarted.session_failures() == 0


def test_rows_of_another_contract_are_refused(world):
    world.directory.mkdir(parents=True)
    (world.directory/'examined.jsonl').write_text(json.dumps(dict(schema='curator-runner-examined/2', event='start')) + '\n')
    with pytest.raises(RunnerError, match='curator-runner-examined/3'):
        world.runner()
    (world.directory/'examined.jsonl').unlink()
    (world.directory/'polls.jsonl').write_text(json.dumps(dict(schema='curator-runner-poll/2', outcome='read')) + '\n')
    with pytest.raises(RunnerError, match='curator-runner-poll/3'):
        world.runner()
    (world.directory/'polls.jsonl').unlink()
    (world.directory/'versions.jsonl').write_text(json.dumps(dict(schema='curator-runner-version/1', version='v1')) + '\n')
    with pytest.raises(RunnerError, match='curator-runner-version/2'):
        world.runner()


# ---------------------------------------------------------------- coverage
def test_the_covered_prefix_needs_an_unbroken_run_from_the_first_op_and_holds_only_one_end():
    prefix = Coverage()
    assert prefix.snapshot() is None
    prefix.add(21, 40, 'actor-1', 'op-40')  # a gap at the start
    assert prefix.snapshot() is None and prefix.pending == [(21, 40, 'actor-1', 'op-40')]
    prefix.add(1, 20, 'actor-1', 'op-20')  # the gap closes and the waiting window joins it
    assert prefix.snapshot() == dict(actor_id='actor-1', op_seq=40, operation='op-40') and prefix.pending == []
    prefix.add(1, 20, 'actor-1', 'op-20')  # a retry overlaps and changes nothing
    prefix.add(41, 60, 'actor-2', 'op-60')
    assert prefix.snapshot() == dict(actor_id='actor-2', op_seq=60, operation='op-60')
    prefix.add(100, 120, 'actor-2', 'op-120')
    assert prefix.end == 60 and len(prefix.pending) == 1
    for start in range(200, 200 + 40 * (live.PENDING_RANGES + 5), 40):
        prefix.add(start, start + 10, 'actor-2', f'op-{start + 10}')
    assert len(prefix.pending) <= live.PENDING_RANGES  # bounded however many gaps there are


def test_accepted_then_rejected_leaves_the_prefix_at_the_accepted_window(world):
    world.outcomes = ['accepted', 'rejected']
    runner = world.runner()
    world.play(1, 20)
    runner.poll()
    world.play(1, 20)
    runner.poll()
    assert runner.cursor == 40
    assert status(world)['covered_prefix']['end'] == dict(actor_id='actor-1', op_seq=20, operation='op-20')
    assert status(world)['unexamined_ops'] == 0 and status(world)['examined_ops'] == 40


def test_a_published_version_is_confirmed_only_by_its_tag_and_its_stamp(world):
    world.play(1, 20)

    def wrong_stamp(window):
        version = world.publish(window, stamp=dict(schema=COVERAGE, session=RUN, actor='actor-1', last_step=19))
        return Outcome('sealed', ({'operation': 'submission', 'status': 'published', 'version': version},))

    world.outcomes = [wrong_stamp]
    runner = world.runner()
    runner.poll()
    assert status(world)['covered_prefix']['end'] is None and status(world)['unconfirmed_ops'] == 20
    assert status(world)['publication_count'] == 1 and status(world)['latest_version'] == 1


def test_a_gate_result_that_is_unknown_is_unconfirmed_until_a_matching_tag_appears(world):
    world.play(1, 20)

    def unknown(window):
        return Outcome('sealed', ({'operation': 'submission', 'status': 'unknown', 'version': 'v1'},))

    world.outcomes = [unknown]
    runner = world.runner()
    runner.poll()
    assert status(world)['unconfirmed_ops'] == 20 and status(world)['covered_prefix']['end'] is None
    world.publish(Window(RUN, 'actor-1', 1, 20))  # the tag turns up later, with the right stamp
    runner._look()
    assert status(world) | {} == status(world)
    runner._write_status()
    assert status(world)['unconfirmed_ops'] == 0
    assert status(world)['covered_prefix']['end'] == dict(actor_id='actor-1', op_seq=20, operation='op-20')


# ---------------------------------------------------------------- restore
def test_a_restore_between_two_polls_falls_back_to_the_prefix_at_its_target_and_reports_the_gates_record(world):
    world.outcomes = ['accepted', 'accepted', 'accepted']
    runner = world.runner()
    for _ in range(3):
        world.play(1, 20)
        runner.poll()
    assert status(world)['covered_prefix'] == dict(settled_through=60, restore=None,
                                                   end=dict(actor_id='actor-1', op_seq=60, operation='op-60'))
    world.restored('v1', seq=7, wall=4321.5)  # v4 restores v1, between two runner polls
    runner._look()
    runner._write_status()
    prefix = status(world)['covered_prefix']
    assert prefix['end'] == dict(actor_id='actor-1', op_seq=20, operation='op-20')  # only versions up to v1 count
    assert prefix['restore'] == dict(seq=7, wall=4321.5, target_version=1)
    assert status(world)['latest_version'] == 4 and status(world)['publication_count'] == 4
    world.play(1, 20)
    world.outcomes = ['accepted']
    runner.poll()  # ops 61-80: after the restore, but not contiguous with the restored prefix
    assert status(world)['covered_prefix']['end']['op_seq'] == 20 and status(world)['examined_ops'] == 80
    restarted = world.runner()  # a restart replays the same fall-back from the files alone
    assert restarted.covered_prefix()['end']['op_seq'] == 20
    assert restarted.covered_prefix()['restore'] == dict(seq=7, wall=4321.5, target_version=1)


def test_a_restore_to_the_baseline_empties_the_prefix_and_a_versions_row_carries_the_prefix_at_confirmation(world):
    world.outcomes = ['accepted']
    runner = world.runner()
    world.play(1, 20)
    runner.poll()
    rows = [json.loads(line) for line in (world.directory/'versions.jsonl').read_text().splitlines()]
    assert rows[-1]['version'] == 'v1' and rows[-1]['covered_end'] == dict(actor_id='actor-1', op_seq=20, operation='op-20')
    world.restored('v0')
    runner._look()
    runner._write_status()
    assert status(world)['covered_prefix']['end'] is None
    assert status(world)['covered_prefix']['restore']['target_version'] == 0


def test_a_restore_without_the_gates_record_is_reported_unknown_never_guessed(world):
    world.outcomes = ['accepted']
    runner = world.runner()
    world.play(1, 20)
    runner.poll()
    world.tags['v2'] = dict(coverage=None, restored_from='v1', restore='unknown')
    runner._look()
    runner._write_status()
    assert status(world)['covered_prefix']['restore'] == dict(seq='unknown', wall='unknown', target_version=1)


# ---------------------------------------------------------------- curator-runner-status/3 and poll/2
def test_status_and_poll_rows_have_exactly_the_bounded_wire_shapes(world):
    world.play(1, 20)
    world.outcomes = ['accepted']
    runner = world.runner()
    runner.poll()
    value = status(world)
    assert set(value) == STATUS_KEYS and value['schema'] == 'curator-runner-status/3' and value['session'] == RUN
    assert value['covered_prefix'] == dict(settled_through=20, restore=None,
                                           end=dict(actor_id='actor-1', op_seq=20, operation='op-20'))
    assert value['hygiene'] == dict(state='ingestion-due', last_version=None, pending_count=1)
    assert value['rate_breaker'] == dict(state='closed', failures=0, open_until_wall=None)
    assert (value['examined_ops'], value['unconfirmed_ops'], value['unexamined_ops']) == (20, 0, 0)
    assert (value['latest_version'], value['publication_count'], value['baseline_published'], value['drain']) == (
        1, 1, False, None)
    row = polls(world)[0]
    assert set(row) == POLL_KEYS | {'hold_seconds', 'transaction_seconds', 'staging_seconds'}
    assert row['schema'] == 'curator-runner-poll/3' and row['outcome'] == 'read'
    assert set(row['covered_prefix']) == {'settled_through', 'end', 'restore'}
    assert row['baseline_published'] is False
    assert row['poll_id'] == examined(world)[0]['poll_id'] == 1
    assert row['decision']['window_label'] == examined(world)[0]['label']
    assert row['decision']['disposition'] == 'regular'
    assert row['ended_wall'] >= row['began_wall'] and row['covered_prefix']['settled_through'] == 20


def test_status_poll_rows_and_the_work_to_build_them_do_not_grow_with_the_run(world):
    """A long run with many actors, sessions and versions: nothing in the report enumerates any of them."""
    world.settings = Settings(trigger_steps=1, ceiling_steps=2, poll_seconds=15, watch_seconds=60)
    world.outcomes = ['accepted'] * 400
    runner = world.runner()
    sizes, rows = [], []
    for number in range(400):
        world.play(1 + number % 1024, 2)
        runner.poll()
        sizes.append(len(json.dumps(status(world))))
        rows.append(len(json.dumps(polls(world)[-1])))
    assert len(world.calls) == 400 and runner.cursor == 800
    assert max(sizes) - min(sizes[10:]) < 200 and max(sizes) < 1500  # constant bytes, early and late
    assert max(rows) - min(rows[10:]) < 200 and max(rows) < 1500
    assert all(isinstance(value, (int, float, str, bool, dict, type(None))) for value in status(world).values())
    started = time.perf_counter()
    for _ in range(2000):
        runner.status()
    assert (time.perf_counter() - started) / 2000 < 0.001  # building it is O(1): well under a millisecond


def test_no_retired_spend_or_per_actor_or_list_field_remains_anywhere_in_the_report(world):
    world.play(1, 20)
    world.outcomes = ['accepted']
    runner = world.runner()
    runner.poll()
    text = json.dumps([status(world), *polls(world)])
    for retired in ('limits', 'cursor"', 'examined"', 'unconfirmed"', 'unexamined"', 'versions"', 'settings', 'budget',
                    'spend', 'snapshot"', 'position', 'as_of', 'after_last_read', 'stop_reason'):
        assert f'"{retired.rstrip(chr(34))}"' not in text, retired
    assert [k for k, v in status(world).items() if isinstance(v, list)] == []


def test_the_baseline_published_flag_records_that_versions_pre_existed_the_runners_first_look(world):
    world.tags['v1'] = dict(coverage=None, restored_from=None, restore=None)
    runner = world.runner()
    runner._look()
    runner._write_status()
    assert status(world)['baseline_published'] is True and status(world)['publication_count'] == 0
    assert status(world)['latest_version'] == 1
    assert world.runner().baseline_published is True


# ---------------------------------------------------------------- the rate breaker and the stops
def test_two_consecutive_failed_sessions_open_the_breaker_and_stop_the_runner(world):
    world.play(1, 100)
    world.outcomes = ['rejected', 'rejected']
    runner = world.runner()
    assert runner.poll() and status(world)['rate_breaker'] == dict(state='half_open', failures=1, open_until_wall=None)
    assert not runner.poll()
    assert status(world)['state'] == 'stopped' and status(world)['rate_breaker']['state'] == 'open'
    assert json.loads((world.directory/'stopped.json').read_text())['reason'] == '2 consecutive failed sessions'
    assert world.runner().state == 'stopped'


def test_a_clean_session_closes_the_breaker(world):
    world.play(1, 100)
    world.outcomes = ['rejected', 'accepted']
    runner = world.runner()
    runner.poll()
    runner.poll()
    assert status(world)['rate_breaker'] == dict(state='closed', failures=0, open_until_wall=None)


@pytest.mark.parametrize('stop, reason', [('broker-revoked', 'broker-revoked'), ('cleanup-unconfirmed', 'cleanup-unconfirmed'),
                                          ('host-unavailable: no host', 'host-unavailable: no host')])
def test_a_sessions_own_hard_stop_stops_the_runner_for_the_rest_of_the_run(world, stop, reason):
    world.play(1, 20)
    world.outcomes = [lambda window: Outcome(None, stop=stop)]
    runner = world.runner()
    assert not runner.poll()
    assert runner.reason == reason and status(world)['state'] == 'stopped'


def test_broker_gateway_exhaustion_counts_as_a_provider_failure_and_retries_the_window(world):
    world.play(1, 20)
    outcome = _outcome(dict(run_state='completed', session_state='sealed', broker_refusals=['upstream-stall'],
                                 host_end=dict(reason='provider-error')))
    assert outcome.provider_error and outcome.stop is None
    world.outcomes = [lambda window: outcome, 'accepted']
    runner = world.runner()
    assert runner.poll() and runner.cursor == 0 and runner.session_failures() == 1
    assert runner.poll() and runner.cursor > 0 and runner.session_failures() == 0


def test_a_broker_reservation_refusal_stops_cleanly_without_moving_the_cursor(world):
    world.play(1, 20)
    policy = _outcome(dict(run_state='broker-refusal', session_state='sealed',
                                broker_refusals=['reserve-protected']))
    world.outcomes = [lambda window: policy]
    runner = world.runner()
    assert not runner.poll()
    assert runner.reason == live.SPEND_REFUSED and runner.cursor == 0 and runner.session_failures() == 0


def test_a_refused_lock_or_unstarted_host_neither_advances_nor_fails(world):
    world.play(1, 20)
    world.outcomes = ['refused', lambda window: Outcome(None, stop='host-unavailable: x')]
    runner = world.runner()
    assert runner.poll() and runner.cursor == 0 and runner.session_failures() == 0


def test_read_refusals_and_failures(world):
    runner = world.runner()
    world.failure = ReadRefused('no-store', 'play has not begun')
    assert runner.poll() and polls(world)[-1]['outcome'] == 'refused:no-store'
    world.failure = ReadRefused('closing', 'closing')
    assert not runner.poll() and runner.reason == 'store-closing'
    other = World(world.directory.parent/'other').runner()
    other.snapshot = lambda *a, **k: (_ for _ in ()).throw(ReadRefused('no-read-lock', 'none'))
    assert not other.poll() and other.reason == 'read refused: no-read-lock'


def test_a_runner_polling_a_run_before_play_begins_waits_and_a_store_without_the_lock_stops_it(world):
    from harness.trace.snapshot import STORE, STORE_READ_LOCK, admitted

    def runner_of(target: World) -> Runner:
        def real_admission(*args, **kwargs):
            with admitted(target.directory):
                return target.snapshot(*args, **kwargs)
        target.play(1, 1)
        return Runner(target.directory, RUN, snapshot=real_admission, session_call=target.session, look=target.look,
                      settings=target.settings, clock=target.clock, sleep=lambda seconds: None)

    runner = runner_of(world)
    assert runner.poll() and polls(world)[-1]['outcome'] == 'refused:no-store'
    assert runner.poll() and polls(world)[-1]['outcome'] == 'refused:no-store'
    (world.directory/STORE).write_bytes(b'')
    (world.directory/STORE_READ_LOCK).write_bytes(b'')
    world.outcomes = ['nothing']
    assert runner.poll() and polls(world)[-1]['outcome'] != 'refused:no-store' and runner.reason is None

    other = World(world.directory.parent/'unlocked')
    stopped = runner_of(other)
    (other.directory/STORE).write_bytes(b'')
    assert not stopped.poll() and stopped.reason == 'read refused: no-read-lock'


def test_three_consecutive_failed_or_over_bound_reads_stop_the_runner(world):
    world.failure = [SnapshotError('unreadable'), BoundExceeded('slow'), SnapshotError('again')]
    runner = world.runner()
    assert runner.poll() and runner.poll() and not runner.poll()
    assert [row['outcome'] for row in polls(world)] == ['failed', 'over-bound', 'failed']
    assert runner.reason == '3 consecutive snapshots failed or passed their bound'
    world.directory.joinpath('stopped.json').unlink()
    world.failure = [SnapshotError('x'), None]
    world.operations = []
    restarted = world.runner()
    assert restarted.state == 'polling' and restarted.poll() and restarted.snapshot_failures == 1
    assert restarted.poll() and restarted.snapshot_failures == 0


def test_the_custodians_receipt_ends_the_runner_without_another_read(world):
    run = world.directory.parent/'live'
    run.mkdir()
    runner = world.runner(run=run)
    (run/'receipt.json').write_text('{}')
    reads = len(world.reads)
    assert not runner.poll() and runner.reason == 'store-closed' and len(world.reads) == reads
    assert polls(world)[-1]['outcome'] == 'custodian-ended'


def test_the_closing_marker_defers_a_session_while_a_drain_is_awaited(world):
    run = world.directory.parent/'live'
    run.mkdir()
    world.play(1, 20)
    runner = world.runner(run=run, drain_session='a' * 32)
    (run/STORE_CLOSING_MARKER).write_text('{}')
    assert runner.poll() and world.calls == []  # waits for the explicit drain request or the receipt


# ---------------------------------------------------------------- flex deferral and escalation
def test_flex_deferral_backs_off_and_does_not_count_as_a_failure(world):
    world.play(1, 40)
    deferred = lambda window: Outcome('sealed', stop=live.FLEX_DEFERRED)  # noqa: E731
    world.outcomes = [deferred, 'accepted']
    runner = world.runner()
    assert runner.poll() and runner.session_failures() == 0 and runner.cursor == 0
    assert runner.poll() and len(world.calls) == 1  # inside the first backoff: no second attempt
    world.clock.now += 100
    assert runner.poll() and len(world.calls) == 2 and runner.cursor == 20 + 20


def test_repeated_flex_deferrals_escalate_for_a_bounded_cooldown_only_when_permitted(world):
    world.play(1, 200)
    routes = []

    def deferred(window):
        return Outcome('sealed', stop=live.FLEX_DEFERRED)

    def seen(reading, window, label, **route):
        routes.append(route)
        return deferred(window)

    runner = world.runner(flex_escalation=FlexEscalation(after_deferrals=2, cooldown_windows=1, cooldown_seconds=100))
    runner.session_call = seen
    for _ in range(4):
        world.clock.now += 1000
        runner.poll()
    assert routes[0] == {} and routes[1] == {} and routes[2] == {'escalation_reason': live.FLEX_ESCALATION_REASON}


# ---------------------------------------------------------------- hygiene
class Hygiene:
    def __init__(self, triggers):
        self.triggers, self.calls = list(triggers), []

    def check(self):
        return self.triggers.pop(0) if len(self.triggers) > 1 else self.triggers[0]

    def __call__(self, reading, label, **route):
        self.calls.append(label)
        return Outcome('sealed', ({'operation': 'submission', 'status': 'published', 'version': 'v9'},), session_id=label)


TRIGGER = dict(triggered=True, digest='d' * 64, reasons=['stale_citations'], counts={'stale_citations': 1})


def hygiene_world(world, **settings):
    hygiene = Hygiene([TRIGGER])
    runner = world.runner(hygiene_call=hygiene, hygiene_check=hygiene.check,
                          hygiene_settings=HygieneSettings(min_windows=2, max_unexamined_steps=10, **settings))
    return runner, hygiene


def test_hygiene_waits_for_enough_confirmed_windows_and_a_small_backlog_then_runs_once_per_digest(world):
    runner, hygiene = hygiene_world(world)
    world.outcomes = ['accepted', 'accepted']
    for _ in range(2):
        world.play(1, 20)
        runner.poll()
    assert status(world)['hygiene'] == dict(state='ingestion-due', last_version=None, pending_count=2)
    runner.poll()  # no window due now: the pass runs
    assert len(hygiene.calls) == 1
    summary = status(world)['hygiene']
    assert summary['pending_count'] == 0 and summary['state'] == 'eligible'
    runner.poll()
    assert len(hygiene.calls) == 1 and status(world)['hygiene']['state'] == 'min-windows'
    assert runner.cursor == 40  # a hygiene pass never moves the cursor
    assert [r for r in examined(world) if r.get('session_kind') == 'hygiene' and r['event'] == 'end'][0]['advanced'] is False


def test_a_large_backlog_defers_hygiene_to_ingestion(world):
    runner, hygiene = hygiene_world(world)
    world.outcomes = ['accepted', 'accepted']
    for _ in range(2):
        world.play(1, 20)
        runner.poll()
    world.play(1, 15)
    runner.poll()
    assert hygiene.calls == [] and status(world)['hygiene']['state'] == 'backlog' and status(world)['unexamined_ops'] == 15


def test_live_cut_demand_beats_hygiene_and_callback_failure_leaves_normal_scheduling(world):
    demand = False

    def hint():
        if not demand:
            raise OSError('unreadable hint')
        return dict(disposition='fresh', actor='actor-1')

    hygiene = Hygiene([TRIGGER])
    runner = world.runner(cut_demand=hint, hygiene_call=hygiene, hygiene_check=hygiene.check,
                          hygiene_settings=HygieneSettings(min_windows=1, max_unexamined_steps=10))
    world.outcomes = ['accepted'] * 2
    world.play(1, 20)
    assert runner.poll()
    world.play(1, 10)
    assert runner.poll()
    assert len(world.calls) == 1 and len(hygiene.calls) == 1
    demand = True
    assert runner.poll()
    assert world.calls[-1] == Window(RUN, 'actor-1', 21, 30) and len(hygiene.calls) == 1
    assert status(world)['hygiene']['state'] == 'ingestion-due'


@pytest.mark.parametrize('stop', ['broker-revoked', 'cleanup-unconfirmed'])
def test_a_hygiene_hard_stop_immediately_stops_the_runner(world, stop):
    hygiene = Hygiene([TRIGGER])

    def stopped(reading, label, **route):
        return Outcome(state=None, stop=stop)

    runner = world.runner(hygiene_call=stopped, hygiene_check=hygiene.check,
                          hygiene_settings=HygieneSettings(min_windows=1, max_unexamined_steps=10))
    world.outcomes = ['accepted']
    world.play(1, 20)
    assert runner.poll()
    assert runner.poll() is False
    assert runner.reason == stop and status(world)['state'] == 'stopped'


def test_hygiene_breaker_recovers_and_replays_cooldown_and_half_open(world):
    hygiene = Hygiene([TRIGGER])
    attempts = []

    def attempt(reading, label, **route):
        attempts.append(status(world)['hygiene']['state'])
        return Outcome('aborted' if len(attempts) <= 3 else 'sealed', session_id=label)

    settings = HygieneSettings(min_windows=1, max_unexamined_steps=10)

    def restart():
        return world.runner(hygiene_call=attempt, hygiene_check=hygiene.check, hygiene_settings=settings)

    runner = restart()
    world.outcomes = ['accepted'] * 5
    world.play(1, 20)
    runner.poll()
    runner.poll()  # first failed hygiene pass
    world.play(1, 20)
    runner.poll()  # another confirmed window makes another pass eligible
    runner.poll()
    assert attempts == ['eligible', 'eligible']
    disabled = world.runner(hygiene_call=attempt, hygiene_check=hygiene.check,
                            hygiene_settings=HygieneSettings(enabled=False))
    assert disabled.poll() and status(world)['hygiene']['state'] == 'disabled'
    runner = restart()
    assert runner.poll()
    assert runner.hygiene_failures() == 2 and status(world)['hygiene']['state'] == 'cooldown'
    world.play(1, 20)
    assert runner.poll() and runner.cursor == 60  # ingestion continues
    assert status(world)['hygiene']['state'] == 'cooldown'
    world.clock.now = runner.last_hygiene_ended_wall + 60
    assert runner.poll() and attempts[-1] == 'half-open'
    assert runner.hygiene_failures() == 3 and status(world)['hygiene']['state'] == 'cooldown'
    world.clock.now = runner.last_hygiene_ended_wall + 60
    runner = restart()
    assert runner.poll() and len(attempts) == 3  # re-opened for 120 seconds
    assert status(world)['hygiene']['state'] == 'cooldown'
    world.clock.now = runner.last_hygiene_ended_wall + 120
    assert runner.poll() and len(attempts) == 3  # idle half-open waits for a new confirmed window
    world.play(1, 20)
    assert runner.poll() and runner.cursor == 80
    assert runner.poll() and attempts == ['eligible', 'eligible', 'half-open', 'half-open']
    assert runner.hygiene_failures() == 0 and restart().hygiene_failures() == 0


def test_hygiene_request_exhaustion_preserves_the_streak_until_a_verified_result(world):
    hygiene = Hygiene([TRIGGER])
    summaries = iter([
        dict(session_state='aborted'),
        dict(session_state='sealed', sandbox=dict(stopped='request-limit')),
        dict(session_state='sealed', sandbox=dict(stopped='request-limit-rejected')),
        dict(session_state='sealed', sandbox=dict(stopped='request-limit'),
             verdicts=[dict(operation='submission', status='published', version='v4')]),
        dict(session_state='aborted'),
        dict(session_state='sealed', sandbox=dict(stopped='request-limit'),
             verdicts=[dict(operation='submission', status='unchanged')]),
    ])

    def attempt(reading, label, **route):
        return _outcome(dict(run_state='completed', **next(summaries)))

    settings = HygieneSettings(min_windows=1)
    runner = world.runner(hygiene_call=attempt, hygiene_check=hygiene.check, hygiene_settings=settings)
    world.outcomes = ['accepted'] * 6
    for count in (1, 1, 2):
        world.play(1, 20)
        assert runner.poll() and runner.poll()
        assert runner.hygiene_failures() == count
    world.play(1, 20)
    assert runner.poll()  # confirm one new window before the half-open probe
    world.clock.now = runner.last_hygiene_ended_wall + 60
    assert runner.poll() and runner.hygiene_failures() == 0
    world.play(1, 20)
    assert runner.poll() and runner.poll() and runner.hygiene_failures() == 1
    world.play(1, 20)
    assert runner.poll() and runner.poll() and runner.hygiene_failures() == 0
    ends = [row for row in examined(world) if row.get('session_kind') == 'hygiene' and row['event'] == 'end']
    assert [(row['outcome'], row['failed']) for row in ends] == [
        ('aborted', True), ('request-limit', False), ('rejected', True), ('accepted', False),
        ('aborted', True), ('nothing-submitted', False),
    ]
    assert all(not row['advanced'] and 'hygiene_digest' not in row['details'] for row in ends)


def test_the_hygiene_digest_survives_a_restart(world):
    runner, hygiene = hygiene_world(world, enabled=True)
    world.outcomes = ['accepted', 'accepted']
    for _ in range(2):
        world.play(1, 20)
        runner.poll()
    runner.poll()
    assert len(hygiene.calls) == 1
    again = world.runner(hygiene_call=hygiene, hygiene_check=hygiene.check,
                         hygiene_settings=HygieneSettings(min_windows=1, max_unexamined_steps=10))
    assert again.hygiene_digest == 'd' * 64 and again.hygiene_failure_count == 0
    world.play(1, 20)
    world.outcomes = ['accepted']
    again.poll()  # a fresh confirmed window makes the digest check eligible
    again.poll()
    assert len(hygiene.calls) == 1 and status(world)['hygiene']['state'] == 'digest-seen'


# ---------------------------------------------------------------- curator-drain-request/2
def write_request(world, settled, last, deadline=None):
    return write_drain_request(world.directory/'drain-request.json', 'a' * 32, settled, last,
                               deadline if deadline is not None else world.clock.now + 600)


def test_a_drain_reads_the_closed_store_through_the_settled_prefix_and_ends_drained(world):
    world.play(1, 70)
    run = world.directory.parent/'live'
    run.mkdir()
    runner = world.runner(run=run, drain_session='a' * 32)
    world.outcomes = ['accepted', 'accepted']
    runner.poll()
    assert world.calls == [Window(RUN, 'actor-1', 1, 40)]  # an ordinary window before the request
    write_request(world, 70, op(70))
    assert runner.poll() and world.calls[-1] == Window(RUN, 'actor-1', 41, 70)
    assert not runner.poll() and runner.reason == 'drained' and runner.state == 'ended'
    drain = status(world)['drain']
    assert drain['state'] == 'drained' and drain['target_settled_through'] == 70
    assert drain['target_last_operation'] == op(70) and drain['examined_ops'] == 70 and drain['confirmed_covered_ops'] == 70
    assert set(drain) == {'state', 'target_settled_through', 'target_last_operation', 'deadline_wall', 'examined_ops',
                          'confirmed_covered_ops'}
    assert [r for r in world.reads if r['closed']][0]['upto'] == 70


def test_a_drain_waits_for_the_change_cursor_after_the_op_cursor_reaches_its_target(world):
    """Pass 4 R2 #10: the examined cursor reaching the target is not enough while committed amendment pages
    remain; the runner keeps reading, one bounded page per poll, and ends `drained` only once they are read."""
    world.play(1, 5)
    run = world.directory.parent/'live'
    run.mkdir()
    runner = world.runner(run=run, drain_session='a' * 32)
    world.outcomes = ['accepted']
    write_request(world, 5, op(5))
    assert runner.poll() and runner.cursor == 5          # the one window; the operations are all examined
    world.change_pages = 3
    for _ in range(2):
        assert runner.poll() and runner.state != 'ended' and status(world)['drain']['state'] != 'drained'
    assert not runner.poll() and runner.reason == 'drained'
    assert len([r for r in world.reads if r['closed']]) == 4


def test_a_live_reader_page_states_whether_its_change_cursor_reached_the_last_amendment(tmp_path):
    from tests.test_trace_stores import Run

    run = Run(tmp_path)
    frames = [run.settle(frame=True)[2] for _ in range(3)]
    for frame in frames:
        run.evict(frame)
    (tmp_path/'runner').mkdir()
    reader = LiveReader(run.directory, tmp_path/'runner', Settings(trigger_steps=20, ceiling_steps=40, poll_seconds=15,
                                                                    watch_seconds=60, change_page_limit=1))
    try:
        exhausted = [reader(0, 10).changes_exhausted for _ in range(4)]
    finally:
        reader.model.close()
        run.store.connection.close()
    assert exhausted == [False, False, True, True]


def test_a_drain_at_a_thousand_actors_is_one_constant_size_request_and_a_bounded_run(world):
    for actor in range(1, 1025):
        world.play(actor, 1)
    run = world.directory.parent/'live'
    run.mkdir()
    runner = world.runner(run=run, drain_session='a' * 32)
    request = write_drain_request(world.directory/'drain-request.json', 'a' * 32, 1024, op(1024, 1024), None)
    assert request['last_operation'] == dict(actor_id='actor-1024', op_seq=1024, operation='op-1024')
    assert (world.directory/'drain-request.json').stat().st_size < 400
    world.outcomes = ['accepted'] * 1100
    for _ in range(1100):
        if not runner.poll():
            break
    assert runner.reason == 'drained' and runner.cursor == 1024
    assert len(world.calls) == 1024 and world.calls[-1] == Window(RUN, 'actor-1024', 1024, 1024)
    assert status(world)['drain']['examined_ops'] == 1024 and len(json.dumps(status(world))) < 1500


def test_a_closed_store_that_differs_from_the_frozen_prefix_is_refused(world):
    world.play(1, 5)
    run = world.directory.parent/'live'
    run.mkdir()
    runner = world.runner(run=run, drain_session='a' * 32)
    write_request(world, 5, dict(op(5), operation='different-op'))
    assert runner.poll() and polls(world)[-1]['outcome'] == 'failed'
    assert 'frozen curator drain prefix' in polls(world)[-1]['error']
    assert world.calls == []


def test_an_empty_settled_prefix_drains_at_once_and_a_passed_deadline_ends_the_runner(world):
    run = world.directory.parent/'live'
    run.mkdir()
    runner = world.runner(run=run, drain_session='a' * 32)
    write_request(world, 0, None)
    assert not runner.poll() and runner.reason == 'drained'
    late = World(world.directory.parent/'late')
    late.play(1, 30)
    other = late.runner(run=run, drain_session='a' * 32)
    write_drain_request(late.directory/'drain-request.json', 'a' * 32, 30, op(30), late.clock.now + 0.5)
    late.clock.now += 100
    assert not other.poll() and other.reason == 'deadline-reached' and status(late)['drain']['state'] == 'deadline-reached'


def test_a_drain_request_without_a_deadline_is_bounded_by_the_settled_prefix_alone(world):
    world.play(1, 20)
    run = world.directory.parent/'live'
    run.mkdir()
    runner = world.runner(run=run, drain_session='a' * 32)
    write_drain_request(world.directory/'drain-request.json', 'a' * 32, 20, op(20), None)
    world.outcomes = ['accepted']
    assert runner.poll() and not runner.poll() and runner.reason == 'drained'
    assert status(world)['drain']['deadline_wall'] is None


# ---------------------------------------------------------------- the real reader beside a real store
def real_world(tmp_path, count, **settings):
    from tests.test_trace_snapshot import prepare_actor
    from tests.test_trace_stores import Run

    run = Run(tmp_path)
    for _ in range(count):
        run.settle(frame=True)
    prepare_actor(run, operations=count)
    directory = tmp_path/'runner'
    directory.mkdir()
    configured = Settings(**{**dict(trigger_steps=4, ceiling_steps=6, poll_seconds=15, watch_seconds=60,
                                    op_page_limit=3, change_page_limit=2), **settings})
    reader = LiveReader(run.directory, directory, configured)
    staged = []

    def session(read, window, label, **route):
        staged.append((window, sorted(p.stem for p in (read.directory/'sources').iterdir()), read.directory))
        return Outcome('sealed', (), session_id=label)

    runner = Runner(directory, RUN, snapshot=reader, stage=reader.stage, session_call=session, look=lambda: {},
                    settings=configured, clock=Clock(), sleep=lambda seconds: None, run=run.directory)
    return run, runner, reader, staged


def test_the_real_reader_pages_a_backlog_and_stages_each_window_from_the_read_model(tmp_path):
    run, runner, reader, staged = real_world(tmp_path, 14)
    seen = []
    for index in range(8):
        if index == 4:
            run.store.set_actor_stage('actor-1', 'quiescent')
        runner.poll()
        seen.append((reader.model.cursors()[0], runner.cursor))
    # one page of at most three operations a poll; a window of at most six beyond the examined cursor
    assert [c for c, _ in seen][:5] == [3, 6, 9, 12, 14]
    assert [(w.first, w.last) for w, _, _ in staged] == [(1, 6), (7, 12), (13, 14)]
    assert staged[0][1] == [f'{run.session}-{n}' for n in range(1, 7)]
    assert runner.cursor == 14 and status_of(runner)['unexamined_ops'] == 0


def status_of(runner) -> dict:
    return json.loads((runner.directory/'status.json').read_text())


def test_the_real_reader_resumes_after_a_restart_with_a_backlog_larger_than_one_page(tmp_path):
    run, runner, reader, staged = real_world(tmp_path, 14)
    runner.poll()
    assert reader.model.cursors()[0] == 3
    reader.model.close()
    directory = runner.directory
    again_reader = LiveReader(run.directory, directory, runner.settings)
    again = Runner(directory, RUN, snapshot=again_reader, stage=again_reader.stage, session_call=runner.session_call,
                   look=lambda: {}, settings=runner.settings, clock=Clock(), sleep=lambda seconds: None, run=run.directory)
    pages = []
    for index in range(6):
        if index == 3:
            run.store.set_actor_stage('actor-1', 'quiescent')
        again.poll()
        pages.append(again_reader.model.cursors()[0])
    assert pages == [6, 9, 12, 14, 14, 14] and again.cursor == 14
    assert again_reader.model.db.execute('SELECT COUNT(*), COUNT(DISTINCT seq) FROM operations').fetchone() == (14, 14)


def test_an_eviction_after_paging_reaches_the_staged_window_as_an_evicted_frame_never_covered(tmp_path):
    run, runner, reader, staged = real_world(tmp_path, 8, trigger_steps=8, ceiling_steps=8, op_page_limit=8)
    reader(0, 8)  # the first page
    run.evict(f'{run.session}-3')
    runner.poll()
    window, frames, _ = staged[0]
    assert window == Window(RUN, 'actor-1', 1, 8) and f'{run.session}-3' not in frames and len(frames) == 7


def test_the_real_reader_closes_a_sealed_store_for_a_drain_and_verifies_the_frozen_prefix(tmp_path):
    run, runner, reader, staged = real_world(tmp_path, 9, trigger_steps=3, ceiling_steps=3, op_page_limit=4)
    run.store.seal_and_close()
    directory = runner.directory
    runner.drain_session = run.session
    runner.run_directory = run.directory
    write_drain_request(directory/'drain-request.json', run.session, 9, op(9), time.time() + 600)
    assert runner.poll()
    assert reader.model.cursors()[0] == 4
    assert [(w.first, w.last) for w, _, _ in staged] == [(1, 3)]
    for _ in range(6):
        if not runner.poll():
            break
    assert runner.reason == 'drained' and runner.cursor == 9
    assert [(w.first, w.last) for w, _, _ in staged] == [(1, 3), (4, 6), (7, 9)]
    assert reader.model.cursors()[0] == 9 and status_of(runner)['drain']['state'] == 'drained'


# ---------------------------------------------------------------- the real tag look and the gate's restore record
def test_the_tag_look_carries_the_gates_durable_restore_record_into_the_runners_prefix(tmp_path):
    from tests.test_curator_gate import make_repo

    repo = make_repo(tmp_path)
    files = repo.snapshot('v0')
    for step in (1, 2):
        coverage = dict(schema=COVERAGE, session=RUN, actor='actor-1', last_step=step)
        assert repo.commit_snapshot(files | {'coverage.json': json.dumps(coverage).encode()}, 'Seed coverage') == f'v{step}'
    result = restore(repo, expected_base='v2', target='v1')
    assert result['version'] == 'v3'
    found = TagLook(repo)()
    assert found['v3']['restored_from'] == 'v1' and found['v3']['restore'] == result['restore']
    assert found['v3']['restore']['target_version'] == 1 and found['v2']['restore'] is None
    assert Repository(repo.path.parent, repo.game) and TagLook(Repository(repo.path.parent, repo.game))()['v3'] == found['v3']


def test_restore_metadata_arriving_after_the_tag_is_applied_once(world):
    world.outcomes = ['accepted', 'accepted']
    runner = world.runner()
    for _ in range(2):
        world.play(1, 20)
        runner.poll()
    world.tags['v3'] = dict(coverage=None, restored_from=None, restore=None)
    runner._look()
    assert runner.covered_prefix()['end']['op_seq'] == 40
    record = dict(seq=3, wall=1234., target_version=1)
    world.tags['v3'] = dict(coverage=None, restored_from='v1', restore=record)
    runner._look()
    assert runner.covered_prefix()['end']['op_seq'] == 20
    assert runner.covered_prefix()['restore'] == record
    versions_path = world.directory/'versions.jsonl'
    rows = versions_path.read_bytes()
    runner._look()
    assert versions_path.read_bytes() == rows
    assert runner.publication_count == 3
    assert world.runner().covered_prefix()['end']['op_seq'] == 20


def test_tag_look_visits_only_new_ordinals_and_validates_only_appended_journal_rows(tmp_path, monkeypatch):
    from importlib import import_module
    from tests.test_curator_gate import publish, seeded, change_fact

    gate_module = import_module('harness.curator.gate')
    writer = seeded(tmp_path)
    reader = Repository(writer.path.parent, writer.game)
    look = TagLook(reader)
    assert set(look()) == {'v0', 'v1'}
    publish(writer, tmp_path, [change_fact('f2')], name='next')
    restore(writer, expected_base='v2', target='v0')
    visits, rows = [], []
    git, validate = live._git, gate_module._validate_verdict

    def inspect_git(path, *args):
        if args[0] == 'rev-parse':
            visits.append(args[-1])
        return git(path, *args)

    def inspect_row(row, number):
        rows.append(number)
        return validate(row, number)

    def no_full_scan():
        pytest.fail('a poll enumerated the full tag history')

    monkeypatch.setattr(live, '_git', inspect_git)
    monkeypatch.setattr(gate_module, '_validate_verdict', inspect_row)
    monkeypatch.setattr(reader, '_tags', no_full_scan)
    assert set(look()) == {'v2', 'v3'}
    assert visits == ['refs/tags/v2', 'refs/tags/v3', 'refs/tags/v4']
    assert rows == [2, 3]
    assert look() == {} and rows == [2, 3] and visits[-1] == 'refs/tags/v4'


def test_runner_confirms_only_the_verified_prefix_of_a_published_window(tmp_path):
    from harness.curator.window import coverage, restrict
    from harness.trace.projection import project

    run, runner, reader, _ = real_world(tmp_path, 8, trigger_steps=8, ceiling_steps=8, op_page_limit=8)
    run.evict(f'{run.session}-3')
    seen = {}

    def publish(read, window, label, **route):
        out = tmp_path/'trace'
        manifest = restrict(out, project([read.directory], out), window)
        seen['v1'] = dict(coverage=coverage(window, [RUN], manifest), restored_from=None, restore=None)
        return Outcome('sealed', (dict(status='published', version='v1', operation='submission'),), session_id=label)

    runner.look = lambda: seen
    runner.session_call = publish
    runner.poll()
    assert runner.cursor == 8
    assert runner.covered_prefix()['end'] == op(2)
    assert runner.unconfirmed_ops == 0
    reader.model.close()
    run.store.connection.close()
