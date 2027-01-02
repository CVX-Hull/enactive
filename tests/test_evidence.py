"""The retained-evidence store: sealing once, read-only copies and verification against tracked manifests."""
from __future__ import annotations

from contextlib import closing
import json
import hashlib
import sqlite3
import stat
import subprocess

import pytest

from tools import evidence
from tools.evidence import EvidenceError, seal, verify

CITED = ['docs/overview.md']


def sources(tmp_path):
    run = tmp_path / 'src' / 'runtime'
    (run / 'computer-sessions' / 'r 1').mkdir(parents=True)  # a space, as real userdir names have
    (run / 'computer-sessions' / 'r 1' / 'receipt.json').write_text('{"a": 1}')
    (run / 'computer-sessions' / 'r 1' / 'frame.png').write_bytes(b'\x89PNG' * 10)
    (run / 'a-first-file.sqlite3').write_bytes(b'db')  # sorts before any directory
    (run / 'a-first-file.sqlite3').chmod(0o600)
    for excluded in ('Cataclysm.app', '__pycache__'):
        (run / excluded).mkdir()
        (run / excluded / 'big').write_bytes(b'x')
    (run / 'bridge').mkdir()
    (run / 'bridge' / 'game.lock').write_bytes(b'')
    (run / 'bridge' / 'admissions.json').write_text('{}')
    (run / 'credentials.json').write_text('{"item": "secret-name"}')
    (run / '.env').write_text('KEY=x')
    operator = tmp_path / 'src' / 'operator'
    operator.mkdir()
    (operator / 'ledger.jsonl').write_text('{"run": "r1"}\n')  # a directory holding only a file
    return run, operator


def stores(tmp_path):
    return dict(store=tmp_path / 'store', manifests=tmp_path / 'manifests')


def test_seal_copies_once_excludes_non_evidence_and_verifies_with_stock_shasum(tmp_path):
    run, operator = sources(tmp_path)
    where = stores(tmp_path)
    entry = seal('s1', [('.', run, '.runtime/x@abc1234'), ('operator', operator, '.runtime/state/ops')], CITED, 'test', **where)
    assert entry['files'] == 5 and entry['visibility'] == 'private' and entry['availability'] == 'present'
    assert entry['sources'] == {'.': '.runtime/x@abc1234', 'operator': '.runtime/state/ops'}
    assert sorted(entry['excluded']) == ['.env', 'Cataclysm.app', '__pycache__', 'bridge/game.lock', 'credentials.json']
    target = where['store'] / 's1'
    assert evidence.listing(target) == ['a-first-file.sqlite3', 'bridge/admissions.json', 'computer-sessions/r 1/frame.png',
                                        'computer-sessions/r 1/receipt.json', 'operator/ledger.jsonl']
    assert stat.S_IMODE((target / 'a-first-file.sqlite3').stat().st_mode) == 0o400  # never widened
    assert not any((target / p).stat().st_mode & 0o222 for p in evidence.listing(target))
    shasum = subprocess.run(['shasum', '-a', '256', '-c', str(where['manifests'] / 's1.sha256')], cwd=target,
                            capture_output=True, text=True)
    assert shasum.returncode == 0, shasum.stdout + shasum.stderr
    assert verify(full=True, **where) == ([], ['s1: 5 files verified (every hash)'])
    with pytest.raises(EvidenceError, match='never rewritten'):
        seal('s1', [('.', run, 'o')], CITED, 'again', **where)


def test_seal_excludes_interrupted_working_state_staging_and_keeps_commits(tmp_path):
    run, _ = sources(tmp_path)
    actor = run / 'actors' / '001'
    stage = actor / '.player-working-state-interrupted'
    commits = actor / 'working-state-commits'
    stage.mkdir(parents=True)
    commits.mkdir()
    (stage / 'pending.json').write_text('unpublished')
    (commits / 'v2.json').write_text('published')
    where = stores(tmp_path)

    entry = seal('board', [('.', run, 'o')], CITED, 'intermediate Board evidence', **where)
    manifest = evidence.read_manifest(where['manifests'] / 'board.sha256')
    assert str(stage.relative_to(run)) in entry['excluded']
    assert not (where['store'] / 'board' / stage.relative_to(run)).exists()
    assert str((commits / 'v2.json').relative_to(run)) in manifest
    assert (stage / 'pending.json').read_text() == 'unpublished'


