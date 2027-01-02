"""Finish-up requests and verification of continuity after an ordinary close-out."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import socket

import pytest

from harness.computer.protocol import START_SCHEMA
from harness.finish_up import FINISH_UP_REQUEST, FINISH_UP_SCHEMA, read_finish_up_request
from harness.contracts import LINEAGE_RECOVERY
from harness.jsonio import file_sha256
from harness.computer.channel import NATIVE_EOF_REASON
from harness.watch_terminal import DRIVER_SCHEMA, RECEIPT_SCHEMA, WATCH_TERMINAL_SCHEMA
from tests.test_computer_launch import write_stage_segment
from tests.test_lineage_head import CLAIM, SESSION, config
from tools import campaign_resume as resume, lineage_head
from tools.campaign_player import _actor_prompt
from tools.player_working_state import empty_working_state, serialize_working_state


def put(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


def read(path: Path) -> dict:
    return json.loads(path.read_text())


@pytest.fixture
def running(tmp_path):
    run = tmp_path / resume.SESSIONS / 'running'
    put(run / 'manifest.json', dict(schema='campaign-run/20', session=SESSION))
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
    ('manifest.json', {'schema': 'campaign-run/18'}),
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
    userdir = tmp_path / 'user'
    userdir.mkdir()
    put(run / 'manifest.json', dict(
        schema='campaign-run/20', session=SESSION, source_commit='f' * 40, target=dict(userdir=str(userdir)),
        lineage=dict(key=lineage.key, claim_id=CLAIM,
        config_sha256=config_sha256, parent_checkpoint_sha256=None),
    ))
    digest = file_sha256(run / 'manifest.json')
    lineage.launch_start_two_phase(run, session=SESSION, claim_id=CLAIM, manifest_sha256=digest,
                                   viewer_port=None, source_commit='f' * 40)
    return lineage, run


def terminal(run, outcome):
    manifest_sha256 = file_sha256(run / 'manifest.json')
    put(run / 'watch-terminal.json', dict(
        schema=WATCH_TERMINAL_SCHEMA, session=SESSION, claim_id=CLAIM, manifest_sha256=manifest_sha256,
        outcome=outcome, ended_at=10.0, receipt_sha256=None, receipt_ref=None,
        pause_requested=outcome == 'paused', reason=None,
    ))


def test_resume_freezes_binding_only_after_verified_advance(tmp_path, launched):
    lineage, run = launched
    sealed_with_driver(run)
    with pytest.raises(ValueError, match='launch claim'):
        resume.prepare_resume(run, root=tmp_path)
    resume.advance_deferred_cli(run, root=tmp_path)
    head, _ = lineage.read()
    binding = resume.prepare_resume(run, root=tmp_path)
    assert binding == dict(key=lineage.key, config_sha256=head['config_sha256'],
                           parent_checkpoint_sha256=head['checkpoint_sha256'], claim_id=binding['claim_id'])
    assert binding['claim_id'] != CLAIM
    assert lineage.read()[0] == head

    successor = run.with_name('stale')
    put(successor / 'manifest.json', dict(schema='campaign-run/20', session='a1' * 16, source_commit='f' * 40,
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


#: The #1170 Session 1 tail: operation 69, actor-2's Quit, has no receipt after the game exited 0.
QUIT_TAIL = dict(actor_id='actor-2', op_seq=69, operation='9' * 32)


#: The tail's final `computer-operation/3` record when native EOF cut off its one unreceipted request:
#: the single Quit key (delivery unresolved) or the post-input observation after full delivery.
EOF_FINALS = dict(
    input=dict(status='unknown', reason=NATIVE_EOF_REASON,
               delivery=dict(actions=1, delivered=0, remaining='unresolved', reason=NATIVE_EOF_REASON),
               observation=dict(status='skipped', reason='Delivery ended before observation')),
    observe=dict(status='completed', reason=f'Basic operations completed; application effect is not certified; '
                                            f'no observation: {NATIVE_EOF_REASON}',
                 delivery=dict(actions=1, delivered=1, remaining='none', reason=None),
                 observation=dict(status='unresolved', reason=NATIVE_EOF_REASON)))


def _write_sealed_clean_store(run: Path, *, settled_through: int, tail: dict | None) -> None:
    """A sealed store settled through its last operation, which is the driver's tail."""
    import shutil
    from harness.computer.store import SessionStore
    for stale in ('session.sqlite3', 'session.sqlite3-wal', 'session.sqlite3-shm', 'store-read.lock', 'store-closing.json'):
        (run / stale).unlink(missing_ok=True)
    shutil.rmtree(run / 'sources', ignore_errors=True)
    store = SessionStore(run, SESSION)
    try:
        db = store.connection
        with db:
            actor = tail['actor_id'] if tail is not None else 'actor-2'
            db.execute("INSERT INTO actors VALUES(?,?,?,'active')", (actor, 2, 'b' * 64))
            for seq in range(1, settled_through + 1):
                identity = tail['operation'] if tail is not None and seq == tail['op_seq'] else f'{seq:032x}'
                db.execute(
                    "INSERT INTO operations(seq,id,actor,kind,created_wall,deadline,input_json,final_json,status,settled) "
                    "VALUES(?,?,?,'observe',1,10,'[]','{\"status\":\"completed\"}','completed',1)",
                    (seq, identity, actor))
            db.execute('UPDATE session_state SET settled_through=?', (settled_through,))
        store.seal_and_close()
    finally:
        store.close()


def _write_sealed_quit_store(run: Path, *, settled_through: int, tail: dict, duplicate_intent: bool = False,
                             request_kind: str = 'input', final: object = 'eof',
                             quit_disposition: str = 'delivered') -> None:
    """`final` replaces the tail's final record (None: the custodian never finalized it);
    `quit_disposition` is the durable receipt of the Quit key an observe cut follows."""
    final = EOF_FINALS[request_kind] if final == 'eof' else final
    import shutil
    from harness.computer.store import SessionStore
    for stale in ('session.sqlite3', 'session.sqlite3-wal', 'session.sqlite3-shm', 'store-read.lock', 'store-closing.json'):
        (run / stale).unlink(missing_ok=True)
    shutil.rmtree(run / 'sources', ignore_errors=True)
    store = SessionStore(run, SESSION)
    try:
        db = store.connection
        with db:
            db.execute("INSERT INTO actors VALUES(?,?,?,'active')", (tail['actor_id'], 2, 'b' * 64))
            for seq in range(1, settled_through + 1):
                db.execute(
                    "INSERT INTO operations(seq,id,actor,kind,created_wall,deadline,input_json,final_json,status,settled) "
                    "VALUES(?,?,?,'observe',1,10,'[]','{\"status\":\"completed\"}','completed',1)",
                    (seq, f'{seq:032x}', tail['actor_id']))
            db.execute(
                "INSERT INTO operations(seq,id,actor,kind,created_wall,deadline,input_json,final_json,status,settled) "
                "VALUES(?,?,?,'input',2,12,?,?,?,0)",
                (tail['op_seq'], tail['operation'], tail['actor_id'], json.dumps([dict(type='key', key='Q', modifiers=[])]),
                 None if final is None else json.dumps(final), 'pending' if final is None else final['status']))
            intent = ("INSERT INTO native_intents(id,operation,op_seq,request_kind,action_index,receipt,source,timing) "
                      "VALUES(?,?,?,?,?,NULL,NULL,'{}')")
            action_index = 0 if request_kind == 'input' else None
            if request_kind == 'observe':
                # The Quit key itself was delivered; native EOF cut off only the observation after it.
                db.execute("INSERT INTO native_intents(id,operation,op_seq,request_kind,action_index,receipt,source,timing) "
                           "VALUES(?,?,?,'input',0,?,NULL,'{}')", ('0' * 32, tail['operation'], tail['op_seq'], json.dumps(
                               dict(schema='computer-receipt/2', id='0' * 32, session=SESSION, frame=None,
                                    disposition=quit_disposition, emitted_events=1, reason='SDL events emitted'))))
            db.execute(intent, ('1' * 32, tail['operation'], tail['op_seq'], request_kind, action_index))
            if duplicate_intent:
                db.execute(intent, ('2' * 32, tail['operation'], tail['op_seq'], request_kind, action_index))
            db.execute('UPDATE session_state SET settled_through=?', (settled_through,))
        store.seal_and_close()
    finally:
        store.close()


def sealed_with_driver(run, outcome='orderly_stop', *, settled_through=69, tail=None, terminal_input=None,
                       driver_changes=None, receipt_changes=None, write_store: bool = True, duplicate_intent: bool = False,
                       request_kind: str = 'input'):
    manifest_sha256 = file_sha256(run / 'manifest.json')
    index = run / 'actors.jsonl'
    index.write_bytes(b'')
    save = run / 'save-manifest.jsonl'
    userdir = resume.target_userdir(read(run / 'manifest.json')['target'])
    save.write_bytes(b''.join(row for _, row in resume.userdir_manifest(userdir)))
    tail = dict(QUIT_TAIL, op_seq=settled_through) if tail is None else tail
    if terminal_input is not None and write_store:
        _write_sealed_quit_store(run, settled_through=settled_through, tail=tail, duplicate_intent=duplicate_intent,
                                 request_kind=request_kind)
    elif write_store:
        _write_sealed_clean_store(run, settled_through=settled_through,
                                  tail=tail if resume.valid_operation_tail(tail) else None)
    put(run / 'driver.json', dict(dict(
        schema=DRIVER_SCHEMA, session=SESSION, outcome=outcome, finish_up=None, actor_count=2,
        last_actor=dict(actor_id='actor-2', ref='actors/actor-2/driver-receipt.json', sha256='d' * 64),
        actor_index_sha256=file_sha256(index), board_tip=None, operation_tail=tail, settled_through=settled_through,
        terminal_unacknowledged_input=terminal_input), **(driver_changes or {})))
    put(run / 'receipt.json', dict(dict(
        schema=RECEIPT_SCHEMA, session=SESSION, manifest_sha256=manifest_sha256, started_at=1.0, ended_at=10.0,
        outcome=outcome, pause=False, spend=None,
        custody=dict(native_absence_verified=True, normal_native_exit_zero=True, deciding_hosts_quiescent=True,
                     input_authority_revoked=True),
        driver_ref=dict(ref='driver.json', sha256=file_sha256(run / 'driver.json'), actor_count=2),
        store_seal=dict(session=SESSION, sealed=True, settled_through=settled_through, wal_bytes=0),
        save_evidence_ref=dict(ref='save-manifest.jsonl', sha256=file_sha256(save))), **(receipt_changes or {})))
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
    assert head['checkpoint']['save_manifest_sha256'] == file_sha256(run / 'save-manifest.jsonl')
    snapshot = lineage.path / 'save-snapshots' / head['checkpoint']['save_manifest_sha256']
    assert snapshot.is_dir() and snapshot.stat().st_mode & 0o777 == 0o700
    assert resume.advance_deferred_cli(run, root=tmp_path) == dict(
        action='already_advanced', checkpoint_sha256=head['checkpoint_sha256'])
    assert lineage.read()[0] == head


@pytest.mark.parametrize('retired', [False, True])
def test_closeout_checkpoint_carries_current_board_commit(tmp_path, launched, retired):
    lineage, run = launched
    item = dict(id='p1', text='Survey the entrance.', status='parked', ready_when='When the light returns',
                abandon_when=None, parked_at_cut=1, progress=dict(decisions=0, rewrites=0, cuts=0), refs=[])
    state = dict(empty_working_state(), cut_count=3, revision=5, next_id=2, items=[item])
    if retired:
        old_item = dict(id='p1', text=item['text'], status='parked', recheck_when=item['ready_when'],
                        stop_when=None, refs=[])
        state = dict(state, schema='player-working-state/2', items=[old_item])
        raw_state = json.dumps(state, separators=(',', ':')).encode()
    else:
        raw_state = serialize_working_state(state)
    state_sha256 = sha256(raw_state).hexdigest()
    commit = dict(session=SESSION, actor='actor-2', ordinal=5, parent_sha256='f' * 64,
                  cause='finish', request_id='request-1', tool_call_id='call-1', state_sha256=state_sha256, state=state)
    source = run / 'working-state-commits' / 'v5.json'
    put(source, commit)
    tip = dict(ordinal=5, commit_sha256=file_sha256(source), state_sha256=state_sha256)
    sealed_with_driver(run, driver_changes=dict(board_tip=tip))

    if retired:
        with pytest.raises(ValueError, match='Invalid working-state commit'):
            resume.advance_deferred_cli(run, root=tmp_path)
        assert lineage.read()[0]['checkpoint'] is None
    else:
        assert resume.advance_deferred_cli(run, root=tmp_path)['action'] == 'advanced'
        head, _ = lineage.read()
        assert head['checkpoint']['board_tip'] == tip
        assert resume.read_lineage_board_commit(lineage, tip) == state
        assert resume.prepare_resume(run, root=tmp_path)['parent_checkpoint_sha256'] == head['checkpoint_sha256']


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


def quit_eof_record(**changes):
    return dict(QUIT_TAIL, request_kind='input', action_index=0, native_exit_zero=True) | changes


@pytest.mark.parametrize('outcome, request_kind', [('orderly_stop', 'input'), ('completed', 'input'),
                                                   ('completed', 'observe')])
def test_terminal_quit_input_lost_to_normal_exit_advances_and_resumes(tmp_path, launched, outcome, request_kind):
    lineage, run = launched
    # Settled through 68 only: the unreceipted Quit (69) is recorded, never settled or replayed. Native EOF cut
    # off either the Quit key itself or the observation after its full delivery; the store says which.
    record = quit_eof_record() if request_kind == 'input' else quit_eof_record(request_kind='observe', action_index=None)
    sealed_with_driver(run, outcome, settled_through=68, tail=QUIT_TAIL, terminal_input=record,
                       request_kind=request_kind)
    assert resume.advance_deferred_cli(run, root=tmp_path)['action'] == 'advanced'
    head, _ = lineage.read()
    assert head['claim'] is None and head['checkpoint']['session'] == SESSION
    binding = resume.prepare_resume(run, root=tmp_path)
    assert binding['parent_checkpoint_sha256'] == head['checkpoint_sha256']

    successor = run.with_name('resumed')
    successor.mkdir()
    mission = b'Continue the survey.\n'
    situation = f'Quit confirmation delivery unknown, operation {QUIT_TAIL["operation"]}.'
    board = serialize_working_state(dict(empty_working_state(), situation=situation))
    (successor / 'prompt.txt').write_bytes(mission)
    (successor / 'working-state.json').write_bytes(board)
    from tools.campaign_player import _actor_opening
    profile = dict(session='a1' * 16, lineage=binding)
    prompt_1 = _actor_prompt(successor, profile, 1)
    prompt_2 = _actor_prompt(successor, profile, 2)
    opening = _actor_opening(profile, 1)
    handoff = _actor_opening(profile, 2, transition='handoff')
    for prompt in (prompt_1, prompt_2):
        assert prompt.encode().startswith(mission)
        assert 'Verified clean Resume.' not in prompt
        assert 'zero pending uncertain operations' not in prompt
    for notice in (opening, handoff):
        assert 'zero pending uncertain operations' in notice
    assert 'Verified clean Resume.' in opening
    assert 'normal native exit zero without a forced signal' in opening
    assert 'save-manifest fingerprint matches' in opening
    assert 'apply only to that closed session. Never replay prior input.' in opening
    assert 'Observe the live screen, reassess active goals, and update the plan with update_plan.' in opening
    assert 'Verified clean Resume.' not in handoff
    assert (successor / 'prompt.txt').read_bytes() == mission
    assert (successor / 'working-state.json').read_bytes() == board


@pytest.mark.parametrize('driver_changes, receipt_changes', [
    (dict(terminal_unacknowledged_input=None), {}),
    (dict(terminal_unacknowledged_input=quit_eof_record(action_index=1)), {}),
    (dict(terminal_unacknowledged_input=quit_eof_record(request_kind='observe', action_index=None)), {}),
    (dict(terminal_unacknowledged_input=quit_eof_record(native_exit_zero=False)), {}),
    (dict(terminal_unacknowledged_input=quit_eof_record(native_exit_zero=1)), {}),
    (dict(terminal_unacknowledged_input=None, operation_tail=None), {}),
    (dict(terminal_unacknowledged_input=quit_eof_record(op_seq=70), operation_tail=dict(QUIT_TAIL, op_seq=70)), {}),
    (dict(last_actor=dict(actor_id='actor-3', ref='actors/actor-3/driver-receipt.json', sha256='d' * 64)), {}),
    ({}, dict(custody=dict(native_absence_verified=True, normal_native_exit_zero=False,
                           deciding_hosts_quiescent=True, input_authority_revoked=True))),
    ({}, dict(save_evidence_ref=None)),
    ({}, dict(pause=True)),
], ids=['unrecorded-gap', 'other-action-ordinal', 'other-request-kind', 'abnormal-exit', 'bool-int-1', 'null-tail-nonzero-watermark',
        'earlier-gap', 'other-actor', 'receipt-abnormal-exit', 'unbound-save', 'receipt-pause'])
def test_advance_and_resume_refuse_an_invalid_terminal_input(tmp_path, launched, driver_changes, receipt_changes):
    lineage, run = launched
    sealed_with_driver(run, settled_through=68, tail=QUIT_TAIL, terminal_input=quit_eof_record(),
                       driver_changes=driver_changes, receipt_changes=receipt_changes)
    with pytest.raises(ValueError, match='operation tail|save manifest|Sealed store does not verify'):
        resume.advance_deferred_cli(run, root=tmp_path)
    assert lineage.read()[0]['claim']['state'] == 'active'


@pytest.mark.parametrize('request_kind, store_changes', [
    # The custodian ended before finalizing: the durable rows describe its crash, never a native EOF cut.
    ('input', dict(final=None)),
    ('observe', dict(final=None)),
    # The final record claims the Quit key delivered; its durable receipt says it was rejected.
    ('observe', dict(quit_disposition='rejected')),
], ids=['unfinished-input', 'unfinished-observe', 'final-disagrees-with-durable-prefix'])
def test_terminal_input_classifier_reads_the_durable_rows(tmp_path, request_kind, store_changes):
    """I2: the EOF classifier derives the tail's delivery from durable native rows and refuses a crash or a
    final record those rows contradict; it never fabricates a receipt or advances the prefix."""
    run = tmp_path / 'run'
    run.mkdir()
    driver = dict(session=SESSION, operation_tail=QUIT_TAIL, last_actor=dict(actor_id=QUIT_TAIL['actor_id']))
    _write_sealed_quit_store(run, settled_through=68, tail=QUIT_TAIL, request_kind=request_kind)
    assert resume.verify_terminal_input_in_store(run, driver, 68) is not None
    _write_sealed_quit_store(run, settled_through=68, tail=QUIT_TAIL, request_kind=request_kind, **store_changes)
    assert resume.verify_terminal_input_in_store(run, driver, 68) is None


