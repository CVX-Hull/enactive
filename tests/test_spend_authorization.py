"""Offline SQLite admission, exact spend settlement and crash recovery."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import sqlite3

import pytest

from tools import spend_authorization as spend

LINEAGE = 'a' * 32
OTHER = 'b' * 32


def deadline(*, seconds=3600):
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()


def envelope(runtime, authorization_id='test', *, limit='1', reserve='0.1', scope=None):
    return spend.Ledger.create(runtime, authorization_id, limit, reserve, deadline(), scope)


def proxy_records(path, cap, charge='0', *, settled=True, breaches=0):
    path.mkdir(parents=True, exist_ok=True)
    (path / 'proxy-start.json').write_text(json.dumps(dict(cap_usd=str(cap))))
    (path / 'proxy-close.json').write_text(json.dumps(dict(
        schema='curator-proxy-close/1', settled=settled, spent_snapshot_usd=charge,
        pending_reserved_usd='0' if settled else '0.01', receipt_error=None,
        unsettled_requests=0 if settled else 1, revoked=bool(breaches), breaches=breaches)))


def test_sqlite_wal_concurrent_admission_and_idempotency(tmp_path):
    ledger = envelope(tmp_path, scope=[LINEAGE, OTHER])
    with closing(sqlite3.connect(ledger.path)) as db:
        assert db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
    first = ledger.reserve('first', 'curator', LINEAGE, '0.400', {'detail': 'fixed'})
    assert first == ledger.reserve('first', 'curator', LINEAGE, Decimal('0.4'), {'detail': 'fixed'})
    for lane, scope, amount, metadata in [
        ('sleep', LINEAGE, '0.4', {'detail': 'fixed'}), ('curator', OTHER, '0.4', {'detail': 'fixed'}),
        ('curator', LINEAGE, '0.41', {'detail': 'fixed'}), ('curator', LINEAGE, '0.4', {}),
    ]:
        with pytest.raises(ValueError, match='Conflicting'):
            ledger.reserve('first', lane, scope, amount, metadata)

    def compete(key):
        handle = spend.Ledger(tmp_path, 'test')
        try:
            handle.reserve(key, 'grooming', OTHER, '0.5', {})
        except ValueError as error:
            assert 'exceed' in str(error)
            return False
        return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(compete, ('second', 'third'))) == [False, True]
    assert ledger.status()['pending_conservative_usd'] == '0.9'


@pytest.mark.parametrize('authorization', ['', '..', 'a/b', 'a\\b', 'a.b'])
def test_unsafe_authorization_id(tmp_path, authorization):
    with pytest.raises(ValueError, match='identifier'):
        spend.Ledger(tmp_path, authorization)


def test_scope_wall_horizon_and_exact_decimal(tmp_path):
    ledger = envelope(tmp_path, limit='0.300000000000000000000000000011',
                      reserve='0.000000000000000000000000000001', scope=[LINEAGE])
    with pytest.raises(ValueError, match='excludes'):
        ledger.reserve('wrong', 'player', OTHER, '0.1', {})
    with pytest.raises(ValueError, match='wall_seconds'):
        ledger.reserve('late', 'player', LINEAGE, '0.1', {}, wall_seconds=4000)
    ledger.reserve('first', 'curator', LINEAGE, '0.10000000000000000000000000001', {})
    ledger.reserve('second', 'grooming', LINEAGE, '0.2', {})
    assert ledger.status()['pending_conservative_usd'] == '0.30000000000000000000000000001'
    with pytest.raises(ValueError, match='finish-up'):
        ledger.reserve('third', 'sleep', LINEAGE, '0.000000000000000000000000000001', {})
    with pytest.raises(ValueError, match='expired'):
        spend.Ledger.create(tmp_path, 'closed', '1', '0', deadline(seconds=-1), ['*'])


def player_case(runtime, *, reflected=True):
    ledger = envelope(runtime, limit='1.2', reserve='0.2', scope=[LINEAGE])
    ref = dict(schema=spend.REF_SCHEMA, authorization_id='test', deadline_utc=ledger.status()['deadline_utc'],
               player_reservation_key='player', reflection_reservation_key='reflection' if reflected else None,
               curator_reservation_key=None)
    profile = dict(session='c' * 32, spend_authorization=ref, spend_limit_usd='1.0', ending_reserve=dict(usd='0.20'),
                   reflection=dict(spend_cap_usd='0.3') if reflected else None)
    directory = runtime / 'run'
    directory.mkdir()
    route = dict(unpriced_request_usd='0.05')
    return ledger, directory, route, profile


def seal_player(directory, profile, *, reported='0.8', reflection='0.1', incomplete=False):
    ref = profile['spend_authorization']
    accounting = dict(reported_usd=reported, unpriced_requests=3, spend_complete=not incomplete,
                      unpriced_request_usd='0.05', spend_limit_usd=profile['spend_limit_usd'])
    driver = dict(accounting, schema='player-driver/8', spend_authorization=ref,
                  reflection_reported_usd=reflection, reflection_unpriced_requests=1 if reflection != '0' else 0)
    receipt = dict(schema='campaign-receipt/8', session=profile['session'], ended_wall=91, driver=driver,
                   deciding_hosts_quiescent=True, spend_authorization=ref, accounting=accounting)
    for name, value in (('driver.json', driver), ('receipt.json', receipt)):
        (directory / name).write_text(json.dumps(value))


def test_player_and_reflection_slices_settle_atomically_with_full_foreground_charge(tmp_path):
    ledger, directory, route, profile = player_case(tmp_path)
    ref = profile['spend_authorization']
    rows = spend.player_requests(directory, profile, route, LINEAGE)
    assert [(row[1], row[3]) for row in rows] == [('player', Decimal('0.7')), ('reflection', Decimal('0.3'))]
    ledger.reserve_many(rows)
    assert ledger.status()['pending_conservative_usd'] == '1'
    with pytest.raises(ValueError, match='finish-up'):
        ledger.reserve('curator', 'curator', LINEAGE, '0.000001', {})
    with pytest.raises(ValueError, match='finish-up'):
        ledger.reserve('grooming', 'grooming', LINEAGE, '0.1', {})
    ledger.verify(rows, deadline=ref['deadline_utc'], start=True)
    with pytest.raises(ValueError, match='already started'):
        ledger.verify(rows, deadline=ref['deadline_utc'], start=True)
    ledger = spend.Ledger(tmp_path, 'test')
    with pytest.raises(ValueError, match='canonical regular file'):
        ledger.settle_player(directory)
    seal_player(directory, profile, incomplete=True)
    with pytest.raises(ValueError, match='Incomplete player spend'):
        ledger.settle_player(directory)
    assert ledger.status()['pending_conservative_usd'] == '1'
    seal_player(directory, profile)
    ledger.settle_player(directory)
    ledger.settle_player(directory)
    status = ledger.status()
    assert status['settled_usd'] == '0.95' and status['pending_conservative_usd'] == '0' and not status['breached']
    assert {row['lane']: row['charge'] for row in status['reservations']} == {'player': '0.8', 'reflection': '0.15'}
    seal_player(directory, profile, reported='0.81')
    with pytest.raises(ValueError, match='Conflicting'):
        ledger.settle_player(directory)


def test_disabled_reflection_and_full_envelope_breach(tmp_path):
    ledger, directory, route, profile = player_case(tmp_path, reflected=False)
    ref = profile['spend_authorization']
    rows = spend.player_requests(directory, profile, route, LINEAGE)
    assert len(rows) == 1 and rows[0][3] == 1
    ledger.reserve_many(rows)
    ledger.verify(rows, deadline=ref['deadline_utc'], start=True)
    seal_player(directory, profile, reported='1.1', reflection='0')
    ledger.settle_player(directory)
    status = ledger.status()
    assert status['settled_usd'] == '1.25'
    assert status['pending_conservative_usd'] == '0'
    assert status['breached'] and status['breach_detail']['reservation_keys'] == ['player']
    with pytest.raises(ValueError, match='breached'):
        ledger.reserve('later', 'grooming', LINEAGE, '0.01', {})
    ledger.close()
    assert ledger.status()['closed']


@pytest.mark.parametrize('invalid', [None, 'driver', 'ended_wall', 'deciding_hosts_quiescent',
                                    'spend_complete', 'reported_usd', 'observed_attempts', 'unpriced_requests'])
def test_zero_actor_receipt_requires_exact_proof_and_settles_both_started_slices(tmp_path, invalid):
    ledger, directory, route, profile = player_case(tmp_path)
    ref = profile['spend_authorization']
    rows = spend.player_requests(directory, profile, route, LINEAGE)
    ledger.reserve_many(rows)
    ledger.verify(rows, deadline=ref['deadline_utc'], start=True)
    accounting = dict(spend_complete=True, reported_usd='0', observed_attempts=0, unpriced_requests=0,
                      unpriced_request_usd='0.05', spend_limit_usd=profile['spend_limit_usd'])
    receipt = dict(schema='campaign-receipt/8', session=profile['session'], ended_wall=91, driver=None,
                   deciding_hosts_quiescent=True, spend_authorization=ref, accounting=accounting)
    if invalid == 'driver':
        (directory / 'driver.json').write_text('{}')
    elif invalid in receipt:
        receipt[invalid] = 0
    elif invalid:
        accounting[invalid] = {'spend_complete': False, 'reported_usd': '0.01',
                               'observed_attempts': 1, 'unpriced_requests': 1}[invalid]
    (directory / 'receipt.json').write_text(json.dumps(receipt))
    if invalid:
        with pytest.raises(ValueError, match='close-out proof|spend proof'):
            ledger.settle_player(directory)
        assert ledger.status()['pending_conservative_usd'] == '1'
    else:
        ledger.settle_player(directory)
        ledger.settle_player(directory)
        assert all((row['status'], row['charge'], row['started']) == ('settled', '0', 1)
                   for row in ledger.status()['reservations'])


def test_reflection_subcap_cannot_cut_into_player_finish_reserve(tmp_path):
    _, directory, route, profile = player_case(tmp_path)
    profile['reflection']['spend_cap_usd'] = '0.76'
    with pytest.raises(ValueError, match='ending reserve'):
        spend.player_requests(directory, profile, route, LINEAGE)


@pytest.mark.parametrize('lane', ['curator', 'grooming', 'sleep'])
def test_proxy_close_reconciles_registered_slice_and_keeps_orphan_pending(tmp_path, lane):
    ledger = envelope(tmp_path)
    path = tmp_path / 'child'
    row = ('proxy', lane, OTHER, '0.5', dict(proxy_root=str(tmp_path), session='session'))
    ledger.reserve(*row)
    ledger.verify([row], deadline=ledger.status()['deadline_utc'], start=True)
    ledger.start_proxy('proxy', path, '0.3', wall_seconds=15)
    with pytest.raises(ValueError, match='remaining'):
        ledger.start_proxy('proxy', tmp_path / 'excess', '0.21')
    ledger = spend.Ledger(tmp_path, 'test')
    with pytest.raises(ValueError, match='unsettled'):
        ledger.close()
    if lane == 'curator':
        (tmp_path.parent / 'spend-close.json').write_text(json.dumps(dict(
            schema='curator-spend-close/1', reservation_key='proxy', session='session')))
    proxy_records(path, '0.3', '0.31', settled=False)
    with pytest.raises(ValueError, match='incomplete'):
        ledger.settle('proxy')
    assert ledger.status()['pending_conservative_usd'] == '0.5'
    proxy_records(path, '0.3', '0.31', breaches=1)
    ledger.settle('proxy')
    ledger.settle('proxy')
    assert ledger.status()['settled_usd'] == '0.31'
    ledger.close()
