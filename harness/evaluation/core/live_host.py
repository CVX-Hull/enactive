"""Fold newly decoded host events into indexed request, tool, and metric state."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict

from harness.contracts import PLAYER_SOURCE_READ

from .host import (CREATING_TOOLS, LARGE_REWRITE_CACHE_TOKENS, UNCERTAIN_DELIVERY, HostFacts, Request, ToolCall,
                   complete_request, finish_call, record_ids)
from .metrics import _row
from .records import EventRow, dumps
from .sources import HostEvent, is_delivered_exposure


def _request_counts(request):
    priced = request.dollars is not None
    cost = request.dollars or 0.0
    large = (request.cache_write_tokens or 0) > LARGE_REWRITE_CACHE_TOKENS and priced
    return dict(requests=1, priced=int(priced), cost=cost,
        missing_usage=int(not request.usage_available and not request.pre_dispatch_refusal),
        cache=request.cache_write_dollars or 0.0 if priced else 0.0,
        cache_requests=int(priced and bool(request.cache_write_dollars)), large=int(large),
        large_cost=cost if large else 0.0) | (
        {f'{request.rewrite_cause}_large': 1, f'{request.rewrite_cause}_cost': cost} if large else {})


class LiveHost:
    def __init__(self, rows):
        self.rows = rows
        self.db = rows.db
        self.state = rows.get('host', 'summary', {})
        self.counts = Counter(self.state.get('counts', {}))
        self.tools = self.state.setdefault('tools', {})
        self.knowledge = Counter(self.state.get('knowledge', {}))
        self.changed_estimates = set()

    def advance(self, traces):
        for actor, events in traces.items():
            state = self.rows.get('actor', actor, {})
            requests = {}
            original = {}
            projected = set()

            def request_for(key, *, logical=False):
                if not isinstance(key, str):
                    return None
                if key not in requests:
                    data = self.rows.get('request', dumps([actor, key]))
                    if data is None and logical:
                        latest = self.rows.get('logical', dumps([actor, key]))
                        return request_for(latest['key']) if latest else None
                    if data is not None:
                        original[key] = Request(**data)
                    requests[key] = Request(**data) if data is not None else None
                return requests[key]

            for event in events:
                fields, kind = event.fields, event.type
                key = fields.get('request_id')
                if kind == 'host-start':
                    self.state.setdefault('first_actor', actor)
                    self.state.setdefault('opening', {name: fields[name] for name in ('model', 'provider', 'effort', 'provider_routing')
                                                       if name in fields})
                    previous_actor = self.state.get('last_actor')
                    if previous_actor is not None:
                        self.rows.get('actor', previous_actor, {})['successor'] = actor
                        state['predecessor'] = previous_actor
                        self.changed_estimates.add(previous_actor)
                    self.state['last_actor'] = actor
                elif kind == 'request-start':
                    logical = fields.get('logical_request_id') or key
                    identity = dumps([actor, logical])
                    previous = self.rows.get('logical', identity)
                    decision = previous['decision'] if previous else None
                    if decision is None:
                        self.state['decisions'] = decision = self.state.get('decisions', 0) + 1
                    attempt = previous['attempt'] + 1 if previous else 1
                    pending_retry = self.rows.get('retry', dumps([actor, key]))
                    requests[key] = Request(key, logical, actor, decision,
                                            event.monotonic_ms, event.wall, attempt, retry=bool(pending_retry))
                    if inherited := self.rows.get('rewrite', identity):
                        requests[key].rewrite_cause = inherited[1]
                    self.rows.put('logical', identity, dict(previous or {}, key=key, attempt=attempt, decision=decision,
                                                           start_ms=previous['start_ms'] if previous else event.monotonic_ms))
                elif kind == 'provider-retry':
                    request = request_for(key, logical=fields.get('stage') == 'started')
                    if fields.get('stage') == 'started':
                        if request:
                            request.retry = True
                        self.rows.put('retry', dumps([actor, key]), True)
                    elif request and fields.get('stage') == 'eligible' and isinstance(fields.get('retry_class'), str):
                        request.retry_class = fields['retry_class']
                elif kind in ('request-fetch-start', 'response-first-chunk', 'response-complete', 'abort', 'broker-refusal'):
                    request = request_for(key, logical=kind != 'broker-refusal')
                    if request is None:
                        continue
                    if kind == 'response-complete':
                        tokens, dollars = request.tokens or 0, request.dollars or 0.0
                        complete_request(request, event)
                        self.state['tokens'] = self.state.get('tokens', 0) + (request.tokens or 0) - tokens
                        # Keep the order of addition identical to cumulative accounting on a sealed run.
                        self.state['dollars'] = self.state.get('dollars', 0.0) + ((request.dollars or 0.0) - dollars)
                        if request.decision is not None:
                            self.rows.put('accounting', str(request.decision), [self.state['tokens'], self.state['dollars']])
                    elif kind == 'request-fetch-start':
                        request.fetch_ms = event.monotonic_ms
                        if logical := self.rows.get('logical', dumps([actor, request.logical])):
                            logical.setdefault('first_fetch_ms', event.monotonic_ms)
                    elif kind == 'response-first-chunk':
                        request.first_ms = event.monotonic_ms
                    else:
                        request.aborted = True
                        if kind == 'broker-refusal':
                            request.retry_class = 'broker-refusal'
                elif kind in ('tool-start', 'tool-refused', 'tool-result'):
                    self._tool(state, event, request_for(key, logical=True) if kind != 'tool-result' else None)
                elif kind in ('context-manifest', 'context-image-projection', 'context-cut'):
                    self._context(state, event, request_for(key))
                    if kind == 'context-image-projection' and isinstance(key, str):
                        projected.add(key)
                elif kind == 'context-estimate' and type(fields.get('tokens')) in (int, float):
                    estimate = int(fields['tokens'])
                    state.setdefault('first_estimate', estimate)
                    state['last_estimate'] = estimate
                    self.changed_estimates.add(actor)
                    if state.get('predecessor'):
                        self.changed_estimates.add(state['predecessor'])
                elif kind in ('knowledge-delivery', 'knowledge-undelivered'):
                    self.knowledge['events'] += 1
                    exposed = kind == 'knowledge-delivery' and is_delivered_exposure(fields)
                    outcome = ('undelivered' if kind == 'knowledge-undelivered' else
                               fields.get('outcome', 'delivered' if exposed else None))
                    if isinstance(outcome, str):
                        outcomes = self.state.setdefault('delivery_outcomes', {})
                        outcomes[outcome] = outcomes.get(outcome, 0) + 1
                    if exposed:
                        self.knowledge['exposed'] += 1
                        version = fields.get('version')
                        version = version if isinstance(version, str) and version else None
                        if fields.get('kind') == 'briefing':
                            self.state.setdefault('briefing', version)
                        self.state['closing'] = version
                elif kind == 'tail-notice':
                    self.counts['stall_notices'] += 'stall-detected' in (fields.get('kinds') or ())
                elif kind in ('control-accepted', 'player-finish', 'settled'):
                    self._ending(state, event)
            for key, request in requests.items():
                if request is not None and (request != original.get(key) or key in projected):
                    self._save_request(request, original.get(key))
        self.state['counts'] = dict(self.counts)
        self.state['knowledge'] = dict(self.knowledge)

    def _context(self, state, event, request):
        actor, fields = event.actor, event.fields
        key = fields.get('request_id')
        projection = dumps([actor, key])
        if event.type == 'context-cut':
            if fields.get('outcome') == 'cut':
                self.knowledge['cuts'] += 1
                uncovered = fields.get('uncovered_turns')
                if type(uncovered) is int and uncovered >= 0:
                    self.knowledge['cut_fields'] += 1
                    self.knowledge['uncovered'] += uncovered > 0
                self.rows.put('cut', projection, True)
                if request and request.role == 'player':
                    request.rewrite_cause = 'cut'
            return
        if event.type == 'context-image-projection':
            omitted = fields.get('omitted_images')
            if type(omitted) in (int, float) and isinstance(key, str):
                self.rows.put('omitted', projection, int(omitted))
                if request and not request.manifest and request.role == 'player':
                    self._rewrite(state, request, 'projection', omitted)
            if (type(omitted) in (int, float) and omitted > 0) or fields.get('blocked'):
                self._emit(event, 'context_eviction', dict(actor=actor, omitted_images=omitted,
                    retained_images=fields.get('retained_images'), blocked=bool(fields.get('blocked'))))
            return
        if request is None:
            return
        request.manifest = True
        parent = fields.get('base_request_id')
        indexes = fields.get('omitted_image_indexes')
        if isinstance(indexes, list):
            count = len(indexes)
        elif 'omitted_image_indexes' in fields:
            count = None
        elif 'base_request_id' in fields and parent is None:
            count = 0
        else:
            count = self.rows.get('manifest', dumps([actor, parent]))
        self.rows.put('manifest', projection, count)
        if request.role == 'player':
            self._rewrite(state, request, 'manifest', count)

    def _rewrite(self, state, request, source, count):
        actor, key, logical = request.actor, request.key, request.logical
        identity = dumps([actor, logical])
        inherited = self.rows.get('rewrite', identity)
        previous = state.get(f'previous_{source}', 0)
        if self.rows.get('cut', dumps([actor, key])):
            request.rewrite_cause = 'cut'
        elif inherited and inherited[0] != key:
            request.rewrite_cause = inherited[1]
        elif previous is not None and count is not None and count > previous:
            request.rewrite_cause = 'eviction'
        state[f'previous_{source}'] = count
        self.rows.put('rewrite', identity, [key, request.rewrite_cause])

    def _save_request(self, request, previous):
        scoped = dumps([request.actor, request.key])
        self.rows.put('request', scoped, asdict(request))
        for sign, item in ((-1, previous), (1, request)):
            if item:
                for key, value in _request_counts(item).items():
                    self.counts[key] += sign * value
        self._save_logical(request)
        host = HostFacts((), requests=[request])
        if (omitted := self.rows.get('omitted', scoped)) is not None:
            host.omitted[request.actor, request.key] = omitted
        row = host.request_rows()[0]
        self.db.execute('INSERT OR REPLACE INTO requests(request_id,actor,wall,attempt,input_tokens,cache_read,cache_write,'
                        'output_tokens,dollars,retry_class,omitted_images,manifest) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                        tuple(asdict(row).values()))

    def _save_logical(self, request):
        logical = self.rows.get('logical', dumps([request.actor, request.logical]))
        before = logical.get('summary', {})
        abort = before.get('aborted', False) or request.aborted
        non_tool = request.stop_reason == 'stop' or before.get('non_tool', False)
        retry = logical['attempt'] > 1 or request.retry
        after = dict(players=True, retry=retry, aborted=abort, non_tool=non_tool,
                     flagged=retry or abort or non_tool)
        for key, value in after.items():
            self.counts[key] += int(value) - int(before.get(key, False))
        logical['summary'] = after
        if request.completed:
            start, fetch = logical['start_ms'], logical.get('first_fetch_ms')
            times = {
                'response': request.end_ms - start if start is not None and request.end_ms >= start else None,
                'first_chunk': request.first_ms - fetch
                if fetch is not None and request.first_ms is not None and request.first_ms >= fetch else None,
            }
            for series, value in times.items():
                old = logical.get(series)
                if old != value:
                    self.rows.sample(series, old, -1)
                    self.rows.sample(series, value)
                    logical[series] = value

    def _tool(self, state, event, request):
        actor, fields, kind = event.actor, event.fields, event.type
        request_id, call_id = fields.get('request_id'), fields.get('tool_call_id')
        identity = dumps([actor, request_id, call_id])
        data = self.rows.get('open_call', identity)
        call = ToolCall(**data) if data is not None else None
        if kind == 'tool-start' or (kind == 'tool-refused' and call is None):
            index = state.get('calls', 0)
            state['calls'] = index + 1
            tool = str(fields.get('tool'))
            arguments = fields.get('arguments')
            call = ToolCall(actor, index, event.wall, event.line, request.decision if request else None, tool,
                arguments if kind == 'tool-start' and isinstance(arguments, dict) else {},
                request_id if isinstance(request_id, str) else None, call_id if isinstance(call_id, str) else None,
                event.monotonic_ms)
            entry = self.tools.setdefault(tool, dict(calls=0, refused=0, errors=0))
            entry['calls'] += 1
            self.counts['tools'] += 1
            if tool == 'player_source' and 'zoom' in call.arguments:
                self.counts['zoom'] += 1
        if kind == 'tool-start':
            self.rows.put('open_call', identity, asdict(call))
            if call.tool in CREATING_TOOLS and call.wall is not None and call.decision is not None:
                self.db.execute('INSERT INTO live_host_starts VALUES(?,?,?,?)',
                                (actor, call.wall, call.line, call.decision))
                if self.rows.get('accounting', str(call.decision)) is None:
                    self.rows.put('accounting', str(call.decision),
                                  [self.state.get('tokens', 0), self.state.get('dollars', 0.0)])
            return
        if kind == 'tool-refused':
            payload = dict(actor=actor, tool=fields.get('tool'), reason=fields.get('reason'), delivery=fields.get('delivery'))
            self._emit(event, 'tool_refused', payload)
            if fields.get('delivery') in UNCERTAIN_DELIVERY:
                self._emit(event, 'custody_stop', dict(actor=actor, cause='fence', tool=payload['tool'], delivery=payload['delivery']))
                self.state['custody_stop'] = True
            call.refused = True
        elif call is not None:
            finish_call(call, event)
        if call is not None:
            self._save_call(identity, call)

    def _save_call(self, identity, call):
        actor = call.actor
        self.rows.put('open_call', identity, None)
        count = self.tools[call.tool]
        count['errors'] += int(call.error)
        count['refused'] += int(call.refused)
        if call.finished and not call.error and call.tool in ('player_knowledge_read', 'player_knowledge_query'):
            self.counts['memory_reads'] += 1
            self.rows.event(f'host:{actor}:{call.line}:memory_read', EventRow(0, 0, 'memory_read', 'harness', None,
                dict(actor=actor, tool=call.tool, record_ids=record_ids(call), call=call.index,
                     **({'history': call.history} if call.history else {}))), timed=True, wall=call.wall)
        if call.tool == 'player_source' and isinstance(call.result, dict):
            origin = call.result.get('origin')
            if (call.result.get('schema') == PLAYER_SOURCE_READ and isinstance(origin, dict)
                    and origin.get('scope') == 'ancestor-session'):
                self.counts['ancestors'] += 1
        for row in HostFacts((), calls=[call]).tool_rows():
            self.db.execute('INSERT OR REPLACE INTO tool_calls(request_id,tool_call_id,actor,decision,tool,status,latency_ms,'
                            'result_bytes,wall,operation_id) VALUES(?,?,?,?,?,?,?,?,?,?)', tuple(asdict(row).values()))

    def _emit(self, event, kind, payload, *, remove=False):
        self.rows.event(f'host:{event.actor}:{event.line}:{kind}',
                        None if remove else EventRow(0, 0, kind, 'harness', None, payload),
                        timed=True, wall=event.wall)

    def _ending(self, state, event):
        actor, fields, kind = event.actor, event.fields, event.type
        control = fields.get('control_id')
        if kind == 'settled':
            state['settled'] = asdict(event)
        elif kind == 'control-accepted':
            self.state['controlled'] = True
            self.rows.put('control', dumps([actor, control]), asdict(event))
            if not state.get('finish'):
                state.setdefault('controls', []).append(asdict(event))
                self._emit(event, 'run_end', dict(actor=actor, reason='orderly_stop', control_id=control, orderly_stop=True))
        else:
            for old in state.pop('controls', []):
                self._emit(HostEvent(**old), 'run_end', {}, remove=True)
            state['finish'] = asdict(event)
            self._emit(event, 'run_end', dict(actor=actor, reason=fields.get('disposition'), control_id=control,
                orderly_stop=bool(control and self.rows.get('control', dumps([actor, control])))))

    def accounting(self, operation):
        row = self.db.execute('SELECT decision FROM live_host_starts WHERE actor=? AND wall<=? '
                              'ORDER BY wall DESC,line DESC LIMIT 1', (operation.actor, operation.created_wall)).fetchone()
        if row is None:
            return None, None, None
        decision = row[0]
        tokens, dollars = self.rows.get('accounting', str(decision), [0, 0.0])
        return decision, tokens, dollars

    def end_facts(self):
        actor = self.state.get('last_actor')
        facts = HostFacts((actor,) if actor else ())
        if actor:
            state = self.rows.get('actor', actor, {})
            if state.get('settled'):
                facts.settles[actor] = HostEvent(**state['settled'])
            if state.get('finish'):
                facts.finishes.append(HostEvent(**state['finish']))
        if self.state.get('controlled'):
            facts.controls.append(HostEvent(actor, 0, 'control-accepted', None, None, {}))
        return facts

    def carry_ratio(self, actor):
        before = self.rows.get('actor', actor, {})
        after = self.rows.get('actor', before['successor'], {}) if before.get('successor') else {}
        if before.get('last_estimate') and 'first_estimate' in after:
            return after['first_estimate'] / before['last_estimate']
        return None

    @property
    def present(self):
        return bool(self.counts['requests'])

    def metrics(self, decisions, hours, survival):
        counts, knowledge, tools = self.counts, self.knowledge, self.tools
        priced, dollars, players = counts['priced'], counts['cost'], counts['players']
        missing = None if self.present else 'no_host_requests'
        span_priced, span_dollars = 0, 0
        if survival is not None:
            span_priced, span_dollars = self.db.execute(
                'SELECT COUNT(dollars), COALESCE(SUM(dollars), 0) FROM requests WHERE wall BETWEEN ? AND ?',
                (survival['start']['wall'], survival['end_wall'])).fetchone()
        rows = [_row('pace.dollars_per_game_hour', span_dollars / hours if hours and span_priced else None,
                     span_priced, hours, missing or ('zero_game_hours' if not hours else
                                                     'no_priced_requests_in_span' if not span_priced else None)),
                _row('host.dollars_per_decision', dict(value=dollars / decisions if decisions and self.present else None,
                     excluded=counts['missing_usage']), priced, decisions,
                     missing or ('no_completed_decisions' if not decisions else
                                 'missing_usage_excluded' if counts['missing_usage'] else None)),
                _row('host.stall_notices', counts['stall_notices'], counts['stall_notices'], None),
                _row('host.cache_write_share', counts['cache'] / dollars if dollars else None,
                     counts['cache_requests'], dollars, None if dollars else (missing or 'zero_dollars')),
                _row('host.large_rewrite_share', counts['large_cost'] / dollars if dollars else None, counts['large'],
                     dollars, None if dollars else (missing or 'zero_dollars'))]
        for cause in ('cut', 'eviction', 'unknown'):
            rows.append(_row('host.large_rewrite_share_by_cause', counts[f'{cause}_cost'] / dollars if dollars else None,
                counts[f'{cause}_large'], dollars, None if dollars else (missing or 'zero_dollars'), key=cause))
        for series in ('response', 'first_chunk'):
            for label, fraction in (('p50', .5), ('p95', .95)):
                value, size = self.rows.quantile(series, fraction)
                rows.append(_row('host.latency', value, size, players,
                                 None if size else (missing or 'no_samples'), key=f'{series}.{label}'))
        rows.append(_row('host.retry_share', dict(value=counts['flagged'] / players if players else None,
            retries=counts['retry'], aborts=counts['aborted'], non_tool_stops=counts['non_tool']), counts['flagged'], players, missing))
        reads, deliveries = counts['memory_reads'], knowledge['exposed'] + self.state.get('delivery_outcomes', {}).get('empty-suppressed', 0)
        rows.append(_row('knowledge.reads', reads if self.present else None, reads, None, missing))
        rows.append(_row('knowledge.deliveries', deliveries if self.present else None, deliveries, knowledge['events'] or None, missing))
        for outcome, count in sorted(self.state.get('delivery_outcomes', {}).items()):
            rows.append(_row('knowledge.deliveries', count, count, knowledge['events'], key=outcome))
        cuts, measured, uncovered = knowledge['cuts'], knowledge['cut_fields'], knowledge['uncovered']
        rows.append(_row('context.uncovered_cuts', uncovered if self.present and (measured > 0 or cuts == 0) else None,
            uncovered, measured, missing or ('no_cuts' if not cuts else 'unrecorded_uncovered_turns' if measured < cuts else None)))
        sources = tools.get('player_source', {}).get('calls', 0)
        rows.append(_row('source.ancestor_reads', counts['ancestors'] if self.present else None, counts['ancestors'],
                         sources or None, missing or ('no_source_reads' if not sources else None)))
        rows.extend(_row('tools.calls', entry, entry['calls'], counts['tools'], key=tool) for tool, entry in tools.items())
        rows.append(_row('tools.calls', counts['zoom'] if self.present else None, counts['zoom'], sources, missing, key='player_source+zoom'))
        if not tools:
            rows.append(_row('tools.calls', None, 0, 0, missing or 'no_calls'))
        return rows
