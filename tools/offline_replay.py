#!/usr/bin/env python3
"""Shared broker-backed offline replay serializer and runner (`offline-replay-manifest/2`).

Supports two replay modes on one core runner with zero game launches and zero raw
credential exposure:
  - `memory-pair`: deterministic paired arm comparison with single-read SHA-256
    freeze verification, required treatment-span length matching, single-turn stop
    at first tool call/response, independently shuffled blinded scoring packets
    (`blind/packets.json`) with automated leak checking, and separate unblinded
    keys and receipts (`private/blind-key.json`, `private/results.json`).
  - `image-cap`: deterministic inline-image retention across `max_context_images`
    caps (`host_block` with protected latest tool-call batch or `newest_first`),
    using `tools/eviction_prefix_replay.py:marker` and
    `tools/player_host/image_wire.py:lossless_webp`, incremental SSE streaming
    TTFT timing, balanced `cold`/`warm` scheduling, offline-only `jsonschema`
    tool-call validation, and per-arm summary metrics. With `shared_session`
    enabled, unprimed continuation moments share provider affinity within each cap.

Both modes run in `dry-run` (`$0` loopback stand-in upstream with real local
`spend-authorization/4` hold accounting and zero credential reads) and `run`
(broker-backed live execution via lazy supervisor credential lookup, strict
origin/TLS/price/policy binding verification, mid-sweep `above_hold` stopping,
and guaranteed cleanup/revocation on exit or interrupt).
"""
from __future__ import annotations

import argparse
import base64
from collections import defaultdict
from collections.abc import Callable
import copy
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import random
import re
import secrets
import sqlite3
import sys
import threading
import time
from typing import Any
import unicodedata
from urllib.parse import urlsplit

import jsonschema
from referencing import Registry
from referencing.exceptions import Unresolvable

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness.curator.proxy import (  # noqa: E402
    Price,
    Provider,
    refusal as provider_request_refusal,
    response_events,
    sse_event_kind,
    token_usage,
    usage_events,
)
from harness.jsonio import canonical, strict_loads  # noqa: E402
from harness.money import format_usd, parse_usd  # noqa: E402
from tools.credentials import require_credential  # noqa: E402
from tools.curator_host.providers import player_provider_spec  # noqa: E402
from tools.eviction_prefix_replay import marker  # noqa: E402
from tools.player_host.image_wire import lossless_webp  # noqa: E402
from tools.replay_helpers import IMAGE_CHARS, chars, tokens  # noqa: E402
from tools.spend_authorization import Ledger, SCHEMA as SPEND_SCHEMA  # noqa: E402
from tools.spend_broker import (  # noqa: E402
    ACTOR_HEADER,
    BROKER_MAX_BODY,
    DISPATCHED_HEADER,
    REFUSAL_HEADER,
    REQUEST_HEADER,
    _SSE_LINE_ENDING,
    ProviderRoute,
    SpendBroker,
    validate_broker_url,
)

MANIFEST_SCHEMA = 'offline-replay-manifest/2'
BLIND_PACKET_SCHEMA = 'offline-replay-blind-packet/1'
BLIND_KEY_SCHEMA = 'offline-replay-blind-key/1'
RESULTS_SCHEMA = 'offline-replay-results/1'
CARRIER_TEXT = 'Attached image(s) from tool result:'
DEFAULT_MAX_PAYLOAD_BYTES = 20 << 20
DEFAULT_DRY_RUN_CEILING_USD = '100'
DEFAULT_EXPIRES_MINUTES = 60
STAND_IN_KEY = 'loopback-standin-not-a-key'
WIRE_CODECS = frozenset({'lossless_webp', 'none'})
REPLAY_MODES = frozenset({'memory-pair', 'image-cap'})
EVICTION_POLICIES = frozenset({'host_block', 'newest_first'})
IMAGE_SCHEDULES = frozenset({'balanced', 'cap_major'})
CACHE_GROUPS = frozenset({'cold', 'warm'})

_HEX64 = re.compile(r'^[0-9a-f]{64}$')
_CORRELATION = re.compile(r'^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}$')
_ENDPOINT_TAG = re.compile(r'^[a-z0-9][a-z0-9_./-]{0,127}$')
_COST_KEYS = ('input', 'output', 'cacheRead', 'cacheWrite')
_DATA_IMAGE_URL = re.compile(r'^data:(image/(?:png|webp|jpeg|gif));base64,([A-Za-z0-9+/=]+)$')
_SOURCE_ID_HINT = re.compile(r'"source_id"\s*:\s*"([^"]+)"|\bsource_id=([^\s;,."\'\}\]]+)')

_TOP_LEVEL_KEYS = frozenset({
    'schema',
    'mode',
    'id',
    'lineage_key',
    'route',
    'tools',
    'request_defaults',
    'rubric',
    'freezes',
    'seed',
    'blind_seed',
    'blind_forbidden_terms',
    'moments',
    'arms',
    'length_match',
    'max_context_images',
    'context_image_block',
    'eviction_policy',
    'allow_identical_arms',
    'wire_codec',
    'max_payload_bytes',
    'schedule',
    'cache_groups',
    'shared_session',
    'require_tool_call',
})
_ALLOWED_REQUEST_DEFAULTS = frozenset({
    'stream',
    'stream_options',
    'effort',
    'reasoning',
    'reasoning_effort',
    'temperature',
    'top_p',
    'tool_choice',
    'store',
    'max_output_tokens',
})
_ALLOWED_LENGTH_MATCH_KEYS = frozenset({
    'baseline_arm',
    'max_char_delta',
    'max_token_delta',
    'max_ratio_delta',
})
_BLIND_METADATA_TOKENS = (
    'blind-key',
    'blind_key',
    'reported_cost',
    'settled_usd',
    'hold_usd',
    'above_hold',
    'headers_ms',
    'ttft_ms',
    'total_ms',
    'prompt_tokens',
    'cached_tokens',
    'completion_tokens',
    'cache_hit',
    'wire_sha256',
    'payload_bytes',
    'exposure',
    'prompt_note',
    'rubric',
    'authorization_id',
    'dispatch_order',
    'session_id',
    'cache_group',
)


def _deny_external_ref(uri: str) -> Any:
    raise Unresolvable(ref=uri)


_OFFLINE_SCHEMA_REGISTRY: Registry = Registry(retrieve=_deny_external_ref)


class ReplayError(ValueError):
    """Structured validation or execution error in the offline replay runner."""


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_text(text: str) -> str:
    return _sha256_bytes(text.encode('utf-8'))


def _check_hex64(value: object, label: str) -> str:
    if not isinstance(value, str) or _HEX64.fullmatch(value) is None:
        raise ReplayError(f'{label} must be a lowercase 64-character hex SHA-256 digest')
    return value


def _check_id(value: object, label: str) -> str:
    if not isinstance(value, str) or _CORRELATION.fullmatch(value) is None:
        raise ReplayError(f'{label} must match correlation identifier syntax')
    return value


def _is_loopback_http(url: str) -> bool:
    try:
        parts = urlsplit(url)
        return (
            parts.scheme == 'http'
            and parts.hostname == '127.0.0.1'
            and parts.port is not None
            and '@' not in parts.netloc
            and not parts.query
            and not parts.fragment
        )
    except ValueError:
        return False


def _is_strict_https_origin(url: str) -> bool:
    try:
        parts = urlsplit(url)
        return (
            parts.scheme == 'https'
            and bool(parts.hostname)
            and '@' not in parts.netloc
            and not parts.query
            and not parts.fragment
        )
    except ValueError:
        return False


def _resolve_manifest_path(
    raw: object,
    manifest_dir: Path,
    allowed_roots: tuple[Path, ...],
    label: str,
) -> Path:
    if not isinstance(raw, str) or not raw:
        raise ReplayError(f'{label} must be a non-empty path string')
    candidate = Path(raw)
    resolved = candidate.resolve() if candidate.is_absolute() else (manifest_dir / candidate).resolve()
    roots = (manifest_dir.resolve(), *(root.resolve() for root in allowed_roots))
    if not any(_is_within(resolved, root) for root in roots):
        raise ReplayError(f'{label} escapes allowed fixture roots: {raw!r}')
    if not resolved.is_file():
        raise ReplayError(f'{label} does not exist or is not a regular file: {raw!r}')
    return resolved


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _read_verified_bytes(path: Path, expected_sha256: str | None, label: str) -> tuple[bytes, str]:
    """Read file bytes once and verify SHA-256 on that exact buffer (no TOCTOU double-read)."""
    data = path.read_bytes()
    actual = _sha256_bytes(data)
    if expected_sha256 is not None and actual != expected_sha256:
        raise ReplayError(f'{label} SHA-256 mismatch: expected {expected_sha256}, got {actual}')
    return data, actual


def _load_frozen_messages(
    spec: dict,
    manifest_dir: Path,
    allowed_roots: tuple[Path, ...],
    label: str,
) -> tuple[list[dict], str]:
    has_inline = 'messages' in spec
    has_path = 'messages_path' in spec
    if has_inline == has_path:
        raise ReplayError(f'{label} must specify exactly one of "messages" or "messages_path"')
    expected = _check_hex64(spec.get('messages_sha256'), f'{label}.messages_sha256')
    if has_path:
        path = _resolve_manifest_path(spec['messages_path'], manifest_dir, allowed_roots, f'{label}.messages_path')
        raw, actual = _read_verified_bytes(path, expected, f'{label}.messages_path')
        messages = strict_loads(raw, error=ReplayError)
    else:
        messages = spec['messages']
        actual = _sha256_text(canonical(messages))
        if actual != expected:
            raise ReplayError(f'{label} inline messages SHA-256 mismatch: expected {expected}, got {actual}')
    if not isinstance(messages, list) or not all(isinstance(msg, dict) for msg in messages):
        raise ReplayError(f'{label} messages must be a JSON array of message objects')
    return copy.deepcopy(messages), actual


def _load_rubric(
    manifest: dict,
    manifest_dir: Path,
    allowed_roots: tuple[Path, ...],
) -> tuple[str | None, str | None]:
    rubric = manifest.get('rubric')
    if rubric is None:
        return None, None
    if not isinstance(rubric, dict):
        raise ReplayError('rubric must be an object')
    expected = _check_hex64(rubric.get('sha256'), 'rubric.sha256')
    has_path = 'path' in rubric
    has_text = 'text' in rubric
    if has_path == has_text:
        raise ReplayError('rubric must specify exactly one of "path" or "text"')
    if has_path:
        path = _resolve_manifest_path(rubric['path'], manifest_dir, allowed_roots, 'rubric.path')
        raw, actual = _read_verified_bytes(path, expected, 'rubric.path')
        return raw.decode('utf-8'), actual
    text = rubric['text']
    if not isinstance(text, str):
        raise ReplayError('rubric.text must be a string')
    actual = _sha256_text(text)
    if actual != expected:
        raise ReplayError(f'rubric.text SHA-256 mismatch: expected {expected}, got {actual}')
    return text, actual


def _verify_freezes(
    manifest: dict,
    manifest_dir: Path,
    allowed_roots: tuple[Path, ...],
) -> dict[str, str]:
    freezes = manifest.get('freezes')
    if freezes is None:
        return {}
    if not isinstance(freezes, dict):
        raise ReplayError('freezes must be an object mapping labels to {path, sha256}')
    verified: dict[str, str] = {}
    for name, entry in freezes.items():
        if not isinstance(name, str) or not name or not isinstance(entry, dict):
            raise ReplayError(f'freezes.{name!r} must be an object with path and sha256')
        expected = _check_hex64(entry.get('sha256'), f'freezes.{name}.sha256')
        path = _resolve_manifest_path(entry.get('path'), manifest_dir, allowed_roots, f'freezes.{name}.path')
        _raw, actual = _read_verified_bytes(path, expected, f'freezes.{name}')
        verified[name] = actual
    return verified


def _validate_tools(tools: object) -> tuple[list[dict], dict[str, dict], str]:
    if not isinstance(tools, list) or not tools:
        raise ReplayError('tools must be a non-empty list of function tool definitions')
    by_name: dict[str, dict] = {}
    for idx, entry in enumerate(tools):
        if not isinstance(entry, dict) or entry.get('type') != 'function':
            raise ReplayError(f'tools[{idx}] must be a function tool definition')
        fn = entry.get('function')
        if not isinstance(fn, dict) or not isinstance(fn.get('name'), str) or not fn['name']:
            raise ReplayError(f'tools[{idx}].function.name must be a non-empty string')
        params = fn.get('parameters')
        if not isinstance(params, dict):
            raise ReplayError(f'tools[{idx}].function.parameters must be a JSON Schema object')
        name = fn['name']
        if name in by_name:
            raise ReplayError(f'duplicate tool name {name!r} in tools')
        jsonschema.Draft202012Validator.check_schema(params)
        by_name[name] = params
    digest = _sha256_text(canonical(tools))
    return copy.deepcopy(tools), by_name, digest


def _message_text(message: dict) -> str:
    content = message.get('content')
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return '\n'.join(part.get('text', '') for part in content if isinstance(part, dict) and part.get('type') == 'text')
    return ''


def _messages_size(messages: list[dict]) -> tuple[int, int]:
    """Measure message text and inline images using host UTF-16 heuristics."""
    total_chars = 0
    for message in messages:
        content = message.get('content')
        if isinstance(content, str):
            total_chars += chars(content)
        elif isinstance(content, list):
            for part in content:
                if not isinstance(part, dict):
                    continue
                kind = part.get('type')
                if kind == 'text' and isinstance(part.get('text'), str):
                    total_chars += chars(part['text'])
                elif kind == 'image_url':
                    total_chars += IMAGE_CHARS
        for call in message.get('tool_calls') or []:
            fn = call.get('function') if isinstance(call, dict) else None
            if isinstance(fn, dict) and isinstance(fn.get('arguments'), str):
                total_chars += chars(fn['arguments'])
    return total_chars, tokens(total_chars)


def _check_shared_prefix(arm_messages: dict[str, list[dict]], prefix_len: int, expected_sha256: str, label: str) -> None:
    if not isinstance(prefix_len, int) or isinstance(prefix_len, bool) or prefix_len <= 0:
        raise ReplayError(f'{label}.shared_prefix_len must be a positive integer')
    for arm, messages in arm_messages.items():
        if len(messages) < prefix_len:
            raise ReplayError(f'{label}.arms.{arm} has fewer messages ({len(messages)}) than shared_prefix_len ({prefix_len})')
        actual = _sha256_text(canonical(messages[:prefix_len]))
        if actual != expected_sha256:
            raise ReplayError(f'{label}.arms.{arm} shared prefix SHA-256 mismatch: expected {expected_sha256}, got {actual}')


def _check_shared_suffix(arm_messages: dict[str, list[dict]], prefix_len: int, suffix_len: int,
                         expected_sha256: str, label: str) -> None:
    if not isinstance(suffix_len, int) or isinstance(suffix_len, bool) or suffix_len <= 0:
        raise ReplayError(f'{label}.shared_suffix_len must be a positive integer')
    for arm, messages in arm_messages.items():
        if len(messages) <= prefix_len + suffix_len:
            raise ReplayError(
                f'{label}.arms.{arm} has {len(messages)} messages; need > prefix ({prefix_len}) + suffix ({suffix_len})'
            )
        actual = _sha256_text(canonical(messages[len(messages) - suffix_len:]))
        if actual != expected_sha256:
            raise ReplayError(f'{label}.arms.{arm} shared suffix SHA-256 mismatch: expected {expected_sha256}, got {actual}')


