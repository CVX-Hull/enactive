"""`tools.campaign_evidence package`: a campaign's Q4 receipts sealed from sealed session bundles.

Each session is a real `harness.computer.store.SessionStore` sealed the way the custodian seals it, then sealed
into a temporary evidence store with the campaign-agnostic `tools.evidence seal`. Packaging must either seal one
new study that `tools.evidence verify --full` accepts, or refuse with nothing sealed and no staging left behind.
No game, no provider.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from tools import campaign_evidence, evidence
from tools.campaign_evidence import PackageError, package
from tests.test_trace_projection import record_package
from tests.test_trace_stores import Run, png

CITED = ['docs/overview.md']
SESSION = 'a' * 32
OTHER = 'b' * 32
RECEIPTS = 'campaign/receipts'


def where(tmp_path: Path) -> dict:
    return dict(store=tmp_path/'store', manifests=tmp_path/'manifests')


def _frame(run: Run, seq: int, request_kind: str) -> str:
    """Retain one frame for operation `seq`, named by a received native intent."""
    source_id = f'{run.session}-{seq}'
    data = png((seq * 11 % 256, 40, 90))
    (run.directory/'sources'/f'{source_id}.png').write_bytes(data)
    meta = json.dumps(dict(source_id=source_id, sha256=hashlib.sha256(data).hexdigest()))
    with run.store.connection:
        run.store.connection.execute('INSERT INTO sources(id,op_seq,created_wall,metadata,bytes) VALUES(?,?,?,?,?)',
                                     (source_id, seq, run.wall, meta, len(data)))
        run.store.connection.execute(
            "INSERT INTO native_intents(id,operation,op_seq,request_kind,action_index,receipt,source,timing) "
            "VALUES(?,?,?,?,?,'{}',?,'{}')",
            (f'n-{seq}', f'op-{seq}', seq, request_kind, 0 if request_kind == 'input' else None, source_id))
    return source_id


def _operation(run: Run, kind: str) -> str:
    """One settled operation of `kind` whose final record names the frame captured after it."""
    run.actor('actor-1')
    run.count += 1
    run.wall += 1
    actions = [dict(type='key', key='RIGHT', modifiers=[])] if kind == 'input' else []
    seq = run.store.begin(dict(operation_id=f'op-{run.count}', actor_id='actor-1', kind=kind, created_wall=run.wall),
                          actions, deadline=1e12)
    source_id = _frame(run, seq, kind)
    run.store.finish(dict(operation_id=f'op-{run.count}', actor_id='actor-1', status='completed',
                          source=dict(source_id=source_id)))
    return source_id


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _put(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value))


def closed_session(root: Path, name: str, session: str, *, recovered=None) -> tuple[Path, list[str]]:
    """A complete closed `campaign-run/20` session under `root/name/run`: an observation, then two inputs, sealed,
    with the actor's frozen inputs and trace, the driver summary, the receipt and the terminal that binds it."""
    base = root/name
    base.mkdir(parents=True)
    run = Run(base, session)
    frames = [_operation(run, kind) for kind in ('observe', 'input', 'input')]
    final_index = 2 if recovered is not None else 1
    if recovered is not None:
        run.store.set_actor_stage('actor-1', 'sealed' if recovered == 'stage' else 'quiescent')
        run.actor('actor-2')
        if recovered == 'unsettled':
            with run.store.connection as db:
                db.execute('UPDATE operations SET settled=0 WHERE seq=1')
    store_seal = run.store.seal_and_close()
    directory = run.directory
    record_package(directory, session_id=session)
    rows = []
    for index in range(1, final_index + 1):
        actor_id = f'actor-{index}'
        actor = directory/'actors'/actor_id
        actor.mkdir(parents=True)
        inputs = {
            'actor.json': json.dumps(dict(schema='player-adapter/2', session=session, actor_id=actor_id)),
            'route.json': json.dumps(dict(schema='player-host/20', model='test/model')),
            'mcp.json': json.dumps(dict(mcpServers={})),
            'context.txt': 'Guide.', 'prompt.txt': 'Play.', 'opening.txt': 'Begin.',
            'delivered-knowledge.json': json.dumps(dict(schema='delivered-knowledge/7', units=[])),
            'working-state.json': json.dumps(dict(schema='player-working-state/5', items=[])),
            'source-availability.json': json.dumps(dict(schema='player-source-availability/1', session=session,
                                                        indexed=[], available=[])),
        }
        for filename, content in inputs.items():
            (actor/filename).write_text(content)
        _put(actor/'frozen.json', dict(schema='player-host-inputs/10', session=session, actor_id=actor_id,
                                       knowledge_updates=None, files={n: _sha(actor/n) for n in inputs}))
        predecessor = index < final_index
        settlement = dict(type='settled', ok=not predecessor and recovered != 'final-failure',
                          reason='provider-error' if predecessor else 'external_stop_complete',
                          requests=1, player_requests=1, spent_usd='0.000000')
        trace_settlement = dict(settlement, reason='request-timeout') if predecessor and recovered == 'trace' else settlement
        (actor/'host.jsonl').write_text(
            json.dumps(dict(type='host-start', schema='player-host/20', telemetry_version=20,
                            session=session, actor_id=actor_id)) + '\n' + json.dumps(trace_settlement) + '\n')
        (actor/'player-final.txt').write_text('')
        record = dict(index=index, actor_id=actor_id, settled=settlement, handoff=None, player_finish=None,
                      cleanup=dict(process_absent=True, group_absent=True, signals=[]),
                      observed_attempts=1, unreported_attempts=0, spend_complete=True, reported_usd='0.000000')
        if predecessor:
            record['recovery'] = dict(reason=settlement['reason'], successor_index=2)
            if recovered == 'successor':
                record['recovery']['successor_index'] = 3
            if recovered == 'reason':
                record['recovery']['reason'] = 'request-timeout'
            if recovered in {'handoff', 'player_finish', 'orchestration_error'}:
                record[recovered] = {'refused': True}
            if recovered == 'trace_error':
                record['trace_error'] = 'ValueError'
            if recovered == 'signals':
                record['cleanup']['signals'] = ['SIGTERM']
        _put(actor/'driver-receipt.json', record)
        rows.append(dict(actor_id=actor_id, ref=f'actors/{actor_id}/driver-receipt.json',
                         sha256=_sha(actor/'driver-receipt.json')))
    (directory/'actors.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))
    _put(directory/'driver.json', dict(
        schema='player-driver/12', session=session, outcome='orderly_stop', finish_up=None, actor_count=final_index,
        last_actor=rows[-1], actor_index_sha256=_sha(directory/'actors.jsonl'), board_tip=None,
        operation_tail=dict(actor_id='actor-1', op_seq=3, operation='op-3'),
        settled_through=store_seal['settled_through'], terminal_unacknowledged_input=None))
    _put(directory/'receipt.json', dict(
        schema='campaign-receipt/11', session=session, manifest_sha256=_sha(directory/'manifest.json'),
        started_at=1.0, ended_at=2.0, outcome='orderly_stop', pause=False, spend=None, save_evidence_ref=None,
        custody=dict(native_absence_verified=True, normal_native_exit_zero=True, deciding_hosts_quiescent=True,
                     input_authority_revoked=True),
        driver_ref=dict(ref='driver.json', sha256=_sha(directory/'driver.json'), actor_count=final_index),
        store_seal=store_seal))
    _put(directory/'watch-terminal.json', dict(
        schema='campaign-watch-terminal/5', session=session, claim_id='e' * 32,
        manifest_sha256=_sha(directory/'manifest.json'), outcome='orderly_stop', ended_at=2.0,
        receipt_sha256=_sha(directory/'receipt.json'), receipt_ref='receipt.json', pause_requested=False,
        reason=None))
    return base, frames


def sealed_session(tmp_path: Path, study: str, session: str, *, damage=None) -> list[str]:
    base, frames = closed_session(tmp_path/'sessions', study, session)
    if damage is not None:
        damage(base/'run', frames)
    evidence.seal(study, [('.', base, f'.runtime/{study}@fixture')], CITED, 'session bundle', **where(tmp_path))
    return frames


def sealed_studies(tmp_path: Path) -> set[str]:
    return set(evidence.read_index(where(tmp_path)['manifests'])['studies'])


def test_complete_session_accepts_verified_recovered_predecessor(tmp_path):
    base, _ = closed_session(tmp_path, 'recovered', SESSION, recovered='valid')
    run, manifest = campaign_evidence.complete_session(base)
    assert run == base/'run'
    assert manifest['session'] == SESSION


@pytest.mark.parametrize('case,match', [
    ('successor', 'no verified recovery'),
    ('reason', 'no verified recovery'),
    ('handoff', 'no verified recovery'),
    ('player_finish', 'no verified recovery'),
    ('orchestration_error', 'no verified recovery'),
    ('trace_error', 'no verified recovery'),
    ('signals', 'no verified recovery'),
    ('stage', 'no verified recovery'),
    ('unsettled', 'no verified recovery'),
    ('trace', 'terminal settled event differs'),
    ('final-failure', 'final actor settled ok=False'),
])
def test_complete_session_refuses_unverified_recovery_or_final_failure(tmp_path, case, match):
    base, _ = closed_session(tmp_path, 'recovered', SESSION, recovered=case)
    with pytest.raises(ValueError, match=match):
        campaign_evidence.complete_session(base)


def test_package_seals_q4_receipts_that_verify_and_cover_every_input(tmp_path):
    sealed_session(tmp_path, 'session-one', SESSION)
    sealed_session(tmp_path, 'session-two', OTHER)
    staging = tmp_path/'staging'
    entry = package('campaign-q4', ['session-one', 'session-two'], CITED, 'Q4 receipts', **where(tmp_path),
                    staging_root=staging, origin='tools.campaign_evidence package@fixture')
    assert entry['files'] == 3 and entry['sources'] == {'.': 'tools.campaign_evidence package@fixture'}
    assert not any(staging.iterdir())
    assert evidence.verify(full=True, expected=True, studies=['campaign-q4'], **where(tmp_path)) == (
        [], ['campaign-q4: 3 files verified (every hash)'])
    receipts = where(tmp_path)['store']/'campaign-q4'/RECEIPTS
    assert sorted(path.name for path in receipts.iterdir()) == [
        'frame-pair-reconciliation.json', 'sessions-verify-full.txt', 'trace-projection-4-summary.json']
    assert (receipts/'sessions-verify-full.txt').read_text() == (
        'Evidence: session-one: 23 files verified (every hash)\n'
        'Evidence: session-two: 23 files verified (every hash)\n')
    pairs = json.loads((receipts/'frame-pair-reconciliation.json').read_bytes())
    assert pairs['schema'] == campaign_evidence.FRAME_PAIR_SCHEMA
    assert [row['session_bundle'] for row in pairs['sessions']] == ['session-one', 'session-two']
    assert (pairs['settled_computer_input_ops'], pairs['retained_pre_action_post_pairs']) == (4, 4)
    assert pairs['all_pairs_covered'] is True and pairs['coverage_pct'] == 100.0
    assert pairs['missing_source_files'] == pairs['sha_mismatches'] == pairs['evicted_count'] == 0
    trace = json.loads((receipts/'trace-projection-4-summary.json').read_bytes())
    assert trace['schema'] == campaign_evidence.TRACE_RECEIPT_SCHEMA
    assert trace['sessions'] == ['session-one', 'session-two'] and trace['secret_guard'] == 'passed'
    assert trace['forbidden_filenames'] == []
    assert not any(trace['forbidden_leakage_hits_excluding_public_guide'].values())
    with pytest.raises(PackageError, match='already sealed'):
        package('campaign-q4', ['session-one'], CITED, 'again', **where(tmp_path), staging_root=staging, origin='o')


def test_an_evicted_frame_is_counted_not_refused(tmp_path):
    def evict_first_input_frame(run, frames):
        import sqlite3  # noqa: PLC0415

        with sqlite3.connect(run/'session.sqlite3') as db:
            db.execute("UPDATE sources SET state='evicted' WHERE id=?", (frames[1],))
        db.close()
        (run/'sources'/f'{frames[1]}.png').unlink()

    sealed_session(tmp_path, 'session-one', SESSION, damage=evict_first_input_frame)
    package('campaign-q4', ['session-one'], CITED, 'Q4', **where(tmp_path), staging_root=tmp_path/'staging',
            origin='o')
    pairs = json.loads((where(tmp_path)['store']/'campaign-q4'/RECEIPTS/'frame-pair-reconciliation.json').read_bytes())
    assert (pairs['settled_computer_input_ops'], pairs['retained_pre_action_post_pairs']) == (2, 0)
    assert (pairs['missing_pre_count'], pairs['missing_post_count'], pairs['evicted_count']) == (1, 1, 1)
    assert pairs['all_pairs_covered'] is False


def _missing_frame(run, frames):
    (run/'sources'/f'{frames[1]}.png').unlink()


def _different_frame(run, frames):
    (run/'sources'/f'{frames[2]}.png').write_bytes(png((1, 2, 3)))


def _foreign_manifest(run, _frames):
    (run/'manifest.json').write_text(json.dumps(dict(schema='campaign-run/19', session=SESSION)))


def _unlink(*names):
    def damage(run, _frames):
        for name in names:
            (run/name).unlink()
    return damage


def _rebind_frozen(run, _frames):
    """An actor input file the frozen binding names is replaced after binding."""
    (run/'actors/actor-1/opening.txt').write_text('A different opening.')


def _unbound_availability(run, _frames):
    """A `/10` frozen record that does not bind the source availability sidecar."""
    path = run/'actors/actor-1/frozen.json'
    frozen = json.loads(path.read_bytes())
    del frozen['files']['source-availability.json']
    path.write_text(json.dumps(frozen))


def _extra_actor(run, _frames):
    """An actor directory the store, driver and index never admitted."""
    (run/'actors/actor-2').mkdir()
    (run/'actors/actor-2/prompt.txt').write_text('Play.')


def _store_seal_differs(run, _frames):
    receipt = json.loads((run/'receipt.json').read_bytes())
    receipt['store_seal'] = dict(receipt['store_seal'], settled_through=1)
    (run/'receipt.json').write_text(json.dumps(receipt))
    terminal = json.loads((run/'watch-terminal.json').read_bytes())
    terminal['receipt_sha256'] = _sha(run/'receipt.json')
    (run/'watch-terminal.json').write_text(json.dumps(terminal))


def _malformed_secret_guard(run, _frames):
    route = run/'actors/actor-1/route.json'
    route.write_text('{"broker_url": "http://127.0.0.1:1/cap/')
    frozen = json.loads((run/'actors/actor-1/frozen.json').read_bytes())
    frozen['files']['route.json'] = _sha(route)
    _put(run/'actors/actor-1/frozen.json', frozen)


def _foreign_source_id(run, _frames):
    import sqlite3  # noqa: PLC0415

    with sqlite3.connect(run/'session.sqlite3') as db:
        db.execute("INSERT INTO sources(id,op_seq,created_wall,metadata,bytes) VALUES('../../escape',1,1,'{}',0)")
    db.close()


@pytest.mark.parametrize(('damage', 'diagnostic'), [
    (_missing_frame, 'retained frame is missing or differs'),
    (_different_frame, 'SHA-256 differs from sealed metadata'),
    (_foreign_manifest, 'Unreadable session bundle'),
    (_unlink('receipt.json'), 'Unreadable session bundle.*receipt'),
    (_unlink('watch-terminal.json'), 'Unreadable session bundle.*watch-terminal'),
    (_unlink('actors/actor-1/host.jsonl'), 'Unreadable session bundle.*traces'),
    (_unlink('driver.json'), 'Unreadable session bundle.*driver.json'),
    (_unlink('actors/actor-1/source-availability.json'), 'Unreadable session bundle.*source-availability'),
    (_rebind_frozen, 'Unreadable session bundle.*opening.txt'),
    (_unbound_availability, 'Unreadable session bundle.*frozen.json'),
    (_extra_actor, 'Unreadable session bundle.*actor directories'),
    (_store_seal_differs, 'Unreadable session bundle.*store seal'),
    (_malformed_secret_guard, 'could not be produced.*secret-guard'),
    (_foreign_source_id, 'could not be produced.*not a frame of this session'),
], ids=['missing-frame', 'different-frame', 'foreign-manifest', 'missing-receipt', 'missing-terminal',
        'missing-host-trace', 'missing-driver', 'missing-availability', 'rebound-input', 'unbound-availability',
        'extra-actor', 'store-seal-differs', 'malformed-secret-guard', 'foreign-source-id'])
def test_unusable_session_evidence_refuses_the_whole_package(tmp_path, damage, diagnostic):
    sealed_session(tmp_path, 'session-one', SESSION, damage=damage)
    before = sealed_studies(tmp_path)
    staging = tmp_path/'staging'
    with pytest.raises(PackageError, match=diagnostic):
        package('campaign-q4', ['session-one'], CITED, 'Q4', **where(tmp_path), staging_root=staging, origin='o')
    assert sealed_studies(tmp_path) == before
    assert not (where(tmp_path)['store']/'campaign-q4').exists()
    assert not (where(tmp_path)['manifests']/'campaign-q4.sha256').exists()
    assert not staging.exists() or not any(staging.iterdir())


def test_unverified_or_unnamed_session_bundles_refuse_before_any_staging(tmp_path):
    sealed_session(tmp_path, 'session-one', SESSION)
    staging = tmp_path/'staging'
    tampered = where(tmp_path)['store']/'session-one'/'run'/'prompt-extra.txt'
    for studies, diagnostic in ((['session-absent'], 'not an indexed study'), ([], 'at least one'),
                                (['session-one', 'session-one'], 'named twice')):
        with pytest.raises(PackageError, match=diagnostic):
            package('campaign-q4', studies, CITED, 'Q4', **where(tmp_path), staging_root=staging, origin='o')
    tampered.parent.chmod(0o700)
    tampered.write_text('added after sealing')
    with pytest.raises(PackageError, match='do not verify'):
        package('campaign-q4', ['session-one'], CITED, 'Q4', **where(tmp_path), staging_root=staging, origin='o')
    with pytest.raises(PackageError, match='must be at most 80'):
        package('Campaign Q4', ['session-one'], CITED, 'Q4', **where(tmp_path), staging_root=staging, origin='o')
    assert sealed_studies(tmp_path) == {'session-one'} and not staging.exists()


def _refused_without_publication(tmp_path, studies, diagnostic):
    before = sealed_studies(tmp_path)
    staging = tmp_path/'staging'
    with pytest.raises(PackageError, match=diagnostic):
        package('campaign-q4', studies, CITED, 'Q4', **where(tmp_path), staging_root=staging, origin='o')
    assert sealed_studies(tmp_path) == before
    assert not (where(tmp_path)['store']/'campaign-q4').exists()
    assert not staging.exists() or not any(staging.iterdir())


def test_a_linked_study_root_is_refused(tmp_path):
    sealed_session(tmp_path, 'session-one', SESSION)
    store = where(tmp_path)['store']
    outside = tmp_path/'outside'
    (store/'session-one').chmod(0o700)
    (store/'session-one').rename(outside)
    outside.chmod(0o500)
    (store/'session-one').symlink_to(outside, target_is_directory=True)
    _refused_without_publication(tmp_path, ['session-one'], 'contained in the evidence store')


def test_a_removed_study_is_refused_even_with_a_leftover_directory(tmp_path):
    sealed_session(tmp_path, 'session-one', SESSION)
    path = where(tmp_path)['manifests']/'index.json'
    index = json.loads(path.read_bytes())
    index['studies']['session-one'].update(availability='removed', removed='fixture')
    path.write_text(json.dumps(index))
    _refused_without_publication(tmp_path, ['session-one'], "indexed as 'removed'")


@pytest.mark.parametrize('study', ['../session-one', 'Session-One', 'session-one/run', ''])
def test_invalid_session_study_names_are_refused_before_any_path_join(tmp_path, study):
    sealed_session(tmp_path, 'session-one', SESSION)
    _refused_without_publication(tmp_path, [study], 'session study name')


def test_receipts_that_fail_trial_verification_are_never_published(tmp_path, monkeypatch):
    sealed_session(tmp_path, 'session-one', SESSION)
    real = evidence.verify

    def verify(**kwargs):
        if kwargs['store'].name == 'trial-store':
            return ['campaign-q4: injected trial failure'], []
        return real(**kwargs)

    monkeypatch.setattr(campaign_evidence.evidence, 'verify', verify)
    _refused_without_publication(tmp_path, ['session-one'], 'do not verify before publication')
    assert not (where(tmp_path)['manifests']/'campaign-q4.sha256').exists()


def test_a_linked_study_root_is_refused_before_full_verification(tmp_path, monkeypatch):
    """R2 #1342 I5: symlinked study root is rejected before evidence.verify hashes or traverses it."""
    sealed_session(tmp_path, 'session-one', SESSION)
    store = where(tmp_path)['store']
    outside = tmp_path/'outside'
    (store/'session-one').chmod(0o700)
    (store/'session-one').rename(outside)
    outside.chmod(0o500)
    (store/'session-one').symlink_to(outside, target_is_directory=True)
    called = []
    monkeypatch.setattr(campaign_evidence.evidence, 'verify', lambda **kw: called.append(kw) or ([], []))
    _refused_without_publication(tmp_path, ['session-one'], 'contained in the evidence store')
    assert called == []


@pytest.mark.parametrize('case,match', [
    ('missing-actor-json', 'binding of every input'),
    ('foreign-claim-id', 'claim_id'),
    ('truncated-trace', 'terminal settled event'),
    ('incomplete-actor-receipt', 'actor driver receipt'),
])
def test_q4_refuses_incomplete_actor_inputs_foreign_claim_truncated_trace_or_malformed_receipt(tmp_path, case, match):
    """R2 #1342 B3: Q4 packaging rejects incomplete frozen inputs, foreign terminal claim, truncated trace, or stub receipt."""
    def damage(run, _frames):
        actor = run/'actors'/'actor-1'
        if case == 'missing-actor-json':
            frozen = json.loads((actor/'frozen.json').read_bytes())
            frozen['files'].pop('actor.json')
            (actor/'frozen.json').write_text(json.dumps(frozen))
            (actor/'actor.json').unlink()
        elif case == 'foreign-claim-id':
            terminal = json.loads((run/'watch-terminal.json').read_bytes())
            terminal['claim_id'] = 'f' * 32
            (run/'watch-terminal.json').write_text(json.dumps(terminal))
        elif case == 'truncated-trace':
            lines = (actor/'host.jsonl').read_text().splitlines()
            (actor/'host.jsonl').write_text(lines[0] + '\n')
        else:
            _put(actor/'driver-receipt.json', dict(index=1, actor_id='actor-1'))
            last = dict(actor_id='actor-1', ref='actors/actor-1/driver-receipt.json',
                        sha256=_sha(actor/'driver-receipt.json'))
            (run/'actors.jsonl').write_text(json.dumps(last) + '\n')
            driver = json.loads((run/'driver.json').read_bytes())
            driver.update(last_actor=last, actor_index_sha256=_sha(run/'actors.jsonl'))
            _put(run/'driver.json', driver)
            receipt = json.loads((run/'receipt.json').read_bytes())
            receipt['driver_ref']['sha256'] = _sha(run/'driver.json')
            _put(run/'receipt.json', receipt)
            terminal = json.loads((run/'watch-terminal.json').read_bytes())
            terminal['receipt_sha256'] = _sha(run/'receipt.json')
            _put(run/'watch-terminal.json', terminal)

    sealed_session(tmp_path, 'session-one', SESSION, damage=damage)
    _refused_without_publication(tmp_path, ['session-one'], match)
