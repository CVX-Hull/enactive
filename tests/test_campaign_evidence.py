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


def closed_session(root: Path, name: str, session: str) -> tuple[Path, list[str]]:
    """A closed current session package under `root/name/run`: an observation, then two inputs, sealed."""
    base = root/name
    base.mkdir(parents=True)
    run = Run(base, session)
    frames = [_operation(run, kind) for kind in ('observe', 'input', 'input')]
    run.store.seal_and_close()
    record_package(run.directory, session_id=session)
    actor = run.directory/'actors'/'actor-1'
    actor.mkdir(parents=True)
    (actor/'frozen.json').write_text(json.dumps(dict(
        schema='player-host-inputs/10', actor_id='actor-1', files={'opening.txt': '0' * 64})))
    (actor/'prompt.txt').write_text('Play.')
    return base, frames


def sealed_session(tmp_path: Path, study: str, session: str, *, damage=None) -> list[str]:
    base, frames = closed_session(tmp_path/'sessions', study, session)
    if damage is not None:
        damage(base/'run', frames)
    evidence.seal(study, [('.', base, f'.runtime/{study}@fixture')], CITED, 'session bundle', **where(tmp_path))
    return frames


def sealed_studies(tmp_path: Path) -> set[str]:
    return set(evidence.read_index(where(tmp_path)['manifests'])['studies'])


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
        'Evidence: session-one: 8 files verified (every hash)\n'
        'Evidence: session-two: 8 files verified (every hash)\n')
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


@pytest.mark.parametrize(('damage', 'diagnostic'), [
    (_missing_frame, 'retained frame is missing or differs'),
    (_different_frame, 'SHA-256 differs from sealed metadata'),
    (_foreign_manifest, 'Unreadable session bundle'),
])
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
