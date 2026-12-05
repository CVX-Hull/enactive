"""Offline coverage of explicit operator requests and evidence-gated Resume."""
from __future__ import annotations

from argparse import Namespace
import fcntl
import hashlib
import json
from pathlib import Path
import subprocess
import threading
import time
from unittest.mock import Mock

import pytest

from harness.computer.channel import NATIVE_EOF_REASON
from harness.computer.protocol import ControlError
from harness.computer.runtime import ComputerRuntime
from harness.computer.store import SessionStore
from harness.curator.knowledge import Repository
from harness.jsonio import file_sha256
from tests.test_campaign_run import git, package
from tools import campaign_package, campaign_resume as resume, campaign_run, lineage_head, spend_authorization
from tools.curator_host import runtime as host_runtime
from tools.player_working_state import empty_working_state, serialize_working_state


def put(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def read(path: Path) -> dict:
    return json.loads(path.read_text())


def test_request_stop_is_canonical_one_shot_and_closed(tmp_path):
    run = tmp_path / resume.SESSIONS / 'running'
    session = 'a' * 32
    put(run / 'manifest.json', dict(schema='campaign-run/16', session=session))
    put(run / 'started.json', dict(schema='computer-start/1', session=session))
    request = resume.request_stop(run, 'End this admission', root=tmp_path)
    path = run / resume.STOP_REQUEST
    assert request == read(path)
    assert set(request) == {'schema', 'session', 'requested_wall', 'reason'}
    assert type(request['requested_wall']) is float and request['requested_wall'] > 0
    assert request['schema'] == 'operator-stop-request/1'
    assert resume.operator_stop_requested(run, session)
    assert path.stat().st_mode & 0o777 == 0o600
    assert not list(run.glob('.operator-stop-request.json.*'))
    with pytest.raises(FileExistsError):
        resume.request_stop(run, 'No replacement', root=tmp_path)
    assert read(path) == request
    alias = run.with_name('alias')
    alias.symlink_to(run)
    with pytest.raises(ValueError, match='canonical'):
        resume.request_stop(alias, root=tmp_path)
    path.unlink()
    assert not resume.operator_stop_requested(run, session)
    put(run / 'receipt.json', {})
    with pytest.raises(ValueError, match='already ended'):
        resume.request_stop(run, root=tmp_path)


@pytest.mark.parametrize('changes', [dict(reason=' '), dict(reason='x' * 201), dict(requested_wall=float('inf')),
                                     dict(requested_wall=True), dict(extra='ignored'), dict(session='0' * 32)])
def test_driver_refuses_malformed_or_foreign_stop_requests(tmp_path, changes):
    put(tmp_path / resume.STOP_REQUEST, dict(schema='operator-stop-request/1', session='a' * 32,
        requested_wall=100.0, reason='wrap up') | changes)
    with pytest.raises(ControlError, match='operator-stop-request'):
        resume.operator_stop_requested(tmp_path, 'a' * 32)


def close_record(run, session, *, reason='task_complete'):
    ending = dict(id='c' * 32, trigger='operator') if reason == 'external_stop_complete' else None
    control_id = ending['id'] if ending else None
    spend = dict(spend_complete=True, reported_usd='0.1', unpriced_requests=2, unpriced_request_usd='0.05')
    outcome = 'player_' + reason + '_unassessed'
    actor, index = 'b' * 32, 1
    final = run / 'working-state-final.json'
    actor_final = run / 'actors' / '001' / final.name
    actor_final.parent.mkdir(parents=True)
    board = dict(empty_working_state(), situation='The next observation starts at camp.', situation_rev=1, version=1)
    for path in (final, actor_final):
        resume.atomic_sidecar(path, serialize_working_state(board))
    digest = file_sha256(final)
    put(run / resume.WORKING_STATE_PROVENANCE, dict(schema=resume.WORKING_STATE_PROVENANCE_SCHEMA, session=session,
        actor_id=actor, actor_index=index, kind='finish', working_state_sha256=digest))
    receipt = dict(schema='campaign-receipt/8', session=session, ended_wall=500.0, input_authority_revoked=True,
        deciding_hosts_quiescent=True, native_absence_verified=True, normal_native_exit_zero=True,
        cleanup=dict(native=dict(returncode=0, signals=[])), outcome=outcome, accounting=spend,
        driver=dict(schema='player-driver/8', outcome=outcome, ending_request=ending, **spend,
            actors=[dict(accounting_complete=True, actor_id=actor, index=index,
                settled=dict(ok=True, reason=reason, control_id=control_id),
                player_finish=dict(disposition=reason, control_id=control_id, working_state_sha256=digest),
                cleanup=dict(returncode=0, signals=[], process_absent=True, group_absent=True))]))
    put(run / 'receipt.json', receipt)
    terminal = dict(schema='campaign-watch-terminal/4', session=session, reason='custodian_terminal',
                    terminal_coverage_verified=True, cleanup_verified=True, custodian_receipt_unchanged=True,
                    manifest_unchanged=True, manifest_sha256=file_sha256(run / 'manifest.json'), custodian_receipt=receipt)
    put(run / 'watch-terminal.json', terminal)
    return receipt


def rebind(run, receipt, userdir, *, root):
    put(run / 'receipt.json', receipt)
    terminal = read(run / 'watch-terminal.json')
    put(run / 'watch-terminal.json', dict(terminal, custodian_receipt=receipt))
    manifest = resume.capture_userdir_fingerprint(userdir, receipt['session'], root=root)
    put(run / resume.FINGERPRINT, dict(manifest, receipt_sha256=file_sha256(run / 'receipt.json')))


@pytest.fixture
def clean_admission(tmp_path, monkeypatch, request):
    run, profile = package(tmp_path, world='Wilderness', lineage='Survivor', context={})
    session = profile['session']
    put(run / 'watch-start.json', dict(schema='campaign-watch-start/4', session=session,
                                      manifest_sha256=file_sha256(run / 'manifest.json')))
    userdir = resume.prepared_userdir(profile)
    userdir.mkdir()
    (userdir / 'checkpoint').write_bytes(b'unchanged checkpoint bytes')
    lock = Path(profile['shared_lock'])
    lock.parent.mkdir()
    lock.touch()
    store = SessionStore(run, session, profile['limits'], time.monotonic() + 100)
    actor = 'b' * 32
    store.add_actor(actor, 'token')
    for index in (1, 2):
        operation = dict(schema='computer-operation/1', operation_id=f'{index:032x}', actor_id=actor,
                         kind='input', created_wall=300.0 + index, deadline_monotonic=400.0)
        store.begin(operation, [], 1)
        store.finish(dict(operation, status='completed'))
    store.close()
    receipt = close_record(run, session, reason=getattr(request, 'param', 'external_stop_complete'))
    rebind(run, receipt, userdir, root=tmp_path)
    knowledge_root = tmp_path / '.runtime/knowledge/test'
    repo = Repository(knowledge_root, host_runtime.GAME)
    repo.ensure()
    args = Namespace(run=run, out=run.with_name('next'), persistence_mode='native-exit-zero',
                     knowledge_root=knowledge_root, curator_config=None, curator_cap_usd=None,
                     world='Wilderness', lineage='Survivor', spend_authorization='study',
                     spend_limit_usd='0.5', max_actors=None, wall_seconds=None)
    from tests.test_spend_authorization import deadline
    spend_authorization.Ledger.create(tmp_path / '.runtime', args.spend_authorization, '3', '0.1',
                                      deadline(), [lineage_head.lineage_key(args.world, args.lineage)])
    monkeypatch.setattr(campaign_package, 'ROOT', tmp_path)
    actual_run = subprocess.run

    def run_without_offline_adapter(command, **kwargs):
        if command[0] == str(tmp_path / 'interpreter'):
            assert command[2] == 'validate'
            return subprocess.CompletedProcess(command, 0)
        return actual_run(command, **kwargs)

    monkeypatch.setattr(subprocess, 'run', run_without_offline_adapter)
    return args, profile, receipt, userdir, repo


def convert(args, root, **kwargs):
    return lineage_head.convert(args.run, root=root, persistence_mode=args.persistence_mode,
                                knowledge_root=args.knowledge_root, **kwargs)


def prepare(args, root):
    convert(args, root)
    return resume.prepare_resume(args, root=root)


def test_abandon_archives_unstarted_claim_and_unblocks_parent(tmp_path, clean_admission):
    args, _, _, _, _ = clean_admission
    with git():
        successor = prepare(args, tmp_path)
    ref = successor['lineage_head']
    runtime = tmp_path / '.runtime'
    lineage = lineage_head.Lineage(runtime, ref['lineage_key'])
    ledger = spend_authorization.Ledger(runtime, args.spend_authorization)
    active = lineage.read()
    claim = lineage._claim_path(ref['head_sha256'])
    claim_bytes = claim.read_bytes()
    report = resume.abandon(args.out, root=tmp_path)
    assert report['reason'] == 'abandoned-unstarted' and report['archived_wall'] > 0
    archived, = (lineage.path / 'archived').glob(f'*-{claim.name}')
    assert archived.read_bytes() == claim_bytes
    [row] = ledger.status()['reservations']
    assert (row['charge'], row['started'], row['status']) == ('0', 0, 'settled')
    assert json.loads(row['proof'])['kind'] == 'abandoned-unstarted'
    assert not claim.exists() and lineage.read() == active
    args.out = args.out.with_name('replacement')
    with git():
        replacement = resume.prepare_resume(args, root=tmp_path)
    assert replacement['lineage_head']['head_sha256'] == ref['head_sha256']
    assert replacement['session'] != successor['session']


@pytest.mark.parametrize('artifact', [*resume.LAUNCH_ARTIFACTS, 'launch-marker'])
def test_abandon_without_receipt_cannot_release_a_partial_launch(tmp_path, clean_admission, artifact):
    args, _, _, _, _ = clean_admission
    with git():
        successor = prepare(args, tmp_path)
    ref = successor['lineage_head']
    lineage = lineage_head.Lineage(tmp_path / '.runtime', ref['lineage_key'])
    path = (lineage._claim_path(ref['head_sha256']).with_suffix('.launched.json')
            if artifact == 'launch-marker' else args.out / artifact)
    path.touch()
    with pytest.raises(ValueError, match='close-out proof'):
        resume.abandon(args.out, root=tmp_path)
    assert lineage._claim_path(ref['head_sha256']).exists()
    assert spend_authorization.Ledger(tmp_path / '.runtime', args.spend_authorization).status()[
        'pending_conservative_usd'] == '0.5'


@pytest.mark.parametrize('changed', [False, True])
def test_failed_launch_settles_player_and_abandons_only_an_unchanged_userdir(
        tmp_path, clean_admission, monkeypatch, changed):
    args, _, _, userdir, _ = clean_admission
    with git():
        successor = prepare(args, tmp_path)
    route = dict(read(args.out / 'route.json'), api_key_env='OFFLINE_KEY')
    monkeypatch.setattr(campaign_run, 'ROOT', tmp_path)
    monkeypatch.setattr(campaign_run, 'preflight', lambda _: (successor, route, {}))
    monkeypatch.setenv('OFFLINE_KEY', 'synthetic-key')

    def fail_before_native(_):
        if changed:
            (userdir / 'checkpoint').write_bytes(b'different checkpoint bytes')
        raise ValueError('Offline native launch failure after reservation')

    monkeypatch.setattr(campaign_run.OwnedTarget, 'start', fail_before_native)
    report = campaign_run.run_campaign(args.out)
    assert report.get('driver') is None and 'spend_settlement_error' not in report
    assert report['native_absence_verified'] and report['deciding_hosts_quiescent'] and report['input_authority_revoked']
    ref = successor['lineage_head']
    lineage = lineage_head.Lineage(tmp_path / '.runtime', ref['lineage_key'])
    claim = lineage._claim_path(ref['head_sha256'])
    assert claim.with_suffix('.launched.json').exists()
    ledger = spend_authorization.Ledger(tmp_path / '.runtime', args.spend_authorization)
    [row] = ledger.status()['reservations']
    assert (row['charge'], row['started'], row['status']) == ('0', 1, 'settled')
    if changed:
        with pytest.raises(ValueError, match='prepared userdir differs'):
            resume.abandon(args.out, root=tmp_path)
        assert claim.exists()
    else:
        assert resume.abandon(args.out, root=tmp_path)['reason'] == 'abandoned-zero-actor'
        assert not claim.exists() and not claim.with_suffix('.launched.json').exists()
        args.out = args.out.with_name('replacement')
        with git():
            replacement = resume.prepare_resume(args, root=tmp_path)
        assert replacement['lineage_head']['head_sha256'] == ref['head_sha256']


@pytest.mark.parametrize('launch_marker', [False, True])
def test_abandon_releases_resumed_launch_refused_before_spend_check(
        tmp_path, clean_admission, monkeypatch, launch_marker):
    args, _, _, userdir, _ = clean_admission
    args.curator_config = tmp_path / 'curator.json'
    put(args.curator_config, dict(schema='curator-runner-config/3', arm='terra', cap_usd='0.3',
                                 knowledge_root=str(args.knowledge_root), upstream='http://127.0.0.1:1'))
    with git():
        successor = prepare(args, tmp_path)
    ref = successor['lineage_head']
    runtime = tmp_path / '.runtime'
    lineage = lineage_head.Lineage(runtime, ref['lineage_key'])
    claim = lineage._claim_path(ref['head_sha256'])
    marker = claim.with_suffix('.launched.json')
    checkpoint = userdir / 'checkpoint'
    original = checkpoint.read_bytes()
    reserve = campaign_run.OwnedTarget.reserve

    def change_checkpoint_after_reserve(owner):
        reserve(owner)
        checkpoint.write_bytes(b'changed after preflight')

    def preflight(path):
        profile, route, target = campaign_package.preflight(path)
        return profile, dict(route, api_key_env='OFFLINE_KEY'), target

    monkeypatch.setattr(campaign_run, 'ROOT', tmp_path)
    monkeypatch.setattr(campaign_run, 'preflight', preflight)
    monkeypatch.setattr(campaign_run.OwnedTarget, 'reserve', change_checkpoint_after_reserve)
    start = Mock(side_effect=AssertionError('Native launch must be refused'))
    monkeypatch.setattr(campaign_run.OwnedTarget, 'start', start)
    monkeypatch.setenv('OFFLINE_KEY', 'fixture-secret')
    with git():
        report = campaign_run.run_campaign(args.out)
    start.assert_not_called()
    assert 'prepared userdir differs' in report['reason']
    assert (args.out / 'started.json').is_file() and not marker.exists()
    assert report['native_absence_verified'] and report['deciding_hosts_quiescent'] and report['input_authority_revoked']
    assert 'spend_settlement_error' not in report
    if launch_marker:
        put(marker, dict(claim_sha256=file_sha256(claim)))
    ledger = spend_authorization.Ledger(runtime, args.spend_authorization)
    rows = {row['lane']: row for row in ledger.status()['reservations']}
    player = rows['player']
    assert (player['started'], player['status'], player['charge']) == (0, 'settled', '0')
    proof = json.loads(player['proof'])
    assert (proof['kind'], proof['evidence']) == ('zero-actor-unstarted', file_sha256(args.out / 'receipt.json'))
    assert rows['curator']['status'] == 'reserved'
    with pytest.raises(ValueError, match='prepared userdir differs'):
        resume.abandon(args.out, root=tmp_path)
    assert claim.exists()
    checkpoint.write_bytes(original)
    archive = lineage_head.Lineage.archive_claim

    def archive_under_paired_locks(self, *args, **kwargs):
        for lock in (lineage_head.game_lock_path(runtime), self.path / 'lineage.lock'):
            with lock.open('a') as fd, pytest.raises(BlockingIOError):
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return archive(self, *args, **kwargs)

    monkeypatch.setattr(lineage_head.Lineage, 'archive_claim', archive_under_paired_locks)
    assert resume.abandon(args.out, root=tmp_path)['reason'] == 'abandoned-zero-actor'
    assert not claim.exists() and not marker.exists()
    assert list((lineage.path / 'archived').glob(f'*-{claim.name}'))
    assert all((row['started'], row['status'], row['charge']) == (0, 'settled', '0')
               for row in ledger.status()['reservations'])
    args.out = args.out.with_name('replacement')
    with git():
        replacement = resume.prepare_resume(args, root=tmp_path)
    assert replacement['lineage_head']['head_sha256'] == ref['head_sha256']
    assert replacement['session'] != successor['session']


def test_resume_builds_preflighted_package_without_reading_old_manifest(tmp_path, clean_admission):
    args, profile, _, _, _ = clean_admission
    head = convert(args, tmp_path)
    (args.run / 'manifest.json').unlink()
    put(tmp_path / '.runtime/unrelated/grooming-summary.json', dict(cost_usd='invalid'))
    with git():
        result = resume.prepare_resume(args, root=tmp_path)
        assert campaign_package.preflight(args.out)[0] == result
    parent = result['lineage_head']
    assert parent['predecessor_session'] == profile['session']
    assert parent['working_state_sha256'] == file_sha256(args.out / 'working-state.json')
    assert head['last_clean_session']['persistence_mode'] == parent['persistence_mode']
    assert read(args.out / 'source-index.json')['roots']['s01']['session_id'] == profile['session']
    ledger = spend_authorization.Ledger(tmp_path / '.runtime', args.spend_authorization)
    assert ledger.status()['pending_conservative_usd'] == '0.5'
    assert {item['lane'] for item in ledger.status()['reservations']} == {'player'}
    assert not (args.out / 'started.json').exists()
    args.out = args.out.with_name('fork')
    with pytest.raises(ValueError, match='durable successor claim'):
        resume.prepare_resume(args, root=tmp_path)
    assert not args.out.exists()


@pytest.mark.parametrize('clean_admission', ['external_stop_complete', 'cannot_continue'], indirect=True)
@pytest.mark.parametrize('fault, match', [
    ('pause', 'terminal coverage'),
    ('unverified', 'terminal coverage'), ('receipt', 'receipt does not establish closure'),
    ('spend', 'complete spend'), ('host', 'did not finish'), ('control', 'control ID'),
    ('finish', 'did not finish'), ('outcome', 'did not finish'), ('driver-outcome', 'did not finish'),
    ('earlier-interruption', 'did not finish'), ('earlier-receipt-error', 'did not finish'),
    ('wal', 'nonempty WAL'), ('unknown', 'unknown delivery'), ('partial', 'partial or unknown'),
    ('earlier-eof', 'partial or unknown.*0001'), ('earlier-partial', 'partial or unknown.*0001'),
    ('final-eof-partial', 'partial or unknown'),
    ('save-to-title-eof', 'partial or unknown'),
    ('userdir', 'prepared userdir differs'), ('symlink', 'symlink|symbolic link'),
    ('fingerprint', 'fingerprint digest'), ('provenance', 'working state provenance'),
    ('board', 'working state differs from the closed finish digest'),
    ('native', 'normal native exit zero'),
])
def test_resume_refuses_incomplete_evidence(tmp_path, clean_admission, fault, match):
    args, profile, receipt, userdir, _ = clean_admission
    if fault in ('pause', 'unverified'):
        path = args.run / 'watch-terminal.json'
        put(path, dict(read(path), reason='operator_pause' if fault == 'pause' else 'terminal_watch_unverified'))
    elif fault == 'receipt':
        put(args.run / 'receipt.json', dict(receipt, ended_wall=None))
    elif fault in ('spend', 'host', 'control', 'finish', 'outcome', 'driver-outcome',
                   'earlier-interruption', 'earlier-receipt-error', 'native', 'save-to-title-eof'):
        if fault == 'spend':
            receipt['accounting']['spend_complete'] = False
        elif fault == 'host':
            receipt['driver']['actors'][-1]['settled']['reason'] = 'task_complete'
        elif fault == 'control':
            receipt['driver']['actors'][-1]['settled']['control_id'] = 'd' * 32
        elif fault == 'finish':
            receipt['driver']['actors'][-1]['player_finish']['disposition'] = 'task_complete'
        elif fault == 'outcome':
            receipt['outcome'] = 'player_task_complete_unassessed'
        elif fault == 'driver-outcome':
            receipt['driver']['outcome'] = receipt['outcome'] = 'player_task_complete_unassessed'
        elif fault == 'earlier-interruption':
            receipt['driver']['actors'].insert(0, dict(interruption=dict(reason='custody fence')))
        elif fault == 'earlier-receipt-error':
            receipt['driver']['actors'].insert(0, dict(receipt_error='OSError'))
        elif fault == 'native':
            receipt['normal_native_exit_zero'] = False
        else:
            args.persistence_mode = 'save-to-title'
            receipt['normal_native_exit_zero'] = False
            receipt['cleanup']['native'] = dict(returncode=-15, signals=['SIGTERM'])
            make_delivery_fault(args.run, 'unknown', NATIVE_EOF_REASON)
        rebind(args.run, receipt, userdir, root=tmp_path)
    elif fault == 'wal':
        (args.run / 'session.sqlite3-wal').write_bytes(b'not checkpointed')
    elif fault in ('unknown', 'partial'):
        make_delivery_fault(args.run, fault, 'fixture delivery fault')
    elif fault in ('earlier-eof', 'earlier-partial'):
        make_delivery_fault(args.run, 'unknown' if fault == 'earlier-eof' else 'partial', NATIVE_EOF_REASON, index=1)
        make_delivery_fault(args.run, 'unknown', NATIVE_EOF_REASON)
    elif fault == 'final-eof-partial':
        make_delivery_fault(args.run, 'unknown', NATIVE_EOF_REASON, extra_disposition='partial')
    elif fault == 'userdir':
        (userdir / 'checkpoint').write_bytes(b'out-of-band checkpoint bytes')
    elif fault == 'symlink':
        (userdir / 'alias').symlink_to(userdir / 'checkpoint')
    elif fault == 'fingerprint':
        path = args.run / resume.FINGERPRINT
        put(path, dict(read(path), entries_sha256='e' * 64))
    elif fault == 'provenance':
        path = args.run / resume.WORKING_STATE_PROVENANCE
        put(path, dict(read(path), kind='telemetry'))
    elif fault == 'board':
        (args.run / 'working-state-final.json').write_bytes(serialize_working_state(empty_working_state()))
    with git(), pytest.raises((OSError, ValueError), match=match):
        prepare(args, tmp_path)
    assert not args.out.exists()


def make_delivery_fault(run, status, reason, *, index=2, extra_disposition=None):
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(run / 'session.sqlite3')) as db, db:
        operation, value = db.execute('SELECT id,final_json FROM operations WHERE rowid=?', (index,)).fetchone()
        db.execute('UPDATE operations SET final_json=? WHERE id=?',
                   (json.dumps(dict(json.loads(value), status=status, reason=reason)), operation))
        session = read(run / 'manifest.json')['session']
        dispositions = [status, *([extra_disposition] if extra_disposition is not None else [])]
        for offset, disposition in enumerate(dispositions):
            native = f'{index + 10 + offset * 100:032x}'
            delivery = dict(schema='computer-receipt/2', id=native, session=session,
                            disposition=disposition, emitted_events=0, reason=reason, frame=None)
            db.execute('INSERT INTO native_intents(id,operation,receipt,timing) VALUES(?,?,?,?)',
                       (native, operation, json.dumps(delivery), '{}'))