def test_new_seals_skip_empty_wal_and_shm_but_existing_manifests_still_verify(tmp_path, monkeypatch):
    run, _ = sources(tmp_path)
    wal = run / 'a-first-file.sqlite3-wal'
    shm = run / 'a-first-file.sqlite3-shm'
    wal.touch()
    shm.write_bytes(b'shared memory')
    where = stores(tmp_path)
    inputs = [('.', run, 'o')]
    with monkeypatch.context() as legacy:
        legacy.setattr(evidence, 'EXCLUDE_SUFFIXES', ('.lock',))
        seal('old', inputs, CITED, 'legacy sidecars', **where)

    entry = seal('new', inputs, CITED, 'omit sidecars', **where)
    manifest = evidence.read_manifest(where['manifests'] / 'new.sha256')
    for sidecar in (wal, shm):
        assert sidecar.name in entry['excluded']
        assert sidecar.name not in manifest
        assert not (where['store'] / 'new' / sidecar.name).exists()
        assert sidecar.is_file()
    assert verify(full=True, **where) == ([], ['new: 4 files verified (every hash)', 'old: 6 files verified (every hash)'])


def test_seal_refuses_nonempty_wal_for_directory_and_single_file_sources(tmp_path):
    run = tmp_path / 'run'
    run.mkdir()
    db = run / 'session.sqlite3'
    where = stores(tmp_path)
    with closing(sqlite3.connect(db)) as writer:
        assert writer.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
        writer.execute('CREATE TABLE observations (value TEXT)')
        writer.execute("INSERT INTO observations VALUES ('retained')")
        writer.commit()
        for source in (run, db):
            with pytest.raises(EvidenceError, match='checkpoint and close the SQLite store'):
                seal('s1', [('.', source, 'o')], CITED, 'test', **where)
            assert not (where['store'] / 's1').exists()
            assert not (where['manifests'] / 's1.sha256').exists()
    seal('s1', [('.', db, 'o')], CITED, 'closed store', **where)
    assert verify(full=True, **where) == ([], ['s1: 1 files verified (every hash)'])


def test_seal_refuses_symlinked_wal_for_directory_and_single_file_sources(tmp_path):
    run = tmp_path / 'run'
    run.mkdir()
    db = run / 'session.sqlite3'
    db.write_bytes(b'db')
    target = tmp_path / 'outside-wal'
    target.write_bytes(b'')
    (run / 'session.sqlite3-wal').symlink_to(target)
    where = stores(tmp_path)
    for source in (run, db):
        with pytest.raises(EvidenceError, match='checkpoint and close the SQLite store'):
            seal('s1', [('.', source, 'o')], CITED, 'test', **where)
        assert not (where['store'] / 's1').exists()
        assert not (where['manifests'] / 's1.sha256').exists()


def test_verify_reports_missing_extra_changed_writable_and_tampered_evidence(tmp_path):
    run, _ = sources(tmp_path)
    where = stores(tmp_path)
    seal('s1', [('.', run, 'o')], CITED, 'test', **where)
    receipt = where['store'] / 's1' / 'computer-sessions' / 'r 1' / 'receipt.json'
    receipt.parent.chmod(0o755)
    receipt.chmod(0o644)
    assert 'regained write permission' in verify(full=False, **where)[0][0]
    receipt.write_text('{"a": 2}')  # same size: only the full check sees the content
    receipt.chmod(0o444)
    assert verify(full=False, **where)[0] == []
    assert 'files changed' in verify(full=True, **where)[0][0]
    (receipt.parent / 'extra.txt').write_text('x')
    assert '1 unexpected' in verify(full=False, **where)[0][0]
    with (where['manifests'] / 's1.sha256').open('a') as stream:
        stream.write('0' * 64 + '  forged\n')
    assert verify(full=False, **where)[0] == ['s1: manifest missing or changed since sealing']


