"""Read the frozen tracked probe episode evidence as structured anchors."""
import hashlib
from pathlib import Path
import re

from harness.evaluation.core.probes import ProbeError, _episode_rows
from harness.evaluation.core.records import loads

_DIGESTS = {'397': 'ff8cb2576a01b4bc259de11e522184f5c4530df390b2b832e27573ea50d29c0f'}


def _validate(anchor, where):
    if (not isinstance(anchor, dict) or not {'chunk', 'frame'} <= anchor.keys()
            or not set(anchor) <= {'chunk', 'frame', 'text'}
            or not isinstance(anchor['chunk'], str)
            or re.fullmatch(r'.+-[0-9]{3}', anchor['chunk']) is None
            or anchor['frame'] is not None and not isinstance(anchor['frame'], str)
            or anchor.get('text') is not None and not isinstance(anchor['text'], str)):
        raise ProbeError(f'{where}: invalid archived episode anchor')


def read_episodes(path: Path) -> dict:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != _DIGESTS.get(path.parent.name):
        raise ProbeError(f'{path}: not a sealed probe episode document')
    document = loads(raw, str(path))
    if not isinstance(document, dict) or document.get('schema') != 'probe-episodes/1':
        raise ProbeError(f'{path}: expected probe-episodes/1')
    rows = []
    for episode in _episode_rows(document, _validate):
        row = dict(episode)
        for key in ('observed', 'needed', 'acted_without'):
            if (anchor := episode[key]) is not None:
                run, actor = anchor['chunk'].rsplit('-', 1)
                row[key] = dict(run=run, actor=actor, frame=anchor['frame'], text=anchor.get('text'))
        rows.append(row)
    return dict(document, episodes=rows)
