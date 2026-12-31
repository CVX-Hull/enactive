"""Pure-Python loopback tests for the shared offline replay runner (`tools/offline_replay.py`).

Uses zero external network calls, zero paid spend, zero live game launches, and
zero node dependencies. Every provider/model name in this fixture suite is synthetic.
"""
from __future__ import annotations

import base64
from decimal import Decimal
import hashlib
from io import BytesIO
import json
from pathlib import Path
import random

from PIL import Image
import pytest

from harness.curator.proxy import Price, Provider
from harness.jsonio import canonical, file_sha256, strict_loads
from tools.eviction_prefix_replay import marker
from tools.offline_replay import (
    BLIND_KEY_SCHEMA,
    BLIND_PACKET_SCHEMA,
    CARRIER_TEXT,
    MANIFEST_SCHEMA,
    RESULTS_SCHEMA,
    ReplayError,
    StandInUpstream,
    _percentile,
    load_manifest,
    main,
    project_messages_for_image_cap,
    run_replay,
    validate_tool_calls,
)
from tools.player_host.image_wire import lossless_webp
from tools.replay_helpers import chars, tokens
from tools.spend_authorization import Ledger


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _synthetic_route(
    *,
    base_url: str = 'http://127.0.0.1:9',
    cost: dict[str, float] | None = None,
    max_tokens: int = 1024,
) -> dict:
    return {
        'model': {
            'id': 'synthetic/offline-model',
            'name': 'Synthetic Offline Model',
            'provider': 'loopback-synthetic',
            'baseUrl': base_url,
            'cost': cost or {'input': 0.1, 'output': 0.2, 'cacheRead': 0.01, 'cacheWrite': 0.1},
            'contextWindow': 200_000,
            'maxTokens': max_tokens,
            'compat': {'maxTokensField': 'max_completion_tokens'},
        },
        'service_tier': 'default',
        'endpoint_costs': None,
        'request_timeout_seconds': 15,
    }


def _sample_tools() -> list[dict]:
    return [
        {
            'type': 'function',
            'function': {
                'name': 'computer_input',
                'description': 'Synthetic input tool.',
                'parameters': {
                    'type': 'object',
                    'properties': {
                        'actions': {
                            'type': 'array',
                            'items': {
                                'type': 'object',
                                'properties': {
                                    'type': {'type': 'string'},
                                    'key': {'type': 'string'},
                                    'modifiers': {'type': 'array', 'items': {'type': 'string'}},
                                },
                                'required': ['type'],
                                'additionalProperties': False,
                            },
                            'minItems': 1,
                        },
                        'intent': {'type': 'string', 'minLength': 1},
                    },
                    'required': ['actions', 'intent'],
                    'additionalProperties': False,
                },
            },
        },
        {
            'type': 'function',
            'function': {
                'name': 'computer_observe',
                'description': 'Synthetic observe tool.',
                'parameters': {
                    'type': 'object',
                    'properties': {
                        'intent': {'type': 'string', 'minLength': 1},
                    },
                    'required': ['intent'],
                    'additionalProperties': False,
                },
            },
        },
    ]


def _make_compressible_png(seed: int, size: tuple[int, int] = (128, 128)) -> bytes:
    """Create a deterministic RGB PNG >= 1024 bytes where lossless WebP is strictly smaller."""
    rng = random.Random(seed)
    img = Image.new('RGB', size)
    img.putdata([(rng.randrange(256), rng.randrange(256), rng.randrange(256)) for _ in range(size[0] * size[1])])
    buf = BytesIO()
    img.save(buf, format='PNG', compress_level=1)
    data = buf.getvalue()
    assert len(data) >= 1024
    return data


def _make_tiny_png() -> bytes:
    """Create a PNG < 1024 bytes so image_wire keeps it as PNG."""
    img = Image.new('RGB', (4, 4), color=(12, 34, 56))
    buf = BytesIO()
    img.save(buf, format='PNG')
    data = buf.getvalue()
    assert len(data) < 1024
    return data


def _write_json(path: Path, payload: object) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding='utf-8')
    return file_sha256(path)


