"""Offline SQLite admission, exact spend settlement and crash recovery."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import sqlite3
from unittest.mock import Mock, patch

import pytest

from harness.jsonio import file_sha256
from tests.test_campaign_resume import clean_admission, convert, put, rebind, update_manifest_pin
from tests.test_campaign_run import git, package, rewrite_route
from tools import campaign_package, campaign_run, lineage_head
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
            handle.reserve(key, 'sleep', OTHER, '0.5', {})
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
    ledger.reserve('second', 'sleep', LINEAGE, '0.2', {})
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
        ledger.reserve('sleep', 'sleep', LINEAGE, '0.1', {})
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
        ledger.reserve('later', 'sleep', LINEAGE, '0.01', {})
    ledger.close()
    assert ledger.status()['closed']


@pytest.mark.parametrize('invalid,started', [
    (invalid, started)
    for invalid in (None, 'driver', 'ended_wall', 'deciding_hosts_quiescent', 'spend_complete',
                    'reported_usd', 'observed_attempts', 'unpriced_requests', 'mixed-starts')
    for started in (False, True)
] + [('proxy', False)])
def test_zero_actor_receipt_requires_exact_proof_and_matching_starts(tmp_path, invalid, started):
    ledger, directory, route, profile = player_case(tmp_path)
    ref = profile['spend_authorization']
    rows = spend.player_requests(directory, profile, route, LINEAGE)
    ledger.reserve_many(rows)
    if invalid == 'mixed-starts':
        ledger.verify(rows[:1] if started else rows[1:], deadline=ref['deadline_utc'], start=True)
    elif started:
        ledger.verify(rows, deadline=ref['deadline_utc'], start=True)
    elif invalid == 'proxy':
        with closing(sqlite3.connect(ledger.path)) as db, db:
            db.execute('INSERT INTO proxy_session (reservation_key, path, cap) VALUES (?, ?, ?)',
                       ('reflection', str(tmp_path / 'unexpected-proxy'), '0.1'))
    accounting = dict(spend_complete=True, reported_usd='0', observed_attempts=0, unpriced_requests=0,
                      unpriced_request_usd='0.05', spend_limit_usd=profile['spend_limit_usd'])
    receipt = dict(schema='campaign-receipt/8', session=profile['session'], ended_wall=91, driver=None,
                   deciding_hosts_quiescent=True, spend_authorization=ref, accounting=accounting)
    if invalid == 'driver':
        (directory / 'driver.json').write_text('{}')
    elif invalid in receipt:
        receipt[invalid] = 0
    elif invalid in accounting:
        accounting[invalid] = {'spend_complete': False, 'reported_usd': '0.01',
                               'observed_attempts': 1, 'unpriced_requests': 1}[invalid]
    (directory / 'receipt.json').write_text(json.dumps(receipt))
    if invalid:
        with pytest.raises(ValueError, match='close-out proof|spend proof|matching reservation starts|already started'):
            ledger.settle_player(directory)
        assert ledger.status()['pending_conservative_usd'] == '1'
    else:
        ledger.settle_player(directory)
        ledger.settle_player(directory)
        assert all((row['status'], row['charge'], row['started']) == ('settled', '0', int(started))
                   for row in ledger.status()['reservations'])


def test_reconcile_admission_one_refused_before_spend_check(tmp_path, clean_admission, monkeypatch, capsys):
    args, clean_profile, clean_receipt, userdir, _ = clean_admission
    runtime = tmp_path / '.runtime'
    ledger = spend.Ledger(runtime, args.spend_authorization)
    lineage = lineage_head.lineage_key(args.world, args.lineage)
    clean_ref = spend.package_ref(ledger, clean_profile['session'], reflection=False, curator=False)
    clean_profile['spend_authorization'] = clean_receipt['spend_authorization'] = clean_ref
    clean_rows = spend.player_requests(args.run, clean_profile, dict(unpriced_request_usd='0.05'), lineage)
    ledger.reserve_many(clean_rows)
    ledger.verify(clean_rows, deadline=clean_ref['deadline_utc'], start=True)
    clean_receipt['accounting']['spend_limit_usd'] = clean_profile['spend_limit_usd']
    clean_receipt['driver'].update(spend_authorization=clean_ref, reflection_reported_usd='0',
                                   reflection_unpriced_requests=0)
    put(args.run / 'driver.json', clean_receipt['driver'])
    put(args.run / 'manifest.json', clean_profile)
    update_manifest_pin(args.run)
    rebind(args.run, clean_receipt, userdir, root=tmp_path)
    ledger.settle_player(args.run)

    directory, profile = package(tmp_path, world=args.world, lineage=args.lineage, name='failed')
    profile['session'] = 'd' * 32
    profile['reflection'] = dict(every_decisions=4, max_requests=2, spend_cap_usd='0.01', timeout_seconds=5)
    rewrite_route(directory, profile, reflection=profile['reflection'])
    put(directory / 'manifest.json', profile)
    config = tmp_path / 'curator.json'
    put(config, dict(schema='curator-runner-config/3', arm='terra', cap_usd='0.3',
                     knowledge_root=str(args.knowledge_root), upstream='http://127.0.0.1:1'))
    with git():
        ref = spend.reserve_package(directory, ledger.authorization_id, curator_config=config, root=tmp_path)

    class LaunchClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return spend.utc_deadline(ref['deadline_utc']) - timedelta(seconds=1)

    reserve = campaign_run.OwnedTarget.reserve

    def advance_clock_after_reserve(owner):
        reserve(owner)
        monkeypatch.setattr(spend, 'datetime', LaunchClock)

    def preflight(path):
        profile, route, target = campaign_package.preflight(path)
        return profile, dict(route, api_key_env='OFFLINE_KEY'), target

    monkeypatch.setattr(campaign_run, 'ROOT', tmp_path)
    monkeypatch.setattr(campaign_run, 'preflight', preflight)
    monkeypatch.setattr(campaign_run.OwnedTarget, 'reserve', advance_clock_after_reserve)
    start = Mock(side_effect=AssertionError('Native launch must be refused'))
    monkeypatch.setattr(campaign_run.OwnedTarget, 'start', start)
    monkeypatch.setenv('OFFLINE_KEY', 'fixture-secret')
    # Interrupt automatic close-out to exercise the manual reconciliation entry points.
    with git(), patch.object(spend.Ledger, 'settle_player', side_effect=OSError('interrupted settlement')):
        report = campaign_run.run_campaign(directory)
    start.assert_not_called()
    assert 'Planned wall_seconds exceeds the authorization deadline' in report['reason']
    assert (directory / 'started.json').is_file() and (directory / 'receipt.json').is_file()
    with pytest.raises(ValueError, match='open or unsettled'):
        convert(args, tmp_path)
    cli = ['--runtime-root', str(runtime)]
    assert spend.main([*cli, 'reconcile', ledger.authorization_id, '--run', str(directory)]) == 0
    assert spend.main([*cli, 'reconcile', ledger.authorization_id, '--reservation-key',
                       ref['curator_reservation_key']]) == 0
    assert spend.main([*cli, 'close', ledger.authorization_id]) == 0
    status = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert status['closed'] and status['pending_conservative_usd'] == '0'
    failed_rows = [row for row in status['reservations'] if row['metadata']['session'] == profile['session']]
    assert {row['lane'] for row in failed_rows} == {'player', 'reflection', 'curator'}
    assert all((row['started'], row['status'], row['charge']) == (0, 'settled', '0') for row in failed_rows)
    assert convert(args, tmp_path)['spend_authorization'] == ledger.authorization_id


def test_reserve_package_requires_config_when_admission_one_pins_curator(tmp_path, monkeypatch):
    directory, profile = package(tmp_path, world='Wilderness', lineage='Survivor')
    frozen = directory / 'curator-runner-config.json'
    put(frozen, dict(schema='curator-runner-config/3', arm='terra', cap_usd='0.3',
                     knowledge_root=str(tmp_path / '.runtime/knowledge/test')))
    profile['initial_files'][str(frozen)] = file_sha256(frozen)
    manifest = directory / 'manifest.json'
    put(manifest, profile)
    original = manifest.read_bytes()
    runtime = tmp_path / '.runtime'
    ledger = envelope(runtime, limit='2')
    monkeypatch.setattr(campaign_package, 'ROOT', tmp_path)
    monkeypatch.setattr(campaign_package.subprocess, 'run', Mock())
    with git(), pytest.raises(ValueError, match='Curator reservation must match the frozen runner configuration'):
        spend.reserve_package(directory, ledger.authorization_id, root=tmp_path)
    assert manifest.read_bytes() == original
    assert ledger.status()['reservations'] == []


def test_reflection_subcap_cannot_cut_into_player_finish_reserve(tmp_path):
    _, directory, route, profile = player_case(tmp_path)
    profile['reflection']['spend_cap_usd'] = '0.76'
    with pytest.raises(ValueError, match='ending reserve'):
        spend.player_requests(directory, profile, route, LINEAGE)


@pytest.mark.parametrize('lane', ['curator', 'sleep'])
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


@pytest.mark.parametrize('artifact', [None, 'proxy-start.json', 'proxy-ledger.jsonl', 'proxy-close.json'])
def test_unstarted_sleep_reservation_releases_only_without_proxy_artifacts(tmp_path, artifact):
    ledger = envelope(tmp_path)
    root = tmp_path / 'proxy'
    directory = root / 'lineage' / 'session'
    directory.mkdir(parents=True)
    ledger.reserve('sleep', 'sleep', OTHER, '0.5', dict(proxy_root=str(root)))
    if artifact is not None:
        (directory / artifact).touch()
        with pytest.raises(ValueError, match='No proxy close-out proof; reservation remains pending'):
            ledger.settle('sleep')
        with pytest.raises(ValueError, match='unsettled'):
            ledger.close()
    else:
        ledger.settle('sleep')
        ledger.settle('sleep')
        row, = ledger.status()['reservations']
        assert not row['started'] and row['charge'] == '0' and row['status'] == 'settled'
        ledger.close()


@pytest.mark.parametrize('registered', [False, True])
def test_started_sleep_reservation_requires_proxy_close_out(tmp_path, registered):
    ledger = envelope(tmp_path)
    root = tmp_path / 'proxy'
    request = ('sleep', 'sleep', OTHER, '0.5', dict(proxy_root=str(root)))
    ledger.reserve(*request)
    ledger.verify([request], deadline=ledger.status()['deadline_utc'], start=True)
    if registered:
        directory = root / 'lineage' / 'session'
        directory.mkdir(parents=True)
        ledger.start_proxy('sleep', directory, '0.5')
        put(directory / 'proxy-start.json', {'cap_usd': '0.5'})
    with pytest.raises(ValueError, match='No proxy close-out proof; reservation remains pending'):
        ledger.settle('sleep')
    assert ledger.status()['pending_conservative_usd'] == '0.5'
    with pytest.raises(ValueError, match='unsettled'):
        ledger.close()


def test_retired_grooming_lane_is_rejected(tmp_path):
    ledger = envelope(tmp_path)
    assert 'grooming' not in spend.LANES
    with pytest.raises(ValueError):
        ledger.reserve('retired', 'grooming', LINEAGE, '0.1', {})
