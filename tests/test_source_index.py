"""Ancestry security fixtures, `player-source-read/2` parity, and strict live ancestor discovery."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sqlite3
import time

import pytest

from harness.application import Application
from harness.computer.protocol import canonical
from harness.computer.runtime import ComputerRuntime
from harness.player.journal import Journal
from harness.player.knowledge import Knowledge
from harness.player.source_index import (
    IMAGE_LIMIT,
    SourceIndex,
    SourceIndexError,
    SourceUnavailable,
    empty_source_index,
    validate_source_index,
)
from harness.player_client import PlayerClient
from harness.player_view import UnsupportedResult, actor_result
from harness.server import serve
from tools.player_working_state import empty_working_state, serialize_working_state
from tools.source_index import board_source_pins, build_source_index, write_package_continuity

PNG_1X1 = (
    b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
    b'\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00'
    b'\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82'
)
PNG_ALT = (
    b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x02\x00\x00\x00\x02'
    b'\x08\x02\x00\x00\x00\xfd\xd4\x9as\x00\x00\x00\x0eIDATx\x9cc``````\x00'
    b'\x00\x00\x10\x00\x01\x0f\x10\x11\x12\x00\x00\x00\x00IEND\xaeB`\x82'
)


def _make_closed_run(
    root: Path,
    rel: str,
    *,
    session: str,
    world: str,
    lineage: str,
    admission: int,
    sources: dict[str, bytes],
    with_receipt: bool = True,
    with_wal: bool = False,
    schema: str = 'campaign-run/16',
) -> Path:
    run_dir = root / rel
    (run_dir / 'sources').mkdir(parents=True, exist_ok=True)
    manifest = {
        'schema': schema,
        'session': session,
        'labels': {'arm': 'base', 'start': 'F1', 'scenario': 's', 'world': world, 'lineage': lineage, 'admission': admission},
        'context': {},
    }
    m_bytes = (canonical(manifest) + '\n').encode('utf-8')
    (run_dir / 'manifest.json').write_bytes(m_bytes)
    watch = {
        'schema': 'campaign-watch-start/4',
        'session': session,
        'manifest_sha256': hashlib.sha256(m_bytes).hexdigest(),
    }
    (run_dir / 'watch-start.json').write_text(canonical(watch) + '\n', encoding='utf-8')
    if with_receipt:
        (run_dir / 'receipt.json').write_text(canonical({'schema': 'campaign-receipt/8', 'session': session, 'ended_wall': 100.0}) + '\n', encoding='utf-8')
    db = sqlite3.connect(run_dir / 'session.sqlite3')
    try:
        db.execute('CREATE TABLE actors (id TEXT PRIMARY KEY)')
        db.execute('CREATE TABLE operations (id TEXT PRIMARY KEY, actor TEXT, created_wall REAL, final_json TEXT)')
        db.execute('CREATE TABLE native_intents (id TEXT PRIMARY KEY, operation TEXT, source TEXT)')
        db.execute('CREATE TABLE collections (native_id TEXT, value TEXT, source TEXT)')
        db.execute('CREATE TABLE sources (id TEXT PRIMARY KEY, metadata TEXT, bytes INTEGER)')
        db.execute("INSERT INTO actors VALUES ('" + '1' * 32 + "')")
        for step, (sid, png) in enumerate(sources.items(), 1):
            sha = hashlib.sha256(png).hexdigest()
            (run_dir / 'sources' / f'{sid}.png').write_bytes(png)
            meta = {
                'schema': 'computer-source/1',
                'source_id': sid,
                'session': session,
                'capture_id': int(sid.rsplit('-', 1)[1]),
                'media_type': 'image/png',
                'width': 1,
                'height': 1,
                'window_width': 1,
                'window_height': 1,
                'viewport': [0, 0, 1, 1],
                'sha256': sha,
                'presented_ms': step * 1000,
                'received_wall': float(step),
            }
            op_id = f'{step:032x}'
            db.execute('INSERT INTO operations VALUES (?,?,?,?)', (op_id, '1' * 32, float(step), canonical({'source': meta})))
            db.execute('INSERT INTO sources VALUES (?,?,?)', (sid, canonical(meta), len(png)))
        db.commit()
    finally:
        db.close()
    if with_wal:
        (run_dir / 'session.sqlite3-wal').write_bytes(b'non-empty-wal-bytes')
    return run_dir


class _FakeChannel:
    fault = None
    def __init__(self) -> None:
        self.stopped_reasons: list[str] = []
        import threading
        self.stopped = threading.Event()

    def stop(self, reason: str) -> None:
        self.stopped_reasons.append(reason)
        self.stopped.set()


class _FakeProcess:
    def poll(self):
        return None


def _make_delivered(path: Path, cited: list[str], clocks: dict[str, str] | None = None) -> None:
    facts = []
    for idx, src in enumerate(cited, 1):
        facts.append({
            'id': f'f-{idx}',
            'statement_kind': 'observation',
            'tags': ['camp'],
            'text': f'Observed frame {src}.',
            'scope': {'game': 'example', 'world': None},
            'branch_relation': 'same',
            'lifecycle_state': 'active',
            'needs_review': False,
            'stale_citations': [],
            'unverified_branch': False,
            'links': [],
            'backlinks': [],
            'shadowed_by': [],
            'contradicted_by': [],
            'cited_by_articles': [],
            'citation_source_ids': [src],
            'depiction_source_id': src,
            'seen': {'session': 's01', 'actor': '001', 'step': idx, 'order': [1, '001', idx]},
        })
    doc = {
        'schema': 'delivered-knowledge/5',
        'version': 'v1',
        'commit': '1' * 40,
        'repository_id': '2' * 40,
        'coverage': {'schema': 'curator-coverage/2', 'session': 's01', 'actor': '001', 'last_step': len(cited) or None},
        'frame_clocks': clocks or {},
        'articles': [],
        'facts': facts,
        'archive': {'records': []},
        'history': {'replaced': {}, 'ended': [], 'retracted': []},
    }
    path.write_text(canonical(doc) + '\n', encoding='utf-8')


def _board(*identities):
    node = dict(id='b1', rev=1, title='Check camp', parent=None, join=None, status='open',
                band='committed', group=None, after=[], blocker=None,
                refs=[dict(kind='source_id', id=identity) for identity in identities],
                retained_after=[], retained_children=[], terminal_cut=None)
    return dict(empty_working_state(), next_id=2, nodes=[node])


def test_source_index_ancestry_security_disclosure_and_player_source_read_2(tmp_path):
    s_anc = 'a' * 32
    s_other_world = 'b' * 32
    s_other_lineage = 'c' * 32
    s_wal = 'd' * 32
    s_no_receipt = 'e' * 32
    s_cur = 'f' * 32

    anc_disclosed = f'{s_anc}-1'
    anc_undisclosed = f'{s_anc}-2'
    anc_corrupt = f'{s_anc}-3'
    anc_missing = f'{s_anc}-4'
    anc_symlink = f'{s_anc}-5'
    anc_agenda = f'{s_anc}-6'

    run_anc = _make_closed_run(
        tmp_path, '.runtime/computer-sessions/anc-1',
        session=s_anc, world='w1', lineage='lin1', admission=1,
        sources={
            anc_disclosed: PNG_1X1,
            anc_undisclosed: PNG_1X1,
            anc_corrupt: PNG_1X1,
            anc_missing: PNG_1X1,
            anc_symlink: PNG_1X1,
            anc_agenda: PNG_1X1,
        },
    )
    run_wrong_world = _make_closed_run(
        tmp_path, '.runtime/computer-sessions/wrong-world',
        session=s_other_world, world='w2', lineage='lin1', admission=1,
        sources={f'{s_other_world}-1': PNG_1X1},
    )
    run_wrong_lineage = _make_closed_run(
        tmp_path, '.runtime/computer-sessions/wrong-lineage',
        session=s_other_lineage, world='w1', lineage='lin2', admission=1,
        sources={f'{s_other_lineage}-1': PNG_1X1},
    )
    run_wal = _make_closed_run(
        tmp_path, '.runtime/computer-sessions/open-wal',
        session=s_wal, world='w1', lineage='lin1', admission=2,
        sources={f'{s_wal}-1': PNG_1X1}, with_wal=True,
    )
    run_no_receipt = _make_closed_run(
        tmp_path, '.runtime/computer-sessions/unclosed',
        session=s_no_receipt, world='w1', lineage='lin1', admission=2,
        sources={f'{s_no_receipt}-1': PNG_1X1}, with_receipt=False,
    )

    for path, message in ((run_wrong_world, 'world or lineage'), (run_wrong_lineage, 'world or lineage'),
                          (run_wal, 'uncheckpointed'), (run_no_receipt, 'receipt.json')):
        with pytest.raises(SourceIndexError, match='Explicit --extra-run.*' + message):
            build_source_index(root=tmp_path, world='w1', lineage='lin1', before_admission=3,
                               extra_runs=[path], include_sealed_evidence=False)
    built = build_source_index(
        root=tmp_path, world='w1', lineage='lin1', before_admission=3,
        extra_runs=[run_anc],
        include_sealed_evidence=False,
    )
    # Only the verified same-world, same-lineage, closed non-WAL ancestor is eligible!
    assert list(built['roots'].keys()) == ['s01']
    assert built['roots']['s01']['session_id'] == s_anc
    assert set(built['sources'].keys()) == {anc_disclosed, anc_undisclosed, anc_corrupt, anc_missing, anc_symlink, anc_agenda}

    # Now mutate disk AFTER freeze to test runtime security checks without tripping runtime.stop!
    (run_anc / 'sources' / f'{anc_corrupt}.png').write_bytes(PNG_ALT)
    (run_anc / 'sources' / f'{anc_missing}.png').unlink()
    outside = tmp_path / 'outside.png'
    outside.write_bytes(PNG_1X1)
    sym_path = run_anc / 'sources' / f'{anc_symlink}.png'
    sym_path.unlink()
    sym_path.symlink_to(outside)

    # Wire live Application + HTTP server + PlayerClient!
    cur_dir = tmp_path / '.runtime/computer-sessions/cur-run'
    cur_dir.mkdir(parents=True)
    k_path = cur_dir / 'delivered-knowledge.json'
    _make_delivered(
        k_path,
        cited=[anc_disclosed, anc_corrupt, anc_missing, anc_symlink],
        clocks={anc_disclosed: 'Spring, day 61 8:00 AM'},
    )
    channel = _FakeChannel()
    runtime = ComputerRuntime(
        cur_dir, s_cur, channel, _FakeProcess(), time.monotonic() + 60,
        dict(max_inputs=10, max_requests=20, max_frames=10, max_bytes=10_000_000), max_actors=1,
    )
    actor = runtime.add_actor()
    journal = Journal(cur_dir / 'journal.sqlite3')
    src_index = SourceIndex(built, root_dir=tmp_path)
    pins = board_source_pins(_board(anc_agenda, anc_disclosed, anc_missing), src_index,
                             Knowledge(k_path).value, session=s_cur)
    assert pins['retained'] == {anc_agenda, anc_disclosed, anc_missing}
    assert pins['provenance'] == {anc_disclosed, anc_missing}
    assert pins['retrievable'] == {anc_disclosed}
    app = Application(
        runtime, journal, cur_dir / 'contexts',
        knowledge=k_path, source_index=src_index, initial_agenda_refs=pins['retrievable'],
    )
    server, thread = serve(app, 0)
    try:
        cfg_path = cur_dir / 'actor.json'
        cfg_path.write_text(canonical(dict(
            schema='player-adapter/2',
            base_url=f'http://127.0.0.1:{server.server_port}',
            session=s_cur,
            **actor,
        )), encoding='utf-8')
        client = PlayerClient(cfg_path)

        # 1. Disclosed ancestor frame succeeds: clickable=False, blinded origin s01, direct clock_label, never issued for click!
        val, png, err = client.call('player_source', {'source_id': anc_disclosed, 'intent': 'inspect ancestor'})
        assert err is False and png == PNG_1X1
        view = actor_result(val)
        assert view['schema'] == 'player-source-read/2'
        assert view['status'] == 'available'
        assert view['clickable'] is False
        assert view['origin'] == {'admission': 's01', 'actor': '001', 'step': 1}
        assert view['clock_label'] == 'Spring, day 61 8:00 AM'
        assert not runtime.store.has_source(anc_disclosed, actor['actor_id'])

        # 2. A copied pin alone cannot disclose an unreferenced ancestral frame.
        val_ag, png_ag, err_ag = client.call('player_source', {'source_id': anc_agenda, 'intent': 'inspect carried pin'})
        assert err_ag is False and png_ag is None and actor_result(val_ag)['reason'] == 'unknown-or-out-of-scope'

        # 3. Eligible but UNDISCLOSED ancestor returns unavailable (unknown-or-out-of-scope), indistinguishable from unknown!
        val_u, png_u, err_u = client.call('player_source', {'source_id': anc_undisclosed, 'intent': 'probe undisclosed'})
        val_x, png_x, err_x = client.call('player_source', {'source_id': f'{s_other_world}-1', 'intent': 'probe wrong world'})
        assert err_u is False and png_u is None and actor_result(val_u)['reason'] == 'unknown-or-out-of-scope'
        assert err_x is False and png_x is None and actor_result(val_x)['reason'] == 'unknown-or-out-of-scope'

        # 4. Integrity failure, missing file, and symlink refusal all return structured unavailable WITHOUT stopping live runtime!
        for sid, expected_reason in (
            (anc_corrupt, 'integrity-failed'),
            (anc_missing, 'missing'),
            (anc_symlink, 'integrity-failed'),
        ):
            v, p, e = client.call('player_source', {'source_id': sid, 'intent': f'check {expected_reason}'})
            assert e is False and p is None
            assert actor_result(v)['status'] == 'unavailable'
            assert actor_result(v)['reason'] == expected_reason
        assert channel.stopped_reasons == [] and not channel.stopped.is_set()

        # 5. Direct /api/player-source enforces the exact same disclosure gate!
        denied = client._post('/api/player-source', {'source_id': anc_undisclosed}, image=True)
        assert isinstance(denied, dict) and denied.get('reason') == 'unknown-or-out-of-scope'

        # 6. Legacy player-source-read/1 is rejected by player_view (S-MIGRATION)!
        with pytest.raises(UnsupportedResult):
            actor_result({'schema': 'player-source-read/1', 'source': view['source'], 'read_wall': 1.0})
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)
        journal.close()
        runtime.store.close()


def test_archived_packages_never_qualify_as_live_source_roots(tmp_path):
    for version in (13, 14):
        session = f'{version:032x}'
        run = _make_closed_run(tmp_path, f'.runtime/runs/archive-{version}', session=session, world='w1',
                               lineage='lin1', admission=1, sources={session+'-1': PNG_1X1},
                               schema=f'campaign-run/{version}')
        with pytest.raises(SourceIndexError, match='unsupported manifest'):
            build_source_index(root=tmp_path, world='w1', lineage='lin1', extra_runs=[run])


def test_source_index_cli_freezes_exact_carried_board(tmp_path, capsys):
    from tools.source_index import main as source_index_main

    session = '1' * 32
    run = _make_closed_run(tmp_path, '.runtime/runs/run1', session=session, world='w1',
                           lineage='lin1', admission=1, sources={session+'-1': PNG_1X1})
    prior = tmp_path / 'working-state-final.json'
    prior.write_bytes(serialize_working_state(_board(session+'-1')))
    pkg = tmp_path / 'pkg'
    assert source_index_main([
        '--package', str(pkg), '--root', str(tmp_path),
        '--world', 'w1', '--lineage', 'lin1', '--before-admission', '2',
        '--extra-run', str(run), '--no-sealed-evidence', '--prior-working-state', str(prior),
    ]) == 0
    hashes = json.loads(capsys.readouterr().out)
    assert set(hashes) == {'source-index.json', 'working-state.json'}
    for name, digest in hashes.items():
        assert hashlib.sha256((pkg / name).read_bytes()).hexdigest() == digest
    assert (pkg / 'working-state.json').read_bytes() == prior.read_bytes()
    assert (pkg / 'working-state.json').stat().st_mode & 0o777 == 0o600

    bad = tmp_path / 'old-board.json'
    bad.write_text(json.dumps(dict(schema='player-agenda-continuation/1', cut_count=0, threads=[])))
    with pytest.raises(SystemExit) as exc:
        source_index_main(['--package', str(tmp_path / 'pkg2'), '--root', str(tmp_path), '--prior-working-state', str(bad)])
    assert exc.value.code == 1


@pytest.mark.parametrize('fault', ['missing', 'symlink', 'oversize', 'hash', 'outside-root'])
def test_package_retains_unavailable_pins_without_issuing_them(tmp_path, fault):
    session, current = '1' * 32, '2' * 32
    source_id, absent = session + '-1', 'f' * 32 + '-1'
    run = _make_closed_run(tmp_path, '.runtime/runs/prior', session=session, world='w1',
                           lineage='lin1', admission=1, sources={source_id: PNG_1X1})
    index_args = dict(root=tmp_path, world='w1', lineage='lin1', before_admission=2,
                      extra_runs=[run], require_retained_roots=True)
    index = SourceIndex(build_source_index(**index_args), root_dir=tmp_path)
    png = run / 'sources' / f'{source_id}.png'
    if fault == 'missing':
        png.unlink()
    elif fault == 'symlink':
        other = tmp_path / 'copy.png'
        png.rename(other)
        png.symlink_to(other)
    elif fault == 'oversize':
        with png.open('r+b') as stream:
            stream.truncate(IMAGE_LIMIT + 1)
    elif fault == 'hash':
        png.write_bytes(PNG_ALT)

    pin = absent if fault == 'outside-root' else source_id
    prior = tmp_path / 'prior.json'
    board = _board(pin)
    prior.write_bytes(serialize_working_state(board))
    knowledge = dict(facts=[dict(scope={'world': None}, branch_relation='inherited',
                                 unverified_branch=False, citation_source_ids=[pin])])
    pins = board_source_pins(board, index, knowledge, session=current)
    assert pins['retained'] == {pin}
    assert pins['provenance'] == (set() if fault == 'outside-root' else {pin})
    assert not pins['retrievable']
    pkg = tmp_path / 'new'
    write_package_continuity(pkg, prior_working_state=prior, **index_args)
    assert (pkg / 'working-state.json').read_bytes() == prior.read_bytes()
    assert pin not in json.loads((pkg / 'source-index.json').read_bytes())['sources']


def test_extra_run_refuses_missing_scope_future_admission_and_unreadable_database(tmp_path):
    run = _make_closed_run(tmp_path, '.runtime/runs/prior', session='1' * 32, world='w1',
                           lineage='lin1', admission=1, sources={})
    with pytest.raises(SourceIndexError, match='requires a world and lineage'):
        build_source_index(root=tmp_path, world=None, lineage=None, extra_runs=[run])
    with pytest.raises(SourceIndexError, match='at or above before-admission'):
        build_source_index(root=tmp_path, world='w1', lineage='lin1', before_admission=1, extra_runs=[run])
    (run / 'session.sqlite3').write_bytes(b'not sqlite')
    with pytest.raises(SourceIndexError, match='Explicit --extra-run.*not a database'):
        build_source_index(root=tmp_path, world='w1', lineage='lin1', before_admission=2, extra_runs=[run])


def test_required_sealed_root_cannot_silently_downgrade_to_closed_session(tmp_path):
    from harness.jsonio import file_sha256

    bundle = tmp_path / '.runtime/evidence/retained'
    run = _make_closed_run(tmp_path, '.runtime/evidence/retained/run', session='1' * 32,
                           world='w1', lineage='lin1', admission=1, sources={})
    evidence = tmp_path / 'data/evidence'
    evidence.mkdir(parents=True)
    seal = evidence / 'retained.sha256'
    files = ('manifest.json', 'watch-start.json', 'session.sqlite3')
    seal.write_text(''.join(f'{file_sha256(run / name)}  {(run / name).relative_to(bundle)}\n' for name in files))
    (evidence / 'index.json').write_text(json.dumps(dict(schema='evidence-index/1',
        studies={'retained': dict(manifest_sha256=file_sha256(seal))})))
    args = dict(root=tmp_path, world='w1', lineage='lin1', before_admission=2, extra_runs=[run],
                require_retained_roots=True)
    assert build_source_index(**args)['roots']['s01']['provenance'] == 'sealed-evidence'
    with sqlite3.connect(run / 'session.sqlite3') as db:
        db.execute('CREATE TABLE unsealed_change (value TEXT)')
    with pytest.raises(SourceIndexError, match='Explicit --extra-run.*differs from sealed evidence'):
        build_source_index(**args)



def test_sealed_998_v94_sources_still_verify_at_their_original_versions():
    from harness.jsonio import file_sha256
    from tools.evidence import default_store, read_manifest

    evidence = default_store()
    stem = 'multi-day-standard-build-998-admission-'
    bundles = [evidence / f'{stem}{index:02d}' for index in range(1, 5)]
    if not all(bundle.is_dir() for bundle in bundles):
        pytest.skip('sealed #998 admissions are unavailable')
    seals = Path(__file__).resolve().parents[1] / 'data/evidence'
    opening = bundles[-1] / 'run/delivered-knowledge.json'
    assert file_sha256(opening) == read_manifest(seals / f'{bundles[-1].name}.sha256')['run/delivered-knowledge.json']
    delivery = json.loads(opening.read_bytes())
    assert (delivery['schema'], delivery['version']) == ('delivered-knowledge/3', 'v94')
    roots = {}
    for bundle in bundles[:-1]:
        manifest = json.loads((bundle / 'run/manifest.json').read_bytes())
        roots[manifest['session']] = (bundle, read_manifest(seals / f'{bundle.name}.sha256'))
    pins = {src for fact in delivery['facts'] for src in fact['citation_source_ids']
            if src.partition('-')[0] in roots}
    assert len(pins) == 785
    for pin in pins:
        bundle, hashes = roots[pin.partition('-')[0]]
        relative = f'run/sources/{pin}.png'
        assert file_sha256(bundle / relative) == hashes[relative]


def test_materializes_head_roots_after_ancestor_manifest_is_unavailable(tmp_path):
    from tools.source_index import index_from_roots, roots_from_index

    session = 'a' * 32
    source_id = session + '-1'
    path = _make_closed_run(tmp_path, '.runtime/computer-sessions/ancestor', session=session,
                            world='world', lineage='lineage', admission=1, sources={source_id: PNG_1X1})
    index = build_source_index(root=tmp_path, world='world', lineage='lineage', extra_runs=[path])
    roots = roots_from_index(index)
    (path / 'manifest.json').unlink()
    result = index_from_roots('world', 'lineage', roots, root=tmp_path, verify_images=True)
    assert result == index
    (path / 'sources' / f'{source_id}.png').write_bytes(PNG_ALT)
    with pytest.raises(SourceIndexError, match='differs from frozen index'):
        index_from_roots('world', 'lineage', roots, root=tmp_path, verify_images=True)
