"""The tracked development-run ledger (dev-run/4), the run-metrics/2 snapshot and the generated run tables.

The 192 sealed `dev-run/3` rows and their `run-metrics/1` snapshot are read only through `harness.historical`."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from decimal import Decimal
from pathlib import Path
import sqlite3
import time

import pytest

from tools import run_ledger, spend_authorization
from tools.evaluate import has_blocks, main as evaluate_main, read_snapshot, table
from tools.run_ledger import LedgerError, main, package_row, read_ledger, totals

SESSION = 'a' * 32
COMMIT = 'b' * 40
CLAIM = 'e' * 32
STARTED, ENDED = 1794038718.5, 1794038818.1
RECEIPT_SPEND = dict(reported_usd='1', observed_attempts=10, unreported_attempts=0, complete=True)


def package(root: Path, name: str = 'lh9a1', *, receipt: bool = True, outcome: str = 'orderly_stop',
            session: str = SESSION, spend: dict | None = RECEIPT_SPEND,
            experiment_overlay: dict | None = None) -> Path:
    """A finished package: its manifest, the supervisor's terminal and the receipt it binds."""
    directory = root / name
    directory.mkdir(parents=True)
    manifest = json.dumps(dict(schema='campaign-run/20', context={}, session=session, source_commit=COMMIT,
        labels=dict(world='cdda-main', lineage='L9'), experiment_overlay=experiment_overlay,
        lineage=dict(key='k' * 8, config_sha256='d' * 64, parent_checkpoint_sha256=None, claim_id=CLAIM))).encode()
    (directory / 'manifest.json').write_bytes(manifest)
    digest = hashlib.sha256(manifest).hexdigest()
    sha = None
    if receipt:
        receipt_outcome = 'incomplete' if outcome == 'failed_pre_actor' else 'player_cannot_continue_unassessed'
        body = json.dumps(dict(schema='campaign-receipt/11', session=session, manifest_sha256=digest,
            started_at=STARTED, ended_at=ENDED, outcome=receipt_outcome, spend=spend)).encode()
        (directory / 'receipt.json').write_bytes(body)
        sha = hashlib.sha256(body).hexdigest()
    (directory / 'watch-terminal.json').write_text(json.dumps(dict(
        schema='campaign-watch-terminal/5', session=session, claim_id=CLAIM, manifest_sha256=digest, outcome=outcome,
        ended_at=ENDED + 1, receipt_sha256=sha, receipt_ref='receipt.json' if receipt else None,
        pause_requested=outcome == 'paused', reason='operator' if outcome == 'paused' else None)))
    return directory


def row(**changes) -> dict:
    base = dict(schema='dev-run/4', study=999, run='lh9a1', label='lh9a1', arm=None, start=None,
        lineage='L9', session=SESSION, source_commit=COMMIT, ended='2026-11-07T08:06:59Z',
        outcome='orderly_stop', attempts=10, unreported_attempts=0, spend_complete=True,
        wall_seconds=100, spend_usd='1', provider_usd='1', accounting_basis='receipt')
    return base | changes


def write(path: Path, *rows: dict) -> Path:
    path.write_text(''.join(json.dumps(r) + '\n' for r in rows))
    return path


def test_the_tracked_ledger_and_snapshot_read_as_current():
    read_ledger()
    read_snapshot(run_ledger.ROOT / 'data/evaluation/run-metrics.jsonl')
    assert main(['check']) == 0


def test_a_row_is_derived_from_the_verified_terminal_and_the_receipt_it_binds(tmp_path):
    value = run_ledger.package_row(package(tmp_path / 'packages'), study=999, label='lh9a1')
    # Experiment labels, rounded wall time, UTC terminal time and reported spend come from the bound files.
    assert value == row()
    assert totals([value], 999, Decimal('0.3'))['headroom_usd'] == '-2.7'
    assert read_ledger(write(tmp_path / 'current.jsonl', value)) == [value]
    with pytest.raises(LedgerError, match='unsupported row version'):
        read_ledger(write(tmp_path / 'old.jsonl', dict(value, schema='dev-run/3')))
    with pytest.raises(LedgerError, match='is not valid|unexpected|additional'):
        read_ledger(write(tmp_path / 'extra.jsonl', dict(value, admission=1)))


def test_a_pre_store_terminal_records_a_terminal_only_row(tmp_path):
    value = run_ledger.package_row(package(tmp_path / 'packages', receipt=False, outcome='failed_pre_actor'),
                                   study=999, label='x')
    assert (value['accounting_basis'], value['attempts'], value['unreported_attempts'], value['spend_complete'],
            value['wall_seconds'], value['spend_usd'], value['provider_usd'],
            value['outcome']) == ('terminal-only', None, None, None, None, None, None, 'failed_pre_actor')
    assert read_ledger(write(tmp_path / 'ledger.jsonl', value)) == [value]
    assert totals([value], 999, None)['spend_usd'] == '0'


def test_ordinary_continuous_play_appends_receipt_spend_without_experiment_labels(tmp_path):
    existing = row()
    ledger = write(tmp_path / 'runs.jsonl', existing)
    session = 'c' * 32
    directory = package(tmp_path / 'packages', name='2026-12-05_run', session=session)
    assert main(['--ledger', str(ledger), 'record', str(directory), '--study', '999']) == 0
    assert read_ledger(ledger) == [
        existing, row(run='2026-12-05_run', label='2026-12-05_run', session=session, arm=None, start=None),
    ]