def test_advance_and_resume_verify_sealed_store_duplicate_intents_save_manifest_and_closeout_digest(tmp_path, launched):
    lineage, run = launched
    # Missing session.sqlite3 must fail Quit-EOF verification.
    sealed_with_driver(run, settled_through=68, tail=QUIT_TAIL, terminal_input=quit_eof_record(), write_store=False)
    with pytest.raises(ValueError, match='Sealed store'):
        resume.advance_deferred_cli(run, root=tmp_path)
    # Two unreceipted native intents on the tail operation must fail the single-intent rule.
    sealed_with_driver(run, settled_through=68, tail=QUIT_TAIL, terminal_input=quit_eof_record(), duplicate_intent=True)
    with pytest.raises(ValueError, match='Sealed store'):
        resume.advance_deferred_cli(run, root=tmp_path)
    # Retired store user_version, missing schema tables, or mismatched native_intents.operation must fail closed
    # after closing the SQLite connection (so `sealed()` actually executes the guards instead of failing on WAL).
    from contextlib import closing
    import sqlite3
    sealed_with_driver(run, settled_through=68, tail=QUIT_TAIL, terminal_input=quit_eof_record())
    with closing(sqlite3.connect(run / 'session.sqlite3')) as db:
        with db:
            db.execute('UPDATE native_intents SET operation=? WHERE op_seq=?', (f'{68:032x}', QUIT_TAIL['op_seq']))
    with pytest.raises(ValueError, match='Sealed store'):
        resume.advance_deferred_cli(run, root=tmp_path)
    sealed_with_driver(run, settled_through=68, tail=QUIT_TAIL, terminal_input=quit_eof_record())
    with closing(sqlite3.connect(run / 'session.sqlite3')) as db:
        with db:
            db.execute('PRAGMA user_version = 1')
    with pytest.raises(ValueError, match='Sealed store'):
        resume.advance_deferred_cli(run, root=tmp_path)
    sealed_with_driver(run, settled_through=68, tail=QUIT_TAIL, terminal_input=quit_eof_record())
    with closing(sqlite3.connect(run / 'session.sqlite3')) as db:
        with db:
            db.execute('DROP TABLE native_intents')
    with pytest.raises(ValueError, match='Sealed store'):
        resume.advance_deferred_cli(run, root=tmp_path)
    # Boolean op_seq=True (Python True == 1) must be rejected by settled_closeout.
    tail_one = dict(QUIT_TAIL, op_seq=1)
    sealed_with_driver(run, settled_through=0, tail=tail_one,
                       terminal_input=quit_eof_record(op_seq=True))
    with pytest.raises(ValueError, match='operation tail'):
        resume.advance_deferred_cli(run, root=tmp_path)
    # Missing save manifest must fail deferred advancement.
    sealed_with_driver(run, settled_through=68, tail=QUIT_TAIL, terminal_input=quit_eof_record())
    (run / 'save-manifest.jsonl').unlink()
    with pytest.raises(ValueError, match='save manifest'):
        resume.advance_deferred_cli(run, root=tmp_path)
    # Valid advance succeeds; tampering watch-terminal.json afterward fails both prepare_resume and advance_deferred_cli.
    sealed_with_driver(run, settled_through=68, tail=QUIT_TAIL, terminal_input=quit_eof_record())
    resume.advance_deferred_cli(run, root=tmp_path)
    put(run / 'watch-terminal.json', read(run / 'watch-terminal.json') | dict(ended_at=99.0))
    with pytest.raises(ValueError, match='checkpoint'):
        resume.prepare_resume(run, root=tmp_path)
    with pytest.raises(ValueError, match='checkpoint'):
        resume.advance_deferred_cli(run, root=tmp_path)


@pytest.mark.parametrize('case', [
    'null-actor', 'list-operation', 'bool-seq', 'extra-seal-field', 'open-seal', 'seal-session',
    'store-tail-id', 'store-extra-operation', 'store-settled', 'store-missing',
])
def test_clean_closeout_validates_nested_records_and_compares_the_sealed_store(tmp_path, launched, case):
    """The clean path (no terminal unacknowledged input) applies closed nested validation and the store check."""
    _, run = launched
    tail = dict(QUIT_TAIL, op_seq=69)
    driver_changes, receipt_changes = {}, {}
    if case == 'null-actor':
        driver_changes = dict(operation_tail=dict(tail, actor_id=None))
    elif case == 'list-operation':
        driver_changes = dict(operation_tail=dict(tail, operation=['9' * 32]))
    elif case == 'bool-seq':
        driver_changes = dict(operation_tail=dict(tail, op_seq=True), settled_through=True)
    elif case == 'extra-seal-field':
        receipt_changes = dict(store_seal=dict(session=SESSION, sealed=True, settled_through=69, wal_bytes=0, extra=1))
    elif case == 'open-seal':
        receipt_changes = dict(store_seal=dict(session=SESSION, sealed=True, settled_through=69, wal_bytes=4096))
    elif case == 'seal-session':
        receipt_changes = dict(store_seal=dict(session='e' * 32, sealed=True, settled_through=69, wal_bytes=0))
    sealed_with_driver(run, settled_through=69, tail=tail, driver_changes=driver_changes,
                       receipt_changes=receipt_changes)
    from contextlib import closing
    import sqlite3
    if case.startswith('store-') and case != 'store-missing':
        with closing(sqlite3.connect(run / 'session.sqlite3')) as db, db:
            if case == 'store-tail-id':
                db.execute('UPDATE operations SET id=? WHERE seq=69', ('8' * 32,))
            elif case == 'store-extra-operation':
                db.execute("INSERT INTO operations(seq,id,actor,kind,created_wall,deadline,input_json,status,settled) "
                           "VALUES(70,?,'actor-2','input',1,10,'[]','pending',0)", ('7' * 32,))
            else:
                db.execute('UPDATE session_state SET settled_through=68')
    elif case == 'store-missing':
        (run / 'session.sqlite3').unlink()
    receipt = read(run / 'receipt.json')
    with pytest.raises(ValueError, match='operation tail|Sealed store'):
        resume.read_closeout_driver(run, receipt, expected_outcome='orderly_stop', verify_save=True)
    with pytest.raises(ValueError, match='operation tail|Sealed store'):
        resume.advance_deferred_cli(run, root=tmp_path)


def test_clean_closeout_accepts_the_matching_sealed_store(tmp_path, launched):
    _, run = launched
    sealed_with_driver(run, settled_through=69, tail=dict(QUIT_TAIL, op_seq=69))
    driver = resume.read_closeout_driver(run, read(run / 'receipt.json'), expected_outcome='orderly_stop',
                                         verify_save=True)
    assert driver['operation_tail'] == dict(QUIT_TAIL, op_seq=69)


@pytest.mark.parametrize('mutate', [
    lambda r: dict(r, custody=None),
    lambda r: dict(r, pause=True),
    lambda r: dict(r, driver_ref=dict(r['driver_ref'], actor_count=True)),
    lambda r: dict(r, driver_ref=dict(r['driver_ref'], extra='bad')),
])
def test_clean_closeout_refuses_invalid_custody_pause_or_driver_ref(tmp_path, launched, mutate):
    """R2 #1342 I4: ordinary clean closeout enforces custody, pause=False, and closed integer driver_ref."""
    _, run = launched
    sealed_with_driver(run, settled_through=69, tail=dict(QUIT_TAIL, op_seq=69))
    receipt = mutate(read(run / 'receipt.json'))
    with pytest.raises(ValueError, match='driver record|settled|tail'):
        resume.read_closeout_driver(run, receipt, expected_outcome='orderly_stop', verify_save=True)


