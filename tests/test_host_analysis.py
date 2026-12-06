"""Deterministic diagnostic fixtures; no provider, native or quality qualification."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

from harness.computer.protocol import ControlError
from harness.evaluation.core.metrics import nearest_rank
from harness.evaluation.core.records import EvaluationError
from harness.evaluation.core.sources import iter_host, read_host
from tools.host_analysis import (LEFT_OUT, TOKENIZER_SLOPE_TOLERANCE as TOLERANCE, analyze_trace, composition, composition_text, discover, distribution, host_summary, main,
    markdown, parse_tokenizer, tokenizer_holds)


def test_delivered_reminder_is_a_notice_for_prompt_composition_pairs(tmp_path):
    def event(type_,at,**fields):
        if type_ in ('request-start', 'response-complete'):
            fields.setdefault('purpose', 'player')
        if type_ == 'knowledge-delivery':
            fields.setdefault('delivered_knowledge_schema', 'delivered-knowledge/6')
        return dict(type=type_,monotonic_ms=at,**fields)
    def request(key,at):
        return [event('request-start',at,request_id=key),
            event('response-complete',at+1,request_id=key,stop_reason='toolUse',usage_available=True,
                  usage=dict(input=10,output=1,cacheRead=0,cacheWrite=0)),
            event('tool-start',at+2,request_id=key,tool_call_id='call',tool='x',arguments={}),
            event('tool-result',at+3,request_id=key,tool_call_id='call',result={'content':[{'type':'text','text':'x'}]})]
    events=[event('host-start',0,schema='player-host/15',telemetry_version=15),*request('request-1',1),
        event('knowledge-delivery',5,kind='reminder',outcome='delivered',receiving_player_request_id='request-2'),
        *request('request-2',6),
        # A delivered knowledge update is a message the host added too; a refused one added nothing.
        event('knowledge-delivery',10,kind='update',outcome='delivered',receiving_player_request_id='request-3'),
        *request('request-3',11),
        # A priced `undelivered` reminder still injected its prompt into that request, so it remains excluded from OLS pairs.
        event('knowledge-delivery',13,kind='reminder',outcome='undelivered',receiving_player_request_id='request-4'),
        *request('request-4',14),
        event('knowledge-delivery',15,kind='update',outcome='refused',reason='sha256-mismatch'),
        event('knowledge-delivery',15,kind='update',outcome='empty-suppressed',version='v2'),
        event('player-agenda',15,request_id='request-4',tool_call_id='agenda',op='read'),
        *request('request-5',16),event('settled',20)]
    path=tmp_path/'host.jsonl';path.write_text(''.join(json.dumps(e)+'\n' for e in events))
    value=analyze_trace(path)['prompt_composition']
    assert value['left_out']['notice_added']==3 and value['pairs']==1


class HostAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def trace(self, events, name="driver-original.jsonl"):
        p = self.root / name
        p.write_text("".join(json.dumps(x) + "\n" for x in events))
        return p

    def event(self, kind, at, **fields):
        if kind in ("request-start", "response-complete"):
            fields.setdefault("purpose", "player")
        if kind == "knowledge-delivery":
            fields.setdefault("delivered_knowledge_schema", "delivered-knowledge/6")
        if kind == "host-start":
            fields = {"schema": "player-host/15", "telemetry_version": 15, **fields}
        return dict(type=kind, monotonic_ms=at, **fields)

    def test_reflection_diagnostic_codes_roll_up_and_older_version_14_has_no_recorded_codes(self):
        e = self.event

        def rejection(index, code=None):
            request = dict(request_id=f"request-{index}")
            at = 4 * index
            events = [e("request-start", at, purpose="reflection", **request),
                e("response-complete", at + 1, purpose="reflection", stop_reason="stop", **request),
                e("working-state-reflection", at + 2, outcome="discarded", reason="invalid_batch", **request)]
            if code:
                events.append(e("working-state-reflection-diagnostic", at + 3, code=code, **request))
            return events

        legacy = self.trace([e("host-start", 0), *rejection(1), e("settled", 20)], "legacy.jsonl")
        current = self.trace([e("host-start", 0), *rejection(1, "json_syntax"), *rejection(2, "wire_shape"),
            *rejection(3, "json_syntax"), e("settled", 20)], "current.jsonl")
        old_summary = {"status": "not recorded", "by_code": None}
        new_summary = {"status": "recorded", "by_code": {"json_syntax": 2, "wire_shape": 1}}
        self.assertEqual(analyze_trace(legacy)["reflection_diagnostics"], old_summary)
        self.assertEqual(analyze_trace(current)["reflection_diagnostics"], new_summary)
        self.assertEqual(host_summary([legacy])["selection"]["reflection_diagnostics"],
            {**old_summary, "recorded_traces": 0, "not_recorded_traces": 1})
        report = host_summary([legacy, current])
        summary = {**new_summary, "recorded_traces": 1, "not_recorded_traces": 1}
        self.assertTrue(report["complete"])
        self.assertEqual(report["selection"]["reflection_diagnostics"], summary)
        self.assertEqual(report["runs"][0]["reflection_diagnostics"], summary)
        rendered = markdown(report)
        self.assertIn(f"| {legacy.resolve()} | not recorded |", rendered)
        self.assertIn(f"| {current.resolve()} | `json_syntax` (2), `wire_shape` (1) |", rendered)

    def test_cut_results_and_broker_refusals_roll_up_from_traces_to_runs_and_selection(self):
        e = self.event
        reserve = dict(request_id="request-4", actor_id="actor-a", code="spend-reserve-reached", status=402,
            purpose="player")
        first = self.trace([e("host-start", 0),
            e("context-cut", 1, outcome="cut", cut_result="target", request_id="request-1"),
            e("context-cut", 2, outcome="cut", cut_result="best_effort", request_id="request-2"),
            e("context-cut", 3, outcome="held-back", cut_result="rescue", request_id="request-3"),
            e("broker-refusal", 4, **reserve), e("settled", 5)])
        second = self.trace([e("host-start", 0), e("context-cut", 1, outcome="cut", cut_result="rescue"),
            e("settled", 2)], name="second.jsonl")
        other_dir = self.root / "other"
        other_dir.mkdir()
        third = self.trace([e("host-start", 0), e("context-cut", 1, outcome="cut", cut_result="target"),
            e("broker-refusal", 2, **dict(reserve, actor_id="actor-3")), e("settled", 3)], name="other/third.jsonl")

        row = analyze_trace(first)
        self.assertEqual(row["context_cuts"], dict(applied=2, held_back=1,
            by_result=dict(target=1, best_effort=1, rescue=0, unrecorded=0)))
        self.assertEqual(row["broker_refusals"], dict(count=1, events=[dict(reserve, monotonic_ms=4)]))
        self.assertEqual(analyze_trace(second)["broker_refusals"], dict(count=0, events=[]))
        report = host_summary([first, second, third])
        self.assertEqual(report["schema"], "host-analysis/1")
        run, other = report["runs"]
        self.assertEqual(run["context_cuts"], dict(applied=3, held_back=1,
            by_result=dict(target=1, best_effort=1, rescue=1, unrecorded=0)))
        self.assertEqual(other["context_cuts"], dict(applied=1, held_back=0,
            by_result=dict(target=1, best_effort=0, rescue=0, unrecorded=0)))
        self.assertEqual(run["broker_refusals"], dict(count=1))
        self.assertEqual(other["broker_refusals"], dict(count=1))
        self.assertEqual(report["selection"]["context_cuts"], dict(applied=4, held_back=1,
            by_result=dict(target=2, best_effort=1, rescue=1, unrecorded=0)))
        self.assertEqual(report["selection"]["broker_refusals"], dict(count=2))

    def test_retries_censoring_and_reasoning_are_not_success_or_extra_tokens(self):
        e = self.event
        events = [e("host-start", 0, model="fixture"), e("request-start", 10, request_id="r1"),
            e("response-complete", 20, request_id="r1", stop_reason="error", usage_available=False),
            e("request-start", 30, request_id="r2"), e("response-first-chunk", 40, request_id="r2"),
            e("response-complete", 140, request_id="r2", stop_reason="toolUse", usage_available=True,
                usage=dict(input=20, cacheRead=80, output=10, reasoning=8)),
            e("tool-start", 141, request_id="r2", tool_call_id="same"),
            e("tool-result", 151, request_id="r2", tool_call_id="same"),
            e("request-start", 160, request_id="r3"), e("abort", 180, request_id="r3"),
            e("settled", 190, ok=False, reason="cancelled", requests=3)]
        row = analyze_trace(self.trace(events))
        self.assertEqual(row["http_attempts_observed"], 3)
        self.assertEqual(row["censored_requests"], 2)
        self.assertEqual(row["unknown_usage_requests"], 2)
        self.assertEqual(row["usage"]["output"]["sum"], 10)
        self.assertEqual(row["usage"]["reasoning"]["sum"], 8)
        self.assertEqual(row["reported_output_per_post_body_second"]["p50"], 100)
        self.assertEqual(row["completed_response_ms"]["n"], 1)
        self.assertEqual(row["observed_request_ms"], 140)
        self.assertEqual(row["timing_ms"]["first_reasoning"]["n"], 0)
        self.assertEqual(row["pending_tools"], 0)

    def test_refusal_projection_accepts_redacted_fields_and_older_version_11_events(self):
        e = self.event
        events = [e("host-start", 0), e("request-start", 1, request_id="r1"),
            e("provider-refusal", 2, request_id="r1", refusal_class="upstream-provider", provider_name="Fixture Endpoint",
                error_code="403", provider_error_code="endpoint_refused", message="private fixture detail"),
            e("request-start", 3, request_id="r2"), e("provider-refusal", 4, request_id="r2", error_code="403"), e("settled", 5)]
        first, second = analyze_trace(self.trace(events))["requests"]
        self.assertEqual((first["refusal_class"], first["provider_name"], first["error_code"], first["provider_error_code"]),
            ("upstream-provider", "Fixture Endpoint", "403", "endpoint_refused"))
        self.assertNotIn("message", first)
        self.assertEqual((second["refusal_class"], second["provider_name"], second["error_code"]), (None, None, "403"))

    def test_p50_is_nearest_rank_not_the_mean_of_the_middle_pair(self):
        e = self.event
        events = [e("host-start", 0), e("request-start", 10, request_id="r1"),
            e("response-complete", 110, request_id="r1", stop_reason="stop"),
            e("request-start", 200, request_id="r2"), e("response-complete", 500, request_id="r2", stop_reason="stop"),
            e("settled", 600)]
        row = analyze_trace(self.trace(events))
        self.assertEqual(row["completed_response_ms"]["n"], 2)
        self.assertEqual((row["completed_response_ms"]["p50"], row["completed_response_ms"]["p95"]), (100, 300))
        values = [4, 1, 3, 2]
        self.assertEqual(distribution(values)["p50"], nearest_rank(values, .5))
        self.assertEqual((distribution(values)["p50"], distribution(values)["p95"]), (2, 4))
        self.assertEqual(distribution([5])["p50"], 5)

    def test_response_time_by_endpoint_uses_completed_player_requests(self):
        e = self.event

        def response(request_id, start, duration, *, purpose="player", **fields):
            return [e("request-start", start, request_id=request_id, purpose=purpose),
                e("response-complete", start + duration, request_id=request_id, purpose=purpose,
                    **{"stop_reason": "stop", **fields})]

        first = self.trace([e("host-start", 0, endpoint_costs={"primary": {"input": 1, "output": 5, "cacheRead": 0.05, "cacheWrite": 1.25},
                                                               "secondary": {"input": 2, "output": 10, "cacheRead": 0.1, "cacheWrite": 2.5}}),
            *response("request-1", 10, 2_000, reported_provider="Secondary", response_progress={"reported_provider": "Ignored"},
                      usage_available=True, usage={"input": 100, "cacheRead": 0, "cacheWrite": 0, "output": 10, "cost": {"total": 0.008}},
                      reported_cost_usd="0.008"),
            *response("request-2", 3_000, 500, response_progress={"reported_provider": "Primary"},
                      usage_available=True, usage={"input": 100, "cacheRead": 0, "cacheWrite": 0, "output": 10, "cost": {"total": 0.008}},
                      reported_cost_usd="0.004"),
            *response("request-3", 4_000, 6_000, reported_provider=45,
                      usage_available=True, usage={"input": 100, "cacheRead": 0, "cacheWrite": 0, "output": 10, "cost": {"total": 0.008}},
                      reported_cost_usd=None),
            *response("request-4", 11_000, 100, reported_provider="Failed", stop_reason="error"),
            *response("request-6", 12_000, 100, purpose="reflection", reported_provider="Recall"),
            e("request-start", 13_000, request_id="request-5"), e("settled", 14_000)])
        second = self.trace([e("host-start", 0), *response("request-1", 1, 3_000, reported_provider="Secondary",
                                                           usage_available=True, usage={"input": 100, "cacheRead": 0, "cacheWrite": 0, "output": 10, "cost": {"total": 0.008}},
                                                           reported_cost_usd="0.006"),
            e("settled", 4_000)], name="second.jsonl")
        report = host_summary([first, second])
        trace = report["traces"][0]
        self.assertIn("primary", trace["configuration"]["endpoint_costs"])
        self.assertEqual([r["reported_provider"] for r in trace["requests"]],
            ["Secondary", "Primary", None, "Failed", "Recall", None])
        self.assertEqual([r["endpoint"] for r in trace["response_by_endpoint"]], ["Primary", "Secondary", "unknown"])
        self.assertEqual(trace["response_by_endpoint"][1]["response_ms"]["n"], 1)
        endpoint_rows = report["selection"]["response_by_endpoint"]
        self.assertEqual(report["runs"][0]["response_by_endpoint"], endpoint_rows)
        primary, secondary, unknown = endpoint_rows
        self.assertEqual(primary["response_ms"]["p50"], 500)
        self.assertAlmostEqual(primary["mean_cost_usd"], 0.004)
        self.assertEqual(primary["cost_n"], 1)
        self.assertEqual((secondary["response_ms"]["n"], secondary["response_ms"]["p95"]), (2, 3_000))
        self.assertAlmostEqual(secondary["mean_cost_usd"], 0.007)
        self.assertEqual(secondary["cost_n"], 2)
        self.assertEqual(secondary["within_2s"], 0.5)
        self.assertEqual(unknown["within_5s"], 0)
        self.assertEqual((unknown["mean_cost_usd"], unknown["cost_n"]), (None, 0))
        rendered = markdown(report)
        self.assertIn("## Response time by endpoint\n\n| Endpoint | Responses", rendered)
        self.assertIn("| Secondary | 2 | 2.0 | 3.0 | 50.0% | 100.0% | 0.0070 |", rendered)

    def test_the_trace_is_parsed_by_the_evaluator_parser(self):
        e = self.event
        path = self.trace([e("host-start", 0), e("request-start", 10, request_id="r1"),
            e("response-complete", 20, request_id="r1", stop_reason="stop"), e("settled", 30)])
        text = path.read_text().split("\n")
        path.write_text("\n".join([text[0], "", *text[1:]]))  # a blank line: skipped by the one parser
        row = analyze_trace(path)
        self.assertEqual(sum(row["counts"].values()), len(read_host(path, "x")[1]))
        with mock.patch("harness.evaluation.core.sources.MAX_HOST_LINE_BYTES", 64):  # its bounds are host-summary's bounds
            self.assertEqual(host_summary([path])["coverage"], dict(invalid=1))
        with mock.patch("harness.evaluation.core.sources.MAX_HOST_EVENTS", 2):
            self.assertEqual(host_summary([path])["coverage"], dict(invalid=1))
        with path.open("a") as stream:
            stream.write('{"type":')
        self.assertEqual(len(read_host(path, "x")[1]), 4)  # the evaluator ignores a line still being appended
        self.assertEqual(host_summary([path])["coverage"], dict(invalid=1))  # a retained trace must be whole

    def test_the_parser_edge_cases_are_pinned(self):
        e = self.event
        # An integer beyond the float range is not a clock reading; it must not crash the parser.
        huge = self.trace([e("host-start", 10 ** 400)], "huge.jsonl")
        self.assertIsNone(read_host(huge, "x")[1][0].monotonic_ms)
        # A second host-start of another version is invalid, not an unsupported trace.
        second = self.trace([e("host-start", 0), e("host-start", 1, schema="player-host/2")], "second.jsonl")
        self.assertEqual(host_summary([second])["coverage"], dict(invalid=1))
        # A later event without a string type is invalid.
        for bad in (dict(monotonic_ms=1), dict(type=7, monotonic_ms=1)):
            typeless = self.trace([e("host-start", 0), bad], "typeless.jsonl")
            self.assertEqual(host_summary([typeless])["coverage"], dict(invalid=1))
            with self.assertRaises(EvaluationError):
                read_host(typeless, "x")
        # A duplicate key on a later line is rejected by the shared parser, not only on the first line.
        duplicate = self.root / "duplicate.jsonl"
        duplicate.write_text(json.dumps(e("host-start", 0)) + '\n{"type":"settled","type":"abort"}\n')
        self.assertEqual(host_summary([duplicate])["coverage"], dict(invalid=1))
        with self.assertRaises(EvaluationError):
            read_host(duplicate, "x")
        # Only blank lines is an empty trace; the event bound counts lines and accepts exactly the bound.
        blank = self.root / "blank.jsonl"
        blank.write_text("\n\n")
        self.assertEqual(host_summary([blank])["coverage"], dict(empty=1))
        four = self.trace([e("host-start", 0), e("request-start", 1, request_id="r"), e("abort", 2), e("settled", 3)], "four.jsonl")
        with mock.patch("harness.evaluation.core.sources.MAX_HOST_EVENTS", 4):
            self.assertEqual(host_summary([four])["coverage"], dict(player_host=1))
        with mock.patch("harness.evaluation.core.sources.MAX_HOST_EVENTS", 3):
            self.assertEqual(host_summary([four])["coverage"], dict(invalid=1))

    def test_a_trace_that_grows_during_analysis_is_refused(self):
        e = self.event
        path = self.trace([e("host-start", 0), e("settled", 1)])
        parse = iter_host

        def growing(*args, **kwargs):
            yield from parse(*args, **kwargs)
            with path.open("a") as stream:
                stream.write("\n")
        with mock.patch("tools.host_analysis.iter_host", growing):
            with self.assertRaisesRegex(ControlError, "changed during analysis"):
                analyze_trace(path)

    def test_context_manifest_is_not_a_request_or_an_attempt(self):
        e = self.event
        events = [e("host-start", 0), e("request-start", 10, request_id="r1"),
            e("context-manifest", 11, request_id="r1", base_request_id=None, reused_prefix_parts=0, part_count=0, parts=[]),
            e("request-fetch-start", 12, request_id="r1"),
            e("response-complete", 20, request_id="r1", stop_reason="stop", usage_available=False), e("settled", 30)]
        row = analyze_trace(self.trace(events))
        self.assertEqual(row["http_attempts_observed"], 1)
        self.assertEqual(row["counts"]["context-manifest"], 1)

    def test_actor_directory_selects_current_trace_and_explicit_duplicates_refuse(self):
        path = self.trace([self.event("host-start", 0)], "host.jsonl")
        self.assertEqual(discover([self.root]), [path.resolve()])
        with self.assertRaises(ControlError):
            discover([self.root, path])

    def test_clock_regression_censors_all_durations(self):
        e = self.event
        row = analyze_trace(self.trace([e("host-start", 0), e("request-start", 10, request_id="r"),
            e("response-complete", 9, request_id="r", stop_reason="stop"), e("settled", 20)]))
        self.assertFalse(row["clock_valid"])
        self.assertIsNone(row["request_share"])
        self.assertIsNone(row["host_ms"])
        self.assertEqual(row["completed_response_ms"]["n"], 0)
        self.assertEqual(row["response_by_prompt"]["response_ms"]["n"], 0)
        huge =analyze_trace(self.trace([e("host-start", 10 ** 400)]))
        self.assertFalse(huge["clock_valid"])

    def test_duplicate_fields_and_nonfinite_json_are_invalid(self):
        path = self.root / "bad.jsonl"
        for raw in ('{"type":"host-start","type":"settled"}', '{"type":"host-start","monotonic_ms":NaN}'):
            path.write_text(raw + "\n")
            self.assertEqual(host_summary([path])["coverage"], dict(invalid=1))

    def test_empty_unsupported_duplicate_and_partial_traces_remain_visible(self):
        empty = self.trace([], "empty.jsonl")
        unknown = self.trace([dict(type="thread.started")], "legacy.jsonl")
        bad = self.trace([self.event("host-start", 0)], "partial.jsonl")
        with bad.open("a") as stream:
            stream.write('{"type":')
        report = host_summary([empty, unknown, bad])
        self.assertEqual(report["coverage"], dict(empty=1, unsupported_format=1, invalid=1))
        self.assertFalse(report["complete"])
        with self.assertRaises(ControlError):
            discover([empty, empty])

    def test_unversioned_early_abort_and_future_telemetry_are_not_interpreted(self):
        e = self.event
        row = analyze_trace(self.trace([e("abort", 0, reason="cancelled"), e("settled", 1, reason="cancelled", ok=False)]))
        self.assertEqual(row["coverage"], "unsupported_format")
        row = analyze_trace(self.trace([e("host-start", 0, telemetry_version=999)]))
        self.assertEqual(row["coverage"], "unsupported_version")

    def test_overlapping_request_and_tool_intervals_do_not_claim_time_share(self):
        e = self.event
        row = analyze_trace(self.trace([e("host-start", 0), e("request-start", 1, request_id="r"),
            e("tool-start", 2, request_id="r", tool_call_id="t"), e("tool-result", 3, request_id="r", tool_call_id="t"),
            e("response-complete", 5, request_id="r", stop_reason="stop"), e("settled", 6)]))
        self.assertEqual(row["request_tool_overlap_ms"], 1)
        self.assertIsNone(row["request_share"])

    def test_sequential_fractional_intervals_have_no_roundoff_overlap(self):
        e = self.event
        row = analyze_trace(self.trace([e("host-start", .001), e("request-start", .123, request_id="r"),
            e("response-complete", 1234.9876543, request_id="r", stop_reason="stop"),
            e("tool-start", 1234.9876544, request_id="r", tool_call_id="t"),
            e("tool-result", 1235.1345678, request_id="r", tool_call_id="t"), e("settled", 1236.1)]))
        self.assertEqual(row["request_tool_overlap_ms"], 0)
        self.assertIsNotNone(row["request_share"])

    def test_unknown_stop_reason_and_missing_interval_never_become_completed_or_zero_share(self):
        e = self.event
        for reason in (None, "new-future-reason"):
            row = analyze_trace(self.trace([e("host-start", 0), e("request-start", 1, request_id="r"),
                e("response-complete", 10, request_id="r", stop_reason=reason), e("settled", 11)]))
            self.assertEqual(row["completed_response_ms"]["n"], 0)
            self.assertEqual(row["censored_requests"], 1)
        row = analyze_trace(self.trace([e("host-start", 0), e("request-start", 1, request_id="r"), e("settled", 11)]))
        self.assertIsNone(row["request_share"])
        self.assertEqual(row["response_by_endpoint"], [])

    def test_malformed_nested_host_shapes_report_invalid(self):
        e = self.event
        for event in (e("response-headers", 2, request_id=[]),
                e("abort", 2, request_id="r", response_progress=["bad"]),
                e("tool-result", 2, request_id="r", tool_call_id=[])):
            path = self.trace([e("host-start", 0), e("request-start", 1, request_id="r"), event])
            self.assertEqual(host_summary([path])["coverage"], dict(invalid=1))

    def test_duplicate_endpoints_fail_and_counts_are_not_independent_goals(self):
        e = self.event
        path = self.trace([e("host-start", 0), e("request-start", 1, request_id="r"), e("request-start", 2, request_id="r")])
        self.assertEqual(host_summary([path])["coverage"], dict(invalid=1))

    def test_only_exact_current_host_version_is_interpreted(self):
        # A loose trace has no archived session: the version the dollar limit replaced is refused like any other.
        for fields in ({}, {"schema": "pi-player-host/7", "telemetry_version": 2},
                       {"schema": "player-host/1", "telemetry_version": 2},
                       {"schema": "player-host/3", "telemetry_version": 3},
                       {"schema": "player-host/3", "telemetry_version": 6},
                       {"schema": "player-host/8", "telemetry_version": 8},
                       {"schema": "player-host/9", "telemetry_version": 9},
                       {"schema": "player-host/10", "telemetry_version": 10},
                       {"schema": "player-host/11", "telemetry_version": 11},
                       {"schema": "player-host/15", "telemetry_version": 11},
                       {"schema": "player-host/15", "telemetry_version": 1},
                       {"schema": "player-host/15", "telemetry_version": True}):
            row = analyze_trace(self.trace([dict(type="host-start", monotonic_ms=0, **fields)]))
            self.assertEqual(row["coverage"], "unsupported_version")
            self.assertNotIn("requests", row)

    def test_image_policy_counts_are_captured_with_the_configuration(self):
        e = self.event
        row = analyze_trace(self.trace([e("host-start", 0, max_context_images=39, context_image_block=10)]))
        self.assertEqual((row["configuration"]["max_context_images"], row["configuration"]["context_image_block"]), (39, 10))

    def test_progress_times_remain_relative_to_original_fetch_and_payload_is_omitted(self):
        e = self.event
        progress = dict(first_reasoning_delta_ms=25, first_content_delta_ms=40,
                        first_tool_argument_delta_ms=45, max_body_chunk_gap_ms=8,
                        reasoning_bytes=100, reasoning="PRIVATE_REASONING", content="data:image/png;base64,PRIVATE")
        row = analyze_trace(self.trace([e("host-start", 0), e("request-start", 10, request_id="r"),
            e("request-fetch-start", 20, request_id="r"),
            e("response-complete", 50, request_id="r", stop_reason="stop", response_progress=progress),
            e("settled", 60, event_output=dict(events=4, bytes=100, reasoning="PRIVATE_REASONING"))]))
        self.assertEqual(row["timing_ms"]["first_reasoning"]["p50"], 5)
        self.assertEqual(row["timing_ms"]["first_content"]["p50"], 20)
        self.assertEqual(row["timing_ms"]["max_body_gap"]["p50"], 8)
        self.assertEqual(row["requests"][0]["progress"]["reasoning_bytes"], 100)
        self.assertNotIn("PRIVATE", json.dumps(row))
        self.assertEqual(row["unknown_usage_requests"], 1)
        self.assertEqual(row["usage"]["cacheRead"]["n"], 0)

    def test_campaign_discovery_is_explicit_and_never_reads_neighboring_campaigns(self):
        actor = self.root / "actors/001"
        actor.mkdir(parents=True)
        selected = actor / "host.jsonl"
        selected.write_text(json.dumps(self.event("host-start", 0)) + "\n")
        other = self.root / "other-campaign"
        other.mkdir()
        (other / "host.jsonl").write_text("unrelated")
        self.assertEqual(discover([self.root]), [selected.resolve()])

    def test_missing_fetch_does_not_invent_ttft_origin(self):
        e = self.event
        row = analyze_trace(self.trace([e("host-start", 0), e("request-start", 10, request_id="r"),
            e("response-first-chunk", 30, request_id="r"),
            e("response-complete", 50, request_id="r", stop_reason="stop", response_progress=dict(first_content_delta_ms=40)),
            e("settled", 60)]))
        self.assertEqual(row["timing_ms"]["first_body"]["n"], 0)
        self.assertEqual(row["timing_ms"]["first_content"]["n"], 0)
        self.assertEqual(row["completed_response_ms"]["p50"], 40)

    def test_current_campaign_disposition_is_not_goal_success(self):
        actor = self.root / "actors/001"
        actor.mkdir(parents=True)
        path = actor / "host.jsonl"
        path.write_text(json.dumps(self.event("host-start", 0)) + "\n")
        session = "a" * 32
        (self.root / "manifest.json").write_text(json.dumps(dict(schema="campaign-run/17", session=session, context={}, source_commit="abc")))
        driver_bytes = json.dumps(dict(
            schema="player-driver/10", session=session, outcome="orderly_stop", actor_count=1, settled_through=1,
            operation_tail=None, terminal_unacknowledged_input=None)).encode()
        (self.root / "driver.json").write_bytes(driver_bytes)
        driver_sha = hashlib.sha256(driver_bytes).hexdigest()
        receipt = dict(schema="campaign-receipt/10", session=session, outcome="orderly_stop",
            custody=dict(native_absence_verified=True, normal_native_exit_zero=True,
                         deciding_hosts_quiescent=True, input_authority_revoked=True),
            spend=dict(reported_usd="0.004", observed_attempts=1, unreported_attempts=0, complete=True),
            driver_ref=dict(ref="driver.json", sha256=driver_sha, actor_count=1))
        (self.root / "receipt.json").write_text(json.dumps(receipt))
        row = analyze_trace(path)["campaign_evidence"]
        self.assertEqual(row["metadata_coverage"]["receipt.json"], "recorded")
        self.assertEqual(row["receipt.json"]["outcome"], "orderly_stop")
        self.assertTrue(row["receipt.json"]["normal_native_exit_zero"])
        self.assertEqual(row["receipt.json"]["spend"]["observed_attempts"], 1)
        self.assertEqual((row["receipt.json"]["spend"]["reported_usd"], row["receipt.json"]["spend"]["complete"]), ("0.004", True))
        self.assertEqual(row["receipt.json"]["driver"]["schema"], "player-driver/10")
        # A driver with mismatched digest or wrong session/outcome/actor_count is rejected as invalid.
        tampered = json.dumps(dict(
            schema="player-driver/10", session="b" * 32, outcome="orderly_stop", actor_count=1, settled_through=1,
            operation_tail=None, terminal_unacknowledged_input=None)).encode()
        (self.root / "driver.json").write_bytes(tampered)
        row = analyze_trace(path)["campaign_evidence"]
        self.assertEqual(row["metadata_coverage"]["receipt.json"], "invalid")
        self.assertNotIn("driver", row["receipt.json"])
        # Even with matching digest, a wrong-session or boolean actor_count driver is rejected.
        receipt_bad_session = dict(receipt, driver_ref=dict(ref="driver.json", sha256=hashlib.sha256(tampered).hexdigest(), actor_count=1))
        (self.root / "receipt.json").write_text(json.dumps(receipt_bad_session))
        row = analyze_trace(path)["campaign_evidence"]
        self.assertEqual(row["metadata_coverage"]["receipt.json"], "invalid")
        self.assertNotIn("driver", row["receipt.json"])
        bool_count = json.dumps(dict(
            schema="player-driver/10", session=session, outcome="orderly_stop", actor_count=True, settled_through=1,
            operation_tail=None, terminal_unacknowledged_input=None)).encode()
        (self.root / "driver.json").write_bytes(bool_count)
        receipt_bool = dict(receipt, driver_ref=dict(ref="driver.json", sha256=hashlib.sha256(bool_count).hexdigest(), actor_count=1))
        (self.root / "receipt.json").write_text(json.dumps(receipt_bool))
        row = analyze_trace(path)["campaign_evidence"]
        self.assertEqual(row["metadata_coverage"]["receipt.json"], "invalid")
        self.assertNotIn("driver", row["receipt.json"])
        # An obsolete driver record is refused beside a current receipt.
        for old in ("player-driver/9", "player-driver/3", "player-driver/1"):
            old_bytes = json.dumps(dict(schema=old, session=session, outcome="orderly_stop", actor_count=1)).encode()
            (self.root / "driver.json").write_bytes(old_bytes)
            receipt_old = dict(receipt, driver_ref=dict(ref="driver.json", sha256=hashlib.sha256(old_bytes).hexdigest(), actor_count=1))
            (self.root / "receipt.json").write_text(json.dumps(receipt_old))
            row = analyze_trace(path)["campaign_evidence"]
            self.assertEqual(row["metadata_coverage"]["receipt.json"], "unsupported_driver_version")
            self.assertNotIn("driver", row["receipt.json"])

    def test_an_archived_session_is_summarised_in_the_versions_the_index_lists(self):
        """A telemetry-3 trace and its /5 manifest and /3 receipt are read inside the run directory of a session the
        closed archive index lists, and nowhere else."""
        session = "a" * 32
        index = self.root / "archive-sessions.json"
        index.write_text(json.dumps(dict(schema="archive-sessions/1", sessions={session: dict(study="sealed", run="old01",
            versions=dict(manifest="campaign-run/5", receipt="campaign-receipt/3", driver="player-driver/3",
                host="player-host/3", host_telemetry=3, run_ending="campaign-watch-terminal/4"))})))
        run = self.root / "old01"
        actor = run / "actors/001"
        actor.mkdir(parents=True)
        path = actor / "host.jsonl"
        old = dict(schema="player-host/3", telemetry_version=3)
        path.write_text("".join(json.dumps(event) + "\n" for event in [
            self.event("host-start", 0, session=session, **old),
            self.event("context-cut", 1, outcome="cut", request_id="request-1")]))
        (run / "manifest.json").write_text(json.dumps(dict(schema="campaign-run/5", session=session, source_commit="abc")))
        (run / "receipt.json").write_text(json.dumps(dict(schema="campaign-receipt/3", outcome="incomplete",
            driver=dict(schema="player-driver/3", attempts_charged=2, configured_estimate_usd=0.5))))
        with mock.patch("harness.historical.archive.ARCHIVE_INDEX", index):
            row = analyze_trace(path, historical=True)
            self.assertEqual((row["coverage"], row["configuration"]["schema"]), ("player_host", "player-host/3"))
            self.assertEqual(row["context_cuts"], dict(applied=1, held_back=0,
                by_result=dict(target=0, best_effort=0, rescue=0, unrecorded=1)))
            self.assertEqual(row["broker_refusals"], dict(count=0, events=[]))
            summary = host_summary([run], historical=True)
            for grouped in (summary["runs"][0], summary["selection"]):
                self.assertEqual(grouped["context_cuts"], row["context_cuts"])
                self.assertEqual(grouped["broker_refusals"], dict(count=0))
            evidence = row["campaign_evidence"]
            self.assertEqual(evidence["metadata_coverage"], {"manifest.json": "recorded", "receipt.json": "recorded"})
            self.assertEqual(evidence["receipt.json"]["driver"], dict(schema="player-driver/3", outcome=None, attempts_charged=2,
                host_seconds_used=None, configured_estimate_usd=0.5, missing_usage_attempts=None))
            # The same trace outside its run directory, or naming another session, is an unsupported version.
            loose = self.trace([self.event("host-start", 0, session=session, **old)])
            self.assertEqual(analyze_trace(loose, historical=True)["coverage"], "unsupported_version")
            path.write_text(json.dumps(self.event("host-start", 0, session="b" * 32, **old)) + "\n")
            self.assertEqual(analyze_trace(path, historical=True)["coverage"], "unsupported_version")

    def request_events(self, request_id, start, end, prompt, cost=None, tools=(), stop="toolUse"):
        """A request whose usage splits `prompt` across input and cache read (`None`: no cache write recorded); `tools` are tool-result times."""
        e = self.event
        usage = dict(input=1, cacheRead=2) if prompt is None else dict(input=1, cacheRead=prompt - 1, cacheWrite=0, output=5, reasoning=0)
        if cost is not None:
            usage["cost"] = dict(total=cost)
        events = [e("request-start", start, request_id=request_id),
            e("response-complete", end, request_id=request_id, stop_reason=stop, usage_available=True, usage=usage)]
        events += [e("tool-start", end + 1, request_id=request_id, tool_call_id=f"{request_id}-{index}") for index in range(len(tools))]
        events += [e("tool-result", at, request_id=request_id, tool_call_id=f"{request_id}-{index}") for index, at in enumerate(tools)]
        return events

    def test_response_time_is_banded_by_prompt_size_with_the_boundaries_pinned(self):
        r = self.request_events
        events = [self.event("host-start", 0),
            *r("r1", 0, 1000, 19_999, cost=.002, tools=[1500]),
            *r("r2", 2000, 4500, 20_000, cost=.004, tools=[5000, 5200]),  # two tool results: the first one counts
            *r("r3", 6000, 11_000, 150_000, cost=.010, stop="stop"),  # exactly 5 s is within 5 s
            *r("r4", 12_000, 12_500, None, stop="stop"),  # no known prompt size: in the whole, in no band
            *r("r5", 13_000, 20_000, 70_000, stop="error"),  # censored: not a sample
            *r("r6", 21_000, 22_000, 60_000, tools=[23_000]),  # no reported cost
            self.event("settled", 30_000)]
        by_prompt = analyze_trace(self.trace(events))["response_by_prompt"]
        self.assertEqual(by_prompt["response_ms"]["n"], 5)
        self.assertEqual((by_prompt["response_ms"]["p50"], by_prompt["response_ms"]["p95"]), (1000, 5000))
        self.assertEqual((by_prompt["within_2s"], by_prompt["within_5s"]), (.6, 1.0))
        self.assertEqual(by_prompt["unknown_prompt_responses"], 1)
        bands = {band["band"]: band for band in by_prompt["bands"]}
        self.assertEqual(list(bands), ["under 20,000", "20,000 to 60,000", "60,000 to 100,000", "100,000 to 150,000", "over 150,000"])
        self.assertEqual([band["response_ms"]["n"] for band in bands.values()], [1, 1, 1, 0, 1])
        self.assertEqual(bands["under 20,000"]["response_ms"]["p50"], 1000)
        self.assertEqual((bands["20,000 to 60,000"]["within_2s"], bands["20,000 to 60,000"]["within_5s"]), (0.0, 1.0))
        self.assertEqual(bands["under 20,000"]["mean_cost_usd"], .002)
        self.assertEqual((bands["60,000 to 100,000"]["mean_cost_usd"], bands["60,000 to 100,000"]["cost_n"]), (None, 0))
        self.assertEqual((bands["100,000 to 150,000"]["response_ms"]["p50"], bands["100,000 to 150,000"]["within_5s"]), (None, None))
        self.assertEqual((bands["over 150,000"]["within_5s"], bands["over 150,000"]["mean_cost_usd"]), (1.0, .01))
        # First tool result to the previous request's first tool result; a request without one neither ends nor starts an interval.
        wait = by_prompt["first_tool_result_interval_ms"]
        self.assertEqual((wait["n"], wait["p50"], wait["p95"]), (2, 3500, 18_000))
        self.assertEqual((wait["within_2s"], wait["within_5s"]), (0.0, .5))

    def test_runs_and_the_selection_pool_responses_instead_of_averaging_trace_percentiles(self):
        def write(run, actor, durations):
            directory = self.root / run / "actors" / actor
            directory.mkdir(parents=True)
            events, at = [self.event("host-start", 0)], 0
            for index, duration in enumerate(durations):
                events += self.request_events(f"r{index}", at, at + duration, 10_000)
                at += duration + 100
            (directory / "host.jsonl").write_text("".join(json.dumps(x) + "\n" for x in [*events, self.event("settled", at)]))
        write("runA", "001", [1000, 3000, 9000])
        write("runA", "002", [2000])
        write("runB", "001", [4000, 6000])
        report = host_summary([self.root / "runA", self.root / "runB"])
        self.assertEqual([(run["run"].rsplit("/", 1)[-1], run["traces"], run["response_by_prompt"]["response_ms"]["n"],
            run["response_by_prompt"]["response_ms"]["p50"]) for run in report["runs"]], [("runA", 2, 4, 2000), ("runB", 1, 2, 4000)])
        selection = report["selection"]["response_by_prompt"]
        self.assertEqual((report["selection"]["traces"], selection["response_ms"]["n"], selection["response_ms"]["p50"],
            selection["response_ms"]["p95"]), (3, 6, 3000, 9000))
        self.assertEqual((selection["within_2s"], selection["within_5s"]), (2 / 6, 4 / 6))
        self.assertEqual(selection["bands"][0]["response_ms"]["n"], 6)
        # A trace's own figures are those of its own responses (nearest rank 2 of 3 is 3000, not a mean).
        first = next(r for r in report["traces"] if r["path"].endswith("runA/actors/001/host.jsonl"))
        self.assertEqual(first["response_by_prompt"]["response_ms"]["p50"], 3000)
        text = markdown(report)
        self.assertIn("## Response time by prompt size, 3 selected traces", text)
        self.assertIn("| All responses | 6 | 3.0 | 9.0 | 33.3% | 66.7% | unknown |", text)
        self.assertIn("| Under 20,000 | 6 | 3.0 | 9.0 | 33.3% | 66.7% | unknown |", text)
        self.assertIn("| runA | 2 | 4 | 2.0 | 9.0 | 50.0% | 75.0% | unknown |", text)

    def chain(self, steps, model="route-a", result=None, name="host.jsonl"):
        """One actor's requests where each step is a reply followed by one tool call; the next request's prompt
        grows by `growth(step)`, which is what the reader should recover. A step's keys: `text`, `images`,
        `visible` and `reasoning` output tokens, and optionally `omitted`, `notice` (on the next request),
        `calls` and `growth`."""
        e = self.event
        events, at, prompt = [e("host-start", 0, model=model)], 0, 1000
        for index, step in enumerate(steps):
            request = f"r{index}"
            events.append(e("request-start", at + 1, request_id=request))
            if "omitted" in step:
                events.append(e("context-image-projection", at + 2, request_id=request, omitted_images=step["omitted"]))
            if notice := step.get("notice_here"):
                events.append(e("tail-notice", at + 2, request_id=request, kinds=[notice if isinstance(notice, str) else "context-capacity"], tokens=prompt))
            if "cut_here" in step:
                events.append(e("context-cut", at + 2, request_id=request, outcome=step["cut_here"]))
            reasoning, output = step.get("reasoning", 0), step.get("visible", 0) + step.get("reasoning", 0)
            events.append(e("response-complete", at + 5, request_id=request, stop_reason="toolUse", usage_available=True,
                usage=dict(input=prompt // 2, cacheRead=prompt - prompt // 2, cacheWrite=0, output=output, reasoning=reasoning)))
            for call in range(step.get("calls", 1)):
                events.append(e("tool-start", at + 6, request_id=request, tool_call_id=f"t{call}", tool="computer_input", arguments={}))
                content = [{"type": "text", "text": step["text"]}, *({"type": "image_reference", "bytes": 9} for _ in range(step.get("images", 0)))]
                events.append(e("tool-result", at + 7, request_id=request, tool_call_id=f"t{call}", result=result(step) if result else {"content": content}))
            prompt += step["growth"]
            at += 10
        return self.trace([*events, e("settled", at)], name)

    def steps(self, count=24, images=lambda index: index % 3, per_image=700, constant=11, text=lambda index: 20 + index * 37 % 90):
        """Sizes that vary independently, so each of the terms is identifiable, and growth that follows the model
        exactly: 0.4 tokens per byte, 1 per output token, `per_image` per image and `constant` a turn."""
        steps = []
        for index in range(count):
            step = dict(text="x" * text(index), images=images(index), visible=5 + index * 13 % 40, reasoning=index * 7 % 11)
            step["growth"] = 0.4 * len(step["text"]) + step["visible"] + step["reasoning"] + per_image * step["images"] + constant
            steps.append(step)
        return steps

    def test_stop_notice_is_projected_and_excluded_from_prompt_growth_pairs(self):
        steps = self.steps(3)
        steps[1]["notice_here"] = "orderly_stop"
        report = analyze_trace(self.chain(steps))
        self.assertEqual(report["requests"][1]["tail_notice_kinds"], ["orderly_stop"])
        self.assertEqual(report["prompt_composition"]["left_out"]["notice_added"], 1)
        self.assertEqual(report["prompt_composition"]["pairs"], 1)

    def test_historical_analysis_keeps_retired_notice_kinds_but_current_analysis_projects_live_ones(self):
        steps = self.steps(3)
        steps[1]["notice_here"] = "host-timeout"
        path = self.chain(steps)
        self.assertEqual(analyze_trace(path, historical=True)["requests"][1]["tail_notice_kinds"], ["host-timeout"])
        self.assertEqual(analyze_trace(path)["requests"][1]["tail_notice_kinds"], [])
        for kind in ("context-capacity", "orderly_stop"):
            steps[1]["notice_here"] = kind
            self.assertEqual(analyze_trace(self.chain(steps))["requests"][1]["tail_notice_kinds"], [kind])

    def test_the_usage_fit_recovers_the_cost_of_each_part_from_reported_usage_alone(self):
        steps = self.steps(images=lambda index: index % 3, per_image=730, constant=15)
        for step in steps:
            step["growth"] = round(step["growth"])  # reported usage is whole tokens
        composed = analyze_trace(self.chain(steps))["prompt_composition"]
        fit = composed["usage_fit"]
        self.assertEqual((composed["pairs"], composed["left_out"]), (23, dict.fromkeys(LEFT_OUT, 0)))
        self.assertEqual(composed["image_counts"], {"0": 8, "1": 8, "2": 7})
        self.assertAlmostEqual(fit["per_result_byte"], 0.4, places=2)
        self.assertAlmostEqual(fit["per_output_token"], 1, places=2)
        self.assertAlmostEqual(fit["per_image"], 730, delta=2)
        self.assertAlmostEqual(fit["per_turn_constant"], 15, delta=3)
        self.assertTrue(composed["image_term_separable"])
        self.assertIsNone(composed["images_per_turn"])
        self.assertLessEqual(fit["residual_abs"]["p95"], 1)
        self.assertIsNone(composed["tokenizer_check"])

    def test_the_image_term_is_claimed_only_when_enough_pairs_differ_from_the_usual_image_count(self):
        # True cost 730 per image and 15 a turn, but only 2 of 39 pairs (5%) have no image: the image term and the
        # constant cannot be told apart, so neither is reported as a cost; their sum at one image is, and the byte
        # slope is still fitted on every pair (the image column is each odd pair's own intercept).
        few = self.steps(40, images=lambda index: 0 if index in (7, 21) else 1, per_image=730, constant=15)
        composed = analyze_trace(self.chain(few))["prompt_composition"]
        self.assertFalse(composed["image_term_separable"])
        fit = composed["usage_fit"]
        self.assertIsNone(fit["per_image"])
        self.assertIsNone(fit["per_turn_constant"])
        self.assertEqual((composed["images_per_turn"], composed["image_counts"]), (1, {"0": 2, "1": 37}))
        self.assertEqual((composed["pairs"], fit["pairs"]), (39, 39))
        self.assertNotIn("other_image_count", composed["left_out"])
        self.assertAlmostEqual(fit["per_turn_at_modal_images"], 745, delta=2)
        self.assertAlmostEqual(fit["per_result_byte"], 0.4, places=2)
        self.assertIn("no per-image figure", "\n".join(composition_text([{"route": "r", **composed}])))
        # With a third of the pairs different the image term is separable and the true 730 is recovered.
        many = self.steps(40, images=lambda index: 0 if index % 3 == 0 else 1, per_image=730, constant=15)
        composed = analyze_trace(self.chain(many))["prompt_composition"]
        self.assertTrue(composed["image_term_separable"])
        self.assertAlmostEqual(composed["usage_fit"]["per_image"], 730, delta=2)
        self.assertAlmostEqual(composed["usage_fit"]["per_turn_constant"], 15, delta=2)
        self.assertIsNone(composed["usage_fit"]["per_turn_at_modal_images"])

    def test_the_image_term_threshold_is_ten_percent_of_the_fitted_pairs(self):
        def pairs(odd, usual):
            return [dict(growth=50 * (index % 2) + 700 + 3 * (index % 7), result_bytes=100 * (index % 2), result_tokens=None, output=10 * (index % 7),
                reasoning=0, images=0 if index < odd else 1) for index in range(odd + usual)]
        ten_percent = composition(pairs(2, 18), dict.fromkeys(LEFT_OUT, 0))  # 2 of 20
        self.assertTrue(ten_percent["image_term_separable"])
        self.assertEqual(ten_percent["pairs"], 20)
        under = composition(pairs(1, 19), dict.fromkeys(LEFT_OUT, 0))        # 1 of 20
        self.assertFalse(under["image_term_separable"])
        self.assertEqual((under["pairs"], under["images_per_turn"], under["usage_fit"]["pairs"]), (20, 1, 20))
        self.assertIsNone(under["usage_fit"]["per_image"])
        self.assertIsNotNone(under["usage_fit"]["per_turn_at_modal_images"])
        self.assertIsNotNone(ten_percent["usage_fit"]["per_image"])

    def test_a_fit_with_no_independent_terms_or_no_spare_pair_is_none_with_a_reason(self):
        constant_length = self.steps(images=lambda index: 1, text=lambda index: 50)
        composed = analyze_trace(self.chain(constant_length))["prompt_composition"]
        self.assertIsNone(composed["usage_fit"])
        self.assertIn("not independent", composed["usage_fit_reason"])
        three = analyze_trace(self.chain(self.steps(4, images=lambda index: 1)))["prompt_composition"]  # 3 pairs, 3 terms
        self.assertEqual(three["pairs"], 3)
        self.assertIsNone(three["usage_fit"])
        self.assertEqual(three["usage_fit_reason"], "3 pairs for 3 terms")
        self.assertIsNone(analyze_trace(self.chain(self.steps(1)))["prompt_composition"]["usage_fit"])
        self.assertIn("No usage fit: 3 pairs for 3 terms.", "\n".join(composition_text([{"route": "r", **three}])))
        four = analyze_trace(self.chain(self.steps(5, images=lambda index: 1)))["prompt_composition"]  # 4 pairs, 3 terms
        self.assertIsNotNone(four["usage_fit"])

    def test_the_reported_residual_is_pinned_on_a_fixture_with_known_residuals(self):
        # `noise` is orthogonal to the constant, the result bytes and the output, so it is exactly the fit's residual.
        bytes_, output = [0, 0, 1, 1] * 2, [0, 1, 0, 1] * 2
        noise = [2, -2, -2, 2, 8, -8, -8, 8]
        pairs = [dict(growth=50 * b + o + 700 + n, result_bytes=100 * b, result_tokens=None, output=o, reasoning=0, images=1)
            for b, o, n in zip(bytes_, output, noise)]
        fit = composition(pairs, dict.fromkeys(LEFT_OUT, 0))["usage_fit"]
        self.assertAlmostEqual(fit["per_result_byte"], 0.5)
        self.assertAlmostEqual(fit["per_turn_at_modal_images"], 700)
        self.assertAlmostEqual(fit["residual_abs"]["p50"], 2)
        self.assertAlmostEqual(fit["residual_abs"]["p95"], 8)
        self.assertEqual(fit["residual_abs"]["within_5_tokens"], 0.5)

    def test_pairs_that_span_an_image_drop_a_notice_or_other_than_one_call_are_left_out(self):
        steps = self.steps(20)
        for index, step in enumerate(steps):
            step["omitted"] = 0 if index < 3 else 4  # pair (r2, r3): images were dropped between them
        del steps[8]["omitted"]                      # r8 has no projection event: pairs (r7, r8) and (r8, r9) are unknown
        steps[5]["notice_here"] = True               # pair (r4, r5): a notice was added to r5
        steps[6]["calls"] = 2                        # pair (r6, r7): the reply made two calls
        # Each left-out pair carries tokens its result does not explain, so the fit is wrong if the exclusion moves
        # to a neighbouring pair.
        steps[2]["growth"] -= 3000                   # the dropped images' tokens
        steps[4]["growth"] += 50_000                 # the notice
        steps[6]["growth"] += 800                    # the second result
        steps[7]["growth"] += 4000
        steps[8]["growth"] += 6000
        composed = analyze_trace(self.chain(steps))["prompt_composition"]
        self.assertEqual(composed["left_out"], {**dict.fromkeys(LEFT_OUT, 0), "images_dropped": 1, "notice_added": 1, "not_one_call": 1, "projection_unknown": 2})
        self.assertEqual(composed["pairs"], 19 - 5)
        self.assertAlmostEqual(composed["usage_fit"]["per_result_byte"], 0.4, places=2)
        self.assertLessEqual(composed["usage_fit"]["residual_abs"]["p95"], 3)

    def test_a_context_cut_excludes_the_pair_before_the_notice_reason(self):
        steps = self.steps(2)
        steps[1].update(cut_here="cut", notice_here=True)
        composed = analyze_trace(self.chain(steps))["prompt_composition"]
        self.assertEqual(composed["pairs"], 0)
        self.assertEqual(composed["left_out"], {**dict.fromkeys(LEFT_OUT, 0), "context_cut": 1})

    def test_a_held_back_cut_keeps_the_pair(self):
        steps = self.steps(2)
        steps[1]["cut_here"] = "held-back"
        composed = analyze_trace(self.chain(steps))["prompt_composition"]
        self.assertEqual(composed["pairs"], 1)
        self.assertEqual(composed["left_out"], dict.fromkeys(LEFT_OUT, 0))

    def test_a_pair_with_unknown_usage_on_either_side_is_left_out(self):
        e = self.event

        def request(name, at, usage):
            return [e("request-start", at, request_id=name), e("response-complete", at + 1, request_id=name, stop_reason="toolUse",
                usage_available=usage is not None, **({} if usage is None else dict(usage=usage))),
                e("tool-start", at + 2, request_id=name, tool_call_id="t", tool="x", arguments={}),
                e("tool-result", at + 3, request_id=name, tool_call_id="t", result={"content": [{"type": "text", "text": "x"}]})]
        known = dict(input=10, cacheRead=0, cacheWrite=0, output=1, reasoning=0)
        events = [e("host-start", 0), *request("a", 1, known), *request("b", 10, None), *request("c", 20, known), e("settled", 30)]
        # (a, b): the second has no usage; (b, c): the first has none.
        self.assertEqual(analyze_trace(self.trace(events, "gap.jsonl"))["prompt_composition"]["left_out"]["usage_unknown"], 2)

    def test_the_left_out_counts_are_pooled_over_traces_runs_and_the_selection(self):
        for run, actor in (("runA", "001"), ("runA", "002"), ("runB", "001")):
            steps = self.steps(12)
            steps[5]["notice_here"] = True
            if run == "runB":
                steps[3]["calls"] = 2
            directory = self.root / run / "actors" / actor
            directory.mkdir(parents=True)
            self.chain(steps).rename(directory / "host.jsonl")
        report = host_summary([self.root / "runA", self.root / "runB"])
        runs = {Path(run["run"]).name: run["prompt_composition"][0] for run in report["runs"]}
        self.assertEqual((runs["runA"]["left_out"]["notice_added"], runs["runA"]["pairs"]), (2, 2 * 10))
        self.assertEqual((runs["runB"]["left_out"]["notice_added"], runs["runB"]["left_out"]["not_one_call"]), (1, 1))
        selection = report["selection"]["prompt_composition"][0]
        self.assertEqual((selection["left_out"]["notice_added"], selection["left_out"]["not_one_call"], selection["pairs"]), (3, 1, 10 + 10 + 9))
        self.assertEqual([t["prompt_composition"]["left_out"]["notice_added"] for t in report["traces"]], [1, 1, 1])

    def test_result_bytes_are_utf8_bytes_not_characters(self):
        steps = self.steps(6)
        steps[2]["text"] = "é€😀" * 5  # 2 + 3 + 4 bytes in each repeat, 3 characters
        self.assertEqual(analyze_trace(self.chain(steps))["composition_pairs"][2]["result_bytes"], 45)

    def test_a_short_result_trace_counts_the_text_the_model_reads_not_the_full_record(self):
        steps = self.steps()
        def short(step):
            return {"content": [{"type": "text", "text": step["text"]}, *({"type": "image_reference", "bytes": 9} for _ in range(step["images"]))],
                "structuredContent": {"schema": "player-computer-operation/1", "receipts": ["y" * 5000]}}
        sealed = analyze_trace(self.chain(steps))["prompt_composition"]["usage_fit"]
        short_form = analyze_trace(self.chain(steps, result=short))["prompt_composition"]["usage_fit"]
        self.assertEqual(short_form["per_result_byte"], sealed["per_result_byte"])
        self.assertAlmostEqual(short_form["per_result_byte"], 0.4, places=2)

    def test_a_tokenizer_that_matches_the_usage_holds_and_one_that_does_not_fails(self):
        steps = self.steps()
        for step in steps:  # the route counts one token per four characters
            step["growth"] = len(step["text"]) // 4 + step["visible"] + step["reasoning"] + 700 * step["images"] + 11
        self.chain(steps)
        def four_chars(text):
            return len(text) // 4
        def two_chars(text):
            return len(text) // 2
        holds = host_summary([self.root], {"route-a": four_chars})["selection"]["prompt_composition"][0]["tokenizer_check"]
        self.assertTrue(holds["available"])
        self.assertAlmostEqual(holds["slope"], 1, places=6)
        self.assertAlmostEqual(holds["per_reasoning_token"], 1, places=6)
        self.assertTrue(holds["holds"])
        fails = host_summary([self.root], {None: two_chars})["selection"]["prompt_composition"][0]["tokenizer_check"]
        self.assertAlmostEqual(fails["slope"], 0.5, delta=0.05)
        self.assertFalse(fails["holds"])
        text = markdown(host_summary([self.root], {None: two_chars}))
        self.assertIn("From usage alone", text)
        self.assertIn("does not hold for this route", text)
        # A tokenizer named for another route is not applied; the usage fit stands alone.
        other = host_summary([self.root], {"route-b": four_chars})["selection"]["prompt_composition"][0]
        self.assertIsNone(other["tokenizer_check"])
        self.assertIsNotNone(other["usage_fit"])

    def test_a_named_tokenizer_that_is_not_installed_is_reported_and_the_usage_fit_continues(self):
        self.chain(self.steps())
        with mock.patch.dict(sys.modules, {"tiktoken": None}):  # an import of it fails as when it is not installed
            entry = host_summary([self.root], {None: "o200k_base"})["selection"]["prompt_composition"][0]
        self.assertFalse(entry["tokenizer_check"]["available"])
        self.assertIn("not installed", entry["tokenizer_check"]["reason"])
        self.assertNotIn("slope", entry["tokenizer_check"])
        self.assertAlmostEqual(entry["usage_fit"]["per_result_byte"], 0.4, places=1)
        self.assertIn("the usage fit stands alone", "\n".join(composition_text([entry])))

    def test_the_tokenizer_check_holds_at_the_slope_tolerance_and_the_residual_limit(self):
        self.assertTrue(tokenizer_holds(1.009, 0))
        self.assertTrue(tokenizer_holds(0.991, 0))
        self.assertFalse(tokenizer_holds(1.011, 0))
        self.assertFalse(tokenizer_holds(0.989, 0))
        self.assertTrue(tokenizer_holds(1.0, 1.0))
        self.assertFalse(tokenizer_holds(1.0, 1.01))
        # End to end: a tokenizer with slope 1 but a median residual of 2 tokens does not hold. Long results keep the
        # noise from moving the slope.
        steps = self.steps(30, text=lambda index: 2000 + index * 937 % 8000)
        for index, step in enumerate(steps):
            step["growth"] = len(step["text"]) // 4 + step["visible"] + step["reasoning"] + 700 * step["images"] + 11 + 2 * (-1) ** index
        self.chain(steps)
        check = host_summary([self.root], {None: lambda text: len(text) // 4})["selection"]["prompt_composition"][0]["tokenizer_check"]
        self.assertAlmostEqual(check["slope"], 1, delta=TOLERANCE)
        self.assertGreater(check["residual_abs"]["p50"], 1)
        self.assertFalse(check["holds"])

    def test_a_counting_function_that_raises_leaves_the_usage_fit_and_reports_why(self):
        self.chain(self.steps())

        def broken(text):
            raise RuntimeError("vocabulary missing")
        report = host_summary([self.root], {None: broken})
        entry = report["selection"]["prompt_composition"][0]
        self.assertFalse(entry["tokenizer_check"]["available"])
        self.assertIn("vocabulary missing", entry["tokenizer_check"]["reason"])
        self.assertNotIn("slope", entry["tokenizer_check"])
        self.assertAlmostEqual(entry["usage_fit"]["per_result_byte"], 0.4, places=1)
        self.assertFalse(report["traces"][0]["prompt_composition"]["tokenizer_check"]["available"])
        self.assertNotIn("tokenizer_failure", report["traces"][0])

    def test_composition_is_reported_per_trace_run_and_selection_by_route_without_the_raw_pairs(self):
        for run, model in (("runA", "route-a"), ("runB", "route-b")):
            directory = self.root / run / "actors" / "001"
            directory.mkdir(parents=True)
            self.chain(self.steps(), model=model).rename(directory / "host.jsonl")
        report = host_summary([self.root / "runA", self.root / "runB"])
        self.assertEqual([entry["route"] for entry in report["selection"]["prompt_composition"]], ["route-a", "route-b"])
        self.assertEqual([run["prompt_composition"][0]["route"] for run in report["runs"]], ["route-a", "route-b"])
        self.assertTrue(all(entry["pairs"] == 23 for entry in report["selection"]["prompt_composition"]))
        trace = report["traces"][0]
        self.assertEqual(trace["prompt_composition"]["pairs"], 23)
        self.assertNotIn("composition_pairs", trace)
        self.assertIn("## Prompt composition, 2 selected traces", markdown(report))
        json.dumps(report, allow_nan=False)

    def test_the_command_prints_the_composition_and_exits_nonzero_on_an_incomplete_selection(self):
        self.chain(self.steps())
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(main([str(self.root)]), 0)
        self.assertIn("23 request pairs fitted", out.getvalue())
        self.assertIn("tokens per byte of tool-result text", out.getvalue())
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(main([str(self.root), "--json", "--tokenizer", "route-a=none"]), 0)
        self.assertEqual(json.loads(out.getvalue())[0]["pairs"], 23)
        self.assertEqual(parse_tokenizer("a/b=o200k_base"), ("a/b", "o200k_base"))
        self.assertEqual(parse_tokenizer("o200k_base"), (None, "o200k_base"))
        empty = self.trace([], "empty.jsonl")
        with mock.patch("sys.stdout", new_callable=io.StringIO):
            self.assertEqual(main([str(empty)]), 1)

    def test_a_tokenizer_without_a_route_or_for_a_route_no_trace_has_is_an_error_not_silence(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            parse_tokenizer("=o200k_base")
        with self.assertRaises(argparse.ArgumentTypeError):
            parse_tokenizer("route-a=")
        self.chain(self.steps())
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out, mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(main([str(self.root), "--tokenizer", "route-b=o200k_base"]), 2)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("No selected trace has the route 'route-b'; the routes are 'route-a'", err.getvalue())