def _check_non_negative_number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ReplayError(f'{label} must be a finite non-negative number')
    return float(value)


def _validate_length_match_config(config: object, arms: list[str]) -> dict:
    if not isinstance(config, dict) or not config:
        raise ReplayError('memory-pair mode requires a non-empty length_match tolerance policy')
    unknown = sorted(set(config) - _ALLOWED_LENGTH_MATCH_KEYS)
    if unknown:
        raise ReplayError(f'unknown length_match keys: {", ".join(unknown)}')
    tolerances = {
        key: _check_non_negative_number(config[key], f'length_match.{key}')
        for key in ('max_char_delta', 'max_token_delta', 'max_ratio_delta')
        if key in config and config[key] is not None
    }
    if not tolerances:
        raise ReplayError('length_match must specify at least one of max_char_delta, max_token_delta, max_ratio_delta')
    baseline_arm = config.get('baseline_arm', arms[0])
    if baseline_arm not in arms:
        raise ReplayError(f'length_match.baseline_arm {baseline_arm!r} must be one of {arms}')
    return {'baseline_arm': baseline_arm, **tolerances}


def _check_length_match(moment_id: str, exposures: dict[str, dict], config: dict) -> dict:
    baseline_arm = config['baseline_arm']
    base = exposures[baseline_arm]
    violations = []
    deltas = {}
    for arm, metrics in exposures.items():
        c_delta = abs(metrics['chars'] - base['chars'])
        t_delta = abs(metrics['tokens'] - base['tokens'])
        r_delta = c_delta / max(1, base['chars'])
        deltas[arm] = {'char_delta': c_delta, 'token_delta': t_delta, 'ratio_delta': round(r_delta, 6)}
        if 'max_char_delta' in config and c_delta > config['max_char_delta']:
            violations.append(f'{moment_id}:{arm}: char_delta {c_delta} > {config["max_char_delta"]}')
        if 'max_token_delta' in config and t_delta > config['max_token_delta']:
            violations.append(f'{moment_id}:{arm}: token_delta {t_delta} > {config["max_token_delta"]}')
        if 'max_ratio_delta' in config and r_delta > config['max_ratio_delta']:
            violations.append(f'{moment_id}:{arm}: ratio_delta {r_delta:.6f} > {config["max_ratio_delta"]}')
    return {'checked': True, 'baseline_arm': baseline_arm, 'deltas': deltas, 'ok': not violations, 'violations': violations}


def _validate_blind_forbidden_terms(value: object) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(term, str) and term for term in value):
        raise ReplayError('blind_forbidden_terms must be a list of non-empty strings')
    return list(value)


def load_manifest(
    manifest_path: Path,
    *,
    caps_override: list[int] | None = None,
    seed_override: int | None = None,
    allowed_roots: tuple[Path, ...] = (),
) -> dict[str, Any]:
    """Load, strictly decode, and verify all SHA-256 freezes in an `offline-replay-manifest/2` file."""
    path = Path(manifest_path).resolve()
    manifest_dir = path.parent
    manifest_bytes, manifest_sha256 = _read_verified_bytes(path, None, 'manifest')
    raw = strict_loads(manifest_bytes, error=ReplayError)
    if not isinstance(raw, dict):
        raise ReplayError('manifest must be a JSON object')
    unknown = sorted(set(raw) - _TOP_LEVEL_KEYS)
    if unknown:
        raise ReplayError(f'unknown manifest keys: {", ".join(unknown)}')
    if raw.get('schema') != MANIFEST_SCHEMA:
        raise ReplayError(f'unsupported manifest schema {raw.get("schema")!r}; expected {MANIFEST_SCHEMA}')
    mode = raw.get('mode')
    if mode not in REPLAY_MODES:
        raise ReplayError(f'unsupported replay mode {mode!r}; expected one of {sorted(REPLAY_MODES)}')
    manifest_id = _check_id(raw.get('id'), 'manifest.id')
    lineage_key = raw.get('lineage_key')
    if lineage_key is not None:
        _check_id(lineage_key, 'manifest.lineage_key')
    route = raw.get('route')
    if not isinstance(route, dict) or not isinstance(route.get('model'), dict):
        raise ReplayError('manifest.route must be a route configuration object with a model object')
    tools, tool_schemas, tools_sha256 = _validate_tools(raw.get('tools'))
    request_defaults = copy.deepcopy(raw.get('request_defaults') or {})
    if not isinstance(request_defaults, dict):
        raise ReplayError('request_defaults must be an object')
    bad_defaults = sorted(set(request_defaults) - _ALLOWED_REQUEST_DEFAULTS)
    if bad_defaults:
        raise ReplayError(f'unsupported request_defaults keys: {", ".join(bad_defaults)}')
    max_payload_bytes = raw.get('max_payload_bytes', DEFAULT_MAX_PAYLOAD_BYTES)
    if not isinstance(max_payload_bytes, int) or isinstance(max_payload_bytes, bool) or max_payload_bytes <= 0:
        raise ReplayError('max_payload_bytes must be a positive integer')
    rubric_text, rubric_sha256 = _load_rubric(raw, manifest_dir, allowed_roots)
    verified_freezes = _verify_freezes(raw, manifest_dir, allowed_roots)
    moments_raw = raw.get('moments')
    if not isinstance(moments_raw, list) or not moments_raw:
        raise ReplayError('manifest.moments must be a non-empty list')
    blind_forbidden_terms = _validate_blind_forbidden_terms(raw.get('blind_forbidden_terms'))

    seed = seed_override if seed_override is not None else raw.get('seed')
    blind_seed = raw.get('blind_seed')
    if blind_seed is not None and (not isinstance(blind_seed, int) or isinstance(blind_seed, bool)):
        raise ReplayError('blind_seed must be an integer')
    seen_moment_ids: set[str] = set()
    parsed_moments: list[dict[str, Any]] = []

    if mode == 'memory-pair':
        if caps_override is not None:
            raise ReplayError('--caps is only valid in image-cap mode')
        if 'shared_session' in raw:
            raise ReplayError('shared_session is only valid in image-cap mode')
        if not isinstance(seed, int) or isinstance(seed, bool):
            raise ReplayError('memory-pair mode requires an integer seed')
        declared_arms = raw.get('arms')
        if declared_arms is not None:
            if (not isinstance(declared_arms, list) or len(declared_arms) < 2
                    or not all(isinstance(a, str) and a for a in declared_arms)
                    or len(set(declared_arms)) != len(declared_arms)):
                raise ReplayError('memory-pair arms must be a list of at least two distinct non-empty strings')
        all_violations: list[str] = []
        validated_lm_cfg: dict | None = None
        for idx, entry in enumerate(moments_raw):
            if not isinstance(entry, dict):
                raise ReplayError(f'moments[{idx}] must be an object')
            mid = _check_id(entry.get('id'), f'moments[{idx}].id')
            if mid in seen_moment_ids:
                raise ReplayError(f'duplicate moment id {mid!r}')
            seen_moment_ids.add(mid)
            arms_obj = entry.get('arms')
            if not isinstance(arms_obj, dict) or len(arms_obj) < 2:
                raise ReplayError(f'moments[{idx}].arms must be an object with at least two arms')
            arm_names = list(arms_obj)
            if declared_arms is None:
                declared_arms = list(arm_names)
            elif set(arm_names) != set(declared_arms):
                raise ReplayError(f'moments[{idx}].arms keys {sorted(arm_names)} differ from {sorted(declared_arms)}')
            if validated_lm_cfg is None:
                validated_lm_cfg = _validate_length_match_config(raw.get('length_match'), declared_arms)

            if 'shared_prefix_sha256' not in entry or 'shared_prefix_len' not in entry:
                raise ReplayError(
                    f'moments[{idx}] must specify both shared_prefix_len and shared_prefix_sha256 '
                    'to bound the treatment span'
                )
            prefix_len = entry['shared_prefix_len']
            if not isinstance(prefix_len, int) or isinstance(prefix_len, bool) or prefix_len <= 0:
                raise ReplayError(f'moments[{idx}].shared_prefix_len must be a positive integer')

            has_suffix_sha = 'shared_suffix_sha256' in entry
            if 'shared_suffix_len' not in entry:
                raise ReplayError(
                    f'moments[{idx}] must explicitly specify shared_suffix_len '
                    '(use 0 if the treatment runs to the end of the conversation)'
                )
            suffix_len = entry['shared_suffix_len']
            if not isinstance(suffix_len, int) or isinstance(suffix_len, bool) or suffix_len < 0:
                raise ReplayError(f'moments[{idx}].shared_suffix_len must be a non-negative integer')
            if (suffix_len > 0) != has_suffix_sha:
                raise ReplayError(
                    f'moments[{idx}] must specify shared_suffix_sha256 iff shared_suffix_len > 0'
                )

            arm_messages: dict[str, list[dict]] = {}
            arm_digests: dict[str, str] = {}
            for arm in declared_arms:
                spec = arms_obj[arm]
                if not isinstance(spec, dict):
                    raise ReplayError(f'moments[{idx}].arms.{arm} must be an object')
                msgs, digest = _load_frozen_messages(spec, manifest_dir, allowed_roots, f'moments[{idx}].arms.{arm}')
                arm_messages[arm] = msgs
                arm_digests[arm] = digest

            prefix_sha = _check_hex64(entry['shared_prefix_sha256'], f'moments[{idx}].shared_prefix_sha256')
            _check_shared_prefix(arm_messages, prefix_len, prefix_sha, f'moments[{idx}]')
            if has_suffix_sha:
                suffix_sha = _check_hex64(entry['shared_suffix_sha256'], f'moments[{idx}].shared_suffix_sha256')
                _check_shared_suffix(arm_messages, prefix_len, suffix_len, suffix_sha, f'moments[{idx}]')

            exposures: dict[str, dict] = {}
            for arm in declared_arms:
                spec = arms_obj[arm]
                msgs = arm_messages[arm]
                end_idx = len(msgs) - suffix_len if suffix_len else len(msgs)
                if end_idx <= prefix_len:
                    raise ReplayError(f'moments[{idx}].arms.{arm} has an empty bounded treatment span')
                treatment_msgs = msgs[prefix_len:end_idx]
                treatment_chars, treatment_tokens = _messages_size(treatment_msgs)
                msg_chars, msg_tokens = _messages_size(msgs)
                exposure_entry: dict[str, Any] = {
                    'source': 'bounded_treatment_span',
                    'prefix_len': prefix_len,
                    'suffix_len': suffix_len,
                    'chars': treatment_chars,
                    'tokens': treatment_tokens,
                    'message_chars': msg_chars,
                    'message_tokens': msg_tokens,
                }
                if 'exposure_text' in spec:
                    exp_text = spec['exposure_text']
                    if not isinstance(exp_text, str):
                        raise ReplayError(f'moments[{idx}].arms.{arm}.exposure_text must be a string')
                    if 'exposure_sha256' in spec:
                        exp_expected = _check_hex64(spec['exposure_sha256'], f'moments[{idx}].arms.{arm}.exposure_sha256')
                        if _sha256_text(exp_text) != exp_expected:
                            raise ReplayError(f'moments[{idx}].arms.{arm}.exposure_text SHA-256 mismatch')
                    joined_treatment = '\n'.join(_message_text(msg) for msg in treatment_msgs)
                    if exp_text not in joined_treatment:
                        raise ReplayError(
                            f'moments[{idx}].arms.{arm}.exposure_text does not appear in dispatched treatment span'
                        )
                    exposure_entry['exposure_text_chars'] = chars(exp_text)
                exposures[arm] = exposure_entry

            lm = _check_length_match(mid, exposures, validated_lm_cfg)
            all_violations.extend(lm['violations'])
            parsed_moments.append({
                'id': mid,
                'continuation_mode': entry.get('continuation_mode'),
                'require_tool_call': bool(entry.get('require_tool_call', False)),
                'arms': arm_messages,
                'arm_digests': arm_digests,
                'exposures': exposures,
                'length_match': lm,
            })
        if all_violations:
            raise ReplayError('length-match check failed: ' + '; '.join(all_violations))
        return {
            'schema': MANIFEST_SCHEMA,
            'mode': mode,
            'id': manifest_id,
            'lineage_key': lineage_key,
            'manifest_path': str(path),
            'manifest_sha256': manifest_sha256,
            'route': copy.deepcopy(route),
            'tools': tools,
            'tool_schemas': tool_schemas,
            'tools_sha256': tools_sha256,
            'request_defaults': request_defaults,
            'max_payload_bytes': max_payload_bytes,
            'rubric_text': rubric_text,
            'rubric_sha256': rubric_sha256,
            'freezes': verified_freezes,
            'seed': seed,
            'blind_seed': blind_seed,
            'blind_forbidden_terms': blind_forbidden_terms,
            'arms': list(declared_arms),
            'length_match_config': validated_lm_cfg,
            'moments': parsed_moments,
            'require_tool_call': bool(raw.get('require_tool_call', False)),
        }

    # image-cap mode
    if 'shared_session' not in raw or not isinstance(raw['shared_session'], bool):
        raise ReplayError('shared_session must be a boolean')
    shared_session = raw['shared_session']
    caps = caps_override if caps_override is not None else raw.get('max_context_images')
    if (not isinstance(caps, list) or not caps
            or not all(isinstance(c, int) and not isinstance(c, bool) and c > 0 for c in caps)
            or len(set(caps)) != len(caps)):
        raise ReplayError('image-cap mode requires distinct positive integer max_context_images caps')
    wire_codec = raw.get('wire_codec', 'lossless_webp')
    if wire_codec not in WIRE_CODECS:
        raise ReplayError(f'unsupported wire_codec {wire_codec!r}; expected one of {sorted(WIRE_CODECS)}')
    eviction_policy = raw.get('eviction_policy', 'host_block')
    if eviction_policy not in EVICTION_POLICIES:
        raise ReplayError(f'unsupported eviction_policy {eviction_policy!r}; expected one of {sorted(EVICTION_POLICIES)}')
    if eviction_policy == 'host_block' and 'context_image_block' not in raw:
        raise ReplayError('image-cap manifests using eviction_policy="host_block" must declare explicit context_image_block')
    context_image_block = raw.get('context_image_block', 1)
    if (not isinstance(context_image_block, int) or isinstance(context_image_block, bool)
            or context_image_block <= 0):
        raise ReplayError('context_image_block must be a positive integer')
    if eviction_policy == 'host_block' and any(context_image_block > cap for cap in caps):
        raise ReplayError('context_image_block must not exceed any configured max_context_images cap')
    allow_identical_arms = raw.get('allow_identical_arms', False)
    if not isinstance(allow_identical_arms, bool):
        raise ReplayError('allow_identical_arms must be a boolean')
    schedule = raw.get('schedule', 'balanced')
    if schedule not in IMAGE_SCHEDULES:
        raise ReplayError(f'unsupported schedule {schedule!r}; expected one of {sorted(IMAGE_SCHEDULES)}')
    cache_groups_raw = raw.get('cache_groups')
    if cache_groups_raw is None:
        cache_groups = ['cold', 'warm'] if schedule == 'balanced' else ['unspecified']
    else:
        if (not isinstance(cache_groups_raw, list) or not cache_groups_raw
                or not all(isinstance(g, str) and g in CACHE_GROUPS for g in cache_groups_raw)
                or len(set(cache_groups_raw)) != len(cache_groups_raw)):
            raise ReplayError(f'cache_groups must be distinct entries from {sorted(CACHE_GROUPS)}')
        cache_groups = list(cache_groups_raw)
    if seed is not None and (not isinstance(seed, int) or isinstance(seed, bool)):
        raise ReplayError('seed must be an integer')
    for idx, entry in enumerate(moments_raw):
        if not isinstance(entry, dict):
            raise ReplayError(f'moments[{idx}] must be an object')
        mid = _check_id(entry.get('id'), f'moments[{idx}].id')
        if mid in seen_moment_ids:
            raise ReplayError(f'duplicate moment id {mid!r}')
        seen_moment_ids.add(mid)
        msgs, digest = _load_frozen_messages(entry, manifest_dir, allowed_roots, f'moments[{idx}]')
        if 'prefix_sha256' in entry:
            if 'prefix_len' not in entry:
                raise ReplayError(f'moments[{idx}] must specify prefix_len alongside prefix_sha256')
            prefix_sha = _check_hex64(entry['prefix_sha256'], f'moments[{idx}].prefix_sha256')
            _check_shared_prefix({'moment': msgs}, entry['prefix_len'], prefix_sha, f'moments[{idx}]')
        image_metadata = entry.get('image_metadata')
        if image_metadata is not None:
            if not isinstance(image_metadata, list) or not all(isinstance(item, dict) for item in image_metadata):
                raise ReplayError(f'moments[{idx}].image_metadata must be a list of objects')
        parsed_moments.append({
            'id': mid,
            'continuation_mode': entry.get('continuation_mode'),
            'require_tool_call': bool(entry.get('require_tool_call', raw.get('require_tool_call', True))),
            'messages': msgs,
            'messages_sha256': digest,
            'image_metadata': copy.deepcopy(image_metadata),
        })
    return {
        'schema': MANIFEST_SCHEMA,
        'mode': mode,
        'id': manifest_id,
        'lineage_key': lineage_key,
        'manifest_path': str(path),
        'manifest_sha256': manifest_sha256,
        'route': copy.deepcopy(route),
        'tools': tools,
        'tool_schemas': tool_schemas,
        'tools_sha256': tools_sha256,
        'request_defaults': request_defaults,
        'max_payload_bytes': max_payload_bytes,
        'rubric_text': rubric_text,
        'rubric_sha256': rubric_sha256,
        'freezes': verified_freezes,
        'seed': 0 if seed is None else seed,
        'caps': list(caps),
        'context_image_block': context_image_block,
        'eviction_policy': eviction_policy,
        'allow_identical_arms': allow_identical_arms,
        'schedule': schedule,
        'cache_groups': cache_groups,
        'shared_session': shared_session,
        'wire_codec': wire_codec,
        'moments': parsed_moments,
        'require_tool_call': bool(raw.get('require_tool_call', True)),
    }