def test_resume_refuses_a_driver_tampered_after_advancement(tmp_path, launched):
    lineage, run = launched
    sealed_with_driver(run, settled_through=68, tail=QUIT_TAIL, terminal_input=quit_eof_record())
    resume.advance_deferred_cli(run, root=tmp_path)
    driver = read(run / 'driver.json')
    put(run / 'driver.json', dict(driver, terminal_unacknowledged_input=quit_eof_record(reason='forged')))
    with pytest.raises(ValueError, match='does not match the verified receipt'):
        resume.prepare_resume(run, root=tmp_path)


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
        schema='campaign-run/20', session=SESSION, source_commit='f' * 40, lineage=dict(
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


@pytest.fixture
def aborted_successor(tmp_path, launched):
    lineage, parent_run = launched
    userdir = tmp_path / 'user'
    (userdir / 'save').mkdir()
    (userdir / 'save/parent').write_bytes(b'verified clean save')
    (userdir / 'empty').mkdir()
    sealed_with_driver(parent_run)
    resume.advance_deferred_cli(parent_run, root=tmp_path)
    binding = resume.prepare_resume(parent_run, root=tmp_path)
    run = parent_run.with_name('aborted')
    session = 'ed' * 16
    with socket.socket() as gateway:
        gateway.bind(('127.0.0.1', 0))
        port = gateway.getsockname()[1]
    put(run / 'manifest.json', dict(schema=resume.MANIFEST_SCHEMA, session=session, source_commit='f' * 40,
                                    target=dict(userdir=str(userdir)), port=port, lineage=binding))
    digest = file_sha256(run / 'manifest.json')
    lineage.launch_start_two_phase(run, session=session, claim_id=binding['claim_id'], manifest_sha256=digest,
                                   viewer_port=None, source_commit='f' * 40)
    (run / 'actors/actor-1').mkdir(parents=True)
    (userdir / 'save/parent').write_bytes(b'mutated after failed input')
    (run / 'save-manifest.jsonl').write_bytes(b''.join(row for _, row in resume.userdir_manifest(userdir)))
    aborted_sha = file_sha256(run / 'save-manifest.jsonl')
    put(run / 'receipt.json', dict(schema=RECEIPT_SCHEMA, session=session, manifest_sha256=digest,
                                  started_at=1.0, ended_at=10.0, outcome='incomplete', pause=False,
                                  driver_ref=None, store_seal=None, spend=None,
                                  save_evidence_ref=dict(ref='save-manifest.jsonl', sha256=aborted_sha),
                                  custody=dict(native_absence_verified=True, input_authority_revoked=True,
                                               deciding_hosts_quiescent=True)))
    stage = run / 'bridge-stage-0.log'
    auto_pause_id = 'e' * 32
    write_stage_segment(stage, dict(ev='segment', sequence=0, dropped=0),
                        dict(ev='claim', id=auto_pause_id, kind='pause', rem_ms=5000, cont_ms=15000, mono_ms=1, wall_ms=1),
                        dict(ev='shutdown', session=session, takeover=0, gen=0, dropped=0, mono_ms=1, wall_ms=2))
    (run / 'bridge-stage-1.log').touch()
    put(run / 'native-diagnostics.json', dict(schema='native-diagnostics/2', session=session,
        first_fence=dict(cause='receipt_timeout', reason='Native delivery unresolved; original collection only',
                         requested_wall=1700000000.0, requested_monotonic=10.0),
        automatic_fence_pause_id=auto_pause_id,
        native_cleanup=dict(native_returncode=0, native_signals=['SIGTERM'],
                            normal_exit_zero_before_forced_signal=False,
                            process_absent=True, group_absent=True,
                            channel_cleanup_error=None, before_unlock_error=None),
        native_takeover_free_through_exit=True,
        aborted_userdir_sha256=aborted_sha))
    put(run / 'watch-terminal.json', dict(schema=WATCH_TERMINAL_SCHEMA, session=session, claim_id=binding['claim_id'],
        manifest_sha256=digest, outcome='failed_post_actor', ended_at=10.0, pause_requested=False,
        receipt_sha256=file_sha256(run / 'receipt.json'), receipt_ref='receipt.json', reason='Fixture failure'))
    return lineage, parent_run, run, userdir


@pytest.mark.parametrize('cut', [None, 'after_archive', 'after_record'])
def test_recover_aborted_restores_parent_and_preserves_evidence(tmp_path, aborted_successor, monkeypatch, cut):
    lineage, parent_run, run, userdir = aborted_successor
    head, _ = lineage.read()
    claim = head['claim']
    archive = lineage.path / 'aborted-userdirs' / claim['session']
    path = lineage.path / 'recoveries' / f'{claim["claim_id"]}.json'
    evidence = {item.name: item.read_bytes() for item in run.iterdir() if item.is_file()}
    if cut is not None:
        with monkeypatch.context() as patch:
            if cut == 'after_archive':
                real_rename = Path.rename

                def fail_restore(source, target):
                    if target == userdir:
                        raise OSError('injected recovery crash')
                    return real_rename(source, target)

                patch.setattr(Path, 'rename', fail_restore)
            else:
                def fail_head(*_):
                    raise OSError('injected recovery crash')

                patch.setattr(lineage_head.Lineage, '_write_head', fail_head)
            with pytest.raises(OSError, match='injected recovery crash'):
                resume.recover_aborted_cli(run, 'Discard aborted changes', root=tmp_path)
            assert lineage.read()[0] == head
            assert (archive / 'save/parent').read_bytes() == b'mutated after failed input'
        if cut == 'after_record':
            with pytest.raises(ValueError, match='record differs'):
                resume.recover_aborted_cli(run, 'Different reason', root=tmp_path)

    result = resume.recover_aborted_cli(run, 'Discard aborted changes', root=tmp_path)
    assert result == dict(action='recovered_aborted', **read(path))
    assert result['schema'] == LINEAGE_RECOVERY and result['checkpoint_sha256'] == head['checkpoint_sha256']
    assert (userdir / 'save/parent').read_bytes() == b'verified clean save'
    assert (userdir / 'empty').is_dir()
    assert (archive / 'save/parent').read_bytes() == b'mutated after failed input'
    assert lineage.read()[0] == dict(head, claim=None)
    assert {item.name: item.read_bytes() for item in run.iterdir() if item.is_file()} == evidence
    assert resume.prepare_resume(parent_run, root=tmp_path)['parent_checkpoint_sha256'] == head['checkpoint_sha256']
    with pytest.raises(ValueError, match='requires a claim'):
        resume.recover_aborted_cli(run, 'Discard aborted changes', root=tmp_path)


@pytest.mark.parametrize('fault', ['missing-snapshot', 'changed-snapshot', 'pause-marker', 'pause-receipt',
                                   'native-pause', 'takeover-receipt', 'late-takeover', 'diagnostics-symlink',
                                   'custody', 'supervisor', 'native-live',
                                   'watch-start', 'wrong-device', 'gateway-open', 'lock-overlap'])
def test_recover_aborted_refuses_unverified_state(tmp_path, aborted_successor, monkeypatch, fault):
    lineage, _, run, userdir = aborted_successor
    head, _ = lineage.read()
    snapshot = lineage.path / 'save-snapshots' / head['checkpoint']['save_manifest_sha256']
    diagnostics = run / 'native-diagnostics.json'
    if fault == 'missing-snapshot':
        snapshot.rename(snapshot.with_name('unavailable'))
    elif fault == 'changed-snapshot':
        (snapshot / 'save/parent').write_bytes(b'invalid snapshot')
    elif fault == 'pause-marker':
        (run / 'pause-requested.json').touch()
    elif fault in ('pause-receipt', 'custody'):
        path = run / 'receipt.json'
        receipt = read(path)
        if fault == 'pause-receipt':
            receipt['pause'] = True
        else:
            receipt['custody']['deciding_hosts_quiescent'] = False
        put(path, receipt)
        terminal_path = run / 'watch-terminal.json'
        put(terminal_path, read(terminal_path) | dict(receipt_sha256=file_sha256(path)))
    elif fault == 'native-pause':
        put(diagnostics, read(diagnostics) | dict(first_fence=dict(cause='native_pause')))
    elif fault == 'takeover-receipt':
        put(diagnostics, read(diagnostics) | dict(
            first_fence=dict(cause='native_receipt_stop', reason='Physical input takeover')))
    elif fault == 'late-takeover':
        put(diagnostics, read(diagnostics) | dict(
            first_fence=dict(cause='receipt_timeout', reason='Receipt timeout', native_takeover_observed=True)))
    elif fault == 'diagnostics-symlink':
        diagnostics.rename(run / 'diagnostics-copy.json')
        diagnostics.symlink_to('diagnostics-copy.json')
    elif fault == 'supervisor':
        monkeypatch.setattr(lineage_head, 'supervisor_live', lambda _: True)
    elif fault == 'native-live':
        put(run / 'native-process.json', dict(schema='computer-process/1', session=head['claim']['session'], pgid=42))
        monkeypatch.setattr(lineage_head, 'group_alive', lambda pgid: pgid == 42)
    elif fault == 'gateway-open':
        monkeypatch.setattr(resume, '_port_listening', lambda port: port == read(run / 'manifest.json')['port'])
    elif fault == 'lock-overlap':
        monkeypatch.setattr(resume, 'target_userdir', lambda _: lineage_head.game_lock_path(lineage.runtime).parent)
    elif fault == 'wrong-device':
        class OtherDevice:
            st_dev = -1

        real_stat = Path.stat
        def stat(path, **kwargs):
            if path == lineage.path / 'aborted-userdirs' and not kwargs:
                return OtherDevice()
            return real_stat(path, **kwargs)

        monkeypatch.setattr(Path, 'stat', stat)
    else:
        (run / 'watch-start.json').unlink()
    with pytest.raises((ValueError, FileNotFoundError)):
        resume.recover_aborted_cli(run, 'Keep verified continuity', root=tmp_path)
    assert lineage.read()[0] == head
    assert (userdir / 'save/parent').read_bytes() == b'mutated after failed input'
    assert not (lineage.path / 'aborted-userdirs' / head['claim']['session']).exists()


@pytest.mark.parametrize('fault', ['missing-flag', 'null-flag', 'false-flag', 'missing-shutdown',
                                   'wrong-session', 'takeover', 'wrong-pause-id', 'bad-cleanup',
                                   'null-returncode', 'dict-signals', 'str-normal-exit',
                                   'inconsistent-normal-exit', 'list-fence-cause', 'huge-fence-timestamp',
                                   'channel-cleanup-error', 'missing-fence-timestamps', 'unknown-fence'])
def test_receipt_timeout_requires_positive_session_bound_shutdown(tmp_path, aborted_successor, fault):
    lineage, _, run, userdir = aborted_successor
    path = run / 'native-diagnostics.json'
    diagnostics = read(path)
    stage = run / 'bridge-stage-0.log'
    header, *middle, shutdown = stage.read_text().splitlines(keepends=True)
    if fault == 'missing-flag':
        diagnostics.pop('native_takeover_free_through_exit')
    elif fault in ('null-flag', 'false-flag'):
        diagnostics['native_takeover_free_through_exit'] = None if fault == 'null-flag' else False
    elif fault == 'missing-shutdown':
        stage.write_text(header + ''.join(middle))
    elif fault == 'wrong-session':
        stage.write_text(header + ''.join(middle) + shutdown.replace(diagnostics['session'], 'ab' * 16))
    elif fault == 'takeover':
        stage.write_text(header + ''.join(middle) + 'enactive-bridge-stage '
                         '{"ev":"takeover","id":null,"gen":1,"cause":"drag","mono_ms":1,"wall_ms":2}\n'
                         + shutdown)
    elif fault == 'wrong-pause-id':
        diagnostics['automatic_fence_pause_id'] = 'f' * 32
    elif fault == 'bad-cleanup':
        diagnostics['native_cleanup']['process_absent'] = False
    elif fault == 'null-returncode':
        diagnostics['native_cleanup']['native_returncode'] = None
    elif fault == 'dict-signals':
        diagnostics['native_cleanup']['native_signals'] = {'bad': True}
    elif fault == 'str-normal-exit':
        diagnostics['native_cleanup']['normal_exit_zero_before_forced_signal'] = 'yes'
    elif fault == 'inconsistent-normal-exit':
        diagnostics['native_cleanup']['native_returncode'] = -15
        diagnostics['native_cleanup']['normal_exit_zero_before_forced_signal'] = True
    elif fault == 'list-fence-cause':
        diagnostics['first_fence']['cause'] = ['fault']
    elif fault == 'huge-fence-timestamp':
        diagnostics['first_fence']['requested_wall'] = 10**400
    elif fault == 'channel-cleanup-error':
        diagnostics['native_cleanup']['channel_cleanup_error'] = 'OSError'
    elif fault == 'missing-fence-timestamps':
        diagnostics['first_fence'].pop('requested_wall')
    else:
        diagnostics['first_fence']['cause'] = 'other'
        diagnostics['automatic_fence_pause_id'] = None
    put(path, diagnostics)
    head, _ = lineage.read()
    with pytest.raises(ValueError, match='positive native shutdown proof|Invalid closed lineage fields'):
        resume.recover_aborted_cli(run, 'Keep verified continuity', root=tmp_path)
    assert lineage.read()[0] == head
    assert (userdir / 'save/parent').read_bytes() == b'mutated after failed input'
    assert not (lineage.path / 'aborted-userdirs').exists()


def test_recover_aborted_refuses_userdir_changed_after_closeout(tmp_path, aborted_successor):
    lineage, _, run, userdir = aborted_successor
    head, _ = lineage.read()
    switched_world = userdir / 'save/other-world'
    switched_world.write_bytes(b'operator save')
    with pytest.raises(ValueError, match='userdir differs from save manifest'):
        resume.recover_aborted_cli(run, 'Keep verified continuity', root=tmp_path)
    assert switched_world.read_bytes() == b'operator save'
    assert (userdir / 'save/parent').read_bytes() == b'mutated after failed input'
    assert not (lineage.path / 'aborted-userdirs' / head['claim']['session']).exists()
    assert lineage.read()[0] == head


def test_empty_directories_change_digest_and_survive_restore(tmp_path):
    userdir = tmp_path / 'user'
    userdir.mkdir()
    baseline = resume.userdir_digest(userdir)
    (userdir / 'empty').mkdir()
    digest = resume.userdir_digest(userdir)
    assert baseline != digest
    assert list(resume.userdir_manifest(userdir)) == [
        (dict(schema='save-manifest/2'), b'{"schema":"save-manifest/2"}\n'),
        (dict(kind='dir', path='empty'), b'{"kind":"dir","path":"empty"}\n')]
    with resume.staged_userdir(userdir, tmp_path / 'restore', digest) as restored:
        assert (restored / 'empty').is_dir()
        resume.verify_userdir_digest(restored, digest)
        (restored / 'empty').rmdir()
        with pytest.raises(ValueError, match='differs from save manifest'):
            resume.verify_userdir_digest(restored, digest)


@pytest.mark.parametrize('damage', ['missing', 'extra-directory'])
def test_prepare_resume_requires_verified_snapshot(tmp_path, launched, damage):
    lineage, run = launched
    sealed_with_driver(run)
    resume.advance_deferred_cli(run, root=tmp_path)
    checkpoint = lineage.read()[0]['checkpoint']
    snapshot = lineage.path / 'save-snapshots' / checkpoint['save_manifest_sha256']
    if damage == 'missing':
        snapshot.rmdir()
        error, pattern = FileNotFoundError, 'save-snapshots'
    else:
        (snapshot / 'extra').mkdir()
        error, pattern = ValueError, 'differs from save manifest'
    with pytest.raises(error, match=pattern):
        resume.prepare_resume(run, root=tmp_path)


def test_deferred_advance_refuses_live_save_drift(tmp_path, launched):
    lineage, run = launched
    sealed_with_driver(run)
    (tmp_path / 'user/save').write_bytes(b'out-of-band change')
    with pytest.raises(ValueError, match='differs from save manifest'):
        resume.advance_deferred_cli(run, root=tmp_path)
    assert lineage.read()[0]['claim']['state'] == 'active'
    assert not (lineage.path / 'save-snapshots').exists()


def test_verify_save_manifest_rejects_retired_file_only_inventory(tmp_path, launched):
    lineage, run = launched
    sealed_with_driver(run)
    save = run / 'save-manifest.jsonl'
    legacy_row = json.dumps({'path': 'save/parent', 'sha256': 'a' * 64, 'size': 1}, sort_keys=True) + '\n'
    save.write_text(legacy_row, encoding='utf-8')
    receipt = read(run / 'receipt.json')
    receipt['save_evidence_ref'] = dict(ref='save-manifest.jsonl', sha256=file_sha256(save))
    put(run / 'receipt.json', receipt)
    with pytest.raises(ValueError, match='save-manifest/2'):
        resume.read_closeout_driver(run, receipt, expected_outcome='orderly_stop', verify_save=True)


def test_backslash_in_posix_filename_captures_and_verifies_cleanly(tmp_path, launched):
    lineage, run = launched
    userdir = tmp_path / 'user'
    (userdir / 'save').mkdir(exist_ok=True)
    (userdir / 'save' / 'world\\notes').write_bytes(b'valid posix name')
    sealed_with_driver(run)
    receipt = read(run / 'receipt.json')
    resume.read_closeout_driver(run, receipt, expected_outcome='orderly_stop', verify_save=True)
    from tools import campaign_supervision
    class FakeChild:
        returncode = 0
    assert campaign_supervision._planned(receipt, FakeChild(), run) is True
    # Retired file-only inventory is rejected by _planned before terminal publication.
    save = run / 'save-manifest.jsonl'
    save.write_text(json.dumps({'path': 'save/world\\notes', 'sha256': 'a' * 64, 'size': 1}, sort_keys=True) + '\n')
    receipt['save_evidence_ref'] = dict(ref='save-manifest.jsonl', sha256=file_sha256(save))
    assert campaign_supervision._planned(receipt, FakeChild(), run) is False


@pytest.mark.parametrize('mode', [
    'clean', 'userdir-drift', 'missing-save-manifest', 'preexisting-archive', 'operator-restore',
    'operator-restore-same-bytes', 'missing-repo', 'hygiene-retag', 'restated-supersession',
    'cross-lineage-world-article', 'editorial-rollback', 'empty-editorial-baseline',
    'pre-admission-newer-version', 'large-delivered-knowledge',
    'torn-gate-journal', 'complete-unsupported-gate-row', 'crash-between-renames-after-curator',
    'curator-done-missing-tag', 'curator-done-operator-restored-aborted',
    'crash-before-curator-done-then-clean-publish', 'crash-after-git-tag-before-editorial-rollback-then-clean-publish',
    'curator-lock-held-through-claim-clear',
    'missing-repo-null-delivered', 'missing-trace-sessions-trailer', 'missing-editorial-history',
    'orphan-baseline-refreshed-after-foreign-commit', 'unpublished-foreign-editorial-does-not-block',
    'retry-after-own-restore', 'two-successive-recoveries', 'stale-index-lock',
])
def test_recover_aborted_rolls_back_aborted_session_curator_publications(tmp_path, mode):
    import shutil
    from harness.curator import gate
    from harness.curator.knowledge import Repository
    from tools.curator_host import live_runner

    runtime = tmp_path / '.runtime'
    knowledge_root = runtime / 'state/knowledge/live'
    repo = Repository(knowledge_root, 'cdda')
    assert repo.ensure() == 'v0'

    def publish(base_version, name, fact_id, text, session_id, session_name, ordinal, parent_name):
        frame = f'{session_id}-1'
        sub = tmp_path / 'submissions' / name
        sub.mkdir(parents=True)
        (sub / 'submission.json').write_text(json.dumps(dict(
            schema='curator-submission/5', base_version=base_version, summary=name,
            changes=[dict(op='add_fact', fact=dict(
                schema='curator-fact/8', record='fact', id=fact_id, statement_kind='observation',
                text=text, scope={}, tags=['world'], links=[],
                citations=[frame], subject='shelter',
            ))],
        )), encoding='utf-8')
        verdict = gate.gate(
            repo, sub, session_id=session_name,
            window_frames={frame: dict(session=session_name, actor='actor-1', step=1, order=[ordinal, 1, 1])},
            coverage=dict(schema='curator-coverage/2', session=session_name, actor='actor-1', last_step=1),
            session_kind='admission',
            session_labels={session_id: dict(
                name=session_name, world='w', lineage='l', parent=parent_name,
                session_ordinal=ordinal, context={},
            )},
        )
        assert verdict['status'] == 'published', verdict
        return verdict['version']

    parent_session = 'a' * 32
    aborted_session = 'ed' * 16
    assert publish('v0', 's01', 'parent-fact', 'Parent clean fact', parent_session, 's01', 1, None) == 'v1'

    curator_cfg_path = tmp_path / 'curator-runner-config.json'
    curator_cfg_path.write_text(json.dumps(dict(
        schema=live_runner.CONFIG_SCHEMA, arm='terra', knowledge_root=str(knowledge_root), binding_id='cdda',
    )), encoding='utf-8')
    curator_sha = file_sha256(curator_cfg_path)
    lineage = lineage_head.Lineage(runtime, 'l-curator')
    config_sha256 = lineage.write_config(dict(
        config('l-curator'),
        world='w', live_knowledge_updates=True,
        curator=dict(config_sha256=curator_sha, drain_seconds=60),
    ))
    userdir = tmp_path / 'user'
    (userdir / 'save').mkdir(parents=True)
    (userdir / 'save/parent').write_bytes(b'clean')
    parent_run = runtime / 'state/computer-sessions/parent'
    parent_run.mkdir(parents=True)
    put(parent_run / 'manifest.json', dict(schema=resume.MANIFEST_SCHEMA, session=parent_session,
        source_commit='f' * 40, target=dict(userdir=str(userdir)), port=9999,
        labels=dict(world='w', lineage='l'),
        lineage=dict(key='l-curator', config_sha256=config_sha256,
                     parent_checkpoint_sha256=None, claim_id=CLAIM)))
    lineage.launch_start_two_phase(parent_run, session=parent_session, claim_id=CLAIM,
                                   manifest_sha256=file_sha256(parent_run / 'manifest.json'),
                                   viewer_port=None, source_commit='f' * 40)
    sealed_with_driver(parent_run)
    resume.advance_deferred_cli(parent_run, root=tmp_path)
    binding = resume.prepare_resume(parent_run, root=tmp_path)

    run = parent_run.with_name('aborted')
    run.mkdir()
    (run / 'curator-runner-config.json').write_bytes(curator_cfg_path.read_bytes())
    delivered = dict(
        schema='delivered-knowledge/7', version='v1', commit=repo.tag_commit('v1'),
        repository_id='0' * 40,
        coverage=dict(schema='curator-coverage/2', session='s01', actor='actor-1', last_step=1),
        facts=[], articles=[], frame_clocks={},
        history=dict(replaced={}, ended=[], retracted=[], retirement_evidence_candidates={}),
        archive=dict(records=[]),
    )
    if mode == 'large-delivered-knowledge':
        # Pad valid JSON past 1 MiB to match real large delivered-knowledge/7 exports.
        (run / 'delivered-knowledge.json').write_text(
            json.dumps(delivered) + (' ' * (1_150_000)) + '\n', encoding='utf-8',
        )
    else:
        put(run / 'delivered-knowledge.json', delivered)
    with socket.socket() as gw:
        gw.bind(('127.0.0.1', 0))
        port = gw.getsockname()[1]
    put(run / 'manifest.json', dict(schema=resume.MANIFEST_SCHEMA, session=aborted_session,
        source_commit='f' * 40, target=dict(userdir=str(userdir)), port=port,
        labels=dict(world='w', lineage='l'),
        files={'delivered-knowledge.json': file_sha256(run / 'delivered-knowledge.json')},
        lineage=binding))
    digest = file_sha256(run / 'manifest.json')
    lineage.launch_start_two_phase(run, session=aborted_session, claim_id=binding['claim_id'],
                                   manifest_sha256=digest, viewer_port=None, source_commit='f' * 40)
    (run / 'actors/actor-1').mkdir(parents=True)
    (userdir / 'save/parent').write_bytes(b'aborted-autosave')
    (run / 'save-manifest.jsonl').write_bytes(b''.join(row for _, row in resume.userdir_manifest(userdir)))
    aborted_sha = file_sha256(run / 'save-manifest.jsonl')
    # Aborted admission publishes a world-scoped fact at v2.
    assert publish('v1', 's02', 'aborted-fact', 'Abandoned world fact', aborted_session, 's02', 2, 's01') == 'v2'
    assert [r['id'] for r in repo.records('v2')] == ['parent-fact', 'aborted-fact']

    put(run / 'receipt.json', dict(schema=RECEIPT_SCHEMA, session=aborted_session, manifest_sha256=digest,
                                  started_at=1.0, ended_at=20.0, outcome='incomplete', pause=False,
                                  driver_ref=None, store_seal=None, spend=None,
                                  save_evidence_ref=dict(ref='save-manifest.jsonl', sha256=aborted_sha),
                                  custody=dict(native_absence_verified=True, input_authority_revoked=True,
                                               deciding_hosts_quiescent=True)))
    auto_pause_id = 'e' * 32
    write_stage_segment(run / 'bridge-stage-0.log', dict(ev='segment', sequence=0, dropped=0),
                        dict(ev='claim', id=auto_pause_id, kind='pause', rem_ms=5000, cont_ms=15000, mono_ms=1, wall_ms=1),
                        dict(ev='shutdown', session=aborted_session, takeover=0, gen=0, dropped=0, mono_ms=1, wall_ms=2))
    (run / 'bridge-stage-1.log').touch()
    put(run / 'native-diagnostics.json', dict(schema='native-diagnostics/2', session=aborted_session,
        first_fence=dict(cause='receipt_timeout', reason='Native delivery unresolved; original collection only',
                         requested_wall=1700000000.0, requested_monotonic=10.0),
        automatic_fence_pause_id=auto_pause_id,
        native_cleanup=dict(native_returncode=0, native_signals=['SIGTERM'],
                            normal_exit_zero_before_forced_signal=False,
                            process_absent=True, group_absent=True,
                            channel_cleanup_error=None, before_unlock_error=None),
        native_takeover_free_through_exit=True, aborted_userdir_sha256=aborted_sha))
    put(run / 'watch-terminal.json', dict(schema='campaign-watch-terminal/5', session=aborted_session,
        claim_id=binding['claim_id'], manifest_sha256=digest, outcome='failed_post_actor', ended_at=20.0,
        receipt_sha256=file_sha256(run / 'receipt.json'), receipt_ref='receipt.json',
        pause_requested=False, reason='native timeout'))

    if mode == 'userdir-drift':
        (userdir / 'save/drift').write_bytes(b'out-of-band')
        with pytest.raises(ValueError, match='differs from save manifest'):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        # Refused recovery must not mutate the curator repository.
        assert repo.published() == 'v2'
        return
    if mode == 'missing-save-manifest':
        (run / 'save-manifest.jsonl').unlink()
        with pytest.raises(ValueError, match='Bound save manifest is missing'):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        assert repo.published() == 'v2'
        assert not (lineage.path / 'recoveries' / f'{binding["claim_id"]}.json').exists()
        return
    if mode == 'preexisting-archive':
        # A pre-existing archive without a matching durable recovery intent must be rejected
        # before any curator rollback even if the archive itself matches aborted_sha.
        archive = lineage.path / 'aborted-userdirs' / aborted_session
        shutil.copytree(userdir, archive)
        (userdir / 'save/drift').write_bytes(b'out-of-band')
        with pytest.raises(ValueError, match='Pre-existing aborted userdir archive requires a matching recovery intent'):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        assert repo.published() == 'v2'
        return
    if mode == 'operator-restore':
        assert gate.restore(repo, expected_base='v2', target='v0')['version'] == 'v3'
        with pytest.raises(ValueError, match='intervening restore'):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        assert repo.published() == 'v3'
        return
    if mode == 'operator-restore-same-bytes':
        # Even when an operator restores the exact target bytes (v1 as v3), lack of claim binding must refuse.
        assert gate.restore(repo, expected_base='v2', target='v1')['version'] == 'v3'
        with pytest.raises(ValueError, match='intervening restore'):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        assert repo.published() == 'v3'
        return
    if mode == 'restated-supersession':
        # Aborted admission supersedes a parent fact carrying forward parent citations; recovery must succeed.
        aborted_frame = f'{aborted_session}-1'
        sub = tmp_path / 'submissions' / 'restate-parent'
        sub.mkdir(parents=True)
        (sub / 'submission.json').write_text(json.dumps(dict(
            schema='curator-submission/5', base_version='v2', summary='Restate parent fact in aborted session',
            changes=[dict(op='supersede_fact', ids=['parent-fact'], reason_kind='restated',
                          fact=dict(
                              schema='curator-fact/8', record='fact', id='parent-fact-v2',
                              statement_kind='observation', text='Restated parent clean fact',
                              scope={}, tags=['world'], links=[], citations=[aborted_frame], subject='shelter',
                          ))],
        )), encoding='utf-8')
        sup = gate.gate(
            repo, sub, session_id='s02-sup',
            window_frames={aborted_frame: dict(session='s02', actor='actor-1', step=1, order=[2, 1, 1])},
            coverage=dict(schema='curator-coverage/2', session='s02', actor='actor-1', last_step=1),
            session_kind='admission',
            session_labels={aborted_session: dict(
                name='s02', world='w', lineage='l', parent='s01', session_ordinal=2, context={},
            )},
        )
        assert sup['status'] == 'published' and sup['version'] == 'v3', sup
        result = resume.recover_aborted_cli(run, 'Roll back restated supersession', root=tmp_path)
        assert result['action'] == 'recovered_aborted'
        assert repo.published() == 'v4'
        assert [r['id'] for r in repo.records('v4')] == ['parent-fact']
        return
    if mode == 'stale-index-lock':
        # Simulate a killed Git child leaving .git/index.lock during curator rollback:
        # recovery must preserve the active claim, report a specific stale-lock error, and
        # succeed cleanly once the stale lock file is removed.
        index_lock = repo.path / '.git' / 'index.lock'
        index_lock.write_bytes(b'')
        with pytest.raises(ValueError, match='stale Git index lock'):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        assert lineage.read()[0]['claim'] is not None
        assert repo.published() == 'v2'
        index_lock.unlink()
        result = resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        assert result['action'] == 'recovered_aborted'
        assert lineage.read()[0]['claim'] is None
        assert repo.published() == 'v3'
        return
    if mode == 'cross-lineage-world-article':
        # A world-scoped article published exclusively by the aborted session can cite facts from
        # another lineage in the same world; recovery must still roll it back cleanly.
        aborted_frame = f'{aborted_session}-1'
        other_lineage_session = 'cc' * 16
        other_frame = f'{other_lineage_session}-1'
        sub_other = tmp_path / 'submissions' / 'other-lineage-fact'
        sub_other.mkdir(parents=True)
        (sub_other / 'submission.json').write_text(json.dumps(dict(
            schema='curator-submission/5', base_version='v0', summary='Other lineage world fact',
            changes=[dict(op='add_fact', fact=dict(
                schema='curator-fact/8', record='fact', id='other-lineage-fact', statement_kind='observation',
                text='Fact from sibling lineage in same world', scope={}, tags=['world'], links=[],
                citations=[other_frame], subject='shelter',
            ))],
        )), encoding='utf-8')
        # Set up a mini repo where v1 has sibling lineage fact, v2 has aborted session's world article citing both.
        repo2 = Repository(tmp_path / 'k2', 'cdda')
        assert repo2.ensure() == 'v0'
        v1 = gate.gate(
            repo2, sub_other, session_id='other-lin',
            window_frames={other_frame: dict(session='o01', actor='actor-1', step=1, order=[1, 1, 1])},
            coverage=dict(schema='curator-coverage/2', session='o01', actor='actor-1', last_step=1),
            session_kind='admission',
            session_labels={other_lineage_session: dict(
                name='o01', world='w', lineage='l-other', parent=None, session_ordinal=1, context={},
            )},
        )
        assert v1['status'] == 'published' and v1['version'] == 'v1', v1
        sub_art = tmp_path / 'submissions' / 'cross-lin-article'
        sub_art.mkdir(parents=True)
        (sub_art / 'submission.json').write_text(json.dumps(dict(
            schema='curator-submission/5', base_version='v1', summary='World article citing sibling lineage',
            changes=[
                dict(op='add_fact', fact=dict(
                    schema='curator-fact/8', record='fact', id='aborted-world-fact', statement_kind='observation',
                    text='Aborted world observation', scope={}, tags=['world'], links=[],
                    citations=[aborted_frame], subject='shelter',
                )),
                dict(op='add_article', article=dict(
                    schema='curator-fact/8', record='article', slug='world-notes', title='World Notes',
                    lead='Combined world summary.', scope={}, tags=['world'], links=[],
                    body=[dict(text='Both lineages observed shelter.', facts=['other-lineage-fact', 'aborted-world-fact'])],
                )),
            ],
        )), encoding='utf-8')
        v2 = gate.gate(
            repo2, sub_art, session_id='s02-art',
            window_frames={aborted_frame: dict(session='s02', actor='actor-1', step=1, order=[2, 1, 1])},
            coverage=dict(schema='curator-coverage/2', session='s02', actor='actor-1', last_step=1),
            session_kind='admission',
            session_labels={aborted_session: dict(
                name='s02', world='w', lineage='l', parent=None, session_ordinal=2, context={},
            )},
        )
        assert v2['status'] == 'published' and v2['version'] == 'v2', v2
        verdict = gate.restore_aborted_session(
            repo2, target='v1', session_id=aborted_session, lineage='l', claim_id=binding['claim_id'],
        )
        assert verdict['status'] == 'published' and verdict['version'] == 'v3'
        assert [r['id'] for r in repo2.records('v3')] == ['other-lineage-fact']
        return
    if mode == 'retry-after-own-restore':
        # Simulate an interrupted recovery whose own claim-bound restore already published v3, then retry succeeds.
        first = gate.restore_aborted_session(
            repo, target='v1', session_id=aborted_session, lineage='l', claim_id=binding['claim_id'],
        )
        assert first['status'] == 'published' and first['version'] == 'v3'
        result = resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        assert result['action'] == 'recovered_aborted'
        assert repo.published() == 'v3'
        assert [r['id'] for r in repo.records('v3')] == ['parent-fact']
        assert (userdir / 'save/parent').read_bytes() == b'clean'
        return
    if mode == 'torn-gate-journal':
        # Simulate a crash that leaves a torn partial trailing line in gate.jsonl after tagging v3.
        first = gate.restore_aborted_session(
            repo, target='v1', session_id=aborted_session, lineage='l', claim_id=binding['claim_id'],
        )
        assert first['status'] == 'published' and first['version'] == 'v3'
        journal_path = repo.state / 'gate.jsonl'
        raw = journal_path.read_bytes()
        lines = raw.splitlines(keepends=True)
        journal_path.write_bytes(b''.join(lines[:-1]) + lines[-1][:25])
        result = resume.recover_aborted_cli(run, 'Roll back after torn gate append', root=tmp_path)
        assert result['action'] == 'recovered_aborted'
        assert repo.published() == 'v3'
        assert gate.journal(repo)[-1]['version'] == 'v3'
        assert (userdir / 'save/parent').read_bytes() == b'clean'
        return
    if mode == 'complete-unsupported-gate-row':
        # A complete newline-terminated unsupported record must NEVER be truncated/overwritten by journal repair.
        first = gate.restore_aborted_session(
            repo, target='v1', session_id=aborted_session, lineage='l', claim_id=binding['claim_id'],
        )
        assert first['status'] == 'published' and first['version'] == 'v3'
        journal_path = repo.state / 'gate.jsonl'
        raw = journal_path.read_bytes()
        lines = raw.splitlines(keepends=True)
        unsupported = b'{"schema":"curator-gate/99","unexpected":true}\n'
        journal_path.write_bytes(b''.join(lines[:-1]) + unsupported)
        with pytest.raises(ValueError, match='unsupported active gate journal'):
            resume.recover_aborted_cli(run, 'Roll back must refuse complete unsupported row', root=tmp_path)
        assert journal_path.read_bytes().endswith(unsupported)
        return
    if mode == 'crash-between-renames-after-curator':
        # Crash after curator rollback completes + userdir renamed to archive, then another curator publishes v4
        # before retry; retry must see curator-done marker, preserve v4, restore live userdir, and clear claim.
        orig_restore = lineage_head.Lineage._restore_aborted_userdir
        def crash_after_archive(u, archive, snapshot, save_sha, a_sha, recorded):
            u.rename(archive)
            raise RuntimeError('simulated crash between renames')
        lineage_head.Lineage._restore_aborted_userdir = staticmethod(crash_after_archive)
        try:
            with pytest.raises(RuntimeError, match='simulated crash between renames'):
                resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        finally:
            lineage_head.Lineage._restore_aborted_userdir = staticmethod(orig_restore)
        assert not userdir.exists()
        assert repo.published() == 'v3'
        # Another curator publishes v4 to the shared repository before retry.
        assert publish('v3', 'later-other', 'other-later-fact', 'Later unrelated fact', 'ee' * 16, 'other', 3, None) == 'v4'
        result = resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        assert result['action'] == 'recovered_aborted'
        assert repo.published() == 'v4'
        assert (userdir / 'save/parent').read_bytes() == b'clean'
        return
    if mode == 'curator-done-missing-tag':
        # If a system crash somehow left curator-done.json durable without the Git restore tag,
        # retry must fail closed rather than skipping rollback and clearing the claim.
        import subprocess
        orig_restore = lineage_head.Lineage._restore_aborted_userdir
        def crash_after_archive(u, archive, snapshot, save_sha, a_sha, recorded):
            u.rename(archive)
            raise RuntimeError('simulated crash between renames')
        lineage_head.Lineage._restore_aborted_userdir = staticmethod(crash_after_archive)
        try:
            with pytest.raises(RuntimeError, match='simulated crash between renames'):
                resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        finally:
            lineage_head.Lineage._restore_aborted_userdir = staticmethod(orig_restore)
        subprocess.run(['git', 'tag', '-d', 'v3'], cwd=repo.path, check=True, capture_output=True)
        with pytest.raises(ValueError, match="Curator recovery completion tag 'v3' is missing"):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        assert lineage.read()[0]['claim'] is not None
        return
    if mode == 'curator-done-operator-restored-aborted':
        # If an operator restores aborted v2 as v4 after curator-done.json was written,
        # retry must revalidate the live tip under lock and refuse to clear the claim.
        orig_restore = lineage_head.Lineage._restore_aborted_userdir
        def crash_after_archive(u, archive, snapshot, save_sha, a_sha, recorded):
            u.rename(archive)
            raise RuntimeError('simulated crash between renames')
        lineage_head.Lineage._restore_aborted_userdir = staticmethod(crash_after_archive)
        try:
            with pytest.raises(RuntimeError, match='simulated crash between renames'):
                resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        finally:
            lineage_head.Lineage._restore_aborted_userdir = staticmethod(orig_restore)
        restored = gate.restore(repo, expected_base='v3', target='v2')
        assert restored['status'] == 'rejected'
        # Even if a restore of aborted v2 as v4 is written directly into Git history bypassing gate.restore,
        # retry must revalidate the live tip under lock and refuse to clear the claim.
        v2_files = dict(repo.snapshots()['v2'])
        raw_restore_msg = (
            'Restore v2 as v4\n\noperation: ' + ('c' * 32)
            + '\nbase: v3\nrestored-from: v2\nrestore: {"seq": 99, "wall": 1.0, "target_version": 2}'
        )
        assert repo.commit_snapshot(v2_files, raw_restore_msg) == 'v4'
        with pytest.raises(ValueError, match='Curator recovery invalidated'):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        assert lineage.read()[0]['claim'] is not None
        return
    if mode == 'crash-before-curator-done-then-clean-publish':
        # Crash after curator rollback completes (v3 tagged) but before curator-done.json is written,
        # then another curator publishes clean v4; retry must revalidate v3..v4 cleanly and complete recovery.
        first = gate.restore_aborted_session(
            repo, target='v1', session_id=aborted_session, lineage='l', claim_id=binding['claim_id'],
        )
        assert first['status'] == 'published' and first['version'] == 'v3'
        assert publish('v3', 'later-clean', 'later-clean-fact', 'Clean fact after crash', 'ee' * 16, 'other', 3, None) == 'v4'
        result = resume.recover_aborted_cli(run, 'Retry after pre-marker crash and clean v4', root=tmp_path)
        assert result['action'] == 'recovered_aborted'
        assert repo.published() == 'v4'
        assert lineage.read()[0]['claim'] is None
        assert (userdir / 'save/parent').read_bytes() == b'clean'
        return
    if mode == 'crash-after-git-tag-before-editorial-rollback-then-clean-publish':
        # Parent opens q1; aborted session ages q1 (windows_elapsed) without citing aborted_session directly;
        # recovery publishes Git restore v3 and crashes BEFORE rolling back .editorial/, then a clean v4 publishes.
        # Retry must detect the unrolled editorial commit from aborted_session and refuse to clear the claim.
        from harness.curator import hint_resolutions, session as curator_session
        parent_hint = dict(
            hint_id='5' * 32, kind='question', about=['shelter'], text='Where is clean water?',
            source_ids=[f'{parent_session}-1'],
        )
        q0 = hint_resolutions.read_queue(repo.state)
        r_p, f_p = hint_resolutions.resolve(
            repo, 's01', (parent_hint,), [], {}, [], worlds={'5' * 32: 'w'}, active_world='w',
            session_kind='admission', queue=q0,
        )
        q1, _ = hint_resolutions.advance(
            q0, 's01', 'admission', (parent_hint,), {'5' * 32: 'w'}, {}, r_p, f_p,
            {f'{parent_session}-1'}, active_world='w',
        )
        curator_session._commit_editorial(repo.state, r_p, q1, trace_sessions=(parent_session,))
        q2, _ = hint_resolutions.advance(
            q1, 's02', 'admission', (), {}, hint_resolutions.latest_resolutions(repo.state), [], {},
            set(), active_world='w',
        )
        curator_session._commit_editorial(repo.state, [], q2, trace_sessions=(aborted_session,))
        orig_apply = hint_resolutions.apply_aborted_editorial_rollback
        def crash_editorial(*args, **kwargs):
            raise RuntimeError('simulated crash before editorial rollback')
        hint_resolutions.apply_aborted_editorial_rollback = crash_editorial
        try:
            with pytest.raises(RuntimeError, match='simulated crash before editorial rollback'):
                resume.recover_aborted_cli(run, 'Crash before editorial rollback', root=tmp_path)
        finally:
            hint_resolutions.apply_aborted_editorial_rollback = orig_apply
        assert repo.published() == 'v3'
        # While the interrupted rollback reservation is active, ordinary curator writes are refused
        # so a concurrent publisher cannot advance on top of unrolled editorial state.
        later_sub = tmp_path / 'submissions' / 'later-clean-blocked'
        later_sub.mkdir(parents=True)
        later_sid = 'ee' * 16
        (later_sub / 'submission.json').write_text(json.dumps(dict(
            schema='curator-submission/5', base_version='v3', summary='later-clean-blocked',
            changes=[dict(op='add_fact', fact=dict(
                schema='curator-fact/8', record='fact', id='later-clean-fact', statement_kind='observation',
                text='Blocked while rollback pending', scope={}, tags=['world'], links=[],
                citations=[f'{later_sid}-1'], subject='shelter',
            ))],
        )), encoding='utf-8')
        blocked = gate.gate(
            repo, later_sub, session_id='other',
            window_frames={f'{later_sid}-1': dict(session='other', actor='actor-1', step=1, order=[3, 1, 1])},
            coverage=dict(schema='curator-coverage/2', session='other', actor='actor-1', last_step=1),
            session_kind='admission',
            session_labels={later_sid: dict(name='other', world='w', lineage='l', parent=None, session_ordinal=3, context={})},
        )
        assert blocked['status'] == 'rejected'
        assert any('still in progress' in d for d in blocked['diagnostics'])
        # Retrying recover-aborted finishes the interrupted editorial rollback, clears the reservation,
        # restores the parent snapshot, and clears the lineage claim.
        retried = resume.recover_aborted_cli(run, 'Crash before editorial rollback', root=tmp_path)
        assert retried['action'] == 'recovered_aborted'
        assert lineage.read()[0]['claim'] is None
        assert (userdir / 'save/parent').read_bytes() == b'clean'
        assert not (repo.state / 'recovery-in-progress.json').exists()
        # Ordinary publication succeeds again once rollback completed.
        assert publish('v3', 'later-clean', 'later-clean-fact', 'Clean fact after rollback', later_sid, 'other', 3, None) == 'v4'
        return
    if mode == 'curator-lock-held-through-claim-clear':
        # Verify the curator repository writer lock stays held during userdir restore and claim clearing.
        import fcntl
        lock_observed = []
        orig_restore = lineage_head.Lineage._restore_aborted_userdir
        def check_locked_restore(u, archive, snapshot, save_sha, a_sha, recorded):
            with (repo.state / 'lock').open('a') as probe:
                try:
                    fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    lock_observed.append(False)
                    fcntl.flock(probe, fcntl.LOCK_UN)
                except BlockingIOError:
                    lock_observed.append(True)
            orig_restore(u, archive, snapshot, save_sha, a_sha, recorded)
        lineage_head.Lineage._restore_aborted_userdir = staticmethod(check_locked_restore)
        try:
            result = resume.recover_aborted_cli(run, 'Verify curator lock held through claim clear', root=tmp_path)
        finally:
            lineage_head.Lineage._restore_aborted_userdir = staticmethod(orig_restore)
        assert result['action'] == 'recovered_aborted'
        assert lock_observed == [True]
        assert lineage.read()[0]['claim'] is None
        return
    if mode == 'missing-repo-null-delivered':
        # Even when frozen delivered-knowledge.json has version=None, a configured curator
        # must still have its v0 repository present for recovery.
        from harness.player.knowledge import empty as empty_delivered
        put(run / 'delivered-knowledge.json', empty_delivered())
        manifest_doc = json.loads((run / 'manifest.json').read_text())
        manifest_doc['files']['delivered-knowledge.json'] = file_sha256(run / 'delivered-knowledge.json')
        put(run / 'manifest.json', manifest_doc)
        new_digest = file_sha256(run / 'manifest.json')
        head_doc, _ = lineage.read()
        head_doc['claim']['manifest_sha256'] = new_digest
        lineage._write_head(head_doc)
        receipt_doc = json.loads((run / 'receipt.json').read_text())
        receipt_doc['manifest_sha256'] = new_digest
        put(run / 'receipt.json', receipt_doc)
        term_doc = json.loads((run / 'watch-terminal.json').read_text())
        term_doc['manifest_sha256'] = new_digest
        term_doc['receipt_sha256'] = file_sha256(run / 'receipt.json')
        put(run / 'watch-terminal.json', term_doc)
        start_doc = json.loads((run / 'watch-start.json').read_text())
        start_doc['manifest_sha256'] = new_digest
        put(run / 'watch-start.json', start_doc)
        shutil.rmtree(repo.path)
        with pytest.raises(ValueError, match='Curator repository is missing required v0 tag'):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        return
    if mode == 'missing-trace-sessions-trailer':
        # A non-restore v1+ publication without trace-sessions attribution must fail closed
        # upfront on ensure(), published_history(), and recovery (S-MIGRATION).
        files = repo.snapshots()['v1']
        repo.commit(dict(files), 'Legacy publication without trailer')
        assert 'v3' in repo._tags()
        with pytest.raises(ValueError, match='lacks required trace-sessions attribution'):
            repo.published()
        with pytest.raises(ValueError, match='lacks required trace-sessions attribution'):
            repo.ensure()
        with pytest.raises(ValueError, match='lacks required trace-sessions attribution'):
            gate.published_history(repo)
        with pytest.raises(ValueError, match='lacks required trace-sessions attribution'):
            gate.restore_aborted_session(repo, target='v2', session_id=aborted_session, claim_id=binding['claim_id'])
        return
    if mode == 'orphan-baseline-refreshed-after-foreign-commit':
        # Session A writes an orphan baseline and crashes before publishing; session B commits
        # editorial state; session A retries and publishes. Recovery must preserve B's commit!
        from harness.curator import containers, hint_resolutions, session as curator_session
        b_session = 'bb' * 16
        b_hint = dict(
            hint_id='6' * 32, kind='question', about=['shelter'], text='Question from clean session B?',
            source_ids=[f'{b_session}-1'],
        )
        a_hint = dict(
            hint_id='7' * 32, kind='question', about=['shelter'], text='Question from aborted session A?',
            source_ids=[f'{aborted_session}-1'],
        )
        q0 = hint_resolutions.read_queue(repo.state)
        r_a0, f_a0 = hint_resolutions.resolve(
            repo, 's02', (a_hint,), [], {}, [], worlds={'7' * 32: 'w'}, active_world='w',
            session_kind='admission', queue=q0,
        )
        q_a0, _ = hint_resolutions.advance(
            q0, 's02', 'admission', (a_hint,), {'7' * 32: 'w'}, {}, r_a0, f_a0,
            {f'{aborted_session}-1'}, active_world='w',
        )
        orig_pub = containers.publish_generation
        def fail_publish(staged, current):
            raise OSError('simulated pre-swap crash for session A')
        containers.publish_generation = fail_publish
        try:
            with pytest.raises(OSError, match='simulated pre-swap crash for session A'):
                curator_session._commit_editorial(repo.state, r_a0, q_a0, trace_sessions=(aborted_session,))
        finally:
            containers.publish_generation = orig_pub
        # Now clean session B commits its editorial state before A retries.
        r_b, f_b = hint_resolutions.resolve(
            repo, 's01b', (b_hint,), [], {}, [], worlds={'6' * 32: 'w'}, active_world='w',
            session_kind='admission', queue=q0,
        )
        q_b, _ = hint_resolutions.advance(
            q0, 's01b', 'admission', (b_hint,), {'6' * 32: 'w'}, {}, r_b, f_b,
            {f'{b_session}-1'}, active_world='w',
        )
        curator_session._commit_editorial(repo.state, r_b, q_b, trace_sessions=(b_session,))
        # Session A retries and publishes after B.
        prior_after_b = hint_resolutions.latest_resolutions(repo.state)
        r_a, f_a = hint_resolutions.resolve(
            repo, 's02', (a_hint,), [], prior_after_b, [], worlds={'7' * 32: 'w'}, active_world='w',
            session_kind='admission', queue=q_b,
        )
        q_ba, _ = hint_resolutions.advance(
            q_b, 's02', 'admission', (a_hint,), {'7' * 32: 'w'}, prior_after_b, r_a, f_a,
            {f'{aborted_session}-1'}, active_world='w',
        )
        curator_session._commit_editorial(repo.state, r_a, q_ba, trace_sessions=(aborted_session,))
        assert {row['hint_id'] for row in hint_resolutions.read_queue(repo.state)['open']} == {'6' * 32, '7' * 32}
        result = resume.recover_aborted_cli(run, 'Roll back A while preserving B', root=tmp_path)
        assert result['action'] == 'recovered_aborted'
        assert [row['hint_id'] for row in hint_resolutions.read_queue(repo.state)['open']] == ['6' * 32]
        assert '6' * 32 in hint_resolutions.latest_resolutions(repo.state)
        assert '7' * 32 not in hint_resolutions.latest_resolutions(repo.state)
        return
    if mode == 'missing-editorial-history':
        # A populated .editorial/ generation missing history.json must fail closed (S-MIGRATION).
        from harness.curator import hint_resolutions, session as curator_session
        q0 = hint_resolutions.read_queue(repo.state)
        curator_session._commit_editorial(repo.state, [], q0, trace_sessions=(aborted_session,))
        (repo.state / hint_resolutions.EDITORIAL / hint_resolutions.BASELINE_HISTORY).unlink()
        with pytest.raises(ValueError, match='Unsupported editorial generation: missing history.json'):
            hint_resolutions.read_history(repo.state)
        with pytest.raises(ValueError, match='Unsupported editorial generation: missing history.json'):
            hint_resolutions.read_queue(repo.state)
        with pytest.raises(ValueError, match='Unsupported editorial generation: missing history.json'):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        return
    if mode == 'unpublished-foreign-editorial-does-not-block':
        # If a foreign session fails during _commit_editorial before atomic generation publish,
        # no commit attribution is persisted and aborted-session editorial rollback must succeed.
        from harness.curator import containers, hint_resolutions, session as curator_session
        aborted_hint = dict(
            hint_id='4' * 32, kind='question', about=['shelter'], text='Aborted editorial question?',
            source_ids=[f'{aborted_session}-1'],
        )
        q0 = hint_resolutions.read_queue(repo.state)
        r_aborted, f_aborted = hint_resolutions.resolve(
            repo, 's02', (aborted_hint,), [], {}, [], worlds={'4' * 32: 'w'}, active_world='w',
            session_kind='admission', queue=q0,
        )
        q1, _ = hint_resolutions.advance(
            q0, 's02', 'admission', (aborted_hint,), {'4' * 32: 'w'}, {}, r_aborted, f_aborted,
            {f'{aborted_session}-1'}, active_world='w',
        )
        curator_session._commit_editorial(repo.state, r_aborted, q1, trace_sessions=(aborted_session,))
        orig_pub = containers.publish_generation
        def fail_publish(staged, current):
            raise OSError('injected editorial swap failure')
        containers.publish_generation = fail_publish
        try:
            with pytest.raises(OSError, match='injected editorial swap failure'):
                curator_session._commit_editorial(repo.state, [], q1, trace_sessions=('dd' * 16,))
        finally:
            containers.publish_generation = orig_pub
        result = resume.recover_aborted_cli(run, 'Roll back aborted editorial after failed foreign publish', root=tmp_path)
        assert result['action'] == 'recovered_aborted'
        assert hint_resolutions.read_queue(repo.state)['open'] == []
        return
    if mode == 'editorial-rollback':
        # Parent seeds open question q1; aborted admission resolves q1 against v2 and seeds q2.
        # Recovery must restore .editorial/ so q1 is open again and q2 is removed.
        from harness.curator import hint_resolutions, session as curator_session
        parent_hint = dict(
            hint_id='1' * 32, kind='question', about=['shelter'], text='Where is clean water?',
            source_ids=[f'{parent_session}-1'],
        )
        q0 = hint_resolutions.read_queue(repo.state)
        r_parent, f_parent = hint_resolutions.resolve(
            repo, 's01', (parent_hint,), [], {}, [], worlds={'1' * 32: 'w'}, active_world='w',
            session_kind='admission', queue=q0,
        )
        q1, _ = hint_resolutions.advance(
            q0, 's01', 'admission', (parent_hint,), {'1' * 32: 'w'}, {}, r_parent, f_parent,
            {f'{parent_session}-1'}, active_world='w',
        )
        curator_session._commit_editorial(repo.state, r_parent, q1, trace_sessions=(parent_session,))
        assert [row['hint_id'] for row in hint_resolutions.read_queue(repo.state)['open']] == ['1' * 32]
        aborted_hint = dict(
            hint_id='2' * 32, kind='question', about=['shelter'], text='Question from aborted timeline?',
            source_ids=[f'{aborted_session}-1'],
        )
        prior = hint_resolutions.latest_resolutions(repo.state)
        q_cur = hint_resolutions.read_queue(repo.state)
        proposal = dict(
            hint_id='1' * 32, about=['shelter'], outcome='incorporated',
            publication_version='v2', fact_ids=['aborted-fact'],
        )
        r_aborted, f_aborted = hint_resolutions.resolve(
            repo, 's02', (aborted_hint,), [proposal], prior, [], worlds={'2' * 32: 'w'}, active_world='w',
            session_kind='admission', queue=q_cur,
        )
        q2, _ = hint_resolutions.advance(
            q_cur, 's02', 'admission', (aborted_hint,), {'2' * 32: 'w'}, prior, r_aborted, f_aborted,
            {f'{aborted_session}-1'}, active_world='w',
        )
        curator_session._commit_editorial(repo.state, r_aborted, q2, trace_sessions=(aborted_session,))
        assert [row['hint_id'] for row in hint_resolutions.read_queue(repo.state)['open']] == ['2' * 32]
        result = resume.recover_aborted_cli(run, 'Roll back aborted admission and editorial state', root=tmp_path)
        assert result['action'] == 'recovered_aborted'
        assert repo.published() == 'v3'
        restored_q = hint_resolutions.read_queue(repo.state)
        assert [row['hint_id'] for row in restored_q['open']] == ['1' * 32]
        assert '2' * 32 not in {row['hint_id'] for row in restored_q['open'] + restored_q['history']}
        assert hint_resolutions.latest_resolutions(repo.state)['1' * 32]['outcome'] == 'open'
        return
    if mode == 'empty-editorial-baseline':
        # When no prior .editorial/ existed before the aborted session, rollback atomically writes an empty
        # valid editorial generation (no rmtree) and leaves zero aborted questions open.
        from harness.curator import hint_resolutions, session as curator_session
        aborted_hint = dict(
            hint_id='3' * 32, kind='question', about=['shelter'], text='First-ever editorial question from aborted run?',
            source_ids=[f'{aborted_session}-1'],
        )
        q0 = hint_resolutions.read_queue(repo.state)
        r_aborted, f_aborted = hint_resolutions.resolve(
            repo, 's02', (aborted_hint,), [], {}, [], worlds={'3' * 32: 'w'}, active_world='w',
            session_kind='admission', queue=q0,
        )
        q1, _ = hint_resolutions.advance(
            q0, 's02', 'admission', (aborted_hint,), {'3' * 32: 'w'}, {}, r_aborted, f_aborted,
            {f'{aborted_session}-1'}, active_world='w',
        )
        curator_session._commit_editorial(repo.state, r_aborted, q1, trace_sessions=(aborted_session,))
        assert [row['hint_id'] for row in hint_resolutions.read_queue(repo.state)['open']] == ['3' * 32]
        result = resume.recover_aborted_cli(run, 'Roll back initial editorial generation', root=tmp_path)
        assert result['action'] == 'recovered_aborted'
        assert (repo.state / hint_resolutions.EDITORIAL).is_dir()
        assert hint_resolutions.read_queue(repo.state)['open'] == []
        assert hint_resolutions.latest_resolutions(repo.state) == {}
        return
    if mode == 'pre-admission-newer-version':
        # Frozen delivered-knowledge.json can lag the repo tip (e.g. v1 delivered while v2 was already
        # published by an unrelated pre-admission session); recovery preserves v2 when aborted published nothing
        # or rolls back only aborted session's v3 to v2.
        repo2 = Repository(tmp_path / 'k-lag', 'cdda')
        assert repo2.ensure() == 'v0'
        for name, base, fid, sid, sname, ordn in [
            ('lag-v1', 'v0', 'f1', parent_session, 's01', 1),
            ('lag-v2', 'v1', 'f2', 'dd' * 16, 'other', 2),
        ]:
            frame = f'{sid}-1'
            sub = tmp_path / 'submissions' / name
            sub.mkdir(parents=True)
            (sub / 'submission.json').write_text(json.dumps(dict(
                schema='curator-submission/5', base_version=base, summary=name,
                changes=[dict(op='add_fact', fact=dict(
                    schema='curator-fact/8', record='fact', id=fid, statement_kind='observation',
                    text=f'Fact {fid}', scope={}, tags=['world'], links=[], citations=[frame], subject='shelter',
                ))],
            )), encoding='utf-8')
            verdict = gate.gate(
                repo2, sub, session_id=sname,
                window_frames={frame: dict(session=sname, actor='actor-1', step=1, order=[ordn, 1, 1])},
                coverage=dict(schema='curator-coverage/2', session=sname, actor='actor-1', last_step=1),
                session_kind='admission',
                session_labels={sid: dict(name=sname, world='w', lineage='l', parent=None, session_ordinal=ordn, context={})},
            )
            assert verdict['status'] == 'published', verdict
        # Aborted session published nothing -> v2 preserved unchanged (and session marked recovered).
        res_noop = gate.restore_aborted_session(repo2, target='v1', session_id=aborted_session, claim_id=binding['claim_id'])
        assert res_noop['status'] == 'unchanged' and repo2.published() == 'v2'
        # A distinct aborted session publishes v3 -> rolled back to v2 (preserving v2's f2!).
        aborted_session_2 = 'ec' * 16
        ab_frame = f'{aborted_session_2}-1'
        sub3 = tmp_path / 'submissions' / 'lag-v3'
        sub3.mkdir(parents=True)
        (sub3 / 'submission.json').write_text(json.dumps(dict(
            schema='curator-submission/5', base_version='v2', summary='lag-v3',
            changes=[dict(op='add_fact', fact=dict(
                schema='curator-fact/8', record='fact', id='f3', statement_kind='observation',
                text='Aborted f3', scope={}, tags=['world'], links=[], citations=[ab_frame], subject='shelter',
            ))],
        )), encoding='utf-8')
        assert gate.gate(
            repo2, sub3, session_id='s02b',
            window_frames={ab_frame: dict(session='s02b', actor='actor-1', step=1, order=[3, 1, 1])},
            coverage=dict(schema='curator-coverage/2', session='s02b', actor='actor-1', last_step=1),
            session_kind='admission',
            session_labels={aborted_session_2: dict(name='s02b', world='w', lineage='l', parent='s01', session_ordinal=3, context={})},
        )['version'] == 'v3'
        res_rb = gate.restore_aborted_session(repo2, target='v1', session_id=aborted_session_2, claim_id='bc' * 16)
        assert res_rb['status'] == 'published' and res_rb['version'] == 'v4'
        assert sorted(r['id'] for r in repo2.records('v4')) == ['f1', 'f2']
        return
    if mode == 'missing-repo':
        shutil.rmtree(repo.path)
        with pytest.raises(ValueError, match='Curator repository is missing'):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        return
    if mode == 'hygiene-retag':
        # Another session (e.g. hygiene on parent trace) retags an existing parent fact in place,
        # leaving published_in == 'v1' and adding no new session or frame provenance.
        parent_frame = f'{parent_session}-1'
        sub = tmp_path / 'submissions' / 'hygiene-retag'
        sub.mkdir(parents=True)
        (sub / 'submission.json').write_text(json.dumps(dict(
            schema='curator-submission/5', base_version='v2', summary='Retag parent fact in hygiene',
            changes=[dict(op='retag', assignments={'parent-fact': ['world', 'verified']})],
        )), encoding='utf-8')
        retag_verdict = gate.gate(
            repo, sub, session_id='hygiene-parent',
            window_frames={parent_frame: dict(session='s01', actor='actor-1', step=1, order=[1, 1, 1])},
            coverage=dict(schema='curator-coverage/2', session='s01', actor='actor-1', last_step=1),
            session_kind='hygiene',
            session_labels={parent_session: dict(
                name='s01', world='w', lineage='l', parent=None, session_ordinal=1, context={},
            )},
        )
        assert retag_verdict['status'] == 'published', retag_verdict
        assert retag_verdict['version'] == 'v3'
        with pytest.raises(ValueError, match='not attributed exclusively to aborted session'):
            resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
        assert repo.published() == 'v3'
        return

    result = resume.recover_aborted_cli(run, 'Roll back aborted admission', root=tmp_path)
    assert result['action'] == 'recovered_aborted'
    assert repo.published() == 'v3'
    assert [r['id'] for r in repo.records('v3')] == ['parent-fact']
    assert aborted_session not in repo.provenance('v3')['sessions']
    assert (userdir / 'save/parent').read_bytes() == b'clean'

    if mode == 'two-successive-recoveries':
        # Admission B starts from restored v3, publishes v4 (which reintroduces admission A's reserved
        # session label via _merge_sessions), fails post-actor, and recovers cleanly to v5 (snapshot of v3).
        binding_b = resume.prepare_resume(parent_run, root=tmp_path)
        aborted_b = 'be' * 16
        run_b = parent_run.with_name('aborted-b')
        run_b.mkdir()
        (run_b / 'curator-runner-config.json').write_bytes(curator_cfg_path.read_bytes())
        delivered_b = dict(
            schema='delivered-knowledge/7', version='v3', commit=repo.tag_commit('v3'),
            repository_id='0' * 40,
            coverage=dict(schema='curator-coverage/2', session='s01', actor='actor-1', last_step=1),
            facts=[], articles=[], frame_clocks={},
            history=dict(replaced={}, ended=[], retracted=[], retirement_evidence_candidates={}),
            archive=dict(records=[]),
        )
        put(run_b / 'delivered-knowledge.json', delivered_b)
        put(run_b / 'manifest.json', dict(schema=resume.MANIFEST_SCHEMA, session=aborted_b,
            source_commit='f' * 40, target=dict(userdir=str(userdir)), port=port,
            labels=dict(world='w', lineage='l'),
            files={'delivered-knowledge.json': file_sha256(run_b / 'delivered-knowledge.json')},
            lineage=binding_b))
        digest_b = file_sha256(run_b / 'manifest.json')
        lineage.launch_start_two_phase(run_b, session=aborted_b, claim_id=binding_b['claim_id'],
                                       manifest_sha256=digest_b, viewer_port=None, source_commit='f' * 40)
        (run_b / 'actors/actor-1').mkdir(parents=True)
        (userdir / 'save/parent').write_bytes(b'aborted-b-autosave')
        (run_b / 'save-manifest.jsonl').write_bytes(b''.join(row for _, row in resume.userdir_manifest(userdir)))
        aborted_b_sha = file_sha256(run_b / 'save-manifest.jsonl')
        assert publish('v3', 's03', 'aborted-b-fact', 'Second abandoned fact', aborted_b, 's03', 3, 's01') == 'v4'
        # Confirm _merge_sessions reintroduced admission A's reserved session into v4 provenance.
        assert aborted_session in repo.provenance('v4')['sessions']
        put(run_b / 'receipt.json', dict(schema=RECEIPT_SCHEMA, session=aborted_b, manifest_sha256=digest_b,
                                        started_at=21.0, ended_at=30.0, outcome='incomplete', pause=False,
                                        driver_ref=None, store_seal=None, spend=None,
                                        save_evidence_ref=dict(ref='save-manifest.jsonl', sha256=aborted_b_sha),
                                        custody=dict(native_absence_verified=True, input_authority_revoked=True,
                                                     deciding_hosts_quiescent=True)))
        write_stage_segment(run_b / 'bridge-stage-0.log', dict(ev='segment', sequence=0, dropped=0),
                            dict(ev='claim', id=auto_pause_id, kind='pause', rem_ms=5000, cont_ms=15000, mono_ms=1, wall_ms=1),
                            dict(ev='shutdown', session=aborted_b, takeover=0, gen=0, dropped=0, mono_ms=1, wall_ms=2))
        (run_b / 'bridge-stage-1.log').touch()
        put(run_b / 'native-diagnostics.json', dict(schema='native-diagnostics/2', session=aborted_b,
            first_fence=dict(cause='receipt_timeout', reason='Native delivery unresolved; original collection only',
                             requested_wall=1700000000.0, requested_monotonic=10.0),
            automatic_fence_pause_id=auto_pause_id,
            native_cleanup=dict(native_returncode=0, native_signals=['SIGTERM'],
                                normal_exit_zero_before_forced_signal=False,
                                process_absent=True, group_absent=True,
                                channel_cleanup_error=None, before_unlock_error=None),
            native_takeover_free_through_exit=True, aborted_userdir_sha256=aborted_b_sha))
        put(run_b / 'watch-terminal.json', dict(schema='campaign-watch-terminal/5', session=aborted_b,
            claim_id=binding_b['claim_id'], manifest_sha256=digest_b, outcome='failed_post_actor', ended_at=30.0,
            receipt_sha256=file_sha256(run_b / 'receipt.json'), receipt_ref='receipt.json',
            pause_requested=False, reason='native timeout'))
        result_b = resume.recover_aborted_cli(run_b, 'Roll back second aborted admission', root=tmp_path)
        assert result_b['action'] == 'recovered_aborted'
        assert repo.published() == 'v5'
        assert [r['id'] for r in repo.records('v5')] == ['parent-fact']
        assert aborted_b not in repo.provenance('v5')['sessions']
        assert (userdir / 'save/parent').read_bytes() == b'clean'


def test_staged_userdir_preserves_and_verifies_executable_mode_bits(tmp_path):
    userdir = tmp_path / 'user'
    userdir.mkdir()
    exe = userdir / 'run-helper'
    exe.write_bytes(b'#!/bin/sh\necho ok\n')
    exe.chmod(0o755)
    data = userdir / 'notes.txt'
    data.write_bytes(b'plain')
    data.chmod(0o644)
    digest = resume.userdir_digest(userdir)
    with resume.staged_userdir(userdir, tmp_path / 'stage', digest) as restored:
        assert bool((restored / 'run-helper').stat().st_mode & 0o100) is True
        assert bool((restored / 'notes.txt').stat().st_mode & 0o111) is False
        resume.verify_userdir_digest(restored, digest)
        (restored / 'run-helper').chmod(0o600)
        with pytest.raises(ValueError, match='differs from save manifest'):
            resume.verify_userdir_digest(restored, digest)


def test_save_manifest_roundtrips_newline_in_filenames(tmp_path):
    userdir = tmp_path / 'user'
    empty_dir = userdir / 'notes\narchive'
    empty_dir.mkdir(parents=True)
    file_with_newline = userdir / 'save' / 'log\npart.txt'
    file_with_newline.parent.mkdir(parents=True)
    file_with_newline.write_bytes(b'data')
    manifest = tmp_path / 'save-manifest.jsonl'
    manifest.write_bytes(b''.join(row for _, row in resume.userdir_manifest(userdir)))
    digest = file_sha256(manifest)
    resume._verify_save_manifest(tmp_path, dict(save_evidence_ref=dict(ref='save-manifest.jsonl', sha256=digest)))
    resume.verify_userdir_digest(userdir, digest)


def test_recover_aborted_rejects_incomplete_receipt(tmp_path, aborted_successor):
    lineage, parent_run, run, userdir = aborted_successor
    receipt = json.loads((run / 'receipt.json').read_text())
    receipt.pop('started_at')
    put(run / 'receipt.json', receipt)
    term = json.loads((run / 'watch-terminal.json').read_text())
    term['receipt_sha256'] = file_sha256(run / 'receipt.json')
    put(run / 'watch-terminal.json', term)
    with pytest.raises(ValueError, match='Recovery requires a bound non-Pause receipt'):
        resume.recover_aborted_cli(run, 'Incomplete receipt must fail closed', root=tmp_path)


def test_recover_aborted_rejects_bogus_receipt_outcome(tmp_path, aborted_successor):
    lineage, parent_run, run, userdir = aborted_successor
    receipt = json.loads((run / 'receipt.json').read_text())
    receipt['outcome'] = 'bogus'
    put(run / 'receipt.json', receipt)
    term = json.loads((run / 'watch-terminal.json').read_text())
    term['receipt_sha256'] = file_sha256(run / 'receipt.json')
    put(run / 'watch-terminal.json', term)
    with pytest.raises(ValueError, match='Recovery requires a bound non-Pause receipt'):
        resume.recover_aborted_cli(run, 'Bogus receipt outcome must fail closed', root=tmp_path)


def test_verify_target_rejects_userdir_overlapping_lineage_snapshot(tmp_path):
    from harness.computer.protocol import ControlError
    from harness.prepared_app import game_lock_path
    from tools.campaign_package import verify_target

    runtime = tmp_path / '.runtime'
    snap = runtime / 'state' / 'lineages' / ('a' * 32) / 'save-snapshots' / ('b' * 64)
    snap.mkdir(parents=True)
    exe = tmp_path / 'bin' / 'cdda'
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b'#!/bin/sh\n')
    adapter = tmp_path / 'bin' / 'adapter.dylib'
    adapter.write_bytes(b'adapter')
    lock = game_lock_path(runtime)
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_bytes(b'')
    target = dict(
        executable=dict(path=str(exe), sha256=file_sha256(exe)),
        adapter=dict(path=str(adapter), sha256=file_sha256(adapter)),
        argv=[str(exe), '--userdir', str(snap)],
        cwd=str(tmp_path),
        userdir=str(snap),
        env={},
        lock=str(lock.resolve()),
    )
    initial_files = {str(exe): file_sha256(exe)}
    with pytest.raises(ControlError, match='Prepared userdir overlaps protected runtime state or evidence'):
        verify_target(target, initial_files, root=tmp_path)
    knowledge_root = runtime / 'state' / 'knowledge' / 'custom'
    knowledge_root.mkdir(parents=True)
    target_k = {**target, 'argv': [str(exe), '--userdir', str(knowledge_root)], 'userdir': str(knowledge_root)}
    with pytest.raises(ControlError, match='Prepared userdir overlaps protected runtime state or evidence'):
        verify_target(target_k, initial_files, root=tmp_path)
    spend_dir = runtime / 'state' / 'spend-authorizations' / 'auth-1'
    spend_dir.mkdir(parents=True)
    target_s = {**target, 'argv': [str(exe), '--userdir', str(spend_dir)], 'userdir': str(spend_dir)}
    with pytest.raises(ControlError, match='Prepared userdir overlaps protected runtime state or evidence'):
        verify_target(target_s, initial_files, root=tmp_path)
    from tools.campaign_package import verify_userdir_isolated
    isolated_user = tmp_path / 'dedicated-user'
    isolated_user.mkdir()
    with pytest.raises(ControlError, match='Prepared userdir overlaps the selected player store'):
        verify_userdir_isolated(isolated_user, root=tmp_path, player_store=isolated_user / 'journal.sqlite3')
    # Case-alias of the shared game-lock directory must also be rejected (macOS APFS case-insensitivity).
    bridge_upper = runtime / 'state' / 'BRIDGE'
    with pytest.raises(ControlError, match='Prepared userdir contains the shared game lock'):
        verify_userdir_isolated(bridge_upper, root=tmp_path)
    # Legacy flat editorial layout must fail closed in both recovery preflight and completion verification.
    from harness.curator import hint_resolutions
    legacy_state = tmp_path / 'legacy-editorial.state'
    legacy_state.mkdir()
    (legacy_state / hint_resolutions.LEDGER).write_text('', encoding='utf-8')
    with pytest.raises(ValueError, match='Unsupported legacy editorial layout'):
        hint_resolutions.plan_aborted_editorial_rollback(legacy_state, 'aa' * 16, set())
    with pytest.raises(ValueError, match='Unsupported legacy editorial layout'):
        hint_resolutions.verify_aborted_editorial_clean(legacy_state, 'aa' * 16, set())


