"""Branch-local applicability, support resolution and replacement certification."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
import json

from . import check


def _match(axes: dict, context: dict) -> bool | None:
    """Kleene AND: a mismatch wins even if another axis is missing."""
    if any(context[key] != value for key, value in axes.items() if key in context):
        return False
    return True if axes.keys() <= context.keys() else None


def _publication(row: dict) -> int:
    return int(row['published_in'][1:])


def _has_cut(branch: dict) -> bool:
    return all(branch.get(key) is not None for key in ('parent', 'fork_at', 'fork_version'))


class Snapshot:
    def __init__(self, rows: list[dict], provenance: dict, coverage: dict | None = None):
        self.rows = {row['id']: row for row in rows}
        self.provenance = provenance
        self.coverage = coverage
        self.branches = self.provenance['branches']
        self.lineages = {row['name']: row['lineage'] for row in self.provenance['sessions'].values()}
        self.frame_clocks = dict(self.provenance.get('frame_clocks', {}))
        self.restores = defaultdict(list)
        for restore in sorted(self.provenance['restores'], key=lambda row: row['restored_at']['order']):
            self.restores[restore['lineage']].append(restore)
        self.incoming = check._incoming_edges(list(self.rows.values()))
        self.all_state_keys = check.state_keys(list(self.rows.values()))

    def positions(self, row: dict) -> list[dict]:
        citations = (row['citations'] if row['record'] == 'fact' else
                     {frame for fact in check.cited_facts(row) for frame in self.rows[fact]['citations']})
        return check._frame_positions(citations, self.provenance)

    def own_positions(self, row: dict, lineage: str) -> list[list]:
        return [position['order'] for position in self.positions(row) if self.lineages.get(position['session']) == lineage]

    def survives(self, row: dict, lineage: str | None) -> bool:
        timeline = self.timeline(lineage)
        for position in self.positions(row):
            source = self.lineages.get(position['session'])
            cut = timeline.get(source)
            for restore in self.restores.get(source, ()):
                restored = restore['restored_at']['order']
                if cut is not None and restored > cut['order']:
                    break
                if restore['saved_at'] is not None and restore['saved_at']['order'] < position['order'] < restored:
                    return False
        return True

    def branch(self, lineage: str) -> dict:
        return self.branches.get(lineage, {})

    def timeline(self, lineage: str | None) -> dict:
        """The known path, bounded at each ancestor's cut."""
        path, cut = {}, None
        while lineage is not None:
            if lineage in path:
                raise ValueError(f'branch parent cycle at {lineage!r}')
            path[lineage] = cut
            branch = self.branch(lineage)
            if not _has_cut(branch):
                break
            lineage, cut = branch['parent'], branch['fork_at']
        return path

    def cut(self, lineage: str) -> tuple[str, dict, str] | None:
        for restore in reversed(self.restores.get(lineage, ())):
            if restore['saved_at'] is not None and restore['saved_version'] is not None:
                return lineage, restore['saved_at'], restore['saved_version']
        branch = self.branch(lineage)
        if _has_cut(branch):
            return branch['parent'], branch['fork_at'], branch['fork_version']
        return None

    def after_restore(self, row: dict, lineage: str) -> bool:
        restore = next((r for r in reversed(self.restores.get(lineage, ())) if r['saved_at'] is not None), None)
        if restore is None:
            return True
        version = restore['restored_version']
        return ((version is not None and _publication(row) > int(version[1:]))
                or any(p >= restore['restored_at']['order'] for p in self.own_positions(row, lineage)))

    def uncertain_restore(self, row: dict, lineage: str) -> bool:
        return any((r['saved_at'] is None or r['saved_version'] is None)
                   and (any(p < r['restored_at']['order'] for p in self.own_positions(row, lineage))
                        or (row.get('lineages') == [lineage] and not self.own_positions(row, lineage)
                            and (r['restored_version'] is None
                                 or _publication(row) <= int(r['restored_version'][1:]))))
                   for r in self.restores.get(lineage, ()))


