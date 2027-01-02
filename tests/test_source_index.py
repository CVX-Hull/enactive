"""Source index ordering, scope, retention, and safe immutable reads."""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3

import pytest

from harness.computer.store import SessionStore
from harness.jsonio import file_sha256
from harness.player.source_index import SourceIndex, SourceIndexError, SourceUnavailable, validate_source_index
from harness.watch_terminal import RECEIPT_SCHEMA, WATCH_START_SCHEMA, WATCH_TERMINAL_SCHEMA, write_watch_start_atomic
from tools.campaign_resume import atomic_sidecar
from tools.player_working_state import empty_working_state, serialize_working_state
from tools.source_index import (
    board_source_pins, build_source_index, closed_source_rows, index_from_roots, main, resolve_source_roots,
    roots_from_index, write_package_continuity,
)

PNG_1X1 = (
    b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
    b'\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00'
    b'\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82'
)
SESSION = 'a' * 32
ID = SESSION + '-1'


def _make_closed_run(root: Path, name: str, *, session=SESSION, world='world', lineage='lineage',
                     schema='campaign-run/20', states=('retained', 'evicted', 'retained')) -> Path:
    run = root / '.runtime' / 'state/computer-sessions' / name
    run.mkdir(parents=True)
    atomic_sidecar(run / 'manifest.json', dict(schema=schema, session=session,
                                              labels=dict(world=world, lineage=lineage)))
    binding = dict(session=session, claim_id='b' * 32, manifest_sha256=file_sha256(run / 'manifest.json'))
    write_watch_start_atomic(run, dict(schema=WATCH_START_SCHEMA, **binding, viewer_port=None, source_commit='e' * 40))
    store = SessionStore(run, session)
    for seq, state in enumerate(states, 1):
        actor = f'actor-{seq + 8}'
        store.add_actor(actor, f'{seq:064x}')
        op = dict(operation_id=f'{seq:032x}', actor_id=actor, kind='observe', created_wall=100.0 - seq)
        assert store.begin(op, [], deadline=200.0) == seq
        source_id = f'{session}-{seq}'
        metadata = dict(
            schema='computer-source/1', source_id=source_id, session=session, capture_id=seq,
            sha256=hashlib.sha256(PNG_1X1).hexdigest(), media_type='image/png',
            presented_ms=seq, received_wall=1.0, width=1, height=1, window_width=1, window_height=1,
            viewport=[0, 0, 1, 1],
        )
        store.put_source(metadata, PNG_1X1, actor, seq)
        store.finish(dict(op, status='ok'), seal_actor=True)
        if state == 'evicted':
            with store.connection:
                store.connection.execute("UPDATE sources SET state='evicted' WHERE id=?", (source_id,))
            (run / 'sources' / f'{source_id}.png').unlink()
    store.close()
    atomic_sidecar(run / 'receipt.json', dict(schema=RECEIPT_SCHEMA, session=session, manifest_sha256=binding['manifest_sha256']))
    atomic_sidecar(run / 'watch-terminal.json', dict(
        schema=WATCH_TERMINAL_SCHEMA, **binding, outcome='completed', ended_at=102.0,
        receipt_sha256=file_sha256(run / 'receipt.json'), receipt_ref='receipt.json', pause_requested=False, reason=None,
    ))
    return run


def build(root, *runs, **options):
    return build_source_index(root=root, world='world', lineage='lineage', extra_runs=runs, **options)


def test_source_index_uses_session_keys_and_operation_sequence(tmp_path):
    run = _make_closed_run(tmp_path, 'ancestor')
    earlier_key = '8' * 32
    second_run = _make_closed_run(tmp_path, 'other', session=earlier_key, states=('retained',))
    index = build(tmp_path, run, second_run)
    assert index['schema'] == 'player-source-index/2'
    assert list(index['roots']) == [earlier_key, SESSION]
    assert list(index['sources']) == [earlier_key + '-1', ID, SESSION + '-2', SESSION + '-3']
    assert [row['actor'] for _, row in closed_source_rows(run, SESSION)] == ['actor-9', 'actor-10', 'actor-11']
    assert index['sources'][SESSION + '-2']['state'] == 'evicted'
    assert set(index['roots'][SESSION]) == {'session_id', 'path', 'provenance', 'evidence_manifest_sha256'}
    assert set(index['sources'][ID]) == {'root', 'relpath', 'source', 'actor', 'op_seq', 'state'}

    reader = SourceIndex(index, root_dir=tmp_path)
    _, image, origin = reader.read_verified(ID)
    assert image == PNG_1X1
    assert origin == {'session': SESSION, 'actor': 'actor-9', 'op_seq': 1}
    with pytest.raises(SourceUnavailable) as unavailable:
        reader.read_verified(SESSION + '-2')
    assert unavailable.value.reason == 'evicted'