def test_a_malformed_manifest_is_reported_without_hiding_other_studies(tmp_path):
    run, _ = sources(tmp_path)
    where = stores(tmp_path)
    seal('s1', [('.', run, 'o')], CITED, 'test', **where)
    seal('s2', [('.', run, 'o')], CITED, 'test', **where)
    bad = b'0' * 64 + b'  odd\rname\n'
    (where['manifests'] / 's1.sha256').write_bytes(bad)
    index = json.loads((where['manifests'] / 'index.json').read_text())
    index['studies']['s1']['manifest_sha256'] = __import__('hashlib').sha256(bad).hexdigest()
    (where['manifests'] / 'index.json').write_text(json.dumps(index))
    errors, notes = verify(full=False, **where)
    assert errors == ['s1: s1.sha256:1: not a relative shasum line, or a repeated path']
    assert notes == ['s2: 4 files verified (file set, total bytes, read-only)']


def test_a_deleted_study_fails_while_an_absent_store_is_only_a_note(tmp_path):
    run, _ = sources(tmp_path)
    where = stores(tmp_path)
    seal('s1', [('.', run, 'o')], CITED, 'test', **where)
    assert verify(full=True, store=tmp_path / 'no-store', manifests=where['manifests']) == (
        [], ['s1: store not present on this checkout (4 files)'])
    errors, _ = verify(full=False, store=tmp_path / 'no-store', manifests=where['manifests'], expected=True)
    assert len(errors) == 1 and 'missing' in errors[0] and 'only copy' in errors[0]
    evidence._writable(where['store'] / 's1')
    (where['store'] / 's1').rename(tmp_path / 'moved')
    assert verify(full=False, **where)[0] == ['s1: sealed evidence is missing from the store (the store is its only copy)']
    index = json.loads((where['manifests'] / 'index.json').read_text())
    index['studies']['s1'] |= dict(availability='removed', removed='2026-11-07: owner decision on #000')
    (where['manifests'] / 'index.json').write_text(json.dumps(index))
    assert verify(full=False, **where) == ([], ['s1: removed (2026-11-07: owner decision on #000)'])


def test_a_failed_seal_leaves_nothing_and_bad_inputs_are_refused(tmp_path):
    run, _ = sources(tmp_path)
    where = stores(tmp_path)
    where['manifests'].mkdir()
    where['manifests'].chmod(0o555)  # the copy succeeds; writing the manifest fails
    with pytest.raises(PermissionError):
        seal('s2', [('.', run, 'o')], CITED, 'test', **where)
    where['manifests'].chmod(0o755)
    assert not (where['store'] / 's2').exists() and not list(where['manifests'].iterdir())
    seal('s2', [('.', run, 'o')], CITED, 'test', **where)  # a retry succeeds
    (run / 'link').symlink_to(run / 'a-first-file.sqlite3')
    with pytest.raises(EvidenceError, match='links are not evidence'):
        seal('s3', [('.', run, 'o')], CITED, 'test', **where)
    assert not (where['store'] / 's3').exists()
    (run / 'link').unlink()
    for bad in ('bad\\name', 'carriage\rreturn', 'form\x0cfeed', 'line separator'):
        (run / bad).write_text('x')
        with pytest.raises(EvidenceError, match='cannot be written in a shasum manifest'):
            seal('s4', [('.', run, 'o')], CITED, 'test', **where)
        (run / bad).unlink()
    with pytest.raises(EvidenceError, match='excluded name cannot be a source'):
        seal('s5', [('game', run / 'Cataclysm.app', 'o')], CITED, 'test', **where)
    # Two files into one subdir under different origins would leave the index naming only the last one.
    with pytest.raises(EvidenceError, match='different origins share this subdir'):
        seal('s7', [('bridge', run / 'bridge' / 'admissions.json', '.runtime/a.json'),
                    ('bridge', run / 'a-first-file.sqlite3', '.runtime/b.sqlite3')], CITED, 'test', **where)
    assert not (where['store'] / 's7').exists()
    entry = seal('s7', [('bridge', run / 'bridge' / 'admissions.json', '.runtime/run'),
                        ('bridge', run / 'a-first-file.sqlite3', '.runtime/run')], CITED, 'test', **where)
    assert entry['sources'] == {'bridge': '.runtime/run'} and entry['files'] == 2
    with pytest.raises(EvidenceError, match='cited records must exist'):
        seal('s6', [('.', run, 'o')], ['docs/none.md'], 'test', **where)
    with pytest.raises(EvidenceError, match='lower-case'):
        seal('Bad', [('.', run, 'o')], CITED, 'test', **where)
    (where['manifests'] / 'index.json').write_text(json.dumps({'schema': 'evidence-index/0', 'studies': {}}))
    with pytest.raises(EvidenceError, match='unsupported index version'):
        verify(full=False, **where)