def test_resume_refuses_missing_external_stop_control_id(tmp_path, clean_admission):
    args, _, receipt, userdir, _ = clean_admission
    receipt['driver']['ending_request'] = None
    receipt['driver']['actors'][-1]['settled']['control_id'] = None
    receipt['driver']['actors'][-1]['player_finish']['control_id'] = None
    rebind(args.run, receipt, userdir, root=tmp_path)
    with git(), pytest.raises(ValueError, match='control ID'):
        prepare(args, tmp_path)
    assert not args.out.exists()


@pytest.mark.parametrize('clean_admission', ['cannot_continue'], indirect=True)
@pytest.mark.parametrize('mode, eof', [('native-exit-zero', True), ('native-exit-zero', False), ('save-to-title', False)])
def test_resume_accepts_preserved_cannot_continue_finish(tmp_path, clean_admission, mode, eof):
    from harness.evaluation.core.sources import read_operations

    args, _, receipt, userdir, _ = clean_admission
    args.persistence_mode = mode
    if eof:
        make_delivery_fault(args.run, 'unknown', NATIVE_EOF_REASON)
    if mode == 'save-to-title':
        receipt['normal_native_exit_zero'] = False
        receipt['cleanup']['native'] = dict(returncode=-15, signals=['SIGTERM'])
        rebind(args.run, receipt, userdir, root=tmp_path)
    db = args.run / 'session.sqlite3'
    predecessor_receipt = args.run / 'receipt.json'
    before = file_sha256(db), predecessor_receipt.read_bytes()

    with git():
        summary = prepare(args, tmp_path)

    assert summary['lineage_head']['persistence_mode'] == mode
    assert summary['lineage_head']['working_state_sha256'] == file_sha256(args.out / 'working-state.json')
    assert (file_sha256(db), predecessor_receipt.read_bytes()) == before
    assert read(predecessor_receipt)['driver']['actors'][-1]['player_finish']['disposition'] == 'cannot_continue'
    if eof:
        delivery, = read_operations(args.run)[1][-1].receipts
        assert (delivery['disposition'], delivery['reason']) == ('unknown', NATIVE_EOF_REASON)


