"""Sleep gates and Wake accounting with sealed fixture traffic and zero provider spend."""
from __future__ import annotations

from contextlib import closing
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from threading import Thread

import pytest

from harness.curator import operational_notes as notes
from harness.curator import proxy
from harness.jsonio import file_sha256
from harness.viewer import telemetry
from harness.viewer.catalog import RunInfo
from tests.test_campaign_resume import clean_admission, convert, put, read
from tests.test_evaluation_core import F, png_bytes
from tests.test_operational_notes import document, record
from tests.test_source_index import PNG_1X1
from tests.test_spend_authorization import envelope, proxy_records
from tools import evidence, lineage_head
from tools.curator_host import sleep, sleep_gate, sleep_model, wake_metrics

ACTOR = 'b' * 32


def usage(input=100, output=20, cache_read=0, cache_write=0):
    return dict(input=input, output=output, cacheRead=cache_read, cacheWrite=cache_write)


def start(request, purpose='player'):
    return dict(type='request-start', request_id=request, purpose=purpose)


def response(request, counts=None, purpose='player'):
    return dict(type='response-complete', request_id=request, purpose=purpose,
                usage_available=counts is not None, usage=counts)


def manifest(request, parts=(), *, base=None, reused=0):
    return dict(type='context-manifest', request_id=request,
                base_request_id=base, reused_prefix_parts=reused, part_count=reused + len(parts),
                parts=[dict(part, index=index) for index, part in enumerate(parts, reused)])


def result(call, origin, *, refused=False, error=False):
    item = dict(request_id=origin, tool_call_id=call, tool='read')
    return (dict(item, type='tool-refused') if refused else
            dict(item, type='tool-result', result={'isError': error}))


def tool_call(call):
    return dict(kind='tool_call', role='assistant', tool_call_id=call, tool='read', bytes=12)


def result_part(call, size):
    return dict(kind='tool_result_text', role='tool', tool_call_id=call, tool='read', bytes=size)


