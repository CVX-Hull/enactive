"""The offline replay uses only fixtures written here."""
from decimal import Decimal
from hashlib import sha256
import json

from tools.eviction_prefix_replay import (
    estimate_usage, first_change, image_projection, main, rates_for, read_run, transition_cost,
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
        response(request_id, 'player', usage(20_000 if number in (4, 6, 7) else 1000))
        previous, previous_id = parts, request_id
    emit('settled', spent_usd=str(spent))
    (actor_dir / 'host.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))


def test_exact_manifest_diff_and_eviction_coincidence(tmp_path):
    write_run(tmp_path)
    report, _ = read_run(tmp_path, details=True)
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
    assert baseline['write_tokens_saved'] == 0
    assert Decimal(baseline['usd_saved']) == 0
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
    before = [part('user', 'text', 'one'), image('b')]
    changed = first_change(before, before[:1])
    assert changed == dict(index=1, before=before[1], after=None, byte_delta=-100, sent_image_delta=-1)


def test_estimate_adjusts_size_and_cached_frontier_separately():
    opening = part('user', 'text', 'prefix')
    sent = image('a')
    hidden = image('a', omitted=True)
    observed, candidate = [opening, hidden], [opening, sent]
    # 4,800 / 3.5 rounds to 1,371. Extending the cached frontier places those
    # estimated additional tokens on cache read. Omitting a second old sent
    # frame leaves the total size unchanged and therefore lowers writes.
    actual = usage(2000)
    assert estimate_usage(actual, observed, 1, candidate, 2) == (2000, 3, 1883)
    assert estimate_usage(actual, [*observed, image('b')], 1, [*candidate, image('b', True)], 2) == (629, 3, 1883)