class BranchView:
    def __init__(self, version: str, snapshot: Snapshot, history=None):
        self.version, self.snapshot = version, snapshot
        self.history = {} if history is None else history
        self.snapshots = {version: snapshot}
        self.views = {}

    def at(self, version: str) -> Snapshot:
        if version not in self.snapshots:
            rows, provenance, coverage = self.history[version]
            self.snapshots[version] = Snapshot(rows, provenance, coverage)
        return self.snapshots[version]

    def coverage(self, version: str) -> dict | None:
        return self.at(version).coverage

    def visible_end(self, row: dict, lineage: str | None, snap: Snapshot) -> bool:
        if row['lifecycle_state'] != 'ended':
            return False
        if 'world' not in row['scope']:
            return True
        if lineage is None:
            return False
        if row['record'] == 'fact':
            return self.exclusive_end(row, lineage, snap) is not None
        return self.editorial_event(row['retired'], lineage, snap)

    def editorial_event(self, event: dict, lineage: str, snap: Snapshot) -> bool:
        try:
            publication = self.at(event['published_in'])
        except KeyError:
            return False
        coverage = publication.coverage or {}
        # Grooming/hygiene can carry the last admission's stamp.
        session = coverage.get('session') or publication.provenance.get('last_admission', {}).get('coverage', {}).get('session')
        names = {name for name in (session or '').split(',') if name}
        if not names or not names <= publication.lineages.keys():
            return False
        sources = {publication.lineages[name] for name in names}
        if len(sources) != 1 or None in sources:
            return False
        source = sources.pop()
        number = _publication(event)
        if self.publication_on_path(number, source, lineage, snap) is not True:
            return False
        return all(r['saved_version'] is not None or
                   (r['restored_version'] is not None and number > int(r['restored_version'][1:]))
                   for r in snap.restores.get(source, ()))

    def resolved(self, lineage: str, version: str) -> dict[str, tuple[dict, str]]:
        key = lineage, version
        if key in self.views:
            return self.views[key]
        snap = self.at(version)
        own = [r for r in snap.rows.values() if r.get('lineages') == [lineage] and snap.survives(r, lineage)]
        cut = snap.cut(lineage)
        if cut is None:
            view = {r['id']: (r, 'same') for r in own
                    if check.current(r) or r['lifecycle_state'] == 'ended'
                    or (r['record'] == 'fact' and not self.withdrawn(r, lineage, snap))}
        else:
            parent, fork_at, fork_version = cut
            cut_number = int(fork_version[1:])
            if cut_number >= int(version[1:]):
                raise ValueError(f'{version}: timeline cut {fork_version} is outside the published prefix')
            # A view built without a pinned prefix cannot borrow the current snapshot.
            parent_snapshot = self.at(fork_version)
            view = {identity: (row, 'unknown' if relation == 'unknown' else 'inherited')
                    for identity, (row, relation) in self.resolved(parent, fork_version).items()
                    if all(p <= fork_at['order'] for p in parent_snapshot.own_positions(row, parent))}
            previous = defaultdict(list)
            for row in snap.rows.values():
                for successor in row.get('superseded_by', ()):
                    previous[successor].append(row['id'])
            for row in sorted(own, key=lambda r: (_publication(r), r['id'])):
                if _publication(row) > cut_number and snap.after_restore(row, lineage):
                    for identity in previous[row['id']]:
                        old = snap.rows.get(identity)
                        if old is not None and self.transition(old, row, lineage, snap) is True:
                            view.pop(identity, None)
                    view[row['id']] = row, 'same'

        self.views[key] = {
            identity: (row, 'unknown' if snap.uncertain_restore(row, lineage) else relation)
            for identity, (row, relation) in view.items()
            if snap.survives(row, lineage)
            and not self.visible_end(snap.rows.get(identity, row), lineage, snap)
            and not self.withdrawn(snap.rows.get(identity, row), lineage, snap)
            and not any(self.transition(snap.rows.get(identity, row), snap.rows[successor], lineage, snap) is True
                        for successor in snap.rows.get(identity, row).get('superseded_by', ())
                        if successor in snap.rows)
        }
        return self.views[key]


    def publication_on_path(self, number: int, source: str, lineage: str, snap: Snapshot) -> bool | None:
        """Check the publication tag horizon independently of the evidence position."""
        seen = set()
        horizon = None
        while lineage is not None and (lineage, horizon) not in seen:
            seen.add((lineage, horizon))
            branch = snap.branch(lineage)
            for restore in reversed(snap.restores.get(lineage, ())):
                restored = restore['restored_version']
                if horizon is not None and (restored is None or int(restored[1:]) >= horizon):
                    continue
                saved = restore['saved_version']
                if saved is None or restore['saved_at'] is None:
                    continue  # positions from before this restore are uncertain separately
                if restored is None:
                    return None
                if number <= int(restored[1:]):
                    horizon = min(horizon, int(saved[1:])) if horizon is not None else int(saved[1:])
            if horizon is not None and number > horizon:
                return False
            if source == lineage:
                if branch.get('parent') is not None:
                    if not _has_cut(branch):
                        return None
                    if number <= int(branch['fork_version'][1:]):
                        return False
                return True
            if branch.get('parent') is not None and not _has_cut(branch):
                return None
            if not _has_cut(branch):
                return False
            lineage = branch['parent']
            fork = int(branch['fork_version'][1:])
            horizon = min(horizon, fork) if horizon is not None else fork
        return False

    def evidence(self, positions: list[dict], lineage: str | None, snap: Snapshot) -> bool | None:
        if lineage is None or not positions:
            return None
        path = snap.timeline(lineage)
        unknown = any(b.get('parent') is not None and not _has_cut(b) for b in map(snap.branch, path))
        for pos in positions:
            source = snap.lineages.get(pos['session'])
            if source is None:
                unknown = True
                continue
            if source not in path:
                return None
            if not check._on_timeline(pos, source, path, snap.provenance):
                return False
            if any((r['saved_at'] is None or r['saved_version'] is None)
                   and pos['order'] < r['restored_at']['order']
                   for r in check._segment_restores(source, path[source], snap.provenance)):
                unknown = True
        return None if unknown else True

    def relation(self, row: dict, lineage: str | None, snap: Snapshot | None = None) -> str | None:
        """Branch relation for an original reading, including retired readings."""
        if 'world' not in row['scope']:
            return None
        snap = self.snapshot if snap is None else snap
        sources = row.get('lineages', ())
        if lineage is None or len(sources) != 1 or sources[0] is None or 'published_in' not in row:
            return 'unknown'
        source = sources[0]
        on_path = self.publication_on_path(_publication(row), source, lineage, snap)
        if on_path is False:
            if source not in snap.timeline(lineage) and not (snap.timeline(source).keys() & snap.timeline(lineage).keys()):
                return 'unknown'
            return None
        positions = self.evidence(snap.positions(row), lineage, snap)
        if positions is False:
            return None
        if on_path is not True or positions is not True or (source == lineage and snap.uncertain_restore(row, source)):
            return 'unknown'
        return 'same' if source == lineage else 'inherited'

    def event_applies(self, event: dict, citations: list[str], lineage: str | None, snap: Snapshot) -> bool | None:
        sources = check._lineages(citations, snap.provenance)
        if lineage is None or len(sources) != 1 or sources[0] is None:
            return None
        source = sources[0]
        if source not in snap.timeline(lineage):
            branch = snap.branch(lineage)
            return None if branch.get('parent') is not None and not _has_cut(branch) else False
        horizon = self.publication_on_path(_publication(event), source, lineage, snap)
        if horizon is not True:
            return horizon
        return self.evidence(check._frame_positions(citations, snap.provenance), lineage, snap)

    def transition(self, old: dict, new: dict, lineage: str | None, snap: Snapshot | None = None) -> bool | None:
        if 'world' not in old['scope'] and 'world' not in new['scope']:
            return True
        snap = self.snapshot if snap is None else snap
        if old['record'] == 'article' and lineage is not None:
            return self.editorial_event(new, lineage, snap)
        if old.get('superseded_reason') == 'changed':
            # Only evidence for the new reading on this path can terminate the predecessor.
            return self.changed_end(old, new, lineage, snap)[0]
        relation = self.relation(new, lineage, snap)
        return None if relation == 'unknown' else relation in ('same', 'inherited')

    def withdrawn(self, row: dict, lineage: str | None, snap: Snapshot | None = None) -> bool | None:
        if row['lifecycle_state'] != 'retracted':
            return False
        if 'world' not in row['scope']:
            return True
        snap = self.snapshot if snap is None else snap
        if row['record'] == 'article':
            # Editorial withdrawal is scoped by the verified publication trace.
            return self.visible_end(dict(row, lifecycle_state='ended'), lineage, snap)
        if retired := row.get('retired'):
            return self.event_applies(retired, retired['citations'], lineage, snap)
        statuses = [self.transition(row, snap.rows[i], lineage, snap) for i in row.get('superseded_by', ())
                    if i in snap.rows]
        return True if True in statuses else None if None in statuses else False

    def changed_end(self, old: dict, new: dict, lineage: str | None, snap: Snapshot) -> tuple[bool | None, dict | None]:
        if lineage is None:
            return None, None
        relation = self.relation(new, lineage, snap)
        if relation not in ('same', 'inherited'):
            return (None if relation == 'unknown' else False), None
        positions = [p for p in snap.positions(new) if check._end_on_timeline(old['seen'], p, lineage, snap.provenance)]
        return (True, min(positions, key=check._order)) if positions else (None, None)

    def typed_ends(self, row: dict, lineage: str | None, snap: Snapshot):
        """Yield `(status, position, kind)`; `kind` is `changed`, `transition` or `absence`.

        A `changed` or `transition` end witnesses the old reading holding up to the end;
        an `absence` end proves only disappearance somewhere in `(seen, end]`.
        """
        if row.get('superseded_reason') == 'changed':
            for identity in row.get('superseded_by', ()):
                yield (*self.changed_end(row, snap.rows[identity], lineage, snap), 'changed')
        for event in row.get('retired', {}).get('events', ()):
            status = self.event_applies(event, event['end_citations'], lineage, snap)
            if status is True:
                positions = check._frame_positions(event['end_citations'], snap.provenance)
                if not all(check._end_on_timeline(row['seen'], p, lineage, snap.provenance) for p in positions):
                    yield None, None, event['end']
                else:
                    boundary = max if event['end'] == 'transition' else min
                    yield True, boundary(positions, key=check._order), event['end']
            else:
                yield status, None, event['end']

    def ends(self, row: dict, lineage: str | None, snap: Snapshot):
        for status, end, _ in self.typed_ends(row, lineage, snap):
            yield status, end

    def exclusive_end(self, row: dict, lineage: str | None, snap: Snapshot | None = None) -> dict | None:
        snap = self.snapshot if snap is None else snap
        return min((end for status, end in self.ends(row, lineage, snap) if status is True),
                   key=check._order, default=None)


