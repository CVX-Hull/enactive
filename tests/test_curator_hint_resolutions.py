"""Portable unit tests for hint editorial separation, delayed outcomes, and workspace exclusions."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from harness.contracts import CURATOR_HINT_RESOLUTIONS, HINT_RESOLUTION, PLAYER_HINT
from harness.curator import hint_resolutions
from harness.curator.containers import Drafts, UnsafeTree
from harness.curator.check import FACT, SUBMISSION
from harness.curator.gate import COVERAGE, gate
from harness.curator.knowledge import Repository
from harness.curator.session import FLEX_DEFERRED_EXIT_CODE, _close_out, _commit_editorial
from harness.curator.window import window_hints
from harness.trace.manifest import SCHEMA as TRACE_MANIFEST_SCHEMA


def _publish_fact(repo: Repository, tmp_path: Path, fact_id: str, frame: str) -> str:
    sub = tmp_path / f'sub-{fact_id}'
    sub.mkdir(exist_ok=True)
    submission = dict(
        schema=SUBMISSION,
        base_version=repo.published(),
        summary=f'publish {fact_id}',
        changes=[dict(op='add_fact', fact=dict(
            schema=FACT, record='fact', id=fact_id, statement_kind='observation',
            tags=[], text='Verified observation.', scope={}, links=[], citations=[frame]))],
    )
    (sub / 'submission.json').write_text(json.dumps(submission))
    verdict = gate(repo, sub, session_id='pub-session',
                   window_frames={frame: dict(session='s1', actor='actor-1', step=1, order=[1, 1, 1])},
                   coverage=dict(schema=COVERAGE, session='s1', actor='actor-1', last_step=1),
                   session_kind='admission',
                   session_labels={'0' * 32: dict(name='s1', world='w1', lineage=None, parent_checkpoint_sha256=None,
                                                  session_ordinal=1, context={})})
    assert verdict['status'] == 'published', verdict
    return verdict['version']


def test_blank_question_never_persists_invalid_queue_and_editorial_commit_validates(tmp_path):
    blank = dict(hint_id='h-blank', text='   \n\t\x00  ', kind='question', source_ids=[], about=[])
    real = dict(hint_id='h-real', text='Did the trap trigger?\n', kind='question', source_ids=[], about=['trap-state'])
    queue, summary = hint_resolutions.advance(
        hint_resolutions.read_queue(tmp_path), 's1', 'admission',
        [blank, real], {'h-blank': 'w1', 'h-real': 'w1'}, {}, [], {}, set())
    assert summary['seeded_in_session'] == 1
    assert [row['hint_id'] for row in queue['open']] == ['h-real']
    assert queue['open'][0]['question_text'] == 'Did the trap trigger?'
    _commit_editorial(tmp_path, [], queue)
    assert hint_resolutions.read_queue(tmp_path) == queue

    invalid = dict(queue, open=[dict(queue['open'][0], question_text='')])
    with pytest.raises(ValueError, match='Invalid delayed outcome queue'):
        _commit_editorial(tmp_path, [], invalid)
    assert hint_resolutions.read_queue(tmp_path) == queue


def test_prior_pending_ledger_row_remains_recoverable_while_terminal_is_not_reseeded(tmp_path):
    question = dict(hint_id='q-1', text='Check cache door.', kind='question', source_ids=[], about=[])
    prior_open = {'q-1': dict(schema=HINT_RESOLUTION, hint_id='q-1', about=[], outcome='open',
                              publication_version=None, fact_ids=[], session_id='s0', recorded_wall=1.0)}
    queue, summary = hint_resolutions.advance(
        hint_resolutions.read_queue(tmp_path), 's1', 'admission',
        [question], {'q-1': 'w1'}, prior_open, [], {}, set())
    assert summary['seeded_in_session'] == 1
    assert [row['hint_id'] for row in queue['open']] == ['q-1']

    prior_done = {'q-1': dict(prior_open['q-1'], outcome='unsupported')}
    queue2, summary2 = hint_resolutions.advance(
        hint_resolutions.read_queue(tmp_path), 's2', 'admission',
        [question], {'q-1': 'w1'}, prior_done, [], {}, set())
    assert summary2['seeded_in_session'] == 0
    assert queue2['open'] == []


def test_aborted_admission_does_not_mutate_editorial_ledger_or_age_queue(tmp_path):
    repo = Repository(tmp_path / 'knowledge', 'testgame')
    repo.ensure()
    repo.state.mkdir(parents=True, exist_ok=True)
    seeded, _ = hint_resolutions.advance(
        hint_resolutions.read_queue(repo.state), 'prior-session', 'admission',
        [dict(hint_id='q-old', text='Did food spoil?', kind='question', source_ids=[], about=[])],
        {'q-old': 'w1'}, {}, [], {}, set())
    _commit_editorial(repo.state, [], seeded)

    record_dir = tmp_path / 'record'
    record_dir.mkdir()
    workspace = tmp_path / 'workspace'
    for name in ('submissions', 'drafts', 'resolutions', 'scratch'):
        (workspace / name).mkdir(parents=True)
    manifest = dict(
        schema='container-manifest/1', id='aborted-session', kind='curator-session', owner_role='curator',
        inputs={}, pinned={}, budgets=dict(wall_seconds=60, memory_bytes=1024, disk_bytes=1024),
        lifecycle=dict(state='active', started_wall=1.0), provenance={}, retention=dict(policy='keep'))
    crashed = SimpleNamespace(returncode=1, stopped=None, survivors=(), peak_memory_bytes=0, peak_disk_bytes=0, seconds=0.1)
    record = _close_out(
        repo, 'aborted-session', record_dir, workspace, manifest, crashed, [], {},
        dict(schema=COVERAGE, session='s1', actor='actor-1', last_step=1), None, {}, 'admission',
        (dict(hint_id='q-new', text='New question?', kind='question', source_ids=[], about=[]),),
        {'q-new': 'w1'})
    assert record['manifest']['lifecycle']['state'] == 'aborted'
    assert record['hint_resolutions'] == []
    assert record['delayed_outcomes'] is None
    assert hint_resolutions.latest_resolutions(repo.state) == {}
    after = hint_resolutions.read_queue(repo.state)
    assert len(after['open']) == 1 and after['open'][0]['hint_id'] == 'q-old'
    assert after['open'][0]['windows_elapsed'] == 0


def test_window_hints_rejects_uncertain_transport_envelopes(tmp_path):
    trace = tmp_path / 'trace'
    actor = trace / 's1' / 'actor-1'
    actor.mkdir(parents=True)
    calls = [
        dict(tool='player_hint',
             arguments=dict(text='Uncertain hint', kind='question', about=['door']),
             outcome=dict(error=False, schema='player-transport/1', operation_id='op-uncertain', status='unknown')),
        dict(tool='player_hint',
             arguments=dict(text='Fallback without completion', kind='question', about=['door']),
             outcome=dict(error=False, operation_id='op-ambiguous')),
        dict(tool='player_hint',
             arguments=dict(text='Confirmed hint', kind='question', about=['door']),
             outcome=dict(error=False, schema=PLAYER_HINT, id='hint-ok')),
        dict(tool='player_hint',
             arguments=dict(text='Confirmed op fallback', kind='dispute', about=['door']),
             outcome=dict(error=False, operation_id='op-completed', status='completed')),
    ]
    (actor / 'tools.jsonl').write_text(''.join(json.dumps(call) + '\n' for call in calls))
    manifest = dict(schema=TRACE_MANIFEST_SCHEMA, sessions=[dict(name='s1', actors=[dict(directory='actor-1')])])
    found = window_hints(trace, manifest)
    # A completed operation ID is not a hint ID: only the direct player-hint/2 projection names one (R1 #1445).
    assert [row['hint_id'] for row in found] == ['hint-ok']


def test_drafts_reject_excluded_evidence_on_collect_and_checkout(tmp_path):
    drafts = Drafts(tmp_path / 'state')
    workspace_drafts = tmp_path / 'ws-drafts'
    bad = workspace_drafts / 'bad-draft'
    bad.mkdir(parents=True)
    (bad / 'memorial-summary.json').write_text('{}')
    good = workspace_drafts / 'good-draft'
    good.mkdir(parents=True)
    (good / 'notes.md').write_text('safe notes')

    report = drafts.collect(workspace_drafts, 's1', {}, trace_sessions=('trace-1',))
    assert any(item['id'] == 'bad-draft' and 'excluded evidence' in item['reason'] for item in report['refused'])
    assert report['created'] == ['good-draft']

    # If excluded evidence somehow appears inside a retained draft on disk, checkout fails closed.
    (drafts.root / 'good-draft' / 'Final.SAV').write_text('save bytes')
    with pytest.raises(UnsafeTree, match='excluded evidence'):
        drafts.checkout(tmp_path / 'next-ws-drafts')


def test_resolve_enforces_gate_accepted_publication_and_in_window_citations(tmp_path):
    repo = Repository(tmp_path / 'knowledge', 'testgame')
    repo.ensure()
    repo.state.mkdir(parents=True, exist_ok=True)
    frame = f"{'0' * 32}-1"
    version = _publish_fact(repo, tmp_path, 'f1', frame)
    hints = (dict(hint_id='h1', text='Did the lock open?', kind='question', source_ids=[frame], about=['lock']),)
    refused: list[str] = []
    proposals = [
        dict(hint_id='h1', about=['lock'], outcome='incorporated', publication_version='v99', fact_ids=['f1']),
    ]
    rows, facts = hint_resolutions.resolve(repo, 's1', hints, proposals, {}, refused, worlds={}, active_world=None, session_kind='admission',
        queue=hint_resolutions.read_queue(repo.state))
    assert rows[0]['outcome'] == 'open'
    assert facts == {}
    assert any('publication did not pass validation' in msg for msg in refused)

    refused.clear()
    proposals = [
        dict(hint_id='h1', about=['lock'], outcome='incorporated', publication_version=version, fact_ids=['f1']),
    ]
    rows, facts = hint_resolutions.resolve(repo, 's2', hints, proposals, {}, refused, worlds={}, active_world=None, session_kind='admission',
        queue=hint_resolutions.read_queue(repo.state))
    assert refused == []
    assert rows[0]['outcome'] == 'incorporated' and rows[0]['publication_version'] == version
    assert 'f1' in facts['h1']

    # Only in-window frame citations in the matching verified world resolve a delayed question.
    queue, _ = hint_resolutions.advance(
        hint_resolutions.read_queue(tmp_path), 's2', 'admission',
        hints, {'h1': 'w1'}, {}, rows, facts, {f"{'0' * 32}-99"}, active_world='w1')
    assert len(queue['open']) == 1 and queue['history'] == []
    # A different world (M3) or unverified world=None cannot resolve a w1 question even with in-window frames.
    queue_wrong_world, _ = hint_resolutions.advance(
        queue, 's2-other', 'admission', [], {}, {}, rows, facts, {frame}, active_world='w2')
    assert len(queue_wrong_world['open']) == 1 and queue_wrong_world['history'] == []
    queue_unverified, _ = hint_resolutions.advance(
        queue, 's2-none', 'admission', [], {}, {}, rows, facts, {frame}, active_world=None)
    assert len(queue_unverified['open']) == 1 and queue_unverified['history'] == []
    queue, _ = hint_resolutions.advance(
        hint_resolutions.read_queue(tmp_path), 's2', 'admission',
        hints, {'h1': 'w1'}, {}, rows, facts, {frame}, active_world='w1')
    assert queue['open'] == []
    assert queue['history'][0]['status'] == 'resolved'
    assert queue['history'][0]['resolved_citations'] == [frame]
    assert CURATOR_HINT_RESOLUTIONS == 'curator-hint-resolutions/1'


def test_prefix_closeout_does_not_age_delayed_questions(tmp_path):
    repo = Repository(tmp_path / 'knowledge', 'testgame')
    repo.ensure()
    repo.state.mkdir(parents=True, exist_ok=True)
    seeded, _ = hint_resolutions.advance(
        hint_resolutions.read_queue(repo.state), 'prior-session', 'admission',
        [dict(hint_id='q-old', text='Did rain stop?', kind='question', source_ids=[], about=[])],
        {'q-old': 'w1'}, {}, [], {}, set(), active_world='w1')
    _commit_editorial(repo.state, [], seeded)

    for index in range(10):
        record_dir = tmp_path / f'record-{index}'
        record_dir.mkdir()
        workspace = tmp_path / f'workspace-{index}'
        for name in ('submissions', 'drafts', 'resolutions', 'scratch'):
            (workspace / name).mkdir(parents=True)
        manifest = dict(
            schema='container-manifest/1', id=f'flex-{index}', kind='curator-session', owner_role='curator',
            inputs={}, pinned={}, budgets=dict(wall_seconds=60, memory_bytes=1024, disk_bytes=1024),
            lifecycle=dict(state='active', started_wall=1.0), provenance={}, retention=dict(policy='keep'))
        deferred = SimpleNamespace(returncode=FLEX_DEFERRED_EXIT_CODE, stopped=None, survivors=(),
                                   peak_memory_bytes=0, peak_disk_bytes=0, seconds=0.1)
        record = _close_out(
            repo, f'flex-{index}', record_dir, workspace, manifest, deferred, [], {},
            dict(schema=COVERAGE, session='s1', actor='actor-1', last_step=1), None, {}, 'admission',
            (), {}, 'w1')
        assert record['manifest']['lifecycle']['state'] == 'sealed'
    after = hint_resolutions.read_queue(repo.state)
    assert len(after['open']) == 1 and after['open'][0]['windows_elapsed'] == 0
    assert after['history'] == []


def test_open_question_remains_resolvable_after_prior_incorporation_and_preserves_deferred_and_about(tmp_path):
    repo = Repository(tmp_path / 'knowledge', 'testgame')
    repo.ensure()
    repo.state.mkdir(parents=True, exist_ok=True)
    frame = f"{'0' * 32}-1"
    version = _publish_fact(repo, tmp_path, 'f1', frame)
    hint = dict(hint_id='q-1', text='Was the cellar dry?', kind='question', source_ids=[], about=['cellar'])

    # m5: curator cannot rewrite about.
    refused: list[str] = []
    bad_about = [dict(hint_id='q-1', about=['other-key'], outcome='deferred',
                      publication_version=None, fact_ids=[])]
    rows, _ = hint_resolutions.resolve(repo, 's1', (hint,), bad_about, {}, refused, worlds={}, active_world=None, session_kind='admission',
        queue=hint_resolutions.read_queue(repo.state))
    assert any('about must match' in msg for msg in refused)
    assert rows[0]['outcome'] == 'open' and rows[0]['about'] == ['cellar']

    # m4: explicit deferred is not reset to open on re-encounter.
    prior_deferred = {'q-1': dict(schema=HINT_RESOLUTION, hint_id='q-1', about=['cellar'], outcome='deferred',
                                  publication_version=None, fact_ids=[], session_id='s1', recorded_wall=1.0)}
    rows_reseen, _ = hint_resolutions.resolve(repo, 's2', (hint,), [], prior_deferred, [], worlds={}, active_world=None, session_kind='admission',
        queue=hint_resolutions.read_queue(repo.state))
    assert rows_reseen == []

    # M2: an open queue question stays resolvable even if prior ledger already recorded incorporated.
    prior_inc = {'q-1': dict(schema=HINT_RESOLUTION, hint_id='q-1', about=['cellar'], outcome='incorporated',
                             publication_version=version, fact_ids=['f1'], session_id='hyg-1', recorded_wall=2.0)}
    queue, _ = hint_resolutions.advance(
        hint_resolutions.read_queue(repo.state), 's1', 'admission',
        [hint], {'q-1': 'w1'}, {}, [], {}, set(), active_world='w1')
    refused.clear()
    proposals = [dict(hint_id='q-1', about=['cellar'], outcome='incorporated',
                      publication_version=version, fact_ids=['f1'])]
    rows2, facts2 = hint_resolutions.resolve(repo, 's3', (), proposals, prior_inc, refused,
                                             worlds={}, active_world='w1', session_kind='admission', queue=queue)
    assert refused == []
    assert rows2[0]['outcome'] == 'incorporated'
    resolved_queue, _ = hint_resolutions.advance(
        queue, 's3', 'admission', (), {}, prior_inc, rows2, facts2, {frame}, active_world='w1')
    assert resolved_queue['open'] == []
    assert resolved_queue['history'][0]['status'] == 'resolved'

    _commit_editorial(repo.state, rows2, resolved_queue)
    assert hint_resolutions.latest_resolutions(repo.state)['q-1']['outcome'] == 'incorporated'


def test_editorial_reader_refuses_incomplete_ledger_rows(tmp_path):
    _commit_editorial(tmp_path, [], hint_resolutions.read_queue(tmp_path))
    ledger = tmp_path / hint_resolutions.EDITORIAL / hint_resolutions.LEDGER
    ledger.write_bytes(b'{"truncated": true')
    with pytest.raises(ValueError, match='Invalid hint resolution ledger row'):
        hint_resolutions.latest_resolutions(tmp_path)


# R-REGRESSION and R-PRIVATE-DATA: the ledger must preserve scoped, bounded quoted data.
def test_pending_excerpt_and_world_are_preserved_and_other_world_is_ineligible(tmp_path):
    repo = Repository(tmp_path / 'knowledge', 'testgame')
    repo.ensure()
    repo.state.mkdir(parents=True, exist_ok=True)
    frame = '0' * 32 + '-1'
    hint = dict(hint_id='pending', kind='lesson', about=['cellar'], text='Read\n\u0000 ' + 'é' * 200, source_ids=[frame])
    queue = hint_resolutions.read_queue(repo.state)
    opened, _ = hint_resolutions.resolve(repo, 's1', (hint,), [], {}, [],
        worlds={'pending': 'world-a'}, active_world='world-a', session_kind='admission', queue=queue)
    row = opened[0]
    assert row['excerpt'].startswith('Read ') and len(row['excerpt'].encode()) == 255
    assert row['source_ids'] == [frame] and row['world'] == 'world-a'
    _commit_editorial(repo.state, opened, queue)
    prior = hint_resolutions.latest_resolutions(repo.state)
    proposal = dict(hint_id='pending', about=['cellar'], outcome='deferred', publication_version=None, fact_ids=[])
    for world in ('world-b', None):
        refused = []
        rows, _ = hint_resolutions.resolve(repo, 's2', (), [proposal], prior, refused,
            worlds={}, active_world=world, session_kind='hygiene', queue=queue)
        assert not rows and 'eligible as pending' in refused[0]
    rows, _ = hint_resolutions.resolve(repo, 's2', (), [proposal], prior, [],
        worlds={}, active_world='world-a', session_kind='hygiene', queue=queue)
    assert rows[0]['outcome'] == 'deferred'
    assert all(rows[0][field] == row[field] for field in ('excerpt', 'world', 'source_ids'))
    _commit_editorial(repo.state, [dict(row, schema='hint-resolution/1')], queue)
    with pytest.raises(ValueError, match='Invalid hint resolution ledger row'):
        hint_resolutions.latest_resolutions(repo.state)

def test_malformed_proposals_refuse_with_bounded_structured_diagnostics(tmp_path):
    repo = Repository(tmp_path / 'knowledge', 'testgame')
    repo.ensure()
    secret = 'SECRET-PAYLOAD-TEXT'
    hints = (dict(hint_id='h1', text='Did it?', kind='lesson', source_ids=[], about=[]),)
    good = dict(hint_id='h1', about=[], outcome='deferred', publication_version=None, fact_ids=[])
    proposals = [
        dict(good, outcome=secret),
        dict(good, extra=secret),
        dict(good, fact_ids=[secret]),
        dict(good, outcome='unsupported', fact_ids=['f1']),
        {secret: secret},
    ]
    refused: list[str] = []
    rows, _ = hint_resolutions.resolve(repo, 's1', hints, proposals, {}, refused, worlds={}, active_world=None, session_kind='admission',
        queue=hint_resolutions.read_queue(repo.state))
    assert [row['outcome'] for row in rows] == ['open']
    assert len(refused) == len(proposals)
    for index, message in enumerate(refused):
        assert message.startswith(f'resolutions: invalid hint resolution proposal at resolutions[{index}]')
        assert secret not in message and len(message) < 160
    assert 'resolutions[0].outcome (enum)' in refused[0]
    assert 'resolutions[1] (additionalProperties)' in refused[1]
    assert 'resolutions[2].fact_ids[0] (pattern)' in refused[2]
    assert 'resolutions[3].fact_ids' in refused[3]
    refusal = hint_resolutions.Refusal('k', 'p', 'v')
    assert (refusal.kind, refusal.path, refusal.validator) == ('k', 'p', 'v')


def test_legacy_top_level_editorial_files_are_rejected(tmp_path):
    for name in (hint_resolutions.LEDGER, hint_resolutions.QUEUE):
        state = tmp_path / name
        state.mkdir()
        (state / name).write_text('{}\n', encoding='utf-8')
        with pytest.raises(ValueError, match='Unsupported legacy editorial layout'):
            hint_resolutions.read_history(state)
        with pytest.raises(ValueError, match='Unsupported legacy editorial layout'):
            hint_resolutions.read_queue(state)
