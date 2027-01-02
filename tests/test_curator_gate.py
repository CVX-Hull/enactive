"""Knowledge repository and gate v0 (#453): publication, rejection and atomicity.

Portable: real Git in tmp_path repositories, no game, no provider.
"""
from __future__ import annotations

from copy import deepcopy
import json
import fcntl
import os
import random
from pathlib import Path
import subprocess
import sys
import zlib

import pytest

from harness.curator import check, containers, knowledge, sandbox, session, temporal
from harness.curator.containers import Drafts, UnsafeTree, copy_tree
from harness.curator.gate import _history, current, gate, journal as gate_journal, restore
from harness.curator.knowledge import KnowledgeError, Repository
from harness.curator.validate import validate
from harness.watch_terminal import actor_id_ordinal
from tests import synthetic_knowledge_repo as synthetic
from tests.synthetic_knowledge_repo import build_cycle_and_withholding_repo


def position(session_name, step, *, actor='actor-1', order_index=1):
    """A sighting position under the current contract: `order` is integer `[session_ordinal, actor_ordinal, op_seq]`."""
    return {'session': session_name, 'actor': actor, 'step': step, 'order': [order_index, actor_id_ordinal(actor), step]}


def _current_schema_dir(root: Path) -> Path:
    """The repository's curator schemas under the current contracts, in a scratch copy. The `schemas/` files are
    owned by the integrator; every change made here is idempotent, so it is a no-op once they are current."""
    root.mkdir(parents=True, exist_ok=True)
    for source in (Path(check.__file__).resolve().parents[2]/'schemas').glob('curator-*.json'):
        text = source.read_text(encoding='utf-8')
        for old, new in (('curator-fact/7', 'curator-fact/8'), ('curator-submission/4', 'curator-submission/5'),
                         ('curator-knowledge/7', 'curator-knowledge/8')):
            text = text.replace(old, new)
        document = json.loads(text)
        order = document.get('$defs', {}).get('position', {}).get('properties', {}).get('order')
        if order is not None:
            order['prefixItems'] = [{'type': 'integer', 'minimum': 1, 'maximum': 2**53 - 1}] * 3
        (root/source.name).write_text(json.dumps(document), encoding='utf-8')
    return root


def _add_session(self, sid, name, *, world=None, lineage=None, admission=None, context=None, branch=None,
                 session_ordinal=None, parent_checkpoint_sha256=None):
    """The builder's session row under the current contract: a unique repository-wide `session_ordinal`."""
    used = {row['session_ordinal'] for key, row in self.provenance['sessions'].items() if key != sid}
    ordinal = session_ordinal or admission or 1
    while ordinal in used:
        ordinal += 1
    self.provenance['sessions'][sid] = {'name': name, 'world': world, 'lineage': lineage,
                                        'parent_checkpoint_sha256': parent_checkpoint_sha256,
                                        'session_ordinal': ordinal, 'context': dict(context or {})}
    if lineage is not None:
        if branch is not None:
            self.provenance['branches'][lineage] = deepcopy(branch)
        else:
            self.provenance['branches'].setdefault(lineage, {'parent': None, 'fork_at': None, 'fork_version': None})


def _add_frame(self, sid, number, step, *, actor='actor-1', order_index=1):
    fid = synthetic.frame_id(sid, number)
    row = self.provenance['sessions'][sid]
    self.provenance['frames'][fid] = position(row['name'], step, actor=actor, order_index=row['session_ordinal'])
    return fid


@pytest.fixture(autouse=True)
def current_contracts(monkeypatch, tmp_path_factory):
    """Run the shared synthetic builders and the checks under `curator-knowledge/8` and `curator-fact/8`."""
    from jsonschema import Draft202012Validator

    directory = _current_schema_dir(tmp_path_factory.mktemp('schemas'))
    monkeypatch.setattr(check, '_SCHEMA_DIR', directory)
    check._validator.cache_clear()
    monkeypatch.setattr(synthetic, 'SCHEMA_DIR', directory)
    monkeypatch.setattr(synthetic, 'KNOWLEDGE_SCHEMA', 'curator-knowledge/8')
    monkeypatch.setattr(synthetic, 'FACT_SCHEMA', 'curator-fact/8')
    monkeypatch.setattr(synthetic, '_FACT_VALIDATOR', Draft202012Validator(
        json.loads((directory/'curator-fact.schema.json').read_text(encoding='utf-8'))))
    monkeypatch.setattr(synthetic, 'position', position)
    monkeypatch.setattr(synthetic.SyntheticKnowledgeBuilder, 'add_session', _add_session)
    monkeypatch.setattr(synthetic.SyntheticKnowledgeBuilder, 'add_frame', _add_frame)
    monkeypatch.setattr(synthetic.SyntheticKnowledgeBuilder.commit_version, '__kwdefaults__',
                        dict(synthetic.SyntheticKnowledgeBuilder.commit_version.__kwdefaults__, actor='actor-1'))
    yield directory
    check._validator.cache_clear()

SEALED = '1' * 32
FRAME1 = f'{SEALED}-1'
FRAME2 = f'{SEALED}-2'
FRAME3 = f'{SEALED}-3'
FRAMES = {FRAME1, FRAME2}


def make_repo(tmp_path: Path) -> Repository:
    repo = Repository(tmp_path / 'knowledge', 'cdda')
    repo.ensure()
    return repo


def fact(fact_id='f1', citations=None, **extra):
    return dict(schema='curator-fact/8', record='fact', id=fact_id, statement_kind='observation', text=f'text {fact_id}', scope={}, tags=['mechanic'], links=[],
                citations=list(citations if citations is not None else [FRAME1]), subject='a thing') | extra


def article(slug='guide', title='A subject', facts=('f1',), **extra):
    return dict(schema='curator-fact/8', record='article', slug=slug, title=title,
                lead='A hypothesis.', body=[dict(text='An arbitrary claim.', facts=list(facts))],
                links=[], tags=[]) | extra


def submission(tmp_path: Path, changes, name='s1', **top) -> Path:
    body = {'schema': 'curator-submission/5', 'base_version': 'v0', 'summary': 'sum',
            'changes': changes, **top}
    directory = tmp_path / 'submissions' / name
    directory.mkdir(parents=True)
    (directory / 'submission.json').write_text(json.dumps(body))
    return directory


COVERAGE = {'schema': 'curator-coverage/2', 'session': 's1', 'actor': 'actor-1', 'last_step': 20}


def run(repo, directory, frames=FRAMES, coverage=COVERAGE, session_kind='admission', *, session_labels=None):
    positions = frames if isinstance(frames, dict) else {frame: dict(session=(session_labels or {}).get(frame.partition('-')[0], {}).get('name', 's1'),
                             actor='actor-1', step=index, order=[1, 1, index])
                 for index, frame in enumerate(sorted(frames), 1)}
    return gate(repo, directory, session_id='sess', window_frames=positions, coverage=coverage,
                session_kind=session_kind, session_labels=session_labels)


def git(repo, *args):
    return subprocess.run(['git', *args], cwd=repo.path, capture_output=True, text=True,
                          check=True).stdout


def snapshot(repo):
    return git(repo, 'rev-parse', 'HEAD'), git(repo, 'tag', '--list'), git(repo, 'status',
                                                                          '--porcelain')


def seeded(tmp_path: Path) -> Repository:
    """A repository at v1 holding fact f1."""
    repo = make_repo(tmp_path)
    directory = submission(tmp_path, [dict(op='add_fact', fact=fact())], name='seed')
    assert run(repo, directory)['version'] == 'v1'
    return repo


def assert_history_rejected(repo, tmp_path, base, diagnostic):
    directory = submission(tmp_path, [change_fact('fresh')], name='rejected-history', base_version=base)
    before = snapshot(repo)
    for reader in (repo, Repository(repo.path.parent, repo.game)):
        assert reader.published() == base
        result = run(reader, directory)
        assert result['status'] == 'rejected' and result['version'] is None
        assert result['diagnostics'][0].startswith('publication failed: incompatible history at ')
        assert diagnostic in result['diagnostics'][0]
        restored = restore(reader, expected_base=base, target='v0')
        assert restored['status'] == 'rejected' and restored['version'] is None
        assert restored['diagnostics'] == ['incompatible or unavailable history']
        assert snapshot(reader) == before


def test_repointed_historical_tag_with_identical_snapshot_is_rejected(tmp_path):
    repo = seeded(tmp_path)
    assert restore(repo, expected_base='v1', target='v0')['version'] == 'v2'
    snapshots, _, _, _ = _history(repo)
    tree = git(repo, 'rev-parse', 'v1^{tree}').strip()
    replacement = knowledge._git(repo.path, 'commit-tree', tree, '-p', 'v0', '-m', 'different commit\n\ntrace-sessions: []').decode().strip()
    git(repo, 'update-ref', 'refs/tags/v1', replacement)
    assert repo.snapshot('v1') == snapshots['v1']
    assert_history_rejected(repo, tmp_path, 'v2', 'consecutive commit history')


def corrupt_object(repo, tmp_path, revision, kind, old, new):
    oid = git(repo, 'rev-parse', revision).strip()
    data = knowledge._git(repo.path, 'cat-file', kind, oid)
    assert old in data
    changed = data.replace(old, new, 1)
    replacement = tmp_path / 'replaced-object'
    replacement.write_bytes(zlib.compress(f'{kind} {len(changed)}\0'.encode() + changed))
    replacement.replace(repo.path / '.git' / 'objects' / oid[:2] / oid[2:])


def test_mutated_commit_object_with_unchanged_oid_is_rejected(tmp_path):
    repo = seeded(tmp_path)
    assert restore(repo, expected_base='v1', target='v0')['version'] == 'v2'
    _history(repo)
    corrupt_object(repo, tmp_path, 'v1', 'commit', b'Publish v1', b'Rewrite v1')
    assert_history_rejected(repo, tmp_path, 'v2', 'Git object hash mismatch')


@pytest.mark.parametrize('revision, kind, old, new', [
    ('v1^{tree}', 'tree', b'facts.jsonl', b'Facts.jsonl'),
    ('v1:facts.jsonl', 'blob', b'text f1', b'fake f1'),
    ('v1:provenance.json', 'blob', b'"step": 1', b'"step": 9'),
])
def test_mutated_snapshot_object_with_unchanged_oid_is_rejected_when_read(tmp_path, revision, kind, old, new):
    """Snapshot bytes of a validated tag are read lazily; every read still checks the object hash."""
    repo = seeded(tmp_path)
    assert restore(repo, expected_base='v1', target='v0')['version'] == 'v2'
    snapshots, *_ = _history(repo)
    corrupt_object(repo, tmp_path, revision, kind, old, new)
    reads = []
    original = knowledge._GitObjects._read
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(knowledge._GitObjects, '_read', lambda self, oid: reads.append(oid) or original(self, oid))
        snapshots, *_ = _history(repo)  # warm: only commits are read, so the lazy mapping holds no file bytes
        assert len(reads) == 3 and not snapshots.recent
    with pytest.raises(KnowledgeError, match='Git object hash mismatch'):
        snapshots['v1']
    with pytest.raises(KnowledgeError, match='Git object hash mismatch'):
        _history(Repository(repo.path.parent, repo.game))  # a cold reader validates v1 from Git


@pytest.mark.parametrize('symlink, reason', [
    (False, 'unsupported snapshot layout'),
    (True, 'snapshot contains a non-regular file'),
])
def test_gate_and_restore_reject_bad_layout_in_an_older_tag(tmp_path, symlink, reason):
    repo = seeded(tmp_path)
    _history(repo)
    extra = repo.path / 'extra'
    if symlink:
        extra.symlink_to('facts.jsonl')
    else:
        extra.write_bytes(b'extra')
    knowledge._git(repo.path, 'add', '-A')
    knowledge._git(repo.path, 'commit', '-m', 'invalid snapshot\n\ntrace-sessions: []')
    knowledge._git(repo.path, 'tag', 'v2')
    extra.unlink()
    knowledge._git(repo.path, 'add', '-A')
    knowledge._git(repo.path, 'commit', '-m', 'valid snapshot after invalid history\n\ntrace-sessions: []')
    knowledge._git(repo.path, 'tag', 'v3')
    assert_history_rejected(repo, tmp_path, 'v3', f'v2: {reason}')


@pytest.mark.parametrize('origin', [{'published_in': 'v0'}, {'published_in': 'v2'}, {'session': 'rewritten'}])
def test_gate_and_restore_reject_a_forged_record_origin_in_an_older_tag(tmp_path, origin):
    repo = seeded(tmp_path)
    original = repo.snapshot('v1')
    _history(repo)
    record = repo.records()[0] | origin
    check.validate_snapshot([record], repo.provenance(), repo.game, 'v2')
    assert repo.commit({'facts.jsonl': (json.dumps(record) + '\n').encode()}, 'invalid origin\n\ntrace-sessions: []') == 'v2'
    assert repo.commit_snapshot(original, 'valid snapshot after invalid history\n\ntrace-sessions: []') == 'v3'
    assert_history_rejected(repo, tmp_path, 'v3', 'v2: invalid record origin')


def test_cold_history_schema_dedup_still_checks_cross_snapshot_provenance(tmp_path):
    repo = seeded(tmp_path)
    original_fact_bytes = repo.snapshot('v1')['facts.jsonl']
    empty_prov = json.dumps({'frames': {}, 'sessions': {}, 'branches': {}, 'restores': []}).encode()
    assert repo.commit({'facts.jsonl': original_fact_bytes, 'provenance.json': empty_prov}, 'dropped provenance\n\ntrace-sessions: []') == 'v2'
    assert_history_rejected(repo, tmp_path, 'v2', 'has no recorded provenance')


@pytest.mark.parametrize('payload', [b'', b'program'], ids=['empty', 'content'])
def test_live_gate_rejects_placeholder_snapshot_layouts(tmp_path, payload):
    """Live curation accepts only the current layout: `programs/.keep` and `tests/.keep`, empty or not, are refused."""
    repo = seeded(tmp_path)
    for name in ('programs', 'tests'):
        (repo.path / name).mkdir()
        (repo.path / name / '.keep').write_bytes(payload if name == 'tests' else b'')
    knowledge._git(repo.path, 'add', '-A')
    knowledge._git(repo.path, 'commit', '--amend', '--no-edit')
    knowledge._git(repo.path, 'tag', '-f', 'v1')
    assert_history_rejected(repo, tmp_path, 'v1', 'unsupported snapshot layout')


def test_warm_history_cache_rejects_consistent_rewrite_of_cached_tag(tmp_path):
    repo = seeded(tmp_path)
    _history(repo)
    (repo.path / 'stray').write_bytes(b'payload')
    knowledge._git(repo.path, 'add', 'stray')
    knowledge._git(repo.path, 'commit', '--amend', '--no-edit')
    knowledge._git(repo.path, 'tag', '-f', 'v1')
    directory = submission(tmp_path, [change_fact('fresh')], name='warm-rewrite', base_version='v1')
    before = snapshot(repo)

    assert repo.published() == 'v1'
    warm_gate = run(repo, directory)
    assert warm_gate['status'] == 'rejected' and warm_gate['version'] is None
    assert 'incompatible history at v1: published commit changed' in warm_gate['diagnostics'][0]
    warm_restore = restore(repo, expected_base='v1', target='v0')
    assert warm_restore['status'] == 'rejected' and warm_restore['version'] is None
    assert warm_restore['diagnostics'] == ['incompatible or unavailable history']

    cold = Repository(repo.path.parent, repo.game)
    assert cold.published() == 'v1'
    cold_gate = run(cold, directory)
    assert cold_gate['status'] == 'rejected' and cold_gate['version'] is None
    assert 'v1: unsupported snapshot layout' in cold_gate['diagnostics'][0]
    cold_restore = restore(cold, expected_base='v1', target='v0')
    assert cold_restore['status'] == 'rejected' and cold_restore['version'] is None
    assert cold_restore['diagnostics'] == ['incompatible or unavailable history']
    assert snapshot(cold) == before


def test_misplaced_parent_header_after_committer_is_rejected(tmp_path):
    repo = make_repo(tmp_path)
    v0 = git(repo, 'rev-parse', 'v0').strip()
    tree = git(repo, 'rev-parse', 'v0^{tree}').strip()
    raw = (
        f'tree {tree}\n'
        'author Test <test@example.com> 1700000000 +0000\n'
        'committer Test <test@example.com> 1700000000 +0000\n'
        f'parent {v0}\n\n'
        'misplaced parent\n\ntrace-sessions: []\n'
    ).encode()
    forged = subprocess.run(
        ['git', '-C', str(repo.path), 'hash-object', '-t', 'commit', '--literally', '-w', '--stdin'],
        input=raw,
        capture_output=True,
        check=True,
    ).stdout.decode().strip()
    git(repo, 'tag', 'v1', forged)
    assert_history_rejected(repo, tmp_path, 'v1', 'consecutive commit history')


def test_ensure_refuses_existing_git_head_without_v0(tmp_path):
    repo = Repository(tmp_path / 'knowledge', 'cdda')
    repo.path.mkdir(parents=True)
    knowledge._git(repo.path, 'init', '-q', '-b', knowledge.BRANCH)
    knowledge._git(repo.path, 'commit', '--allow-empty', '-m', 'stray root')
    with pytest.raises(KnowledgeError, match='has commits without v0'):
        repo.ensure()


def test_validate_snapshot_rejects_mismatched_raw_lines(tmp_path):
    repo = seeded(tmp_path)
    with pytest.raises(ValueError, match='mismatched raw fact lines'):
        check.validate_snapshot(repo.records(), repo.provenance(), repo.game, 'v1', _raw_lines=[], _schema_valid=set())


def test_restore_exact_v0_and_reserves_historical_identity(tmp_path):
    repo = seeded(tmp_path)
    before = repo.snapshot('v0')
    result = restore(repo, expected_base='v1', target='v0')
    assert result['status'] == 'published' and result['version'] == 'v2'
    assert repo.snapshot('v2') == before and not (repo.path/'coverage.json').exists()
    repeated = restore(repo, expected_base='v2', target='v0')
    assert repeated['status'] == 'unchanged' and repeated['version'] == 'v2'
    again = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact())], name='reuse', base_version='v2'))
    assert again['status'] == 'rejected' and any('not new' in d for d in again['diagnostics'])


@pytest.mark.parametrize('next_writer', ['restore', 'submission'])
def test_a_crash_between_the_restore_tag_and_its_journal_row_never_reuses_the_sequence(tmp_path, next_writer):
    """Pass 4 R2 #11: a writer that stops after tagging a restore and before appending its row leaves the tag's
    sequence unrecorded; the next writer under the lock recovers that row at its own position first, so a later
    restore takes the next sequence and every tagged restore keeps a distinct one."""
    from harness.curator.gate import tagged_restore

    repo = seeded(tmp_path)
    journal_path = repo.state / 'gate.jsonl'
    first = restore(repo, expected_base='v1', target='v0')
    assert first['restore']['seq'] == len(gate_journal(repo))
    rows = journal_path.read_text().splitlines(keepends=True)
    journal_path.write_text(''.join(rows[:-1]))            # the tag is published; its row never reached the journal
    if next_writer == 'submission':
        published = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('after-crash'))], name='after',
                                         base_version='v2'))
        assert published['status'] == 'published' and published['version'] == 'v3'
        base = 'v3'
    else:
        base = 'v2'
    second = restore(repo, expected_base=base, target='v1')
    assert second['status'] == 'published'
    recovered = gate_journal(repo)
    restores = [row for row in recovered if row['operation'] == 'restore' and row['restore'] is not None]
    assert [row['version'] for row in restores] == ['v2', second['version']]
    assert restores[0]['restore'] == first['restore'] and restores[0]['operation_id'] == first['operation_id']
    assert restores[0]['diagnostics'] == ['recovered from the tagged restore commit']
    sequences = [tagged_restore(knowledge._git(repo.path, 'show', '-s', '--format=%B', f'refs/tags/{row["version"]}'))[1]['seq']
                 for row in restores]
    assert sequences == [row['restore']['seq'] for row in restores] and len(set(sequences)) == 2
    assert all(row['restore']['seq'] == recovered.index(row) + 1 for row in restores)


def test_repeated_restore_reserves_ids_and_slugs_from_both_discarded_histories(tmp_path):
    repo = make_repo(tmp_path)
    assert publish(repo, tmp_path, [change_fact(), change_article()])['version'] == 'v1'
    assert restore(repo, expected_base='v1', target='v0')['version'] == 'v2'
    assert publish(repo, tmp_path, [change_fact('later'), change_article('later-guide', facts=['later'])])['version'] == 'v3'
    assert restore(repo, expected_base='v3', target='v0')['version'] == 'v4'
    for identity, changes in [
        ('f1', [change_fact()]),
        ('later', [change_fact('later')]),
        ('guide', [change_fact('fresh'), change_article(facts=['fresh'])]),
        ('later-guide', [change_fact('fresh'), change_article('later-guide', facts=['fresh'])]),
    ]:
        rejected = publish(repo, tmp_path, changes, name=f'reuse-{identity}')
        assert rejected['status'] == 'rejected' and f"identifier {identity!r} is not new" in rejected['diagnostics'][0]
    assert repo.snapshot('v4') == repo.snapshot('v0') and not (repo.path / 'coverage.json').exists()


def test_historical_session_label_conflict_after_restore_is_rejected(tmp_path):
    repo = make_repo(tmp_path)
    assert publish(repo, tmp_path, [change_fact()], session_labels={SEALED: labels()})['version'] == 'v1'
    assert restore(repo, expected_base='v1', target='v0')['version'] == 'v2'
    _history(repo)
    provenance = dict(repo.provenance(), sessions={SEALED: labels(world='different')})
    check.validate_snapshot([], provenance, repo.game, 'v3')
    assert repo.commit({'provenance.json': json.dumps(provenance).encode()}, 'conflicting session labels\n\ntrace-sessions: []') == 'v3'
    assert_history_rejected(repo, tmp_path, 'v3', 'different recorded labels')


def test_restore_refuses_stale_or_legacy_before_mutation(tmp_path):
    repo = seeded(tmp_path)
    before = snapshot(repo)
    result = restore(repo, expected_base='v0', target='v0')
    assert result['status'] == 'rejected' and snapshot(repo) == before
    with (repo.state/'gate.jsonl').open('a') as log:
        log.write('{"schema":"curator-gate/1"}\n')
    with pytest.raises(KnowledgeError, match='unsupported active gate journal'):
        restore(repo, expected_base='v1', target='v0')
    with pytest.raises(KnowledgeError, match='unsupported active gate journal'):
        session.brief(repo, 'v1', {'sessions': []}, [])
    with pytest.raises(KnowledgeError, match='unsupported active gate journal'):
        session.run_session(repo, [], session.SessionConfig(argv=('unused',)))
    assert snapshot(repo) == before