def _sse_tool_call(
    tool_name: str,
    arguments: dict | str,
    *,
    usage: dict | None = None,
    model: str = 'synthetic/offline-model',
    resp_id: str = 'gen-1',
) -> tuple[int, dict[str, str], bytes]:
    raw_args = arguments if isinstance(arguments, str) else json.dumps(arguments)
    first_chunk = {
        'id': resp_id,
        'model': model,
        'provider': 'synthetic-backend',
        'service_tier': 'default',
        'choices': [{
            'index': 0,
            'delta': {
                'role': 'assistant',
                'tool_calls': [{
                    'index': 0,
                    'id': f'call_{resp_id}',
                    'type': 'function',
                    'function': {'name': tool_name, 'arguments': raw_args[:12]},
                }],
            },
            'finish_reason': None,
        }],
    }
    second_chunk = {
        'id': resp_id,
        'model': model,
        'provider': 'synthetic-backend',
        'service_tier': 'default',
        'choices': [{
            'index': 0,
            'delta': {
                'tool_calls': [{
                    'index': 0,
                    'function': {'arguments': raw_args[12:]},
                }],
            },
            'finish_reason': 'tool_calls',
        }],
    }
    if usage is not None:
        second_chunk['usage'] = usage
    body = (
        f'data: {json.dumps(first_chunk)}\n\n'
        f'data: {json.dumps(second_chunk)}\n\n'
        'data: [DONE]\n\n'
    ).encode('utf-8')
    return 200, {'Content-Type': 'text/event-stream'}, body


def _build_memory_pair_manifest(tmp_path: Path, *, arms: list[str] | None = None, seed: int = 1750,
                                length_match: dict | None = None, extra_exposure: str = '') -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    arm_names = arms or ['memory', 'neutral_length_matched']
    rubric_path = tmp_path / 'rubric.md'
    rubric_text = 'Score decision quality without arm labels.\n'
    rubric_path.write_text(rubric_text, encoding='utf-8')
    rubric_sha = file_sha256(rubric_path)

    prefix_msg = {'role': 'system', 'content': 'Frozen shared system instruction.'}
    prefix_sha = _sha256_text(canonical([prefix_msg]))
    freeze_path = tmp_path / 'prefix-note.txt'
    freeze_path.write_text('frozen artifact', encoding='utf-8')

    moments = []
    for idx in (1, 2, 3):
        arm_specs = {}
        for arm in arm_names:
            text_val = 'Brief context block A.' if arm != 'neutral_length_matched' else 'Brief context block B.'
            if arm == 'memory' and extra_exposure:
                text_val += extra_exposure
            msgs = [
                prefix_msg,
                {'role': 'user', 'content': f'Moment {idx} note: {text_val}'},
            ]
            msg_path = tmp_path / 'fixtures' / f'm{idx}-{arm}.json'
            msg_sha = _write_json(msg_path, msgs)
            arm_specs[arm] = {
                'messages_path': f'fixtures/m{idx}-{arm}.json',
                'messages_sha256': msg_sha,
                'exposure_text': text_val,
                'exposure_sha256': _sha256_text(text_val),
            }
        moments.append({
            'id': f'moment-{idx:02d}',
            'continuation_mode': 'standalone',
            'prompt_note': f'Choose the next action for moment {idx}.',
            'shared_prefix_len': 1,
            'shared_prefix_sha256': prefix_sha,
            'require_tool_call': True,
            'arms': arm_specs,
        })

    manifest = {
        'schema': MANIFEST_SCHEMA,
        'mode': 'memory-pair',
        'id': 'mem-pair-fixture',
        'route': _synthetic_route(),
        'tools': _sample_tools(),
        'rubric': {'path': 'rubric.md', 'sha256': rubric_sha},
        'freezes': {'prefix_note': {'path': 'prefix-note.txt', 'sha256': file_sha256(freeze_path)}},
        'seed': seed,
        'arms': arm_names,
        'moments': moments,
    }
    if length_match is not None:
        manifest['length_match'] = length_match
    manifest_path = tmp_path / 'manifest.json'
    _write_json(manifest_path, manifest)
    return manifest_path