def test_a_bound_early_exit_receipt_without_spend_records_terminal_only_accounting(tmp_path):
    ledger = write(tmp_path / 'runs.jsonl')
    directory = package(tmp_path / 'packages', outcome='failed_pre_actor', spend=None)
    assert main(['--ledger', str(ledger), 'record', str(directory), '--study', '999']) == 0
    assert read_ledger(ledger) == [row(arm=None, start=None, outcome='failed_pre_actor', accounting_basis='terminal-only',
                                      attempts=None, unreported_attempts=None, spend_complete=None,
                                      spend_usd=None, provider_usd=None)]


def test_post_actor_receipt_without_spend_is_unaccounted_and_withholds_admission(tmp_path, capsys):
    ledger = write(tmp_path / 'runs.jsonl')
    directory = package(tmp_path / 'packages', outcome='failed_post_actor', spend=None)
    assert main(['--ledger', str(ledger), 'record', str(directory), '--study', '999']) == 0
    recorded = read_ledger(ledger)
    assert recorded == [row(arm=None, start=None, outcome='failed_post_actor', accounting_basis='unaccounted',
                            attempts=None, unreported_attempts=None, spend_complete=None,
                            spend_usd=None, provider_usd=None)]
    summary = totals(recorded, 999, Decimal('30'))
    assert (summary['accounting_complete'], summary['incomplete_admissions'],
            summary['headroom_usd'], summary['admit']) == (False, 1, None, False)
    # A bound receipt missing the `spend` key altogether is refused.
    missing = package(tmp_path / 'missing_spend', name='lh9ms', session='c1' * 16)
    body = json.loads((missing / 'receipt.json').read_text())
    del body['spend']
    raw = json.dumps(body).encode()
    (missing / 'receipt.json').write_bytes(raw)
    term = json.loads((missing / 'watch-terminal.json').read_text())
    term['receipt_sha256'] = hashlib.sha256(raw).hexdigest()
    (missing / 'watch-terminal.json').write_text(json.dumps(term))
    assert main(['--ledger', str(ledger), 'record', str(missing), '--study', '999']) == 1
    assert 'missing spend' in capsys.readouterr().err


@pytest.mark.parametrize('spend', [
    dict(reported_usd='0', observed_attempts=2, unreported_attempts=2, complete=False),
    dict(reported_usd='0.5', observed_attempts=3, unreported_attempts=1, complete=True),
], ids=['incomplete-trace', 'unreported-attempt'])
def test_incomplete_receipt_preserves_lower_bound_and_withholds_admission(tmp_path, spend):
    ledger = write(tmp_path / 'runs.jsonl')
    directory = package(tmp_path / 'packages', spend=spend)
    assert main(['--ledger', str(ledger), 'record', str(directory), '--study', '999']) == 0
    recorded = read_ledger(ledger)
    assert recorded == [row(arm=None, start=None, attempts=spend['observed_attempts'],
                            unreported_attempts=spend['unreported_attempts'], spend_complete=spend['complete'],
                            spend_usd=None, provider_usd=spend['reported_usd'], accounting_basis='receipt')]
    summary = totals(recorded, 999, Decimal('10'))
    assert (summary['accounting_complete'], summary['incomplete_admissions'],
            summary['provider_usd'], summary['headroom_usd'], summary['admit']) == (
                False, 1, spend['reported_usd'], None, False)


@pytest.mark.parametrize('dispatched', [False, True], ids=['verified-refusal', 'unknown-upstream-charge'])
def test_ledger_verifies_zero_only_when_the_refusal_has_no_accounting_gap(tmp_path, dispatched):
    ledger = write(tmp_path / 'runs.jsonl')
    directory = package(tmp_path / 'packages', spend=dict(reported_usd='0', observed_attempts=1,
                        unreported_attempts=int(dispatched), complete=not dispatched))
    assert main(['--ledger', str(ledger), 'record', str(directory), '--study', '999']) == 0
    recorded = read_ledger(ledger)
    assert (recorded[0]['attempts'], recorded[0]['unreported_attempts'], recorded[0]['spend_usd']) == (
        1, int(dispatched), None if dispatched else '0')
    summary = totals(recorded, 999, Decimal('10'))
    assert summary['provider_usd'] == '0'
    assert summary['accounting_complete'] == (not dispatched)
    assert summary['headroom_usd'] == (None if dispatched else '10')