def test_checkpoint_userdir_reuses_existing_verified_snapshot_after_live_mutation(tmp_path):
    from tools.lineage_head import Lineage

    runtime = tmp_path / '.runtime'
    lineage = Lineage(runtime, 'a' * 32)
    lineage.path.mkdir(parents=True)
    userdir = tmp_path / 'user'
    (userdir / 'save').mkdir(parents=True)
    (userdir / 'save' / 'world').write_bytes(b'clean-save')
    run_dir = tmp_path / 'run'
    run_dir.mkdir()
    manifest = run_dir / 'save-manifest.jsonl'
    manifest.write_bytes(b''.join(row for _, row in resume.userdir_manifest(userdir)))
    save_sha = file_sha256(manifest)
    receipt = dict(save_evidence_ref=dict(ref='save-manifest.jsonl', sha256=save_sha))
    # First capture (e.g. custodian before_unlock) publishes the verified snapshot.
    assert resume.checkpoint_userdir(lineage, run_dir, userdir, receipt) == save_sha
    # Simulate live userdir mutation after lock release before deferred advance runs.
    (userdir / 'save' / 'world').write_bytes(b'mutated-later')
    assert resume.checkpoint_userdir(lineage, run_dir, userdir, receipt) == save_sha
    assert (lineage.path / 'save-snapshots' / save_sha / 'save' / 'world').read_bytes() == b'clean-save'


