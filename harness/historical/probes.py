"""Read the frozen tracked probe episode evidence as structured anchors."""
import hashlib
from pathlib import Path
import re

from harness.evaluation.core.records import loads

SEALED_EPISODES_SCHEMA = 'sealed-probe-episodes/1'
SEALED_PROBE_SOURCE = 'probe-episodes/1'


class ProbeError(ValueError):
    """A sealed probe document failed integrity or shape validation."""


_DIGESTS = {'397': 'ff8cb2576a01b4bc259de11e522184f5c4530df390b2b832e27573ea50d29c0f'}
#: Where the tracked sealed probe evidence lives, one `<lineage>/episodes.json` per registered lineage.
PROBES = Path(__file__).resolve().parents[2] / 'data' / 'evaluation' / 'probes'


def sealed_documents(root: Path = PROBES) -> tuple[dict, ...]:
    """Every registered sealed `probe-episodes/1` document under `root`, decoded to structured anchors, in lineage
    order. Only the registered lineages are read, each verified against its sealed digest; an absent or altered
    document is an error, never skipped."""
    return tuple(read_episodes(Path(root) / lineage / 'episodes.json') for lineage in sorted(_DIGESTS))


def main(argv=None) -> int:
    """`python -m harness.historical.probes --out FILE`: write decoded episodes for offline inspection. The tracked evidence is read-only."""
    import argparse
    import json
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--root', type=Path, default=PROBES, help=argparse.SUPPRESS)
    arguments = parser.parse_args(argv)
    try:
        documents = sealed_documents(arguments.root)
    except (OSError, ProbeError) as exc:
        parser.error(str(exc))
    arguments.out.write_text(json.dumps(dict(schema=SEALED_EPISODES_SCHEMA, documents=list(documents)), indent=1) + '\n')
    return 0


_EPISODE_KEYS = {'id', 'title', 'fact', 'record', 'observed', 'lost_at', 'probe', 'needed', 'acted_without'}


def _episode_rows(document, validate_anchor):
    found = document.get('episodes')
    if not isinstance(found, list) or not found:
        raise ProbeError('episodes must be a non-empty list')
    ids: set[str] = set()
    for index, episode in enumerate(found):
        where = f'episodes[{index}]'
        if not isinstance(episode, dict) or set(episode) != _EPISODE_KEYS:
            raise ProbeError(f'{where}: fields must be exactly {sorted(_EPISODE_KEYS)}')
        for key in ('id', 'title', 'fact'):
            if not isinstance(episode[key], str) or not episode[key]:
                raise ProbeError(f'{where}: {key} must be a non-empty string')
        if episode['id'] in ids:
            raise ProbeError(f'{where}: repeated episode id {episode["id"]!r}')
        ids.add(episode['id'])
        if episode['record'] is not None and not isinstance(episode['record'], str):
            raise ProbeError(f'{where}: record must be a string or null')
        for key in ('lost_at',):
            if not isinstance(episode[key], str) or '>' not in episode[key]:
                raise ProbeError(f'{where}: {key} must be a boundary')
        probe = episode['probe']
        if not (isinstance(probe, dict) and isinstance(probe.get('boundary'), str) and '>' in probe['boundary']
                and probe.get('annotation') in ('blinded', 'adjudicated')):
            raise ProbeError(f'{where}: probe needs a boundary and its annotation layer')
        for key in ('observed', 'needed', 'acted_without'):
            anchor = episode[key]
            if anchor is None and key == 'acted_without':
                continue
            validate_anchor(anchor, f'{where}: {key}')
        if not isinstance(episode['needed'].get('frame'), str):
            raise ProbeError(f'{where}: the needed anchor must name a frame')
    return found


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
    if not isinstance(document, dict) or document.get('schema') != SEALED_PROBE_SOURCE:
        raise ProbeError(f'{path}: expected {SEALED_PROBE_SOURCE}')
    rows = []
    for episode in _episode_rows(document, _validate):
        row = dict(episode)
        for key in ('observed', 'needed', 'acted_without'):
            if (anchor := episode[key]) is not None:
                run, actor = anchor['chunk'].rsplit('-', 1)
                row[key] = dict(run=run, actor=actor, frame=anchor['frame'], text=anchor.get('text'))
        rows.append(row)
    return dict(document, episodes=rows)


if __name__ == '__main__':
    raise SystemExit(main())
