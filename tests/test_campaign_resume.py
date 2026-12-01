"""Offline coverage of explicit operator requests and evidence-gated Resume."""
from __future__ import annotations

from argparse import Namespace
import fcntl
import json
from pathlib import Path
import subprocess
import time

import pytest

from harness.computer.channel import NATIVE_EOF_REASON
from harness.computer.protocol import ControlError
from harness.computer.store import SessionStore
from harness.curator.knowledge import Repository
from harness.jsonio import file_sha256
from tests.test_campaign_run import git, package
from tools import campaign_package, campaign_resume as resume
from tools.curator_host import shadow
from tools.player_working_state import empty_working_state, serialize_working_state


def put(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def read(path: Path) -> dict:
    return json.loads(path.read_text())


def test_request_stop_is_canonical_one_shot_and_closed(tmp_path):
    run = tmp_path / resume.SESSIONS / 'running'
    session = 'a' * 32
    put(run / 'manifest.json', dict(schema='campaign-run/15', session=session))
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
    receipt = dict(schema='campaign-receipt/7', session=session, ended_wall=500.0, input_authority_revoked=True,
        deciding_hosts_quiescent=True, native_absence_verified=True, normal_native_exit_zero=True,
        cleanup=dict(native=dict(returncode=0, signals=[])), outcome=outcome, accounting=spend,
        driver=dict(schema='player-driver/7', outcome=outcome, ending_request=ending, **spend,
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
def clean_admission(tmp_path, monkeypatch):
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
    receipt = close_record(run, session, reason='external_stop_complete')
    rebind(run, receipt, userdir, root=tmp_path)
    knowledge_root = tmp_path / '.runtime/knowledge/test'
    repo = Repository(knowledge_root, shadow.GAME)
    repo.ensure()
    args = Namespace(run=run, out=run.with_name('next'), persistence_mode='native-exit-zero',
                     knowledge_root=knowledge_root, curator_config=None, curator_cap_usd=None,
                     prior_runs=[], grooming=[], envelope_cap_usd='1', spend_limit_usd='0.5',
                     max_admissions=2, deadline_utc=None, host_seconds=None, total_host_seconds=None, wall_seconds=None)
    monkeypatch.setattr(campaign_package, 'ROOT', tmp_path)
    actual_run = subprocess.run

    def run_without_offline_adapter(command, **kwargs):
        if command[0] == str(tmp_path / 'interpreter'):
            assert command[2] == 'validate'
            return subprocess.CompletedProcess(command, 0)
        return actual_run(command, **kwargs)

    monkeypatch.setattr(subprocess, 'run', run_without_offline_adapter)
    return args, profile, receipt, userdir, repo


def test_resume_builds_preflighted_package_with_exact_three_lane_accounting(tmp_path, clean_admission):
    args, profile, _, _, repo = clean_admission
    runner = args.run / 'curator-runner'
    put(runner / 'status.json', dict(schema='curator-runner-status/2', session=args.run.name, state='ended'))
    live = runner / 'sessions/window/first'
    put(live / 'proxy-start.json', dict(cap_usd='0.25'))
    put(live / 'proxy-close.json', dict(schema='curator-proxy-close/1', receipt_error=None,
                                       spent_snapshot_usd='0.01', pending_reserved_usd='0.02'))
    out = tmp_path / '.runtime/groom-result'
    summary = out / 'boundary/cleanup/summary.json'
    put(summary, dict(schema='curator-shadow/2'))
    put(summary.with_name('proxy-start.json'), dict(cap_usd='0.07'))
    put(out / 'grooming-summary.json', dict(schema='curator-boundary-grooming/2',
        run=args.run.name, status='failed', summary=summary.relative_to(out).as_posix()))
    config_path = tmp_path / 'config.json'
    put(config_path, dict(schema='curator-runner-config/2', knowledge_root=str(args.knowledge_root),
                          arm='terra', cap_usd='0.2'))
    args.curator_config, args.grooming = config_path, [out]
    with git():
        result = resume.build_resume(args, root=tmp_path)
        successor, route, _ = campaign_package.preflight(args.out)
    assert result == read(args.out / resume.RESUME_SUMMARY)
    assert result['session'] != profile['session'] and result['predecessor_session'] == profile['session']
    assert successor['schema'] == 'campaign-run/15' and successor['labels']['admission'] == 2
    assert route['spend_limit_usd'] == successor['spend_limit_usd'] == '0.5'
    assert result['knowledge']['version'] == repo.published() == 'v0'
    assert result['knowledge']['uncovered_operations'] == 2
    assert result['schema'] == 'campaign-resume-summary/2'
    assert result['working_state_sha256'] == successor['files']['working-state.json'] == file_sha256(
        args.run / 'working-state-final.json')
    assert (args.out / 'working-state.json').read_bytes() == (args.run / 'working-state-final.json').read_bytes()
    assert (args.out / 'working-state.json').stat().st_mode & 0o777 == 0o600
    assert result['spend']['prior_player_usd'] == '0.2'
    assert result['spend']['prior_live_curator_usd'] == '0.03'
    assert result['spend']['prior_grooming_usd'] == '0.07'
    assert result['spend']['total_exposure_usd'] == '1'
    assert (args.out / 'curator-runner-config.json').read_bytes() == config_path.read_bytes()
    assert read(args.out / resume.EXPECTED_FINGERPRINT) == read(args.run / resume.FINGERPRINT)
    assert str(args.out / resume.EXPECTED_FINGERPRINT) in successor['initial_files']
    assert not (args.out / 'started.json').exists()


@pytest.mark.parametrize('fault, match', [
    ('newer', 'superseded'), ('duplicate', 'ambiguous'), ('pause', 'terminal coverage'),
    ('unverified', 'terminal coverage'), ('receipt', 'receipt does not establish closure'),
    ('spend', 'complete spend'), ('host', 'did not finish'), ('control', 'control ID'),
    ('wal', 'nonempty WAL'), ('unknown', 'unknown delivery'), ('partial', 'partial or unknown'),
    ('userdir', 'prepared userdir differs'), ('symlink', 'symlink|symbolic link'),
    ('fingerprint', 'fingerprint digest'), ('provenance', 'working state provenance'),
    ('runner', 'runner is not terminal'), ('proxy', 'proxy-start.json'), ('envelope', 'Envelope would reserve'),
    ('admissions', 'admission count'), ('deadline', 'deadline has expired'), ('native', 'normal native exit zero'),
])
def test_resume_refuses_incomplete_evidence(tmp_path, clean_admission, fault, match):
    args, profile, receipt, userdir, _ = clean_admission
    if fault in ('newer', 'duplicate'):
        put(args.run.with_name('sibling') / 'manifest.json',
            dict(profile, session='d' * 32, labels=dict(profile['labels'], admission=2 if fault == 'newer' else 1)))
    elif fault in ('pause', 'unverified'):
        path = args.run / 'watch-terminal.json'
        put(path, dict(read(path), reason='operator_pause' if fault == 'pause' else 'terminal_watch_unverified'))
    elif fault == 'receipt':
        put(args.run / 'receipt.json', dict(receipt, ended_wall=None))
    elif fault in ('spend', 'host', 'control', 'native'):
        if fault == 'spend':
            receipt['accounting']['spend_complete'] = False
        elif fault == 'host':
            receipt['driver']['actors'][-1]['settled']['reason'] = 'cannot_continue'
        elif fault == 'control':
            receipt['driver']['actors'][-1]['settled']['control_id'] = 'd' * 32
        else:
            receipt['normal_native_exit_zero'] = False
        rebind(args.run, receipt, userdir, root=tmp_path)
    elif fault == 'wal':
        (args.run / 'session.sqlite3-wal').write_bytes(b'not checkpointed')
    elif fault in ('unknown', 'partial'):
        make_last_delivery(args.run, fault, 'fixture delivery fault')
    elif fault == 'userdir':
        (userdir / 'new').write_bytes(b'out-of-band file')
    elif fault == 'symlink':
        (userdir / 'alias').symlink_to(userdir / 'checkpoint')
    elif fault == 'fingerprint':
        path = args.run / resume.FINGERPRINT
        put(path, dict(read(path), entries_sha256='e' * 64))
    elif fault == 'provenance':
        path = args.run / resume.WORKING_STATE_PROVENANCE
        put(path, dict(read(path), kind='telemetry'))
    elif fault in ('runner', 'proxy'):
        runner = args.run / 'curator-runner'
        put(runner / 'status.json', dict(schema='curator-runner-status/2', session=args.run.name,
                                         state='polling' if fault == 'runner' else 'ended'))
        if fault == 'proxy':
            (runner / 'sessions/window/started').mkdir(parents=True)
    elif fault == 'envelope':
        args.envelope_cap_usd = '0.69'
    elif fault == 'admissions':
        args.max_admissions = 1
    else:
        args.deadline_utc = '2000-01-01T00:00:00Z'
    with git(), pytest.raises((OSError, ValueError), match=match):
        resume.build_resume(args, root=tmp_path)
    assert not args.out.exists()


def make_last_delivery(run, status, reason):
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(run / 'session.sqlite3')) as db, db:
        value, = db.execute('SELECT final_json FROM operations ORDER BY rowid DESC LIMIT 1').fetchone()
        db.execute('UPDATE operations SET final_json=? WHERE rowid=2', (json.dumps(dict(json.loads(value),
                                                                                      status=status, reason=reason)),))


@pytest.mark.parametrize('mode', ['native-exit-zero', 'save-to-title'])
def test_resume_accepts_the_two_declared_persistence_modes(tmp_path, clean_admission, mode):
    args, _, receipt, userdir, _ = clean_admission
    args.persistence_mode = mode
    if mode == 'native-exit-zero':
        make_last_delivery(args.run, 'unknown', NATIVE_EOF_REASON)
    else:
        receipt['normal_native_exit_zero'] = False
        receipt['cleanup']['native'] = dict(returncode=-15, signals=['SIGTERM'])
        rebind(args.run, receipt, userdir, root=tmp_path)
    with git():
        assert resume.build_resume(args, root=tmp_path)['persistence_mode'] == mode


def test_resume_refuses_active_knowledge_writer_and_preserves_no_partial_package(tmp_path, clean_admission):
    args, _, _, _, repo = clean_admission
    repo.state.mkdir(exist_ok=True)
    with (repo.state / 'lock').open('wb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ValueError, match='active process holds the lock'):
            resume.build_resume(args, root=tmp_path)
    assert not args.out.exists()


def test_resume_uses_pinned_knowledge_coverage_to_count_the_exact_tail(tmp_path, clean_admission):
    from tests.test_curator_groom import FACT, publish

    args, profile, _, _, repo = clean_admission
    frame = profile['session'] + '-1'
    changes = [dict(op='add_fact', fact=FACT | dict(citations=[frame]))]
    assert publish(tmp_path, repo, 'v0', changes, run=args.run.name, frame=frame)['status'] == 'published'
    with git():
        summary = resume.build_resume(args, root=tmp_path)
    assert summary['knowledge']['version'] == 'v1'
    assert summary['knowledge']['covered_operations'] == summary['knowledge']['uncovered_operations'] == 1


def test_resume_refuses_an_explicit_prior_run_with_incomplete_spend(tmp_path, clean_admission):
    args, profile, receipt, _, _ = clean_admission
    other = args.run.with_name('other-lineage')
    session = 'd' * 32
    put(other / 'manifest.json', dict(profile, session=session, labels=dict(profile['labels'], lineage='another')))
    put(other / 'receipt.json', dict(receipt, session=session, accounting=dict(spend_complete=False)))
    args.prior_runs.append(other)
    with pytest.raises(ValueError, match='prior player spend is incomplete'):
        resume.build_resume(args, root=tmp_path)
    assert not args.out.exists()


@pytest.mark.parametrize('fault, error', [
    ('admission', 'closed finish digest'),
    ('actor', 'closed finish digest'),
    ('symlink', 'symbolic link'),
    ('missing', 'No such file'),
    ('large', 'board-capacity'),
    ('partial', 'Expecting'),
    ('unclosed-receipt', 'terminal coverage'),
    ('terminal-digest', 'bound working state'),
    ('obsolete', 'expected campaign-run/15'),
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
        put(args.run / 'manifest.json', dict(profile, schema='campaign-run/14'))
    with git(), pytest.raises((ValueError, OSError), match=error):
        resume.build_resume(args, root=tmp_path)
    assert not args.out.exists()


def test_resume_refuses_uncharged_grooming_discovered_in_runtime(tmp_path, clean_admission):
    args, _, _, _, _ = clean_admission
    from tools.curator_host.groom import SCHEMA, SUMMARY

    forgotten = tmp_path / '.runtime' / 'groom-forgotten'
    put(forgotten / SUMMARY, dict(schema=SCHEMA, run=args.run.name, status='skipped',
                                  reason='no-published-admission', cost_usd='0', summary=None))
    with git(), pytest.raises(ValueError, match='uncharged grooming summary'):
        resume.build_resume(args, root=tmp_path)
    assert not args.out.exists()
    args.grooming.append(forgotten)
    with git():
        assert resume.build_resume(args, root=tmp_path)['spend']['prior_grooming_usd'] == '0'


def test_resume_refuses_wall_seconds_exceeding_deadline_at_build_and_launch(tmp_path, clean_admission):
    from datetime import datetime, timedelta, timezone

    args, _, _, _, _ = clean_admission
    soon = (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat().replace('+00:00', 'Z')
    args.deadline_utc = soon
    with git(), pytest.raises(ValueError, match='Planned wall_seconds exceeds'):
        resume.build_resume(args, root=tmp_path)
    assert not args.out.exists()
    # Direct launch-time check fails closed when deadline is exceeded.
    with pytest.raises(ValueError, match='Planned wall_seconds exceeds'):
        resume.check_envelope_deadline(soon, wall_seconds=120)


def test_resume_refuses_save_to_title_when_fingerprint_unchanged_from_launch(tmp_path, clean_admission):
    args, _, receipt, userdir, _ = clean_admission
    args.persistence_mode = 'save-to-title'
    receipt['normal_native_exit_zero'] = False
    receipt['cleanup']['native'] = dict(returncode=-15, signals=['SIGTERM'])
    rebind(args.run, receipt, userdir, root=tmp_path)
    # Copy the captured fingerprint as if predecessor launched with identical bytes.
    put(args.run / resume.EXPECTED_FINGERPRINT, read(args.run / resume.FINGERPRINT))
    with git(), pytest.raises(ValueError, match='fingerprint is unchanged from predecessor launch'):
        resume.build_resume(args, root=tmp_path)
    assert not args.out.exists()


def test_supervisor_enforces_frozen_curator_config_on_resumed_packages(tmp_path, clean_admission):
    from tools.campaign_supervision import run_supervised

    args, _, _, _, _ = clean_admission
    with git():
        resume.build_resume(args, root=tmp_path)
    # Package built with no --curator-config must refuse any --curator-runner.
    extra_cfg = tmp_path / '.runtime' / 'other-curator.json'
    put(extra_cfg, dict(schema='curator-runner-config/2'))
    with pytest.raises(ValueError, match='no frozen curator-runner-config.json'):
        run_supervised(args.out, curator_runner=extra_cfg)
    # If a frozen config is present, mismatched bytes must be refused before launch.
    frozen_cfg = args.out / 'curator-runner-config.json'
    put(frozen_cfg, dict(schema='curator-runner-config/2', arm='terra'))
    with pytest.raises(ValueError, match='differs from the resumed package'):
        run_supervised(args.out, curator_runner=extra_cfg)


def test_resume_cli_handles_evaluation_error_cleanly(tmp_path, clean_admission, monkeypatch):
    args, _, _, _, _ = clean_admission
    # Corrupt session.sqlite3 so read_operations raises EvaluationError.
    (args.run / 'session.sqlite3').write_bytes(b'not-a-sqlite-db')
    monkeypatch.setattr(resume, 'ROOT', tmp_path)
    with pytest.raises(SystemExit) as exited:
        resume.main(['resume', '--run', str(args.run), '--out', str(args.out),
                     '--knowledge-root', str(args.knowledge_root),
                     '--envelope-cap-usd', '5', '--spend-limit-usd', '1'])
    assert exited.value.code == 1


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
        summary = resume.build_resume(args, root=tmp_path)
    assert summary['admission'] == 2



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
    first, final = driver['actors']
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
        summary = resume.build_resume(args, root=tmp_path)
    digest = final['player_finish']['working_state_sha256']
    assert summary['working_state_sha256'] == file_sha256(args.out / 'working-state.json') == digest
    assert (args.out / 'working-state.json').read_bytes() == (staged / 'actors/002/working-state-final.json').read_bytes()
    assert summary['spend']['prior_player_usd'] == '0.258'
