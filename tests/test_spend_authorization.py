"""`spend-authorization/4`: one rolling pool, protected finish-up reserve, hold recovery, persisted breaker."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import sqlite3
import threading
import time

import pytest

from harness.money import is_canonical_usd
from tools import spend_authorization as spend
from tools.spend_authorization import Ledger

LINEAGE = 'lineage-1'
SESSION = 'session-1'
BROKER = 'broker-a'


def expiry(seconds=3600):
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).strftime('%Y-%m-%dT%H:%M:%SZ')


def make(tmp_path, limit='10', reserve='2', **kwargs):
    return Ledger.create(LINEAGE, limit, reserve, kwargs.pop('expires_at', expiry()), path=tmp_path / 'a' / 'ledger.sqlite3',
                         **kwargs)


def hold(ledger, lane='player', usd='1', *, session=SESSION, finish_up=False, broker=BROKER, expires=None, **kwargs):
    return ledger.place_hold(ledger.envelope_id, session, lane, usd, broker, expires or time.time() + 600,
                             finish_up=finish_up, **kwargs)


def totals(ledger):
    status = ledger.status()
    return {name: status[name] for name in ('tracked_spend', 'active_holds', 'finish_spent_or_held')}


def test_create_writes_schema_four_wal_and_canonical_money(tmp_path):
    ledger = make(tmp_path, '10', '2.5')
    status = ledger.status()
    assert status['schema'] == 'spend-authorization/4'
    assert (status['limit_usd'], status['finish_reserve_usd']) == ('10', '2.5')
    assert totals(ledger) == dict(tracked_spend='0', active_holds='0', finish_spent_or_held='0')
    with sqlite3.connect(ledger.path) as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 4
        assert db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
        assert {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")} >= {
            'envelopes', 'holds', 'rate_breakers'}


def test_session_commitment_counts_each_hold_once_across_lanes(tmp_path):
    ledger = make(tmp_path, '100', '0')
    tiny = '0.' + '0' * 40 + '1'
    hold(ledger, 'curator', tiny)
    ledger.mark_dispatched(hold(ledger, 'player', '2').hold_id)
    ledger.settle_hold(hold(ledger, 'player', '4').hold_id, Decimal('3'))
    ledger.settle_hold(hold(ledger, 'curator', '5').hold_id)
    ledger.settle_hold(hold(ledger, 'curator', '6').hold_id, estimated_usd=Decimal('1'))
    ledger.settle_hold(hold(ledger, 'curator', '7').hold_id, estimated_usd=Decimal('8'))
    ledger.release_pre_dispatch(hold(ledger, 'player', '10').hold_id)
    deferred = hold(ledger, 'curator', '10').hold_id
    ledger.mark_dispatched(deferred)
    ledger.defer_capacity(deferred, diagnostic={})
    hold(ledger, 'player', '40', session='other-session')
    with ledger._transaction():
        assert ledger.session_commitment(SESSION, timeout=0.1) == '24.' + '0' * 40 + '1'
    assert ledger.session_commitment('other-session') == '40'
    assert ledger.session_commitment('unknown-session') == '0'


def test_commitment_observer_runs_after_commit_and_retains_transient_amounts(tmp_path):
    ledger = make(tmp_path)
    events, snapshots = [], []

    def observe(event):
        events.append(event)
        # A separate connection can see the committed hold and acquire the writer lock.
        with ledger._transaction(timeout=0.1):
            snapshots.append(ledger.session_commitment(SESSION))

    with sqlite3.connect(ledger.path) as db:
        ddl = db.execute('SELECT sql FROM sqlite_master ORDER BY name').fetchall()
        unsubscribe = ledger.observe_session_commitment(SESSION, observe)
        first = hold(ledger, usd='1.25').hold_id
        ledger.release_pre_dispatch(first)
        second = hold(ledger, 'curator', '1').hold_id
        ledger.mark_dispatched(second)
        ledger.settle_hold(second, estimated_usd=Decimal('2.75'))
        ledger.settle_hold(second, Decimal('3'))  # Terminal and idempotent.
        unsubscribe()
        hold(ledger, 'curator')
        assert db.execute('PRAGMA user_version').fetchone() == (4,)
        assert db.execute('SELECT sql FROM sqlite_master ORDER BY name').fetchall() == ddl

    assert snapshots == ['1.25', '1', '2.75']
    assert [(e.hold_id, e.lane, e.previous_usd, e.committed_usd, e.mutation) for e in events] == [
        (first, 'player', '0', '1.25', 'place_hold'),
        (second, 'curator', '0', '1', 'place_hold'),
        (second, 'curator', '1', '2.75', 'settle_hold'),
    ]
    assert all(e.envelope_id == ledger.envelope_id and e.session == SESSION and e.observed_at > 0 for e in events)
    with pytest.raises(FrozenInstanceError):
        events[0].session = 'other-session'


def test_observer_failure_cannot_undo_hold_or_settlement(tmp_path):
    ledger = make(tmp_path)
    calls = []

    def fail(event):
        calls.append(event.mutation)
        raise OSError('notification failed')

    ledger.observe_session_commitment(SESSION, fail)
    decision = hold(ledger)
    assert decision.admitted
    assert ledger.settle_hold(decision.hold_id, Decimal('2'))['state'] == 'settled'
    assert ledger.session_commitment(SESSION) == '2'
    assert calls == ['place_hold', 'settle_hold']


def test_concurrent_commitment_crossings_deliver_in_commit_order_without_blocking_writes(tmp_path):
    ledger = make(tmp_path)
    entered, unblock = threading.Event(), threading.Event()
    events = []

    def observe(event):
        events.append(event)
        if len(events) == 1:
            entered.set()
            unblock.wait(3)

    ledger.observe_session_commitment(SESSION, observe)
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(hold, ledger, 'curator', '2')
        try:
            assert entered.wait(2)
            ledger.release_pre_dispatch(events[0].hold_id)
            second = pool.submit(hold, ledger, 'player', '3').result(1)
            assert ledger.session_commitment(SESSION) == '3'
            assert len(events) == 1
        finally:
            unblock.set()
    assert [event.hold_id for event in events] == [first.result().hold_id, second.hold_id]
    assert [(event.previous_usd, event.committed_usd) for event in events] == [('0', '2'), ('0', '3')]


def test_totals_and_admission_preserve_usd_digits_beyond_default_decimal_precision(tmp_path):
    tiny = '0.' + '0' * 40 + '1'
    limit = '1.' + '0' * 40 + '1'
    ledger = make(tmp_path, limit, '0')
    first = hold(ledger, 'curator', '1')
    second = hold(ledger, 'curator', tiny)
    assert first.admitted and second.admitted
    assert totals(ledger)['active_holds'] == limit
    assert hold(ledger, 'curator', tiny).code == 'envelope-exhausted'
    for decision, amount in ((first, '1'), (second, tiny)):
        ledger.mark_dispatched(decision.hold_id)
        ledger.settle_hold(decision.hold_id, Decimal(amount))
    assert totals(ledger) == dict(tracked_spend=limit, active_holds='0', finish_spent_or_held='0')


@pytest.mark.parametrize('bad', ['0\n', '01', '1.0', '+1', '1e-3', 1, 1.5, '', ' 1', '-1', '.5'])
def test_money_must_be_canonical_exact_decimal_text(tmp_path, bad):
    with pytest.raises(ValueError):
        make(tmp_path, bad, '0')
    with pytest.raises(ValueError):
        make(tmp_path, '10', bad)
    ledger = make(tmp_path, '10', '1')
    with pytest.raises(ValueError):
        hold(ledger, usd=bad)


@pytest.mark.parametrize('limit,reserve', [('0', '0'), ('1', '2')])
def test_reserve_must_fit_within_a_positive_limit(tmp_path, limit, reserve):
    with pytest.raises(ValueError):
        make(tmp_path, limit, reserve)


@pytest.mark.parametrize('stamp', ['2030-01-01T00:00:00', '2030-01-01 00:00:00Z', '2030-01-01T00:00:00+01:00', '2030-01-01',
                                   'tomorrow', '2030-01-01T00:00:00Z\n'])
def test_expiry_is_a_strict_utc_rfc3339_timestamp(tmp_path, stamp):
    with pytest.raises(ValueError):
        make(tmp_path, expires_at=stamp)
    assert spend.utc_deadline('2030-01-01T00:00:00+00:00').year == 2030


def test_every_lane_draws_from_one_pool_with_no_sub_caps(tmp_path):
    ledger = make(tmp_path, '10', '0')
    admitted = [hold(ledger, lane, '4.5', session=f's{index}') for index, lane in enumerate(sorted(spend.LANES))]
    assert all(decision.admitted for decision in admitted)
    assert totals(ledger)['active_holds'] == '9'
    refused = hold(ledger, 'curator', '1.1')
    assert not refused.admitted and refused.code == 'envelope-exhausted'
    # A single lane can use the whole envelope: there are no per-lane or per-admission slices.
    solo = make(tmp_path / 'solo', '10', '0')
    assert hold(solo, 'curator', '10', session='s').admitted


def test_ordinary_requests_leave_the_protected_reserve_intact(tmp_path):
    ledger = make(tmp_path, '10', '2')
    assert hold(ledger, 'curator', '8').admitted
    refused = hold(ledger, 'player', '0.5')
    assert (refused.admitted, refused.code) == (False, 'spend-reserve-reached')
    for lane in ('curator',):
        assert hold(ledger, lane, '0.5', session='other').code == 'reserve-protected'
    assert totals(ledger)['finish_spent_or_held'] == '0'


def test_only_the_finishing_foreground_may_draw_the_reserve(tmp_path):
    ledger = make(tmp_path, '10', '2')
    assert hold(ledger, 'curator', '8').admitted
    for lane in ('curator',):
        assert hold(ledger, lane, '0.5', finish_up=True).code == 'finish-up-foreground-only'
    first = hold(ledger, 'player', '1.5', finish_up=True)
    assert first.admitted
    over = hold(ledger, 'player', '0.6', finish_up=True)
    assert over.code == 'finish-reserve-exhausted'
    assert hold(ledger, 'player', '0.5', finish_up=True).admitted
    assert totals(ledger)['finish_spent_or_held'] == '2'
    assert hold(ledger, 'player', '0.1', finish_up=True).code == 'finish-reserve-exhausted'
    # With the reserve consumed, ordinary refusal is plain exhaustion, not a finish-up trigger.
    assert hold(ledger, 'player', '0.1').code == 'envelope-exhausted'


def test_finish_up_draw_still_cannot_exceed_the_overall_limit(tmp_path):
    ledger = make(tmp_path, '10', '4')
    spent = hold(ledger, 'curator', '6')
    assert spent.admitted
    ledger.settle_hold(spent.hold_id, Decimal('8'))  # a provider can bill above its hold
    assert hold(ledger, 'player', '3', finish_up=True).code == 'finish-reserve-exhausted'
    assert hold(ledger, 'player', '2', finish_up=True).admitted


def test_player_side_holds_are_limited_to_three_per_session(tmp_path):
    ledger = make(tmp_path, '100', '0')
    held = [hold(ledger, 'player', '1') for _ in range(3)]
    assert all(decision.admitted for decision in held)
    assert hold(ledger, 'player', '1').code == 'concurrency-limit'
    assert hold(ledger, 'curator', '1').admitted and hold(ledger, 'player', '1', session='other').admitted
    ledger.release_pre_dispatch(held[0].hold_id)
    assert hold(ledger, 'player', '1').admitted


@pytest.mark.parametrize('code', ['envelope-expired', 'envelope-revoked'])
def test_expiry_and_revocation_release_a_preexisting_hold_at_dispatch(tmp_path, code):
    ledger = make(tmp_path)
    deadline = ledger.expires_wall()
    held = hold(ledger, now=deadline - 1)
    if code == 'envelope-revoked':
        ledger.revoke()
    now = deadline if code == 'envelope-expired' else deadline - 1
    assert hold(ledger, now=now).code == code
    with pytest.raises(spend.DispatchRefused) as refused:
        ledger.mark_dispatched(held.hold_id, now=now)
    assert refused.value.code == code
    (row,) = ledger.status(include_holds=True)['holds']
    assert (row['state'], row['settled_usd']) == ('released', '0')
    assert json.loads(row['diagnostic_json'])['release'] == code


def test_settlement_is_exact_estimated_or_missing_and_never_wedges(tmp_path):
    ledger = make(tmp_path, '10', '0')
    exact, estimated, missing, released = (hold(ledger, 'curator', '2', session=f's{i}') for i in range(4))
    ledger.mark_dispatched(exact.hold_id)
    assert ledger.settle_hold(exact.hold_id, Decimal('1.25'))['state'] == 'settled'
    row = ledger.settle_hold(estimated.hold_id, None, estimated_usd=Decimal('0.5'), diagnostic={'why': 'cut'})
    assert (row['state'], row['settled_usd']) == ('missing_usage', '0.5')
    assert json.loads(row['diagnostic_json'])['missing_usage'] == 'estimated-from-tokens'
    row = ledger.settle_hold(missing.hold_id)
    assert (row['state'], row['settled_usd']) == ('missing_usage', '0')
    ledger.release_pre_dispatch(released.hold_id)
    status = ledger.status()
    assert status['tracked_spend'] == '1.75' and status['active_holds'] == '0' and not status['revoked']
    assert status['unresolved_exposure'] == '3.5'
    assert hold(ledger, 'curator', '4.75').admitted
    with pytest.raises(ValueError):
        ledger.mark_dispatched(exact.hold_id)
    assert ledger.settle_hold(exact.hold_id, Decimal('9'))['settled_usd'] == '1.25'  # terminal rows never change


def test_admission_refuses_a_tiny_overage_after_settling_the_limit(tmp_path):
    ledger = make(tmp_path, '100', '0')
    decision = hold(ledger, 'curator', '100')
    ledger.mark_dispatched(decision.hold_id)
    ledger.settle_hold(decision.hold_id, Decimal('100'))

    refused = hold(ledger, 'curator', '0.' + '0' * 197 + '1')
    assert not refused.admitted and refused.code == 'envelope-exhausted'


def test_totals_keep_tiny_amounts_alongside_large_amounts(tmp_path):
    ledger = make(tmp_path, '101', '0')
    tiny = '0.' + '0' * 197 + '1'
    expected = '100.' + '0' * 197 + '1'
    large, small = (hold(ledger, 'curator', amount) for amount in ('100', tiny))
    assert totals(ledger)['active_holds'] == expected

    for decision, amount in ((large, '100'), (small, tiny)):
        ledger.mark_dispatched(decision.hold_id)
        ledger.settle_hold(decision.hold_id, Decimal(amount))
    assert totals(ledger)['tracked_spend'] == expected


def test_dispatched_holds_cannot_be_released_as_pre_dispatch_aborts(tmp_path):
    ledger = make(tmp_path)
    decision = hold(ledger)
    ledger.mark_dispatched(decision.hold_id)
    with pytest.raises(ValueError):
        ledger.release_pre_dispatch(decision.hold_id)


def test_exact_decimal_totals_do_not_drift(tmp_path):
    ledger = make(tmp_path, '1', '0')
    for index in range(10):
        decision = hold(ledger, 'curator', '0.1', session=f's{index}')
        ledger.settle_hold(decision.hold_id, Decimal('0.1'))
    status = ledger.status()
    assert status['tracked_spend'] == '1' and is_canonical_usd(status['tracked_spend'])
    assert hold(ledger, 'curator', '0.0000000001').code == 'envelope-exhausted'


def test_recovery_frees_holds_from_dead_brokers_and_expired_holds(tmp_path):
    ledger = make(tmp_path, '10', '0')
    dead = hold(ledger, 'curator', '4', broker='broker-dead')
    ledger.mark_dispatched(dead.hold_id)
    live = hold(ledger, 'curator', '3', broker=BROKER)
    stale = hold(ledger, 'curator', '2', broker=BROKER, expires=time.time() - 1)
    assert hold(ledger, 'curator', '2').code == 'envelope-exhausted'
    recovered = ledger.recover_orphaned_holds(ledger.envelope_id, active_broker_instance_id=BROKER)
    assert {row['hold_id'] for row in recovered} == {dead.hold_id, stale.hold_id}
    for row in recovered:
        state = 'missing_usage' if row['hold_id'] == dead.hold_id else 'released'
        assert (row['state'], row['settled_usd']) == (state, '0')
        assert json.loads(row['diagnostic_json'])['recovery'] == 'orphaned-broker-hold'
    status = ledger.status(include_holds=True)
    assert (status['active_holds'], status['unresolved_exposure']) == ('3', '4')
    assert {row['hold_id']: row['state'] for row in status['holds']}[live.hold_id] == 'held'
    assert hold(ledger, 'curator', '3').admitted
    again = ledger.recover_orphaned_holds(ledger.envelope_id, dead_broker_instance_ids=[BROKER])
    assert live.hold_id in {row['hold_id'] for row in again}


def test_concurrent_holds_never_overcommit_the_envelope(tmp_path):
    ledger = make(tmp_path, '5', '0')
    with ThreadPoolExecutor(8) as pool:
        decisions = list(pool.map(lambda index: hold(ledger, 'curator', '1', session=f's{index}'), range(12)))
    assert sum(decision.admitted for decision in decisions) == 5
    assert totals(ledger)['active_holds'] == '5'


def record(ledger, key, wall, *, success=False, attempt=None):
    return ledger.rate_breaker_record(key, attempt or f'attempt-{wall}', success, now=wall)


def admit(ledger, key, wall, attempt='probe', *, broker=BROKER):
    return ledger.rate_breaker_admit(key, attempt, wall + 960, broker, now=wall)


def test_the_breaker_opens_after_three_failures_even_with_interleaved_successes(tmp_path):
    ledger = make(tmp_path)
    key, start = 'openrouter:curator:default', 1_000.0
    assert ledger.rate_breaker_status(key, start) == dict(state='closed', failures=0, open_until_wall=None)
    record(ledger, key, start)
    record(ledger, key, start + 50, success=True)
    record(ledger, key, start + 100)
    record(ledger, key, start + 101, success=True)
    assert ledger.rate_breaker_status(key, start + 102)['failures'] == 2
    status = record(ledger, key, start + 299)
    assert status == dict(state='open', failures=3, open_until_wall=start + 359)
    assert not admit(ledger, key, start + 299)


def test_failures_outside_the_window_do_not_open_the_breaker(tmp_path):
    ledger = make(tmp_path)
    for wall in (100.0, 250.0, 401.0):
        record(ledger, 'k', wall)
    assert ledger.rate_breaker_status('k', 401.0)['state'] == 'closed'
    record(ledger, 'k', 402.0, success=True)
    assert ledger.rate_breaker_status('k', 403.0)['failures'] == 2


def test_half_open_admits_one_probe_and_backoff_doubles_to_a_five_minute_cap(tmp_path):
    ledger, key, now = make(tmp_path), 'openrouter:curator:default', 1_000.0
    for n in (1, 2, 3):
        record(ledger, key, now, attempt=f'failure-{n}')
    assert not admit(ledger, key, now + 59)
    now += 60
    for delay in (120, 240, 300, 300):
        assert ledger.rate_breaker_status(key, now)['state'] == 'half_open'
        assert admit(ledger, key, now)
        assert not admit(ledger, key, now + 1, 'other')
        status = record(ledger, key, now, attempt='probe')
        assert status['open_until_wall'] == now + delay and status['state'] == 'open'
        assert not admit(ledger, key, now + delay, 'other')  # early result, stream still in flight
        ledger.rate_breaker_finish(key, 'probe')
        now += delay
    assert admit(ledger, key, now)
    assert record(ledger, key, now + 1, success=True, attempt='probe') == dict(
        state='closed', failures=0, open_until_wall=None)
    ledger.rate_breaker_finish(key, 'probe')
    assert admit(ledger, key, now + 2)


def test_only_the_probe_owner_can_complete_a_slot_until_its_deadline_or_recovery(tmp_path):
    ledger, key = make(tmp_path), 'router:curator:default'
    for wall in (1_000, 1_001, 1_002):
        record(ledger, key, wall)
    assert admit(ledger, key, 1_062, 'first')
    assert record(ledger, key, 1_063, success=True, attempt='old-ordinary')['state'] == 'half_open'
    ledger.rate_breaker_finish(key, 'old-ordinary')
    assert not admit(ledger, key, 2_021, 'second')
    assert admit(ledger, key, 2_022, 'second', broker='replacement')
    ledger.rate_breaker_finish(key, 'first')
    assert not admit(ledger, key, 2_023, 'third')
    ledger.recover_orphaned_holds(ledger.envelope_id, dead_broker_instance_ids=['replacement'], now=2_024)
    assert admit(ledger, key, 2_024, 'third')
    assert record(ledger, key, 2_025, success=True, attempt='second')['state'] == 'half_open'


def test_a_probe_that_hits_its_deadline_reopens_the_breaker_if_it_still_owns_the_slot(tmp_path):
    ledger, key = make(tmp_path), 'router:curator:default'
    for wall in (1_000, 1_001, 1_002):
        record(ledger, key, wall)
    assert admit(ledger, key, 1_062)
    status = record(ledger, key, 2_022, attempt='probe')
    assert status == dict(state='open', failures=1, open_until_wall=2_142)


def test_breaker_state_survives_reopening_the_ledger(tmp_path):
    ledger = make(tmp_path)
    for wall in (4_998, 4_999, 5_000):
        record(ledger, 'route:curator:default', wall)
    reopened = Ledger(ledger.path)
    assert reopened.rate_breaker_status('route:curator:default', 5_001.0)['state'] == 'open'


def test_cli_creates_reports_revokes_and_recovers(tmp_path, capsys):
    base = ['--runtime-root', str(tmp_path)]
    assert spend.main([*base, 'create', 'auth-1', '--lineage-key', LINEAGE, '--limit-usd', '3',
                       '--finish-reserve-usd', '1', '--expires-at', expiry()]) == 0
    created = json.loads(capsys.readouterr().out)
    assert created['schema'] == 'spend-authorization/4' and created['limit_usd'] == '3'
    assert 'holds' not in created
    assert spend.main([*base, 'status', 'auth-1', '--include-holds']) == 0
    assert json.loads(capsys.readouterr().out)['holds'] == []
    assert spend.main([*base, 'revoke', 'auth-1']) == 0
    assert json.loads(capsys.readouterr().out)['revoked'] is True
    assert spend.main([*base, 'recover', 'auth-1']) == 0
    with pytest.raises(SystemExit):
        spend.main([*base, 'create', 'auth-2', '--lineage-key', LINEAGE, '--limit-usd', '1.0', '--expires-at', expiry()])


def test_a_version_one_ledger_is_rejected(tmp_path):
    ledger = make(tmp_path)
    with sqlite3.connect(ledger.path) as db:
        db.execute('PRAGMA user_version = 1')
    with pytest.raises(ValueError):
        Ledger(ledger.path).status()


@pytest.mark.parametrize('stale', ['sqlite-version', 'envelope-schema'])
def test_live_ledger_rejects_previous_format(tmp_path, stale):
    ledger = make(tmp_path)
    with sqlite3.connect(ledger.path) as db:
        if stale == 'sqlite-version':
            db.execute('PRAGMA user_version = 3')
        else:
            db.execute("UPDATE envelopes SET schema = 'spend-authorization/3'")
    with pytest.raises(ValueError):
        ledger.status()


def test_retired_reflection_lane_is_rejected_by_api_and_database(tmp_path):
    ledger = make(tmp_path)
    with pytest.raises(ValueError, match='Unsupported spend lane'):
        hold(ledger, 'reflection')
    hold(ledger)
    with sqlite3.connect(ledger.path) as db, pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE holds SET lane = 'reflection'")


def test_rate_breaker_admit_reports_transactional_retry_after_and_session_live_holds(tmp_path):
    ledger, key = make(tmp_path), 'router:player:default'
    for wall in (1_000.0, 1_001.0, 1_002.0):
        record(ledger, key, wall)
    denied = ledger.rate_breaker_admit(key, 'a-1', 1_100.0, 'broker-1', now=1_010.2)
    assert not denied and denied.admitted is False and denied.retry_after_seconds == 52
    admitted = ledger.rate_breaker_admit(key, 'probe-1', 1_183.0, 'broker-1', now=1_063.0)
    assert admitted and admitted.admitted is True and admitted.retry_after_seconds is None
    occupied = ledger.rate_breaker_admit(key, 'a-2', 1_200.0, 'broker-1', now=1_064.0)
    assert not occupied and occupied.retry_after_seconds == 10
    p_hold = hold(ledger, 'player', session='s1')
    c_hold = hold(ledger, 'curator', session='s1')
    other = hold(ledger, 'curator', session='s2')
    assert {row['hold_id'] for row in ledger.session_live_holds('s1')} == {p_hold.hold_id, c_hold.hold_id}
    assert {row['hold_id'] for row in ledger.session_live_holds('s1', lanes=('curator',))} == {c_hold.hold_id}
    assert {row['hold_id'] for row in ledger.session_live_holds('s2', lanes=('curator',))} == {other.hold_id}
    ledger.settle_hold(c_hold.hold_id, Decimal('0.01'))
    assert ledger.session_live_holds('s1', lanes=('curator',)) == []


def test_session_live_holds_reads_under_concurrent_sqlite_writer_lock(tmp_path):
    ledger = make(tmp_path)
    c_hold = hold(ledger, 'curator', session='s1')
    writer = sqlite3.connect(ledger.path, isolation_level=None)
    try:
        writer.execute('BEGIN IMMEDIATE')
        live = ledger.session_live_holds('s1', lanes=('curator',), timeout=0.2)
        assert [row['hold_id'] for row in live] == [c_hold.hold_id]
    finally:
        writer.execute('ROLLBACK')
        writer.close()
    # Missing ledger path fails read-only without creating a zero-byte file.
    missing = tmp_path / 'absent.sqlite3'
    with pytest.raises(sqlite3.OperationalError):
        Ledger(missing).session_live_holds('s1', timeout=0.2)
    assert not missing.exists()
    # Revoked envelope with open breaker atomically refuses with envelope-revoked.
    for wall in (1_000.0, 1_001.0, 1_002.0):
        record(ledger, 'router:player:default', wall)
    ledger.revoke()
    decision = ledger.rate_breaker_admit('router:player:default', 'a-rev', 1_100.0, 'broker-1', now=1_010.0)
    assert not decision and decision.code == 'envelope-revoked' and decision.retry_after_seconds is None


def test_envelope_counters_reconcile_with_exact_hold_rows_across_terminal_dispositions(tmp_path):
    ledger = make(tmp_path)
    priced, deferred, released, orphan = [hold(ledger, usd='0.123456789', finish_up=True, session=f's{n}').hold_id
                                           for n in range(4)]
    for hold_id in (priced, deferred, orphan):
        ledger.mark_dispatched(hold_id)
    ledger.settle_hold(priced, Decimal('0.01234567891'))
    ledger.defer_capacity(deferred, diagnostic={'status': 429})
    ledger.release_pre_dispatch(released)
    ledger.recover_orphaned_holds(ledger.envelope_id, dead_broker_instance_ids=[BROKER])
    ledger.settle_hold(priced, Decimal('8'))  # retries cannot alter terminal accounting

    status = ledger.status(include_holds=True)
    tracked = sum(Decimal(row['settled_usd']) for row in status['holds'])
    exposure = sum(max(Decimal(0), Decimal(row['hold_usd']) - Decimal(row['settled_usd']))
                   for row in status['holds'] if row['state'] == 'missing_usage')
    assert Decimal(status['tracked_spend']) == tracked == Decimal('0.01234567891')
    assert Decimal(status['unresolved_exposure']) == exposure == Decimal('0.123456789')
    assert Decimal(status['finish_spent_or_held']) == tracked + exposure
    assert status['active_holds'] == '0'
    with sqlite3.connect(ledger.path) as db:
        places, tracked_units, active_units, exposure_units, finish_units = db.execute(
            'SELECT unit_places, tracked_units, active_units, exposure_units, finish_units FROM envelopes').fetchone()
    assert (places, tracked_units, active_units, exposure_units, finish_units) == (
        11, 1234567891, 0, 12345678900, 13580246791)


def test_status_and_breaker_reads_use_read_only_snapshots(tmp_path):
    ledger = make(tmp_path)
    decision = hold(ledger)
    other = Ledger(ledger.path)
    with ledger._transaction() as writer:
        writer.execute("UPDATE envelopes SET active_units = 0")
        assert other.envelope_id == ledger.envelope_id
        assert other.expires_wall() == ledger.expires_wall()
        assert other.rate_breaker_status('router:player:default')['state'] == 'closed'
        status = other.status(timeout=0.2)
        assert status['active_holds'] == '1' and 'holds' not in status
        assert [row['hold_id'] for row in other.status(include_holds=True, timeout=0.2)['holds']] == [decision.hold_id]
        writer.execute("UPDATE envelopes SET active_units = ?", (1_000_000_000,))
    with ledger._read_connection() as reader, pytest.raises(sqlite3.OperationalError, match='readonly'):
        reader.execute('UPDATE envelopes SET revoked = 1')


def test_v3_reader_can_inspect_a_ledger_that_live_admission_rejects(tmp_path):
    from harness.historical.spend import read_spend_ledger

    path = tmp_path / 'archived.sqlite3'
    with sqlite3.connect(path) as db:
        db.executescript("""
            PRAGMA journal_mode = WAL;
            PRAGMA user_version = 3;
            CREATE TABLE envelopes (id TEXT, schema TEXT);
            INSERT INTO envelopes VALUES ('historic', 'spend-authorization/3');
            CREATE TABLE holds (envelope_id TEXT, hold_id TEXT, created_wall REAL, state TEXT, hold_usd TEXT);
            INSERT INTO holds VALUES ('historic', 'archived-hold', 1, 'missing_usage', '0.123456789');
            CREATE TABLE rate_breakers (route_key TEXT);
            INSERT INTO rate_breakers VALUES ('router:curator');
        """)
    original = path.read_bytes()
    historical = read_spend_ledger(path)
    assert historical['envelope']['id'] == 'historic'
    assert historical['holds'][0]['hold_usd'] == '0.123456789'
    assert historical['rate_breakers'] == [{'route_key': 'router:curator'}]
    live = Ledger(path)
    with pytest.raises(ValueError, match='expected spend-authorization/4'):
        live.rate_breaker_admit('router:curator:flex', 'attempt-1', time.time() + 60, BROKER)
    with pytest.raises(ValueError, match='expected spend-authorization/4'):
        live.place_hold('historic', SESSION, 'player', '1', BROKER, time.time() + 60)
    assert path.read_bytes() == original
    with pytest.raises(ValueError, match='historical spend-authorization/3'):
        read_spend_ledger(make(tmp_path).path)
