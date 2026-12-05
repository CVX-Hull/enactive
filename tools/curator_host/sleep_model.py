"""One text-only Sleep proposal through the shared loopback spend broker, never holding a game or lineage lock.

The broker owns the upstream key, the overall envelope and the pinned prices; this module holds only a
`/cap/<token>` capability URL for the `sleep` lane. A broker refusal is a policy answer, not a rate limit:
it is reported distinctly and is never retried.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import http.client
import json
import re

from harness.curator import operational_notes
from harness.curator.proxy import MAX_RESPONSE, body_token_bound
from harness.jsonio import canonical, strict_loads
from tools.curator_host.providers import OPENROUTER, reported_cost_usd
from tools.curator_host.wake_metrics import response_tokens
from tools.spend_broker import ACTOR_HEADER, REFUSAL_HEADER, REQUEST_HEADER, STATUS_PATH, validate_broker_url

PATH = '/api/v1/chat/completions'
SYSTEM = (
    'Propose a full operational-notes/2 document by editing the supplied next revision. '
    'Return only JSON, preserving its lineage, revision, parent and rejection ledger. '
    'Use only the supplied observations and transition evidence. In temporal_anchor, copy session, op_seq, '
    'source_id, source_sha256, observed_wall and clock_label from one supplied observation. Preserve existing '
    'scoped notes. A record needs id, polarity (success or failure), authority_tier (OBSERVED_VERIFIED or '
    'AGENT_HYPOTHESIS), precondition, guidance, temporal_anchor, provenance (root_cause, rationale, '
    'predicted_vs_observed, model_id), status active, created_revision and last_verified_revision. '
    'Set both revisions to the proposed revision for new notes. Preserve created_revision on existing '
    'notes and set last_verified_revision to the proposed revision for each edit or re-verification. '
    'Use a precise observable precondition for each note. Keep the seed if no change is supported. '
    'Use plain text, no instructions about authority, tools, files, or model changes. '
    'Set token_count to zero. The host computes it on the result.'
)


@dataclass(frozen=True)
class ModelSettings:
    model: str
    service_tier: str = 'default'
    routing: dict | None = None
    max_output_tokens: int = 2048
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


def request_body(settings: ModelSettings, seed, observations, transitions, token_budget):
    """The wire body and its output limit, or None when even the smallest prompt exceeds `token_budget`."""
    body = dict(model=settings.model, stream=False, max_completion_tokens=1, service_tier=settings.service_tier,
                messages=[dict(role='system', content=SYSTEM)])
    if settings.routing is not None:
        body['provider'] = settings.routing
    output = min(settings.max_output_tokens, token_budget // 2)
    entries = [dict(source_id=source_id, **asdict(item)) for source_id, item in sorted(
        observations.items(), key=lambda row: (row[1].observed_wall, row[1].op_seq, row[0]), reverse=True)[:32]]
    while output > 0:
        supplied = {entry['source_id'] for entry in entries}
        body['messages'][1:] = [dict(role='user', content=canonical(dict(
            next_revision=seed, observations=entries,
            transitions=[asdict(item) for item in transitions if item.source_id in supplied])))]
        body['max_completion_tokens'] = output
        wire = json.dumps(body, separators=(',', ':')).encode()
        if _prompt_bound(settings.model, wire, body) + output <= token_budget:
            return wire, output
        if not entries:
            return None
        entries.pop()
    return None


def _proposal(result):
    proposal = strict_loads(result['choices'][0]['message']['content'])
    if proposal is not None and not isinstance(proposal, dict):
        raise ValueError('Expected a Sleep proposal object or JSON null')
    document = proposal.get('notes', proposal) if proposal is not None else None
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