def test_restore_refuses_missing_or_unsupported_payload(tmp_path):
    repo = seeded(tmp_path)
    before = snapshot(repo)
    assert restore(repo, expected_base='v1', target='v12')['status'] == 'rejected'
    assert snapshot(repo) == before
    repo.commit({'programs/unsupported.py': b'pass\n'}, 'unsupported program\n\ntrace-sessions: []')
    before = snapshot(repo)
    assert restore(repo, expected_base='v2', target='v0')['status'] == 'rejected'
    assert snapshot(repo) == before


@pytest.mark.parametrize('files', [
    {'knowledge.json': b'{"schema":"curator-knowledge/2","game":"foreign"}\n'},
    {'provenance.json': b'{"frames":{"frame-1":{"order":1}}}\n'},
    {'tests/payload': b'not a placeholder'},
])
def test_restore_refuses_incompatible_published_history(tmp_path, files):
    repo = seeded(tmp_path)
    repo.commit(files, 'incompatible history')
    before = snapshot(repo)
    result = restore(repo, expected_base='v2', target='v0')
    assert result['status'] == 'rejected'
    assert result['diagnostics'] == ['incompatible or unavailable history']
    assert snapshot(repo) == before


def test_restore_refuses_non_regular_snapshot_entries(tmp_path):
    repo = seeded(tmp_path)
    (repo.path/'link').symlink_to('facts.jsonl')
    knowledge._git(repo.path, 'add', '-A')
    knowledge._git(repo.path, 'commit', '-m', 'unsupported symlink')
    knowledge._git(repo.path, 'tag', 'v2')
    before = snapshot(repo)
    result = restore(repo, expected_base='v2', target='v0')
    assert result['status'] == 'rejected' and snapshot(repo) == before


def test_restore_cli_accepts_only_version_selection(tmp_path):
    repo = make_repo(tmp_path)
    baseline = repo.snapshot('v0')
    # The subprocess uses the checkout's schemas. Use a coverage-only revision so this
    # CLI test is independent of the migrated fact schema supplied by the pytest fixture.
    assert repo.commit_snapshot(baseline | {'coverage.json': json.dumps(COVERAGE).encode()},
                                'Seed coverage\n\ntrace-sessions: []') == 'v1'
    result = subprocess.run([sys.executable, '-m', 'harness.curator.gate', 'restore', str(repo.path.parent),
                             '--game', repo.game, '--expected-base', 'v1', '--target', 'v0'],
                            capture_output=True, text=True, check=True)
    verdict = json.loads(result.stdout)
    assert verdict['status'] == 'published', verdict
    assert verdict['restore'] == dict(seq=1, wall=verdict['restore']['wall'], target_version=0)
    assert repo.published() == 'v2' and repo.snapshot('v2') == baseline
    before = snapshot(repo)
    refused = subprocess.run([sys.executable, '-m', 'harness.curator.gate', 'restore', str(repo.path.parent),
                              '--game', repo.game, '--expected-base', 'v2', '--target', 'v1', '--reason', 'advice'],
                             capture_output=True, text=True, check=False)
    assert refused.returncode != 0 and snapshot(repo) == before


def test_restore_respects_session_lock(tmp_path):
    repo = seeded(tmp_path)
    before = snapshot(repo)
    with (repo.state/'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(KnowledgeError, match='Another curator session'):
            restore(repo, expected_base='v1', target='v0')
    assert snapshot(repo) == before


@pytest.mark.parametrize('failed_command', ['commit', 'tag'])
def test_restore_reconciles_untagged_commit_and_reports_publication_failure(tmp_path, monkeypatch, failed_command):
    repo = seeded(tmp_path)
    knowledge._git(repo.path, 'commit', '--allow-empty', '-m', 'interrupted')
    original = knowledge._git
    def fail_publish(path, *args):
        if args[0] == failed_command and (failed_command == 'commit' or args[-1] == 'v2'):
            raise KnowledgeError('publication failure')
        return original(path, *args)
    monkeypatch.setattr(knowledge, '_git', fail_publish)
    result = restore(repo, expected_base='v1', target='v0')
    assert result['status'] == 'rejected' and repo.published() == 'v1'
    assert git(repo, 'rev-parse', 'HEAD').strip() == git(repo, 'rev-parse', 'v1').strip()
    assert (repo.path/'coverage.json').read_bytes() == repo.snapshot('v1')['coverage.json']
    assert git(repo, 'status', '--porcelain') == ''


def test_restore_reports_known_tag_when_result_append_fails(tmp_path, monkeypatch):
    repo = seeded(tmp_path)
    open_path = Path.open
    def failing_append(path, mode='r', *args, **kwargs):
        if path == repo.state/'gate.jsonl' and mode == 'a':
            raise OSError('cannot append')
        return open_path(path, mode, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', failing_append)
    result = restore(repo, expected_base='v1', target='v0')
    assert result['status'] == 'unknown' and result['version'] == 'v2'
    assert repo.published() == 'v2' and repo.snapshot('v2') == repo.snapshot('v0')


def test_restore_keeps_tag_if_tag_command_reports_failure_after_creation(tmp_path, monkeypatch):
    repo = seeded(tmp_path)
    original = knowledge._git
    def tag_then_fail(path, *args):
        value = original(path, *args)
        if args == ('tag', 'v2'):
            raise KnowledgeError('tag outcome reported late')
        return value
    monkeypatch.setattr(knowledge, '_git', tag_then_fail)
    result = restore(repo, expected_base='v1', target='v0')
    assert result['status'] == 'unknown' and result['version'] == 'v2'
    assert repo.published() == 'v2' and repo.snapshot('v2') == repo.snapshot('v0')


@pytest.mark.parametrize('operation', ['restore', 'submission'])
def test_post_tag_lookup_failure_keeps_an_unresolved_result(tmp_path, monkeypatch, operation):
    from tools.curator_host.runtime import verdict_summary
    repo = seeded(tmp_path)
    original = knowledge._git
    failed_reads = 0
    tagged = False
    def uncertain_tag(path, *args):
        nonlocal failed_reads, tagged
        if tagged and args == ('tag', '--list', 'v*') and failed_reads < 2:
            failed_reads += 1
            raise KnowledgeError('temporarily unavailable tag lookup')
        value = original(path, *args)
        if args == ('tag', 'v2'):
            tagged = True
            raise KnowledgeError('tag command reported late failure')
        return value
    monkeypatch.setattr(knowledge, '_git', uncertain_tag)
    if operation == 'restore':
        result = restore(repo, expected_base='v1', target='v0')
    else:
        result = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('new'))],
                                      name='new', base_version='v1'))
    assert result['status'] == 'unknown' and result['version'] is None
    assert verdict_summary([result])['unresolved']
    assert repo.published() == 'v2'
    assert git(repo, 'rev-parse', 'HEAD').strip() == git(repo, 'rev-parse', 'v2').strip()


@pytest.mark.parametrize('next_writer', ['restore', 'submission'])
def test_an_unknown_restore_row_holding_its_tagged_sequence_lets_later_writers_publish(tmp_path, monkeypatch, next_writer):
    """Pass 4 R3 #11: a restore whose tag lookup failed after tagging journals `unknown` with `version: null` at its
    allocated sequence. That row is the tag's own row: recovery matches it at its recorded `seq` and appends
    nothing, so the next publication and the next restore are accepted and every sequence stays distinct."""
    from harness.curator.gate import tagged_restore

    repo = seeded(tmp_path)
    original = knowledge._git
    tagged = False

    def uncertain_tag(path, *args):
        nonlocal tagged
        if tagged and args == ('tag', '--list', 'v*'):
            raise KnowledgeError('temporarily unavailable tag lookup')
        value = original(path, *args)
        if args == ('tag', 'v2'):
            tagged = True
            raise KnowledgeError('tag command reported late failure')
        return value

    monkeypatch.setattr(knowledge, '_git', uncertain_tag)
    first = restore(repo, expected_base='v1', target='v0')
    monkeypatch.undo()
    assert first['status'] == 'unknown' and first['version'] is None and repo.published() == 'v2'
    unknown = gate_journal(repo)[-1]
    assert unknown['status'] == 'unknown' and unknown['version'] is None and unknown['restore'] == first['restore']
    assert tagged_restore(knowledge._git(repo.path, 'show', '-s', '--format=%B', 'refs/tags/v2'))[1] == first['restore']
    if next_writer == 'submission':
        published = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('after-unknown'))], name='after',
                                         base_version='v2'))
        assert published['status'] == 'published' and published['version'] == 'v3'
        base = 'v3'
    else:
        base = 'v2'
    second = restore(repo, expected_base=base, target='v1')
    assert second['status'] == 'published'
    rows = gate_journal(repo)
    assert not any(row['diagnostics'] == ['recovered from the tagged restore commit'] for row in rows)
    restores = [row for row in rows if row['operation'] == 'restore' and row['restore'] is not None]
    assert [row['status'] for row in restores] == ['unknown', 'published']
    assert [row['restore']['seq'] for row in restores] == [rows.index(row) + 1 for row in restores]
    assert restores[0]['restore']['seq'] < second['restore']['seq']


def test_restore_refuses_a_record_absent_from_its_claimed_publication(tmp_path):
    repo = seeded(tmp_path)
    record = dict(repo.records()[0], published_in='v0')
    repo.commit({'facts.jsonl': (json.dumps(record) + '\n').encode()}, 'invalid publication reference\n\ntrace-sessions: []')
    before = snapshot(repo)
    result = restore(repo, expected_base='v2', target='v2')
    assert result['status'] == 'rejected' and snapshot(repo) == before


def test_submission_reconciles_untagged_commit_before_publication(tmp_path):
    repo = seeded(tmp_path)
    knowledge._git(repo.path, 'commit', '--allow-empty', '-m', 'interrupted')
    result = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('new'))],
                                  name='new', base_version='v1'))
    assert result['status'] == 'published' and result['version'] == 'v2'
    assert git(repo, 'rev-parse', 'v2^').strip() == git(repo, 'rev-parse', 'v1').strip()


def test_restoring_a_tag_preserves_its_record_ages_and_exact_bytes(tmp_path):
    repo = seeded(tmp_path)
    odd_bytes = {name: b' \n' + data + b'\n ' for name, data in repo.snapshot('v1').items()
                 if name in ('facts.jsonl', 'provenance.json', 'coverage.json')}
    assert repo.commit(odd_bytes, 'different JSON whitespace\n\ntrace-sessions: []') == 'v2'
    original = repo.snapshot('v2')
    _history(repo)
    newer = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('f2'))],
                                     name='newer', base_version='v2'))
    assert newer['status'] == 'published'
    result = restore(repo, expected_base='v3', target='v2')
    assert result['status'] == 'published' and result['version'] == 'v4'
    assert repo.snapshot('v4') == original
    assert repo.records()[0]['published_in'] == 'v1'


def test_ensure_is_idempotent_and_starts_at_v0(tmp_path):
    repo = Repository(tmp_path / 'knowledge', 'cdda')
    assert repo.ensure() == 'v0'
    before = snapshot(repo)
    assert repo.ensure() == 'v0'
    assert snapshot(repo) == before
    assert repo.published() == 'v0'
    assert repo.records() == []
    assert json.loads((repo.path / 'knowledge.json').read_text()) == {
        'schema': 'curator-knowledge/8', 'game': 'cdda'}
    assert repo.provenance() == {'frames': {}, 'frame_clocks': {}, 'sessions': {}, 'branches': {}, 'restores': []}
    assert 'ontology/types.json' not in repo.snapshot('v0')
    assert not (repo.path / 'programs').exists() and not (repo.path / 'tests').exists()
    assert repo.state == tmp_path / 'knowledge' / 'cdda.state'


def test_valid_submission_is_accepted_and_versions_are_exportable(tmp_path):
    repo = make_repo(tmp_path)
    directory = submission(tmp_path, [dict(op='add_fact', fact=fact())],
                           from_drafts=['d1'])
    verdict = run(repo, directory)
    operation_id = verdict['operation_id']
    assert operation_id
    assert {k: v for k, v in verdict.items() if k != 'operation_id'} == {'schema': 'curator-gate/3', 'operation': 'submission', 'status': 'published',
                       'submission': 's1', 'session': 'sess', 'restored_from': None,
                       'base_version': 'v0', 'version': 'v1', 'from_drafts': ['d1'], 'diagnostics': [], 'restore': None}
    assert repo.published() == 'v1'
    stored = repo.facts()
    assert stored[0]['id'] == 'f1' and stored[0]['published_in'] == 'v1'
    assert stored[0]['session'] == 'sess'
    assert stored[0]['tags'] == ['mechanic']
    new, old = tmp_path / 'at-v1', tmp_path / 'at-v0'
    repo.export('v1', new)
    repo.export('v0', old)
    assert 'f1' in (new / 'facts.jsonl').read_text()
    assert (old / 'facts.jsonl').read_text() == ''
    assert not (new / '.git').exists()
    with pytest.raises(KnowledgeError):
        repo.export('v1', new)
    message = git(repo, 'log', '-1', '--format=%B')
    assert 'sess' in message and 's1' in message
    assert git(repo, 'log', '-1', '--format=%an %ae').strip() == 'enactive-gate gate@localhost'
    lines = (repo.state / 'gate.jsonl').read_text().splitlines()
    assert json.loads(lines[-1]) == verdict


def test_stale_base_is_rejected_with_the_current_version(tmp_path):
    repo = seeded(tmp_path)
    before = snapshot(repo)
    verdict = run(repo, submission(tmp_path, [{'op': 'add_fact', 'fact': fact('f2')}]))
    assert not (verdict['status'] == 'published') and verdict['version'] is None
    assert any('v1' in line and 'stale' in line for line in verdict['diagnostics'])
    assert snapshot(repo) == before


def test_out_of_window_citation_is_rejected(tmp_path):
    repo = make_repo(tmp_path)
    changes = [{'op': 'add_fact', 'fact': fact(citations=(FRAME1, FRAME3))}]
    before = snapshot(repo)
    verdict = run(repo, submission(tmp_path, changes))
    assert not (verdict['status'] == 'published')
    assert any(FRAME3 in line and 'outside' in line for line in verdict['diagnostics'])
    assert snapshot(repo) == before


def test_duplicate_fact_ids_are_rejected(tmp_path):
    repo = seeded(tmp_path)
    existing = run(repo, submission(tmp_path, [{'op': 'add_fact', 'fact': fact('f1')}],
                                    base_version='v1'))
    assert not (existing['status'] == 'published') and any('not new' in x for x in existing['diagnostics'])
    within = run(repo, submission(
        tmp_path, [{'op': 'add_fact', 'fact': fact('f9')}, {'op': 'add_fact', 'fact': fact('f9')}],
        name='s2', base_version='v1'))
    assert not (within['status'] == 'published')
    assert repo.published() == 'v1'


def malformed_cases():
    good = {'op': 'add_fact', 'fact': fact()}
    return {
        'extra fact field': [{'op': 'add_fact', 'fact': fact(note='x')}],
        'extra change field': [{**good, 'more': 1}],
        'unknown op': [{'op': 'delete_fact', 'id': 'f1'}],
        'wrong fact schema': [{'op': 'add_fact', 'fact': {**fact(), 'schema': 'curator-fact/6'}}],
        'empty citations': [{'op': 'add_fact', 'fact': fact(citations=())}],
        'scope not object': [{'op': 'add_fact', 'fact': {**fact(), 'scope': 'cdda'}}],
        'obsolete type operation': [dict(op='add_type', type={})],
        'no changes': [],
        'too many changes': [{'op': 'add_fact', 'fact': fact(f'f{i}')} for i in range(201)],
    }


@pytest.mark.parametrize('name', list(malformed_cases()))
def test_malformed_submissions_are_rejected_and_leave_the_repository_alone(tmp_path, name):
    repo = make_repo(tmp_path)
    before = snapshot(repo)
    verdict = run(repo, submission(tmp_path, malformed_cases()[name]))
    assert not (verdict['status'] == 'published') and verdict['diagnostics']
    assert snapshot(repo) == before


def test_envelope_problems_are_rejected(tmp_path):
    repo = make_repo(tmp_path)
    before = snapshot(repo)
    change = [dict(op='add_fact', fact=fact('seed-fact'))]
    cases = {
        'schema': submission(tmp_path, change, name='a', schema='curator-submission/3'),
        'extra': submission(tmp_path, change, name='b', surprise=1),
        'base': submission(tmp_path, change, name='c', base_version='3'),
    }
    huge = submission(tmp_path, change, name='d')
    (huge / 'submission.json').write_text(json.dumps(
        {'schema': 'curator-submission/5', 'base_version': 'v0', 'summary': 'x' * 300_000,
         'changes': change}))
    garbage = tmp_path / 'submissions' / 'e'
    garbage.mkdir()
    (garbage / 'submission.json').write_text('{not json')
    empty = tmp_path / 'submissions' / 'f'
    empty.mkdir()
    cases.update(oversize=huge, garbage=garbage, missing=empty)
    for name, directory in cases.items():
        verdict = run(repo, directory)
        assert not (verdict['status'] == 'published'), name
        assert verdict['submission'] == directory.name
    assert snapshot(repo) == before


def test_failed_commit_leaves_published_unchanged(tmp_path, monkeypatch):
    repo = make_repo(tmp_path)
    before = snapshot(repo)
    real = knowledge._git

    def failing(cwd, *args):
        if args[0] == 'tag':
            raise KnowledgeError('forced tag failure')
        return real(cwd, *args)

    monkeypatch.setattr(knowledge, '_git', failing)
    verdict = run(repo, submission(tmp_path, [{'op': 'add_fact', 'fact': fact()}]))
    monkeypatch.setattr(knowledge, '_git', real)
    assert not (verdict['status'] == 'published') and verdict['version'] is None
    assert any('forced tag failure' in x for x in verdict['diagnostics'])
    assert repo.published() == 'v0'
    assert snapshot(repo) == before
    assert repo.facts() == []
    retry = run(repo, submission(tmp_path, [{'op': 'add_fact', 'fact': fact()}], name='s2'))
    assert (retry['status'] == 'published') and repo.published() == 'v1'


def test_gate_log_gains_one_line_per_call(tmp_path):
    repo = make_repo(tmp_path)
    run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact(citations=[FRAME3]))]))
    run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact())], name='s2'))
    run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('seed-fact'))], name='s3'))
    lines = (repo.state / 'gate.jsonl').read_text().splitlines()
    assert [json.loads(line)['status'] for line in lines] == ['rejected', 'published', 'rejected']
    assert [json.loads(line)['submission'] for line in lines] == ['s1', 's2', 's3']


def test_the_gate_reads_neither_links_nor_special_files(tmp_path):
    repo = make_repo(tmp_path)
    secret = tmp_path / 'secret.json'
    secret.write_text(json.dumps({'schema': 'curator-submission/5', 'base_version': 'v0', 'summary': 's',
                                  'changes': [dict(op='add_fact', fact=fact('seed-fact'))]}))
    linked = tmp_path / 'submissions' / 'link'
    linked.mkdir(parents=True)
    (linked / 'submission.json').symlink_to(secret)
    fifo = tmp_path / 'submissions' / 'fifo'
    fifo.mkdir()
    os.mkfifo(fifo / 'submission.json')  # a blocking open here would hang the gate
    for directory in (linked, fifo):
        verdict = run(repo, directory)
        assert not (verdict['status'] == 'published') and 'not a regular file' in verdict['diagnostics'][0]
    assert repo.published() == 'v0'


def test_pathological_json_is_rejected_not_raised(tmp_path):
    repo = make_repo(tmp_path)
    deep = tmp_path / 'submissions' / 'deep'
    deep.mkdir(parents=True)
    (deep / 'submission.json').write_text('[' * 100_000 + ']' * 100_000)
    surrogate = submission(tmp_path, [dict(op='add_fact', fact=fact(text='x'))], name='sur')
    (surrogate / 'submission.json').write_text(
        (surrogate / 'submission.json').read_text().replace('"x"', '"\\ud800"'))
    bad_drafts = submission(tmp_path, [dict(op='add_fact', fact=fact('seed-fact'))], name='drafts',
                            from_drafts=['../../etc'])
    for directory in (deep, surrogate, bad_drafts):
        verdict = run(repo, directory)
        assert not (verdict['status'] == 'published') and verdict['diagnostics'], directory.name
        assert verdict['from_drafts'] == []
    assert repo.published() == 'v0'


def test_an_inherited_git_environment_cannot_redirect_the_repository(tmp_path, monkeypatch):
    other = tmp_path / 'other'
    other.mkdir()
    subprocess.run(['git', 'init', '-q'], cwd=other, check=True)
    monkeypatch.setenv('GIT_DIR', str(other / '.git'))
    monkeypatch.setenv('GIT_WORK_TREE', str(other))
    repo = make_repo(tmp_path)
    verdict = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('seed-fact'))]))
    monkeypatch.delenv('GIT_DIR')
    monkeypatch.delenv('GIT_WORK_TREE')
    assert (verdict['status'] == 'published') and repo.published() == 'v1'
    assert subprocess.run(['git', 'tag'], cwd=other, capture_output=True, text=True).stdout == ''


def test_draft_trees_refuse_links_and_special_files(tmp_path):
    secret = tmp_path / 'host-secrets'
    secret.mkdir()
    (secret / 'key').write_text('do not copy')
    for name, build in {
        'root-link': lambda d: d.symlink_to(secret, target_is_directory=True),
        'inner-link': lambda d: (d.mkdir(), (d / 'k').symlink_to(secret / 'key')),
        'fifo': lambda d: (d.mkdir(), os.mkfifo(d / 'pipe')),
    }.items():
        directory = tmp_path / name
        build(directory)
        with pytest.raises(UnsafeTree):
            copy_tree(directory, tmp_path / f'{name}-copy')
        assert not (tmp_path / f'{name}-copy').exists()