def _build_59_image_messages() -> tuple[list[dict], list[dict], dict[str, bytes]]:
    """Build a realistic 59-image conversation using host carrier messages and mixed image codecs."""
    messages: list[dict] = [{'role': 'system', 'content': 'Frozen system prompt.'}]
    metadata: list[dict] = []
    canonical_pngs: dict[str, bytes] = {}
    compressible_pool = [_make_compressible_png(seed) for seed in range(1, 6)]
    tiny_png = _make_tiny_png()
    pre_webp_src = _make_compressible_png(99)
    pre_webp = lossless_webp(pre_webp_src)
    assert pre_webp is not None

    for idx in range(59):
        call_id = f'call-{idx:03d}'
        source_id = f'sess-{idx:03d}'
        if idx == 58:
            # Tiny PNG (< 1024 B) stays PNG under lossless_webp.
            raw_bytes = tiny_png
            mime = 'image/png'
        elif idx == 57:
            # Already WebP in frozen input.
            raw_bytes = pre_webp
            mime = 'image/webp'
        else:
            raw_bytes = compressible_pool[idx % len(compressible_pool)]
            mime = 'image/png'
        digest = _sha256_bytes(raw_bytes)
        canonical_pngs[call_id] = raw_bytes
        messages.append({
            'role': 'assistant',
            'content': None,
            'tool_calls': [{
                'id': call_id,
                'type': 'function',
                'function': {'name': 'computer_observe', 'arguments': json.dumps({'intent': f'frame {idx}'})},
            }],
        })
        messages.append({
            'role': 'tool',
            'tool_call_id': call_id,
            'content': json.dumps({'source_id': source_id}),
        })
        messages.append({
            'role': 'user',
            'content': [
                {'type': 'text', 'text': CARRIER_TEXT},
                {
                    'type': 'image_url',
                    'image_url': {'url': f'data:{mime};base64,{base64.b64encode(raw_bytes).decode("ascii")}'},
                },
            ],
        })
        metadata.append({
            'tool_call_id': call_id,
            'image_index': 0,
            'source_id': source_id,
            'canonical_sha256': digest,
        })
    messages.append({'role': 'user', 'content': 'Decide the next action.'})
    return messages, metadata, canonical_pngs


def _build_image_cap_manifest(tmp_path: Path, caps: list[int] | None = None,
                              wire_codec: str = 'lossless_webp') -> tuple[Path, list[dict], dict[str, bytes]]:
    messages, metadata, canonical_pngs = _build_59_image_messages()
    msg_path = tmp_path / 'fixtures' / 'moment-59.json'
    msg_sha = _write_json(msg_path, messages)
    manifest = {
        'schema': MANIFEST_SCHEMA,
        'mode': 'image-cap',
        'id': 'img-cap-fixture',
        'route': _synthetic_route(),
        'tools': _sample_tools(),
        'max_context_images': caps or [59, 30, 20],
        'wire_codec': wire_codec,
        'moments': [{
            'id': 'm59',
            'continuation_mode': 'genuine-continuation',
            'messages_path': 'fixtures/moment-59.json',
            'messages_sha256': msg_sha,
            'image_metadata': metadata,
            'require_tool_call': True,
        }],
    }
    manifest_path = tmp_path / 'manifest.json'
    _write_json(manifest_path, manifest)
    return manifest_path, metadata, canonical_pngs