def test_recover_aborted_reclaims_speculative_snapshot_and_handles_stale_git_lock(tmp_path, aborted_successor):
    import shutil
    from harness.curator.knowledge import Repository

    lineage, parent_run, run, userdir = aborted_successor
    receipt = json.loads((run / 'receipt.json').read_text())
    aborted_sha = receipt['save_evidence_ref']['sha256']
    parent_sha = lineage.read()[0]['checkpoint']['save_manifest_sha256']
    assert aborted_sha != parent_sha
    # Simulate a speculative snapshot captured for a normal-exit failed_post_actor successor.
    speculative = lineage.path / 'save-snapshots' / aborted_sha
    shutil.copytree(userdir, speculative)
    # Also test stale .git/index.lock in a curator repository preserves active claim and unblocks once cleared.
    repo = Repository(tmp_path / '.runtime/state/knowledge/stale-lock', 'cdda')
    repo.ensure()
    index_lock = repo.path / '.git' / 'index.lock'
    index_lock.write_bytes(b'')
    with pytest.raises(ValueError, match='stale Git index lock'):
        repo.reconcile()
    index_lock.unlink()
    repo.reconcile()

    result = resume.recover_aborted_cli(run, 'Reclaim speculative failed snapshot', root=tmp_path)
    assert result['action'] == 'recovered_aborted'
    assert not speculative.exists()
    assert (lineage.path / 'save-snapshots' / parent_sha).is_dir()
    assert (lineage.path / 'aborted-userdirs' / result['session']).is_dir()


