"""The offline replay uses only fixtures written here."""
from decimal import Decimal
from hashlib import sha256
import json

import pytest

from harness.evaluation.core.sources import HostEvent
from tools.eviction_prefix_replay import (
    ActorTrace, BillingCalibration, calibrate_billing, common_prefix, estimate_usage, first_change,
    image_projection, main, projection_size, rates_for, read_runs, transition_cost,
)


def part(role, kind, text, **fields):
    raw = text.encode()
    return dict(role=role, kind=kind, bytes=len(raw), sha256=sha256(raw).hexdigest(), **fields)


def image(letter, omitted=False):
    return dict(role='tool' if omitted else 'user', kind='image', bytes=100, state='omitted' if omitted else 'sent',
                tool_call_id=letter, image_index=0, sha256=sha256(letter.encode()).hexdigest())


def parts_for(letters, omitted='', cut=False):
    parts = [part('system', 'text', 'system'), part('user', 'text', 'cut' if cut else 'opening')]
    for letter in letters:
        pictured = image(letter, letter in omitted)
        body = 'frame'
        if letter in omitted:
            body += ('\nHistorical pixels omitted from this request by frozen image policy; '
                     f'toolCallId={letter}; image_index=0; SHA256={pictured["sha256"]}. '
                     'Pixels were not reread; this marker grants no authority or source-read proof.')
        parts.extend([
            part('assistant', 'tool_call', 'show frame', tool_call_id=letter, tool='frame'),
            part('tool', 'tool_result_text', body, tool_call_id=letter, tool='frame'),
        ])
        if letter not in omitted:
            parts.append(part('user', 'text', 'Attached image(s) from tool result:'))
        parts.append(pictured)
    return parts


def fixture_route():
    return dict(schema='player-host/14', max_context_images=3, context_image_block=2,
                context_cut=dict(high_mark=6000, low_mark=2000, min_free=1),
                model=dict(contextWindow=10000, maxTokens=1000,
                           cost=dict(input=1, cacheRead=0.05, cacheWrite=1.25, output=5)))


def usage(write, read=512, uncached=3):
    return dict(cacheWrite=write, cacheRead=read, input=uncached, output=1)