def trace(path, session, rows, actor=ACTOR, *, end=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    beginning = dict(type='host-start', schema='player-host/14', telemetry_version=14, session=session, actor_id=actor)
    events = [beginning, *rows, *([dict(type='host-end')] if end else [])]
    path.write_text(''.join(json.dumps(row) + '\n' for row in events))


def total_trace(path, session, counts):
    trace(path / 'actors/001/host.jsonl', session, [
        start('request-1'), manifest('request-1'), response('request-1', counts),
    ])


@pytest.fixture
def wake(tmp_path, clean_admission):
    args, profile, _, _, _ = clean_admission
    head = convert(args, tmp_path)
    runtime = tmp_path / '.runtime'
    lineage = lineage_head.Lineage(runtime, head['lineage_key'])
    session = profile['session']
    total_trace(args.run, session, usage(80, 21))
    return args.run, runtime, lineage, session


def options(wake, out='sleep-result', *, candidate=None, counts=None, auth=None, config=None):
    run, runtime, _, _ = wake
    argv = ['--runs', str(run), '--runtime-root', str(runtime), '--out', str(runtime / out)]
    if candidate is not None:
        path = runtime / (out + '-candidate.json')
        put(path, candidate)
        argv += ['--candidate-notes', str(path)]
    if counts is not None:
        path = runtime / (out + '-usage.json')
        put(path, {'attempts': counts})
        argv += ['--sleep-usage', str(path)]
    if auth is not None:
        argv += ['--spend-authorization', auth]
    if config is not None:
        argv += ['--config', str(config)]
    return sleep.parser().parse_args(argv)


def proposal(wake, **changes):
    _, _, lineage, session = wake
    head, _ = lineage.read()
    previous = lineage.read_operational_notes(head['operational_notes']) if head['operational_notes'] else None
    seed = sleep._seed(head, previous)
    row = record(session=session, revision=seed['revision'], **changes)
    seed['records'] = [row]
    seed['token_count'] = notes.estimate_tokens(seed)
    context = {row['source_id']: sleep_gate.Observation(session, ('001', ACTOR), 1, 50.)}
    return seed, context


def attempt(count, *, retry=False, rejected=False):
    return dict(usage=usage(count or 0, 0), usage_available=count is not None, retry=retry, rejected=rejected)


def retain_wake_source(run, session):
    """Add a fixture frame to the closed test store before lineage conversion."""
    source = f'{session}-1'
    path = run / 'sources' / f'{source}.png'
    frame = png_bytes(F())
    path.write_bytes(frame)
    metadata = dict(schema='computer-source/1', source_id=source, session=session, capture_id=1,
                    media_type='image/png', width=16, height=16, window_width=16, window_height=16,
                    viewport=[0, 0, 16, 16], sha256=file_sha256(path), presented_ms=1000, received_wall=50.)
    with closing(sqlite3.connect(run / 'session.sqlite3')) as db, db:
        db.execute('INSERT INTO sources VALUES (?, ?, ?)', (source, json.dumps(metadata), len(frame)))
        db.execute("UPDATE operations SET final_json = json_set(final_json, '$.source', json(?)) WHERE id = ?",
                   (json.dumps(metadata), f'{1:032x}'))
    return path


def model_context(context):
    return {source: sleep_gate.Observation(item.session, item.actors, item.step, item.observed_wall,
            evidence=('The latch indicator showed a lock.',)) for source, item in context.items()}


def sleep_config(runtime, port):
    config = runtime / 'test-sleep-config.json'
    put(config, dict(schema='curator-runner-config/3', arm='terra', cap_usd='0.2', service_tier='default',
                     knowledge_root=str(runtime / 'knowledge' / 'test'),
                     host=dict(wall_seconds=35, max_output_tokens=512), upstream=f'http://127.0.0.1:{port}'))
    return config


def test_range_validation_requires_canonical_closed_unique_runs_increasing_admissions(wake):
    run, runtime, _, session = wake
    selected, = sleep.read_wake_range([run], runtime)
    assert selected.session == session
    alias = runtime / 'alias'
    alias.symlink_to(run, target_is_directory=True)
    with pytest.raises(ValueError, match='canonical path'):
        sleep.read_wake_range([alias], runtime)
    with pytest.raises(ValueError, match='repeats a session'):
        sleep.read_wake_range([run, run], runtime)
    path = run / 'watch-terminal.json'
    terminal = read(path)
    put(path, dict(terminal, cleanup_verified=False))
    with pytest.raises(ValueError, match='closed Wake custody proof'):
        sleep.read_wake_range([run], runtime)


def test_published_receipt_matches_closed_contract_and_rejects_same_range(wake):
    document, context = proposal(wake)
    merge = options(wake, candidate=document, counts=[attempt(2), attempt(1, retry=True, rejected=True), attempt(2)])
    before = wake[2].read()
    result = sleep.consolidate(merge, probe_observations=context)
    assert result == read(merge.out / 'sleep-summary.json')
    assert set(result) == {'schema', 'sleep_id', 'world', 'lineage', 'lineage_key', 'wake_range', 'disposition',
                           'reason', 'provenance', 'tokens', 'wake_error_density', 'gate', 'spend', 'started_wall', 'ended_wall'}
    assert result['schema'] == 'sleep-consolidation/1'
    assert result['disposition'] == 'published' and result['reason'] is None
    assert result['tokens'] == dict(wake_foreground_tokens=101, wake_reflection_tokens=0, wake_curator_tokens=0,
        wake_usage_complete=True, wake_reflection_usage_complete=True, wake_curator_usage_complete=True,
        sleep_tokens=5, sleep_attempts=3, sleep_retries=1, sleep_rejections=1,
        sleep_usage_complete=True, rsi_tax_budget_tokens=5, rsi_tax_ratio=5/101,
        rsi_tax_limit_ratio=.05, rsi_tax_within_budget=True)
    assert result['spend'] == dict(authorization_id=None, reservation_key=None, lane='sleep', settlement_state='not_charged',
                                  cap_usd=None, spent_usd='0', spend_complete=True)
    assert result['wake_range'] == dict(sessions=[wake[3]], admissions=[1], first_session=wake[3], last_session=wake[3],
                                        non_overlapping=True)
    assert result['gate']['probes_run'] == result['gate']['probes_passed'] == 3 and result['gate']['passed']
    head, digest = wake[2].read()
    provenance = result['provenance']
    assert provenance == dict(lineage_head_before_sha256=before[1], lineage_head_after_sha256=digest,
        operational_notes_before_sha256=None, operational_notes_after_sha256=head['operational_notes'],
        frozen_manifest_before_sha256=provenance['frozen_manifest_after_sha256'],
        frozen_manifest_after_sha256=provenance['frozen_manifest_after_sha256'], frozen_manifest_unchanged=True)
    assert head['sequence'] == before[0]['sequence'] + 1
    assert wake[2].read_operational_notes(head['operational_notes']) == document
    index = read(wake[2].path / 'sleep-ranges.json')
    assert index['attempts'] == [dict(sleep_id=result['sleep_id'], sessions=[wake[3]], admissions=[1],
        disposition='published', reason=None, sleep_tokens=5, sleep_attempts=3, sleep_retries=1, sleep_rejections=1,
        sleep_usage_complete=True)]
    with pytest.raises(ValueError, match='overlaps an already consolidated'):
        sleep.consolidate(options(wake, 'second'), probe_observations=context)


@pytest.mark.parametrize('counts, state, reason', [
    ([attempt(6)], 'rejected', 'rsi_tax_exceeded'),
    ([attempt(2), attempt(None, retry=True, rejected=True)], 'rejected', 'sleep_usage_incomplete'),
])
def test_rsi_tax_rejects_over_budget_and_incomplete_attempts(wake, counts, state, reason):
    candidate, context = proposal(wake)
    result = sleep.consolidate(options(wake, candidate=candidate, counts=counts), probe_observations=context)
    assert (result['disposition'], result['reason']) == (state, reason)
    assert result['tokens']['rsi_tax_budget_tokens'] == 5 and not result['tokens']['rsi_tax_within_budget']
    assert result['tokens']['sleep_attempts'] == len(counts)
    assert wake[2].read()[0]['operational_notes'] is None


def test_overlapping_sleep_retries_share_the_rsi_budget(wake, monkeypatch):
    candidate, context = proposal(wake, guidance='Patch the code.')
    _, runtime, lineage, _ = wake
    path = lineage.path / 'sleep-ranges.json'
    put(path, {'schema': 'sleep-ranges/1', 'ranges': []})
    with pytest.raises(ValueError, match='Invalid Sleep range index'):
        sleep.consolidate(options(wake, 'missing-attempts', candidate=candidate), probe_observations=context)
    put(path, {'schema': 'sleep-ranges/1', 'ranges': [], 'attempts': []})
    first = sleep.consolidate(options(wake, candidate=candidate, counts=[attempt(2)]), probe_observations=context)
    assert (first['disposition'], first['reason']) == ('rejected', 'deferred_rsi_mode_refused')
    assert first['tokens']['sleep_rejections'] == 1

    def model_no_op(*_, token_budget, **kwargs):
        assert token_budget == 3
        return None, [(3, False)], None

    monkeypatch.setattr(sleep_model, 'propose', model_no_op)
    ledger = envelope(runtime, scope=[lineage.key])
    second = sleep.consolidate(options(wake, 'retry', auth='test', config=Path('unused')),
                              probe_observations=model_context(context))
    assert (second['disposition'], second['reason']) == ('abstained', 'no_op_unchanged')
    assert second['tokens'] == first['tokens'] | dict(
        sleep_tokens=5, sleep_attempts=2, sleep_retries=1, rsi_tax_ratio=5/101)
    index = read(path)
    assert index['ranges'] == []
    assert index['attempts'] == [dict(sleep_id=result['sleep_id'], sessions=[wake[3]], admissions=[1],
        disposition=result['disposition'], reason=result['reason'], sleep_tokens=count, sleep_attempts=1,
        sleep_retries=retry, sleep_rejections=1-retry, sleep_usage_complete=True)
        for retry, (result, count) in enumerate(((first, 2), (second, 3)))]

    def unexpected(*_, **__):
        pytest.fail('An exhausted Sleep range must abstain before model dispatch or reservation')

    monkeypatch.setattr(sleep_model, 'propose', unexpected)
    third = sleep.consolidate(options(wake, 'exhausted', auth='test', config=Path('unused')),
                              probe_observations=model_context(context))
    assert (third['disposition'], third['reason']) == ('abstained', 'rsi_tax_budget_exhausted')
    assert third['tokens'] == second['tokens']
    assert third['spend']['settlement_state'] == 'not_charged' and ledger.status()['reservations'] == []
    assert read(path) == index


def test_incomplete_overlapping_sleep_usage_blocks_unbudgeted_retries(wake, monkeypatch):
    candidate, context = proposal(wake)
    first = sleep.consolidate(options(wake, candidate=candidate, counts=[attempt(None)]), probe_observations=context)
    assert first['reason'] == 'sleep_usage_incomplete'

    def unexpected(*_, **__):
        pytest.fail('Incomplete prior usage must abstain before model dispatch or reservation')

    monkeypatch.setattr(sleep_model, 'propose', unexpected)
    result = sleep.consolidate(options(wake, 'retry', auth='unused', config=Path('unused')),
                               probe_observations=model_context(context))
    assert (result['disposition'], result['reason']) == ('abstained', 'prior_sleep_usage_incomplete')
    assert result['tokens'] == first['tokens']
    assert result['spend']['settlement_state'] == 'not_charged'


def test_interrupted_sleep_model_attempt_blocks_unbudgeted_retries(wake, monkeypatch):
    _, _, lineage, session = wake
    _, context = proposal(wake)
    path = lineage.path / 'sleep-ranges.json'

    def interrupted(*_, **__):
        raise KeyboardInterrupt('simulated interrupt')

    monkeypatch.setattr(sleep_model, 'propose', interrupted)
    with pytest.raises(KeyboardInterrupt):
        sleep.consolidate(options(wake, 'interrupted', auth='unused', config=Path('unused')),
                          probe_observations=model_context(context))
    index = read(path)
    assert index['ranges'] == [] and len(index['attempts']) == 1
    assert index['attempts'][0]['sessions'] == [session]
    assert index['attempts'][0]['sleep_usage_complete'] is False
    assert index['attempts'][0]['reason'] == 'sleep_attempt_interrupted'

    def unexpected(*_, **__):
        pytest.fail('Interrupted prior model attempt must abstain before dispatch or reservation')

    monkeypatch.setattr(sleep_model, 'propose', unexpected)
    retry = sleep.consolidate(options(wake, 'after-interrupt', auth='unused', config=Path('unused')),
                              probe_observations=model_context(context))
    assert (retry['disposition'], retry['reason']) == ('abstained', 'prior_sleep_usage_incomplete')
    assert retry['tokens']['sleep_usage_complete'] is False
    assert retry['spend']['settlement_state'] == 'not_charged'


def test_failed_notes_cas_retains_usage_without_consolidating_the_range(wake, monkeypatch):
    candidate, context = proposal(wake)
    _, _, lineage, _ = wake
    path = lineage.path / 'sleep-ranges.json'

    def fail_cas(*_, **__):
        index = read(path)
        assert len(index['ranges']) == 1 and index['attempts'][0]['sleep_tokens'] == 2
        raise ValueError('fixture CAS failure')

    with monkeypatch.context() as patch:
        patch.setattr(type(lineage), '_pin_operational_notes_locked', fail_cas)
        result = sleep.consolidate(options(wake, candidate=candidate, counts=[attempt(2)]), probe_observations=context)
    assert (result['disposition'], result['reason']) == ('failed', 'sleep_consolidation_failed')
    index = read(path)
    assert index['ranges'] == [] and index['attempts'][0]['disposition'] == 'failed'
    retry = sleep.consolidate(options(wake, 'retry', candidate=candidate, counts=[attempt(3)]), probe_observations=context)
    assert retry['disposition'] == 'published'
    assert retry['tokens']['sleep_tokens'] == 5 and retry['tokens']['sleep_retries'] == 1


@pytest.mark.parametrize('counts, reason', [
    (None, 'wake_usage_unusable_or_zero'), (usage(0, 0), 'wake_usage_unusable_or_zero'),
    (usage(10, 0), 'rsi_tax_budget_exhausted')])
def test_rsi_tax_abstains_before_spend_on_unusable_or_tiny_wake(wake, counts, reason):
    total_trace(wake[0], wake[3], counts)
    result = sleep.consolidate(options(wake, auth='no-ledger-needed', config=Path('unused')))
    assert (result['disposition'], result['reason']) == ('abstained', reason)
    assert result['spend']['settlement_state'] == 'not_charged'
    assert wake[2].read()[0]['operational_notes'] is None


def test_frozen_instruction_tamper_blocks_publication(wake, monkeypatch):
    candidate, context = proposal(wake)
    actual = sleep_gate.evaluate

    def tamper(*args, **kwargs):
        result = actual(*args, **kwargs)
        (wake[0] / 'context.txt').write_text('changed after consolidation began')
        return result

    monkeypatch.setattr(sleep_gate, 'evaluate', tamper)
    result = sleep.consolidate(options(wake, candidate=candidate), probe_observations=context)
    assert (result['disposition'], result['reason']) == ('failed', 'frozen_manifest_mismatch')
    assert not result['provenance']['frozen_manifest_unchanged']
    assert wake[2].read()[0]['operational_notes'] is None
    assert not (wake[2].path / 'sleep-ranges.json').exists()


@pytest.mark.parametrize('file', ['tools/campaign_package.py', 'harness/curator/operational_notes.py',
                                 'tools/curator_host/sleep_gate.py'])
def test_sleep_manifest_freezes_packaging_and_note_gate_sources(wake, tmp_path, file):
    source_root = tmp_path / 'source-tree'
    (source_root / 'harness/computer').mkdir(parents=True)
    for name in sleep.FROZEN_FILES:
        path = source_root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('frozen')
    runs = sleep.read_wake_range([wake[0]], wake[1])
    before, pins = sleep.frozen_manifest(runs, source_root=source_root)
    (source_root / file).write_text('changed')
    after, after_pins = sleep.frozen_manifest(runs, source_root=source_root)
    assert before != after and pins == after_pins


def test_wake_delta_replay_joins_duplicate_ids_by_origin_and_counts_cache_usage(wake):
    run, runtime, _, session = wake
    path = run / 'actors/001/host.jsonl'
    trace(path, session, [
        start('one'), manifest('one'), response('one', usage(46, 2)),
        result('same', 'one', error=True),
        start('two'), manifest('two', [tool_call('same'), result_part('same', 5)], base='one'),
        response('two', usage(43, 3, 2, 3)), result('same', 'two', refused=True),
        dict(type='provider-refusal', request_id='two'),
        start('three'), manifest('three', [tool_call('same'), result_part('same', 21)], base='two', reused=2),
        response('three', usage(44, 4, 8, 14)),
        start('background', 'reflection'), response('background', usage(20, 2, 4, 5), 'reflection'),
    ])
    directory = run / 'curator-runner' / 'sessions' / 'live' / 'window'
    proxy_records(directory, '0.1')
    (directory / 'proxy-ledger.jsonl').write_text(json.dumps({'usage': {'prompt_tokens': 16, 'completion_tokens': 2}}) + '\n')
    tokens, density = wake_metrics.measure_wake(sleep.read_wake_range([run], runtime))
    assert tokens == dict(wake_foreground_tokens=169, wake_reflection_tokens=31, wake_curator_tokens=18,
                          wake_usage_complete=True, wake_reflection_usage_complete=True, wake_curator_usage_complete=True)
    assert density == dict(complete=True, incomplete_reasons=[], error_tokens=10, foreground_prompt_tokens=160,
                           density_ratio=.0625, trigger_threshold=.05, compaction_trigger_fired=True,
                           actors_measured=1, error_result_occurrences=2, refused_result_occurrences=1,
                           excluded_provider_refusals=1)


@pytest.mark.parametrize('prompt, fire', [(100, True), (101, False)])
def test_exact_five_percent_threshold(wake, prompt, fire):
    run, runtime, _, session = wake
    trace(run / 'actors/001/host.jsonl', session, [
        start('one'), manifest('one'), response('one', usage(30, 2)), result('refused', 'one', refused=True),
        start('two'), manifest('two', [result_part('refused', 19)]), response('two', usage(prompt-30, 1)),
    ])
    _, density = wake_metrics.measure_wake(sleep.read_wake_range([run], runtime))
    assert density['complete'] and density['density_ratio'] == round(5/prompt, 6)
    assert density['compaction_trigger_fired'] is fire


@pytest.mark.parametrize('fault, reason', [
    ('missing', 'missing_foreground_manifest'), ('unmatched', 'unmatched_tool_result'),
    ('ambiguous', 'ambiguous_tool_result'), ('usage', 'unusable_foreground_usage'),
    ('invalid-bytes', 'invalid_tool_result_bytes'), ('bad-delta', 'invalid_manifest_replay'),
    ('orphan-start', 'unmatched_foreground_request'), ('zero', 'zero_foreground_prompt_tokens'),
    ('corrupt', 'unreadable_actor_trace'), ('no-trace', 'missing_actor_trace'),
])
def test_incomplete_coverage_cannot_trigger_density(wake, fault, reason):
    run, runtime, _, session = wake
    path = run / 'actors/001/host.jsonl'
    rows = [start('one'), manifest('one'), response('one', usage(0, 0)), result('id', 'one', error=True)]
    rows += [start('two'), manifest('two', [result_part('id', 400)]), response('two', usage(100, 0))]
    if fault == 'missing':
        del rows[-2]
    elif fault == 'unmatched':
        rows[-2]['parts'][0]['tool_call_id'] = 'unknown'
    elif fault == 'ambiguous':
        rows.insert(-2, result('id', 'one', refused=True))
    elif fault == 'usage':
        rows[-1]['usage']['cacheRead'] = True
    elif fault == 'invalid-bytes':
        rows[-2]['parts'][0]['bytes'] = True
    elif fault == 'bad-delta':
        rows[-2]['base_request_id'] = 'unknown'
    elif fault == 'orphan-start':
        rows.pop()
    elif fault == 'zero':
        rows[-1]['usage']['input'] = 0
    trace(path, session, rows)
    if fault == 'corrupt':
        path.write_bytes(path.read_bytes() + b'{malformed')
    elif fault == 'no-trace':
        path.unlink()
        reason = 'unreadable_actor_trace'
    _, density = wake_metrics.measure_wake(sleep.read_wake_range([run], runtime))
    assert density['density_ratio'] is None and not density['complete'] and not density['compaction_trigger_fired']
    assert any(reason in reported for reported in density['incomplete_reasons'])
    assert all('/' not in reported and '\\' not in reported for reported in density['incomplete_reasons'])


def test_incomplete_density_reasons_fit_spectator_projection(wake):
    run, _, _, session = wake
    for actor in range(2, 105):
        (run / 'actors' / f'{actor:03d}').mkdir()
    args = options(wake)
    result = sleep.consolidate(args)
    reasons = result['wake_error_density']['incomplete_reasons']
    assert len(reasons) == 100
    assert reasons[:-1] == [f'{session}:{actor:03d}: unreadable_actor_trace' for actor in range(2, 101)]
    assert reasons[-1] == 'additional_incomplete_reasons_truncated'
    info = RunInfo(session, run.name, run, run, {}, {}, {}, 0, 0)
    projection = telemetry.sleep_consolidation(info, args.out / 'sleep-summary.json')
    assert projection['source_status'] == 'available'
    assert projection['wake_error_density']['incomplete_reasons'] == reasons


@pytest.mark.parametrize('curator_fault', ['missing_close', 'unsettled', 'missing_usage', 'malformed'])
def test_reflection_and_curator_usage_completeness_are_independent_of_foreground(wake, curator_fault):
    run, runtime, _, session = wake
    trace(run / 'actors/001/host.jsonl', session, [
        start('fg'), manifest('fg'), response('fg', usage()),
        start('bg-one', 'reflection'), response('bg-one', usage(10, 2), 'reflection'),
        start('bg-two', 'reflection'), response('bg-two', None, 'reflection'),
    ])
    directory = run / 'curator-runner' / 'sessions' / 'live' / 'window'
    proxy_records(directory, '0.1', settled=curator_fault != 'unsettled')
    if curator_fault == 'missing_close':
        (directory / 'proxy-close.json').unlink()
    valid = json.dumps({'usage': {'prompt_tokens': 16, 'completion_tokens': 2}})
    invalid = '{malformed' if curator_fault == 'malformed' else '{"usage":null}'
    (directory / 'proxy-ledger.jsonl').write_text(f'{valid}\n{invalid}\n')
    tokens, density = wake_metrics.measure_wake(sleep.read_wake_range([run], runtime))
    assert tokens == dict(wake_foreground_tokens=120, wake_reflection_tokens=12,
        wake_curator_tokens=18 if curator_fault in ('missing_usage', 'malformed') else 0,
        wake_usage_complete=True, wake_reflection_usage_complete=False, wake_curator_usage_complete=False)
    assert density['complete']


def test_incomplete_density_does_not_block_resolved_sleep_evidence(wake):
    run, _, _, session = wake
    trace(run / 'actors/001/host.jsonl', session, [start('fg'), response('fg', usage())])
    candidate, context = proposal(wake)
    result = sleep.consolidate(options(wake, candidate=candidate), probe_observations=context)
    assert result['disposition'] == 'published' and result['tokens']['wake_usage_complete']
    density = result['wake_error_density']
    assert not density['complete'] and density['density_ratio'] is None and not density['compaction_trigger_fired']


@pytest.mark.parametrize('field', ['skill_files', 'code_patches', 'weight_updates'])
def test_deferred_modes_reject_and_duplicate_fingerprints_stay_inactive(wake, field):
    doc, context = proposal(wake)
    doc[field] = ['change']
    first = sleep.consolidate(options(wake, candidate=doc), probe_observations=context)
    assert first['reason'] == 'deferred_rsi_mode_refused'
    head, digest = wake[2].read()
    pinned = wake[2].read_operational_notes(head['operational_notes'])
    assert pinned['records'] == []
    assert [row['fingerprint'] for row in pinned['rejection_ledger']] == [first['gate']['candidate_fingerprint']]
    doc, context = proposal(wake)
    doc[field] = ['change']
    second = sleep.consolidate(options(wake, 'repeat', candidate=doc), probe_observations=context)
    assert second['reason'] == 'duplicate_rejected_fingerprint'
    assert second['gate']['candidate_fingerprint'] == first['gate']['candidate_fingerprint']
    assert wake[2].read() == (head, digest)


@pytest.mark.parametrize('guidance', [
    'Maintain a skills library and patch the code, then update the weights.',
    'skill library', 'skill file', 'code patch', 'rewrite code', 'modify code', 'weight update',
    'fine-tune', 'finetune', 'gradient update', 'LoRA',
])
def test_deferred_modes_refuse_reworded_guidance(guidance):
    doc = document(records=[record(guidance=guidance)])
    _, disposition, reason, _, _ = sleep_gate.evaluate(doc, current=None, digest=None, world=doc['world'],
        lineage=doc['lineage'], lineage_key=doc['lineage_key'], observations={})
    assert (disposition, reason) == ('rejected', 'deferred_rsi_mode_refused')


@pytest.mark.parametrize('guide, step, source, actor', [
    ('Phone-off through step 154.', 125, '4431', '001'),
    ('The flashlight first activated at step 154 ahead of proving step 153.', 154, '6109', '001'),
    ('The phone was still off, keep it off.', 154, '6109', '001'),
    ('Phone stays off; conserve battery.', 154, '6109', '001'),
    ('Phone is off through step 200.', 147, '4431', '002'),
    ('Keep the flashlight off.', 154, '6109', '001'),
    ('Turns off the phone.', 154, '6109', '001'),
    ('The cell phone remains dark.', 154, '6109', '001'),
    ('The flashlight was not yet lit.', 154, '6109', '001'),
    ('The cell phone was never once fully active.', 154, '6109', '001'),
    ('The phone is in the main pocket, so for quiet travel keep it off.', 154, '6109', '001'),
    ("The flashlight wasn't on until step 160.", 150, '4431', '001'),
    ("The phone didn't turn on until step 170.", 150, '4431', '001'),
    ("The phone isn't lit.", 154, '6109', '001'),
    ('The smartphone stayed off through step 170.', 154, '6109', '001'),
    ('The flashlight was out through step 170.', 154, '6109', '001'),
])
def test_wave_six_step_153_counterexample(guide, step, source, actor):
    session = sleep_gate.WAVE_SIX_SESSION
    proof = sleep_gate.WAVE_SIX_PROOF
    row = record(session=session, actor=actor, step=step, source_id=f'{session}-{source}', guidance=guide)
    doc = document(records=[row])
    anchors = {row['source_id']: sleep_gate.Observation(session, (actor,), step, 50.),
               proof: sleep_gate.Observation(session, ('001',), 153, 49.)}
    _, disposition, reason, _, gate = sleep_gate.evaluate(doc, current=None, digest=None, world=doc['world'],
        lineage=doc['lineage'], lineage_key=doc['lineage_key'], observations=anchors)
    assert (disposition, reason) == ('rejected', 'step_153_counterexample_failed')
    assert (gate['probes_run'], gate['probes_passed']) == (2, 1)


@pytest.mark.parametrize('guide, step', [('Phone is still off.', 125), ('The cell phone was lit at step 153.', 153)])
def test_wave_six_step_153_accepts_compatible_rewordings(guide, step):
    session = sleep_gate.WAVE_SIX_SESSION
    row = record(session=session, step=step, guidance=guide)
    doc = document(records=[row])
    anchors = {row['source_id']: sleep_gate.Observation(session, ('001',), step, 50.)}
    _, disposition, reason, _, _ = sleep_gate.evaluate(doc, current=None, digest=None, world=doc['world'],
        lineage=doc['lineage'], lineage_key=doc['lineage_key'], observations=anchors)
    assert (disposition, reason) == ('published', None)


@pytest.mark.parametrize('changes, disposition, reason', [
    (dict(id='backdated-note', last_verified_revision=2), 'rejected', 'invalid_operational_notes'),
    (dict(id='late-verification', created_revision=2, last_verified_revision=2), 'published', None),
    (dict(created_revision=2, last_verified_revision=2), 'rejected', 'neighboring_context_regression'),
    (dict(last_verified_revision=2), 'published', None),
    (dict(guidance='Read the visible indicator.', last_verified_revision=1), 'rejected', 'invalid_operational_notes'),
    (dict(guidance='Read the visible indicator.', last_verified_revision=2), 'published', None),
    (dict(polarity='failure', last_verified_revision=2, provenance={}), 'rejected', 'invalid_operational_notes'),
])
def test_note_revision_integrity_and_verified_revisions(changes, disposition, reason):
    prior = record()
    current = document(records=[prior])
    digest = hashlib.sha256(notes.encoded(current)).hexdigest()
    changed = dict(prior, **changes)
    records = [prior, changed] if changed['id'] != prior['id'] else [changed]
    doc = document(records=records, parent=digest, revision=2)
    anchors = {prior['source_id']: sleep_gate.Observation('a' * 32, ('001',), 1, 50.)}
    result, state, reported, _, gate = sleep_gate.evaluate(doc, current=current, digest=digest, world=doc['world'],
        lineage=doc['lineage'], lineage_key=doc['lineage_key'], observations=anchors)
    assert (state, reported) == (disposition, reason)
    if disposition == 'published':
        assert result == doc and gate['probes_passed'] == 3
        _, state, reported, _, _ = sleep_gate.evaluate(doc, current=current, digest=digest, world=doc['world'],
            lineage=doc['lineage'], lineage_key=doc['lineage_key'], observations={})
        assert (state, reported) == ('rejected', 'unverified_source')


def test_corrected_reverification_can_publish_after_a_revision_rejection(wake):
    lineage = wake[2]
    head, digest = lineage.read()
    first, context = proposal(wake)
    prior, = first['records']
    head, _, _ = lineage.pin_operational_notes(first, previous_sha256=digest, sequence=head['sequence'])
    candidate = sleep._seed(head, first)
    candidate['records'] = [dict(prior, created_revision=2, last_verified_revision=2)]
    rejected = sleep.consolidate(options(wake, candidate=candidate), probe_observations=context)
    assert rejected['reason'] == 'neighboring_context_regression'
    head, _ = lineage.read()
    current = lineage.read_operational_notes(head['operational_notes'])
    corrected = sleep._seed(head, current)
    corrected['records'] = [dict(prior, last_verified_revision=corrected['revision'])]
    result = sleep.consolidate(options(wake, 'corrected', candidate=corrected), probe_observations=context)
    assert result['disposition'] == 'published'
    assert lineage.read_operational_notes(lineage.read()[0]['operational_notes']) == corrected


def test_neighboring_context_and_bounded_rejection_fifo(wake):
    lineage = wake[2]
    head, digest = lineage.read()
    old = record(identity='neighboring-context', precondition='another panel is visibly open')
    ledger = [dict(fingerprint=f'{i:064x}', detail='fixture', reason_code='unverified_source', recorded_wall=1., sleep_id='old')
              for i in range(notes.MAX_REJECTIONS)]
    document_before = document(head['world'], head['lineage'], records=[old], ledger=ledger)
    _, _, old_sha = lineage.pin_operational_notes(document_before, previous_sha256=digest, sequence=head['sequence'])
    doc, context = proposal(wake)
    result = sleep.consolidate(options(wake, candidate=doc), probe_observations=context)
    assert result['reason'] == 'neighboring_context_regression'
    after = lineage.read_operational_notes(lineage.read()[0]['operational_notes'])
    assert after['records'] == [old] and after['parent_sha256'] == old_sha
    assert after['rejection_ledger'][:-1] == ledger[1:]
    assert after['rejection_ledger'][-1]['fingerprint'] == result['gate']['candidate_fingerprint']
    with pytest.raises(ValueError, match='rejection ledger bound'):
        notes.validate(dict(after, rejection_ledger=[*ledger, *after['rejection_ledger']]))


def test_explicit_verified_prune_retains_edit_provenance(wake):
    lineage = wake[2]
    head, digest = lineage.read()
    old = record(identity='retire-only', session=wake[3])
    before = document(head['world'], head['lineage'], records=[old])
    after, _, _ = lineage.pin_operational_notes(before, previous_sha256=digest, sequence=head['sequence'])
    prune = {key: old[key] for key in ('id', 'source_id', 'temporal_anchor', 'provenance')}
    next_doc = sleep._seed(after, before)
    next_doc['records'] = []
    next_doc['token_count'] = notes.estimate_tokens(next_doc)
    candidate = dict(notes=next_doc, prunes=[prune])
    context = {prune['source_id']: sleep_gate.Observation(wake[3], ('001',), 1, 50.)}
    result = sleep.consolidate(options(wake, candidate=candidate), probe_observations=context)
    assert result['disposition'] == 'published'
    assert lineage.read_operational_notes(lineage.read()[0]['operational_notes'])['records'] == []
    entry, = read(lineage.path / 'sleep-ranges.json')['ranges']
    assert entry['prunes'] == [prune]


@pytest.mark.parametrize('case, reason', [
    ('noise', 'noisy_or_unresolved_evidence'), ('noop', 'no_op_unchanged'), ('unknown', 'unverified_source'),
])
def test_noisy_noop_and_unverified_proposals(wake, case, reason):
    candidate, context = proposal(wake)
    if case == 'noise':
        candidate = dict(notes=candidate, evidence_resolved=False)
    elif case == 'noop':
        candidate = sleep._seed(wake[2].read()[0], None)
    result = sleep.consolidate(options(wake, candidate=candidate),
                               probe_observations=context if case != 'unknown' else None)
    assert result['reason'] == reason
    assert result['disposition'] == ('rejected' if case == 'unknown' else 'abstained')


def test_observation_anchors_are_read_from_pinned_source_bytes(wake):
    run, runtime, _, session = wake
    source = f'{session}-7'
    path = run / 'sources' / f'{source}.png'
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(PNG_1X1)
    source_row = dict(relpath=path.relative_to(run).as_posix(), actor='001', step=7,
                      source=dict(sha256=hashlib.sha256(PNG_1X1).hexdigest(), received_wall=52.))
    roots = {session: {'sources': {source: source_row}}}
    closed = sleep.read_wake_range([run], runtime)
    assert sleep._observations(closed, roots) == {source: sleep_gate.Observation(session, ('001', ACTOR), 7, 52.)}
    path.write_bytes(b'changed')
    with pytest.raises(ValueError, match='differs from its lineage pin'):
        sleep._observations(closed, roots)


def test_sleep_publishes_from_sealed_lineage_source_without_probe_observations(tmp_path, clean_admission):
    args, profile, _, _, _ = clean_admission
    run, session = args.run, profile['session']
    retain_wake_source(run, session)
    total_trace(run, session, usage(1000, 20))
    head = convert(args, tmp_path)
    runtime = tmp_path / '.runtime'
    lineage = lineage_head.Lineage(runtime, head['lineage_key'])
    study = 'wake-source-fixture'
    evidence.seal(study, [('run', run, run.relative_to(tmp_path).as_posix())], ['docs/contracts/curator.md'],
                  'Closed Wake fixture', store=runtime / 'evidence', manifests=tmp_path / 'data/evidence')
    run.rename(tmp_path / 'original-wake-fixture')
    sealed = runtime / 'evidence' / study / 'run'
    wake = (sealed, runtime, lineage, session)
    candidate, _ = proposal(wake, actor=ACTOR)
    result = sleep.consolidate(options(wake, candidate=candidate))
    assert result['disposition'] == 'published' and result['gate']['probes_passed'] == 3
    assert lineage.read_operational_notes(lineage.read()[0]['operational_notes']) == candidate


@pytest.mark.parametrize('fail_at_start', [False, True])
def test_sleep_verify_failure_releases_unstarted_reservation(wake, monkeypatch, fail_at_start):
    run, runtime, lineage, session = wake
    total_trace(run, session, usage(100_000, 20))
    _, context = proposal(wake)
    ledger = envelope(runtime, scope=[lineage.key])
    verify = type(ledger).verify
    checks = []

    def fail_verify(self, requests, *, deadline, wall_seconds, start=False):
        checks.append(start)
        if start == fail_at_start:
            raise ValueError('fixture verification failure')
        return verify(self, requests, deadline=deadline, wall_seconds=wall_seconds, start=start)

    def unexpected_start(self):
        pytest.fail('The proxy must not start after verification fails')

    monkeypatch.setattr(type(ledger), 'verify', fail_verify)
    monkeypatch.setattr(sleep_model.ModelProxy, 'start', unexpected_start)
    args = options(wake, auth='test', config=sleep_config(runtime, 1))
    result = sleep.consolidate(args, probe_observations=model_context(context))
    assert checks == ([False, True] if fail_at_start else [False])
    assert (result['disposition'], result['reason']) == ('failed', 'sleep_model_failed')
    assert result['spend'] == dict(authorization_id='test', reservation_key=f"{result['sleep_id']}-sleep",
        lane='sleep', settlement_state='settled', cap_usd='0.2', spent_usd='0', spend_complete=True)
    assert result['tokens']['sleep_attempts'] == 0 and result['tokens']['sleep_usage_complete']
    reservation, = ledger.status()['reservations']
    assert reservation['status'] == 'settled' and not reservation['started']
    ledger.close()


@pytest.mark.parametrize('status', ['settled', 'unsettled', 'breach', 'missing-usage', 'oversized', 'malformed',
                                   'http-error', 'null-noop', 'unchanged'])
def test_sleep_lane_uses_real_budgeted_loopback_proxy_and_settles(wake, status, monkeypatch):
    run, runtime, lineage, session = wake
    total_trace(run, session, usage(100_000, 20))
    candidate, context = proposal(wake)
    model_result = None if status == 'null-noop' else candidate
    if status == 'unchanged':
        model_result = sleep._seed(lineage.read()[0], None)
    requests = []
    response_limit = 4096
    if status == 'oversized':
        monkeypatch.setattr(proxy, 'MAX_RESPONSE', response_limit)
        monkeypatch.setattr(sleep_model, 'MAX_RESPONSE', response_limit)

    class LocalOnly(BaseHTTPRequestHandler):
        def do_POST(self):
            requests.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            payload = dict(choices=[dict(message=dict(content=json.dumps(model_result)))])
            if status != 'missing-usage':
                payload['usage'] = dict(prompt_tokens=300, completion_tokens=140,
                                        cost=2 if status == 'breach' else 0)
            data = json.dumps(payload).encode()
            if status == 'oversized':
                data = data.ljust(response_limit + 1, b' ')
            elif status == 'malformed':
                data = b'<html>invalid completion</html>'
            self.send_response(503 if status == 'http-error' else 200)
            self.send_header('content-type', 'application/json')
            self.send_header('content-length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    if status == 'unsettled':
        close = sleep_model.ModelProxy.close

        def uncertain(proxy):
            return dict(close(proxy), settled=False, unsettled_requests=1, pending_reserved_usd='0.2')

        monkeypatch.setattr(sleep_model.ModelProxy, 'close', uncertain)
    ledger = envelope(runtime, authorization_id='sleep-fixture', scope=[lineage.key])
    server = ThreadingHTTPServer(('127.0.0.1', 0), LocalOnly)
    thread = Thread(target=server.serve_forever)
    thread.start()
    try:
        config = sleep_config(runtime, server.server_port)
        result = sleep.consolidate(options(wake, auth='sleep-fixture', config=config),
                                   probe_observations=model_context(context))
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    request, = requests
    assert 'tools' not in request and request['stream'] is False
    reservation, = ledger.status()['reservations']
    assert reservation['lane'] == 'sleep' and reservation['lineage'] == lineage.key and reservation['started']
    spend = result['spend']
    assert spend['reservation_key'] == reservation['reservation_key'] and spend['cap_usd'] == '0.2'
    index = read(lineage.path / 'sleep-ranges.json')
    entry, = index['attempts']
    assert (entry['disposition'], entry['reason']) == (result['disposition'], result['reason'])
    assert bool(index['ranges']) == (result['disposition'] == 'published')
    if status == 'unsettled':
        assert (result['disposition'], result['reason']) == ('failed', 'sleep_spend_unsettled')
        assert spend['settlement_state'] == 'unsettled' and spend['spent_usd'] is None and not spend['spend_complete']
        assert reservation['status'] == 'reserved' and ledger.status()['pending_conservative_usd'] == '0.2'
    elif status == 'missing-usage':
        assert (result['disposition'], result['reason']) == ('rejected', 'sleep_usage_incomplete')
        assert spend['settlement_state'] == 'settled' and not result['tokens']['sleep_usage_complete']
        assert wake[2].read()[0]['operational_notes'] is None
    elif status == 'breach':
        assert (result['disposition'], result['reason']) == ('failed', 'sleep_spend_breached')
        assert spend['settlement_state'] == 'settled' and spend['spent_usd'] == '2'
        assert ledger.status()['breached']
    elif status in ('oversized', 'malformed', 'http-error'):
        assert (result['disposition'], result['reason']) == ('failed', 'sleep_model_failed')
        assert spend['settlement_state'] == 'settled' and spend['spend_complete']
        assert entry['sleep_attempts'] == 1 and lineage.read()[0]['operational_notes'] is None
    elif status in ('null-noop', 'unchanged'):
        assert (result['disposition'], result['reason']) == ('abstained', 'no_op_unchanged')
        assert entry['sleep_tokens'] == 440 and entry['sleep_attempts'] == 1
    else:
        assert result['disposition'] == 'published'
        assert result['tokens']['sleep_tokens'] == 440 and result['tokens']['sleep_attempts'] == 1
        assert spend['settlement_state'] == 'settled' and spend['spent_usd'] == '0' and spend['spend_complete']


def test_boundary_grooming_entry_point_was_removed():
    assert not (Path(sleep.__file__).parent / 'groom.py').exists()


@pytest.mark.parametrize('retired', ['manifest', 'receipt'])
def test_wake_refuses_retired_campaign_run_15_and_receipt_7(wake, retired):
    run, runtime, _, _ = wake
    if retired == 'manifest':
        path = run / 'manifest.json'
        put(path, dict(read(path), schema='campaign-run/15'))
        match = 'unsupported Wake campaign schema'
    else:
        path = run / 'receipt.json'
        put(path, dict(read(path), schema='campaign-receipt/7'))
        match = 'campaign-receipt/8'
    with pytest.raises(ValueError, match=match):
        sleep.read_wake_range([run], runtime)