def test_editorial_rollback_retry_preserves_subsequent_clean_editorial_commits(tmp_path):
    from harness.curator import hint_resolutions, session as curator_session
    from harness.curator.knowledge import Repository

    repo = Repository(tmp_path / 'knowledge', 'cdda')
    repo.ensure()
    aborted = 'aa' * 16
    clean = 'bb' * 16
    claim_id = 'cc' * 16
    a_hint = dict(hint_id='1' * 32, kind='question', about=['shelter'], text='Aborted hint?', source_ids=[f'{aborted}-1'])
    b_hint = dict(hint_id='2' * 32, kind='question', about=['shelter'], text='Clean hint?', source_ids=[f'{clean}-1'])
    q0 = hint_resolutions.read_queue(repo.state)
    r_a, f_a = hint_resolutions.resolve(repo, 's02', (a_hint,), [], {}, [], worlds={'1' * 32: 'w'}, active_world='w',
                                        session_kind='admission', queue=q0)
    q_a, _ = hint_resolutions.advance(q0, 's02', 'admission', (a_hint,), {'1' * 32: 'w'}, {}, r_a, f_a,
                                      {f'{aborted}-1'}, active_world='w')
    curator_session._commit_editorial(repo.state, r_a, q_a, trace_sessions=(aborted,))
    action, baseline = hint_resolutions.plan_aborted_editorial_rollback(repo.state, aborted, set(), claim_id=claim_id)
    assert action == 'restore'
    hint_resolutions.apply_aborted_editorial_rollback(repo.state, aborted, action, baseline, claim_id=claim_id)
    # Simulate crash before curator-done.json: clean session B commits editorial state without creating a Git tag.
    q1 = hint_resolutions.read_queue(repo.state)
    r_b, f_b = hint_resolutions.resolve(repo, 's03', (b_hint,), [], {}, [], worlds={'2' * 32: 'w'}, active_world='w',
                                        session_kind='admission', queue=q1)
    q_b, _ = hint_resolutions.advance(q1, 's03', 'admission', (b_hint,), {'2' * 32: 'w'}, {}, r_b, f_b,
                                      {f'{clean}-1'}, active_world='w')
    curator_session._commit_editorial(repo.state, r_b, q_b, trace_sessions=(clean,))
    # Retry of recovery must treat rollback as already done ('noop') and preserve clean session B's editorial state!
    retry_action, retry_baseline = hint_resolutions.plan_aborted_editorial_rollback(
        repo.state, aborted, set(), claim_id=claim_id,
    )
    assert retry_action == 'noop' and retry_baseline is None
    hint_resolutions.verify_aborted_editorial_clean(repo.state, aborted, set(), claim_id=claim_id)
    assert [row['hint_id'] for row in hint_resolutions.read_queue(repo.state)['open']] == ['2' * 32]


def test_editorial_baseline_preflight_rejects_invalid_queue_before_mutation(tmp_path):
    from harness.curator import hint_resolutions, session as curator_session
    from harness.curator.knowledge import Repository

    repo = Repository(tmp_path / 'knowledge', 'cdda')
    repo.ensure()
    aborted = 'ab' * 16
    q0 = hint_resolutions.read_queue(repo.state)
    curator_session._commit_editorial(repo.state, [], q0, trace_sessions=(aborted,))
    baseline_path = repo.state / hint_resolutions.BASELINES / f'{aborted}.json'
    bad = json.loads(baseline_path.read_text())
    bad['present'] = True
    bad['queue'] = '{}'
    baseline_path.write_text(json.dumps(bad), encoding='utf-8')
    with pytest.raises(ValueError, match='Invalid delayed outcome queue'):
        hint_resolutions.plan_aborted_editorial_rollback(repo.state, aborted, set())
    with pytest.raises(ValueError, match='Invalid delayed outcome queue'):
        hint_resolutions.apply_aborted_editorial_rollback(repo.state, aborted, 'restore', bad)
    # Also reject non-boolean present or non-empty absent payload.
    bad_absent = {**bad, 'present': False, 'queue': '{}'}
    baseline_path.write_text(json.dumps(bad_absent), encoding='utf-8')
    with pytest.raises(ValueError, match='invalid absent editorial baseline'):
        hint_resolutions.plan_aborted_editorial_rollback(repo.state, aborted, set())