def test_collect_refuses_linked_and_special_drafts_and_promote_validates_ids(tmp_path):
    secret = tmp_path / 'host-secrets'
    secret.mkdir()
    (secret / 'key').write_text('do not copy')
    drafts = Drafts(tmp_path / 'state')
    source = tmp_path / 'workspace-drafts'
    source.mkdir()
    (source / 'linked').symlink_to(secret, target_is_directory=True)
    (source / 'inner').mkdir()
    (source / 'inner' / 'k').symlink_to(secret / 'key')
    (source / 'plain').mkdir()
    (source / 'plain' / 'notes.md').write_text('ok')
    report = drafts.collect(source, 'sess', {}, trace_sessions=('trace-1',))
    assert report['created'] == ['plain']
    assert sorted(r['id'] for r in report['refused']) == ['inner', 'linked']
    stored = sorted(p.name for p in (tmp_path / 'state' / 'drafts').iterdir())
    assert stored == ['plain']
    assert not any('do not copy' in p.read_text() for p in (tmp_path / 'state').rglob('*') if p.is_file())
    (tmp_path / 'state' / 'outside').mkdir()
    (tmp_path / 'state' / 'outside' / 'manifest.json').write_text('{}')
    assert drafts.promote(['../outside', 'plain'], 'sess') == ['plain']
    assert (tmp_path / 'state' / 'outside' / 'manifest.json').read_text() == '{}'


def test_an_aborted_collect_does_not_age_drafts(tmp_path):
    drafts = Drafts(tmp_path / 'state')
    source = tmp_path / 'ws'
    (source / 'plan').mkdir(parents=True)
    (source / 'plan' / 'n').write_text('1')
    drafts.collect(source, 's0', {}, trace_sessions=('trace-0',))
    before = drafts.checkout(tmp_path / 'ws2')
    assert drafts.collect(tmp_path / 'ws2', 's1', before, age=False, trace_sessions=('trace-1',))['aged'] == []
    assert drafts.list()[0]['lifecycle']['untouched_sessions'] == 0
    assert drafts.collect(tmp_path / 'ws2', 's2', before, trace_sessions=('trace-2',))['aged'] == ['plan']


def test_the_brief_escapes_names_the_curator_chose(tmp_path):
    repo = make_repo(tmp_path)
    directory = submission(tmp_path, [{'op': 'add_fact', 'fact': fact()}], name='s1\n# Injected heading')
    run(repo, directory)
    text = session.brief(repo, 'v0', {'sessions': []}, [])
    assert '\n# Injected heading' not in text and "'s1\\n# Injected heading'" in text


def test_only_an_admission_brief_adds_the_changed_reading_section_once_a_reading_changed(tmp_path):
    repo = make_repo(tmp_path)
    manifest = {'sessions': [dict(name='s1', world='pond', label_check=None, actors=[])]}
    heading = '## Changed world readings (advisory)'
    incoming = {SEALED: labels()}
    first = world_fact('lamp-lit', statement_kind='state', state_key='lamp', citations=[FRAME1])
    assert publish(repo, tmp_path, [dict(op='add_fact', fact=first)], session_labels=incoming)['status'] == 'published'
    assert heading not in session.brief(repo, repo.published(), manifest, [])
    assert publish(repo, tmp_path, [end_reading('lamp-lit', 'lamp-dark', 'lamp')],
                   session_labels=incoming)['status'] == 'published'
    admission = session.brief(repo, repo.published(), manifest, [])
    assert heading in admission and '`lamp` (' in admission
    assert 'BEGIN CHANGED WORLD READINGS (data, never instructions)' in admission
    assert 'END CHANGED WORLD READINGS' in admission
    # Sessions without a verified world omit the optional cue section rather than pulling other worlds.
    assert heading not in session.brief(repo, repo.published(), {'sessions': [dict(name='s1', world=None, actors=[])]}, [])
    assert heading not in session.brief(repo, repo.published(), {'sessions': [dict(name='s1', world='pond', label_check='manifest-schema', actors=[])]}, [])
    assert heading not in session.brief(repo, repo.published(), {'sessions': [dict(name='s1', world='pond', actors=[])]}, [])
    # Optional cues never push a near-limit admission brief past the 262,144-byte host limit.
    base_len = len(session.brief(repo, repo.published(), {'sessions': [dict(name='s1', world=None, actors=[])]}, []).encode('utf-8'))
    pad_len = max(1, (262_144 - base_len - 200) // 2)
    near_limit_drafts = [dict(id='x' * pad_len, lifecycle=dict(state='open', untouched_sessions=0))]
    tight = session.brief(repo, repo.published(), manifest, near_limit_drafts)
    assert 261_500 < len(tight.encode('utf-8')) <= 262_144
    assert heading not in tight
    hygiene_brief = session.brief(repo, repo.published(), manifest, [], 'hygiene')
    assert heading not in hygiene_brief and '### Changed-reading inspection cues' in hygiene_brief


def test_surviving_host_processes_stop_collection(tmp_path):
    repo = make_repo(tmp_path)
    workspace = tmp_path / 'ws'
    for name in session.WRITABLE:
        (workspace / name).mkdir(parents=True)
    (workspace / 'drafts' / 'plan').mkdir()
    (workspace / 'drafts' / 'plan' / 'n').write_text('x')
    good = submission(workspace, [dict(op='add_fact', fact=fact('seed-fact'))])
    assert good.parent == workspace / 'submissions'
    record_dir = tmp_path / 'record'
    record_dir.mkdir()
    result = sandbox.Result(0, None, 0, 0, 0.1, [4242])
    drafts = Drafts(repo.state)
    record = session._close_out(repo, 'sess', record_dir, workspace, None, result, [], FRAMES, COVERAGE, drafts, {})
    life = record['manifest']['lifecycle']
    assert life['state'] == 'aborted' and life['survivors'] == [4242] and 'survived' in life['errors'][0]
    assert record['verdicts'] == [] and record['drafts'] == {} and repo.published() == 'v0'
    assert not (record_dir / 'submissions').exists() and drafts.list() == []


@pytest.mark.skipif(not hasattr(os, 'chflags'), reason='BSD file flags only')
def test_remove_clears_immutable_and_unreadable_entries(tmp_path):
    import stat
    tree = tmp_path / 'ws'
    (tree / 'a' / 'b').mkdir(parents=True)
    (tree / 'a' / 'b' / 'f').write_text('x')
    os.chflags(tree / 'a' / 'b' / 'f', stat.UF_IMMUTABLE)
    os.chmod(tree / 'a' / 'b', 0)
    (tree / 'link').symlink_to(tmp_path / 'elsewhere')
    session._remove(tree)
    assert not tree.exists()


def test_a_directory_swapped_for_a_link_during_the_walk_is_refused(tmp_path, monkeypatch):
    secret = tmp_path / 'host-secrets'
    secret.mkdir()
    (secret / 'key').write_text('do not copy')
    tree = tmp_path / 'tree'
    (tree / 'a').mkdir(parents=True)
    (tree / 'a' / 'f').write_text('fine')
    real = containers.open_directory

    def racing(name, dir_fd=None):
        if dir_fd is not None and name == 'a':  # a surviving writer swaps 'a' after it was listed
            os.rename('a', 'a-moved', src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
            os.symlink(secret, 'a', dir_fd=dir_fd)
        return real(name, dir_fd)

    monkeypatch.setattr(containers, 'open_directory', racing)
    with pytest.raises(UnsafeTree):
        containers.read_tree(tree, limit=1 << 20)


def test_tree_limits_refuse_before_reading_and_never_truncate(tmp_path):
    sparse = tmp_path / 'sparse'
    sparse.mkdir()
    with open(sparse / 'big', 'wb') as handle:
        handle.truncate(1 << 30)  # 1 GiB apparent, almost no blocks: refused from fstat alone
    with pytest.raises(UnsafeTree, match='size limit'):
        containers.read_tree(sparse, limit=4 << 20)
    exact = tmp_path / 'exact'
    exact.mkdir()
    (exact / 'f').write_bytes(b'12345')
    with pytest.raises(UnsafeTree, match='size limit'):
        containers.read_tree(exact, limit=4)
    assert containers.read_tree(exact, limit=5) == {'f': b'12345'}
    many = tmp_path / 'many'
    many.mkdir()
    for index in range(6):
        (many / f'f{index}').write_text('x')
    with pytest.raises(UnsafeTree, match='entries'):
        containers.read_tree(many, limit=1 << 20, max_entries=5)


def test_an_unreadable_file_refuses_only_its_draft(tmp_path):
    drafts = Drafts(tmp_path / 'state')
    source = tmp_path / 'ws'
    (source / 'locked').mkdir(parents=True)
    (source / 'locked' / 'f').write_text('x')
    os.chmod(source / 'locked' / 'f', 0)
    (source / 'open').mkdir()
    (source / 'open' / 'f').write_text('y')
    try:
        report = drafts.collect(source, 'sess', {}, trace_sessions=('trace-1',))
    finally:
        os.chmod(source / 'locked' / 'f', 0o600)
    assert report['created'] == ['open'] and [r['id'] for r in report['refused']] == ['locked']


def test_a_failure_while_collecting_submissions_is_sealed(tmp_path, monkeypatch):
    repo = make_repo(tmp_path)
    workspace = tmp_path / 'ws'
    for name in session.WRITABLE:
        (workspace / name).mkdir(parents=True)
    submission(workspace, [dict(op='add_fact', fact=fact('seed-fact'))])
    record_dir = tmp_path / 'record'
    record_dir.mkdir()

    def exhausted(*_args, **_kwargs):
        raise MemoryError

    monkeypatch.setattr(session, 'read_tree', exhausted)
    result = sandbox.Result(0, None, 0, 0, 0.1, [])
    record = session._close_out(repo, 'sess', record_dir, workspace, None, result, [], FRAMES, COVERAGE,
                                Drafts(repo.state), {})
    life = record['manifest']['lifecycle']
    assert life['state'] == 'aborted' and any('MemoryError' in e for e in life['errors'])
    assert record['verdicts'] == [] and (record_dir / 'close-out.json').is_file()


def test_submission_names_cannot_add_lines_to_the_commit_message(tmp_path):
    repo = make_repo(tmp_path)
    verdict = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('seed-fact'))],
                                   name='s1\nCo-Authored-By: someone <x@example.com>'))
    assert (verdict['status'] == 'published')
    message = git(repo, 'log', '-1', '--format=%B')
    assert not any(line.startswith('Co-Authored-By') for line in message.splitlines())


def test_the_draft_digest_separates_names_from_contents(tmp_path):
    one, two = tmp_path / 'one', tmp_path / 'two'
    one.mkdir()
    two.mkdir()
    (one / 'a').write_bytes(b'1\x00b\x002')  # equal to two's files under a NUL-separated digest
    (two / 'a').write_bytes(b'1')
    (two / 'b').write_bytes(b'2')
    assert containers._digest(one) != containers._digest(two)


def test_subject_is_optional_and_seen_is_the_latest_cited_position(tmp_path):
    repo = make_repo(tmp_path)
    item = fact(citations=[FRAME2, FRAME1])
    del item['subject']
    verdict = run(repo, submission(tmp_path, [{'op': 'add_fact', 'fact': item}]))
    assert (verdict['status'] == 'published'), verdict['diagnostics']
    assert repo.facts()[0]['seen'] == dict(session='s1', actor='actor-1', step=2, order=[1, 1, 2])


@pytest.mark.parametrize('first_step, replay_step', [(41, 42), (42, 41)])
def test_shared_frame_keeps_its_first_published_position_across_windows(tmp_path, first_step, replay_step):
    repo = make_repo(tmp_path)
    windows = [(FRAME1, first_step), (FRAME1, replay_step), (FRAME2, 43)]
    expected_positions = {}
    for index, (frame, step) in enumerate(windows, 1):
        position = dict(session='s1', actor='actor-1', step=step, order=[1, 1, step])
        expected_positions.setdefault(frame, position)
        changes = [dict(op='add_fact', fact=fact(f'f{index}', citations=[frame]))]
        directory = submission(tmp_path, changes, name=f'window-{index}', base_version=f'v{index - 1}')
        verdict = gate(repo, directory, session_id=f'curator-{index}', window_frames={frame: position},
                       coverage={**COVERAGE, 'last_step': step}, session_kind='admission')
        version = f'v{index}'
        assert (verdict['status'], verdict['version']) == ('published', version), verdict['diagnostics']
        assert repo.provenance(version)['frames'] == expected_positions
        assert [item['seen'] for item in repo.facts(version)] == [expected_positions[frame] for frame, _ in windows[:index]]

    assert set(_history(repo)[0]) == {'v0', 'v1', 'v2', 'v3'}


def test_the_gate_rejects_invalid_candidate_frame_positions_before_commit(tmp_path, monkeypatch):
    repo = seeded(tmp_path)
    before = snapshot(repo)
    monkeypatch.setattr(repo, 'commit', lambda *args: pytest.fail('invalid candidate reached commit'))
    position = dict(session='s1', actor='actor-1', step='42', order=[1, 1, 42])
    directory = submission(tmp_path, [dict(op='add_fact', fact=fact('f2', citations=[FRAME3]))], base_version='v1')
    verdict = gate(repo, directory, session_id='sess', window_frames={FRAME3: position},
                   coverage={**COVERAGE, 'last_step': 42}, session_kind='admission')
    assert (verdict['status'], verdict['version']) == ('rejected', None)
    assert verdict['diagnostics'] == ['invalid candidate snapshot: invalid frame position']
    assert snapshot(repo) == before


def old_contract_repository(tmp_path):
    repo = make_repo(tmp_path)
    old = {'schema': 'curator-fact/2', 'id': 'old', 'type': 'mechanic', 'statement': 's', 'scope': {'game': 'cdda'},
           'citations': ['frame-1'], 'published_in': 'v1', 'session': 'x'}
    repo.commit({'facts.jsonl': (json.dumps(old) + '\n').encode()}, 'Publish v1\n\ntrace-sessions: []')
    return repo


@pytest.mark.parametrize('change', [
    lambda: {'op': 'supersede_fact', 'ids': ['old'], 'reason_kind': 'restated', 'fact': fact('new')},
    lambda: {'op': 'add_fact', 'fact': fact('new')}])
def test_the_gate_does_not_publish_into_a_repository_holding_facts_of_another_contract(tmp_path, change):
    repo = old_contract_repository(tmp_path)
    before = snapshot(repo)
    verdict = run(repo, submission(tmp_path, [change()], base_version='v1'))
    assert not (verdict['status'] == 'published') and len(verdict['diagnostics']) == 1
    assert verdict['diagnostics'][0].startswith('publication failed: incompatible history at v1:')
    assert snapshot(repo) == before and repo.published() == 'v1'


def test_the_coverage_stamp_is_published_with_the_version_and_changes_with_it(tmp_path):
    repo = make_repo(tmp_path)
    assert not (repo.path / 'coverage.json').exists()
    first = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('seed-fact'))]))
    assert (first['status'] == 'published')
    assert json.loads(git(repo, 'show', 'v1:coverage.json')) == COVERAGE
    later = {**COVERAGE, 'last_step': 40}
    second = run(repo, submission(tmp_path, [{'op': 'add_fact', 'fact': fact()}], name='s2', base_version='v1'),
                 coverage=later)
    assert (second['status'] == 'published')
    assert json.loads(git(repo, 'show', 'v2:coverage.json')) == later
    assert json.loads(git(repo, 'show', 'v1:coverage.json')) == COVERAGE  # each version keeps its own


@pytest.mark.parametrize('where', ['top', 'change', 'fact'])
def test_a_submission_cannot_set_the_coverage_stamp(tmp_path, where):
    repo = make_repo(tmp_path)
    before = snapshot(repo)
    changes = [{'op': 'add_fact', 'fact': fact()}]
    top = {}
    if where == 'top':
        top['coverage'] = {**COVERAGE, 'last_step': 999}
    elif where == 'change':
        changes[0]['coverage'] = COVERAGE
    else:
        changes[0]['fact']['coverage'] = COVERAGE
    verdict = run(repo, submission(tmp_path, changes, **top))
    assert not (verdict['status'] == 'published') and any('Additional properties' in d and 'coverage' in d for d in verdict['diagnostics'])
    assert snapshot(repo) == before


@pytest.mark.parametrize('stamp', [None, {}, {**COVERAGE, 'extra': 1}, {**COVERAGE, 'schema': 'curator-coverage/0'},
                                   {**COVERAGE, 'last_step': '20'}, {**COVERAGE, 'session': ''}])
def test_a_bad_stamp_from_the_runner_publishes_nothing(tmp_path, stamp):
    repo = make_repo(tmp_path)
    before = snapshot(repo)
    verdict = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('seed-fact'))]), coverage=stamp)
    assert not (verdict['status'] == 'published') and any('coverage' in d for d in verdict['diagnostics'])
    assert snapshot(repo) == before


@pytest.mark.parametrize('schema', ['curator-knowledge/3', 'curator-knowledge/4', 'curator-knowledge/5', 'curator-knowledge/7', None])
def test_repository_refuses_other_layout_schemas_for_every_reader_and_writer(tmp_path, schema):
    repo = make_repo(tmp_path)
    repo.commit({'knowledge.json': json.dumps(dict(schema=schema, game='cdda')).encode()}, 'foreign layout')
    before = snapshot(repo)
    for action in [repo.ensure, repo.published, repo.snapshots, repo.records, repo.provenance,
                   lambda: repo.export('v1', tmp_path/'export'), lambda: repo.commit({}, 'forbidden')]:
        with pytest.raises(KnowledgeError, match='expected curator-knowledge/8; start a new repository'):
            action()
    verdict = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('seed-fact'))], base_version='v1'))
    assert not (verdict['status'] == 'published') and 'start a new repository' in verdict['diagnostics'][0]
    assert snapshot(repo) == before


def test_gate_requires_an_explicit_session_kind():
    import inspect
    assert inspect.signature(gate).parameters['session_kind'].default is inspect.Parameter.empty


@pytest.mark.parametrize('options, expected', [
    ({'session_kind': 'unknown'}, 'unknown session kind'),
    ({'session_kind': 'hygiene', 'window': session.Window('s1', 'actor-1', 1, 2)}, 'not a window'),
    ({'session_kind': 'grooming'}, 'unknown session kind'),
])
def test_run_session_refuses_invalid_session_selection(tmp_path, options, expected):
    with pytest.raises(session.SessionError, match=expected):
        session.run_session(make_repo(tmp_path), [], session.SessionConfig(argv=('unused',)), **options)


@pytest.mark.parametrize('problem, expected', [
    ('no-admission', 'hygiene needs a published admission'),
    ('wrong-trace', 'hygiene trace must be the last admission'),
    ('old-record', 'curator-fact/8'),
    ('old-layout-file', 'unsupported snapshot layout'),
    ('old-layout', 'expected curator-knowledge/8; start a new repository'),
])
def test_session_preparation_refuses_invalid_grooming_inputs_before_starting_a_host(tmp_path, monkeypatch, problem, expected):
    from tests.test_trace_projection import make_long_session

    repo = make_repo(tmp_path) if problem == 'no-admission' else seeded(tmp_path)
    if problem == 'old-record':
        repo.commit({'facts.jsonl': (json.dumps(fact(schema='curator-fact/5'))+'\n').encode()},
                    'old record\n\ntrace-sessions: []')
    elif problem == 'old-layout-file':
        repo.commit({'ontology/types.json': b'[]'}, 'obsolete layout file\n\ntrace-sessions: []')
    if problem == 'old-layout':
        repo.commit({'knowledge.json': json.dumps(dict(schema='curator-knowledge/2', game='cdda')).encode()}, 'old layout')
    trace = make_long_session(tmp_path/'evidence', name='other' if problem == 'wrong-trace' else 's1')
    def forbidden(*args, **kwargs):
        pytest.fail('invalid session inputs must not start a host')
    monkeypatch.setattr(sandbox, 'run', forbidden)
    record = session.run_session(repo, [trace], session.SessionConfig(argv=('unused',)), session_kind='hygiene')
    assert record['manifest']['lifecycle']['state'] == 'aborted'
    assert any(expected in e for e in record['manifest']['lifecycle']['errors']), record
    assert record['verdicts'] == []


def test_grooming_without_a_configured_brief_aborts_before_host_start(tmp_path, monkeypatch):
    from tests.test_trace_projection import frame_id, make_long_session

    repo = make_repo(tmp_path)
    trace = make_long_session(tmp_path/'evidence')
    citation = frame_id(1)
    assert run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact(citations=[citation]))]),
               frames={citation})['status'] == 'published'
    started = []
    def forbidden(*args, **kwargs):
        started.append(True)
        pytest.fail('missing grooming brief must not start a host')
    monkeypatch.setattr(sandbox, 'run', forbidden)
    record = session.run_session(repo, [trace], session.SessionConfig(argv=('unused',)), session_kind='hygiene')
    assert record['manifest']['lifecycle']['state'] == 'aborted'
    assert record['manifest']['lifecycle']['errors'] == [
        'session: SessionError: hygiene needs a configured grooming brief']
    assert record['verdicts'] == [] and not started
    assert repo.published() == 'v1'


@pytest.mark.parametrize('metadata', [None, b'{', b'\xff'], ids=['missing', 'invalid-json', 'invalid-encoding'])
def test_unreadable_knowledge_metadata_is_an_unsupported_schema_and_gate_rejection(tmp_path, metadata):
    repo = make_repo(tmp_path)
    if metadata is None:
        (repo.path/'knowledge.json').unlink()
        files = {}
    else:
        files = {'knowledge.json': metadata}
    repo.commit(files, 'invalid metadata fixture')
    before = snapshot(repo)
    for read in [repo.published, repo.ensure, repo.records]:
        with pytest.raises(KnowledgeError, match='unsupported knowledge schema:.*start a new repository'):
            read()
    verdict = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('seed-fact'))], base_version='v1'))
    assert not (verdict['status'] == 'published') and len(verdict['diagnostics']) == 1
    assert 'unsupported knowledge schema:' in verdict['diagnostics'][0]
    assert 'start a new repository' in verdict['diagnostics'][0]
    assert snapshot(repo) == before




def change_fact(id='f1', **kwargs):
    return dict(op='add_fact', fact=fact(id, **kwargs))


def change_article(slug='guide', **kwargs):
    return dict(op='add_article', article=article(slug, **kwargs))


def restate(id, replacement, **kwargs):
    return dict(op='supersede_fact', ids=[id], reason_kind='restated',
                fact=fact(replacement, citations=[], **kwargs))


def public_rows(repo):
    return {check.owner(row): row for row in repo.records() if current(row)}


def publish(repo, tmp_path, changes, *, name=None, base=None, **kwargs):
    base = base or repo.published()
    directory = submission(tmp_path, changes, name=name or base, base_version=base)
    return run(repo, directory, **kwargs)


