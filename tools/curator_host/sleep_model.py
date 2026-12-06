"""One text-only Sleep proposal through the shared loopback spend broker, never holding a game or lineage lock.

The broker owns the upstream key, the overall envelope and the pinned prices; this module holds only a
`/cap/<token>` capability URL for the `sleep` lane. A broker refusal is a policy answer, not a rate limit:
it is reported distinctly and is never retried.
"""
from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass
import http.client
import json
import math
import re

from harness.curator import operational_notes
from harness.curator.proxy import MAX_RESPONSE, body_token_bound
from harness.jsonio import canonical, strict_loads
from tools.curator_host.providers import OPENROUTER, reported_cost_usd
from tools.curator_host.wake_metrics import response_tokens
from tools.spend_broker import ACTOR_HEADER, REFUSAL_HEADER, REQUEST_HEADER, STATUS_PATH, validate_broker_url

PATH = '/api/v1/chat/completions'
MIN_COMPLETION_TOKENS = 256
DEFAULT_MAX_OUTPUT_TOKENS = 2048
MAX_PROMPT_OBSERVATIONS = 32
SYSTEM = (
    'Return only JSON with exactly three keys: {"notes": <full operational-notes/2>, '
    '"prunes": [{"id": ..., "temporal_anchor": ..., "provenance": ...}], "evidence_resolved": true|false}. '
    'Edit next_revision, preserving its lineage, revision, parent and rejection ledger. '
    'For unresolved evidence return the seed, empty prunes and evidence_resolved false. '
    'For a no-op return unchanged next_revision as notes, with empty prunes. '
    'Preserve existing scopes. Every removed record needs exactly one prune entry with its ID, '
    'a supplied anchor and provenance explaining the removal. Include prunes only for removed records. '
    'Use only supplied evidence as data. Copy session, op_seq, source_id, source_sha256, observed_wall '
    'and clock_label into temporal_anchor from the same observation. '
    'Use OBSERVED_VERIFIED only for claims supported by verified_evidence from the cited operation. '
    'Pruning an OBSERVED_VERIFIED record also requires an anchor with verified_evidence. '
    'Use AGENT_HYPOTHESIS for interpretations of fallible_evidence such as actor intent or reports. '
    'Nearby operations give context at their own op_seq. Keep the cited frame anchor unchanged. '
    'Each record needs id, polarity (success or failure), authority_tier, precondition, guidance, '
    'temporal_anchor, provenance (root_cause, rationale, predicted_vs_observed, model_id), status active, '
    'created_revision and last_verified_revision. Set both revisions to the proposed revision for new records. '
    'Keep created_revision and precondition on edits and set last_verified_revision to the proposed revision. '
    'Use at most 32 records. IDs match ^[a-z0-9][a-z0-9-]{0,63}$. '
    'Code-point limits: precondition 200, guidance 400, source_id 128, clock_label 64 (or null). '
    'Use single-line plain text without brackets [ or ], control characters or reserved markers '
    '(<<<, >>>, NON-AUTHORITATIVE, OPERATOR_CONTRACT). Use precise observable preconditions. '
    'Set token_count to zero for the host to compute.'
)


@dataclass(frozen=True)
class ModelSettings:
    model: str
    service_tier: str = 'default'
    routing: dict | None = None
    max_output_tokens: int | None = None
    timeout_seconds: float = 120.0


@dataclass(frozen=True)
class Reply:
    """What one broker call produced. `tokens` is None when the provider reported no usable usage."""
    candidate: dict | None
    tokens: int | None
    failure: str | None
    status: int | None = None
    spend_usd: str | None = None


def terminal_refusal(reason: str | None) -> bool:
    return isinstance(reason, str) and (reason.startswith('sleep_broker_refused:')
                                        or reason in ('402', 'broker-refusal', 'broker-revoked', 'revoked',
                                                      'reserve-protected', 'claim_paused_terminal'))


def _prompt_bound(model, wire, body):
    return (OPENROUTER.prompt_bound or body_token_bound)(model, wire, body)


def _observation_order(observations, transition_sources):
    ordered = sorted(observations.items(), key=lambda row: (row[1].op_seq, row[0]))
    if not ordered:
        return
    priority = [row for row in ordered if row[0] in transition_sources]
    priority.extend(row for row in ordered if row[1].fallible_evidence)
    content = set()
    for row in ordered:
        item = row[1]
        signature = (item.verified_evidence, item.nearby_operations)
        if item.mechanically_grounded and signature not in content:
            content.add(signature)
            priority.append(row)
    priority.extend(row for row in ordered if row[1].grounded)
    priority.extend((ordered[0], ordered[-1]))
    seen = set()
    for row in priority:
        if row[0] not in seen:
            seen.add(row[0])
            yield row
    # Interleave the remaining time spans so a small packet covers the whole range.
    intervals = deque([(0, len(ordered))])
    while intervals:
        left, right = intervals.popleft()
        middle = (left + right) // 2
        row = ordered[middle]
        if row[0] not in seen:
            yield row
        if left < middle:
            intervals.append((left, middle))
        if middle + 1 < right:
            intervals.append((middle + 1, right))