def test_record_derives_a_row_and_refuses_repeats_and_unverified_packages(tmp_path, capsys):
    ledger = write(tmp_path / 'runs.jsonl')
    directory = package(tmp_path / 'packages')
    arguments = ['--ledger', str(ledger), 'record', str(directory), '--study', '999', '--label', 'lh9a1']
    assert main(arguments) == 0
    assert read_ledger(ledger) == [row()]
    assert main(arguments) == 1 and 'already recorded' in capsys.readouterr().err
    unfinished = tmp_path / 'unfinished'
    package(unfinished, 'lh9a2', session='c' * 32)
    (unfinished / 'lh9a2' / 'watch-terminal.json').unlink()
    assert main(['--ledger', str(ledger), 'record', str(unfinished / 'lh9a2'), '--study', '999']) == 1
    assert 'a verified terminal and its receipt are required' in capsys.readouterr().err
    tampered = package(tmp_path / 'tampered', 'lh9a3', session='d' * 32)
    (tampered / 'receipt.json').write_text(json.dumps(dict(schema='campaign-receipt/11', session='d' * 32)))
    assert main(['--ledger', str(ledger), 'record', str(tampered), '--study', '999']) == 1
    assert 'receipt_sha256' in capsys.readouterr().err
    # Closed receipt spend validation: canonical USD, strict integer counts, bool complete, no extra/missing keys.
    for name, spend, session in (
        ('lh9a4', RECEIPT_SPEND | dict(reported_usd='1.50'), 'e1' * 16),
        ('lh9a5', RECEIPT_SPEND | dict(reported_usd=1.0), 'e2' * 16),
        ('lh9a6', 'bad', 'e3' * 16),
        ('lh9a7', dict(reported_usd='1'), 'e4' * 16),
        ('lh9a8', RECEIPT_SPEND | dict(observed_attempts=2.0), 'e5' * 16),
        ('lh9a9', RECEIPT_SPEND | dict(unreported_attempts=-1), 'e6' * 16),
        ('lh9a10', RECEIPT_SPEND | dict(unreported_attempts=11), 'e7' * 16),
        ('lh9a11', RECEIPT_SPEND | dict(complete='yes'), 'e8' * 16),
        ('lh9a12', RECEIPT_SPEND | dict(extra=1), 'e9' * 16),
    ):
        assert main(['--ledger', str(ledger), 'record', str(package(tmp_path / name, name, spend=spend, session=session)),
                     '--study', '999']) == 1
        assert capsys.readouterr().err.startswith('Run ledger:')
    with pytest.raises(SystemExit):  # the figures are never typed in
        main([*arguments, '--provider-usd', '1.0'])
    capsys.readouterr()
    assert len(read_ledger(ledger)) == 1


def test_record_defaults_the_label_and_refuses_earlier_package_versions(tmp_path, capsys):
    ledger = write(tmp_path / 'runs.jsonl')
    directory = package(tmp_path / 'packages', spend=RECEIPT_SPEND | dict(reported_usd='0'))
    assert main(['--ledger', str(ledger), 'record', str(directory), '--study', '999']) == 0
    assert read_ledger(ledger)[0] == row(spend_usd='0', provider_usd='0')
    # Supervisory terminal outcomes (paused or failed_post_actor) binding an earlier receipt keep the terminal outcome and receipt spend.
    for term_outcome in ('paused', 'failed_post_actor'):
        pkg_dir = package(tmp_path / f'{term_outcome}_pkg', name=f'{term_outcome}_pkg',
                          session=('c0' if term_outcome == 'paused' else 'd0') * 16,
                          spend=RECEIPT_SPEND | dict(reported_usd='0.1'))
        term_path = pkg_dir / 'watch-terminal.json'
        term_path.write_text(json.dumps(json.loads(term_path.read_text()) | dict(
            outcome=term_outcome, pause_requested=(term_outcome == 'paused'))))
        derived = run_ledger.package_row(pkg_dir, study=999, label=f'{term_outcome}_pkg')
        assert derived['outcome'] == term_outcome and derived['spend_usd'] == '0.1'
    for name, file, schema, message in (('lh9a2', 'manifest.json', 'campaign-run/16', 'campaign-run/16 is read only'),
                                        ('lh9a3', 'receipt.json', 'campaign-receipt/8', 'receipt_sha256')):
        other = package(tmp_path / name, name=name, session='f0' * 16)
        (other / file).write_text(json.dumps(json.loads((other / file).read_text()) | dict(schema=schema)))
        assert main(['--ledger', str(ledger), 'record', str(other), '--study', '999']) == 1
        assert message in capsys.readouterr().err


@pytest.mark.parametrize('bad, message', [
    (dict(schema='dev-run/0'), 'unsupported row version'),
    (dict(spend_usd='0.5'), 'complete receipt spend_usd must match provider_usd'),
    (dict(spend_usd='2'), 'complete receipt spend_usd must match provider_usd'),
    (dict(spend_usd=None), 'complete receipt accounting requires recorded spend_usd'),
    (dict(spend_complete=False, spend_usd='1'), 'incomplete receipt accounting must leave spend_usd null'),
    (dict(unreported_attempts=1, spend_usd='1'), 'incomplete receipt accounting must leave spend_usd null'),
    (dict(unreported_attempts=11, spend_usd=None), 'unreported_attempts cannot exceed attempts'),
    (dict(attempts=2.0), 'attempts must be a non-negative integer'),
    (dict(accounting_basis='terminal-only'), 'terminal-only row must carry null receipt accounting'),
    (dict(accounting_basis='unaccounted'), 'unaccounted row must carry null receipt accounting'),
    (dict(run='valid\n'), 'does not match'),
    (dict(spend_usd='1.0'), 'does not match'),
    (dict(attempts=-1), 'attempts'),
    (dict(accounting_basis='historical'), 'accounting_basis'),
    (dict(label=None), 'label'),
    (dict(start='S0'), 'S0'),
    (dict(start='S01'), 'S01'),
    (dict(start='S100'), 'S100'),
])
def test_unversioned_inconsistent_or_invalid_rows_are_rejected(tmp_path, bad, message):
    with pytest.raises(LedgerError, match=message):
        read_ledger(write(tmp_path / 'runs.jsonl', row(**bad)))