def read_prefix(files: dict[str, bytes]) -> tuple[list[dict], dict, dict | None]:
    coverage = files.get('coverage.json')
    return ([json.loads(line) for line in files['facts.jsonl'].decode().split('\n') if line.strip()],
            json.loads(files['provenance.json']), json.loads(coverage) if coverage is not None else None)


class PinnedHistory:
    """Read exact already-verified tag snapshots on demand; `snapshots` may be a lazy mapping."""
    def __init__(self, snapshots: dict):
        self.snapshots = snapshots

    def __contains__(self, version: str) -> bool:
        return version in self.snapshots

    @lru_cache(maxsize=32)
    def __getitem__(self, version: str):
        return read_prefix(self.snapshots[version])


def support_signature(row: dict) -> tuple:
    return tuple(sorted((link['rel'], link['target'], tuple(link.get('use_citations', ())))
                        for link in row['links']
                        if link['rel'] in ('depends_on', 'contradicts', 'derived_from_history')))


def depends_on(row: dict):
    yield from (link for link in row['links'] if link['rel'] == 'depends_on')
    if row['record'] == 'article':
        yield from ({'rel': 'claim', 'target': identity} for identity in sorted(check.cited_facts(row)))


def dated(row: dict) -> bool:
    return row['record'] == 'fact' and 'world' in row['scope'] and 'state_key' not in row


