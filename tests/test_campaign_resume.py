"""Finish-up requests and verification of continuity after an ordinary close-out."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path

import pytest

from harness.computer.protocol import START_SCHEMA
from harness.finish_up import FINISH_UP_REQUEST, FINISH_UP_SCHEMA, read_finish_up_request
from harness.jsonio import file_sha256
from harness.watch_terminal import RECEIPT_SCHEMA, WATCH_TERMINAL_SCHEMA
from tests.test_lineage_head import CLAIM, CLOSEOUT, SESSION, config
from tools import campaign_resume as resume, lineage_head


def put(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def read(path: Path) -> dict:
    return json.loads(path.read_text())


@pytest.fixture
def running(tmp_path):
    run = tmp_path / resume.SESSIONS / 'running'
    put(run / 'manifest.json', dict(schema='campaign-run/17', session=SESSION))
    put(run / 'started.json', dict(schema=START_SCHEMA, session=SESSION))
    return run


def test_finish_up_is_canonical_durable_and_first_cause_wins(tmp_path, running):
    with ThreadPoolExecutor(max_workers=2) as pool:
        requests = list(pool.map(
            lambda reason: resume.request_finish_up_cli(running, reason, root=tmp_path), ('first', 'second'),
        ))
    path = running / FINISH_UP_REQUEST
    request = read(path)
    assert requests == [request, request]
    assert request == read_finish_up_request(running, SESSION)
    assert set(request) == {'schema', 'session', 'finish_up_id', 'observed_at', 'hard_deadline', 'cause', 'reason'}
    assert request['schema'] == FINISH_UP_SCHEMA
    assert request['cause'] == 'operator'
    assert request['reason'] in ('first', 'second')
    assert request['hard_deadline'] is None
    assert request['observed_at'] > 0
    assert path.stat().st_mode & 0o777 == 0o600
    assert not list(running.glob('.finish-up-request.json.*'))
    assert resume.finish_up_requested(running, SESSION)


@pytest.mark.parametrize('artifact', ['receipt.json', 'watch-terminal.json', 'pause-requested.json'])
def test_finish_up_refuses_terminal_or_pause_evidence(tmp_path, running, artifact):
    (running / artifact).symlink_to(running / 'missing')
    with pytest.raises(ValueError, match='already ended or Emergency Pause'):
        resume.request_finish_up_cli(running, root=tmp_path)
    assert not (running / FINISH_UP_REQUEST).exists()


@pytest.mark.parametrize(('file', 'changes'), [
    ('manifest.json', {'schema': 'campaign-run/16'}),
    ('manifest.json', {'session': 'f' * 32}),
    ('started.json', {'schema': 'computer-start/1'}),
    ('started.json', {'session': 'f' * 32}),
])
def test_finish_up_refuses_retired_or_mismatched_identity(tmp_path, running, file, changes):
    path = running / file
    put(path, read(path) | changes)
    with pytest.raises(ValueError):
        resume.request_finish_up_cli(running, root=tmp_path)
    assert not (running / FINISH_UP_REQUEST).exists()


def test_finish_up_refuses_symlink_package_and_exposes_cli(tmp_path, running, capsys, monkeypatch):
    alias = running.with_name('alias')
    alias.symlink_to(running)
    with pytest.raises(ValueError, match='canonical'):
        resume.request_finish_up_cli(alias, root=tmp_path)
    publish = resume.request_finish_up_cli
    monkeypatch.setattr(resume, 'request_finish_up_cli', lambda *args: publish(*args, root=tmp_path))
    assert resume.main(['request-finish-up', '--run', str(running), '--reason', 'Wrap up']) == 0
    assert json.loads(capsys.readouterr().out)['reason'] == 'Wrap up'


@pytest.fixture
def launched(tmp_path):
    lineage = lineage_head.Lineage(tmp_path / '.runtime', 'survivor')
    config_sha256 = lineage.write_config(config(lineage.key))
    run = tmp_path / resume.SESSIONS / 'predecessor'
    put(run / 'manifest.json', dict(
        schema='campaign-run/17', session=SESSION, lineage=dict(key=lineage.key, claim_id=CLAIM,
        config_sha256=config_sha256, parent_checkpoint_sha256=None),
    ))
    digest = file_sha256(run / 'manifest.json')
    lineage.launch_start_two_phase(run, session=SESSION, claim_id=CLAIM, manifest_sha256=digest,
                                   viewer_port=None, source_commit='f' * 40)
    return lineage, run


def terminal(run, outcome, *, receipt=False):
    manifest_sha256 = file_sha256(run / 'manifest.json')
    if receipt:
        put(run / 'receipt.json', dict(schema=RECEIPT_SCHEMA, session=SESSION, manifest_sha256=manifest_sha256))
    put(run / 'watch-terminal.json', dict(
        schema=WATCH_TERMINAL_SCHEMA, session=SESSION, claim_id=CLAIM, manifest_sha256=manifest_sha256,
        outcome=outcome, ended_at=10.0, receipt_sha256=file_sha256(run / 'receipt.json') if receipt else None,
        receipt_ref='receipt.json' if receipt else None, pause_requested=outcome == 'paused', reason=None,
    ))


def test_resume_freezes_binding_only_after_verified_advance(tmp_path, launched):
    lineage, run = launched
    terminal(run, 'orderly_stop', receipt=True)
    with pytest.raises(ValueError, match='launch claim'):
        resume.prepare_resume(run, root=tmp_path)
    head = lineage.advance_on_closeout(run, **CLOSEOUT)
    binding = resume.prepare_resume(run, root=tmp_path)
    assert binding == dict(key=lineage.key, config_sha256=head['config_sha256'],
                           parent_checkpoint_sha256=head['checkpoint_sha256'], claim_id=binding['claim_id'])
    assert binding['claim_id'] != CLAIM
    assert lineage.read()[0] == head

    successor = run.with_name('stale')
    put(successor / 'manifest.json', dict(schema='campaign-run/17', session='a1' * 16,
                                         lineage=binding | {'parent_checkpoint_sha256': None}))
    with pytest.raises(ValueError, match='current lineage and checkpoint'):
        lineage.launch_start_two_phase(
            successor, session='a1' * 16, claim_id=binding['claim_id'],
            manifest_sha256=file_sha256(successor / 'manifest.json'), viewer_port=None, source_commit='f' * 40,
        )
    assert lineage.read()[0] == head


@pytest.mark.parametrize('record_disposition', [False, True])
def test_resume_and_abandon_refuse_pause_with_unchanged_save(tmp_path, launched, record_disposition):
    lineage, run = launched
    terminal(run, 'paused')
    if record_disposition:
        lineage.record_paused_terminal(run)
        (run / 'watch-terminal.json').unlink()
    with pytest.raises(ValueError, match='Emergency Pause'):
        resume.prepare_resume(run, root=tmp_path)
    with pytest.raises(ValueError, match='failed_pre_actor|paused_terminal'):
        resume.abandon(run, root=tmp_path)
    assert lineage.read()[0]['claim'] is not None


def test_abandon_requires_verified_zero_actor_terminal(tmp_path, launched):
    lineage, run = launched
    terminal(run, 'failed_pre_actor')
    (run / 'pause-requested.json').touch()
    with pytest.raises(ValueError, match='pause-requested'):
        resume.abandon(run, root=tmp_path)
    (run / 'pause-requested.json').unlink()
    assert resume.abandon(run, root=tmp_path)['claim'] is None
    assert lineage.read()[0]['claim'] is None


def test_fingerprint_preserves_receipt_binding_and_refuses_changed_or_linked_save(tmp_path):
    userdir = tmp_path / '.runtime' / 'user'
    userdir.mkdir(parents=True)
    save = userdir / 'save'
    save.write_bytes(b'original')
    receipt_sha256 = 'f' * 64
    fingerprint = resume.capture_userdir_fingerprint(userdir, SESSION, root=tmp_path)
    fingerprint['receipt_sha256'] = receipt_sha256
    path = tmp_path / resume.FINGERPRINT
    resume.atomic_sidecar(path, fingerprint, durable=True)
    assert resume.verify_userdir_fingerprint(
        path, userdir, root=tmp_path, session=SESSION, receipt_sha256=receipt_sha256, frozen_sha256=file_sha256(path),
    ) == fingerprint
    with pytest.raises(ValueError, match='receipt binding'):
        resume.verify_userdir_fingerprint(path, userdir, root=tmp_path, receipt_sha256='a' * 64)
    save.write_bytes(b'changed')
    with pytest.raises(ValueError, match='differs'):
        resume.verify_userdir_fingerprint(path, userdir, root=tmp_path)
    save.unlink()
    outside = tmp_path / 'outside'
    outside.write_bytes(b'original')
    save.symlink_to(outside)
    with pytest.raises(OSError):
        resume.verify_userdir_fingerprint(path, userdir, root=tmp_path)
    assert os.stat(path).st_mode & 0o777 == 0o600


def sealed_with_driver(run, outcome='orderly_stop'):
    manifest_sha256 = file_sha256(run / 'manifest.json')
    put(run / 'driver.json', dict(schema='player-driver/9', session=SESSION, board_tip=None))
    put(run / 'receipt.json', dict(
        schema=RECEIPT_SCHEMA, session=SESSION, manifest_sha256=manifest_sha256,
        driver_ref=dict(ref='driver.json', sha256=file_sha256(run / 'driver.json')),
        save_evidence_ref=dict(ref='save-manifest.jsonl', sha256='e' * 64)))
    put(run / 'watch-terminal.json', dict(
        schema=WATCH_TERMINAL_SCHEMA, session=SESSION, claim_id=CLAIM, manifest_sha256=manifest_sha256,
        outcome=outcome, ended_at=10.0, receipt_sha256=file_sha256(run / 'receipt.json'),
        receipt_ref='receipt.json', pause_requested=False, reason=None))


def test_advance_cli_completes_a_deferred_advancement_and_is_idempotent(tmp_path, launched, capsys):
    lineage, run = launched
    with pytest.raises(FileNotFoundError):
        resume.advance_deferred_cli(run, root=tmp_path)
    sealed_with_driver(run)
    first = resume.advance_deferred_cli(run, root=tmp_path)
    head, _ = lineage.read()
    assert first == dict(action='advanced', checkpoint_sha256=head['checkpoint_sha256'])
    assert head['claim'] is None and head['checkpoint']['session'] == SESSION
    assert head['checkpoint']['save_manifest_sha256'] == 'e' * 64
    assert resume.advance_deferred_cli(run, root=tmp_path) == dict(
        action='already_advanced', checkpoint_sha256=head['checkpoint_sha256'])
    assert lineage.read()[0] == head


def test_advance_cli_refuses_ineligible_terminal_and_exposes_command(tmp_path, launched, monkeypatch, capsys):
    lineage, run = launched
    sealed_with_driver(run, 'failed_post_actor')
    with pytest.raises(ValueError, match='Cannot advance'):
        resume.advance_deferred_cli(run, root=tmp_path)
    assert lineage.read()[0]['claim']['state'] == 'active'
    sealed_with_driver(run)
    publish = resume.advance_deferred_cli
    monkeypatch.setattr(resume, 'advance_deferred_cli', lambda *args: publish(*args, root=tmp_path))
    assert resume.main(['advance', '--run', str(run)]) == 0
    assert json.loads(capsys.readouterr().out)['action'] == 'advanced'


def test_advance_cli_refuses_a_live_supervisor_before_reading_the_terminal(tmp_path, launched):
    lineage, run = launched
    with lineage_head.hold_supervisor_live(run):
        with pytest.raises(ValueError, match='supervisor-live.lock'):
            resume.advance_deferred_cli(run, root=tmp_path)
    assert lineage.read()[0]['claim']['state'] == 'active'


def test_recover_cli_clears_pre_spawn_active_claim_but_not_a_live_supervisor(tmp_path, launched):
    lineage, run = launched
    with lineage_head.hold_supervisor_live(run):
        with pytest.raises(ValueError, match='may be running'):
            resume.recover_pre_spawn_cli(run, root=tmp_path)
    assert lineage.read()[0]['claim']['state'] == 'active'
    assert resume.recover_pre_spawn_cli(run, root=tmp_path) == {'action': 'failed_pre_actor'}
    assert lineage.read()[0]['claim'] is None


def test_recover_cli_clears_starting_claim_and_refuses_a_listening_port(tmp_path):
    import socket

    lineage = lineage_head.Lineage(tmp_path / '.runtime', 'survivor')
    config_sha256 = lineage.write_config(config(lineage.key))
    run = tmp_path / resume.SESSIONS / 'starting'
    put(run / 'manifest.json', dict(
        schema='campaign-run/17', session=SESSION, lineage=dict(
            key=lineage.key, claim_id=CLAIM, config_sha256=config_sha256, parent_checkpoint_sha256=None)))

    def crash():
        raise RuntimeError('simulated supervisor crash')

    with pytest.raises(RuntimeError):
        lineage.launch_start_two_phase(
            run, session=SESSION, claim_id=CLAIM, manifest_sha256=file_sha256(run / 'manifest.json'),
            viewer_port=None, source_commit='f' * 40, after_watch_start_hook=crash)
    assert lineage.read()[0]['claim']['state'] == 'starting'
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        manifest = read(run / 'manifest.json') | dict(port=listener.getsockname()[1])
        assert resume._pre_spawn_processes_alive(run, manifest) is True
    assert resume._pre_spawn_processes_alive(run, manifest) is False
    assert resume.recover_pre_spawn_cli(run, root=tmp_path) == {'action': 'cancelled_starting'}
    assert lineage.read()[0]['claim'] is None