@pytest.fixture
def wave2_board():
    # Exact compact v7 from #1104's Admission 1 seal. Keep the byte digest
    # from the record so the regression runs without a local evidence archive.
    session = 'f6a80b3d215fc5021688b56605cdf5aa'

    def node(identity, revision, title, status, band, kind, ref, blocker=None):
        return dict(id=identity, rev=revision, title=title, parent=None, join=None, status=status,
                    band=band, group=None, after=[], blocker=blocker, refs=[dict(kind=kind, id=ref)],
                    retained_after=[], retained_children=[], terminal_cut=None)

    data = serialize_working_state(dict(empty_working_state(), version=7, cut_count=5, next_id=4,
        situation_rev=2, situation=(
            'El Porvenir: Morgan Reed saved to title at Spring day 61 2:46:46 PM in the field with Wilbur '
            'after killing a crowbar feral. Torso heavily injured and bandaged, distressing pain, peckish. '
            'Save returned to title showing El Porvenir (1). Native quit confirmation was sent but delivery '
            'remains unknown; original operation collected without replay.'), nodes=[
        node('b1', 2, 'Treat injuries and carefully return with Wilbur to shelter A-23',
             'in_progress', 'critical', 'source_id', f'{session}-22689'),
        node('b2', 1, 'Obtain sustainable clean water and resume useful work after rest when feasible',
             'open', 'committed', 'fact_id', 'hot-water-spilled-and-bottled'),
        node('b3', 2, 'Save to title observed; native Quit confirmation delivery unknown',
             'blocked', 'committed', 'source_id', f'{session}-23342',
             dict(stop_when='Quit confirmation delivery cannot be determined and no input may be replayed',
                  recheck_when='Only if original operation receives a late receipt'))]))
    assert hashlib.sha256(data).hexdigest() == '82ea6d72c9d67fe485c04056c65c0cc6b8486d23ca19e7ef7546ddffb6887478'
    return data