@dataclass
class _ImageSlot:
    message_index: int
    content_index: int
    is_carrier: bool
    preceding_tool_indices: list[int]
    tool_call_id: str
    image_index: int
    source_id: str | None
    mime_type: str
    raw_bytes: bytes
    raw_sha256: str
    canonical_sha256: str
    protected: bool


def _parse_data_image_url(url: object) -> tuple[str, bytes] | None:
    if not isinstance(url, str):
        return None
    match = _DATA_IMAGE_URL.fullmatch(url)
    if match is None:
        return None
    mime_type, encoded = match.group(1), match.group(2)
    try:
        raw = base64.b64decode(encoded, validate=True)
    except ValueError as exc:
        raise ReplayError('malformed base64 inline image data URL') from exc
    return mime_type, raw


def _is_carrier_message(message: dict) -> bool:
    content = message.get('content')
    return (
        message.get('role') == 'user'
        and isinstance(content, list)
        and bool(content)
        and isinstance(content[0], dict)
        and content[0].get('type') == 'text'
        and content[0].get('text') == CARRIER_TEXT
    )


def _extract_source_id_hint(text: str) -> str | None:
    match = _SOURCE_ID_HINT.search(text)
    if not match:
        return None
    return match.group(1) or match.group(2)


def _latest_tool_batch_start(messages: list[dict]) -> int:
    for idx in range(len(messages) - 1, -1, -1):
        msg = messages[idx]
        if msg.get('role') == 'assistant' and msg.get('tool_calls'):
            return idx
    return -1


def _collect_image_slots(messages: list[dict], image_metadata: list[dict] | None) -> list[_ImageSlot]:
    slots: list[_ImageSlot] = []
    latest_batch = _latest_tool_batch_start(messages)
    seen_per_carrier: dict[int, set[tuple[str, int]]] = defaultdict(set)
    for m_idx, message in enumerate(messages):
        content = message.get('content')
        if not isinstance(content, list):
            continue
        is_carrier = _is_carrier_message(message)
        preceding_tools: list[int] = []
        preceding_by_call: dict[str, int] = {}
        if is_carrier:
            cursor = m_idx - 1
            while cursor >= 0 and messages[cursor].get('role') == 'tool':
                preceding_tools.append(cursor)
                cursor -= 1
            preceding_tools.reverse()
            for t_idx in preceding_tools:
                cid = messages[t_idx].get('tool_call_id')
                if isinstance(cid, str) and cid:
                    preceding_by_call[cid] = t_idx
        local_non_carrier_index = 0
        carrier_single_tool_index = 0
        for c_idx, part in enumerate(content):
            if not isinstance(part, dict) or part.get('type') != 'image_url':
                continue
            image_url = part.get('image_url')
            url = image_url.get('url') if isinstance(image_url, dict) else image_url
            parsed = _parse_data_image_url(url)
            if parsed is None:
                continue
            mime_type, raw_bytes = parsed
            raw_sha = _sha256_bytes(raw_bytes)
            meta = image_metadata[len(slots)] if image_metadata and len(slots) < len(image_metadata) else None
            if image_metadata is not None:
                if meta is None:
                    raise ReplayError('image_metadata has fewer entries than inline images')
                tool_call_id = meta.get('tool_call_id')
                if not isinstance(tool_call_id, str) or not tool_call_id:
                    raise ReplayError('image_metadata.tool_call_id must be a non-empty string')
                image_index = meta.get('image_index')
                if not isinstance(image_index, int) or isinstance(image_index, bool) or image_index < 0:
                    raise ReplayError('image_metadata.image_index must be a non-negative integer')
                source_id = meta.get('source_id')
                if source_id is not None:
                    if not isinstance(source_id, str) or not source_id:
                        raise ReplayError('image_metadata.source_id must be a non-empty string or null')
                if is_carrier:
                    if tool_call_id not in preceding_by_call:
                        raise ReplayError(
                            f'image_metadata.tool_call_id {tool_call_id!r} does not match any preceding tool message '
                            f'for carrier message {m_idx}'
                        )
                    pair = (tool_call_id, image_index)
                    if pair in seen_per_carrier[m_idx]:
                        raise ReplayError(
                            f'duplicate image_metadata identity {pair!r} in carrier message {m_idx}'
                        )
                    seen_per_carrier[m_idx].add(pair)
                if is_carrier and len(preceding_tools) > 1 and 'canonical_sha256' not in meta:
                    raise ReplayError(
                        f'multi-result carrier message {m_idx} requires explicit canonical_sha256 '
                        f'for {tool_call_id!r}[{image_index}]'
                    )
                if 'wire_sha256' in meta:
                    expected_wire_sha = _check_hex64(meta['wire_sha256'], 'image_metadata.wire_sha256')
                    if expected_wire_sha != raw_sha:
                        raise ReplayError(
                            f'image_metadata.wire_sha256 mismatch for {tool_call_id!r}[{image_index}]'
                        )
                if 'canonical_sha256' in meta:
                    canonical_sha = _check_hex64(meta['canonical_sha256'], 'image_metadata.canonical_sha256')
                    if mime_type == 'image/png' and canonical_sha != raw_sha:
                        raise ReplayError(
                            f'image_metadata.canonical_sha256 mismatch for PNG {tool_call_id!r}[{image_index}]'
                        )
                elif mime_type == 'image/png':
                    canonical_sha = raw_sha
                else:
                    raise ReplayError(
                        f'non-PNG inline image {tool_call_id!r}[{image_index}] requires explicit canonical_sha256'
                    )
            else:
                if is_carrier:
                    if len(preceding_tools) != 1:
                        raise ReplayError(
                            f'carrier message {m_idx} has {len(preceding_tools)} preceding tool messages; '
                            'explicit image_metadata is required for unambiguous attribution'
                        )
                    tool_msg = messages[preceding_tools[0]]
                    tool_call_id = str(tool_msg.get('tool_call_id') or '')
                    if not tool_call_id:
                        raise ReplayError(f'preceding tool message {preceding_tools[0]} lacks tool_call_id')
                    source_id = _extract_source_id_hint(_message_text(tool_msg))
                    image_index = carrier_single_tool_index
                    carrier_single_tool_index += 1
                else:
                    tool_call_id = str(message.get('tool_call_id') or f'msg-{m_idx}')
                    source_id = _extract_source_id_hint(_message_text(message))
                    image_index = local_non_carrier_index
                    local_non_carrier_index += 1
                canonical_sha = raw_sha
            slots.append(_ImageSlot(
                message_index=m_idx,
                content_index=c_idx,
                is_carrier=is_carrier,
                preceding_tool_indices=preceding_tools,
                tool_call_id=tool_call_id,
                image_index=image_index,
                source_id=source_id,
                mime_type=mime_type,
                raw_bytes=raw_bytes,
                raw_sha256=raw_sha,
                canonical_sha256=canonical_sha,
                protected=(latest_batch >= 0 and m_idx >= latest_batch),
            ))
    if image_metadata is not None and len(image_metadata) != len(slots):
        raise ReplayError(f'image_metadata length ({len(image_metadata)}) != inline image count ({len(slots)})')
    return slots


def _place_marker_in_tool_message(
    message: dict,
    image_index: int,
    marker_text: str,
    replace_placeholder: bool,
) -> None:
    """Place omission marker at the original `image_reference` position when present."""
    content = message.get('content')
    if isinstance(content, list):
        for pos, item in enumerate(content):
            if (isinstance(item, dict)
                    and item.get('type') == 'image_reference'
                    and item.get('image_index') == image_index):
                content[pos] = {'type': 'text', 'text': marker_text}
                return
        if replace_placeholder and len(content) == 1 and content[0] == {'type': 'text', 'text': '(see attached image)'}:
            message['content'] = [{'type': 'text', 'text': marker_text}]
        else:
            content.append({'type': 'text', 'text': marker_text})
        return
    if isinstance(content, str):
        stripped = content.strip()
        if replace_placeholder and stripped in ('', '(see attached image)'):
            message['content'] = marker_text
        elif stripped:
            message['content'] = f'{content}\n{marker_text}'
        else:
            message['content'] = marker_text
        return
    message['content'] = marker_text