def rolling_synthesis(row: dict) -> bool:
    return row.get('statement_kind') == 'synthesis' and 'state_key' in row and 'world' in row['scope']


PREMISE_ORDER = {'ok': 0, 'uncertain': 1, 'stale': 2}


@dataclass(frozen=True)
class Support:
    status: str
    resolved_ids: tuple[str, ...] = ()


class Resolver:
    """Resolve original dated readings and current pins in one scoped branch view."""
    def __init__(self, view: BranchView, active: dict[str, tuple[dict, str | None]],
                 lineage: str | None, context: dict, *, world: str | None = None,
                 contested=()):
        self.view, self.active = view, active
        self.snap = view.snapshot
        self.lineage, self.context, self.world = lineage, context, world
        self.contested = set(contested)
        self.by_key = defaultdict(list)
        for row, relation in active.values():
            if 'state_key' in row:
                self.by_key[row['state_key']].append((row, relation))
        self.certificates = {}
        self.proving = set()
        self.supported_intervals: dict[str, list[tuple[tuple, tuple]]] = {}

    def scope(self, row: dict) -> bool | None:
        if self.world is not None and row['scope'].get('world', self.world) != self.world:
            return False
        return _match(check._axes(row['scope']), self.context)

    def falsified(self, row: dict) -> bool | None:
        if row['record'] != 'fact':
            return self.view.withdrawn(row, self.lineage)
        pending, seen = [row], set()
        uncertain = False
        while pending:
            old = pending.pop()
            if old['id'] in seen:
                continue
            seen.add(old['id'])
            withdrawn = self.view.withdrawn(old, self.lineage)
            if withdrawn is True:
                return True
            uncertain |= withdrawn is None
            if old.get('superseded_reason') == 'changed':
                continue
            for identity in old.get('superseded_by', ()):
                successor = self.snap.rows[identity]
                applies = self.view.transition(old, successor, self.lineage)
                scope = self.scope(successor)
                if applies is True and scope is True:
                    pending.append(successor)
                elif applies is not False and scope is not False:
                    uncertain = True
        return None if uncertain else False

    def _dated_support(self, row: dict, link: dict, premise: dict) -> Support:
        if premise['record'] != 'fact':
            return Support('stale')
        if 'world' in premise['scope'] and premise['scope']['world'] != row['scope']['world']:
            return Support('stale')
        positions = check._frame_positions(link.get('use_citations', row['citations']), self.snap.provenance)
        start, end = min(positions, key=check._order), max(positions, key=check._order)
        evidence = self.view.evidence(positions + self.snap.positions(premise), self.lineage, self.snap)
        relation = self.view.relation(premise, self.lineage)
        if evidence is not True or ('world' in premise['scope'] and relation not in ('same', 'inherited')):
            return Support('uncertain')
        falsified = self.falsified(premise)
        if falsified is not False:
            return Support('stale' if falsified else 'uncertain')
        if check._order(start) < check._order(premise['valid_from']):
            return Support('stale')
        ends = list(self.view.typed_ends(premise, self.lineage, self.snap)) if 'state_key' in premise else []
        upper = min((pos for status, pos, _ in ends if status is True), key=check._order, default=None)
        if upper is not None and check._order(end) >= check._order(upper):
            return Support('stale')
        if any(status is None for status, _, _ in ends):
            return Support('uncertain', (premise['id'],))
        if upper is None and check._order(end) > check._order(premise['seen']):
            return Support('stale')
        if (upper is not None and check._order(end) > check._order(premise['seen'])
                and not any(status is True and kind != 'absence' and pos == upper for status, pos, kind in ends)):
            # An `absence` end proves only that the reading lapsed somewhere in (seen, end]; use
            # inside that unbracketed gap is neither witnessed nor falsified.
            return Support('uncertain', (premise['id'],))
        status = 'uncertain' if premise['id'] in self.contested else 'ok'
        return Support(status, (premise['id'],))

    def _current_support(self, identity: str, *, rolling: dict | None = None, follow: bool = True) -> Support:
        visited = set()
        while identity not in visited:
            visited.add(identity)
            if identity in self.active:
                row, relation = self.active[identity]
                if rolling is not None and 'world' in row['scope']:
                    evidence = self.view.evidence(self.snap.positions(rolling) + self.snap.positions(row),
                                                  self.lineage, self.snap)
                    if (evidence is not True or check._order(rolling['seen']) < check._order(row['valid_from'])
                            or check._order(row['seen']) < check._order(rolling['valid_from'])):
                        return Support('uncertain', (identity,))
                return Support('uncertain' if relation == 'unknown' or identity in self.contested else 'ok',
                               (identity,))
            old = self.snap.rows.get(identity)
            if not follow or old is None or len(old.get('superseded_by', ())) != 1:
                break
            successor = old['superseded_by'][0]
            if not self._certified(old, self.snap.rows[successor]):
                break
            identity = successor
        if old is not None and 'world' in old['scope'] and self.view.relation(old, self.lineage) == 'unknown':
            return Support('uncertain')
        return Support('stale')

    def resolve(self, row: dict, link: dict) -> Support:
        identity = link['target']
        if link['rel'] == 'claim':
            return self._current_support(identity, follow=False)
        if identity in self.snap.all_state_keys:
            readings = [(r, relation) for r, relation in self.by_key[identity]
                        if row['scope'].get('world', r['scope'].get('world')) == r['scope'].get('world')]
            if not readings:
                return Support('stale')
            if row.get('statement_kind') == 'synthesis' and 'state_key' in row:
                proofs = [self._current_support(r['id'], rolling=row) for r, _ in readings]
                return Support('ok' if any(p.status == 'ok' for p in proofs) else 'uncertain',
                               tuple(sorted(r['id'] for r, _ in readings)))
            return Support('uncertain' if all(rel == 'unknown' for _, rel in readings) else 'ok',
                           tuple(sorted(r['id'] for r, _ in readings)))
        premise = self.snap.rows.get(identity)
        if premise is None:
            return self._current_support(identity)
        scope = self.scope(premise)
        if scope is not True:
            return Support('uncertain' if scope is None else 'stale')
        if dated(row):
            return self._dated_support(row, link, premise)
        rolling = row if row.get('statement_kind') == 'synthesis' and 'state_key' in row else None
        return self._current_support(identity, rolling=rolling)

    def synthesis_intervals(self, row: dict) -> list[tuple[tuple, tuple]]:
        identity = row['id']
        if identity not in self.supported_intervals:
            # An in-progress row supplies no interval. The gate separately rejects cycles in the resolved graph.
            self.supported_intervals[identity] = []
            work = [self._intersect_synthesis_intervals(row)]
            while work:
                premise = next(work[-1], None)
                if premise is None:
                    work.pop()
                elif premise['id'] not in self.supported_intervals:
                    self.supported_intervals[premise['id']] = []
                    work.append(self._intersect_synthesis_intervals(premise))
        return self.supported_intervals[identity]

    def _intersect_synthesis_intervals(self, row: dict) -> Iterator[dict]:
        """Yield each nested premise before using its memoized intervals."""
        bounds = (tuple(check._order(row['valid_from'])), tuple(check._order(row['seen'])))
        common = [bounds]
        for link in depends_on(row):
            proof = self.resolve(row, link)
            if proof.status != 'ok':
                common = []
                break
            intervals = []
            for identity in proof.resolved_ids:
                premise = self.active[identity][0]
                if 'world' not in premise['scope']:
                    intervals = [bounds]
                    break
                if self._current_support(identity, rolling=row, follow=False).status != 'ok':
                    continue
                if rolling_synthesis(premise):
                    yield premise
                    intervals.extend(self.supported_intervals[identity])
                else:
                    intervals.append((tuple(check._order(premise['valid_from'])), tuple(check._order(premise['seen']))))
            common = sorted({(max(start, lower), min(end, upper)) for start, end in common
                             for lower, upper in intervals if max(start, lower) <= min(end, upper)})
            if not common:
                break
        self.supported_intervals[row['id']] = common

    def certify_full_graph(self) -> None:
        """Evaluate certificates on the complete private incidence before public projection."""
        for row in self.snap.rows.values():
            if row.get('superseded_reason') == 'restated' and len(row['superseded_by']) == 1:
                self._certified(row, self.snap.rows[row['superseded_by'][0]])

    def _certified(self, old: dict, new: dict) -> bool:
        """Certify one immutable edge using full incidence and checked support proofs."""
        edge = old['id'], new['id']
        if edge in self.certificates:
            return self.certificates[edge]
        if edge in self.proving:
            return False
        if (old['record'] != 'fact' or new['record'] != 'fact'
                or old.get('superseded_reason') != 'restated'
                or old.get('superseded_by') != [new['id']]
                or self.snap.incoming.get(new['id']) != {old['id']}
                or self.view.transition(old, new, self.lineage) is not True):
            return False
        fields = ('statement_kind', 'text', 'subject', 'when', 'state_key', 'anchor', 'scope',
                  'lineages', 'valid_from', 'seen')
        if (any((field in old, old.get(field)) != (field in new, new.get(field)) for field in fields)
                or set(old['citations']) != set(new['citations'])
                or self.view.exclusive_end(old, self.lineage) != self.view.exclusive_end(new, self.lineage)
                or support_signature(old) != support_signature(new)):
            return False
        self.proving.add(edge)
        try:
            def proof(row: dict, trail: frozenset[str]):
                if row['id'] in trail:
                    return None
                obligations = []
                for link in depends_on(row):
                    resolved = self.resolve(row, link)
                    if resolved.status != 'ok':
                        return None
                    proofs = []
                    for identity in resolved.resolved_ids:
                        if self.existence_only(row, link):
                            proofs.append((identity, ()))
                            continue
                        premise = self.active.get(identity, (self.snap.rows.get(identity), None))[0]
                        if premise is None or (child := proof(premise, trail | {row['id']})) is None:
                            return None
                        proofs.append((identity, child))
                    obligations.append((link['target'], tuple(proofs)))
                return tuple(sorted(obligations))

            left = proof(old, frozenset())
            ok = left is not None and left == proof(new, frozenset())
        finally:
            self.proving.remove(edge)
        self.certificates[edge] = ok
        return ok

    def existence_only(self, row: dict, link: dict) -> bool:
        return (link['target'] in self.snap.all_state_keys
                and not (row.get('statement_kind') == 'synthesis' and 'state_key' in row))

    def hop(self, old: dict, new: dict) -> str:
        if old.get('superseded_reason') == 'corrected':
            return 'stale'
        return 'ok' if self._certified(old, new) else 'uncertain'