def git(cwd, *arguments):
    return subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                           '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null', *arguments],
                          cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def test_the_store_and_its_expectation_belong_to_the_main_checkout_of_a_clone(tmp_path):
    main = tmp_path / 'main'
    main.mkdir()
    git(main, 'init', '-q', '-b', 'main')
    git(main, 'commit', '-q', '--allow-empty', '-m', 'base')
    git(main, 'worktree', 'add', '-q', '-b', 'leaf', str(tmp_path / 'leaf'))
    for checkout in (main, tmp_path / 'leaf'):  # a worktree reads the main checkout's store
        assert evidence.default_store(checkout).resolve() == (main / '.runtime' / 'evidence').resolve()
        assert not evidence.store_expected(checkout)
    evidence.expect_store(tmp_path / 'leaf')
    assert evidence.store_expected(main) and evidence.store_expected(tmp_path / 'leaf')
    clone = tmp_path / 'clone'
    git(tmp_path, 'clone', '-q', str(main), str(clone))
    assert not evidence.store_expected(clone)  # a fresh clone carries no expectation
    assert evidence.default_store(tmp_path / 'not-a-repo') == tmp_path / 'not-a-repo' / '.runtime' / 'evidence'


def test_the_command_records_a_found_store_then_fails_when_it_goes(tmp_path, monkeypatch, capsys):
    main = tmp_path / 'main'
    main.mkdir()
    git(main, 'init', '-q', '-b', 'main')
    run, _ = sources(tmp_path)
    manifests = tmp_path / 'manifests'
    store = main / '.runtime' / 'evidence'
    seal('s1', [('.', run, 'o')], CITED, 'test', store=store, manifests=manifests)
    real_expected, real_expect = evidence.store_expected, evidence.expect_store
    monkeypatch.setattr(evidence, 'default_store', lambda: store)
    monkeypatch.setattr(evidence, 'store_expected', lambda: real_expected(main))
    monkeypatch.setattr(evidence, 'expect_store', lambda: real_expect(main))
    monkeypatch.setattr(evidence, 'verify', lambda **kw: verify(manifests=manifests, **kw))
    assert evidence.main(['verify']) == 0 and real_expected(main)  # a found store is recorded
    evidence._writable(store)
    store.rename(tmp_path / 'lost')
    assert evidence.main(['verify']) == 1
    assert 'the evidence store is missing' in capsys.readouterr().err


def test_tracked_manifests_match_their_index():
    errors, _ = verify(full=False, index_only=True, store=evidence.ROOT / '.no-store-in-tests',
                       manifests=evidence.MANIFESTS)
    assert errors == []


def test_index_only_checks_manifest_content_and_presence_without_listing_raw_files(tmp_path, monkeypatch):
    run, _ = sources(tmp_path)
    where = stores(tmp_path)
    seal('s1', [('.', run, '.runtime/x@abc1234')], CITED, 'test', **where)
    monkeypatch.setattr(evidence, 'listing', lambda path: pytest.fail(f'walked the raw store: {path}'))
    assert verify(full=False, index_only=True, **where) == ([], [])
    manifest = where['manifests'] / 's1.sha256'
    index_file = where['manifests'] / 'index.json'
    index = evidence.read_index(where['manifests'])
    original = manifest.read_bytes()
    for data, message in ((b'invalid\n', 'not a relative shasum line'),
                          (original.splitlines(keepends=True)[0], 'manifest lists 1 files')):
        manifest.write_bytes(data)
        index['studies']['s1']['manifest_sha256'] = hashlib.sha256(data).hexdigest()
        index_file.write_text(json.dumps(index))
        errors, _ = verify(full=False, index_only=True, **where)
        assert len(errors) == 1 and message in errors[0]
    manifest.write_bytes(original)
    index['studies']['s1']['manifest_sha256'] = hashlib.sha256(original).hexdigest()
    index_file.write_text(json.dumps(index))
    (where['store'] / 's1').rename(where['store'] / 'moved')
    errors, _ = verify(full=False, index_only=True, **where)
    assert len(errors) == 1 and 'missing from the store' in errors[0]