@pytest.mark.parametrize(('change', 'message'), [
    (dict(actor='actor-09'), 'actor'),
    (dict(op_seq=True), 'op_seq'),
    (dict(state='missing'), 'state'),
    (dict(relpath='sources/../outside.png'), 'traverse'),
    (dict(root='b' * 32), 'unknown root'),
    (dict(admission=1), 'invalid fields'),
])
def test_source_index_rejects_invalid_rows(tmp_path, change, message):
    run = _make_closed_run(tmp_path, 'ancestor', states=('retained',))
    index = build(tmp_path, run)
    index['sources'][ID].update(change)
    with pytest.raises(SourceIndexError, match=message):
        validate_source_index(index)


def test_old_live_index_is_rejected(tmp_path):
    run = _make_closed_run(tmp_path, 'ancestor', states=('retained',))
    index = build(tmp_path, run)
    with pytest.raises(SourceIndexError, match='Unsupported'):
        validate_source_index(index | {'schema': 'player-source-index/1'})


@pytest.mark.parametrize(('fault', 'reason'), [
    ('missing', 'missing'), ('changed', 'integrity-failed'), ('symlink', 'integrity-failed'),
    ('directory-link', 'integrity-failed'), ('oversized', 'image-limit'),
])
def test_read_verified_does_not_traverse_and_checks_hash(tmp_path, fault, reason):
    run = _make_closed_run(tmp_path, 'ancestor', states=('retained',))
    reader = SourceIndex(build(tmp_path, run), root_dir=tmp_path)
    image = run / 'sources' / f'{ID}.png'
    if fault == 'directory-link':
        outside = tmp_path / 'outside'
        image.parent.rename(outside)
        image.parent.symlink_to(outside)
    elif fault == 'missing':
        image.unlink()
    elif fault == 'oversized':
        with image.open('r+b') as stream:
            stream.truncate(17 * 1024 * 1024)
    elif fault == 'changed':
        image.write_bytes(PNG_1X1 + b'changed')
    else:
        outside = tmp_path / 'outside.png'
        image.rename(outside)
        image.symlink_to(outside)
    with pytest.raises(SourceUnavailable) as unavailable:
        reader.read_verified(ID)
    assert unavailable.value.reason == reason


@pytest.mark.parametrize(('fault', 'message'), [
    ('other-scope', 'world or lineage'), ('old', 'unsupported manifest'),
    ('no-terminal', 'watch-terminal'), ('pause-marker', 'pause-requested'),
    ('wal', 'uncheckpointed'), ('unsealed', 'sealed state'), ('old-store', 'computer-session/3'),
])
def test_explicit_ancestor_requires_current_bound_terminal_and_sealed_store(tmp_path, fault, message):
    run = _make_closed_run(tmp_path, 'ancestor', states=(), world='other' if fault == 'other-scope' else 'world',
                           schema='campaign-run/17' if fault == 'old' else 'campaign-run/20')
    if fault == 'no-terminal':
        (run / 'watch-terminal.json').unlink()
    elif fault == 'pause-marker':
        (run / 'pause-requested.json').touch()
    elif fault == 'wal':
        (run / 'session.sqlite3-wal').write_bytes(b'active WAL')
    elif fault in ('unsealed', 'old-store'):
        with closing(sqlite3.connect(run / 'session.sqlite3')) as db, db:
            if fault == 'unsealed':
                db.execute('UPDATE session_state SET sealed=0')
            else:
                db.execute('PRAGMA user_version=1')
    with pytest.raises(SourceIndexError, match=message):
        build(tmp_path, run)