def project_messages_for_image_cap(
    messages: list[dict],
    max_context_images: int,
    *,
    image_metadata: list[dict] | None = None,
    wire_codec: str = 'lossless_webp',
    eviction_policy: str = 'host_block',
    context_image_block: int = 1,
    webp_cache: dict[str, bytes | None] | None = None,
) -> tuple[list[dict], dict[str, Any]]:
    """Apply deterministic image retention and optional lossless WebP wire projection."""
    if wire_codec not in WIRE_CODECS:
        raise ReplayError(f'unsupported wire_codec {wire_codec!r}')
    if eviction_policy not in EVICTION_POLICIES:
        raise ReplayError(f'unsupported eviction_policy {eviction_policy!r}')
    if not isinstance(max_context_images, int) or isinstance(max_context_images, bool) or max_context_images <= 0:
        raise ReplayError('max_context_images must be a positive integer')
    if not isinstance(context_image_block, int) or isinstance(context_image_block, bool) or context_image_block <= 0:
        raise ReplayError('context_image_block must be a positive integer')
    projected = copy.deepcopy(messages)
    slots = _collect_image_slots(projected, image_metadata)
    total = len(slots)

    if eviction_policy == 'host_block':
        if context_image_block > max_context_images:
            raise ReplayError('context_image_block must not exceed max_context_images')
        protected_count = sum(1 for slot in slots if slot.protected)
        if protected_count > max_context_images:
            raise ReplayError(
                f'protected latest tool batch has {protected_count} images, exceeding cap {max_context_images}'
            )
        overflow = max(0, total - max_context_images)
        omitted_count = min(((overflow + context_image_block - 1) // context_image_block) * context_image_block,
                            total - protected_count)
        removable_indices = [idx for idx, slot in enumerate(slots) if not slot.protected]
        omitted_indices = set(removable_indices[:omitted_count])
    else:
        protected_count = 0
        omit_count = max(0, total - max_context_images)
        omitted_indices = set(range(omit_count))

    omitted_by_tool: dict[tuple[int, str], int] = defaultdict(int)
    total_by_tool: dict[tuple[int, str], int] = defaultdict(int)
    tool_lookup_by_carrier: dict[int, dict[str, int]] = {}
    for idx, slot in enumerate(slots):
        if slot.is_carrier and slot.preceding_tool_indices:
            mapping = tool_lookup_by_carrier.setdefault(slot.message_index, {
                str(projected[t_idx].get('tool_call_id') or ''): t_idx
                for t_idx in slot.preceding_tool_indices
                if projected[t_idx].get('tool_call_id')
            })
            if slot.tool_call_id in mapping:
                total_by_tool[(slot.message_index, slot.tool_call_id)] += 1
                if idx in omitted_indices:
                    omitted_by_tool[(slot.message_index, slot.tool_call_id)] += 1

    cache = webp_cache if webp_cache is not None else {}
    removed_content_indices: dict[int, set[int]] = defaultdict(set)
    marker_texts: list[str] = []
    sent_images = 0
    omitted_images = 0
    webp_images = 0
    png_images = 0
    other_images = 0
    transcoded_webp_images = 0

    for idx, slot in enumerate(slots):
        if idx in omitted_indices:
            omitted_images += 1
            marker_text = marker({
                'tool_call_id': slot.tool_call_id,
                'image_index': slot.image_index,
                'source_id': slot.source_id,
                'sha256': slot.canonical_sha256,
            })
            marker_texts.append(marker_text)
            mapping = tool_lookup_by_carrier.get(slot.message_index, {})
            if slot.is_carrier and slot.tool_call_id in mapping:
                target_idx = mapping[slot.tool_call_id]
                replace_placeholder = (
                    omitted_by_tool[(slot.message_index, slot.tool_call_id)]
                    == total_by_tool[(slot.message_index, slot.tool_call_id)]
                )
                _place_marker_in_tool_message(projected[target_idx], slot.image_index, marker_text, replace_placeholder)
                removed_content_indices[slot.message_index].add(slot.content_index)
            else:
                projected[slot.message_index]['content'][slot.content_index] = {'type': 'text', 'text': marker_text}
            continue

        sent_images += 1
        final_mime = slot.mime_type
        final_bytes = slot.raw_bytes
        if wire_codec == 'lossless_webp' and slot.mime_type == 'image/png':
            # Key encoder cache strictly by SHA-256 of the verified source bytes.
            if slot.raw_sha256 not in cache:
                cache[slot.raw_sha256] = lossless_webp(slot.raw_bytes)
            encoded = cache[slot.raw_sha256]
            if encoded is not None:
                final_mime = 'image/webp'
                final_bytes = encoded
                transcoded_webp_images += 1
                part = projected[slot.message_index]['content'][slot.content_index]
                part['image_url'] = {
                    **(part['image_url'] if isinstance(part.get('image_url'), dict) else {}),
                    'url': f'data:image/webp;base64,{base64.b64encode(final_bytes).decode("ascii")}',
                }
        if final_mime == 'image/webp':
            webp_images += 1
        elif final_mime == 'image/png':
            png_images += 1
        else:
            other_images += 1

    final_messages: list[dict] = []
    for m_idx, message in enumerate(projected):
        if m_idx in removed_content_indices:
            drop = removed_content_indices[m_idx]
            kept = [part for c_idx, part in enumerate(message['content']) if c_idx not in drop]
            if _is_carrier_message(message) and not any(
                isinstance(part, dict) and part.get('type') == 'image_url' for part in kept
            ):
                continue
            message['content'] = kept
        final_messages.append(message)

    stats = {
        'input_images': total,
        'protected_images': protected_count,
        'max_context_images': max_context_images,
        'eviction_policy': eviction_policy,
        'context_image_block': context_image_block,
        'sent_images': sent_images,
        'omitted_images': omitted_images,
        'webp_images': webp_images,
        'png_images': png_images,
        'other_images': other_images,
        'transcoded_webp_images': transcoded_webp_images,
        'markers': marker_texts,
    }
    return final_messages, stats


def _count_wire_images(messages: list[dict]) -> dict[str, int]:
    sent = webp = png = other = 0
    for message in messages:
        content = message.get('content')
        if not isinstance(content, list):
            continue
        for part in content:
            if not isinstance(part, dict) or part.get('type') != 'image_url':
                continue
            image_url = part.get('image_url')
            url = image_url.get('url') if isinstance(image_url, dict) else image_url
            parsed = _parse_data_image_url(url)
            if parsed is None:
                continue
            sent += 1
            if parsed[0] == 'image/webp':
                webp += 1
            elif parsed[0] == 'image/png':
                png += 1
            else:
                other += 1
    return {'sent_images': sent, 'webp_images': webp, 'png_images': png, 'other_images': other}


def _contains_image_reference(messages: list[dict]) -> bool:
    for msg in messages:
        content = msg.get('content')
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get('type') == 'image_reference':
                    return True
    return False


def _apply_reasoning_defaults(
    payload: dict[str, Any],
    route_cfg: dict,
    provider: Provider,
    defaults: dict,
    *,
    require_explicit_effort: bool = False,
) -> None:
    reasoning_keys = [key for key in ('effort', 'reasoning', 'reasoning_effort') if key in defaults]
    if len(reasoning_keys) > 1:
        raise ReplayError(
            f'conflicting reasoning fields in request_defaults: {", ".join(sorted(reasoning_keys))}'
        )
    level_map = route_cfg['model'].get('thinkingLevelMap')
    must_specify = require_explicit_effort or isinstance(level_map, dict)
    if must_specify and not reasoning_keys:
        raise ReplayError(
            'explicit reasoning effort is required (set request_defaults.effort, reasoning, or reasoning_effort)'
        )
    if 'effort' in defaults:
        effort = defaults['effort']
        if not isinstance(effort, str) or not effort:
            raise ReplayError('request_defaults.effort must be a non-empty string')
        if not isinstance(level_map, dict) or effort not in level_map or level_map[effort] is None:
            raise ReplayError(f'effort {effort!r} is not supported by route thinkingLevelMap')
        mapped = level_map[effort]
        if not isinstance(mapped, str) or not mapped.strip():
            raise ReplayError(f'effort {effort!r} maps to invalid non-string or blank value {mapped!r}')
        if 'reasoning' in provider.fields:
            payload['reasoning'] = {'effort': mapped}
        elif 'reasoning_effort' in provider.fields:
            payload['reasoning_effort'] = mapped
        else:
            raise ReplayError(f'provider {provider.name!r} has no supported reasoning effort field')
    elif 'reasoning' in defaults:
        reasoning_val = defaults['reasoning']
        if not isinstance(reasoning_val, dict) or not isinstance(reasoning_val.get('effort'), str) or not reasoning_val['effort']:
            raise ReplayError('request_defaults.reasoning must be an object with a non-empty string effort')
    elif 'reasoning_effort' in defaults:
        effort_val = defaults['reasoning_effort']
        if not isinstance(effort_val, str) or not effort_val:
            raise ReplayError('request_defaults.reasoning_effort must be a non-empty string')

    for key, value in defaults.items():
        if key in ('max_output_tokens', 'effort'):
            continue
        if key not in provider.fields:
            raise ReplayError(f'request_defaults field {key!r} is not supported by provider {provider.name!r}')
        payload[key] = copy.deepcopy(value)


def _build_request_payload(
    route_cfg: dict,
    provider: Provider,
    routing: dict | None,
    tools: list[dict],
    messages: list[dict],
    request_defaults: dict,
    *,
    max_payload_bytes: int,
    require_explicit_effort: bool = False,
) -> tuple[dict, bytes, str, int, str]:
    """Serialize pre-broker payload, enforce post-broker byte limit, and project expected post-broker digest."""
    if _contains_image_reference(messages):
        raise ReplayError('wire payload must not contain unresolved image_reference blocks')
    model = route_cfg['model']
    max_tokens = request_defaults.get('max_output_tokens', model['maxTokens'])
    if not isinstance(max_tokens, int) or isinstance(max_tokens, bool) or not 0 < max_tokens <= model['maxTokens']:
        raise ReplayError(f'max_output_tokens must be an integer in 1..{model["maxTokens"]}')
    payload: dict[str, Any] = {
        'model': model['id'],
        'messages': messages,
        'tools': tools,
        provider.output_field: max_tokens,
    }
    if 'service_tier' in provider.fields and 'service_tier' in route_cfg:
        payload['service_tier'] = route_cfg['service_tier']
    if routing is not None and 'provider' in provider.fields:
        payload['provider'] = copy.deepcopy(routing)
    payload.setdefault('stream', True)
    _apply_reasoning_defaults(
        payload,
        route_cfg,
        provider,
        request_defaults,
        require_explicit_effort=require_explicit_effort,
    )
    if payload.get('stream') and 'stream_options' in provider.fields and 'stream_options' not in payload:
        payload['stream_options'] = {'include_usage': True}
    if (reason := provider_request_refusal(provider, payload)) is not None:
        raise ReplayError(f'request rejected by provider policy before dispatch: {reason}')
    body = json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    post_payload = copy.deepcopy(payload)
    if routing is not None:
        post_payload['provider'] = copy.deepcopy(routing)
    post_payload.update(copy.deepcopy(provider.fixed_fields))
    post_body = json.dumps(post_payload, separators=(',', ':')).encode('utf-8')
    if len(body) > max_payload_bytes:
        raise ReplayError(f'pre-broker request ({len(body)} bytes) exceeds max_payload_bytes ({max_payload_bytes})')
    if len(post_body) > max_payload_bytes:
        raise ReplayError(
            f'expected post-broker request ({len(post_body)} bytes) exceeds max_payload_bytes ({max_payload_bytes})'
        )
    if len(body) > BROKER_MAX_BODY or len(post_body) > BROKER_MAX_BODY:
        raise ReplayError(
            f'request ({max(len(body), len(post_body))} bytes) exceeds broker ingress limit ({BROKER_MAX_BODY})'
        )
    return payload, body, _sha256_bytes(body), len(post_body), _sha256_bytes(post_body)


def _decode_response(content_type: str, body: bytes, provider: Provider) -> dict[str, Any]:
    """Decode a chat-completions JSON or SSE response into normalized fields."""
    is_sse = 'text/event-stream' in (content_type or '').lower()
    text_parts: list[str] = []
    thinking_chars = 0
    tool_calls_by_index: dict[int, dict[str, Any]] = {}
    flat_tool_calls: list[dict[str, Any]] = []
    stop_reason: str | None = None
    backend_model: str | None = None
    reported_provider: str | None = None
    applied_service_tier: str | None = None
    response_id: str | None = None
    error_obj: dict | None = None

    decode_errors: list[str] = []
    sse_done = False
    sse_malformed_frames = 0
    sse_saw_error = False
    if is_sse and body:
        try:
            text_body = body.decode('utf-8')
        except UnicodeDecodeError:
            sse_malformed_frames += 1
            text_body = ''
        if text_body:
            # Split SSE frames on blank lines after normalizing CRLF/CR line endings.
            # Per SSE framing, only blank-line-terminated segments are dispatched events.
            normalized_sse = text_body.replace('\r\n', '\n').replace('\r', '\n')
            raw_frames = normalized_sse.split('\n\n')
            for frame in raw_frames[:-1]:
                frame_lines = frame.split('\n')
                try:
                    if sse_event_kind((frame + '\n\n').encode('utf-8')) == 'error':
                        sse_saw_error = True
                except RecursionError:
                    sse_malformed_frames += 1
                    continue
                data_lines = [
                    line[5:].lstrip(' ')
                    for line in frame_lines
                    if line.startswith('data:')
                ]
                if not data_lines:
                    continue
                payload_str = '\n'.join(data_lines)
                if payload_str == '[DONE]':
                    sse_done = True
                    continue
                try:
                    parsed = strict_loads(payload_str, error=ValueError)
                except (ValueError, RecursionError):
                    sse_malformed_frames += 1
                    continue
                if not isinstance(parsed, dict):
                    sse_malformed_frames += 1
            if any(line.startswith('data:') for line in raw_frames[-1].split('\n')):
                sse_malformed_frames += 1
    if body and error_obj is None and provider.response_error is not None:
        try:
            detected_err = provider.response_error(body)
        except RecursionError:
            detected_err = None
        if isinstance(detected_err, dict):
            error_obj = {'code': detected_err.get('error_type') or detected_err.get('kind') or 'provider-error-event'}
    events = list(response_events(body)) if body else []
    for event in events:
        if isinstance(event.get('id'), str) and response_id is None:
            response_id = event['id']
        if isinstance(event.get('model'), str):
            backend_model = event['model']
        if isinstance(event.get('provider'), str):
            reported_provider = event['provider']
        if isinstance(event.get('service_tier'), str):
            applied_service_tier = event['service_tier']
        if 'error' in event and event['error'] is not None and error_obj is None:
            raw_err = event['error']
            if isinstance(raw_err, dict):
                error_obj = raw_err
            else:
                error_obj = {'code': (raw_err if isinstance(raw_err, str) and raw_err.strip() else 'provider-error-event')}
        choices = event.get('choices')
        if not isinstance(choices, list):
            continue
        for choice in choices:
            if not isinstance(choice, dict):
                continue
            raw_finish = choice.get('finish_reason')
            if raw_finish is not None:
                if isinstance(raw_finish, str) and raw_finish.strip():
                    stop_reason = raw_finish
                else:
                    decode_errors.append(f'invalid-finish-reason:{type(raw_finish).__name__}')
            container = choice.get('delta') if is_sse else choice.get('message')
            if not isinstance(container, dict):
                container = choice.get('message') if isinstance(choice.get('message'), dict) else {}
            content = container.get('content')
            if isinstance(content, str) and content:
                text_parts.append(content)
            elif isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and part.get('type') == 'text' and isinstance(part.get('text'), str):
                        text_parts.append(part['text'])
            for field_name in ('reasoning', 'reasoning_content', 'reasoning_text'):
                val = container.get(field_name)
                if isinstance(val, str):
                    thinking_chars += len(val)
            calls = container.get('tool_calls')
            if not isinstance(calls, list):
                continue
            if is_sse:
                for pos, call in enumerate(calls):
                    if not isinstance(call, dict):
                        decode_errors.append(f'malformed-tool-call-delta:{type(call).__name__}')
                        continue
                    raw_idx = call.get('index', pos)
                    if type(raw_idx) is not int or raw_idx < 0:
                        decode_errors.append(f'invalid-tool-call-index:{type(raw_idx).__name__}')
                        continue
                    entry = tool_calls_by_index.setdefault(raw_idx, {'id': None, 'name': '', 'arguments_raw': ''})
                    if isinstance(call.get('id'), str):
                        entry['id'] = call['id']
                    fn = call.get('function')
                    if isinstance(fn, dict):
                        if isinstance(fn.get('name'), str):
                            entry['name'] += fn['name']
                        if isinstance(fn.get('arguments'), str):
                            entry['arguments_raw'] += fn['arguments']
            else:
                for call in calls:
                    if not isinstance(call, dict):
                        continue
                    fn = call.get('function') if isinstance(call.get('function'), dict) else {}
                    flat_tool_calls.append({
                        'id': call.get('id'),
                        'name': fn.get('name', ''),
                        'arguments_raw': fn.get('arguments', ''),
                    })

    raw_calls = (
        [tool_calls_by_index[idx] for idx in sorted(tool_calls_by_index)]
        if is_sse
        else flat_tool_calls
    )
    tool_calls: list[dict[str, Any]] = []
    for call in raw_calls:
        raw_args = call['arguments_raw']
        parse_error = None
        parsed_args: Any = None
        if isinstance(raw_args, dict):
            parsed_args = raw_args
        elif isinstance(raw_args, str):
            if not raw_args.strip():
                parse_error = 'empty-arguments-string'
            else:
                try:
                    parsed_args = strict_loads(raw_args, error=ValueError)
                except ValueError as exc:
                    parse_error = f'invalid-json: {exc}'
        else:
            parse_error = f'unexpected-arguments-type: {type(raw_args).__name__}'
        tool_calls.append({
            'id': call['id'],
            'name': call['name'],
            'arguments': parsed_args,
            'arguments_raw': raw_args if isinstance(raw_args, str) else canonical(raw_args),
            'parse_error': parse_error,
        })

    usage_records = list(usage_events(body)) if body else []
    merged_usage: dict[str, int] = token_usage(usage_records)
    raw_usage: dict[str, Any] | None = None
    prompt_tokens: int | None = None
    cached_tokens: int | None = None
    completion_tokens: int | None = None
    reported_cost: Decimal | None = None

    if usage_records:
        def _json_safe(value: Any) -> Any:
            if isinstance(value, Decimal):
                return float(value)
            if isinstance(value, dict):
                return {k: _json_safe(v) for k, v in value.items()}
            if isinstance(value, list):
                return [_json_safe(item) for item in value]
            return value

        try:
            raw_usage = _json_safe(usage_records[-1])
        except RecursionError:
            decode_errors.append('usage-recursion-error')
            raw_usage = None
        if 'prompt_tokens' in merged_usage:
            prompt_tokens = merged_usage['prompt_tokens']
        elif 'input_tokens' in merged_usage:
            prompt_tokens = (
                merged_usage['input_tokens']
                + merged_usage.get('cache_read_input_tokens', 0)
                + merged_usage.get('cache_creation_input_tokens', 0)
            )
        completion_tokens = merged_usage.get('completion_tokens', merged_usage.get('output_tokens'))
        for record in usage_records:
            details = record.get('prompt_tokens_details')
            if isinstance(details, dict) and type(details.get('cached_tokens')) is int and details['cached_tokens'] >= 0:
                cached_tokens = max(cached_tokens or 0, details['cached_tokens'])
            elif type(record.get('cached_tokens')) is int and record['cached_tokens'] >= 0:
                cached_tokens = max(cached_tokens or 0, record['cached_tokens'])
            elif type(record.get('cache_read_input_tokens')) is int and record['cache_read_input_tokens'] >= 0:
                cached_tokens = max(cached_tokens or 0, record['cache_read_input_tokens'])
            if provider.usage_cost is not None:
                try:
                    cost = provider.usage_cost(record)
                    if cost is not None:
                        reported_cost = cost if reported_cost is None else max(reported_cost, cost)
                except (ValueError, ArithmeticError):
                    pass
        if prompt_tokens is not None and cached_tokens is None:
            cached_tokens = 0

    if sse_saw_error and error_obj is None:
        error_obj = {'code': 'provider-error-event'}
    return {
        'backend_model': backend_model,
        'reported_provider': reported_provider,
        'applied_service_tier': applied_service_tier,
        'provider_response_id': response_id,
        'stop_reason': stop_reason,
        'tool_calls': tool_calls,
        'text_parts': text_parts,
        'thinking_chars': thinking_chars,
        'raw_usage': raw_usage,
        'prompt_tokens': prompt_tokens,
        'cached_tokens': cached_tokens,
        'completion_tokens': completion_tokens,
        'reported_cost_usd': None if reported_cost is None else format_usd(reported_cost),
        'is_sse': is_sse,
        'sse_done': sse_done,
        'sse_malformed_frames': sse_malformed_frames,
        'decode_errors': decode_errors,
        'error': (
            str(error_obj.get('code') or error_obj.get('type') or 'provider-error')
            if error_obj is not None
            else ('; '.join(decode_errors) if decode_errors else None)
        ),
    }


def validate_tool_calls(
    tool_calls: list[dict[str, Any]],
    tool_schemas: dict[str, dict],
    *,
    require_tool_call: bool = True,
) -> tuple[bool, list[str]]:
    """Validate decoded tool calls against frozen JSON Schemas with offline-only `$ref` resolution."""
    errors: list[str] = []
    if not tool_calls:
        if require_tool_call:
            errors.append('no-tool-call')
        return (not errors), errors
    for idx, call in enumerate(tool_calls):
        name = call.get('name')
        if not isinstance(name, str) or name not in tool_schemas:
            errors.append(f'tool_calls[{idx}]: unknown tool {name!r}')
            continue
        if call.get('parse_error'):
            errors.append(f'tool_calls[{idx}] ({name}): {call["parse_error"]}')
            continue
        args = call.get('arguments')
        if not isinstance(args, dict):
            errors.append(f'tool_calls[{idx}] ({name}): arguments must be a JSON object')
            continue
        validator = jsonschema.Draft202012Validator(tool_schemas[name], registry=_OFFLINE_SCHEMA_REGISTRY)
        try:
            for err in sorted(validator.iter_errors(args), key=lambda e: list(e.absolute_path)):
                loc = '.'.join(str(part) for part in err.absolute_path) or '<root>'
                errors.append(f'tool_calls[{idx}] ({name}) {loc}: {err.message}')
        except Unresolvable as exc:
            errors.append(f'tool_calls[{idx}] ({name}): unresolvable offline $ref {exc.ref!r}')
    return (not errors), errors


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    position = fraction * (len(ordered) - 1)
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    weight = position - low
    return round(ordered[low] * (1.0 - weight) + ordered[high] * weight, 2)


def _send_via_broker(
    broker_url: str,
    route_path: str,
    body: bytes,
    *,
    actor_id: str,
    request_id: str,
    timeout_seconds: float,
) -> dict[str, Any]:
    """Send one request through the loopback broker with incremental SSE TTFT tracking."""
    host, port, cap_path = validate_broker_url(broker_url)
    started = time.monotonic()
    conn = http.client.HTTPConnection(host, port, timeout=timeout_seconds)
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'text/event-stream, application/json',
        'Content-Length': str(len(body)),
        ACTOR_HEADER: actor_id,
        REQUEST_HEADER: request_id,
    }
    status: int | None = None
    content_type = ''
    broker_refusal: str | None = None
    upstream_dispatched: bool | None = None
    headers_ms: float | None = None
    ttft_ms: float | None = None
    chunks: list[bytes] = []
    transport_error: str | None = None
    try:
        conn.request('POST', cap_path + route_path, body=body, headers=headers)
        response = conn.getresponse()
        headers_ms = round((time.monotonic() - started) * 1000.0, 2)
        status = response.status
        content_type = response.getheader('content-type') or ''
        broker_refusal = response.getheader(REFUSAL_HEADER)
        dispatched_hdr = response.getheader(DISPATCHED_HEADER)
        upstream_dispatched = False if dispatched_hdr == '0' else (True if dispatched_hdr == '1' else status != 402)
        is_sse = 'text/event-stream' in content_type.lower()
        if is_sse:
            # Incremental CR/LF/CRLF SSE framing matching tools/spend_broker.py.
            partial = bytearray()
            frame = bytearray()
            trailing_cr = False
            while True:
                chunk = response.read1(4096)
                if not chunk:
                    if partial:
                        frame.extend(partial + b'\n')
                        partial.clear()
                    if frame and ttft_ms is None and sse_event_kind(bytes(frame)) == 'progress':
                        ttft_ms = round((time.monotonic() - started) * 1000.0, 2)
                    break
                chunks.append(chunk)
                data = chunk[1:] if trailing_cr and chunk.startswith(b'\n') else chunk
                trailing_cr = chunk.endswith(b'\r')
                *lines, tail = _SSE_LINE_ENDING.split(data)
                if lines and partial:
                    partial.extend(lines[0])
                    lines[0] = partial
                    partial = bytearray()
                partial.extend(tail)
                for item in lines:
                    if item:
                        frame.extend(item + b'\n')
                    elif frame:
                        if ttft_ms is None and sse_event_kind(bytes(frame)) == 'progress':
                            ttft_ms = round((time.monotonic() - started) * 1000.0, 2)
                        frame.clear()
        else:
            while True:
                chunk = response.read(65536)
                if not chunk:
                    break
                if ttft_ms is None:
                    ttft_ms = round((time.monotonic() - started) * 1000.0, 2)
                chunks.append(chunk)
    except http.client.IncompleteRead as exc:
        if exc.partial:
            chunks.append(exc.partial)
        transport_error = 'IncompleteRead'
    except (OSError, http.client.HTTPException) as exc:
        transport_error = type(exc).__name__
    finally:
        conn.close()
    total_ms = round((time.monotonic() - started) * 1000.0, 2)
    return {
        'http_status': status,
        'content_type': content_type,
        'broker_refusal': broker_refusal,
        'upstream_dispatched': upstream_dispatched,
        'body': b''.join(chunks),
        'headers_ms': headers_ms,
        'ttft_ms': ttft_ms,
        'total_ms': total_ms,
        'transport_error': transport_error,
    }


