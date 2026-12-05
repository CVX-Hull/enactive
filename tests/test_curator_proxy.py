"""The spend broker's stateless pricing and stream helpers."""
from decimal import Decimal

import pytest

from harness.curator.proxy import Price, canonical_bytes, is_sse_semantic_event, usage_of


@pytest.mark.parametrize(('line', 'semantic'), [
    (b'data: {"content":"ok"}\r', True),
    (b'data: [DONE]', True),
    (b': PROCESSING', False),
    (b'\r\n', False),
    (b'data: \t', False),
    (b'id: 23', False),
    (b'event: message', False),
    (b'retry: 100', False),
])
def test_only_nonempty_sse_data_is_semantic_progress(line, semantic):
    assert is_sse_semantic_event(line) is semantic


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