def test_start_labels_run_from_s1_to_s99(tmp_path):
    rows = [row(start='S3', run='lh9a3', session='a' * 32), row(start='S99', run='lh9a4', session='b' * 32)]
    assert [r['start'] for r in read_ledger(write(tmp_path / 'runs.jsonl', *rows))] == ['S3', 'S99']


def test_a_repeated_run_is_rejected(tmp_path):
    with pytest.raises(LedgerError, match='duplicate run'):
        read_ledger(write(tmp_path / 'runs.jsonl', row(), row()))
    unversioned = tmp_path / 'old.jsonl'
    unversioned.write_text('{"run": "x", "provider_usd": 1}\n')
    with pytest.raises(LedgerError, match='unsupported row version None'):
        read_ledger(unversioned)
    with pytest.raises(LedgerError, match='is already recorded'):
        read_ledger(write(tmp_path / 'sessions.jsonl', row(), row(run='lh9a2')))


def test_totals_apply_the_actual_spend_admission_rule():
    rows = [row(run='a', spend_usd='5', provider_usd='5'), row(run='b', spend_usd='7', provider_usd='7')]
    result = totals(rows, 999, Decimal('30'))
    assert (result['spend_usd'], result['largest_run_usd'], result['headroom_usd'], result['admit'],
            result['accounting_complete'], result['incomplete_admissions']) == ('12', '7', '4', True, True, 0)
    assert result['provider_usd'] == '12'
    assert result['admissions_without_provider_subtotal'] == 0
    assert totals(rows, 999, Decimal('25'))['admit'] is False
    assert totals(rows, 1, None) == dict(study=1, admissions=0, attempts=0, unreported_attempts=0, wall_seconds=0,
                                        provider_usd='0', admissions_without_provider_subtotal=0,
                                        incomplete_admissions=0, accounting_complete=True,
                                        spend_usd='0', largest_run_usd='0')
    first = totals([], 1, Decimal('150'), Decimal('6.50'))  # #382's forecast before any admission completes
    assert (first['largest_run_usd'], first['headroom_usd']) == ('6.5', '137.00')
    assert totals(rows, 999, Decimal('30'), Decimal('100'))['largest_run_usd'] == '7'


def authorization(tmp_path, limit='16', reserve='2', *, expired=False):
    now = datetime.now(timezone.utc)
    deadline = now + timedelta(hours=-1 if expired else 1)
    return spend_authorization.Ledger.create('lineage', limit, reserve, deadline.isoformat(),
        path=tmp_path / 'ledger.sqlite3', now=(now - timedelta(hours=2)).timestamp())


def hold(ledger, amount, *, session=SESSION, lane='player', state='settled', cost='0', finish=False):
    decision = ledger.place_hold(ledger.envelope_id, session, lane, amount, 'broker', time.time() + 60,
                                 finish_up=finish)
    assert decision.admitted
    if state == 'held':
        return
    if state == 'released':
        ledger.release_pre_dispatch(decision.hold_id)
        return
    ledger.mark_dispatched(decision.hold_id)
    if state == 'dispatched':
        return
    if state == 'missing_usage':
        ledger.settle_hold(decision.hold_id, estimated_usd=Decimal(cost))
    else:
        ledger.settle_hold(decision.hold_id, Decimal(cost))


