"""Foreground Wake accounting and bounded evidence from closed operation batches.

The meter advances from a persisted byte offset through complete lines. The evidence
join reads only the closed byte interval claimed for its segment.
"""
from __future__ import annotations

from bisect import bisect_left
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import replace
import hashlib
from pathlib import Path
import re
import sqlite3

from harness.curator.operational_notes import MAX_PERSISTED_BYTES
from harness.jsonio import strict_loads
from harness.money import verified_pre_dispatch_refusal
from harness.trace import snapshot
from harness.trace.projection import KEY_PATTERN, tool_result, notes_pattern, notes_text
from harness.watch_terminal import actor_id_ordinal

PROMPT = ('input', 'cacheRead', 'cacheWrite')
FOREGROUND = (*PROMPT, 'output')
RESPONSE_TOKENS = ('prompt_tokens', 'completion_tokens')
THRESHOLD = 0.05
MAX_LINE_BYTES = 4 * 1024 * 1024
STATE_FIELDS = {'offsets', 'tokens', 'attempts', 'complete'}
OPERATION_TOOLS = {'computer_observe', 'computer_input', 'computer_result', 'player_handoff'}
MAX_EVIDENCE_ITEMS = 8
MAX_EVIDENCE_TEXT = 240
MAX_BATCH_CLAIMS = 256
PRIVATE_TEXT = re.compile(r'://|(?:^|\s)(?:[/~][\w.]|[a-z]:\\)|'
                          r'<<<|>>>|non-authoritative|operator_contract', re.IGNORECASE)


def count_fields(value, fields):
    if isinstance(value, dict) and all(type(value.get(key)) is int and value[key] >= 0 for key in fields):
        return sum(value[key] for key in fields)
    return None


def _foreground_tokens(event):
    if verified_pre_dispatch_refusal(event):
        return 0
    usage = event.get('usage') if event.get('usage_available') is True else None
    return count_fields(usage, FOREGROUND)


def response_tokens(body):
    """Prompt plus completion tokens a provider reported for one Sleep model call, or None."""
    return count_fields(body.get('usage') if isinstance(body, dict) else None, RESPONSE_TOKENS)