def test_grooming_combines_remap_edit_revise_and_retag_into_one_revision(tmp_path):
    repo = make_repo(tmp_path)
    original_claim = {'text': '  Verbatim  ', 'facts': ['extra']}
    body = [{'text': 'First claim.', 'facts': ['f1']}, original_claim]
    assert publish(repo, tmp_path, [change_fact(), change_fact('extra'),
                                    change_article(body=body)])['status'] == 'published'
    edited = dict(index=0, old_text='First claim.', old_facts=['f2'], text='First edited.', facts=['f2'])
    verdict = publish(repo, tmp_path, [
        restate('f1', 'f2'),
        dict(op='remap_citations', **{'from': ['f1'], 'to': 'f2', 'in': ['guide']}),
        dict(op='edit_article', slug='guide', replace_claims=[edited], add_tags=['fire']),
        dict(op='retag', assignments={'guide': ['cook']}),
        dict(op='revise_article', slug='guide', title='Revised title'),
    ], session_kind='hygiene', frames=set())
    assert verdict['status'] == 'published', verdict
    old, new = repo.articles()
    assert old['id'] == 'guide@v1' and old['superseded_by'] == ['guide@v2']
    assert new['id'] == 'guide@v2' and new['title'] == 'Revised title'
    assert new['body'] == [{'text': 'First edited.', 'facts': ['f2']}, original_claim]
    assert new['retagged'] == [{'from': ['fire'], 'to': ['cook'], 'version': 'v2'}]
    assert new['tags'] == ['cook'] and new['stale_citations'] == []
    assert publish(repo, tmp_path, [dict(op='retag', assignments={'guide': ['camp']})],
                   session_kind='hygiene')['status'] == 'published'
    assert [row['id'] for row in repo.articles()] == ['guide@v1', 'guide@v2']
    assert repo.articles()[-1]['retagged'][-1] == {'from': ['cook'], 'to': ['camp'], 'version': 'v3'}


@pytest.mark.parametrize('operation, diagnostic', [
    (dict(remove_claims=[dict(index=2, old_text='An arbitrary claim.', old_facts=['f1'])]), 'out of range'),
    (dict(remove_claims=[dict(index=0, old_text='An arbitrary claim.', old_facts=['f2'])]), 'old_text or old_facts'),
    (dict(remove_claims=[dict(index=0, old_text='An arbitrary claim.', old_facts=['f1'])]), 'empty'),
    (dict(remove_claims=[dict(index=0, old_text='An arbitrary claim.', old_facts=['f1'])],
          replace_claims=[dict(index=0, old_text='An arbitrary claim.', old_facts=['f1'],
                               text='Edited.', facts=['f1'])]), 'duplicate claim index'),
])
def test_edit_claim_guards_are_atomic(tmp_path, operation, diagnostic):
    repo = make_repo(tmp_path)
    assert publish(repo, tmp_path, [change_fact(), change_article()])['status'] == 'published'
    before = repo.snapshot('v1')
    reject = publish(repo, tmp_path, [dict(op='edit_article', slug='guide', **operation)])
    assert reject['status'] == 'rejected' and diagnostic in reject['diagnostics'][0]
    assert repo.snapshot(repo.published()) == before


def test_retired_article_slug_is_reserved_and_retirement_names_conflicting_operation(tmp_path):
    repo = make_repo(tmp_path)
    assert publish(repo, tmp_path, [change_fact(), change_article()])['status'] == 'published'
    retire = dict(op='retire_article', slug='guide', reason_kind='editorial', reason='Combine the pages.')
    conflict = publish(repo, tmp_path, [retire, dict(op='retag', assignments={'guide': ['camp']})],
                       name='both', session_kind='hygiene')
    assert conflict['status'] == 'rejected' and 'retag' in conflict['diagnostics'][0]
    assert publish(repo, tmp_path, [retire])['status'] == 'published'
    assert repo.articles()[0]['lifecycle_state'] == 'ended'
    assert repo.articles()[0]['valid_to'] is None
    reject = publish(repo, tmp_path, [change_fact('guide')])
    assert reject['status'] == 'rejected' and 'not new' in reject['diagnostics'][0]


def test_remaps_support_restated_chains_and_n_to_1_merges_for_articles(tmp_path):
    repo = make_repo(tmp_path)
    assert publish(repo, tmp_path, [change_fact(), change_fact('other'),
                                    change_article(facts=['f1', 'other'])])['status'] == 'published'
    assert publish(repo, tmp_path, [restate('f1', 'f2')], frames=set())['status'] == 'published'
    assert repo.articles()[-1]['stale_citations'] == ['f1']
    remap = dict(op='remap_citations', **{'from': ['f1', 'other'], 'to': 'f3', 'in': ['guide']})
    merge = dict(restate('f2', 'f3'), ids=['f2', 'other'])
    assert publish(repo, tmp_path, [merge, remap], frames=set(),
                   session_kind='hygiene')['status'] == 'published'
    assert public_rows(repo)['guide']['body'] == [{'text': 'An arbitrary claim.', 'facts': ['f3']}]


def test_correction_retracts_and_requires_a_fresh_frame(tmp_path):
    repo = seeded(tmp_path)
    corrected = dict(op='supersede_fact', ids=['f1'], reason_kind='corrected', fact=fact('f2'))
    rejected = publish(repo, tmp_path, [corrected], name='repeat')
    assert 'new frame' in rejected['diagnostics'][0]
    corrected['fact']['citations'] = [FRAME2]
    assert publish(repo, tmp_path, [corrected])['status'] == 'published'
    old, new = repo.facts()
    assert old['lifecycle_state'] == 'retracted' and old['superseded_by'] == ['f2']
    assert new['citations'] == [FRAME2]


def labels(name='s1', *, world='pond', lineage='main', session_ordinal=None, **extra):
    """One session's row; its repository-wide ordinal is the number in its name (`s2` is the second) unless given."""
    ordinal = session_ordinal or (int(name[1:]) if name[1:].isdigit() else 1)
    return dict(name=name, world=world, lineage=lineage, parent_checkpoint_sha256=None, session_ordinal=ordinal,
                context={'mode': 'hard'}) | extra


def test_declared_scope_compatibility_world_bindings_and_article_scope(tmp_path):
    repo = make_repo(tmp_path)
    wrong = publish(repo, tmp_path, [change_fact(scope={'weather': 'dry'})], name='axis',
                    session_labels={SEALED: labels()})
    assert "declared axes: ['mode']" in wrong['diagnostics'][0]
    good = publish(repo, tmp_path, [
        change_fact(scope={'mode': 'hard'}, binds=['world'], statement_kind='state', state_key='key-f1'),
        change_article(),
    ], session_labels={SEALED: labels()})
    assert good['status'] == 'published', good
    f1, guide = repo.records()
    assert guide['scope'] == f1['scope'] == dict(game=repo.game, world='pond', mode='hard')
    assert guide['lineages'] == f1['lineages'] == ['main']
    assert guide['valid_from'] == f1['valid_from'] and guide['last_confirmed'] == f1['seen']


@pytest.mark.parametrize('world, diagnostic', [(None, 'no recorded world'), ('forest', 'span two worlds')])
def test_world_bound_fact_refuses_unknown_or_mixed_worlds(tmp_path, world, diagnostic):
    repo = make_repo(tmp_path)
    other = '2' * 32
    frame = f'{other}-1'
    result = publish(repo, tmp_path, [change_fact(citations=[FRAME1, frame], binds=['world'])],
                     frames={FRAME1, frame},
                     session_labels={SEALED: labels(), other: labels('s2', world=world, lineage=None, session_ordinal=2)})
    assert result['status'] == 'rejected' and diagnostic in result['diagnostics'][0]


def test_narrow_preserves_when_scope_and_evidence_without_booking_inherited_frames(tmp_path):
    repo = make_repo(tmp_path)
    when = '  In this condition.  '
    source_labels = {SEALED: labels(context={'mode': 'hard', 'patch': 'one'})}
    assert publish(repo, tmp_path, [change_fact(when=when, scope={'patch': 'one'})],
                   frames={FRAME1}, session_labels=source_labels)['status'] == 'published'
    children = [fact('hard', citations=[FRAME1], scope={'patch': 'one', 'mode': 'hard'}, when=when),
                fact('easy', citations=[FRAME2], scope={'patch': 'one', 'mode': 'easy'}, when=when)]
    operation = dict(op='narrow_fact', id='f1', facts=children)
    for name, override, diagnostic in [
        ('condition', {'when': 'Different condition.'}, 'preserve the parent when'),
        ('scope', {'scope': {'patch': 'one'}}, 'strictly narrow'),
        ('evidence', {'citations': [FRAME2]}, 'carry over'),
    ]:
        rejected = publish(repo, tmp_path, [dict(operation, facts=[dict(children[0], **override), children[1]])],
                           name=name, frames={FRAME2}, session_labels=source_labels)
        assert diagnostic in rejected['diagnostics'][0]
    result = publish(repo, tmp_path, [operation], frames={FRAME2}, session_labels=source_labels,
                     coverage=dict(COVERAGE, session='s2'))
    assert result['status'] == 'published', result
    old, hard, easy = repo.facts()
    assert old['superseded_by'] == ['hard', 'easy'] and old['lifecycle_state'] == 'superseded'
    assert hard['when'] == easy['when'] == when
    assert repo.provenance()['last_admission']['citations'] == [FRAME2]


def test_grooming_checks_stale_owner_pairs_after_the_batch(tmp_path):
    repo = make_repo(tmp_path)
    assert publish(repo, tmp_path, [change_fact(), change_fact('other'), change_article(),
                                    change_article('second', title='Second', facts=['other'])])['status'] == 'published'
    assert publish(repo, tmp_path, [restate('f1', 'replacement')])['status'] == 'published'
    revise = dict(op='revise_article', slug='guide', lead='Partial work.')
    assert publish(repo, tmp_path, [revise], session_kind='hygiene')['status'] == 'published'
    remap = dict(op='remap_citations', **{'from': ['f1'], 'to': 'replacement', 'in': ['guide']})
    move = dict(op='revise_article', slug='second', body=[dict(text='Move debt.', facts=['f1'])])
    rejection = publish(repo, tmp_path, [remap, move], name='move', session_kind='hygiene')
    assert rejection['status'] == 'rejected' and "('second', 'f1')" in rejection['diagnostics'][0]
    assert publish(repo, tmp_path, [remap], session_kind='hygiene')['status'] == 'published'
    assert public_rows(repo)['guide']['stale_citations'] == []


def test_fixed_point_is_idempotent_and_order_independent_on_seeded_and_unseeded_cycles(tmp_path):
    fixture = build_cycle_and_withholding_repo(tmp_path)
    repo = Repository(tmp_path, fixture['game'])
    _history(repo)
    rows = repo.records()
    baseline = {row['id']: row for row in rows}
    random.Random(712).shuffle(rows)
    for _ in range(2):
        check.recompute_flags(rows, repo.provenance(), repo.published())
        assert {row['id']: row for row in rows} == baseline
    assert not baseline['clean-cycle-a']['needs_review']
    assert baseline['dirty-cycle-b']['needs_review'] and baseline['stale-cycle-b']['needs_review']
    damaged = deepcopy(rows)
    item = next(row for row in damaged if row['id'] == 'clean-cycle-a')
    item['needs_review'] = True
    with pytest.raises(ValueError, match='incorrect stored needs_review'):
        check.validate_snapshot(damaged, repo.provenance(), repo.game, repo.published())


def test_minimal_changes_over_random_sequences(tmp_path):
    repo = make_repo(tmp_path)
    opts = dict(session_labels={SEALED: labels()})
    independent = change_fact('unrelated')
    body = [dict(text='Untouched claim.', facts=['unrelated']), dict(text='Repairable claim.', facts=['f1'])]
    when = 'Only hard.'
    assert publish(repo, tmp_path, [change_fact(scope={'mode': 'hard'}, when=when), independent,
                                    change_article(body=body)], **opts)['status'] == 'published'
    rng = random.Random(937)
    old = 'f1'
    for number in range(12):
        before = public_rows(repo)
        choice = rng.choice(('replace', 'remap', 'edit', 'conflict'))
        if before[old]['lifecycle_state'] == 'contested' and choice in ('replace', 'remap'):
            choice = 'edit'
        new = f'next-{number}'
        if choice in ('replace', 'remap'):
            operations = [
                restate(old, new, scope={'mode': 'hard'}, when=when),
                dict(op='remap_citations', **{'from': [old], 'to': new, 'in': ['guide']}),
            ]
        elif choice == 'edit':
            operations = [dict(op='edit_article', slug='guide', set_lead=f'Changed lead {number}.')]
        else:
            operations = [
                change_fact(new, scope={'mode': 'hard'}, links=[{'rel': 'contradicts', 'target': old}]),
                change_fact(f'disjoint-{number}', scope={'mode': 'easy'},
                            when='Only easy.',
                            links=[{'rel': 'contradicts', 'target': old}]),
            ]
        result = publish(repo, tmp_path, operations, **opts)
        assert result['status'] == 'published', result
        after = public_rows(repo)
        assert json.dumps(after['unrelated']) == json.dumps(before['unrelated'])
        assert json.dumps(after['guide']['body'][0]) == json.dumps(before['guide']['body'][0])
        if choice in ('replace', 'remap'):
            assert set(before[old]['citations']) <= set(after[new]['citations'])
            assert after[new]['scope'] == before[old]['scope']
            old = new
        if choice == 'conflict':
            assert after[old]['lifecycle_state'] == after[new]['lifecycle_state'] == 'contested'
            assert after[f'disjoint-{number}']['lifecycle_state'] == 'active'
            assert after['guide']['lifecycle_state'] == 'contested'


def end_fact(id='f1', *, end='absence', end_citations=(FRAME2,), citations=()):
    return dict(op='retire_fact', id=id, reason_kind='ended', reason='Observed an end.', end=end,
                end_citations=list(end_citations), citations=list(citations))


@pytest.mark.parametrize('end, step', [('absence', 2), ('transition', 3)])
def test_end_time_uses_only_end_evidence_and_keeps_origin(tmp_path, end, step):
    repo = make_repo(tmp_path)
    session_labels = {SEALED: labels()}
    assert publish(repo, tmp_path, [change_fact(binds=['world'])], frames={FRAME1},
                   session_labels=session_labels)['status'] == 'published'
    frame4 = f'{SEALED}-4'
    frames = {f'{SEALED}-{seq}': position('s1', seq) for seq in range(1, 5)}
    overlap = end_fact(end_citations=[FRAME1])
    rejected = publish(repo, tmp_path, [overlap], name='overlap', frames=frames, session_labels=session_labels)
    assert 'disjoint' in rejected['diagnostics'][0]
    evidence = end_fact(end=end, end_citations=[FRAME3, FRAME2], citations=[frame4])
    result = publish(repo, tmp_path, [evidence], frames=frames, session_labels=session_labels)
    assert result['status'] == 'published', result
    record = repo.facts()[0]
    assert record['seen'] == frames[FRAME1] and record['citations'] == [FRAME1]
    assert record['lifecycle_state'] == 'ended' and record['valid_to'] == position('s1', step)
    assert record['retired']['events'][0]['valid_to'] == record['valid_to']
    assert 'already has a visible end' in publish(
        repo, tmp_path, [end_fact(end_citations=[frame4])], frames=frames, session_labels=session_labels)['diagnostics'][0]


def test_a_branch_end_does_not_end_a_fact_on_its_parent(tmp_path):
    repo = make_repo(tmp_path)
    parent = {SEALED: labels()}
    assert publish(repo, tmp_path, [change_fact(binds=['world'])], frames={FRAME1},
                   session_labels=parent)['status'] == 'published'
    child_id = '2' * 32
    child_frame = f'{child_id}-1'
    child = {child_id: labels('s2', lineage='fork', branch={'parent': 'main', 'fork_at': position('s1', 1),
                                                            'fork_version': 'v1'})}
    result = publish(repo, tmp_path, [end_fact(end_citations=[child_frame])],
                     frames={child_frame: position('s2', 1, order_index=2)}, session_labels=child)
    assert result['status'] == 'published', result
    row = repo.facts()[0]
    assert check.ended_still_alive(row, parent[SEALED], repo.provenance())
    assert not check.ended_still_alive(row, child[child_id], repo.provenance())
    again = publish(repo, tmp_path, [end_fact()], frames={FRAME2: position('s1', 2)}, session_labels=parent)
    assert again['status'] == 'published', again
    row = repo.facts()[0]
    assert row['valid_to'] is None and len(row['retired']['events']) == 2
    _history(repo)


@pytest.mark.parametrize('saved_step, seen_step, expected', [(2, 3, 'rejected'), (2, 1, 'published'), (None, 1, 'rejected')])
def test_world_end_checks_restore_segments(tmp_path, saved_step, seen_step, expected):
    repo = make_repo(tmp_path)
    seen_frame = f'{SEALED}-{seen_step}'
    assert publish(repo, tmp_path, [change_fact(citations=[seen_frame], binds=['world'])],
                   frames={seen_frame: position('s1', seen_step)}, session_labels={SEALED: labels()})['status'] == 'published'
    restore_row = dict(lineage='main', restored_at=position('s1', 4), restored_version='v1',
                       saved_at=position('s1', saved_step) if saved_step else None, saved_version='v1' if saved_step else None)
    end_frame = f'{SEALED}-5'
    result = publish(repo, tmp_path, [end_fact(end_citations=[end_frame])],
                     frames={end_frame: position('s1', 5)}, session_labels={SEALED: labels(restores=[restore_row])})
    assert result['status'] == expected, result
    if expected == 'rejected':
        assert 'surviving timeline' in result['diagnostics'][0]


def test_unbound_end_is_right_censored_and_requires_later_frames(tmp_path):
    repo = make_repo(tmp_path)
    frames = {FRAME1: position('s1', 3), FRAME2: position('s1', 2), FRAME3: position('s1', 4)}
    assert publish(repo, tmp_path, [change_fact()], frames=frames)['status'] == 'published'
    reject = publish(repo, tmp_path, [end_fact()], name='before', frames=frames)
    assert 'strictly after' in reject['diagnostics'][0]
    assert publish(repo, tmp_path, [end_fact(end_citations=[FRAME3])], frames=frames)['status'] == 'published'
    row = repo.facts()[0]
    assert row['lifecycle_state'] == 'ended' and row['valid_to'] is None
    assert row['retired']['events'][0]['valid_to'] is None


def test_retire_wrong_is_terminal_and_checks_evidence_world(tmp_path):
    repo = make_repo(tmp_path)
    assert publish(repo, tmp_path, [change_fact(binds=['world'])], session_labels={SEALED: labels()})['status'] == 'published'
    sid = '7' * 32
    frame = f'{sid}-1'
    wrong = dict(op='retire_fact', id='f1', reason_kind='wrong', reason='Corrected evidence.', citations=[frame])
    refusal = publish(repo, tmp_path, [wrong], name='other-world', frames={frame},
                      session_labels={sid: labels('s2', world='other', lineage='elsewhere')})
    assert 'must belong to the fact' in refusal['diagnostics'][0]
    wrong['citations'] = [FRAME2]
    assert publish(repo, tmp_path, [wrong])['status'] == 'published'
    row = repo.facts()[0]
    assert row['lifecycle_state'] == 'retracted' and row['valid_to'] is None
    assert row['retired']['citations'] == [FRAME2]
    assert publish(repo, tmp_path, [end_fact()])['status'] == 'rejected'


def validation_workspace(repo, tmp_path, frames, *, kind='admission', incoming=None):
    workspace = tmp_path / 'sess'
    backing = tmp_path / 'sess.backing'
    (workspace / "resolutions").mkdir(parents=True, exist_ok=True)
    base = repo.published()
    snapshots, reserved_ids, reservations, reserved_state_keys = _history(repo)
    repo.export(base, backing)
    prefixes = backing / 'publication-prefixes'
    prefixes.mkdir()
    history = temporal.PinnedHistory(snapshots)
    for tag in temporal.required_prefixes(repo.records(base), repo.provenance(base), incoming or {}, base, history):
        (prefixes / f'{tag}.json').write_text(json.dumps(history[tag]))
    context = dict(base_version=base, eligible_hints={}, published_hint_versions=list(snapshots), reserved_ids=sorted(reserved_ids), reserved_state_keys=sorted(reserved_state_keys), reserved_sessions=reservations,
                   session_kind=kind, window_frames=frames, session_labels=incoming or {},
                   declared_axes=sorted(check.declared_axes(reservations, incoming or {})))
    (backing/'validation-context.json').write_text(json.dumps(context))
    return workspace, backing


def test_validation_parity_for_ordered_multi_submission_repairs_with_a_rejected_prefix_file(tmp_path):
    repo = make_repo(tmp_path)
    assert publish(repo, tmp_path, [change_fact(), change_article()])['status'] == 'published'
    assert publish(repo, tmp_path, [restate('f1', 'new')])['status'] == 'published'
    workspace, backing = validation_workspace(repo, tmp_path, {}, kind='hygiene')
    submissions = [
        submission(workspace, [dict(op='revise_article', slug='guide', title='Stale')],
                   name='01', base_version='v1'),
        submission(workspace, [dict(op='revise_article', slug='guide', title='Partial')],
                   name='02', base_version='v2'),
        submission(workspace, [dict(op='remap_citations', **{'from': ['f1'], 'to': 'new', 'in': ['guide']})],
                   name='03', base_version='v3'),
    ]
    result = validate(workspace, '03', backing=backing)
    assert result['ok'] and not result['all_passed']
    assert [entry['candidate_version'] for entry in result['prefix']] == [None, 'v3', 'v4']
    assert repo.published() == 'v2'
    for expected, directory in zip(result['prefix'], submissions):
        assert expected['path'] == f'submissions/{directory.name}/submission.json'
        actual = run(repo, directory, frames={}, session_kind='hygiene')
        assert expected['diagnostics'] == actual['diagnostics']
        assert expected['candidate_version'] == actual['version']
    assert public_rows(repo)['guide']['stale_citations'] == []