def contested_ids(active: dict[str, tuple[dict, str | None]]) -> set[str]:
    contested = set()
    for identity, (row, _) in active.items():
        for link in row['links']:
            other = active.get(link['target'])
            if link['rel'] == 'contradicts' and other is not None and check._conflict(row, other[0]):
                contested.update((identity, link['target']))
    contested.update(identity for identity, (row, _) in active.items()
                     if row['record'] == 'article' and check.cited_facts(row) & contested)
    return contested


def review(resolver: Resolver, rows: dict[str, dict]) -> tuple[dict[str, set[str]], set[str], dict[str, set[str]]]:
    """Return direct stale targets, propagated review and the effective dependency graph."""
    stale, dependents, graph = defaultdict(set), defaultdict(set), defaultdict(set)
    seeds, examined = set(), set()
    pending = list(rows.items())
    while pending:
        identity, row = pending.pop()
        if identity in examined:
            continue
        examined.add(identity)
        for link in depends_on(row):
            proof = resolver.resolve(row, link)
            if proof.status == 'stale':
                stale[identity].add(link['target'])
            if proof.status != 'ok':
                seeds.add(identity)
            graph[identity].update(proof.resolved_ids)
            if resolver.existence_only(row, link):
                continue
            for premise in proof.resolved_ids:
                dependents[premise].add(identity)
                if premise not in examined:
                    resolved = rows.get(premise) or resolver.snap.rows.get(premise)
                    if resolved is not None:
                        pending.append((premise, resolved))
        if rolling_synthesis(row) and not resolver.synthesis_intervals(row):
            seeds.add(identity)
    return stale, check._propagate(dependents, seeds), graph