def test_manifest_freeze_verification_rejects_tampering_and_traversal(tmp_path: Path):
    manifest_path = _build_memory_pair_manifest(tmp_path)
    loaded = load_manifest(manifest_path)
    assert loaded['mode'] == 'memory-pair'

    # Tampered rubric fails before any broker or socket is opened.
    (tmp_path / 'rubric.md').write_text('tampered rubric', encoding='utf-8')
    with pytest.raises(ReplayError, match='rubric.path SHA-256 mismatch'):
        run_replay(manifest_path, tmp_path / 'out-rubric', dry_run=True)
    (tmp_path / 'rubric.md').write_text('Score decision quality without arm labels.\n', encoding='utf-8')

    # Tampered extra freeze artifact fails.
    (tmp_path / 'prefix-note.txt').write_text('tampered', encoding='utf-8')
    with pytest.raises(ReplayError, match='freezes.prefix_note SHA-256 mismatch'):
        load_manifest(manifest_path)
    (tmp_path / 'prefix-note.txt').write_text('frozen artifact', encoding='utf-8')

    # Tampered fixture messages file fails.
    fixture_file = tmp_path / 'fixtures' / 'm1-memory.json'
    original = fixture_file.read_text(encoding='utf-8')
    fixture_file.write_text(original.replace('Brief', 'Altered'), encoding='utf-8')
    with pytest.raises(ReplayError, match='messages_path SHA-256 mismatch'):
        load_manifest(manifest_path)
    fixture_file.write_text(original, encoding='utf-8')

    # Tampered shared prefix fails.
    data = strict_loads(manifest_path.read_text(encoding='utf-8'))
    data['moments'][0]['shared_prefix_sha256'] = '0' * 64
    bad_prefix = tmp_path / 'bad-prefix.json'
    _write_json(bad_prefix, data)
    with pytest.raises(ReplayError, match='shared prefix SHA-256 mismatch'):
        load_manifest(bad_prefix)

    # Path traversal outside manifest directory fails.
    data = strict_loads(manifest_path.read_text(encoding='utf-8'))
    data['rubric']['path'] = '../outside.md'
    bad_path = tmp_path / 'bad-path.json'
    _write_json(bad_path, data)
    with pytest.raises(ReplayError, match='escapes manifest directory'):
        load_manifest(bad_path)

    # Duplicate JSON keys rejected.
    dup = tmp_path / 'dup.json'
    dup.write_text('{"schema":"offline-replay-manifest/1","schema":"offline-replay-manifest/1"}', encoding='utf-8')
    with pytest.raises(ReplayError, match='duplicate key'):
        load_manifest(dup)


def test_memory_pair_randomization_blind_isolation_length_match_and_first_turn_stop(tmp_path: Path):
    arms = ['memory', 'neutral_length_matched', 'explicit_read']
    manifest_path = _build_memory_pair_manifest(
        tmp_path / 'case',
        arms=arms,
        seed=4242,
        length_match={'baseline_arm': 'neutral_length_matched', 'max_char_delta': 0, 'max_token_delta': 0},
    )

    out_a = tmp_path / 'out-a'
    out_b = tmp_path / 'out-b'
    res_a = run_replay(manifest_path, out_a, dry_run=True)
    res_b = run_replay(manifest_path, out_b, dry_run=True)

    assert res_a['schema'] == RESULTS_SCHEMA
    assert res_a['revoked_on_exit'] is True
    assert res_a['planned_requests'] == 9
    assert res_a['completed_requests'] == 9
    assert all(row['first_turn_only'] is True and row['executed_tool_calls'] == 0 for row in res_a['results'])

    # Deterministic arm order for the same seed.
    key_a = strict_loads((out_a / 'private' / 'blind-key.json').read_text(encoding='utf-8'))
    key_b = strict_loads((out_b / 'private' / 'blind-key.json').read_text(encoding='utf-8'))
    assert key_a['schema'] == BLIND_KEY_SCHEMA
    assert {p: {lbl: v['arm'] for lbl, v in m.items()} for p, m in key_a['mapping'].items()} == {
        p: {lbl: v['arm'] for lbl, v in m.items()} for p, m in key_b['mapping'].items()
    }

    # Changing seed produces a distinct order on at least one moment (3! = 6 permutations across 3 moments).
    out_c = tmp_path / 'out-c'
    run_replay(manifest_path, out_c, dry_run=True, seed_override=99999)
    key_c = strict_loads((out_c / 'private' / 'blind-key.json').read_text(encoding='utf-8'))
    assert {p: {lbl: v['arm'] for lbl, v in m.items()} for p, m in key_a['mapping'].items()} != {
        p: {lbl: v['arm'] for lbl, v in m.items()} for p, m in key_c['mapping'].items()
    }

    # Blind packet isolation: zero arm names, zero cost/latency/token/key fields inside blind/.
    blind_files = sorted(p.name for p in (out_a / 'blind').iterdir())
    assert blind_files == ['packets.json']
    blind_text = (out_a / 'blind' / 'packets.json').read_text(encoding='utf-8')
    blind_data = strict_loads(blind_text)
    assert blind_data['schema'] == BLIND_PACKET_SCHEMA
    assert set(blind_data) == {'schema', 'manifest_id', 'rubric_sha256', 'rubric_text', 'packets'}
    for forbidden in (*arms, 'blind-key', 'reported_cost', 'headers_ms', 'total_ms', 'prompt_tokens', 'wire_sha256',
                      'request_id', 'exposure', 'seed'):
        assert forbidden not in blind_text
    for packet in blind_data['packets']:
        labels = [item['label'] for item in packet['items']]
        assert labels == [f'{packet["pair_id"]}-A', f'{packet["pair_id"]}-B', f'{packet["pair_id"]}-C']
        for item in packet['items']:
            assert set(item) == {'label', 'stop_reason', 'tool_calls', 'text_parts', 'schema_valid', 'schema_errors'}
        assert set(key_a['mapping'][packet['pair_id']]) == set(labels)
        mapped_arms = {entry['arm'] for entry in key_a['mapping'][packet['pair_id']].values()}
        assert mapped_arms == set(arms)

    # Length-matching exposure check rejects mismatched arms before dispatch.
    bad_manifest = _build_memory_pair_manifest(
        tmp_path / 'mismatch',
        arms=['memory', 'neutral_length_matched'],
        length_match={'baseline_arm': 'neutral_length_matched', 'max_char_delta': 4},
        extra_exposure=' extra unmatched padding text',
    )
    with pytest.raises(ReplayError, match='length-match check failed'):
        run_replay(bad_manifest, tmp_path / 'out-mismatch', dry_run=True)
    assert not (tmp_path / 'out-mismatch').exists()


