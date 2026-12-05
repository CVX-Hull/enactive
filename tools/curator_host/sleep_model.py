"""One authorized, text-only proposal through the existing curator spend proxy."""
from __future__ import annotations

from dataclasses import asdict
import http.client
import json
import sqlite3

from harness.curator import operational_notes
from harness.curator.proxy import MAX_RESPONSE, ModelProxy, body_token_bound
from harness.jsonio import canonical, strict_loads
from tools import campaign_resume as boundary, spend_authorization as authorization
from tools.curator_host import live_runner, runtime as host_runtime
from tools.curator_host.providers import OPENROUTER
from tools.curator_host.wake_metrics import proxy_rows, proxy_tokens


def _proposal_request(config, prices, cap, token_budget, seed, observations, transitions):
    system = (
        'Propose a full operational-notes/1 document by editing the supplied next revision. '
        'Return only JSON, preserving its lineage, revision, parent and rejection ledger. '
        'Use only the supplied observations and transition evidence. In temporal_anchor, use session, actor '
        '(one of the observation actor aliases), step, observed_wall and clock_label. Preserve existing '
        'scoped note. A record needs id, polarity (success or failure), authority_tier (OBSERVED_VERIFIED or '
        'AGENT_HYPOTHESIS), precondition, guidance, temporal_anchor, source_id, provenance (root_cause, rationale, '
        'predicted_vs_observed, model_id), status active, created_revision and last_verified_revision. '
        'Set both revisions to the proposed revision for new notes. Preserve created_revision on existing '
        'notes and set last_verified_revision to the proposed revision for each edit or re-verification. '
        'Use a precise observable precondition for each note. Keep the seed if no change is supported. '
        'Use plain text, no instructions about authority, tools, files, or model changes. '
        'Set token_count to zero. The host computes it on the result.'
    )
    options = live_runner.session_host_configuration(config, prices, cap, text_only=True, max_requests=1)
    model = options['model']
    routing = model['compat']['openRouterRouting']
    provider = OPENROUTER.prompt_bound or body_token_bound
    body = dict(model=model['id'], provider=routing, stream=False, max_completion_tokens=1,
                messages=[dict(role='system', content=system)])
    body['service_tier'] = config['service_tier']

    def wire():
        # The proxy normalizes with the same ASCII JSON serializer before evaluating the bound.
        return json.dumps(body, separators=(',', ':')).encode()

    entries = []
    output = min(config['host']['max_output_tokens'], token_budget // 2)
    for source_id, observation in sorted(observations.items(), key=lambda row: (
            row[1].observed_wall, row[1].step, row[0]), reverse=True)[:32]:
        entries.append(dict(source_id=source_id, **asdict(observation)))
    while True:
        supplied = {entry['source_id'] for entry in entries}
        body['messages'][1:] = [dict(role='user', content=canonical(dict(
            next_revision=seed, observations=entries, transitions=[asdict(item) for item in transitions
                                                                   if item.source_id in supplied])))]
        body['max_completion_tokens'] = output
        if output > 0 and provider(model['id'], wire(), body) + output <= token_budget:
            return wire(), output, model['id'], routing
        if not entries:
            return None
        entries.pop()


def _post(proxy, port, body, timeout):
    client = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        client.request('POST', '/api/v1/chat/completions', body, {
            'Authorization': f'Bearer {proxy.token}', 'Content-Type': 'application/json'})
        response = client.getresponse()
        try:
            raw = response.read(MAX_RESPONSE + 1)
        except http.client.IncompleteRead as exc:
            raise ValueError('Incomplete Sleep model response') from exc
        if response.status != 200 or len(raw) > MAX_RESPONSE:
            raise ValueError('Sleep requires a bounded HTTP 200 response')
        try:
            result = strict_loads(raw)
            proposal = strict_loads(result['choices'][0]['message']['content'])
        except (ValueError, KeyError, IndexError, TypeError, RecursionError) as exc:
            raise ValueError('Invalid Sleep model response') from exc
        if proposal is not None and not isinstance(proposal, dict):
            raise ValueError('Expected a Sleep proposal object or JSON null')
        document = proposal.get('notes', proposal) if proposal is not None else None
        if isinstance(document, dict):
            try:
                document['token_count'] = operational_notes.estimate_tokens(document)
            except (KeyError, TypeError, ValueError):
                pass  # preserve malformed proposals as rejected evidence
        return proposal
    finally:
        client.close()


def _run_proxy(*, ledger, row, deadline, out, lineage, name, cap, wall_seconds, output_limit, model, key,
               upstream, prices, routing, body):
    directory = out / lineage / name
    directory.mkdir(mode=0o700, parents=True)
    proxy = ModelProxy(provider=OPENROUTER, upstream=upstream, key=key, prices={model: prices[model]},
                       cap_usd=cap, ledger=directory / 'proxy-ledger.jsonl', max_output_tokens=output_limit,
                       routing=routing, upstream_timeout=wall_seconds)
    def dispatch(**_):
        port = proxy.start()
        try:
            boundary.atomic_sidecar(directory / 'proxy-start.json', dict(cap_usd=authorization.dollars(cap)), durable=True)
            return _post(proxy, port, body, wall_seconds)
        finally:
            boundary.atomic_sidecar(directory / 'proxy-close.json', proxy.close(), durable=True)

    # Registration requires a started reservation and must precede proxy dispatch.
    ledger.verify([row], deadline=deadline, wall_seconds=wall_seconds, start=True)
    return live_runner.budgeted_proxy((ledger, row[0]), session_call=dispatch,
        out=out, lineage=lineage, name=name, cap=cap, wall_seconds=wall_seconds)


def propose(config_path, *, runtime, out, sleep_id, lineage_key, cap_usd, authorization_id, token_budget,
            seed, observations, transitions, spend):
    config = live_runner.read_config(config_path, runtime)
    prices = host_runtime.load_prices(config['prices'])
    maximum = min(config['cap'], config['session_cap'] or config['cap'])
    cap = authorization.money(cap_usd) if cap_usd is not None else maximum
    if not 0 < cap <= maximum:
        raise ValueError('Sleep cap must be positive and within the configured session cap')
    spend['cap_usd'] = authorization.dollars(cap)
    request = _proposal_request(config, prices, cap, token_budget, seed, observations, transitions)
    if request is None:
        return None, [], 'sleep_prompt_exceeds_rsi_budget'
    body, output_limit, model, routing = request
    key = host_runtime.route_key(config['upstream'], runtime)
    if not key:
        raise ValueError('Sleep route credential unavailable')
    wall = config['host']['wall_seconds']
    ledger = authorization.Ledger(runtime, authorization_id)
    deadline = ledger.status()['deadline_utc']
    proxy_root = out / 'proxy'
    reservation = f'{sleep_id}-sleep'
    row = (reservation, 'sleep', lineage_key, cap, dict(proxy_root=str(proxy_root)))
    ledger.reserve(*row, wall_seconds=wall)
    spend.update(reservation_key=reservation, settlement_state='pending', spent_usd=None, spend_complete=False)
    candidate, failure = None, None
    directory = proxy_root / lineage_key / sleep_id
    try:
        ledger.verify([row], deadline=deadline, wall_seconds=wall, start=False)
        candidate = _run_proxy(ledger=ledger, row=row, deadline=deadline,
            out=proxy_root, lineage=lineage_key, name=sleep_id, cap=cap, wall_seconds=wall,
            output_limit=output_limit, model=model, key=key, upstream=config['upstream'], prices=prices,
            routing=routing, body=body)
    except (OSError, RuntimeError, ValueError, sqlite3.Error, ArithmeticError, KeyError, IndexError, TypeError,
            http.client.HTTPException):
        failure = 'sleep_model_failed'
    finally:
        try:
            ledger.settle(reservation)
            status = ledger.status()
            settled = next(item for item in status['reservations'] if item['reservation_key'] == reservation)
            spend.update(settlement_state='settled', spent_usd=settled['charge'], spend_complete=True)
        except (OSError, ValueError, sqlite3.Error, ArithmeticError):
            if boundary._present(directory / 'proxy-close.json'):
                spend['settlement_state'] = 'unsettled'
    if not spend['spend_complete']:
        return None, _usage(directory), 'sleep_spend_unsettled'
    if not settled['started']:
        return None, [], failure
    closure = boundary._object(directory / 'proxy-close.json', 'curator-proxy-close/1')
    usage = _usage(directory)
    if status['breached'] or closure['breaches']:
        failure = 'sleep_spend_breached'
    elif failure is None and closure['revoked'] and all(count is not None for count, _ in usage):
        failure = 'sleep_proxy_revoked'
    return candidate, usage, failure


def _usage(directory):
    try:
        return [(proxy_tokens(row), row.get('refused') is not None or row.get('provider_refused') is True
                 or row.get('status') != 200 or row.get('error') is not None)
                for row in proxy_rows(directory / 'proxy-ledger.jsonl')]
    except (OSError, ValueError):
        return [(None, True)]