def test_sources_catalog_materializes_without_ancestor_manifest(tmp_path):
    run = _make_closed_run(tmp_path, 'ancestor')
    index = build(tmp_path, run)
    catalog = roots_from_index(index)
    (run / 'manifest.json').unlink()
    assert index_from_roots('world', 'lineage', catalog, root=tmp_path, verify_images=True) == index


def test_deleted_live_root_can_repoint_to_sealed_current_evidence(tmp_path):
    run = _make_closed_run(tmp_path, 'ancestor')
    catalog = roots_from_index(build(tmp_path, run))
    bundle = tmp_path / '.runtime' / 'evidence' / 'sealed-run'
    moved = bundle / 'run'
    shutil.copytree(run, moved)
    shutil.rmtree(run)
    path = tmp_path / 'data' / 'evidence' / 'sealed-run.sha256'
    path.parent.mkdir(parents=True)
    path.write_text(''.join(f'{file_sha256(file)}  {file.relative_to(bundle).as_posix()}\n'
                            for file in sorted(moved.rglob('*')) if file.is_file()))
    atomic_sidecar(path.parent / 'index.json', dict(schema='evidence-index/1', studies={
        'sealed-run': dict(availability='present', manifest_sha256=file_sha256(path)),
    }))
    resolved = resolve_source_roots('world', 'lineage', catalog, root=tmp_path)
    assert resolved[0]['provenance'] == 'sealed-evidence'
    assert build(tmp_path, moved) == index_from_roots('world', 'lineage', resolved)
    path.write_text('')
    with pytest.raises(SourceIndexError, match='seal'):
        build(tmp_path, moved)


def test_cli_freezes_board_and_evicted_pins_are_provenance_not_retrieval(tmp_path, capsys):
    run = _make_closed_run(tmp_path, 'ancestor')
    evicted = SESSION + '-2'
    item = dict(id='p1', text='Check camp', status='parked', ready_when='When the path clears', abandon_when=None, parked_at_cut=1,
                progress=dict(decisions=0, rewrites=0, cuts=0),
                refs=[dict(kind='source_id', id=identity) for identity in (ID, evicted)])
    board = dict(empty_working_state(), revision=6, cut_count=3, next_id=2, items=[item])
    board_bytes = serialize_working_state(board)
    prior = run / 'working-state-final.json'
    prior.write_bytes(board_bytes)
    package = tmp_path / '.runtime' / 'state/computer-sessions' / 'successor'
    assert main(['--package', str(package), '--root', str(tmp_path), '--world', 'world', '--lineage', 'lineage',
                 '--extra-run', str(run), '--no-sealed-evidence', '--prior-working-state', str(prior)]) == 0
    hashes = json.loads(capsys.readouterr().out)
    assert hashes['working-state.json'] == file_sha256(prior)
    assert (package / 'working-state.json').read_bytes() == board_bytes
    index_path = package / 'source-index.json'
    reader = SourceIndex.from_file(index_path, root_dir=tmp_path, expected_world='world',
                                   expected_lineage='lineage', check_labels=True)
    knowledge = {'facts': [dict(scope={'world': 'world'}, branch_relation='same', unverified_branch=False,
                                citation_source_ids=[ID, evicted])]}
    pins = board_source_pins(board, reader, knowledge, session='d' * 32)
    assert pins == {'retained': {ID, evicted}, 'provenance': {ID, evicted}, 'retrievable': {ID}}
    alias = package / 'symlink-index'
    alias.symlink_to(index_path)
    with pytest.raises(SourceIndexError, match='Unreadable'):
        SourceIndex.from_file(alias, root_dir=tmp_path)


def test_freezing_resume_rejects_retired_working_state_bytes(tmp_path):
    prior = tmp_path / 'working-state-final.json'
    prior.write_bytes(serialize_working_state(empty_working_state()).replace(b'/5"', b'/4"'))
    package = tmp_path / 'successor'
    with pytest.raises(ValueError, match='invalid-working-state'):
        write_package_continuity(package, root=tmp_path, prior_working_state=prior)
    assert not package.exists()
