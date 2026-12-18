"""Offline oracles for durable claim transitions and active Notes authority."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
from threading import Barrier

import pytest

from harness.computer.protocol import DEFAULT_STORAGE_POLICY
from harness.jsonio import canonical, file_sha256
from harness.watch_terminal import (
    RECEIPT_SCHEMA, WATCH_START_SCHEMA, WATCH_TERMINAL_SCHEMA, verify_watch_terminal_on_disk,
)
from tools import lineage_head as heads
from tools.campaign_resume import atomic_sidecar

SESSION = 'a' * 32
CLAIM = 'b' * 32
MANIFEST = 'c' * 64
BOUND = dict(session=SESSION, claim_id=CLAIM, manifest_sha256=MANIFEST)
CLOSEOUT = dict(closeout_sha256='d' * 64, save_manifest_sha256='e' * 64)
NOTES = dict(session_id=SESSION, claim_id=CLAIM, parent_checkpoint_sha256=None, notes_base=None,
             expected_cursor=0, pinned_inputs_sha256='1' * 64, expected_pinned_inputs_sha256='1' * 64,
             new_notes_sha256='2' * 64, new_notes_cursor=3)


def config(key):
    return dict(schema=heads.LINEAGE_CONFIG_SCHEMA, lineage_key=key, world='world',
                live_knowledge_updates=False, curator=None, persistence={},
                storage=dict(DEFAULT_STORAGE_POLICY), recovery={}, finish_up={'grace_seconds': 60})


def test_lineage_labels_accept_40_printable_ascii_characters(tmp_path):
    world, label = ' ' + 'W' * 38 + '~', 'L' * 40
    key = heads.lineage_key(world, label)
    assert key == hashlib.sha256(canonical([world, label], sort_keys=True).encode()).hexdigest()[:32]
    lineage = heads.Lineage(tmp_path, key)
    settings = dict(config(key), world=world)
    assert heads.validate_lineage_config(settings) == settings
    lineage.write_config(settings)
    assert lineage.read_config() == settings


@pytest.mark.parametrize('label', ['x' * 41, '', '   ', 'world\n', 'world\x7f', 'caf\u00e9', 5])
def test_lineage_labels_reject_invalid_values(tmp_path, label):
    with pytest.raises(ValueError, match='world label'):
        heads.lineage_key(label, 'lineage')
    with pytest.raises(ValueError, match='lineage label'):
        heads.lineage_key('world', label)
    lineage = heads.Lineage(tmp_path, 'survivor')
    settings = dict(config(lineage.key), world=label)
    with pytest.raises(ValueError, match='world label'):
        heads.validate_lineage_config(settings)
    with pytest.raises(ValueError, match='world label'):
        lineage.write_config(settings)
    assert not (lineage.path / 'config.json').exists()


@pytest.fixture
def lineage_run(tmp_path):
    lineage = heads.Lineage(tmp_path / '.runtime', 'survivor')
    lineage.write_config(config(lineage.key))
    run = tmp_path / '.runtime' / 'computer-sessions' / 'run'
    run.mkdir(parents=True)
    return lineage, run


def launch(lineage, run, **kwargs):
    return lineage.launch_start_two_phase(
        run, **BOUND, viewer_port=1234, source_commit='f' * 40, **kwargs,
    )


def seal_run(run: Path, outcome='completed', *, receipt=False):
    digest = None
    if receipt:
        atomic_sidecar(run / 'receipt.json', dict(schema=RECEIPT_SCHEMA, session=SESSION, manifest_sha256=MANIFEST))
        digest = file_sha256(run / 'receipt.json')
    atomic_sidecar(run / 'watch-terminal.json', dict(
        schema=WATCH_TERMINAL_SCHEMA, **BOUND, outcome=outcome, ended_at=59.0,
        receipt_sha256=digest, receipt_ref='receipt.json' if digest else None,
        pause_requested=outcome == 'paused', reason=None,
    ))


def test_genesis_freezes_config_and_rejects_changed_bytes(lineage_run):
    lineage, _ = lineage_run
    settings = config(lineage.key)
    digest = lineage.write_config(settings)
    assert lineage.read()[0] == dict(schema='lineage-head/3', lineage_key=lineage.key,
                                     config_sha256=digest, checkpoint_sha256=None, checkpoint=None, claim=None)
    assert lineage.read_config() == settings
    for change in (dict(labels={}), dict(contracts={}), dict(finish_up={'grace_seconds': True})):
        with pytest.raises(ValueError):
            heads.validate_lineage_config(settings | change)
    with pytest.raises(ValueError, match='frozen'):
        lineage.write_config(settings | {'world': 'other'})
    atomic_sidecar(lineage.path / 'config.json', settings | {'world': 'other'}, replace=True)
    with pytest.raises(ValueError, match='digest'):
        lineage.read()


def test_launch_orders_durable_claim_and_valid_watch_start(lineage_run):
    lineage, run = lineage_run

    def starting():
        assert lineage.read()[0]['claim']['state'] == 'starting'
        assert not (run / 'watch-start.json').exists()

    def watch_written():
        assert lineage.read()[0]['claim']['state'] == 'starting'
        from harness.watch_terminal import read_watch_start

        assert read_watch_start(run) == dict(schema=WATCH_START_SCHEMA, **BOUND,
                                             viewer_port=1234, source_commit='f' * 40)

    claim = launch(lineage, run, after_starting_hook=starting, after_watch_start_hook=watch_written)
    assert lineage.read()[0]['claim'] == claim
    assert claim['state'] == 'active'
    with pytest.raises(ValueError, match='active'):
        lineage.begin_launch_claim(SESSION, MANIFEST)


def test_activation_compares_all_claim_fields(lineage_run):
    lineage, _ = lineage_run
    lineage.begin_launch_claim(SESSION, MANIFEST, claim_id=CLAIM, now=42.0)
    for args in (('f' * 32, CLAIM, MANIFEST), (SESSION, 'f' * 32, MANIFEST), (SESSION, CLAIM, 'f' * 64)):
        with pytest.raises(ValueError, match='identity'):
            lineage.activate_launch_claim(*args)
    assert lineage.activate_launch_claim(SESSION, CLAIM, MANIFEST)['started_wall'] == 42.0


DEAD = lambda: False  # noqa: E731


class SimulatedCrash(RuntimeError):
    pass


def crash():
    raise SimulatedCrash


@pytest.mark.parametrize('hook', ['after_starting_hook', 'after_watch_start_hook'])
def test_starting_recovery_before_and_after_watch_start(lineage_run, monkeypatch, hook):
    lineage, run = lineage_run
    with pytest.raises(SimulatedCrash):
        launch(lineage, run, **{hook: crash})
    assert lineage.read()[0]['claim']['state'] == 'starting'
    if hook == 'after_starting_hook':
        leftover = run / '.watch-start.json.orphan.tmp'
        leftover.touch()
        assert lineage.recover_pre_spawn_claim(run, processes_alive_fn=DEAD) == {'action': 'cleared_starting_no_watch_start'}
        assert not leftover.exists()
        assert not (run / 'watch-terminal.json').exists()
    else:
        with monkeypatch.context() as patch:
            patch.setattr(lineage, '_write_head', lambda _: crash())
            with pytest.raises(SimulatedCrash):
                lineage.recover_pre_spawn_claim(run, processes_alive_fn=DEAD)
        raw = (run / 'watch-terminal.json').read_bytes()
        assert lineage.read()[0]['claim']['state'] == 'starting'
        assert lineage.recover_pre_spawn_claim(run, processes_alive_fn=DEAD) == {'action': 'cancelled_starting'}
        assert (run / 'watch-terminal.json').read_bytes() == raw
        terminal, receipt = verify_watch_terminal_on_disk(run)
        assert terminal['reason'] == 'supervisor-crashed-starting'
        assert receipt is None
        with pytest.raises(ValueError, match='fresh'):
            launch(lineage, run)
    assert lineage.read()[0]['claim'] is None


def test_active_pre_spawn_recovery_writes_terminal_before_releasing(lineage_run, monkeypatch):
    lineage, run = lineage_run
    launch(lineage, run)
    with pytest.raises(ValueError, match='may be running'):
        lineage.recover_pre_spawn_claim(run, processes_alive_fn=lambda: True)
    with monkeypatch.context() as patch:
        patch.setattr(lineage, '_write_head', lambda _: crash())
        with pytest.raises(SimulatedCrash):
            lineage.recover_pre_spawn_claim(run, processes_alive_fn=lambda: False)
    terminal, receipt = verify_watch_terminal_on_disk(run)
    assert terminal['outcome'] == 'failed_pre_actor'
    assert terminal['reason'] == 'supervisor-crashed-pre-spawn'
    assert terminal['pause_requested'] is False
    assert receipt is None
    assert lineage.read()[0]['claim']['state'] == 'active'
    assert lineage.recover_pre_spawn_claim(run, processes_alive_fn=DEAD) == {'action': 'failed_pre_actor'}
    assert lineage.read()[0]['claim'] is None


def test_recovery_requires_a_liveness_proof_and_refuses_a_live_supervisor(lineage_run):
    lineage, run = lineage_run
    launch(lineage, run)
    with pytest.raises(TypeError):
        lineage.recover_pre_spawn_claim(run)
    with heads.hold_supervisor_live(run):
        assert heads.supervisor_live(run)
        with pytest.raises(ValueError, match='may be running'):
            lineage.recover_pre_spawn_claim(run, processes_alive_fn=DEAD)
        assert lineage.read()[0]['claim']['state'] == 'active'
        assert not (run / 'watch-terminal.json').exists()
    assert not heads.supervisor_live(run)
    assert lineage.recover_pre_spawn_claim(run, processes_alive_fn=DEAD) == {'action': 'failed_pre_actor'}


def test_notes_require_the_expected_pinned_inputs_digest(lineage_run):
    lineage, run = lineage_run
    launch(lineage, run)
    without = {key: value for key, value in NOTES.items() if key != 'expected_pinned_inputs_sha256'}
    with pytest.raises(TypeError):
        lineage.publish_operational_notes(**without)
    with pytest.raises(ValueError, match='pinned inputs'):
        lineage.publish_operational_notes(**(NOTES | dict(expected_pinned_inputs_sha256='3' * 64)))


@pytest.mark.parametrize('artifact', ['session.sqlite3', 'actors/actor-10', 'pause-requested.json', 'receipt.json'])
@pytest.mark.parametrize('starting', [True, False])
def test_recovery_keeps_ambiguous_launch_fenced(lineage_run, artifact, starting):
    lineage, run = lineage_run
    if starting:
        with pytest.raises(SimulatedCrash):
            launch(lineage, run, after_watch_start_hook=crash)
    else:
        launch(lineage, run)
    evidence = run / artifact
    if artifact.startswith('actors/'):
        evidence.mkdir(parents=True)
    else:
        evidence.touch()
    before = lineage.read()
    with pytest.raises(ValueError, match='recovery refused'):
        lineage.recover_pre_spawn_claim(run, processes_alive_fn=DEAD)
    assert lineage.read() == before
    assert not (run / 'watch-terminal.json').exists()


@pytest.mark.parametrize('outcome', ['completed', 'orderly_stop'])
def test_advance_requires_verified_terminal_and_captures_notes(lineage_run, outcome):
    lineage, run = lineage_run
    launch(lineage, run)
    lineage.publish_operational_notes(**NOTES)
    seal_run(run, outcome, receipt=True)
    path = run / 'watch-terminal.json'
    terminal = path.read_bytes()
    path.unlink()
    with pytest.raises(FileNotFoundError):
        lineage.advance_on_closeout(run, **CLOSEOUT)
    path.write_bytes(terminal)
    pause = run / 'pause-requested.json'
    pause.touch()
    with pytest.raises(ValueError, match='pause-requested'):
        lineage.advance_on_closeout(run, **CLOSEOUT)
    pause.unlink()

    head = lineage.advance_on_closeout(run, **CLOSEOUT)
    checkpoint = head['checkpoint']
    assert checkpoint == dict(session=SESSION, parent_checkpoint_sha256=None, **CLOSEOUT,
                              board_tip=None, knowledge_commit=None, source_catalog_tip=None,
                              notes_tip=NOTES['new_notes_sha256'])
    assert head['checkpoint_sha256'] == hashlib.sha256(canonical(checkpoint, sort_keys=True).encode()).hexdigest()
    assert head['claim'] is None
    with pytest.raises(ValueError, match='active'):
        lineage.publish_operational_notes(**NOTES)

    successor = run.with_name('successor')
    successor.mkdir()
    lineage.launch_start_two_phase(successor, session='4' * 32, manifest_sha256='5' * 64,
                                   claim_id='6' * 32, viewer_port=None, source_commit='f' * 40)
    with pytest.raises(ValueError, match='session, claim or parent'):
        lineage.publish_operational_notes(**NOTES)
    successor_notes = lineage.publish_operational_notes(**(NOTES | dict(
        session_id='4' * 32, claim_id='6' * 32, parent_checkpoint_sha256=head['checkpoint_sha256'],
        notes_base=checkpoint['notes_tip'],
    )))
    assert successor_notes['notes_cursor'] == NOTES['new_notes_cursor']


@pytest.mark.parametrize('outcome', ['failed_post_actor', 'paused', 'failed_pre_actor', 'cancelled_starting'])
def test_only_zero_actor_failure_can_abandon(lineage_run, outcome):
    lineage, run = lineage_run
    launch(lineage, run)
    seal_run(run, outcome)
    with pytest.raises(ValueError, match='Cannot advance'):
        lineage.advance_on_closeout(run, **CLOSEOUT)
    if outcome == 'failed_pre_actor':
        assert lineage.abandon_pre_actor(run)['claim'] is None
    else:
        with pytest.raises(ValueError, match='failed_pre_actor'):
            lineage.abandon_pre_actor(run)
        with pytest.raises(ValueError, match='failed_pre_actor'):
            lineage.recover_pre_spawn_claim(run, processes_alive_fn=DEAD)
        assert lineage.read()[0]['claim']['state'] == 'active'


@pytest.mark.parametrize('starting', [True, False])
def test_emergency_pause_persists_and_never_releases_claim(lineage_run, starting):
    lineage, run = lineage_run
    if starting:
        with pytest.raises(SimulatedCrash):
            launch(lineage, run, after_starting_hook=crash)
    else:
        launch(lineage, run)
    sealed = lineage.record_paused_terminal(run, reason='Operator took over')
    reopened = heads.Lineage(lineage.runtime, lineage.key)
    assert sealed['claim']['state'] == 'paused_terminal'
    assert sealed['claim']['reason'] == 'Operator took over'
    assert reopened.record_paused_terminal(run, reason='ignored') == sealed
    for operation in (
        lambda: reopened.begin_launch_claim('7' * 32, MANIFEST),
        lambda: reopened.advance_on_closeout(run, **CLOSEOUT),
        lambda: reopened.abandon_pre_actor(run),
        lambda: reopened.recover_pre_spawn_claim(run, processes_alive_fn=DEAD),
        lambda: reopened.publish_operational_notes(**NOTES),
    ):
        with pytest.raises(ValueError, match='paused_terminal'):
            operation()
        assert reopened.read()[0] == sealed


@pytest.mark.parametrize(('field', 'wrong'), [
    ('session_id', '3' * 32), ('claim_id', '3' * 32), ('parent_checkpoint_sha256', '3' * 64),
    ('notes_base', '3' * 64), ('expected_cursor', 1), ('pinned_inputs_sha256', '3' * 64),
])
def test_notes_compare_all_six_fields(lineage_run, field, wrong):
    lineage, run = lineage_run
    launch(lineage, run)
    before = lineage.read()
    with pytest.raises(ValueError, match='CAS'):
        lineage.publish_operational_notes(**(NOTES | {field: wrong}))
    assert lineage.read_notes_head() is None
    published = lineage.publish_operational_notes(**NOTES)
    assert published == lineage.read_notes_head()
    assert published['schema'] == 'operational-notes-head/1'
    assert lineage.read() == before


def test_notes_reject_changed_existing_input_pin_and_nonmonotonic_cursor(lineage_run):
    lineage, run = lineage_run
    launch(lineage, run)
    lineage.publish_operational_notes(**NOTES)
    update = NOTES | dict(notes_base=NOTES['new_notes_sha256'], expected_cursor=NOTES['new_notes_cursor'])
    with pytest.raises(ValueError, match='must advance'):
        lineage.publish_operational_notes(**update)
    with pytest.raises(ValueError, match='pinned inputs'):
        lineage.publish_operational_notes(**(update | dict(
            new_notes_cursor=4, pinned_inputs_sha256='3' * 64, expected_pinned_inputs_sha256='3' * 64,
        )))


def test_notes_cas_race_has_one_winner(lineage_run):
    lineage, run = lineage_run
    launch(lineage, run)
    ready = Barrier(2)

    def attempt(digest):
        ready.wait(timeout=5)
        try:
            return lineage.publish_operational_notes(**(NOTES | dict(new_notes_sha256=digest)))
        except ValueError as exc:
            assert 'CAS' in str(exc)
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, ('5' * 64, '6' * 64)))
    assert [result for result in results if result is not None] == [lineage.read_notes_head()]


def test_current_lineage_refuses_old_versions_and_reflection_settings(lineage_run):
    lineage, _ = lineage_run
    current = config(lineage.key)
    with pytest.raises(ValueError, match='lineage-config/2'):
        heads.validate_lineage_config(dict(current, schema='lineage-config/1'))
    with pytest.raises(ValueError, match='closed lineage fields'):
        heads.validate_lineage_config(dict(current, reflection=None))

    head, _ = lineage.read()
    with pytest.raises(ValueError, match='lineage-head/3'):
        heads.validate_head(dict(head, schema='lineage-head/2'))


def test_curator_drain_default_is_frozen_at_420_seconds(tmp_path):
    lineage = heads.Lineage(tmp_path, 'fixture')
    settings = config(lineage.key) | {'curator': {'config_sha256': 'a' * 64}}
    digest = lineage.write_config(settings)
    frozen = lineage.read_config()
    assert frozen['curator']['drain_seconds'] == 420
    assert 'drain_seconds' not in settings['curator']
    assert lineage.write_config(settings) == lineage.write_config(frozen) == digest
