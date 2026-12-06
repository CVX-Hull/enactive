"""Incremental foreground Wake token totals for the rolling Sleep `<5%` RSI-tax bound.

`WakeMeter` reads each actor's `host.jsonl` once, from a persisted byte offset, and only up to the last
newline-terminated line. A segment therefore costs what it appended, never a re-scan of the whole history.
"""
from __future__ import annotations

from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3

from harness.jsonio import strict_loads
from harness.trace import snapshot
from harness.trace.projection import _result
from harness.watch_terminal import actor_id_ordinal

PROMPT = ('input', 'cacheRead', 'cacheWrite')
FOREGROUND = (*PROMPT, 'output')
RESPONSE_TOKENS = ('prompt_tokens', 'completion_tokens')
THRESHOLD = 0.05
MAX_LINE_BYTES = 4 * 1024 * 1024
STATE_FIELDS = {'offsets', 'tokens', 'attempts', 'complete'}


def count_fields(value, fields):
    if isinstance(value, dict) and all(type(value.get(key)) is int and value[key] >= 0 for key in fields):
        return sum(value[key] for key in fields)
    return None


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
                usage = event.get('usage') if event.get('usage_available') is True else None
                counted = count_fields(usage, FOREGROUND)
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
        counted = count_fields(response.get('usage') if response.get('usage_available') is True else None, FOREGROUND)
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
                elif kind == 'tool-result' and event.get('tool') in (
                        'computer_observe', 'computer_input', 'computer_result', 'player_handoff'):
                    identity = _result(event.get('result')).get('operation_id')
                    if isinstance(identity, str):
                        answered.add(identity)
    return end, safe_offset


def operation_evidence(operations, observations):
    """Attach mechanical evidence to source bytes checked against their settled store digest."""
    by_seq = {operation['seq']: operation for operation in operations}
    verified = {}
    for source, item in observations.items():
        operation = by_seq.get(item.op_seq)
        if operation is not None and source in operation['frames']:
            statement = f"Verified retained frame from settled {operation['kind']} at op_seq {item.op_seq}."
            status = f"Recorded operation status: {operation['status']}."
            verified[source] = replace(item, evidence=(statement, status))
    return verified