def offline_resume_launch(monkeypatch, root, *, host=None, runtime=None, application=None, on_reserve=None):
    owner = Mock(channel=None, process=Mock(pid=4242))
    if on_reserve is not None:
        owner.reserve.side_effect = on_reserve

    def preflight(directory):
        profile, route, target = campaign_package.preflight(directory)
        return profile, dict(route, api_key_env='FIXTURE_KEY', model=dict(route['model'], name='fixture')), target

    def close(before_unlock):
        result = dict(native_absence_verified=True, normal_native_exit_zero=True,
                      native=dict(returncode=0, signals=[]))
        before_unlock(result)
        return result

    owner.close.side_effect = close
    if runtime is not None:
        def start():
            owner.channel = runtime.channel
            return owner.channel

        owner.start.side_effect = start
    monkeypatch.setattr(campaign_run, 'ROOT', root)
    monkeypatch.setattr(campaign_run, 'preflight', preflight)
    if host is not None:
        from tools.campaign_player import run_hosts
        monkeypatch.setattr(campaign_run, 'run_hosts', lambda directory, profile, *args, **kwargs:
                            run_hosts(directory, dict(profile, host=host), *args, **kwargs))
    monkeypatch.setattr(campaign_run, 'OwnedTarget', Mock(return_value=owner))
    monkeypatch.setattr(campaign_run, 'ComputerRuntime', Mock(return_value=runtime))
    monkeypatch.setattr(campaign_run, 'Application', Mock(return_value=application))
    monkeypatch.setattr(campaign_run, 'serve', Mock(return_value=(Mock(), Mock())))
    monkeypatch.setenv('FIXTURE_KEY', 'fixture-secret')
    return owner