def test_memory_pair_does_not_write_blind_packet_when_stopped_early(tmp_path: Path):
    manifest_path = _build_memory_pair_manifest(tmp_path / 'case', arms=['memory', 'neutral_length_matched'])
    out_dir = tmp_path / 'out'
    res = run_replay(manifest_path, out_dir, dry_run=True, ceiling_usd='0.0001')
    assert res['stopped_reason'] == 'broker-refusal:envelope-exhausted'
    assert res['revoked_on_exit'] is True
    assert not (out_dir / 'blind' / 'packets.json').exists()
    assert (out_dir / 'private' / 'results.json').is_file()


def test_image_cap_omission_markers_webp_mix_schema_validation_and_metrics(tmp_path: Path):
    manifest_path, metadata, canonical_pngs = _build_image_cap_manifest(tmp_path / 'case', caps=[59, 30, 20])
    messages = strict_loads((tmp_path / 'case' / 'fixtures' / 'moment-59.json').read_text(encoding='utf-8'))

    # Direct projection checks against tools/eviction_prefix_replay.py:marker.
    projected_20, stats_20 = project_messages_for_image_cap(
        messages, 20, image_metadata=metadata, wire_codec='lossless_webp',
    )
    assert stats_20['sent_images'] == 20
    assert stats_20['omitted_images'] == 39
    assert stats_20['webp_images'] == 19  # 18 transcoded PNGs + 1 pre-encoded WebP (idx 57)
    assert stats_20['png_images'] == 1    # 1 tiny PNG fallback (idx 58)
    assert stats_20['transcoded_webp_images'] == 18
    expected_markers = [
        marker({
            'tool_call_id': meta['tool_call_id'],
            'image_index': meta['image_index'],
            'source_id': meta['source_id'],
            'sha256': meta['canonical_sha256'],
        })
        for meta in metadata[:39]
    ]
    assert stats_20['markers'] == expected_markers
    # Verify carrier messages for evicted frames were dropped cleanly and tool messages carry markers.
    carrier_count = sum(
        1 for msg in projected_20
        if msg.get('role') == 'user' and isinstance(msg.get('content'), list)
        and msg['content'] and msg['content'][0].get('text') == CARRIER_TEXT
    )
    assert carrier_count == 20
    tool_msgs = [msg for msg in projected_20 if msg.get('role') == 'tool']
    assert tool_msgs[0]['content'].endswith(expected_markers[0])
    assert tool_msgs[38]['content'].endswith(expected_markers[38])
    assert 'Historical pixels omitted' not in tool_msgs[39]['content']

    # Verify lossless WebP decoded pixel equality for a retained transcoded image.
    first_retained_carrier = next(
        msg for msg in projected_20
        if msg.get('role') == 'user' and isinstance(msg.get('content'), list)
        and msg['content'] and msg['content'][0].get('text') == CARRIER_TEXT
    )
    data_url = first_retained_carrier['content'][1]['image_url']['url']
    assert data_url.startswith('data:image/webp;base64,')
    webp_bytes = base64.b64decode(data_url.split(',', 1)[1])
    with Image.open(BytesIO(webp_bytes)) as dec, Image.open(BytesIO(canonical_pngs['call-039'])) as orig:
        assert dec.convert('RGBA').tobytes() == orig.convert('RGBA').tobytes()

    # Full broker-backed dry-run across caps [59, 30, 20], returning:
    # - cap-59: valid call, cost=0, cached 800/1000
    # - cap-30: missing required 'intent' (schema invalid), missing cost (unknown_cost_count=1)
    # - cap-20: valid call, cost=0.9 (exceeds per-request hold -> above_hold_count=1)
    call_counter = {'n': 0}

    def responder(_payload: dict, _headers: dict[str, str], _path: str):
        call_counter['n'] += 1
        n = call_counter['n']
        if n == 1:
            return _sse_tool_call(
                'computer_input',
                {'actions': [{'type': 'key', 'key': 'UP', 'modifiers': []}], 'intent': 'move up'},
                usage={'prompt_tokens': 1000, 'completion_tokens': 25, 'total_tokens': 1025,
                       'prompt_tokens_details': {'cached_tokens': 800}, 'cost': 0},
                resp_id='cap59',
            )
        if n == 2:
            return _sse_tool_call(
                'computer_input',
                {'actions': [{'type': 'key', 'key': 'UP', 'modifiers': []}]},
                usage={'prompt_tokens': 500, 'completion_tokens': 20, 'total_tokens': 520,
                       'prompt_tokens_details': {'cached_tokens': 250}},
                resp_id='cap30',
            )
        return _sse_tool_call(
            'computer_input',
            {'actions': [{'type': 'key', 'key': 'UP', 'modifiers': []}], 'intent': 'continue'},
            usage={'prompt_tokens': 400, 'completion_tokens': 10, 'total_tokens': 410,
                   'prompt_tokens_details': {'cached_tokens': 100}, 'cost': 0.9},
            resp_id='cap20',
        )

    out_dir = tmp_path / 'out'
    res = run_replay(manifest_path, out_dir, dry_run=True, ceiling_usd='5', standin_responder=responder)
    assert res['revoked_on_exit'] is True
    assert res['stopped_reason'] is None
    by_arm = {row['arm']: row for row in res['results']}
    assert by_arm['cap-59']['sent_images'] == 59
    assert by_arm['cap-59']['omitted_images'] == 0
    assert by_arm['cap-59']['webp_images'] == 58
    assert by_arm['cap-59']['png_images'] == 1
    assert by_arm['cap-59']['transcoded_webp_images'] == 57
    assert by_arm['cap-59']['schema_valid'] is True

    assert by_arm['cap-30']['sent_images'] == 30
    assert by_arm['cap-30']['omitted_images'] == 29
    assert by_arm['cap-30']['schema_valid'] is False
    assert any('intent' in err for err in by_arm['cap-30']['schema_errors'])
    assert by_arm['cap-30']['hold_state'] == 'missing_usage'

    assert by_arm['cap-20']['sent_images'] == 20
    assert by_arm['cap-20']['omitted_images'] == 39
    assert by_arm['cap-20']['schema_valid'] is True
    assert by_arm['cap-20']['above_hold'] is True
    assert by_arm['cap-20']['reported_cost_usd'] == '0.9'

    # Payload bytes shrink strictly with lower image cap and wire_sha256 is deterministic 64-hex.
    assert by_arm['cap-59']['payload_bytes'] > by_arm['cap-30']['payload_bytes'] > by_arm['cap-20']['payload_bytes']
    assert len(by_arm['cap-59']['wire_sha256']) == 64

    s59 = res['arm_summaries']['cap-59']
    assert s59['schema_valid_rate'] == 1.0
    assert s59['prompt_tokens'] == 1000
    assert s59['cached_tokens'] == 800
    assert s59['cache_hit_share'] == 0.8
    assert s59['reported_cost_usd'] == '0'
    assert s59['unknown_cost_count'] == 0
    assert s59['above_hold_count'] == 0
    assert s59['headers_ms']['p50'] is not None and s59['headers_ms']['p95'] is not None
    assert s59['total_ms']['p50'] is not None and s59['total_ms']['p95'] is not None

    s30 = res['arm_summaries']['cap-30']
    assert s30['schema_valid_rate'] == 0.0
    assert s30['unknown_cost_count'] == 1
    assert s30['missing_usage_count'] == 1

    s20 = res['arm_summaries']['cap-20']
    assert s20['schema_valid_rate'] == 1.0
    assert s20['reported_cost_usd'] == '0.9'
    assert s20['above_hold_count'] == 1
    assert s20['unknown_cost_count'] == 0


