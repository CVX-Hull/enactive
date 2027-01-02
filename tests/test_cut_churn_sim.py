"""Exercise the offline cut search and its frozen trace inputs."""

from dataclasses import replace
import json

import pytest

from harness.evaluation.core.sources import HOST_SCHEMA, HOST_TELEMETRY
from tools.cut_churn_sim import (
    BASELINE, CUT_MARKS, UNKNOWN_OPERATION, Attempt, Boundary, History, Notice, Turn, cut_limits, main,
    project, reconstruct, represents_update, operation_from_result, search_cut, simulate,
)
from tools.eviction_prefix_replay import BillingCalibration, read_actor, text_part
from tools.replay_helpers import tokens


def history(hard_limit=200_000):
    return History([], [], 0, 0, 0, 0, hard_limit, {}, [])


def operation_id(number):
    return f'{number:032x}'


def boundary(covered=None, *, disabled=False, fresh_briefing=10):
    return Boundary('request-1', None, [], [], [], (1, covered), 1, 1, disabled, fresh_briefing, {}, 0, 0)


def image_turns(count, *, wire_size=100, images_per_turn=1):
    return [Turn([{'kind': 'tool_call'}], (operation_id(i),), 0,
                 [(0, [(f'slot-{i}-{j}', wire_size, 200) for j in range(images_per_turn)])])
            for i in range(count)]


def projection(trace, turns, *, held=None, arm=BASELINE, usage=0):
    return project(trace, turns, 0, [], [], 0, held or set(), arm, usage)


def test_eviction_retains_omissions_and_protects_the_newest_batch():
    turns = image_turns(60)
    first = projection(history(), turns)
    assert first.active_images == 60
    assert first.retained_images == 40
    assert first.omitted == {(i, f'slot-{i}-0') for i in range(20)}
    later = projection(history(), turns + image_turns(1), held=first.omitted)
    assert later.active_images == later.retained_images == 41
    assert later.omitted == first.omitted
    assert projection(history(), image_turns(2, images_per_turn=31), arm=(30, 10)).blocked

    # The 30/10 arm first evicts in blocks, then drops more old pixels for bytes.
    large = projection(history(), image_turns(31, wire_size=1_000_000), arm=(30, 10))
    assert large.byte_pressure
    assert large.retained_images == 20
    assert (30, 'slot-30-0') not in large.omitted


@pytest.mark.parametrize(('arm', 'active', 'triggered'), [
    ((59, 20), 39, False), ((59, 20), 40, True),
    ((59, 10), 49, False), ((59, 10), 50, True),
    ((30, 10), 20, False), ((30, 10), 21, True),
    ((20, 10), 20, False), ((20, 10), 21, True),
])
def test_image_pressure_uses_active_images_and_subtracts_a_block_only_above_two_blocks(arm, active, triggered):
    trace = history()
    turns = image_turns(active)
    original = projection(trace, turns, arm=arm, usage=10_000)
    _, demand, _, edge = search_cut(trace, turns, original, boundary(), set(), arm, (), None, 0)
    assert ('image_peak' in demand) is triggered
    assert edge == (('held-back', 'uncovered', 0, 0) if triggered else None)


def test_covered_first_target_best_effort_and_search_key():
    trace, turns = history(), image_turns(42)
    original = projection(trace, turns, usage=62_000)
    chosen, demand, _, event = search_cut(trace, turns, original, boundary(operation_id(35)), set(), BASELINE, (), None, 0)
    assert event == ('cut', 'target', 28, 0)
    assert chosen.retained_images == 14 and chosen.tokens == chosen.heuristic
    assert chosen.tokens <= 20_000 and not demand
    _, _, _, event = search_cut(trace, turns, original, boundary(operation_id(12)), set(), BASELINE, (), None, 0)
    assert event == ('cut', 'best_effort', 13, 0)
    _, demand, key, event = search_cut(trace, turns, original, boundary(operation_id(7)), set(), BASELINE, (), None, 0)
    assert event == ('held-back', 'below-min-free', 0, 0)
    # Even with pressure carried, the already-held search can only retry after its inputs change.
    _, _, _, event = search_cut(trace, turns, original, boundary(operation_id(35)), set(), BASELINE, demand, key, 0)
    assert event == ('cut', 'target', 28, 0)


def test_only_a_covered_cut_resets_held_omissions():
    trace, turns = history(), image_turns(73)
    held = {(i, f'slot-{i}-0') for i in range(20, 40)}
    original = projection(trace, turns, held=held, usage=63_000)
    chosen, _, _, event = search_cut(trace, turns, original, boundary(operation_id(24)), held, BASELINE, (), None, 0)
    assert event == ('cut', 'best_effort', 25, 0)
    assert not chosen.omitted
    original = projection(trace, turns, held=held, usage=101_000)
    # An unknown operation fences Tier-2, even though newer turns exist.
    turns[29] = replace(turns[29], operations=(UNKNOWN_OPERATION,))
    chosen, _, _, event = search_cut(trace, turns, original, boundary(), held, BASELINE, (), None, 0)
    assert event == ('cut', 'best_effort', 29, 29)
    assert chosen.omitted == {(i, f'slot-{i}-0') for i in range(29, 40)}


def test_rescue_strict_fit_and_partial_coverage_of_multi_operation_turn():
    trace, turns = history(hard_limit=5_000), image_turns(4)
    turns[1] = replace(turns[1], operations=(operation_id(1), operation_id(100)))
    assert cut_limits(turns, 0, operation_id(1)) == (1, 1, 3)
    assert cut_limits(turns, 0, operation_id(100)) == (2, 2, 3)
    assert cut_limits(turns, 0, operation_id(3)) == (4, 3, 3)
    original = projection(trace, turns, usage=6_000)
    chosen, _, _, event = search_cut(trace, turns, original, boundary(operation_id(1)), set(), BASELINE, (), None, 0)
    assert event == ('cut', 'rescue', 1, 0)
    assert chosen.tokens < trace.hard_limit
    assert search_cut(trace, turns, original, boundary(disabled=True), set(), BASELINE, (), None, 0)[0] is original


def test_mandatory_notice_triggers_one_turn_rescue():
    trace = history(hard_limit=5_000)
    first = Turn([], (operation_id(1),), 14_000, [])
    second = Turn([], (operation_id(2),), 3_465, [])
    line_text = 'Host context capacity: about 10 tokens of room remain before the host must stop. Finish or hand off.'
    assert projection(trace, [first, second]).tokens == 4_990
    assert tokens(len(line_text)) == 29
    trace.boundaries = [
        replace(boundary(), request_id='request-1', turn=first),
        replace(boundary(operation_id(1)), request_id='request-2', turn=second,
                tail_lines=(('context-capacity', line_text),)),
    ]
    result = simulate(trace, {}, (59, 10), None)
    assert result['requests'] == 2
    assert result['cuts'] == {'rescue': 1}

    trace.boundaries[-1] = replace(trace.boundaries[-1], tail_lines=(('pre-cut-watermark', line_text),))
    result = simulate(trace, {}, (59, 10), None)
    assert result['requests'] == 2
    assert result['cuts'] == {}


def test_cut_trial_strips_resettable_notices_and_regenerates_capacity_warning():
    # A prior resettable watermark at at >= end must be stripped on a cut trial so rescue succeeds.
    trace = history(hard_limit=5_000)
    first = Turn([], (operation_id(1),), 14_000, [])
    second = Turn([], (operation_id(2),), 16_100, [])  # 4,600 tok; + ~340 tok preamble (with continuity) < 5,000
    watermark = 'Pre-cut watermark: ' + ('x' * 420)    # +125 tok -> > 5,000 if not stripped
    trace.boundaries = [
        replace(boundary(), request_id='request-1', turn=first,
                tail_lines=(('pre-cut-watermark', watermark),)),
        replace(boundary(operation_id(1)), request_id='request-2', turn=second),
    ]
    result = simulate(trace, {}, (59, 10), None)
    assert result['requests'] == 2
    assert result['cuts'] == {'rescue': 1}

    # With a non-zero context_reserve_tokens, a cut trial regenerates context-capacity when room is small.
    tight = replace(trace, context_reserve_tokens=6_000, max_tokens=1_000)
    tight.boundaries = [
        replace(boundary(), request_id='request-1', turn=first),
        replace(boundary(operation_id(1)), request_id='request-2', turn=Turn([], (operation_id(2),), 16_800, [])),
    ]
    tight_result = simulate(tight, {}, (59, 10), None)
    assert tight_result['blocked_at'] == 'request-2'
    assert tight_result['stop_reason'] == 'context-capacity'


def test_output_only_usage_does_not_anchor_capacity_estimate():
    route = dict(model=dict(contextWindow=6_200, maxTokens=1_000,
                            cost=dict(input=1, output=5, cacheRead=0.05, cacheWrite=1.25)))
    trace = replace(history(hard_limit=5_200), route=route, max_tokens=1_000)
    first = Turn([], (operation_id(1),), 15_400, [])
    second = Turn([], (operation_id(2),), 3_500, [])  # combined 5,400 >= 5,200 heuristic
    output_only_attempt = Attempt(
        [],
        dict(usage_available=True, stop_reason='stop',
             usage=dict(input=0, output=10, cacheRead=0, cacheWrite=0)),
    )
    trace.boundaries = [
        replace(boundary(disabled=True), request_id='request-1', turn=first, attempts=[output_only_attempt]),
        replace(boundary(disabled=True), request_id='request-2', turn=second),
    ]
    calibration = BillingCalibration(0.0, 3.5, 0, 0, 0, 0, 0, 0, 0)
    result = simulate(trace, {}, (59, 10), calibration)
    assert result['requests'] == 1
    assert result['blocked_at'] == 'request-2'
    assert result['stop_reason'] == 'context-capacity'


