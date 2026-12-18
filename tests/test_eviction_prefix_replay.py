"""The offline replay uses only fixtures written here."""
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from types import SimpleNamespace

import pytest
from PIL import Image

from harness.evaluation.core.sources import HostEvent
from test_evaluation_memory_screen_checks import (  # noqa: F401  (`sealed_index` is a fixture)
    BASE, SESSION, build_store, change, end_of, opid, poll, restoring, runner_files, schedule, sealed_index, sealed_poll,
    status_of,
)
from tools.memory_screen_checks import schedule_from_runner
from tools.eviction_prefix_replay import (
    ActorTrace, BillingCalibration, benchmark_frame, benchmark_wire, calibrate_billing, common_prefix, estimate_usage, first_change,
    image_projection, lossless_wire_sizes, main, projection_size, rates_for, read_runs, transition_cost,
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


def fixture_route(sealed=False):
    return dict(schema='player-host/14' if sealed else 'player-host/20', max_context_images=3, context_image_block=2,
                context_cut=dict(high_mark=6000, low_mark=2000, min_free=1),
                model=dict(contextWindow=10000, maxTokens=1000,
                           cost=dict(input=1, cacheRead=0.05, cacheWrite=1.25, output=5)))


def usage(write, read=512, uncached=3):
    return dict(cacheWrite=write, cacheRead=read, input=uncached, output=1)


def stamp(wall):
    return datetime.fromtimestamp(wall, timezone.utc).isoformat()


def write_run(run, *, sealed=False, number=1, start=BASE, wire=False, failed_eviction_retry=False):
    """One actor's trace of eight requests, the last a retry of the seventh. A current run's actor is `actor-<number>`,
    a sealed historical run's `00<number>`; each request's `computer_input` makes the operation named
    `<actor>-<request>`, and request n starts at `start + n`. Returns the operations' names, in order."""
    route = fixture_route(sealed)
    actor = f'actor-{number}'
    actor_dir = run / 'actors' / (f'{number:03d}' if sealed else actor)
    actor_dir.mkdir(parents=True)
    (run / 'route.json').write_text(json.dumps(route))
    if sealed and not (run / 'manifest.json').exists():
        (run / 'manifest.json').write_text(json.dumps(dict(schema='campaign-run/15', session=SESSION, context={},
                                                           source_commit='fixture')))
    created = []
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
             reported_cost_usd=str(cost), spent_usd=str(spent), **({'counted_cost_usd': str(cost)} if sealed else {}))

    emit('host-start', telemetry_version=14 if sealed else 20, actor_id=actor, session=SESSION, **{key: route[key] for key in (
        'schema', 'max_context_images', 'context_image_block', 'context_cut')})
    for number, (letters, omitted) in enumerate([
        ('a', ''), ('ab', ''), ('abc', ''), ('abcd', 'ab'), ('abcde', 'ab'), ('abcdef', 'abcd'),
        ('defg', 'de'), ('defg', 'de'),
    ], 1):
        request_id = f'request-{number}'
        logical = 'request-7' if number == 8 else request_id
        cut = number >= 7
        if sealed and number == 6:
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
        parts = parts_for(letters, omitted, cut=cut)
        sent = [value for value in parts if value.get('state') == 'sent']
        if wire:
            for value in sent:
                value.update(media_type='image/webp', source_sha256=value['sha256'], source_bytes=value['bytes'],
                             bytes=20, sha256=sha256(('webp ' + value['tool_call_id']).encode()).hexdigest())
        emit('request-start', request_id=request_id, purpose='player', logical_request_id=logical,
             wall_time=stamp(start + number), image_parts=len(sent), image_bytes=sum(p['bytes'] for p in sent))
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
        if failed_eviction_retry and number == 7:
            emit('response-complete', request_id=request_id, purpose='player', usage_available=False,
                 stop_reason='error', reported_cost_usd='0', spent_usd=str(spent))
        else:
            write = 56_676 if failed_eviction_retry and number == 8 else write
            response(request_id, 'player', usage(write, read=read))
        if number != 8:
            name = f'{actor}-{number}'
            created.append(name)
            emit('tool-start', request_id=request_id, tool_call_id=f'input-{number}', tool='computer_input',
                 arguments=dict(actions=[dict(type='key', key='e', modifiers=[])]))
            emit('tool-result', request_id=request_id, tool_call_id=f'input-{number}', tool='computer_input',
                 result=dict(content=[dict(type='text', text=json.dumps(dict(operation_id=name if sealed else opid(name))))],
                             isError=False))
        if not (failed_eviction_retry and number == 7):
            previous_cached = read + write
        previous, previous_id = parts, request_id
    emit('settled', spent_usd=str(spent))
    (actor_dir / 'host.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))
    return created


def write_current(run, actors=1):
    """A current run of `actors` actors, 10 seconds apart, with its session store."""
    created = [write_run(run, number=number, start=BASE + 10 * (number - 1)) for number in range(1, actors + 1)]
    build_store(run, [SimpleNamespace(actor=f'actor-{number}', created=names) for number, names in enumerate(created, 1)])
    return run


def test_exact_manifest_diff_and_eviction_coincidence(tmp_path):
    write_current(tmp_path)
    report = read_runs([tmp_path], details=True)['runs'][0]
    requests = report['actor_breakdown']['actor-1']['requests']
    assert len(requests) == 8
    opening, _, warm, eviction, append, later_eviction, cut, retry = requests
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
    assert later_eviction['event'] == 'image-eviction'
    assert cut['event'] == 'image-eviction+cut'
    assert cut['first_change']['index'] == 1
    assert cut['evicted_images'] == 1
    assert retry['retry'] and retry['first_change'] is None and retry['cut'] is None
    assert report['spend']['reported_spend_usd'] == Decimal('0.24')


def test_diverse_s02_paid_identical_retry_keeps_the_failed_attempts_eviction_cause(tmp_path):
    write_run(tmp_path, failed_eviction_retry=True)
    report = read_runs([tmp_path], details=True)['runs'][0]['actor_breakdown']['actor-1']
    failed, paid = report['requests'][-2:]
    assert failed['logical_request_id'] == paid['logical_request_id']
    assert failed['event'] == paid['event'] == 'image-eviction+cut'
    assert failed['reported_cost_usd'] == '0'
    assert paid['reported_cost_usd'] == '0.03' and paid['retry'] and paid['first_change'] is None
    assert paid['cache_write_tokens'] == 56_676
    assert report['observed']['image-eviction+cut'] == 1
    assert report['observed']['large_eviction_write_tokens'] == 56_676
    assert report['observed']['large_eviction_reported_usd'] == Decimal('0.03')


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
    write_current(tmp_path)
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


def test_orderly_stop_carries_refused_projection_and_keeps_usage(tmp_path):
    write_current(tmp_path)
    trace = tmp_path / 'actors' / 'actor-1' / 'host.jsonl'
    events = [json.loads(line) for line in trace.read_text().splitlines()]
    start = next(row for row in events if row['type'] == 'request-start' and row['request_id'] == 'request-8')
    start['logical_request_id'] = 'request-8'
    refusal = dict(type='broker-refusal', request_id='request-7', status=402, code='spend-reserve-reached')
    notice = dict(type='tail-notice', request_id='request-8', kinds=['orderly_stop'], tokens=8510)
    events[events.index(start):events.index(start)] = [refusal, notice]
    refused = next(row for row in events if row['type'] == 'response-complete' and row['request_id'] == 'request-7')
    refused.update(usage_available=False, usage=None)
    manifest = next(row for row in events if row['type'] == 'context-manifest' and row['request_id'] == 'request-8')
    manifest['parts'].append(part('user', 'text', 'finish', index=manifest['part_count']))
    manifest['part_count'] += 1
    response = next(row for row in events if row['type'] == 'response-complete' and row['request_id'] == 'request-8')
    response['usage'] = usage(1604)
    trace.write_text(''.join(json.dumps(row) + '\n' for row in events))

    report = read_runs([tmp_path], details=True)
    total = report['total']
    assert total['observed']['orderly_stop_projection_carries'] == 1
    assert total['observed']['missing_foreground_usage'] == 1
    assert total['policies']['baseline']['usage_mismatches'] == 0
    last = report['runs'][0]['actor_breakdown']['actor-1']['requests'][-1]
    assert last['cache_write_tokens'] == 1604
    assert not last['retry']

    refusal['status'] = 429
    trace.write_text(''.join(json.dumps(row) + '\n' for row in events))
    with pytest.raises(ValueError, match='request-8: missing logical projection or context estimate'):
        read_runs([tmp_path], details=False)


def test_covered_cut_resets_coordinated_stride_without_losing_uncovered_turns(tmp_path):
    write_current(tmp_path)
    policies = read_runs([tmp_path], details=False, coordinated=True)['total']['policies']
    assert policies['baseline']['mid_window_eviction_rewrites'] == 2
    candidate = policies['covered-cut-one-block']
    cut_aligned = policies['cut-aligned']
    assert candidate['mid_window_eviction_rewrites'] == 1
    assert candidate['eviction_rewrites'] == 2
    assert cut_aligned['eviction_rewrites'] == 1
    assert candidate['write_tokens_saved'] != cut_aligned['write_tokens_saved']
    assert candidate['uncovered_turns_lost'] == candidate['latest_batch_lost'] == 0
    assert candidate.get('projection_limit_failures', 0) == 0
    assert candidate.get('above_wire_bytes_watermark', 0) == 0


def test_payload_limit_and_wire_bytes_watermark_counters(tmp_path):
    write_current(tmp_path)
    trace = tmp_path / 'actors/actor-1/host.jsonl'
    events = [json.loads(line) for line in trace.read_text().splitlines()]
    starts = [row for row in events if row['type'] == 'request-start']
    # Put one request at the 85% watermark (17,825,792 B) and another above the projection limit (20 MiB - 64 KiB)
    starts[0]['payload_bytes'] = 17_825_792
    starts[1]['payload_bytes'] = (20 << 20) - (64 << 10) + 1
    for row in starts[2:]:
        row['payload_bytes'] = 1024
    trace.write_text(''.join(json.dumps(row) + '\n' for row in events))
    baseline = read_runs([tmp_path], details=False, coordinated=True)['total']['policies']['baseline']
    assert baseline['above_wire_bytes_watermark'] == 2
    assert baseline['projection_limit_failures'] == 1
    assert baseline['payload_limit_failures'] == 0


def test_wire_manifests_join_canonical_result_references_and_keep_exact_baseline(tmp_path):
    write_run(tmp_path, wire=True)
    report = read_runs([tmp_path], details=True)
    policy = report['total']['policies']['baseline']
    assert policy['usage_mismatches'] == 0 and policy['write_usd_saved'] == 0
    assert policy['mid_window_eviction_rewrites'] == 2


def test_combined_policy_reduces_the_body_estimate_without_changing_cache_rewrites(tmp_path):
    write_current(tmp_path)
    trace = tmp_path / 'actors/actor-1/host.jsonl'
    events = [json.loads(line) for line in trace.read_text().splitlines()]
    for event in events:
        if event['type'] == 'request-start':
            event['payload_bytes'] = 2048
    trace.write_text(''.join(json.dumps(row) + '\n' for row in events))
    encodings = {image(letter)['sha256']: (100, 20, sha256(('webp ' + letter).encode()).hexdigest())
                 for letter in 'abcdefg'}
    policies = read_runs([tmp_path], details=False, coordinated=True, wire_encodings=encodings)['total']['policies']
    png = policies['covered-cut-one-block']
    webp = policies['covered-cut-one-block-lossless-webp']
    assert webp['max_estimated_payload_bytes'] < png['max_estimated_payload_bytes']
    for field in ('write_usd_saved', 'omission_group_write_usd_saved', 'usd_saved', 'mid_window_eviction_rewrites'):
        assert webp[field] == png[field]


@pytest.mark.parametrize('palette', [True, False])
def test_lossless_wire_round_trip_preserves_hidden_rgb_and_reports_palette_fallback(palette):
    frame = Image.new('RGBA', (257, 1))
    frame.putdata([(i % 256, (i // 256 if not palette else 0), 123, (255 if i % 2 else 0)) for i in range(257)])
    raw = BytesIO()
    frame.save(raw, format='PNG')
    timings = defaultdict(list)
    sizes, alpha_zero = benchmark_frame(raw.getvalue(), timings)
    assert alpha_zero == 129
    assert sizes['raw_png'][0] == len(raw.getvalue())
    assert sizes['palette_png'][-1] is palette
    assert sizes['palette_or_original_png'][-1] is palette
    if palette:
        assert sizes['palette_or_original_png'][:4] == sizes['palette_png'][:4]
    else:
        assert sizes['palette_or_original_png'][:4] == sizes['raw_png'][:4]
    assert sizes == benchmark_frame(raw.getvalue(), timings)[0]
    for raw_size, base64_size, wire_size, _, _ in sizes.values():
        assert base64_size == 4 * ((raw_size + 2) // 3)
        assert wire_size > base64_size


def test_wire_benchmark_weights_sealed_bytes_by_sent_occurrences(tmp_path, monkeypatch):
    run = tmp_path / 'fixture'
    sources = run / 'sources'
    sources.mkdir(parents=True)
    path = sources / 'test.png'
    Image.new('RGBA', (1, 1), (20, 30, 40, 0)).save(path)
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    seal = tmp_path / 'fixture.sha256'
    seal.write_text(f'{digest}  sources/test.png\n')
    frame = dict(state='sent', sha256=digest, bytes=len(raw))
    start = dict(request_id='request-1', image_parts=2, image_bytes=2 * len(raw), payload_bytes=1024)
    actor = SimpleNamespace(events=[SimpleNamespace(type='request-start', fields=start)],
                            manifests={'request-1': dict(parts=[frame, frame, dict(frame, state='omitted')])})
    monkeypatch.setattr('tools.eviction_prefix_replay.read_run_traces', lambda run: ({run: actor}, None))

    report = benchmark_wire([run], tmp_path)
    baseline = report['variants']['raw_png']
    webp = report['variants']['lossless_webp']
    assert report['frames']['files'] == baseline['alpha_zero_pixel_identical'] == 1
    assert report['requests']['image_parts'] == 2
    assert baseline['projected_body_bytes'] == 1024
    assert baseline['request_base64_bytes'] == 2 * baseline['base64_bytes']
    assert webp['projected_body_bytes'] == 1024 + 2 * (webp['base64_bytes'] - baseline['base64_bytes'] + 1)
    assert path.read_bytes() == raw


def test_combined_replay_uses_runtime_codec_and_checks_the_seal(tmp_path):
    run = tmp_path / 'fixture'
    sources = run / 'sources'
    sources.mkdir(parents=True)
    path = sources / 'frame.png'
    Image.new('RGBA', (32, 32), (20, 30, 40, 0)).save(path, compress_level=0)
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    (tmp_path / 'fixture.sha256').write_text(f'{digest}  sources/frame.png\n')
    original, size, encoded_digest = lossless_wire_sizes([run], tmp_path)[digest]
    assert original == len(raw) and size < original and encoded_digest != digest
    path.write_bytes(raw[:-1])
    with pytest.raises(ValueError, match='sealed source SHA-256 differs'):
        lossless_wire_sizes([run], tmp_path)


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
        completions[index] = HostEvent('actor-1', index, 'response-complete', None, None,
                                       dict(usage_available=True, usage=response_usage))

    calibration = calibrate_billing([ActorTrace((), fixture_route(), manifests, completions)])
    assert (calibration.tokens_per_image, calibration.text_bytes_per_token,
            calibration.system_prompt_cache_floor) == (740, 4, 512)
    assert estimate_usage(observed[2], 0, 0, calibration, pure_append=True, previous_cached=570) == (750, 3, 570)
    # Removing the billed image leaves a 583-token prompt, above the 512-token system floor.
    assert estimate_usage(observed[2], -1, 0, calibration, pure_append=True, previous_cached=570) == (10, 3, 570)
    # An estimated negative conversation size still retains the system prompt on a break.
    assert estimate_usage(observed[3], -1, 0, calibration, pure_append=False, previous_cached=570) == (0, 0, 512)


# --- a recorded curator coverage schedule: current (`op_seq`) and sealed (actor and step) --------------------------

def scheduled(report, actor, request):
    return report['runs'][0]['actor_breakdown'][actor]['requests'][request]['scheduled']


def test_live_op_seq_schedule_replays_across_a_restore_between_two_polls_after_actor_turnover(tmp_path):
    run = write_current(tmp_path, actors=2)  # actor-1's requests start at BASE + 1 .., actor-2's at BASE + 11 ..
    a2, a5, b3 = (end_of('actor-1', 'actor-1-2'), end_of('actor-1', 'actor-1-5'), end_of('actor-2', 'actor-2-3'))
    restore = restoring(BASE + 16.25)  # published after actor 2 started its sixth request, before the poll that reports it
    runner_files(run, [poll(BASE + 3.5, a5), poll(BASE + 14.5, b3), poll(BASE + 18, a2, restore)], status_of(BASE + 19, a2, restore))
    recorded = schedule_from_runner(run)
    assert [(c['wall'], c['end']['actor_id'], c['end']['op_seq'], c['restore']) for c in recorded['changes']] == [
        (BASE + 3.5, 'actor-1', 5, False), (BASE + 14.5, 'actor-2', 10, False), (BASE + 16.25, 'actor-1', 2, True)]
    kept = dict(recorded, changes=recorded['changes'][:2])
    # actor 2's seventh request (turn 7, with the recorded cut) starts at BASE + 17, after the restore
    after = read_runs([run], True, recorded)
    before = read_runs([run], True, kept)
    assert after['runs'][0]['schedule'] == dict(read=3, applied=3, left_out=0)
    assert scheduled(before, 'actor-2', 6) == dict(covered_turns=3, uncovered_turns=3, projected_cut='covered', headroom_tokens=500)
    assert scheduled(after, 'actor-2', 6) == dict(covered_turns=0, uncovered_turns=6, projected_cut='uncovered-fallback',
                                                  headroom_tokens=500)
    # the requests before the restore and the other actor are unchanged: the cut at actor 1's seventh request stays covered
    assert [scheduled(before, 'actor-2', i) for i in range(5)] == [scheduled(after, 'actor-2', i) for i in range(5)]
    assert scheduled(after, 'actor-1', 6)['projected_cut'] == scheduled(before, 'actor-1', 6)['projected_cut'] == 'covered'
    observed = lambda report: report['total']['observed']
    assert observed(before)['scheduled_cut_covered'] == 2 and 'scheduled_cut_uncovered_fallback' not in observed(before)
    assert (observed(after)['scheduled_cut_covered'], observed(after)['scheduled_cut_uncovered_fallback']) == (1, 1)
    assert observed(after)['scheduled_applied_cuts_not_covered'] == 1
    # an operation or an actor the schedule names that the run does not hold is refused or left out, never guessed
    with pytest.raises(ValueError, match='exactly one run'):
        read_runs([run, run], False, recorded)
    with pytest.raises(ValueError, match='is not an actor of the run'):
        read_runs([run], False, schedule(change(BASE, 'actor-9', 1, 'x')))
    gone = schedule(dict(wall=BASE + 1, end=dict(actor_id='actor-1', op_seq=99, operation=opid('nowhere')), restore=False))
    assert read_runs([run], False, gone)['runs'][0]['schedule'] == dict(read=1, applied=0, left_out=1)


def test_sealed_schedule_replays_the_previous_row_restore_and_changes_the_projected_cut(tmp_path, sealed_index):
    run = tmp_path / 'sealed'
    created = [write_run(run, sealed=True, number=number, start=BASE + 10 * (number - 1)) for number in (1, 2)]
    assert created[0][1] == 'actor-1-2'
    end = lambda number, name, step: dict(actor=f'00{number}', step=step, operation=name, ordinal=step)
    a2, a5, b3 = end(1, 'actor-1-2', 2), end(1, 'actor-1-5', 5), end(2, 'actor-2-3', 3)
    restore = dict(version='v4', restored='v2', counted_through='v2')
    status = dict(schema='curator-runner-status/2', updated_wall=BASE + 19, covered_prefix=dict(end=a2, restore=restore))
    runner_files(run, [sealed_poll(BASE + 3.5, a5), sealed_poll(BASE + 14.5, b3), sealed_poll(BASE + 16.5, b3),
                       sealed_poll(BASE + 18, a2, restore)], status)
    recorded = schedule_from_runner(run)
    # the restore the poll at BASE + 18 first shows is timed by the row before it, at BASE + 16.5
    assert [(c['wall'], c['end']['actor'], c['end']['step'], c['restore']) for c in recorded['changes']] == [
        (BASE + 3.5, '001', 5, False), (BASE + 14.5, '002', 3, False), (BASE + 16.5, '001', 2, True)]
    after = read_runs([run], True, recorded)
    before = read_runs([run], True, dict(recorded, changes=recorded['changes'][:2]))
    assert after['runs'][0]['schedule'] == dict(read=3, applied=3, left_out=0)
    assert scheduled(before, '002', 6)['projected_cut'] == 'covered'
    assert scheduled(after, '002', 6) == dict(covered_turns=0, uncovered_turns=6, projected_cut='uncovered-fallback',
                                              headroom_tokens=500)
    assert after['total']['observed']['scheduled_applied_cuts_not_covered'] == 1
    assert before['total']['observed'].get('scheduled_applied_cuts_not_covered', 0) == 0
    # a sealed run's totals are the same with or without a schedule
    plain = read_runs([run], False)
    assert plain['total']['spend'] == after['total']['spend'] and plain['total']['policies'] == after['total']['policies']


def test_a_current_and_a_sealed_run_are_never_replayed_together_or_with_the_other_kinds_schedule(tmp_path, sealed_index, capsys):
    current = write_current(tmp_path / 'current')
    sealed = tmp_path / 'sealed'
    write_run(sealed, sealed=True)
    with pytest.raises(ValueError, match='never replayed together'):
        read_runs([current, sealed], False)
    mine = schedule(change(BASE, 'actor-1', 1, 'actor-1-1'))
    with pytest.raises(ValueError, match='current schedule; a sealed historical run takes curator-coverage-schedule/1'):
        read_runs([sealed], False, mine)
    theirs = dict(schema='curator-coverage-schedule/1', changes=[])
    with pytest.raises(ValueError, match='sealed historical schedule; a current run takes curator-coverage-schedule/2'):
        read_runs([current], False, theirs)
    # a trace of one kind is not read under the other kind's route
    (sealed / 'route.json').write_text(json.dumps(fixture_route()))
    with pytest.raises(ValueError, match='host-start and route disagree on schema'):
        read_runs([sealed], False)
    (current / 'route.json').write_text(json.dumps(fixture_route(sealed=True)))
    with pytest.raises(ValueError, match='expected player-host/20|unsupported host trace version|disagree'):
        read_runs([current], False)
    # the command takes the schedule from a file and reports a refusal as an error
    (current / 'route.json').write_text(json.dumps(fixture_route()))
    path = tmp_path / 'schedule.json'
    path.write_text(json.dumps(theirs))
    with pytest.raises(SystemExit):
        main([str(current), '--schedule', str(path)])
    assert 'sealed historical schedule' in capsys.readouterr().err


def test_wave6_1156_opening_and_applied_cut_briefings_match_provider_manifest(tmp_path):
    """Reconstruct text with the sealed producer's renderer and the original public host inputs."""
    from pathlib import Path
    import subprocess

    from harness.evaluation.core.context import replay_manifests
    from harness.historical import iter_historical_host, run_archive_entry
    from tools.evidence import default_store

    run = default_store() / 'wave6-validation-1156-admission-01' / 'run'
    if not run.is_dir():
        pytest.skip('requires local sealed #1156 evidence')
    directory = run / 'actors' / '001'
    entry = run_archive_entry(run)
    assert entry.combination.versions['host'] == 'player-host/14'
    events = tuple(iter_historical_host(directory / 'host.jsonl', directory.name, entry))
    manifests = replay_manifests(events)
    cuts = [event.fields for event in events if event.type == 'context-cut' and event.fields['outcome'] == 'cut']
    assert len(cuts) == 4

    root = Path(__file__).resolve().parents[1]
    source = json.loads((run / 'manifest.json').read_bytes())['source_commit']
    for name in ('tools/player_host/knowledge.mjs', 'tools/player_host/working-state.mjs',
                 'schemas/player-working-state.schema.json'):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(subprocess.check_output(['git', 'show', f'{source}:{name}'], cwd=root))

    # The archived renderer is used as a pure function. Its host, MCP and provider code are never loaded.
    script = """
import {readFileSync as read} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import {cutKnowledge, openingBriefing, validateKnowledge} from './tools/player_host/knowledge.mjs';
import {boardEvidence, parseWorkingState} from './tools/player_host/working-state.mjs';

const directory = process.argv[1];
const file = name => read(join(directory, name));
const data = name => JSON.parse(file(name));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const prompt = file('prompt.txt').toString();
const identify = briefing => {
  const text = prompt + '\\n\\n' + briefing.text;
  return {bytes:Buffer.byteLength(text), sha256:sha(text)};
};
const toolRecord = result => result.structuredContent
  ?? JSON.parse(result.content?.find(part => part.type === 'text')?.text ?? 'null');
const remember = (set, value, limit) => {
  set.delete(value);
  set.add(value);
  if (set.size > limit) set.delete(set.values().next().value);
};
const sources = new Set(), recentIntents = new Set(), recentReadIds = new Set(), calls = new Map();
let boundary = validateKnowledge(data('delivered-knowledge.json'));
const opening = parseWorkingState(file('working-state.json'));
const digests = {'request-1':identify(openingBriefing(boundary, {workingState:opening, evidence:boardEvidence(boundary)}))};
for (const event of file('host.jsonl').toString().trim().split('\\n').map(line => JSON.parse(line))) {
  const {type, tool_call_id, tool, result, arguments:args} = event;
  if (type === 'tool-start') calls.set(tool_call_id, args);
  if (type === 'tool-result' && result.isError !== true && tool !== 'player_handoff') {
    let record;
    try { record = toolRecord(result); } catch { record = null; }
    const start = calls.get(tool_call_id);
    if (['computer_input', 'computer_observe', 'computer_result'].includes(tool)
        && record?.schema === 'player-computer-operation/1' && record.status === 'completed' && record.source?.source_id) {
      sources.add(record.source.source_id);
    }
    if (tool === 'player_source' && record?.schema === 'player-source-read/2' && record.status === 'available') {
      sources.add(record.source_id);
    }
    if (['refused', 'rejected'].includes(record?.status) || result.history) continue;
    if (start?.intent?.trim()) remember(recentIntents, start.intent, 5);
    if (record?.schema === 'player-knowledge/5' && record.resolution !== 'history') {
      const rows = tool === 'player_knowledge_read' ? record.records : record.hits;
      for (const row of rows?.slice(0, tool === 'player_knowledge_read' ? 8 : 3).reverse() ?? []) {
        remember(recentReadIds, row.id, 8);
      }
    }
  }
  if (type === 'context-cut' && event.outcome === 'cut') {
    const knowledge = validateKnowledge(data('knowledge/' + event.knowledge_version + '.json'));
    const workingState = parseWorkingState(file('working-state-commits/v' + event.working_state_version + '.json'));
    const {briefing} = cutKnowledge(boundary, knowledge, {workingState,
      recentIntents:[...recentIntents], recentReadIds:[...recentReadIds], evidence:boardEvidence(knowledge, sources)});
    digests[event.request_id] = identify(briefing);
    boundary = knowledge;
  }
}
console.log(JSON.stringify(digests));
"""
    reconstructed = json.loads(subprocess.check_output(
        ['node', '--input-type=module', '-e', script, str(directory)], cwd=tmp_path))
    expected = {}
    for request in ('request-1', *(cut['request_id'] for cut in cuts)):
        part = manifests[request]['parts'][1]
        assert (part['role'], part['kind']) == ('user', 'text')
        expected[request] = {field: part[field] for field in ('bytes', 'sha256')}
    assert reconstructed == expected


# --- held cuts joined with the curator runner, and private briefings re-rendered from sealed artifacts -----------

def cut_row(request_id, outcome=None, *, wall, event='append-or-retry', retry=False, write=0):
    return dict(request_id=request_id, wall=wall, event=event, retry=retry, cache_write_tokens=write,
                cut=None if outcome is None else dict(outcome=outcome))


def test_held_cut_intervals_join_polls_published_versions_and_eviction_rewrites():
    from tools.eviction_prefix_replay import held_cut_intervals
    requests = [cut_row('r1', wall=10), cut_row('r2', 'held-back', wall=20),
                cut_row('r3', wall=30, event='image-eviction', write=900),
                cut_row('r3-retry', wall=31, retry=True, event='image-eviction', write=5),
                cut_row('r4', 'cut', wall=40), cut_row('r5', 'held-back', wall=50)]
    polls = [dict(ended_wall=5, covered_prefix=dict(settled_through=1, end=None)),
             dict(ended_wall=25, covered_prefix=dict(settled_through=3, end=2)),
             dict(ended_wall=38, covered_prefix=dict(settled_through=7, end=6)),
             dict(ended_wall=60, covered_prefix=dict(settled_through=9, end=8))]
    versions = [dict(version='v0', baseline=True, first_present_ended_wall=15, restore=None, coverage={}, covered_end=None),
                dict(version='v1', baseline=False, first_present_ended_wall=24, restore=None, coverage={}, covered_end=2),
                dict(version='v1', baseline=False, first_present_ended_wall=24, restore=None, coverage={}, covered_end=2),
                dict(version='v2', baseline=False, first_present_ended_wall='unknown', restore=None, coverage={}, covered_end=3)]
    closed, open_hold = held_cut_intervals(requests, polls, versions)
    assert (closed['first_request_id'], closed['closed_by'], closed['held_events'], closed['polls']) == ('r2', 'cut', 1, 2)
    assert (closed['start_wall'], closed['end_wall'], closed['settled_through']) == (20, 40, [3, 7])
    assert [v['version'] for v in closed['published_versions']] == ['v1']
    assert (closed['eviction_rewrites'], closed['eviction_rewrite_cache_write_tokens']) == (2, 905)
    assert (open_hold['first_request_id'], open_hold['closed_by'], open_hold['polls']) == ('r5', None, 0)
    assert open_hold['published_versions'] == []


#: The frozen opening notice and a cut's recorded continuity record of a synthetic `player-host/20` actor.
OPENING = 'Actor opening: replay fixture.'
CONTINUITY = dict(grants_authority=False, same_session=True, actor_id='actor-1', cut=1, reload_or_resume=False,
                  handoff=False, curator_covered_through=None, retained_op_seq=None, situation_revision=0,
                  situation_written_after_op_seq=None, plan_revision=2)


def test_private_briefing_verification_never_assumes_equality():
    from tools.eviction_prefix_replay import verify_private_briefings
    found = dict(bytes=10, sha256='a' * 64, briefing_chars=4)
    manifest = lambda **part: dict(parts=[dict(role='system', kind='text'), dict(role='user', kind='text', **part)])
    rows = verify_private_briefings(
        dict(ok=found, wrong=found, absent=found, image=found),
        dict(ok=manifest(bytes=10, sha256='a' * 64), wrong=manifest(bytes=10, sha256='b' * 64),
             image=dict(parts=[dict(role='system', kind='text'), dict(role='user', kind='image')])))
    assert {key: row['matches'] for key, row in rows.items()} == dict(ok=True, wrong=False, absent=None, image=None)


def test_private_briefing_reconstruction_matches_the_producers_and_keeps_text_private(tmp_path):
    from pathlib import Path
    import shutil
    import subprocess
    from tools.eviction_prefix_replay import reconstruct_private_briefings, verify_private_briefings
    from tools.player_working_state import empty_working_state, serialize_working_state
    root = Path(__file__).resolve().parents[1]
    if shutil.which('node') is None or not (root / 'tools' / 'player_host' / 'node_modules').is_dir():
        pytest.skip('node and the installed player-host packages are unavailable')
    knowledge = json.loads((root / 'tests' / 'fixtures' / 'empty-delivered-knowledge.json').read_text())
    state = empty_working_state()
    run = tmp_path / 'run'
    actor = run / 'actors' / 'actor-1'
    (actor / 'knowledge').mkdir(parents=True)
    (run / 'working-state-commits').mkdir()
    (actor / 'prompt.txt').write_text('Play carefully.')
    (actor / 'opening.txt').write_text(OPENING)
    (actor / 'delivered-knowledge.json').write_text(json.dumps(knowledge))
    (actor / 'knowledge' / 'v1.json').write_text(json.dumps(knowledge))
    (actor / 'working-state.json').write_bytes(serialize_working_state(state) + b'\n')
    (run / 'working-state-commits' / 'v2.json').write_text(json.dumps(dict(ordinal=2, cause='cut', state=state)))
    events = [dict(type='request-start', request_id='request-1'),
              dict(type='context-cut', request_id='request-9', outcome='cut', knowledge_version='v1',
                   working_state_revision=2, continuity=CONTINUITY)]
    (actor / 'host.jsonl').write_text(''.join(json.dumps(event) + '\n' for event in events))
    found = reconstruct_private_briefings(actor)
    assert set(found) == {'request-1', 'request-9'}
    script = ("import {openingBriefing} from './tools/player_host/knowledge.mjs';"
              "import {parseWorkingState, boardEvidence} from './tools/player_host/working-state.mjs';"
              "import {readFileSync} from 'node:fs';"
              "const k = JSON.parse(readFileSync(process.argv[1]));"
              "const w = parseWorkingState(readFileSync(process.argv[2]));"
              "console.log(JSON.stringify(openingBriefing(k, {workingState:w, evidence:boardEvidence(k)}).text));")
    text = json.loads(subprocess.check_output(['node', '--input-type=module', '-e', script, str(actor / 'delivered-knowledge.json'),
                                               str(actor / 'working-state.json')], cwd=root, text=True))
    message = f'Play carefully.\n\n{OPENING}\n\n' + text
    assert found['request-1'] == dict(bytes=len(message.encode()), sha256=sha256(message.encode()).hexdigest(),
                                      briefing_chars=len(text))
    assert 'text' not in found['request-1']
    manifests = {}
    manifests['request-1'] = dict(parts=[dict(role='system', kind='text'),
                                         dict(role='user', kind='text', bytes=found['request-1']['bytes'],
                                              sha256=found['request-1']['sha256'])])
    assert {k: v['matches'] for k, v in verify_private_briefings(found, manifests).items()} == {
        'request-1': True, 'request-9': None}


def test_private_briefings_of_a_live_host_run_match_its_provider_bound_manifests(tmp_path):
    """R1 #1445: the replay assembles `player-host/20` first user messages as the live host does (the opening notice
    on the opening, the recorded continuity block on a cut) and both digests match the provider-bound manifests."""
    from pathlib import Path
    import shutil
    import subprocess
    from harness.evaluation.core.context import replay_manifests
    from harness.evaluation.core.sources import iter_host
    from tools.eviction_prefix_replay import reconstruct_private_briefings, verify_private_briefings
    root = Path(__file__).resolve().parents[1]
    if shutil.which('node') is None or not (root / 'tools' / 'player_host' / 'node_modules').is_dir():
        pytest.skip('node and the installed player-host packages are unavailable')
    subprocess.run(['node', 'tools/player_host/test/sealed-cut-run.mjs', str(tmp_path)], cwd=root, check=True,
                   capture_output=True, timeout=120)
    actor = tmp_path / 'run' / 'actors' / 'actor-3'
    host = actor / 'host.jsonl'
    manifests = replay_manifests(tuple(iter_host(host, actor.name)))
    events = [json.loads(line) for line in host.read_text().splitlines()]
    [cut] = [event for event in events if event.get('type') == 'context-cut' and event['outcome'] == 'cut']
    found = reconstruct_private_briefings(actor)
    assert set(found) == {'request-1', cut['request_id']}
    assert {request: row['matches'] for request, row in verify_private_briefings(found, manifests).items()} == {
        'request-1': True, cut['request_id']: True}
    # The opening digest binds the frozen opening notice: changing it breaks only the opening match.
    (actor / 'opening.txt').write_text('A different opening notice.')
    changed = verify_private_briefings(reconstruct_private_briefings(actor), manifests)
    assert (changed['request-1']['matches'], changed[cut['request_id']]['matches']) == (False, True)
    # A cut whose event lacks the recorded continuity record is unverified, never guessed equal or unequal.
    del cut['continuity']
    host.write_text(''.join(json.dumps(cut if event.get('type') == 'context-cut' and event['outcome'] == 'cut'
                                       else event) + '\n' for event in events))
    stripped = reconstruct_private_briefings(actor)
    assert stripped[cut['request_id']]['unverified'] == 'cut-continuity-unrecorded'
    assert verify_private_briefings(stripped, manifests)[cut['request_id']]['matches'] is None


def _private_actor(tmp_path, *, pins=(), events=None, state=None, with_snapshot_file=True, session='s01'):
    """A sealed actor directory whose working state may carry source pins; returns (run, actor, root)."""
    from pathlib import Path
    import shutil
    import subprocess
    from tools.player_working_state import empty_working_state, serialize_working_state
    root = Path(__file__).resolve().parents[1]
    if shutil.which('node') is None or not (root / 'tools' / 'player_host' / 'node_modules').is_dir():
        pytest.skip('node and the installed player-host packages are unavailable')
    knowledge = json.loads((root / 'tests' / 'fixtures' / 'empty-delivered-knowledge.json').read_text())
    run = tmp_path / 'run'
    actor = run / 'actors' / 'actor-1'
    (actor / 'knowledge').mkdir(parents=True)
    (run / 'working-state-commits').mkdir()
    (actor / 'prompt.txt').write_text('Play carefully.')
    (actor / 'opening.txt').write_text(OPENING)
    (actor / 'delivered-knowledge.json').write_text(json.dumps(knowledge))
    if with_snapshot_file:
        (actor / 'knowledge' / 'v1.json').write_text(json.dumps(knowledge))
    if pins:
        script = ("import {item, plan} from './tools/player_host/test/plan-fixture.mjs';"
                  "import {serializeWorkingState} from './tools/player_host/working-state.mjs';"
                  "const refs = process.argv.slice(1).map(id => ({kind:'source_id', id}));"
                  "process.stdout.write(serializeWorkingState(plan([item(1, {status:'active', ready_when:null, refs,"
                  " progress:{decisions:0, rewrites:0, cuts:0}})])));")
        (actor / 'working-state.json').write_bytes(subprocess.check_output(
            ['node', '--input-type=module', '-e', script, *pins], cwd=root) + b'\n')
    else:
        (actor / 'working-state.json').write_bytes(serialize_working_state(state or empty_working_state()) + b'\n')
    (run / 'working-state-commits' / 'v2.json').write_text(
        json.dumps(dict(ordinal=2, cause='cut', state=empty_working_state())))
    events = events or [dict(type='host-start', session=session), dict(type='request-start', request_id='request-1')]
    (actor / 'host.jsonl').write_text(''.join(json.dumps(event) + '\n' for event in events))
    return run, actor, root


def test_private_briefing_cut_to_the_opening_snapshot_works_from_a_relative_path(tmp_path, monkeypatch):
    from pathlib import Path
    from tools.eviction_prefix_replay import reconstruct_private_briefings
    events = [dict(type='host-start', session='s01'), dict(type='request-start', request_id='request-1'),
              dict(type='context-cut', request_id='request-9', outcome='cut', knowledge_version=None,
                   working_state_revision=2, continuity=CONTINUITY)]
    run, actor, _ = _private_actor(tmp_path, events=events, with_snapshot_file=False)
    monkeypatch.chdir(tmp_path)
    found = reconstruct_private_briefings(Path('run/actors/actor-1'))
    assert set(found) == {'request-1', 'request-9'}
    assert all(row.get('unverified') is None for row in found.values())


def test_private_briefing_classifies_carried_source_pins_like_the_host(tmp_path):
    from tools.eviction_prefix_replay import reconstruct_private_briefings, verify_private_briefings
    session = 'a' * 32
    pin = f'{session}-7'
    plain = reconstruct_private_briefings(_private_actor(tmp_path / 'plain', pins=[pin], session=session)[1])
    run, actor, _ = _private_actor(tmp_path / 'sourced', pins=[pin], session=session)
    (run / 'sources').mkdir()
    (run / 'sources' / f'{pin}.png').write_bytes(b'\x89PNG')
    sourced = reconstruct_private_briefings(actor)
    # An issued-in-this-session pin with its frozen frame is retrievable; without the frame it is not.
    assert sourced['request-1']['sha256'] != plain['request-1']['sha256']
    # A predecessor's pin whose indexed bytes cannot be read here cannot be verified, never silently mismatched.
    foreign = f"{'b' * 32}-3"
    run, actor, _ = _private_actor(tmp_path / 'foreign', pins=[foreign], session=session)
    (run / 'source-index.json').write_text(json.dumps(dict(
        schema='player-source-index/2', roots=dict(r=dict(path='.runtime/gone', session_id='b' * 32)),
        sources={foreign: dict(root='r', relpath='frames/3.png', source=dict(sha256='0' * 64))})))
    found = reconstruct_private_briefings(actor)
    assert found['request-1']['unverified'] == 'carried-source-pin-unreadable'
    manifests = dict(found and {'request-1': dict(parts=[dict(role='system', kind='text'), dict(
        role='user', kind='text', bytes=found['request-1']['bytes'], sha256=found['request-1']['sha256'])])})
    assert verify_private_briefings(found, manifests)['request-1']['matches'] is None


def test_private_briefing_errors_never_carry_artifact_text(tmp_path):
    from tools.eviction_prefix_replay import reconstruct_private_briefings
    sentinel = 'SECRET-SENTINEL-4471'
    events = [dict(type='host-start', session='s01'), dict(type='request-start', request_id='request-1'),
              dict(type='context-cut', request_id='request-9', outcome='cut', knowledge_version=None,
                   working_state_revision=2, continuity=CONTINUITY)]
    run, actor, _ = _private_actor(tmp_path, events=events)
    (run / 'working-state-commits' / 'v2.json').write_text('{"state": "' + sentinel + '" ')
    with pytest.raises(ValueError) as error:
        reconstruct_private_briefings(actor)
    assert sentinel not in str(error.value)
    assert 'working-state-commit' in str(error.value)
    (actor / 'prompt.txt').unlink()
    (actor / 'working-state.json').write_text(sentinel)
    with pytest.raises(ValueError) as error:
        reconstruct_private_briefings(actor)
    assert sentinel not in str(error.value)


def test_held_cut_intervals_keep_the_open_tail_and_use_cut_event_walls():
    from tools.eviction_prefix_replay import held_cut_intervals
    requests = [dict(cut_row('r1', 'held-back', wall=20), cut_wall=18),
                cut_row('r2', wall=30), cut_row('r3', wall=40, event='image-eviction', write=700)]
    polls = [dict(ended_wall=19, covered_prefix=dict(settled_through=2, end=5)),
             dict(ended_wall=39, covered_prefix=dict(settled_through=6, end=9)),
             dict(ended_wall=17, covered_prefix=dict(settled_through=1))]
    versions = [dict(version='v1', baseline=False, first_present_ended_wall=35, restore=None,
                     coverage=dict(last_step=4), covered_end=3)]
    [span] = held_cut_intervals(requests, polls, versions)
    assert (span['closed_by'], span['last_held_request_id'], span['start_wall'], span['end_wall']) == (None, 'r1', 18, 40)
    assert (span['polls'], span['settled_through'], span['covered_prefix_end']) == (2, [2, 6], 9)
    assert (span['eviction_rewrites'], span['eviction_rewrite_cache_write_tokens']) == (1, 700)
    assert span['published_versions'] == [dict(version='v1', first_present_ended_wall=35, restore=False,
                                               coverage=dict(last_step=4), covered_end=3)]
    assert span['runner_join_status'] == 'complete'


def test_malformed_runner_rows_leave_the_base_replay_intact(tmp_path):
    from tools.eviction_prefix_replay import held_cut_intervals, read_runner_rows
    directory = tmp_path / 'curator-runner'
    directory.mkdir()
    (directory / 'polls.jsonl').write_text(
        '{"schema": "curator-runner-poll/4", "ended_wall": 24, "covered_prefix": {"settled_through": 5, "end": 4}}\n'
        '{"schema": "curator-runner-poll/4", "ended_wall": 25}\n{not json\n[1]\n'
        '{"schema": "curator-runner-poll/4", "ended_wall": 26, "covered_prefix": {}}\n'
        '{"schema": "curator-runner-poll/4", "ended_wall": 27, "covered_prefix": {"settled_through": 7}}\n'
        '{"half')
    (directory / 'versions.jsonl').write_text(
        '{"baseline": false, "first_present_ended_wall": 25}\n'
        '{"version": [], "baseline": false, "first_present_ended_wall": 25, "coverage": {}, "covered_end": 1}\n'
        '{"version": "v1", "baseline": false, "first_present_ended_wall": 26}\n'
        '{"version": "v2", "baseline": false, "first_present_ended_wall": 27, "coverage": {}, "covered_end": 4}\n')
    polls, polls_complete = read_runner_rows(tmp_path, 'polls.jsonl')
    versions, versions_complete = read_runner_rows(tmp_path, 'versions.jsonl')
    assert [row['ended_wall'] for row in polls] == [24, 25, 26, 27] and not polls_complete and versions_complete
    # A file with only an unterminated truncated line is partial, not complete.
    (directory / 'truncated.jsonl').write_text('{"schema": "curator-runner-poll/4", "ended_wall": 25')
    assert read_runner_rows(tmp_path, 'truncated.jsonl') == ([], False)
    requests = [cut_row('r1', 'held-back', wall=20), cut_row('r2', 'cut', wall=30)]
    [span] = held_cut_intervals(requests, polls, versions, runner_complete=polls_complete and versions_complete)
    assert (span['polls'], span['settled_through'], span['covered_prefix_end'], span['runner_join_status']) == (
        1, [5, 5], 4, 'partial')
    assert [row['version'] for row in span['published_versions']] == ['v2']


def test_private_briefing_source_index_corruption_and_non_png_rejection(tmp_path):
    import hashlib  # noqa: PLC0415
    from tools.eviction_prefix_replay import reconstruct_private_briefings, verify_private_briefings
    session = 'a' * 32
    foreign_id = f"{'b' * 32}-7"
    # 1. Corrupt source-index.json must mark inherited foreign pin unverified (matches: null).
    run, actor, _ = _private_actor(tmp_path / 'corrupt', pins=[foreign_id], session=session)
    (run / 'source-index.json').write_text('{bad json')
    corrupt_rows = verify_private_briefings(reconstruct_private_briefings(actor), {})
    assert corrupt_rows['request-1']['unverified'] == 'carried-source-index-unreadable'
    assert corrupt_rows['request-1']['matches'] is None

    # 2. Non-PNG bytes with matching SHA-256 must be rejected just like host run.mjs, unlike valid PNG bytes.
    def _case(name, payload):
        work = tmp_path / name
        img_dir = work / '.runtime' / 'fake-origin' / 'sources'
        img_dir.mkdir(parents=True)
        (img_dir / f'{foreign_id}.png').write_bytes(payload)
        import subprocess  # noqa: PLC0415
        run_dir, actor_dir, root = _private_actor(work / 'run', pins=[foreign_id], session=session)
        snap_script = (
            "import {fact} from './tools/player_host/test/host-scenario.mjs';"
            "import {knowledge} from './tools/player_host/test/delivery-scenario.mjs';"
            "const k = {...knowledge('v1'), articles:[], facts:["
            "fact('f-foreign', {scope:{game:'example', world:null}, branch_relation:'inherited',"
            " citation_source_ids:[process.argv[1]]})]};"
            "process.stdout.write(JSON.stringify(k));"
        )
        (actor_dir / 'delivered-knowledge.json').write_bytes(subprocess.check_output(
            ['node', '--input-type=module', '-e', snap_script, foreign_id], cwd=root))
        (run_dir / 'source-index.json').write_text(json.dumps(dict(
            schema='player-source-index/2',
            roots=dict(r0=dict(path='.runtime/fake-origin', session_id='b' * 32)),
            sources={foreign_id: dict(root='r0', relpath=f'sources/{foreign_id}.png',
                                      source=dict(sha256=hashlib.sha256(payload).hexdigest()))})))
        return work, actor_dir

    valid_png = b'\x89PNG\r\n\x1a\n' + b'\x00' * 16
    non_png = b'NOTAPNG!' + b'\x00' * 16
    w1, a1 = _case('valid_png', valid_png)
    w2, a2 = _case('non_png', non_png)
    w3, a3 = _case('bad_digest', valid_png)
    (w3 / '.runtime/fake-origin/sources' / f'{foreign_id}.png').write_bytes(valid_png + b'\x01')
    r_valid = reconstruct_private_briefings(a1, project_root=w1)['request-1']
    r_non_png = reconstruct_private_briefings(a2, project_root=w2)['request-1']
    r_bad_digest = reconstruct_private_briefings(a3, project_root=w3)['request-1']
    assert 'unverified' not in r_valid and 'unverified' not in r_non_png and 'unverified' not in r_bad_digest
    assert r_valid['sha256'] != r_non_png['sha256']
    assert r_non_png['sha256'] == r_bad_digest['sha256']