def test_tool_call_validation_and_percentile_helpers():
    schemas = {tool['function']['name']: tool['function']['parameters'] for tool in _sample_tools()}
    ok, errs = validate_tool_calls([], schemas, require_tool_call=True)
    assert not ok and errs == ['no-tool-call']
    ok, errs = validate_tool_calls([{'name': 'unknown_tool', 'arguments': {}, 'parse_error': None}], schemas)
    assert not ok and 'unknown tool' in errs[0]
    ok, errs = validate_tool_calls(
        [{'name': 'computer_observe', 'arguments': None, 'parse_error': 'invalid-json: bad'}],
        schemas,
    )
    assert not ok and 'invalid-json' in errs[0]
    assert _percentile([10.0, 20.0, 30.0, 40.0], 0.5) == 25.0
    assert _percentile([10.0, 20.0, 30.0, 40.0], 0.95) == 38.5
    assert _percentile([], 0.5) is None
    assert tokens(chars('hello')) == 2


def test_broker_secret_isolation_and_revocation_on_errors(tmp_path: Path):
    canary = 'sk-canary-never-leak-99999'
    seen_headers: list[dict[str, str]] = []

    def auth_checking_responder(payload: dict, headers: dict[str, str], _path: str):
        seen_headers.append(dict(headers))
        return _sse_tool_call(
            'computer_observe',
            {'intent': 'check'},
            usage={'prompt_tokens': 100, 'completion_tokens': 10, 'total_tokens': 110, 'cost': 0},
            model=payload['model'],
        )

    upstream = StandInUpstream(responder=auth_checking_responder)
    origin = upstream.start()
    try:
        manifest_path = _build_memory_pair_manifest(tmp_path / 'live-case')
        # Point route at local loopback server via neutral provider_override (no external network).
        data = strict_loads(manifest_path.read_text(encoding='utf-8'))
        data['route']['model']['baseUrl'] = origin
        _write_json(manifest_path, data)

        provider = Provider(
            'synthetic-live',
            frozenset({'/chat/completions'}),
            'authorization',
            'max_completion_tokens',
            frozenset({'model', 'messages', 'tools', 'stream', 'stream_options', 'max_completion_tokens', 'service_tier'}),
            frozenset({'text', 'image_url', 'function'}),
            tool_refusal=lambda _t: None,
            estimate=lambda p, u: (u.get('prompt_tokens', 0) * p.input + u.get('completion_tokens', 0) * p.output) / Decimal(1_000_000),
            usage_cost=lambda r: Decimal(str(r['cost'])) if 'cost' in r else None,
        )
        price = Price(Decimal('0.1'), Decimal('0.2'), Decimal('0.1'), Decimal('0.01'))
        runtime_root = tmp_path / 'runtime'
        out_dir = tmp_path / 'live-out'
        res = run_replay(
            manifest_path,
            out_dir,
            dry_run=False,
            ceiling_usd='5',
            runtime_root=runtime_root,
            provider_override=(provider, price),
            credential_loader=lambda _name: canary,
        )
        assert res['revoked_on_exit'] is True
        assert res['completed_requests'] == 6
        assert all(hdr.get('authorization') == f'Bearer {canary}' for hdr in seen_headers)

        # Ensure the raw secret never landed in any output artifact or ledger file.
        for file_path in out_dir.rglob('*'):
            if file_path.is_file():
                assert canary not in file_path.read_text(encoding='utf-8')
        ledger_path = Ledger.path_for(runtime_root.resolve(), res['authorization_id'])
        assert Ledger(ledger_path).status()['revoked'] is True
        assert canary.encode('utf-8') not in ledger_path.read_bytes()

        # Run without --auth-id or --ceiling-usd refuses before reading credentials.
        cred_called = {'count': 0}

        def fail_if_called(_name: str) -> str:
            cred_called['count'] += 1
            return canary

        with pytest.raises(ReplayError, match='--auth-id or --ceiling-usd'):
            run_replay(manifest_path, tmp_path / 'no-auth-out', dry_run=False, credential_loader=fail_if_called)
        assert cred_called['count'] == 0

        # Already-revoked authorization refuses before reading credentials.
        with pytest.raises(ReplayError, match='is not active'):
            run_replay(
                manifest_path,
                tmp_path / 'revoked-auth-out',
                dry_run=False,
                auth_id=res['authorization_id'],
                runtime_root=runtime_root,
                credential_loader=fail_if_called,
            )
        assert cred_called['count'] == 0
    finally:
        upstream.stop()