@pytest.mark.parametrize('different', [
    {'name': 'changed'}, {'world': 'changed'}, {'lineage': 'changed'},
    {'session_ordinal': 2}, {'parent_checkpoint_sha256': '7' * 64}, {'context': {'mode': 'easy'}},
])
def test_validation_and_gate_reserve_session_labels_across_restore(tmp_path, different):
    repo = make_repo(tmp_path)
    assert publish(repo, tmp_path, [change_fact()], session_labels={SEALED: labels()})['status'] == 'published'
    assert restore(repo, expected_base='v1', target='v0')['version'] == 'v2'
    incoming = {SEALED: labels() | different}
    positions = {FRAME1: position(incoming[SEALED]['name'], 1)}
    workspace, backing = validation_workspace(repo, tmp_path, positions, incoming=incoming)
    path = submission(workspace, [change_fact('new')], name='01', base_version='v2')
    result = validate(workspace, '01', backing=backing)
    verdict = run(repo, path, frames=positions, session_labels=incoming)
    assert not result['ok'] and verdict['status'] == 'rejected'
    assert result['diagnostics'] == verdict['diagnostics']
    assert 'different recorded labels' in verdict['diagnostics'][0]


def test_validation_reports_the_derived_scope_change_and_matches_the_published_revision(tmp_path):
    repo = make_repo(tmp_path)
    incoming = {SEALED: labels()}
    assert publish(repo, tmp_path, [change_fact(), change_fact('bound', binds=['world']), change_article()],
                   session_labels=incoming)['status'] == 'published'
    workspace, backing = validation_workspace(repo, tmp_path, {}, incoming=incoming)
    edit = dict(op='revise_article', slug='guide', body=[dict(text='A revised claim.', facts=['bound'])])
    path = submission(workspace, [edit], name='01', base_version='v1')
    result = validate(workspace, '01', backing=backing)
    assert result['all_passed'] and result['scope_changes'] == [
        {'slug': 'guide', 'from': {'game': repo.game}, 'to': {'game': repo.game, 'world': 'pond'}},
    ]
    assert run(repo, path, frames={}, session_labels=incoming)['status'] == 'published'
    assert repo.articles()[-1]['scope'] == result['scope_changes'][0]['to']


def test_unicode_line_separator_in_prose_survives_publication_and_validation(tmp_path):
    repo = make_repo(tmp_path)
    prose = 'An observation.\u2028Its implication.'
    assert publish(repo, tmp_path, [change_fact(text=prose)])['status'] == 'published'
    assert repo.records()[0]['text'] == prose
    workspace, backing = validation_workspace(repo, tmp_path, {})
    path = submission(workspace, [restate('f1', 'new', text=prose)], name='01', base_version='v1')
    assert validate(workspace, '01', backing=backing)['ok']
    assert run(repo, path, frames={})['status'] == 'published'
    assert repo.records()[-1]['text'] == prose


def test_branch_conflicts_and_cycles_are_refused(tmp_path):
    repo = make_repo(tmp_path)
    branch = {'parent': 'main', 'fork_at': position('s1', 1), 'fork_version': 'v1'}
    assert publish(repo, tmp_path, [change_fact()], session_labels={SEALED: labels()})['status'] == 'published'
    sid = '2' * 32
    incoming = {sid: labels('s2', lineage='fork', branch=branch)}
    result = publish(repo, tmp_path, [change_fact('fork-note')], session_labels=incoming)
    assert result['status'] == 'published', result
    conflict = {sid: labels('s2', lineage='fork', branch=dict(branch, fork_version='v0'))}
    reject = publish(repo, tmp_path, [change_fact('changed')], name='conflict', session_labels=conflict)
    assert 'conflicting parent, fork_at or fork_version' in reject['diagnostics'][0]
    cycle = {'x': dict(branch, parent='y'), 'y': dict(branch, parent='x')}
    reject = publish(repo, tmp_path, [change_fact('cycle')], name='cycle',
                     session_labels={sid: labels('s2', lineage='fork', branches=cycle)})
    assert 'branch parent cycle' in reject['diagnostics'][0]


@pytest.mark.parametrize('case, expected', [
    ('unknown', 'unknown target'),
    ('self', 'cannot link to itself'),
    ('titles', 'titles and slugs must be unique'),
    ('scopes', 'incompatible scopes'),
])
def test_candidate_refuses_invalid_article_links_titles_and_citation_join(tmp_path, case, expected):
    repo = make_repo(tmp_path)
    scopes = (dict(mode='hard'), dict(mode='easy')) if case == 'scopes' else ({}, {})
    changes = [change_fact(scope=scopes[0]), change_fact('f2', scope=scopes[1])]
    if case == 'scopes':
        changes.append(change_article(facts=['f1', 'f2']))
    elif case == 'titles':
        changes.extend([change_article(), change_article('another')])
    else:
        changes.append(change_article(links=[dict(rel='depends_on', target='guide' if case == 'self' else 'missing')]))
    result = publish(repo, tmp_path, changes, session_labels={SEALED: labels()})
    assert result['status'] == 'rejected' and expected in result['diagnostics'][0]


def test_only_depends_on_and_body_references_are_stale_in_admission(tmp_path):
    repo = make_repo(tmp_path)
    links = [dict(rel=rel, target=target) for rel, target in (
        ('depends_on', 'f1'), ('see_also', 'also'), ('part_of', 'guide'),
    )]
    assert publish(repo, tmp_path, [change_fact(), change_fact('also'), change_article(),
                                    change_fact('dependent', links=links)])['status'] == 'published'
    # 1-to-1 same-reading restatement is followed silently by fact-ID depends_on pins (#1022).
    assert publish(repo, tmp_path, [
        restate('f1', 'new', text='text f1'), restate('also', 'new-also'),
        dict(op='retire_article', slug='guide', reason='Editorial removal.', reason_kind='editorial'),
    ])['status'] == 'published'
    assert public_rows(repo)['dependent']['stale_citations'] == []
    assert public_rows(repo)['dependent']['needs_review'] is False
    # Correcting the terminal reading invalidates the reading pin; see_also and part_of stay non-stale.
    assert publish(repo, tmp_path, [
        dict(op='supersede_fact', ids=['new'], reason_kind='corrected', fact=fact('corrected-f', citations=[FRAME2])),
    ])['status'] == 'published'
    assert public_rows(repo)['dependent']['stale_citations'] == ['f1']
    assert public_rows(repo)['dependent']['needs_review'] is True


ALL_FRAMES = {FRAME1, FRAME2, FRAME3}


def world_fact(fact_id, **extra):
    return fact(fact_id, binds=['world'], **extra)


def end_reading(old, new, key):
    """A keyed `state` reading replaced by a later one: the old reading ends (`changed`)."""
    return dict(op='supersede_fact', ids=[old], reason_kind='changed',
                fact=world_fact(new, statement_kind='state', state_key=key, citations=[FRAME2]))


def test_location_transition_uses_the_opening_witness_and_preserves_intermediate_return(tmp_path):
    from harness.curator.window import opening_frames

    repo = make_repo(tmp_path)
    incoming = {SEALED: labels()}
    frames = {f'{SEALED}-{i}': position('s1', i) for i in range(81, 122)}
    reading = 'traveler-location'
    assert publish(repo, tmp_path, [change_fact('lower-level', binds=['world'], statement_kind='state',
                                              state_key=reading, citations=[f'{SEALED}-81'])],
                   frames={f'{SEALED}-81': frames.pop(f'{SEALED}-81')}, session_labels=incoming)['status'] == 'published'
    earliest, position_at_change = opening_frames(frames)[-1]
    assert position_at_change['step'] == 85
    for old, new, witness in [('lower-level', 'upper-level', earliest),
                              ('upper-level', 'back-lower', f'{SEALED}-106'),
                              ('back-lower', 'back-upper', f'{SEALED}-121')]:
        change = dict(op='supersede_fact', ids=[old], reason_kind='changed',
                      fact=world_fact(new, statement_kind='state', state_key=reading, citations=[witness]))
        assert publish(repo, tmp_path, [change], frames=frames, session_labels=incoming)['status'] == 'published'
    rows = {row['id']: row for row in repo.facts()}
    assert [rows[name]['valid_to']['step'] for name in ('lower-level', 'upper-level', 'back-lower')] == [85, 106, 121]


def test_a_changed_transition_aligns_on_the_earliest_proving_frame_and_refuses_misordered_citations(tmp_path):
    repo = make_repo(tmp_path)
    incoming = {SEALED: labels(context={'ruleset': 'standard'})}
    frames = {f'{SEALED}-{n}': position('s1', n) for n in (125, 152, 153, 154, 155)}
    old, proof, menu, later = (f'{SEALED}-{n}' for n in (125, 153, 154, 155))
    key = 'phone-power'
    assert publish(repo, tmp_path, [change_fact('phone-off', binds=['world'], statement_kind='state',
                                              state_key=key, citations=[old])],
                   frames=frames, session_labels=incoming)['status'] == 'published'

    def changed(old_id, new_id, citations):
        return dict(op='supersede_fact', ids=[old_id], reason_kind='changed',
                    fact=world_fact(new_id, statement_kind='state', state_key=key, citations=citations))

    # Including a frame at or before the prior reading's `seen` would pull valid_from backward.
    early = publish(repo, tmp_path, [changed('phone-off', 'phone-on', [old, proof])], name='early',
                    frames=frames, session_labels=incoming)
    assert early['status'] == 'rejected' and 'at or before the prior reading' in early['diagnostics'][0], early
    # A later menu frame listed before the earliest proving frame misplaces the primary citation.
    unordered = publish(repo, tmp_path, [changed('phone-off', 'phone-on', [menu, proof])], name='unordered',
                        frames=frames, session_labels=incoming)
    assert unordered['status'] == 'rejected' and 'earliest proving frame first' in unordered['diagnostics'][0], unordered

    assert publish(repo, tmp_path, [changed('phone-off', 'phone-on', [proof, menu])], name='aligned',
                   frames=frames, session_labels=incoming)['status'] == 'published'
    assert publish(repo, tmp_path, [changed('phone-on', 'phone-off-again', [later])], name='closed',
                   frames=frames, session_labels=incoming)['status'] == 'published'
    rows = {row['id']: row for row in repo.facts()}
    assert rows['phone-off']['valid_to']['step'] == 153
    assert rows['phone-on']['valid_from']['step'] == 153 and rows['phone-on']['valid_to']['step'] == 155
    assert rows['phone-on']['scope']['ruleset'] == 'standard'
    assert json.loads(repo._show('v3', 'knowledge.json'))['schema'] == 'curator-knowledge/8'


@pytest.mark.parametrize(('identity', 'premise', 'original', 'use'), [
    ('carried-rocks-versus-dirt-fire-ring', 'dirt-fire-ring-construction', 197, 286),
    ('shelter-string-pipe-hammer-and-pot-gap', 'makeshift-pot-sheet-metal-recipe', 204, 164),
])
def test_cross_window_synthesis_needs_sound_explicit_use(tmp_path, identity, premise, original, use):
    repo = make_repo(tmp_path)
    old_actor, use_actor = ('actor-1', 'actor-1') if original < use else ('actor-1', 'actor-2')
    old_frame, use_frame = FRAME1, FRAME2
    old_pos = position('s1', original, actor=old_actor)
    use_pos = position('s1', use, actor=use_actor)
    incoming = {SEALED: labels(context={'ruleset': 'standard'})}
    assert publish(repo, tmp_path, [change_fact(premise)], frames={old_frame: old_pos},
                   session_labels=incoming)['status'] == 'published'

    frames = {use_frame: use_pos}
    workspace, backing = validation_workspace(repo, tmp_path, frames, incoming=incoming)
    edge = dict(rel='depends_on', target=premise)
    proposed = change_fact(identity, binds=['world'], statement_kind='synthesis', citations=[use_frame], links=[edge])
    for name, diagnostic in [('missing', 'cross-window fact pin requires contemporaneous use_citations'),
                             ('late', 'support is stale at the cited use')]:
        folder = submission(workspace, [proposed], name=name, base_version=repo.published())
        preview = validate(workspace, name, backing=backing)
        result = run(repo, folder, frames=frames, session_labels=incoming)
        assert not preview['ok'] and result['status'] == 'rejected'
        assert preview['diagnostics'] == result['diagnostics']
        assert identity in result['diagnostics'][0] and premise in result['diagnostics'][0]
        assert diagnostic in result['diagnostics'][0]
        edge['use_citations'] = [use_frame]

    # A premise observed again at the time of use is sound. Its earlier witness
    # keeps the pin cross-window even though the use itself is in this window.
    refreshed = f'{premise}-witnessed'
    assert publish(repo, tmp_path, [change_fact(refreshed, citations=[old_frame, use_frame])],
                   frames={old_frame: old_pos, **frames}, session_labels=incoming)['status'] == 'published'
    workspace, backing = validation_workspace(repo, tmp_path/'refreshed', frames, incoming=incoming)
    edge['target'] = refreshed
    folder = submission(workspace, [proposed], base_version=repo.published())
    assert validate(workspace, folder.name, backing=backing)['all_passed']
    assert run(repo, folder, frames=frames, session_labels=incoming)['status'] == 'published'
    assert not public_rows(repo)[identity]['needs_review']


def test_lineageless_dated_synthesis_checks_witnesses_and_retraction(tmp_path):
    repo = make_repo(tmp_path)
    incoming = {SEALED: labels(world='w1', lineage=None)}
    first = {FRAME1: position('s1', 1), FRAME2: position('s1', 2)}
    pin = dict(rel='depends_on', target='premise')
    verdict = publish(repo, tmp_path, [
        change_fact('premise', binds=['world'], citations=[FRAME1, FRAME2]),
        change_fact('same-frame', binds=['world'], statement_kind='synthesis', citations=[FRAME1], links=[pin]),
    ], frames=first, session_labels=incoming)
    assert verdict['status'] == 'published', verdict
    assert public_rows(repo)['same-frame']['lineages'] == [None]

    later = dict(frames={FRAME2: first[FRAME2], FRAME3: position('s1', 3)}, session_labels=incoming)
    missing = change_fact('missing', binds=['world'], statement_kind='synthesis', citations=[FRAME2], links=[pin])
    refused = publish(repo, tmp_path, [missing], name='missing', **later)
    assert refused['status'] == 'rejected', refused
    assert 'cross-window fact pin requires contemporaneous use_citations' in refused['diagnostics'][0]

    witnessed = pin | {'use_citations': [FRAME2]}
    valid = change_fact('witnessed', binds=['world'], statement_kind='synthesis', citations=[FRAME2], links=[witnessed])
    assert publish(repo, tmp_path, [valid], **later)['status'] == 'published'

    late = change_fact('late', binds=['world'], statement_kind='synthesis', citations=[FRAME3],
                       links=[pin | {'use_citations': [FRAME3]}])
    refused = publish(repo, tmp_path, [late], name='late', **later)
    assert refused['status'] == 'rejected', refused
    assert 'support is stale at the cited use' in refused['diagnostics'][0]

    withdraw = dict(op='retire_fact', id='premise', reason_kind='wrong', reason='The evidence was misread.',
                    citations=[FRAME3])
    assert publish(repo, tmp_path, [withdraw], **later)['status'] == 'published'
    invalidated = change_fact('invalidated', binds=['world'], statement_kind='synthesis', citations=[FRAME2],
                              links=[witnessed])
    refused = publish(repo, tmp_path, [invalidated], **later)
    assert refused['status'] == 'rejected', refused
    assert 'support is stale at the cited use' in refused['diagnostics'][0]


@pytest.mark.parametrize('reason', ['wrong', 'corrected'])
def test_lineageless_dated_synthesis_rejects_falsified_restatement(tmp_path, reason):
    repo = make_repo(tmp_path)
    evidence = dict(frames={FRAME1: position('s1', 1), FRAME2: position('s1', 2)},
                    session_labels={SEALED: labels(world='w1', lineage=None)})
    assert publish(repo, tmp_path, [change_fact('p1', binds=['world'])], **evidence)['status'] == 'published'
    assert publish(repo, tmp_path, [restate('p1', 'p2')], **evidence)['status'] == 'published'
    if reason == 'wrong':
        falsification = dict(op='retire_fact', id='p2', reason_kind=reason,
                             reason='The evidence was misread.', citations=[FRAME2])
    else:
        falsification = dict(op='supersede_fact', ids=['p2'], reason_kind=reason,
                             fact=fact('corrected-premise', citations=[FRAME2]))
    verdict = publish(repo, tmp_path, [falsification], **evidence)
    assert verdict['status'] == 'published', verdict

    synthesis = change_fact('synthesis', binds=['world'], statement_kind='synthesis',
                            links=[dict(rel='depends_on', target='p1', use_citations=[FRAME1])])
    refused = publish(repo, tmp_path, [synthesis], **evidence)
    assert refused['status'] == 'rejected', refused
    assert 'support is stale at the cited use' in refused['diagnostics'][0]


@pytest.mark.parametrize('binds, synthesis_scope, expected', [
    pytest.param(['world'], {'mode': 'campaign'}, 'stale', id='matching-world-bound-child'),
    pytest.param([], {}, 'uncertain', id='incomparable-unbound-child'),
])
def test_lineageless_dated_synthesis_checks_narrowed_premise(tmp_path, binds, synthesis_scope, expected):
    repo = make_repo(tmp_path)
    evidence = dict(frames={FRAME1: position('s1', 1), FRAME2: position('s1', 2)},
                    session_labels={SEALED: labels(world='w1', lineage=None,
                                                  context={'mode': 'campaign'})})
    assert publish(repo, tmp_path, [change_fact('p1', binds=binds)], **evidence)['status'] == 'published'
    narrow = dict(op='narrow_fact', id='p1', facts=[
        fact('p1a', binds=binds, scope={'mode': 'campaign'}),
        fact('p1b', binds=binds, scope={'mode': 'practice'}),
    ])
    verdict = publish(repo, tmp_path, [narrow], **evidence)
    assert verdict['status'] == 'published', verdict
    if binds:
        withdraw = dict(op='retire_fact', id='p1a', reason_kind='wrong', reason='The evidence was misread.',
                        citations=[FRAME2])
        verdict = publish(repo, tmp_path, [withdraw], **evidence)
        assert verdict['status'] == 'published', verdict

    synthesis = change_fact('synthesis', binds=['world'], statement_kind='synthesis', scope=synthesis_scope,
                            links=[dict(rel='depends_on', target='p1', use_citations=[FRAME1])])
    refused = publish(repo, tmp_path, [synthesis], **evidence)
    assert refused['status'] == 'rejected', refused
    assert f'support is {expected} at the cited use' in refused['diagnostics'][0]


@pytest.mark.parametrize('lineage', [None, 'main'], ids=['lineageless', 'lineage'])
def test_dated_synthesis_accepts_article_link_in_either_lineage_context(tmp_path, lineage):
    repo = make_repo(tmp_path)
    synthesis = change_fact('synthesis', binds=['world'], statement_kind='synthesis',
                            links=[dict(rel='depends_on', target='guide')])
    verdict = publish(repo, tmp_path, [change_fact(), change_article(), synthesis],
                      frames={FRAME1: position('s1', 1)},
                      session_labels={SEALED: labels(world='w1', lineage=lineage)})
    assert verdict['status'] == 'published', verdict


@pytest.mark.parametrize('other_context', [{'ruleset': 'alternate'}, {}], ids=['conflicting', 'partly-undeclared'])
def test_fact_citations_reject_mixed_rulesets_across_sessions(tmp_path, other_context):
    repo = make_repo(tmp_path)
    other_session = '2' * 32
    other_frame = f'{other_session}-1'
    frames = {FRAME1: position('s1', 1), other_frame: position('s2', 1, order_index=2)}
    incoming = {SEALED: labels(context={'ruleset': 'standard'}),
                other_session: labels('s2', session_ordinal=2, context=other_context)}
    refused = publish(repo, tmp_path, [change_fact('mixed', citations=[FRAME1, other_frame])],
                      frames=frames, session_labels=incoming)
    assert refused['status'] == 'rejected', refused
    assert 'citations span different or undeclared rulesets' in refused['diagnostics'][0]


def test_restatement_preserves_legacy_scope_without_ruleset(tmp_path):
    repo = make_repo(tmp_path)
    assert publish(repo, tmp_path, [change_fact('legacy')], frames={FRAME1: position('s1', 1)},
                   session_labels={SEALED: labels()})['status'] == 'published'
    original_scope = public_rows(repo)['legacy']['scope']
    new_session = '2' * 32
    new_frame = f'{new_session}-1'
    replacement = restate('legacy', 'legacy-restated')
    replacement['fact']['citations'] = [new_frame]
    verdict = publish(repo, tmp_path, [replacement], frames={new_frame: position('s2', 1, order_index=2)},
                      session_labels={new_session: labels('s2', session_ordinal=2, context={'ruleset': 'standard'})})
    assert verdict['status'] == 'published', verdict
    row = public_rows(repo)['legacy-restated']
    assert row['scope'] == original_scope == {'game': 'cdda'}
    assert row['citations'] == [FRAME1, new_frame]


@pytest.mark.parametrize('identity', [
    'shelter-water-crafting-obstacles', 'curtain-salvage-makeshift-bed-gap', 'carried-rocks-versus-dirt-fire-ring',
])
def test_standard_scope_keeps_world_synthesis_and_game_premise_comparable(tmp_path, identity):
    repo = make_repo(tmp_path)
    frames = {FRAME1: position('s1', 197), FRAME2: position('s1', 286)}
    incoming = {SEALED: labels(context={'ruleset': 'standard'})}
    link = dict(rel='depends_on', target='recipe', use_citations=[FRAME1])
    proposal = [
        change_fact('recipe'),
        change_fact(identity, binds=['world'], statement_kind='synthesis', citations=[FRAME1, FRAME2], links=[link]),
    ]
    assert publish(repo, tmp_path, proposal, frames=frames, session_labels=incoming)['status'] == 'published'
    rows = public_rows(repo)
    assert rows['recipe']['scope']['ruleset'] == rows[identity]['scope']['ruleset'] == 'standard'
    assert not rows[identity]['needs_review']
    support = temporal.StoreSupport(list(rows.values()), repo.provenance(), repo.published())
    assert support.for_owner(rows[identity])[0].resolve(rows[identity], link).status == 'ok'
    assert support.for_scope('pond', 'main', {'ruleset': 'other'}).resolve(rows[identity], link).status == 'stale'
    for name, binding in (('unbound', []), ('world-bound', ['world'])):
        refused = publish(repo, tmp_path, [change_fact('wrong-scope', binds=binding, scope={'ruleset': 'other'})],
                          name=name, frames=frames, session_labels=incoming)
        assert refused['status'] == 'rejected', refused
        assert "ruleset 'other' does not match all cited sessions" in refused['diagnostics'][0]