class StandInUpstream:
    """Local loopback `$0` stand-in chat-completions server for dry-run verification."""

    def __init__(self, responder: Callable[..., Any] | None = None):
        self._responder = responder or self._default_responder
        self.captured: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @staticmethod
    def _default_responder(payload: dict, _headers: dict[str, str], _path: str) -> tuple[int, dict[str, str], bytes]:
        model_id = payload.get('model', 'standin-model')
        call_args = json.dumps({
            'actions': [{'type': 'key', 'key': 'UP', 'modifiers': []}],
            'intent': 'standin',
        })
        usage = {
            'prompt_tokens': 1000,
            'completion_tokens': 20,
            'total_tokens': 1020,
            'prompt_tokens_details': {'cached_tokens': 500},
            'cost': 0,
        }
        if payload.get('stream'):
            chunks = [
                {
                    'id': 'standin-gen-1',
                    'model': model_id,
                    'provider': 'standin-provider',
                    'service_tier': payload.get('service_tier', 'default'),
                    'choices': [{
                        'index': 0,
                        'delta': {
                            'role': 'assistant',
                            'tool_calls': [{
                                'index': 0,
                                'id': 'call_standin_1',
                                'type': 'function',
                                'function': {'name': 'computer_input', 'arguments': call_args},
                            }],
                        },
                        'finish_reason': None,
                    }],
                },
                {
                    'id': 'standin-gen-1',
                    'model': model_id,
                    'provider': 'standin-provider',
                    'service_tier': payload.get('service_tier', 'default'),
                    'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'tool_calls'}],
                    'usage': usage,
                },
            ]
            body = (''.join(f'data: {json.dumps(chunk)}\n\n' for chunk in chunks) + 'data: [DONE]\n\n').encode('utf-8')
            return 200, {'Content-Type': 'text/event-stream'}, body
        body = json.dumps({
            'id': 'standin-gen-1',
            'model': model_id,
            'provider': 'standin-provider',
            'service_tier': payload.get('service_tier', 'default'),
            'choices': [{
                'index': 0,
                'message': {
                    'role': 'assistant',
                    'tool_calls': [{
                        'id': 'call_standin_1',
                        'type': 'function',
                        'function': {'name': 'computer_input', 'arguments': call_args},
                    }],
                },
                'finish_reason': 'tool_calls',
            }],
            'usage': usage,
        }).encode('utf-8')
        return 200, {'Content-Type': 'application/json'}, body

    def capture_count(self) -> int:
        with self._lock:
            return len(self.captured)

    def latest_capture_since(self, index: int) -> dict[str, Any] | None:
        with self._lock:
            if len(self.captured) > index:
                return dict(self.captured[-1])
        return None

    def start(self) -> str:
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *_args):
                pass

            def do_POST(self):
                length = int(self.headers.get('Content-Length', '0'))
                raw = self.rfile.read(length)
                payload = json.loads(raw)
                header_map = {k.lower(): v for k, v in self.headers.items()}
                with outer._lock:
                    outer.captured.append({
                        'request_id': header_map.get(REQUEST_HEADER.lower()),
                        'path': self.path,
                        'model': payload.get('model'),
                        'service_tier': payload.get('service_tier'),
                        'has_provider_routing': 'provider' in payload,
                        'plugins': payload.get('plugins'),
                        'messages_len': len(payload.get('messages') or []),
                        'tools_len': len(payload.get('tools') or []),
                        'has_auth': bool(header_map.get('authorization') or header_map.get('x-api-key')),
                        'body_sha256': _sha256_bytes(raw),
                        'body_bytes': len(raw),
                        'messages': payload.get('messages'),
                        'tools': payload.get('tools'),
                    })
                result = outer._responder(payload, header_map, self.path)
                status, resp_headers, resp_body = result
                if callable(resp_body):
                    self.send_response(status)
                    for key, val in resp_headers.items():
                        self.send_header(key, val)
                    self.send_header('Connection', 'close')
                    self.end_headers()
                    resp_body(self.wfile)
                    self.close_connection = True
                    return
                self.send_response(status)
                for key, val in resp_headers.items():
                    self.send_header(key, val)
                self.send_header('Content-Length', str(len(resp_body)))
                self.send_header('Connection', 'close')
                self.end_headers()
                self.wfile.write(resp_body)
                self.close_connection = True

        self._server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return f'http://127.0.0.1:{self._server.server_port}'

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=5)
            self._thread = None


def _validate_cost_map(cost: object, label: str) -> dict[str, Decimal]:
    if not isinstance(cost, dict) or set(cost) != set(_COST_KEYS):
        raise ReplayError(f'{label} must specify exact cost keys {list(_COST_KEYS)}')
    out: dict[str, Decimal] = {}
    for key in _COST_KEYS:
        val = cost[key]
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val < 0:
            raise ReplayError(f'{label}.{key} must be a finite non-negative number')
        out[key] = Decimal(str(val))
    return out


def _validate_pinned_routing(route_cfg: dict, routing: object) -> None:
    if route_cfg.get('service_tier') != 'default':
        raise ReplayError('live replay requires explicit service_tier="default"')
    if not isinstance(routing, dict) or set(routing) != {'only', 'order', 'allow_fallbacks', 'require_parameters'}:
        raise ReplayError(
            'live replay routing must have exact keys only, order, allow_fallbacks, require_parameters'
        )
    if routing['allow_fallbacks'] is not False or routing['require_parameters'] is not True:
        raise ReplayError('live replay routing requires allow_fallbacks=false and require_parameters=true')
    only = routing['only']
    order = routing['order']
    if (not isinstance(only, list) or len(only) not in (1, 2) or len(set(only)) != len(only)
            or not all(isinstance(tag, str) and _ENDPOINT_TAG.fullmatch(tag) is not None for tag in only)):
        raise ReplayError('live replay routing.only must list 1 or 2 distinct valid endpoint tags')
    if not isinstance(order, list) or order != only:
        raise ReplayError('live replay routing.order must exactly match routing.only')
    endpoint_costs = route_cfg.get('endpoint_costs')
    if len(only) == 1:
        if endpoint_costs is not None:
            raise ReplayError('single-endpoint live replay requires endpoint_costs=null')
    else:
        if not isinstance(endpoint_costs, dict) or set(endpoint_costs) != set(only):
            raise ReplayError('dual-endpoint live replay requires endpoint_costs keyed exactly by routing.only')
        model_cost = _validate_cost_map(route_cfg['model'].get('cost'), 'route.model.cost')
        first_cost = _validate_cost_map(endpoint_costs[only[0]], f'route.endpoint_costs[{only[0]}]')
        second_cost = _validate_cost_map(endpoint_costs[only[1]], f'route.endpoint_costs[{only[1]}]')
        for key in _COST_KEYS:
            if model_cost[key] != max(first_cost[key], second_cost[key]):
                raise ReplayError(f'route.model.cost.{key} must equal max of endpoint_costs.{key}')


def _preview_route_spec(
    route_cfg: dict,
    *,
    dry_run: bool,
    provider_override: tuple[Provider, Price] | None,
) -> tuple[Provider, str, dict | None, Price, str | None]:
    """Validate route contract and return provider metadata without reading any credential."""
    if provider_override is not None:
        provider, price = provider_override
        upstream = route_cfg['model']['baseUrl']
        if not (_is_loopback_http(upstream) or _is_strict_https_origin(upstream)):
            raise ReplayError('provider_override upstream must be strict https or loopback http://127.0.0.1:<port>')
        return provider, upstream, None, price, None
    provider, key_name, upstream, routing, price = player_provider_spec(route_cfg)
    if dry_run:
        return provider, upstream, routing, price, None
    if not _is_strict_https_origin(upstream):
        raise ReplayError('live replay requires a strict HTTPS upstream origin')
    if provider.prompt_bound is None:
        raise ReplayError('live replay requires a verified provider route with static prompt-bound price coverage')
    _validate_pinned_routing(route_cfg, routing)
    if price.input < 0 or price.output < 0:
        raise ReplayError('live replay route has invalid negative prices')
    return provider, upstream, routing, price, key_name


def _resolve_route_spec(
    route_cfg: dict,
    *,
    dry_run: bool,
    upstream_override: str | None,
    provider_override: tuple[Provider, Price] | None,
    credential_loader: Callable[[str], str],
) -> tuple[Provider, str, dict | None, Price, str]:
    provider, upstream, routing, price, key_name = _preview_route_spec(
        route_cfg,
        dry_run=dry_run,
        provider_override=provider_override,
    )
    if provider_override is not None:
        target = upstream_override or upstream
        if not (_is_loopback_http(target) or _is_strict_https_origin(target)):
            raise ReplayError('provider_override upstream must be strict https or loopback http://127.0.0.1:<port>')
        key = STAND_IN_KEY if dry_run else credential_loader('REPLAY_API_KEY')
        return provider, target, None, price, key
    if dry_run:
        if upstream_override is None or not _is_loopback_http(upstream_override):
            raise ReplayError('dry-run upstream override must be loopback http://127.0.0.1:<port>')
        return provider, upstream_override, routing, price, STAND_IN_KEY
    if upstream_override is not None:
        raise ReplayError('loopback upstream override is confined to dry-run or explicit injected test providers')
    assert key_name is not None
    key = credential_loader(key_name)
    return provider, upstream, routing, price, key