def test_guaranteed_revocation_on_upstream_500_and_exception(tmp_path: Path):
    manifest_path = _build_memory_pair_manifest(tmp_path / 'case')

    # Simulated HTTP 500 failure from upstream.
    out_500 = tmp_path / 'out-500'
    res_500 = run_replay(
        manifest_path,
        out_500,
        dry_run=True,
        standin_responder=lambda _p, _h, _path: (500, {'Content-Type': 'application/json'}, b'{"error":"boom"}'),
    )
    assert res_500['revoked_on_exit'] is True
    assert [row['http_status'] for row in res_500['results'][:3]] == [500, 500, 500]
    assert [row['broker_refusal'] for row in res_500['results'][3:]] == ['rate-breaker-open'] * 3
    assert all(not row['schema_valid'] for row in res_500['results'])
    assert Ledger((out_500 / 'private' / 'dry-run-ledger.sqlite3').resolve()).status()['revoked'] is True

    # Simulated unexpected exception inside stand-in responder (client sees 500/transport or broker error);
    # also test direct exception during dispatch via bad credential loader in run mode.
    runtime_root = tmp_path / 'runtime'
    out_exc = tmp_path / 'out-exc'
    with pytest.raises(RuntimeError, match='credential-boom'):
        run_replay(
            manifest_path,
            out_exc,
            dry_run=False,
            ceiling_usd='5',
            runtime_root=runtime_root,
            credential_loader=lambda _name: (_ for _ in ()).throw(RuntimeError('credential-boom')),
        )
    auth_dirs = list((runtime_root / 'spend-authorizations').iterdir())
    assert len(auth_dirs) == 1
    assert Ledger((auth_dirs[0] / 'ledger.sqlite3').resolve()).status()['revoked'] is True