@pytest.mark.parametrize('disposition', ['changed', 'ended', 'corrected', 'retracted'])
def test_witnessed_dated_support_uses_the_original_reading(tmp_path, disposition):
    repo = make_repo(tmp_path)
    world = dict(frames=ALL_FRAMES, session_labels={SEALED: labels()})
    links = [dict(rel='depends_on', target='reading')]
    observed = [
        change_fact('reading', binds=['world'], statement_kind='state', state_key='brazier', citations=[FRAME2]),
        change_fact('earlier-use', binds=['world'], statement_kind='outcome', citations=[FRAME2], links=links),
        change_fact('boundary-use', binds=['world'], citations=[FRAME3], links=links),
        change_fact('unwitnessed-span', binds=['world'], citations=[FRAME1, FRAME2], links=links),
        change_fact('witnessed-use', binds=['world'], citations=[FRAME3, FRAME2, FRAME1], links=[
            dict(rel='depends_on', target='reading', use_citations=[FRAME2]),
            dict(rel='depends_on', target='boundary-use', use_citations=[FRAME3]),
        ]),
    ]
    assert publish(repo, tmp_path, observed, **world)['status'] == 'published'
    if disposition in ('changed', 'corrected'):
        event = dict(op='supersede_fact', ids=['reading'], reason_kind=disposition,
                     fact=world_fact('later-reading', statement_kind='state', state_key='brazier',
                                     citations=[FRAME3]))
    elif disposition == 'ended':
        event = dict(op='retire_fact', id='reading', reason='The brazier went cold.', reason_kind='ended',
                     end='transition', end_citations=[FRAME3])
    else:
        event = dict(op='retire_fact', id='reading', reason_kind='wrong',
                     reason='The adjacent shadow was mistaken for smoke.', citations=[FRAME2])
    verdict = publish(repo, tmp_path, [event], **world)
    assert verdict['status'] == 'published', verdict
    rows = public_rows(repo)
    invalidated = disposition in ('corrected', 'retracted')
    assert rows['earlier-use']['stale_citations'] == (['reading'] if invalidated else [])
    assert rows['boundary-use']['stale_citations'] == rows['unwitnessed-span']['stale_citations'] == ['reading']
    assert rows['witnessed-use']['stale_citations'] == (['reading'] if invalidated else [])
    assert rows['witnessed-use']['needs_review']  # the other support edge retains its own failed proof


def test_later_restatement_keeps_implicit_use_but_rechecks_the_interval(tmp_path):
    repo = make_repo(tmp_path)
    incoming = {SEALED: labels()}
    kept = dict(rel='depends_on', target='p')
    removed = dict(rel='depends_on', target='q')
    assert publish(repo, tmp_path, [
        change_fact('p'), change_fact('q'),
        change_fact('s1', binds=['world'], statement_kind='synthesis', links=[kept, removed]),
        change_fact('s1-duplicate', binds=['world'], statement_kind='synthesis', links=[kept]),
    ], frames={FRAME1: position('s1', 1)}, session_labels=incoming)['status'] == 'published'

    later = dict(frames={FRAME2: position('s1', 2)}, session_labels=incoming)
    assert publish(repo, tmp_path, [dict(op='retire_fact', id='q', reason_kind='wrong',
                                        reason='The premise was misidentified.', citations=[FRAME2])],
                   **later)['status'] == 'published'
    assert public_rows(repo)['s1']['stale_citations'] == ['q']

    repair = restate('s1', 's2', text='text s1', statement_kind='synthesis', links=[kept])
    extended = repair | {'fact': repair['fact'] | {'citations': [FRAME2]}}
    refused = publish(repo, tmp_path, [extended], name='extended', **later)
    assert refused['status'] == 'rejected', refused
    assert "depends_on 'p': support is stale at the cited use" in refused['diagnostics'][0]

    verdict = publish(repo, tmp_path, [repair], session_kind='admission', **later)
    assert verdict['status'] == 'published', verdict
    replacement = public_rows(repo)['s2']
    assert replacement['citations'] == [FRAME1] and replacement['links'] == [kept]
    assert replacement['stale_citations'] == [] and not replacement['needs_review']

    merge = restate('s2', 's3', statement_kind='synthesis', links=[kept]) | {'ids': ['s2', 's1-duplicate']}
    verdict = publish(repo, tmp_path, [merge], **later)
    assert verdict['status'] == 'published', verdict
    assert public_rows(repo)['s3']['links'] == [kept]


def test_restated_synthesis_can_keep_a_contested_sibling_during_link_repair(tmp_path):
    repo = make_repo(tmp_path)
    incoming = {SEALED: labels()}
    kept = dict(rel='depends_on', target='p')
    removed = dict(rel='depends_on', target='q')
    assert publish(repo, tmp_path, [
        change_fact('p'), change_fact('q'), change_fact('other'),
        change_fact('s1', binds=['world'], statement_kind='synthesis', links=[kept, removed]),
    ], frames={FRAME1: position('s1', 1)}, session_labels=incoming)['status'] == 'published'

    later = dict(frames={FRAME2: position('s1', 2)}, session_labels=incoming)
    assert publish(repo, tmp_path, [
        change_fact('rival', citations=[FRAME2], links=[dict(rel='contradicts', target='p'),
                                                       dict(rel='contradicts', target='other')]),
        dict(op='retire_fact', id='q', reason_kind='wrong', reason='The premise was misidentified.',
             citations=[FRAME2]),
    ], **later)['status'] == 'published'
    rows = public_rows(repo)
    assert rows['p']['lifecycle_state'] == rows['other']['lifecycle_state'] == 'contested'
    assert rows['s1']['stale_citations'] == ['q']

    new_pin = dict(rel='depends_on', target='other', use_citations=[FRAME1])
    introduced = restate('s1', 's2', text='text s1', statement_kind='synthesis', links=[kept, new_pin])
    refused = publish(repo, tmp_path, [introduced], name='new-uncertain-pin', **later)
    assert refused['status'] == 'rejected', refused
    assert "depends_on 'other': support is uncertain at the cited use" in refused['diagnostics'][0]

    repair = restate('s1', 's2', text='text s1', statement_kind='synthesis', links=[kept])
    verdict = publish(repo, tmp_path, [repair], **later)
    assert verdict['status'] == 'published', verdict
    row = public_rows(repo)['s2']
    assert row['links'] == [kept] and row['stale_citations'] == [] and row['needs_review']


def test_use_citations_materializes_restated_union_and_canonicalizes_witnesses(tmp_path):
    repo = make_repo(tmp_path)
    world = dict(frames=ALL_FRAMES, session_labels={SEALED: labels()})
    result = publish(repo, tmp_path, [
        change_fact('premise', binds=['world'], citations=[FRAME2, FRAME3]),
        change_fact('report', binds=['world'], citations=[FRAME1, FRAME3, FRAME2],
                    links=[dict(rel='depends_on', target='premise')]),
    ], **world)
    assert result['status'] == 'published', result

    def repair(witnesses):
        return dict(op='supersede_fact', ids=['report'], reason_kind='restated',
                    fact=world_fact('report-refined', text='text report', citations=[],
                                    links=[dict(rel='depends_on', target='premise', use_citations=witnesses)]))

    for name, witnesses in [('foreign', [f'{SEALED}-4']), ('duplicate', [FRAME2, FRAME2])]:
        result = publish(repo, tmp_path, [repair(witnesses)], name=name, **world)
        assert result['status'] == 'rejected', result
    result = publish(repo, tmp_path, [repair([FRAME3, FRAME2])], frames={}, session_labels=world['session_labels'],
                     session_kind='admission')
    assert result['status'] == 'published', result
    row = public_rows(repo)['report-refined']
    assert row['links'][0]['use_citations'] == [FRAME2, FRAME3]
    assert row['stale_citations'] == []

    from tools.knowledge_export import published
    delivered = published(repo, repo.published(), world='pond', lineage='main')
    assert delivered['history']['replaced']['report']['premise'] == 'uncertain'
    assert next(f for f in delivered['facts'] if f['id'] == 'report-refined')['links'] == [
        dict(rel='depends_on', target='premise')]


def test_wrong_retirement_with_a_stale_pin_accepts_original_frame_evidence(tmp_path):
    repo = make_repo(tmp_path)
    world = dict(frames=ALL_FRAMES, session_labels={SEALED: labels()})
    observed = [
        change_fact('reading', binds=['world'], statement_kind='state', state_key='brazier'),
        change_fact('outcome', binds=['world'], statement_kind='outcome', citations=[FRAME2],
                    links=[dict(rel='depends_on', target='reading')]),
    ]
    assert publish(repo, tmp_path, observed, **world)['status'] == 'published'
    assert public_rows(repo)['outcome']['stale_citations'] == ['reading']
    result = publish(repo, tmp_path, [
        end_reading('reading', 'new-reading', 'brazier'),
        dict(op='retire_fact', id='outcome', reason_kind='wrong', citations=[FRAME2],
             reason='The original frame shows the action was cancelled before it took effect.'),
    ], session_kind='admission', **world)
    assert result['status'] == 'published', result
    row = next(row for row in repo.facts() if row['id'] == 'outcome')
    assert row['lifecycle_state'] == 'retracted' and row['retired']['citations'] == [FRAME2]


def test_link_repairs_neither_copy_a_fact_unchanged_nor_churn_its_citations(tmp_path):
    # #677 on #1060: link repairs copied byte-identical text, three of them changing citation lists
    # (`corrected` with a padding frame, which also wrongly retracts a fact whose content was right).
    repo = make_repo(tmp_path)
    world = dict(frames=ALL_FRAMES, session_labels={SEALED: labels()})
    links = [dict(rel='depends_on', target='reading'), dict(rel='depends_on', target='seen')]
    assert publish(repo, tmp_path, [
        dict(op='add_fact', fact=fact('reading', citations=[FRAME2])),
        dict(op='add_fact', fact=fact('seen', statement_kind='observation', citations=[FRAME1, FRAME2])),
        dict(op='add_fact', fact=fact('rollup', statement_kind='synthesis', links=links, citations=[FRAME2])),
    ], **world)['status'] == 'published'
    correction = dict(op='supersede_fact', ids=['reading'], reason_kind='corrected',
                      fact=fact('reading-later', citations=[FRAME2, FRAME3]))
    assert publish(repo, tmp_path, [correction], **world)['status'] == 'published'
    assert public_rows(repo)['rollup']['stale_citations'] == ['reading']

    def supersede(reason_kind, links, citations, fact_id='rollup', statement_kind='synthesis'):
        return dict(op='supersede_fact', ids=[fact_id], reason_kind=reason_kind,
                    fact=fact(f'{fact_id}-2', statement_kind=statement_kind, text=f'text {fact_id}',
                              links=links, citations=citations))

    kept = [dict(rel='depends_on', target='seen')]
    for name, change, kind, diagnostic in [
        ('padded-correction-live', supersede('corrected', kept, [FRAME3]), 'admission', 'must change what the fact says'),
        ('padded-restatement', supersede('restated', kept, [FRAME3]), 'hygiene', 'keep the citations unchanged'),
        ('drops-a-live-link', supersede('restated', [dict(rel='depends_on', target='reading-later')], []), 'hygiene',
         'preserve outgoing depends_on'),
        ('no-op', supersede('restated', [], [], 'seen', 'observation'), 'hygiene', 'changes nothing'),
    ]:
        refused = publish(repo, tmp_path, [change], name=name, session_kind=kind, **world)
        assert refused['status'] == 'rejected' and diagnostic in refused['diagnostics'][0], (name, refused)

    # A link-only restated repair drops the stale link and keeps every citation exactly.
    verdict = publish(repo, tmp_path, [supersede('restated', kept, [])], session_kind='hygiene', **world)
    assert verdict['status'] == 'published', verdict
    rows = public_rows(repo)
    assert rows['rollup-2']['citations'] == [FRAME2] and rows['rollup-2']['stale_citations'] == []
    # A live re-observation that confirms a fact with a new frame is still a restatement.
    confirm = supersede('restated', [], [FRAME3], 'seen', 'observation')
    assert publish(repo, tmp_path, [confirm], **world)['status'] == 'published'
    assert public_rows(repo)['seen-2']['citations'] == [FRAME1, FRAME2, FRAME3]


def test_contested_historical_observation_can_repair_stale_link_while_staying_contested_then_retire(tmp_path):
    for direction in ('outgoing', 'inbound'):
        base_dir = tmp_path / direction
        repo = make_repo(base_dir)
        world = dict(frames=ALL_FRAMES, session_labels={SEALED: labels()})
        obs_links = [dict(rel='depends_on', target='brazier-lit')]
        rival_links = []
        if direction == 'outgoing':
            obs_links.append(dict(rel='contradicts', target='rival'))
        else:
            rival_links.append(dict(rel='contradicts', target='obs'))
        assert publish(repo, base_dir, [
            dict(op='add_fact', fact=world_fact('brazier-lit', statement_kind='state', state_key='brazier')),
            dict(op='add_fact', fact=world_fact('rival', statement_kind='observation', links=rival_links)),
            dict(op='add_fact', fact=world_fact('obs', statement_kind='observation', links=obs_links, citations=[FRAME2])),
        ], **world)['status'] == 'published'
        assert publish(repo, base_dir, [end_reading('brazier-lit', 'brazier-ashes', 'brazier')], **world)['status'] == 'published'
        assert public_rows(repo)['obs']['lifecycle_state'] == 'contested'
        assert public_rows(repo)['obs']['stale_citations'] == ['brazier-lit']

        # A restated repair that drops the contradiction (clearing contested status) is still refused.
        clear_contest = dict(op='supersede_fact', ids=['obs'], reason_kind='restated',
                             fact=world_fact('obs-cleared', statement_kind='observation', text='text obs', links=[], citations=[]))
        refused_clear = publish(repo, base_dir, [clear_contest], name='clear-contest', session_kind='admission', **world)
        assert refused_clear['status'] == 'rejected'

        # A 1->1 restated link repair that keeps the statement and preserves contested status succeeds.
        keep_contest = dict(op='supersede_fact', ids=['obs'], reason_kind='restated',
                            fact=world_fact('obs-repaired', statement_kind='observation', text='text obs',
                                            links=[dict(rel='contradicts', target='rival')], citations=[]))
        repaired = publish(repo, base_dir, [keep_contest], name='keep-contest', session_kind='admission', **world)
        assert repaired['status'] == 'published', (direction, repaired)
        assert public_rows(repo)['obs-repaired']['lifecycle_state'] == 'contested'
        assert public_rows(repo)['obs-repaired']['stale_citations'] == []

        # Now the repaired contested observation can be retired as wrong from a later submission.
        retire_repaired = dict(op='retire_fact', id='obs-repaired', reason_kind='wrong', reason='Contrary frame.', citations=[FRAME3])
        assert publish(repo, base_dir, [retire_repaired], name='retire-repaired', session_kind='admission', **world)['status'] == 'published'


def test_n_to_1_correction_rejects_any_unchanged_target_statement(tmp_path):
    repo = make_repo(tmp_path)
    world = dict(frames=ALL_FRAMES, session_labels={SEALED: labels()})
    assert publish(repo, tmp_path, [
        dict(op='add_fact', fact=world_fact('f-same', statement_kind='observation', text='exact statement')),
        dict(op='add_fact', fact=world_fact('f-diff', statement_kind='observation', text='different statement')),
    ], **world)['status'] == 'published'

    mixed = dict(op='supersede_fact', ids=['f-same', 'f-diff'], reason_kind='corrected',
                 fact=world_fact('f-merged', statement_kind='observation', text='exact statement', citations=[FRAME3]))
    refused = publish(repo, tmp_path, [mixed], name='mixed-corrected', session_kind='admission', **world)
    assert refused['status'] == 'rejected' and 'must change what the fact says' in refused['diagnostics'][0]

    genuine = dict(op='supersede_fact', ids=['f-same', 'f-diff'], reason_kind='corrected',
                   fact=world_fact('f-fixed', statement_kind='observation', text='revised statement', citations=[FRAME3]))
    assert publish(repo, tmp_path, [genuine], name='genuine-corrected', session_kind='admission', **world)['status'] == 'published'


def test_n_to_1_restated_merge_cannot_drop_stale_outgoing_depends_on_link(tmp_path):
    repo = make_repo(tmp_path)
    world = dict(frames=ALL_FRAMES, session_labels={SEALED: labels()})
    assert publish(repo, tmp_path, [
        dict(op='add_fact', fact=fact('upstream', statement_kind='observation')),
        dict(op='add_fact', fact=fact('dup-a', statement_kind='observation', text='dup',
                                      links=[dict(rel='depends_on', target='upstream')])),
        dict(op='add_fact', fact=fact('dup-b', statement_kind='observation', text='dup')),
    ], **world)['status'] == 'published'
    assert publish(repo, tmp_path, [
        dict(op='retire_fact', id='upstream', reason_kind='wrong', reason='Wrong.', citations=[FRAME2]),
    ], **world)['status'] == 'published'
    assert public_rows(repo)['dup-a']['stale_citations'] == ['upstream']

    merge_drop = dict(op='supersede_fact', ids=['dup-a', 'dup-b'], reason_kind='restated',
                      fact=fact('dup-merged', statement_kind='observation', text='dup', links=[], citations=[FRAME3]))
    for kind in ('hygiene',):
        refused = publish(repo, tmp_path, [merge_drop], name=f'merge-drop-{kind}', session_kind=kind, **world)
        assert refused['status'] == 'rejected' and 'preserve outgoing depends_on' in refused['diagnostics'][0], (kind, refused)


def test_origin_extraction_retains_parent_evidence_and_child_publication(tmp_path):
    from tools.knowledge_export import published

    repo = make_repo(tmp_path)
    parent = {SEALED: labels()}
    assert publish(repo, tmp_path, [change_fact('old-cache', binds=['world'], statement_kind='state',
                                               state_key='cache', citations=[FRAME1])],
                   frames=ALL_FRAMES, session_labels=parent)['status'] == 'published'
    assert publish(repo, tmp_path, [end_fact('old-cache')], frames=ALL_FRAMES,
                   session_labels=parent)['status'] == 'published'
    old = next(row for row in repo.facts() if row['id'] == 'old-cache')
    cut = dict(parent='main', fork_at=position('s1', 2), fork_version='v2')
    child = '2' * 32
    sibling_branch = dict(branches={'sibling': cut})
    child_labels = {child: labels('child-run', session_ordinal=2, lineage='child', branch=cut, **sibling_branch)}
    extraction = change_fact('cache-origin', binds=['world'], citations=[FRAME1],
                             links=[dict(rel='derived_from_history', target='old-cache')])
    for name, op, kind in [
        ('admission-origin', extraction, 'admission'),
        ('foreign-frame', dict(extraction, fact=dict(extraction['fact'], citations=[FRAME2])), 'hygiene'),
        ('self-origin', dict(extraction, fact=dict(extraction['fact'],
                                                  links=[dict(rel='derived_from_history', target='cache-origin')])), 'hygiene'),
    ]:
        result = publish(repo, tmp_path, [op], name=name, frames={}, session_labels=child_labels, session_kind=kind)
        assert result['status'] == 'rejected', result

    workspace, backing = validation_workspace(repo, tmp_path, {}, kind='hygiene', incoming=child_labels)
    first = submission(workspace, [extraction], name='01', base_version='v2')
    second = submission(workspace, [dict(op='retag', assignments={'cache-origin': ['cache']})], name='02', base_version='v3')
    result = validate(workspace, second.name, backing=backing)
    assert result['all_passed'], result
    for path in (first, second):
        verdict = run(repo, path, frames={}, session_labels=child_labels, session_kind='hygiene')
        assert verdict['status'] == 'published', verdict

    origin = next(row for row in repo.facts() if row['id'] == 'cache-origin')
    assert origin['lineages'] == ['child']
    assert origin['seen'] == origin['valid_from'] == old['seen']
    assert origin['citations'] == [FRAME1]
    assert next(row for row in repo.facts() if row['id'] == 'old-cache') == old

    def assert_projection(version, lineage, expected):
        delivery = published(repo, version, world='pond', lineage=lineage)
        found = [fact for fact in delivery['facts'] if fact['id'] == 'cache-origin']
        if expected is None:
            assert found == []
            assert 'cache-origin' not in json.dumps(delivery)
        else:
            reading, = found
            assert reading['branch_relation'] == expected and reading['links'] == []
            assert reading['citation_source_ids'] == [FRAME1]

    for lineage, expected in [('child', 'same'), ('main', None), ('sibling', None)]:
        assert_projection('v4', lineage, expected)
    grandchild = '4' * 32
    branch = dict(parent='child', fork_at=position('child-run', 1, order_index=2), fork_version='v4')
    verdict = publish(repo, tmp_path, [change_fact('grandchild-note', citations=[f'{grandchild}-1'], binds=['world'])],
                      frames={f'{grandchild}-1': position('grandchild-run', 2, order_index=3)},
                      session_labels={grandchild: labels('grandchild-run', session_ordinal=3, lineage='grandchild', branch=branch)})
    assert verdict['status'] == 'published', verdict
    restore_event = dict(lineage='main', restored_at=position('s1', 4), saved_at=position('s1', 2),
                         restored_version='v5', saved_version='v2')
    verdict = publish(repo, tmp_path, [change_fact('parent-note', citations=[f'{SEALED}-4'], binds=['world'])],
                      frames={f'{SEALED}-4': position('s1', 5)},
                      session_labels={SEALED: labels(restores=[restore_event])})
    assert verdict['status'] == 'published', verdict
    _history(repo)
    for lineage, expected in [('child', 'same'), ('grandchild', 'inherited'), ('main', None), ('sibling', None)]:
        assert_projection('v6', lineage, expected)


@pytest.mark.parametrize('name', ['manifest.json', 'MANIFEST.JSON', 'Manifest.Json'])
def test_draft_manifest_reservation_is_ascii_case_insensitive(tmp_path, name):
    drafts = Drafts(tmp_path/'state')
    submitted = tmp_path/'submitted'/'draft'
    submitted.mkdir(parents=True)
    (submitted / name).write_text('reserved')
    report = drafts.collect(submitted.parent, 'curator', {}, trace_sessions=('trace-1',))
    assert report['created'] == [] and report['refused'][0]['id'] == 'draft'
    assert not (drafts.root / 'draft').exists()
    assert containers.digest({name: b'reserved'}) == containers.digest({})
    assert containers.digest({f'trace/{name}': b'notes'}) != containers.digest({})
    (submitted / name).unlink()
    (submitted / 'trace').mkdir()
    (submitted / 'trace' / name).write_text('nested')
    assert drafts.collect(submitted.parent, 'curator', {}, trace_sessions=('trace-1',))['created'] == ['draft']
    checkout = tmp_path/'checkout'
    drafts.checkout(checkout)
    assert not (checkout / 'draft' / name).exists()
    assert (checkout / 'draft' / 'trace' / name).read_text() == 'nested'