class StoreSupport:
    """The applicable resolver(s) for each owner's admitted scope and branch."""
    def __init__(self, records: list[dict], provenance: dict, version: str, history=None, *, coverage=None,
                 advisory: bool = False):
        self.snapshot = Snapshot(records, provenance, coverage)
        self.advisory = advisory
        self.view = BranchView(version, self.snapshot, history)
        self.resolvers = {}
        self.results = {}

    def for_owner(self, row: dict) -> list[Resolver]:
        world = row['scope'].get('world')
        branches = row.get('lineages', (None,))
        context = check._axes(row['scope'])
        return [self.for_scope(world, lineage, context) for lineage in branches]

    def for_scope(self, world: str | None, lineage: str | None, context: dict) -> Resolver:
        key = world, lineage, tuple(sorted(context.items()))
        if key in self.resolvers:
            return self.resolvers[key]
        snap = self.snapshot
        selected = {}
        if lineage is not None:
            try:
                selected = self.view.resolved(lineage, self.view.version)
            except KeyError as error:
                if not self.advisory:
                    raise ValueError(f'missing pinned publication {error.args[0]!r}') from error
                # Advisory worklists with no prefix can still assess records on this segment.
                selected = {row['id']: (row, 'unknown') for row in snap.rows.values()
                            if row.get('lineages') == [lineage] and check.current(row)}
        active = {}
        for row in snap.rows.values():
            if _match(check._axes(row['scope']), context) is not True:
                continue
            identity = check.owner(row)
            if 'world' not in row['scope']:
                if check.current(row):
                    active[identity] = row, None
            elif row['scope']['world'] == world and row['id'] in selected:
                active[identity] = selected[row['id']]
            elif row['scope']['world'] == world and check.current(row):
                if self.view.relation(row, lineage) == 'unknown':
                    active[identity] = row, 'unknown'
        for row, relation in selected.values():
            if row['scope'].get('world') == world and _match(check._axes(row['scope']), context) is True:
                active.setdefault(check.owner(row), (row, relation))
        resolver = Resolver(self.view, active, lineage, context, world=world, contested=contested_ids(active))
        self.resolvers[key] = resolver
        return resolver

    def flags(self, row: dict) -> tuple[set[str], bool, bool]:
        identity = check.owner(row)
        stale, needs_review, contested = set(), False, False
        for resolver in self.for_owner(row):
            if resolver not in self.results:
                active = {i: item[0] for i, item in resolver.active.items()}
                self.results[resolver] = review(resolver, active)
            direct, flagged, _ = self.results[resolver]
            if identity not in resolver.active:
                direct, flagged, _ = review(resolver, {identity: row})
            stale.update(direct[identity])
            needs_review |= identity in flagged
            contested |= identity in resolver.contested
        return stale, needs_review, contested

    def stale_links(self, row: dict) -> set[str]:
        return {link['target'] for resolver in self.for_owner(row) for link in depends_on(row)
                if resolver.resolve(row, link).status == 'stale'}