def test_cli_dry_run_both_modes_and_run_requires_budget(tmp_path: Path, capsys):
    mem_manifest = _build_memory_pair_manifest(tmp_path / 'mem')
    mem_out = tmp_path / 'mem-out'
    assert main(['dry-run', '--manifest', str(mem_manifest), '--out', str(mem_out), '--seed', '7']) == 0
    mem_stdout = strict_loads(capsys.readouterr().out)
    assert mem_stdout['ok'] is True
    assert mem_stdout['mode'] == 'memory-pair'
    assert (mem_out / 'blind' / 'packets.json').is_file()
    assert (mem_out / 'private' / 'blind-key.json').is_file()

    img_manifest, _, _ = _build_image_cap_manifest(tmp_path / 'img', caps=[59])
    img_out = tmp_path / 'img-out'
    assert main(['dry-run', '--manifest', str(img_manifest), '--out', str(img_out), '--caps', '59,30,20']) == 0
    img_stdout = strict_loads(capsys.readouterr().out)
    assert img_stdout['ok'] is True
    assert img_stdout['mode'] == 'image-cap'
    assert set(img_stdout['arm_summaries']) == {'cap-59', 'cap-30', 'cap-20'}

    # `run` without --auth-id or --ceiling-usd exits 1.
    assert main(['run', '--manifest', str(mem_manifest), '--out', str(tmp_path / 'run-fail')]) == 1
    err_json = strict_loads(capsys.readouterr().err)
    assert err_json['ok'] is False
    assert '--auth-id or --ceiling-usd' in err_json['error']