def test_recovery_invalidates_aborted_knowledge_for_export_and_launch(tmp_path):
    from harness.curator import gate as curator_gate
    from harness.curator.knowledge import Repository
    from tools import knowledge_export
    from tools.curator_host import live_runner
    from tools.lineage_head import Lineage

    runtime = tmp_path / '.runtime'
    knowledge_root = runtime / 'state' / 'knowledge' / 'main'
    repo = Repository(knowledge_root, 'cdda')
    repo.ensure()

    def make_fact_sub(name, base, fact_id, sid, sname, ordinal, parent_name):
        frame = f'{sid}-1'
        sub = tmp_path / f'sub-{name}'
        sub.mkdir()
        (sub / 'submission.json').write_text(json.dumps(dict(
            schema='curator-submission/5', base_version=base, summary=f'Add {fact_id}',
            changes=[dict(op='add_fact', fact=dict(
                schema='curator-fact/8', record='fact', id=fact_id,
                statement_kind='observation', subject='door',
                text=f'Fact {fact_id}.', scope={}, tags=['world'], links=[],
                citations=[frame],
            ))],
        )), encoding='utf-8')
        frames = {frame: dict(session=sname, actor='actor-1', step=1, order=[ordinal, 1, 1])}
        cov = dict(schema='curator-coverage/2', session=sname, actor='actor-1', last_step=1)
        slabels = {sid: dict(name=sname, world='w', lineage='l', parent=parent_name,
                             session_ordinal=ordinal, context={})}
        verdict = curator_gate.gate(repo, sub, session_id=sname, window_frames=frames,
                                    coverage=cov, session_kind='admission', session_labels=slabels)
        assert verdict['status'] == 'published', verdict
        return verdict['version']

    parent_sid = '1' * 32
    aborted_sid = '2' * 32
    claim_id = '3' * 32
    assert make_fact_sub('p1', 'v0', 'parent-fact', parent_sid, 's01', 1, None) == 'v1'
    assert make_fact_sub('a1', 'v1', 'aborted-fact', aborted_sid, 's02', 2, 's01') == 'v2'
    # Export v2 BEFORE recovery (simulating a stale prepared package frozen from the aborted tag).
    stale_pkg = tmp_path / 'stale-pkg'
    stale_pkg.mkdir()
    knowledge_export.export(stale_pkg, repo, version='v2', world='w', lineage='l')

    # Recover aborted session: restores v1 as v3 with recovery-claim.
    restored = curator_gate.restore_aborted_session(repo, target='v1', session_id=aborted_sid, claim_id=claim_id)
    assert restored['status'] == 'published' and restored['version'] == 'v3'

    # 1. Exporter must refuse v2 after recovery, while still exporting v1 and v3.
    with pytest.raises(ValueError, match='invalidated by aborted-session recovery v3'):
        knowledge_export.published(repo, 'v2', world='w', lineage='l')
    fresh_pkg = tmp_path / 'fresh-pkg'
    fresh_pkg.mkdir()
    knowledge_export.export(fresh_pkg, repo, version='v3', world='w', lineage='l')
    v1_pkg = tmp_path / 'v1-pkg'
    v1_pkg.mkdir()
    knowledge_export.export(v1_pkg, repo, version='v1', world='w', lineage='l')

    # 2. Lineage launch/package validator must reject the pre-recovery v2 package and accept v1 / v3.
    lineage = Lineage(runtime, 'a' * 32)
    (lineage.path / 'recoveries').mkdir(parents=True)
    curator_cfg = dict(
        schema=live_runner.CONFIG_SCHEMA, arm='terra',
        knowledge_root=str(knowledge_root), binding_id='cdda',
    )
    for pkg in (stale_pkg, fresh_pkg, v1_pkg):
        (pkg / 'curator-runner-config.json').write_text(json.dumps(curator_cfg), encoding='utf-8')
    done_doc = dict(
        schema='lineage-recovery-curator-done/1', claim_id=claim_id, session=aborted_sid,
        target_version='v1', restored_version='v3', restored_commit=repo.tag_commit('v3'), status='published',
    )
    (lineage.path / 'recoveries' / f'{claim_id}.curator-done.json').write_text(json.dumps(done_doc), encoding='utf-8')
    config = dict(curator=dict(config_sha256='0' * 64, drain_seconds=30.0))

    with pytest.raises(ValueError, match='invalidated by lineage recovery'):
        lineage.verify_knowledge_not_invalidated(stale_pkg, config)
    lineage.verify_knowledge_not_invalidated(fresh_pkg, config)
    lineage.verify_knowledge_not_invalidated(v1_pkg, config)

    # 3. Operator restore must refuse republishing invalidated v2.
    refused_restore = curator_gate.restore(repo, expected_base='v3', target='v2')
    assert refused_restore['status'] == 'rejected'
    assert refused_restore['diagnostics'] == ['recovery-invalidated target']
    assert repo.published() == 'v3'

    # 4. A subsequent clean publication (v4) carries the reserved aborted session ID in provenance['sessions']
    # without any aborted facts or frames; Resume launch validation must ACCEPT v4.
    clean_sid = '4' * 32
    assert make_fact_sub('c1', 'v3', 'clean-after-recovery', clean_sid, 's03', 3, 's01') == 'v4'
    assert aborted_sid in repo.provenance('v4')['sessions']
    v4_pkg = tmp_path / 'v4-pkg'
    v4_pkg.mkdir()
    knowledge_export.export(v4_pkg, repo, version='v4', world='w', lineage='l')
    (v4_pkg / 'curator-runner-config.json').write_text(json.dumps(curator_cfg), encoding='utf-8')
    lineage.verify_knowledge_not_invalidated(v4_pkg, config)

    # 5. Even on a lineage without a live curator (curator=None), nonempty exports from the shared
    # project-local repository are positively verified against recovery invalidation, and fail closed
    # if the source repository is archived/absent outside .runtime/state/knowledge.
    no_curator_config = dict(curator=None)
    # An unrelated legacy curator-knowledge/7 sibling repo under .runtime/state/knowledge must not block
    # validating a valid /8 export from the matching repository_id.
    legacy_sibling = Repository(runtime / 'state' / 'knowledge' / 'legacy-v7', 'cdda')
    legacy_sibling.ensure()
    legacy_meta = json.loads((legacy_sibling.path / 'knowledge.json').read_text(encoding='utf-8'))
    legacy_meta['schema'] = 'curator-knowledge/7'
    (legacy_sibling.path / 'knowledge.json').write_text(json.dumps(legacy_meta) + '\n', encoding='utf-8')
    from harness.curator.knowledge import _git as curator_git
    curator_git(legacy_sibling.path, 'add', 'knowledge.json')
    curator_git(legacy_sibling.path, 'commit', '-m', 'Legacy v7 tip')
    curator_git(legacy_sibling.path, 'tag', 'v1')
    with pytest.raises(ValueError, match='invalidated by aborted-session recovery v3'):
        lineage.verify_knowledge_not_invalidated(stale_pkg, no_curator_config)
    lineage.verify_knowledge_not_invalidated(fresh_pkg, no_curator_config)
    lineage.verify_knowledge_not_invalidated(v4_pkg, no_curator_config)
    import shutil
    archived_root = tmp_path / 'archived-knowledge'
    shutil.move(str(knowledge_root), str(archived_root))
    with pytest.raises(ValueError, match='was not found in any live curator repository'):
        lineage.verify_knowledge_not_invalidated(stale_pkg, no_curator_config)
    shutil.move(str(archived_root), str(knowledge_root))

    # 5b. Documented default repository location directly under .runtime/state/knowledge/<game>
    # must also be discovered when curator=None, and a forged restore tag with a mismatched tree must fail.
    default_repo = Repository(runtime / 'state' / 'knowledge', 'cdda')
    default_repo.ensure()
    default_pkg = tmp_path / 'default-pkg'
    default_pkg.mkdir()
    knowledge_export.export(default_pkg, default_repo, version='v0', world='w', lineage='l')
    lineage.verify_knowledge_not_invalidated(default_pkg, no_curator_config)
    # Forged restore trailer whose tree differs from v0 must be rejected by both published() and snapshots().
    forged_msg = (
        'Restore v0 as v1\n\noperation: ' + ('0' * 32)
        + '\nbase: v0\nrestored-from: v0\nrestore: {"seq": 1, "wall": 1.0, "target_version": 0}'
    )
    (default_repo.path / 'facts.jsonl').write_text('{"forged": true}\n', encoding='utf-8')
    curator_git(default_repo.path, 'add', 'facts.jsonl')
    curator_git(default_repo.path, 'commit', '-m', forged_msg)
    curator_git(default_repo.path, 'tag', 'v1')
    with pytest.raises(Exception, match='tagged restore tree differs from target v0'):
        default_repo.published()
    with pytest.raises(Exception, match='tagged restore tree differs from target v0'):
        default_repo.snapshots()

    # 6. Contradictory (decreasing) monotonic stage timestamps fail closed both within and across segments.
    from harness.computer.launch import stage_takeover_free_through_exit
    sid_stage = '5' * 32
    req_id = '6' * 32
    stage_within = tmp_path / 'stage-within'
    stage_within.mkdir()
    write_stage_segment(stage_within / 'bridge-stage-0.log',
                        dict(ev='segment', sequence=0, dropped=0),
                        dict(ev='claim', id=req_id, kind='input', rem_ms=5000, cont_ms=15000, mono_ms=200, wall_ms=200),
                        dict(ev='shutdown', session=sid_stage, takeover=0, gen=0, dropped=0, mono_ms=100, wall_ms=250))
    (stage_within / 'bridge-stage-1.log').touch()
    assert stage_takeover_free_through_exit(stage_within, sid_stage) is False

    stage_cross = tmp_path / 'stage-cross'
    stage_cross.mkdir()
    write_stage_segment(stage_cross / 'bridge-stage-0.log',
                        dict(ev='segment', sequence=0, dropped=0),
                        dict(ev='claim', id=req_id, kind='input', rem_ms=5000, cont_ms=15000, mono_ms=200, wall_ms=200),
                        dict(ev='rotated', sequence=0, dropped=0))
    write_stage_segment(stage_cross / 'bridge-stage-1.log',
                        dict(ev='segment', sequence=1, dropped=0),
                        dict(ev='shutdown', session=sid_stage, takeover=0, gen=0, dropped=0, mono_ms=150, wall_ms=250))
    assert stage_takeover_free_through_exit(stage_cross, sid_stage) is False

    # 7. Re-curating a recovered session's retained trace is rejected at live publication, export, and launch,
    # while read-only snapshot inspection remains intact.
    re_sub = tmp_path / 're-curate-aborted'
    re_sub.mkdir()
    re_frame = f'{aborted_sid}-2'
    (re_sub / 'submission.json').write_text(json.dumps(dict(
        schema='curator-submission/5', base_version='v4', summary='Re-curate recovered aborted session',
        changes=[dict(op='add_fact', fact=dict(
            schema='curator-fact/8', record='fact', id='f-aborted-re',
            statement_kind='observation', subject='door',
            text='Fact from recovered aborted trace.', scope={}, tags=['world'], links=[],
            citations=[re_frame],
        ))],
    )), encoding='utf-8')
    re_verdict = curator_gate.gate(
        repo, re_sub, session_id='s03',
        window_frames={re_frame: dict(session='s02', actor='actor-1', step=2, order=[2, 1, 2])},
        coverage=dict(schema='curator-coverage/2', session='s02', actor='actor-1', last_step=2),
        session_kind='admission',
        session_labels={aborted_sid: dict(name='s02', world='w', lineage='l', parent='s01',
                                          session_ordinal=2, context={})},
    )
    assert re_verdict['status'] == 'rejected'
    assert any('invalidated by aborted-session recovery' in d for d in re_verdict['diagnostics'])
    # Even if a later tag attributed to the recovered session exists in Git history, export and launch reject it
    # while read-only repo.snapshots() access continues to work.
    v4_files = dict(repo.snapshots()['v4'])
    cov5 = json.loads(v4_files['coverage.json'].decode('utf-8'))
    cov5['last_step'] = 2
    v4_files['coverage.json'] = (json.dumps(cov5, indent=2) + '\n').encode('utf-8')
    v5_msg = (
        "Publish v5: 're-curated'\n\noperation: " + ('9' * 32)
        + "\nsession: s03\nsubmission: 're-curate'\ntrace-sessions: " + json.dumps([aborted_sid])
    )
    repo.commit(v4_files, v5_msg)
    assert 'v5' in repo.snapshots()
    with pytest.raises(ValueError, match='invalidated by aborted-session recovery'):
        knowledge_export.export(tmp_path / 'v5-export', repo, version='v5', world='w', lineage='l')
    # Inject a forged delivered-knowledge.json pointing at v5 and verify both live-curator and no-curator launch reject it.
    v5_pkg = tmp_path / 'v5-pkg'
    v5_pkg.mkdir()
    fresh_delivered = json.loads((fresh_pkg / 'delivered-knowledge.json').read_text(encoding='utf-8'))
    fresh_delivered['version'] = 'v5'
    fresh_delivered['commit'] = repo.tag_commit('v5')
    (v5_pkg / 'delivered-knowledge.json').write_text(json.dumps(fresh_delivered) + '\n', encoding='utf-8')
    (v5_pkg / 'curator-runner-config.json').write_text(json.dumps(curator_cfg), encoding='utf-8')
    with pytest.raises(ValueError, match='invalidated by aborted-session recovery'):
        lineage.verify_knowledge_not_invalidated(v5_pkg, no_curator_config)
    with pytest.raises(ValueError, match='invalidated by aborted-session recovery'):
        lineage.verify_knowledge_not_invalidated(v5_pkg, config)

    # 8. Editorial hint resolution excludes recovery-invalidated versions (v2) and refuses incorporating them.
    from harness.curator import hint_resolutions
    eligible_versions = hint_resolutions.published_versions(repo)
    assert 'v2' not in eligible_versions
    assert 'v1' in eligible_versions and 'v4' in eligible_versions
    hint = dict(hint_id='h1', text='Check the door', about=['door'],
                source_ids=[f'{parent_sid}-1'], scope=dict(world='w', lineage='l'))
    refused_list: list[str] = []
    rows_res, cited_res = hint_resolutions.resolve(
        repo, 's03', (hint,),
        [dict(hint_id='h1', about=['door'],
              outcome='incorporated', publication_version='v2', fact_ids=['aborted-fact'])],
        {}, refused_list, worlds={'h1': 'w'}, active_world='w', session_kind='admission',
        queue=hint_resolutions.read_queue(repo.state),
    )
    assert not cited_res
    assert any('publication did not pass validation' in item for item in refused_list)
    assert rows_res and rows_res[0]['outcome'] == 'open'

    # 9. Operator restore validates .editorial/history.json and refuses legacy editorial layouts.
    legacy_editorial = repo.state / '.editorial'
    legacy_editorial.mkdir(parents=True, exist_ok=True)
    legacy_history = legacy_editorial / 'history.json'
    legacy_history.write_text('{"schema": "curator-editorial-history/0"}\n', encoding='utf-8')
    bad_restore = curator_gate.restore(repo, expected_base=repo.published(), target='v1')
    assert bad_restore['status'] == 'rejected'
    assert 'incompatible editorial state' in bad_restore['diagnostics']
    legacy_history.unlink()

    # 10. Crash immediately before restore-tag publication (reservation active): export and both launch
    # paths must refuse the reserved repository until recovery completes; drafts from recovered sessions
    # must be excluded from subsequent checkout.
    from harness.curator.containers import Drafts
    from harness.curator.knowledge import clear_recovery_in_progress, write_recovery_in_progress
    write_recovery_in_progress(repo.state, claim_id='7' * 32, session_id=aborted_sid, target='v1')
    try:
        with pytest.raises(ValueError, match='still in progress'):
            knowledge_export.published(repo, 'v4', world='w', lineage='l')
        with pytest.raises(ValueError, match='still in progress'):
            lineage.verify_knowledge_not_invalidated(v4_pkg, no_curator_config)
        with pytest.raises(ValueError, match='still in progress'):
            lineage.verify_knowledge_not_invalidated(v4_pkg, config)
        # Even a second lineage with empty delivered knowledge (version=None, no done_records) must fail.
        empty_pkg = tmp_path / 'empty-second-lineage-pkg'
        empty_pkg.mkdir()
        (empty_pkg / 'delivered-knowledge.json').write_text(
            json.dumps(knowledge_export.empty()) + '\n', encoding='utf-8',
        )
        (empty_pkg / 'curator-runner-config.json').write_text(json.dumps(curator_cfg), encoding='utf-8')
        other_lineage = Lineage(runtime, 'b' * 32)
        with pytest.raises(ValueError, match='still in progress'):
            other_lineage.verify_knowledge_not_invalidated(empty_pkg, config)
    finally:
        clear_recovery_in_progress(repo.state)
    drafts = Drafts(repo.state)
    src_drafts = tmp_path / 'src-drafts'
    (src_drafts / 'aborted-draft').mkdir(parents=True)
    (src_drafts / 'aborted-draft' / 'note.md').write_text('from aborted trace', encoding='utf-8')
    (src_drafts / 'clean-draft').mkdir(parents=True)
    (src_drafts / 'clean-draft' / 'note.md').write_text('from clean trace', encoding='utf-8')
    drafts.collect(src_drafts, 's02', {}, age=False, trace_sessions=(aborted_sid,))
    # Separate collection for clean draft without aborted trace_sessions.
    src_clean = tmp_path / 'src-clean'
    (src_clean / 'only-clean').mkdir(parents=True)
    (src_clean / 'only-clean' / 'note.md').write_text('clean only', encoding='utf-8')
    drafts.collect(src_clean, 's04', {}, age=False, trace_sessions=(parent_sid,))
    checked_out = tmp_path / 'checked-out-drafts'
    checked_out.mkdir()
    before_map = drafts.checkout(checked_out, excluded_sessions={aborted_sid}, require_trace_sessions=True)
    assert 'aborted-draft' not in before_map
    assert 'only-clean' in before_map
    # Legacy draft lacking trace_sessions attribution is rejected before staging.
    from harness.curator.containers import UnsafeTree
    legacy_manifest_path = drafts.root / 'only-clean' / 'manifest.json'
    legacy_manifest = json.loads(legacy_manifest_path.read_text(encoding='utf-8'))
    legacy_manifest['provenance'].pop('trace_sessions')
    legacy_manifest_path.write_text(json.dumps(legacy_manifest), encoding='utf-8')
    with pytest.raises(UnsafeTree, match='trace_sessions'):
        drafts.checkout(tmp_path / 'legacy-check', excluded_sessions={aborted_sid}, require_trace_sessions=True)

    # 11. Mixed repository schema (curator-knowledge/7 v0 + /8 v1) is rejected by snapshots() and export.
    mixed_repo = Repository(tmp_path / 'mixed-schema', 'cdda')
    mixed_repo.ensure()
    v0_meta = json.loads((mixed_repo.path / 'knowledge.json').read_text(encoding='utf-8'))
    v0_meta['schema'] = 'curator-knowledge/7'
    (mixed_repo.path / 'knowledge.json').write_text(json.dumps(v0_meta) + '\n', encoding='utf-8')
    curator_git(mixed_repo.path, 'add', 'knowledge.json')
    curator_git(mixed_repo.path, 'commit', '--amend', '-qm', 'Mixed legacy v0')
    curator_git(mixed_repo.path, 'tag', '-f', 'v0')
    v0_meta['schema'] = 'curator-knowledge/8'
    (mixed_repo.path / 'knowledge.json').write_text(json.dumps(v0_meta) + '\n', encoding='utf-8')
    curator_git(mixed_repo.path, 'add', 'knowledge.json')
    curator_git(mixed_repo.path, 'commit', '-qm', 'Publish v1\n\nsession: s01\ntrace-sessions: ["11111111111111111111111111111111"]')
    curator_git(mixed_repo.path, 'tag', 'v1')
    fresh_mixed = Repository(tmp_path / 'mixed-schema', 'cdda')
    with pytest.raises(Exception, match='unsupported knowledge schema'):
        fresh_mixed.snapshots()
    with pytest.raises(Exception, match='unsupported knowledge schema'):
        knowledge_export.published(fresh_mixed, 'v1', world='w', lineage='l')

    # 12. Persisted draft invalidation: recovery archives recovered drafts so checkout, collection,
    # promotion, and the live spectator all enforce the same archived/abandoned disposition.
    from harness.viewer.curator import drafts as viewer_drafts
    inv_repo = Repository(tmp_path / 'draft-invalidation', 'cdda')
    inv_repo.ensure()
    inv_drafts = Drafts(inv_repo.state)
    inv_src_a = tmp_path / 'inv-src-a'
    (inv_src_a / 'tainted-note').mkdir(parents=True)
    (inv_src_a / 'tainted-note' / 'memo.md').write_text('aborted observation', encoding='utf-8')
    inv_drafts.collect(inv_src_a, 's02', {}, age=False, trace_sessions=(aborted_sid,))
    inv_src_c = tmp_path / 'inv-src-c'
    (inv_src_c / 'clean-note').mkdir(parents=True)
    (inv_src_c / 'clean-note' / 'memo.md').write_text('clean observation', encoding='utf-8')
    inv_drafts.collect(inv_src_c, 's01', {}, age=False, trace_sessions=(parent_sid,))
    curator_gate.restore_aborted_session(inv_repo, target='v0', session_id=aborted_sid, claim_id='claim-draft-inv')
    assert not (inv_drafts.root / 'tainted-note').exists()
    assert (inv_drafts.archive / 'tainted-note' / 'manifest.json').is_file()
    assert (inv_drafts.root / 'clean-note' / 'manifest.json').is_file()
    # A later curator cannot reuse or overwrite the invalidated draft ID, nor promote it.
    reuse_src = tmp_path / 'inv-reuse'
    (reuse_src / 'tainted-note').mkdir(parents=True)
    (reuse_src / 'tainted-note' / 'memo.md').write_text('overwrite attempt', encoding='utf-8')
    reuse_report = inv_drafts.collect(reuse_src, 's05', {}, age=False, trace_sessions=(parent_sid,))
    assert any(row['id'] == 'tainted-note' for row in reuse_report['refused'])
    assert (inv_drafts.archive / 'tainted-note' / 'memo.md').read_text(encoding='utf-8') == 'aborted observation'
    assert inv_drafts.promote(['tainted-note'], 's05') == []
    # Spectator projection matches: tainted-note is archived/abandoned, clean-note remains active/open.
    viewer_resp = viewer_drafts((('main', inv_repo.state),), 'main', 0, 20, None)
    assert viewer_resp['source_status'] == 'available'
    by_id = {row['id']: (row['bucket'], row['state']) for row in viewer_resp['items']}
    assert by_id['tainted-note'] == ('archived', 'abandoned')
    assert by_id['clean-note'] == ('active', 'open')

    # 13. knowledge_export CLI enforces the same <runtime>/state/knowledge source rule as launch preflight.
    rt_root = tmp_path / 'export-runtime'
    outside_repo = Repository(tmp_path / 'outside-export-repo', 'cdda')
    outside_repo.ensure()
    inside_repo = Repository(rt_root / 'state' / 'knowledge', 'cdda')
    inside_repo.ensure()
    with pytest.raises(SystemExit):
        knowledge_export.main([
            str(outside_repo.path), '--version', 'v0', '--package', str(tmp_path / 'outside-pkg'),
            '--runtime', str(rt_root), '--world', 'w', '--lineage', 'l',
        ])
    inside_pkg = tmp_path / 'inside-pkg'
    knowledge_export.main([
        str(inside_repo.path), '--version', 'v0', '--package', str(inside_pkg),
        '--runtime', str(rt_root), '--world', 'w', '--lineage', 'l',
    ])
    assert (inside_pkg / 'delivered-knowledge.json').is_file()

    # 14. Concurrent edit to failed userdir during sync_tree is caught after rename before installing parent.
    from unittest.mock import patch
    from tools.lineage_head import boundary as cb
    parent_snap = tmp_path / 'parent-snap'
    parent_snap.mkdir()
    (parent_snap / 'save.txt').write_text('parent-bytes', encoding='utf-8')
    parent_sha = cb.userdir_digest(parent_snap)
    live_ud = tmp_path / 'live-ud'
    live_ud.mkdir()
    (live_ud / 'save.txt').write_text('aborted-bytes', encoding='utf-8')
    aborted_sha = cb.userdir_digest(live_ud)
    arch_ud = tmp_path / 'arch-ud'
    orig_sync_tree = cb.sync_tree

    def mutate_during_sync(path):
        orig_sync_tree(path)
        (Path(path) / 'save.txt').write_text('concurrent-edit', encoding='utf-8')

    with patch.object(cb, 'sync_tree', side_effect=mutate_during_sync):
        with pytest.raises(ValueError):
            Lineage._restore_aborted_userdir(live_ud, arch_ud, parent_snap, parent_sha, aborted_sha, recorded=False)
    # Edited bytes remain preserved at archive; parent was NOT installed at live_ud.
    assert not live_ud.exists()
    assert (arch_ud / 'save.txt').read_text(encoding='utf-8') == 'concurrent-edit'

    # 15. Snapshot prune verifies candidate digest before rmtree and retains any divergent directory.
    prune_lineage = Lineage(runtime, 'c' * 32)
    prune_snaps = prune_lineage.path / 'save-snapshots'
    prune_snaps.mkdir(parents=True)
    # Matching snapshot is pruned cleanly.
    match_dir = prune_snaps / aborted_sha
    match_dir.mkdir()
    (match_dir / 'save.txt').write_text('aborted-bytes', encoding='utf-8')
    prune_lineage._reclaim_speculative_snapshot(aborted_sha, parent_sha)
    assert not match_dir.exists()
    # Divergent snapshot (extra/modified file) is retained rather than deleted.
    match_dir.mkdir()
    (match_dir / 'save.txt').write_text('aborted-bytes', encoding='utf-8')
    (match_dir / 'extra.txt').write_text('divergent-data', encoding='utf-8')
    prune_lineage._reclaim_speculative_snapshot(aborted_sha, parent_sha)
    assert (match_dir / 'extra.txt').read_text(encoding='utf-8') == 'divergent-data'

    # 16. Interrupted draft archive publishes to drafts-archive and moves drafts/<id> into staging
    # atomically before recursive deletion, so crashes before rename OR during rmtree never leave a
    # half-deleted active draft or block unrelated drafts in the spectator.
    crash_repo = Repository(tmp_path / 'draft-crash', 'cdda')
    crash_repo.ensure()
    crash_drafts = Drafts(crash_repo.state)
    crash_src = tmp_path / 'crash-src'
    (crash_src / 'crash-tainted').mkdir(parents=True)
    (crash_src / 'crash-tainted' / 'memo.md').write_text('tainted', encoding='utf-8')
    crash_drafts.collect(crash_src, 's02', {}, age=False, trace_sessions=(aborted_sid,))
    crash_clean_src = tmp_path / 'crash-clean-src'
    (crash_clean_src / 'crash-clean').mkdir(parents=True)
    (crash_clean_src / 'crash-clean' / 'memo.md').write_text('clean', encoding='utf-8')
    crash_drafts.collect(crash_clean_src, 's01', {}, age=False, trace_sessions=(parent_sid,))
    # (a) Crash after write_generation, BEFORE moving active dir out of drafts/:
    with patch('harness.curator.containers.Path.rename', side_effect=OSError('crash before move')):
        with pytest.raises(OSError, match='crash before move'):
            crash_drafts.invalidate_sessions({aborted_sid})
    assert (crash_drafts.root / 'crash-tainted').is_dir()
    assert (crash_drafts.archive / 'crash-tainted' / 'manifest.json').is_file()
    # Both live Drafts.list() and the spectator treat the durable archive as authoritative (no active duplicate).
    assert [m['id'] for m in crash_drafts.list()] == ['crash-clean']
    mid_resp = viewer_drafts((('crash', crash_repo.state),), 'crash', 0, 20, None)
    assert mid_resp['source_status'] == 'available'
    assert [(r['id'], r['bucket'], r['state']) for r in mid_resp['items']] == [
        ('crash-clean', 'active', 'open'),
        ('crash-tainted', 'archived', 'abandoned'),
    ]
    # (b) Retry moves drafts/<id> into staging atomically; crash DURING rmtree of staging copy still
    # leaves drafts/ completely clean and next Drafts() init discards the tmp-* staging directory.
    with patch('harness.curator.containers.shutil.rmtree', side_effect=OSError('crash during staging rmtree')):
        with pytest.raises(OSError, match='crash during staging rmtree'):
            crash_drafts.invalidate_sessions({aborted_sid})
    assert not (crash_drafts.root / 'crash-tainted').exists()
    assert (crash_drafts.archive / 'crash-tainted' / 'manifest.json').is_file()
    assert any(p.name.startswith('tmp-') for p in crash_drafts.staging.iterdir())
    # Next Drafts() init cleans staging and recovery retry succeeds cleanly.
    reopened_drafts = Drafts(crash_repo.state)
    assert not any(p.name.startswith('tmp-') for p in reopened_drafts.staging.iterdir())
    assert reopened_drafts.invalidate_sessions({aborted_sid}) == []
    post_resp = viewer_drafts((('crash', crash_repo.state),), 'crash', 0, 20, None)
    assert post_resp['source_status'] == 'available'
    assert {r['id']: (r['bucket'], r['state']) for r in post_resp['items']} == {
        'crash-clean': ('active', 'open'),
        'crash-tainted': ('archived', 'abandoned'),
    }

    # 17. Stale Git ref lock (e.g. refs/tags/v2.lock left by a crash during tag publication) is
    # surfaced with its exact blocking lock path instead of generic 'publication failed', and retry
    # succeeds once the operator removes the stale lock.
    lock_repo = Repository(tmp_path / 'ref-lock-repo', 'cdda')
    lock_repo.ensure()
    lock_sub = tmp_path / 'sub-ref-lock'
    lock_sub.mkdir()
    lock_frame = f'{aborted_sid}-1'
    (lock_sub / 'submission.json').write_text(json.dumps(dict(
        schema='curator-submission/5', base_version='v0', summary='Add lock fact',
        changes=[dict(op='add_fact', fact=dict(
            schema='curator-fact/8', record='fact', id='lock-fact',
            statement_kind='observation', subject='door',
            text='Fact for lock test.', scope={}, tags=['world'], links=[],
            citations=[lock_frame],
        ))],
    )), encoding='utf-8')
    lock_v1 = curator_gate.gate(
        lock_repo, lock_sub, session_id='s02',
        window_frames={lock_frame: dict(session='s02', actor='actor-1', step=1, order=[1, 1, 1])},
        coverage=dict(schema='curator-coverage/2', session='s02', actor='actor-1', last_step=1),
        session_kind='admission',
        session_labels={aborted_sid: dict(name='s02', world='w', lineage='l', parent=None,
                                          session_ordinal=1, context={})},
    )
    assert lock_v1['status'] == 'published' and lock_v1['version'] == 'v1'
    tag_lock = lock_repo.path / '.git' / 'refs' / 'tags' / 'v2.lock'
    tag_lock.parent.mkdir(parents=True, exist_ok=True)
    tag_lock.write_text('', encoding='utf-8')
    blocked_verdict = curator_gate.restore_aborted_session(
        lock_repo, target='v0', session_id=aborted_sid, claim_id='claim-ref-lock',
    )
    assert blocked_verdict['status'] == 'rejected'
    assert any('stale Git ref lock' in d and 'v2.lock' in d for d in blocked_verdict['diagnostics'])
    tag_lock.unlink()
    retried_verdict = curator_gate.restore_aborted_session(
        lock_repo, target='v0', session_id=aborted_sid, claim_id='claim-ref-lock',
    )
    assert retried_verdict['status'] == 'published' and retried_verdict['version'] == 'v2'

    # 18. Empty trace_sessions=[] is refused uniformly by sidecar validation, live Drafts, and spectator.
    from harness.curator import containers
    from harness.trace import sidecar
    empty_repo = Repository(tmp_path / 'empty-trace-draft', 'cdda')
    empty_repo.ensure()
    empty_dir = empty_repo.state / 'drafts' / 'no-trace'
    empty_dir.mkdir(parents=True)
    empty_manifest = dict(
        schema='curator-draft-manifest/2', id='no-trace', kind='draft', owner_role='curator',
        inputs=dict(created_by_session='s01'), pinned={}, budgets=dict(max_bytes=1024),
        lifecycle=dict(state='open', untouched_sessions=0, last_touched_session='s01'),
        provenance=dict(sessions=['s01'], trace_sessions=[]),
        retention=dict(policy='stale after 2 untouched sessions, abandoned after 2 more'),
    )
    (empty_dir / 'manifest.json').write_text(json.dumps(empty_manifest), encoding='utf-8')
    with pytest.raises(sidecar.ManifestError):
        sidecar.validate(empty_manifest)
    with pytest.raises(containers.UnsafeTree, match='manifest invalid'):
        Drafts(empty_repo.state).list()
    empty_resp = viewer_drafts((('empty', empty_repo.state),), 'empty', 0, 20, None)
    assert empty_resp['source_status'] == 'unsupported' and empty_resp['items'] == []

    # 19. reconcile_archived() refuses a corrupt or mismatched archive instead of deleting the active copy,
    # and read_drafts() never reports a draft ID twice even if archival publishes between scanning `drafts`
    # and `drafts-archive`.
    bad_arch_repo = Repository(tmp_path / 'bad-arch-draft', 'cdda')
    bad_arch_repo.ensure()
    bad_arch_drafts = Drafts(bad_arch_repo.state)
    bad_src = tmp_path / 'bad-arch-src'
    (bad_src / 'guarded').mkdir(parents=True)
    (bad_src / 'guarded' / 'memo.md').write_text('verified active copy', encoding='utf-8')
    bad_arch_drafts.collect(bad_src, 's01', {}, age=False, trace_sessions=(parent_sid,))
    # Corrupt archive manifest must fail closed and preserve the active copy.
    (bad_arch_drafts.archive / 'guarded').mkdir(parents=True)
    (bad_arch_drafts.archive / 'guarded' / 'manifest.json').write_text('{corrupt', encoding='utf-8')
    with pytest.raises(containers.UnsafeTree, match='manifest invalid'):
        bad_arch_drafts.reconcile_archived()
    assert (bad_arch_drafts.root / 'guarded' / 'memo.md').read_text(encoding='utf-8') == 'verified active copy'
    # Valid manifest with diverging payload must also fail closed and preserve the active copy.
    good_arch_manifest = json.loads((bad_arch_drafts.root / 'guarded' / 'manifest.json').read_text(encoding='utf-8'))
    good_arch_manifest['lifecycle']['state'] = 'abandoned'
    (bad_arch_drafts.archive / 'guarded' / 'manifest.json').write_text(json.dumps(good_arch_manifest), encoding='utf-8')
    (bad_arch_drafts.archive / 'guarded' / 'memo.md').write_text('truncated', encoding='utf-8')
    with pytest.raises(containers.UnsafeTree, match='archived payload differs'):
        bad_arch_drafts.reconcile_archived()
    assert (bad_arch_drafts.root / 'guarded' / 'memo.md').read_text(encoding='utf-8') == 'verified active copy'
    # Concurrent archival interleaving in spectator: archive appears AFTER `drafts` scan and BEFORE
    # `drafts-archive` scan; spectator must still report `guarded` exactly once as archived.
    import harness.viewer.curator as viewer_curator
    (bad_arch_drafts.archive / 'guarded' / 'manifest.json').unlink()
    (bad_arch_drafts.archive / 'guarded' / 'memo.md').unlink()
    (bad_arch_drafts.archive / 'guarded').rmdir()
    orig_rooted_entries = viewer_curator.rooted_entries

    def interleaved_rooted_entries(root_fd, *parts):
        result = orig_rooted_entries(root_fd, *parts)
        if parts == ('drafts',):
            (bad_arch_drafts.archive / 'guarded').mkdir(parents=True, exist_ok=True)
            (bad_arch_drafts.archive / 'guarded' / 'manifest.json').write_text(
                json.dumps(good_arch_manifest), encoding='utf-8',
            )
            (bad_arch_drafts.archive / 'guarded' / 'memo.md').write_text('verified active copy', encoding='utf-8')
        return result

    with patch.object(viewer_curator, 'rooted_entries', side_effect=interleaved_rooted_entries):
        interleaved_resp = viewer_drafts((('race', bad_arch_repo.state),), 'race', 0, 20, None)
    assert interleaved_resp['source_status'] == 'available'
    assert [(r['id'], r['bucket'], r['state']) for r in interleaved_resp['items']] == [
        ('guarded', 'archived', 'abandoned'),
    ]

    # 20. A promoted archive missing `promoted_by_session` fails shared draft validation in both
    # reconcile_archived() (preserving the active copy) and the spectator.
    bad_prom = json.loads((bad_arch_drafts.root / 'guarded' / 'manifest.json').read_text(encoding='utf-8'))
    bad_prom['lifecycle']['state'] = 'promoted'
    bad_prom['lifecycle'].pop('promoted_by_session', None)
    (bad_arch_drafts.archive / 'guarded' / 'manifest.json').write_text(json.dumps(bad_prom), encoding='utf-8')
    with pytest.raises(containers.UnsafeTree, match='manifest invalid'):
        bad_arch_drafts.reconcile_archived()
    assert (bad_arch_drafts.root / 'guarded' / 'memo.md').read_text(encoding='utf-8') == 'verified active copy'
    prom_resp = viewer_drafts((('prom', bad_arch_repo.state),), 'prom', 0, 20, None)
    assert prom_resp['source_status'] == 'unsupported' and prom_resp['items'] == []

    # 21. Symlinked game repository under <knowledge_root>/<game> is rejected by both live_runner
    # config validation and Repository recovery/reconcile so recovery can never mutate an external repo.
    sym_rt = tmp_path / 'sym-rt'
    ext_repo = Repository(tmp_path / 'external-target', 'cdda')
    ext_repo.ensure()
    (ext_repo.path / 'untracked.txt').write_text('precious outside data', encoding='utf-8')
    sym_kroot = sym_rt / 'state' / 'knowledge' / 'redirected'
    sym_kroot.mkdir(parents=True)
    (sym_kroot / 'cdda').symlink_to(ext_repo.path, target_is_directory=True)
    sym_cfg_path = tmp_path / 'sym-curator-cfg.json'
    sym_cfg_path.write_text(json.dumps(dict(
        schema=live_runner.CONFIG_SCHEMA, arm='terra',
        knowledge_root=str(sym_kroot), binding_id='cdda',
    )), encoding='utf-8')
    with pytest.raises(live_runner.ConfigError, match='symlink'):
        live_runner.read_config(sym_cfg_path, sym_rt)
    sym_repo = Repository(sym_kroot, 'cdda')
    from harness.curator.knowledge import KnowledgeError
    with pytest.raises(KnowledgeError, match='symlink'):
        sym_repo.reconcile()
    with pytest.raises(KnowledgeError, match='symlink'):
        curator_gate.restore_aborted_session(sym_repo, target='v0', session_id=aborted_sid, claim_id='claim-sym')
    assert (ext_repo.path / 'untracked.txt').read_text(encoding='utf-8') == 'precious outside data'

    # 22. Operation-level automatic fence (`operation_incomplete`) qualifies as a non-takeover fence
    # and preserves automatic_fence_pause_id for recovery.
    from harness.computer.channel import NON_TAKEOVER_FENCE_CAUSES, non_takeover_fence
    assert 'operation_incomplete' in NON_TAKEOVER_FENCE_CAUSES
    assert non_takeover_fence(dict(
        cause='operation_incomplete', reason='Input partial: stale rejection',
        requested_wall=1.0, requested_monotonic=1.0,
    )) is True

    # 23. Redirected Git commondir, pre-existing destination symlinks on v0 ensure(), and symlinked
    # intermediate repository aliases are all rejected before any read or write.
    cd_repo = Repository(tmp_path / 'commondir-repo', 'cdda')
    cd_repo.ensure()
    (cd_repo.path / '.git' / 'commondir').write_text(str(ext_repo.path / '.git') + '\n', encoding='utf-8')
    with pytest.raises(KnowledgeError, match='common directory'):
        cd_repo.snapshots()
    with pytest.raises(KnowledgeError, match='common directory'):
        cd_repo.reconcile()
    # Destination symlink inside an uninitialized directory must NOT be truncated by ensure().
    outside_victim = tmp_path / 'victim-facts.jsonl'
    outside_victim.write_text('do not truncate me\n', encoding='utf-8')
    sym_file_root = tmp_path / 'sym-file-repo'
    (sym_file_root / 'cdda').mkdir(parents=True)
    (sym_file_root / 'cdda' / 'facts.jsonl').symlink_to(outside_victim)
    with pytest.raises(KnowledgeError, match='symlink'):
        Repository(sym_file_root, 'cdda').ensure()
    assert outside_victim.read_text(encoding='utf-8') == 'do not truncate me\n'
    # Symlinked intermediate alias inside <runtime>/state/knowledge/ must be rejected before resolve().
    alias_rt = tmp_path / 'alias-rt'
    real_kroot = alias_rt / 'state' / 'knowledge' / 'real-line'
    real_repo = Repository(real_kroot, 'cdda')
    real_repo.ensure()
    alias_link = alias_rt / 'state' / 'knowledge' / 'alias-line'
    alias_link.symlink_to(real_kroot, target_is_directory=True)
    with pytest.raises(ValueError, match='symbolic links'):
        knowledge_export.validate_live_knowledge_repository(alias_link / 'cdda', alias_rt)
    alias_cfg = tmp_path / 'alias-curator-cfg.json'
    alias_cfg.write_text(json.dumps(dict(
        schema=live_runner.CONFIG_SCHEMA, arm='terra',
        knowledge_root=str(alias_link), binding_id='cdda',
    )), encoding='utf-8')
    with pytest.raises(live_runner.ConfigError, match='symbolic links'):
        live_runner.read_config(alias_cfg, alias_rt)

    # 24. Operator restore() rejects a symlinked <game>.state directory before creating lock or
    # modifying gate.jsonl in the linked target directory.
    linked_state_target = tmp_path / 'linked-state-target'
    linked_state_target.mkdir()
    (linked_state_target / 'gate.jsonl').write_text('untouched\n', encoding='utf-8')
    sym_state_root = tmp_path / 'sym-state-root'
    sym_state_repo = Repository(sym_state_root, 'cdda')
    sym_state_repo.ensure()
    if sym_state_repo.state.exists():
        import shutil
        shutil.rmtree(sym_state_repo.state)
    sym_state_repo.state.symlink_to(linked_state_target, target_is_directory=True)
    with pytest.raises(KnowledgeError, match='symlink'):
        curator_gate.restore(sym_state_repo, expected_base='v0', target='v0')
    assert not (linked_state_target / 'lock').exists()
    assert (linked_state_target / 'gate.jsonl').read_text(encoding='utf-8') == 'untouched\n'

    # 25. Standalone curator session refuses a symlinked lock file without truncating its target,
    # and export() coordinates with the repository lock so rollback cannot race package publication.
    from harness.curator import session as curator_session
    lock_victim = tmp_path / 'lock-victim.txt'
    lock_victim.write_text('keep intact\n', encoding='utf-8')
    sym_lock_repo = Repository(tmp_path / 'sym-lock-repo', 'cdda')
    sym_lock_repo.ensure()
    sym_lock_repo.state.mkdir(parents=True, exist_ok=True)
    (sym_lock_repo.state / 'lock').symlink_to(lock_victim)
    with pytest.raises((curator_session.SessionError, KnowledgeError), match='symlink|cannot open curator lock'):
        curator_session.run_session(sym_lock_repo, [], curator_session.SessionConfig(argv=('true',)))
    assert lock_victim.read_text(encoding='utf-8') == 'keep intact\n'
    (sym_lock_repo.state / 'lock').unlink()
    with curator_gate.hold_repository_lock(sym_lock_repo):
        with pytest.raises(ValueError, match='Another curator session'):
            knowledge_export.export(tmp_path / 'blocked-export', sym_lock_repo, version='v0', world='w', lineage='l')

    # 26. Parent traversal before normalization, obsolete lock inode replacement during flock, and
    # lazy page-only draft_projection in read_drafts are all enforced.
    with pytest.raises(ValueError, match='parent traversal'):
        knowledge_export.validate_live_knowledge_repository(
            alias_link / '..' / 'real-line' / 'cdda', alias_rt,
        )
    dotdot_cfg = tmp_path / 'dotdot-curator-cfg.json'
    dotdot_cfg.write_text(json.dumps(dict(
        schema=live_runner.CONFIG_SCHEMA, arm='terra',
        knowledge_root=str(alias_link / '..' / 'real-line'), binding_id='cdda',
    )), encoding='utf-8')
    with pytest.raises(live_runner.ConfigError, match='parent traversal'):
        live_runner.read_config(dotdot_cfg, alias_rt)
    # Lock inode replacement during flock must fail closed.
    import fcntl as _fcntl
    orig_flock = _fcntl.flock

    def replace_lock_on_flock(file_obj, op):
        orig_flock(file_obj, op)
        if op & _fcntl.LOCK_EX:
            (sym_lock_repo.state / 'lock').unlink()
            (sym_lock_repo.state / 'lock').write_text('replaced', encoding='utf-8')

    with patch.object(curator_gate.fcntl, 'flock', side_effect=replace_lock_on_flock):
        with pytest.raises(KnowledgeError, match='replaced during lock acquisition'):
            with curator_gate.hold_repository_lock(sym_lock_repo):
                pass
    # Draft pagination projects ONLY the requested page (never unrequested rows).
    page_repo = Repository(tmp_path / 'page-only-repo', 'cdda')
    page_repo.ensure()
    page_drafts = containers.Drafts(page_repo.state)
    page_src = tmp_path / 'page-draft-src'
    for dname in ('a', 'b', 'c'):
        (page_src / dname).mkdir(parents=True)
        (page_src / dname / 'memo.md').write_text(f'memo {dname}', encoding='utf-8')
    page_drafts.collect(page_src, 's01', {}, age=False, trace_sessions=(parent_sid,))
    projected_ids: list[str] = []
    orig_projection = viewer_curator.draft_projection

    def spy_projection(manifest, directory, draft_id):
        projected_ids.append(draft_id)
        return orig_projection(manifest, directory, draft_id)

    from harness.viewer.catalog import ViewError
    with patch.object(viewer_curator, 'draft_projection', side_effect=spy_projection):
        first_page = viewer_drafts((('paged', page_repo.state),), 'paged', 0, 1, None)
        assert [r['id'] for r in first_page['items']] == ['a']
        assert projected_ids == ['a']
        projected_ids.clear()
        page_resp = viewer_drafts((('paged', page_repo.state),), 'paged', 1, 1, first_page['snapshot']['sha256'])
        assert page_resp['source_status'] == 'available'
        assert [r['id'] for r in page_resp['items']] == ['b']
        assert projected_ids == ['b']
        # Stale snapshot digest fails with 409 source_changed BEFORE any draft_projection runs.
        projected_ids.clear()
        with pytest.raises(ViewError) as stale_err:
            viewer_drafts((('paged', page_repo.state),), 'paged', 1, 1, '0' * 64)
        assert stale_err.value.status == 409 and stale_err.value.code == 'source_changed'
        assert projected_ids == []