@pytest.mark.parametrize('limit, headroom, admitted', [('21', '0', True), ('20', '-1', False)])
def test_conservative_totals_count_all_lanes_and_keep_receipt_accounting_incomplete(tmp_path, capsys,
                                                                                   limit, headroom, admitted):
    ledger = authorization(tmp_path, limit)
    hold(ledger, '2', cost='2')
    hold(ledger, '3', state='missing_usage', cost='1')
    hold(ledger, '1', finish=True, cost='1')
    hold(ledger, '1', session='background-only', lane='curator', cost='1')
    hold(ledger, '0.5', session='background-only', lane='curator', state='missing_usage', cost='1')
    hold(ledger, '1', state='released')
    rows = [row(spend_complete=False, unreported_attempts=1, provider_usd='3', spend_usd=None),
            row(run='second', session='b' * 32, spend_complete=False, provider_usd='0', spend_usd=None)]
    hold(ledger, '2', session=rows[1]['session'], state='released')
    run_path = write(tmp_path / 'runs.jsonl', *rows)
    assert totals(rows, 999, Decimal(limit))['admit'] is False
    assert main(['--ledger', str(run_path), 'totals', '--study', '999', '--envelope', limit,
                 '--finish-reserve', '2', '--spend-ledger', str(ledger.path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['conservative_exposure_usd'] == '2'
    assert Decimal(result['conservative_headroom_usd']) == Decimal(headroom)
    assert result['admit'] is admitted
    assert (result['accounting_complete'], result['unreported_attempts'], result['headroom_usd']) == (False, 1, None)


@pytest.mark.parametrize('blocked', ['held', 'dispatched', 'revoked', 'expired', 'limit', 'reserve', 'missing-session'])
def test_conservative_totals_refuse_unverified_authorization(tmp_path, blocked):
    ledger = authorization(tmp_path, expired=blocked == 'expired')
    rows = [row(spend_complete=True, unreported_attempts=1, spend_usd=None)]
    if blocked not in ('expired', 'missing-session'):
        hold(ledger, '1', cost='1')
    if blocked == 'missing-session':
        hold(ledger, '1', lane='curator', cost='1')
    if blocked in ('held', 'dispatched'):
        hold(ledger, '1', state=blocked)
    if blocked == 'revoked':
        ledger.revoke()
    result = totals(rows, 999, Decimal('17' if blocked == 'limit' else '16'), spend_ledger=ledger.path,
                    finish_reserve=Decimal('3' if blocked == 'reserve' else '2'))
    assert result['accounting_complete'] is False and result['unreported_attempts'] == 1
    assert result['admit'] is False and result['conservative_headroom_usd'] is None


def test_conservative_totals_preserve_receipt_subtotal_alongside_background_spend(tmp_path):
    ledger = authorization(tmp_path)
    hold(ledger, '2', lane='curator', cost='2')
    result = totals([row()], 999, Decimal('16'), spend_ledger=ledger.path)
    assert result['accounting_complete'] and result['admit']
    assert result['conservative_headroom_usd'] == '5'  # 16 - 3 - 2 * 3 - 2


def test_conservative_totals_reads_committed_wal_without_a_writer_transaction(tmp_path):
    ledger = authorization(tmp_path)
    with ledger._transaction() as writer:
        assert writer.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
    # Keep a reader open so the committed hold remains in the WAL.
    reader = sqlite3.connect(ledger.path)
    try:
        reader.execute('BEGIN')
        reader.execute('SELECT * FROM holds').fetchall()
        hold(ledger, '1', state='held')
        with ledger._transaction():
            result = totals([], 999, Decimal('16'), spend_ledger=ledger.path)
        assert result['admit'] is False
    finally:
        reader.close()


def test_conservative_totals_rejects_unsupported_spend_ledger(tmp_path):
    ledger = authorization(tmp_path)
    with ledger._transaction() as db:
        db.execute('PRAGMA user_version = 3')
    with pytest.raises(LedgerError, match='Expected spend-authorization/4 spend ledger'):
        totals([], 999, Decimal('16'), spend_ledger=ledger.path)


def test_conservative_totals_enforces_finish_reserve_and_remaining_time_margins(tmp_path):
    ledger = authorization(tmp_path, '16')
    hold(ledger, '1.4', finish=True, cost='1.4')
    rows = [row(spend_complete=True, provider_usd='1.4', spend_usd='1.4')]
    # Remaining reserve is 2 - 1.4 = 0.6 (< max(0.50, largest_prior_finish_spend=1.4)).
    low_reserve = totals(rows, 999, Decimal('16'), spend_ledger=ledger.path, min_finish_reserve=Decimal('0.50'))
    assert low_reserve['remaining_finish_reserve_usd'] == '0.6'
    assert low_reserve['largest_prior_finish_spend_usd'] == '1.4'
    assert low_reserve['admit'] is False and low_reserve['conservative_headroom_usd'] is None
    # Plenty of time passes, excessive min_remaining_seconds fails.
    ok_time = totals(rows, 999, Decimal('16'), spend_ledger=ledger.path, min_remaining_seconds=60.0)
    assert ok_time['admit'] is True and ok_time['remaining_seconds'] > 60.0
    short_time = totals(rows, 999, Decimal('16'), spend_ledger=ledger.path, min_remaining_seconds=10_000.0)
    assert short_time['admit'] is False and short_time['conservative_headroom_usd'] is None


@pytest.mark.parametrize('extra_arm, expected_arm', [(None, ''), ('explicit-arm', 'explicit-arm')],
                         ids=['ordinary', 'ordinary-cli-arm'])
def test_current_evaluation_records_ordinary_labels_into_metrics_snapshots(tmp_path, extra_arm, expected_arm):
    from harness.evaluation.core.facts import run_facts
    from harness.evaluation.core.records import RecordWriter
    manifest = dict(schema='campaign-run/20', session=SESSION, source_commit=COMMIT,
                    labels=dict(world='cdda-main', lineage='L9'), experiment_overlay=None,
                    files={}, lineage=dict(key='k' * 8, config_sha256='d' * 64, parent_checkpoint_sha256=None, claim_id=CLAIM))
    facts = run_facts(manifest, {}, ())
    record_path = tmp_path / 'records' / '2026-12-05_run' / 'cdda-v2.sqlite3'
    meta = dict(session=SESSION, run='2026-12-05_run', core_version=2,
                binding_id='cdda', binding_version=2, labels=facts['labels'])
    if extra_arm is not None:
        meta['arm'] = extra_arm
    writer = RecordWriter.create(record_path, meta)
    writer.connection.execute(
        'INSERT INTO metrics(name, key, version, value, count, denominator, missing) VALUES (?, ?, ?, ?, ?, ?, ?)',
        ('survival.game_hours', '', 1, json.dumps(dict(censor_reason='player_stop', hours=1.5)), None, None, None),
    )
    writer.connection.close()
    existing = dict(schema='run-metrics/2', session='c' * 32, run='2026-12-04_run',
                    core_version=2, binding_id='cdda', binding_version=2, arm='', start='', decisions=0, metrics={})
    snapshot = write(tmp_path / 'run-metrics.jsonl', existing)
    assert evaluate_main(['evaluate-table', str(record_path), '--snapshot', str(snapshot)]) == 0
    retained, added = read_snapshot(snapshot)
    assert retained == existing
    assert (added['session'], added['arm'], added['start']) == (SESSION, expected_arm, '')
    # Backslashes and pipes stay verbatim in snapshots and render distinctly without splitting Markdown cells.
    rendered_pipe = table([dict(added, arm='A|B', start='S4')])
    rendered_escaped = table([dict(added, arm=r'A\|B', start='S4')])
    assert '| 2026-12-05_run | A\\|B | S4 |' in rendered_pipe
    assert '| 2026-12-05_run | A\\\\\\|B | S4 |' in rendered_escaped


def test_current_evaluation_and_ledger_reject_a_retired_experiment_overlay(tmp_path):
    from harness.evaluation.core.facts import run_facts
    from harness.evaluation.core.records import EvaluationError
    overlay = dict(schema='experiment-overlay/2', plan_id='p1', arm='long-horizon', start='S4')
    with pytest.raises(EvaluationError, match='retired'):
        run_facts(dict(schema='campaign-run/20', labels={}, experiment_overlay=overlay), {}, ())
    directory = package(tmp_path / 'packages', experiment_overlay=overlay)
    with pytest.raises(LedgerError, match='retired'):
        package_row(directory, study='s', label='x')


def test_campaign_package_and_ledger_share_bounded_package_name_rule(tmp_path):
    from harness.computer.protocol import ControlError
    from harness.evaluation.core.sources import run_name
    from tools.campaign_package import PACKAGE_NAME, freeze_manifest
    from tools.evidence import STUDY
    assert PACKAGE_NAME.fullmatch('2026-12-05_run') and not PACKAGE_NAME.fullmatch('-bad')
    assert not PACKAGE_NAME.fullmatch('bad name')
    assert STUDY.fullmatch('a' * 80) and not STUDY.fullmatch('a' * 81)
    for bad_name in ('-bad', 'run'):
        bad_dir = tmp_path / '.runtime' / 'computer-sessions' / bad_name
        bad_dir.mkdir(parents=True)
        with pytest.raises(ControlError, match='Package directory name'):
            freeze_manifest(bad_dir, {}, {}, root=tmp_path)
    assert run_name(tmp_path / '.runtime' / 'computer-sessions' / 'run') == 'run'
    assert run_name(tmp_path / '.runtime' / 'evidence' / 'computer-sessions' / 'run') == 'computer-sessions'


def archived_total(rows: list[dict], study: int) -> Decimal:
    """The admission amount the sealed `dev-run/3` rows carried: the upper bound where one was recorded."""
    amounts = [Decimal(r['spend_upper_bound_usd'] or r['spend_usd']) for r in rows if r['study'] == study]
    return sum(amounts, Decimal(0))


def test_the_sealed_historical_ledger_and_snapshot_are_the_archived_pair():
    from harness.historical.ledger import LEDGER, SNAPSHOT, read_ledger as read_archive, read_pair
    rows, metrics = read_pair()
    assert LEDGER.name == 'runs-historical-v3.jsonl' and SNAPSHOT.name == 'run-metrics-historical-v1.jsonl'
    assert len(rows) == len(metrics) == 192 and rows == read_archive()
    assert {r['schema'] for r in rows} == {'dev-run/3'} and {r['schema'] for r in metrics} == {'run-metrics/1'}
    historical_studies = {372, 382, 397, 522, 635, 642, 619, 651}
    historical_rows = [r for r in rows if r['study'] in historical_studies]
    assert len(historical_rows) == 123
    assert {r['study'] for r in historical_rows} == historical_studies
    assert archived_total(rows, 651) == Decimal('86.38254135')     # the full withholding study, replaced attempts included
    assert sum(r['study'] == 651 for r in rows) == 63
    assert archived_total(rows, 635) == Decimal('1.57054305')      # the delivery development start
    assert archived_total(rows, 642) == Decimal('1.5896732')       # the delivery check start of the recall fix
    assert archived_total(rows, 619) == Decimal('8.85651610')
    assert {r['start'] for r in rows if r['study'] == 619} == {'S1', 'S2', 'S3', 'S4', 'S5', 'S6'}
    assert archived_total(rows, 382) == Decimal('30.4604996')
    assert archived_total(rows, 397) == Decimal('38.39958335')
    assert archived_total(rows, 522) == Decimal('30.1103653')      # the lost lh4a1 ($1.2343105) included
    screen = [r for r in rows if r['study'] == 441]
    assert {r['accounting_basis'] for r in screen} == {'historical'}
    assert archived_total(screen, 441) == Decimal('0.93594225')
    assert sum(Decimal(r['provider_usd']) for r in screen if r['provider_usd'] is not None) == Decimal('0.11674225')
    text = ''.join(path.read_text() for path in (LEDGER, SNAPSHOT))
    assert '/Users/' not in text and 'localhost' not in text and '127.0.0.1' not in text


def test_the_historical_pair_is_read_only_through_the_historical_check(capsys):
    from tools.evaluate import main as evaluate_cli
    documents = sorted(str(p) for p in (run_ledger.ROOT / 'docs').rglob('*.md') if has_blocks(p.read_text()))
    assert documents
    archived = str(run_ledger.ROOT / 'data/evaluation/run-metrics-historical-v1.jsonl')
    assert evaluate_cli(['evaluate-table', archived, '--historical', '--check', *documents]) == 0
    assert 'current' in capsys.readouterr().out
    # The historical selection is read-only: it never writes, and it never merges into the live snapshot.
    for flag in ('--write', '--snapshot'):
        with pytest.raises(SystemExit):
            evaluate_cli(['evaluate-table', archived, '--historical', flag, documents[0]])
    capsys.readouterr()


@pytest.mark.parametrize('arm, start', [('long-horizon', 'S1'), (None, None)], ids=['experiment', 'ordinary'])
def test_generated_blocks_are_written_checked_and_select_by_study_and_lineage(tmp_path, capsys, arm, start):
    snapshot = write(tmp_path / 'run-metrics.jsonl', dict(schema='run-metrics/2', session=SESSION, run='lh9a1',
        core_version=2, binding_id='cdda', binding_version=2, arm=arm or '', start=start or '', decisions=5,
        metrics={'survival.game_hours': dict(censor_reason='player_stop', hours=1.5)}))
    ledger = write(tmp_path / 'runs.jsonl', row(arm=arm, start=start))
    document = tmp_path / 'doc.md'
    document.write_text('Intro\n\n<!-- evaluate-table study=999 lineage=L9 core=2 binding=cdda:2 -->\nstale\n'
                        '<!-- /evaluate-table -->\n\nHand rows stay.\n')
    common = ['evaluate-table', str(snapshot), '--ledger', str(ledger)]
    assert evaluate_main([*common, '--check', str(document)]) == 1
    assert 'stale in' in capsys.readouterr().err
    assert evaluate_main([*common, '--write', str(document)]) == 0
    expected = table(read_snapshot(snapshot))
    assert document.read_text() == (f'Intro\n\n<!-- evaluate-table study=999 lineage=L9 core=2 binding=cdda:2 -->\n'
                                     f'{expected}\n<!-- /evaluate-table -->\n\nHand rows stay.\n')
    assert f'| lh9a1 | {arm or "—"} | {start or "—"} | player_stop | 1.50 | 5 |' in expected
    assert evaluate_main([*common, '--check', str(document)]) == 0
    document.write_text(document.read_text().replace('core=2', 'core=3'))
    assert evaluate_main([*common, '--check', str(document)]) == 1
    assert 'no snapshot row for lh9a1' in capsys.readouterr().err
    document.write_text(document.read_text().replace('study=999 lineage=L9', 'lineage=L9'))
    assert evaluate_main([*common, '--check', str(document)]) == 1
    assert 'needs study, core and binding' in capsys.readouterr().err
    with pytest.raises(SystemExit):
        evaluate_main(['host-summary', str(snapshot), '--check', str(document)])
    capsys.readouterr()


@pytest.mark.parametrize('broken', [
    'Hand rows.\n<!-- evaluate-table study=999 lineage=L9 core=2 binding=cdda:2 -->\nstale\n',  # no close marker
    '<!-- evaluate-table study=999 lineage=L9 core=2 binding=cdda:2 -->\nstale\n<!-- evaluate-table study=999 '
    'core=2 binding=cdda:2 -->\nstale\n<!-- /evaluate-table -->\n',  # an opening marker inside a block
    '<!--  evaluate-table study=999 core=2 binding=cdda:2 -->\nstale\n<!-- /evaluate-table -->\n',  # loose spacing
    '<!-- evaluate-table study=999 core=2 binding=cdda:2 --> \nstale\n<!-- /evaluate-table -->\n',  # trailing space
])
def test_malformed_markers_fail_before_anything_is_written(tmp_path, capsys, broken):
    snapshot = write(tmp_path / 'run-metrics.jsonl', dict(schema='run-metrics/2', session=SESSION, run='lh9a1',
        core_version=2, binding_id='cdda', binding_version=2, arm='long-horizon', start='S1', decisions=5, metrics={}))
    ledger = write(tmp_path / 'runs.jsonl', row())
    document = tmp_path / 'doc.md'
    document.write_text(broken)
    for mode in ('--check', '--write'):
        assert evaluate_main(['evaluate-table', str(snapshot), '--ledger', str(ledger), mode, str(document)]) == 1
        assert 'malformed evaluate-table markers' in capsys.readouterr().err
    assert document.read_text() == broken
    good = tmp_path / 'good.md'  # a valid document listed first is not written when a later one is malformed
    good.write_text('<!-- evaluate-table study=999 lineage=L9 core=2 binding=cdda:2 -->\nstale\n<!-- /evaluate-table -->\n')
    assert evaluate_main(['evaluate-table', str(snapshot), '--ledger', str(ledger), '--write', str(good), str(document)]) == 1
    assert 'stale' in good.read_text()
    capsys.readouterr()
    assert has_blocks(broken) and not has_blocks('Inline `<!-- evaluate-table study=N -->` mention.\n')


def test_a_snapshot_row_violating_its_schema_is_rejected(tmp_path, capsys):
    good = dict(schema='run-metrics/2', session=SESSION, run='lh9a1', core_version=2, binding_id='cdda',
                binding_version=2, arm='long-horizon', start='S1', decisions=5, metrics={})
    for bad in (good | dict(extra=1), good | dict(metrics={'unknown.metric': 1}), {k: v for k, v in good.items() if k != 'run'}):
        assert evaluate_main(['evaluate-table', str(write(tmp_path / 'run-metrics.jsonl', bad))]) == 1
        assert 'run-metrics.jsonl:1:' in capsys.readouterr().err


def test_a_snapshot_row_of_another_version_is_rejected(tmp_path, capsys):
    snapshot = write(tmp_path / 'run-metrics.jsonl', dict(schema='run-metrics/1', metrics={}))
    assert evaluate_main(['evaluate-table', str(snapshot)]) == 1
    assert 'not a run-metrics/2 row' in capsys.readouterr().err


def test_sealed_bundle_run_directories_take_their_bundle_name(tmp_path, capsys):
    """Every sealed bundle holds its package as `<bundle>/run`; the ledger names the run for the bundle."""
    from tools.run_ledger import package_row
    first = package(tmp_path / 'evidence' / 'study-a-admission-01', 'run')
    second = package(tmp_path / 'evidence' / 'study-b-admission-01', 'run')
    names = [package_row(p, study=999, label='x')['run'] for p in (first, second)]
    assert names == ['study-a-admission-01', 'study-b-admission-01']
    # Any other directory keeps its own name, and the default label is the run name.
    assert package_row(package(tmp_path / 'packages'), study=999, label='x')['run'] == 'lh9a1'
    ledger = write(tmp_path / 'runs.jsonl')
    assert main(['--ledger', str(ledger), 'record', str(first), '--study', '999']) == 0
    assert (read_ledger(ledger)[0]['run'], read_ledger(ledger)[0]['label']) == ('study-a-admission-01',) * 2
    capsys.readouterr()


def test_the_table_adds_split_columns_only_for_rows_that_carry_them():
    base = dict(schema='run-metrics/2', session=SESSION, run='lh9a1', binding_id='cdda', arm='long-horizon', start='S1',
                decisions=5)
    share = lambda value: dict(value=value, excluded=0, setup_decisions=1)  # noqa: E731
    old = table([base | dict(core_version=2, binding_version=2, metrics={'mode.out_of_play_share': share(0.75)})])
    assert old.splitlines()[0] == ('| Run | Arm | Start | End | Game h | Decisions | Setup | Routine pace | Long activities | '
                                   'Out of play | Longest stall | $ / decision | Large rewrites |')
    split = table([base | dict(core_version=3, binding_version=3, metrics={'mode.out_of_play_share': share(0.75),
        'mode.ui_share': share(0.5), 'mode.interruption_share': share(0.25)})])
    header, _, line = split.splitlines()
    assert '| Out of play | UI | Interruptions | Longest stall |' in header
    assert '| 75% | 50% | 25% | — |' in line and header.count('|') == line.count('|')


def test_a_session_already_recorded_under_another_run_name_is_refused(tmp_path, capsys):
    """The same admission reached as a sealed `<bundle>/run` after its original directory was recorded."""
    ledger = write(tmp_path / 'runs.jsonl')
    original = package(tmp_path / 'packages')
    assert main(['--ledger', str(ledger), 'record', str(original), '--study', '999']) == 0
    before = ledger.read_bytes()
    sealed = package(tmp_path / 'evidence' / 'study-a-admission-01', 'run')
    assert main(['--ledger', str(ledger), 'record', str(sealed), '--study', '999']) == 1
    assert f'session {SESSION} is already recorded as study 999 run lh9a1' in capsys.readouterr().err
    # Nothing was appended, so the ledger still reads.
    assert ledger.read_bytes() == before and [r['run'] for r in read_ledger(ledger)] == ['lh9a1']


def test_terminal_timestamp_accepts_epoch_seconds_only():
    from tools.run_ledger import _timestamp

    assert _timestamp(1.5).timestamp() == 1.5
    with pytest.raises(LedgerError, match='numeric epoch seconds'):
        _timestamp('2026-12-17T00:00:00Z')


def test_recovered_finish_up_exposure_draws_the_same_reserve_as_live_admission(tmp_path):
    ledger = authorization(tmp_path)
    hold(ledger, '1.25', state='dispatched', finish=True)
    ledger.recover_orphaned_holds(ledger.envelope_id, dead_broker_instance_ids=['broker'])
    result = totals([], 999, Decimal('16'), spend_ledger=ledger.path)
    live = ledger.status()
    assert result['conservative_exposure_usd'] == live['unresolved_exposure'] == '1.25'
    assert live['finish_spent_or_held'] == '1.25'
    assert result['remaining_finish_reserve_usd'] == '0.75'