def _summarize_arm(rows: list[dict[str, Any]], *, include_image_metrics: bool) -> dict[str, Any]:
    primers = [row for row in rows if row.get('is_primer')]
    measured = [row for row in rows if not row.get('is_primer')]
    total = len(measured)
    http_ok = sum(1 for row in measured if row.get('http_status') == 200)
    schema_valid = sum(1 for row in measured if row.get('schema_valid'))
    prompt_tokens = sum(row['prompt_tokens'] for row in measured if row.get('prompt_tokens') is not None)
    cached_tokens = sum(row['cached_tokens'] for row in measured if row.get('cached_tokens') is not None)
    completion_tokens = sum(row['completion_tokens'] for row in measured if row.get('completion_tokens') is not None)
    reported_total = sum(
        (parse_usd(row['reported_cost_usd']) for row in measured if row.get('reported_cost_usd') is not None),
        Decimal(0),
    )
    primer_cost = sum(
        (parse_usd(row['reported_cost_usd']) for row in primers if row.get('reported_cost_usd') is not None),
        Decimal(0),
    )
    unknown_cost = sum(
        1 for row in measured
        if row.get('upstream_dispatched') is not False and row.get('reported_cost_usd') is None
    )
    missing_usage = sum(1 for row in measured if row.get('hold_state') == 'missing_usage')
    above_hold = sum(1 for row in measured if row.get('above_hold') is True)
    headers_vals = [float(row['headers_ms']) for row in measured if row.get('headers_ms') is not None]
    ttft_vals = [float(row['ttft_ms']) for row in measured if row.get('ttft_ms') is not None]
    total_vals = [float(row['total_ms']) for row in measured if row.get('total_ms') is not None]
    summary: dict[str, Any] = {
        'requests': total,
        'primer_requests': len(primers),
        'primer_cost_usd': format_usd(primer_cost),
        'http_ok_count': http_ok,
        'schema_valid_count': schema_valid,
        'schema_valid_rate': round(schema_valid / total, 6) if total else None,
        'prompt_tokens': prompt_tokens,
        'cached_tokens': cached_tokens,
        'completion_tokens': completion_tokens,
        'cache_hit_share': round(cached_tokens / prompt_tokens, 6) if prompt_tokens > 0 else None,
        'reported_cost_usd': format_usd(reported_total),
        'headers_ms': {'p50': _percentile(headers_vals, 0.50), 'p95': _percentile(headers_vals, 0.95)},
        'ttft_ms': {'p50': _percentile(ttft_vals, 0.50), 'p95': _percentile(ttft_vals, 0.95)},
        'total_ms': {'p50': _percentile(total_vals, 0.50), 'p95': _percentile(total_vals, 0.95)},
        'unknown_cost_count': unknown_cost,
        'missing_usage_count': missing_usage,
        'above_hold_count': above_hold,
    }
    if include_image_metrics:
        dispatched = [row for row in measured if row.get('upstream_dispatched') is not False]
        payloads = [row['payload_bytes'] for row in dispatched if row.get('payload_bytes') is not None]
        groups = sorted({row['cache_group'] for row in measured if row.get('cache_group')})
        summary.update({
            'sent_images_total': sum(row.get('sent_images', 0) for row in dispatched),
            'omitted_images_total': sum(row.get('omitted_images', 0) for row in dispatched),
            'webp_images_total': sum(row.get('webp_images', 0) for row in dispatched),
            'png_images_total': sum(row.get('png_images', 0) for row in dispatched),
            'transcoded_webp_images_total': sum(row.get('transcoded_webp_images', 0) for row in dispatched),
            'payload_bytes_min': min(payloads) if payloads else None,
            'payload_bytes_max': max(payloads) if payloads else None,
            'payload_bytes_mean': round(sum(payloads) / len(payloads), 2) if payloads else None,
            'by_cache_group': {
                group: _summarize_arm([row for row in rows if row.get('cache_group') == group],
                                      include_image_metrics=False)
                for group in groups
            },
        })
    return summary


def _opaque_label(pair_id: str, index: int) -> str:
    if index < 26:
        suffix = chr(65 + index)
    else:
        suffix = f'{chr(65 + (index // 26) - 1)}{chr(65 + (index % 26))}'
    return f'{pair_id}-{suffix}'


def _blind_rng(manifest: dict[str, Any]) -> random.Random:
    if manifest.get('blind_seed') is not None:
        return random.Random(manifest['blind_seed'])
    seed_bytes = hashlib.sha256(
        f'offline-replay-blind-order/1:{manifest["id"]}:{manifest["seed"]}'.encode('utf-8')
    ).digest()
    return random.Random(int.from_bytes(seed_bytes[:8], 'big'))


def _iter_decoded_strings(value: Any):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _iter_decoded_strings(key)
            yield from _iter_decoded_strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _iter_decoded_strings(item)


def _normalize_unicode(text: str) -> str:
    folded = unicodedata.normalize('NFKC', text)
    return ''.join(
        ch for ch in unicodedata.normalize('NFKD', folded)
        if not unicodedata.category(ch).startswith('M') and unicodedata.category(ch) != 'Cf'
    ).casefold()


def _assert_blind_packet_clean(
    blind_packet: dict[str, Any],
    manifest: dict[str, Any],
    request_ids: list[str],
) -> None:
    """Recursively scan decoded Unicode dict keys and string values before serialization."""
    forbidden: list[tuple[str, str]] = []
    for arm in manifest['arms']:
        forbidden.append(('arm_name', arm))
    for moment in manifest['moments']:
        forbidden.append(('moment_id', moment['id']))
    forbidden.append(('manifest_id', manifest['id']))
    for req_id in request_ids:
        forbidden.append(('request_id', req_id))
    for token in _BLIND_METADATA_TOKENS:
        forbidden.append(('metadata_token', token))
    for term in manifest.get('blind_forbidden_terms', ()):
        forbidden.append(('configured_forbidden', term))
    normalized_terms = [
        (kind, term, _normalize_unicode(term), re.compile(r'(?<!\w)' + re.escape(_normalize_unicode(term)) + r'(?!\w)'))
        for kind, term in forbidden
    ]
    hits = set()
    scan_texts = list(_iter_decoded_strings(blind_packet))
    for pkt in blind_packet.get('packets', ()):
        for item in pkt.get('items', ()):
            parts = item.get('text_parts', ())
            if isinstance(parts, list) and parts:
                scan_texts.append(''.join(part for part in parts if isinstance(part, str)))
    for raw_text in scan_texts:
        haystack = _normalize_unicode(raw_text)
        for kind, term, norm, pattern in normalized_terms:
            if pattern.search(haystack) or (
                kind in ('metadata_token', 'request_id', 'moment_id', 'manifest_id') and norm in haystack
            ):
                hits.add(f'{kind}:{term}')
    if hits:
        raise ReplayError('blind packet leak check failed: ' + ', '.join(sorted(hits)))


def _build_blind_artifacts(
    manifest: dict[str, Any],
    plan_items: list[dict[str, Any]],
    rows_by_request: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any], str, dict[str, Any]]:
    width = max(2, len(str(len(manifest['moments']))))
    arm_set = set(manifest['arms'])
    by_moment: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in plan_items:
        by_moment[item['moment_id']].append(item)
    rng = _blind_rng(manifest)
    packets = []
    key_mapping: dict[str, dict[str, dict[str, str]]] = {}
    all_request_ids = [item['request_id'] for item in plan_items]
    for m_idx, moment in enumerate(manifest['moments'], 1):
        pair_id = f'pair-{m_idx:0{width}d}'
        shuffled = list(by_moment[moment['id']])
        rng.shuffle(shuffled)
        entries = []
        mapping_row: dict[str, dict[str, str]] = {}
        for slot_idx, item in enumerate(shuffled):
            label = _opaque_label(pair_id, slot_idx)
            if label in arm_set:
                raise ReplayError(f'blind label {label!r} collides with arm name')
            row = rows_by_request[item['request_id']]
            entries.append({
                'label': label,
                'tool_calls': [
                    {'name': call['name'], 'arguments': call['arguments']}
                    for call in row['tool_calls']
                ],
                'text_parts': list(row['text_parts']),
                'schema_valid': row['schema_valid'],
            })
            mapping_row[label] = {
                'arm': item['arm'],
                'moment_id': moment['id'],
                'request_id': item['request_id'],
            }
        packets.append({
            'pair_id': pair_id,
            'items': entries,
        })
        key_mapping[pair_id] = mapping_row
    blind_packet = {
        'schema': BLIND_PACKET_SCHEMA,
        'packets': packets,
    }
    _assert_blind_packet_clean(blind_packet, manifest, all_request_ids)
    serialized = json.dumps(blind_packet, indent=2, sort_keys=True) + '\n'
    blind_key = {
        'schema': BLIND_KEY_SCHEMA,
        'manifest_id': manifest['id'],
        'rubric_sha256': manifest['rubric_sha256'],
        'seed': manifest['seed'],
        'blind_seed': manifest.get('blind_seed'),
        'mapping': key_mapping,
    }
    return blind_packet, serialized, blind_key


def _emit_image_entry(moment: dict[str, Any], cap: int, group: str, *, is_primer: bool,
                      shared_session: bool = False) -> dict[str, Any]:
    if shared_session and group != 'warm':
        session_group = f'cold-shared-{cap}'
    else:
        prefix = 'cold' if group == 'cold' else 'warm'
        session_group = f'{prefix}-{moment["id"]}-{cap}'
    return {
        'moment_id': moment['id'],
        'arm': f'cap-{cap}',
        'continuation_mode': moment.get('continuation_mode'),
        'require_tool_call': moment['require_tool_call'],
        'messages': moment['messages'],
        'exposure': None,
        'image_metadata': moment['image_metadata'],
        'cap': cap,
        'cache_group': group,
        'is_primer': is_primer,
        'session_group': session_group,
    }


def _plan_dispatches(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    plan: list[dict[str, Any]] = []
    if manifest['mode'] == 'memory-pair':
        rng = random.Random(manifest['seed'])
        for moment in manifest['moments']:
            order = list(manifest['arms'])
            rng.shuffle(order)
            for arm in order:
                plan.append({
                    'moment_id': moment['id'],
                    'arm': arm,
                    'continuation_mode': moment.get('continuation_mode'),
                    'require_tool_call': moment['require_tool_call'],
                    'messages': moment['arms'][arm],
                    'exposure': moment['exposures'][arm],
                    'image_metadata': None,
                    'cap': None,
                    'cache_group': 'unspecified',
                    'is_primer': False,
                    'session_group': 'shared',
                })
        return plan

    caps = list(manifest['caps'])
    groups = list(manifest['cache_groups'])
    shared_session = manifest['shared_session']
    if manifest['schedule'] == 'cap_major':
        for cap in caps:
            for moment in manifest['moments']:
                for group in groups:
                    if group == 'warm':
                        plan.append(_emit_image_entry(moment, cap, 'warm', is_primer=True))
                    plan.append(_emit_image_entry(moment, cap, group, is_primer=False, shared_session=shared_session))
        return plan

    # Balanced interleaved schedule: rotate cap order across moments AND alternate
    # cold/warm group order across slots; each warm measured call is preceded by a
    # paired primer sharing the exact same session affinity group.
    for m_idx, moment in enumerate(manifest['moments']):
        # Rotate cap slots every moment so even short cohorts balance dispatch position,
        # and alternate cache order across complete rotation cycles so full cycles stay orthogonal.
        shift = m_idx % len(caps)
        rotated_caps = caps[shift:] + caps[:shift]
        cycle = m_idx // len(caps)
        group_order = groups if (cycle % 2 == 0) else list(reversed(groups))
        for cap in rotated_caps:
            for group in group_order:
                if group == 'warm':
                    plan.append(_emit_image_entry(moment, cap, 'warm', is_primer=True))
                plan.append(_emit_image_entry(moment, cap, group, is_primer=False, shared_session=shared_session))
    return plan


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(row, sort_keys=True) + '\n' for row in rows), encoding='utf-8')


def _check_out_dir_empty(out_dir: Path) -> None:
    for rel in ('private/results.json', 'private/requests.jsonl', 'private/blind-key.json', 'blind/packets.json'):
        if (out_dir / rel).exists():
            raise ReplayError(f'output artifact already exists: {out_dir / rel}')


def _planned_ledger_path(
    *,
    dry_run: bool,
    auth_id: str | None,
    runtime_root: Path,
    out_dir: Path,
    manifest: dict[str, Any],
) -> tuple[Path, str]:
    if auth_id is not None:
        return Ledger.path_for(runtime_root.resolve(), auth_id), auth_id
    if dry_run:
        created_id = f'dry-run-{manifest["id"]}-{secrets.token_hex(4)}'
        return (out_dir / 'private' / 'dry-run-ledger.sqlite3').resolve(), created_id
    created_id = f'offline-replay-{manifest["id"]}-{secrets.token_hex(4)}'
    return Ledger.path_for(runtime_root.resolve(), created_id), created_id


def _open_or_create_ledger(
    *,
    dry_run: bool,
    auth_id: str | None,
    ceiling_usd: str | None,
    finish_reserve_usd: str | None,
    expires_minutes: int | None,
    runtime_root: Path,
    out_dir: Path,
    manifest: dict[str, Any],
    revoke_on_exit: bool,
    ledger_path: Path | None = None,
    created_id: str | None = None,
    ledger_holder: list[Ledger] | None = None,
) -> tuple[Ledger, str, bool]:
    if not revoke_on_exit:
        if dry_run:
            raise ReplayError('--no-revoke-on-exit is not allowed in dry-run mode')
        if auth_id is None:
            raise ReplayError('--no-revoke-on-exit requires a pre-existing bound --auth-id')

    if auth_id is not None:
        if dry_run:
            raise ReplayError('dry-run creates its own local ledger; omit --auth-id')
        if ceiling_usd is not None or finish_reserve_usd is not None or expires_minutes is not None:
            raise ReplayError('creation-only flags (--ceiling-usd, --finish-reserve-usd, --expires-minutes) cannot be combined with --auth-id')
        resolved_path = ledger_path or Ledger.path_for(runtime_root.resolve(), auth_id)
        if not resolved_path.is_file():
            raise ReplayError(f'spend authorization ledger not found for {auth_id!r}')
        ledger = Ledger(resolved_path)
        status = ledger.status()
        if status['schema'] != SPEND_SCHEMA or status['revoked'] or status['expired']:
            raise ReplayError(f'spend authorization {auth_id!r} is not active')
        if status['policy_sha256'] != manifest['manifest_sha256']:
            raise ReplayError(
                f'spend authorization {auth_id!r} policy_sha256 ({status["policy_sha256"]}) '
                f'does not match manifest SHA-256 ({manifest["manifest_sha256"]})'
            )
        if manifest.get('lineage_key') is not None and status['lineage_key'] != manifest['lineage_key']:
            raise ReplayError(
                f'spend authorization {auth_id!r} lineage_key ({status["lineage_key"]}) '
                f'does not match manifest lineage_key ({manifest["lineage_key"]})'
            )
        return ledger, auth_id, False

    limit = ceiling_usd if ceiling_usd is not None else (DEFAULT_DRY_RUN_CEILING_USD if dry_run else None)
    if limit is None:
        raise ReplayError('run mode requires --auth-id or --ceiling-usd')
    reserve = '0' if finish_reserve_usd is None else finish_reserve_usd
    ttl_minutes = DEFAULT_EXPIRES_MINUTES if expires_minutes is None else expires_minutes
    parse_usd(limit, error=ReplayError)
    parse_usd(reserve, error=ReplayError)
    if ttl_minutes <= 0:
        raise ReplayError('expires_minutes must be positive')
    expires_at = (datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes)).strftime('%Y-%m-%dT%H:%M:%SZ')
    lineage = manifest.get('lineage_key') or (
        f'dry-run-{manifest["id"]}-{secrets.token_hex(4)}'
        if dry_run
        else f'offline-replay-{manifest["id"]}-{secrets.token_hex(4)}'
    )
    if ledger_path is None or created_id is None:
        ledger_path, created_id = _planned_ledger_path(
            dry_run=dry_run, auth_id=None, runtime_root=runtime_root, out_dir=out_dir, manifest=manifest,
        )
    ledger = Ledger.create(
        lineage,
        limit,
        reserve,
        expires_at,
        path=ledger_path,
        policy_sha256=manifest['manifest_sha256'],
    )
    if ledger_holder is not None:
        ledger_holder.append(ledger)
    return ledger, created_id, True