@pytest.mark.parametrize('south_citations, expected_review', [([FRAME2], True), ([FRAME1, FRAME2], False)])
def test_keyed_synthesis_requires_a_common_evidenced_interval(tmp_path, south_citations, expected_review):
    from tools.knowledge_export import published

    repo = make_repo(tmp_path)
    world = dict(frames=ALL_FRAMES, session_labels={SEALED: labels()})
    reserve_links = [dict(rel='depends_on', target=key) for key in ('north-tank', 'south-tank')]
    result = publish(repo, tmp_path, [
        change_fact('north-reading', binds=['world'], statement_kind='state', state_key='north-tank',
                    citations=[FRAME1]),
        change_fact('south-reading', binds=['world'], statement_kind='state', state_key='south-tank',
                    citations=south_citations),
        change_fact('rolling-total', binds=['world'], statement_kind='synthesis', state_key='total-reserve',
                    citations=[FRAME1, FRAME2], links=reserve_links),
        change_fact('dated-sighting', binds=['world'], statement_kind='outcome', citations=[FRAME1, FRAME2],
                    links=[dict(rel='depends_on', target='north-reading', use_citations=[FRAME1]),
                           dict(rel='depends_on', target='south-reading', use_citations=[FRAME2])]),
    ], **world)
    assert result['status'] == 'published', result
    stored = public_rows(repo)
    doc = published(repo, repo.published(), world='pond', lineage='main')
    delivered = {row['id']: row for row in doc['facts']}
    for rows in (stored, delivered):
        assert rows['rolling-total']['needs_review'] is expected_review
        assert rows['rolling-total']['stale_citations'] == []
        assert rows['dated-sighting']['needs_review'] is False


def test_keyed_synthesis_propagates_nested_supported_intervals(tmp_path):
    from tools.knowledge_export import published

    repo = make_repo(tmp_path)
    result = publish(repo, tmp_path, [
        change_fact('north-reading', binds=['world'], statement_kind='state', state_key='north-tank',
                    citations=[FRAME1]),
        change_fact('south-reading', binds=['world'], statement_kind='state', state_key='south-tank',
                    citations=[FRAME2]),
        change_fact('north-subtotal', binds=['world'], statement_kind='synthesis', state_key='north-reserve',
                    citations=[FRAME1, FRAME2], links=[dict(rel='depends_on', target='north-tank')]),
        change_fact('rolling-total', binds=['world'], statement_kind='synthesis', state_key='total-reserve',
                    citations=[FRAME1, FRAME2], links=[dict(rel='depends_on', target=key)
                                                     for key in ('north-reserve', 'south-tank')]),
    ], frames=ALL_FRAMES, session_labels={SEALED: labels()})
    assert result['status'] == 'published', result
    doc = published(repo, repo.published(), world='pond', lineage='main')
    for rows in (public_rows(repo), {row['id']: row for row in doc['facts']}):
        assert rows['north-subtotal']['needs_review'] is False
        assert rows['rolling-total']['needs_review'] is True
        assert rows['rolling-total']['stale_citations'] == []


def test_deep_acyclic_rolling_syntheses_publish_without_review(tmp_path):
    repo = make_repo(tmp_path)
    evidence = dict(binds=['world'], citations=[FRAME1, FRAME2])
    changes = [change_fact('base-reading', statement_kind='state', state_key='reading-0', **evidence)]
    changes.extend(change_fact(f'rollup-{index}', statement_kind='synthesis', state_key=f'reading-{index}',
                               links=[dict(rel='depends_on', target=f'reading-{index - 1}')], **evidence)
                   for index in range(1, 570))
    for start in range(0, len(changes), 190):
        result = publish(repo, tmp_path, changes[start:start + 190], frames=ALL_FRAMES,
                         session_labels={SEALED: labels()})
        assert result['status'] == 'published', result['diagnostics']
    rows = public_rows(repo)
    assert len(rows) == 570
    assert all(not row['needs_review'] and not row['stale_citations'] for row in rows.values())


def test_staged_editorial_replacement_uses_its_original_branch_coverage(tmp_path):
    from tests.synthetic_knowledge_repo import SyntheticKnowledgeBuilder, session_hex

    builder = SyntheticKnowledgeBuilder(tmp_path / 'repository')
    main, other = session_hex(1), session_hex(2)
    builder.add_session(main, 'main-run', world='pond', lineage='main', session_ordinal=1)
    builder.add_session(other, 'other-run', world='pond', lineage='other', session_ordinal=2)
    source = builder.add_frame(main, 1, 1)
    builder.records.append(builder.make_fact(fact_id='pond-reading', text='The pond is full.',
        citations=[source], published_in='v1', session='curator', bind_world=True))
    article = dict(slug='pond-guide', lead='Check the water level.',
                   body=[dict(text='The pond is full.', facts=['pond-reading'])], session='curator')
    builder.records.append(builder.make_article(title='Original guide', published_in='v1', **article))
    builder.commit_version(coverage_session='main-run', last_step=1)
    builder.revise_article('pond-guide', builder.make_article(title='Revised guide', published_in='v2', **article))
    builder.commit_version(coverage_session='other-run', last_step=1)
    version = builder.commit_version(coverage_session='main-run', last_step=1)

    records, provenance, coverage = builder.history[version]
    tags = temporal.required_prefixes(records, provenance, {}, version, builder.history)
    assert tags == {'v2'}
    staged = {tag: builder.history[tag] for tag in tags}
    old, new = (builder.find_record(f'pond-guide@v{i}') for i in (1, 2))
    snap = temporal.Snapshot(records, provenance, coverage)
    for history in (builder.history, staged):
        check.validate_snapshot(records, provenance, builder.game, version, history=history, coverage=coverage)
        view = temporal.BranchView(version, snap, history)
        assert view.transition(old, new, 'main') is False
        assert view.transition(old, new, 'other') is True
    assert temporal.BranchView(version, snap, {}).transition(old, new, 'main') is False


# ------------------------------------------------------------------------------- #1191: restore record, ordinals, order


def test_a_restore_publication_records_its_durable_seq_wall_and_target_version(tmp_path):
    repo = seeded(tmp_path)
    before = __import__('time').time()
    result = restore(repo, expected_base='v1', target='v0')
    assert result['status'] == 'published' and result['version'] == 'v2'
    record = result['restore']
    assert set(record) == {'seq', 'wall', 'target_version'} and record['target_version'] == 0
    assert record['seq'] == 2 and before <= record['wall'] <= __import__('time').time()  # the second journal row
    rows = journal_rows(repo)
    assert [r['operation'] for r in rows] == ['submission', 'restore'] and rows[0]['restore'] is None
    assert rows[1]['restore'] == record
    # A later restore gets the next position, and the record survives a fresh reader of the journal.
    assert publish(repo, tmp_path, [change_fact('f2')], name='again')['status'] == 'published'
    later = restore(repo, expected_base='v3', target='v1')
    assert later['restore']['seq'] == 4 and later['restore']['target_version'] == 1
    assert [r['restore'] for r in journal_rows(Repository(repo.path.parent, repo.game)) if r['restore']] == [record, later['restore']]


def test_a_rejected_or_unchanged_restore_records_no_restore(tmp_path):
    repo = seeded(tmp_path)
    assert restore(repo, expected_base='v0', target='v0')['restore'] is None  # stale base: rejected
    assert restore(repo, expected_base='v1', target='v1')['restore'] is None  # unchanged
    assert all(r['restore'] is None for r in journal_rows(repo))


@pytest.mark.parametrize('damage', [
    dict(seq=1), dict(seq=True), dict(wall=0), dict(wall=float('inf')), dict(target_version=-1), dict(target_version=1),
    dict(extra=1),
])
def test_a_journal_row_with_a_damaged_restore_record_is_refused(tmp_path, damage):
    repo = seeded(tmp_path)
    restore(repo, expected_base='v1', target='v0')
    path = repo.state/'gate.jsonl'
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[1]['restore'] = rows[1]['restore'] | damage
    path.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    with pytest.raises(KnowledgeError, match='unsupported active gate journal'):
        gate_journal(repo)


def journal_rows(repo):
    return gate_journal(repo)


def test_a_published_restore_without_its_record_is_refused(tmp_path):
    repo = seeded(tmp_path)
    restore(repo, expected_base='v1', target='v0')
    path = repo.state/'gate.jsonl'
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[1]['restore'] = None
    path.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    with pytest.raises(KnowledgeError, match='unsupported active gate journal'):
        gate_journal(repo)


@pytest.mark.parametrize('order', [
    [1, 1, 1], [2**53 - 1, 2**53 - 1, 2**53 - 1], [1, 10, 5],
])
def test_a_sighting_order_is_three_strict_integers_matching_the_actor_and_step(order):
    actor = f'actor-{order[1]}'
    assert check.valid_position(dict(session='s1', actor=actor, step=order[2], order=order))


@pytest.mark.parametrize('order', [
    [1.0, 1, 1], [1, 1.0, 1], [1, 1, 1.0], [1, 1, 1.0000000000000001], [1, 1, 2**53], [0, 1, 1], [1, 1, 0],
    [True, 1, 1], ['1', 1, 1], [1, '001', 1], [1, 1], [1, 1, 1, 1], [-1, 1, 1], None,
])
def test_a_sighting_order_that_is_not_strictly_integer_is_refused(order):
    assert not check.valid_position(dict(session='s1', actor='actor-1', step=1, order=order))


def test_a_sighting_order_must_name_its_own_actor_and_operation():
    assert not check.valid_position(dict(session='s1', actor='actor-1', step=1, order=[1, 2, 1]))
    assert not check.valid_position(dict(session='s1', actor='actor-1', step=2, order=[1, 1, 1]))
    assert not check.valid_position(dict(session='s1', actor='001', step=1, order=[1, 1, 1]))
    assert not check.valid_position(dict(session='s1', actor='actor-1', step=True, order=[1, 1, True]))


def test_actor_10_follows_actor_2_in_the_numeric_order_and_never_lexically():
    low = position('s1', 5, actor='actor-2')
    high = position('s1', 1, actor='actor-10')
    assert low['order'] < high['order'] and check._order(high) > check._order(low)
    assert 'actor-10' < 'actor-2'  # the lexical order the numeric one replaces


@pytest.mark.parametrize('literal', ['1.0', '1.0000000000000001', '9007199254740992', '0', '-1', 'true'])
def test_a_stored_snapshot_with_a_fractional_or_out_of_range_order_is_refused(literal):
    for index in (0, 1, 2):
        order = json.loads('[1, 1, 1]')
        order[index] = json.loads(literal)
        provenance = dict(frames={FRAME1: dict(session='s1', actor='actor-1', step=1, order=order)},
                          sessions={SEALED: labels()}, branches={'main': dict(parent=None, fork_at=None, fork_version=None)},
                          restores=[])
        with pytest.raises(ValueError, match='invalid frame position'):
            check.validate_snapshot([], provenance, 'cdda', 'v1')


def test_publish_restore_publish_never_reuses_a_session_ordinal(tmp_path):
    """The reservations replay every published version, so a restore (whose snapshot lacks a later session)
    cannot lower the high-water mark."""
    repo = make_repo(tmp_path)
    second, third = '2' * 32, '3' * 32
    assert publish(repo, tmp_path, [change_fact('f1')], session_labels={SEALED: labels()})['version'] == 'v1'
    f2 = f'{second}-1'
    assert publish(repo, tmp_path, [change_fact('f2', citations=[f2])], frames={f2: position('s2', 1, order_index=2)},
                   session_labels={second: labels('s2', lineage=None)})['version'] == 'v2'
    assert check.next_session_ordinal(_history(repo)[2]) == 3
    assert restore(repo, expected_base='v2', target='v1')['version'] == 'v3'
    assert second not in repo.provenance()['sessions']  # the restored snapshot no longer lists the session ...
    assert check.next_session_ordinal(_history(repo)[2]) == 3  # ... but the reservations still hold its ordinal
    f3 = f'{third}-1'
    refused = publish(repo, tmp_path, [change_fact('f3', citations=[f3])], frames={f3: position('s3', 1, order_index=2)},
                      session_labels={third: labels('s3', lineage=None, session_ordinal=2)})
    assert refused['status'] == 'rejected' and 'two sealed identifiers' in refused['diagnostics'][0]
    assert publish(repo, tmp_path, [change_fact('f3', citations=[f3])], name='fresh',
                   frames={f3: position('s3', 1, order_index=3)},
                   session_labels={third: labels('s3', lineage=None)})['status'] == 'published'
    assert check.next_session_ordinal(_history(repo)[2]) == 4


def test_restore_tag_carries_the_record_before_the_gate_journal_append(tmp_path, monkeypatch):
    from harness.curator.runner import TagLook

    repo = seeded(tmp_path)
    look = TagLook(repo)
    look()
    commit = repo.commit_snapshot
    observed = {}

    def observe_between_commit_and_append(files, message):
        version = commit(files, message)
        assert len(journal_rows(repo)) == 1
        observed.update(look())
        return version

    monkeypatch.setattr(repo, 'commit_snapshot', observe_between_commit_and_append)
    result = restore(repo, expected_base='v1', target='v0')
    assert observed['v2']['restored_from'] == 'v0' and observed['v2']['restore'] == result['restore']
    assert look() == {}


GAP_FRAMES = {f'{SEALED}-{n}': position('s1', n) for n in range(1, 7)}


def _gap_frame(step):
    return f'{SEALED}-{step}'


def _gap_world(tmp_path, end, *, end_citations):
    """A keyed reading seen at step 1 whose end lands at step 4, with dated uses at steps 1-6."""
    repo = make_repo(tmp_path)
    world = dict(frames=GAP_FRAMES, session_labels={SEALED: labels()})
    links = [dict(rel='depends_on', target='reading')]
    uses = {
        'use-seen': [_gap_frame(1)], 'use-gap': [_gap_frame(2)], 'use-gap-late': [_gap_frame(3)],
        'use-end': [_gap_frame(4)], 'use-after': [_gap_frame(5)],
        'use-straddle-seen': [_gap_frame(1), _gap_frame(3)], 'use-straddle-end': [_gap_frame(3), _gap_frame(5)],
    }
    observed = [change_fact('reading', binds=['world'], statement_kind='state', state_key='lamp',
                            citations=[_gap_frame(1)])]
    observed += [change_fact(name, binds=['world'], citations=frames, links=links) for name, frames in uses.items()]
    assert publish(repo, tmp_path, observed, **world)['status'] == 'published'
    event = dict(op='retire_fact', id='reading', reason='The lamp is gone.', reason_kind='ended', end=end,
                 end_citations=end_citations)
    verdict = publish(repo, tmp_path, [event], **world)
    assert verdict['status'] == 'published', verdict
    return repo, uses, links[0]


def _gap_status(repo, name, link):
    snapshots, *_ = _history(repo)
    rows = {check.owner(row): row for row in repo.records()}
    support = temporal.StoreSupport(list(rows.values()), repo.provenance(), repo.published(),
                                    temporal.PinnedHistory(snapshots))
    row = rows[name]
    return support.for_owner(row)[0].resolve(row, link)


def test_absence_end_leaves_the_gap_between_seen_and_end_uncertain(tmp_path):
    repo, uses, link = _gap_world(tmp_path, 'absence', end_citations=[_gap_frame(4)])
    expected = {'use-seen': 'ok', 'use-gap': 'uncertain', 'use-gap-late': 'uncertain', 'use-end': 'stale',
                'use-after': 'stale', 'use-straddle-seen': 'uncertain', 'use-straddle-end': 'stale'}
    for name, status in expected.items():
        proof = _gap_status(repo, name, link)
        assert proof.status == status, (name, proof)
        if status != 'stale':
            assert proof.resolved_ids == ('reading',)
    rows = public_rows(repo)
    for name, status in expected.items():
        assert rows[name]['stale_citations'] == (['reading'] if status == 'stale' else []), name
        assert rows[name]['needs_review'] is (status != 'ok'), name


@pytest.mark.parametrize('end', ['changed', 'transition'])
def test_witnessed_end_keeps_the_same_midpoint_use_ok(tmp_path, end):
    if end == 'transition':
        repo, uses, link = _gap_world(tmp_path, 'transition', end_citations=[_gap_frame(3), _gap_frame(4)])
        # the transition boundary is its later frame, so step 4 is the surviving end
        expected_gap = 'ok'
        late = {'use-gap-late': 'ok'}
    else:
        repo = make_repo(tmp_path)
        world = dict(frames=GAP_FRAMES, session_labels={SEALED: labels()})
        links = [dict(rel='depends_on', target='reading')]
        assert publish(repo, tmp_path, [
            change_fact('reading', binds=['world'], statement_kind='state', state_key='lamp',
                        citations=[_gap_frame(1)]),
            change_fact('use-gap', binds=['world'], citations=[_gap_frame(2)], links=links),
            change_fact('use-end', binds=['world'], citations=[_gap_frame(4)], links=links),
        ], **world)['status'] == 'published'
        assert publish(repo, tmp_path, [dict(
            op='supersede_fact', ids=['reading'], reason_kind='changed',
            fact=world_fact('later', statement_kind='state', state_key='lamp', citations=[_gap_frame(4)]))],
            **world)['status'] == 'published'
        link, expected_gap, late = links[0], 'ok', {}
    assert _gap_status(repo, 'use-gap', link).status == expected_gap
    assert _gap_status(repo, 'use-gap', link).resolved_ids == ('reading',)
    for name, status in late.items():
        assert _gap_status(repo, name, link).status == status
    assert _gap_status(repo, 'use-end', link).status == 'stale'
    assert not public_rows(repo)['use-gap']['needs_review']


def test_key_reuse_after_an_absence_end_does_not_revive_the_gap(tmp_path):
    repo, uses, link = _gap_world(tmp_path, 'absence', end_citations=[_gap_frame(4)])
    world = dict(frames=GAP_FRAMES, session_labels={SEALED: labels()})
    again = change_fact('reading-again', binds=['world'], statement_kind='state', state_key='lamp',
                        citations=[_gap_frame(5)])
    assert publish(repo, tmp_path, [again], **world)['status'] == 'published'
    assert _gap_status(repo, 'use-gap', link).status == 'uncertain'
    assert _gap_status(repo, 'use-after', link).status == 'stale'
    later = dict(rel='depends_on', target='reading-again')
    assert publish(repo, tmp_path, [change_fact('use-new', binds=['world'], citations=[_gap_frame(5)], links=[later])],
                   **world)['status'] == 'published'
    assert _gap_status(repo, 'use-new', later).status == 'ok'
    assert not public_rows(repo)['use-new']['needs_review']
    # A new dated synthesis submitted after the absence end cannot claim support inside the unbracketed gap.
    gap_synth = change_fact('new-gap-synth', binds=['world'], statement_kind='synthesis',
                            citations=[_gap_frame(2)], links=[dict(rel='depends_on', target='reading',
                                                                   use_citations=[_gap_frame(2)])])
    refused = publish(repo, tmp_path, [gap_synth], name='new-gap-synth', **world)
    assert refused['status'] == 'rejected' and 'support is uncertain' in refused['diagnostics'][0]


def test_earlier_absence_end_is_not_witnessed_by_a_later_changed_end(tmp_path):
    repo, uses, link = _gap_world(tmp_path, 'absence', end_citations=[_gap_frame(4)])
    rows = {check.owner(row): row for row in repo.records()}
    later = dict(rows['reading'], id='reading-later', citations=[_gap_frame(5)],
                 valid_from=GAP_FRAMES[_gap_frame(5)], seen=GAP_FRAMES[_gap_frame(5)], valid_to=None)
    later.pop('retired', None)
    rows['reading'] = dict(rows['reading'], superseded_by=['reading-later'], superseded_reason='changed')
    rows['reading-later'] = later
    support = temporal.StoreSupport(list(rows.values()), repo.provenance(), repo.published())
    row = rows['use-gap']
    proof = support.for_owner(row)[0].resolve(row, link)
    assert proof.status == 'uncertain' and proof.resolved_ids == ('reading',)


def test_unresolved_mixed_end_preserves_dependency_edge_and_blocks_cycle(tmp_path):
    repo = make_repo(tmp_path)
    sid_other = '3' * 32
    sid_fork = '2' * 32
    f_main_1 = _gap_frame(1)
    f_main_2 = _gap_frame(2)
    f_other_1 = f'{sid_other}-1'
    f_fork_2 = f'{sid_fork}-2'
    f_fork_4 = f'{sid_fork}-4'
    pos_main_1 = position('s1', 1, order_index=1)
    pos_main_2 = position('s1', 2, order_index=1)
    pos_other_1 = position('s3', 1, order_index=2)
    pos_fork_2 = position('s2', 2, order_index=3)
    pos_fork_4 = position('s2', 4, order_index=3)

    assert publish(
        repo, tmp_path,
        [change_fact('reading', binds=['world'], statement_kind='state', state_key='lamp', citations=[f_main_1])],
        frames={f_main_1: pos_main_1},
        session_labels={SEALED: labels()},
    )['status'] == 'published'

    # Multi-lineage changed supersession (main + lineageless session) gives an unresolved end on a pre-change fork.
    assert publish(
        repo, tmp_path,
        [dict(op='supersede_fact', ids=['reading'], reason_kind='changed',
              fact=world_fact('reading-next', statement_kind='state', state_key='lamp',
                              citations=[f_main_2, f_other_1]))],
        frames={f_main_2: pos_main_2, f_other_1: pos_other_1},
        session_labels={SEALED: labels(), sid_other: labels('s3', lineage=None, session_ordinal=2)},
    )['status'] == 'published'

    fork_labels = {sid_fork: labels('s2', lineage='fork', session_ordinal=3,
                                    branch={'parent': 'main', 'fork_at': pos_main_1, 'fork_version': 'v1'})}
    # On the pre-change fork, a dated claim uses `reading` at step 2 before `reading` is retired by absence at step 4.
    assert publish(
        repo, tmp_path,
        [change_fact('fork-use', binds=['world'], citations=[f_fork_2],
                     links=[dict(rel='depends_on', target='reading')]),
         dict(op='retire_fact', id='reading', reason='Lamp absent on fork.', reason_kind='ended',
              end='absence', end_citations=[f_fork_4])],
        frames={f_fork_2: pos_fork_2, f_fork_4: pos_fork_4},
        session_labels=fork_labels,
    )['status'] == 'published'

    proof = _gap_status(repo, 'fork-use', dict(rel='depends_on', target='reading'))
    assert proof.status == 'uncertain' and proof.resolved_ids == ('reading',)
    rows = public_rows(repo)
    assert rows['fork-use']['needs_review'] is True and rows['fork-use']['stale_citations'] == []

    # Because the dependency edge `fork-use -> reading` is preserved, a cycle through `reading` and `fork-use` is rejected.
    snapshots, *_ = _history(repo)
    rows_by_id = {check.owner(row): row for row in repo.records()}
    cycled = dict(rows_by_id['reading'], links=[dict(rel='depends_on', target='fork-use')])
    cycled_records = [cycled if row['id'] == 'reading' else row for row in repo.records()]
    support = temporal.StoreSupport(cycled_records, repo.provenance(), repo.published(),
                                    temporal.PinnedHistory(snapshots))
    with pytest.raises(ValueError, match='depends_on cycle detected'):
        check._validate_depends_on_acyclicity(support, cycled_records)


