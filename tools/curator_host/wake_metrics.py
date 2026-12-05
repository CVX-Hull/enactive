"""Incremental foreground Wake token totals for the rolling Sleep `<5%` RSI-tax bound.

`WakeMeter` reads each actor's `host.jsonl` once, from a persisted byte offset, and only up to the last
newline-terminated line. A segment therefore costs what it appended, never a re-scan of the whole history.
"""
from __future__ import annotations

from pathlib import Path

from harness.jsonio import strict_loads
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