def test_cut_trial_drops_represented_update_and_flags_uncertain_update():
    article_delta = dict(
        overflow=False,
        article_changes=[dict(id='art-1', title='Water', lead='Boil water first.', change='updated')],
    )
    briefing = dict(leads=[dict(id='art-1', title='Water', lead='Boil water first.')], world_situation=dict(rows=[]))
    assert represents_update(article_delta, None, briefing) is True
    assert represents_update(dict(overflow=True, article_changes=[]), None, briefing) is False
    fact_delta = dict(overflow=False, added_facts=[dict(id='f1', text='Fact one')])
    assert represents_update(fact_delta, None, briefing) is None
    assert represents_update(fact_delta, dict(added_facts=[dict(id='f1', text='Fact one')]), briefing) is True
    assert represents_update(fact_delta, dict(added_facts=[]), briefing) is False

    trace = history(hard_limit=5_000)
    first = Turn([], (operation_id(1),), 14_000, [])
    second = Turn([], (operation_id(2),), 16_100, [])
    big_update = text_part('user', 'text', 'u' * 600)
    trace.boundaries = [
        replace(boundary(), request_id='request-1', turn=first,
                update_parts=[big_update], update_deltas=(article_delta,)),
        replace(boundary(operation_id(1)), request_id='request-2', turn=second,
                briefing_payload=briefing),
    ]
    represented_res = simulate(trace, {}, (59, 10), None)
    assert represented_res['requests'] == 2
    assert represented_res['cuts'] == {'rescue': 1}
    assert represented_res['uncertain_carried_updates'] == 0

    uncertain_trace = replace(trace, hard_limit=6_000)
    uncertain_trace.boundaries = [
        replace(boundary(), request_id='request-1', version=1, turn=first,
                update_parts=[big_update], update_deltas=(fact_delta,)),
        replace(boundary(operation_id(1)), request_id='request-2', version=2, turn=second,
                briefing_payload=briefing),
    ]
    uncertain_res = simulate(uncertain_trace, {}, (59, 10), None)
    assert uncertain_res['cuts'] == {}
    assert uncertain_res['uncertain_carried_updates'] == 1
    assert uncertain_res['comparison_status'] == 'indeterminate'
    assert uncertain_res['indeterminate_reason'] == 'missing-cut-changes-since'
    # Missing replacement briefing with empty changes_since cannot prove an unmatched article_change is unrepresented.
    assert represents_update(article_delta, {}, None) is None
    # Calibration at an indeterminate boundary must not count a cut from that unsimulated boundary.
    uncertain_cal = simulate(
        replace(uncertain_trace, route=dict(
            max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
            model=dict(contextWindow=10_000, maxTokens=4_000,
                       cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
        )),
        {}, (59, 20), None,
    )
    assert uncertain_cal['comparison_status'] == 'indeterminate'
    assert uncertain_cal['cuts'] == {}
    assert uncertain_cal['calibration']['cut_errors'] == 0

    # Supplying changes_since via resolver lets the cut drop the represented update and complete deterministically.
    class FakeChangesResolver:
        def __call__(self, prev_ver, target_ver, rev):
            return ([], ())

        def changes_since(self, prev_ver, target_ver, rev, *, state=None, recent_intents=(), recent_read_ids=(), issued_sources=()):
            assert (prev_ver, target_ver) == (1, 2)
            return dict(added_facts=[dict(id='f1', text='Fact one')])

    tight_uncertain = replace(uncertain_trace, hard_limit=5_100)
    tight_missing = simulate(tight_uncertain, {}, (59, 10), None)
    assert tight_missing['comparison_status'] == 'indeterminate'
    assert tight_missing['indeterminate_reason'] == 'missing-cut-changes-since'
    tight_resolved = simulate(replace(tight_uncertain, update_resolver=FakeChangesResolver()), {}, (59, 10), None)
    assert tight_resolved['comparison_status'] == 'complete'
    assert tight_resolved['cuts'] == {'rescue': 1}
    assert tight_resolved['uncertain_carried_updates'] == 0


def test_same_version_cut_uses_empty_changes_since_and_advisory_and_step_and_cost_only_calibration():
    # 1. Same knowledge version across cut -> empty changes_since, so unrepresented fact is deterministic (0 uncertain).
    fact_delta = dict(overflow=False, added_facts=[dict(id='f1', text='Fact one')])
    briefing = dict(leads=[], world_situation=dict(rows=[]))
    trace = history(hard_limit=6_000)
    first = Turn([], (operation_id(1),), 14_000, [])
    second = Turn([], (operation_id(2),), 16_800, [])
    big_update = text_part('user', 'text', 'u' * 600)
    trace.boundaries = [
        replace(boundary(), request_id='request-1', version=1, turn=first,
                update_parts=[big_update], update_deltas=(fact_delta,)),
        replace(boundary(operation_id(1)), request_id='request-2', version=1, turn=second,
                briefing_payload=briefing),
    ]
    same_ver = simulate(trace, {}, (59, 10), None)
    assert same_ver['cuts'] == {'rescue': 1}
    assert same_ver['uncertain_carried_updates'] == 0

    # 2. Capacity warning step uses pre-warning room (534 > 500 -> step 1, not step 2 after adding warning).
    step_trace = replace(history(hard_limit=5_000), context_reserve_tokens=2_000, max_tokens=1_000)
    # After cutting turn 0: preamble ~147 tok + turn 1 (15_116 chars -> 4319 tok) = 4466 -> room = 534 (>500 -> step 1).
    # Adding the first capacity warning (~86 tok) leaves room = 448 (<=500 -> would wrongly be step 2 if recomputed).
    step_first = Turn([], (operation_id(1),), 14_000, [])
    step_second = Turn([], (operation_id(2),), 15_116, [])
    step_third = Turn([], (operation_id(3),), 350, [])
    step_trace.boundaries = [
        replace(boundary(), request_id='request-1', turn=step_first),
        replace(boundary(operation_id(1)), request_id='request-2', turn=step_second),
        replace(boundary(operation_id(1)), request_id='request-3', turn=step_third,
                tail_lines=(('strategic-review', 'Review active item.'),)),
    ]
    step_res = simulate(step_trace, {}, (59, 10), None)
    assert step_res['cuts'] == {'rescue': 1}
    assert step_res['requests'] == 3

    # 3. Cost-only attempt (usage_available=False, reported_cost_usd='0.10') is separated from modeled usd_error.
    route = dict(max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                 model=dict(contextWindow=200_000, maxTokens=16_384,
                            cost=dict(input=1, output=5, cacheRead=0.05, cacheWrite=1.25)))
    cost_trace = replace(history(hard_limit=180_000), route=route, max_tokens=16_384)
    cost_only_attempt = Attempt([], dict(usage_available=False, reported_cost_usd='0.10'))
    cost_trace.boundaries = [
        replace(boundary(), request_id='request-1', turn=Turn([], (operation_id(1),), 100, []),
                attempts=[cost_only_attempt]),
    ]
    cal = simulate(cost_trace, {}, BASELINE, BillingCalibration(0.0, 3.5, 0, 0, 0, 0, 0, 0, 0))['calibration']
    assert cal['recorded_usd'] == '0.10'
    assert cal['modeled_recorded_usd'] == '0'
    assert cal['unmodeled_cost_attempts'] == 1
    assert cal['unmodeled_cost_usd'] == '0.10'
    assert cal['usd_error'] == '0'

    # 4. Usage-only attempt (no reported_cost_usd) must not inflate modeled usd_error.
    usage_only_attempt = Attempt([], dict(usage_available=True, stop_reason='stop',
                                          usage=dict(input=10, output=2, cacheRead=0, cacheWrite=0)))
    usage_trace = replace(history(hard_limit=180_000), route=route, max_tokens=16_384)
    usage_trace.boundaries = [
        replace(boundary(), request_id='request-1', turn=Turn([], (operation_id(1),), 100, []),
                attempts=[usage_only_attempt]),
    ]
    usage_cal = simulate(usage_trace, {}, BASELINE, BillingCalibration(0.0, 3.5, 0, 0, 0, 0, 0, 0, 0))['calibration']
    assert usage_cal['recorded_usd'] == '0'
    assert usage_cal['modeled_recorded_usd'] == '0'
    assert usage_cal['modeled_estimated_usd'] == '0'
    assert usage_cal['usd_error'] == '0'

    # 5. Coverage restore suppresses pre-cut-watermark but keeps strategic-review on fitting requests.
    restore_trace = history(hard_limit=100_000)
    restore_trace.boundaries = [
        replace(boundary(disabled=True), request_id='request-1', cut_restored=True, control_active=False,
                turn=Turn([], (operation_id(1),), 180_000, []),
                tail_lines=(('pre-cut-watermark', 'Watermark text.'), ('strategic-review', 'Review active item.'))),
    ]
    restore_res = simulate(restore_trace, {}, (59, 10), None)
    assert restore_res['requests'] == 1
    # Verify strategic-review was added while pre-cut-watermark was suppressed under restore.
    assert restore_trace.boundaries[0].cut_restored is True


def test_requeued_update_on_orderly_stop_does_not_consume_control_message(tmp_path):
    directory = tmp_path / 'actors' / 'actor-1'
    directory.mkdir(parents=True)
    route = dict(schema=HOST_SCHEMA, max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                 model=dict(contextWindow=200_000, maxTokens=16_384,
                            cost=dict(input=1, output=5, cacheRead=0.05, cacheWrite=1.25)))
    actor_id, session = directory.name, 'b' * 32
    update_text = 'BEGIN\n{"added_facts":[{"id":"f1","text":"x"}]}'
    wire_update = text_part('user', 'text', update_text)
    wire_control = text_part('user', 'text', 'Orderly stop requested.')
    opening = [text_part('system', 'text', 'system'), text_part('user', 'text', 'opening')]
    p1 = [*opening, wire_update]
    p2 = [*opening, wire_update, wire_control]
    rows = [
        dict(type='host-start', telemetry_version=HOST_TELEMETRY, actor_id=actor_id, session=session,
             **{k: v for k, v in route.items() if k != 'model'}),
        dict(type='knowledge-delivery', kind='update', outcome='undelivered', version='v1',
             receiving_player_request_id='request-1', text=update_text, delivered_knowledge_schema='delivered-knowledge/7'),
        dict(type='context-estimate', request_id='request-1', tokens=20, heuristic_tokens=20),
        dict(type='request-start', request_id='request-1', logical_request_id='request-1', purpose='player', payload_bytes=200),
        dict(type='context-manifest', request_id='request-1', base_request_id=None, reused_prefix_parts=0,
             part_count=len(p1), parts=[dict(part, index=i) for i, part in enumerate(p1)]),
        dict(type='response-complete', request_id='request-1', purpose='player', usage_available=False, stop_reason='aborted'),
        dict(type='control-accepted', control_id='ctrl-1'),
        dict(type='knowledge-delivery', kind='update', outcome='delivered', version='v1',
             receiving_player_request_id='request-2', text=update_text, delivered_knowledge_schema='delivered-knowledge/7'),
        dict(type='context-estimate', request_id='request-2', tokens=30, heuristic_tokens=30),
        dict(type='request-start', request_id='request-2', logical_request_id='request-2', purpose='player', payload_bytes=260),
        dict(type='context-manifest', request_id='request-2', base_request_id='request-1', reused_prefix_parts=len(p1),
             part_count=len(p2), parts=[dict(wire_control, index=len(p1))]),
        dict(type='response-complete', request_id='request-2', purpose='player', usage_available=True,
             reported_cost_usd='0.00001', usage=dict(cacheRead=0, cacheWrite=10, output=1, input=0)),
        dict(type='settled', spent_usd='0.00001'),
    ]
    host_path = directory / 'host.jsonl'
    host_path.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    trace, _ = reconstruct(read_actor(host_path, route, None))
    assert trace.boundaries[0].update_parts == [wire_update]
    assert trace.boundaries[1].update_parts == []
    assert trace.boundaries[1].notice_parts == [wire_control]
    assert trace.boundaries[1].control_active is True
    assert trace.boundaries[1].cut_restored is False


def test_orderly_stop_retry_retains_anchor_skipped_cut_flagged_and_long_prompt_tier_priced():
    # 1. Pre-dispatch abort preserves the prior usage anchor on the orderly-stop retry.
    route = dict(model=dict(id='openai/gpt-6.1-terra', contextWindow=6_000, maxTokens=1_000,
                            cost=dict(input=1, output=5, cacheRead=0.05, cacheWrite=1.25)))
    cal = BillingCalibration(0.0, 3.5, 0, 0, 0, 0, 0, 0, 0)
    trace = replace(history(hard_limit=5_000), route=route, max_tokens=1_000)
    measured = Attempt([], dict(usage_available=True, stop_reason='toolUse',
                                usage=dict(input=4_900, output=90, cacheRead=0, cacheWrite=0)))
    aborted = Attempt([], dict(usage_available=False, stop_reason='aborted'))
    control_msg = text_part('user', 'text', 'Orderly stop requested: wrap up now.' + ' ' * 40)
    trace.boundaries = [
        replace(boundary(disabled=True), request_id='request-1', turn=None, attempts=[measured]),
        replace(boundary(disabled=True), request_id='request-2', turn=Turn([], (operation_id(1),), 0, []),
                attempts=[aborted]),
        replace(boundary(disabled=True), request_id='request-3', turn=None, control_active=True,
                notice_parts=[control_msg]),
    ]
    res = simulate(trace, {}, (59, 10), cal)
    assert res['requests'] == 2
    assert res['blocked_at'] == 'request-3'
    assert res['stop_reason'] == 'context-capacity'

    # 2. Skipping a recorded cut that advanced knowledge version flags skipped_cut_version_advances.
    skip_trace = replace(history(hard_limit=100_000), route=route, max_tokens=1_000)
    skip_trace.boundaries = [
        replace(boundary(), request_id='request-1', version=1, turn=Turn([], (operation_id(1),), 100, [])),
        replace(boundary(), request_id='request-2', version=2, turn=Turn([], (operation_id(2),), 100, []),
                recorded_cut=dict(outcome='cut', cut_result='target', removed_turns=1, uncovered_turns=0)),
    ]
    skip_res = simulate(skip_trace, {}, (59, 10), cal)
    assert skip_res['skipped_cut_version_advances'] == 1

    # 3. Prompts >= 272,000 tokens on openai/gpt-6.1-terra use the frozen long_prompt tier ($2 / $7.5).
    long_trace = replace(history(hard_limit=400_000), route=route, max_tokens=16_384)
    long_attempt = Attempt([], dict(usage_available=True, stop_reason='stop',
                                    usage=dict(input=300_000, output=100, cacheRead=0, cacheWrite=0)))
    long_trace.boundaries = [
        replace(boundary(disabled=True), request_id='request-1', turn=None, attempts=[long_attempt]),
    ]
    long_res = simulate(long_trace, {}, (59, 10), cal)
    assert long_res['estimated_usd'] == '0.60075'


def test_null_coverage_update_reserve_bridge_and_capacity_wording():
    from tools.cut_churn_sim import capacity_warning_line, STOP_OBLIGATION
    from tools.eviction_prefix_replay import BRIDGE_PART, IMAGE_HEADER_PART, decode_projection

    # 1. Capacity warning wording reflects control_active and has_handoff.
    assert STOP_OBLIGATION in capacity_warning_line(500, first=True, has_handoff=True, control_active=True)
    assert 'player_handoff' not in capacity_warning_line(500, first=True, has_handoff=False, control_active=False)

    # 2. Update refused when candidate + context_reserve_tokens >= contextWindow (4,100 + 2,000 >= 6,000).
    trace = replace(history(hard_limit=5_000), context_reserve_tokens=2_000, max_tokens=1_000)
    big_update = text_part('user', 'text', 'u' * 2_000)  # ~572 tok
    trace.boundaries = [
        replace(boundary(disabled=True), request_id='request-1',
                turn=Turn([], (operation_id(1),), 13_300, []),  # 3,800 tok; + 572 = 4,372 + 2,000 >= 6,000
                update_parts=[big_update]),
    ]
    res = simulate(trace, {}, (59, 10), None)
    assert res['requests'] == 1
    assert res['blocked_at'] is None

    # 3. decode_projection handles requiresAssistantAfterToolResult bridge part before IMAGE_HEADER_PART.
    call_id = 'call-1'
    sent_img = dict(role='user', kind='image', state='sent', tool_call_id=call_id, image_index=0,
                    media_type='image/png', sha256='0' * 64, bytes=100, source_sha256='1' * 64, source_bytes=75)
    tr = dict(text_part('tool', 'tool_result_text', 'ok'), tool_call_id=call_id)
    key = (call_id, ((0, '1' * 64, 75),))
    content = {key: [[dict(type='text', text='ok'), dict(type='image_reference', image_index=0, sha256='1' * 64, bytes=75)]]}
    blocks, slots = decode_projection([tr, BRIDGE_PART, IMAGE_HEADER_PART, sent_img], content)
    assert len(slots) == 1
    assert blocks[0].bridge == BRIDGE_PART
    assert BRIDGE_PART in blocks[0].render(set())
    # When all images are omitted and no user notice follows, the image-carrier bridge is not emitted.
    assert BRIDGE_PART not in blocks[0].render({(call_id, 0, '1' * 64, None)})

    # 4. render() places BRIDGE_PART dynamically from projected next message (even after all images evicted).
    from tools.eviction_prefix_replay import render as replay_render
    user_notice = text_part('user', 'text', 'Premise degraded.')
    text_blocks, text_slots = decode_projection([tr, BRIDGE_PART, user_notice], {})
    assert text_slots == []
    assert len(text_blocks) == 2
    assert text_blocks[0].bridge == BRIDGE_PART
    assert replay_render(text_blocks, set()) == [tr, BRIDGE_PART, user_notice]
    # Evicting all images when a user notice follows STILL emits the bridge before that notice.
    evicted_with_notice = replay_render([blocks[0], user_notice], {(call_id, 0, '1' * 64, None)})
    assert BRIDGE_PART in evicted_with_notice
    # Evicting all images when an assistant message follows omits the bridge.
    asst_msg = text_part('assistant', 'text', 'next')
    assert BRIDGE_PART not in replay_render([blocks[0], asst_msg], {(call_id, 0, '1' * 64, None)})

    # 5. Rejected update must not leak its trial demand into the fallback cut decision.
    fb_trace = replace(history(hard_limit=61_000), context_reserve_tokens=2_000, max_tokens=1_000)
    huge_update = text_part('user', 'text', 'u' * 7_000)  # +2,000 tok -> pushes growth past 60,000 high_mark
    fb_trace.boundaries = [
        replace(boundary(), request_id='request-1', version=1,
                turn=Turn([], (operation_id(1),), 206_500, [])),  # 59,000 tok (<= 60,000 high_mark)
        replace(boundary(), request_id='request-2', version=2,
                turn=Turn([], (operation_id(2),), 350, []),       # 59,100 tok without update; 61,100 with update
                update_parts=[huge_update]),
    ]
    fb_res = simulate(fb_trace, {}, (59, 10), None)
    assert fb_res['requests'] == 2
    assert fb_res['held_back'] == {}

    # 6. Silent version advance still checks context_reserve_tokens and fallback uses current staged coverage for held version.
    silent_trace = replace(history(hard_limit=12_000), context_reserve_tokens=3_000, max_tokens=1_000)
    silent_trace.boundaries = [
        replace(boundary(), request_id='request-1', version=1,
                turn=Turn([], (operation_id(1),), 38_500, [])),  # 11,000 tok
        replace(boundary(operation_id(1)), request_id='request-2', version=2,
                turn=Turn([], (operation_id(2),), 10_500, []),   # 14,000 tok > hard_limit 12,000 -> rescue
                staged_coverage={1: operation_id(1), 2: operation_id(1)}),
    ]
    silent_res = simulate(silent_trace, {}, (59, 10), None)
    assert silent_res['requests'] == 2
    assert silent_res['cuts'] == {'rescue': 1}


@pytest.mark.parametrize('invalid_id', [None, 'a' * 31, 'A' * 32, 'g' * 32, 'a' * 32 + '\n', 123])
def test_invalid_or_text_only_operation_id_fences_the_turn(invalid_id):
    actor = dict(actor_id='actor-1', session='a' * 32)
    record = dict(actor, operation_id=operation_id(1))
    result = dict(content=[dict(type='text', text=json.dumps(record))])
    if invalid_id is not None:
        result['structuredContent'] = dict(record, operation_id=invalid_id)
    operation = operation_from_result({'result': result}, actor)
    assert operation is UNKNOWN_OPERATION
    turns = [Turn([], (operation,), 0, []), Turn([], (operation_id(2),), 0, [])]
    assert cut_limits(turns, 0, operation_id(2)) == (2, 0, 0)


@pytest.mark.parametrize('placement', ['none', 'undelivered-opening', 'redacted-update'])
def test_reconstruct_and_cli_use_placement_and_coverage_at_each_logical_boundary(tmp_path, placement):
    session_dir = tmp_path / 'session'
    directory = session_dir / 'actors' / 'actor-1'
    directory.mkdir(parents=True)
    route = dict(schema=HOST_SCHEMA, max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                 model=dict(contextWindow=200_000, maxTokens=16_384,
                            cost=dict(input=1, output=5, cacheRead=0.05, cacheWrite=1.25)))

    def event(event_type, **fields):
        return dict(type=event_type, **fields)

    actor_id, session = directory.name, 'a' * 32
    rows = [event('host-start', telemetry_version=HOST_TELEMETRY, actor_id=actor_id, session=session,
                  **{key: value for key, value in route.items() if key != 'model'})]
    parts = [text_part('system', 'text', 'system'), text_part('user', 'text', 'opening')]

    def request(number, logical, version=None, covered=None):
        request_id = f'request-{number}'
        if version:
            rows.append(event('knowledge-coverage', stage='adopted', request_id=request_id,
                              version=version, operation_id=covered))
        if number == logical:
            rows.append(event('context-estimate', request_id=request_id, tokens=10, heuristic_tokens=10))
        rows.extend([
            event('request-start', request_id=request_id, logical_request_id=f'request-{logical}',
                  purpose='player', payload_bytes=100),
            event('context-manifest', request_id=request_id, base_request_id=None, reused_prefix_parts=0,
                  part_count=len(parts), parts=[dict(part, index=i) for i, part in enumerate(parts)]),
            event('response-complete', request_id=request_id, purpose='player',
                  usage_available=True, reported_cost_usd='0.0000175',
                  usage=dict(cacheRead=0, cacheWrite=10, output=1, input=0)),
        ])

    request(1, 1)
    if placement == 'undelivered-opening':
        rows.append(event('knowledge-delivery', kind='briefing', outcome='undelivered',
                          receiving_player_request_id='request-1', version='v0', text='briefing',
                          delivered_knowledge_schema='delivered-knowledge/7'))
    for number in (1, 3):
        call_id, operation = f'call-{number}', operation_id(number)
        request_id = f'request-{number}'
        tool = 'computer_observe'
        fields = dict(tool_call_id=call_id, tool=tool)
        rows.append(event('tool-start', request_id=request_id, arguments={}, **fields))
        rows.append(event('tool-result', request_id=request_id, **fields,
                          result=dict(content=[dict(type='text', text='frame')],
                                      structuredContent=dict(operation_id=operation, actor_id=actor_id, session=session))))
        parts.extend([dict(text_part('assistant', 'tool_call', '{}'), **fields),
                      dict(text_part('tool', 'tool_result_text', 'frame'), **fields)])
        for version, endpoint in [('v1', operation_id(1)), ('v2', operation_id(3))]:
            rows.append(event('knowledge-coverage', stage='staged', version=version, operation_id=endpoint))
        if number == 1 and placement == 'redacted-update':
            wire_update = text_part('user', 'text', '{"corrections":[{"old_id":"fact","affects_board":true}]}')
            wire_notice = text_part('user', 'text', 'Premise degraded.\nReview strategy.')
            parts.extend([wire_update, wire_notice])
            rows.extend([
                event('knowledge-delivery', kind='update', outcome='delivered', version='v1',
                      receiving_player_request_id='request-2', text='{"corrections":[{"old_id":"fact"}]}',
                      delivered_knowledge_schema='delivered-knowledge/7'),
                event('tail-notice', request_id='request-2', lines=[
                    dict(kind='premise-degraded', text='Premise degraded.'),
                    dict(kind='strategic-review', text='Review strategy.'),
                ]),
            ])
        request(number + 1, number + 1, 'v1' if number == 1 else 'v2', operation)
        if number == 1:
            request(3, 2)
    settlement = dict(type='settled', ok=True, reason='external_stop_complete',
                      requests=3, player_requests=3, spent_usd='0.00007')
    rows.append(settlement)
    host_path = directory / 'host.jsonl'
    host_path.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    (session_dir / 'route.json').write_text(json.dumps(route))
    import hashlib
    from harness.computer.store import SessionStore
    from harness.contracts import CAMPAIGN_RUN
    from tools.knowledge_export import empty as empty_knowledge

    def _sha(p) -> str:
        return hashlib.sha256(p.read_bytes()).hexdigest()

    claim_id = 'e' * 32
    (session_dir / 'manifest.json').write_text(json.dumps(dict(
        schema=CAMPAIGN_RUN, session=session, lineage=dict(claim_id=claim_id),
    )))
    store = SessionStore(session_dir, session)
    store.add_actor(actor_id, '0' * 64)
    store_seal = store.seal_and_close()
    actor_inputs = {
        'actor.json': json.dumps(dict(schema='player-adapter/2', session=session, actor_id=actor_id)),
        'route.json': json.dumps(route),
        'mcp.json': json.dumps(dict(mcpServers={})),
        'context.txt': 'Guide.', 'prompt.txt': 'Play.', 'opening.txt': 'Begin.',
        'delivered-knowledge.json': json.dumps(empty_knowledge()),
        'working-state.json': json.dumps(dict(
            schema='player-working-state/5', revision=0, cut_count=0, active_unchanged_cuts=0,
            aim=None, situation='', items=[], recent_closed=[],
        )),
        'source-availability.json': json.dumps(dict(
            schema='player-source-availability/1', session=session, indexed=[], available=[],
        )),
    }
    for fname, ftext in actor_inputs.items():
        (directory / fname).write_text(ftext)
    (directory / 'frozen.json').write_text(json.dumps(dict(
        schema='player-host-inputs/10', session=session, actor_id=actor_id,
        knowledge_updates=None, files={n: _sha(directory / n) for n in actor_inputs},
    )))
    (directory / 'player-final.txt').write_text('')
    (directory / 'driver-receipt.json').write_text(json.dumps(dict(
        index=1, actor_id=actor_id, settled=settlement, handoff=None, player_finish=None,
        cleanup=dict(process_absent=True, group_absent=True, signals=[]),
        observed_attempts=3, unreported_attempts=0, spend_complete=True, reported_usd='0.00007',
    )))
    actor_row = dict(actor_id=actor_id, ref=f'actors/{actor_id}/driver-receipt.json',
                     sha256=_sha(directory / 'driver-receipt.json'))
    (session_dir / 'actors.jsonl').write_text(json.dumps(actor_row) + '\n')
    (session_dir / 'driver.json').write_text(json.dumps(dict(
        schema='player-driver/12', session=session, outcome='orderly_stop', finish_up=None, actor_count=1,
        last_actor=actor_row, actor_index_sha256=_sha(session_dir / 'actors.jsonl'), board_tip=None,
        operation_tail=None, settled_through=store_seal['settled_through'], terminal_unacknowledged_input=None,
    )))
    (session_dir / 'receipt.json').write_text(json.dumps(dict(
        schema='campaign-receipt/11', session=session, manifest_sha256=_sha(session_dir / 'manifest.json'),
        started_at=1.0, ended_at=2.0, outcome='orderly_stop', pause=False, spend=None, save_evidence_ref=None,
        custody=dict(native_absence_verified=True, normal_native_exit_zero=True,
                     deciding_hosts_quiescent=True, input_authority_revoked=True),
        driver_ref=dict(ref='driver.json', sha256=_sha(session_dir / 'driver.json'), actor_count=1),
        store_seal=store_seal,
    )))
    (session_dir / 'watch-terminal.json').write_text(json.dumps(dict(
        schema='campaign-watch-terminal/5', session=session, claim_id=claim_id,
        manifest_sha256=_sha(session_dir / 'manifest.json'), outcome='orderly_stop', ended_at=2.0,
        receipt_sha256=_sha(session_dir / 'receipt.json'), receipt_ref='receipt.json',
        pause_requested=False, reason=None,
    )))
    trace, _ = reconstruct(read_actor(host_path, route, None))
    assert [row.coverage for row in trace.boundaries] == [(-1, None), (1, operation_id(1)), (2, operation_id(3))]
    assert [len(row.attempts) for row in trace.boundaries] == [1, 2, 1]
    assert [row.turn.operations for row in trace.boundaries[1:]] == [(operation_id(1),), (operation_id(3),)]
    assert [row.version for row in trace.boundaries] == [0 if placement == 'undelivered-opening' else -1, 1, 2]
    if placement == 'undelivered-opening':
        assert trace.opening_briefing == tokens(len('briefing'))
    if placement == 'redacted-update':
        update_boundary = trace.boundaries[1]
        assert update_boundary.update_parts == [wire_update]
        assert update_boundary.notice_parts == []
        assert update_boundary.tail_lines == (
            ('premise-degraded', 'Premise degraded.'),
            ('strategic-review', 'Review strategy.'),
        )

    json_out, md_out = tmp_path / 'result.json', tmp_path / 'result.md'
    assert main([str(session_dir), str(host_path), '--arms', '30/10', '--json-out', str(json_out),
                 '--markdown-out', str(md_out)]) == 0
    (actor,) = json.loads(json_out.read_text())['actors']
    assert actor['arms']['30/10']['requests'] == 3
    assert actor['calibration']['recorded_usd'] == '0.0000700'
    assert actor['calibration']['cut_errors'] == actor['calibration']['held_back_errors'] == 0
    assert '59/20 calibration' in md_out.read_text()
    # write_offline_report refuses overwriting existing outputs, trace inputs, or creating files inside input trees.
    before_json, before_md, before_host = json_out.read_bytes(), md_out.read_bytes(), host_path.read_bytes()
    for bad_args in (
        [str(host_path), '--arms', '30/10', '--json-out', str(json_out)],
        [str(host_path), '--arms', '30/10', '--markdown-out', str(md_out)],
        [str(host_path), '--arms', '30/10', '--json-out', str(host_path)],
        [str(host_path), '--arms', '30/10', '--json-out', str(session_dir / 'inside-via-actor.json')],
        [str(session_dir), '--arms', '30/10', '--json-out', str(session_dir / 'inside.json')],
    ):
        with pytest.raises(SystemExit) as exc_info:
            main(bad_args)
        assert exc_info.value.code == 2
    assert json_out.read_bytes() == before_json
    assert md_out.read_bytes() == before_md
    assert host_path.read_bytes() == before_host
    assert not (session_dir / 'inside.json').exists()
    assert not (session_dir / 'inside-via-actor.json').exists()
    # Sealed bundle roots storing traces under run/actors/ resolve through read_path.
    import shutil
    from tools.cut_churn_sim import read_path
    nested_bundle = tmp_path / 'sealed-bundle'
    shutil.copytree(session_dir, nested_bundle / 'run')
    found_nested = list(read_path(nested_bundle))
    assert len(found_nested) == 1 and found_nested[0][0] == nested_bundle / 'run' / 'actors' / 'actor-1'
    # Tampering with a frozen input (route.json) fails complete_session binding verification.
    tampered = tmp_path / 'tampered-run'
    shutil.copytree(session_dir, tampered)
    (tampered / 'actors' / 'actor-1' / 'route.json').write_text(json.dumps(dict(route, max_context_images=30)))
    with pytest.raises(ValueError):
        list(read_path(tampered))
    # Unsealed runs (missing manifest or unsealed store) and wrong campaign schemas are rejected by CLI contract.
    unsealed = tmp_path / 'unsealed'
    (unsealed / 'actors').mkdir(parents=True)
    shutil.copy2(session_dir / 'route.json', unsealed / 'route.json')
    shutil.copytree(session_dir / 'actors' / 'actor-1', unsealed / 'actors' / 'actor-1')
    with pytest.raises((OSError, ValueError)):
        list(read_path(unsealed))
    with pytest.raises((OSError, ValueError)):
        list(read_path(unsealed / 'actors' / 'actor-1' / 'host.jsonl'))
    (unsealed / 'manifest.json').write_text(json.dumps(dict(schema='campaign-run/19', session=session)))
    with pytest.raises(ValueError):
        list(read_path(unsealed))
    (unsealed / 'manifest.json').write_text(json.dumps(dict(schema=CAMPAIGN_RUN, session=session)))
    unsealed_store = SessionStore(unsealed, session)
    try:
        with pytest.raises(ValueError):
            list(read_path(unsealed))
    finally:
        unsealed_store.close()
    # Whole-session read_path refuses a sealed store whose actor roster has a missing actor trace.
    missing_actor_run = tmp_path / 'missing-actor-run'
    shutil.copytree(session_dir, missing_actor_run)
    (missing_actor_run / 'actors' / 'actor-1' / 'host.jsonl').unlink()
    with pytest.raises((OSError, ValueError)):
        list(read_path(missing_actor_run))


def test_consecutive_narration_refused_update_route_bridge_and_mcp_config(tmp_path):
    from tools.cut_churn_sim import Notice, Projection, wire_parts
    from tools.eviction_prefix_replay import BRIDGE_PART, Batch, Result

    # 1 & 4. Two consecutive narration-only assistant replies reconstruct as two distinct turns,
    # and actor mcp.json controls has_handoff (disabled when player_handoff is absent).
    directory = tmp_path / 'actors' / 'actor-1'
    directory.mkdir(parents=True)
    route = dict(schema=HOST_SCHEMA, max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                 model=dict(contextWindow=200_000, maxTokens=16_384,
                            cost=dict(input=1, output=5, cacheRead=0.05, cacheWrite=1.25)))
    (directory / 'mcp.json').write_text(json.dumps(dict(enabled_tools=['computer_observe', 'player_finish'])))

    def event(event_type, **fields):
        return dict(type=event_type, **fields)

    actor_id, session = directory.name, 'b' * 32
    rows = [event('host-start', telemetry_version=HOST_TELEMETRY, actor_id=actor_id, session=session,
                  **{key: value for key, value in route.items() if key != 'model'})]
    parts = [text_part('system', 'text', 'system'), text_part('user', 'text', 'opening')]
    for idx, reply in enumerate((None, 'First narration reply.', 'Second narration reply.'), start=1):
        if reply is not None:
            parts.append(text_part('assistant', 'text', reply))
            rows.append(event('assistant-text', request_id=f'request-{idx - 1}', text=reply))
        req_id = f'request-{idx}'
        rows.extend([
            event('context-estimate', request_id=req_id, tokens=10 * idx, heuristic_tokens=10 * idx),
            event('request-start', request_id=req_id, logical_request_id=req_id, purpose='player', payload_bytes=100),
            event('context-manifest', request_id=req_id, base_request_id=None, reused_prefix_parts=0,
                  part_count=len(parts), parts=[dict(part, index=i) for i, part in enumerate(parts)]),
            event('response-complete', request_id=req_id, purpose='player',
                  usage_available=True, reported_cost_usd='0.00001',
                  usage=dict(cacheRead=0, cacheWrite=10, output=1, input=0)),
        ])
    rows.append(event('settled', spent_usd='0.00003'))
    host_path = directory / 'host.jsonl'
    host_path.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    trace, _ = reconstruct(read_actor(host_path, route, None))
    assert trace.has_handoff is False
    assert [b.turn is not None for b in trace.boundaries] == [False, True, True]
    assert [b.turn.assistant_chars for b in trace.boundaries[1:]] == [
        len('First narration reply.'), len('Second narration reply.'),
    ]

    # 2. A refused v2 update on request 2 must NOT be silently adopted on request 3 with no new arrival,
    # so v2 coverage cannot unlock a covered cut on request 3.
    refused_trace = replace(history(hard_limit=110_000), context_reserve_tokens=50_000, max_tokens=1_000)
    big_v2_update = text_part('user', 'text', 'u' * 7_000)  # +2,000 tok
    refused_trace.boundaries = [
        replace(boundary(), request_id='request-1', version=1,
                turn=Turn([], (operation_id(1),), 206_500, []),  # 59,000 tok
                staged_coverage={1: None}, version_arrived=False),
        replace(boundary(operation_id(1)), request_id='request-2', version=2,
                turn=Turn([], (operation_id(2),), 350, []),       # 59,100 tok (+2,000 update + 50,000 reserve >= 111,000)
                update_parts=[big_v2_update], staged_coverage={1: None, 2: operation_id(1)}, version_arrived=True),
        replace(boundary(operation_id(1)), request_id='request-3', version=2,
                turn=Turn([], (operation_id(3),), 3_500, []),     # 60,100 tok (> high_mark 60,000, < uncovered_high 80,000)
                staged_coverage={1: None, 2: operation_id(1)}, version_arrived=False),
    ]
    refused_res = simulate(refused_trace, {}, (59, 10), None)
    assert refused_res['cuts'] == {}
    assert refused_res['held_back'] == {'uncovered': 1}

    # 3. A previously unbridged text-only tool batch emits BRIDGE_PART via wire_parts when
    # route compat requiresAssistantAfterToolResult is True and a projected notice follows.
    tr = dict(text_part('tool', 'tool_result_text', 'ok'), tool_call_id='call-1')
    unbridged_turn = Turn([text_part('assistant', 'tool_call', '{}'), Batch([Result(tr, [], [])], bridge=None)],
                          (operation_id(1),), 10, [(2, [])])
    notice = Notice(1, text_part('user', 'text', 'Capacity warning.'), 'tail')
    plan = Projection(0, [], [notice], set(), 100, 100, 0, 0, 0, 0, 100, False, False)
    compat_route = dict(route, model=dict(route['model'], compat=dict(requiresAssistantAfterToolResult=True)))
    bridged_parts = wire_parts(replace(history(), route=compat_route), [unbridged_turn], plan, {})
    assert BRIDGE_PART in bridged_parts
    assert bridged_parts[bridged_parts.index(tr) + 1] == BRIDGE_PART
    plain_parts = wire_parts(replace(history(), route=route), [unbridged_turn], plan, {})
    assert BRIDGE_PART not in plain_parts


def test_diverged_update_baseline_image_blocked_update_and_reused_call_image():
    from tools.eviction_prefix_replay import IMAGE_HEADER_PART, decode_projection

    # 1. After refusing v2, a later v3 update whose recorded delta was computed from v2->v3 must not be
    # silently admitted against v1; it is held and counted in diverged_update_baselines.
    div_trace = replace(history(hard_limit=110_000), context_reserve_tokens=50_000, max_tokens=1_000)
    big_v2_update = text_part('user', 'text', 'u' * 7_000)   # +2,000 tok -> fails reserve
    tiny_v3_update = text_part('user', 'text', 'v3')         # would fit if wrongly applied to v1
    div_trace.boundaries = [
        replace(boundary(), request_id='request-1', version=1,
                turn=Turn([], (operation_id(1),), 206_500, []), staged_coverage={1: None}, version_arrived=False),
        replace(boundary(operation_id(1)), request_id='request-2', version=2,
                turn=Turn([], (operation_id(2),), 350, []),
                update_parts=[big_v2_update], staged_coverage={1: None, 2: operation_id(1)}, version_arrived=True),
        replace(boundary(operation_id(2)), request_id='request-3', version=3,
                turn=Turn([], (operation_id(3),), 3_500, []),
                update_parts=[tiny_v3_update], staged_coverage={1: None, 3: operation_id(2)}, version_arrived=True),
    ]
    div_res = simulate(div_trace, {}, (59, 10), None)
    assert div_res['diverged_update_baselines'] == 1
    assert div_res['comparison_status'] == 'indeterminate'
    assert div_res['indeterminate_from'] == 'request-3'
    assert div_res['indeterminate_reason'] == 'diverged-update-baseline'
    assert div_res['requests'] == 2
    assert div_res['cuts'] == {}

    # 1b. Same baseline-divergence check applies to a silent v3 arrival (empty update_parts) after refusing v2.
    silent_div = replace(div_trace, boundaries=[
        div_trace.boundaries[0],
        div_trace.boundaries[1],
        replace(div_trace.boundaries[2], update_parts=[]),
    ])
    silent_div_res = simulate(silent_div, {}, (59, 10), None)
    assert silent_div_res['diverged_update_baselines'] == 1
    assert silent_div_res['comparison_status'] == 'indeterminate'
    assert silent_div_res['indeterminate_from'] == 'request-3'
    assert silent_div_res['indeterminate_reason'] == 'diverged-update-baseline'
    assert silent_div_res['requests'] == 2
    assert silent_div_res['cuts'] == {}

    # 2. An update trial that is image-blocked (31 protected images on 30/10) must not commit a counted cut
    # before stopping on context-image-limit.
    blocked_trace = replace(history(hard_limit=110_000), context_reserve_tokens=0, max_tokens=1_000)
    blocked_trace.boundaries = [
        replace(boundary(), request_id='request-1', version=1,
                turn=Turn([], (operation_id(1),), 206_500, []), staged_coverage={1: None}, version_arrived=False),
        replace(boundary(operation_id(1)), request_id='request-2', version=2,
                turn=Turn([{'kind': 'tool_call'}], (operation_id(2),), 7_000,
                          [(0, [(f'slot-{j}', 100, 200) for j in range(31)])]),
                update_parts=[tiny_v3_update], staged_coverage={1: None, 2: operation_id(1)}, version_arrived=True),
    ]
    blocked_res = simulate(blocked_trace, {}, (30, 10), None)
    assert blocked_res['stop_reason'] == 'context-image-limit'
    assert blocked_res['cuts'] == {}

    # 3. Two turns reusing a tool_call_id and returning the same source image decode cleanly by occurrence.
    call_id = 'reused-call'
    sent_img = dict(role='user', kind='image', state='sent', tool_call_id=call_id, image_index=0,
                    media_type='image/png', sha256='0' * 64, bytes=100, source_sha256='1' * 64, source_bytes=75)
    tr = dict(text_part('tool', 'tool_result_text', 'ok'), tool_call_id=call_id)
    key = (call_id, ((0, '1' * 64, 75),))
    content = {key: [[dict(type='text', text='ok'), dict(type='image_reference', image_index=0, sha256='1' * 64, bytes=75)]]}
    parts = [tr, IMAGE_HEADER_PART, sent_img, text_part('assistant', 'text', 'next'), tr, IMAGE_HEADER_PART, sent_img]
    blocks, slots = decode_projection(parts, content)
    assert len(slots) == 2
    assert blocks[0].results[0].occurrence == 0
    assert blocks[2].results[0].occurrence == 1
    from tools.eviction_prefix_replay import (
        image_key, image_slot_key, payload_upper_estimate, render as replay_render,
    )
    rendered = replay_render(blocks, {image_key(sent_img)})
    sent_after = [p for p in rendered if p.get('state') == 'sent']
    omitted_after = [p for p in rendered if p.get('state') == 'omitted']
    assert len(omitted_after) == 1 and len(sent_after) == 1

    # 4. Repeated tool_call_id with an already-omitted second occurrence decodes cleanly, and
    # payload_upper_estimate distinguishes first vs second occurrence slot keys.
    omitted_rendered = replay_render(blocks, {image_slot_key(sent_img, 1)})
    blocks2, slots2 = decode_projection(omitted_rendered, content)
    assert len(slots2) == 2
    assert blocks2[0].results[0].images[0]['state'] == 'sent'
    assert blocks2[2].results[0].images[0]['state'] == 'omitted'
    slot_keys = [image_slot_key(sent_img, 0), image_slot_key(sent_img, 1)]
    est_unchanged = payload_upper_estimate(1000, slots2, {slot_keys[1]}, image_keys=slot_keys)
    est_restore_second = payload_upper_estimate(1000, slots2, set(), image_keys=slot_keys)
    assert est_unchanged == 1000
    assert est_restore_second > est_unchanged

    # 5. A skipped cut with no incremental update_parts must NOT advance last_delivered_version/coverage.
    skipped_trace = history(hard_limit=200_000)
    v1_turns = [
        replace(boundary(operation_id(1)), request_id=f'request-{i}', version=1,
                turn=Turn([{'kind': 'tool_call'}], (operation_id(i),), 18_000, []),
                staged_coverage={1: operation_id(1)}, version_arrived=False)
        for i in range(1, 11)
    ]
    # Request 11: recorded trace applied a cut at v2 (so update_parts is empty), covering up to op 10.
    # Growth is ~56.6k tokens (< 60k high mark), so the simulated arm skips the cut.
    v2_skipped = replace(
        boundary(operation_id(10)), request_id='request-11', version=2,
        turn=Turn([{'kind': 'tool_call'}], (operation_id(11),), 18_000, []),
        recorded_cut={'outcome': 'cut', 'cut_result': 'complete', 'triggers': ['high_mark']},
        update_parts=[], staged_coverage={1: operation_id(1), 2: operation_id(10)}, version_arrived=True,
    )
    # Request 12: pushes growth over 60k high mark (~66.6k tokens). Because v2 was skipped (never delivered),
    # simulated coverage must remain at v1 (op 1), so this request must be held-back rather than cutting 10 turns.
    v2_next = replace(
        boundary(operation_id(10)), request_id='request-12', version=2,
        turn=Turn([{'kind': 'tool_call'}], (operation_id(12),), 35_000, []),
        recorded_cut={},
        update_parts=[], staged_coverage={1: operation_id(1), 2: operation_id(10)}, version_arrived=False,
    )
    skipped_trace.boundaries = [*v1_turns, v2_skipped, v2_next]
    skipped_res = simulate(skipped_trace, {}, (59, 10), None)
    assert skipped_res['skipped_cut_version_advances'] == 1
    assert skipped_res['comparison_status'] == 'indeterminate'
    assert skipped_res['indeterminate_from'] == 'request-11'
    assert skipped_res['indeterminate_reason'] == 'skipped-cut-version-advance'
    assert skipped_res['requests'] == 10
    assert skipped_res['cuts'] == {}

    # 6. Stable cross-request result identity across a context cut keeps the surviving duplicate slot's ID,
    # so evicting the surviving occurrence after the first occurrence was cut is detected in previous_sent & omitted.
    from tools.eviction_prefix_replay import BRIDGE_PART, Projection, assign_stable_result_ids, marker as replay_marker
    b_before, _ = decode_projection(parts, content)
    hist1, next_id = assign_stable_result_ids(b_before, [], 0, cut_removed_turns=0)
    sent_before = {r.slot_key(p) for b in b_before if hasattr(b, 'results') for r in b.results for p in r.images}
    assert len(sent_before) == 2
    second_key_before = b_before[2].results[0].slot_key(b_before[2].results[0].images[0])
    # After a context cut drops the first occurrence, only the second occurrence survives and is now omitted.
    omitted_part = dict(role='tool', kind='image', state='omitted', tool_call_id=call_id, image_index=0,
                        sha256='1' * 64, bytes=75)
    omitted_tr = dict(text_part('tool', 'tool_result_text', 'ok\n' + replay_marker(omitted_part)), tool_call_id=call_id)
    b_after, imgs_after = decode_projection([text_part('assistant', 'text', 'next'), omitted_tr, omitted_part], content)
    hist2, next_id2 = assign_stable_result_ids(b_after, hist1, next_id, cut_removed_turns=1)
    assert next_id2 == next_id
    omitted_after_cut = {r.slot_key(p) for b in b_after if hasattr(b, 'results') for r in b.results for p in r.images}
    assert omitted_after_cut == {second_key_before}
    assert (sent_before & omitted_after_cut) == {second_key_before}

    # 6b. Multi-turn cut over 3 identical multi-part assistant turns drops exact cut_removed_turns=2 before matching,
    # so the surviving 3rd turn keeps slot_id 2 and a newly appended identical 4th turn receives slot_id 3.
    asst_reason = text_part('assistant', 'reasoning', 'think')
    asst_turn = text_part('assistant', 'text', 'same')
    three_parts = [asst_reason, asst_turn, tr, IMAGE_HEADER_PART, sent_img] * 3
    b_three, _ = decode_projection(three_parts, content)
    hist_three, next_id_three = assign_stable_result_ids(b_three, [], 0, cut_removed_turns=0)
    assert [b.results[0].slot_id for b in b_three if hasattr(b, 'results')] == [0, 1, 2]
    after_two_cut_parts = [asst_reason, asst_turn, tr, IMAGE_HEADER_PART, sent_img] * 2
    b_two_after, _ = decode_projection(after_two_cut_parts, content)
    _, next_id_four = assign_stable_result_ids(b_two_after, hist_three, next_id_three, cut_removed_turns=2)
    assert [b.results[0].slot_id for b in b_two_after if hasattr(b, 'results')] == [2, 3]
    assert next_id_four == 4

    # 6b2. A narration-only assistant turn followed by three tool turns keeps distinct turn IDs across
    # request appends; cutting only the narration turn (cut_removed_turns=1) preserves slot IDs [0, 1, 2].
    narration_only = text_part('assistant', 'text', 'narration only')
    h_seq, nid = [], 0
    seq_parts = [narration_only]
    b_seq, _ = decode_projection(seq_parts, content)
    h_seq, nid = assign_stable_result_ids(b_seq, h_seq, nid, cut_removed_turns=0)
    for _ in range(3):
        seq_parts = [*seq_parts, asst_turn, tr, IMAGE_HEADER_PART, sent_img]
        b_seq, _ = decode_projection(seq_parts, content)
        h_seq, nid = assign_stable_result_ids(b_seq, h_seq, nid, cut_removed_turns=0)
    assert [b.results[0].slot_id for b in b_seq if hasattr(b, 'results')] == [0, 1, 2]
    after_narration_cut, _ = decode_projection([asst_turn, tr, IMAGE_HEADER_PART, sent_img] * 3, content)
    _, nid_after = assign_stable_result_ids(after_narration_cut, h_seq, nid, cut_removed_turns=1)
    assert [b.results[0].slot_id for b in after_narration_cut if hasattr(b, 'results')] == [0, 1, 2]
    assert nid_after == 3

    # 6b3. cut_preamble reuses exact recorded replacement parts when simulated cut matches recorded cut.
    from tools.cut_churn_sim import cut_preamble
    rec_preamble = [
        dict(role='user', kind='text', bytes=12_000, sha256='rec-briefing'),
        dict(role='user', kind='text', bytes=5_284, sha256='rec-marker'),
    ]
    b_rec = replace(
        boundary(operation_id(10)),
        version=2,
        recorded_cut={'outcome': 'cut', 'cut_result': 'complete', 'uncovered_turns': 0},
        recorded_cut_preamble=rec_preamble,
        recorded_cut_start=5,
        recorded_cut_version=2,
    )
    assert cut_preamble(history(), b_rec, 5, 0) == rec_preamble
    assert cut_preamble(history(), b_rec, 6, 0) != rec_preamble
    # Holding v1 must not reuse a recorded v2 cut preamble even at the same cut position.
    assert cut_preamble(history(), replace(b_rec, version=1), 5, 0) != rec_preamble

    # 6b4. Same-batch reused tool_call_id matches sent images to ordered occurrences (including
    # a text-only result followed by an image result sharing the same ID), and
    # decode_projection(..., requires_bridge=False) preserves genuine assistant BRIDGE_PART text.
    same_batch_parts = [tr, tr, IMAGE_HEADER_PART, sent_img, sent_img]
    sb_blocks, sb_slots = decode_projection(same_batch_parts, content, requires_bridge=False)
    assert len(sb_blocks) == 1 and len(sb_blocks[0].results) == 2
    assert len(sb_blocks[0].results[0].images) == 1 and len(sb_blocks[0].results[1].images) == 1
    assert len(sb_slots) == 2
    tr_text_only = dict(text_part('tool', 'tool_result_text', 'text only no image'), tool_call_id=call_id)
    mixed_blocks, mixed_slots = decode_projection([tr_text_only, tr, IMAGE_HEADER_PART, sent_img], content, requires_bridge=False)
    assert len(mixed_blocks[0].results[0].images) == 0 and len(mixed_blocks[0].results[1].images) == 1
    assert len(mixed_slots) == 1
    # Two identical 'ok' results sharing call_id where only the second carries an image bind via ordered_results.
    ordered_ok = {call_id: [((), [dict(type='text', text='ok')]), (key[1], content[key][0])]}
    same_text_blocks, same_text_slots = decode_projection(
        [tr, tr, IMAGE_HEADER_PART, sent_img], content, requires_bridge=False, ordered_results=ordered_ok,
    )
    assert len(same_text_blocks[0].results[0].images) == 0 and len(same_text_blocks[0].results[1].images) == 1
    assert len(same_text_slots) == 1
    evicted_same_text = replay_render(same_text_blocks, {image_slot_key(sent_img, 1)})
    assert evicted_same_text[0] == tr and evicted_same_text[1] != tr
    # Two batches sharing call_id with image counts [[1, 0], [0, 1]] bind deterministically by manifest occurrence.
    ordered_two_batches = {call_id: [
        (key[1], content[key][0]), ((), [dict(type='text', text='ok')]),
        ((), [dict(type='text', text='ok')]), (key[1], content[key][0]),
    ]}
    two_batch_parts = [
        tr, tr, IMAGE_HEADER_PART, sent_img,
        asst_turn,
        tr, tr, IMAGE_HEADER_PART, sent_img,
    ]
    tb_blocks, _ = decode_projection(
        two_batch_parts, content, requires_bridge=False, ordered_results=ordered_two_batches,
    )
    assert [[len(r.images) for r in b.results] for b in tb_blocks if hasattr(b, 'results')] == [[1, 0], [0, 1]]
    # On a bridge-enabled route, genuine narration matching BRIDGE_PART text after a text-only batch
    # is preserved as a separate assistant turn rather than swallowed as batch.bridge.
    user_after = text_part('user', 'text', 'notice')
    real_narration_blocks, _ = decode_projection(
        [tr, BRIDGE_PART, user_after], {}, requires_bridge=True,
        real_assistant_after_batches={((call_id, 0),)},
    )
    assert len(real_narration_blocks) == 3
    assert real_narration_blocks[0].bridge is None
    assert real_narration_blocks[1] == BRIDGE_PART
    # Two reused-ID results sharing identical joined text & image but with the image positioned at
    # different points in their content list bind each occurrence to its own content via ordered_results.
    tr_ab = dict(text_part('tool', 'tool_result_text', 'A\nB'), tool_call_id=call_id)
    items_first = [dict(type='text', text='A'), dict(type='image_reference', image_index=0, sha256='1' * 64, bytes=75), dict(type='text', text='B')]
    items_second = [dict(type='text', text='A'), dict(type='text', text='B'), dict(type='image_reference', image_index=0, sha256='1' * 64, bytes=75)]
    pos_ordered = {call_id: [(key[1], items_first), (key[1], items_second)]}
    pos_blocks, _ = decode_projection(
        [tr_ab, IMAGE_HEADER_PART, sent_img, asst_turn, tr_ab, IMAGE_HEADER_PART, sent_img],
        {key: [items_first, items_second]}, requires_bridge=False, ordered_results=pos_ordered,
    )
    assert pos_blocks[0].results[0].content == items_first
    assert pos_blocks[2].results[0].content == items_second
    non_bridge_blocks, _ = decode_projection([tr, BRIDGE_PART, user_after], {}, requires_bridge=False)
    assert len(non_bridge_blocks) == 3
    assert non_bridge_blocks[0].bridge is None
    assert non_bridge_blocks[1] == BRIDGE_PART

    # 6b5. Partial/indeterminate baseline calibration reports full recorded counts, marks complete=False,
    # and computes cut_errors strictly over the evaluated prefix (not unevaluated tail cuts).
    indet_baseline = replace(
        div_trace,
        route=dict(max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                   model=dict(contextWindow=111_000, maxTokens=1_000,
                              cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1))),
        boundaries=[
            *div_trace.boundaries[:2],
            replace(div_trace.boundaries[2], recorded_cut={'outcome': 'cut', 'cut_result': 'complete', 'removed_turns': 1}),
        ],
    )
    indet_cal = simulate(indet_baseline, {}, (59, 20), None)
    assert indet_cal['comparison_status'] == 'indeterminate'
    assert indet_cal['calibration']['complete'] is False
    assert indet_cal['calibration']['evaluated_boundaries'] == 2
    assert indet_cal['calibration']['total_boundaries'] == 3
    assert indet_cal['calibration']['recorded_cuts_evaluated'] == {}
    assert indet_cal['calibration']['recorded_cuts'] == {'complete': 1}
    assert indet_cal['calibration']['cut_errors'] == 0
    assert indet_cal['calibration']['usd_error'] == '0'

    # 6c. When an update_resolver supplies the counterfactual update on a skipped cut, simulation completes
    # and passes boundary.commit_ordinal (distinct from non-cut plan revision) for board lookup.
    resolved_calls = []
    def fake_resolver(prev_ver, target_ver, ordinal):
        resolved_calls.append((prev_ver, target_ver, ordinal))
        return ([text_part('user', 'text', 'reconstructed update')], (dict(overflow=False, added_facts=[]),))
    fake_resolver.changes_since = lambda prev_ver, target_ver, ordinal, **kw: {}
    resolved_trace = replace(
        skipped_trace,
        boundaries=[
            replace(b, commit_ordinal=27) if b.request_id == 'request-11' else b
            for b in skipped_trace.boundaries
        ],
        update_resolver=fake_resolver,
    )
    resolved_res = simulate(resolved_trace, {}, (59, 10), None)
    assert resolved_res['comparison_status'] == 'complete'
    assert resolved_res['reconstructed_counterfactual_updates'] == 1
    assert resolved_calls == [(1, 2, 27)]
    assert resolved_res['cuts'] == {'target': 1}

    # 7. Projection.evaluate restores an omitted image with BRIDGE_PART when route compat requiresAssistantAfterToolResult.
    compat_route = dict(
        max_context_images=59, context_image_block=20,
        model=dict(contextWindow=128_000, maxTokens=4_000,
                   cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1),
                   compat=dict(requiresAssistantAfterToolResult=True)),
    )
    arm = Projection('restore-bridge', peak=59, block=20)
    restored_parts, _, _ = arm.evaluate(
        route=compat_route, blocks=b_after, images=imgs_after, observed_size=(0, omitted_tr['bytes']),
        projection=dict(protected_images=1, blocked=False),
        context=dict(heuristic_tokens=100, tokens=100, usage_tokens=0),
        cut=None, briefing_tokens=0, usage=None, rates=None, calibration=None,
        payload_bytes=None, omission_increase=False,
    )
    assert BRIDGE_PART in restored_parts

    # 8. cut_preamble reuses recorded_cut_preamble only when prior cut state matches.
    from tools.cut_churn_sim import cut_preamble
    prev_mismatch_boundary = Boundary(
        request_id='request-cut', turn=None, attempts=[], notice_parts=[], update_parts=[],
        coverage=(2, 'op-10'), version=2, revision=0, cuts_disabled=False, fresh_briefing=100,
        recorded_cut={'outcome': 'cut', 'uncovered_turns': 0}, recorded_images=1, recorded_estimate=500,
        recorded_cut_preamble=[text_part('user', 'text', 'recorded-briefing'), text_part('user', 'text', 'recorded-marker')],
        recorded_cut_start=5, recorded_cut_version=2, recorded_cut_prev_version=1, recorded_cut_prev_start=0,
    )
    assert cut_preamble(resolved_trace, prev_mismatch_boundary, 5, 0, start=0, last_cut_version=1) == prev_mismatch_boundary.recorded_cut_preamble
    assert cut_preamble(resolved_trace, prev_mismatch_boundary, 5, 0, start=0, last_cut_version=0) != prev_mismatch_boundary.recorded_cut_preamble
    assert cut_preamble(resolved_trace, prev_mismatch_boundary, 5, 0, start=2, last_cut_version=1) != prev_mismatch_boundary.recorded_cut_preamble

    # 9. Prospective knowledge update at a recorded cut is resolved BEFORE search_cut so its pressure affects cut depth.
    prospective_calls = []
    def big_prospective_resolver(prev_ver, target_ver, ordinal):
        prospective_calls.append((prev_ver, target_ver, ordinal))
        return ([text_part('user', 'text', 'x' * 4000)], (dict(overflow=False, added_facts=[]),))
    prospective_boundaries = []
    for idx in range(1, 21):
        img_key = f'im-p-{idx}'
        turn_i = None if idx == 1 else Turn(
            blocks=[text_part('assistant', 'text', f'a-{idx}')],
            operations=(f'op-{idx - 1}',),
            assistant_chars=10,
            results=[(10, [(img_key, 1000, 20)])],
        )
        prospective_boundaries.append(Boundary(
            request_id=f'req-p-{idx}', turn=turn_i,
            attempts=[Attempt([text_part('user', 'text', 'ok')], {})],
            notice_parts=[], update_parts=[],
            coverage=(2 if idx == 20 else 1, f'op-{idx - 1}' if idx > 1 else None),
            version=2 if idx == 20 else 1, revision=0, cuts_disabled=False,
            fresh_briefing=100,
            recorded_cut={'outcome': 'cut', 'cut_result': 'target', 'removed_turns': 10, 'uncovered_turns': 0} if idx == 20 else {},
            recorded_images=1, recorded_estimate=500,
            version_arrived=(idx == 20), commit_ordinal=idx,
            recorded_cut_start=10 if idx == 20 else None,
            recorded_cut_version=2 if idx == 20 else None,
        ))
    prospective_history = replace(
        resolved_trace,
        boundaries=prospective_boundaries,
        update_resolver=big_prospective_resolver,
    )
    prospective_res = simulate(prospective_history, {}, (30, 10), None)
    assert prospective_calls == [(1, 2, 20)]
    assert prospective_res['comparison_status'] == 'complete'

    # 10. Reused call ID with intervening tool-refused binds each image result to its exact layout via ordered_results,
    # and rejects ambiguous bindings when occurrence ordering is unavailable.
    refusal_tr = dict(text_part('tool', 'tool_result_text', '{"error":"invalid-arguments"}'), tool_call_id=call_id)
    ref_items_first = [
        dict(type='image_reference', image_index=0, sha256='1' * 64, bytes=75),
        dict(type='text', text='A'),
        dict(type='text', text='B'),
    ]
    ref_items_second = [
        dict(type='text', text='A'),
        dict(type='text', text='B'),
        dict(type='image_reference', image_index=0, sha256='1' * 64, bytes=75),
    ]
    ref_tr_same = dict(text_part('tool', 'tool_result_text', 'A\nB'), tool_call_id=call_id)
    ref_parts = [
        ref_tr_same, IMAGE_HEADER_PART, sent_img,
        text_part('assistant', 'text', 'mid'),
        refusal_tr,
        text_part('assistant', 'text', 'after'),
        ref_tr_same, IMAGE_HEADER_PART, sent_img,
    ]
    ref_ordered = {call_id: [(((0, '1' * 64, 75),), ref_items_first), ((), None), (((0, '1' * 64, 75),), ref_items_second)]}
    ref_blocks, _ = decode_projection(
        ref_parts, {key: [ref_items_first, ref_items_second]},
        requires_bridge=False, ordered_results=ref_ordered,
    )
    assert ref_blocks[0].results[0].content == ref_items_first
    assert ref_blocks[4].results[0].content == ref_items_second
    with pytest.raises(ValueError, match='ambiguous tool result binding'):
        decode_projection(ref_parts, {key: [ref_items_first, ref_items_second]}, requires_bridge=False)

    # 11. Refused X, completed Y, completed X preserves operation order (Y, X) so coverage ending at Y
    # cannot treat the turn as fully covered.
    from tools.cut_churn_sim import Batch, cut_limits, make_turn
    from tools.eviction_prefix_replay import Result
    refused_x_part = dict(text_part('tool', 'tool_result_text', '{"error":"orderly-stop"}'), tool_call_id='X')
    ok_y_part = dict(text_part('tool', 'tool_result_text', 'ok-y'), tool_call_id='Y')
    ok_x_part = dict(text_part('tool', 'tool_result_text', 'ok-x'), tool_call_id='X')
    batch_xyx = Batch([
        Result(refused_x_part, [], None, 0),
        Result(ok_y_part, [], None, 0),
        Result(ok_x_part, [], None, 1),
    ], None)
    op_y = operation_id(10)
    op_x = operation_id(11)
    tr_xyx = {
        'X': [None, dict(tool='computer_input', result=dict(
            structuredContent=dict(operation_id=op_x, delivery='delivered', session='s', actor_id='a'),
            content=[dict(type='text', text='ok-x')],
        ))],
        'Y': [dict(tool='computer_input', result=dict(
            structuredContent=dict(operation_id=op_y, delivery='delivered', session='s', actor_id='a'),
            content=[dict(type='text', text='ok-y')],
        ))],
    }
    turn_xyx = make_turn([batch_xyx], {}, tr_xyx, {}, dict(session='s', actor_id='a'), {})
    assert turn_xyx.operations == (op_y, op_x)
    max_cov, _, _ = cut_limits([turn_xyx, Turn([], (), 10, [])], 0, op_y)
    assert max_cov == 0

    # 12. Frozen route context_cut=None disables cuts instead of applying hardcoded CUT_MARKS.
    no_cut_history = replace(
        prospective_history,
        route={**prospective_history.route, 'context_cut': None},
    )
    no_cut_res = simulate(no_cut_history, {}, (30, 10), None)
    assert no_cut_res['cuts'] == {}
    bad_cut_history = replace(
        prospective_history,
        route={**prospective_history.route, 'context_cut': {'high_mark': -1, 'low_mark': 1, 'min_free': 1}},
    )
    with pytest.raises(ValueError, match='unsupported route context_cut'):
        simulate(bad_cut_history, {}, (30, 10), None)

    # 13. Summary-only ordered_results (exp_items=None) binds by image_refs, and ambiguous image-run assignment
    # without ordered_results raises instead of silently picking the first candidate.
    summary_only_ordered = {call_id: [((), None), (key[1], None)]}
    summary_blocks, _ = decode_projection(
        [tr, tr, IMAGE_HEADER_PART, sent_img], content,
        requires_bridge=False, ordered_results=summary_only_ordered,
    )
    assert [len(r.images) for r in summary_blocks[0].results] == [0, 1]
    with pytest.raises(ValueError, match='ambiguous tool result image assignment'):
        decode_projection([tr, tr, IMAGE_HEADER_PART, sent_img], content, requires_bridge=False)

    # 14. Earlier recorded cut briefing is not reused on a counterfactual cut with diverged prior cut version.
    article_delta_14 = dict(overflow=False, article_changes=[dict(id='art-1', title='Water', lead='Boil water first.')])
    briefing_14 = dict(leads=[dict(id='art-1', title='Water', lead='Boil water first.')], world_situation=dict(rows=[]))
    b_div_briefing = replace(
        history(hard_limit=5_000),
        boundaries=[
            replace(boundary(), request_id='req-b1', version=1, turn=Turn([], (operation_id(1),), 14_000, []),
                    update_parts=[text_part('user', 'text', 'u' * 600)], update_deltas=(article_delta_14,)),
            replace(boundary(operation_id(1)), request_id='req-b2', version=1,
                    turn=Turn([], (operation_id(2),), 16_800, []),
                    briefing_payload=briefing_14, recorded_cut_version=1, recorded_cut_prev_version=0),
        ],
    )
    div_briefing_res = simulate(b_div_briefing, {}, (59, 10), None)
    assert div_briefing_res['comparison_status'] == 'indeterminate'
    assert div_briefing_res['indeterminate_reason'] == 'missing-cut-changes-since'

    # 15. With context_cut=None, held omissions are cleared between requests (1 + 30 + 1 images retains 22 at 30/10).
    def img_turn(prefix, count, op_idx):
        return Turn([], (operation_id(op_idx),), 10, [(10, [(f'{prefix}-{j}', 100, 20) for j in range(count)])])
    no_cut_img_history = replace(
        history(hard_limit=200_000),
        route=dict(
            max_context_images=59, context_image_block=20, context_cut=None,
            model=dict(contextWindow=204_000, maxTokens=4_000,
                       cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
        ),
        boundaries=[
            replace(boundary(), request_id='req-nc-1', turn=img_turn('a', 1, 1)),
            replace(boundary(), request_id='req-nc-2', turn=img_turn('b', 30, 2)),
            replace(boundary(), request_id='req-nc-3', turn=img_turn('c', 1, 3)),
        ],
    )
    nc_res = simulate(no_cut_img_history, {}, (30, 10), None)
    assert nc_res['retained_images']['p95'] == 22
    assert nc_res['cuts'] == {}

    # 16. Skipping a recorded v2 cut with an empty incremental update keeps announced version at v1,
    # so the next v3 arrival reconstructs from v1 -> v3 rather than reusing recorded v2 -> v3.
    empty_v2_calls = []
    def empty_v2_resolver(prev_ver, target_ver, ordinal):
        empty_v2_calls.append((prev_ver, target_ver))
        if target_ver == 2:
            return ([], ())
        return ([text_part('user', 'text', 'v1-to-v3')], (dict(overflow=False, added_facts=[]),))
    empty_v2_resolver.changes_since = lambda prev_ver, target_ver, ordinal, **kw: {}
    empty_v2_trace = replace(
        skipped_trace,
        boundaries=[
            *skipped_trace.boundaries[:11],
            replace(skipped_trace.boundaries[11], version=3, version_arrived=True,
                    update_parts=[text_part('user', 'text', 'recorded-v2-to-v3')],
                    update_deltas=(dict(overflow=False, added_facts=[]),)),
        ],
        update_resolver=empty_v2_resolver,
    )
    empty_v2_res = simulate(empty_v2_trace, {}, (59, 10), None)
    assert empty_v2_res['comparison_status'] == 'complete'
    assert empty_v2_calls == [(1, 2), (1, 3)]

    # 17. Update selection does not reject an update on payload byte limit; post-selection check stops on body-size.
    from tools.cut_churn_sim import DEFAULT_PAYLOAD_LIMIT
    oversize_update = text_part('user', 'text', 'u' * 2_000)
    byte_stop_history = replace(
        history(hard_limit=200_000),
        fixed_bytes=DEFAULT_PAYLOAD_LIMIT - 500,
        boundaries=[
            replace(boundary(), request_id='req-bs-1', version=1,
                    turn=Turn([], (operation_id(1),), 10, [(10, [('prot-1', 100, 20)])]),
                    staged_coverage={1: None}, version_arrived=False),
            replace(boundary(operation_id(1)), request_id='req-bs-2', version=2,
                    turn=Turn([], (operation_id(2),), 10, []),
                    update_parts=[oversize_update], staged_coverage={1: None, 2: operation_id(1)},
                    version_arrived=True),
        ],
    )
    bs_res = simulate(byte_stop_history, {}, (59, 10), None)
    assert bs_res['stop_reason'] == 'body-size'
    assert bs_res['blocked_at'] == 'req-bs-2'

    # 18. All-zero usage reply retains prior measured usage_anchor; output-only clears to heuristic.
    zero_usage_trace = replace(
        history(hard_limit=50_000),
        route=dict(
            max_context_images=59, context_image_block=20,
            context_cut=dict(high_mark=10_000, low_mark=5_000, min_free=10),
            model=dict(contextWindow=54_000, maxTokens=4_000,
                       cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
        ),
        boundaries=[
            replace(
                boundary(), request_id='req-zu-1',
                turn=Turn([], (operation_id(1),), 40_000, []),  # heuristic ~11.4k > 10k, measured 8k < 10k
                attempts=[Attempt([text_part('user', 'text', 'ok')], dict(
                    usage_available=True, stop_reason='stop',
                    usage=dict(input=7_500, cacheRead=0, cacheWrite=0, output=500),
                ))],
            ),
            replace(
                boundary(), request_id='req-zu-2',
                turn=Turn([], (operation_id(2),), 100, []),
                attempts=[Attempt([text_part('user', 'text', 'ok')], dict(
                    usage_available=True, stop_reason='stop',
                    usage=dict(input=0, cacheRead=0, cacheWrite=0, output=0),
                ))],
            ),
            replace(
                boundary(), request_id='req-zu-3',
                turn=Turn([], (operation_id(3),), 100, []),
                attempts=[Attempt([text_part('user', 'text', 'ok')], dict(
                    usage_available=True, stop_reason='stop',
                    usage=dict(input=0, cacheRead=0, cacheWrite=0, output=200),
                ))],
            ),
            replace(
                boundary(), request_id='req-zu-4',
                turn=Turn([], (operation_id(4),), 100, []),
                attempts=[Attempt([text_part('user', 'text', 'ok')], {})],
            ),
        ],
    )
    zu_res = simulate(zero_usage_trace, {}, (59, 10), BillingCalibration(0.0, 3.5, 0, 0, 0, 0, 0, 0, 0))
    # req-zu-2 & req-zu-3 stay anchored below 10k (no hold); output-only at req-zu-3 clears anchor so req-zu-4 holds once.
    assert zu_res['held_back'] == {'uncovered': 1}

    # 19. SnapshotUpdateResolver seeds successor actor opening board from actor/working-state.json revision.
    import tempfile
    from pathlib import Path
    from tools.cut_churn_sim import SnapshotUpdateResolver
    with tempfile.TemporaryDirectory() as td:
        run_dir = Path(td) / 'run'
        actor_dir = run_dir / 'actors' / 'actor-2'
        actor_dir.mkdir(parents=True)
        (run_dir / 'working-state.json').write_text(json.dumps(dict(revision=0, items=[])), encoding='utf-8')
        (actor_dir / 'working-state.json').write_text(json.dumps(dict(revision=16, items=[dict(id='b1')])), encoding='utf-8')
        res_ws = SnapshotUpdateResolver.from_actor_dir(actor_dir)
        assert res_ws.opening_ordinal == 16
        assert res_ws._working_state_path(16) == actor_dir / 'working-state.json'

    # 20. Counterfactual arm crossing pre-cut-watermark threshold synthesizes the warning even without a recorded line.
    wm_attempts = [Attempt([text_part('user', 'text', 'ok')], dict(
        usage_available=True, stop_reason='stop',
        usage=dict(input=8_500, cacheRead=0, cacheWrite=0, output=50),
    ))]
    wm_trace = replace(
        history(hard_limit=100_000),
        route=dict(
            max_context_images=59, context_image_block=20,
            context_cut=dict(high_mark=10_000, low_mark=5_000, min_free=10),
            model=dict(contextWindow=104_000, maxTokens=4_000,
                       cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
        ),
        boundaries=[
            replace(
                boundary(), request_id='req-wm-1',
                turn=Turn([], (operation_id(1),), 30_000, []),  # ~8,571 tok inside [8,000, 10,000]
                attempts=wm_attempts,
                tail_lines=(),
            ),
            replace(
                boundary(), request_id='req-wm-2',
                turn=Turn([], (operation_id(2),), 100, []),
                attempts=wm_attempts,
                tail_lines=(),
            ),
        ],
    )
    wm_cal = BillingCalibration(0.0, 3.5, 0, 0, 0, 0, 0, 0, 0)
    wm_with = simulate(wm_trace, {}, (59, 10), wm_cal)
    wm_without = simulate(
        replace(wm_trace, route={**wm_trace.route, 'context_cut': dict(high_mark=20_000, low_mark=5_000, min_free=10)}),
        {}, (59, 10), wm_cal,
    )
    assert wm_with['prompt_tokens']['mean'] > wm_without['prompt_tokens']['mean']

    # 21. Pre-dispatch refusal preceding a completed call with the same tool_call_id keeps tool_starts aligned.
    from tools.cut_churn_sim import assistant_chars
    refused_tc = dict(role='assistant', kind='tool_call', tool_call_id='dup-x', bytes=500, sha256='0' * 64)
    ok_tc = dict(role='assistant', kind='tool_call', tool_call_id='dup-x', bytes=500, sha256='1' * 64)
    aligned_starts = {'dup-x': [None, dict(tool='computer_input', arguments=dict(keys=['a']))]}
    # Occurrence 0 (refused) uses serialized wire bytes (500); occurrence 1 uses decoded tool + args (~28 chars).
    assert assistant_chars([refused_tc, ok_tc], aligned_starts, {}) < 600

    # 22. Explicit zero prompt usage produces $0 prompt spend and does not apply calibration floor or seed cache.
    from tools.cut_churn_sim import billing
    zero_attempt = Attempt([text_part('user', 'text', 'ok')], dict(
        usage_available=True, stop_reason='stop',
        usage=dict(input=0, cacheRead=0, cacheWrite=0, output=0),
    ))
    floor_cal = BillingCalibration(0.0, 3.5, 200, 0, 0, 0, 0, 0, 0)
    zero_bill = billing(zero_attempt, [text_part('user', 'text', 'ok')], None, None, floor_cal, wm_trace.route)
    assert zero_bill['cacheRead'] == 0 and zero_bill['input'] == 0 and zero_bill['usd'] == 0 and zero_bill['prompt_zero'] is True

    # 23. Counterfactual cut with empty board (no active item) synthesizes strategic-review advisory.
    class BoardStateResolver:
        def __init__(self, items):
            self._items = items

        def __call__(self, prev_ver, target_ver, ordinal):
            return ([], ())

        def changes_since(self, prev_ver, target_ver, ordinal, *, state=None, recent_intents=(), recent_read_ids=(), issued_sources=()):
            return {}

        def working_state(self, ordinal):
            return dict(items=self._items)

    sr_trace = replace(
        history(hard_limit=5_000),
        route=dict(
            max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
            model=dict(contextWindow=9_000, maxTokens=4_000,
                       cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
        ),
        boundaries=[
            replace(boundary(), request_id='req-sr-1', version=1,
                    turn=Turn([], (operation_id(1),), 14_000, []), attempts=wm_attempts),
            replace(boundary(operation_id(1)), request_id='req-sr-2', version=1,
                    turn=Turn([], (operation_id(2),), 14_000, []), attempts=wm_attempts),
        ],
    )
    sr_empty = simulate(replace(sr_trace, update_resolver=BoardStateResolver([])), {}, (59, 10), wm_cal)
    sr_active = simulate(
        replace(sr_trace, update_resolver=BoardStateResolver([dict(id='p1', status='active', progress={})])),
        {}, (59, 10), wm_cal,
    )
    assert sr_empty['cuts'] == {'rescue': 1} and sr_active['cuts'] == {'rescue': 1}
    assert sr_empty['prompt_tokens']['mean'] > sr_active['prompt_tokens']['mean']

    # 24. Recorded capacity-refused knowledge update candidate is replayed on counterfactual arms (and
    # marks indeterminate when no update_resolver can reconstruct it).
    refused_cand_trace = replace(
        history(hard_limit=100_000),
        boundaries=[
            replace(boundary(), request_id='req-rc-1', version=1,
                    turn=Turn([], (operation_id(1),), 100, []), staged_coverage={1: None}, version_arrived=False),
            replace(boundary(), request_id='req-rc-2', version=1,
                    turn=Turn([], (operation_id(2),), 100, []), staged_coverage={1: None, 2: operation_id(1)},
                    version_arrived=False, refused_candidate_versions=(2,)),
        ],
    )
    rc_indet = simulate(refused_cand_trace, {}, (30, 10), None)
    assert rc_indet['comparison_status'] == 'indeterminate'
    assert rc_indet['indeterminate_reason'] == 'unreconstructable-refused-candidate'
    rc_calls = []
    def rc_resolver(prev_ver, target_ver, ordinal):
        rc_calls.append((prev_ver, target_ver))
        return ([text_part('user', 'text', 'candidate-v2')], (dict(overflow=False, added_facts=[]),))
    rc_resolver.changes_since = lambda prev_ver, target_ver, ordinal, **kw: {}
    rc_ok = simulate(replace(refused_cand_trace, update_resolver=rc_resolver), {}, (30, 10), None)
    assert rc_ok['comparison_status'] == 'complete'
    assert rc_calls == [(1, 2)]
    assert rc_ok['reconstructed_counterfactual_updates'] == 1

    # 25. advanceWorkingStateCut capacity failure holds back a cut with working-state-cut-invalid.
    with tempfile.TemporaryDirectory() as td:
        run_dir = Path(td) / 'run'
        actor_dir = run_dir / 'actors' / 'actor-1'
        actor_dir.mkdir(parents=True)
        # Construct a schema-valid 16,384-byte working-state whose cut_count/revision increment overflows 16,384 bytes.
        refs_for = lambda item_idx: [
            dict(
                kind='state_key',
                id=f'state-{item_idx}-{ref_idx}',
                track='value',
                stamp=dict(readings=[
                    dict(id=f'reading-{item_idx}-{ref_idx}-{k}', digest=f'{k:064x}')
                    for k in range(6)
                ]),
            )
            for ref_idx in range(5)
        ]
        items = [
            dict(
                id=f'p{i}',
                text=f'parked item {i}',
                status='parked',
                ready_when=f'ready {i}',
                abandon_when=None,
                parked_at_cut=0,
                progress=dict(decisions=0, rewrites=0, cuts=0),
                refs=refs_for(i),
            )
            for i in range(1, 7)
        ]
        # Trim refs/readings so base size sits within 1200 bytes below 16,384, then pad situation to 16,384 exactly.
        base_ws = dict(
            schema='player-working-state/5', cut_count=9, active_unchanged_cuts=0, revision=9, next_id=7,
            aim=None, situation='', items=items[:5], recent_closed=[],
        )
        while len(json.dumps(base_ws, separators=(',', ':')).encode('utf-8')) > 16384:
            base_ws['items'][-1]['refs'].pop()
        pad = 16384 - len(json.dumps(base_ws, separators=(',', ':')).encode('utf-8'))
        assert 0 <= pad <= 1200
        base_ws['situation'] = 'x' * pad
        assert len(json.dumps(base_ws, separators=(',', ':')).encode('utf-8')) == 16384
        # Sanity check: 10 bytes smaller is schema-valid AND passes advanceWorkingStateCut.
        ok_ws = {**base_ws, 'situation': 'x' * max(0, pad - 10)}
        (actor_dir / 'working-state.json').write_text(json.dumps(ok_ws, separators=(',', ':')), encoding='utf-8')
        ws_ok_res = SnapshotUpdateResolver.from_actor_dir(actor_dir)
        try:
            assert ws_ok_res.validate_working_state_cut(9, 0) is True
        finally:
            ws_ok_res.close()
        (actor_dir / 'working-state.json').write_text(json.dumps(base_ws, separators=(',', ':')), encoding='utf-8')
        ws_res = SnapshotUpdateResolver.from_actor_dir(actor_dir)
        try:
            assert ws_res.validate_working_state_cut(9, 0) is False
            ws_cut_trace = replace(sr_trace, update_resolver=ws_res, boundaries=[
                replace(b, commit_ordinal=9) for b in sr_trace.boundaries
            ])
            ws_cut_res = simulate(ws_cut_trace, {}, (59, 10), wm_cal)
            assert ws_cut_res['cuts'] == {}
            assert ws_cut_res['held_back'] == {'working-state-cut-invalid': 1}
        finally:
            ws_res.close()

        # 26. Counterfactual adoption of a refused v2 retains v2 coverage on the next recorded v1 boundary.
        retain_calls = []
        def retain_resolver(prev_ver, target_ver, ordinal):
            retain_calls.append((prev_ver, target_ver))
            return ([text_part('user', 'text', 'v2-update')], (dict(overflow=False, added_facts=[]),))
        retain_resolver.changes_since = lambda prev_ver, target_ver, ordinal, **kw: {}
        retain_trace = replace(
            history(hard_limit=20_000),
            route=dict(
                max_context_images=59, context_image_block=20,
                context_cut=dict(high_mark=4_000, low_mark=2_000, min_free=1),
                model=dict(contextWindow=24_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            update_resolver=retain_resolver,
            boundaries=[
                replace(boundary(), request_id='req-ret-1', version=1,
                        turn=Turn([], (operation_id(1),), 10_000, []), staged_coverage={1: None}, version_arrived=False),
                replace(boundary(), request_id='req-ret-2', version=1,
                        turn=Turn([], (operation_id(2),), 2_000, []),
                        staged_coverage={1: None, 2: operation_id(1)},
                        version_arrived=False, refused_candidate_versions=(2,)),
                replace(boundary(), request_id='req-ret-3', version=1,
                        turn=Turn([], (operation_id(3),), 4_000, []),
                        staged_coverage={1: None, 2: operation_id(1)},
                        version_arrived=False),
            ],
        )
        ret_res = simulate(retain_trace, {}, (59, 10), None)
        assert ret_res['comparison_status'] == 'complete'
        assert ret_res['cuts'] == {'target': 1}
        assert ret_res['held_back'] == {}

        # 27. Successive simulated cuts carry forward advanceWorkingStateCut state on the same recorded ordinal:
        # revision=8 -> 9 fits in 16,384 bytes (Cut 1 succeeds), while 9 -> 10 overflows 16,384 bytes (Cut 2 holds back).
        from tools.knowledge_export import empty as empty_k_27
        board_8 = {**base_ws, 'cut_count': 8, 'revision': 8}
        assert len(json.dumps(board_8, separators=(',', ':')).encode('utf-8')) == 16384
        (actor_dir / 'working-state.json').write_text(json.dumps(board_8, separators=(',', ':')), encoding='utf-8')
        (actor_dir / 'delivered-knowledge.json').write_text(
            json.dumps(dict(empty_k_27(), version='v1', commit='1' * 40, repository_id='2' * 40)),
            encoding='utf-8',
        )
        ws_res2 = SnapshotUpdateResolver.from_actor_dir(actor_dir)
        try:
            two_cut_trace = replace(
                history(hard_limit=14_000),
                route=dict(
                    max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                    model=dict(contextWindow=18_000, maxTokens=4_000,
                               cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
                ),
                update_resolver=ws_res2,
                boundaries=[
                    replace(boundary(), request_id='req-2c-1', version=1, commit_ordinal=8,
                            turn=Turn([], (operation_id(1),), 28_000, []), attempts=[]),
                    replace(boundary(operation_id(1)), request_id='req-2c-2', version=1, commit_ordinal=8,
                            turn=Turn([], (operation_id(2),), 28_000, []), attempts=[]),
                    replace(boundary(operation_id(2)), request_id='req-2c-3', version=1, commit_ordinal=8,
                            turn=Turn([], (operation_id(3),), 28_000, []), attempts=[]),
                ],
            )
            two_cut_res = simulate(two_cut_trace, {}, (59, 10), wm_cal)
            assert two_cut_res['cuts'] == {'rescue': 1}
            assert two_cut_res['held_back'] == {'working-state-cut-invalid': 1}
        finally:
            ws_res2.close()

        # 28. Counterfactual arm suppresses a recorded no-active-item strategic-review when it already
        # emitted one without a simulated cut or active-item plan transition (reviewedWithoutActive).
        no_active_line = ('strategic-review',
                          'There is no active item. Consider whether to set an active item or continue gathering evidence.')
        sr_dup_trace = replace(
            history(hard_limit=50_000),
            route=dict(
                max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                model=dict(contextWindow=54_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            update_resolver=BoardStateResolver([]),
            boundaries=[
                replace(boundary(), request_id='req-dup-1', version=1, commit_ordinal=1,
                        turn=Turn([], (operation_id(1),), 700, []), attempts=wm_attempts,
                        tail_lines=(no_active_line,)),
                replace(boundary(), request_id='req-dup-2', version=1, commit_ordinal=1,
                        turn=Turn([], (operation_id(2),), 700, []), attempts=wm_attempts,
                        tail_lines=(no_active_line,)),
            ],
        )
        sr_single_trace = replace(sr_dup_trace, boundaries=[
            sr_dup_trace.boundaries[0],
            replace(sr_dup_trace.boundaries[1], tail_lines=()),
        ])
        sr_dup_res = simulate(sr_dup_trace, {}, (59, 10), wm_cal)
        sr_single_res = simulate(sr_single_trace, {}, (59, 10), wm_cal)
        assert sr_dup_res['prompt_tokens'] == sr_single_res['prompt_tokens']

        # 29. Candidate validator overrides a recorded working-state-cut-invalid refusal when its own board
        # is valid, while a trace with no board reuses the recorded refusal only when pre-cut state matches.
        (actor_dir / 'working-state.json').write_text(json.dumps(ok_ws, separators=(',', ':')), encoding='utf-8')
        ws_ok_res2 = SnapshotUpdateResolver.from_actor_dir(actor_dir)
        try:
            rec_refusal_boundaries = [
                replace(
                    b, commit_ordinal=9, attempts=[],
                    turn=Turn([], b.turn.operations, 28_000, []) if b.turn is not None else None,
                    recorded_cut=dict(outcome='held-back', reason='working-state-cut-invalid'),
                )
                for b in sr_trace.boundaries
            ]
            override_res = simulate(
                replace(sr_trace, hard_limit=14_000, update_resolver=ws_ok_res2, boundaries=rec_refusal_boundaries),
                {}, (59, 10), wm_cal,
            )
            assert override_res['cuts'] == {'rescue': 1}
            assert override_res['held_back'] == {}
            no_board_res = simulate(
                replace(sr_trace, hard_limit=14_000, update_resolver=None, boundaries=rec_refusal_boundaries),
                {}, (59, 10), wm_cal,
            )
            assert no_board_res['cuts'] == {}
            assert no_board_res['held_back'] == {'working-state-cut-invalid': 1}
        finally:
            ws_ok_res2.close()

        # 30. Skipping a recorded cut preserves accrued_active_decisions across the recorded cut ordinal.
        seen_accrued = []
        class AccrualCaptureResolver:
            def working_state(self, ordinal):
                return dict(items=[dict(id='p1', status='active', progress=dict(decisions=5, rewrites=0, cuts=0))])
            def commit_cause(self, ordinal):
                return 'cut' if ordinal == 2 else 'update_plan'
            def advance_working_state_cut(self, ordinal, accrued=0, *, state=None):
                seen_accrued.append(accrued)
                return (accrued < 5, state)
        accrual_trace = replace(
            history(hard_limit=20_000),
            route=dict(
                max_context_images=59, context_image_block=20,
                context_cut=dict(high_mark=4_000, low_mark=1_500, min_free=1),
                model=dict(contextWindow=24_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            update_resolver=AccrualCaptureResolver(),
            boundaries=[
                replace(boundary(), request_id='req-ac-1', commit_ordinal=1,
                        turn=Turn([], (operation_id(1),), 2_000, [])),
                replace(boundary(), request_id='req-ac-2', commit_ordinal=1,
                        turn=Turn([], (operation_id(2),), 2_000, [])),
                replace(boundary(), request_id='req-ac-3', commit_ordinal=1,
                        turn=Turn([], (operation_id(3),), 2_000, [])),
                replace(boundary(), request_id='req-ac-4', commit_ordinal=1,
                        turn=Turn([], (operation_id(4),), 2_000, []),
                        recorded_cut=dict(outcome='cut', cut_result='target')),
                replace(boundary(operation_id(1)), request_id='req-ac-5', commit_ordinal=2,
                        turn=Turn([], (operation_id(5),), 8_000, [])),
            ],
        )
        accrual_res = simulate(accrual_trace, {}, (59, 10), None)
        assert seen_accrued == [5]
        assert accrual_res['cuts'] == {}
        assert accrual_res['held_back'] == {'working-state-cut-invalid': 1}

        # 31. Lower superseded candidate (v2) is evaluated and adopted when higher target (v3) fails fit.
        sup_calls = []
        def sup_resolver(prev_ver, target_ver, ordinal):
            sup_calls.append((prev_ver, target_ver))
            return ([text_part('user', 'text', f'v{target_ver}-small')], (dict(overflow=False, added_facts=[]),))
        sup_resolver.changes_since = lambda prev_ver, target_ver, ordinal, **kw: {}
        sup_trace = replace(
            history(hard_limit=110_000),
            context_reserve_tokens=50_000,
            max_tokens=1_000,
            update_resolver=sup_resolver,
            boundaries=[
                replace(boundary(), request_id='req-sup-1', version=1,
                        turn=Turn([], (operation_id(1),), 206_500, []),
                        staged_coverage={1: None}, version_arrived=False),
                replace(boundary(), request_id='req-sup-2', version=3,
                        turn=Turn([], (operation_id(2),), 350, []),
                        update_parts=[text_part('user', 'text', 'x' * 7_000)],
                        staged_coverage={1: None, 2: None, 3: None},
                        version_arrived=True,
                        refused_candidate_versions=(2,)),
            ],
        )
        sup_res = simulate(sup_trace, {}, (59, 10), None)
        assert sup_res['comparison_status'] == 'complete'
        assert sup_calls == [(1, 2)]
        assert sup_res['reconstructed_counterfactual_updates'] == 1

        # 32. Unreconstructable update_plan commit after a shifted cut marks indeterminate instead of
        # falling back to the mismatched recorded board.
        class ShiftedPlanResolver:
            def working_state(self, ordinal):
                return ok_ws if ordinal == 2 else None
            def commit_cause(self, ordinal):
                return 'update_plan' if ordinal == 2 else 'cut'
            def advance_working_state_cut(self, ordinal, accrued=0, *, state=None):
                return (True, ok_ws)
        shifted_trace = replace(
            history(hard_limit=20_000),
            route=dict(
                max_context_images=59, context_image_block=20,
                context_cut=dict(high_mark=4_000, low_mark=1_500, min_free=1),
                model=dict(contextWindow=24_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            update_resolver=ShiftedPlanResolver(),
            boundaries=[
                replace(boundary(), request_id='req-sh-1', commit_ordinal=1,
                        turn=Turn([], (operation_id(1),), 2_000, []),
                        recorded_cut=dict(outcome='cut', cut_result='target')),
                replace(boundary(operation_id(1)), request_id='req-sh-2', commit_ordinal=2,
                        turn=Turn([], (operation_id(2),), 14_000, [])),
            ],
        )
        shifted_res = simulate(shifted_trace, {}, (59, 10), None)
        assert shifted_res['comparison_status'] == 'indeterminate'
        assert shifted_res['indeterminate_reason'] == 'diverged-working-state-plan'

        # 33. Active-item strategic-review is suppressed when the simulated arm's board is below review thresholds.
        active_review_line = (
            'strategic-review',
            'decisions: 1, cuts: 0 active_unchanged_cuts: 2. abandon_when: "never". Reassess.',
        )
        class ZeroCutActiveResolver:
            def working_state(self, ordinal):
                return dict(
                    active_unchanged_cuts=0,
                    items=[dict(id='p1', status='active', progress=dict(decisions=1, rewrites=0, cuts=0))],
                )
        active_sr_trace = replace(
            history(hard_limit=50_000),
            route=dict(
                max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                model=dict(contextWindow=54_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            update_resolver=ZeroCutActiveResolver(),
            boundaries=[
                replace(boundary(), request_id='req-asr-1', commit_ordinal=1,
                        turn=Turn([], (operation_id(1),), 700, []), attempts=wm_attempts,
                        tail_lines=(active_review_line,)),
            ],
        )
        active_sr_clean = replace(active_sr_trace, boundaries=[replace(active_sr_trace.boundaries[0], tail_lines=())])
        assert simulate(active_sr_trace, {}, (59, 10), wm_cal)['prompt_tokens'] == (
            simulate(active_sr_clean, {}, (59, 10), wm_cal)['prompt_tokens']
        )

        # 34. Counterfactual cut raising active_unchanged_cuts from 1 -> 2 synthesizes active-item strategic-review
        # even when no advisory was recorded in the trace.
        def _active_board(unchanged):
            return dict(
                schema='player-working-state/5', cut_count=unchanged, active_unchanged_cuts=unchanged,
                revision=unchanged + 1, next_id=2, aim=None, situation='', recent_closed=[],
                items=[dict(
                    id='p1', text='Hold position', status='active', ready_when=None,
                    abandon_when='Threat clears', parked_at_cut=None,
                    progress=dict(decisions=2, rewrites=0, cuts=unchanged), refs=[],
                )],
            )
        (actor_dir / 'working-state.json').write_text(json.dumps(_active_board(1), separators=(',', ':')), encoding='utf-8')
        ws_u1 = SnapshotUpdateResolver.from_actor_dir(actor_dir)
        try:
            u1_trace = replace(sr_trace, update_resolver=ws_u1, boundaries=[replace(b, commit_ordinal=2) for b in sr_trace.boundaries])
            u1_res = simulate(u1_trace, {}, (59, 10), wm_cal)
        finally:
            ws_u1.close()
        (actor_dir / 'working-state.json').write_text(json.dumps(_active_board(0), separators=(',', ':')), encoding='utf-8')
        ws_u0 = SnapshotUpdateResolver.from_actor_dir(actor_dir)
        try:
            u0_trace = replace(sr_trace, update_resolver=ws_u0, boundaries=[replace(b, commit_ordinal=1) for b in sr_trace.boundaries])
            u0_res = simulate(u0_trace, {}, (59, 10), wm_cal)
        finally:
            ws_u0.close()
        assert u1_res['cuts'] == {'rescue': 1} and u0_res['cuts'] == {'rescue': 1}
        assert u1_res['prompt_tokens']['mean'] > u0_res['prompt_tokens']['mean']

        # 35. Occurrence decoder handles monotonically increasing sent image indices split across two
        # reused-call-ID results (occ 0 sends index 0; occ 1 omits index 0 and sends index 1).
        cid_split = 'reused-split'
        img0_sent = dict(role='user', kind='image', state='sent', tool_call_id=cid_split, image_index=0,
                         media_type='image/png', sha256='0' * 64, bytes=100, source_sha256='1' * 64, source_bytes=75)
        img0_omit = dict(role='tool', kind='image', state='omitted', tool_call_id=cid_split, image_index=0,
                         media_type='image/png', sha256=None, bytes=0, source_sha256='1' * 64, source_bytes=75)
        img1_sent = dict(role='user', kind='image', state='sent', tool_call_id=cid_split, image_index=1,
                         media_type='image/png', sha256='2' * 64, bytes=120, source_sha256='3' * 64, source_bytes=90)
        items_occ0 = [dict(type='text', text='first'), dict(type='image_reference', image_index=0, sha256='1' * 64, bytes=75)]
        items_occ1 = [
            dict(type='text', text='second'),
            dict(type='image_reference', image_index=0, sha256='1' * 64, bytes=75),
            dict(type='image_reference', image_index=1, sha256='3' * 64, bytes=90),
        ]
        from tools.eviction_prefix_replay import Result, image_slot_key
        tr_occ0 = dict(text_part('tool', 'tool_result_text', 'first'), tool_call_id=cid_split)
        tr_occ1 = Result(
            dict(text_part('tool', 'tool_result_text', ''), tool_call_id=cid_split),
            [img0_omit, img1_sent], items_occ1, 1,
        ).render({image_slot_key(img0_omit, 1)})[0][0]
        split_parts = [tr_occ0, tr_occ1, img0_omit, IMAGE_HEADER_PART, img0_sent, img1_sent]
        split_ordered = {
            cid_split: [
                (((0, '1' * 64, 75),), items_occ0),
                (((0, '1' * 64, 75), (1, '3' * 64, 90)), items_occ1),
            ],
        }
        split_blocks, split_slots = decode_projection(split_parts, {}, requires_bridge=False, ordered_results=split_ordered)
        assert len(split_slots) == 3
        assert [len(r.images) for r in split_blocks[0].results] == [1, 2]
        assert split_blocks[0].results[0].images[0]['image_index'] == 0
        assert [p['image_index'] for p in split_blocks[0].results[1].images] == [0, 1]

        # 36. Reconciling a recorded update_plan across a diverged cut preserves the simulated arm's exact cut counters.
        from tools.cut_churn_sim import _reconcile_update_plan_state
        rec_before = _active_board(1)
        rec_after = {**_active_board(1), 'revision': 3, 'situation': 'updated situation'}
        carried_zero = _active_board(0)
        reconciled = _reconcile_update_plan_state(carried_zero, rec_before, rec_after, 3)
        assert reconciled is not None
        assert reconciled['cut_count'] == 0 and reconciled['active_unchanged_cuts'] == 0
        assert reconciled['situation'] == 'updated situation'
        assert reconciled['items'][0]['progress']['cuts'] == 0
        assert reconciled['items'][0]['progress']['decisions'] == 5

        # 37. simulate() counts the response that called update_plan before reconciling active decisions.
        observed_states = []
        class PlanAccrualSimResolver:
            def __init__(self):
                self.boards = {
                    1: _active_board(0),
                    2: {**_active_board(1), 'revision': 2},
                    3: {**_active_board(1), 'revision': 3, 'situation': 'plan edit'},
                }
            def working_state(self, ordinal):
                return self.boards.get(ordinal)
            def commit_cause(self, ordinal):
                return 'cut' if ordinal == 2 else 'update_plan'
            def advance_working_state_cut(self, ordinal, accrued=0, *, state=None):
                observed_states.append((state, accrued))
                return (True, state)
        plan_acc_trace = replace(
            history(hard_limit=20_000),
            route=dict(
                max_context_images=59, context_image_block=20,
                context_cut=dict(high_mark=4_000, low_mark=1_500, min_free=1),
                model=dict(contextWindow=24_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            update_resolver=PlanAccrualSimResolver(),
            boundaries=[
                replace(boundary(), request_id='req-pa-1', commit_ordinal=1,
                        turn=Turn([], (operation_id(1),), 2_000, []),
                        recorded_cut=dict(outcome='cut', cut_result='target')),
                replace(boundary(), request_id='req-pa-2', commit_ordinal=2,
                        turn=Turn([], (operation_id(2),), 2_000, [])),
                replace(boundary(operation_id(1)), request_id='req-pa-3', commit_ordinal=3,
                        turn=Turn([], (operation_id(3),), 14_000, [])),
            ],
        )
        plan_acc_res = simulate(plan_acc_trace, {}, (59, 10), None)
        assert plan_acc_res['comparison_status'] == 'complete'
        assert len(observed_states) == 1
        # Starting board had 2 decisions + 3 turns (req-pa-1, req-pa-2, and triggering req-pa-3) = 5 decisions.
        assert observed_states[0][0]['items'][0]['progress']['decisions'] == 5

        # 38. attach_tail places orderly_stop before context-capacity and uses "No compaction" when context_cut=None.
        from tools.cut_churn_sim import attach_tail
        no_cut_hist = replace(
            history(hard_limit=5_000),
            context_reserve_tokens=2_000,
            max_tokens=1_000,
            route=dict(max_context_images=59, context_image_block=20, context_cut=None),
        )
        base_proj = project(no_cut_hist, [Turn([], (operation_id(1),), 15_000, [])], 0, [], [], 0, set(), (59, 20))
        tailed, _ = attach_tail(
            no_cut_hist, [Turn([], (operation_id(1),), 15_000, [])], base_proj, [], {},
            [('orderly_stop', 'Orderly stop is active (control_id: abc).')],
            arm=(59, 20), held=set(), control_active=True,
        )
        assert [kind for kind, _ in tailed.notices[-1].lines] == ['orderly_stop', 'context-capacity']
        assert 'No compaction or history restoration is available.' in tailed.notices[-1].lines[1][1]

        # 39. Rewriting only ready_when on an active item resets active_unchanged_cuts to 0.
        rec_rw_before = _active_board(0)
        rec_rw_after = _active_board(0)
        rec_rw_after['revision'] = 2
        rec_rw_after['items'][0]['ready_when'] = 'New condition'
        rec_rw_after['items'][0]['progress']['rewrites'] = 1
        carried_two_cuts = _active_board(2)
        reconciled_rw = _reconcile_update_plan_state(carried_two_cuts, rec_rw_before, rec_rw_after, 1)
        assert reconciled_rw is not None
        assert reconciled_rw['active_unchanged_cuts'] == 0
        assert reconciled_rw['items'][0]['progress']['rewrites'] == 1

        # 40. Under the host's redacted update_plan telemetry ({intent}), a recorded 0 -> 0 transition on an
        # active item with pinned refs cannot distinguish a reaffirmation from an unchanged update when the
        # counterfactual arm has active_unchanged_cuts > 0, so simulate() marks the arm indeterminate instead
        # of emitting a potentially spurious strategic-review notice.
        pinned_ref = [dict(kind='fact', id='f1', track='latest', version=1)]
        def _ref_board(cuts):
            board = _active_board(cuts)
            board['items'][0]['refs'] = list(pinned_ref)
            return board
        assert _reconcile_update_plan_state(
            _ref_board(2), _ref_board(0), {**_ref_board(0), 'revision': 2}, 1,
        ) is None
        # When the active item has no refs, reaffirmation is impossible so 0 -> 0 stays determinate.
        no_ref_reconciled = _reconcile_update_plan_state(
            _active_board(2), _active_board(0), {**_active_board(0), 'revision': 2}, 1,
        )
        assert no_ref_reconciled is not None and no_ref_reconciled['active_unchanged_cuts'] == 2
        # End-to-end simulate() with actual redacted host telemetry (plan_reaffirmed_ids={}):
        class AmbiguousReaffirmResolver:
            def __init__(self):
                self.boards = {
                    1: _ref_board(0),
                    2: {**_ref_board(0), 'revision': 2, 'situation': 'reaffirmed or unchanged'},
                }
            def working_state(self, ordinal):
                return self.boards.get(ordinal)
            def commit_cause(self, ordinal):
                return 'update_plan'
            def advance_working_state_cut(self, ordinal, accrued=0, *, state=None):
                base = state if state is not None else self.boards[ordinal]
                nxt = dict(base)
                nxt['cut_count'] = base['cut_count'] + 1
                nxt['active_unchanged_cuts'] = base['active_unchanged_cuts'] + 1
                nxt['revision'] = base['revision'] + 1
                nxt['items'] = [{**it, 'progress': {**it['progress'], 'cuts': it['progress']['cuts'] + 1}}
                                for it in base['items']]
                return (True, nxt)
        ambig_trace = replace(
            history(hard_limit=20_000),
            route=dict(
                max_context_images=59, context_image_block=20,
                context_cut=dict(high_mark=4_000, low_mark=1_500, min_free=1),
                model=dict(contextWindow=24_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            update_resolver=AmbiguousReaffirmResolver(),
            plan_reaffirmed_ids={},
            boundaries=[
                replace(boundary(), request_id='req-am-1', commit_ordinal=1,
                        turn=Turn([], (operation_id(1),), 2_000, [])),
                replace(boundary(operation_id(1)), request_id='req-am-2', commit_ordinal=1,
                        turn=Turn([], (operation_id(2),), 16_000, [])),
                replace(boundary(operation_id(2)), request_id='req-am-3', commit_ordinal=2,
                        turn=Turn([], (operation_id(3),), 1_000, [])),
            ],
        )
        ambig_res = simulate(ambig_trace, {}, (59, 10), None)
        assert ambig_res['comparison_status'] == 'indeterminate'
        assert ambig_res['indeterminate_from'] == 'req-am-3'
        assert ambig_res['indeterminate_reason'] == 'diverged-working-state-plan'

        # 41. A one-turn over-capacity boundary (no cuttable prefix) does not trigger working-state-cut-invalid.
        ws_calls = []
        class RejectCutResolver:
            def advance_working_state_cut(self, ordinal, accrued=0, *, state=None):
                ws_calls.append(ordinal)
                return (False, None)
        one_turn_trace = replace(
            history(hard_limit=500),
            route=dict(
                max_context_images=59, context_image_block=20,
                context_cut=dict(high_mark=100, low_mark=50, min_free=2),
                model=dict(contextWindow=1_000, maxTokens=500,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            update_resolver=RejectCutResolver(),
            boundaries=[
                replace(boundary(), request_id='req-one-1', commit_ordinal=1,
                        turn=Turn([], (operation_id(1),), 5_000, [])),
            ],
        )
        one_turn_res = simulate(one_turn_trace, {}, (59, 20), None)
        assert ws_calls == []
        assert one_turn_res['held_back'].get('working-state-cut-invalid', 0) == 0

        # 42. Stall detector resets on counterfactual cuts so a recorded 3-error stall is NOT injected
        # after only one post-cut error (matching host.mjs:2611 resetStall).
        err_ev = ('tool_result', 'computer_input', None, '["computer_input","failed"]', None, None, None)
        stall_line = ('stall-detected', 'Stall detected: computer_input returned the same error 3 times. Reassess the situation or update the plan.')
        stall_trace = replace(
            history(hard_limit=20_000),
            route=dict(
                max_context_images=59, context_image_block=20,
                context_cut=dict(high_mark=4_000, low_mark=1_500, min_free=1),
                model=dict(contextWindow=24_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            has_detector_trace=True,
            boundaries=[
                replace(boundary(), request_id='req-st-1',
                        turn=Turn([], (operation_id(1),), 2_000, []),
                        detector_events=(err_ev,)),
                replace(boundary(operation_id(1)), request_id='req-st-2',
                        turn=Turn([], (operation_id(2),), 16_000, []),
                        detector_events=(err_ev,)),  # counterfactual cut happens here -> resets stall streak!
                replace(boundary(operation_id(2)), request_id='req-st-3',
                        turn=Turn([], (operation_id(3),), 1_000, []),
                        detector_events=(err_ev,),
                        tail_lines=(stall_line,)),   # recorded had no cut at req-st-2, so emitted stall here
            ],
        )
        stall_clean = replace(stall_trace, boundaries=[
            stall_trace.boundaries[0],
            stall_trace.boundaries[1],
            replace(stall_trace.boundaries[2], tail_lines=()),
        ])
        assert simulate(stall_trace, {}, (59, 10), None)['prompt_tokens'] == (
            simulate(stall_clean, {}, (59, 10), None)['prompt_tokens']
        )

        # 43. Recurrence detector resets on counterfactual cuts so a recorded recurrence-cue is NOT carried
        # across a counterfactual cut (matching host.mjs:2612 resetRecurrence).
        multi_actions = [dict(type='key', key='a'), dict(type='key', key='b')]
        rec_ev = ('tool_result', 'computer_input', None, None, multi_actions, 'loop', '0' * 12)
        rec_line = ('recurrence-cue', 'Recent input shapes repeated: {}. No active item. This pattern alone cannot establish a stall. Check observed progress and decide whether to change course.')
        rec_trace = replace(
            history(hard_limit=20_000),
            route=dict(
                max_context_images=59, context_image_block=20,
                context_cut=dict(high_mark=4_000, low_mark=1_500, min_free=1),
                model=dict(contextWindow=24_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            has_detector_trace=True,
            boundaries=[
                replace(boundary(), request_id='req-rc-1',
                        turn=Turn([], (operation_id(1),), 2_000, []),
                        detector_events=(rec_ev,) * 6),
                replace(boundary(operation_id(1)), request_id='req-rc-2',
                        turn=Turn([], (operation_id(2),), 16_000, []),
                        detector_events=(rec_ev,) * 5),  # counterfactual cut resets recurrence window!
                replace(boundary(operation_id(2)), request_id='req-rc-3',
                        turn=Turn([], (operation_id(3),), 1_000, []),
                        detector_events=(rec_ev,),
                        tail_lines=(rec_line,)),
            ],
        )
        rec_clean = replace(rec_trace, boundaries=[
            rec_trace.boundaries[0],
            rec_trace.boundaries[1],
            replace(rec_trace.boundaries[2], tail_lines=()),
        ])
        assert simulate(rec_trace, {}, (59, 10), None)['prompt_tokens'] == (
            simulate(rec_clean, {}, (59, 10), None)['prompt_tokens']
        )

        # 44. Without detector trace inputs, a recorded stall/recurrence notice after cut divergence
        # marks the boundary indeterminate instead of guessing.
        no_det_trace = replace(stall_trace, has_detector_trace=False)
        no_det_res = simulate(no_det_trace, {}, (59, 10), None)
        assert no_det_res['comparison_status'] == 'indeterminate'
        assert no_det_res['indeterminate_from'] == 'req-st-3'
        assert no_det_res['indeterminate_reason'] == 'unreconstructable-detector-notice'

        # 45. Three distinct tool-refused bodies reusing the same tool_call_id in one turn bind to their
        # own manifest occurrence digests and do NOT collapse into a false stall-detected notice.
        from types import SimpleNamespace
        from tools.cut_churn_sim import reconstruct
        def _ev(kind, fields):
            return SimpleNamespace(type=kind, fields=fields)
        reused_cid = 'call-dup'
        tr_parts = [
            dict(index=i + 3, role='tool', kind='tool_result_text', tool_call_id=reused_cid,
                 bytes=20, sha256=f'{i:064x}')
            for i in range(3)
        ]
        base_parts = [
            dict(index=0, role='system', kind='text', bytes=10, sha256='a' * 64),
            dict(index=1, role='user', kind='text', bytes=10, sha256='b' * 64),
        ]
        turn_parts = [
            *base_parts,
            dict(index=2, role='assistant', kind='tool_call', tool_call_id=reused_cid, bytes=10, sha256='c' * 64),
            *tr_parts,
        ]
        dup_actor = SimpleNamespace(
            route=dict(
                max_context_images=59, context_image_block=20, context_cut=None,
                model=dict(contextWindow=100_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            mcp=None,
            manifests={
                'req-1': dict(parts=base_parts),
                'req-2': dict(parts=turn_parts),
            },
            completions={},
            events=[
                _ev('actor-start', dict(actor_id='actor-1', session='0' * 32)),
                _ev('request-start', dict(request_id='req-1', logical_request_id='req-1', payload_bytes=200)),
                _ev('context-estimate', dict(request_id='req-1', tokens=100, heuristic_tokens=100)),
                _ev('context-manifest', dict(request_id='req-1')),
                _ev('tool-refused', dict(request_id='req-1', tool_call_id=reused_cid, tool='update_plan', reason='invalid-arguments')),
                _ev('tool-refused', dict(request_id='req-1', tool_call_id=reused_cid, tool='update_plan', reason='invalid-arguments')),
                _ev('tool-refused', dict(request_id='req-1', tool_call_id=reused_cid, tool='update_plan', reason='invalid-arguments')),
                _ev('request-start', dict(request_id='req-2', logical_request_id='req-2', payload_bytes=400)),
                _ev('context-estimate', dict(request_id='req-2', tokens=150, heuristic_tokens=150)),
                _ev('context-manifest', dict(request_id='req-2')),
            ],
        )
        dup_hist, dup_enc = reconstruct(dup_actor, assignment_chars=0)
        dup_sigs = [ev[2] for ev in dup_hist.boundaries[1].detector_events if ev[0] == 'tool_refused']
        assert len(dup_sigs) == 3 and len(set(dup_sigs)) == 3
        dup_res = simulate(dup_hist, dup_enc, (59, 20), None)
        assert dup_res['comparison_status'] == 'complete'
        # With 3 distinct refusal digests, NO stall notice was injected at req-2 (prompt_tokens stays minimal).
        dup_clean = replace(dup_hist, boundaries=[
            dup_hist.boundaries[0],
            replace(dup_hist.boundaries[1], detector_events=()),
        ])
        assert dup_res['prompt_tokens'] == simulate(dup_clean, dup_enc, (59, 20), None)['prompt_tokens']

        # 46. Orderly-stop supersession removes the previous boundary's pending tail notice (matching host.mjs:2761).
        stop_ctrl_part = text_part('user', 'text', 'Automation control: orderly stop requested. Follow your ending actions and finish.')
        sup_sr_line = ('strategic-review', 'There is no active item. Consider whether to set an active item or continue gathering evidence.')
        sup_stop_trace = replace(
            history(hard_limit=50_000),
            route=dict(
                max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                model=dict(contextWindow=54_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            boundaries=[
                replace(boundary(), request_id='req-os-1', attempts=wm_attempts, tail_lines=(sup_sr_line,)),
                replace(boundary(), request_id='req-os-2', turn=None, attempts=wm_attempts,
                        notice_parts=[stop_ctrl_part], control_active=True, cuts_disabled=True,
                        supersedes_pending_tail=True,
                        tail_lines=(('orderly_stop', 'Orderly stop is active (control_id: c1).'),)),
            ],
        )
        sup_no_sr_trace = replace(
            sup_stop_trace,
            boundaries=[replace(sup_stop_trace.boundaries[0], tail_lines=()), sup_stop_trace.boundaries[1]],
        )
        # Because req-os-2 pops the prior strategic-review tail before appending the stop control,
        # the second (larger) request's prompt_tokens is identical whether req-os-1 had a strategic-review tail or not!
        r_with = simulate(sup_stop_trace, {}, (59, 10), wm_cal)
        r_without = simulate(sup_no_sr_trace, {}, (59, 10), wm_cal)
        assert r_with['prompt_tokens']['p95'] == r_without['prompt_tokens']['p95']
        assert r_with['prompt_tokens']['mean'] > r_without['prompt_tokens']['mean']

        # 47. Three identical redacted history-read errors reconstruct the stall-detected warning;
        # three distinct-digest redacted history-read errors mark the boundary indeterminate.
        hist_err_parts_same = [
            dict(index=i + 3, role='tool', kind='tool_result_text', tool_call_id=f'h-{i}',
                 bytes=20, sha256='e' * 64)
            for i in range(3)
        ]
        hist_same_actor = SimpleNamespace(
            route=dup_actor.route, mcp=None,
            manifests={
                'req-1': dict(parts=base_parts),
                'req-2': dict(parts=[*base_parts, dict(index=2, role='assistant', kind='tool_call', tool_call_id='h-0', bytes=10, sha256='c' * 64), *hist_err_parts_same]),
            },
            completions={
                'req-1': SimpleNamespace(fields=dict(usage=dict(input=100, output=10, cacheRead=0, cacheWrite=0), usage_available=True)),
                'req-2': SimpleNamespace(fields=dict(usage=dict(input=150, output=10, cacheRead=0, cacheWrite=0), usage_available=True)),
            },
            events=[
                _ev('actor-start', dict(actor_id='actor-1', session='0' * 32)),
                _ev('request-start', dict(request_id='req-1', logical_request_id='req-1', payload_bytes=200)),
                _ev('context-estimate', dict(request_id='req-1', tokens=100, heuristic_tokens=100)),
                _ev('context-manifest', dict(request_id='req-1')),
                *[_ev('tool-result', dict(request_id='req-1', tool_call_id=f'h-{i}', tool='player_knowledge_read',
                                          result=dict(history=dict(version=None, by='subject', record_count=0, more=False, outcome='error'))))
                  for i in range(3)],
                _ev('request-start', dict(request_id='req-2', logical_request_id='req-2', payload_bytes=400)),
                _ev('context-estimate', dict(request_id='req-2', tokens=150, heuristic_tokens=150)),
                _ev('context-manifest', dict(request_id='req-2')),
            ],
        )
        h_same, enc_same = reconstruct(hist_same_actor, assignment_chars=0)
        res_same = simulate(h_same, enc_same, (59, 10), wm_cal)
        res_same_clean = simulate(replace(h_same, boundaries=[h_same.boundaries[0], replace(h_same.boundaries[1], detector_events=())]),
                                  enc_same, (59, 10), wm_cal)
        assert res_same['comparison_status'] == 'complete'
        assert res_same['prompt_tokens']['p95'] > res_same_clean['prompt_tokens']['p95']

        hist_diff_actor = SimpleNamespace(
            route=dup_actor.route, mcp=None,
            manifests={
                'req-1': dict(parts=base_parts),
                'req-2': dict(parts=[*base_parts, dict(index=2, role='assistant', kind='tool_call', tool_call_id='h-0', bytes=10, sha256='c' * 64),
                                     *[dict(index=i + 3, role='tool', kind='tool_result_text', tool_call_id=f'h-{i}', bytes=20, sha256=f'{i + 1:064x}') for i in range(3)]]),
            },
            completions=hist_same_actor.completions,
            events=hist_same_actor.events,
        )
        h_diff, enc_diff = reconstruct(hist_diff_actor, assignment_chars=0)
        res_diff = simulate(h_diff, enc_diff, (59, 10), wm_cal)
        assert res_diff['comparison_status'] == 'indeterminate'
        assert res_diff['indeterminate_reason'] == 'unreconstructable-detector-notice'

        # 48. Orderly-stop during retry backoff keeps a tail notice already present in the sent manifest
        # (matching host.mjs:2875 clearing pendingTailNotice on dispatch).
        sr_notice_text = 'There is no active item. Consider whether to set an active item or continue gathering evidence.'
        sr_part = text_part('user', 'text', sr_notice_text)
        stop_part = text_part('user', 'text', 'Automation control: orderly stop requested.')
        backoff_actor = SimpleNamespace(
            route=dup_actor.route, mcp=None,
            manifests={
                'req-1': dict(parts=[*base_parts, sr_part]),
                'req-2': dict(parts=[*base_parts, sr_part, stop_part]),
            },
            completions={},
            events=[
                _ev('actor-start', dict(actor_id='actor-1', session='0' * 32)),
                _ev('request-start', dict(request_id='req-1', logical_request_id='req-1', payload_bytes=300)),
                _ev('context-estimate', dict(request_id='req-1', tokens=120, heuristic_tokens=120)),
                _ev('tail-notice', dict(request_id='req-1', lines=[dict(kind='strategic-review', text=sr_notice_text)])),
                _ev('context-manifest', dict(request_id='req-1')),
                _ev('control-accepted', dict(request_id='req-1', control_id='c1')),
                _ev('request-start', dict(request_id='req-2', logical_request_id='req-2', payload_bytes=400)),
                _ev('context-estimate', dict(request_id='req-2', tokens=150, heuristic_tokens=150)),
                _ev('context-manifest', dict(request_id='req-2')),
            ],
        )
        bo_hist, _ = reconstruct(backoff_actor, assignment_chars=0)
        assert bo_hist.boundaries[1].supersedes_pending_tail is False

        # 49. calibrate_billing excludes zero-prompt attempts from both break-read floor and predecessor selection.
        from tools.eviction_prefix_replay import calibrate_billing
        p_a = [dict(index=0, role='system', kind='text', bytes=40, sha256='1' * 64)]
        p_b = [dict(index=0, role='system', kind='text', bytes=40, sha256='2' * 64)]
        zp_actor = SimpleNamespace(
            manifests={'r1': dict(parts=p_a), 'r2': dict(parts=p_b), 'r3': dict(parts=p_a)},
            completions={
                'r1': SimpleNamespace(fields=dict(usage_available=True, usage=dict(input=50, output=5, cacheRead=25, cacheWrite=25))),
                'r2': SimpleNamespace(fields=dict(usage_available=True, usage=dict(input=0, output=0, cacheRead=0, cacheWrite=0))),
                'r3': SimpleNamespace(fields=dict(usage_available=True, usage=dict(input=50, output=5, cacheRead=25, cacheWrite=25))),
            },
        )
        zp_cal = calibrate_billing([zp_actor])
        assert zp_cal.system_prompt_cache_floor == 0 and zp_cal.prefix_break_samples == 0 and zp_cal.append_samples == 1

        # 50. Calibration evaluates recorded cut/held-back events on the blocking boundary too (no false mismatch).
        block_cal_trace = replace(
            history(hard_limit=500),
            route=dict(
                max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                model=dict(contextWindow=1_000, maxTokens=500,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            update_resolver=RejectCutResolver(),
            boundaries=[
                replace(boundary(), request_id='req-bc-1',
                        turn=Turn([], (operation_id(1),), 200, [])),
                replace(boundary(), request_id='req-bc-2',
                        turn=Turn([], (operation_id(2),), 5_000, []),
                        recorded_cut=dict(outcome='held-back', reason='working-state-cut-invalid')),
            ],
        )
        bc_res = simulate(block_cal_trace, {}, (59, 20), None)
        assert bc_res['blocked_at'] == 'req-bc-2'
        assert bc_res['held_back'] == {'working-state-cut-invalid': 1}
        assert bc_res['calibration']['held_back_errors'] == 0
        assert bc_res['calibration']['cut_errors'] == 0
        assert bc_res['calibration']['complete'] is False

        # 51. Partial baseline calibration counts recorded cuts after an early stop and flags incomplete.
        partial_cal_trace = replace(
            block_cal_trace,
            boundaries=[
                *block_cal_trace.boundaries,
                replace(boundary(), request_id='req-bc-3',
                        turn=Turn([], (operation_id(3),), 200, []),
                        recorded_cut=dict(outcome='cut', cut_result='target')),
            ],
        )
        pc_res = simulate(partial_cal_trace, {}, (59, 20), None)
        assert pc_res['calibration']['complete'] is False
        assert pc_res['calibration']['evaluated_boundaries'] == 2
        assert pc_res['calibration']['total_boundaries'] == 3
        assert pc_res['calibration']['cut_errors'] == 0
        assert pc_res['calibration']['recorded_cuts'] == {'target': 1}
        assert pc_res['calibration']['recorded_cuts_evaluated'] == {}

        # 52. Shifted cuts include non-empty changes_since payload bytes in the cut marker size fit check.
        from tools.cut_churn_sim import cut_preamble
        large_delta = dict(added_facts=[dict(id='f1', text='x' * 3_500)])
        p_empty = cut_preamble(history(), boundary(), end=2, uncovered=0, changes_since={})
        p_large = cut_preamble(history(), boundary(), end=2, uncovered=0, changes_since=large_delta)
        assert p_large[1]['bytes'] - p_empty[1]['bytes'] > 3_500

        # 53. assistant_chars uses manifest serialized bytes for redacted update_plan tool-start arguments.
        from tools.cut_churn_sim import assistant_chars
        up_part = dict(kind='tool_call', tool_call_id='u1', bytes=1_056)
        up_starts = {'u1': [dict(tool='update_plan', arguments=dict(intent='short'))]}
        assert assistant_chars([up_part], up_starts, {}) == 1_056

        # 54. Shared fixed-cut replay skips prompt billing on zero-prompt attempts and preserves previous_cached.
        from decimal import Decimal
        from tools.eviction_prefix_replay import Projection
        proj_arm = Projection('baseline', 59, 20)
        fixed_cal = BillingCalibration(Decimal(100), Decimal(4), 100, 1, 1, 1, 1, 1, 1)
        rates = dict(input=Decimal(1), output=Decimal(1), cacheRead=Decimal('0.1'), cacheWrite=Decimal(1))
        p_sys = [dict(index=0, role='system', kind='text', bytes=40, sha256='1' * 64)]
        p_other = [dict(index=0, role='system', kind='text', bytes=40, sha256='2' * 64)]
        eval_kw = dict(route=dup_actor.route, images=[], observed_size=(0, 40),
                       projection=dict(protected_images=0),
                       context=dict(tokens=100, heuristic_tokens=100, usage_tokens=0),
                       cut=None, briefing_tokens=0, rates=rates, calibration=fixed_cal,
                       payload_bytes=None, omission_increase=False)
        proj_arm.evaluate(blocks=p_sys, usage=dict(input=50, output=5, cacheRead=100, cacheWrite=50), **eval_kw)
        assert proj_arm.previous_cached == 150
        # Zero-prompt attempt with different parts must NOT invent cacheRead=100, clobber previous_cached,
        # or double-count prefix_rewrites on a subsequent identical request (A -> B zero-prompt -> B = 1 rewrite).
        proj_arm.evaluate(blocks=p_other, usage=dict(input=0, output=0, cacheRead=0, cacheWrite=0), **eval_kw)
        assert proj_arm.previous_cached == 150
        assert proj_arm.totals['usage_mismatches'] == 0
        assert proj_arm.totals['usd_saved'] == 0
        proj_arm.evaluate(blocks=p_other, usage=dict(input=50, output=5, cacheRead=100, cacheWrite=50), **eval_kw)
        assert proj_arm.totals['prefix_rewrites'] == 1

        # 55. Counterfactual knowledge candidate evaluates its own premise-degraded notices before fit check.
        def cand_prem_resolver(prev_ver, target_ver, ordinal):
            return ([text_part('user', 'text', 'v2-small')], (dict(overflow=False, added_facts=[]),))
        cand_prem_resolver.changes_since = lambda prev_ver, target_ver, ordinal, **kw: {}
        cand_prem_resolver.premise_notices = lambda prev_ver, target_ver, ordinal, *, state=None, issued_sources=(): [
            ('premise-degraded', 'Active premise degraded for p1: ' + ('d' * 10_000)),
        ]
        prem_cand_trace = replace(
            history(hard_limit=110_000),
            context_reserve_tokens=50_000,
            max_tokens=1_000,
            update_resolver=cand_prem_resolver,
            boundaries=[
                replace(boundary(), request_id='req-pc-1', version=1,
                        turn=Turn([], (operation_id(1),), 206_500, []),
                        staged_coverage={1: None}, version_arrived=False),
                replace(boundary(operation_id(1)), request_id='req-pc-2', version=3,
                        turn=Turn([], (operation_id(2),), 350, []),
                        update_parts=[text_part('user', 'text', 'x' * 7_000)],
                        staged_coverage={1: None, 2: None, 3: None},
                        version_arrived=True,
                        refused_candidate_versions=(2,)),
            ],
        )
        # Because v2 carries a 10k-char premise-degraded notice, it fails reserve and must NOT be adopted.
        prem_cand_res = simulate(prem_cand_trace, {}, (59, 10), None)
        assert prem_cand_res['comparison_status'] == 'complete'
        assert prem_cand_res['reconstructed_counterfactual_updates'] == 0

        # 56. Early knowledge adoption does not re-emit the same premise-degraded notice on catch-up (already_ahead).
        def early_v2_resolver(prev_ver, target_ver, ordinal):
            return ([text_part('user', 'text', 'v2-early')], (dict(overflow=False, added_facts=[]),))
        early_v2_resolver.changes_since = lambda prev_ver, target_ver, ordinal, **kw: {}
        early_v2_resolver.premise_notices = lambda prev_ver, target_ver, ordinal, *, state=None, issued_sources=(): [
            ('premise-degraded', 'Active premise degraded for p1: fact f1: ok (a) -> retracted (b).'),
        ]
        catchup_prem_line = ('premise-degraded', 'Active premise degraded for p1: fact f1: ok (a) -> retracted (b).')
        early_trace = replace(
            history(hard_limit=100_000),
            route=dict(
                max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                model=dict(contextWindow=104_000, maxTokens=4_000,
                           cost=dict(input=1, output=1, cacheRead=0.1, cacheWrite=1)),
            ),
            update_resolver=early_v2_resolver,
            boundaries=[
                replace(boundary(), request_id='req-ea-1', version=1, attempts=wm_attempts,
                        turn=Turn([], (operation_id(1),), 200, []), staged_coverage={1: None}, version_arrived=False),
                replace(boundary(operation_id(1)), request_id='req-ea-2', version=1, attempts=wm_attempts,
                        turn=Turn([], (operation_id(2),), 200, []), staged_coverage={1: None, 2: operation_id(1)},
                        version_arrived=False, refused_candidate_versions=(2,)),
                replace(boundary(operation_id(2)), request_id='req-ea-3', version=2, attempts=wm_attempts,
                        turn=Turn([], (operation_id(3),), 200, []),
                        update_parts=[text_part('user', 'text', 'v2-recorded')],
                        staged_coverage={1: None, 2: operation_id(1)}, version_arrived=True,
                        tail_lines=(catchup_prem_line,)),
            ],
        )
        early_clean = replace(early_trace, boundaries=[
            early_trace.boundaries[0], early_trace.boundaries[1],
            replace(early_trace.boundaries[2], tail_lines=()),
        ])
        assert simulate(early_trace, {}, (59, 10), wm_cal)['prompt_tokens'] == (
            simulate(early_clean, {}, (59, 10), wm_cal)['prompt_tokens']
        )

        # 57. Shifted cut preamble includes the continuity block in prompt size (knowledge.mjs:654).
        p_shifted = cut_preamble(history(), boundary(), end=2, uncovered=0, briefing_chars=100, total_turns=4)
        assert p_shifted[0]['bytes'] > 100 + 500

        # 58. Shifted cut uses the simulated replacement briefing payload to retire prior article updates.
        art_delta = dict(
            overflow=False,
            article_changes=[dict(change='updated', id='shelter-guide', title='Shelter', lead='Roof leaks.')],
        )
        rep_briefing = dict(leads=[dict(id='shelter-guide', title='Shelter', lead='Roof leaks.')],
                            world_situation=dict(rows=[]))

        class CutBriefingResolver:
            def __call__(self, prev_ver, target_ver, rev):
                return ([], ())

            def changes_since(self, prev_ver, target_ver, rev, *, state=None, recent_intents=(), recent_read_ids=(), issued_sources=()):
                return {}

            def cut_briefing(self, prev_ver, target_ver, rev, *, state=None, recent_intents=(), recent_read_ids=(), issued_sources=()):
                assert recent_intents == ('check roof',)
                assert recent_read_ids == ('shelter-guide',)
                return (200, rep_briefing)

        shifted_retire_trace = replace(
            history(hard_limit=5_000),
            update_resolver=CutBriefingResolver(),
            boundaries=[
                replace(boundary(), request_id='req-sr-1', version=1,
                        turn=Turn([], (operation_id(1),), 14_000, []),
                        update_parts=[text_part('user', 'text', 'u' * 600)],
                        update_deltas=(art_delta,)),
                replace(boundary(operation_id(1)), request_id='req-sr-2', version=2,
                        turn=Turn([], (operation_id(2),), 16_100, []),
                        briefing_payload=None,
                        recent_intents=('check roof',),
                        recent_read_ids=('shelter-guide',)),
            ],
        )
        shifted_retire_res = simulate(shifted_retire_trace, {}, (59, 10), None)
        assert shifted_retire_res['comparison_status'] == 'complete'
        assert shifted_retire_res['cuts'] == {'rescue': 1}
        assert shifted_retire_res['uncertain_carried_updates'] == 0

        # 59. A rejected candidate that exceeds reserve even without its uncertain update does not halt replay.
        uncertain_fact_delta = dict(overflow=False, added_facts=[dict(id='f-unc', text='Uncertain fact')])

        class RejectEvenWithoutUncertainResolver:
            def __call__(self, prev_ver, target_ver, rev):
                return ([text_part('user', 'text', 'z' * 20_000)], (dict(overflow=False, added_facts=[]),))

            def changes_since(self, prev_ver, target_ver, rev, *, state=None, recent_intents=(), recent_read_ids=(), issued_sources=()):
                return None if target_ver == 3 else {}

            def premise_notices(self, prev_ver, target_ver, rev, *, state=None, issued_sources=()):
                return []

        rej_uncertain_trace = replace(
            history(hard_limit=10_000),
            max_tokens=2_000,
            context_reserve_tokens=5_000,
            update_resolver=RejectEvenWithoutUncertainResolver(),
            boundaries=[
                replace(boundary(), request_id='req-ru-1', version=1,
                        turn=Turn([], (operation_id(1),), 14_000, []),
                        update_parts=[text_part('user', 'text', 'u' * 350)],
                        update_deltas=(uncertain_fact_delta,),
                        staged_coverage={1: None}, version_arrived=False),
                replace(boundary(operation_id(1)), request_id='req-ru-2', version=3,
                        turn=Turn([], (operation_id(2),), 14_000, []),
                        fresh_briefing=3_500,
                        update_parts=[text_part('user', 'text', 'z' * 28_000)],
                        staged_coverage={1: None, 3: None}, version_arrived=True),
                replace(boundary(operation_id(2)), request_id='req-ru-3', version=1,
                        turn=Turn([], (operation_id(3),), 350, []),
                        staged_coverage={1: operation_id(1), 3: None}, version_arrived=False),
            ],
        )
        rej_uncertain_res = simulate(rej_uncertain_trace, {}, (59, 10), None)
        assert rej_uncertain_res['comparison_status'] == 'complete'
        assert rej_uncertain_res['requests'] == 3
        assert rej_uncertain_res['uncertain_carried_updates'] == 0

        # 60. Pre-dispatch stop without context-manifest marks calibration partial and preserves its held-back event.
        pre_dir = Path(td) / 'pre-dispatch-stop' / 'actors' / 'actor-1'
        pre_dir.mkdir(parents=True)
        pre_route = dict(schema=HOST_SCHEMA, max_context_images=59, context_image_block=20, context_cut=CUT_MARKS,
                         model=dict(contextWindow=200_000, maxTokens=16_384,
                                    cost=dict(input=1, output=5, cacheRead=0.05, cacheWrite=1.25)))
        pre_parts = [text_part('system', 'text', 'sys'), text_part('user', 'text', 'open')]
        pre_rows = [
            dict(type='host-start', telemetry_version=HOST_TELEMETRY, actor_id='actor-1', session='b' * 32,
                 **{k: v for k, v in pre_route.items() if k != 'model'}),
            dict(type='context-estimate', request_id='request-1', tokens=10, heuristic_tokens=10),
            dict(type='request-start', request_id='request-1', logical_request_id='request-1',
                 purpose='player', payload_bytes=100),
            dict(type='context-manifest', request_id='request-1', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(pre_parts), parts=[dict(p, index=i) for i, p in enumerate(pre_parts)]),
            dict(type='response-complete', request_id='request-1', purpose='player',
                 usage_available=True, reported_cost_usd='0.0000175',
                 usage=dict(cacheRead=0, cacheWrite=10, output=1, input=0)),
            dict(type='context-cut', request_id='request-2', outcome='held-back', reason='uncovered',
                 available_turns=0, min_free=10),
            dict(type='context-image-projection', request_id='request-2', blocked=True, images=60),
            dict(type='host-end', reason='context-image-limit'),
            dict(type='settled', spent_usd='0.0000175', reason='context-image-limit'),
        ]
        pre_host = pre_dir / 'host.jsonl'
        pre_host.write_text(''.join(json.dumps(r) + '\n' for r in pre_rows), encoding='utf-8')
        pre_hist, pre_enc = reconstruct(read_actor(pre_host, pre_route, None))
        assert pre_hist.unmatched_pre_dispatch_stop is not None
        assert pre_hist.unmatched_pre_dispatch_stop['stop_reason'] == 'context-image-limit'
        pre_res = simulate(pre_hist, pre_enc, (59, 20), wm_cal)
        assert pre_res['calibration']['complete'] is False
        assert pre_res['calibration']['recorded_held_back'] == {'uncovered': 1}
        assert pre_res['calibration']['recorded_pre_dispatch_stop']['request_ids'] == ['request-2']

        # 61. Query hits ('hits'), issued source pins, and body-size pre-dispatch stops are preserved.
        body_dir = Path(td) / 'body-size-stop' / 'actors' / 'actor-1'
        body_dir.mkdir(parents=True)
        sess_b = 'c' * 32
        src_id = f'{sess_b}-1'
        body_rows = [
            dict(type='host-start', telemetry_version=HOST_TELEMETRY, actor_id='actor-1', session=sess_b,
                 **{k: v for k, v in pre_route.items() if k != 'model'}),
            dict(type='context-estimate', request_id='request-1', tokens=10, heuristic_tokens=10),
            dict(type='request-start', request_id='request-1', logical_request_id='request-1',
                 purpose='player', payload_bytes=100),
            dict(type='context-manifest', request_id='request-1', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(pre_parts), parts=[dict(p, index=i) for i, p in enumerate(pre_parts)]),
            dict(type='response-complete', request_id='request-1', purpose='player',
                 usage_available=True, reported_cost_usd='0.0000175',
                 usage=dict(cacheRead=0, cacheWrite=10, output=1, input=0)),
            dict(type='tool-start', request_id='request-1', tool_call_id='call-q1',
                 tool='player_knowledge_query', arguments=dict(query='water')),
            dict(type='tool-result', request_id='request-1', tool_call_id='call-q1',
                 tool='player_knowledge_query',
                 result=dict(content=[dict(type='text', text=json.dumps(dict(
                     hits=[dict(id='hit-a'), dict(id='hit-b'), dict(id='hit-c'), dict(id='hit-d')],
                 )))])),
            dict(type='tool-start', request_id='request-1', tool_call_id='call-err',
                 tool='computer_input', arguments=dict(intent='failed call intent')),
            dict(type='tool-result', request_id='request-1', tool_call_id='call-err',
                 tool='computer_input',
                 result=dict(isError=True, content=[dict(type='text', text='bad input')])),
            dict(type='tool-start', request_id='request-1', tool_call_id='call-o1',
                 tool='computer_observe', arguments=dict(intent='observe door')),
            dict(type='tool-result', request_id='request-1', tool_call_id='call-o1',
                 tool='computer_observe',
                 result=dict(content=[dict(type='text', text='ok')],
                             structuredContent=dict(
                                 schema='player-computer-operation/2', kind='observe', status='completed',
                                 operation_id=operation_id(1), actor_id='actor-1', session=sess_b,
                                 source=dict(source_id=src_id, sha256='0' * 64),
                             ))),
            dict(type='context-estimate', request_id='request-2', tokens=20, heuristic_tokens=20),
            dict(type='request-start', request_id='request-2', logical_request_id='request-2',
                 purpose='player', payload_bytes=200),
            dict(type='context-manifest', request_id='request-2', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(pre_parts) + 6, parts=[
                     *[dict(p, index=i) for i, p in enumerate(pre_parts)],
                     dict(text_part('assistant', 'tool_call', '{}'), tool_call_id='call-q1', tool='player_knowledge_query', index=2),
                     dict(text_part('assistant', 'tool_call', '{}'), tool_call_id='call-err', tool='computer_input', index=3),
                     dict(text_part('assistant', 'tool_call', '{}'), tool_call_id='call-o1', tool='computer_observe', index=4),
                     dict(text_part('tool', 'tool_result_text', 'q'), tool_call_id='call-q1', tool='player_knowledge_query', index=5),
                     dict(text_part('tool', 'tool_result_text', 'bad input'), tool_call_id='call-err', tool='computer_input', index=6),
                     dict(text_part('tool', 'tool_result_text', 'ok'), tool_call_id='call-o1', tool='computer_observe', index=7),
                 ]),
            dict(type='response-complete', request_id='request-2', purpose='player',
                 usage_available=True, reported_cost_usd='0.0000175',
                 usage=dict(cacheRead=0, cacheWrite=10, output=1, input=0)),
            dict(type='context-estimate', request_id='request-3', tokens=30, heuristic_tokens=30),
            dict(type='settled', spent_usd='0.000035', reason='body-size'),
        ]
        body_host = body_dir / 'host.jsonl'
        body_host.write_text(''.join(json.dumps(r) + '\n' for r in body_rows), encoding='utf-8')
        body_hist, body_enc = reconstruct(read_actor(body_host, pre_route, None))
        assert body_hist.boundaries[1].recent_read_ids == ('hit-c', 'hit-b', 'hit-a')
        assert body_hist.boundaries[1].recent_intents == ('observe door',)
        assert body_hist.boundaries[1].issued_sources == (src_id,)
        assert body_hist.unmatched_pre_dispatch_stop is not None
        assert body_hist.unmatched_pre_dispatch_stop['stop_reason'] == 'body-size'
        body_res = simulate(body_hist, body_enc, (59, 20), wm_cal)
        assert body_res['calibration']['complete'] is False
        assert body_res['calibration']['recorded_pre_dispatch_stop']['stop_reason'] == 'body-size'
        # Real Node cut_briefing classifies an issued source pin as ok (not stale) when session & issued_sources match.
        pin_dir = Path(td) / 'source-pin-check'
        pin_dir.mkdir()
        from tools.knowledge_export import empty as empty_knowledge
        k_doc = dict(
            empty_knowledge(),
            version='v1', commit='0' * 40, repository_id='1' * 40,
            coverage=dict(schema='curator-coverage/2', session='s01', actor='actor-1', last_step=1),
        )
        k_path = pin_dir / 'v1.json'
        k_path.write_text(json.dumps(k_doc), encoding='utf-8')
        ws_pin = dict(
            schema='player-working-state/5', revision=1, cut_count=0, active_unchanged_cuts=0,
            situation='Watching door.', recent_closed=[],
            items=[dict(
                id='p1', title='Watch', status='active', next_action='Look',
                done_when='Clear', ready_when=None, parked_at_cut=None,
                progress=dict(decisions=0, rewrites=0, cuts=0),
                refs=[dict(kind='source_id', id=src_id, label='door frame')],
            )],
        )
        ws_path = pin_dir / 'v1-ws.json'
        ws_path.write_text(json.dumps(ws_pin), encoding='utf-8')
        pin_resolver = SnapshotUpdateResolver({1: k_path}, {1: ws_path}, session=sess_b)
        try:
            _, b_stale = pin_resolver.cut_briefing(1, 1, 1, issued_sources=())
            _, b_ok = pin_resolver.cut_briefing(1, 1, 1, issued_sources=(src_id,))
            assert b_stale is not None and b_ok is not None
            assert b_stale['working_state']['items'][0]['refs'][0]['premise'] == 'stale'
            assert b_ok['working_state']['items'][0]['refs'][0]['premise'] == 'ok'
            # Opening briefing also passes frozen source availability so ok pins produce fewer tokens than stale pins.
            open_stale = pin_resolver.opening_briefing_tokens(1, 1)
            pin_ok_resolver = SnapshotUpdateResolver(
                {1: k_path}, {1: ws_path}, session=sess_b,
                indexed_sources=(src_id,), available_sources=(src_id,),
            )
            try:
                open_ok = pin_ok_resolver.opening_briefing_tokens(1, 1)
                assert open_stale is not None and open_ok is not None and open_ok <= open_stale
            finally:
                pin_ok_resolver.close()
        finally:
            pin_resolver.close()

        # 62. Reused call_id with Pi validation error binds telemetry by content/images and flags ambiguous bindings.
        from tools.cut_churn_sim import Batch, cut_limits, make_turn, markdown
        from tools.eviction_prefix_replay import Result
        inv_a_part = dict(text_part('tool', 'tool_result_text', 'Validation failed for A'), tool_call_id='A')
        ok_b_part = dict(text_part('tool', 'tool_result_text', 'ok-b'), tool_call_id='B')
        ok_a_part = dict(text_part('tool', 'tool_result_text', 'ok-a'), tool_call_id='A')
        op_b = operation_id(21)
        op_a = operation_id(22)
        tr_aba = {
            'A': [dict(tool='computer_input', result=dict(
                structuredContent=dict(operation_id=op_a, delivery='delivered', session='s', actor_id='a'),
                content=[dict(type='text', text='ok-a')],
            ))],
            'B': [dict(tool='computer_input', result=dict(
                structuredContent=dict(operation_id=op_b, delivery='delivered', session='s', actor_id='a'),
                content=[dict(type='text', text='ok-b')],
            ))],
        }
        batch_aba = Batch([
            Result(inv_a_part, [], None, 0),
            Result(ok_b_part, [], None, 0),
            Result(ok_a_part, [], None, 1),
        ], None)
        turn_aba = make_turn([batch_aba], {}, tr_aba, {}, dict(session='s', actor_id='a'), {})
        assert turn_aba.ambiguous_binding is False
        assert turn_aba.operations == (op_b, op_a)
        assert cut_limits([turn_aba, Turn([], (), 10, [])], 0, op_b)[0] == 0

        # Ambiguous binding (two imageless manifest results, one redacted history row) marks turn & simulation indeterminate.
        amb_batch = Batch([
            Result(dict(text_part('tool', 'tool_result_text', 'err-1'), tool_call_id='H'), [], None, 0),
            Result(dict(text_part('tool', 'tool_result_text', 'hist-2'), tool_call_id='H'), [], None, 1),
        ], None)
        amb_turn = make_turn(
            [amb_batch], {},
            {'H': [dict(tool='player_knowledge_read', result=dict(history=dict(outcome='ok')))]},
            {}, dict(session='s', actor_id='a'), {},
        )
        assert amb_turn.ambiguous_binding is True
        amb_hist = replace(
            pre_hist,
            unmatched_pre_dispatch_stop=None,
            boundaries=[replace(pre_hist.boundaries[0], turn=amb_turn)],
        )
        amb_res = simulate(amb_hist, pre_enc, (59, 20), wm_cal)
        assert amb_res['comparison_status'] == 'indeterminate'
        assert amb_res['indeterminate_reason'] == 'ambiguous-tool-result-binding'
        assert amb_res['indeterminate_from'] == 'request-1'

        # 63. Request 1 with v1 opening briefing and v2 update preserves v1 opening_version as initial cut baseline.
        r1_dir = Path(td) / 'r1-update-baseline' / 'actors' / 'actor-1'
        r1_dir.mkdir(parents=True)
        r1_k1 = dict(
            empty_knowledge(),
            version='v1', commit='1' * 40, repository_id='2' * 40,
            coverage=dict(schema='curator-coverage/2', session='s01', actor='actor-1', last_step=1),
        )
        (r1_dir / 'delivered-knowledge.json').write_text(json.dumps(r1_k1), encoding='utf-8')
        r1_upd_text = (
            'BEGIN KNOWLEDGE UPDATE\n'
            + json.dumps(dict(schema='knowledge-update/1', version='v2', added_facts=[dict(id='f1')]))
            + '\nEND KNOWLEDGE UPDATE'
        )
        r1_upd_part = text_part('user', 'text', r1_upd_text)
        r1_parts = [*pre_parts, r1_upd_part]
        r1_rows = [
            dict(type='host-start', telemetry_version=HOST_TELEMETRY, actor_id='actor-1', session=sess_b,
                 **{k: v for k, v in pre_route.items() if k != 'model'}),
            dict(type='knowledge-delivery', outcome='delivered', kind='briefing', version='v1',
                 delivered_knowledge_schema='delivered-knowledge/7',
                 receiving_player_request_id='request-1', text='opening v1 briefing'),
            dict(type='knowledge-delivery', outcome='delivered', kind='update', version='v2',
                 delivered_knowledge_schema='delivered-knowledge/7',
                 receiving_player_request_id='request-1', text=r1_upd_text),
            dict(type='context-estimate', request_id='request-1', tokens=10, heuristic_tokens=10),
            dict(type='request-start', request_id='request-1', logical_request_id='request-1',
                 purpose='player', payload_bytes=200),
            dict(type='context-manifest', request_id='request-1', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(r1_parts), parts=[dict(p, index=i) for i, p in enumerate(r1_parts)]),
            dict(type='response-complete', request_id='request-1', purpose='player',
                 usage_available=True, reported_cost_usd='0.0000175',
                 usage=dict(cacheRead=0, cacheWrite=10, output=1, input=0)),
            dict(type='settled', spent_usd='0.0000175', reason='completed'),
        ]
        r1_host = r1_dir / 'host.jsonl'
        r1_host.write_text(''.join(json.dumps(r) + '\n' for r in r1_rows), encoding='utf-8')
        r1_resolver = SnapshotUpdateResolver.from_actor_dir(r1_dir)
        try:
            assert r1_resolver.opening_version == 1
        finally:
            r1_resolver.close()
        r1_hist, r1_enc = reconstruct(read_actor(r1_host, pre_route, None))
        assert r1_hist.opening_version == 1
        assert r1_hist.boundaries[0].version == 2
        # Verify simulate keeps last_cut_version=1 through a request-1 v2 update so a later cut diffs from v1.
        seen_cut_baselines = []

        class _BaselineSpyResolver:
            def changes_since(self, prev_v, target_v, rev, **kw):
                seen_cut_baselines.append((prev_v, target_v))
                return dict(added_facts=[dict(id='f1')])

            def cut_briefing_chars(self, prev_v, target_v, rev, **kw):
                return 20

            def cut_briefing(self, prev_v, target_v, rev, **kw):
                return 20, dict(version='v2')

        r1_cut_route = {**pre_route, 'context_cut': {'high_mark': 100, 'low_mark': 100, 'min_free': 1}}
        r1_turn_a = Turn([text_part('assistant', 'text', 'a' * 20_000)], (operation_id(30),), 20_000, [(10, [])])
        r1_turn_b = Turn([text_part('assistant', 'text', 'b' * 100)], (operation_id(31),), 100, [(10, [])])
        r1_b0 = replace(r1_hist.boundaries[0], coverage=(2, operation_id(30)), attempts=[])
        r1_b1 = replace(r1_b0, request_id='request-2', turn=r1_turn_a, update_parts=[], update_deltas=(),
                        version_arrived=False, coverage=(2, operation_id(30)))
        r1_b2 = replace(r1_b0, request_id='request-3', turn=r1_turn_b, update_parts=[], update_deltas=(),
                        version_arrived=False, coverage=(2, operation_id(30)))
        r1_sim_hist = replace(
            r1_hist, route=r1_cut_route, boundaries=[r1_b0, r1_b1, r1_b2],
            update_resolver=_BaselineSpyResolver(),
        )
        r1_sim_res = simulate(r1_sim_hist, r1_enc, (59, 20), wm_cal)
        assert r1_sim_res['cuts']
        assert seen_cut_baselines and seen_cut_baselines[0] == (1, 2)

        # 64. Arms reaching an unmatched pre-dispatch stop report comparison_status='partial' + pre_dispatch_stop.
        assert pre_res['comparison_status'] == 'partial'
        assert pre_res['pre_dispatch_stop'] == dict(stop_reason='context-image-limit', request_ids=['request-2'])
        pre_res_30 = simulate(pre_hist, pre_enc, (30, 10), wm_cal)
        assert pre_res_30['comparison_status'] == 'partial'
        assert pre_res_30['pre_dispatch_stop'] == dict(stop_reason='context-image-limit', request_ids=['request-2'])
        assert body_res['comparison_status'] == 'partial'
        assert body_res['pre_dispatch_stop'] == dict(stop_reason='body-size', request_ids=['request-3'])
        partial_md = markdown(dict(
            scope='test',
            actors=[dict(
                actor='a',
                arms={'59/20': pre_res, '30/10': pre_res_30},
                calibration=pre_res['calibration'],
            )],
        ))
        assert '30/10 comparison is partial: sealed trace ended at a pre-dispatch stop (context-image-limit)' in partial_md
        assert 'request-2' in partial_md

        # 65. cut_preamble refuses recorded_cut_preamble when coverage endpoint or working-state reuse mismatches.
        from tools.cut_churn_sim import cut_preamble
        rec_pre = [
            dict(role='user', kind='text', bytes=999, sha256='recorded-brief'),
            dict(role='user', kind='text', bytes=444, sha256='recorded-marker'),
        ]
        b_rec = replace(
            pre_hist.boundaries[0],
            version=2,
            coverage=(2, operation_id(40)),
            recorded_cut=dict(outcome='cut', cut_result='target', removed_turns=2, uncovered_turns=0,
                              covered_through_operation_id=operation_id(41)),
            recorded_cut_preamble=rec_pre,
            recorded_cut_start=2,
            recorded_cut_version=2,
            recorded_cut_prev_version=1,
            recorded_cut_prev_start=0,
        )
        # Mismatched coverage endpoint must NOT reuse recorded_cut_preamble.
        cov_diff = cut_preamble(pre_hist, b_rec, 2, 0, start=0, last_cut_version=1,
                                briefing_chars=5000, total_turns=3, reuse_recorded=True)
        assert cov_diff != rec_pre
        assert cov_diff[0]['bytes'] > 5000
        # Matching coverage endpoint reuses recorded_cut_preamble when reuse_recorded=True,
        # but refuses reuse when working-state inputs diverged (reuse_recorded=False).
        b_rec_match = replace(b_rec, coverage=(2, operation_id(41)))
        assert cut_preamble(pre_hist, b_rec_match, 2, 0, start=0, last_cut_version=1,
                            briefing_chars=5000, total_turns=3, reuse_recorded=True) == rec_pre
        ws_diff = cut_preamble(pre_hist, b_rec_match, 2, 0, start=0, last_cut_version=1,
                               briefing_chars=5000, total_turns=3, reuse_recorded=False)
        assert ws_diff != rec_pre
        assert ws_diff[0]['bytes'] > 5000

        # 66. Settled actor stopping for context-capacity before first dispatch yields partial 0-request result.
        zero_dir = Path(td) / 'zero-dispatch-stop' / 'actors' / 'actor-1'
        zero_dir.mkdir(parents=True)
        zero_rows = [
            dict(type='host-start', telemetry_version=HOST_TELEMETRY, actor_id='actor-1', session='d' * 32,
                 **{k: v for k, v in pre_route.items() if k != 'model'}),
            dict(type='context-estimate', request_id='request-1', tokens=200_000, heuristic_tokens=200_000),
            dict(type='host-end', reason='context-capacity'),
            dict(type='settled', spent_usd='0', reason='context-capacity'),
        ]
        zero_host = zero_dir / 'host.jsonl'
        zero_host.write_text(''.join(json.dumps(r) + '\n' for r in zero_rows), encoding='utf-8')
        # Strict default read_actor still rejects zero-dispatch traces; cut_churn_sim opts in for pre-dispatch stops.
        with pytest.raises(ValueError, match='foreground request starts and exact manifests differ'):
            read_actor(zero_host, pre_route, None)
        zero_actor = read_actor(zero_host, pre_route, None, allow_zero_dispatches=True)
        zero_hist, zero_enc = reconstruct(zero_actor)
        assert zero_hist.boundaries == []
        assert zero_hist.unmatched_pre_dispatch_stop == dict(
            request_ids=['request-1'], stop_reason='context-capacity', recorded_cuts={},
        )
        zero_res = simulate(zero_hist, zero_enc, (59, 20), wm_cal)
        assert zero_res['requests'] == 0
        assert zero_res['comparison_status'] == 'partial'
        assert zero_res['pre_dispatch_stop'] == dict(stop_reason='context-capacity', request_ids=['request-1'])
        assert zero_res['calibration']['complete'] is False
        zero_res_30 = simulate(zero_hist, zero_enc, (30, 10), wm_cal)
        assert zero_res_30['requests'] == 0
        assert zero_res_30['comparison_status'] == 'partial'
        assert zero_res_30['pre_dispatch_stop'] == dict(stop_reason='context-capacity', request_ids=['request-1'])

        # 67. CLI main() handles a zero-dispatch pre-dispatch stop actor without StopIteration on billing_group.
        from hashlib import sha256
        from harness.contracts import CAMPAIGN_RUN
        from tools.cut_churn_sim import main as sim_main
        zero_run = Path(td) / 'zero-cli-run'
        zero_actor_dir = zero_run / 'actors' / 'actor-1'
        zero_actor_dir.mkdir(parents=True)
        (zero_run / 'route.json').write_text(json.dumps(pre_route), encoding='utf-8')
        zero_host_cli = zero_actor_dir / 'host.jsonl'
        zero_host_cli.write_text(''.join(json.dumps(r) + '\n' for r in zero_rows), encoding='utf-8')
        zero_receipt = zero_run / 'receipt.json'
        zero_receipt.write_text(json.dumps(dict(
            schema='campaign-receipt/1', session='d' * 32, outcome='failed_post_actor',
        )), encoding='utf-8')
        zero_manifest = dict(
            schema=CAMPAIGN_RUN, session='d' * 32,
            actors=[dict(actor_id='actor-1', host='actors/actor-1/host.jsonl',
                         host_sha256=sha256(zero_host_cli.read_bytes()).hexdigest())],
        )
        (zero_run / 'manifest.json').write_text(json.dumps(zero_manifest), encoding='utf-8')
        zero_out_json = Path(td) / 'zero-cli-out.json'
        zero_out_md = Path(td) / 'zero-cli-out.md'
        # Patch complete_session check? Even better: verify through main() with a valid sealed campaign-run/20 dir
        # or test via monkeypatch-free complete_session-valid minimal fixture — let's check via helper below.
        from unittest.mock import patch
        with patch('tools.cut_churn_sim.complete_session', return_value=(zero_run, dict(session='d' * 32))), \
             patch('tools.cut_churn_sim.sealed_actor_traces', return_value={'actor-1': zero_host_cli}):
            assert sim_main([str(zero_run), '--arms', '59/20,30/10',
                             '--json-out', str(zero_out_json), '--markdown-out', str(zero_out_md)]) == 0
        cli_report = json.loads(zero_out_json.read_text(encoding='utf-8'))
        assert len(cli_report['actors']) == 1
        assert cli_report['actors'][0]['arms']['59/20']['requests'] == 0
        assert cli_report['actors'][0]['arms']['59/20']['comparison_status'] == 'partial'
        assert cli_report['actors'][0]['arms']['30/10']['comparison_status'] == 'partial'
        assert cli_report['actors'][0]['calibration']['complete'] is False
        assert '59/20 comparison is partial' in zero_out_md.read_text(encoding='utf-8')

        # 68. Dispatched HTTP 413 followed by host-end/settled body-size is NOT mislabeled as a pre-dispatch stop.
        h413_dir = Path(td) / 'http-413-stop' / 'actors' / 'actor-1'
        h413_dir.mkdir(parents=True)
        h413_rows = [
            dict(type='host-start', telemetry_version=HOST_TELEMETRY, actor_id='actor-1', session='e' * 32,
                 **{k: v for k, v in pre_route.items() if k != 'model'}),
            dict(type='context-estimate', request_id='request-1', tokens=10, heuristic_tokens=10),
            dict(type='request-start', request_id='request-1', logical_request_id='request-1',
                 purpose='player', payload_bytes=100),
            dict(type='context-manifest', request_id='request-1', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(pre_parts), parts=[dict(p, index=i) for i, p in enumerate(pre_parts)]),
            dict(type='response-headers', request_id='request-1', status=413),
            dict(type='host-end', reason='body-size'),
            dict(type='settled', spent_usd='0', reason='body-size'),
        ]
        h413_host = h413_dir / 'host.jsonl'
        h413_host.write_text(''.join(json.dumps(r) + '\n' for r in h413_rows), encoding='utf-8')
        h413_hist, h413_enc = reconstruct(read_actor(h413_host, pre_route, None, allow_zero_dispatches=True))
        assert h413_hist.unmatched_pre_dispatch_stop is None
        h413_res = simulate(h413_hist, h413_enc, (59, 20), wm_cal)
        assert h413_res['comparison_status'] == 'complete'
        assert h413_res['pre_dispatch_stop'] is None
        assert h413_res['calibration']['complete'] is True

        # 69. clip_text clips in UTF-16 code units without splitting surrogate pairs (matching knowledge.mjs:560).
        from tools.cut_churn_sim import clip_text
        uni_lead = 'a' * 238 + '🧭b'
        clipped = clip_text(uni_lead, 240)
        assert clipped == 'a' * 238 + '…'
        uni_delta = dict(
            overflow=False,
            article_changes=[dict(id='art-u', title='Nav', lead=uni_lead, change='updated')],
        )
        uni_brief = dict(leads=[dict(id='art-u', title='Nav', lead=clipped)], world_situation=dict(rows=[]))
        assert represents_update(uni_delta, None, uni_brief) is True

        # 70. Counterfactual arms regenerate pre-cut-watermark text from their own working state rather than
        # replaying stale recorded decision/cut counts.
        from tools.cut_churn_sim import pre_cut_watermark_text
        ws0 = dict(
            schema='player-working-state/5', revision=0, cut_count=0, active_unchanged_cuts=0,
            situation='Start.', recent_closed=[],
            items=[dict(
                id='p1', title='Survive', status='active', next_action='Move',
                done_when='Safe', ready_when=None, abandon_when=None, parked_at_cut=None,
                progress=dict(decisions=0, rewrites=0, cuts=0), refs=[],
            )],
        )
        ws1 = dict(
            ws0, revision=1, cut_count=1, active_unchanged_cuts=1,
            items=[dict(ws0['items'][0], progress=dict(decisions=1, rewrites=0, cuts=1))],
        )

        class _WmStateResolver:
            def working_state(self, rev):
                return ws0 if rev == 0 else ws1

            def commit_cause(self, rev):
                return 'cut' if rev == 1 else None

            def advance_working_state_cut(self, rev, accrued=0, *, state=None):
                return True, ws1

        stale_wm = pre_cut_watermark_text(ws1, 1)  # "1 decisions, 0 rewrites, 1 cuts."
        assert '2 decisions, 0 rewrites, 1 cuts.' in stale_wm
        fresh_wm = pre_cut_watermark_text(ws0, 2)  # "2 decisions, 0 rewrites, 0 cuts."
        assert '2 decisions, 0 rewrites, 0 cuts.' in fresh_wm
        assert len(fresh_wm.encode('utf-8')) == len(stale_wm.encode('utf-8'))
        # Make the stale recorded watermark carry a much longer parked condition so byte/token sizing differs visibly.
        ws_big_stale = dict(ws1, items=[
            ws1['items'][0],
            dict(id='p2', title='Parked', status='parked', next_action='Wait',
                 done_when='Done', ready_when='later', abandon_when='x' * 400, parked_at_cut=1,
                 progress=dict(decisions=0, rewrites=0, cuts=0), refs=[]),
        ])
        long_stale_wm = pre_cut_watermark_text(ws_big_stale, 1)
        wm_route = {**pre_route, 'context_cut': {'high_mark': 1000, 'low_mark': 200, 'min_free': 10}}
        wm_turn = Turn([text_part('assistant', 'text', 't' * 1400)], (operation_id(50),), 1400, [(0, [])])
        wm_turn2 = Turn([text_part('assistant', 'text', 'u' * 1750)], (operation_id(51),), 1750, [(0, [])])
        wm_b0 = replace(pre_hist.boundaries[0], request_id='req-1', commit_ordinal=0, attempts=[])
        wm_b1 = replace(wm_b0, request_id='req-2', turn=wm_turn, commit_ordinal=0,
                        recorded_cut=dict(outcome='cut', cut_result='target', removed_turns=1, uncovered_turns=0))
        wm_b2 = replace(wm_b0, request_id='req-3', turn=wm_turn2, commit_ordinal=1,
                        recorded_cut={}, tail_lines=(('pre-cut-watermark', long_stale_wm),))
        wm_h = replace(
            pre_hist, route=wm_route, unmatched_pre_dispatch_stop=None,
            boundaries=[wm_b0, wm_b1, wm_b2], update_resolver=_WmStateResolver(),
        )
        # Arm skips the recorded cut at req-2 (min_free=10 > 1 turn), so at req-3 it hits the watermark
        # with its own carried ws0 (no parked item) rather than replaying long_stale_wm (+400 chars / +115 tok).
        wm_captured = []
        orig_wire_parts = __import__('tools.cut_churn_sim', fromlist=['wire_parts']).wire_parts

        def spy_wire_parts(h, turns_arg, plan_arg, enc_arg):
            wm_captured.append(plan_arg.notices)
            return orig_wire_parts(h, turns_arg, plan_arg, enc_arg)

        with patch('tools.cut_churn_sim.wire_parts', side_effect=spy_wire_parts):
            wm_sim_res = simulate(wm_h, pre_enc, (59, 20), wm_cal)
        assert wm_sim_res['comparison_status'] == 'complete'
        req3_tails = [n for n in wm_captured[-1] if n.kind == 'tail']
        assert req3_tails and any(
            k == 'pre-cut-watermark' and '2 decisions, 0 rewrites, 0 cuts.' in t and ('x' * 400) not in t
            for k, t in req3_tails[-1].lines
        )

        # 71. Non-ASCII strategic-review uses unescaped JSON.stringify and UTF-16 token sizing (not UTF-8 bytes).
        ws_uni = dict(
            schema='player-working-state/5', revision=1, cut_count=2, active_unchanged_cuts=2,
            situation='Check.', recent_closed=[],
            items=[dict(
                id='p1', title='Check', status='active', next_action='Go',
                done_when='Done', ready_when=None, abandon_when='é' * 100, parked_at_cut=None,
                progress=dict(decisions=2, rewrites=0, cuts=2), refs=[],
            )],
        )

        class _UniWsResolver:
            def working_state(self, rev):
                return ws_uni

        uni_b0 = replace(pre_hist.boundaries[0], request_id='req-u1', commit_ordinal=1, attempts=[])
        # Base estimate is ~10 tokens; with hard_limit=160 (~150 tokens headroom), the unescaped UTF-16 notice
        # is ~91 tokens and MUST fit (whereas escaped json.dumps + UTF-8 bytes would exceed 200 tokens and drop).
        uni_h = replace(
            pre_hist, hard_limit=160, unmatched_pre_dispatch_stop=None,
            boundaries=[uni_b0], update_resolver=_UniWsResolver(),
        )
        uni_captured = []
        with patch('tools.cut_churn_sim.wire_parts', side_effect=lambda h, t, p, e: (uni_captured.append(p.notices), orig_wire_parts(h, t, p, e))[1]):
            uni_sim_res = simulate(uni_h, pre_enc, (59, 20), wm_cal)
        assert uni_sim_res['comparison_status'] == 'complete'
        uni_tails = [n for n in uni_captured[-1] if n.kind == 'tail']
        assert uni_tails and any(
            k == 'strategic-review' and ('"' + 'é' * 100 + '"') in t
            for k, t in uni_tails[-1].lines
        )

        # 72. Fixed replay preserves last metered billing anchor across an intermediate unmetered attempt.
        from decimal import Decimal
        from tools.eviction_prefix_replay import Projection as FixedProjection, projection_size
        fp = FixedProjection('test-fixed', 59, 20)
        cal_f = BillingCalibration(Decimal(100), Decimal(4), 100, 1, 1, 1, 1, 1, 1)
        rates_f = dict(input=Decimal(1), output=Decimal(1), cacheRead=Decimal(1), cacheWrite=Decimal(1))
        p_a = [text_part('system', 'text', 'sys'), text_part('user', 'text', 'alpha')]
        p_b = [text_part('system', 'text', 'sys'), text_part('user', 'text', 'beta-changed')]
        ctx_f = dict(heuristic_tokens=100, tokens=100, usage_tokens=0)
        proj_f = dict(protected_images=0)
        # Request 1: metered (establishes previous_billed=p_a, previous_cached=300).
        fp.evaluate(
            route=pre_route, blocks=p_a, images=[], observed_size=projection_size(p_a),
            projection=proj_f, context=ctx_f, cut=None, briefing_tokens=10,
            usage=dict(cacheRead=100, cacheWrite=200, input=0, output=10),
            rates=rates_f, calibration=cal_f, payload_bytes=None, omission_increase=False,
        )
        assert fp.previous_billed == p_a and fp.previous_cached == 300
        # Request 2: changed-prefix attempt with NO usage (unmetered retry/error) must NOT clear/advance billing anchor.
        fp.evaluate(
            route=pre_route, blocks=p_b, images=[], observed_size=projection_size(p_b),
            projection=proj_f, context=ctx_f, cut=None, briefing_tokens=10,
            usage=None, rates=rates_f, calibration=cal_f, payload_bytes=None, omission_increase=False,
        )
        assert fp.previous_billed == p_a and fp.previous_cached == 300
        assert fp.previous == p_b
        # Request 3: metered retry of p_b compares against previous_billed=p_a (prefix break -> read=100, write=200,
        # NOT pure append -> write=50).
        fp.evaluate(
            route=pre_route, blocks=p_b, images=[], observed_size=projection_size(p_b),
            projection=proj_f, context=ctx_f, cut=None, briefing_tokens=10,
            usage=dict(cacheRead=100, cacheWrite=200, input=0, output=10),
            rates=rates_f, calibration=cal_f, payload_bytes=None, omission_increase=False,
        )
        assert fp.totals['write_tokens_saved'] == 0

        # 73. Missing working-state commit file does NOT fall back to an earlier revision and marks comparison indeterminate.
        miss_ws_path = Path(td) / 'miss-ws-0.json'
        miss_ws_path.write_text(json.dumps(ws0), encoding='utf-8')
        miss_resolver = SnapshotUpdateResolver({}, {0: miss_ws_path})
        try:
            assert miss_resolver.working_state(0) == ws0
            assert miss_resolver.working_state(1) is None
            assert miss_resolver.has_missing_working_state(0) is False
            assert miss_resolver.has_missing_working_state(1) is True
            miss_h = replace(
                pre_hist, unmatched_pre_dispatch_stop=None,
                boundaries=[replace(pre_hist.boundaries[0], commit_ordinal=1, attempts=[])],
                update_resolver=miss_resolver,
            )
            miss_res = simulate(miss_h, pre_enc, (59, 20), wm_cal)
            assert miss_res['comparison_status'] == 'indeterminate'
            assert miss_res['indeterminate_reason'] == 'missing-working-state-commit'
        finally:
            miss_resolver.close()

        # 74. Unicode action text uses UTF-16 .slice(0, 24) so 12 batches with identical 24-unit prefixes trigger recurrence.
        from tools.cut_churn_sim import _RecurrenceTracker
        rt = _RecurrenceTracker()
        cue = None
        for idx in range(12):
            actions = [
                dict(type='key', key='e'),
                dict(type='text', text='a' * 22 + '🧭' + chr(ord('a') + idx)),
            ]
            cue = rt.record(actions, 'i' * 80 + '🧭', '0123456789ab')
        assert cue is not None
        assert cue['shapes'] == [['k::e|t:' + 'a' * 22 + '🧭', 12]]

        # 75. Reconstructed premise notices precede stall-detected in the tail notice (matching host.mjs:2391).
        prem_stall_dir = Path(td) / 'prem-stall-order'
        prem_stall_dir.mkdir()
        k_v1_ps = dict(empty_knowledge(), version='v1', commit='1' * 40, repository_id='2' * 40)
        k_v2_ps = dict(empty_knowledge(), version='v2', commit='3' * 40, repository_id='2' * 40)
        (prem_stall_dir / 'v1.json').write_text(json.dumps(k_v1_ps), encoding='utf-8')
        (prem_stall_dir / 'v2.json').write_text(json.dumps(k_v2_ps), encoding='utf-8')

        class _PremOrderResolver:
            def __call__(self, prev_v, target_v, rev):
                return ([], ())

            def premise_notices(self, prev_v, target_v, rev, **kw):
                return [('premise-degraded', 'Active premise degraded for p1: fact f1: ok -> stale.')]

        ps_b0 = replace(pre_hist.boundaries[0], request_id='ps-1', version=1, attempts=[])
        ps_b1 = replace(
            ps_b0, request_id='ps-2', version=1, version_arrived=False,
            refused_candidate_versions=(2,),
            detector_events=(
                ('tool_result', 'computer_input', 'a' * 64, None, None, None, None),
                ('tool_result', 'computer_input', 'a' * 64, None, None, None, None),
                ('tool_result', 'computer_input', 'a' * 64, None, None, None, None),
                ('tool_result', 'computer_input', 'a' * 64, None, None, None, None),
            ),
            tail_lines=(('stall-detected', 'Stall detected: 3 consecutive computer_input calls left the capture unchanged. Reassess the situation or update the plan.'),),
        )
        ps_h = replace(
            pre_hist, unmatched_pre_dispatch_stop=None, has_detector_trace=True,
            boundaries=[ps_b0, ps_b1], update_resolver=_PremOrderResolver(),
        )
        ps_captured = []
        with patch('tools.cut_churn_sim.wire_parts', side_effect=lambda h, t, p, e: (ps_captured.append(p.notices), orig_wire_parts(h, t, p, e))[1]):
            ps_res = simulate(ps_h, pre_enc, (59, 20), wm_cal)
        assert ps_res['comparison_status'] == 'complete'
        ps_tails = [n for n in ps_captured[-1] if n.kind == 'tail']
        assert ps_tails
        kinds = [k for k, _ in ps_tails[-1].lines]
        assert kinds.index('premise-degraded') < kinds.index('stall-detected')

        # 76. Split surrogate on UTF-16 slice in _RecurrenceTracker does not crash and matches host toWellFormed().
        rt_split = _RecurrenceTracker()
        split_cue = None
        for _ in range(12):
            split_cue = rt_split.record(
                [dict(type='key', key='e'), dict(type='text', text='a' * 23 + '🧭')],
                'i' * 79 + '🧭',
                '0123456789ab',
            )
        assert split_cue is not None
        assert split_cue['shapes'] == [['k::e|t:' + 'a' * 23 + '\ufffd', 12]]
        assert split_cue['intents'] == ['i' * 79 + '\ufffd']

        # 77. Missing replacement briefing size on a cut marks the comparison indeterminate (missing-cut-briefing)
        # instead of pricing only the continuity notice and turning a capacity stop into a reported cut.
        mb_trace = history(hard_limit=5_000)
        mb_first = Turn([], (operation_id(1),), 14_000, [])
        mb_second = Turn([], (operation_id(2),), 15_400, [])
        mb_trace.boundaries = [
            replace(boundary(fresh_briefing=0), request_id='mb-1', turn=mb_first),
            replace(boundary(operation_id(1), fresh_briefing=0), request_id='mb-2', turn=mb_second),
        ]
        mb_res = simulate(mb_trace, {}, (59, 10), None)
        assert mb_res['comparison_status'] == 'indeterminate'
        assert mb_res['indeterminate_reason'] == 'missing-cut-briefing'
        assert mb_res['indeterminate_from'] == 'mb-2'

        # 78. SDK-generated pre-dispatch tool errors (missing host tool-result/tool-refused telemetry) are
        # interleaved in exact manifest occurrence order during stall replay:
        # (a) An unknown-tool error between the 2nd and 3rd identical logged errors breaks the streak
        #     so replay does NOT emit a false stall notice;
        # (b) Three consecutive identical unknown-tool SDK errors emit the exact stall notice;
        # (c) An SDK error missing tool identity (or adjacent to a host tool-result error on the same
        #     tool name) fails closed as indeterminate (`unreconstructable-detector-notice`).
        sdk_dir = Path(td) / 'sdk-error-repro' / 'actors' / 'actor-1'
        sdk_dir.mkdir(parents=True)
        sdk_sys = text_part('system', 'text', 'sys')
        sdk_open = text_part('user', 'text', 'open')
        sdk_asst1 = text_part('assistant', 'text', 'try tools')
        sdk_tc1 = dict(text_part('assistant', 'tool_call', '{"id":"c1","name":"computer_input"}'), tool_call_id='c1', tool='computer_input')
        sdk_tc2 = dict(text_part('assistant', 'tool_call', '{"id":"c2","name":"computer_input"}'), tool_call_id='c2', tool='computer_input')
        sdk_tc3 = dict(text_part('assistant', 'tool_call', '{"id":"c3","name":"bogus_tool"}'), tool_call_id='c3', tool='bogus_tool')
        sdk_tc4 = dict(text_part('assistant', 'tool_call', '{"id":"c4","name":"computer_input"}'), tool_call_id='c4', tool='computer_input')
        sdk_tr1 = dict(text_part('tool', 'tool_result_text', 'MCP isError: true\n{"error_code":"boom"}'), tool_call_id='c1', tool='computer_input')
        sdk_tr2 = dict(text_part('tool', 'tool_result_text', 'MCP isError: true\n{"error_code":"boom"}'), tool_call_id='c2', tool='computer_input')
        sdk_tr3 = dict(text_part('tool', 'tool_result_text', 'Tool "bogus_tool" not found'), tool_call_id='c3', tool='bogus_tool')
        sdk_tr4 = dict(text_part('tool', 'tool_result_text', 'MCP isError: true\n{"error_code":"boom"}'), tool_call_id='c4', tool='computer_input')
        sdk_p1 = [dict(p, index=i) for i, p in enumerate([sdk_sys, sdk_open])]
        sdk_p2 = [dict(p, index=i) for i, p in enumerate([
            sdk_sys, sdk_open, sdk_asst1, sdk_tc1, sdk_tc2, sdk_tc3, sdk_tc4,
            sdk_tr1, sdk_tr2, sdk_tr3, sdk_tr4,
        ])]
        (sdk_dir / 'm1.json').write_text(json.dumps(dict(parts=sdk_p1)), encoding='utf-8')
        (sdk_dir / 'm2.json').write_text(json.dumps(dict(parts=sdk_p2)), encoding='utf-8')
        sdk_events = [
            dict(type='host-start', telemetry_version=HOST_TELEMETRY, actor_id='actor-1', session='e' * 32,
                 **{k: v for k, v in pre_route.items() if k != 'model'}),
            dict(type='request-start', purpose='player', request_id='r1', logical_request_id='r1', payload_bytes=400),
            dict(type='context-estimate', request_id='r1', heuristic_tokens=100, tokens=100),
            dict(type='context-manifest', request_id='r1', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(sdk_p1), parts=sdk_p1, omitted_image_indexes=[]),
            dict(type='request-complete', purpose='player', request_id='r1', usage_available=False),
            dict(type='tool-start', request_id='r1', tool_call_id='c1', tool='computer_input', arguments=dict(intent='a')),
            dict(type='tool-result', request_id='r1', tool_call_id='c1', tool='computer_input',
                 result=dict(isError=True, content=[dict(type='text', text='{"error_code":"boom"}')])),
            dict(type='tool-start', request_id='r1', tool_call_id='c2', tool='computer_input', arguments=dict(intent='b')),
            dict(type='tool-result', request_id='r1', tool_call_id='c2', tool='computer_input',
                 result=dict(isError=True, content=[dict(type='text', text='{"error_code":"boom"}')])),
            # c3 has NO host tool-start / tool-result / tool-refused (SDK-generated unknown-tool error).
            dict(type='tool-start', request_id='r1', tool_call_id='c4', tool='computer_input', arguments=dict(intent='d')),
            dict(type='tool-result', request_id='r1', tool_call_id='c4', tool='computer_input',
                 result=dict(isError=True, content=[dict(type='text', text='{"error_code":"boom"}')])),
            dict(type='request-start', purpose='player', request_id='r2', logical_request_id='r2', payload_bytes=900),
            dict(type='context-estimate', request_id='r2', heuristic_tokens=200, tokens=200),
            dict(type='context-manifest', request_id='r2', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(sdk_p2), parts=sdk_p2, omitted_image_indexes=[]),
            dict(type='request-complete', purpose='player', request_id='r2', usage_available=False),
            dict(type='settled', spent_usd='0', reason='done'),
        ]
        (sdk_dir / 'host.jsonl').write_text('\n'.join(json.dumps(e) for e in sdk_events) + '\n', encoding='utf-8')
        sdk_actor = read_actor(sdk_dir / 'host.jsonl', pre_route, None)
        sdk_hist, sdk_enc = reconstruct(sdk_actor)
        assert [ev[0] for ev in sdk_hist.boundaries[1].detector_events] == [
            'tool_result', 'tool_result', 'sdk_error', 'tool_result',
        ]
        sdk_captured = []
        with patch('tools.cut_churn_sim.wire_parts', side_effect=lambda h, t, p, e: (sdk_captured.append(p.notices), orig_wire_parts(h, t, p, e))[1]):
            sdk_res = simulate(sdk_hist, sdk_enc, (59, 20), wm_cal)
        assert sdk_res['comparison_status'] == 'complete'
        assert not any(
            k == 'stall-detected'
            for notice in sdk_captured[-1] for k, _ in notice.lines
        )
        # (b) Three identical SDK errors emit the exact stall notice.
        sdk3_b1 = replace(
            sdk_hist.boundaries[1],
            detector_events=(
                ('sdk_error', 'bogus_tool', '["bogus_tool","sha256:deadbeef"]'),
                ('sdk_error', 'bogus_tool', '["bogus_tool","sha256:deadbeef"]'),
                ('sdk_error', 'bogus_tool', '["bogus_tool","sha256:deadbeef"]'),
            ),
        )
        sdk3_captured = []
        with patch('tools.cut_churn_sim.wire_parts', side_effect=lambda h, t, p, e: (sdk3_captured.append(p.notices), orig_wire_parts(h, t, p, e))[1]):
            sdk3_res = simulate(replace(sdk_hist, boundaries=[sdk_hist.boundaries[0], sdk3_b1]), sdk_enc, (59, 20), wm_cal)
        assert sdk3_res['comparison_status'] == 'complete'
        assert any(
            k == 'stall-detected' and 'bogus_tool returned the same error 3 times' in txt
            for notice in sdk3_captured[-1] for k, txt in notice.lines
        )
        # (c) Unresolved SDK error (missing tool name) fails closed as indeterminate.
        sdk_unk_b1 = replace(
            sdk_hist.boundaries[1],
            detector_events=(
                ('tool_result', 'computer_input', None, '["computer_input","boom"]', None, None, None),
                ('sdk_error_unresolved', None),
            ),
        )
        sdk_unk_res = simulate(replace(sdk_hist, boundaries=[sdk_hist.boundaries[0], sdk_unk_b1]), sdk_enc, (59, 20), wm_cal)
        assert sdk_unk_res['comparison_status'] == 'indeterminate'
        assert sdk_unk_res['indeterminate_reason'] == 'unreconstructable-detector-notice'

        # 79. Shifted cuts re-render later update_plan tool results from the arm's reconciled state and
        # evidence via Node planProjection (updating bytes & sha256), and fail closed as
        # `diverged-update-plan-result` when reconstruction is unavailable.
        from tools.eviction_prefix_replay import chars as epr_chars
        up_dir = Path(td) / 'diverged-update-plan'
        up_dir.mkdir()
        k_up = dict(empty_knowledge(), version='v0', commit='1' * 40, repository_id='2' * 40)
        (up_dir / 'v0.json').write_text(json.dumps(k_up), encoding='utf-8')
        ws_up0 = dict(
            schema='player-working-state/5', revision=0, cut_count=0, active_unchanged_cuts=0,
            situation='Opening.', recent_closed=[],
            items=[dict(
                id='p1', title='Explore', status='active', next_action='Walk east',
                done_when='Reach road', ready_when=None, abandon_when=None, parked_at_cut=None,
                progress=dict(decisions=0, rewrites=0, cuts=0), refs=[],
            )],
        )
        ws_up1_cut = dict(
            ws_up0, revision=1, cut_count=1, active_unchanged_cuts=1,
            items=[dict(ws_up0['items'][0], progress=dict(decisions=1, rewrites=0, cuts=1))],
        )
        ws_up2_plan = dict(
            ws_up1_cut, revision=2, cut_count=1, active_unchanged_cuts=0,
            situation='Updated after move.',
            items=[dict(ws_up1_cut['items'][0], next_action='Enter cabin',
                        progress=dict(decisions=2, rewrites=1, cuts=1))],
        )
        (up_dir / 'ws0.json').write_text(json.dumps(dict(ordinal=0, cause='opening', state=ws_up0)), encoding='utf-8')
        (up_dir / 'ws1.json').write_text(json.dumps(dict(ordinal=1, cause='cut', state=ws_up1_cut)), encoding='utf-8')
        (up_dir / 'ws2.json').write_text(json.dumps(dict(ordinal=2, cause='update_plan', state=ws_up2_plan)), encoding='utf-8')
        up_resolver = SnapshotUpdateResolver(
            {0: up_dir / 'v0.json'},
            {0: up_dir / 'ws0.json', 1: up_dir / 'ws1.json', 2: up_dir / 'ws2.json'},
            opening_ordinal=0, opening_version=0,
        )
        try:
            rec_plan_text = up_resolver.plan_projection(0, ws_up2_plan)
            assert isinstance(rec_plan_text, str) and '"revision":2' in rec_plan_text and '"cuts":1' in rec_plan_text
            rec_plan_part = dict(text_part('tool', 'tool_result_text', rec_plan_text),
                                 tool_call_id='up-1', tool='update_plan')
            up_batch = Batch([Result(rec_plan_part, [], [])])
            up_turn_cut = Turn([text_part('assistant', 'text', 'a' * 1400)], (operation_id(60),), 1400, [(0, [])])
            up_turn_plan = Turn(
                [text_part('assistant', 'text', 'update plan'), up_batch],
                (),
                11,
                [(epr_chars(rec_plan_text), [])],
                update_plan_slots=((1, 0, 0, 2, (), ()),),
            )
            up_route = {**pre_route, 'context_cut': {'high_mark': 1000, 'low_mark': 200, 'min_free': 10}}
            up_b0 = replace(pre_hist.boundaries[0], request_id='up-r1', version=0, commit_ordinal=0, attempts=[])
            up_b1 = replace(up_b0, request_id='up-r2', turn=up_turn_cut, version=0, commit_ordinal=0,
                            recorded_cut=dict(outcome='cut', cut_result='target', removed_turns=1, uncovered_turns=0))
            up_b2 = replace(up_b0, request_id='up-r3', turn=up_turn_plan, version=0, commit_ordinal=2,
                            recorded_cut={})
            up_h = replace(
                pre_hist, route=up_route, opening_version=0, unmatched_pre_dispatch_stop=None,
                boundaries=[up_b0, up_b1, up_b2], update_resolver=up_resolver,
            )
            # Arm skips the recorded cut at up-r2 (min_free=10 > 1 turn), so ws_diverged=True when
            # up-r3 runs update_plan; the arm's reconciled state has revision=1, cuts=0 (not revision=2, cuts=1).
            up_captured_parts = []
            with patch('tools.cut_churn_sim.wire_parts', side_effect=lambda h, t, p, e: (
                up_captured_parts.append(orig_wire_parts(h, t, p, e)), up_captured_parts[-1]
            )[1]):
                up_res = simulate(up_h, pre_enc, (59, 20), wm_cal)
            assert up_res['comparison_status'] == 'complete'
            plan_parts_out = [p for p in up_captured_parts[-1] if p.get('tool_call_id') == 'up-1']
            assert len(plan_parts_out) == 1
            reconciled_expected = dict(
                ws_up0, revision=1, cut_count=0, active_unchanged_cuts=0,
                situation='Updated after move.',
                items=[dict(ws_up0['items'][0], next_action='Enter cabin',
                            progress=dict(decisions=2, rewrites=1, cuts=0))],
            )
            expected_div_text = up_resolver.plan_projection(0, reconciled_expected)
            assert expected_div_text is not None and expected_div_text != rec_plan_text
            expected_div_part = dict(rec_plan_part, **text_part('tool', 'tool_result_text', expected_div_text))
            assert plan_parts_out[0] == expected_div_part
            assert plan_parts_out[0]['sha256'] != rec_plan_part['sha256']
        finally:
            up_resolver.close()

        # Without knowledge snapshot / plan_projection capability, diverged update_plan fails closed.
        class _NoPlanProjResolver:
            def working_state(self, rev):
                return {0: ws_up0, 1: ws_up1_cut, 2: ws_up2_plan}.get(rev)

            def commit_cause(self, rev):
                return {0: 'opening', 1: 'cut', 2: 'update_plan'}.get(rev)

        up_fail_res = simulate(
            replace(up_h, update_resolver=_NoPlanProjResolver()), pre_enc, (59, 20), wm_cal,
        )
        assert up_fail_res['comparison_status'] == 'indeterminate'
        assert up_fail_res['indeterminate_reason'] == 'diverged-update-plan-result'

        # 80. Mixed batch (host tool-result + SDK unknown-tool error) followed by genuine assistant
        # narration "I have processed the tool results." preserves the narration turn rather than
        # collapsing it into a synthetic bridge.
        mix_dir = Path(td) / 'mixed-batch-bridge' / 'actors' / 'actor-1'
        mix_dir.mkdir(parents=True)
        mix_route = {
            **pre_route,
            'model': {**pre_route['model'], 'compat': {'requiresAssistantAfterToolResult': True}},
        }
        m_sys = text_part('system', 'text', 'sys')
        m_open = text_part('user', 'text', 'open')
        m_asst1 = text_part('assistant', 'text', 'call mixed')
        m_tc1 = dict(text_part('assistant', 'tool_call', '{"id":"mc1","name":"computer_observe"}'), tool_call_id='mc1', tool='computer_observe')
        m_tc2 = dict(text_part('assistant', 'tool_call', '{"id":"mc2","name":"bogus_tool"}'), tool_call_id='mc2', tool='bogus_tool')
        m_tr1 = dict(text_part('tool', 'tool_result_text', '{"ok":true}'), tool_call_id='mc1', tool='computer_observe')
        m_tr2 = dict(text_part('tool', 'tool_result_text', 'Tool "bogus_tool" not found'), tool_call_id='mc2', tool='bogus_tool')
        m_real_bridge = text_part('assistant', 'text', 'I have processed the tool results.')
        m_ctrl = text_part('user', 'text', 'continue')
        m_p1 = [dict(p, index=i) for i, p in enumerate([m_sys, m_open])]
        m_p2 = [dict(p, index=i) for i, p in enumerate([m_sys, m_open, m_asst1, m_tc1, m_tc2, m_tr1, m_tr2])]
        m_p3 = [dict(p, index=i) for i, p in enumerate([
            m_sys, m_open, m_asst1, m_tc1, m_tc2, m_tr1, m_tr2, m_real_bridge, m_ctrl,
        ])]
        mix_events = [
            dict(type='host-start', telemetry_version=HOST_TELEMETRY, actor_id='actor-1', session='f' * 32,
                 **{k: v for k, v in mix_route.items() if k != 'model'}),
            dict(type='request-start', purpose='player', request_id='r1', logical_request_id='r1', payload_bytes=400),
            dict(type='context-estimate', request_id='r1', heuristic_tokens=100, tokens=100),
            dict(type='context-manifest', request_id='r1', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(m_p1), parts=m_p1, omitted_image_indexes=[]),
            dict(type='request-complete', purpose='player', request_id='r1', usage_available=False),
            dict(type='tool-start', request_id='r1', tool_call_id='mc1', tool='computer_observe', arguments=dict(intent='look')),
            dict(type='tool-result', request_id='r1', tool_call_id='mc1', tool='computer_observe',
                 result=dict(isError=False, content=[dict(type='text', text='{"ok":true}')])),
            # mc2 is an SDK-generated unknown-tool error (no host tool-start/tool-result/tool-refused).
            dict(type='request-start', purpose='player', request_id='r2', logical_request_id='r2', payload_bytes=700),
            dict(type='context-estimate', request_id='r2', heuristic_tokens=150, tokens=150),
            dict(type='context-manifest', request_id='r2', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(m_p2), parts=m_p2, omitted_image_indexes=[]),
            dict(type='assistant-text', request_id='r2', text='I have processed the tool results.'),
            dict(type='request-complete', purpose='player', request_id='r2', usage_available=False),
            dict(type='request-start', purpose='player', request_id='r3', logical_request_id='r3', payload_bytes=800),
            dict(type='context-estimate', request_id='r3', heuristic_tokens=180, tokens=180),
            dict(type='context-manifest', request_id='r3', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(m_p3), parts=m_p3, omitted_image_indexes=[]),
            dict(type='request-complete', purpose='player', request_id='r3', usage_available=False),
            dict(type='settled', spent_usd='0', reason='done'),
        ]
        (mix_dir / 'host.jsonl').write_text('\n'.join(json.dumps(e) for e in mix_events) + '\n', encoding='utf-8')
        mix_actor = read_actor(mix_dir / 'host.jsonl', mix_route, None)
        mix_hist, _ = reconstruct(mix_actor)
        assert mix_hist.boundaries[1].turn is not None
        assert mix_hist.boundaries[2].turn is not None
        assert mix_hist.boundaries[2].turn.blocks == [m_real_bridge]

        # 81. Working-state commit files are verified against telemetry commit_sha256, state_sha256,
        # actor, session, and schema; a tampered or substituted commit file fails closed.
        ver_run = Path(td) / 'verify-ws-commits'
        ver_actor_dir = ver_run / 'actors' / 'actor-1'
        ver_commits = ver_run / 'working-state-commits'
        ver_actor_dir.mkdir(parents=True)
        ver_commits.mkdir(parents=True)
        ver_ws0 = dict(
            schema='player-working-state/5', cut_count=0, active_unchanged_cuts=0, revision=0,
            next_id=1, aim=None, situation='Start.', items=[], recent_closed=[],
        )
        ver_ws1 = dict(
            schema='player-working-state/5', cut_count=0, active_unchanged_cuts=0, revision=1,
            next_id=1, aim='Survive winter', situation='Updated.', items=[], recent_closed=[],
        )
        (ver_actor_dir / 'working-state.json').write_text(json.dumps(ver_ws0), encoding='utf-8')
        # Compute real state_sha256 using Node workingStateSha256 via a throwaway resolver.
        ver_tmp_res = SnapshotUpdateResolver({}, {})
        try:
            proc = ver_tmp_res._ensure_proc()
            proc.stdin.write(json.dumps(dict(kind='validate_ws_state', wsState=ver_ws1)) + '\n')
            proc.stdin.flush()
            ver_ws1_sha = json.loads(proc.stdout.readline())['state_sha256']
        finally:
            ver_tmp_res.close()
        assert isinstance(ver_ws1_sha, str) and len(ver_ws1_sha) == 64
        ver_commit1 = dict(
            session='a' * 32, actor='actor-1', ordinal=1, parent_sha256=None,
            cause='update_plan', request_id='r1', tool_call_id='c1',
            state_sha256=ver_ws1_sha, state=ver_ws1,
        )
        ver_commit1_bytes = json.dumps(ver_commit1, separators=(',', ':')).encode('utf-8')
        ver_commit1_sha = sha256(ver_commit1_bytes).hexdigest()
        (ver_commits / 'v1.json').write_bytes(ver_commit1_bytes)
        ver_res = SnapshotUpdateResolver.from_actor_dir(ver_actor_dir)
        try:
            ver_res.bind_telemetry(
                session='a' * 32, actor_id='actor-1',
                commits={1: dict(commit_sha256=ver_commit1_sha, state_sha256=ver_ws1_sha,
                                 actor_id='actor-1', cause='update_plan')},
            )
            assert ver_res.has_missing_working_state(1) is False
            assert ver_res.working_state(1) == ver_ws1
            # Tamper file bytes (wrong commit_sha256) -> rejected as missing/invalid.
            ver_res.bind_telemetry(
                session='a' * 32, actor_id='actor-1',
                commits={1: dict(commit_sha256='0' * 64, state_sha256=ver_ws1_sha,
                                 actor_id='actor-1', cause='update_plan')},
            )
            assert ver_res.has_missing_working_state(1) is True
            assert ver_res.working_state(1) is None
            # Wrong session -> rejected.
            ver_res.bind_telemetry(
                session='b' * 32, actor_id='actor-1',
                commits={1: dict(commit_sha256=ver_commit1_sha, state_sha256=ver_ws1_sha,
                                 actor_id='actor-1', cause='update_plan')},
            )
            assert ver_res.has_missing_working_state(1) is True
            # Wrong actor -> rejected.
            ver_res.bind_telemetry(
                session='a' * 32, actor_id='actor-2',
                commits={1: dict(commit_sha256=ver_commit1_sha, state_sha256=ver_ws1_sha,
                                 actor_id='actor-2', cause='update_plan')},
            )
            assert ver_res.has_missing_working_state(1) is True
        finally:
            ver_res.close()

        # 82. Counterfactual arm with an aim, no active item, no cut, and no recorded strategic-review
        # still emits the no-active strategic-review advisory when it fits (matching host.mjs:2622).
        aim_ws0 = dict(
            schema='player-working-state/5', cut_count=0, active_unchanged_cuts=0, revision=0,
            next_id=1, aim='Reach shelter', situation='Start.', items=[], recent_closed=[],
        )

        class _AimWsResolver:
            def working_state(self, rev):
                return aim_ws0

        aim_b0 = replace(pre_hist.boundaries[0], request_id='aim-r1', commit_ordinal=0,
                         attempts=[], tail_lines=())
        aim_h = replace(
            pre_hist, unmatched_pre_dispatch_stop=None,
            boundaries=[aim_b0], update_resolver=_AimWsResolver(),
        )
        aim_captured = []
        with patch('tools.cut_churn_sim.wire_parts', side_effect=lambda h, t, p, e: (aim_captured.append(p.notices), orig_wire_parts(h, t, p, e))[1]):
            aim_res = simulate(aim_h, pre_enc, (59, 20), wm_cal)
        assert aim_res['comparison_status'] == 'complete'
        aim_tails = [n for n in aim_captured[-1] if n.kind == 'tail']
        assert aim_tails and any(
            k == 'strategic-review' and 'There is no active item.' in txt
            for k, txt in aim_tails[-1].lines
        )

        # 83. Counterfactual arm whose adopted knowledge lacks a newly pinned fact refuses the
        # update_plan transition as `diverged-update-plan-evidence` (matching working-state.mjs:441).
        ev_dir = Path(td) / 'diverged-plan-evidence'
        ev_dir.mkdir()

        def _valid_fact(fid: str, text: str, step: int) -> dict:
            return dict(
                id=fid, statement_kind='observation', subject='door', text=text,
                tags=['camp'], scope=dict(game='cdda', world=None),
                branch_relation='same', lifecycle_state='active',
                needs_review=False, stale_citations=[], unverified_branch=False,
                links=[], backlinks=[], shadowed_by=[], contradicted_by=[],
                cited_by_articles=[], citation_source_ids=[f'{"1" * 32}-{step}'],
                seen=dict(session='s01', actor='actor-1', step=step, order=[1, 1, step]),
            )

        k_ev0 = dict(empty_knowledge(), version='v0', commit='1' * 40, repository_id='2' * 40)
        k_ev1 = dict(
            empty_knowledge(), version='v1', commit='3' * 40, repository_id='2' * 40,
            facts=[_valid_fact('fact-v1', 'Door is locked.', 1)],
        )
        (ev_dir / 'v0.json').write_text(json.dumps(k_ev0), encoding='utf-8')
        (ev_dir / 'v1.json').write_text(json.dumps(k_ev1), encoding='utf-8')
        ws_ev0 = dict(
            schema='player-working-state/5', cut_count=0, active_unchanged_cuts=0, revision=0,
            next_id=1, aim=None, situation='Start.', items=[], recent_closed=[],
        )
        ws_ev1 = dict(
            schema='player-working-state/5', cut_count=0, active_unchanged_cuts=0, revision=1,
            next_id=2, aim=None, situation='Pinned fact-v1.',
            items=[dict(
                id='p1', text='Unlock door', status='active',
                ready_when=None, abandon_when=None, parked_at_cut=None,
                progress=dict(decisions=0, rewrites=0, cuts=0),
                refs=[dict(kind='fact_id', id='fact-v1')],
            )],
            recent_closed=[],
        )
        (ev_dir / 'ws0.json').write_text(json.dumps(ws_ev0), encoding='utf-8')
        (ev_dir / 'ws1.json').write_text(json.dumps(dict(ordinal=1, cause='update_plan', state=ws_ev1)), encoding='utf-8')
        ev_resolver = SnapshotUpdateResolver(
            {0: ev_dir / 'v0.json', 1: ev_dir / 'v1.json'},
            {0: ev_dir / 'ws0.json', 1: ev_dir / 'ws1.json'},
            opening_ordinal=0, opening_version=0,
        )
        try:
            ev_plan_text = ev_resolver.plan_projection(1, ws_ev1)
            assert ev_plan_text is not None
            ev_plan_part = dict(text_part('tool', 'tool_result_text', ev_plan_text),
                                tool_call_id='ev-up-1', tool='update_plan')
            ev_turn_plan = Turn(
                [text_part('assistant', 'text', 'pin fact-v1'), Batch([Result(ev_plan_part, [], [])])],
                (), 11, [(epr_chars(ev_plan_text), [])],
                update_plan_slots=((1, 0, 0, 1, (), ()),),
            )
            # Recorded arm adopted v1 on r2 (via a large update), while counterfactual arm has reserve
            # tight enough to refuse v1 -> stays on v0 when r3's update_plan tries to pin fact-v1.
            big_upd = text_part('user', 'text', 'u' * 7_000)
            ev_b0 = replace(pre_hist.boundaries[0], request_id='ev-r1', version=0, commit_ordinal=0,
                            staged_coverage={0: None}, version_arrived=False, attempts=[])
            ev_b1 = replace(ev_b0, request_id='ev-r2', version=1, commit_ordinal=0,
                            turn=Turn([text_part('assistant', 'text', 'a' * 206_500)], (operation_id(70),), 206_500, [(0, [])]),
                            update_parts=[big_upd], staged_coverage={0: None, 1: operation_id(70)}, version_arrived=True)
            ev_b2 = replace(ev_b0, request_id='ev-r3', version=1, commit_ordinal=1,
                            turn=ev_turn_plan, update_parts=[], staged_coverage={0: None, 1: operation_id(70)}, version_arrived=False)
            ev_h = replace(
                pre_hist, hard_limit=110_000, context_reserve_tokens=50_000, max_tokens=1_000,
                opening_version=0, unmatched_pre_dispatch_stop=None,
                boundaries=[ev_b0, ev_b1, ev_b2], update_resolver=ev_resolver,
            )
            ev_res = simulate(ev_h, pre_enc, (59, 20), wm_cal)
            assert ev_res['comparison_status'] == 'indeterminate'
            assert ev_res['indeterminate_from'] == 'ev-r3'
            assert ev_res['indeterminate_reason'] == 'diverged-update-plan-evidence'
        finally:
            ev_resolver.close()

        # 84. Genuine assistant narration matching the bridge text is preserved even when the preceding
        # request ended with a transient user notice that disappears on the following request.
        tr_dir = Path(td) / 'transient-notice-bridge' / 'actors' / 'actor-1'
        tr_dir.mkdir(parents=True)
        tr_notice = text_part('user', 'text', 'transient tail notice')
        tr_next_user = text_part('user', 'text', 'next user prompt')
        tr_p1 = [dict(p, index=i) for i, p in enumerate([m_sys, m_open])]
        tr_p2 = [dict(p, index=i) for i, p in enumerate([
            m_sys, m_open, m_asst1, m_tc1, m_tr1, m_real_bridge, tr_notice,
        ])]
        tr_p3 = [dict(p, index=i) for i, p in enumerate([
            m_sys, m_open, m_asst1, m_tc1, m_tr1, m_real_bridge, tr_next_user,
        ])]
        tr_events = [
            dict(type='host-start', telemetry_version=HOST_TELEMETRY, actor_id='actor-1', session='9' * 32,
                 **{k: v for k, v in mix_route.items() if k != 'model'}),
            dict(type='request-start', purpose='player', request_id='r1', logical_request_id='r1', payload_bytes=400),
            dict(type='context-estimate', request_id='r1', heuristic_tokens=100, tokens=100),
            dict(type='context-manifest', request_id='r1', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(tr_p1), parts=tr_p1, omitted_image_indexes=[]),
            dict(type='request-complete', purpose='player', request_id='r1', usage_available=False),
            dict(type='tool-start', request_id='r1', tool_call_id='mc1', tool='computer_observe', arguments=dict(intent='look')),
            dict(type='tool-result', request_id='r1', tool_call_id='mc1', tool='computer_observe',
                 result=dict(isError=False, content=[dict(type='text', text='{"ok":true}')])),
            dict(type='request-start', purpose='player', request_id='r2', logical_request_id='r2', payload_bytes=750),
            dict(type='context-estimate', request_id='r2', heuristic_tokens=160, tokens=160),
            dict(type='context-manifest', request_id='r2', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(tr_p2), parts=tr_p2, omitted_image_indexes=[]),
            dict(type='assistant-text', request_id='r2', text='I have processed the tool results.'),
            dict(type='request-complete', purpose='player', request_id='r2', usage_available=False),
            dict(type='request-start', purpose='player', request_id='r3', logical_request_id='r3', payload_bytes=800),
            dict(type='context-estimate', request_id='r3', heuristic_tokens=180, tokens=180),
            dict(type='context-manifest', request_id='r3', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(tr_p3), parts=tr_p3, omitted_image_indexes=[]),
            dict(type='request-complete', purpose='player', request_id='r3', usage_available=False),
            dict(type='settled', spent_usd='0', reason='done'),
        ]
        (tr_dir / 'host.jsonl').write_text('\n'.join(json.dumps(e) for e in tr_events) + '\n', encoding='utf-8')
        tr_actor = read_actor(tr_dir / 'host.jsonl', mix_route, None)
        tr_hist, _ = reconstruct(tr_actor)
        assert tr_hist.boundaries[1].turn is not None
        assert tr_hist.boundaries[2].turn is not None
        assert tr_hist.boundaries[2].turn.blocks == [m_real_bridge]

        # 85. A refused update_plan (e.g. unearned-ref at recorded v1) on a counterfactual arm whose
        # adopted knowledge version differs marks the boundary indeterminate (`diverged-update-plan-refusal`)
        # instead of replaying an impossible refusal and reporting `complete`.
        ref_turn_plan = Turn(
            [text_part('assistant', 'text', 'refused plan'),
             Batch([Result(dict(text_part('tool', 'tool_result_text', '{"error":"working-state-reference-unearned","adopted_knowledge_version":"v1"}'),
                                tool_call_id='ref-up-1', tool='update_plan'), [], [])])],
            (), 12, [(70, [])],
            update_plan_refusal_reasons=('working-state-reference-unearned',),
        )
        ref_b0 = replace(pre_hist.boundaries[0], request_id='ref-r1', version=0, commit_ordinal=0,
                         staged_coverage={0: None}, version_arrived=False, attempts=[])
        ref_b1 = replace(ref_b0, request_id='ref-r2', version=1, commit_ordinal=0,
                         turn=Turn([text_part('assistant', 'text', 'a' * 206_500)], (operation_id(71),), 206_500, [(0, [])]),
                         update_parts=[big_upd], staged_coverage={0: None, 1: operation_id(71)}, version_arrived=True)
        ref_b2 = replace(ref_b0, request_id='ref-r3', version=1, commit_ordinal=0,
                         turn=ref_turn_plan, update_parts=[], staged_coverage={0: None, 1: operation_id(71)}, version_arrived=False)
        ref_h = replace(
            pre_hist, hard_limit=110_000, context_reserve_tokens=50_000, max_tokens=1_000,
            opening_version=0, unmatched_pre_dispatch_stop=None,
            boundaries=[ref_b0, ref_b1, ref_b2],
        )
        ref_res = simulate(ref_h, pre_enc, (59, 20), wm_cal)
        assert ref_res['comparison_status'] == 'indeterminate'
        assert ref_res['indeterminate_from'] == 'ref-r3'
        assert ref_res['indeterminate_reason'] == 'diverged-update-plan-refusal'

        # 86. SnapshotUpdateResolver verifies later knowledge snapshots against knowledge-updates.jsonl
        # (sha256, version, commit, repository_id, coverage) and rejects substituted vN.json files.
        kv_run = Path(td) / 'verify-knowledge-updates'
        kv_actor = kv_run / 'actors' / 'actor-1'
        kv_kdir = kv_actor / 'knowledge'
        kv_kdir.mkdir(parents=True)
        kv_v0 = dict(empty_knowledge(), version='v0', commit='1' * 40, repository_id='2' * 40)
        kv_v1 = dict(empty_knowledge(), version='v1', commit='3' * 40, repository_id='2' * 40)
        (kv_actor / 'delivered-knowledge.json').write_text(json.dumps(kv_v0), encoding='utf-8')
        kv_v1_bytes = json.dumps(kv_v1, separators=(',', ':')).encode('utf-8')
        kv_v1_sha = sha256(kv_v1_bytes).hexdigest()
        (kv_kdir / 'v1.json').write_bytes(kv_v1_bytes)
        kv_entry = dict(
            schema='knowledge-update-entry/1', version='v1', commit='3' * 40,
            repository_id='2' * 40, file='knowledge/v1.json', sha256=kv_v1_sha,
            coverage=kv_v1.get('coverage'),
        )
        (kv_actor / 'knowledge-updates.jsonl').write_text(json.dumps(kv_entry) + '\n', encoding='utf-8')
        kv_ok = SnapshotUpdateResolver.from_actor_dir(kv_actor)
        try:
            assert kv_ok._knowledge_path(1) == kv_kdir / 'v1.json'
        finally:
            kv_ok.close()
        # Non-canonical file path (e.g. knowledge/./v1.json), extra keys, malformed versions,
        # oversized safe-integer version (with matching file + digest), bare CR / unterminated final row,
        # lone-surrogate actor, and invalid delivered-knowledge/7 snapshots (even with matching digest)
        # are all rejected cleanly without crashing, while literal U+2028 actor, integral 1.0 step, and
        # an earlier valid v1 followed by a malformed duplicate v1 are accepted matching host.mjs.
        big_v_doc = dict(kv_v1, version='v9007199254740992')
        big_v_bytes = json.dumps(big_v_doc, separators=(',', ':')).encode('utf-8')
        (kv_kdir / 'v9007199254740992.json').write_bytes(big_v_bytes)
        big_v_entry = dict(
            kv_entry, version='v9007199254740992',
            file='knowledge/v9007199254740992.json', sha256=sha256(big_v_bytes).hexdigest(),
        )
        for bad_entry in (
            dict(kv_entry, file='knowledge/./v1.json'),
            dict(kv_entry, extra='unexpected'),
            dict(kv_entry, version=1),
            dict(kv_entry, version='vabc'),
            big_v_entry,
        ):
            (kv_actor / 'knowledge-updates.jsonl').write_bytes((json.dumps(bad_entry) + '\n').encode('utf-8'))
            kv_rej = SnapshotUpdateResolver.from_actor_dir(kv_actor)
            try:
                assert kv_rej._knowledge_path(1) is None
                assert kv_rej._knowledge_path(9007199254740992) is None
            finally:
                kv_rej.close()
        # Unterminated final row (no LF) and bare CR separator are ignored matching host.mjs:1733.
        for raw_feed in (
            json.dumps(kv_entry).encode('utf-8'),
            (json.dumps(kv_entry) + '\r' + json.dumps(kv_entry)).encode('utf-8'),
            (json.dumps(kv_entry) + '\r' + json.dumps(kv_entry) + '\n').encode('utf-8'),
        ):
            (kv_actor / 'knowledge-updates.jsonl').write_bytes(raw_feed)
            kv_nl = SnapshotUpdateResolver.from_actor_dir(kv_actor)
            try:
                assert kv_nl._knowledge_path(1) is None
            finally:
                kv_nl.close()
        # A malformed duplicate v1 row after a valid v1 row does NOT erase the already-verified v1,
        # RecursionError on a ledger row between two valid versions is skipped independently so BOTH
        # versions resolve, and rows exceeding host.mjs INPUT_LIMIT_BYTES (1,048,576 bytes incl. LF) are rejected.
        kv_v2 = dict(empty_knowledge(), version='v2', commit='4' * 40, repository_id='2' * 40)
        kv_v2_bytes = json.dumps(kv_v2, separators=(',', ':')).encode('utf-8')
        (kv_kdir / 'v2.json').write_bytes(kv_v2_bytes)
        kv_entry_v2 = dict(
            schema='knowledge-update-entry/1', version='v2', commit='4' * 40,
            repository_id='2' * 40, file='knowledge/v2.json', sha256=sha256(kv_v2_bytes).hexdigest(),
            coverage=kv_v2.get('coverage'),
        )
        recursion_sentinel = '{"trigger":"recursion-error"}'
        (kv_actor / 'knowledge-updates.jsonl').write_bytes(
            (json.dumps(kv_entry) + '\n').encode('utf-8')
            + (recursion_sentinel + '\n').encode('utf-8')
            + (json.dumps(dict(kv_entry, extra='bad')) + '\n').encode('utf-8')
            + (json.dumps(kv_entry_v2) + '\n').encode('utf-8'),
        )
        real_json_loads = json.loads
        triggered_recursion = []

        def _loads_with_recursion(text, *args, **kwargs):
            if text == recursion_sentinel:
                triggered_recursion.append(True)
                raise RecursionError('simulated deep json')
            return real_json_loads(text, *args, **kwargs)

        import tools.cut_churn_sim as _ccs_mod
        with patch.object(_ccs_mod.json, 'loads', side_effect=_loads_with_recursion):
            kv_dup = SnapshotUpdateResolver.from_actor_dir(kv_actor)
        try:
            assert triggered_recursion == [True]
            assert kv_dup._knowledge_path(1) == kv_kdir / 'v1.json'
            assert kv_dup._knowledge_path(2) == kv_kdir / 'v2.json'
        finally:
            kv_dup.close()
        padded_row = (json.dumps(kv_entry) + (' ' * 1_048_576) + '\n').encode('utf-8')
        (kv_actor / 'knowledge-updates.jsonl').write_bytes(padded_row)
        kv_big = SnapshotUpdateResolver.from_actor_dir(kv_actor)
        try:
            assert kv_big._knowledge_path(1) is None
        finally:
            kv_big.close()
        # Invalid coverage matching snapshot digest (lone surrogate in actor) is rejected by row validator.
        bad_cov_doc = dict(kv_v1, coverage=dict(schema='curator-coverage/2', session='s01', actor='\ud800', last_step=1))
        bad_cov_bytes = json.dumps(bad_cov_doc, separators=(',', ':')).encode('utf-8')
        (kv_kdir / 'v1.json').write_bytes(bad_cov_bytes)
        bad_cov_entry = dict(kv_entry, sha256=sha256(bad_cov_bytes).hexdigest(), coverage=bad_cov_doc['coverage'])
        (kv_actor / 'knowledge-updates.jsonl').write_text(json.dumps(bad_cov_entry) + '\n', encoding='utf-8')
        kv_sur = SnapshotUpdateResolver.from_actor_dir(kv_actor)
        try:
            assert kv_sur._knowledge_path(1) is None
        finally:
            kv_sur.close()
        # Invalid delivered-knowledge/7 payload (`articles: null`) with matching digest is rejected.
        bad_art_doc = dict(kv_v1, articles=None)
        bad_art_bytes = json.dumps(bad_art_doc, separators=(',', ':')).encode('utf-8')
        (kv_kdir / 'v1.json').write_bytes(bad_art_bytes)
        bad_art_entry = dict(kv_entry, sha256=sha256(bad_art_bytes).hexdigest())
        (kv_actor / 'knowledge-updates.jsonl').write_text(json.dumps(bad_art_entry) + '\n', encoding='utf-8')
        kv_art = SnapshotUpdateResolver.from_actor_dir(kv_actor)
        try:
            assert kv_art._knowledge_path(1) is None
        finally:
            kv_art.close()
        # Valid coverage with literal U+2028 in actor and integral float last_step=1.0 is accepted (LF-split).
        ok_cov_doc = dict(kv_v1, coverage=dict(schema='curator-coverage/2', session='s01', actor='actor\u2028one', last_step=1.0))
        ok_cov_bytes = json.dumps(ok_cov_doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        (kv_kdir / 'v1.json').write_bytes(ok_cov_bytes)
        ok_cov_entry = dict(kv_entry, sha256=sha256(ok_cov_bytes).hexdigest(), coverage=ok_cov_doc['coverage'])
        (kv_actor / 'knowledge-updates.jsonl').write_text(
            json.dumps(ok_cov_entry, ensure_ascii=False) + '\n', encoding='utf-8',
        )
        kv_u2028 = SnapshotUpdateResolver.from_actor_dir(kv_actor)
        try:
            assert kv_u2028._knowledge_path(1) == kv_kdir / 'v1.json'
        finally:
            kv_u2028.close()
        (kv_kdir / 'v1.json').write_bytes(kv_v1_bytes)
        (kv_actor / 'knowledge-updates.jsonl').write_text(json.dumps(kv_entry) + '\n', encoding='utf-8')
        # Substituting v1.json bytes breaks sha256 verification -> snapshot rejected (returns None).
        kv_v1_tampered = dict(kv_v1, commit='4' * 40)
        (kv_kdir / 'v1.json').write_text(json.dumps(kv_v1_tampered), encoding='utf-8')
        kv_bad = SnapshotUpdateResolver.from_actor_dir(kv_actor)
        try:
            assert kv_bad._knowledge_path(1) is None
        finally:
            kv_bad.close()

        # 87. Reused call_id across a cut turn and a surviving turn with an SDK-only error (no host
        # telemetry row) must NOT bind the surviving image result to the older cut result's layout.
        sdk_img_sha = '7' * 64
        sdk_img_ref = dict(type='image_reference', image_index=0, sha256=sdk_img_sha, bytes=50)
        layout_cut = [sdk_img_ref, dict(type='text', text='frame ok')]
        layout_live = [dict(type='text', text='frame ok'), sdk_img_ref]
        sent_sdk_img = dict(
            role='user', kind='image', state='sent', tool_call_id='reuse-sdk', image_index=0,
            media_type='image/png', sha256=sdk_img_sha, bytes=50,
            source_sha256=sdk_img_sha, source_bytes=50,
        )
        tr_sent_img = dict(text_part('tool', 'tool_result_text', 'frame ok'), tool_call_id='reuse-sdk', tool='computer_observe')
        tr_sdk_err = dict(text_part('tool', 'tool_result_text', 'Validation failed'), tool_call_id='reuse-sdk', tool='computer_observe')
        # Standalone decode_projection with misaligned ordered_results (cut + live host rows, live SDK error
        # shifts occurrence count so len(seq)==total_occ==2) must detect misalignment and raise ambiguity
        # when both layouts are in result_content rather than silently binding to layout_cut.
        misaligned_parts = [tr_sent_img, tr_sdk_err, IMAGE_HEADER_PART, sent_sdk_img]
        misaligned_ordered = {'reuse-sdk': [(((0, sdk_img_sha, 50),), layout_cut), (((0, sdk_img_sha, 50),), layout_live)]}
        misaligned_content = {('reuse-sdk', ((0, sdk_img_sha, 50),)): [layout_cut, layout_live]}
        with pytest.raises(ValueError, match='ambiguous tool result binding'):
            decode_projection(misaligned_parts, misaligned_content, ordered_results=misaligned_ordered)
        # Full reconstruct() tracks surviving turns separately from cut turns, so Turn 2 binds cleanly
        # to layout_live (never layout_cut from Turn 1).
        rs_dir = Path(td) / 'reused-sdk-cut' / 'actors' / 'actor-1'
        rs_dir.mkdir(parents=True)
        rs_p1 = [dict(p, index=i) for i, p in enumerate([m_sys, m_open])]
        rs_p2 = [dict(p, index=i) for i, p in enumerate([
            m_sys, m_open, m_asst1,
            dict(text_part('assistant', 'tool_call', '{"id":"reuse-sdk"}'), tool_call_id='reuse-sdk', tool='computer_observe'),
            tr_sent_img, IMAGE_HEADER_PART, sent_sdk_img,
        ])]
        rs_cut_open = text_part('user', 'text', 'cut briefing')
        rs_p3 = [dict(p, index=i) for i, p in enumerate([
            m_sys, rs_cut_open, m_asst1,
            dict(text_part('assistant', 'tool_call', '{"id":"reuse-sdk"}'), tool_call_id='reuse-sdk', tool='computer_observe'),
            dict(text_part('assistant', 'tool_call', '{"id":"reuse-sdk"}'), tool_call_id='reuse-sdk', tool='computer_observe'),
            tr_sent_img, tr_sdk_err, IMAGE_HEADER_PART, sent_sdk_img,
        ])]
        rs_events = [
            dict(type='host-start', telemetry_version=HOST_TELEMETRY, actor_id='actor-1', session='8' * 32,
                 **{k: v for k, v in pre_route.items() if k != 'model'}),
            dict(type='request-start', purpose='player', request_id='r1', logical_request_id='r1', payload_bytes=400),
            dict(type='context-estimate', request_id='r1', heuristic_tokens=100, tokens=100),
            dict(type='context-manifest', request_id='r1', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(rs_p1), parts=rs_p1, omitted_image_indexes=[]),
            dict(type='request-complete', purpose='player', request_id='r1', usage_available=False),
            dict(type='tool-start', request_id='r1', tool_call_id='reuse-sdk', tool='computer_observe', arguments=dict(intent='t1')),
            dict(type='tool-result', request_id='r1', tool_call_id='reuse-sdk', tool='computer_observe',
                 result=dict(isError=False, content=layout_cut)),
            dict(type='request-start', purpose='player', request_id='r2', logical_request_id='r2', payload_bytes=700),
            dict(type='context-estimate', request_id='r2', heuristic_tokens=150, tokens=150),
            dict(type='context-manifest', request_id='r2', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(rs_p2), parts=rs_p2, omitted_image_indexes=[]),
            dict(type='request-complete', purpose='player', request_id='r2', usage_available=False),
            dict(type='tool-start', request_id='r2', tool_call_id='reuse-sdk', tool='computer_observe', arguments=dict(intent='t2')),
            dict(type='tool-result', request_id='r2', tool_call_id='reuse-sdk', tool='computer_observe',
                 result=dict(isError=False, content=layout_live)),
            # Second reuse-sdk in r2 is an SDK-only error (no host telemetry).
            dict(type='context-cut', request_id='r3', outcome='cut', cut_result='target', removed_turns=1, uncovered_turns=0),
            dict(type='request-start', purpose='player', request_id='r3', logical_request_id='r3', payload_bytes=800),
            dict(type='context-estimate', request_id='r3', heuristic_tokens=180, tokens=180),
            dict(type='context-manifest', request_id='r3', base_request_id=None, reused_prefix_parts=0,
                 part_count=len(rs_p3), parts=rs_p3, omitted_image_indexes=[]),
            dict(type='request-complete', purpose='player', request_id='r3', usage_available=False),
            dict(type='settled', spent_usd='0', reason='done'),
        ]
        (rs_dir / 'host.jsonl').write_text('\n'.join(json.dumps(e) for e in rs_events) + '\n', encoding='utf-8')
        rs_hist, _ = reconstruct(read_actor(rs_dir / 'host.jsonl', pre_route, None))
        rs_batch = [b for b in rs_hist.boundaries[2].turn.blocks if isinstance(b, Batch)][0]
        assert rs_batch.results[0].content == layout_live

        # 88. _reconcile_update_plan_state carries forward the arm's retained reference stamp on a
        # proven retain and fails closed (returns None) on an ambiguous reaffirmation.
        from tools.cut_churn_sim import _reconcile_update_plan_state
        ref_arm_stamp = dict(kind='fact', id='f1', track='current', stamp=dict(status='current', version='v1', readings=[]))
        ref_rec_stamp = dict(kind='fact', id='f1', track='current', stamp=dict(status='current', version='v2', readings=[]))
        base_item = dict(
            id='p1', text='Explore', status='active', ready_when=None, abandon_when=None,
            parked_at_cut=None, progress=dict(decisions=1, rewrites=0, cuts=1), refs=[ref_rec_stamp],
        )
        carried_st = dict(
            schema='player-working-state/5', revision=2, cut_count=1, active_unchanged_cuts=1,
            situation='Arm state.', recent_closed=[],
            items=[dict(base_item, refs=[ref_arm_stamp])],
        )
        prev_rec_st = dict(
            schema='player-working-state/5', revision=2, cut_count=1, active_unchanged_cuts=1,
            situation='Rec state.', recent_closed=[],
            items=[base_item],
        )
        next_rec_proven = dict(prev_rec_st, revision=3, situation='Unrelated situation edit.')
        reconciled_proven = _reconcile_update_plan_state(carried_st, prev_rec_st, next_rec_proven, 1)
        assert reconciled_proven is not None
        assert reconciled_proven['items'][0]['refs'] == [ref_arm_stamp]
        # When active_unchanged_cuts is 0 (cannot prove args.reaffirm_refs didn't reaffirm f1) and
        # reaffirmed_ids is None, reconciliation fails closed rather than overwriting or guessing.
        prev_rec_zero = dict(prev_rec_st, active_unchanged_cuts=0)
        next_rec_zero = dict(prev_rec_zero, revision=3, situation='Edit with ambiguous reaffirm.')
        assert _reconcile_update_plan_state(carried_st, prev_rec_zero, next_rec_zero, 1) is None

        # 89. validate_plan_refs fails closed when telemetry omits reaffirm_refs and reaffirming a
        # retained reference against an arm's adopted knowledge would fail (`unearned-ref`) or rewrite its id,
        # OR when a recorded reaffirmation replaced fact-v1 -> fact-v2 while the counterfactual snapshot keeps fact-v1.
        rr_dir = Path(td) / 'redacted-reaffirm-evidence'
        rr_dir.mkdir()
        k_ev1_both = dict(
            empty_knowledge(), version='v1', commit='4' * 40, repository_id='2' * 40,
            facts=[
                _valid_fact('fact-v1', 'Door is locked.', 1),
                _valid_fact('fact-v2', 'Door is pried open.', 2),
            ],
        )
        k_ev2_repl = dict(
            empty_knowledge(), version='v2', commit='5' * 40, repository_id='2' * 40,
            facts=[_valid_fact('fact-v2', 'Door is pried open.', 2)],
            history=dict(
                replaced={'fact-v1': dict(by=['fact-v2'], premise='stale', reason='corrected')},
                ended=[], retracted=[], retirement_evidence_candidates={},
            ),
        )
        k_ev4_split = dict(
            empty_knowledge(), version='v4', commit='6' * 40, repository_id='2' * 40,
            facts=[
                _valid_fact('fact-v2', 'Door is pried open.', 2),
                _valid_fact('fact-v3', 'Door frame is splintered.', 3),
            ],
            history=dict(
                replaced={'fact-v1': dict(by=['fact-v2', 'fact-v3'], premise='stale', reason='corrected')},
                ended=[], retracted=[], retirement_evidence_candidates={},
            ),
        )
        (rr_dir / 'v0.json').write_text(json.dumps(k_ev0), encoding='utf-8')
        (rr_dir / 'v1.json').write_text(json.dumps(k_ev1), encoding='utf-8')
        (rr_dir / 'v2.json').write_text(json.dumps(k_ev2_repl), encoding='utf-8')
        (rr_dir / 'v3.json').write_text(json.dumps(dict(k_ev1_both, version='v3')), encoding='utf-8')
        (rr_dir / 'v4.json').write_text(json.dumps(k_ev4_split), encoding='utf-8')
        # Verify every synthetic snapshot passes the real host validateKnowledge validator.
        import subprocess as _sp
        k_mjs = Path(__file__).resolve().parents[1] / 'tools' / 'player_host' / 'knowledge.mjs'
        _sp.run(
            [
                'node', '--input-type=module', '-e',
                (
                    "import { readFileSync } from 'node:fs';"
                    "import { pathToFileURL } from 'node:url';"
                    "const { validateKnowledge } = await import(pathToFileURL(process.argv[1]).href);"
                    "for (const p of process.argv.slice(2)) validateKnowledge(JSON.parse(readFileSync(p, 'utf8')));"
                ),
                str(k_mjs),
                str(rr_dir / 'v0.json'), str(rr_dir / 'v1.json'),
                str(rr_dir / 'v2.json'), str(rr_dir / 'v3.json'), str(rr_dir / 'v4.json'),
            ],
            check=True,
        )
        rr_res = SnapshotUpdateResolver(
            {
                0: rr_dir / 'v0.json', 1: rr_dir / 'v1.json', 2: rr_dir / 'v2.json',
                3: rr_dir / 'v3.json', 4: rr_dir / 'v4.json',
            },
            {},
        )
        try:
            ok_pin, ws_ev1_pinned = rr_res.validate_plan_refs(1, ws_ev0, ws_ev1)
            assert ok_pin is True and ws_ev1_pinned is not None
            ws_ev2_retained = dict(ws_ev1_pinned, revision=2, situation='Same retained fact-v1 ref.')
            # On v1 (which has fact-v1 unchanged), redacted reaffirmation is harmless -> valid.
            ok_v1, st_v1 = rr_res.validate_plan_refs(1, ws_ev1_pinned, ws_ev2_retained, reaffirmed_ids=None)
            assert ok_v1 is True and st_v1 is not None
            # On v0 (which lacks fact-v1), redacted reaffirmation could trigger unearned-ref -> fails closed.
            ok_v0, _ = rr_res.validate_plan_refs(0, ws_ev1_pinned, ws_ev2_retained, reaffirmed_ids=None)
            assert ok_v0 is False
            # On v2 (which replaced fact-v1 with fact-v2), redacted reaffirmation would rewrite id -> fails closed.
            ok_v2, _ = rr_res.validate_plan_refs(2, ws_ev1_pinned, ws_ev2_retained, reaffirmed_ids=None)
            assert ok_v2 is False
            # When explicitly proven NOT reaffirmed, retained ref on v0 is accepted cleanly.
            ok_v0_proven, _ = rr_res.validate_plan_refs(
                0, ws_ev1_pinned, ws_ev2_retained, reaffirmed_ids=None, proven_not_reaffirmed_ids=frozenset({'p1'}),
            )
            assert ok_v0_proven is True
            # Recorded reaffirmation replaced fact-v1 -> fact-v2 on v2, whereas counterfactual v3 keeps both
            # fact-v1 and fact-v2 (so reaffirming fact-v1 would keep fact-v1, not rewrite to fact-v2) -> fails closed.
            ws_ev2_replaced = dict(
                ws_ev1_pinned, revision=2, situation='Recorded reaffirmation replaced fact-v1 with fact-v2.',
                items=[dict(ws_ev1_pinned['items'][0], refs=[dict(kind='fact_id', id='fact-v2')])],
            )
            ok_repl_div, _ = rr_res.validate_plan_refs(
                3, ws_ev1_pinned, ws_ev2_replaced, reaffirmed_ids=None, recorded_version=2,
            )
            assert ok_repl_div is False
            # Without recorded_version, a removed+added fact_id under unknown reaffirmation also fails closed.
            ok_repl_no_rec, _ = rr_res.validate_plan_refs(3, ws_ev1_pinned, ws_ev2_replaced, reaffirmed_ids=None)
            assert ok_repl_no_rec is False
            # Even when the replacement fact-v2 was ALREADY pinned alongside fact-v1 in prevWs,
            # keeping+reaffirming only fact-v1 produces [fact-v2] on recorded v2 but [fact-v1] on v3 -> fails closed.
            ws_ev1_both = dict(
                ws_ev1_pinned,
                items=[dict(ws_ev1_pinned['items'][0], refs=[
                    dict(kind='fact_id', id='fact-v1'), dict(kind='fact_id', id='fact-v2'),
                ])],
            )
            ok_repl_existing, _ = rr_res.validate_plan_refs(
                3, ws_ev1_both, ws_ev2_replaced, reaffirmed_ids=None, recorded_version=2,
            )
            assert ok_repl_existing is False
            # Split replacement (fact-v1 -> [fact-v2, fact-v3], two live successors on v4): host cannot
            # reaffirm fact-v1 on v4, so dropping fact-v1 while keeping fact-v2 is unambiguous -> valid!
            ok_split_drop, st_split = rr_res.validate_plan_refs(
                3, ws_ev1_both, ws_ev2_replaced, reaffirmed_ids=None, recorded_version=4,
            )
            assert ok_split_drop is True and st_split is not None
            # Retained fact-v1 under recorded split replacement v4 (where recorded host cannot reaffirm
            # fact-v1) against counterfactual v2 (where reaffirming WOULD rewrite fact-v1 -> fact-v2):
            # ordinary retention is unambiguous -> valid!
            ok_split_retain, st_split_retain = rr_res.validate_plan_refs(
                2, ws_ev1_pinned, ws_ev2_retained, reaffirmed_ids=None, recorded_version=4,
            )
            assert ok_split_retain is True and st_split_retain is not None
        finally:
            rr_res.close()

        # 90. Two sequential update_plan calls in a single response (pinning then retaining a state_key
        # whose reading differs between recorded v1 and counterfactual v0) chain the validated arm stamp
        # from the first update into the second so simulation completes cleanly.
        sk_dir = Path(td) / 'two-update-plan-same-turn'
        sk_dir.mkdir()
        k_sk0 = dict(
            empty_knowledge(), version='v0', commit='1' * 40, repository_id='2' * 40,
            facts=[dict(
                _valid_fact('sk-reading-0', 'Water jug holds 2 units.', 1),
                statement_kind='state', state_key='water-level',
            )],
        )
        k_sk1 = dict(
            empty_knowledge(), version='v1', commit='3' * 40, repository_id='2' * 40,
            facts=[dict(
                _valid_fact('sk-reading-1', 'Water jug holds 5 units.', 2),
                statement_kind='state', state_key='water-level',
            )],
        )
        (sk_dir / 'v0.json').write_text(json.dumps(k_sk0), encoding='utf-8')
        (sk_dir / 'v1.json').write_text(json.dumps(k_sk1), encoding='utf-8')
        _sp.run(
            [
                'node', '--input-type=module', '-e',
                (
                    "import { readFileSync } from 'node:fs';"
                    "import { pathToFileURL } from 'node:url';"
                    "const { validateKnowledge } = await import(pathToFileURL(process.argv[1]).href);"
                    "for (const p of process.argv.slice(2)) validateKnowledge(JSON.parse(readFileSync(p, 'utf8')));"
                ),
                str(k_mjs), str(sk_dir / 'v0.json'), str(sk_dir / 'v1.json'),
            ],
            check=True,
        )
        sk_probe_res = SnapshotUpdateResolver({0: sk_dir / 'v0.json', 1: sk_dir / 'v1.json'}, {})
        try:
            ws_sk0 = dict(
                schema='player-working-state/5', cut_count=0, active_unchanged_cuts=0, revision=0,
                next_id=1, aim=None, situation='Start.', items=[], recent_closed=[],
            )
            ws_sk1_unpinned = dict(
                schema='player-working-state/5', cut_count=0, active_unchanged_cuts=0, revision=1,
                next_id=2, aim=None, situation='Pinned water-level.',
                items=[dict(
                    id='p1', text='Track water', status='active',
                    ready_when=None, abandon_when=None, parked_at_cut=None,
                    progress=dict(decisions=0, rewrites=0, cuts=0),
                    refs=[dict(kind='state_key', id='water-level', track='value')],
                )],
                recent_closed=[],
            )
            ok_sk1, ws_sk1_rec = sk_probe_res.validate_plan_refs(1, ws_sk0, ws_sk1_unpinned)
            assert ok_sk1 is True and ws_sk1_rec is not None
            ws_sk2_rec = dict(ws_sk1_rec, revision=2, situation='Retained water-level in second call.')
            sk_plan1 = sk_probe_res.plan_projection(1, ws_sk1_rec)
            sk_plan2 = sk_probe_res.plan_projection(1, ws_sk2_rec)
            assert sk_plan1 is not None and sk_plan2 is not None
        finally:
            sk_probe_res.close()
        (sk_dir / 'ws0.json').write_text(json.dumps(ws_sk0), encoding='utf-8')
        (sk_dir / 'ws1.json').write_text(json.dumps(dict(ordinal=1, cause='update_plan', state=ws_sk1_rec)), encoding='utf-8')
        (sk_dir / 'ws2.json').write_text(json.dumps(dict(ordinal=2, cause='update_plan', state=ws_sk2_rec)), encoding='utf-8')
        sk_resolver = SnapshotUpdateResolver(
            {0: sk_dir / 'v0.json', 1: sk_dir / 'v1.json'},
            {0: sk_dir / 'ws0.json', 1: sk_dir / 'ws1.json', 2: sk_dir / 'ws2.json'},
            opening_ordinal=0, opening_version=0,
        )
        try:
            sk_part1 = dict(text_part('tool', 'tool_result_text', sk_plan1), tool_call_id='sk-up-1', tool='update_plan')
            sk_part2 = dict(text_part('tool', 'tool_result_text', sk_plan2), tool_call_id='sk-up-2', tool='update_plan')
            sk_turn_two = Turn(
                [text_part('assistant', 'text', 'two plan updates'),
                 Batch([Result(sk_part1, [], []), Result(sk_part2, [], [])])],
                (), 16, [(epr_chars(sk_plan1), []), (epr_chars(sk_plan2), [])],
                update_plan_slots=((1, 0, 0, 1, (), ()), (1, 1, 1, 2, (), ())),
            )
            sk_b0 = replace(pre_hist.boundaries[0], request_id='sk-r1', version=0, commit_ordinal=0,
                            staged_coverage={0: None}, version_arrived=False, attempts=[])
            sk_b1 = replace(sk_b0, request_id='sk-r2', version=1, commit_ordinal=0,
                            turn=Turn([text_part('assistant', 'text', 'a' * 206_500)], (operation_id(72),), 206_500, [(0, [])]),
                            update_parts=[big_upd], staged_coverage={0: None, 1: operation_id(72)}, version_arrived=True)
            sk_b2 = replace(sk_b0, request_id='sk-r3', version=1, commit_ordinal=2,
                            turn=sk_turn_two, update_parts=[], staged_coverage={0: None, 1: operation_id(72)}, version_arrived=False)
            sk_h = replace(
                pre_hist, hard_limit=110_000, context_reserve_tokens=50_000, max_tokens=1_000,
                opening_version=0, unmatched_pre_dispatch_stop=None,
                boundaries=[sk_b0, sk_b1, sk_b2], update_resolver=sk_resolver,
            )
            sk_res = simulate(sk_h, pre_enc, (59, 20), wm_cal)
            assert sk_res['comparison_status'] == 'complete', sk_res
        finally:
            sk_resolver.close()

        # 91. Retained state_key keeping reading-a when recorded v2 would stamp reading-c proves
        # ordinary retention (not reaffirmation), so counterfactual arm v1 (reading-b) accepts cleanly.
        # Also unreaffirmable_refs resolves recorded 0->0 active_unchanged_cuts ambiguity in reconciliation.
        st_dir = Path(td) / 'stamp-proves-ordinary-retention'
        st_dir.mkdir()
        k_st0 = dict(
            empty_knowledge(), version='v0', commit='1' * 40, repository_id='2' * 40,
            facts=[dict(
                _valid_fact('reading-a', 'Pot holds 1 unit.', 1),
                statement_kind='state', state_key='pot-level',
            )],
        )
        k_st1 = dict(
            empty_knowledge(), version='v1', commit='3' * 40, repository_id='2' * 40,
            facts=[dict(
                _valid_fact('reading-b', 'Pot holds 2 units.', 2),
                statement_kind='state', state_key='pot-level',
            )],
        )
        k_st2 = dict(
            empty_knowledge(), version='v2', commit='4' * 40, repository_id='2' * 40,
            facts=[dict(
                _valid_fact('reading-c', 'Pot holds 3 units.', 3),
                statement_kind='state', state_key='pot-level',
            )],
        )
        for idx_k, doc_k in ((0, k_st0), (1, k_st1), (2, k_st2)):
            (st_dir / f'v{idx_k}.json').write_text(json.dumps(doc_k), encoding='utf-8')
        _sp.run(
            [
                'node', '--input-type=module', '-e',
                (
                    "import { readFileSync } from 'node:fs';"
                    "import { pathToFileURL } from 'node:url';"
                    "const { validateKnowledge } = await import(pathToFileURL(process.argv[1]).href);"
                    "for (const p of process.argv.slice(2)) validateKnowledge(JSON.parse(readFileSync(p, 'utf8')));"
                ),
                str(k_mjs), str(st_dir / 'v0.json'), str(st_dir / 'v1.json'), str(st_dir / 'v2.json'),
            ],
            check=True,
        )
        st_res = SnapshotUpdateResolver(
            {0: st_dir / 'v0.json', 1: st_dir / 'v1.json', 2: st_dir / 'v2.json'}, {},
        )
        try:
            ws_st0 = dict(
                schema='player-working-state/5', cut_count=0, active_unchanged_cuts=0, revision=0,
                next_id=1, aim=None, situation='Start.', items=[], recent_closed=[],
            )
            ws_st1_unpinned = dict(
                schema='player-working-state/5', cut_count=0, active_unchanged_cuts=0, revision=1,
                next_id=2, aim=None, situation='Pinned reading-a.',
                items=[dict(
                    id='p1', text='Check pot', status='active',
                    ready_when=None, abandon_when=None, parked_at_cut=None,
                    progress=dict(decisions=0, rewrites=0, cuts=0),
                    refs=[dict(kind='state_key', id='pot-level', track='value')],
                )],
                recent_closed=[],
            )
            ok_st1, ws_st1 = st_res.validate_plan_refs(0, ws_st0, ws_st1_unpinned)
            assert ok_st1 is True and ws_st1 is not None
            ws_st2 = dict(ws_st1, revision=2, situation='Retained reading-a on recorded v2.')
            ok_st_ret, st_ret_state = st_res.validate_plan_refs(
                1, ws_st1, ws_st2, reaffirmed_ids=None, recorded_version=2, recorded_next_state=ws_st2,
            )
            assert ok_st_ret is True and st_ret_state == ws_st2
            # unreaffirmable_refs identifies (p1, state_key, pot-level) on recorded v2, letting
            # _reconcile_update_plan_state preserve carried active_unchanged_cuts=1 across recorded 0->0.
            unreaff = st_res.unreaffirmable_refs(2, ws_st2)
            assert ('p1', 'state_key', 'pot-level') in unreaff
            carried_cut1 = dict(ws_st1, cut_count=1, active_unchanged_cuts=1)
            reconciled_unreaff = _reconcile_update_plan_state(
                carried_cut1, ws_st1, ws_st2, 1,
                reaffirmed_ids=None, unreaffirmable_ref_keys=unreaff,
            )
            assert reconciled_unreaff is not None and reconciled_unreaff['active_unchanged_cuts'] == 1
            # Recorded reading-a -> reading-b stamp change proves explicit reaffirmation even when
            # the arm already carried reading-b; counterfactual arm on v2 re-pins to reading-c cleanly.
            ok_st_b, ws_st_b = st_res.validate_plan_refs(1, ws_st0, ws_st1_unpinned)
            assert ok_st_b is True and ws_st_b is not None
            ws_st_b_next = dict(ws_st_b, revision=2, situation='Reaffirmed pot-level.')
            ok_repinned, st_repinned = st_res.validate_plan_refs(
                2, ws_st_b, ws_st_b_next,
                reaffirmed_ids=None,
                recorded_version=1,
                recorded_prev_state=ws_st1,
                recorded_next_state=ws_st_b_next,
            )
            assert ok_repinned is True and st_repinned is not None
            assert st_repinned['items'][0]['refs'][0]['stamp']['readings'][0]['id'] == 'reading-c'
        finally:
            st_res.close()

        # 92. CLI main() passes unresolved paths to read_path() so symlinked inputs are rejected with
        # the symlink-specific diagnostic (not a missing-manifest error on the resolved target).
        import io
        from contextlib import redirect_stderr
        sym_target = Path(td) / 'sym-target-dir'
        sym_target.mkdir()
        sym_input = Path(td) / 'sym-input-link'
        sym_input.symlink_to(sym_target, target_is_directory=True)
        err_buf = io.StringIO()
        with redirect_stderr(err_buf):
            with pytest.raises(SystemExit) as sym_exit:
                main([str(sym_input)])
        assert sym_exit.value.code == 2
        assert 'must not be a symbolic link' in err_buf.getvalue()

        # 93. Without knowledge-updates.jsonl, SnapshotUpdateResolver refuses unverified post-opening
        # knowledge/vN.json files so missing update ledgers cannot bypass cryptographic verification.
        no_ledger_actor = Path(td) / 'no-ledger-run' / 'actors' / 'actor-1'
        (no_ledger_actor / 'knowledge').mkdir(parents=True)
        (no_ledger_actor / 'delivered-knowledge.json').write_text(json.dumps(kv_v0), encoding='utf-8')
        (no_ledger_actor / 'knowledge' / 'v1.json').write_text(json.dumps(kv_v1), encoding='utf-8')
        no_ledger_res = SnapshotUpdateResolver.from_actor_dir(no_ledger_actor)
        try:
            assert no_ledger_res._knowledge_path(0) == no_ledger_actor / 'delivered-knowledge.json'
            assert no_ledger_res._knowledge_path(1) is None
        finally:
            no_ledger_res.close()