def origin_link(row: dict) -> str | None:
    return next((link['target'] for link in row['links'] if link['rel'] == 'derived_from_history'), None)


def origin_eligible(source: dict, view: BranchView, lineage: str, context: dict, *,
                    publication: Snapshot | None = None) -> bool:
    if (source['record'] != 'fact' or 'world' not in source['scope'] or origin_link(source) is not None
            or _match(check._axes(source['scope']), context) is not True):
        return False
    snap = view.snapshot
    if publication is not None and publication is not snap:
        # Resolve the original graph against the lineage admitted at publication.
        snap = Snapshot(list(snap.rows.values()), publication.provenance, publication.coverage)
        view = BranchView(view.version, snap, view.history)
    if view.relation(source, lineage) not in ('same', 'inherited'):
        return False
    resolver = Resolver(view, {}, lineage, context, world=source['scope']['world'])
    if resolver.falsified(source) is not False:
        return False
    return view.exclusive_end(source, lineage) is not None or any(
        source.get('superseded_reason') in ('changed', 'narrowed', 'restated')
        and view.transition(source, snap.rows[identity], lineage) is True
        and _match(check._axes(snap.rows[identity]['scope']), context) is True
        for identity in source.get('superseded_by', ()))


def validate_origin(row: dict, view: BranchView, lineage: str, context: dict, *,
                    publication: Snapshot | None = None) -> None:
    """Check the old body at the pinned parent publication and its evidence at insertion."""
    snap = view.snapshot
    source_id = origin_link(row)
    source = snap.rows.get(source_id)
    if (source is None or source['record'] != 'fact' or _publication(source) >= _publication(row)
            or 'world' not in source['scope'] or origin_link(source) is not None):
        raise ValueError('derived_from_history requires an already-published world-bound fact without an origin')
    if not source['scope'].items() <= row['scope'].items() or _match(check._axes(row['scope']), context) is not True:
        raise ValueError('origin extraction must preserve source scope and match the publication context')
    # The publication can introduce a branch label before that branch has published any rows.
    publication = snap if publication is None else publication
    if not origin_eligible(source, view, lineage, context, publication=publication):
        raise ValueError('origin source lacks a known surviving ordinary historical disposition')
    if not set(row['citations']) <= set(source['citations']):
        raise ValueError('origin citations must be a nonempty subset of the source citations')
    if view.evidence(publication.positions(row), lineage, publication) is not True:
        raise ValueError('origin citations must survive on the publication timeline')