def rsi_budget(wake_tokens: int) -> int:
    """Cumulative Sleep tokens allowed below the 5% bound: `floor((W - 1) / 20)`, zero when `W < 21`."""
    if type(wake_tokens) is not int or wake_tokens < 0:
        raise ValueError('Wake tokens must be a non-negative integer')
    return max(0, (wake_tokens - 1) // 20)


def new_state() -> dict:
    return dict(offsets={}, tokens=0, attempts=0, complete=True)


def valid_state(value) -> dict:
    if (not isinstance(value, dict) or set(value) != STATE_FIELDS or not isinstance(value['offsets'], dict)
            or type(value['complete']) is not bool
            or any(type(value[key]) is not int or value[key] < 0 for key in ('tokens', 'attempts'))
            or any(type(v) is not int or v < 0 for v in value['offsets'].values())):
        raise ValueError('Invalid Wake meter state')
    for actor in value['offsets']:
        actor_id_ordinal(actor)
    return value


def advance(state: dict, traces: dict[str, Path], *, below_attempt: int | None = None) -> dict:
    """Fold newly appended foreground responses into `state`, in actor-ordinal order.

    `below_attempt` is the foreground attempt frontier: no attempt numbered at or above it is counted.
    Returns `{tokens, attempts, first_attempt, last_attempt}` for this advance only."""
    valid_state(state)
    delta = dict(tokens=0, attempts=0, first_attempt=state['attempts'] + 1, last_attempt=state['attempts'])
    for actor in sorted(traces, key=actor_id_ordinal):
        offset = state['offsets'].get(actor, 0)
        with Path(traces[actor]).open('rb') as stream:
            stream.seek(offset)
            while below_attempt is None or state['attempts'] + 1 < below_attempt:
                line = stream.readline(MAX_LINE_BYTES + 1)
                if not line.endswith(b'\n') or len(line) > MAX_LINE_BYTES:
                    break  # a partial tail waits for its newline; an oversized line is never half-read
                offset += len(line)
                if not line.strip():
                    continue
                event = strict_loads(line)
                if (not isinstance(event, dict) or event.get('type') != 'response-complete'
                        or event.get('purpose') != 'player'):
                    continue
                counted = _foreground_tokens(event)
                state['attempts'] += 1
                state['tokens'] += counted or 0
                state['complete'] &= counted is not None
                delta['attempts'] += 1
                delta['tokens'] += counted or 0
                delta['last_attempt'] = state['attempts']
        state['offsets'][actor] = offset
    return delta


def _already_settled(run, actor, ids, page_start):
    """Check only IDs absent from the new page against the indexed original operations."""
    with snapshot.admitted(run):
        uri = (run / snapshot.STORE).resolve().as_uri() + '?mode=ro'
        with closing(sqlite3.connect(uri, uri=True, timeout=snapshot.TRANSACTION_BOUND_SECONDS)) as db:
            for identity in ids:
                if db.execute('SELECT 1 FROM operations WHERE id=? AND actor=? AND seq<? AND settled=1',
                              (identity, actor, page_start)).fetchone() is None:
                    return False
    return True


def _not_submitted(result):
    """A typed refusal the service proved never reached the store names no operation to wait for."""
    return result.get('schema') == 'player-error/2' and result.get('submission') == 'none'


def closed_attempts(run, path, offset, operations, state, *, actor_ended, expected_host, session):
    """Fold complete foreground request batches whose computer results have all settled.

    A subsequent foreground start or the host's settlement closes the batch. Response completion
    alone cannot close it because the host dispatches the response's tools afterward.
    """
    seq_by_id = {row['id']: row['seq'] for row in operations}
    page_start = operations[0]['seq']
    end = page_start - 1
    if not path.is_file() or path.is_symlink():
        return end, offset
    actor = operations[0]['actor']
    request = None
    response = None
    answered = set()
    safe_offset = offset

    def close_batch(position):
        nonlocal end, safe_offset
        if request is None:
            safe_offset = position
            return True
        if response is None:
            return False
        previously_claimed = answered - seq_by_id.keys()
        if previously_claimed and not _already_settled(run, actor, previously_claimed, page_start):
            return False
        counted = _foreground_tokens(response)
        state['tokens'] += counted or 0
        state['attempts'] += 1
        state['complete'] &= counted is not None
        for identity in answered & seq_by_id.keys():
            end = max(end, seq_by_id[identity])
        safe_offset = position
        return True

    with path.open('rb') as stream:
        if offset == 0:
            line = stream.readline(MAX_LINE_BYTES + 1)
            if not line.endswith(b'\n') or len(line) > MAX_LINE_BYTES:
                return end, offset
            header = strict_loads(line)
            if (not isinstance(header, dict) or header.get('type') != 'host-start'
                    or (header.get('schema'), header.get('telemetry_version')) != expected_host
                    or header.get('actor_id') != actor or header.get('session') != session):
                raise ValueError('Sleep host trace differs from the current session or host contract')
            safe_offset = stream.tell()
        else:
            stream.seek(offset)
        while True:
            position = stream.tell()
            line = stream.readline(MAX_LINE_BYTES + 1)
            if not line.endswith(b'\n') or len(line) > MAX_LINE_BYTES:
                if not line and actor_ended:
                    close_batch(position)
                break
            event = strict_loads(line)
            if not isinstance(event, dict):
                raise ValueError('Expected a Sleep host event object')
            kind = event.get('type')
            if kind == 'settled':
                close_batch(stream.tell())
                break
            if kind == 'request-start' and event.get('purpose') == 'player':
                if not close_batch(position) or end == operations[-1]['seq']:
                    break
                request = event.get('request_id')
                if not isinstance(request, str) or not request:
                    raise ValueError('Sleep host request has no identity')
                response, answered = None, set()
            elif request is not None and event.get('request_id') == request:
                if kind == 'response-complete' and event.get('purpose') == 'player':
                    response = event
                elif kind == 'tool-result' and event.get('tool') in OPERATION_TOOLS:
                    result = tool_result(event.get('result'))
                    identity = result.get('operation_id')
                    if isinstance(identity, str) and not _not_submitted(result):
                        answered.add(identity)
    return end, safe_offset


def _text(value, private=None):
    if not isinstance(value, str):
        return ''
    value = ' '.join(value.split())
    if private is not None and private.search(value):
        return ''
    if not value.isprintable() or PRIVATE_TEXT.search(value) or KEY_PATTERN.search(value.encode()):
        return ''
    return value[:MAX_EVIDENCE_TEXT]


def _action(action):
    kind = action['type']
    if kind == 'key':
        return 'key ' + '+'.join([*action['modifiers'], repr(action['key'])])
    if kind == 'click':
        return f"{action['button']} click ({action['x']}, {action['y']})"
    if kind == 'wait':
        return f"wait {action['seconds']}s"
    if kind == 'text':
        return f"type {len(action['text'])} code points"
    return ''


def _receipt(value):
    disposition = value.get('disposition')
    if disposition not in ('delivered', 'rejected', 'partial', 'unknown'):
        return ''
    emitted = value.get('emitted_events')
    return f'{disposition} ({emitted} events)' if type(emitted) is int else disposition


def _mechanical(operation, private):
    kind, status = operation['kind'], operation['status']
    actions = strict_loads(operation['input_json'])
    final = strict_loads(operation['final_json'])
    evidence = []
    if actions:
        evidence.append('Actions: ' + ', '.join(map(_action, actions[:MAX_EVIDENCE_ITEMS])))
        if len(actions) > MAX_EVIDENCE_ITEMS:
            evidence.append(f'{len(actions) - MAX_EVIDENCE_ITEMS} additional actions')
    if status != 'completed' and (reason := _text(final.get('reason'), private)):
        evidence.append(f'Settlement reason: {reason}')
    receipts = Counter(filter(None, map(_receipt, final.get('receipts', []))))
    if receipts:
        evidence.append('Receipts: ' + ', '.join(f'{count} × {receipt}' for receipt, count in sorted(receipts.items())))
    if evidence or kind != 'observe' or status != 'completed':
        evidence.insert(0, f'{kind} settled as {status}')
    return tuple(evidence)


def _bounded_object(path, limit=65536):
    if path.is_symlink() or not path.is_file():
        return b'', {}
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('Wake evidence object exceeds its byte bound')
    value = strict_loads(raw)
    if not isinstance(value, dict):
        raise ValueError('Expected a Wake evidence object')
    return raw, value


def _handoff_summary(run, context, digest, operation, private):
    issued = strict_loads(operation['final_json']).get('handoff')
    if (not isinstance(issued, dict) or not isinstance(context, str) or not re.fullmatch('[a-f0-9]{32}', context)
            or not isinstance(digest, str) or issued.get('context_id') != context
            or issued.get('context_sha256') != digest):
        return ''
    try:
        raw, payload = _bounded_object(run/'contexts'/f'{context}.json')
    except (OSError, ValueError):
        return ''
    if (hashlib.sha256(raw).hexdigest() == digest and payload.get('context_id') == context
            and payload.get('session') == issued.get('session') and payload.get('actor_id') == operation['actor']):
        return _text(payload.get('summary'), private)
    return ''


def _trace_evidence(run, path, byte_range, operations, observations, private):
    """Collect fallible host claims from the exact closed byte interval of this segment."""
    by_id = {operation['id']: operation for operation in operations}
    observed_ops = sorted({observation.op_seq for observation in observations.values()})
    observed_set = set(observed_ops)
    evidence = defaultdict(list)
    if byte_range is None:
        return evidence
    start, end = byte_range
    if path.is_symlink():
        raise ValueError('Wake host evidence must be a regular log')

    def flush(events, answered):
        anchors = [operation['seq'] for operation in answered.values() if operation['seq'] in observed_set]
        for call, cited, handoff, message in events:
            operation = by_id.get(handoff[0]) if handoff is not None else answered.get(call)
            seq = operation['seq'] if operation else None
            if seq not in observed_set:
                if cited is not None:
                    seq = cited
                    message = 'Cited by actor: ' + message
                elif handoff is not None and seq is not None:
                    prior = next((op_seq for op_seq in reversed(observed_ops) if op_seq < seq), None)
                    message = f'Later handoff at op_seq {seq}: ' + message
                    seq = prior
                elif anchors:
                    seq = max(anchors)
                    message = 'Same request: ' + message
                else:
                    continue
                if seq is None:
                    continue
            if handoff is not None and operation is not None:
                summary = _handoff_summary(run, handoff[1], handoff[2], operation, private)
                if summary:
                    message += f': {summary}'
            if len(evidence[seq]) < MAX_EVIDENCE_ITEMS and message not in evidence[seq]:
                evidence[seq].append(message)

    with path.open('rb') as stream:
        stream.seek(start)
        request, events, answered = None, [], {}
        while stream.tell() < end:
            line = stream.readline(min(MAX_LINE_BYTES + 1, end - stream.tell()))
            if not line.endswith(b'\n'):
                raise ValueError('Closed Wake evidence log was truncated')
            event = strict_loads(line)
            kind, tool = event.get('type'), event.get('tool')
            if kind == 'request-start' and event.get('purpose') == 'player':
                flush(events, answered)
                request, events, answered = event['request_id'], [], {}
            elif request is not None and event.get('request_id') == request:
                message, cited, handoff = '', None, None
                call = event.get('tool_call_id')
                if not isinstance(call, str) or len(call) > 128:
                    call = None
                if kind == 'tool-result' and (name := _text(tool, private)):
                    result = tool_result(event.get('result'))
                    identity = result.get('operation_id')
                    if tool in OPERATION_TOOLS and isinstance(identity, str) and identity in by_id:
                        answered[call] = by_id[identity]
                    status = result.get('status')
                    if status not in ('refused', 'partial', 'unknown'):
                        status = 'an error' if result['error'] else None
                    if status:
                        reason = _text(result.get('reason'), private)
                        message = f'{name} reported {status}'
                        if reason:
                            message += f': {reason}'
                elif kind == 'tool-start' and tool in OPERATION_TOOLS:
                    arguments = event.get('arguments')
                    if isinstance(arguments, dict) and (intent := _text(arguments.get('intent'), private)):
                        message = f'{tool} intent: {intent}'
                elif kind == 'tool-refused' and (name := _text(tool, private)):
                    reason = _text(event.get('reason'), private)
                    message = f'{name} refused' + (f': {reason}' if reason else '')
                elif kind == 'player-finish' and (report := _text(event.get('report'), private)):
                    message = f'Actor finish report: {report}'
                    sources = event.get('source_ids')
                    if isinstance(sources, list):
                        cited = max((observations[source].op_seq for source in sources
                                     if isinstance(source, str) and source in observations), default=None)
                elif kind == 'handoff':
                    message = 'Actor reported handoff'
                    identity = event.get('handoff_id')
                    if isinstance(identity, str) and identity in by_id:
                        handoff = (identity, event.get('context_id'), event.get('context_sha256'))
                if message and len(events) < MAX_BATCH_CLAIMS:
                    events.append((call, cited, handoff, message))
        flush(events, answered)
    return evidence


def operation_evidence(run, operations, observations, evidence_dir, byte_range=None):
    """Join closed operation and host evidence to individually digest-checked sources."""
    joined = {}
    by_seq = {operation['seq']: operation for operation in operations}
    retained = {source: item for source, item in observations.items()
                if item.op_seq in by_seq and source in by_seq[item.op_seq]['frames']}
    if not retained:
        return joined
    private = None
    fallible = {}
    if byte_range is not None:
        actor = operations[0]['actor']
        actor_dir = evidence_dir/actor
        frozen_path = actor_dir/'frozen.json'
        frozen_raw, frozen = _bounded_object(frozen_path)
        if not frozen_raw and (frozen_path.exists() or frozen_path.is_symlink()):
            raise ValueError('Frozen actor inputs are not a regular Wake evidence file')
        expected = frozen.get('operational_notes_sha256')
        raw, delivered = _bounded_object(actor_dir/'operational-notes.json', MAX_PERSISTED_BYTES)
        if expected is not None and (not raw or hashlib.sha256(raw).hexdigest() != expected):
            raise ValueError('Operational Notes are missing or differ from the frozen actor digest')
        private = notes_pattern(notes_text(delivered))
        fallible = _trace_evidence(run, actor_dir/'host.jsonl', byte_range, operations, retained, private)
    anchored = defaultdict(list)
    for seq in sorted({item.op_seq for item in retained.values()}):
        anchored[by_seq[seq]['actor']].append(seq)
    nearby = defaultdict(list)
    for operation in operations:
        seq = operation['seq']
        candidates = anchored[operation['actor']]
        at = bisect_left(candidates, seq)
        if not candidates or (at < len(candidates) and candidates[at] == seq):
            continue
        evidence = _mechanical(operation, private)
        if evidence:
            anchor = candidates[max(0, at - 1)]
            if len(nearby[anchor]) < MAX_EVIDENCE_ITEMS:
                nearby[anchor].append(f'op_seq {seq}: ' + '. '.join(evidence))
    prior_frame = {}
    for source, item in sorted(retained.items(), key=lambda pair: (pair[1].op_seq, pair[1].observed_wall, pair[0])):
        operation = by_seq[item.op_seq]
        verified = _mechanical(operation, private)
        actor = operation['actor']
        frame_changed = item.source_sha256 != prior_frame[actor] if actor in prior_frame else None
        prior_frame[actor] = item.source_sha256
        context = tuple(nearby.get(item.op_seq, ()))
        joined[source] = replace(item, verified_evidence=verified, mechanically_grounded=bool(verified),
                                 fallible_evidence=tuple(fallible.get(item.op_seq, ())), frame_changed=frame_changed,
                                 nearby_operations=context)
    return joined
