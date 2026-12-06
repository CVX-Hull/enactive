"""The spend broker's stateless pricing and stream helpers."""
from decimal import Decimal

import pytest

from harness.curator.proxy import Price, canonical_bytes, sse_event_kind, usage_of


@pytest.mark.parametrize(('frame', 'kind'), [
    (b'data: {"content":"ok"}\r\n\r\n', 'progress'),
    (b'data: {"choices": [\ndata: {"delta":{"content":"ok"}}]}\n\n', 'progress'),
    (b'data: {"choices":[{"delta":{"reasoning_content":"think"}}]}\n\n', 'progress'),
    (b'data: {"choices":[{"delta":{"tool_calls":[{"function":{"arguments":"x"}}]}}]}\n\n', 'progress'),
    (b'data: {"type":"content_block_delta","delta":{"type":"input_json_delta","partial_json":"{"}}\n\n', 'progress'),
    (b'data: {"choices":[{"finish_reason":"stop","delta":{}}]}\n\n', 'complete'),
    (b'data: [DONE]\n\n', 'complete'),
    (b'data: {"type":"message_stop"}\n\n', 'complete'),
    (b'data: {"error":{"code":429}}\n\n', 'error'),
    (b'event: error\ndata: failure\n\n', 'error'),
    (b'data: {"choices":[]}\n\n', None),
    (b'data: {"choices":[{"delta":{"role":"assistant","content":""}}]}\n\n', None),
    (b'data: {"usage":{"output_tokens":12}}\n\n', None),
    (b': PROCESSING\n\n', None),
    (b'\r\n', None),
    (b'data: \t\n\n', None),
    (b'id: 23\n\n', None),
    (b'event: message\n\n', None),
    (b'retry: 100\n\n', None),
])
def test_only_model_output_completion_and_errors_advance_semantic_progress(frame, kind):
    assert sse_event_kind(frame) == kind


def test_json_bytes_are_canonical():
    assert canonical_bytes({'b': {}, 'a': {'key': [1]}}) == b'{"a":{"key":[1]},"b":{}}'


def test_usage_decoder_merges_anthropic_cache_counters_and_ignores_invalid_counts():
    stream = (
        b'data: {"message":{"usage":{"input_tokens":18,"output_tokens":1,'
        b'"cache_creation":{"short":2,"long":4}}}}\n\n'
        b'data: {"usage":{"output_tokens":20,"input_tokens":true,"cache_read_input_tokens":-1}}\n\n'
        b'data: {"usage":{"output_tokens":10,"cost":0}}\n\n'
    )
    assert usage_of(stream) == dict(input_tokens=18, output_tokens=20, cache_creation_input_tokens=6)
    assert usage_of(b'{"usage":{"cost":0.0042}}') is None
    assert usage_of(b'garbage') is None


def test_price_reservation_reaches_both_sides_of_the_long_prompt_cliff():
    longer = Price(Decimal(1), Decimal(10))
    base = Price(Decimal(2), Decimal(10), cache_write=Decimal(5), long_prompt=(600, longer))
    assert base.reservation(500, 10) == base.charge(500, 10)
    assert base.reservation(700, 10) == base.charge(599, 10)
    assert base.reservation(4_000, 10) == longer.charge(4_000, 10)