def required_prefixes(records: list[dict], provenance: dict, labels: dict,
                      version: str, history: PinnedHistory) -> set[str]:
    """Identify what the next staged publication needs to replay without repository access."""
    def cuts(provenance: dict):
        yield from (b['fork_version'] for b in provenance['branches'].values() if _has_cut(b))
        yield from (r['saved_version'] for r in provenance['restores']
                    if r['saved_at'] is not None and r['saved_version'] is not None)

    def editorial_tags(rows: list[dict]):
        by_id = {row['id']: row for row in rows}
        for row in rows:
            if row['record'] != 'article':
                continue
            if 'retired' in row:
                yield row['retired']['published_in']
            for identity in row.get('superseded_by', ()):
                yield by_id[identity]['published_in']

    pending = list(cuts(provenance)) + list(cuts(check._incoming_provenance(labels, provenance)))
    pending.extend(editorial_tags(records))
    for row in records:
        if origin_link(row) is not None:
            tag = row['published_in']
            pending.extend((tag, f'v{_publication(row) - 1}'))
    required = set()
    while pending:
        tag = pending.pop()
        if tag == version or tag in required:
            continue
        if int(tag[1:]) > int(version[1:]) or tag not in history:
            raise ValueError(f'missing pinned publication {tag!r}')
        required.add(tag)
        rows, prefix_provenance, _ = history[tag]
        pending.extend(cuts(prefix_provenance))
        pending.extend(editorial_tags(rows))
    return required
