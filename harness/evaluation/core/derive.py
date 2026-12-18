"""Normalize frame and input readings and derive mechanical events for the fold."""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image

from .binding import Binding, FrameReading, Reading, Vital
from .records import EvaluationError, EventRow, ReadingRow, StepRow
from .sources import Operation

READER_FRAME = 'core.frame'
READER_INPUT = 'core.input'
READER_CLOCK = 'core.game_time'
READER_MAP = 'core.map_change'
CORE_READERS = (READER_FRAME, READER_INPUT, READER_CLOCK, READER_MAP)

STUCK_INPUTS = 3
STUCK_CHANGE = 0.01
PIXEL_DELTA = 16
VITAL_STEP = 0.25
NO_FRAME = FrameReading('unknown', None, None, (), None, None, False, ())


UNIT_SECONDS = {'second': 1, 'seconds': 1, 'minute': 60, 'minutes': 60, 'hour': 3600, 'hours': 3600}


def unit_seconds(binding: Binding) -> int:
    try:
        return UNIT_SECONDS[binding.game_time_unit]
    except KeyError:
        raise EvaluationError(f'binding {binding.binding_id}: unsupported game time unit {binding.game_time_unit!r}') from None


def max_jump(binding: Binding) -> float:
    """The binding's maximum plausible clock jump, in the binding's own game-time unit."""
    return binding.max_clock_jump_seconds / unit_seconds(binding)


def frame_summary(frame: FrameReading) -> dict:
    return dict(mode=frame.mode, game_time=frame.game_time, identity=frame.identity,
        vitals=[dict(name=v.name, scope=v.scope, value=v.value, critical=v.critical) for v in frame.vitals],
        threat=frame.threat, threat_count=frame.threat_count, death=frame.death)


def frame_from_summary(summary: dict, readings: tuple[Reading, ...] = ()) -> FrameReading:
    return FrameReading(summary['mode'], summary['game_time'], summary['identity'],
        tuple(Vital(v['name'], v['scope'], v['value'], v['critical']) for v in summary['vitals']),
        summary['threat'], summary['threat_count'], summary['death'], readings)


def describe_actions(actions: Sequence[dict] | None) -> list[str]:
    """Compact, game-neutral description of an input operation's actions."""
    result = []
    for action in actions or ():
        kind = action.get('type')
        if kind == 'key':
            mods = '+'.join(action.get('modifiers') or ())
            result.append('key:' + (mods + '+' if mods else '') + str(action.get('key')))
        else:
            result.append(kind if kind in ('text', 'click', 'wait') else 'other')
    return result


def movement_key(descriptors: Sequence[str] | None, binding: Binding) -> str | None:
    keys = [d for d in descriptors or () if d != 'wait']
    if len(keys) == 1 and keys[0].startswith('key:') and keys[0][4:] in binding.movement_keys:
        return keys[0][4:]
    return None


def map_change_fraction(previous: Path, current: Path, region: tuple[int, int, int, int] | None) -> float | None:
    """Fraction of pixels inside `region` (left, top, right, bottom; whole frame if None) that
    differ by more than PIXEL_DELTA in any channel. Frames of different size are fully changed."""
    try:
        with Image.open(previous) as a, Image.open(current) as b:
            if a.size != b.size:
                return 1.0
            box = region if region is not None else (0, 0, a.size[0], a.size[1])
            left = np.asarray(a.convert('RGB').crop(box), dtype=np.int16)
            right = np.asarray(b.convert('RGB').crop(box), dtype=np.int16)
    except OSError:
        return None
    if left.size == 0:
        return None
    changed = (np.abs(left - right).max(axis=2) > PIXEL_DELTA).mean()
    return float(changed)


def frame_confidence(frames: Sequence[FrameReading]) -> float | None:
    values = [r.confidence for f in frames for r in f.readings if r.abstain is None and r.confidence is not None]
    return min(values) if values else None


def page_readings(steps: Sequence[StepRow], readings: Sequence[ReadingRow]):
    by_seq: dict[int, dict[str, ReadingRow]] = {}
    for reading in readings:
        by_seq.setdefault(reading.seq, {})[reading.reader] = reading
    frames, actions, change = [], [], []
    for step in steps:
        rows = by_seq.get(step.seq, {})
        frame_row = rows.get(READER_FRAME)
        if frame_row is None or frame_row.value is None:
            frames.append(NO_FRAME)
        else:
            others = tuple(Reading(r.reader, r.reader_version, r.value, r.confidence, r.abstain)
                for r in rows.values() if r.reader not in CORE_READERS)
            frames.append(frame_from_summary(frame_row.value, others))
        input_row = rows.get(READER_INPUT)
        actions.append(input_row.value if input_row is not None and input_row.value is not None else None)
        map_row = rows.get(READER_MAP)
        change.append(map_row.value if map_row is not None else None)
    return frames, actions, change, by_seq


def receipt_uncertain(receipt: dict) -> bool:
    return receipt.get('disposition') in ('partial', 'unknown')


def operation_events(operations: Sequence[Operation]) -> list[EventRow]:
    """Handoffs and custody stops, which are recorded mechanical facts."""
    events = []
    for op in operations:
        if op.kind == 'handoff' and op.status == 'sealed' and op.handoff:
            events.append(EventRow(op.seq, op.seq, 'handoff', 'harness', None, dict(actor=op.actor,
                operation_id=op.operation_id, context_id=op.handoff.get('context_id'),
                context_sha256=op.handoff.get('context_sha256'))))
        uncertain = [r for r in op.receipts if receipt_uncertain(r)]
        if op.status in ('partial', 'unknown') or uncertain:
            events.append(EventRow(op.seq, op.seq, 'custody_stop', 'harness', None, dict(actor=op.actor,
                cause=op.status if op.status in ('partial', 'unknown') else uncertain[0]['disposition'],
                operation_id=op.operation_id, reason=op.reason,
                receipts=[r.get('disposition') for r in op.receipts])))
    return events