_TERMINAL_HOLD_STATES = frozenset({'settled', 'released', 'missing_usage', 'capacity_deferred'})


def _reconcile_hold(
    ledger: Ledger,
    session: str,
    request_id: str,
    *,
    poll_timeout_seconds: float = 3.0,
    poll_interval_seconds: float = 0.05,
) -> dict[str, Any] | None:
    deadline = time.monotonic() + max(0.0, poll_timeout_seconds)
    latest: dict[str, Any] | None = None
    while True:
        status = ledger.status(include_holds=True)
        for hold in status.get('holds', []):
            if hold.get('session') == session and hold.get('request_id') == request_id:
                diag = strict_loads(hold['diagnostic_json']) if hold.get('diagnostic_json') else {}
                latest = {
                    'hold_id': hold['hold_id'],
                    'hold_state': hold['state'],
                    'hold_usd': hold['hold_usd'],
                    'settled_usd': hold['settled_usd'],
                    'above_hold': bool(diag.get('above_hold')) if isinstance(diag, dict) else False,
                }
                break
        if latest is not None and latest['hold_state'] in _TERMINAL_HOLD_STATES:
            return latest
        if time.monotonic() >= deadline:
            return latest
        time.sleep(min(poll_interval_seconds, max(0.0, deadline - time.monotonic())))


def _preflight_plan(
    manifest: dict[str, Any],
    plan: list[dict[str, Any]],
    provider: Provider,
    routing: dict | None,
    *,
    require_explicit_effort: bool,
) -> list[dict[str, Any]]:
    """Project and serialize EVERY planned request before ledger creation or credential lookup."""
    webp_cache: dict[str, bytes | None] = {}
    prepared: list[dict[str, Any]] = []
    cap_signatures: dict[int, set[tuple[int, str]]] = defaultdict(set)
    for item in plan:
        if manifest['mode'] == 'image-cap':
            projected_messages, img_stats = project_messages_for_image_cap(
                item['messages'],
                item['cap'],
                image_metadata=item['image_metadata'],
                wire_codec=manifest['wire_codec'],
                eviction_policy=manifest['eviction_policy'],
                context_image_block=manifest['context_image_block'],
                webp_cache=webp_cache,
            )
        else:
            projected_messages = copy.deepcopy(item['messages'])
            counts = _count_wire_images(projected_messages)
            img_stats = {
                'input_images': counts['sent_images'],
                'protected_images': 0,
                'max_context_images': None,
                'eviction_policy': None,
                'context_image_block': None,
                'sent_images': counts['sent_images'],
                'omitted_images': 0,
                'webp_images': counts['webp_images'],
                'png_images': counts['png_images'],
                'other_images': counts['other_images'],
                'transcoded_webp_images': 0,
                'markers': [],
            }
        (
            payload,
            body,
            pre_wire_sha256,
            expected_post_bytes,
            expected_post_sha256,
        ) = _build_request_payload(
            manifest['route'],
            provider,
            routing,
            manifest['tools'],
            projected_messages,
            manifest['request_defaults'],
            max_payload_bytes=manifest['max_payload_bytes'],
            require_explicit_effort=require_explicit_effort,
        )
        if manifest['mode'] == 'image-cap' and not item['is_primer']:
            cap_signatures[item['cap']].add((img_stats['sent_images'], expected_post_sha256))
        prepared.append({
            **item,
            'img_stats': img_stats,
            'payload_model': payload['model'],
            'payload_service_tier': payload.get('service_tier'),
            'body': body,
            'pre_wire_sha256': pre_wire_sha256,
            'expected_post_bytes': expected_post_bytes,
            'expected_post_sha256': expected_post_sha256,
        })

    if manifest['mode'] == 'image-cap' and len(manifest['caps']) >= 2 and not manifest.get('allow_identical_arms'):
        by_sig: dict[tuple, list[int]] = defaultdict(list)
        for cap in manifest['caps']:
            sig = tuple(sorted(cap_signatures[cap]))
            by_sig[sig].append(cap)
        duplicates = [caps for caps in by_sig.values() if len(caps) > 1]
        if duplicates:
            raise ReplayError(
                f'degenerate image-cap arms produce identical projections: {duplicates}; '
                'adjust caps/context_image_block or set allow_identical_arms=true'
            )
    return prepared


def _finalize_cleanup(
    broker: SpendBroker | None,
    tokens_issued: list[str],
    ledger: Ledger | None,
    standin: StandInUpstream | None,
    *,
    revoke_ledger: bool,
) -> None:
    try:
        if broker is not None:
            for tok in tokens_issued:
                try:
                    broker.revoke_token(tok)
                except Exception:
                    pass
    finally:
        try:
            if broker is not None:
                broker.revoke_all()
        finally:
            try:
                if ledger is not None and revoke_ledger:
                    ledger.revoke()
            finally:
                try:
                    if broker is not None:
                        broker.shutdown()
                finally:
                    if standin is not None:
                        standin.stop()