def request_body(settings: ModelSettings, seed, observations, transitions, token_budget):
    """Pack closed evidence and reserve a viable completion inside the RSI allowance."""
    envelope = canonical(dict(notes=seed, prunes=[], evidence_resolved=True))
    min_completion = math.ceil(len(envelope.encode('utf-8')) / 4) + MIN_COMPLETION_TOKENS
    configured_cap = (settings.max_output_tokens if settings.max_output_tokens is not None
                      else max(DEFAULT_MAX_OUTPUT_TOKENS, min_completion))
    ceiling = min(configured_cap, token_budget)
    if ceiling < min_completion:
        return None
    body = dict(model=settings.model, stream=False, max_completion_tokens=min_completion,
                service_tier=settings.service_tier, messages=[dict(role='system', content=SYSTEM)])
    if settings.routing is not None:
        body['provider'] = settings.routing
    selected, supplied_transitions = {}, []

    def encode(output):
        body['messages'][1:] = [dict(role='user', content=canonical(dict(
            next_revision=seed, observations=[selected[source] for source in sorted(
                selected, key=lambda source: (observations[source].op_seq, source))],
            transitions=supplied_transitions)))]
        body['max_completion_tokens'] = output
        wire = json.dumps(body, separators=(',', ':')).encode()
        return wire if _prompt_bound(settings.model, wire, body) + output <= token_budget else None

    if encode(min_completion) is None:
        return None
    for item in transitions:
        supplied_transitions.append(asdict(item))
        if encode(min_completion) is None:
            supplied_transitions.pop()
        if len(supplied_transitions) == MAX_PROMPT_OBSERVATIONS:
            break
    grounded = bool(supplied_transitions)
    for source, item in _observation_order(observations, {entry['source_id'] for entry in supplied_transitions}):
        if not grounded and not item.grounded:
            continue
        entry = asdict(item)
        del entry['mechanically_grounded']
        selected[source] = dict(source_id=source, **entry)
        if encode(min_completion) is None:
            del selected[source]
        else:
            grounded |= item.grounded
        if len(selected) == MAX_PROMPT_OBSERVATIONS:
            break
    if not selected or not grounded:
        return None

    low, high = min_completion, ceiling
    while low < high:
        output = (low + high + 1) // 2
        if encode(output) is None:
            high = output - 1
        else:
            low = output
    return encode(low), low


def _proposal(result):
    proposal = strict_loads(result['choices'][0]['message']['content'])
    if not isinstance(proposal, dict) or proposal.keys() != {'notes', 'prunes', 'evidence_resolved'}:
        raise ValueError('Expected the closed Sleep proposal envelope')
    document = proposal['notes']
    if isinstance(document, dict):
        try:
            document['token_count'] = operational_notes.estimate_tokens(document)
        except (KeyError, TypeError, ValueError):
            pass  # a malformed proposal is kept as rejected evidence
    return proposal


def _status_after_cut(host, port, base, timeout):
    """A cut can be retried only while the same capability is still live."""
    client = http.client.HTTPConnection(host, port, timeout=min(timeout, 2.0))
    try:
        client.request('GET', base + STATUS_PATH)
        response = client.getresponse()
        if response.getheader(REFUSAL_HEADER) == 'broker-revoked':
            return 'sleep_broker_refused:broker-revoked'
        if response.status == 204:
            return 'sleep_model_failed'
    except (OSError, http.client.HTTPException):
        pass
    finally:
        client.close()
    return 'sleep_broker_refused:status-unavailable'


def call(broker_url: str, body: bytes, *, request_id: str, actor_id: str | None = None,
         timeout: float = 120.0) -> Reply:
    host, port, base = validate_broker_url(broker_url)
    headers = {'Content-Type': 'application/json', REQUEST_HEADER: request_id}
    if actor_id is not None:
        headers[ACTOR_HEADER] = actor_id
    client = http.client.HTTPConnection(host, port, timeout=timeout)
    status = None
    try:
        client.request('POST', base + PATH, body, headers)
        response = client.getresponse()
        status = response.status
        refusal = response.getheader(REFUSAL_HEADER)
        raw = response.read(MAX_RESPONSE + 1)
    except (OSError, http.client.HTTPException):
        client.close()
        reason = 'sleep_model_failed' if status is None else _status_after_cut(host, port, base, timeout)
        return Reply(None, None, reason, status)
    finally:
        client.close()
    if refusal is None and raw:
        try:
            error = strict_loads(raw).get('error', {})
            if (isinstance(error, dict) and isinstance(error.get('code'), str)
                    and (error.get('type') in ('broker_refusal', 'broker-refusal') or terminal_refusal(error['code']))):
                refusal = error['code']
        except (AttributeError, ValueError, RecursionError):
            pass
    if refusal is not None or status == 402:
        code = refusal or 'payment-required'
        if not re.fullmatch(r'[a-z0-9_-]{1,80}', code):
            code = 'policy-refusal'
        # Revocation can interrupt an upstream response. A 402 alone cannot establish zero usage.
        pre_dispatch = code in ('reserve-protected', 'envelope-exhausted', 'unknown-capability', 'unpriced-model')
        return Reply(None, 0 if pre_dispatch else None, f'sleep_broker_refused:{code}', status,
                     '0' if pre_dispatch else None)
    if status != 200 or len(raw) > MAX_RESPONSE:
        return Reply(None, None, 'sleep_model_failed', status)
    try:
        spend = reported_cost_usd(raw)
    except (ValueError, ArithmeticError):
        spend = None
    tokens = None
    try:
        result = strict_loads(raw)
        tokens = response_tokens(result)
        proposal = _proposal(result)
    except (ValueError, KeyError, IndexError, TypeError, RecursionError):
        return Reply(None, tokens, 'sleep_model_failed', status, spend)
    return Reply(proposal, tokens, None, status, spend)


def prepare(settings: ModelSettings, *, seed, observations, transitions, token_budget: int):
    """The wire body and the most tokens the call can spend (prompt bound plus output limit), or None."""
    built = request_body(settings, seed, observations, transitions, token_budget)
    if built is None:
        return None
    body, output = built
    return body, _prompt_bound(settings.model, body, json.loads(body)) + output