def run_offline_actors(directory, root, monkeypatch, *, active_unknown=False):
    import shutil

    from tests.test_campaign_player import driver_case, fence_on_host_settlement

    profile = read(directory / 'manifest.json')
    staged = root / directory.name
    staged.mkdir()
    fixture, _, app = driver_case(staged, two_actors=True, session=profile['session'])
    adapter = staged / 'adapter.py'
    script = adapter.read_text().replace(
        "board.update(situation='unfinished work', situation_rev=1, version=1)",
        "board.update(situation='unfinished work', situation_rev=board['situation_rev']+1, version=board['version']+1)")
    if active_unknown:
        script = script.replace("handoff = 'HANDOFF_RACE' in prompt and flags['--actor-id'] == 'a'*32", 'handoff = False')
        fence_on_host_settlement(monkeypatch, app.runtime, 'Active input delivery unknown')
    adapter.write_text(script)
    contexts = directory / 'handoff-contexts'
    shutil.copytree(app.context_directory, contexts)
    app.context_directory = contexts
    app.runtime.stop.side_effect = lambda reason: app.runtime.channel.stopped.set()
    app.runtime.store.close = Mock()
    owner = offline_resume_launch(monkeypatch, root, host=fixture['host'], runtime=app.runtime, application=app)
    with git():
        report = campaign_run.run_campaign(directory)
    assert [call[0] for call in owner.method_calls[:2]] == ['reserve', 'start'], report
    return report, app


@pytest.mark.parametrize('mode', ['native-exit-zero', 'save-to-title', 'active-unknown'])
def test_verified_resume_frames_only_actor_one_and_preserves_exact_board(tmp_path, clean_admission, wave2_board,
                                                                  monkeypatch, mode):
    args, profile, receipt, userdir, _ = clean_admission
    active_unknown = mode == 'active-unknown'
    args.persistence_mode = 'native-exit-zero' if active_unknown else mode
    if args.persistence_mode == 'native-exit-zero':
        make_delivery_fault(args.run, 'unknown', NATIVE_EOF_REASON)
    else:
        receipt['normal_native_exit_zero'] = False
        receipt['cleanup']['native'] = dict(returncode=-15, signals=['SIGTERM'])
    prompt = args.run / 'prompt.txt'
    prompt.write_text('Frozen mission HANDOFF_RACE')
    profile['files'][prompt.name] = file_sha256(prompt)
    put(args.run / 'manifest.json', profile)
    for name in ('watch-start.json', 'watch-terminal.json'):
        path = args.run / name
        put(path, dict(read(path), manifest_sha256=file_sha256(args.run / 'manifest.json')))
    final = args.run / 'working-state-final.json'
    for path in (final, args.run / 'actors/001' / final.name):
        path.write_bytes(wave2_board)
    digest = file_sha256(final)
    receipt['driver']['actors'][0]['player_finish']['working_state_sha256'] = digest
    provenance = args.run / resume.WORKING_STATE_PROVENANCE
    put(provenance, dict(read(provenance), working_state_sha256=digest))
    rebind(args.run, receipt, userdir, root=tmp_path)

    if mode == 'native-exit-zero':
        args.curator_config = tmp_path / 'curator-config.json'
        put(args.curator_config, dict(schema='curator-runner-config/3', arm='terra', cap_usd='0.2',
                                      knowledge_root=str(args.knowledge_root)))

    operations_before = file_sha256(args.run / 'session.sqlite3')
    from tests.test_operational_notes import document, record

    head = convert(args, tmp_path)
    lineage = lineage_head.Lineage(tmp_path / '.runtime', head['lineage_key'])
    _, _, notes_digest = lineage.pin_operational_notes(
        document(args.world, args.lineage, records=[record(session=profile['session'])]),
        previous_sha256=lineage.read()[1], sequence=head['sequence'])
    with git():
        summary = resume.prepare_resume(args, root=tmp_path)
    assert summary['lineage_head']['persistence_mode'] == args.persistence_mode
    successor = args.out
    report, app = run_offline_actors(successor, tmp_path, monkeypatch, active_unknown=active_unknown)
    assert (successor / 'working-state.json').read_bytes() == wave2_board
    assert (successor / 'prompt.txt').read_bytes() == prompt.read_bytes()
    first = successor / 'actors/001'
    assert (first / 'working-state.json').read_bytes() == wave2_board
    frozen = read(first / 'frozen.json')['files']
    assert frozen['prompt.txt'] == file_sha256(first / 'prompt.txt')
    assert frozen['working-state.json'] == digest
    note = (first / 'prompt.txt').read_text()
    assert note.count('Verified Resume closure.') == 1
    assert note.index('Verified Resume closure.') < note.index('<<<BEGIN NON-AUTHORITATIVE OPERATIONAL NOTES')
    assert f'sha256={notes_digest}' in note
    assert (first / 'context.txt').read_bytes() == (successor / 'context.txt').read_bytes()
    for text in ('predecessor custody closed cleanly', 'prior-session unknown quit-delivery blockers',
                 'historical to the closed admission', 'Never replay prior input',
                 'observe the current screen', 'reassess actionable survival goals',
                 'through its ordinary lifecycle', 'prepared userdir fingerprint matches'):
        assert text in note
    assert ('normal native exit zero, no forced signal, and native process absence' in note) == (
        args.persistence_mode == 'native-exit-zero')
    assert ('explicitly attested save-to-title' in note) == (mode == 'save-to-title')
    assert file_sha256(args.run / 'session.sqlite3') == operations_before

    second = successor / 'actors/002'
    if active_unknown:
        assert report['outcome'] == 'interrupted', report
        assert read(first / 'driver-receipt.json')['interruption']['stop']['reason'] == 'Active input delivery unknown'
        app.runtime.store.operation.assert_not_called()
        assert not second.exists()
        assert not (successor / final.name).exists()
        return

    assert report['outcome'] == 'player_task_complete_unassessed', report
    assert 'Verified Resume closure.' not in (second / 'prompt.txt').read_text()
    assert read(second / 'frozen.json')['files']['prompt.txt'] == file_sha256(second / 'prompt.txt')
    assert read(second / 'working-state.json')['nodes'] == json.loads(wave2_board)['nodes']
    assert (second / 'working-state.json').read_bytes() == (first / final.name).read_bytes() != wave2_board
    app.runtime.store.operation.assert_called_once_with('d' * 32, 'a' * 32)

    # Close the fake runtime's evidence so the real builder can package another
    # admission from the actual driver's final Board and original mission prompt.
    session = summary['session']
    manifest_digest = file_sha256(successor / 'manifest.json')
    put(successor / 'watch-start.json', dict(schema='campaign-watch-start/4', session=session,
                                           manifest_sha256=manifest_digest))
    put(successor / 'watch-terminal.json', dict(schema='campaign-watch-terminal/4', session=session,
        reason='custodian_terminal', terminal_coverage_verified=True, cleanup_verified=True,
        custodian_receipt_unchanged=True, manifest_unchanged=True, manifest_sha256=manifest_digest,
        custodian_receipt=report))
    channel = Mock(stopped=threading.Event(), fault=None)
    runtime = ComputerRuntime(successor, session, channel, Mock(poll=Mock(return_value=None)), time.monotonic() + 100, profile['limits'])
    try:
        actor = runtime.add_actor()
        with pytest.raises(ControlError, match='Unknown original operation for this actor'):
            runtime.result(actor['actor_id'], f'{2:032x}')
        assert not channel.mock_calls
    finally:
        runtime.store.close()
    args.run, args.out = successor, successor.with_name('third')
    args.persistence_mode = 'native-exit-zero'
    if args.curator_config is not None:
        from tools.curator_host import live_runner

        with pytest.raises(ValueError, match='open or unsettled'):
            convert(args, tmp_path, advance=True)
        runner = successor / campaign_package.RUNNER_DIRECTORY
        runner.mkdir()
        ledger = spend_authorization.Ledger(tmp_path / '.runtime', args.spend_authorization)
        key = summary['spend_authorization']['curator_reservation_key']
        assert live_runner.finish_runner_spend(runner, (ledger, key, session))
        row = next(row for row in ledger.status()['reservations'] if row['reservation_key'] == key)
        assert (row['charge'], row['started']) == ('0', 0)
    assert convert(args, tmp_path, advance=True)['operational_notes'] == notes_digest
    with git():
        result = resume.prepare_resume(args, root=tmp_path)
    assert result['lineage_head']['predecessor_session'] == session
    assert result['lineage_head']['sequence'] == 3
    assert (args.out / 'prompt.txt').read_bytes() == prompt.read_bytes()
    next_report, _ = run_offline_actors(args.out, tmp_path, monkeypatch)
    assert next_report['outcome'] == 'player_task_complete_unassessed', next_report
    assert (args.out / 'actors/001/prompt.txt').read_text().count('Verified Resume closure.') == 1