def write_run(run):
    route = fixture_route()
    actor_dir = run / 'actors' / '001'
    actor_dir.mkdir(parents=True)
    (run / 'route.json').write_text(json.dumps(route))
    rows = []
    previous = []
    previous_id = None
    previous_cached = None
    spent = Decimal(0)

    def emit(kind, **row):
        rows.append(dict(type=kind, **row))

    def response(request_id, purpose, tokens):
        nonlocal spent
        cost = Decimal('0.03') if purpose == 'player' else Decimal('0.05')
        spent += cost
        emit('response-complete', request_id=request_id, purpose=purpose, usage_available=True, usage=tokens,
             reported_cost_usd=str(cost), counted_cost_usd=str(cost), spent_usd=str(spent))

    emit('host-start', telemetry_version=14, **{key: route[key] for key in (
        'schema', 'max_context_images', 'context_image_block', 'context_cut')})
    for number, (letters, omitted) in enumerate([
        ('a', ''), ('ab', ''), ('abc', ''), ('abcd', 'ab'), ('abcde', 'ab'), ('abcdef', 'abcd'),
        ('defg', 'de'), ('defg', 'de'),
    ], 1):
        request_id = f'request-{number}'
        logical = 'request-7' if number == 8 else request_id
        cut = number >= 7
        if number == 6:
            emit('request-start', request_id='reflection-1', purpose='reflection')
            response('reflection-1', 'reflection', usage(300))
            emit('working-state-commit', cause='reflection', request_id=request_id)
        if number == 7:
            emit('context-cut', request_id=request_id, outcome='cut', triggers=['high_mark'], briefing_tokens=30,
                 uncovered_turns=0)
        if number != 8:
            frame = image(letters[-1])
            emit('tool-result', request_id=previous_id, tool_call_id=letters[-1], result=dict(content=[
                {'type': 'text', 'text': 'frame'},
                {'type': 'image_reference', **{key: frame[key] for key in ('bytes', 'image_index', 'sha256')}},
            ]))
            preview = [{key: image(letter)[key] for key in ('tool_call_id', 'image_index', 'sha256')}
                       for letter in omitted]
            emit('context-image-projection', request_id=request_id, input_images=len(letters), protected_images=1,
                 retained_images=len(letters) - len(omitted), omitted_images=len(omitted), blocked=False, omissions=preview)
            emit('context-estimate', request_id=request_id, tokens=8500, heuristic_tokens=8500, usage_tokens=0)
        emit('request-start', request_id=request_id, purpose='player', logical_request_id=logical)
        parts = parts_for(letters, omitted, cut=cut)
        # Freeze the delta fixture independently of the replay's prefix-diff function.
        reuse = 0
        for old, new in zip(previous, parts):
            if old != new:
                break
            reuse += 1
        indexes = [i for i, value in enumerate(parts) if value.get('state') == 'omitted']
        old_indexes = [i for i, value in enumerate(previous) if value.get('state') == 'omitted']
        emit('context-manifest', request_id=request_id, base_request_id=previous_id, reused_prefix_parts=reuse,
             part_count=len(parts), parts=[dict(value, index=i) for i, value in enumerate(parts) if i >= reuse],
             **({'omitted_image_indexes': indexes} if indexes != old_indexes else {}))
        read = previous_cached if previous_id is not None and reuse == len(previous) else 512
        write = 20_000 if number in (4, 6, 7) else 1000
        if number == 8:
            write = 0
        response(request_id, 'player', usage(write, read=read))
        previous_cached = read + write
        previous, previous_id = parts, request_id
    emit('settled', spent_usd=str(spent))
    (actor_dir / 'host.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))


def test_exact_manifest_diff_and_eviction_coincidence(tmp_path):
    write_run(tmp_path)
    report = read_runs([tmp_path], details=True)['runs'][0]
    requests = report['actor_breakdown']['001']['requests']
    assert len(requests) == 8
    opening, _, warm, eviction, append, reflection, cut, retry = requests
    assert opening['first_change'] is None
    assert warm['reused_prefix_parts'] == warm['previous_part_count']
    assert eviction['event'] == 'image-eviction'
    assert eviction['first_change']['index'] == 3
    assert eviction['first_change']['before']['role'] == 'tool'
    assert eviction['first_change']['after']['kind'] == 'tool_result_text'
    assert eviction['first_change']['byte_delta'] == 248
    assert eviction['first_change']['sent_image_delta'] == 0
    assert (eviction['evicted_images'], eviction['evicted_image_bytes']) == (2, 200)
    assert eviction['warm_reference_request_id'] == 'request-3'
    assert eviction['excess_fresh_tokens_vs_warm'] == 19_000
    assert append['first_change'] is None
    assert reflection['event'] == 'image-eviction+reflection'
    assert reflection['reflection_activity'] == ['reflection-1']
    assert reflection['reflection_commits'] == ['request-6']
    assert cut['event'] == 'image-eviction+cut'
    assert cut['first_change']['index'] == 1
    assert cut['evicted_images'] == 1
    assert retry['retry'] and retry['first_change'] is None and retry['cut'] is None
    assert report['spend']['player_plus_reflection'] == Decimal('0.29')


def test_charge_uses_the_recorded_endpoint_and_warm_reference():
    route = fixture_route()
    route['endpoint_costs'] = {'openai': route['model']['cost'] | {'cacheWrite': 1.5},
                               'azure': route['model']['cost']}
    rates = rates_for(route, {'reported_provider': 'OpenAI'})
    result = transition_cost(usage(1000, uncached=100), rates, ('request-2', usage(200, uncached=20)))
    assert result['fresh_prompt_tokens'] == 1100
    assert result['excess_fresh_tokens_vs_warm'] == 880
    assert result['cache_write_usd'] == Decimal('0.0015')
    assert result['fresh_input_premium_usd'] == Decimal('0.001545')
    assert result['excess_premium_vs_warm_usd'] == Decimal('0.001236')


def test_candidate_replay_and_hard_limit(tmp_path, capsys):
    write_run(tmp_path)
    assert main([str(tmp_path)]) == 0
    output = json.loads(capsys.readouterr().out)
    policies = output['total']['policies']
    baseline = policies['baseline']
    assert baseline['eviction_rewrites'] == 3
    assert baseline['usage_mismatches'] == 0
    assert baseline['write_tokens_saved'] == 0
    assert Decimal(baseline['usd_saved']) == 0
    calibration, = output['billing_calibrations']
    assert calibration['system_prompt_cache_floor'] == 512
    assert calibration['append_samples_matching_cache'] == calibration['append_samples'] == 4
    assert baseline['hard_limit_failures'] == 0
    assert policies['larger-stride']['min_after_omission'] == 1
    assert policies['cut-aligned']['over_recorded_peak'] > 0
    assert policies['cut-aligned']['hard_limit_failures'] > 0
    assert policies['head-pinned']['recent_window_missing'] == 0
    assert all(policy['latest_batch_lost'] == 0 for policy in policies.values())


def test_projection_batch_protection_and_part_truncation():
    assert image_projection(40, 4, 39, 39) == (range(36), False)
    assert image_projection(42, 40, 39, 20) == (range(0), True)
    assert image_projection(40, 1, 39, 20, pin=5) == (range(5, 25), False)
    with pytest.raises(ValueError, match='invalid image projection bounds'):
        image_projection(40, 1, 39, 20, pin=-1)
    before = [part('user', 'text', 'one'), image('b')]
    changed = first_change(before, before[:1])
    assert changed == dict(index=1, before=before[1], after=None, byte_delta=-100, sent_image_delta=-1)


def test_multiblock_eviction_preserves_system_cache_and_candidate_append_reuse():
    system = part('system', 'text', 'system')
    previous = [system, image('a'), image('b'), image('c')]
    observed = [system, image('a'), image('b', True), image('c', True), image('d')]
    earlier_break = [system, image('a', True), image('b', True), image('c'), image('d')]
    append = [*previous, image('d')]
    assert common_prefix(previous, observed) == 2
    assert common_prefix(previous, earlier_break) == 1
    assert common_prefix(previous, append) == len(previous)

    actual = usage(777, read=7223)
    calibration = BillingCalibration(Decimal(740), Decimal(4), 7223, 1, 1, 1, 1, 2, 2)
    observed_images, _ = projection_size(observed)
    for candidate, expected in [(earlier_break, (777, 3, 7223)), (append, (740, 3, 8740))]:
        candidate_images, _ = projection_size(candidate)
        assert estimate_usage(
            actual, candidate_images - observed_images, 0, calibration,
            pure_append=common_prefix(previous, candidate) == len(previous),
            previous_cached=8740,
        ) == expected


def test_billing_calibrates_from_text_and_image_appends():
    system = part('system', 'text', 'system')
    opening = [system]
    text_append = [*opening, part('user', 'text', 'x' * 80)]
    image_append = [*text_append, part('user', 'text', 'x' * 40), image('a')]
    after_break = [system, part('user', 'text', 'cut')]
    manifests, completions = {}, {}
    observed = [usage(550, read=0), usage(20, read=550), usage(750, read=570), usage(100)]
    for index, (parts, prefix, response_usage) in enumerate(zip(
        (opening, text_append, image_append, after_break), (0, 1, 2, 1), observed,
    )):
        manifests[index] = dict(parts=parts, reused_prefix_parts=prefix, part_count=len(parts))
        completions[index] = HostEvent('001', index, 'response-complete', None, None,
                                       dict(usage_available=True, usage=response_usage))

    calibration = calibrate_billing([ActorTrace((), fixture_route(), manifests, completions)])
    assert (calibration.tokens_per_image, calibration.text_bytes_per_token,
            calibration.system_prompt_cache_floor) == (740, 4, 512)
    assert estimate_usage(observed[2], 0, 0, calibration, pure_append=True, previous_cached=570) == (750, 3, 570)
    # Removing the billed image leaves a 583-token prompt, above the 512-token system floor.
    assert estimate_usage(observed[2], -1, 0, calibration, pure_append=True, previous_cached=570) == (10, 3, 570)
    # An estimated negative conversation size still retains the system prompt on a break.
    assert estimate_usage(observed[3], -1, 0, calibration, pure_append=False, previous_cached=570) == (0, 0, 512)
