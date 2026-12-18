"""Rolling Wake-segment Sleep (`sleep-consolidation/2`) against a real store, lineage and loopback spend broker.

No game, no provider: the model is a local stand-in behind the real `SpendBroker`, the store is a real
`computer-session/2` `SessionStore`, and the lineage is the real `Lineage` with an active launch claim.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
from threading import Barrier
from unittest.mock import Mock

import pytest

from harness.curator import operational_notes as notes
from harness.curator.proxy import Price
from harness.contracts import PLAYER_HOST_INPUTS
from harness.jsonio import canonical
from tests.test_lineage_head import config
from tests.test_operational_notes import document, record
from tests.test_spend_broker import Upstream
from tests.test_trace_stores import Run
from tools import lineage_head
from tools.curator_host import sleep, sleep_gate, sleep_model, wake_metrics
from tools.curator_host.providers import OPENROUTER
from tools.spend_authorization import Ledger
from tools.spend_broker import ProviderRoute, SpendBroker

WORLD, LABEL = 'World', 'Survivor'
MODEL = 'vendor/sleep-model'
PRICE = Price(Decimal(1), Decimal(1))
MANIFEST = 'c' * 64
CLAIM = 'b' * 32


def usage(input=100, output=20, cache_read=0, cache_write=0):
    return dict(input=input, output=output, cacheRead=cache_read, cacheWrite=cache_write)


def response(request, counts=None, purpose='player'):
    return dict(type='response-complete', request_id=request, purpose=purpose,
                usage_available=counts is not None, usage=counts)


def write_trace(path: Path, rows) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as stream:
        for row in rows:
            stream.write(json.dumps(row) + '\n')
    return path


def notes_proposal(document):
    return dict(notes=document, prunes=[], evidence_resolved=True)


def compact(*, upserts=(), prunes=(), resolved=True):
    """A model reply in the strict `sleep_proposal` schema."""
    return dict(evidence_resolved=resolved, upserts=list(upserts), prunes=list(prunes))


def provenance(**changes):
    return dict(dict(root_cause='Latch state was overlooked.', rationale='Read the indicator first.',
                     predicted_vs_observed='The actual indicator showed a lock.'), **changes)


def upsert(source_id, *, identity='check-access', **changes):
    return dict(dict(id=identity, polarity='success', authority_tier='AGENT_HYPOTHESIS',
                     precondition='the access panel is visibly closed', guidance='Check the latch indicator.',
                     source_id=source_id, provenance=provenance()), **changes)


def supplied_rows(packet):
    """Every supplied observation, citable or context, in `op_seq` order."""
    return sorted((*packet['observations'], *packet['context']), key=lambda row: (row['op_seq'], row['source_id']))


def completion_floor(seed):
    return math.ceil(len(canonical(compact(upserts=[sleep_model._cited(row) for row in seed['records']])).encode(
        'utf-8')) / 4) + sleep_model.MIN_COMPLETION_TOKENS


class Fixture:
    """A real store with `count` settled operations, an active launch claim and one actor trace."""

    def __init__(self, tmp_path: Path, *, count=12, wake=usage(400, 100), attempts=None, with_claim=True):
        self.tmp_path = tmp_path
        self.run = Run(tmp_path)
        self.session = self.run.session
        for _ in range(count):
            self.run.settle(frame=True)
        self.lineage = lineage_head.Lineage(tmp_path / '.runtime', lineage_head.lineage_key(WORLD, LABEL))
        self.lineage.write_config(config(self.lineage.key))
        self.trace = tmp_path / 'trace' / 'actor-1' / 'host.jsonl'
        write_trace(self.trace, [response(f'r{n}', wake) for n in range(attempts if attempts is not None else count)])
        self.frontier = 10_000
        self.pins = ['pin-a']
        if with_claim:
            self.lineage.begin_launch_claim(self.session, MANIFEST, claim_id=CLAIM)
            self.lineage.activate_launch_claim(self.session, CLAIM, MANIFEST)

    def worker(self, **kwargs) -> sleep.Sleep:
        kwargs.setdefault('pin_inputs', lambda binding: hashlib.sha256(
            (self.pins[0] + binding.claim_id).encode()).hexdigest())
        kwargs.setdefault('evidence', lambda observations: {
            source: item if item.grounded else replace(item, fallible_evidence=('Actor reports checking the latch.',))
            for source, item in observations.items()
        })
        return sleep.Sleep(self.lineage, self.run.directory, session=self.session, world=WORLD, label=LABEL,
                           traces=lambda: {'actor-1': self.trace}, frontier_attempt=lambda end: self.frontier, **kwargs)

    def settle(self, count=1):
        for _ in range(count):
            self.run.settle(frame=True)

    def candidate(self, worker, segment, *, seq=None, identity='check-access', **changes):
        """A valid next revision citing a frame the segment really holds."""
        binding, base = sleep.read_binding(self.lineage, self.session)
        previous = sleep.read_notes(self.lineage, base.notes_sha256, world=WORLD, label=LABEL)
        seed = worker._seed(previous, base.notes_sha256)
        seq = seq or segment.op_seq_range[1]
        source_id = f'{self.session}-{seq}'
        observation = segment.observations[source_id]
        changes.setdefault('authority_tier', 'AGENT_HYPOTHESIS')
        row = record(identity=identity, revision=seed['revision'], session=self.session, op_seq=seq,
                     source_id=source_id, source_sha256=observation.source_sha256, wall=observation.observed_wall,
                     **changes)
        seed['records'] = [*seed['records'], row]
        seed['token_count'] = notes.estimate_tokens(seed)
        return seed

    def head_bytes(self) -> bytes:
        return (self.lineage.path / 'head.json').read_bytes()

    def close(self):
        self.run.store.connection.close()


@pytest.fixture
def fx(tmp_path):
    fixture = Fixture(tmp_path)
    yield fixture
    fixture.close()


# ---------------------------------------------------------------------------------- the Wake meter


@pytest.mark.parametrize('wake, budget', [(0, 0), (1, 0), (20, 0), (21, 1), (40, 1), (41, 2), (1000, 49)])
def test_rsi_budget_is_floor_wake_minus_one_over_twenty(wake, budget):
    assert wake_metrics.rsi_budget(wake) == budget
    assert budget * 20 < max(wake, 1) or budget == 0


def test_wake_meter_reads_only_appended_complete_lines_and_stops_at_the_attempt_frontier(tmp_path):
    trace = write_trace(tmp_path / 'actor-1' / 'host.jsonl', [response('a', usage(10, 5)), response('b', usage(20, 5))])
    state = wake_metrics.new_state()
    first = wake_metrics.advance(state, {'actor-1': trace}, below_attempt=2)  # attempt 2 is the frontier: not closed
    assert (first['tokens'], first['attempts'], state['attempts']) == (15, 1, 1)
    offset = state['offsets']['actor-1']
    with trace.open('a') as stream:
        stream.write(json.dumps(response('c', usage(1, 1))))  # no newline: a partial tail
    second = wake_metrics.advance(state, {'actor-1': trace})
    assert (second['tokens'], second['attempts'], second['first_attempt'], second['last_attempt']) == (25, 1, 2, 2)
    assert state['offsets']['actor-1'] > offset
    with trace.open('a') as stream:
        stream.write('\n')
    assert wake_metrics.advance(state, {'actor-1': trace})['tokens'] == 2 and state['tokens'] == 42
    assert wake_metrics.advance(state, {'actor-1': trace})['attempts'] == 0  # nothing is ever rescanned
    write_trace(trace, [response('d', None), response('r', usage(1, 1), purpose='reflection')])
    wake_metrics.advance(state, {'actor-1': trace})
    assert state['complete'] is False and state['attempts'] == 4  # a missing foreground usage is never guessed


def test_verified_pre_dispatch_refusal_is_complete_zero_wake_usage(tmp_path):
    refused = dict(response('a'), cost_source='pre-dispatch-refusal', upstream_dispatched=False,
                   reported_cost_usd='0')
    trace = write_trace(tmp_path / 'actor-1' / 'host.jsonl', [refused])
    state = wake_metrics.new_state()
    wake_metrics.advance(state, {'actor-1': trace})
    assert (state['tokens'], state['attempts'], state['complete']) == (0, 1, True)


def test_wake_meter_orders_actors_numerically(tmp_path):
    two = write_trace(tmp_path / 'actor-2' / 'host.jsonl', [response('x', usage(1, 0))])
    ten = write_trace(tmp_path / 'actor-10' / 'host.jsonl', [response('y', usage(2, 0))])
    state = wake_metrics.new_state()
    wake_metrics.advance(state, {'actor-10': ten, 'actor-2': two}, below_attempt=2)
    assert state['tokens'] == 1 and set(state['offsets']) == {'actor-2', 'actor-10'}


# ---------------------------------------------------------------------------------- segments


def test_a_segment_is_strictly_below_settled_through_disjoint_and_never_reread(fx):
    worker = fx.worker()
    first = worker.claim_segment()
    assert first.op_seq_range == (1, 11) and first.attempt_range == (1, 12)  # op 12 is settled_through itself
    assert worker.claim_segment() is None  # nothing new is closed
    fx.settle(3)
    second = worker.claim_segment()
    assert second.op_seq_range == (12, 14) and second.attempt_range == (13, 12)  # no new attempts in the trace
    assert set(first.row()) == {'segment_id', 'session', 'op_seq_range', 'attempt_range'}
    assert {item.op_seq for item in first.observations.values()} == set(range(1, 12))
    assert first.wake_tokens == 12 * 500


def test_a_sealed_store_closes_through_its_last_operation(fx):
    worker = fx.worker()
    worker.claim_segment()
    fx.run.store.seal_and_close()
    segment = worker.claim_segment()
    assert segment.op_seq_range == (12, 12)


def test_the_foreground_attempt_frontier_bounds_wake_attempts(tmp_path):
    fixture = Fixture(tmp_path)
    fixture.frontier = 5
    segment = fixture.worker().claim_segment()
    assert segment.attempt_range == (1, 4) and segment.wake_tokens == 4 * 500
    fixture.close()


def test_a_released_segment_is_claimed_again_exactly(fx):
    worker = fx.worker()
    segment = worker.claim_segment()
    summary = worker.consolidate(segment, candidate={'not': 'notes'})
    assert summary['disposition'] == 'rejected'
    assert worker.claim_segment() is None
    binding, _ = sleep.read_binding(fx.lineage, fx.session)
    with worker.state.locked(binding.claim_id) as db:
        db.execute("UPDATE segments SET status='released' WHERE id=?", (segment.segment_id,))
    assert worker.claim_segment().row() == segment.row()


def test_sleep_requires_the_actively_claimed_session_and_matching_labels(fx, tmp_path):
    with pytest.raises(ValueError, match='labels differ'):
        sleep.Sleep(fx.lineage, fx.run.directory, session=fx.session, world=WORLD, label='Other',
                    traces=dict, frontier_attempt=lambda end: 1)
    (tmp_path / 'other').mkdir()
    other = Fixture(tmp_path / 'other', with_claim=False)
    with pytest.raises(ValueError, match='claim in state'):
        other.worker().claim_segment()
    other.close()


# ---------------------------------------------------------------------------------- publication


def test_active_sleep_publishes_to_the_notes_head_without_touching_the_claimed_checkpoint(fx):
    worker = fx.worker()
    before = fx.head_bytes()
    segment = worker.claim_segment()
    candidate = fx.candidate(worker, segment)
    summary = worker.consolidate(segment, candidate=notes_proposal(candidate))
    assert summary['schema'] == 'sleep-consolidation/2'
    assert (summary['disposition'], summary['reason']) == ('published', None)
    assert fx.head_bytes() == before  # lineage-head/3 is not mutated
    pointer = fx.lineage.read_notes_head()
    assert pointer['notes_cursor'] == segment.op_seq_range[1] == 11
    assert pointer['notes_sha256'] == summary['notes_sha256'] == hashlib.sha256(notes.encoded(candidate)).hexdigest()
    assert (pointer['session_id'], pointer['claim_id']) == (fx.session, CLAIM)
    assert sleep.read_notes(fx.lineage, pointer['notes_sha256'], world=WORLD, label=LABEL) == candidate
    fx.settle(4)
    nxt = worker.claim_segment()
    follow = worker.consolidate(nxt, candidate=notes_proposal(fx.candidate(worker, nxt, seq=14, identity='second-note')))
    assert follow['disposition'] == 'published'
    revision = sleep.read_notes(fx.lineage, fx.lineage.read_notes_head()['notes_sha256'], world=WORLD, label=LABEL)
    assert revision['revision'] == 2 and revision['parent_sha256'] == pointer['notes_sha256']
    assert {row['id'] for row in revision['records']} == {'check-access', 'second-note'}


def advance(fixture, tmp_path):
    from tests.test_lineage_head import seal_run  # noqa: PLC0415
    run = tmp_path / '.runtime' / 'computer-sessions' / 'closeout'
    run.mkdir(parents=True, exist_ok=True)
    seal_run(run, 'completed', receipt=True)
    return fixture.lineage.advance_on_closeout(run, closeout_sha256='d' * 64, save_manifest_sha256='e' * 64)


def test_close_out_captures_the_final_sleep_notes_tip(fx, tmp_path):
    worker = fx.worker()
    segment = worker.claim_segment()
    summary = worker.consolidate(segment, candidate=notes_proposal(fx.candidate(worker, segment)))
    head = advance(fx, tmp_path)
    assert head['checkpoint']['notes_tip'] == summary['notes_sha256']
    assert head['claim'] is None and head['checkpoint']['session'] == fx.session


def test_concurrent_sleep_publishers_have_one_winner_and_tokens_are_counted_once(tmp_path):
    barrier = Barrier(2)

    def meet(number):
        if number <= 2:
            barrier.wait(timeout=10)  # both model calls are in flight before either publishes

    fixture, worker, broker, upstream = model_fixture(tmp_path, on_request=meet)
    first = worker.claim_segment()
    fixture.settle(5)
    second = worker.claim_segment()
    assert first.op_seq_range[1] < second.op_seq_range[0]  # disjoint segments
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(worker.consolidate, [first, second]))
    reasons = sorted(str(row['reason']) for row in results)
    assert reasons.count('notes_base_or_cursor_stale') == 1  # exactly one publication won the CAS
    winner = fixture.lineage.read_notes_head()
    assert winner['notes_cursor'] in (first.op_seq_range[1], second.op_seq_range[1])
    state = worker.state.read()
    assert sleep.totals(state)['sleep_tokens'] == 40 * len(upstream.seen) == 80  # each call counted once
    loser = next(row for row in results if row['reason'] == 'notes_base_or_cursor_stale')
    # The loser retries its released segment: a new model call, a new attempt, nothing counted twice.
    again = worker.claim_segment()
    assert again.row()['segment_id'] == loser['wake_segment']['segment_id']
    worker.consolidate(again)
    totals = sleep.totals(worker.state.read())
    assert (totals['sleep_attempts'], totals['sleep_retries'], totals['sleep_tokens']) == (3, 1, 120)
    broker.shutdown()
    upstream.close()
    fixture.close()


def test_a_pinned_inputs_mismatch_is_rejected_and_the_head_is_unchanged(fx):
    worker = fx.worker()
    segment = worker.claim_segment()
    candidate = fx.candidate(worker, segment)
    published = worker.consolidate(segment, candidate=notes_proposal(candidate))
    assert published['disposition'] == 'published'
    fx.settle(3)
    segment = worker.claim_segment()
    pointer = fx.lineage.read_notes_head()
    fx.pins[0] = 'pin-b'  # the frozen Sleep inputs changed after this attempt's pin
    summary = worker.consolidate(segment, candidate=notes_proposal(fx.candidate(worker, segment, identity='late-note')))
    assert (summary['disposition'], summary['reason']) == ('rejected', 'pinned_inputs_mismatch')
    assert fx.lineage.read_notes_head() == pointer
    # The lineage CAS itself compares the staged pin to the authoritative one.
    with pytest.raises(ValueError, match='pinned inputs mismatch'):
        fx.lineage.publish_operational_notes(
            session_id=fx.session, claim_id=CLAIM, parent_checkpoint_sha256=None, notes_base=pointer['notes_sha256'],
            expected_cursor=pointer['notes_cursor'], pinned_inputs_sha256='1' * 64, new_notes_sha256='2' * 64,
            new_notes_cursor=pointer['notes_cursor'] + 1, expected_pinned_inputs_sha256='3' * 64)


def test_a_delayed_worker_is_rejected_after_close_out_and_after_a_successor_launch(fx, tmp_path):
    worker = fx.worker()
    segment = worker.claim_segment()
    candidate = fx.candidate(worker, segment)  # staged and gated before the session closes
    advance(fx, tmp_path)  # ordinary verified close-out releases the claim
    closed = worker.consolidate(segment, candidate=notes_proposal(candidate))
    assert (closed['disposition'], closed['reason']) == ('rejected', 'claim_not_active')
    assert fx.lineage.read_notes_head() is None
    # A successor session now holds the claim: the old worker's CAS cannot publish into it either.
    fx.lineage.begin_launch_claim('9' * 32, 'f' * 64, claim_id='8' * 32)
    fx.lineage.activate_launch_claim('9' * 32, '8' * 32, 'f' * 64)
    base = sleep.NotesBase(None, 0)
    binding = sleep.Binding(fx.session, CLAIM, MANIFEST, None)
    delayed = worker.publish(candidate, segment, binding, base, 'p' * 64)
    assert delayed['rejected'] == 'claim_superseded'
    pointer = fx.lineage.read_notes_head()
    assert pointer is None or pointer['session_id'] != fx.session


def test_a_paused_terminal_head_refuses_every_sleep_publication(fx, tmp_path):
    worker = fx.worker()
    segment = worker.claim_segment()
    candidate = fx.candidate(worker, segment)
    run = fx.tmp_path / '.runtime' / 'computer-sessions' / 'paused'
    run.mkdir(parents=True)
    fx.lineage.record_paused_terminal(run, reason='operator pause')
    summary = worker.consolidate(segment, candidate=notes_proposal(candidate))
    assert (summary['disposition'], summary['reason']) == ('rejected', 'claim_paused_terminal')
    assert fx.lineage.read_notes_head() is None
    with pytest.raises(ValueError, match='permanently fenced'):
        worker.claim_segment()


# ---------------------------------------------------------------------------------- brokered model


def stand_in(tmp_path, *, tokens=(30, 10), content=None, status=200, limit='100', on_request=None):
    """A real `SpendBroker` in front of a local upstream; returns `(upstream, broker, capability_url)`."""
    def script(handler, number):
        if on_request is not None:
            on_request(number)
        body = json.dumps(dict(choices=[dict(message=dict(content=json.dumps(content)))],
                               usage=dict(prompt_tokens=tokens[0], completion_tokens=tokens[1], cost=0.0001)))
        Upstream.reply(handler, body.encode(), status=status(number) if callable(status) else status,
                       content_type='application/json')

    upstream = Upstream(script)
    route = ProviderRoute('router', OPENROUTER, upstream.origin, 'real-key', {MODEL: PRICE},
                          header_timeout=5, semantic_idle_timeout=5, absolute_timeout=20)
    stamp = (datetime.now(timezone.utc) + timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
    ledger = Ledger.create('lineage-1', limit, '0', stamp, path=tmp_path / f'ledger-{len(list(tmp_path.glob("ledger-*")))}' / 'l.sqlite3')
    broker = SpendBroker(ledger, route)
    broker.start()
    token = broker.issue_token('sleep', 'a' * 32)
    broker.upstream, broker.stand_in_ledger = upstream, ledger
    return upstream, broker, token['base_url']


def totals_of(state):
    return sleep.totals(state)


def candidate_from_model(fixture, worker, segment, seq):
    return fixture.candidate(worker, segment, seq=seq)


def model_fixture(tmp_path, *, wake=usage(40_000, 10_000), tokens=(30, 10), **kwargs):
    fixture = Fixture(tmp_path, count=12, wake=wake)
    probe = fixture.worker()
    segment = probe.claim_segment()
    reply = compact(upserts=[upsert(f'{fixture.session}-{segment.op_seq_range[1]}')])
    upstream, broker, url = stand_in(tmp_path, tokens=tokens, content=reply, **kwargs)
    # Release the probe claim so the brokered worker consumes the identical segment.
    with probe.state.locked(CLAIM) as db:
        db.execute("UPDATE segments SET status='released' WHERE id=?", (segment.segment_id,))
    worker = fixture.worker(broker_url=url, settings=sleep_model.ModelSettings(MODEL))
    return fixture, worker, broker, upstream


def test_the_model_runs_through_the_broker_outside_every_lock_and_counts_tokens_once(tmp_path):
    held = []

    def probe(_number):
        for name in ('lineage.lock',):
            try:
                with lineage_head.exclusive_lock(fixture.lineage.path / name):
                    held.append(False)
            except ValueError:
                held.append(True)
        try:
            with lineage_head.exclusive_lock(game_lock):
                held.append(False)
        except ValueError:
            held.append(True)

    from harness.prepared_app import game_lock_path  # noqa: PLC0415
    fixture, worker, broker, upstream = model_fixture(tmp_path, on_request=probe)
    game_lock = game_lock_path(fixture.lineage.runtime)
    game_lock.parent.mkdir(parents=True, exist_ok=True)
    game_lock.touch()
    segment = worker.claim_segment()
    summary = worker.consolidate(segment)
    assert (summary['disposition'], summary['reason']) == ('published', None)
    assert held == [False, False]  # neither the lineage nor the game lock was held during the model call
    holds = broker.stand_in_ledger.status(include_holds=True)['holds']
    assert [row['request_id'].startswith(segment.segment_id) for row in holds] == [True]
    assert holds[0]['lane'] == 'sleep' and holds[0]['state'] == 'settled'
    assert summary['tokens']['sleep_tokens'] == 40 and summary['tokens']['sleep_attempts'] == 1
    assert summary['tokens']['rsi_tax_budget_tokens'] == (12 * 50_000 - 1) // 20
    # Replaying the same settlement never counts twice.
    state = worker.state.read()
    assert totals_of(state)['sleep_tokens'] == 40
    broker.shutdown()
    upstream.close()
    fixture.close()


def test_rsi_tax_counts_every_attempt_retry_and_rejection_and_stays_below_five_percent(tmp_path):
    # W = 12 * 50_000, so the budget is floor((W - 1) / 20) = 29_999 Sleep tokens across everything.
    statuses = iter([200, 500, 200, 200, 200, 200, 200, 200, 200])
    fixture, worker, broker, upstream = model_fixture(
        tmp_path, wake=usage(40_000, 10_000), tokens=(2500, 500), status=lambda number: next(statuses))
    budget = (12 * 50_000 - 1) // 20
    last = None
    reasons = []
    for step in range(14):
        segment = worker.claim_segment()
        if segment is None:
            fixture.settle(2)
            continue
        last = worker.consolidate(segment)
        reasons.append(last['reason'])
        used = last['tokens']
        assert used['sleep_tokens'] <= budget and used['rsi_tax_budget_tokens'] == budget
        assert used['sleep_tokens'] / used['wake_foreground_tokens'] < wake_metrics.THRESHOLD
        fixture.settle(2)
    totals = sleep.totals(worker.state.read())
    assert totals['sleep_retries'] >= 1 and totals['sleep_rejections'] >= 1  # counted, never free
    assert totals['sleep_attempts'] == len(upstream.seen) >= 4
    assert totals['sleep_tokens'] <= budget
    assert {'sleep_prompt_exceeds_rsi_budget', 'rsi_tax_budget_exhausted'} & set(reasons)  # the bound stopped Sleep
    broker.shutdown()
    upstream.close()
    fixture.close()


def test_a_provider_overshoot_beyond_the_reservation_is_rejected_but_still_counted(tmp_path):
    fixture, worker, broker, upstream = model_fixture(tmp_path, wake=usage(8_000, 2_000), tokens=(5000, 3000))
    # W = 120_000 gives a 5_999 token budget; the provider reports 8_000, which no prompt bound allowed.
    summary = worker.consolidate(worker.claim_segment())
    assert (summary['disposition'], summary['reason']) == ('rejected', 'rsi_tax_exceeded')
    assert summary['tokens']['sleep_tokens'] == 8000 and summary['tokens']['sleep_rejections'] == 1
    assert fixture.lineage.read_notes_head() is None
    broker.shutdown()
    upstream.close()
    fixture.close()


def test_a_tiny_wake_abstains_before_spend(tmp_path):
    fixture, worker, broker, upstream = model_fixture(tmp_path, wake=usage(1, 1))
    segment = worker.claim_segment()
    summary = worker.consolidate(segment)
    assert (summary['disposition'], summary['reason']) == ('abstained', 'sleep_prompt_exceeds_rsi_budget')
    assert upstream.seen == [] and summary['tokens']['sleep_tokens'] == 0
    broker.shutdown()
    upstream.close()
    fixture.close()


def test_a_packet_that_only_fits_without_evidence_abstains_before_dispatch(fx, monkeypatch):
    worker = fx.worker(broker_url='unused', settings=sleep_model.ModelSettings(MODEL))
    segment = worker.claim_segment()
    source, item = next(iter(segment.observations.items()))
    segment.observations = {source: replace(item, fallible_evidence=('Look for the access panel.',))}
    budget = completion_floor(worker._seed(None, None)) + 30
    with worker.state.locked(CLAIM) as db:
        db.execute('UPDATE progress SET wake_tokens=?', (20 * budget + 1,))

    packed_counts = []

    def bound(_model, _wire, request):
        packet = json.loads(request['messages'][1]['content'])
        count = len(packet['observations'])
        packed_counts.append(count)
        return 30 + 1_000 * count

    monkeypatch.setattr(sleep_model, '_prompt_bound', bound)
    dispatched = []
    monkeypatch.setattr(sleep_model, 'call', lambda *args, **kwargs: dispatched.append(args))
    summary = worker.consolidate(segment)
    assert (summary['disposition'], summary['reason'], summary['spend_usd']) == (
        'abstained', 'sleep_prompt_exceeds_rsi_budget', '0')
    assert not dispatched and summary['tokens']['sleep_attempts'] == 0
    assert packed_counts == [0, 1]
    assert summary['input_diagnostics']['supplied_observation_count'] == 0


@pytest.mark.parametrize('room', [None, -1, 0, 137], ids=[
    'below-seed-floor', 'prompt-leaves-too-little', 'exact-floor', 'reduced-ceiling',
])
def test_sleep_budget_scales_with_the_existing_seed(fx, monkeypatch, room):
    settings = sleep_model.ModelSettings(MODEL)
    worker = fx.worker(broker_url='unused', settings=settings)
    first = worker.claim_segment()
    initial = fx.candidate(worker, first, guidance='Check the café’s visible latch.')
    initial['records'] += fx.candidate(worker, first, identity='check-panel')['records']
    initial['token_count'] = notes.estimate_tokens(initial)
    published = worker.consolidate(first, candidate=notes_proposal(initial))
    assert published['disposition'] == 'published'
    seed = worker._seed(initial, published['notes_sha256'])
    floor = completion_floor(seed)
    assert floor > completion_floor(worker._seed(None, None))
    assert floor + 137 < sleep_model.DEFAULT_MAX_OUTPUT_TOKENS
    fx.settle(2)
    segment = worker.claim_segment()
    prompt_tokens = 900
    budget = floor - 1 if room is None else prompt_tokens + floor + room
    with worker.state.locked(CLAIM) as db:
        db.execute('UPDATE progress SET wake_tokens=?', (20 * budget + 1,))
    monkeypatch.setattr(sleep_model, '_prompt_bound', lambda *_: prompt_tokens)
    dispatched = []

    def model(_url, body, **kwargs):
        request = json.loads(body)
        packet = json.loads(request['messages'][1]['content'])
        assert packet['notes'] == [dict(sleep_model._cited(row), op_seq=row['temporal_anchor']['op_seq'])
                                   for row in seed['records']] and packet['observations']
        dispatched.append(request['max_completion_tokens'])
        return sleep_model.Reply(compact(), prompt_tokens + floor, None, spend_usd='0')

    monkeypatch.setattr(sleep_model, 'call', model)
    summary = worker.consolidate(segment)
    assert summary['disposition'] == 'abstained' and summary['spend_usd'] == '0'
    if room is None or room < 0:
        assert summary['reason'] == 'sleep_prompt_exceeds_rsi_budget'
        assert summary['tokens']['sleep_attempts'] == summary['tokens']['sleep_tokens'] == 0
        assert dispatched == []
    else:
        assert summary['reason'] == 'no_op_unchanged'
        assert summary['tokens']['sleep_attempts'] == 1
        assert dispatched == [summary['input_diagnostics']['max_completion_tokens']] == [floor + room]


def test_tight_rsi_budget_reserves_exactly_the_completion_floor(fx):
    worker = fx.worker()
    segment = worker.claim_segment()
    source, item = next(iter(segment.observations.items()))
    observations = {source: replace(item, fallible_evidence=('Check the visible access panel.',))}
    seed = worker._seed(None, None)
    floor = completion_floor(seed)
    options = dict(seed=seed, observations=observations)
    floor_settings = sleep_model.ModelSettings(MODEL, max_output_tokens=floor)
    _, exact_budget = sleep_model.prepare(floor_settings, **options, token_budget=20_000)
    settings = sleep_model.ModelSettings(MODEL)
    wire, reserved = sleep_model.prepare(settings, **options, token_budget=exact_budget)
    assert json.loads(wire)['max_completion_tokens'] == floor and reserved == exact_budget
    assert sleep_model.prepare(settings, **options, token_budget=exact_budget - 1) is None
    assert sleep_model.prepare(replace(settings, max_output_tokens=floor - 1), **options,
                               token_budget=20_000) is None


def test_prompt_packing_preserves_segment_boundaries_and_salient_middle_evidence(monkeypatch):
    observations = {f'source-{seq}': sleep_gate.Observation(
        'a' * 32, seq, 'b' * 64, 100. - seq)
        for seq in range(1, 65)}
    observations['source-12'] = replace(observations['source-12'], verified_evidence=('Actions: key UP',),
                                         mechanically_grounded=True)
    observations['source-21'] = replace(observations['source-21'], fallible_evidence=('Call refused.',))
    settings = sleep_model.ModelSettings(MODEL)
    options = dict(seed=document(), token_budget=30_000)
    wire, _ = sleep_model.prepare(settings, observations=observations, **options)
    reordered, _ = sleep_model.prepare(settings, observations=dict(reversed(list(observations.items()))), **options)
    assert wire == reordered
    packet = json.loads(json.loads(wire)['messages'][1]['content'])
    seqs = [row['op_seq'] for row in supplied_rows(packet)]
    assert len(seqs) == 32 and len(set(seqs)) == 32
    assert {1, 12, 21, 64} <= set(seqs)
    # Only grounded observations are citable; ungrounded frames are context without evidence fields.
    assert [row['op_seq'] for row in packet['observations']] == [12, 21]
    assert all('verified_evidence' not in row and 'fallible_evidence' not in row for row in packet['context'])
    assert packet.keys() == {'notes', 'observations', 'context'}
    assert sleep_model.prepare(settings, observations={}, **options) is None

    def bound(_model, _wire, request):
        return 100 * len(supplied_rows(json.loads(request['messages'][1]['content'])))

    monkeypatch.setattr(sleep_model, '_prompt_bound', bound)
    budget = completion_floor(options['seed']) + 300
    wire, _ = sleep_model.prepare(settings, observations=observations, **(options | {'token_budget': budget}))
    packet = json.loads(json.loads(wire)['messages'][1]['content'])
    assert [row['op_seq'] for row in supplied_rows(packet)] == [1, 12, 21]


def test_a_broker_refusal_is_reported_distinctly_and_never_retried(tmp_path):
    fixture, worker, broker, upstream = model_fixture(tmp_path, limit='0.000001')
    segment = worker.claim_segment()
    summary = worker.consolidate(segment)
    assert summary['disposition'] == 'failed' and summary['reason'].startswith('sleep_broker_refused:')
    assert upstream.seen == [] and summary['tokens']['sleep_attempts'] == 1 and summary['tokens']['sleep_tokens'] == 0
    assert worker.claim_segment() is None  # the refusal consumes the segment
    broker.shutdown()
    upstream.close()
    fixture.close()


def test_presend_broker_gateway_refusal_keeps_sleep_complete_and_retains_retry_receipts(tmp_path, monkeypatch):
    fixture, worker, broker, upstream = model_fixture(tmp_path)
    connect = broker._connect

    def stall(*args):
        monkeypatch.setattr(broker, '_connect', connect)
        raise TimeoutError

    monkeypatch.setattr(broker, '_connect', stall)
    try:
        segment = worker.claim_segment()
        failed = worker.consolidate(segment)
        assert (failed['disposition'], failed['reason'], failed['spend_usd']) == (
            'failed', 'sleep_broker_transport:upstream-stall', '0')
        assert failed['tokens']['sleep_usage_complete'] and failed['tokens']['sleep_tokens'] == 0
        assert not upstream.seen
        directory = worker.state.directory / 'segments'
        first = directory / f'{segment.segment_id}.json'
        original = first.read_bytes()
        assert json.loads(original) == failed

        retry = worker.claim_segment()
        assert retry.segment_id == segment.segment_id
        published = worker.consolidate(retry)
        assert published['disposition'] == 'published' and published['tokens']['sleep_retries'] == 1
        assert published['tokens']['sleep_tokens'] == 40 and published['tokens']['sleep_usage_complete']
        assert first.read_bytes() == original
        assert json.loads((directory / f"{retry.segment_id}-{published['sleep_id']}.json").read_bytes()) == published

        fixture.settle(1)
        later = worker.claim_segment()
        second = worker.consolidate(later, candidate=notes_proposal(
            fixture.candidate(worker, later, seq=later.op_seq_range[0])))
        assert later.segment_id != segment.segment_id
        assert json.loads((directory / f'{later.segment_id}.json').read_bytes()) == second
        assert first.read_bytes() == original
    finally:
        broker.shutdown()
        upstream.close()
        fixture.close()


def test_postsend_broker_gateway_refusal_retains_unknown_sleep_usage_and_releases_segment(tmp_path, monkeypatch):
    fixture, worker, broker, upstream = model_fixture(tmp_path)
    segment = worker.claim_segment()

    def stall(*args):
        raise TimeoutError

    monkeypatch.setattr(broker, '_stream', stall)
    try:
        summary = worker.consolidate(segment)
        assert (summary['disposition'], summary['reason'], summary['spend_usd']) == (
            'failed', 'sleep_broker_transport:upstream-stall', None)
        assert summary['tokens']['sleep_usage_complete'] is False and summary['tokens']['sleep_tokens'] > 0
        assert len(upstream.seen) == 1 and worker.claim_segment().segment_id == segment.segment_id
    finally:
        broker.shutdown()
        upstream.close()
        fixture.close()


def test_sleep_timeout_before_response_headers_is_failed_with_unknown_usage(fx, monkeypatch):
    import socket, threading
    write_trace(fx.trace, [response(f'r{n}', usage(40_000, 10_000)) for n in range(12)])
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(('127.0.0.1', 0))
    listener.listen(1)
    port = listener.getsockname()[1]
    held = []
    done = threading.Event()

    def stall():
        try:
            conn, _ = listener.accept()
            held.append(conn)
            done.wait(5)
        except OSError:
            pass

    thread = threading.Thread(target=stall, daemon=True)
    thread.start()
    try:
        worker = fx.worker(
            broker_url=f"http://127.0.0.1:{port}/cap/{'c' * 64}",
            settings=sleep_model.ModelSettings(MODEL, timeout_seconds=0.15),
        )
        segment = worker.claim_segment()
        settled = []
        settle = sleep.settle_attempt

        def record_attempt(db, attempt, tokens, complete, phase):
            reservation, = db.execute('SELECT tokens FROM attempts WHERE id=?', (attempt,)).fetchone()
            settled.append((tokens, complete, phase))
            assert tokens == reservation > 0
            settle(db, attempt, tokens, complete, phase)

        monkeypatch.setattr(sleep, 'settle_attempt', record_attempt)
        summary = worker.consolidate(segment)
        assert (summary['disposition'], summary['reason'], summary['spend_usd']) == (
            'failed', 'sleep_model_transport_timeout', None)
        assert settled == [(summary['tokens']['sleep_tokens'], False, 'failed')]
        assert summary['tokens']['sleep_usage_complete'] is False
        assert worker.claim_segment().segment_id == segment.segment_id
    finally:
        done.set()
        for conn in held:
            conn.close()
        listener.close()
        thread.join(timeout=2)


@pytest.mark.parametrize('broker_revokes', [True, False], ids=['broker-revocation', 'lineage-pause'])
def test_sleep_does_not_release_a_segment_after_pause_cuts_the_response(tmp_path, monkeypatch, broker_revokes):
    fixture, worker, broker, upstream = model_fixture(tmp_path)
    segment = worker.claim_segment()
    partial = b'{"choices":['

    def cut_response(handler, _number):
        handler.send_response(200)
        handler.send_header('content-type', 'application/json')
        handler.send_header('content-length', '4096')
        handler.end_headers()
        handler.wfile.write(partial)
        handler.connection.settimeout(5)
        if broker_revokes:
            if handler.connection.recv(1) == b'':
                upstream.disconnected.set()
        else:
            handler.close_connection = True

    upstream.script = cut_response
    write = broker._write_chunk

    def revoke_after_write(handler, job, pending):
        wrote_partial = bytes(pending) == partial
        write(handler, job, pending)
        if wrote_partial:
            if broker_revokes:
                broker.revoke_all()
            else:
                fixture.lineage.record_paused_terminal(fixture.run.directory, reason='operator pause')

    monkeypatch.setattr(broker, '_write_chunk', revoke_after_write)
    try:
        summary = worker.consolidate(segment)
        reason = 'sleep_broker_refused:broker-revoked' if broker_revokes else 'claim_paused_terminal'
        assert summary['disposition'] == 'failed' and summary['reason'] == reason
        if broker_revokes:
            assert upstream.disconnected.wait(1)
            assert worker.claim_segment() is None
        assert summary['tokens']['sleep_usage_complete'] is False
        assert summary['tokens']['sleep_attempts'] == len(upstream.seen) == 1
        with worker.state.locked(CLAIM) as db:
            assert db.execute('SELECT status FROM segments WHERE id=?', (segment.segment_id,)).fetchone()[0] == 'done'
    finally:
        broker.shutdown()
        upstream.close()
        fixture.close()


# ---------------------------------------------------------------------------------- the gate


def test_gate_refuses_retired_and_other_non_closed_proposal_shapes():
    doc = document()
    for malformed in (doc, {'notes': doc}, dict(notes_proposal(doc), extra=True), None):
        _, disposition, reason, _, _ = sleep_gate.evaluate(
            malformed, current=None, digest=None, world=doc['world'], lineage=doc['lineage'],
            lineage_key=doc['lineage_key'], observations={})
        assert (disposition, reason) == ('rejected', 'invalid_operational_notes')


@pytest.mark.parametrize('guidance', [
    'Maintain a skills library and patch the code, then update the weights.',
    'skill library', 'skill file', 'code patch', 'rewrite code', 'modify code', 'weight update',
    'fine-tune', 'finetune', 'gradient update', 'LoRA',
])
def test_deferred_modes_refuse_reworded_guidance(guidance):
    doc = document(records=[record(guidance=guidance)])
    _, disposition, reason, _, _ = sleep_gate.evaluate(notes_proposal(doc), current=None, digest=None, world=doc['world'],
        lineage=doc['lineage'], lineage_key=doc['lineage_key'], observations={})
    assert (disposition, reason) == ('rejected', 'deferred_rsi_mode_refused')


def test_a_rejection_is_recorded_in_the_published_ledger_and_a_duplicate_is_inactive(fx):
    worker = fx.worker()
    segment = worker.claim_segment()
    candidate = fx.candidate(worker, segment)
    candidate['skill_files'] = ['change']
    original = segment
    first = worker.consolidate(segment, candidate=notes_proposal(candidate))
    assert first['reason'] == 'deferred_rsi_mode_refused'
    pointer = fx.lineage.read_notes_head()
    pinned = sleep.read_notes(fx.lineage, pointer['notes_sha256'], world=WORLD, label=LABEL)
    assert pinned['records'] == []
    assert [row['fingerprint'] for row in pinned['rejection_ledger']] == [first['gate']['candidate_fingerprint']]
    repeat = fx.candidate(worker, original)  # the same delta, rebuilt on the revision that recorded its rejection
    repeat['skill_files'] = ['change']
    observations = original.observations
    _, disposition, reason, _, gate = sleep_gate.evaluate(
        notes_proposal(repeat), current=pinned, digest=pointer['notes_sha256'], world=WORLD, lineage=LABEL,
        lineage_key=fx.lineage.key, observations=observations)
    assert (disposition, reason) == ('rejected', 'duplicate_rejected_fingerprint')
    assert gate['candidate_fingerprint'] == first['gate']['candidate_fingerprint']
    assert fx.lineage.read_notes_head() == pointer  # a duplicate never reaches the CAS


def test_a_historical_wave_six_rejection_stays_readable_in_the_ledger():
    """Persisted `operational-notes/2` ledgers may hold a reason code that Sleep does not emit."""
    entry = dict(fingerprint='f' * 64, reason_code='step_153_counterexample_failed',
                 detail='Historical Wave 6 refusal.', sleep_id='historical', recorded_wall=1000.0)
    historical = dict(document(records=[]), rejection_ledger=[entry])
    historical['token_count'] = notes.estimate_tokens(historical)
    assert notes.validate(historical)['rejection_ledger'] == [entry]


def test_production_sleep_sources_carry_no_run_or_game_vocabulary():
    """P-GENERALITY: the shared Sleep path holds no recorded session, game object or one-run probe."""
    fixture = re.compile(
        r'\b(?:302f07e3e84b502cfe9822e8ab997ffe|WAVE_SIX|LIGHT_SUBJECT|LIGHT_OFF|LIGHT_ON|'
        r'step_153|wave[ _-]?(?:six|6)|cell\s*phone|flashlight)\b', re.IGNORECASE,
    )
    for module in (sleep_gate, sleep, sleep_model):
        assert fixture.findall(Path(module.__file__).read_text()) == [], module.__name__


@pytest.mark.parametrize('changes, disposition, reason', [
    (dict(id='backdated-note', last_verified_revision=2), 'rejected', 'invalid_operational_notes'),
    (dict(id='late-verification', created_revision=2, last_verified_revision=2), 'published', None),
    (dict(created_revision=2, last_verified_revision=2), 'rejected', 'neighboring_context_regression'),
    (dict(last_verified_revision=2), 'published', None),
    (dict(guidance='Read the visible indicator.', last_verified_revision=1), 'rejected', 'invalid_operational_notes'),
    (dict(guidance='Read the visible indicator.', last_verified_revision=2), 'published', None),
])
def test_note_revision_integrity_and_verified_revisions(changes, disposition, reason):
    prior = record()
    current = document(records=[prior])
    digest = hashlib.sha256(notes.encoded(current)).hexdigest()
    changed = dict(prior, **changes)
    records = [prior, changed] if changed['id'] != prior['id'] else [changed]
    doc = document(records=records, parent=digest, revision=2)
    anchors = {prior['temporal_anchor']['source_id']: sleep_gate.Observation(
        'a' * 32, 1, 'b' * 64, 50., verified_evidence=('Actions: key UP',), mechanically_grounded=True)}
    result, state, reported, _, gate = sleep_gate.evaluate(notes_proposal(doc), current=current, digest=digest, world=doc['world'],
        lineage=doc['lineage'], lineage_key=doc['lineage_key'], observations=anchors)
    assert (state, reported) == (disposition, reason)
    if disposition == 'published':
        assert result == doc and (gate['probes_run'], gate['probes_passed']) == (2, 2)


def test_an_explicit_verified_prune_and_an_unverified_source(fx):
    old = record(identity='retire-only', session=fx.session, op_seq=3, source_id=f'{fx.session}-3',
                 source_sha256=hashlib.sha256(b'x').hexdigest())
    before = document(WORLD, LABEL, records=[old])
    digest = hashlib.sha256(notes.encoded(before)).hexdigest()
    after = document(WORLD, LABEL, records=[], parent=digest, revision=2)
    prune = {key: old[key] for key in ('id', 'temporal_anchor', 'provenance')}
    seen = {old['temporal_anchor']['source_id']: sleep_gate.Observation(
        fx.session, 3, old['temporal_anchor']['source_sha256'], old['temporal_anchor']['observed_wall'],
        verified_evidence=('Actions: key UP',), mechanically_grounded=True)}
    document_, disposition, reason, _, _ = sleep_gate.evaluate(
        dict(notes=after, prunes=[prune], evidence_resolved=True), current=before, digest=digest, world=WORLD, lineage=LABEL,
        lineage_key=before['lineage_key'], observations=seen)
    assert (disposition, reason) == ('published', None) and document_ == after
    _, disposition, reason, _, _ = sleep_gate.evaluate(
        dict(notes=after, prunes=[prune], evidence_resolved=True), current=before, digest=digest, world=WORLD, lineage=LABEL,
        lineage_key=before['lineage_key'], observations={})
    assert (disposition, reason) == ('rejected', 'neighboring_context_regression')
    weak = {source: replace(item, verified_evidence=(), mechanically_grounded=False, fallible_evidence=('Actor report.',))
            for source, item in seen.items()}
    _, disposition, reason, _, _ = sleep_gate.evaluate(
        dict(notes=after, prunes=[prune], evidence_resolved=True), current=before, digest=digest, world=WORLD, lineage=LABEL,
        lineage_key=before['lineage_key'], observations=weak)
    assert (disposition, reason) == ('rejected', 'neighboring_context_regression')


def test_sleep_publishes_an_existing_notes_prune_from_the_closed_proposal_envelope(fx, monkeypatch):
    worker = fx.worker(broker_url='unused', settings=sleep_model.ModelSettings(MODEL))
    first = worker.claim_segment()
    initial = fx.candidate(worker, first)
    assert worker.consolidate(first, candidate=notes_proposal(initial))['disposition'] == 'published'
    tip = fx.lineage.read_notes_head()['notes_sha256']
    fx.settle(2)
    later = worker.claim_segment()
    source, observation = next(iter(later.observations.items()))
    later.observations[source] = replace(observation, fallible_evidence=('The earlier scope is obsolete here.',))
    proposal = compact(prunes=[dict(id=initial['records'][0]['id'], source_id=source, provenance=provenance())])

    def model(_url, body, **kwargs):
        packet = json.loads(json.loads(body)['messages'][1]['content'])
        assert [row['id'] for row in packet['notes']] == [row['id'] for row in initial['records']]
        reply = dict(choices=[dict(message=dict(content=json.dumps(proposal)))])
        return sleep_model.Reply(sleep_model._proposal(reply), 40, None, spend_usd='0')

    with worker.state.locked(CLAIM) as db:
        db.execute('UPDATE progress SET wake_tokens=1000000')
    monkeypatch.setattr(sleep_model, 'call', model)
    summary = worker.consolidate(later)
    assert summary['disposition'] == 'published' and summary['notes_base'] == tip
    published = sleep.read_notes(fx.lineage, summary['notes_sha256'], world=WORLD, label=LABEL)
    assert published['records'] == [] and published['revision'] == 2 and published['parent_sha256'] == tip


def test_sleep_published_revision_reaches_the_node_wake_startup_reader_byte_exactly(fx):
    worker = fx.worker()
    segment = worker.claim_segment()
    candidate = fx.candidate(worker, segment, guidance='Check the café’s visible latch.')
    summary = worker.consolidate(segment, candidate=notes_proposal(candidate))
    assert summary['disposition'] == 'published'
    digest = fx.lineage.read_notes_head()['notes_sha256']
    assert digest == summary['notes_sha256']
    manifest = fx.tmp_path/'frozen.json'
    manifest.write_text(json.dumps(dict(schema=PLAYER_HOST_INPUTS, session=fx.session, actor_id='actor-2',
                                        operational_notes_sha256=digest)))
    delivered = subprocess.run(['node', '--input-type=module', '-e', """
        import { readFile } from 'node:fs/promises';
        import { readOperationalNotes } from './tools/player_host/operational-notes.mjs';
        const [manifest, notes, session] = process.argv.slice(1);
        process.stdout.write(await readOperationalNotes({
          '--inputs-manifest': manifest, '--operational-notes': notes,
          '--session': session, '--actor-id': 'actor-2',
        }, readFile));
    """, str(manifest), str(sleep.notes_path(fx.lineage, digest)), fx.session],
        cwd=Path(__file__).resolve().parents[1], check=True, capture_output=True, timeout=15)
    assert delivered.stdout == notes.render_operational_notes_block(candidate, digest).encode()
    assert delivered.stdout.startswith(b'<<<BEGIN NON-AUTHORITATIVE OPERATIONAL NOTES')
    assert delivered.stdout.endswith(b'<<<END NON-AUTHORITATIVE OPERATIONAL NOTES>>>')


def test_the_retired_sleep_one_surface_is_gone():
    assert sleep.SCHEMA == 'sleep-consolidation/2'
    for name in ('read_wake_range', 'frozen_manifest', 'consolidate', 'RANGES_SCHEMA', 'WakeRun'):
        assert not hasattr(sleep, name)
    assert not (Path(sleep.__file__).parent / 'groom.py').exists()
    assert not hasattr(wake_metrics, 'measure_wake') and not hasattr(sleep_model, 'ModelProxy')


@pytest.mark.parametrize('handoff', [False, True], ids=['initial-start', 'mid-lease-handoff'])
def test_sleep_published_private_notes_never_reach_received_text_or_projected_traces(fx, tmp_path, handoff):
    from harness.trace.projection import project  # noqa: PLC0415
    from tests.test_trace_projection import NOTES_SENTINEL, all_bytes, make_long_session  # noqa: PLC0415
    worker = fx.worker()
    segment = worker.claim_segment()
    candidate = fx.candidate(worker, segment, guidance=NOTES_SENTINEL.replace(':', ''))
    assert worker.consolidate(segment, candidate=notes_proposal(candidate))['disposition'] == 'published'
    pointer = fx.lineage.read_notes_head()
    actors = ('actor-1', 'actor-2') if handoff else ('actor-1',)
    projected = make_long_session(tmp_path / 'projected', steps=2, actors=actors)
    published = sleep.notes_path(fx.lineage, pointer['notes_sha256']).read_bytes()
    assert NOTES_SENTINEL.replace(':', '').encode() in published  # the real Sleep revision carries the sentinel
    for directory in actors:
        for name in ('operational-notes.json', 'operational-notes-part-1.txt'):
            (projected / 'actors' / directory / name).write_bytes(published)
    (projected / 'operational-notes.json').write_bytes(published)
    (projected / 'notes-head.json').write_bytes((fx.lineage.path / 'notes-head.json').read_bytes())
    out = tmp_path / 'projected-out'
    project([projected], out)
    assert NOTES_SENTINEL.replace(':', '').encode() not in all_bytes(out)
    assert not [p for p in out.rglob('*') if 'operational-notes' in p.name or p.name == 'notes-head.json']
    for directory in actors:
        assert (out / 's1' / directory / 'received.txt').read_text() == f'Play the game as {directory}.'


def test_default_frozen_inputs_exist_and_the_pin_binds_the_claim():
    binding = sleep.Binding('a' * 32, CLAIM, MANIFEST, None)
    other = sleep.Binding('a' * 32, '7' * 32, MANIFEST, None)
    assert 'tools/player_host/operational-notes.mjs' in sleep.FROZEN_FILES
    assert sleep.pinned_inputs(binding) == sleep.pinned_inputs(binding) != sleep.pinned_inputs(other)


def write_production_trace(fixture, *, intent='Check the visible latch.', extra=None):
    directory = fixture.run.directory/'actors'/'actor-1'
    rows = [dict(type='host-start', schema='player-host/20', telemetry_version=20,
                 actor_id='actor-1', session=fixture.session)]
    for op_seq in range(1, fixture.run.count + 1):
        request = f'request-{op_seq}'
        call = f'call-{op_seq}'
        tool = 'computer_input' if extra is not None and op_seq == 1 else 'computer_observe'
        rows.extend([
            dict(type='request-start', request_id=request, purpose='player'),
            response(request, usage(40_000, 10_000)),
            dict(type='tool-start', tool=tool, request_id=request, tool_call_id=call, arguments=dict(intent=intent)),
            dict(type='tool-result', tool=tool, request_id=request, tool_call_id=call, result=dict(
                isError=False, structuredContent=dict(schema='player-computer-operation/2',
                                                      operation_id=f'op-{op_seq}', status='completed'))),
        ])
        if extra is not None and op_seq == 1:
            rows.extend(dict(event, request_id=request) for event in extra)
    # The last attempt has no subsequent foreground request and is still open.
    write_trace(directory/'host.jsonl', rows)


@pytest.mark.parametrize('verified', [True, False])
def test_closed_wake_batches_use_positive_lower_bound_with_missing_usage(fx, monkeypatch, verified):
    write_production_trace(fx)
    path = fx.run.directory / 'actors' / 'actor-1' / 'host.jsonl'
    header, *rows = [json.loads(line) for line in path.read_text().splitlines()]
    refused = response('refused')
    if verified:
        refused.update(cost_source='pre-dispatch-refusal', upstream_dispatched=False, reported_cost_usd='0')
    path.unlink()
    write_trace(path, [header, dict(type='request-start', purpose='player', request_id='refused'), refused, *rows])
    worker = sleep.Sleep(fx.lineage, fx.run.directory, session=fx.session, world=WORLD, label=LABEL,
                         broker_url='unused', settings=sleep_model.ModelSettings(MODEL))
    monkeypatch.setattr(sleep_model, 'call', lambda *args, **kwargs: sleep_model.Reply(
        compact(resolved=False), 40, None, spend_usd='0'))
    summary = worker.consolidate(worker.claim_segment())
    assert summary['reason'] == 'noisy_or_unresolved_evidence'
    tokens = summary['tokens']
    assert tokens['wake_foreground_tokens'] == 11 * 50_000 and tokens['wake_usage_complete'] is verified
    assert tokens['sleep_attempts'] == 1


def test_grounded_empty_seed_joins_settled_store_and_closed_trace_on_reclaim(tmp_path, monkeypatch):
    fixture = Fixture(tmp_path, count=0)
    actor_dir = fixture.run.directory/'actors'/'actor-1'
    typed = 'typed private prose'
    private = 'Private note guidance'
    begin = fixture.run.store.begin
    actions = [
        dict(type='key', key='UP', modifiers=['SHIFT']),
        dict(type='click', button='left', x=12, y=14),
        dict(type='wait', seconds=0.5),
        dict(type='text', text=typed),
    ]
    try:
        with monkeypatch.context() as patch:
            patch.setattr(fixture.run.store, 'begin',
                          lambda operation, _, **kwargs: begin(dict(operation, kind='input'), actions, **kwargs))
            _, identity, source = fixture.run.begin(frame=True)
        fixture.run.store.finish(dict(operation_id=identity, actor_id='actor-1', status='completed',
                                      receipts=[dict(disposition='delivered', emitted_events=2)]))
        fixture.settle(2)
        write_production_trace(fixture, extra=[
            dict(type='tool-refused', tool='computer_input', tool_call_id='blocked', reason='uncertain-input'),
            dict(type='tool-result', tool='computer_input', tool_call_id='error', result=dict(
                isError=True, structuredContent=dict(reason='Input exceeds bounds'))),
            dict(type='tool-start', tool='computer_observe', tool_call_id='private', arguments=dict(intent=private)),
            dict(type='player-finish', report='The access panel is open.', source_ids=[source]),
        ])
        raw = notes.encoded(document(records=[record(guidance=private)]))
        (actor_dir/'operational-notes.json').write_bytes(raw)
        (actor_dir/'frozen.json').write_text(json.dumps(dict(operational_notes_sha256=hashlib.sha256(raw).hexdigest())))
        worker = sleep.Sleep(fixture.lineage, fixture.run.directory, session=fixture.session, world=WORLD, label=LABEL,
                             broker_url='unused', settings=sleep_model.ModelSettings(MODEL))
        first = worker.claim_segment()
        with worker.state.locked(CLAIM) as db:
            sleep.finish_segment(db, first.segment_id, 'failed', 'sleep_model_failed', release=True)
        segment = worker.claim_segment()
        assert segment.segment_id == first.segment_id and segment.observations == first.observations
        observation = segment.observations[source]
        verified = ' '.join(observation.verified_evidence)
        fallible = ' '.join(observation.fallible_evidence)
        assert all(text in verified for text in ('input settled as completed', "key SHIFT+'UP'", 'click (12, 14)',
                                                 'wait 0.5s', f'type {len(typed)} code points', 'delivered (2 events)'))
        assert all(text in fallible for text in ('intent: Check the visible latch.', 'refused: uncertain-input',
                                                  'reported an error: Input exceeds bounds',
                                                  'Actor finish report: The access panel is open.'))
        assert 'Check the visible latch.' not in verified and private not in fallible

        candidate = fixture.candidate(worker, segment, seq=1, authority_tier='OBSERVED_VERIFIED')
        proposal = dict(notes=candidate, prunes=[], evidence_resolved=True)
        gate_args = dict(current=None, digest=None, world=WORLD, lineage=LABEL, lineage_key=fixture.lineage.key)
        for unverified in (replace(observation, verified_evidence=(), mechanically_grounded=False),
                           replace(observation, verified_evidence=(), fallible_evidence=(), mechanically_grounded=False)):
            assert sleep_gate.evaluate(proposal, observations={source: unverified}, **gate_args)[1:3] == (
                'rejected', 'unverified_source')
        candidate['records'][0]['authority_tier'] = 'AGENT_HYPOTHESIS'
        candidate['token_count'] = notes.estimate_tokens(candidate)
        assert sleep_gate.evaluate(proposal, observations={source: observation}, **gate_args)[1:3] == ('published', None)

        def model(_url, body, **kwargs):
            packet = json.loads(json.loads(body)['messages'][1]['content'])
            assert packet['notes'] == []
            item = next(row for row in packet['observations'] if row['source_id'] == source)
            assert item['verified_evidence'] == list(observation.verified_evidence)
            assert item['fallible_evidence'] == list(observation.fallible_evidence)
            assert typed.encode() not in body and private.encode() not in body
            return sleep_model.Reply(compact(upserts=[upsert(source)]), 40, None, spend_usd='0')

        monkeypatch.setattr(sleep_model, 'call', model)
        summary = worker.consolidate(segment)
        assert summary['disposition'] == 'published' and summary['tokens']['sleep_attempts'] == 1
        published = sleep.read_notes(fixture.lineage, summary['notes_sha256'], world=WORLD, label=LABEL)
        # The host materialized the record: copied revision fields, the supplied anchor and its own model ID.
        assert published['records'] == [dict(candidate['records'][0], provenance=dict(
            candidate['records'][0]['provenance'], model_id=MODEL))]
        assert set(summary['input_diagnostics']) == {
            'observation_count', 'supplied_observation_count', 'supplied_op_seq_range',
            'prompt_bytes', 'max_completion_tokens'}
    finally:
        fixture.close()


def test_retained_frames_without_semantic_wake_evidence_abstain(fx, monkeypatch):
    write_production_trace(fx, intent=None)
    worker = sleep.Sleep(fx.lineage, fx.run.directory, session=fx.session, world=WORLD, label=LABEL,
                         broker_url='unused', settings=sleep_model.ModelSettings(MODEL))
    segment = worker.claim_segment()
    assert segment.observations and all(not item.verified_evidence and not item.grounded
                                        for item in segment.observations.values())
    dispatched = []
    monkeypatch.setattr(sleep_model, 'call', lambda *args, **kwargs: dispatched.append(args))
    summary = worker.consolidate(segment)
    assert (summary['disposition'], summary['reason'], summary['spend_usd']) == (
        'abstained', 'no_grounded_wake_evidence', '0')
    assert not dispatched and summary['tokens']['sleep_attempts'] == 0


def test_joined_observe_only_intent_supports_a_hypothesis_but_not_verified_notes(fx):
    intent = 'The door is locked from the inside.'
    write_production_trace(fx, intent=intent)
    worker = sleep.Sleep(fx.lineage, fx.run.directory, session=fx.session, world=WORLD, label=LABEL)
    segment = worker.claim_segment()
    observations = segment.observations
    source = f'{fx.session}-1'
    item = observations[source]
    assert item.verified_evidence == () and not item.mechanically_grounded
    assert item.fallible_evidence == (f'computer_observe intent: {intent}',)
    gate_args = dict(current=None, digest=None, world=WORLD, lineage=LABEL, lineage_key=fx.lineage.key)
    verified = notes_proposal(fx.candidate(worker, segment, seq=1, guidance=intent, authority_tier='OBSERVED_VERIFIED'))
    hypothesis = notes_proposal(fx.candidate(worker, segment, seq=1, guidance=intent))
    assert sleep_gate.evaluate(verified, observations=observations, **gate_args)[1:3] == (
        'rejected', 'unverified_source')
    boilerplate = {source: replace(item, verified_evidence=('observe settled as completed',))}
    assert sleep_gate.evaluate(verified, observations=boilerplate, **gate_args)[1:3] == (
        'rejected', 'unverified_source')
    assert worker.consolidate(segment, candidate=hypothesis)['disposition'] == 'published'


@pytest.mark.parametrize('pin', ['missing-file', 'mismatched-file', 'symlink-manifest', 'symlink-notes', 'null', 'no-manifest'])
def test_wake_notes_filter_requires_the_declared_frozen_digest(fx, pin, tmp_path):
    write_production_trace(fx)
    actor_dir = fx.run.directory/'actors'/'actor-1'
    target = tmp_path/'external-target.json'
    target.write_bytes(notes.encoded(document()))
    if pin == 'symlink-manifest':
        (actor_dir/'frozen.json').symlink_to(target)
    elif pin != 'no-manifest':
        digest = None if pin == 'null' else 'a' * 64
        (actor_dir/'frozen.json').write_text(json.dumps(dict(operational_notes_sha256=digest)))
    if pin == 'mismatched-file':
        (actor_dir/'operational-notes.json').write_bytes(notes.encoded(document()))
    elif pin == 'symlink-notes':
        (actor_dir/'operational-notes.json').symlink_to(target)
    worker = sleep.Sleep(fx.lineage, fx.run.directory, session=fx.session, world=WORLD, label=LABEL)
    if pin == 'symlink-manifest':
        with pytest.raises(ValueError, match='regular Wake evidence file'):
            worker.claim_segment()
    elif pin in ('missing-file', 'mismatched-file', 'symlink-notes'):
        with pytest.raises(ValueError, match='frozen actor digest'):
            worker.claim_segment()
    else:
        assert worker.claim_segment().observations


def test_a_full_rejection_ledger_stays_host_owned_and_bad_envelopes_deduplicate():
    ledger = [dict(fingerprint=f'{i:064x}', reason_code='invalid_operational_notes', detail='x' * 240,
                   sleep_id=f'sleep-{i}', recorded_wall=1000.0 + i) for i in range(notes.MAX_REJECTIONS)]
    seed = dict(document(records=[]), rejection_ledger=ledger)
    seed['token_count'] = notes.estimate_tokens(seed)
    observation = sleep_gate.Observation('a' * 32, 1, 'b' * 64, 1000.0, verified_evidence=('input settled as completed',),
                                         mechanically_grounded=True)
    prepared = sleep_model.prepare(sleep_model.ModelSettings('model'), seed=seed,
                                   observations={'src-1': observation}, token_budget=200_000)
    assert prepared is not None
    wire, _ = prepared
    # Neither the prompt nor the completion floor carries the ledger; materialization copies it verbatim.
    assert ledger[0]['fingerprint'].encode() not in wire and b'rejection_ledger' not in wire
    assert sleep_model.completion_floor(seed) == sleep_model.completion_floor(document(records=[]))
    materialized = sleep_model.materialize(compact(resolved=False), seed=seed, supplied={'src-1': observation},
                                           model='model')
    assert materialized['notes'] == seed
    bad = {'notes': seed}
    _, disp1, reason1, _, gate1 = sleep_gate.evaluate(
        bad, current=seed, digest='c' * 64, world=WORLD, lineage=LABEL, lineage_key=seed['lineage_key'],
        observations={'src-1': observation})
    assert (disp1, reason1) == ('rejected', 'invalid_operational_notes')
    with_bad = dict(seed, rejection_ledger=[*seed['rejection_ledger'][:-1], dict(
        fingerprint=gate1['candidate_fingerprint'], reason_code=reason1, detail='bad', sleep_id='s', recorded_wall=2000.0)])
    _, disp2, reason2, _, _ = sleep_gate.evaluate(
        bad, current=with_bad, digest='c' * 64, world=WORLD, lineage=LABEL, lineage_key=seed['lineage_key'],
        observations={'src-1': observation})
    assert (disp2, reason2) == ('rejected', 'duplicate_rejected_fingerprint')


def test_handoff_without_its_own_frame_preserves_the_distinction_between_settlement_and_report(tmp_path):
    fixture = Fixture(tmp_path, count=1)
    context = 'd' * 32
    report = 'I left the access panel open.'
    payload = json.dumps(dict(context_id=context, session=fixture.session, actor_id='actor-1', summary=report)).encode()
    context_dir = fixture.run.directory/'contexts'
    context_dir.mkdir()
    (context_dir/f'{context}.json').write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    handoff = dict(session=fixture.session, actor_id='actor-1', context_id=context, context_sha256=digest)
    try:
        operation = dict(operation_id='op-2', actor_id='actor-1', kind='handoff', created_wall=1002.)
        fixture.run.store.begin(operation, None, deadline=1e12)
        fixture.run.store.finish(dict(operation, status='sealed', handoff=handoff), seal_actor=True)
        fixture.run.store.seal_and_close()
        write_production_trace(fixture, intent=None)
        write_trace(fixture.run.directory/'actors'/'actor-1'/'host.jsonl', [
            dict(type='request-start', request_id='last', purpose='player'),
            response('last', usage(40_000, 10_000)),
            dict(type='tool-result', tool='player_handoff', tool_call_id='seal', request_id='last', result=dict(
                isError=False, structuredContent=dict(operation_id='op-2', status='sealed'))),
            dict(type='handoff', request_id='last', tool_call_id='seal', handoff_id='op-2', **handoff),
            dict(type='settled'),
        ])
        worker = sleep.Sleep(fixture.lineage, fixture.run.directory, session=fixture.session, world=WORLD, label=LABEL)
        segment = worker.claim_segment()
        assert segment.op_seq_range == (1, 2)
        observation, = segment.observations.values()
        assert observation.op_seq == 1 and observation.grounded
        assert observation.fallible_evidence == (f'Later handoff at op_seq 2: Actor reported handoff: {report}',)
        assert observation.nearby_operations == ('op_seq 2: handoff settled as sealed',)
        assert not observation.mechanically_grounded and not observation.verified_evidence
        assert report not in ' '.join((*observation.verified_evidence, *observation.nearby_operations))
    finally:
        fixture.close()


@pytest.mark.parametrize('recollected', ['op-1', 'op-3', 'unknown'])
def test_wake_advances_past_recollection_only_for_an_already_claimed_operation(tmp_path, recollected):
    fixture = Fixture(tmp_path, count=2)
    worker = sleep.Sleep(fixture.lineage, fixture.run.directory, session=fixture.session, world=WORLD, label=LABEL)
    trace = fixture.run.directory/'actors'/'actor-1'/'host.jsonl'

    def start(n):
        return dict(type='request-start', request_id=f'r{n}', purpose='player')

    def result(n, identity, tool):
        return dict(type='tool-result', tool=tool, request_id=f'r{n}', result=dict(
            isError=False, structuredContent=dict(schema='player-computer-operation/2', operation_id=identity)))

    try:
        write_trace(trace, [
            dict(type='host-start', schema='player-host/20', telemetry_version=20, actor_id='actor-1',
                 session=fixture.session),
            start(1), response('r1', usage()), result(1, 'op-1', 'computer_observe'), start(2),
        ])
        assert worker.claim_segment().op_seq_range == (1, 1)
        with worker.state.locked(CLAIM) as db:
            previous = db.execute('SELECT offset FROM wake_offsets').fetchone()[0]
        fixture.settle()
        write_trace(trace, [
            response('r2', usage()), result(2, recollected, 'computer_result'),
            start(3), response('r3', usage()), result(3, 'op-2', 'computer_observe'), start(4),
        ])
        second = worker.claim_segment()
        with worker.state.locked(CLAIM) as db:
            current = db.execute('SELECT offset FROM wake_offsets').fetchone()[0]
        if recollected == 'op-1':
            assert second.op_seq_range == (2, 2) and second.attempt_range == (2, 3)
            assert current > previous
        else:
            assert second is None and current == previous
    finally:
        fixture.close()


@pytest.mark.parametrize('mode', ['no-model', 'no-mode', 'invalid-json', 'invalid-envelope'])
def test_sleep_cli_rejects_invalid_mode_or_candidate_before_claiming(fx, capsys, mode):
    write_production_trace(fx)
    args = ['--runtime-root', str(fx.lineage.runtime), '--run', str(fx.run.directory),
            '--session', fx.session, '--world', WORLD, '--lineage', LABEL]
    if mode in ('no-model', 'no-mode'):
        if mode == 'no-model':
            args.extend(['--broker-url', f"http://127.0.0.1:9/cap/{'c' * 64}"])
        with pytest.raises(SystemExit) as exc:
            sleep.main(args)
        assert exc.value.code == 2
        assert 'provide both --broker-url and --model, or provide --candidate-notes' in capsys.readouterr().err
    else:
        candidate = fx.tmp_path / 'invalid-notes.json'
        candidate.write_text('{' if mode == 'invalid-json' else '{}')
        assert sleep.main([*args, '--candidate-notes', str(candidate)]) == 2
        assert capsys.readouterr().err.startswith('sleep: ')
    assert not fx.worker().state.directory.exists()


@pytest.mark.parametrize('revoked', [False, True], ids=['reaches-model', 'broker-402'])
def test_sleep_cli_derives_closed_wake_evidence_and_writes_the_summary(tmp_path, monkeypatch, revoked):
    fixture = Fixture(tmp_path)
    write_production_trace(fixture)
    seed = fixture.worker()._seed(None, None)
    assert seed['records'] == [] and seed['token_count'] == 0
    upstream, broker, url = stand_in(tmp_path, content=compact(resolved=False))
    replies = []
    call = sleep_model.call

    def observe_reply(*args, **kwargs):
        reply = call(*args, **kwargs)
        replies.append(reply)
        return reply

    monkeypatch.setattr(sleep_model, 'call', observe_reply)
    if revoked:
        broker.revoke_all()
    output = tmp_path/'output'
    arguments = ['--runtime-root', str(fixture.lineage.runtime), '--run', str(fixture.run.directory),
                 '--session', fixture.session, '--world', WORLD, '--lineage', LABEL, '--broker-url', url,
                 '--model', MODEL, '--out', str(output)]
    try:
        assert sleep.main(arguments) == int(revoked)
        summary = json.loads((output/'sleep-summary.json').read_bytes())
        assert summary['schema'] == 'sleep-consolidation/2'
        segment_id = summary['wake_segment']['segment_id']
        receipt = fixture.lineage.path / 'sleep' / fixture.session / 'segments' / f'{segment_id}.json'
        assert receipt.read_bytes() == (output/'sleep-summary.json').read_bytes()
        assert summary['wake_segment']['op_seq_range'] == summary['wake_segment']['attempt_range'] == [1, 11]
        assert summary['provenance']['manifest_sha256'] == MANIFEST and summary['provenance']['claim_id'] == CLAIM
        assert summary['tokens']['wake_foreground_tokens'] == 11 * 50_000
        assert summary['notes_sha256'] is None
        if revoked:
            assert [reply.status for reply in replies] == [402]
            assert summary['disposition'] == 'failed' and summary['reason'] == 'sleep_broker_refused:broker-revoked'
            assert summary['spend_usd'] == '0'
            assert summary['tokens']['sleep_tokens'] == 0
            assert summary['tokens']['sleep_usage_complete'] is True
            assert upstream.seen == []
            assert sleep.main(arguments) == 0
            assert len(replies) == 1
        else:
            assert [reply.status for reply in replies] == [200]
            assert summary['disposition'] == 'abstained' and summary['reason'] == 'noisy_or_unresolved_evidence'
            assert summary['spend_usd'] == '0.0001' and summary['tokens']['sleep_tokens'] == 40
            assert summary['gate']['passed'] is False
            request, = upstream.seen
            # The real broker forwards the strict JSON Schema response format upstream unchanged.
            assert request['body']['response_format'] == sleep_model.RESPONSE_FORMAT
            assert request['body']['response_format']['json_schema']['strict'] is True
            packet = json.loads(request['body']['messages'][1]['content'])
            assert packet['context'] == [] and packet['notes'] == []
            assert {row['op_seq'] for row in packet['observations']} == set(range(1, 12))
            # Host-owned anchor fields never reach the model.
            assert all(not row['verified_evidence'] and row['fallible_evidence']
                       and not {'session', 'source_sha256', 'observed_wall'} & row.keys()
                       for row in packet['observations'])
            diagnostics = summary['input_diagnostics']
            assert diagnostics['observation_count'] == diagnostics['supplied_observation_count'] == 11
            assert diagnostics['supplied_op_seq_range'] == [1, 11]
            assert diagnostics['prompt_bytes'] > 0 and diagnostics['max_completion_tokens'] > 0
    finally:
        broker.shutdown()
        upstream.close()
        fixture.close()


@pytest.mark.parametrize('phase', ['reserved', 'dispatched'])
def test_expired_sleep_claim_requeues_exact_range_and_settles_the_reservation(fx, phase):
    worker = fx.worker()
    original = worker.claim_segment()
    with worker.state.locked(CLAIM) as db:
        db.execute('INSERT INTO attempts VALUES(?,?,?,?,0)', ('interrupted', original.segment_id, 80, phase))
        db.execute('UPDATE progress SET sleep_tokens=80, sleep_attempts=1, incomplete_attempts=1')
        db.execute('UPDATE segments SET lease_until=0, attempt_count=1')
    restarted = fx.worker()
    recovered = restarted.claim_segment()
    assert recovered.row() == original.row() and recovered.lease_id != original.lease_id
    totals = sleep.totals(restarted.state.read())
    assert totals['sleep_tokens'] == (0 if phase == 'reserved' else 80)
    assert totals['sleep_usage_complete'] is (phase == 'reserved')
    binding, _ = sleep.read_binding(fx.lineage, fx.session)
    worker._finish(binding, original, 'interrupted', 'failed', 'old lease')
    with restarted.state.locked(CLAIM) as db:
        assert db.execute('SELECT lease_id FROM segments').fetchone()[0] == recovered.lease_id
        assert db.execute('SELECT phase FROM attempts').fetchone()[0] == 'done'
    published = restarted.consolidate(recovered, candidate=notes_proposal(fx.candidate(restarted, recovered)))
    assert published['disposition'] == 'published'
    assert fx.worker().claim_segment() is None


def test_sleep_updates_and_retains_a_bounded_wal_history(tmp_path, monkeypatch):
    fixture = Fixture(tmp_path, count=2, attempts=0)
    worker = fixture.worker()
    monkeypatch.setattr(sleep, 'HISTORY_LIMIT', 4)
    real_read = sleep.read_closed_range

    def one_operation(*args, **kwargs):
        return real_read(*args, **(kwargs | {'limit': 1}))

    monkeypatch.setattr(sleep, 'read_closed_range', one_operation)
    writes = []
    binding, _ = sleep.read_binding(fixture.lineage, fixture.session)
    try:
        for index in range(36):
            segment = worker.claim_segment()
            assert segment.op_seq_range == (index + 1, index + 1)
            with worker.state.locked(CLAIM) as db:
                before = db.total_changes
                db.execute('INSERT INTO attempts VALUES(?,?,?,?,1)', (f'attempt-{index}', segment.segment_id, 10, 'done'))
                db.execute('UPDATE progress SET sleep_tokens=sleep_tokens+10, sleep_attempts=sleep_attempts+1')
                sleep.finish_segment(db, segment.segment_id, 'published', None)
                writes.append(db.total_changes - before)
            fixture.settle()
        with worker.state.locked(binding.claim_id) as db:
            assert db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
            assert db.execute('SELECT COUNT(*) FROM segments').fetchone()[0] == 4
            assert db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0] == 4
            assert db.execute('SELECT claimed_through FROM progress').fetchone()[0] == 36
        assert writes[:4] == [3] * 4 and writes[4:] == [5] * 32
        assert sleep.totals(worker.state.read())['sleep_tokens'] == 360
        assert worker.state.path.name == 'sleep-state.sqlite3'
    finally:
        fixture.close()


# ---------------------------------------------------------------------------------- unwedging and packing


@pytest.mark.parametrize('submission', ['none', 'uncertain'])
def test_a_no_submit_refusal_never_becomes_a_wake_barrier_and_sleep_reaches_the_successor(tmp_path, submission):
    """`player-error/2` with `submission: "none"` names an operation the store never received (#1238)."""
    fixture = Fixture(tmp_path, count=0)
    run = fixture.run
    actors = run.directory/'actors'

    def batch(request, identity, *, tool='computer_observe', result=None):
        return [dict(type='request-start', request_id=request, purpose='player'), response(request, usage()),
                dict(type='tool-result', tool=tool, request_id=request, tool_call_id=f'call-{request}',
                     result=result or dict(isError=False, structuredContent=dict(
                         schema='player-computer-operation/2', operation_id=identity, status='completed')))]

    def header(actor):
        return dict(type='host-start', schema='player-host/20', telemetry_version=20, actor_id=actor,
                    session=fixture.session)

    try:
        for _ in range(3):
            run.settle('actor-1', frame=True)
        run.store.set_actor_stage('actor-1', 'quiescent')
        for _ in range(3):
            run.settle('actor-2', frame=True)
        refusal = dict(isError=True, structuredContent=dict(
            schema='player-error/2', error='request_error', reason='Unsupported basic key',
            operation_id='f' * 32, submission=submission, input_replayed=False))
        write_trace(actors/'actor-1'/'host.jsonl', [
            header('actor-1'), *batch('request-73', 'op-1'),
            *batch('request-74', None, tool='computer_input', result=refusal),
            *batch('request-75', 'op-2'), *batch('request-76', 'op-3'), dict(type='settled')])
        write_trace(actors/'actor-2'/'host.jsonl', [
            header('actor-2'), *batch('request-1', 'op-4'), *batch('request-2', 'op-5'), *batch('request-3', 'op-6'),
            dict(type='request-start', request_id='request-4', purpose='player')])
        worker = sleep.Sleep(fixture.lineage, run.directory, session=fixture.session, world=WORLD, label=LABEL)
        first = worker.claim_segment()
        if submission == 'uncertain':
            # A possibly stored operation stays a barrier until the store shows it settled.
            assert first.op_seq_range == (1, 1) and worker.claim_segment() is None
            return
        assert (first.op_seq_range, first.attempt_range) == ((1, 3), (1, 4))
        second = worker.claim_segment()
        assert (second.op_seq_range, second.attempt_range) == ((4, 5), (5, 6))
        assert {item.op_seq for item in second.observations.values()} == {4, 5}
        assert worker.claim_segment() is None  # op-6 waits below settled_through
        assert worker.state.read()['wake_attempts'] == 6
    finally:
        fixture.close()


def test_a_long_grounded_segment_packs_observations_across_its_whole_span(tmp_path, monkeypatch):
    fixture = Fixture(tmp_path, count=71)
    try:
        worker = fixture.worker(broker_url='unused', settings=sleep_model.ModelSettings(MODEL))
        segment = worker.claim_segment()
        assert segment.op_seq_range == (1, 70) and len(segment.observations) == 70
        with worker.state.locked(CLAIM) as db:
            db.execute('UPDATE progress SET wake_tokens=10000000')
        seen = []

        def model(_url, body, **kwargs):
            seen.extend(row['op_seq'] for row in json.loads(json.loads(body)['messages'][1]['content'])['observations'])
            return sleep_model.Reply(compact(resolved=False), 40, None, spend_usd='0')

        monkeypatch.setattr(sleep_model, 'call', model)
        summary = worker.consolidate(segment)
        assert summary['reason'] == 'noisy_or_unresolved_evidence'
        diagnostics = summary['input_diagnostics']
        assert diagnostics['supplied_observation_count'] == sleep_model.MAX_PROMPT_OBSERVATIONS == len(seen)
        assert diagnostics['supplied_op_seq_range'] == [1, 70]
        # Early, middle and late play each get a fair share, with no long uncovered stretch.
        assert all(sum(low <= seq <= high for seq in seen) >= 9 for low, high in ((1, 23), (24, 47), (48, 70)))
        assert max(right - left for left, right in zip(seen, seen[1:])) <= 5
    finally:
        fixture.close()


def test_the_proposal_schema_is_strict_and_closed():
    request = sleep_model.RESPONSE_FORMAT
    assert request['type'] == 'json_schema' and request['json_schema']['name'] == 'sleep_proposal'
    assert request['json_schema']['strict'] is True

    def objects(schema):
        if schema['type'] == 'object':
            yield schema
            for field in schema['properties'].values():
                yield from objects(field)
        elif schema['type'] == 'array':
            yield from objects(schema['items'])

    closed = list(objects(sleep_model.PROPOSAL_SCHEMA))
    assert len(closed) == 5 and all(
        schema['additionalProperties'] is False and schema['required'] == list(schema['properties'])
        for schema in closed)
    assert set(sleep_model.PROPOSAL_SCHEMA['properties']) == {'evidence_resolved', 'upserts', 'prunes'}
    for retired in ('lineage_key', 'parent_sha256', 'rejection_ledger', 'token_count', 'temporal_anchor', 'model_id'):
        assert retired not in json.dumps(sleep_model.PROPOSAL_SCHEMA) and retired not in sleep_model.SYSTEM
    assert 'response_format' in OPENROUTER.fields


def materialize_case(fx, worker, segment, reply, *, current=None, digest=None, supplied=None):
    seed = worker._seed(current, digest)
    observations = worker.evidence(segment.observations)
    supplied = observations if supplied is None else {source: observations[source] for source in supplied}
    candidate = sleep_model.materialize(reply, seed=seed, supplied=supplied, model=MODEL)
    result = sleep_gate.evaluate(candidate, current=current, digest=digest, world=WORLD, lineage=LABEL,
                                 lineage_key=fx.lineage.key, observations=observations, supplied=supplied)
    return seed, candidate, result


def test_host_materialization_builds_the_exact_gate_envelope(fx):
    worker = fx.worker()
    segment = worker.claim_segment()
    source = f'{fx.session}-3'
    observation = segment.observations[source]
    seed, candidate, (document_, disposition, reason, _, _) = materialize_case(
        fx, worker, segment, compact(upserts=[upsert(source)]))
    assert (disposition, reason) == ('published', None) and document_ is candidate['notes']
    assert candidate['prunes'] == [] and candidate['evidence_resolved'] is True
    assert {key: value for key, value in document_.items() if key not in ('records', 'token_count')} == {
        key: value for key, value in seed.items() if key not in ('records', 'token_count')}
    record_, = document_['records']
    assert record_['temporal_anchor'] == dict(
        session=fx.session, op_seq=3, source_id=source, source_sha256=observation.source_sha256,
        observed_wall=observation.observed_wall, clock_label=observation.clock_label)
    assert record_['provenance'] == dict(provenance(), model_id=MODEL)
    assert (record_['status'], record_['created_revision'], record_['last_verified_revision']) == ('active', 1, 1)
    assert document_['token_count'] == notes.estimate_tokens(document_) > 0

    # An edit keeps its creation revision; a changed scope, a pruned and re-upserted record or a duplicate is refused.
    current = notes.validate(document_)
    digest = hashlib.sha256(notes.encoded(current)).hexdigest()
    prune = dict(id='check-access', source_id=source, provenance=provenance())
    for reply, expected in (
            (compact(upserts=[upsert(source, guidance='Read the indicator twice.')]), ('published', None)),
            (compact(upserts=[upsert(source, precondition='the panel is open')]),
             ('rejected', 'neighboring_context_regression')),
            (compact(upserts=[upsert(source)], prunes=[prune]), ('rejected', 'neighboring_context_regression')),
            (compact(upserts=[upsert(source, identity='new-note'), upsert(source, identity='new-note')]),
             ('rejected', 'invalid_operational_notes')),
            (compact(prunes=[dict(prune, id='missing-note')]), ('rejected', 'neighboring_context_regression')),
            (compact(prunes=[prune]), ('published', None))):
        _, candidate, result = materialize_case(fx, worker, segment, reply, current=current, digest=digest)
        assert result[1:3] == expected, reply
        if expected[0] == 'published':
            assert result[0]['revision'] == 2 and result[0]['parent_sha256'] == digest
    edited = materialize_case(fx, worker, segment, compact(upserts=[upsert(source, guidance='Read it twice.')]),
                              current=current, digest=digest)[2][0]['records'][0]
    assert (edited['created_revision'], edited['last_verified_revision']) == (1, 2)


@pytest.mark.parametrize('case', ['unknown-source', 'unsupplied-source', 'over-budget', 'verified-without-evidence'])
def test_materialized_proposals_fail_cleanly_at_the_gate(fx, case):
    worker = fx.worker()
    segment = worker.claim_segment()
    source = f'{fx.session}-3'
    supplied = {source: segment.observations[source]}
    if case == 'over-budget':
        reply = compact(upserts=[upsert(source, identity=f'n-{index}', guidance='亘' * 400) for index in range(8)])
    elif case == 'verified-without-evidence':
        reply = compact(upserts=[upsert(source, authority_tier='OBSERVED_VERIFIED')])
    else:
        reply = compact(upserts=[upsert('not-a-source' if case == 'unknown-source' else f'{fx.session}-4')])
    _, candidate, (document_, disposition, reason, _, gate) = materialize_case(
        fx, worker, segment, reply, supplied=supplied)
    expected = 'invalid_operational_notes' if case == 'over-budget' else 'unverified_source'
    assert (document_, disposition, reason) == (None, 'rejected', expected)
    assert gate['candidate_fingerprint'] is not None
    if case == 'over-budget':
        assert candidate['notes']['token_count'] > notes.MAX_TOKENS


@pytest.mark.parametrize('reply', [
    dict(notes=None, prunes=[], evidence_resolved=False),
    compact(upserts=[dict(upsert('x'), temporal_anchor={})]),
    compact(upserts=[upsert('x', polarity='neutral')]),
    dict(compact(), evidence_resolved='true'),
    compact(prunes=[dict(id='x', source_id='x')]),
], ids=['full-envelope', 'extra-field', 'enum', 'boolean', 'missing-provenance'])
def test_an_off_schema_reply_is_a_retryable_model_failure(fx, monkeypatch, reply):
    worker = fx.worker(broker_url='unused', settings=sleep_model.ModelSettings(MODEL))
    segment = worker.claim_segment()
    with worker.state.locked(CLAIM) as db:
        db.execute('UPDATE progress SET wake_tokens=1000000')
    assert sleep_model.materialize(reply, seed=worker._seed(None, None), supplied={}, model=MODEL) is None
    monkeypatch.setattr(sleep_model, 'call', lambda *args, **kwargs: sleep_model.Reply(reply, 40, None, spend_usd='0'))
    summary = worker.consolidate(segment)
    assert (summary['disposition'], summary['reason']) == ('failed', 'sleep_model_failed')
    assert summary['tokens']['sleep_tokens'] == 40 and fx.lineage.read_notes_head() is None
    assert worker.claim_segment().row() == segment.row()  # released for a retry


@pytest.mark.parametrize('distinct', [False, True], ids=['identical-front-loaded', 'distinct-front-loaded'])
def test_front_loaded_fallible_evidence_never_starves_late_segment_coverage(distinct):
    observations = {
        f's-{seq}': sleep_gate.Observation(
            session='1' * 32, op_seq=seq, source_sha256='2' * 64, observed_wall=float(seq),
            fallible_evidence=(f'intent-{seq}' if distinct else 'repeated-intent',) if seq <= 32 else (),
        )
        for seq in range(1, 158)
    }
    seed = dict(schema=notes.SCHEMA, lineage_key='0' * 32, world=WORLD, lineage=LABEL, revision=1,
                parent_sha256=None, max_tokens=notes.MAX_TOKENS, token_count=0, records=[], rejection_ledger=[])
    wire, _ = sleep_model.request_body(sleep_model.ModelSettings(MODEL, routing={'only': ['openai']}),
                                       seed, observations, 200_000)
    payload = json.loads(wire)
    assert payload['provider'] == {'only': ['openai'], 'require_parameters': True}
    packet = json.loads(payload['messages'][1]['content'])
    supplied_seqs = sorted(row['op_seq'] for row in (*packet['observations'], *packet['context']))
    assert len(supplied_seqs) == sleep_model.MAX_PROMPT_OBSERVATIONS
    assert supplied_seqs[0] == 1 and supplied_seqs[-1] == 157
    assert any(60 <= seq <= 110 for seq in supplied_seqs)


def test_unresolved_edits_and_lone_surrogates_are_rejected_cleanly(fx):
    worker = fx.worker()
    segment = worker.claim_segment()
    source = f'{fx.session}-3'
    _, _, (_, disposition, reason, _, _) = materialize_case(
        fx, worker, segment, compact(resolved=False, upserts=[upsert(source)]))
    assert (disposition, reason) == ('rejected', 'invalid_operational_notes')

    _, _, (_, bad_disp, bad_reason, _, gate) = materialize_case(
        fx, worker, segment, compact(upserts=[upsert(source, guidance='bad\ud800text')]))
    assert (bad_disp, bad_reason) == ('rejected', 'invalid_operational_notes')
    assert gate['candidate_fingerprint'] is not None


def test_exact_cap_revision_abstains_noop_and_finishes_rejection_without_retry(fx, monkeypatch):
    from tools import campaign_player  # noqa: PLC0415

    worker = fx.worker(broker_url='unused', settings=sleep_model.ModelSettings(MODEL))
    segment = worker.claim_segment()
    source = f'{fx.session}-3'
    observation = segment.observations[source]
    base_doc = worker._seed(None, None)
    base_doc['records'] = [dict(
        id='exact-cap-note', status='active', polarity='success', authority_tier='AGENT_HYPOTHESIS',
        precondition='frame is ready', guidance='check once',
        temporal_anchor=dict(session=fx.session, op_seq=3, source_id=source, source_sha256=observation.source_sha256,
                             observed_wall=observation.observed_wall, clock_label=observation.clock_label),
        provenance=dict(root_cause='r', rationale='x', predicted_vs_observed='p', model_id=MODEL),
        created_revision=1, last_verified_revision=1,
    )]
    base_doc['token_count'] = notes.estimate_tokens(base_doc)
    pad = notes.MAX_PERSISTED_BYTES - len(notes.encoded(base_doc))
    base_doc['records'][0]['provenance']['rationale'] = 'x' * (1 + pad)
    assert len(notes.encoded(base_doc)) == notes.MAX_PERSISTED_BYTES

    # Campaign adoption refuses a digest-matched 262,145-byte file (trailing whitespace).
    oversized = notes.encoded(base_doc) + b' '
    oversized_digest = hashlib.sha256(oversized).hexdigest()
    notes_dir = fx.lineage.path / 'operational-notes'
    notes_dir.mkdir(parents=True, exist_ok=True)
    (notes_dir / f'{oversized_digest}.json').write_bytes(oversized)
    fake_pointer = dict(session_id=fx.session, claim_id=CLAIM, parent_checkpoint_sha256=None,
                        notes_sha256=oversized_digest)
    monkeypatch.setattr(fx.lineage, 'read_notes_head', lambda: fake_pointer)
    profile = dict(session=fx.session, lineage=dict(claim_id=CLAIM, parent_checkpoint_sha256=None),
                   labels=dict(world=WORLD, lineage=LABEL))
    with pytest.raises(campaign_player.ControlError):
        campaign_player._notes_for_actor(fx.lineage, profile)
    monkeypatch.undo()

    # Publish the exact-cap revision as current head, then verify no-op abstains cleanly and rejection finishes segment.
    head_digest = sleep.store_notes(fx.lineage, base_doc)
    binding, base = sleep.read_binding(fx.lineage, fx.session)
    pin = worker.pin_inputs(binding)
    fx.lineage.publish_operational_notes(
        session_id=fx.session, claim_id=CLAIM, parent_checkpoint_sha256=binding.parent_checkpoint_sha256,
        notes_base=base.notes_sha256, expected_cursor=base.cursor, pinned_inputs_sha256=pin,
        new_notes_sha256=head_digest, new_notes_cursor=1, expected_pinned_inputs_sha256=pin)
    observations = worker.evidence(segment.observations)
    noop_candidate = sleep_model.materialize(compact(), seed=worker._seed(base_doc, head_digest),
                                             supplied=observations, model=MODEL)
    _, noop_disp, noop_reason, _, _ = sleep_gate.evaluate(
        noop_candidate, current=base_doc, digest=head_digest, world=WORLD, lineage=LABEL,
        lineage_key=fx.lineage.key, observations=observations, supplied=observations)
    assert (noop_disp, noop_reason) == ('abstained', 'no_op_unchanged')

    with worker.state.locked(CLAIM) as db:
        db.execute('UPDATE progress SET wake_tokens=10000000')
    bad_reply = compact(upserts=[upsert('missing-source')])
    monkeypatch.setattr(sleep_model, 'call', lambda *args, **kwargs: sleep_model.Reply(bad_reply, 40, None, spend_usd='0'))
    summary = worker.consolidate(segment)
    assert (summary['disposition'], summary['reason']) == ('rejected', 'invalid_operational_notes')
    assert fx.lineage.read_notes_head()['notes_sha256'] == head_digest
    assert worker.claim_segment() is None  # segment consumed rather than retried forever


def test_sleep_rate_breaker_open_releases_segment_at_zero_tokens_for_retry(fx, monkeypatch):
    import http.client  # noqa: PLC0415

    class FakeResponse:
        status = 503
        headers = {'X-Enactive-Broker-Refusal': 'rate-breaker-open', 'X-Enactive-Broker-Dispatched': '0', 'Retry-After': '60'}
        def getheader(self, name, default=None):
            return self.headers.get(name, default)
        def read(self, _n=-1):
            return b'{"error":{"code":"rate-breaker-open"}}'

    class FakeConn:
        def __init__(self, *args, **kwargs):
            pass
        def request(self, *args, **kwargs):
            pass
        def getresponse(self):
            return FakeResponse()
        def close(self):
            pass

    monkeypatch.setattr(http.client, 'HTTPConnection', FakeConn)
    reply = sleep_model.call('http://127.0.0.1:9/cap/' + 'a' * 64, b'{}', request_id='req-1', timeout=5)
    assert reply == sleep_model.Reply(None, 0, 'sleep_broker_transport:rate-breaker-open', 503, '0')
    assert not sleep_model.terminal_refusal(reply.failure)

    # Session teardown (`402 broker-closing`) also releases the segment at zero tokens rather than consuming it.
    FakeResponse.status = 402
    FakeResponse.headers = {'X-Enactive-Broker-Refusal': 'broker-closing', 'X-Enactive-Broker-Dispatched': '0'}
    closing_reply = sleep_model.call('http://127.0.0.1:9/cap/' + 'a' * 64, b'{}', request_id='req-2', timeout=5)
    assert closing_reply == sleep_model.Reply(None, 0, 'sleep_broker_transport:broker-closing', 402, '0')
    assert not sleep_model.terminal_refusal(closing_reply.failure)
    FakeResponse.status = 503
    FakeResponse.headers = {'X-Enactive-Broker-Refusal': 'rate-breaker-open', 'X-Enactive-Broker-Dispatched': '0', 'Retry-After': '60'}

    worker = fx.worker(broker_url='http://127.0.0.1:9/cap/' + 'a' * 64, settings=sleep_model.ModelSettings(MODEL))
    segment = worker.claim_segment()
    with worker.state.locked(CLAIM) as db:
        db.execute('UPDATE progress SET wake_tokens=10000000')
    summary = worker.consolidate(segment)
    assert summary['disposition'] == 'failed'
    assert summary['reason'] == 'sleep_broker_transport:rate-breaker-open'
    assert summary['tokens']['sleep_tokens'] == 0
    assert summary['tokens']['sleep_usage_complete'] is True
    # Transient rate-breaker refusal releases the segment for bounded retry rather than consuming it.
    reclaimed = worker.claim_segment()
    assert reclaimed is not None and reclaimed.segment_id == segment.segment_id


def _shadow_snapshot(*roots):
    return {path: (path.stat().st_mode, path.stat().st_mtime_ns,
                   hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None)
            for root in roots for path in (root, *root.rglob('*'))}


def test_shadow_replay_is_read_only_with_no_claim_and_gates_the_supplied_sources(tmp_path, monkeypatch):
    fixture = Fixture(tmp_path, count=3, with_claim=False)
    run, lineage = fixture.run.directory, fixture.lineage.path
    (run/'manifest.json').write_text(json.dumps(dict(schema='campaign-run/19', session=fixture.session,
                                                    labels=dict(world=WORLD, lineage=LABEL))))
    write_production_trace(fixture, intent='Check the visible latch.', extra=[])
    actor_dir = run/'actors'/'actor-1'
    private = 'A private diagnostic to redact from quoted Wake evidence.'
    seed = notes.encoded(document(records=[record(identity='old-guidance', guidance=private)]))
    (actor_dir/'operational-notes.json').write_bytes(seed)
    (actor_dir/'frozen.json').write_text(json.dumps(dict(operational_notes_sha256=hashlib.sha256(seed).hexdigest())))
    trace = actor_dir/'host.jsonl'
    content = trace.read_text().replace('Check the visible latch.', private, 1)
    trace.write_text(content)
    # One operation records a mechanical action. The other cited frames carry fallible intent only.
    with fixture.run.store.connection:
        fixture.run.store.connection.execute(
            "UPDATE operations SET kind='input', input_json=? WHERE seq=1",
            (json.dumps([dict(type='text', text='SHADOW_PRIVATE_TYPED_TEXT')]),))
    write_trace(run/'actors'/'actor-1'/'host.jsonl', [dict(type='settled')])
    fixture.run.store.seal_and_close()
    (run/'store-read.lock').unlink(missing_ok=True)
    assert json.loads((lineage/'head.json').read_text())['claim'] is None
    for root in (run, lineage):
        for path in (*root.rglob('*'), root):
            path.chmod(0o555 if path.is_dir() else 0o444)
    before = _shadow_snapshot(run, lineage)

    def prohibited(*args, **kwargs):
        pytest.fail('Shadow replay reached a writable or network path')

    monkeypatch.setattr(sleep.State, '__init__', prohibited)
    monkeypatch.setattr(lineage_head.Lineage, 'locked', prohibited)
    monkeypatch.setattr(sleep_model, 'call', prohibited)
    kwargs = dict(settings=sleep_model.ModelSettings(MODEL), lineage_dir=lineage)
    try:
        report = sleep.shadow_replay(run, **kwargs)
        assert report == sleep.shadow_replay(run, **kwargs)
        assert report['actual_sleep_tokens'] == 0
        assert report['wake_foreground_tokens'] == 150_000
        assert report['rsi_tax_budget_tokens'] == 7499
        row, = report['segments']
        assert row['op_seq_range'] == [1, 3]
        assert row['actor_attempt_range'] == [1, 3]
        assert row['grounded_observations'] == 3
        assert 0 < row['request_token_bound'] <= 7499
        assert 'SHADOW_PRIVATE_TYPED_TEXT' not in row['request_json']
        request = json.loads(row['request_json'])
        assert row['notes_base_sha256'] == hashlib.sha256(seed).hexdigest()
        assert request['model'] == MODEL and request['response_format'] == sleep_model.RESPONSE_FORMAT
        packet = json.loads(request['messages'][1]['content'])
        assert 'code points' in row['request_json']
        assert [entry['op_seq'] for entry in packet['observations']] == [1, 2, 3]
        assert private in packet['notes'][0]['guidance']
        assert private not in json.dumps(packet['observations'])
        for seq, tier, expected in ((1, 'OBSERVED_VERIFIED', 'published'),
                                    (2, 'OBSERVED_VERIFIED', 'rejected'),
                                    (2, 'AGENT_HYPOTHESIS', 'published'),
                                    (10, 'AGENT_HYPOTHESIS', 'rejected')):
            candidate = compact(upserts=[upsert(f'{fixture.session}-{seq}', authority_tier=tier)])
            verdict = sleep.shadow_replay(run, candidate=candidate, **kwargs)['segments'][0]['verdict']
            assert verdict['disposition'] == expected
            assert verdict['gate']['passed'] == (expected == 'published')
            if expected == 'rejected':
                assert verdict['reason'] == 'unverified_source' and verdict['materialized_notes'] is None
            else:
                result = next(record for record in verdict['materialized_notes']['records']
                              if record['id'] == 'check-access')
                assert result['temporal_anchor']['op_seq'] == seq

        proposal = tmp_path/'candidate.json'
        proposal.write_text(json.dumps(compact(upserts=[upsert(f'{fixture.session}-1')])))
        output = tmp_path/'shadow.json'
        cli = ['--shadow-replay', '--run', str(run), '--model', MODEL, '--lineage-dir', str(lineage),
               '--candidate-notes', str(proposal), '--out']
        assert sleep.main([*cli, str(output)]) == 0
        assert json.loads(output.read_text())['segments'][0]['verdict']['disposition'] == 'published'
        assert sleep.main([*cli, str(lineage/'forbidden.json')]) == 2
        assert _shadow_snapshot(run, lineage) == before
    finally:
        for root in (run, lineage):
            for path in (root, *root.rglob('*')):
                path.chmod(0o755 if path.is_dir() else 0o644)


@pytest.mark.parametrize('input_tokens,intent,expected', [
    (100, 'Check the visible latch.', 'sleep_prompt_exceeds_rsi_budget'),
    (50_000, None, 'no_grounded_wake_evidence'),
])
def test_shadow_replay_abstains_for_budget_or_evidence(tmp_path, input_tokens, intent, expected):
    fixture = Fixture(tmp_path, count=1, with_claim=False)
    run = fixture.run.directory
    (run/'manifest.json').write_text(json.dumps(dict(schema='campaign-run/19', session=fixture.session,
                                                    labels=dict(world=WORLD, lineage=LABEL))))
    write_production_trace(fixture, intent=intent)
    trace = run/'actors'/'actor-1'/'host.jsonl'
    rows = trace.read_text().replace('40000', str(input_tokens)).replace('10000', '0')
    trace.write_text(rows)
    with pytest.raises(ValueError, match='sealed'):
        sleep.shadow_replay(run, settings=sleep_model.ModelSettings(MODEL))
    fixture.run.store.seal_and_close()
    before = _shadow_snapshot(run)
    report = sleep.shadow_replay(run, settings=sleep_model.ModelSettings(MODEL), candidate=compact())
    row, = report['segments']
    assert not row['prompt_fits'] and row['request_json'] is None and row['verdict'] is None
    assert row['reason'] == expected and report['actual_sleep_tokens'] == 0
    assert _shadow_snapshot(run) == before


def test_offline_episode_and_balanced_samplers_preserve_windows_and_handle_edge_cases():
    observations = {
        f's-{seq:03}': sleep_gate.Observation(
            '0' * 32, seq, '1' * 64, float(seq),
            verified_evidence=(f'input settled as {"refused" if seq == 151 else "completed"}',),
            mechanically_grounded=True,
            frame_changed=not (5 <= seq <= 104 or 163 <= seq <= 165),
            fallible_evidence=('tool refused: example',) if seq == 140 else (),
        )
        for seq in range(1, 201)
    }
    seed = document()
    settings = sleep_model.ModelSettings(MODEL)
    stock_default = sleep_model.prepare(settings, seed=seed, observations=observations, token_budget=200_000)
    stock_explicit = sleep_model.prepare(settings, seed=seed, observations=observations, token_budget=200_000,
                                         sampler='stock')
    assert stock_default == stock_explicit

    for sampler in ('balanced', 'episode'):
        wire, _ = sleep_model.prepare(settings, seed=seed, observations=observations, token_budget=200_000,
                                      sampler=sampler)
        reordered, _ = sleep_model.prepare(settings, seed=seed,
                                           observations=dict(reversed(list(observations.items()))),
                                           token_budget=200_000, sampler=sampler)
        assert wire == reordered
        packet = json.loads(json.loads(wire)['messages'][1]['content'])
        seqs = {row['op_seq'] for row in supplied_rows(packet)}
        assert len(supplied_rows(packet)) == sleep_model.MAX_PROMPT_OBSERVATIONS
        assert {1, 200, 104, 105, 139, 140, 141, 150, 151, 152, 162, 163, 164, 165, 166} <= seqs

    # Multi-frame-per-op_seq and ungrounded first-anchor cases stay deterministic without failing.
    multi = {
        f'a-{seq}': sleep_gate.Observation(
            '0' * 32, seq, '1' * 64, float(seq),
            verified_evidence=('input settled as completed',) if seq == 4 else (),
            mechanically_grounded=seq == 4,
            frame_changed=False if seq in (2, 3) else True,
        )
        for seq in range(1, 45)
    }
    multi['b-02'] = replace(multi['a-2'], observed_wall=2.5)
    for sampler in ('balanced', 'episode'):
        wire, _ = sleep_model.prepare(settings, seed=seed, observations=multi, token_budget=200_000, sampler=sampler)
        packet = json.loads(json.loads(wire)['messages'][1]['content'])
        assert len(supplied_rows(packet)) == sleep_model.MAX_PROMPT_OBSERVATIONS
        assert any(row['op_seq'] == 4 for row in packet['observations'])

    # All-ungrounded segments return None cleanly without StopIteration.
    ungrounded = {f'u-{seq}': sleep_gate.Observation('0' * 32, seq, '1' * 64, float(seq)) for seq in range(1, 5)}
    for sampler in sleep_model.OFFLINE_SAMPLERS:
        assert sleep_model.request_body(settings, seed, ungrounded, 200_000, sampler=sampler) is None
        assert sleep_model.prepare(settings, seed=seed, observations=ungrounded, token_budget=200_000,
                                   sampler=sampler) is None

    # Unframed adverse settlement carried in nearby_operations at op 21 brackets retained ops 20 and 22.
    nearby_adverse = {
        f'n-{seq:03}': sleep_gate.Observation(
            '0' * 32, seq, '1' * 64, float(seq),
            verified_evidence=('input settled as completed',),
            mechanically_grounded=True,
            frame_changed=True,
            nearby_operations=('op_seq 21: input settled as partial',) if seq == 20 else (),
        )
        for seq in range(1, 101) if seq != 21
    }
    for sampler in ('balanced', 'episode'):
        wire, _ = sleep_model.prepare(settings, seed=seed, observations=nearby_adverse, token_budget=200_000,
                                      sampler=sampler)
        packet = json.loads(json.loads(wire)['messages'][1]['content'])
        seqs = {row['op_seq'] for row in supplied_rows(packet)}
        assert {1, 100, 20, 22} <= seqs

    with pytest.raises(ValueError, match='Unsupported Sleep sampler'):
        sleep_model.request_body(settings, seed, observations, 200_000, sampler='trace')
    with pytest.raises(ValueError, match='Unsupported Sleep sampler'):
        sleep_model.prepare(settings, seed=seed, observations=observations, token_budget=200_000, sampler='trace')


def test_shadow_replay_samplers_pack_episodes_and_cli_rejects_non_stock_live(tmp_path, capsys):
    fixture = Fixture(tmp_path, count=50, with_claim=False)
    run = fixture.run.directory
    (run / 'manifest.json').write_text(json.dumps(dict(schema='campaign-run/19', session=fixture.session,
                                                        labels=dict(world=WORLD, lineage=LABEL))))
    # Create an identical-frame streak across ops 20..23 followed by a changed frame at 24.
    same_png = (run / 'sources' / f'{fixture.session}-20.png').read_bytes()
    same_sha = hashlib.sha256(same_png).hexdigest()
    with fixture.run.store.connection as db:
        for seq in range(21, 24):
            src = f'{fixture.session}-{seq}'
            (run / 'sources' / f'{src}.png').write_bytes(same_png)
            raw_meta = json.dumps(dict(source_id=src, sha256=same_sha))
            db.execute('UPDATE sources SET metadata=?, bytes=? WHERE id=?', (raw_meta, len(same_png), src))
    write_production_trace(fixture, intent='Check panel.', extra=[])
    trace = run / 'actors' / 'actor-1' / 'host.jsonl'
    rows = [json.loads(line) for line in trace.read_text().splitlines()]
    # Ensure at least one operation carries nearby_operations context by dropping source on op 19.
    with fixture.run.store.connection as db:
        db.execute("UPDATE sources SET state='evicted' WHERE op_seq=19")
    trace.write_text(''.join(json.dumps(row) + '\n' for row in [*rows, dict(type='settled')]))
    fixture.run.store.seal_and_close()

    stock = sleep.shadow_replay(run, settings=sleep_model.ModelSettings(MODEL))
    balanced = sleep.shadow_replay(run, settings=sleep_model.ModelSettings(MODEL), sampler='balanced')
    episode = sleep.shadow_replay(run, settings=sleep_model.ModelSettings(MODEL), sampler='episode')
    assert stock['sampler'] == 'stock' and balanced['sampler'] == 'balanced' and episode['sampler'] == 'episode'

    stock_seg, = stock['segments']
    ep_seg, = episode['segments']
    assert stock_seg['packed_packet']['sampler'] == 'stock'
    assert stock_seg['packed_packet']['total_unchanged_observations'] == 3
    assert set(range(20, 25)) <= set(ep_seg['packed_packet']['observation_op_seqs'])
    assert ep_seg['packed_packet']['unchanged_observations'] == 3
    assert set(ep_seg['packed_packet']) == {
        'sampler', 'observation_count', 'context_count', 'observation_sources', 'observation_op_seqs',
        'context_sources', 'context_op_seqs', 'nearby_op_seqs', 'unchanged_observations',
        'total_unchanged_observations',
    }
    with pytest.raises(ValueError, match='Unsupported Sleep sampler'):
        sleep.shadow_replay(run, settings=sleep_model.ModelSettings(MODEL), sampler='invalid')

    out = tmp_path / 'ep.json'
    assert sleep.main(['--shadow-replay', '--run', str(run), '--model', MODEL, '--sampler', 'episode',
                       '--out', str(out)]) == 0
    assert json.loads(out.read_text())['sampler'] == 'episode'

    # Live Sleep CLI must reject any non-stock --sampler.
    with pytest.raises(SystemExit) as exc:
        sleep.main(['--runtime-root', str(fixture.lineage.runtime), '--run', str(run),
                    '--session', fixture.session, '--world', WORLD, '--lineage', LABEL,
                    '--broker-url', f"http://127.0.0.1:9/cap/{'c' * 64}", '--model', MODEL,
                    '--sampler', 'episode'])
    assert exc.value.code == 2
    assert 'restricted to --shadow-replay' in capsys.readouterr().err
    assert not (fixture.lineage.path / 'sleep').exists()
    fixture.close()