def project_board(board_bytes, knowledge, indexed, session):
    projection = subprocess.run(['node', '--input-type=module', '--eval', '''
        import {readFileSync} from 'node:fs';
        import {boardEvidence, boardProjection, classifySourcePins, parseWorkingState}
            from './tools/player_host/working-state.mjs';
        const {bytes, knowledge, indexed, session} = JSON.parse(readFileSync(0, 'utf8'));
        const board = parseWorkingState(Buffer.from(bytes));
        const ids = board.nodes.flatMap(node => node.refs.filter(ref => ref.kind === 'source_id').map(ref => ref.id));
        const pins = classifySourcePins(ids, {session, indexed: new Set(indexed), knowledge});
        const view = boardProjection(board, boardEvidence(knowledge, pins.provenance));
        process.stdout.write(JSON.stringify({rows: view.rows, recent: view.recent_terminal,
            retrievable: [...pins.retrievable], retained: [...pins.retained]}));
    '''], input=json.dumps(dict(bytes=board_bytes.decode(), knowledge=knowledge, indexed=list(indexed),
                                 session=session)).encode(),
        capture_output=True, check=True, cwd=Path(__file__).resolve().parents[1])
    return json.loads(projection.stdout)


def assert_wave2_projection(view):
    injury, water, shutdown = view['rows']
    assert (injury['id'], injury['status']) == ('b1', 'in_progress')
    assert (water['id'], water['status']) == ('b2', 'open')
    assert (shutdown['id'], shutdown['status']) == ('b3', 'blocked')
    assert not view['recent'] and not view['retrievable']
    for row, capture in ((injury, '22689'), (shutdown, '23342')):
        ref, = row['refs']
        assert ref['id'] in view['retained'] and ref['id'].endswith('-' + capture)
        assert ref['premise'] == 'stale' and ref['clickable'] is False
    assert water['refs'] == [dict(kind='fact_id', id='hot-water-spilled-and-bottled', premise='ok')]


def test_sealed_v7_pins_keep_live_premises_and_ancestor_disclosure_rules(wave2_board):
    # Both source IDs are indexed for the successor, as in #1104. The admitted
    # world-bound knowledge cites neither of them and the water fact is active.
    ids = [ref['id'] for node in json.loads(wave2_board)['nodes'] for ref in node['refs']
           if ref['kind'] == 'source_id']
    knowledge = dict(facts=[dict(id='hot-water-spilled-and-bottled', scope=dict(world='Wilderness'),
                                 branch_relation='same', lifecycle_state='active', citation_source_ids=[])],
                     history=dict(replaced={}))
    assert_wave2_projection(project_board(wave2_board, knowledge, ids, 'b' * 32))


