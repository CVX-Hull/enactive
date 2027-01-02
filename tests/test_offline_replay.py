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
import time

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
    _build_request_payload,
    _decode_response,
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
    thinking_level_map: dict[str, str | None] | None = None,
) -> dict:
    model: dict = {
        'id': 'synthetic/offline-model',
        'name': 'Synthetic Offline Model',
        'provider': 'loopback-synthetic',
        'baseUrl': base_url,
        'cost': cost or {'input': 0.1, 'output': 0.2, 'cacheRead': 0.01, 'cacheWrite': 0.1},
        'contextWindow': 200_000,
        'maxTokens': max_tokens,
        'compat': {'maxTokensField': 'max_completion_tokens'},
    }
    if thinking_level_map is not None:
        model['thinkingLevelMap'] = thinking_level_map
    return {
        'model': model,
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
    status: int = 200,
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
    return status, {'Content-Type': 'text/event-stream'}, body


def _default_length_match(baseline: str = 'neutral_length_matched') -> dict:
    return {'baseline_arm': baseline, 'max_char_delta': 0, 'max_token_delta': 0}


def _build_memory_pair_manifest(
    tmp_path: Path,
    *,
    arms: list[str] | None = None,
    seed: int = 1750,
    blind_seed: int | None = None,
    length_match: dict | None = None,
    include_length_match: bool = True,
    extra_exposure: str = '',
    lineage_key: str | None = None,
    extra_forbidden_terms: list[str] | None = None,
    spoof_exposure_text: str | None = None,
    request_defaults: dict | None = None,
    include_shared_suffix: bool = False,
    suffix_extra: str = '',
) -> Path:
    tmp_path.mkdir(parents=True, exist_ok=True)
    arm_names = arms or ['memory', 'neutral_length_matched']
    rubric_path = tmp_path / 'rubric.md'
    rubric_path.write_text('Score decision quality without arm labels.\n', encoding='utf-8')
    rubric_sha = file_sha256(rubric_path)

    prefix_msg = {'role': 'system', 'content': 'Frozen shared system instruction.'}
    prefix_sha = _sha256_text(canonical([prefix_msg]))
    suffix_msg = {'role': 'user', 'content': 'Respond with a single tool call.'}
    suffix_sha = _sha256_text(canonical([suffix_msg]))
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
            if include_shared_suffix:
                end_text = suffix_msg['content'] + (suffix_extra if arm == 'memory' else '')
                msgs.append({'role': 'user', 'content': end_text})
            msg_path = tmp_path / 'fixtures' / f'm{idx}-{arm}.json'
            msg_sha = _write_json(msg_path, msgs)
            reported_exposure = spoof_exposure_text if (arm == 'memory' and spoof_exposure_text is not None) else text_val
            arm_specs[arm] = {
                'messages_path': f'fixtures/m{idx}-{arm}.json',
                'messages_sha256': msg_sha,
                'exposure_text': reported_exposure,
                'exposure_sha256': _sha256_text(reported_exposure),
            }
        moment_obj: dict = {
            'id': f'moment-{idx:02d}',
            'continuation_mode': 'standalone',
            'shared_prefix_len': 1,
            'shared_prefix_sha256': prefix_sha,
            'require_tool_call': True,
            'arms': arm_specs,
        }
        if include_shared_suffix:
            moment_obj['shared_suffix_len'] = 1
            moment_obj['shared_suffix_sha256'] = suffix_sha
        else:
            moment_obj['shared_suffix_len'] = 0
        moments.append(moment_obj)

    manifest: dict = {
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
    if blind_seed is not None:
        manifest['blind_seed'] = blind_seed
    if lineage_key is not None:
        manifest['lineage_key'] = lineage_key
    if extra_forbidden_terms is not None:
        manifest['blind_forbidden_terms'] = extra_forbidden_terms
    if request_defaults is not None:
        manifest['request_defaults'] = request_defaults
    if include_length_match:
        manifest['length_match'] = (
            length_match if length_match is not None else _default_length_match(arm_names[0])
        )
    manifest_path = tmp_path / 'manifest.json'
    _write_json(manifest_path, manifest)
    return manifest_path


def _build_59_image_messages() -> tuple[list[dict], list[dict], dict[str, bytes]]:
    """Build a 59-image conversation using host carrier messages and mixed image codecs."""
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
            raw_bytes = tiny_png
            mime = 'image/png'
        elif idx == 57:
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


def _build_image_cap_manifest(
    tmp_path: Path,
    caps: list[int] | None = None,
    *,
    wire_codec: str = 'lossless_webp',
    schedule: str = 'cap_major',
    cache_groups: list[str] | None = None,
    eviction_policy: str = 'host_block',
    context_image_block: int = 1,
    max_payload_bytes: int | None = None,
) -> tuple[Path, list[dict], dict[str, bytes]]:
    messages, metadata, canonical_pngs = _build_59_image_messages()
    msg_path = tmp_path / 'fixtures' / 'moment-59.json'
    msg_sha = _write_json(msg_path, messages)
    manifest: dict = {
        'schema': MANIFEST_SCHEMA,
        'mode': 'image-cap',
        'id': 'img-cap-fixture',
        'shared_session': False,
        'route': _synthetic_route(),
        'tools': _sample_tools(),
        'max_context_images': caps or [59, 30, 20],
        'eviction_policy': eviction_policy,
        'context_image_block': context_image_block,
        'schedule': schedule,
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
    if cache_groups is not None:
        manifest['cache_groups'] = cache_groups
    if max_payload_bytes is not None:
        manifest['max_payload_bytes'] = max_payload_bytes
    manifest_path = tmp_path / 'manifest.json'
    _write_json(manifest_path, manifest)
    return manifest_path, metadata, canonical_pngs


@pytest.mark.parametrize('schedule', ['cap_major', 'balanced'])
@pytest.mark.parametrize('shared', [False, True])
def test_image_cap_cold_continuations_share_affinity_only_when_enabled(tmp_path, schedule, shared):
    path, _, _ = _build_image_cap_manifest(tmp_path, caps=[59, 30], wire_codec='none',
                                           cache_groups=['cold', 'warm'], schedule=schedule)
    manifest = strict_loads(path.read_text())
    manifest['route']['model']['provider'] = 'openrouter'
    moment = manifest['moments'][0]
    manifest['moments'] = [dict(moment, id='s02-r380'), dict(moment, id='s02-r381')]
    manifest['shared_session'] = shared
    _write_json(path, manifest)

    affinities = []

    def respond(payload, headers, request_path):
        affinities.append(headers['x-session-id'])
        return StandInUpstream._default_responder(payload, headers, request_path)

    result = run_replay(path, tmp_path / 'out', dry_run=True, standin_responder=respond)
    rows = result['results']
    assert len(rows) == len(affinities) == 12  # 2 caps * (2 cold + 2 warm pairs * 2)
    assert all(row['http_status'] == 200 for row in rows)
    by_cold = {}
    by_warm = {}
    for row, affinity in zip(rows, affinities):
        if row['cache_group'] == 'cold':
            assert not row['is_primer']
            by_cold.setdefault(row['max_context_images'], []).append(affinity)
        else:
            by_warm.setdefault((row['max_context_images'], row['moment_id']), []).append(
                (row['is_primer'], affinity))
    # Cold requests share one affinity per cap iff shared_session is True, and never across caps.
    for cap, tokens in by_cold.items():
        assert len(tokens) == 2
        assert (tokens[0] == tokens[1]) is bool(shared)
    assert set(by_cold[59]).isdisjoint(set(by_cold[30]))
    # Warm primer + continuation always share their own isolated token, distinct from cold and other pairs.
    cold_tokens = set(by_cold[59]) | set(by_cold[30])
    warm_tokens = []
    for (cap, moment_id), pair in by_warm.items():
        assert [is_primer for is_primer, _ in pair] == [True, False]
        assert pair[0][1] == pair[1][1]
        assert pair[0][1] not in cold_tokens
        warm_tokens.append(pair[0][1])
    assert len(set(warm_tokens)) == 4


def test_image_cap_shared_session_requires_a_boolean(tmp_path):
    path, _, _ = _build_image_cap_manifest(tmp_path)
    manifest = strict_loads(path.read_text())
    _write_json(path, dict(manifest, shared_session=1))
    with pytest.raises(ReplayError, match='shared_session must be a boolean'):
        load_manifest(path)
    missing = {k: v for k, v in manifest.items() if k != 'shared_session'}
    _write_json(path, missing)
    with pytest.raises(ReplayError, match='shared_session must be a boolean'):
        load_manifest(path)
    _write_json(path, dict(manifest, schema='offline-replay-manifest/1'))
    with pytest.raises(ReplayError, match='unsupported manifest schema'):
        load_manifest(path)


def _synthetic_live_provider() -> tuple[Provider, Price]:
    provider = Provider(
        'synthetic-live',
        frozenset({'/chat/completions'}),
        'authorization',
        'max_completion_tokens',
        frozenset({'model', 'messages', 'tools', 'stream', 'stream_options', 'max_completion_tokens',
                   'service_tier', 'reasoning_effort'}),
        frozenset({'text', 'image_url', 'function'}),
        tool_refusal=lambda _t: None,
        estimate=lambda p, u: (
            u.get('prompt_tokens', 0) * p.input + u.get('completion_tokens', 0) * p.output
        ) / Decimal(1_000_000),
        usage_cost=lambda r: Decimal(str(r['cost'])) if 'cost' in r else None,
        fixed_fields={'plugins': [{'id': 'web', 'enabled': False}]},
    )
    price = Price(Decimal('0.1'), Decimal('0.2'), Decimal('0.1'), Decimal('0.01'))
    return provider, price


# --- Finding 1 & Finding 2 & Finding 3 ---

def test_auth_id_policy_binding_creation_flags_and_no_revoke_restrictions(tmp_path: Path):
    manifest_path = _build_memory_pair_manifest(
        tmp_path / 'case',
        lineage_key='lineage-alpha',
        request_defaults={'reasoning_effort': 'medium'},
    )
    loaded = load_manifest(manifest_path)
    runtime_root = tmp_path / 'runtime'
    other_path = Ledger.path_for(runtime_root.resolve(), 'wrong-policy')
    Ledger.create(
        'lineage-alpha',
        '5',
        '0',
        '2099-01-01T00:00:00Z',
        path=other_path,
        policy_sha256='f' * 64,
    )
    cred_calls = {'n': 0}

    def fail_cred(_name: str) -> str:
        cred_calls['n'] += 1
        raise AssertionError('credential_loader must not run')

    # Mismatched policy_sha256 rejected before credential lookup.
    with pytest.raises(ReplayError, match='policy_sha256'):
        run_replay(
            manifest_path,
            tmp_path / 'out-bad-policy',
            dry_run=False,
            auth_id='wrong-policy',
            runtime_root=runtime_root,
            provider_override=_synthetic_live_provider(),
            credential_loader=fail_cred,
        )
    assert cred_calls['n'] == 0

    # Matching policy_sha256 but mismatched lineage_key rejected before credential lookup.
    bad_lineage_path = Ledger.path_for(runtime_root.resolve(), 'wrong-lineage')
    Ledger.create(
        'lineage-beta',
        '5',
        '0',
        '2099-01-01T00:00:00Z',
        path=bad_lineage_path,
        policy_sha256=loaded['manifest_sha256'],
    )
    with pytest.raises(ReplayError, match='lineage_key'):
        run_replay(
            manifest_path,
            tmp_path / 'out-bad-lineage',
            dry_run=False,
            auth_id='wrong-lineage',
            runtime_root=runtime_root,
            provider_override=_synthetic_live_provider(),
            credential_loader=fail_cred,
        )
    assert cred_calls['n'] == 0

    # Creation-only flags rejected with --auth-id.
    good_path = Ledger.path_for(runtime_root.resolve(), 'good-auth')
    Ledger.create(
        'lineage-alpha',
        '5',
        '0',
        '2099-01-01T00:00:00Z',
        path=good_path,
        policy_sha256=loaded['manifest_sha256'],
    )
    for kwargs in (
        {'ceiling_usd': '1'},
        {'finish_reserve_usd': '0.5'},
        {'expires_minutes': 30},
    ):
        with pytest.raises(ReplayError, match='creation-only flags'):
            run_replay(
                manifest_path,
                tmp_path / f'out-flag-{next(iter(kwargs))}',
                dry_run=False,
                auth_id='good-auth',
                runtime_root=runtime_root,
                provider_override=_synthetic_live_provider(),
                credential_loader=fail_cred,
                **kwargs,
            )
    assert cred_calls['n'] == 0

    # Override flags (--caps, --seed) rejected with --auth-id.
    for kwargs in ({'caps_override': [20]}, {'seed_override': 99}):
        with pytest.raises(ReplayError, match='override flags'):
            run_replay(
                manifest_path,
                tmp_path / f'out-ovr-{next(iter(kwargs))}',
                dry_run=False,
                auth_id='good-auth',
                runtime_root=runtime_root,
                credential_loader=fail_cred,
                **kwargs,
            )
    assert cred_calls['n'] == 0

    # --no-revoke-on-exit forbidden in dry-run and when creating a new ledger.
    with pytest.raises(ReplayError, match='--no-revoke-on-exit is not allowed in dry-run'):
        run_replay(manifest_path, tmp_path / 'out-dry-norevoke', dry_run=True, revoke_on_exit=False)
    with pytest.raises(ReplayError, match='--no-revoke-on-exit requires a pre-existing bound --auth-id'):
        run_replay(
            manifest_path,
            tmp_path / 'out-new-norevoke',
            dry_run=False,
            ceiling_usd='5',
            runtime_root=runtime_root,
            revoke_on_exit=False,
            credential_loader=fail_cred,
        )

    # Allowed strictly on a bound pre-existing --auth-id, leaving the ledger active.
    upstream = StandInUpstream(
        responder=lambda p, _h, _path: _sse_tool_call(
            'computer_observe',
            {'intent': 'ok'},
            usage={'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15, 'cost': 0},
            model=p['model'],
        )
    )
    origin = upstream.start()
    try:
        # Update baseUrl on a fresh manifest bound to a new matching ledger to run against loopback.
        loopback_manifest = _build_memory_pair_manifest(
            tmp_path / 'loop-case',
            lineage_key='lineage-alpha',
            request_defaults={'reasoning_effort': 'medium'},
        )
        mdata = strict_loads(loopback_manifest.read_text(encoding='utf-8'))
        mdata['route']['model']['baseUrl'] = origin
        _write_json(loopback_manifest, mdata)
        loop_sha = load_manifest(loopback_manifest)['manifest_sha256']
        loop_ledger = Ledger.path_for(runtime_root.resolve(), 'bound-loop')
        Ledger.create(
            'lineage-alpha',
            '5',
            '0',
            '2099-01-01T00:00:00Z',
            path=loop_ledger,
            policy_sha256=loop_sha,
        )
        res_ok = run_replay(
            loopback_manifest,
            tmp_path / 'out-bound-ok',
            dry_run=False,
            auth_id='bound-loop',
            runtime_root=runtime_root,
            revoke_on_exit=False,
            provider_override=_synthetic_live_provider(),
            credential_loader=lambda _n: 'sk-canary-local-only',
        )
        assert res_ok['revoked_on_exit'] is False
        assert Ledger(loop_ledger).status()['revoked'] is False
    finally:
        upstream.stop()


def test_live_route_validation_rejects_unverified_provider_or_plain_http(tmp_path: Path):
    manifest_path = _build_memory_pair_manifest(tmp_path / 'case')
    cred_calls = {'n': 0}

    def fail_cred(_name: str) -> str:
        cred_calls['n'] += 1
        raise AssertionError('credential_loader must not run')

    # Arbitrary non-approved direct provider fallback with plain HTTP rejected in preflight
    # BEFORE creating ANY ledger or calling credential_loader.
    with pytest.raises(ReplayError, match='strict HTTPS upstream origin'):
        run_replay(
            manifest_path,
            tmp_path / 'out-http',
            dry_run=False,
            ceiling_usd='5',
            runtime_root=tmp_path / 'runtime-1',
            credential_loader=fail_cred,
        )
    assert cred_calls['n'] == 0
    assert not (tmp_path / 'runtime-1').exists()

    # HTTPS URL on an unverified direct provider still fails in preflight (no ledger created).
    mdata = strict_loads(manifest_path.read_text(encoding='utf-8'))
    mdata['route']['model']['baseUrl'] = 'https://example.invalid'
    _write_json(manifest_path, mdata)
    with pytest.raises(ReplayError, match='verified provider route with static prompt-bound price coverage'):
        run_replay(
            manifest_path,
            tmp_path / 'out-unverified',
            dry_run=False,
            ceiling_usd='5',
            runtime_root=tmp_path / 'runtime-2',
            credential_loader=fail_cred,
        )
    assert cred_calls['n'] == 0
    assert not (tmp_path / 'runtime-2').exists()


def test_keyboard_interrupt_revokes_created_ledger(tmp_path: Path):
    manifest_path = _build_memory_pair_manifest(
        tmp_path / 'case',
        request_defaults={'reasoning_effort': 'medium'},
    )
    runtime_root = tmp_path / 'runtime'

    def interrupt_cred(_name: str) -> str:
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        run_replay(
            manifest_path,
            tmp_path / 'out-int',
            dry_run=False,
            ceiling_usd='5',
            runtime_root=runtime_root,
            provider_override=_synthetic_live_provider(),
            credential_loader=interrupt_cred,
        )
    auth_dirs = list((runtime_root / 'state/spend-authorizations').iterdir())
    assert len(auth_dirs) == 1
    assert Ledger(auth_dirs[0] / 'ledger.sqlite3').status()['revoked'] is True


# --- Finding 4: Effort field never silently dropped ---

def test_reasoning_effort_fails_closed_or_maps_explicitly():
    provider_reasoning_only = Provider(
        'reasoning-only',
        frozenset({'/chat/completions'}),
        'authorization',
        'max_completion_tokens',
        frozenset({'model', 'messages', 'tools', 'stream', 'stream_options', 'max_completion_tokens', 'reasoning'}),
        frozenset({'text', 'image_url', 'function'}),
        tool_refusal=lambda _t: None,
        estimate=lambda _p, _u: Decimal(0),
    )
    route_cfg = _synthetic_route(thinking_level_map={'medium': 'medium', 'off': None})
    msgs = [{'role': 'user', 'content': 'hi'}]

    # Unsupported reasoning_effort must raise rather than silently disappearing.
    with pytest.raises(ReplayError, match='not supported by provider'):
        _build_request_payload(
            route_cfg,
            provider_reasoning_only,
            None,
            _sample_tools(),
            msgs,
            {'reasoning_effort': 'medium'},
            max_payload_bytes=1 << 20,
        )

    # Unmapped / null effort fails closed.
    with pytest.raises(ReplayError, match='not supported by route thinkingLevelMap'):
        _build_request_payload(
            route_cfg,
            provider_reasoning_only,
            None,
            _sample_tools(),
            msgs,
            {'effort': 'off'},
            max_payload_bytes=1 << 20,
        )

    # Supported effort maps explicitly to provider-native `reasoning` field.
    payload, _body, _sha, _pbytes, _psha = _build_request_payload(
        route_cfg,
        provider_reasoning_only,
        None,
        _sample_tools(),
        msgs,
        {'effort': 'medium'},
        max_payload_bytes=1 << 20,
    )
    assert payload['reasoning'] == {'effort': 'medium'}


# --- Finding 5 & Finding 7 & Finding 8 ---

def test_manifest_freeze_containment_and_single_read_verification(tmp_path: Path):
    case_dir = tmp_path / 'case'
    outside = tmp_path / 'outside.md'
    outside.write_text('external content', encoding='utf-8')
    outside_sha = file_sha256(outside)
    manifest_path = _build_memory_pair_manifest(case_dir)

    # Tampered rubric fails before dispatch.
    (case_dir / 'rubric.md').write_text('tampered rubric', encoding='utf-8')
    with pytest.raises(ReplayError, match='rubric.path SHA-256 mismatch'):
        run_replay(manifest_path, tmp_path / 'out-rubric', dry_run=True)
    (case_dir / 'rubric.md').write_text('Score decision quality without arm labels.\n', encoding='utf-8')

    # Tampered extra freeze artifact fails.
    (case_dir / 'prefix-note.txt').write_text('tampered', encoding='utf-8')
    with pytest.raises(ReplayError, match='freezes.prefix_note SHA-256 mismatch'):
        load_manifest(manifest_path)
    (case_dir / 'prefix-note.txt').write_text('frozen artifact', encoding='utf-8')

    # Tampered shared prefix fails.
    data = strict_loads(manifest_path.read_text(encoding='utf-8'))
    data['moments'][0]['shared_prefix_sha256'] = '0' * 64
    bad_prefix = case_dir / 'bad-prefix.json'
    _write_json(bad_prefix, data)
    with pytest.raises(ReplayError, match='shared prefix SHA-256 mismatch'):
        load_manifest(bad_prefix)

    # Relative AND absolute paths outside fixture root are BOTH rejected unless explicitly allowed.
    for raw_ref in ('../outside.md', str(outside.resolve())):
        data = strict_loads(manifest_path.read_text(encoding='utf-8'))
        data['rubric'] = {'path': raw_ref, 'sha256': outside_sha}
        bad_path = case_dir / 'bad-path.json'
        _write_json(bad_path, data)
        with pytest.raises(ReplayError, match='escapes allowed fixture roots'):
            load_manifest(bad_path)

    # Explicitly allowing the read-only input root permits the verified external file.
    loaded_ext = load_manifest(bad_path, allowed_roots=(tmp_path,))
    assert loaded_ext['rubric_sha256'] == outside_sha

    # Duplicate JSON keys rejected.
    dup = case_dir / 'dup.json'
    dup.write_text('{"schema":"offline-replay-manifest/2","schema":"offline-replay-manifest/2"}', encoding='utf-8')
    with pytest.raises(ReplayError, match='duplicate key'):
        load_manifest(dup)


def test_memory_pair_independent_blind_shuffle_leak_check_and_treatment_span_length_match(tmp_path: Path):
    arms = ['memory', 'neutral_length_matched', 'explicit_read']
    manifest_path = _build_memory_pair_manifest(
        tmp_path / 'case',
        arms=arms,
        seed=4242,
        blind_seed=777,
        length_match={'baseline_arm': 'neutral_length_matched', 'max_char_delta': 0, 'max_token_delta': 0},
        extra_forbidden_terms=['secret-marker-xyz'],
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

    # Deterministic blind order for same (seed, blind_seed).
    key_a = strict_loads((out_a / 'private' / 'blind-key.json').read_text(encoding='utf-8'))
    key_b = strict_loads((out_b / 'private' / 'blind-key.json').read_text(encoding='utf-8'))
    assert key_a['schema'] == BLIND_KEY_SCHEMA
    assert key_a['mapping'] == key_b['mapping']

    # Independent blind_seed changes blind presentation order WITHOUT changing dispatch order.
    out_c = tmp_path / 'out-c'
    run_replay(manifest_path, out_c, dry_run=True)
    mdata = strict_loads(manifest_path.read_text(encoding='utf-8'))
    mdata['blind_seed'] = 888
    alt_manifest = tmp_path / 'case' / 'manifest-alt-blind.json'
    _write_json(alt_manifest, mdata)
    out_d = tmp_path / 'out-d'
    res_d = run_replay(alt_manifest, out_d, dry_run=True)
    key_d = strict_loads((out_d / 'private' / 'blind-key.json').read_text(encoding='utf-8'))
    assert [(r['moment_id'], r['arm']) for r in res_a['results']] == [
        (r['moment_id'], r['arm']) for r in res_d['results']
    ]
    assert {p: [v['arm'] for v in m.values()] for p, m in key_a['mapping'].items()} != {
        p: [v['arm'] for v in m.values()] for p, m in key_d['mapping'].items()
    }

    # Strict blind/packets.json allowlist: no prompt_note, rubric, manifest_id, moment_id, or measurements.
    assert [p.name for p in (out_a / 'blind').iterdir()] == ['packets.json']
    blind_text = (out_a / 'blind' / 'packets.json').read_text(encoding='utf-8')
    blind_data = strict_loads(blind_text)
    assert blind_data['schema'] == BLIND_PACKET_SCHEMA
    assert set(blind_data) == {'schema', 'packets'}
    for packet in blind_data['packets']:
        assert set(packet) == {'pair_id', 'items'}
        labels = [item['label'] for item in packet['items']]
        assert labels == [f'{packet["pair_id"]}-A', f'{packet["pair_id"]}-B', f'{packet["pair_id"]}-C']
        for item in packet['items']:
            assert set(item) == {'label', 'tool_calls', 'text_parts', 'schema_valid'}
    for forbidden in (*arms, 'moment-01', 'mem-pair-fixture', 'rubric', 'prompt_note', 'reported_cost', 'ttft_ms'):
        assert forbidden not in blind_text

    # Automated post-serialization leak check rejects forbidden term appearing in model output.
    with pytest.raises(ReplayError, match='blind packet leak check failed'):
        run_replay(
            manifest_path,
            tmp_path / 'out-leak',
            dry_run=True,
            standin_responder=lambda p, _h, _path: _sse_tool_call(
                'computer_observe',
                {'intent': 'contains secret-marker-xyz'},
                usage={'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15, 'cost': 0},
                model=p['model'],
            ),
        )
    assert not (tmp_path / 'out-leak' / 'blind' / 'packets.json').exists()

    # Missing length_match policy rejected for memory-pair.
    no_lm = _build_memory_pair_manifest(tmp_path / 'no-lm', include_length_match=False)
    with pytest.raises(ReplayError, match='non-empty length_match'):
        load_manifest(no_lm)

    # Spoofed exposure_text that does not match actual dispatched treatment span is rejected.
    spoof_lm = _build_memory_pair_manifest(
        tmp_path / 'spoof-lm',
        arms=['memory', 'neutral_length_matched'],
        extra_exposure=' extra unmatched padding',
        spoof_exposure_text='Brief context block B.',
    )
    with pytest.raises(ReplayError, match='does not appear in dispatched treatment span'):
        load_manifest(spoof_lm)

    # Actual treatment span mismatch rejected even with valid exposure_text.
    bad_lm = _build_memory_pair_manifest(
        tmp_path / 'mismatch-lm',
        arms=['memory', 'neutral_length_matched'],
        length_match={'baseline_arm': 'neutral_length_matched', 'max_char_delta': 4},
        extra_exposure=' extra unmatched padding text',
    )
    with pytest.raises(ReplayError, match='length-match check failed'):
        run_replay(bad_lm, tmp_path / 'out-mismatch', dry_run=True)


def test_memory_pair_does_not_write_blind_packet_when_stopped_early(tmp_path: Path):
    manifest_path = _build_memory_pair_manifest(tmp_path / 'case', arms=['memory', 'neutral_length_matched'])
    out_dir = tmp_path / 'out'
    res = run_replay(manifest_path, out_dir, dry_run=True, ceiling_usd='0.0001')
    assert res['stopped_reason'] == 'broker-refusal:envelope-exhausted'
    assert res['revoked_on_exit'] is True
    assert not (out_dir / 'blind' / 'packets.json').exists()
    assert (out_dir / 'private' / 'results.json').is_file()


# --- Finding 6 & Finding 9 ---

def test_carrier_attribution_in_place_marker_and_block_protection():
    png_a = _make_compressible_png(11)
    png_b = _make_compressible_png(12)
    b64_a = base64.b64encode(png_a).decode('ascii')
    b64_b = base64.b64encode(png_b).decode('ascii')
    sha_a = _sha256_bytes(png_a)
    sha_b = _sha256_bytes(png_b)

    # Ambiguous multi-tool carrier without image_metadata MUST fail closed.
    ambiguous = [
        {
            'role': 'assistant',
            'content': None,
            'tool_calls': [
                {'id': 't1', 'type': 'function', 'function': {'name': 'computer_observe', 'arguments': '{"intent":"a"}'}},
                {'id': 't2', 'type': 'function', 'function': {'name': 'computer_observe', 'arguments': '{"intent":"b"}'}},
            ],
        },
        {'role': 'tool', 'tool_call_id': 't1', 'content': 'result 1'},
        {'role': 'tool', 'tool_call_id': 't2', 'content': 'result 2'},
        {
            'role': 'user',
            'content': [
                {'type': 'text', 'text': CARRIER_TEXT},
                {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{b64_a}'}},
                {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{b64_b}'}},
            ],
        },
    ]
    with pytest.raises(ReplayError, match='explicit image_metadata is required'):
        project_messages_for_image_cap(ambiguous, 1)

    # In-place marker replacement when tool message carries `image_reference` list content.
    with_refs = [
        {
            'role': 'assistant',
            'content': None,
            'tool_calls': [{'id': 't1', 'type': 'function', 'function': {'name': 'computer_observe', 'arguments': '{"intent":"a"}'}}],
        },
        {
            'role': 'tool',
            'tool_call_id': 't1',
            'content': [
                {'type': 'text', 'text': 'before'},
                {'type': 'image_reference', 'image_index': 0},
                {'type': 'text', 'text': 'after'},
            ],
        },
        {
            'role': 'user',
            'content': [
                {'type': 'text', 'text': CARRIER_TEXT},
                {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{b64_a}'}},
            ],
        },
        {
            'role': 'assistant',
            'content': None,
            'tool_calls': [{'id': 't2', 'type': 'function', 'function': {'name': 'computer_observe', 'arguments': '{"intent":"b"}'}}],
        },
        {'role': 'tool', 'tool_call_id': 't2', 'content': '{"source_id":"s2"}'},
        {
            'role': 'user',
            'content': [
                {'type': 'text', 'text': CARRIER_TEXT},
                {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{b64_b}'}},
            ],
        },
    ]
    meta = [
        {'tool_call_id': 't1', 'image_index': 0, 'source_id': 's1', 'canonical_sha256': sha_a},
        {'tool_call_id': 't2', 'image_index': 0, 'source_id': 's2', 'canonical_sha256': sha_b},
    ]
    projected, stats = project_messages_for_image_cap(with_refs, 1, image_metadata=meta, eviction_policy='host_block')
    expected_marker = marker({'tool_call_id': 't1', 'image_index': 0, 'source_id': 's1', 'sha256': sha_a})
    assert projected[1]['content'] == [
        {'type': 'text', 'text': 'before'},
        {'type': 'text', 'text': expected_marker},
        {'type': 'text', 'text': 'after'},
    ]
    assert stats['protected_images'] == 1
    assert stats['sent_images'] == 1

    # Latest protected batch exceeding cap fails closed under host_block.
    two_in_latest = [
        {
            'role': 'assistant',
            'content': None,
            'tool_calls': [{'id': 't1', 'type': 'function', 'function': {'name': 'computer_observe', 'arguments': '{"intent":"a"}'}}],
        },
        {'role': 'tool', 'tool_call_id': 't1', 'content': 'pair'},
        {
            'role': 'user',
            'content': [
                {'type': 'text', 'text': CARRIER_TEXT},
                {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{b64_a}'}},
                {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{b64_b}'}},
            ],
        },
    ]
    with pytest.raises(ReplayError, match='protected latest tool batch has 2 images, exceeding cap 1'):
        project_messages_for_image_cap(two_in_latest, 1, eviction_policy='host_block')


def test_image_cap_omission_markers_webp_mix_byte_limit_and_post_broker_digests(tmp_path: Path):
    manifest_path, metadata, canonical_pngs = _build_image_cap_manifest(
        tmp_path / 'case',
        caps=[59, 30, 20],
        schedule='cap_major',
        cache_groups=['cold'],
    )
    messages = strict_loads((tmp_path / 'case' / 'fixtures' / 'moment-59.json').read_text(encoding='utf-8'))

    projected_20, stats_20 = project_messages_for_image_cap(
        messages, 20, image_metadata=metadata, wire_codec='lossless_webp', eviction_policy='host_block',
    )
    assert stats_20['sent_images'] == 20
    assert stats_20['omitted_images'] == 39
    assert stats_20['webp_images'] == 19
    assert stats_20['png_images'] == 1
    assert stats_20['transcoded_webp_images'] == 18
    assert stats_20['markers'] == [
        marker({
            'tool_call_id': meta['tool_call_id'],
            'image_index': meta['image_index'],
            'source_id': meta['source_id'],
            'sha256': meta['canonical_sha256'],
        })
        for meta in metadata[:39]
    ]
    first_retained_carrier = next(
        msg for msg in projected_20
        if msg.get('role') == 'user' and isinstance(msg.get('content'), list)
        and msg['content'] and msg['content'][0].get('text') == CARRIER_TEXT
    )
    webp_bytes = base64.b64decode(first_retained_carrier['content'][1]['image_url']['url'].split(',', 1)[1])
    with Image.open(BytesIO(webp_bytes)) as dec, Image.open(BytesIO(canonical_pngs['call-039'])) as orig:
        assert dec.convert('RGBA').tobytes() == orig.convert('RGBA').tobytes()

    # Enforce max_payload_bytes before dispatch.
    tiny_cap_manifest, _, _ = _build_image_cap_manifest(
        tmp_path / 'tiny-bytes',
        caps=[20],
        schedule='cap_major',
        cache_groups=['cold'],
        max_payload_bytes=512,
    )
    with pytest.raises(ReplayError, match='exceeds max_payload_bytes'):
        run_replay(tiny_cap_manifest, tmp_path / 'out-tiny-bytes', dry_run=True)

    # Full run across [59, 30, 20]:
    # - cap-59: valid, cost=0, cached 800/1000
    # - cap-30: missing intent (schema invalid), missing cost (unknown_cost_count=1)
    # - cap-20: valid, cost=0.9 (above_hold -> mid-sweep stop!)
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
    assert res['stopped_reason'] is not None and res['stopped_reason'].startswith('above-hold:')
    by_arm = {row['arm']: row for row in res['results']}
    assert by_arm['cap-59']['post_broker_wire_sha256'] == by_arm['cap-59']['expected_post_broker_wire_sha256']
    assert by_arm['cap-59']['post_broker_payload_bytes'] == by_arm['cap-59']['expected_post_broker_payload_bytes']
    assert by_arm['cap-59']['payload_bytes'] > by_arm['cap-30']['payload_bytes'] > by_arm['cap-20']['payload_bytes']
    assert by_arm['cap-30']['schema_valid'] is False
    assert any('intent' in err for err in by_arm['cap-30']['schema_errors'])
    assert by_arm['cap-30']['hold_state'] == 'missing_usage'
    assert by_arm['cap-20']['above_hold'] is True
    assert res['arm_summaries']['cap-59']['cache_hit_share'] == 0.8
    assert res['arm_summaries']['cap-59']['ttft_ms']['p50'] is not None
    assert res['arm_summaries']['cap-30']['unknown_cost_count'] == 1
    assert res['arm_summaries']['cap-20']['above_hold_count'] == 1


# --- Finding 10: Empty args & offline $ref blocking through SSE decoder ---

def test_empty_args_malformed_sse_and_offline_ref_blocking():
    provider, _price = _synthetic_live_provider()
    schemas = {tool['function']['name']: tool['function']['parameters'] for tool in _sample_tools()}

    # Empty string tool arguments decoded through real SSE decoder MUST fail (not become {}).
    _st, hdrs, empty_sse = _sse_tool_call('computer_observe', '')
    decoded_empty = _decode_response(hdrs['Content-Type'], empty_sse, provider)
    assert decoded_empty['tool_calls'][0]['parse_error'] == 'empty-arguments-string'
    ok, errs = validate_tool_calls(decoded_empty['tool_calls'], schemas)
    assert not ok and 'empty-arguments-string' in errs[0]

    # Malformed JSON decoded through real SSE decoder MUST fail.
    _st, hdrs, bad_sse = _sse_tool_call('computer_observe', '{not-json')
    decoded_bad = _decode_response(hdrs['Content-Type'], bad_sse, provider)
    assert decoded_bad['tool_calls'][0]['parse_error'].startswith('invalid-json')
    ok, errs = validate_tool_calls(decoded_bad['tool_calls'], schemas)
    assert not ok and 'invalid-json' in errs[0]

    # External $ref MUST be blocked offline (never triggers network retrieval).
    ref_schemas = {'ext_tool': {'$ref': 'https://example.invalid/schema.json'}}
    ok, errs = validate_tool_calls(
        [{'name': 'ext_tool', 'arguments': {'intent': 'hi'}, 'parse_error': None}],
        ref_schemas,
    )
    assert not ok and 'unresolvable offline $ref' in errs[0]

    assert _percentile([10.0, 20.0, 30.0, 40.0], 0.5) == 25.0
    assert _percentile([10.0, 20.0, 30.0, 40.0], 0.95) == 38.5
    assert _percentile([], 0.5) is None
    assert tokens(chars('hello')) == 2


# --- Finding 11: True streaming TTFT & balanced cold/warm schedule ---

def test_incremental_sse_ttft_separation_and_balanced_schedule(tmp_path: Path):
    manifest_path = _build_memory_pair_manifest(tmp_path / 'mem')
    # Keep only 1 moment & 2 arms so test runs fast.
    mdata = strict_loads(manifest_path.read_text(encoding='utf-8'))
    mdata['moments'] = mdata['moments'][:1]
    _write_json(manifest_path, mdata)

    def streaming_responder(payload: dict, _headers: dict[str, str], _path: str):
        def write_stream(wfile):
            role_only = {
                'id': 'stream-1',
                'model': payload['model'],
                'choices': [{'index': 0, 'delta': {'role': 'assistant'}, 'finish_reason': None}],
            }
            wfile.write(f'data: {json.dumps(role_only)}\n\n'.encode('utf-8'))
            wfile.flush()
            time.sleep(0.08)
            first_delta = {
                'id': 'stream-1',
                'model': payload['model'],
                'choices': [{
                    'index': 0,
                    'delta': {
                        'tool_calls': [{
                            'index': 0,
                            'id': 'call_s1',
                            'type': 'function',
                            'function': {'name': 'computer_observe', 'arguments': '{"intent":"stream"}'},
                        }],
                    },
                    'finish_reason': None,
                }],
            }
            wfile.write(f'data: {json.dumps(first_delta)}\n\n'.encode('utf-8'))
            wfile.flush()
            time.sleep(0.08)
            final_chunk = {
                'id': 'stream-1',
                'model': payload['model'],
                'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls'}],
                'usage': {'prompt_tokens': 50, 'completion_tokens': 5, 'total_tokens': 55, 'cost': 0},
            }
            wfile.write((f'data: {json.dumps(final_chunk)}\n\ndata: [DONE]\n\n').encode('utf-8'))
            wfile.flush()

        return 200, {'Content-Type': 'text/event-stream'}, write_stream

    res = run_replay(manifest_path, tmp_path / 'out-stream', dry_run=True, standin_responder=streaming_responder)
    row = res['results'][0]
    assert row['headers_ms'] is not None and row['ttft_ms'] is not None and row['total_ms'] is not None
    # Note: SpendBroker holds HTTP 200 headers until the first semantic progress delta,
    # so through SpendBroker headers_ms ~= ttft_ms, while total_ms is clearly after ttft_ms.
    assert row['total_ms'] - row['ttft_ms'] >= 50.0

    # Direct client test against a streaming loopback endpoint proves headers_ms << ttft_ms << total_ms.
    from tools.offline_replay import _send_via_broker
    import secrets
    direct_srv = StandInUpstream(responder=streaming_responder)
    direct_origin = direct_srv.start()
    try:
        cap_url = f'{direct_origin}/cap/{secrets.token_hex(32)}'
        direct = _send_via_broker(
            cap_url,
            '/chat/completions',
            b'{"model":"synthetic/offline-model"}',
            actor_id='actor-1',
            request_id='direct-stream-1',
            timeout_seconds=10.0,
        )
        assert direct['ttft_ms'] - direct['headers_ms'] >= 50.0
        assert direct['total_ms'] - direct['ttft_ms'] >= 50.0
    finally:
        direct_srv.stop()

    # Balanced cold/warm schedule rotates cap order across moments, interleaves cold/warm,
    # emits paired warm primers sharing the exact session ID, and excludes primers from measured stats.
    img_manifest, _, _ = _build_image_cap_manifest(
        tmp_path / 'bal',
        caps=[59, 30, 20],
        schedule='balanced',
        cache_groups=['cold', 'warm'],
    )
    idata = strict_loads(img_manifest.read_text(encoding='utf-8'))
    m2 = dict(idata['moments'][0], id='m59-b')
    idata['moments'].append(m2)
    _write_json(img_manifest, idata)
    bal_res = run_replay(img_manifest, tmp_path / 'out-bal', dry_run=True, ceiling_usd='20')
    assert bal_res['schedule'] == 'balanced'
    assert bal_res['cache_groups'] == ['cold', 'warm']
    cold_rows = [r for r in bal_res['results'] if r['cache_group'] == 'cold']
    warm_primers = [r for r in bal_res['results'] if r['cache_group'] == 'warm' and r['is_primer']]
    warm_meas = [r for r in bal_res['results'] if r['cache_group'] == 'warm' and not r['is_primer']]
    assert len(cold_rows) == 6 and len(warm_primers) == 6 and len(warm_meas) == 6
    assert bal_res['primer_requests'] == 6 and bal_res['measured_requests'] == 12
    # Interleaved: NOT all cold before all warm!
    first_groups = [r['cache_group'] for r in bal_res['results'][:6]]
    assert 'cold' in first_groups and 'warm' in first_groups
    # Every warm primer immediately precedes its measured follow-up on the exact same session.
    for i, row in enumerate(bal_res['results']):
        if row['is_primer']:
            nxt = bal_res['results'][i + 1]
            assert not nxt['is_primer'] and nxt['cache_group'] == 'warm'
            assert nxt['moment_id'] == row['moment_id'] and nxt['arm'] == row['arm']
            assert nxt['session'] == row['session']
    # Cold and warm sessions stay distinct; measured arm summary excludes primers.
    assert {r['session'] for r in cold_rows}.isdisjoint({r['session'] for r in warm_meas})
    assert bal_res['arm_summaries']['cap-59']['requests'] == 4
    assert bal_res['arm_summaries']['cap-59']['primer_requests'] == 2
    assert set(bal_res['arm_summaries']['cap-59']['by_cache_group']) == {'cold', 'warm'}


# --- Finding 12: Non-200 charges, above_hold mid-sweep stop, IncompleteRead receipt ---

def test_non200_charge_above_hold_stop_and_incomplete_read_receipt(tmp_path: Path):
    manifest_path = _build_memory_pair_manifest(tmp_path / 'case')

    # Non-200 error response carrying usage.cost (within hold) still records reported_cost_usd
    # and trips the broker rate breaker after 3 HTTP 500s.
    def error_with_cost(_p: dict, _h: dict[str, str], _path: str):
        body = json.dumps({
            'error': {'code': 500, 'message': 'server-error'},
            'usage': {'prompt_tokens': 100, 'completion_tokens': 0, 'total_tokens': 100, 'cost': 0.0001},
        }).encode('utf-8')
        return 500, {'Content-Type': 'application/json'}, body

    res_err = run_replay(manifest_path, tmp_path / 'out-err-cost', dry_run=True, standin_responder=error_with_cost)
    first = res_err['results'][0]
    assert first['http_status'] == 500
    assert first['reported_cost_usd'] == '0.0001'
    assert first['hold_state'] == 'settled'
    assert first['settled_usd'] == '0.0001'
    assert [r['http_status'] for r in res_err['results'][:3]] == [500, 500, 500]
    assert [r['broker_refusal'] for r in res_err['results'][3:]] == ['rate-breaker-open'] * 3

    # above_hold stops sweep immediately on the first breaching request.
    calls = {'n': 0}

    def above_hold_responder(payload: dict, _h: dict[str, str], _path: str):
        calls['n'] += 1
        return _sse_tool_call(
            'computer_observe',
            {'intent': 'expensive'},
            usage={'prompt_tokens': 100, 'completion_tokens': 10, 'total_tokens': 110, 'cost': 5.0},
            model=payload['model'],
        )

    res_above = run_replay(
        manifest_path,
        tmp_path / 'out-above',
        dry_run=True,
        ceiling_usd='20',
        standin_responder=above_hold_responder,
    )
    assert calls['n'] == 1
    assert res_above['completed_requests'] == 1
    assert res_above['results'][0]['above_hold'] is True
    assert res_above['stopped_reason'] is not None and res_above['stopped_reason'].startswith('above-hold:')

    # Truncated response asserts BOTH partial text captured AND explicit IncompleteRead error.
    def truncated_responder(payload: dict, _h: dict[str, str], _path: str):
        def write_partial(wfile):
            first = {
                'id': 'trunc-1',
                'model': payload['model'],
                'choices': [{'index': 0, 'delta': {'content': 'partial text'}, 'finish_reason': None}],
            }
            wfile.write(f'data: {json.dumps(first)}\n\n'.encode('utf-8'))
            wfile.flush()

        return 200, {'Content-Type': 'text/event-stream', 'Content-Length': '99999'}, write_partial

    res_trunc = run_replay(
        manifest_path,
        tmp_path / 'out-trunc',
        dry_run=True,
        standin_responder=truncated_responder,
    )
    assert res_trunc['revoked_on_exit'] is True
    first_trunc = res_trunc['results'][0]
    assert first_trunc['text_parts'] == ['partial text']
    assert first_trunc['transport_error'] == 'IncompleteRead'


def test_broker_secret_isolation_and_cli_smoke(tmp_path: Path, capsys):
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
        manifest_path = _build_memory_pair_manifest(
            tmp_path / 'live-case',
            request_defaults={'reasoning_effort': 'medium'},
        )
        data = strict_loads(manifest_path.read_text(encoding='utf-8'))
        data['route']['model']['baseUrl'] = origin
        _write_json(manifest_path, data)
        runtime_root = tmp_path / 'runtime'
        out_dir = tmp_path / 'live-out'
        res = run_replay(
            manifest_path,
            out_dir,
            dry_run=False,
            ceiling_usd='5',
            runtime_root=runtime_root,
            provider_override=_synthetic_live_provider(),
            credential_loader=lambda _name: canary,
        )
        assert res['revoked_on_exit'] is True
        assert all(hdr.get('authorization') == f'Bearer {canary}' for hdr in seen_headers)
        for file_path in out_dir.rglob('*'):
            if file_path.is_file():
                assert canary not in file_path.read_text(encoding='utf-8')
        ledger_path = Ledger.path_for(runtime_root.resolve(), res['authorization_id'])
        assert Ledger(ledger_path).status()['revoked'] is True
        assert canary.encode('utf-8') not in ledger_path.read_bytes()
    finally:
        upstream.stop()

    mem_manifest = _build_memory_pair_manifest(tmp_path / 'mem')
    assert main(['dry-run', '--manifest', str(mem_manifest), '--out', str(tmp_path / 'mem-out'), '--seed', '7']) == 0
    assert strict_loads(capsys.readouterr().out)['mode'] == 'memory-pair'

    img_manifest, _, _ = _build_image_cap_manifest(
        tmp_path / 'img',
        caps=[59],
        schedule='cap_major',
        cache_groups=['cold'],
    )
    assert main(['dry-run', '--manifest', str(img_manifest), '--out', str(tmp_path / 'img-out'), '--caps', '59,30,20']) == 0
    assert set(strict_loads(capsys.readouterr().out)['arm_summaries']) == {'cap-59', 'cap-30', 'cap-20'}

    assert main(['run', '--manifest', str(mem_manifest), '--out', str(tmp_path / 'run-fail')]) == 1
    assert '--auth-id or --ceiling-usd' in strict_loads(capsys.readouterr().err)['error']


# --- R2 Regression Suite ---

def test_r2_pinned_routing_contract_validation():
    from tools.offline_replay import _validate_pinned_routing

    base_route = _synthetic_route()
    good = {'only': ['backend-a'], 'order': ['backend-a'], 'allow_fallbacks': False, 'require_parameters': True}
    _validate_pinned_routing(base_route, good)

    for bad_routing, pattern in (
        ({**good, 'allow_fallbacks': True}, 'allow_fallbacks=false'),
        ({**good, 'require_parameters': False}, 'require_parameters=true'),
        ({**good, 'order': ['backend-b']}, 'order must exactly match'),
        ({**good, 'extra': 1}, 'exact keys'),
    ):
        with pytest.raises(ReplayError, match=pattern):
            _validate_pinned_routing(base_route, bad_routing)

    with pytest.raises(ReplayError, match='endpoint_costs=null'):
        _validate_pinned_routing({**base_route, 'endpoint_costs': {'backend-a': base_route['model']['cost']}}, good)

    dual = {'only': ['backend-a', 'backend-b'], 'order': ['backend-a', 'backend-b'],
            'allow_fallbacks': False, 'require_parameters': True}
    dual_route = _synthetic_route(cost={'input': 0.2, 'output': 0.4, 'cacheRead': 0.02, 'cacheWrite': 0.2})
    dual_route['endpoint_costs'] = {
        'backend-a': {'input': 0.1, 'output': 0.2, 'cacheRead': 0.01, 'cacheWrite': 0.1},
        'backend-b': {'input': 0.2, 'output': 0.4, 'cacheRead': 0.02, 'cacheWrite': 0.2},
    }
    _validate_pinned_routing(dual_route, dual)
    bad_dual_route = {**dual_route, 'model': {**dual_route['model'], 'cost': {'input': 0.1, 'output': 0.4, 'cacheRead': 0.02, 'cacheWrite': 0.2}}}
    with pytest.raises(ReplayError, match='must equal max'):
        _validate_pinned_routing(bad_dual_route, dual)


def test_r2_non_terminal_hold_stops_before_next_dispatch(tmp_path: Path, monkeypatch):
    import tools.offline_replay as mod

    manifest_path = _build_memory_pair_manifest(tmp_path / 'case')
    calls = {'n': 0}

    def counting_responder(payload: dict, _h: dict[str, str], _path: str):
        calls['n'] += 1
        return _sse_tool_call(
            'computer_observe',
            {'intent': 'step'},
            usage={'prompt_tokens': 50, 'completion_tokens': 5, 'total_tokens': 55, 'cost': 0},
            model=payload['model'],
        )

    def stuck_dispatched(_ledger, _session, _request_id, **_kwargs):
        return {
            'hold_id': 'stuck-1',
            'hold_state': 'dispatched',
            'hold_usd': '0.01',
            'settled_usd': '0',
            'above_hold': False,
        }

    monkeypatch.setattr(mod, '_reconcile_hold', stuck_dispatched)
    res = run_replay(manifest_path, tmp_path / 'out-stuck', dry_run=True, standin_responder=counting_responder)
    assert calls['n'] == 1
    assert res['completed_requests'] == 1
    assert res['stopped_reason'] is not None and res['stopped_reason'].startswith('non-terminal-hold:')


def test_r2_live_requires_explicit_effort_and_rejects_conflicts(tmp_path: Path):
    manifest_path = _build_memory_pair_manifest(tmp_path / 'case')
    with pytest.raises(ReplayError, match='explicit reasoning effort is required'):
        run_replay(
            manifest_path,
            tmp_path / 'out-no-effort',
            dry_run=False,
            ceiling_usd='5',
            runtime_root=tmp_path / 'rt',
            provider_override=_synthetic_live_provider(),
            credential_loader=lambda _n: (_ for _ in ()).throw(AssertionError('must not read credential')),
        )
    assert not (tmp_path / 'rt').exists()

    conflict_manifest = _build_memory_pair_manifest(
        tmp_path / 'conflict',
        request_defaults={'effort': 'medium', 'reasoning': {'effort': 'low'}},
    )
    with pytest.raises(ReplayError, match='conflicting reasoning fields'):
        run_replay(conflict_manifest, tmp_path / 'out-conflict', dry_run=True)


def test_r2_unicode_arm_name_leak_scan_blocks_escaped_json(tmp_path: Path):
    manifest_path = _build_memory_pair_manifest(
        tmp_path / 'unicode-case',
        arms=['mémory', 'neutral_length_matched'],
        length_match={'baseline_arm': 'neutral_length_matched', 'max_char_delta': 0},
    )
    for leaked in ('mémory', 'MÉMORY', 'me\u0301mory'):
        with pytest.raises(ReplayError, match='blind packet leak check failed'):
            run_replay(
                manifest_path,
                tmp_path / f'out-{_sha256_text(leaked)[:8]}',
                dry_run=True,
                standin_responder=lambda p, _h, _path, txt=leaked: _sse_tool_call(
                    'computer_observe',
                    {'intent': f'recall {txt}'},
                    usage={'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15, 'cost': 0},
                    model=p['model'],
                ),
            )


def test_r2_multi_result_carrier_requires_digest_and_marker_passes_broker(tmp_path: Path):
    png_a = _make_compressible_png(21)
    png_b = _make_compressible_png(22)
    b64_a = base64.b64encode(png_a).decode('ascii')
    b64_b = base64.b64encode(png_b).decode('ascii')
    sha_a = _sha256_bytes(png_a)
    sha_b = _sha256_bytes(png_b)

    multi_messages = [
        {
            'role': 'assistant',
            'content': None,
            'tool_calls': [
                {'id': 't1', 'type': 'function', 'function': {'name': 'computer_observe', 'arguments': '{"intent":"a"}'}},
                {'id': 't2', 'type': 'function', 'function': {'name': 'computer_observe', 'arguments': '{"intent":"b"}'}},
            ],
        },
        {'role': 'tool', 'tool_call_id': 't1', 'content': [{'type': 'image_reference', 'image_index': 0}]},
        {'role': 'tool', 'tool_call_id': 't2', 'content': 'frame 2'},
        {
            'role': 'user',
            'content': [
                {'type': 'text', 'text': CARRIER_TEXT},
                {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{b64_a}'}},
                {'type': 'image_url', 'image_url': {'url': f'data:image/png;base64,{b64_b}'}},
            ],
        },
    ]
    # Missing canonical_sha256 on multi-result carrier metadata fails closed.
    with pytest.raises(ReplayError, match='requires explicit canonical_sha256'):
        project_messages_for_image_cap(
            multi_messages,
            1,
            image_metadata=[
                {'tool_call_id': 't1', 'image_index': 0, 'source_id': 's1'},
                {'tool_call_id': 't2', 'image_index': 0, 'source_id': 's2'},
            ],
            eviction_policy='newest_first',
        )

    # With digests, omitted image_reference is replaced by marker text and accepted by SpendBroker (HTTP 200).
    projected, _stats = project_messages_for_image_cap(
        multi_messages,
        1,
        image_metadata=[
            {'tool_call_id': 't1', 'image_index': 0, 'source_id': 's1', 'canonical_sha256': sha_a},
            {'tool_call_id': 't2', 'image_index': 0, 'source_id': 's2', 'canonical_sha256': sha_b},
        ],
        eviction_policy='newest_first',
    )
    msg_path = tmp_path / 'proj.json'
    msg_sha = _write_json(msg_path, projected)
    manifest = {
        'schema': MANIFEST_SCHEMA,
        'mode': 'image-cap',
        'id': 'broker-marker-ok',
        'shared_session': False,
        'route': _synthetic_route(),
        'tools': _sample_tools(),
        'max_context_images': [1],
        'eviction_policy': 'newest_first',
        'schedule': 'cap_major',
        'cache_groups': ['cold'],
        'moments': [{
            'id': 'm1',
            'messages_path': 'proj.json',
            'messages_sha256': msg_sha,
            'image_metadata': [{'tool_call_id': 't2', 'image_index': 0, 'source_id': 's2', 'canonical_sha256': sha_b}],
            'require_tool_call': True,
        }],
    }
    manifest_path = tmp_path / 'manifest.json'
    _write_json(manifest_path, manifest)
    res = run_replay(manifest_path, tmp_path / 'out-marker', dry_run=True)
    assert res['results'][0]['http_status'] == 200
    assert res['results'][0]['schema_valid'] is True


def test_r2_bounded_treatment_span_rejects_masked_length_mismatch(tmp_path: Path):
    # Equal TOTAL length, but 5-char longer treatment span masked by 5-char shorter suffix -> rejected!
    masked = _build_memory_pair_manifest(
        tmp_path / 'masked',
        include_shared_suffix=True,
        extra_exposure='12345',
        suffix_extra='',
        length_match={'baseline_arm': 'neutral_length_matched', 'max_char_delta': 0},
    )
    with pytest.raises(ReplayError, match='length-match check failed'):
        load_manifest(masked)

    bad_suffix = _build_memory_pair_manifest(
        tmp_path / 'bad-suffix',
        include_shared_suffix=True,
        suffix_extra='!',
        length_match={'baseline_arm': 'neutral_length_matched', 'max_char_delta': 0},
    )
    with pytest.raises(ReplayError, match='shared suffix SHA-256 mismatch'):
        load_manifest(bad_suffix)


def test_r2_post_broker_payload_limit_explicit_block_and_degenerate_arms(tmp_path: Path):
    # Missing context_image_block under host_block fails closed.
    manifest_path, _, _ = _build_image_cap_manifest(tmp_path / 'no-block', caps=[30, 20], context_image_block=20)
    mdata = strict_loads(manifest_path.read_text(encoding='utf-8'))
    del mdata['context_image_block']
    _write_json(manifest_path, mdata)
    with pytest.raises(ReplayError, match='must declare explicit context_image_block'):
        load_manifest(manifest_path)

    # Degenerate caps [30, 20] with block=20 collapse to identical 19-image projections -> rejected preflight!
    degen_path, _, _ = _build_image_cap_manifest(tmp_path / 'degen', caps=[30, 20], context_image_block=20)
    with pytest.raises(ReplayError, match='degenerate image-cap arms'):
        run_replay(degen_path, tmp_path / 'out-degen', dry_run=True, runtime_root=tmp_path / 'rt-degen')
    assert not (tmp_path / 'rt-degen').exists()

    # Explicitly allowing identical arms permits the run.
    ddata = strict_loads(degen_path.read_text(encoding='utf-8'))
    ddata['allow_identical_arms'] = True
    _write_json(degen_path, ddata)
    ok_res = run_replay(degen_path, tmp_path / 'out-degen-ok', dry_run=True)
    assert ok_res['completed_requests'] == 2

    # Post-broker max_payload_bytes catches fixed_fields pushing payload past cap.
    provider_with_fixed, _price = _synthetic_live_provider()
    msgs = [{'role': 'user', 'content': 'hi'}]
    _p, pre_body, _sha, post_bytes, _psha = _build_request_payload(
        _synthetic_route(),
        provider_with_fixed,
        None,
        _sample_tools(),
        msgs,
        {'reasoning_effort': 'medium'},
        max_payload_bytes=1 << 20,
    )
    assert post_bytes > len(pre_body)
    with pytest.raises(ReplayError, match='expected post-broker request'):
        _build_request_payload(
            _synthetic_route(),
            provider_with_fixed,
            None,
            _sample_tools(),
            msgs,
            {'reasoning_effort': 'medium'},
            max_payload_bytes=len(pre_body),
        )


def test_r2_cr_only_sse_framing_and_invalid_tool_call_index():
    import secrets
    from tools.offline_replay import _send_via_broker

    provider, _price = _synthetic_live_provider()
    # Invalid tool_calls.index types must record decode_errors instead of raising TypeError.
    for bad_idx in (True, 'bad', None, ['x']):
        chunk = {
            'id': 'idx-bad',
            'model': 'synthetic/offline-model',
            'choices': [{
                'index': 0,
                'delta': {'tool_calls': [{'index': bad_idx, 'function': {'name': 'computer_observe', 'arguments': '{}'}}]},
                'finish_reason': 'tool_calls',
            }],
        }
        decoded = _decode_response('text/event-stream', f'data: {json.dumps(chunk)}\n\n'.encode('utf-8'), provider)
        assert decoded['decode_errors'] and decoded['decode_errors'][0].startswith('invalid-tool-call-index:')

    # Bare CR-only (\r\r) SSE boundaries still yield distinct headers_ms < ttft_ms < total_ms.
    def cr_responder(payload: dict, _h: dict[str, str], _path: str):
        def write_cr(wfile):
            role = {'id': 'cr-1', 'model': payload['model'], 'choices': [{'index': 0, 'delta': {'role': 'assistant'}}]}
            wfile.write(f'data: {json.dumps(role)}\r\r'.encode('utf-8'))
            wfile.flush()
            time.sleep(0.06)
            delta = {
                'id': 'cr-1',
                'model': payload['model'],
                'choices': [{'index': 0, 'delta': {'content': 'hi'}}],
            }
            wfile.write(f'data: {json.dumps(delta)}\r\r'.encode('utf-8'))
            wfile.flush()
            time.sleep(0.06)
            wfile.write(b'data: [DONE]\r\r')
            wfile.flush()

        return 200, {'Content-Type': 'text/event-stream'}, write_cr

    srv = StandInUpstream(responder=cr_responder)
    origin = srv.start()
    try:
        res = _send_via_broker(
            f'{origin}/cap/{secrets.token_hex(32)}',
            '/chat/completions',
            b'{"model":"synthetic/offline-model"}',
            actor_id='actor-1',
            request_id='cr-stream-1',
            timeout_seconds=10.0,
        )
        assert res['ttft_ms'] - res['headers_ms'] >= 40.0
        assert res['total_ms'] - res['ttft_ms'] >= 40.0
    finally:
        srv.stop()


def test_r3_hardening_fixes(tmp_path: Path, monkeypatch):
    import copy
    import sqlite3
    import tools.offline_replay as mod
    from tools.spend_broker import BROKER_MAX_BODY

    # 1. Omitted shared_suffix_len fails closed (must declare 0 explicitly if no suffix).
    omitted_path = _build_memory_pair_manifest(tmp_path / 'omit-suffix')
    omitted = strict_loads(omitted_path.read_text(encoding='utf-8'))
    del omitted['moments'][0]['shared_suffix_len']
    _write_json(omitted_path, omitted)
    with pytest.raises(ReplayError, match='shared_suffix_len'):
        load_manifest(omitted_path)

    # 2. Mapped thinkingLevelMap non-string/boolean effort fails closed.
    bool_provider, _bool_price = _synthetic_live_provider()
    bool_route = copy.deepcopy(_synthetic_route())
    bool_route['model']['thinkingLevelMap'] = {'medium': False}
    with pytest.raises(ReplayError, match='non-string or blank'):
        _build_request_payload(
            bool_route,
            bool_provider,
            None,
            _sample_tools(),
            [{'role': 'user', 'content': 'hi'}],
            {'effort': 'medium'},
            max_payload_bytes=1 << 20,
        )

    # 3. BROKER_MAX_BODY enforced during preflight alongside max_payload_bytes.
    oversized_text = 'a' * (BROKER_MAX_BODY + 128)
    with pytest.raises(ReplayError, match='broker ingress limit'):
        _build_request_payload(
            _synthetic_route(),
            bool_provider,
            None,
            _sample_tools(),
            [{'role': 'user', 'content': oversized_text}],
            {'reasoning_effort': 'medium'},
            max_payload_bytes=BROKER_MAX_BODY + (1 << 20),
        )

    # 4. Arm label split across SSE text_parts deltas (incl. combining class-0 U+034F and U+0301) is caught.
    split_manifest = load_manifest(_build_memory_pair_manifest(tmp_path / 'split-leak'))
    for bad_parts in (['m', 'e', '\u0301mory'], ['m', 'e', '\u034fmory'], ['m', 'e', '\u200bmory']):
        split_packet = {
            'packets': [{
                'pair_id': 'pair-01',
                'items': [{
                    'label': 'item-a',
                    'tool_calls': [],
                    'text_parts': bad_parts,
                    'schema_valid': True,
                }],
            }],
        }
        with pytest.raises(ReplayError, match='blind packet leak check failed'):
            mod._assert_blind_packet_clean(split_packet, split_manifest, ['req-1'])

    # 5. Balanced schedule achieves joint (cap, slot, first_group) balance across complete cycle
    #    AND slot balance on short/2-moment and 6-moment cohorts.
    for moment_count, expect_joint in ((2, False), (4, True), (6, False)):
        four_path, _, _ = _build_image_cap_manifest(
            tmp_path / f'bal-{moment_count}',
            caps=[59, 20],
            context_image_block=10,
            cache_groups=['cold', 'warm'],
        )
        four_data = strict_loads(four_path.read_text(encoding='utf-8'))
        four_data['schedule'] = 'balanced'
        base_moment = copy.deepcopy(four_data['moments'][0])
        four_data['moments'] = [
            {**copy.deepcopy(base_moment), 'id': f'moment-{i:02d}'} for i in range(1, moment_count + 1)
        ]
        _write_json(four_path, four_data)
        plan = mod._plan_dispatches(load_manifest(four_path))
        by_moment: dict[str, list[tuple[int, str]]] = {}
        for entry in plan:
            if entry['is_primer']:
                continue
            by_moment.setdefault(entry['moment_id'], []).append((entry['cap'], entry['cache_group']))
        joint: dict[tuple[int, int, str], int] = {}
        slot_counts: dict[tuple[int, int], int] = {}
        for seq in by_moment.values():
            caps_in_order = list(dict.fromkeys(c for c, _g in seq))
            for slot, cap in enumerate(caps_in_order):
                first_group = next(g for c, g in seq if c == cap)
                joint[(cap, slot, first_group)] = joint.get((cap, slot, first_group), 0) + 1
                slot_counts[(cap, slot)] = slot_counts.get((cap, slot), 0) + 1
        assert slot_counts[(59, 0)] == slot_counts[(59, 1)] == moment_count // 2
        assert slot_counts[(20, 0)] == slot_counts[(20, 1)] == moment_count // 2
        if expect_joint:
            assert set(joint.keys()) == {
                (59, 0, 'cold'), (59, 0, 'warm'), (59, 1, 'cold'), (59, 1, 'warm'),
                (20, 0, 'cold'), (20, 0, 'warm'), (20, 1, 'cold'), (20, 1, 'warm'),
            }
            assert all(v == 1 for v in joint.values())

    # 6. Failed primer (503 or empty HTTP 200) skips warm follow-up AND leaves wire aggregates zero.
    warm_path, _, _ = _build_image_cap_manifest(
        tmp_path / 'failed-primer',
        caps=[20],
        context_image_block=10,
        cache_groups=['warm'],
    )
    for tag, responder in (
        ('503', lambda p, _h, _u: (503, {'Content-Type': 'application/json'}, b'{"error":{"message":"down"}}')),
        ('empty-200', lambda p, _h, _u: (200, {'Content-Type': 'text/event-stream'}, b'')),
    ):
        calls = {'n': 0}

        def _wrapped(payload: dict, _h: dict[str, str], _path: str, _fn=responder, _c=calls):
            _c['n'] += 1
            return _fn(payload, _h, _path)

        out_dir = tmp_path / f'out-failed-primer-{tag}'
        primer_res = run_replay(
            warm_path,
            out_dir,
            dry_run=True,
            standin_responder=_wrapped,
            stop_on_broker_refusal=False,
        )
        assert calls['n'] == 1
        out_rows = [
            json.loads(line)
            for line in (out_dir / 'private' / 'requests.jsonl').read_text(encoding='utf-8').splitlines()
        ]
        assert len(out_rows) == 2
        assert out_rows[0]['is_primer'] is True
        assert out_rows[1]['is_primer'] is False
        assert out_rows[1]['broker_refusal'] == 'primer-failed'
        assert out_rows[1]['upstream_dispatched'] is False
        assert out_rows[1]['sent_images'] == 0
        assert out_rows[1]['payload_bytes'] is None
        assert primer_res['arm_summaries']['cap-20']['sent_images_total'] == 0
        assert primer_res['arm_summaries']['cap-20']['payload_bytes_mean'] is None
        assert primer_res['completed_requests'] == 2
        assert primer_res['schedule_balance']['incomplete_cycle'] is None

    # 7. Live caller passing stop_on_above_hold=False still stops unconditionally on above_hold.
    live_manifest = _build_memory_pair_manifest(
        tmp_path / 'live-above-hold',
        request_defaults={'reasoning_effort': 'medium'},
    )
    live_srv = StandInUpstream(
        responder=lambda payload, _h, _p: _sse_tool_call(
            'computer_observe',
            {'intent': 'step'},
            usage={'prompt_tokens': 50, 'completion_tokens': 5, 'total_tokens': 55, 'cost': 0},
            model=payload['model'],
        )
    )
    live_origin = live_srv.start()
    try:
        orig_resolve = mod._resolve_route_spec

        def fake_resolve(route_cfg, *, dry_run, upstream_override=None, provider_override=None, credential_loader=None):
            prov, _up, routing, price, key = orig_resolve(
                route_cfg,
                dry_run=False,
                upstream_override=live_origin,
                provider_override=_synthetic_live_provider(),
                credential_loader=lambda _n: 'synthetic-key',
            )
            return prov, live_origin, routing, price, key

        monkeypatch.setattr(mod, '_resolve_route_spec', fake_resolve)
        monkeypatch.setattr(
            mod,
            '_reconcile_hold',
            lambda _ledger, _session, _req, **_kw: {
                'hold_id': 'ah-1',
                'hold_state': 'settled',
                'hold_usd': '0.01',
                'settled_usd': '0.02',
                'above_hold': True,
            },
        )
        live_res = run_replay(
            live_manifest,
            tmp_path / 'out-live-ah',
            dry_run=False,
            ceiling_usd='5',
            runtime_root=tmp_path / 'rt-live-ah',
            provider_override=_synthetic_live_provider(),
            credential_loader=lambda _n: 'synthetic-key',
            stop_on_above_hold=False,
        )
        assert live_res['completed_requests'] == 1
        assert live_res['stopped_reason'] is not None and live_res['stopped_reason'].startswith('above-hold:')
    finally:
        live_srv.stop()

    # 8. Partial/uncommitted SQLite file at ledger_path does not mask KeyboardInterrupt.
    partial_manifest = _build_memory_pair_manifest(tmp_path / 'partial-sqlite')
    partial_rt = tmp_path / 'rt-partial'
    partial_out = tmp_path / 'out-partial'

    def interrupt_after_empty_db(*, ledger_path: Path, **_kw):
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(ledger_path)
        conn.execute('CREATE TABLE incomplete(x INT)')
        conn.close()
        raise KeyboardInterrupt('simulated interrupt')

    monkeypatch.setattr(mod, '_open_or_create_ledger', interrupt_after_empty_db)
    with pytest.raises(KeyboardInterrupt, match='simulated interrupt'):
        run_replay(partial_manifest, partial_out, dry_run=True, runtime_root=partial_rt)

    # 9. Locked output dir or pre-existing dry-run ledger is never revoked by another invocation.
    locked_out = tmp_path / 'out-locked'
    locked_out.mkdir()
    (locked_out / '.offline-replay.lock').write_text('', encoding='utf-8')
    with pytest.raises(ReplayError, match='locked by another invocation'):
        run_replay(partial_manifest, locked_out, dry_run=True, runtime_root=partial_rt)
    assert (locked_out / '.offline-replay.lock').is_file()

    from tools.spend_authorization import Ledger
    pre_out = tmp_path / 'out-preexisting'
    pre_ledger_path = pre_out / 'private' / 'dry-run-ledger.sqlite3'
    pre_ledger = Ledger.create(
        'existing-lineage', '1', '0', '2099-01-01T00:00:00Z',
        path=pre_ledger_path, policy_sha256='0' * 64,
    )
    monkeypatch.undo()
    with pytest.raises(Exception, match='already exists'):
        run_replay(partial_manifest, pre_out, dry_run=True, runtime_root=tmp_path / 'rt-pre')
    assert pre_ledger.status()['revoked'] is False


def test_r5_hardening_sse_primer_lock_lifetime_and_cap_major_balance(tmp_path: Path, monkeypatch):
    import tools.offline_replay as mod

    # 1. Malformed or unfinished SSE HTTP 200 primer skips its warm follow-up.
    warm_path, _, _ = _build_image_cap_manifest(
        tmp_path / 'sse-primer',
        caps=[20],
        context_image_block=10,
        cache_groups=['warm'],
    )
    malformed_sse = (
        b'data: {"id":"p1","model":"synthetic/offline-model","choices":[{"index":0,"delta":{"content":"hi"},"finish_reason":"stop"}]}\n\n'
        b'data: {broken-json\n\n'
        b'data: [DONE]\n\n'
    )
    unfinished_sse = (
        b'data: {"id":"p1","model":"synthetic/offline-model","choices":[{"index":0,"delta":{"content":"hi"},"finish_reason":"stop"}]}\n\n'
    )
    unterminated_done_sse = (
        b'data: {"id":"p1","model":"synthetic/offline-model","choices":[{"index":0,"delta":{"content":"hi"},"finish_reason":"stop"}]}\n\n'
        b'data: [DONE]\n'
    )
    for tag, body in (
        ('malformed', malformed_sse),
        ('unfinished', unfinished_sse),
        ('unterminated-done', unterminated_done_sse),
    ):
        calls = {'n': 0}

        def _resp(payload: dict, _h: dict[str, str], _p: str, _b=body, _c=calls):
            _c['n'] += 1
            return 200, {'Content-Type': 'text/event-stream'}, _b

        out_dir = tmp_path / f'out-sse-{tag}'
        run_replay(warm_path, out_dir, dry_run=True, standin_responder=_resp, stop_on_broker_refusal=False)
        assert calls['n'] == 1
        out_rows = [
            json.loads(line)
            for line in (out_dir / 'private' / 'requests.jsonl').read_text(encoding='utf-8').splitlines()
        ]
        assert out_rows[1]['broker_refusal'] == 'primer-failed'
        assert out_rows[1]['upstream_dispatched'] is False

    # Strict SSE scan RecursionError is counted as malformed without aborting usage recovery.
    orig_strict_loads = mod.strict_loads

    def boom_on_marker(text: str, *args, **kwargs):
        if '"trigger-recursion"' in text:
            raise RecursionError('simulated deep nesting')
        return orig_strict_loads(text, *args, **kwargs)

    deep_sse = (
        b'data: {"id":"p2","model":"synthetic/offline-model","usage":{"prompt_tokens":17,"completion_tokens":2},"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":"stop"}]}\n\n'
        b'data: {"trigger-recursion": true}\n\n'
        b'data: [DONE]\n\n'
    )
    deep_provider, _deep_price = _synthetic_live_provider()
    with monkeypatch.context() as mp:
        mp.setattr(mod, 'strict_loads', boom_on_marker)
        deep_decoded = _decode_response('text/event-stream', deep_sse, deep_provider)
    assert deep_decoded['sse_malformed_frames'] == 1
    assert deep_decoded['prompt_tokens'] == 17

    # Cyclic usage metadata triggers RecursionError deterministically regardless of recursion limit.
    cyclic_extra: dict[str, object] = {}
    cyclic_extra['self'] = cyclic_extra
    usage_sse = (
        b'data: {"id":"p3","model":"synthetic/offline-model","usage":{"prompt_tokens":17,"completion_tokens":2},"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":"stop"}]}\n\n'
        b'data: [DONE]\n\n'
    )
    with monkeypatch.context() as mp:
        mp.setattr(
            mod,
            'usage_events',
            lambda _b: [{'prompt_tokens': 17, 'completion_tokens': 2, 'extra': cyclic_extra}],
        )
        usage_decoded = _decode_response('text/event-stream', usage_sse, deep_provider)
    assert 'usage-recursion-error' in usage_decoded['decode_errors']
    assert usage_decoded['raw_usage'] is None
    assert usage_decoded['prompt_tokens'] == 17

    # Broker-classified SSE errors (event: error, string error, type: error, post-[DONE] error),
    # provider.response_error callback, and invalid finish_reason ("", False) invalidate rows.
    valid_tool_chunk = (
        b'data: {"id":"e1","model":"synthetic/offline-model","choices":[{"index":0,"delta":'
        b'{"tool_calls":[{"index":0,"id":"c1","function":{"name":"computer_observe",'
        b'"arguments":"{\\"intent\\":\\"step\\"}"}}]},"finish_reason":"tool_calls"}]}\n\n'
    )
    for tag, bad_body in (
        ('event-error', b'event: error\ndata: {"message":"provider failure"}\n\n' + valid_tool_chunk + b'data: [DONE]\n\n'),
        ('str-error', b'data: {"error":"boom"}\n\n' + valid_tool_chunk + b'data: [DONE]\n\n'),
        ('type-error', b'data: {"type":"error","message":"failed"}\n\n' + valid_tool_chunk + b'data: [DONE]\n\n'),
        ('post-done-error', valid_tool_chunk + b'data: [DONE]\n\ndata: {"error":{"code":500}}\n\n'),
    ):
        err_decoded = _decode_response('text/event-stream', bad_body, deep_provider)
        assert err_decoded['error'] is not None, tag

    for tag, bad_body, expected_diag in (
        (
            'blank-finish',
            b'data: {"id":"e3","model":"synthetic/offline-model","choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"c1","function":{"name":"computer_observe","arguments":"{\\"intent\\":\\"step\\"}"}}]},"finish_reason":""}]}\n\n'
            b'data: [DONE]\n\n',
            'invalid-finish-reason:str',
        ),
        (
            'bool-finish',
            b'data: {"id":"e4","model":"synthetic/offline-model","choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"c1","function":{"name":"computer_observe","arguments":"{\\"intent\\":\\"step\\"}"}}]},"finish_reason":false}]}\n\n'
            b'data: [DONE]\n\n',
            'invalid-finish-reason:bool',
        ),
    ):
        fin_decoded = _decode_response('text/event-stream', bad_body, deep_provider)
        assert fin_decoded['stop_reason'] is None, tag
        assert expected_diag in fin_decoded['decode_errors'], tag

    from dataclasses import replace as dc_replace
    cb_provider = dc_replace(deep_provider, response_error=lambda _b: {'kind': 'callback-err'})
    cb_decoded = _decode_response('text/event-stream', valid_tool_chunk + b'data: [DONE]\n\n', cb_provider)
    assert cb_decoded['error'] == 'callback-err'

    # Provider-specific error_type survives sse_event_kind flagging the same frame.
    timeout_provider = dc_replace(
        deep_provider,
        response_error=lambda _b: {'kind': 'provider-error-event', 'error_type': 'timeout', 'error_code': 504},
    )
    timeout_sse = (
        b'data: {"error":{"code":504,"metadata":{"error_type":"timeout"}}}\n\n'
        + valid_tool_chunk
        + b'data: [DONE]\n\n'
    )
    timeout_decoded = _decode_response('text/event-stream', timeout_sse, timeout_provider)
    assert timeout_decoded['error'] == 'timeout'

    # Unfinished measured SSE stream with valid tool delta fails schema gate (retains tool/usage data).
    cold_path, _, _ = _build_image_cap_manifest(
        tmp_path / 'unfinished-measured',
        caps=[20],
        context_image_block=10,
        cache_groups=['cold'],
    )
    unfinished_tool_sse = (
        b'data: {"id":"m1","model":"synthetic/offline-model","usage":{"prompt_tokens":10,"completion_tokens":1},'
        b'"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"c1","function":{"name":"computer_observe","arguments":"{\\"intent\\":\\"step\\"}"}}]}}]}\n\n'
        b'data: [DONE]\n'
    )
    unfinished_res = run_replay(
        cold_path,
        tmp_path / 'out-unfinished-measured',
        dry_run=True,
        standin_responder=lambda _p, _h, _u: (200, {'Content-Type': 'text/event-stream'}, unfinished_tool_sse),
    )
    assert unfinished_res['arm_summaries']['cap-20']['schema_valid_rate'] == 0.0
    m_row = unfinished_res['results'][0]
    assert 'missing-stop-reason' in m_row['schema_errors']
    assert 'sse-missing-done' in m_row['schema_errors']
    assert m_row['prompt_tokens'] == 10

    # 2. Output lock stays held during final artifact writes (until after results.json is written).
    lock_seen_during_write: list[bool] = []
    orig_write_json = mod._write_json

    def spy_write_json(path: Path, payload: object) -> None:
        if path.name == 'results.json':
            lock_seen_during_write.append((path.parent.parent / '.offline-replay.lock').is_file())
        orig_write_json(path, payload)

    monkeypatch.setattr(mod, '_write_json', spy_write_json)
    out_lock_check = tmp_path / 'out-lock-lifetime'
    run_replay(warm_path, out_lock_check, dry_run=True)
    assert lock_seen_during_write == [True]
    assert not (out_lock_check / '.offline-replay.lock').exists()

    # 3. cap_major reports cycle fields as None (never claiming a balanced cycle).
    cm_path, _, _ = _build_image_cap_manifest(
        tmp_path / 'cm-balance',
        caps=[59, 20],
        context_image_block=10,
        cache_groups=['cold', 'warm'],
    )
    cm_data = strict_loads(cm_path.read_text(encoding='utf-8'))
    cm_data['schedule'] = 'cap_major'
    base_m = cm_data['moments'][0]
    cm_data['moments'] = [{**base_m, 'id': f'moment-{i:02d}'} for i in range(1, 5)]
    _write_json(cm_path, cm_data)
    cm_res = run_replay(cm_path, tmp_path / 'out-cm', dry_run=True)
    assert cm_res['schedule_balance']['cycle_length'] is None
    assert cm_res['schedule_balance']['complete_cycles'] is None
    assert cm_res['schedule_balance']['incomplete_cycle'] is None
    assert cm_res['schedule_balance']['slot_order_counts']