def run_replay(
    manifest_path: Path,
    out_dir: Path,
    *,
    dry_run: bool,
    auth_id: str | None = None,
    ceiling_usd: str | None = None,
    finish_reserve_usd: str | None = None,
    expires_minutes: int | None = None,
    runtime_root: Path | None = None,
    allowed_roots: tuple[Path, ...] = (),
    caps_override: list[int] | None = None,
    seed_override: int | None = None,
    revoke_on_exit: bool = True,
    stop_on_broker_refusal: bool = True,
    stop_on_above_hold: bool = True,
    standin_responder: Callable[..., Any] | None = None,
    provider_override: tuple[Provider, Price] | None = None,
    credential_loader: Callable[[str], str] = require_credential,
) -> dict[str, Any]:
    """Execute a frozen `offline-replay-manifest/2` replay through a loopback spend broker."""
    if auth_id is not None and (caps_override is not None or seed_override is not None):
        raise ReplayError('override flags (--caps, --seed) cannot be combined with --auth-id')
    if not dry_run and auth_id is None and ceiling_usd is None:
        raise ReplayError('run mode requires --auth-id or --ceiling-usd')
    if not revoke_on_exit:
        if dry_run:
            raise ReplayError('--no-revoke-on-exit is not allowed in dry-run mode')
        if auth_id is None:
            raise ReplayError('--no-revoke-on-exit requires a pre-existing bound --auth-id')

    out_path = Path(out_dir).resolve()
    _check_out_dir_empty(out_path)
    manifest = load_manifest(
        manifest_path,
        caps_override=caps_override,
        seed_override=seed_override,
        allowed_roots=allowed_roots,
    )
    runtime = (runtime_root or (Path(__file__).resolve().parents[1] / '.runtime')).resolve()

    # Validate route contract, plan, and EVERY projected payload BEFORE acquiring any ledger or credential.
    preview_provider, _preview_upstream, preview_routing, _preview_price, _preview_key_name = _preview_route_spec(
        manifest['route'],
        dry_run=dry_run,
        provider_override=provider_override,
    )
    plan = _plan_dispatches(manifest)
    prepared_plan = _preflight_plan(
        manifest,
        plan,
        preview_provider,
        preview_routing,
        require_explicit_effort=(not dry_run),
    )

    ledger_path, planned_auth_id = _planned_ledger_path(
        dry_run=dry_run,
        auth_id=auth_id,
        runtime_root=runtime,
        out_dir=out_path,
        manifest=manifest,
    )
    ledger_holder: list[Ledger] = []
    ledger: Ledger | None = None
    resolved_auth_id: str | None = None
    created_ledger = False
    owns_out_lock = False
    ledger_existed_before = True
    out_lock_path = out_path / '.offline-replay.lock'
    standin: StandInUpstream | None = None
    broker: SpendBroker | None = None
    tokens_issued: list[str] = []
    capabilities_by_group: dict[str, dict[str, Any]] = {}
    failed_primer_sessions: set[str] = set()
    stopped_reason: str | None = None
    rows: list[dict[str, Any]] = []
    rows_by_request: dict[str, dict[str, Any]] = {}

    try:
        out_path.mkdir(parents=True, exist_ok=True)
        try:
            lock_fd = os.open(out_lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError as exc:
            raise ReplayError(f'output directory is locked by another invocation: {out_path}') from exc
        os.close(lock_fd)
        owns_out_lock = True
        _check_out_dir_empty(out_path)
        ledger_existed_before = ledger_path.exists()
        try:
            ledger, resolved_auth_id, created_ledger = _open_or_create_ledger(
                dry_run=dry_run,
                auth_id=auth_id,
                ceiling_usd=ceiling_usd,
                finish_reserve_usd=finish_reserve_usd,
                expires_minutes=expires_minutes,
                runtime_root=runtime,
                out_dir=out_path,
                manifest=manifest,
                revoke_on_exit=revoke_on_exit,
                ledger_path=ledger_path,
                created_id=planned_auth_id,
                ledger_holder=ledger_holder,
            )
            upstream_override = None
            if dry_run:
                standin = StandInUpstream(responder=standin_responder)
                upstream_override = standin.start()
            provider, upstream, routing, price, key = _resolve_route_spec(
                manifest['route'],
                dry_run=dry_run,
                upstream_override=upstream_override,
                provider_override=provider_override,
                credential_loader=credential_loader,
            )
            model_cfg = manifest['route']['model']
            route = ProviderRoute(
                'player',
                provider,
                upstream,
                key,
                {model_cfg['id']: price},
                routing=routing,
                max_output_tokens=model_cfg['maxTokens'],
                absolute_timeout=float(manifest['route'].get('request_timeout_seconds', 120.0)),
            )
            broker = SpendBroker(ledger, {'player': route})
            broker.start()
            route_path = next(iter(sorted(provider.routes)))
            timeout_seconds = float(manifest['route'].get('request_timeout_seconds', 120.0))

            for index, item in enumerate(prepared_plan, 1):
                suffix = 'primer' if item['is_primer'] else 'meas'
                request_id = f'{manifest["id"]}-{index:03d}-{item["moment_id"]}-{item["arm"]}-{item["cache_group"]}-{suffix}'
                if _CORRELATION.fullmatch(request_id) is None:
                    request_id = f'replay-{index:04d}-{secrets.token_hex(4)}'
                item['request_id'] = request_id

                session_group = item['session_group']
                cap = capabilities_by_group.get(session_group)
                if cap is None:
                    session = secrets.token_hex(16)
                    cap = broker.issue_token('player', session, actor_id='actor-1', route='player')
                    capabilities_by_group[session_group] = cap
                    tokens_issued.append(cap['token'])
                session = cap['session']
                broker_url = cap['base_url']

                img_stats = item['img_stats']
                body = item['body']
                payload_bytes = len(body)
                pre_wire_sha256 = item['pre_wire_sha256']
                expected_post_bytes = item['expected_post_bytes']
                expected_post_sha256 = item['expected_post_sha256']

                if not item['is_primer'] and session_group in failed_primer_sessions:
                    skipped_row: dict[str, Any] = {
                        'request_id': request_id,
                        'session': session,
                        'moment_id': item['moment_id'],
                        'arm': item['arm'],
                        'cache_group': item['cache_group'],
                        'is_primer': False,
                        'continuation_mode': item['continuation_mode'],
                        'first_turn_only': True,
                        'executed_tool_calls': 0,
                        'model': item['payload_model'],
                        'service_tier': item['payload_service_tier'],
                        'payload_bytes': None,
                        'wire_sha256': pre_wire_sha256,
                        'pre_broker_payload_bytes': None,
                        'pre_broker_wire_sha256': pre_wire_sha256,
                        'expected_post_broker_payload_bytes': None,
                        'expected_post_broker_wire_sha256': expected_post_sha256,
                        'post_broker_payload_bytes': None,
                        'post_broker_wire_sha256': None,
                        'post_broker_source': None,
                        'sent_images': 0,
                        'omitted_images': 0,
                        'webp_images': 0,
                        'png_images': 0,
                        'other_images': 0,
                        'transcoded_webp_images': 0,
                        'http_status': None,
                        'broker_refusal': 'primer-failed',
                        'transport_error': None,
                        'upstream_dispatched': False,
                        'headers_ms': None,
                        'ttft_ms': None,
                        'total_ms': None,
                        'backend_model': None,
                        'reported_provider': None,
                        'applied_service_tier': None,
                        'provider_response_id': None,
                        'stop_reason': None,
                        'tool_calls': [],
                        'text_parts': [],
                        'thinking_chars': 0,
                        'raw_usage': None,
                        'prompt_tokens': None,
                        'cached_tokens': None,
                        'completion_tokens': None,
                        'reported_cost_usd': None,
                        'schema_valid': False,
                        'schema_errors': ['primer-failed'],
                        'error': 'primer-failed',
                        'hold_id': None,
                        'hold_state': None,
                        'hold_usd': None,
                        'settled_usd': None,
                        'above_hold': False,
                    }
                    if manifest['mode'] == 'image-cap':
                        skipped_row['max_context_images'] = item['cap']
                        skipped_row['eviction_policy'] = img_stats['eviction_policy']
                        skipped_row['context_image_block'] = img_stats['context_image_block']
                        skipped_row['protected_images'] = img_stats['protected_images']
                        skipped_row['input_images'] = img_stats['input_images']
                        skipped_row['omission_marker_count'] = len(img_stats['markers'])
                    rows.append(skipped_row)
                    rows_by_request[request_id] = skipped_row
                    continue

                before_capture = standin.capture_count() if standin is not None else 0
                wire_result = _send_via_broker(
                    broker_url,
                    route_path,
                    body,
                    actor_id='actor-1',
                    request_id=request_id,
                    timeout_seconds=timeout_seconds,
                )
                observed_post = standin.latest_capture_since(before_capture) if standin is not None else None
                # Decode body even on non-200 / truncated responses when upstream was dispatched so reported charges stay visible.
                should_decode = bool(wire_result['body']) and wire_result['upstream_dispatched'] is not False
                if should_decode:
                    decoded = _decode_response(wire_result['content_type'], wire_result['body'], provider)
                else:
                    decoded = {
                        'backend_model': None,
                        'reported_provider': None,
                        'applied_service_tier': None,
                        'provider_response_id': None,
                        'stop_reason': None,
                        'tool_calls': [],
                        'text_parts': [],
                        'thinking_chars': 0,
                        'raw_usage': None,
                        'prompt_tokens': None,
                        'cached_tokens': None,
                        'completion_tokens': None,
                        'reported_cost_usd': None,
                        'is_sse': False,
                        'sse_done': False,
                        'sse_malformed_frames': 0,
                        'decode_errors': [],
                        'error': None,
                    }
                if wire_result['http_status'] == 200 and wire_result['transport_error'] is None:
                    schema_valid, schema_errors = validate_tool_calls(
                        decoded['tool_calls'],
                        manifest['tool_schemas'],
                        require_tool_call=item['require_tool_call'],
                    )
                    if decoded['decode_errors']:
                        schema_valid = False
                        schema_errors.extend(decoded['decode_errors'])
                    if decoded['error'] is not None and not decoded['decode_errors']:
                        schema_valid = False
                        schema_errors.append(decoded['error'])
                    if decoded['stop_reason'] is None:
                        schema_valid = False
                        schema_errors.append('missing-stop-reason')
                    if decoded['is_sse']:
                        if decoded['sse_malformed_frames']:
                            schema_valid = False
                            schema_errors.append(f'sse-malformed-frames:{decoded["sse_malformed_frames"]}')
                        if not decoded['sse_done']:
                            schema_valid = False
                            schema_errors.append('sse-missing-done')
                else:
                    schema_valid = False
                    err_label = (
                        wire_result['broker_refusal']
                        or wire_result['transport_error']
                        or decoded['error']
                        or f'http-{wire_result["http_status"]}'
                    )
                    decoded['error'] = err_label
                    schema_errors = [err_label]

                hold = _reconcile_hold(ledger, session, request_id)
                row: dict[str, Any] = {
                    'request_id': request_id,
                    'session': session,
                    'moment_id': item['moment_id'],
                    'arm': item['arm'],
                    'cache_group': item['cache_group'],
                    'is_primer': bool(item['is_primer']),
                    'continuation_mode': item['continuation_mode'],
                    'first_turn_only': True,
                    'executed_tool_calls': 0,
                    'model': item['payload_model'],
                    'service_tier': item['payload_service_tier'],
                    'payload_bytes': payload_bytes,
                    'wire_sha256': pre_wire_sha256,
                    'pre_broker_payload_bytes': payload_bytes,
                    'pre_broker_wire_sha256': pre_wire_sha256,
                    'expected_post_broker_payload_bytes': expected_post_bytes,
                    'expected_post_broker_wire_sha256': expected_post_sha256,
                    'post_broker_payload_bytes': observed_post['body_bytes'] if observed_post else None,
                    'post_broker_wire_sha256': observed_post['body_sha256'] if observed_post else None,
                    'post_broker_source': 'standin-observed' if observed_post else None,
                    'sent_images': img_stats['sent_images'],
                    'omitted_images': img_stats['omitted_images'],
                    'webp_images': img_stats['webp_images'],
                    'png_images': img_stats['png_images'],
                    'other_images': img_stats['other_images'],
                    'transcoded_webp_images': img_stats['transcoded_webp_images'],
                    'http_status': wire_result['http_status'],
                    'broker_refusal': wire_result['broker_refusal'],
                    'transport_error': wire_result['transport_error'],
                    'upstream_dispatched': wire_result['upstream_dispatched'],
                    'headers_ms': wire_result['headers_ms'],
                    'ttft_ms': wire_result['ttft_ms'],
                    'total_ms': wire_result['total_ms'],
                    'backend_model': decoded['backend_model'],
                    'reported_provider': decoded['reported_provider'],
                    'applied_service_tier': decoded['applied_service_tier'],
                    'provider_response_id': decoded['provider_response_id'],
                    'stop_reason': decoded['stop_reason'],
                    'tool_calls': [
                        {
                            'id': call['id'],
                            'name': call['name'],
                            'arguments': call['arguments'],
                            'parse_error': call['parse_error'],
                        }
                        for call in decoded['tool_calls']
                    ],
                    'text_parts': decoded['text_parts'],
                    'thinking_chars': decoded['thinking_chars'],
                    'raw_usage': decoded['raw_usage'],
                    'prompt_tokens': decoded['prompt_tokens'],
                    'cached_tokens': decoded['cached_tokens'],
                    'completion_tokens': decoded['completion_tokens'],
                    'reported_cost_usd': decoded['reported_cost_usd'],
                    'schema_valid': schema_valid,
                    'schema_errors': schema_errors,
                    'error': decoded['error'],
                    'hold_id': hold['hold_id'] if hold else None,
                    'hold_state': hold['hold_state'] if hold else None,
                    'hold_usd': hold['hold_usd'] if hold else None,
                    'settled_usd': hold['settled_usd'] if hold else None,
                    'above_hold': hold['above_hold'] if hold else False,
                }
                if item['exposure'] is not None:
                    row['exposure'] = item['exposure']
                if manifest['mode'] == 'image-cap':
                    row['max_context_images'] = item['cap']
                    row['eviction_policy'] = img_stats['eviction_policy']
                    row['context_image_block'] = img_stats['context_image_block']
                    row['protected_images'] = img_stats['protected_images']
                    row['input_images'] = img_stats['input_images']
                    row['omission_marker_count'] = len(img_stats['markers'])
                rows.append(row)
                rows_by_request[request_id] = row
                primer_completed = (
                    wire_result['http_status'] == 200
                    and wire_result['transport_error'] is None
                    and wire_result['broker_refusal'] is None
                    and decoded['error'] is None
                    and not decoded['decode_errors']
                    and decoded['stop_reason'] is not None
                    and (
                        not decoded['is_sse']
                        or (decoded['sse_done'] is True and decoded['sse_malformed_frames'] == 0)
                    )
                )
                if item['is_primer'] and not primer_completed:
                    failed_primer_sessions.add(session_group)

                # Fail closed before the next paid dispatch if a dispatched hold did not reach a terminal state.
                if wire_result['upstream_dispatched'] is not False and (
                    hold is None or hold['hold_state'] not in _TERMINAL_HOLD_STATES
                ):
                    stopped_reason = f'non-terminal-hold:{request_id}'
                    break
                if hold is not None and hold['hold_state'] not in _TERMINAL_HOLD_STATES:
                    stopped_reason = f'non-terminal-hold:{request_id}'
                    break
                if (not dry_run or stop_on_above_hold) and row['above_hold']:
                    stopped_reason = f'above-hold:{request_id}'
                    break
                if stop_on_broker_refusal and wire_result['broker_refusal'] in (
                    'envelope-exhausted',
                    'spend-reserve-reached',
                    'broker-revoked',
                    'envelope-revoked',
                    'envelope-expired',
                ):
                    stopped_reason = f'broker-refusal:{wire_result["broker_refusal"]}'
                    break
        finally:
            active_ledger = ledger if ledger is not None else (ledger_holder[0] if ledger_holder else None)
            if (
                active_ledger is None
                and owns_out_lock
                and not ledger_existed_before
                and auth_id is None
                and ledger_path.is_file()
            ):
                try:
                    candidate = Ledger(ledger_path)
                    candidate.status()
                    active_ledger = candidate
                except (OSError, ValueError, sqlite3.Error):
                    active_ledger = None
            _finalize_cleanup(
                broker,
                tokens_issued,
                active_ledger,
                standin,
                revoke_ledger=(
                    revoke_on_exit
                    or created_ledger
                    or (active_ledger is not None and auth_id is None and owns_out_lock and not ledger_existed_before)
                ),
            )

        assert ledger is not None
        ledger_status = ledger.status(include_holds=True)
        holds_by_key = {
            (hold['session'], hold['request_id']): hold
            for hold in ledger_status.get('holds', [])
            if hold.get('session') and hold.get('request_id')
        }
        for row in rows:
            hold = holds_by_key.get((row['session'], row['request_id']))
            if hold is None:
                continue
            diag = strict_loads(hold['diagnostic_json']) if hold.get('diagnostic_json') else {}
            row['hold_id'] = hold['hold_id']
            row['hold_state'] = hold['state']
            row['hold_usd'] = hold['hold_usd']
            row['settled_usd'] = hold['settled_usd']
            row['above_hold'] = bool(diag.get('above_hold')) if isinstance(diag, dict) else False

        arms_order = manifest['arms'] if manifest['mode'] == 'memory-pair' else [f'cap-{cap}' for cap in manifest['caps']]
        summaries = {
            arm: _summarize_arm(
                [row for row in rows if row['arm'] == arm],
                include_image_metrics=(manifest['mode'] == 'image-cap'),
            )
            for arm in arms_order
        }
        measured_count = sum(1 for row in rows if not row['is_primer'])
        primer_count = sum(1 for row in rows if row['is_primer'])
        results = {
            'schema': RESULTS_SCHEMA,
            'mode': manifest['mode'],
            'execution_mode': 'dry-run' if dry_run else 'run',
            'manifest_id': manifest['id'],
            'manifest_sha256': manifest['manifest_sha256'],
            'tools_sha256': manifest['tools_sha256'],
            'rubric_sha256': manifest['rubric_sha256'],
            'freezes': manifest['freezes'],
            'seed': manifest['seed'],
            'authorization_id': resolved_auth_id,
            'revoked_on_exit': bool(ledger_status['revoked']),
            'stopped_reason': stopped_reason,
            'planned_requests': len(prepared_plan),
            'completed_requests': len(rows),
            'measured_requests': measured_count,
            'primer_requests': primer_count,
            'arm_summaries': summaries,
            'results': rows,
        }
        if manifest['mode'] == 'memory-pair':
            results['length_match'] = {
                moment['id']: moment['length_match']
                for moment in manifest['moments']
            }
        else:
            results['schedule'] = manifest['schedule']
            results['cache_groups'] = manifest['cache_groups']
            results['eviction_policy'] = manifest['eviction_policy']
            results['context_image_block'] = manifest['context_image_block']
            slot_order_counts: dict[str, int] = defaultdict(int)
            by_m: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for entry in prepared_plan:
                if not entry['is_primer']:
                    by_m[entry['moment_id']].append(entry)
            for m_entries in by_m.values():
                cap_order = list(dict.fromkeys(e['cap'] for e in m_entries))
                for slot_idx, cap_val in enumerate(cap_order):
                    first_group = next(e['cache_group'] for e in m_entries if e['cap'] == cap_val)
                    slot_order_counts[f'cap-{cap_val}:slot-{slot_idx}:first-{first_group}'] += 1
            if manifest['schedule'] == 'balanced':
                caps_n = len(manifest['caps'])
                order_cycles = 2 if len(manifest['cache_groups']) > 1 else 1
                cycle_len = caps_n * order_cycles
                n_moments = len(manifest['moments'])
                results['schedule_balance'] = {
                    'cycle_length': cycle_len,
                    'complete_cycles': n_moments // cycle_len,
                    'incomplete_cycle': (n_moments % cycle_len) != 0,
                    'slot_order_counts': dict(sorted(slot_order_counts.items())),
                }
            else:
                results['schedule_balance'] = {
                    'cycle_length': None,
                    'complete_cycles': None,
                    'incomplete_cycle': None,
                    'slot_order_counts': dict(sorted(slot_order_counts.items())),
                }

        _write_json(out_path / 'private' / 'results.json', results)
        _write_jsonl(out_path / 'private' / 'requests.jsonl', rows)
        _write_json(out_path / 'private' / 'ledger-status.json', ledger_status)

        if manifest['mode'] == 'memory-pair' and stopped_reason is None and len(rows) == len(prepared_plan):
            _blind_packet, blind_text, blind_key = _build_blind_artifacts(manifest, prepared_plan, rows_by_request)
            blind_path = out_path / 'blind' / 'packets.json'
            blind_path.parent.mkdir(parents=True, exist_ok=True)
            blind_path.write_text(blind_text, encoding='utf-8')
            _write_json(out_path / 'private' / 'blind-key.json', blind_key)

        return results
    finally:
        if owns_out_lock:
            try:
                out_lock_path.unlink()
            except FileNotFoundError:
                pass


def _parse_caps(raw: str | None) -> list[int] | None:
    if raw is None:
        return None
    parts = [part.strip() for part in raw.split(',') if part.strip()]
    if not parts:
        raise ReplayError('--caps must be a comma-separated list of positive integers')
    try:
        return [int(part) for part in parts]
    except ValueError as exc:
        raise ReplayError('--caps entries must be integers') from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest='command', required=True)
    for command in ('dry-run', 'run'):
        sub = subparsers.add_parser(command)
        sub.add_argument('--manifest', required=True, type=Path)
        sub.add_argument('--out', required=True, type=Path)
        sub.add_argument('--caps', help='Comma-separated max_context_images override for image-cap mode')
        sub.add_argument('--seed', type=int, help='Deterministic arm-order seed override')
        sub.add_argument('--runtime-root', type=Path, help='Override .runtime directory for spend-authorization ledgers')
        sub.add_argument('--allow-input-root', action='append', type=Path, default=[],
                         help='Explicit read-only directory root permitted for external fixture paths')
        sub.add_argument('--ceiling-usd', help='Envelope ceiling USD (defaults to 100 for dry-run; required in run without --auth-id)')
        sub.add_argument('--finish-reserve-usd', default=None,
                         help='Envelope finish-up reserve USD when creating a new ledger (defaults to 0)')
        sub.add_argument('--expires-minutes', type=int, default=None,
                         help=f'Envelope lifetime in minutes when creating a new ledger (defaults to {DEFAULT_EXPIRES_MINUTES})')
        sub.add_argument('--no-revoke-on-exit', action='store_true',
                         help='Leave a pre-existing bound --auth-id envelope active after exit (forbidden for new ledgers and dry-run)')
        if command == 'run':
            sub.add_argument('--auth-id', help='Existing active spend-authorization/4 ID bound to manifest SHA-256')
    args = parser.parse_args(argv)
    try:
        results = run_replay(
            args.manifest,
            args.out,
            dry_run=(args.command == 'dry-run'),
            auth_id=getattr(args, 'auth_id', None),
            ceiling_usd=args.ceiling_usd,
            finish_reserve_usd=args.finish_reserve_usd,
            expires_minutes=args.expires_minutes,
            runtime_root=args.runtime_root,
            allowed_roots=tuple(args.allow_input_root),
            caps_override=_parse_caps(args.caps),
            seed_override=args.seed,
            revoke_on_exit=(not args.no_revoke_on_exit),
        )
    except (ReplayError, OSError, ValueError, sqlite3.Error, jsonschema.SchemaError) as exc:
        print(json.dumps({'ok': False, 'error': str(exc)}, sort_keys=True), file=sys.stderr)
        return 1
    compact = {
        'ok': results['stopped_reason'] is None,
        'mode': results['mode'],
        'execution_mode': results['execution_mode'],
        'manifest_id': results['manifest_id'],
        'authorization_id': results['authorization_id'],
        'revoked_on_exit': results['revoked_on_exit'],
        'stopped_reason': results['stopped_reason'],
        'planned_requests': results['planned_requests'],
        'completed_requests': results['completed_requests'],
        'arm_summaries': results['arm_summaries'],
    }
    print(json.dumps(compact, indent=2, sort_keys=True))
    return 0 if results['stopped_reason'] is None else 1


if __name__ == '__main__':
    raise SystemExit(main())