def test_sealed_1104_resume_retains_verified_closure_and_board_projection():
    from tools.evidence import MANIFESTS, default_store, read_manifest

    store = default_store()
    if not store.exists():
        pytest.skip('private sealed evidence store is absent')

    def sealed_run(admission):
        study = f'wave2-validation-1104-admission-{admission:02d}'
        manifest = read_manifest(MANIFESTS / f'{study}.sha256')

        def artifact(name):
            relative = f'run/{name}'
            data = (store / study / relative).read_bytes()
            assert hashlib.sha256(data).hexdigest() == manifest[relative], relative
            return data

        return artifact

    a01, a02 = sealed_run(1), sealed_run(2)
    receipt_bytes = a01('receipt.json')
    receipt = json.loads(receipt_bytes)
    fingerprint_bytes = a01(resume.FINGERPRINT)
    fingerprint = json.loads(fingerprint_bytes)
    board_bytes = a01('working-state-final.json')
    digest = hashlib.sha256(board_bytes).hexdigest()
    assert digest == '82ea6d72c9d67fe485c04056c65c0cc6b8486d23ca19e7ef7546ddffb6887478'
    assert receipt['driver']['actors'][-1]['player_finish']['working_state_sha256'] == digest
    assert all(receipt[key] is True for key in ('normal_native_exit_zero', 'native_absence_verified',
                                               'input_authority_revoked', 'deciding_hosts_quiescent'))
    assert receipt['cleanup']['native']['returncode'] == 0 and not receipt['cleanup']['native']['signals']
    assert fingerprint['session'] == receipt['session']
    assert fingerprint['receipt_sha256'] == hashlib.sha256(receipt_bytes).hexdigest()
    assert a02(resume.EXPECTED_FINGERPRINT) == fingerprint_bytes
    assert a02('working-state.json') == board_bytes

    session = json.loads(a02('manifest.json'))['session']
    knowledge_bytes = a02('delivered-knowledge.json')
    knowledge = json.loads(knowledge_bytes)
    assert knowledge['version'] == 'v17'
    index_bytes = a02('source-index.json')
    index = json.loads(index_bytes)
    assert all(f"{receipt['session']}-{capture}" in index['sources'] for capture in (22689, 23342))
    load_frame = a02(f'sources/{session}-2.png')
    assert len(load_frame) > 24 and load_frame.startswith(b'\x89PNG\r\n\x1a\n')
    assert_wave2_projection(project_board(board_bytes, knowledge, index['sources'], session))

@pytest.mark.parametrize('fault, match', [
    ('tampered-claim', 'durable parent launch claim'),
    ('tampered-snapshot', 'immutable snapshot'),
    ('tampered-fingerprint', 'frozen fingerprint bytes differ'),
    ('tampered-board', 'Frozen working state digest differs'),
    ('changed-userdir', 'prepared userdir differs'),
    ('closed-spend', 'closed or breached'),
])
def test_locked_resume_verification_refuses_before_native_or_actor(tmp_path, clean_admission, monkeypatch, fault, match):
    import sqlite3
    from contextlib import closing

    args, _, _, userdir, _ = clean_admission
    with git():
        manifest = prepare(args, tmp_path)
    ref = manifest['lineage_head']
    lineage = lineage_head.Lineage(tmp_path / '.runtime', ref['lineage_key'])

    def under_lock():
        if fault == 'tampered-claim':
            path = lineage.path / 'claims' / (ref['head_sha256'] + '.json')
            put(path, dict(read(path), successor_session='d' * 32))
        elif fault == 'tampered-snapshot':
            path = lineage.path / 'heads' / '1.json'
            put(path, dict(read(path), generation=2))
        elif fault == 'tampered-fingerprint':
            path = args.out / resume.EXPECTED_FINGERPRINT
            put(path, read(path))
        elif fault == 'tampered-board':
            changed = dict(empty_working_state(), situation='Changed after preflight', situation_rev=1, version=1)
            resume.atomic_sidecar(args.out / 'working-state.json', serialize_working_state(changed), replace=True)
        elif fault == 'changed-userdir':
            (userdir / 'checkpoint').write_bytes(b'changed after preflight')
        else:
            ledger = spend_authorization.Ledger(tmp_path / '.runtime', args.spend_authorization)
            with closing(sqlite3.connect(ledger.path)) as db, db:
                db.execute('UPDATE envelope SET breached = 1')

    owner = offline_resume_launch(monkeypatch, tmp_path, on_reserve=under_lock)
    with git():
        report = campaign_run.run_campaign(args.out)
    owner.reserve.assert_called_once()
    owner.start.assert_not_called()
    assert report['outcome'] == 'incomplete' and match in report['reason'], report
    assert not (args.out / 'actors').exists()