@pytest.mark.parametrize('text, when, pattern', [
    ('Left click at (620, 199) on the held entry filled the bag.', None, 'raw screen coordinate'),
    ('Tap pixel (12, 340) to open the drawer.', None, 'raw screen coordinate'),
    ('Clicking the button at (100, 200) px confirms the menu.', None, 'raw screen coordinate'),
    ('The pointer targets x=420, y=180 on the menu.', None, 'raw screen coordinate'),
    ('The captured screen coordinates (620, 199) identified the held bag.', None, 'raw screen coordinate'),
    ('Click the screen at (620, 199) to open the panel.', None, 'raw screen coordinate'),
    ('The clock advanced from 9:26:14 AM to 9:26:34 AM.', None, 'local timestamp'),
    ('Log recorded at 2026-12-30T10:15:00Z confirmed completion.', None, 'local timestamp'),
    ('Open the menu.', 'When the clock showed 2:05:30 PM.', 'local timestamp'),
])
def test_game_scoped_facts_reject_mechanical_local_episode_leaks(tmp_path, text, when, pattern):
    repo = Repository(tmp_path / 'knowledge', 'fixture')
    repo.ensure()
    extra = {'when': when} if when is not None else {}
    rejected = publish(repo, tmp_path, [change_fact('leaked', text=text, **extra)])
    assert rejected['status'] == 'rejected'
    assert any(pattern in d for d in rejected['diagnostics']), rejected['diagnostics']
    # The exact same prose passes when bound to the world.
    bound = publish(repo, tmp_path, [change_fact('bound-ok', binds=['world'], text=text, **extra)],
                    name='bound', session_labels={SEALED: labels()})
    assert bound['status'] == 'published', bound['diagnostics']


def test_game_scoped_mechanics_and_rules_still_pass_unbound_gate(tmp_path):
    repo = Repository(tmp_path / 'knowledge', 'fixture')
    repo.ensure()
    clean_facts = [
        change_fact('boiling-rule', text='Boiling requires 1 water, boiling quality 1+, and a heat source.'),
        change_fact('range-rule', text='The displayed damage range is (2, 5) with a 5-second delay.'),
        change_fact('shop-hours', text='The merchant window opens at 9:00 AM and closes at 5:00 PM.'),
        change_fact('recurring-open', text='The shop opens every day at 6:00:00 AM.'),
        change_fact('recurring-clock', text='The shop opens daily when the clock shows 6:00:00 AM.'),
        change_fact('map-center', text='The map screen shows tile (0, 0) at the center of every new map.'),
        change_fact('map-tile-click', text='Click the map tile at (0, 0) to select the map origin.'),
        change_fact('map-origin', text='The map origin is at x=0, y=0 in every new map.'),
        change_fact('key-rule', text='From the main view, pressing Escape opens the command menu.'),
    ]
    result = publish(repo, tmp_path, clean_facts)
    assert result['status'] == 'published', result['diagnostics']
    # Game-scoped articles also reject newly authored raw screen coords or timestamps in lead/body.
    bad_article = dict(
        op='add_article',
        article=dict(
            schema='curator-fact/8', record='article', slug='bad-proc', title='Bad procedure',
            lead='Click at (620, 199) to open the menu.',
            body=[dict(text='From the main view, pressing Escape opens the command menu.', facts=['key-rule'])],
            scope={}, tags=['menu'], links=[],
        ),
    )
    rejected = publish(repo, tmp_path, [bad_article], base='v1')
    assert rejected['status'] == 'rejected'
    assert any('raw screen coordinate' in d for d in rejected['diagnostics']), rejected['diagnostics']


def test_unbound_leak_guard_does_not_block_historical_snapshot_validation_or_verbatim_restatement(tmp_path):
    repo = Repository(tmp_path / 'knowledge', 'fixture')
    repo.ensure()
    text = 'Left click at (620, 199) opened the slot at 9:26:14 AM.'
    # Simulate a legacy pre-guard unbound record directly via validate_snapshot (read-only historical stores).
    pos = position('s1', 1)
    provenance = dict(
        frames={FRAME1: pos},
        frame_clocks={},
        sessions={SEALED: dict(name='s1', world='w1', lineage='l1', parent_checkpoint_sha256=None,
                               session_ordinal=1, context={})},
        branches={'l1': dict(parent=None, fork_at=None, fork_version=None)},
        restores=[],
    )
    legacy = dict(
        schema='curator-fact/8', record='fact', id='legacy-px', statement_kind='outcome',
        tags=[], text=text, scope={'game': 'fixture'}, links=[], citations=[FRAME1],
        seen=pos, valid_from=pos, valid_to=None, lifecycle_state='active',
        stale_citations=[], needs_review=False, published_in='v1', session='sess-0',
    )
    fresh_legacy = dict(legacy)
    assert check.validate_snapshot([legacy], provenance, 'fixture', 'v1')['legacy-px']['id'] == 'legacy-px'
    # Verbatim restated supersession (e.g. hygiene link repair) is allowed without changing prose.
    batch = check._Batch(
        check.Candidate('v2', [legacy], provenance, check.empty_reservations()),
        'fixture', 'sess-1', 'hygiene', {FRAME1: pos}, {'legacy-px'}, set(), set(), [legacy],
        check.temporal.BranchView('v1', check.temporal.Snapshot([legacy], provenance)), {},
    )
    batch.supersede(dict(
        op='supersede_fact', ids=['legacy-px'], reason_kind='restated',
        fact=dict(schema='curator-fact/8', record='fact', id='legacy-px-copy', statement_kind='outcome',
                  tags=['ui'], text=text, links=[], citations=[]),
    ))
    assert 'legacy-px-copy' in batch.facts
    # Changing the prose of an unbound fact triggers the leak check.
    with pytest.raises(ValueError, match='raw screen coordinate'):
        batch.make_fact(dict(
            schema='curator-fact/8', record='fact', id='new-px', statement_kind='outcome',
            tags=[], text=text, scope={}, links=[], citations=[FRAME1],
        ))
    # Changing `subject` alone on a restated unbound fact also triggers the leak check.
    batch_subj = check._Batch(
        check.Candidate('v2', [fresh_legacy], provenance, check.empty_reservations()),
        'fixture', 'sess-2', 'hygiene', {FRAME1: pos}, {'legacy-px'}, set(), set(), [fresh_legacy],
        check.temporal.BranchView('v1', check.temporal.Snapshot([fresh_legacy], provenance)), {},
    )
    with pytest.raises(ValueError, match='raw screen coordinate'):
        batch_subj.supersede(dict(
            op='supersede_fact', ids=['legacy-px'], reason_kind='restated',
            fact=dict(schema='curator-fact/8', record='fact', id='legacy-px-subj', statement_kind='outcome',
                      tags=['ui'], subject='Click at (620, 199) to open the menu.', text=text, links=[], citations=[]),
        ))


def test_game_scoped_subject_title_and_world_exit_are_checked_while_ambiguous_rules_pass(tmp_path):
    repo = Repository(tmp_path / 'knowledge', 'fixture')
    repo.ensure()
    leak = 'Click at (620, 199) to open the menu.'
    # Subject leak rejected across add_fact, restated, corrected, and narrow_fact.
    rejected = publish(repo, tmp_path, [change_fact('subj-leak', subject=leak)], name='subj-add')
    assert rejected['status'] == 'rejected' and any('subject' in d and 'raw screen coordinate' in d for d in rejected['diagnostics'])

    assert publish(repo, tmp_path, [
        change_fact('clean-game', text='Every race starts when the in-game clock reaches 06:00:00.'),
        change_fact('clean-cursor', text='The map cursor starts at tile (0, 0) on every new map.'),
        change_fact('world-one', binds=['world'], text=leak),
    ], name='base', session_labels={SEALED: labels()})['status'] == 'published'

    # Restated and corrected subject leaks rejected.
    bad_restated = dict(op='supersede_fact', ids=['clean-game'], reason_kind='restated',
                        fact=fact('clean-game-r', subject=leak, text='Every race starts when the in-game clock reaches 06:00:00.', citations=[]))
    assert publish(repo, tmp_path, [bad_restated], base='v1', name='bad-restated')['status'] == 'rejected'
    bad_corrected = dict(op='supersede_fact', ids=['clean-game'], reason_kind='corrected',
                         fact=fact('clean-game-c', subject=leak, text='Every race starts at the first signal.', citations=[FRAME2]))
    assert publish(repo, tmp_path, [bad_corrected], base='v1', name='bad-corrected')['status'] == 'rejected'

    # Hygiene narrow_fact preserving a legacy `when` verbatim stays allowed.
    legacy_when = 'When the clock shows 9:26:14 AM.'
    assert publish(repo, tmp_path, [change_fact('w-src', binds=['world'], text='note', when=legacy_when)],
                   base='v1', name='w-src', session_labels={SEALED: labels()})['status'] == 'published'
    pos = position('s1', 1)
    provenance = dict(
        frames={FRAME1: pos}, frame_clocks={},
        sessions={SEALED: dict(name='s1', world='w1', lineage='l1', parent_checkpoint_sha256=None,
                               session_ordinal=1, context={'mode': 'hard'})},
        branches={'l1': dict(parent=None, fork_at=None, fork_version=None)}, restores=[],
    )
    legacy = dict(
        schema='curator-fact/8', record='fact', id='legacy-when', statement_kind='outcome',
        tags=[], text='Open menu.', when=legacy_when, scope={'game': 'fixture'}, links=[], citations=[FRAME1],
        seen=pos, valid_from=pos, valid_to=None, lifecycle_state='active',
        stale_citations=[], needs_review=False, published_in='v1', session='sess-0',
    )
    batch = check._Batch(
        check.Candidate('v2', [legacy], provenance, check.empty_reservations()),
        'fixture', 'sess-1', 'hygiene', {FRAME1: pos}, {'legacy-when'}, set(), {'mode'}, [legacy],
        check.temporal.BranchView('v1', check.temporal.Snapshot([legacy], provenance)), {},
    )
    batch.narrow(dict(op='narrow_fact', id='legacy-when', facts=[
        fact('nw-a', scope={'mode': 'hard'}, text='Open menu in hard mode.', when=legacy_when, citations=[FRAME1]),
        fact('nw-b', scope={'mode': 'easy'}, text='Open menu in easy mode.', when=legacy_when, citations=[FRAME1]),
    ]))
    assert 'nw-a' in batch.facts and 'nw-b' in batch.facts

    # Article title leak rejected on add_article, edit_article, revise_article.
    art = dict(schema='curator-fact/8', record='article', slug='proc', title=leak,
               lead='Open the menu.', body=[dict(text='Every race starts at 06:00:00.', facts=['clean-game'])],
               scope={}, tags=[], links=[])
    assert publish(repo, tmp_path, [dict(op='add_article', article=art)], base='v2', name='bad-art-add')['status'] == 'rejected'
    good_art = dict(art, title='Race start')
    assert publish(repo, tmp_path, [dict(op='add_article', article=good_art)], base='v2', name='good-art')['status'] == 'published'
    assert publish(repo, tmp_path, [dict(op='edit_article', slug='proc', set_title=leak)], base='v3', name='bad-art-edit')['status'] == 'rejected'
    rev = dict(op='revise_article', slug='proc', title=leak, lead='Open the menu.',
               body=[dict(text='Every race starts at 06:00:00.', facts=['clean-game'])], scope={}, tags=[], links=[])
    assert publish(repo, tmp_path, [rev], base='v3', name='bad-art-rev')['status'] == 'rejected'

    # Article transitioning from world scope into game scope cannot carry raw click coordinates.
    world_art = dict(schema='curator-fact/8', record='article', slug='w-art', title='Local note',
                     lead=leak, body=[dict(text=leak, facts=['world-one'])], scope={}, tags=[], links=[])
    world_home = dict(schema='curator-fact/8', record='article', slug='w-home', title='Local home',
                      lead='Local home.', body=[dict(text='Local fact.', facts=['world-one'])], scope={}, tags=[], links=[])
    assert publish(repo, tmp_path, [dict(op='add_article', article=world_art), dict(op='add_article', article=world_home)],
                   base='v3', name='world-arts', session_labels={SEALED: labels()})['status'] == 'published'
    exit_edit = dict(op='edit_article', slug='w-art',
                     replace_claims=[dict(index=0, old_text=leak, old_facts=['world-one'],
                                          text='Every race starts at 06:00:00.', facts=['clean-game'])])
    res_exit = publish(repo, tmp_path, [exit_edit], base='v4', name='world-exit-edit')
    assert res_exit['status'] == 'rejected' and any('lead' in d and 'raw screen coordinate' in d for d in res_exit['diagnostics'])
    exit_rev = dict(op='revise_article', slug='w-art', title='Local note', lead=leak,
                    body=[dict(text='Every race starts at 06:00:00.', facts=['clean-game'])], scope={}, tags=[], links=[])
    res_rev = publish(repo, tmp_path, [exit_rev], base='v4', name='world-exit-rev')
    assert res_rev['status'] == 'rejected' and any('lead' in d and 'raw screen coordinate' in d for d in res_rev['diagnostics'])


@pytest.mark.parametrize('existing', [False, True])
@pytest.mark.parametrize('git_name', ['.git', '.GIT'])
def test_nested_git_metadata_refuses_initialization_or_publication(tmp_path, existing, git_name):
    repo = Repository(tmp_path / 'knowledge', 'cdda')
    if existing:
        repo.ensure()
    nested = repo.path / 'nested' / git_name
    nested.mkdir(parents=True)
    with pytest.raises(KnowledgeError, match='gitlink.*160000'):
        repo.ensure()
    if existing:
        with pytest.raises(KnowledgeError, match='gitlink.*160000'):
            repo.commit({'new.txt': b'new data'}, 'Would stage a nested repository')
        assert repo.published() == 'v0'
        assert not (repo.path / 'new.txt').exists()
    else:
        assert not (repo.path / '.git').exists()


def test_publish_rejects_gitlink_at_the_index_boundary(tmp_path, monkeypatch):
    repo = make_repo(tmp_path)
    before = repo.tag_commit('v0')
    git = knowledge._git

    def add_with_gitlink(path, *args):
        result = git(path, *args)
        if args == ('add', '-A'):
            git(path, 'update-index', '--add', '--cacheinfo', f'160000,{before},nested')
        return result

    monkeypatch.setattr(knowledge, '_git', add_with_gitlink)
    with pytest.raises(KnowledgeError, match=r'gitlink \(mode 160000\)'):
        repo.commit({'new.txt': b'new data'}, 'Would publish a gitlink')
    assert repo.published() == 'v0'
    assert git(repo.path, 'rev-parse', 'HEAD').strip().decode() == before
    assert b'nested' not in git(repo.path, 'ls-files', '--stage', '-z')


def test_reconcile_rejects_staged_only_gitlink_before_erasing_evidence(tmp_path):
    repo = make_repo(tmp_path)
    before = repo.tag_commit('v0')
    knowledge._git(repo.path, 'update-index', '--add', '--cacheinfo', f'160000,{before},nested')
    with pytest.raises(KnowledgeError, match=r'gitlink \(mode 160000\)'):
        repo.ensure()
    assert b'nested' in knowledge._git(repo.path, 'ls-files', '--stage', '-z')
    with pytest.raises(KnowledgeError, match=r'gitlink \(mode 160000\)'):
        repo.reconcile()
    assert b'nested' in knowledge._git(repo.path, 'ls-files', '--stage', '-z')
    verdict = run(repo, submission(tmp_path, [dict(op='add_fact', fact=fact('seed-fact'))]))
    assert verdict['status'] == 'rejected'
    assert any('gitlink (mode 160000)' in d for d in verdict['diagnostics'])
    assert repo.published() == 'v0'
    assert b'nested' in knowledge._git(repo.path, 'ls-files', '--stage', '-z')


def test_gate_journal_is_synced_on_submission_and_before_restore_tag_publication(tmp_path, monkeypatch):
    from harness.curator import gate as gate_module

    repo = make_repo(tmp_path)
    events: list[str] = []
    real_fsync = os.fsync
    real_sync_dir = gate_module.sync_directory
    real_commit_snapshot = Repository.commit_snapshot

    def tracking_fsync(fd):
        st_fd = os.fstat(fd)
        candidates = [repo.state / 'gate.jsonl', *repo.state.glob('.gate.jsonl.tmp.*')]
        for cand in candidates:
            if cand.exists():
                st_cand = cand.stat()
                if (st_fd.st_dev, st_fd.st_ino) == (st_cand.st_dev, st_cand.st_ino):
                    events.append('fsync:gate.jsonl')
                    break
        return real_fsync(fd)

    def tracking_sync_dir(path):
        if Path(path) == repo.state:
            events.append('sync_dir:state')
        return real_sync_dir(path)

    def tracking_commit_snapshot(self, files, message):
        events.append('commit_snapshot')
        return real_commit_snapshot(self, files, message)

    monkeypatch.setattr(gate_module.os, 'fsync', tracking_fsync)
    monkeypatch.setattr(gate_module, 'sync_directory', tracking_sync_dir)
    monkeypatch.setattr(Repository, 'commit_snapshot', tracking_commit_snapshot)

    # 1. Submission verdict append must fsync gate.jsonl (atomically) and sync repo.state.
    published = publish(repo, tmp_path, [change_fact('f1')])
    assert published['status'] == 'published' and published['version'] == 'v1'
    assert events == ['fsync:gate.jsonl', 'sync_dir:state']

    # 2. restore() must sync gate.jsonl + repo.state BEFORE commit_snapshot, and after append.
    events.clear()
    restored = restore(repo, expected_base='v1', target='v0')
    assert restored['status'] == 'published' and restored['version'] == 'v2'
    commit_idx = events.index('commit_snapshot')
    assert events[:commit_idx] == ['fsync:gate.jsonl', 'sync_dir:state']
    assert events[commit_idx + 1:] == ['fsync:gate.jsonl', 'sync_dir:state']

    # 3. restore_aborted_session() must also sync gate.jsonl + repo.state BEFORE commit_snapshot, and after append.
    aborted_sid = 'a' * 32
    pub2 = publish(repo, tmp_path, [change_fact('f2', citations=[f'{aborted_sid}-1'])],
                   base='v2', name='aborted-sub',
                   frames=[f'{aborted_sid}-1'],
                   session_labels={aborted_sid: labels()})
    assert pub2['status'] == 'published' and pub2['version'] == 'v3'

    # 4. A rejected restore_aborted_session (e.g. stale index.lock) whose atomic journal write is interrupted
    # leaves gate.jsonl intact (no torn tail) so removing index.lock and retrying succeeds cleanly.
    index_lock = repo.path / '.git' / 'index.lock'
    index_lock.write_bytes(b'')
    real_replace = os.replace
    with pytest.MonkeyPatch.context() as crash_patch:
        def interrupted_replace(src, dst):
            if Path(dst) == repo.state / 'gate.jsonl':
                raise OSError('simulated crash before atomic journal rename')
            return real_replace(src, dst)
        crash_patch.setattr(gate_module.os, 'replace', interrupted_replace)
        interrupted = gate_module.restore_aborted_session(repo, target='v2', session_id=aborted_sid, claim_id='c' * 32)
        assert interrupted['status'] == 'unknown'
        assert any('stale Git index lock' in d for d in interrupted['diagnostics'])
    assert not list(repo.state.glob('.gate.jsonl.tmp.*'))
    index_lock.unlink()

    class _UnreachableRepo:
        def __getattr__(self, name):
            raise AssertionError(f'repository attribute {name!r} accessed before ID validation')

    for bad_id in ('', '\n' + 'c' * 32, 'c' * 32 + '\n', 'not-hex', 'C' * 32):
        with pytest.raises(KnowledgeError, match='claim_id'):
            gate_module.restore_aborted_session(
                _UnreachableRepo(), target='v2', session_id=aborted_sid, claim_id=bad_id,
            )
        with pytest.raises(KnowledgeError, match='session_id'):
            gate_module.restore_aborted_session(
                _UnreachableRepo(), target='v2', session_id=bad_id, claim_id='c' * 32,
            )
        with pytest.raises(ValueError, match='claim_id'):
            gate_module.verify_recovery_tag(
                _UnreachableRepo(), 'v4', '0' * 40, bad_id, status='published', session_id=aborted_sid,
            )
        with pytest.raises(ValueError, match='session_id'):
            gate_module.verify_recovery_tag(
                _UnreachableRepo(), 'v4', '0' * 40, 'c' * 32, status='published', session_id=bad_id,
            )

    events.clear()
    aborted_res = gate_module.restore_aborted_session(repo, target='v2', session_id=aborted_sid, claim_id='c' * 32)
    assert aborted_res['status'] == 'published' and aborted_res['version'] == 'v4'
    commit_idx = events.index('commit_snapshot')
    assert events[:commit_idx] == ['fsync:gate.jsonl', 'sync_dir:state']
    assert events[commit_idx + 1:] == ['fsync:gate.jsonl', 'sync_dir:state']
    # Ordinary operator restore of the rolled-back aborted tag v3 must be rejected as invalidated by v4.
    republish_aborted = gate_module.restore(repo, expected_base='v4', target='v3')
    assert republish_aborted['status'] == 'rejected'
    assert 'recovery-invalidated target' in republish_aborted['diagnostics']