def test_resume_refuses_active_knowledge_writer_and_preserves_no_partial_package(tmp_path, clean_admission):
    args, _, _, _, repo = clean_admission
    repo.state.mkdir(exist_ok=True)
    with (repo.state / 'lock').open('wb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match='active process holds the lock'):
            prepare(args, tmp_path)
    assert not args.out.exists()


def test_resume_uses_pinned_knowledge_coverage_to_count_the_exact_tail(tmp_path, clean_admission):
    from harness.curator.gate import COVERAGE, gate

    args, profile, _, _, repo = clean_admission
    frame = profile['session'] + '-1'
    fact = dict(schema='curator-fact/7', record='fact', id='control', statement_kind='observation',
                tags=['control'], text='An observed control.', scope={}, links=[], citations=[frame])
    submission = tmp_path / 'coverage' / 'submission.json'
    put(submission, dict(schema='curator-submission/4', base_version='v0', summary='One covered operation',
                         changes=[dict(op='add_fact', fact=fact)]))
    run = args.run.name
    positions = {frame: dict(session=run, actor='001', step=1, order=[1, '001', 1])}
    verdict = gate(repo, submission.parent, session_id='admission', window_frames=positions, session_kind='admission',
                   coverage=dict(schema=COVERAGE, session=run, actor='001', last_step=1))
    assert verdict['status'] == 'published'
    head = convert(args, tmp_path)
    assert head['knowledge']['version'] == 'v1'
    assert head['knowledge']['uncovered_operations'] == 1


@pytest.mark.parametrize('fault, error', [
    ('admission', 'closed finish digest'),
    ('actor', 'closed finish digest'),
    ('symlink', 'symbolic link'),
    ('missing', 'No such file'),
    ('large', 'board-capacity'),
    ('partial', 'Expecting'),
    ('unclosed-receipt', 'terminal coverage'),
    ('terminal-digest', 'bound working state'),
    ('obsolete', 'Unsupported predecessor campaign schema'),
])
def test_resume_requires_current_board_bytes_and_closed_finish_digest(tmp_path, clean_admission, fault, error):
    args, profile, receipt, userdir, _ = clean_admission
    final = args.run / 'working-state-final.json'
    actor_final = args.run / 'actors/001' / final.name
    if fault in ('admission', 'actor'):
        (final if fault == 'admission' else actor_final).write_bytes(serialize_working_state(empty_working_state()))
    elif fault == 'symlink':
        actor_final.unlink()
        actor_final.symlink_to(final)
    elif fault == 'missing':
        final.unlink()
    elif fault == 'large':
        actor_final.write_bytes(b' ' * 32770)
    elif fault == 'partial':
        actor_final.write_bytes(b'{"schema":')
    elif fault in ('unclosed-receipt', 'terminal-digest'):
        del receipt['driver']['actors'][-1]['player_finish']['working_state_sha256']
        if fault == 'terminal-digest':
            rebind(args.run, receipt, userdir, root=tmp_path)
        else:
            put(args.run / 'receipt.json', receipt)
    else:
        put(args.run / 'manifest.json', dict(profile, schema='campaign-run/13'))
    with git(), pytest.raises((ValueError, OSError), match=error):
        prepare(args, tmp_path)
    assert not args.out.exists()


def test_resume_refuses_wall_seconds_exceeding_deadline(tmp_path, clean_admission):
    from tests.test_spend_authorization import deadline

    args, _, _, _, _ = clean_admission
    args.spend_authorization = 'short'
    spend_authorization.Ledger.create(tmp_path / '.runtime', 'short', '10', '0', deadline(seconds=30), None)
    convert(args, tmp_path)
    with git(), pytest.raises(ValueError, match='Planned wall_seconds exceeds'):
        resume.prepare_resume(args, root=tmp_path)
    assert not args.out.exists()


def test_resume_refuses_save_to_title_when_fingerprint_unchanged_from_launch(tmp_path, clean_admission):
    args, profile, receipt, userdir, _ = clean_admission
    args.persistence_mode = 'save-to-title'
    receipt['normal_native_exit_zero'] = False
    receipt['cleanup']['native'] = dict(returncode=-15, signals=['SIGTERM'])
    rebind(args.run, receipt, userdir, root=tmp_path)
    # Copy the captured fingerprint as if predecessor launched with identical bytes.
    fingerprint = args.run / resume.EXPECTED_FINGERPRINT
    put(fingerprint, read(args.run / resume.FINGERPRINT))
    profile['initial_files'][str(fingerprint)] = file_sha256(fingerprint)
    put(args.run / 'manifest.json', profile)
    update_manifest_pin(args.run)
    with git(), pytest.raises(ValueError, match='fingerprint is unchanged from predecessor launch'):
        prepare(args, tmp_path)
    assert not args.out.exists()


def test_supervisor_enforces_frozen_curator_config_on_resumed_packages(tmp_path, clean_admission, monkeypatch):
    from tools import campaign_supervision

    run_supervised = campaign_supervision.run_supervised
    monkeypatch.setattr(campaign_supervision, 'ROOT', tmp_path)

    args, _, _, _, _ = clean_admission
    args.curator_config = tmp_path / 'curator.json'
    put(args.curator_config, dict(schema='curator-runner-config/3', arm='terra', cap_usd='0.3',
                                 knowledge_root=str(args.knowledge_root), upstream='http://127.0.0.1:1'))
    extra = tmp_path / 'different.json'
    put(extra, dict(read(args.curator_config), cap_usd='0.4'))
    with git():
        prepare(args, tmp_path)
        with pytest.raises(ValueError, match='differs from the resumed package'):
            run_supervised(args.out, curator_runner=extra)
        with pytest.raises(ValueError, match='Supply the curator runner'):
            run_supervised(args.out)
    assert not (args.out / 'watch-start.json').exists()


def update_manifest_pin(run):
    for name in ('watch-start.json', 'watch-terminal.json'):
        path = run / name
        put(path, dict(read(path), manifest_sha256=file_sha256(run / 'manifest.json')))


def test_source_index_rejects_unindexed_evidence_extra_run_when_retained_roots_required(tmp_path, clean_admission):
    from harness.player.source_index import SourceIndexError
    from tools.source_index import build_source_index

    args, profile, _, _, _ = clean_admission
    unindexed = tmp_path / '.runtime' / 'evidence' / 'unsealed-bundle' / 'run'
    unindexed.parent.mkdir(parents=True)
    import shutil
    shutil.copytree(args.run, unindexed)
    with pytest.raises(SourceIndexError, match='not indexed in data/evidence/index.json'):
        build_source_index(
            root=tmp_path, world=profile['labels']['world'], lineage=profile['labels']['lineage'],
            before_admission=2, extra_runs=[unindexed], require_retained_roots=True,
        )


def test_resume_clean_stop_matches_real_supervisor_terminal_coverage(tmp_path, clean_admission):
    from tools.campaign_supervision import terminal_coverage

    args, profile, receipt, userdir, _ = clean_admission
    receipt['source_commit'] = profile['source_commit']
    receipt['started_wall'] = 100.0
    receipt['ended_wall'] = 120.0
    receipt['elapsed_seconds'] = 20.0
    receipt['cleanup'] = dict(
        schema='computer-cleanup/1', session=profile['session'],
        native_absence_verified=True, normal_native_exit_zero=True,
        native=dict(pid=4242, pgid=4242, returncode=0, signals=[],
                    process_absent=True, group_absent=True),
    )
    rebind(args.run, receipt, userdir, root=tmp_path)
    covered = terminal_coverage(
        receipt, session=profile['session'], source_commit=profile['source_commit'],
        ready_wall=101.0, ready_at=10.0, started_wall=99.5,
        native_pid=4242, custody_end=1000.0,
    )
    assert covered is True
    terminal = read(args.run / 'watch-terminal.json')
    terminal['reason'] = 'custodian_terminal' if covered else 'terminal_watch_unverified'
    terminal['terminal_coverage_verified'] = bool(covered)
    put(args.run / 'watch-terminal.json', terminal)
    with git():
        summary = prepare(args, tmp_path)
    assert summary['labels']['admission'] == 2



def test_resume_carries_the_driver_bound_successor_finish_after_handoff(tmp_path, clean_admission):
    import shutil
    import threading

    from tests.test_campaign_player import driver_case
    from tools.campaign_player import run_hosts

    args, profile, receipt, userdir, _ = clean_admission
    staged = tmp_path / 'driver-fixture'
    staged.mkdir()
    drivers, route, app = driver_case(staged, 'Frozen mission HANDOFF_RACE FENCED_REFLECTION',
                                      two_actors=True, session=profile['session'])
    drivers['ending_reserve']['usd'] = '0.496'
    route['reflection'] = dict(every_decisions=1, max_requests=2, spend_cap_usd='0.5', timeout_seconds=5)
    driver = run_hosts(staged, drivers, route, app, 'fixture-secret', threading.Event(), time.monotonic()+300)
    assert driver['outcome'] == 'player_task_complete_unassessed'
    first, final = (read(staged / 'actors' / directory / 'driver-receipt.json') for directory in ('001','002'))
    assert first['handoff']['working_state_sha256'] == file_sha256(staged / 'actors/002/working-state.json')
    assert driver['reflection_unpriced_requests'] == 1
    assert final['allocated_usd'] == '0.746'
    assert read(staged / 'actors/002/route.json')['reflection'] is None

    # Install the driver's exact outputs into the closed admission fixture.
    # The independently written watch terminal binds the resulting receipt.
    shutil.rmtree(args.run / 'actors')
    shutil.copytree(staged / 'actors', args.run / 'actors')
    for name in ('working-state-final.json', resume.WORKING_STATE_PROVENANCE):
        shutil.copyfile(staged / name, args.run / name)
    receipt.update(driver=driver, outcome=driver['outcome'],
                   accounting={field: driver[field] for field in (
                       'spend_complete', 'reported_usd', 'unpriced_requests', 'unpriced_request_usd')})
    rebind(args.run, receipt, userdir, root=tmp_path)
    with git():
        summary = prepare(args, tmp_path)
    digest = final['player_finish']['working_state_sha256']
    assert summary['lineage_head']['working_state_sha256'] == file_sha256(args.out / 'working-state.json') == digest
    assert (args.out / 'working-state.json').read_bytes() == (staged / 'actors/002/working-state-final.json').read_bytes()
