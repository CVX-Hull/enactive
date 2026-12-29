"""Verified lifecycle snapshots, commits and comparisons of the recorded `player-working-state/5` plan.

Each snapshot's typed references carry the premise (`ok`, `uncertain` or `stale`) the player host's evaluator gives them
against the delivered knowledge the run had adopted when the snapshot was recorded: the same rules over the same
delivered document, read from the run package. A `source_id` reference records provenance only and is never evaluated
here (`premise: null`), because whether a source was retrievable is host-session state that no file records."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
import hashlib
import heapq
from itertools import islice
import json

from harness.contracts import PLAYER_WORKING_STATE
from harness.evaluation.core.sources import MANIFEST_SCHEMA
from harness.jsonio import canonical, strict_loads
from harness.trace.projection import valid_context
from harness.watch_terminal import actor_id_ordinal

from .catalog import API, public
from .curator import read_rooted
from .delivered import EXPORTS, STARTING, VERSION, load as load_delivered
from .knowledge import CURRENT_SNAPSHOT
from .telemetry import (COMMIT_CAUSES, MAX_STATE_BYTES, _document, actor_input_bindings, actor_state_input,
                        bound_working_state, digest, read, valid_state, working_state_input)

PREMISES = ('ok', 'uncertain', 'stale')
ITEM_FIELDS = ('id', 'text', 'status', 'ready_when', 'abandon_when', 'parked_at_cut', 'progress', 'refs')
_VALUE_FIELDS = ('statement_kind', 'text', 'subject', 'when', 'state_key', 'anchor', 'scope', 'citation_source_ids')


def _flagged(fact):
    """Whether a delivered fact carries a status marker (contested, unverified branch or needing review)."""
    return int(fact.get('lifecycle_state') == 'contested' or fact.get('unverified_branch') is True
               or fact.get('needs_review') is True)


def _sorted_keys(value):
    if isinstance(value, dict):
        return {key: _sorted_keys(value[key]) for key in sorted(value)}
    if isinstance(value, list):
        return [_sorted_keys(item) for item in value]
    return value


def _value_digest(fact):
    payload = {key: fact.get(key) for key in _VALUE_FIELDS}
    payload['citation_source_ids'] = sorted(fact['citation_source_ids'])
    encoded = json.dumps(_sorted_keys(payload), separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(encoded.encode('utf-8')).hexdigest()


class Premises:
    """The host's per-reference premise rules over one delivered knowledge document."""

    def __init__(self, knowledge):
        self.facts = {fact['id']: fact for fact in knowledge['facts']
                      if isinstance(fact, dict) and isinstance(fact.get('id'), str)}
        self.keys: dict[str, dict] = {}
        for fact in self.facts.values():
            if isinstance(fact.get('state_key'), str) and fact['state_key']:
                self.keys.setdefault(fact['state_key'], {})[fact['id']] = fact
        history = knowledge.get('history')
        replaced = history.get('replaced') if isinstance(history, dict) else None
        self.replaced = replaced if isinstance(replaced, dict) else {}
        self._digests: dict[str, str] = {}

    def _digest(self, fact):
        if fact['id'] not in self._digests:
            self._digests[fact['id']] = _value_digest(fact)
        return self._digests[fact['id']]

    def _change(self, identity):
        change = self.replaced.get(identity)
        return change if isinstance(change, dict) and isinstance(change.get('by'), list) else None

    def _fact(self, identity):
        change = None if identity in self.facts else self._change(identity)
        label = PREMISES.index(change['premise']) if change and change.get('premise') in PREMISES else 0
        for endpoint in (change['by'] if change else [identity]):
            label = max(label, _flagged(self.facts[endpoint]) if endpoint in self.facts else 2)
        return label

    def _state_key(self, ref):
        readings = self.keys.get(ref['id'])
        if not readings:
            return 2
        label = max(map(_flagged, readings.values()))
        if ref['track'] == 'existence':
            return label
        stamp = ref['stamp']['readings']
        label = max(label, int(len(readings) != len(stamp)))
        matched = set()
        for reading in stamp:
            change = self._change(reading['id'])
            endpoints = ([reading['id']] if reading['id'] in readings
                         else [identity for identity in change['by'] if identity in readings] if change else [])
            if not endpoints or (change and change.get('premise') == 'stale'):
                return 2
            identity = endpoints[0]
            transparent = change is not None and change.get('premise') == 'ok'
            if ((identity != reading['id'] and not transparent) or self._digest(readings[identity]) != reading['digest']
                    or identity in matched):
                label = max(label, 1)
            else:
                matched.add(identity)
        return label

    def evaluate(self, ref):
        if ref['kind'] == 'source_id':
            return None
        return PREMISES[self._fact(ref['id']) if ref['kind'] == 'fact_id' else self._state_key(ref)]


def _persisted(item):
    return {key: item[key] for key in ITEM_FIELDS}


def _item(item, premises, cut_count):
    """A persisted item with evaluated premises and its derived age if parked."""
    refs = []
    for ref in item['refs']:
        try:
            premise = None if premises is None else premises.evaluate(ref)
        except (KeyError, TypeError, ValueError):
            premise = None
        refs.append(dict(ref, premise=premise))
    parked_cuts = cut_count - item['parked_at_cut'] if item['status'] == 'parked' else None
    return dict(_persisted(item), parked_cuts=parked_cuts, refs=refs)


def _diff(before, after):
    old = {item['id']: item for item in before['items']}
    new = {item['id']: item for item in after['items']}
    closed = {row['id']: row for row in after['recent_closed']}
    known = {row['id'] for row in before['recent_closed']}

    def named(item):
        return dict(id=item['id'], text=item['text'])

    def stored(item):
        return dict(_persisted(item), refs=[{k: v for k, v in ref.items() if k != 'premise'} for ref in item['refs']])

    changed = []
    for key, item in new.items():
        if key in old and stored(old[key]) != stored(item):
            prior = stored(old[key])
            changed.append(dict(named(item), fields=[field for field, value in stored(item).items() if value != prior[field]]))
    return dict(situation_changed=before['situation'] != after['situation'],
        aim_changed=before['aim'] != after['aim'],
        active_unchanged_cuts_changed=before['active_unchanged_cuts'] != after['active_unchanged_cuts'],
        added=[named(item) for key, item in new.items() if key not in old],
        removed=[dict(named(item), closed_as=closed[key]['closed_as'] if key in closed else None)
                 for key, item in old.items() if key not in new],
        changed=changed,
        closed=[dict(row) for key, row in closed.items() if key not in known])


COMMIT_SNAPSHOT_LIMIT = 24  # the default page of commit marks, and the most commit bodies one response keeps
ACTOR_LIMIT = 64  # the default page of actors, newest last
COMMIT_STATUS_LIMIT = 400
RESPONSE_BYTE_BUDGET = 3_600_000  # the serialized response, kept well below the gateway's 4 MiB cap
MAX_COMMIT_BYTES = MAX_STATE_BYTES + 4096
COMMIT_FIELDS = frozenset(('session', 'actor', 'ordinal', 'parent_sha256', 'cause', 'request_id', 'tool_call_id',
                           'state_sha256', 'state'))
#: The delivery outcomes by which the host adopted a knowledge version: delivered, or adopted with an empty delta.
ADOPTED = ('delivered', 'empty-suppressed')


class AdoptedKnowledge:
    """The delivered knowledge the run had adopted at a wall time, each version read and indexed once per page. An
    untimed snapshot, or one recorded before any adoption, is evaluated against the starting knowledge."""

    def __init__(self, run_dir, host, starting_digest):
        adopted = sorted(((mark.wall, mark.fields['knowledge_version']) for mark in host.deliveries
                          if mark.wall is not None and mark.fields['outcome'] in ADOPTED
                          and isinstance(mark.fields['knowledge_version'], str)), key=lambda row: row[0]) if host else []
        self.run_dir, self.starting_digest = run_dir, starting_digest
        self.walls, self.versions = [wall for wall, _ in adopted], [version for _, version in adopted]
        self.cache: dict[str | None, tuple] = {}
        self.openings: dict[str, tuple] = {}

    def at(self, wall):
        """(the version evaluated against, its `Premises`), or (the version, None) when its document is unreadable."""
        position = bisect_right(self.walls, wall) if wall is not None else 0
        version = self.versions[position - 1] if position else None
        if version not in self.cache:
            self.cache[version] = self._read(version)
        return self.cache[version]

    def opening(self, directory, actor, session, manifest_schema):
        if actor not in self.openings:
            bindings = actor_input_bindings(self.run_dir, directory, actor, session, manifest_schema) or {}
            expected = digest(bindings.get(STARTING[0]))
            self.openings[actor] = (self._snapshot(('actors', directory, *STARTING), expected)
                                    if expected is not None else (None, None))
        return self.openings[actor]

    def cut(self, mark, actor_opening):
        if mark is None:
            return None, None
        version = mark.fields['knowledge_version']
        if actor_opening[0] == version and actor_opening[1] is not None:
            return actor_opening
        if version not in self.cache:
            self.cache[version] = self._read(version)
        adopted = self.cache[version]
        return adopted if adopted[0] == version else (version, None)

    def _snapshot(self, parts, expected=None):
        _, document = load_delivered(self.run_dir, parts, CURRENT_SNAPSHOT[1], expected)
        if document is None:
            return None, None
        recorded = document.get('version')
        if recorded is not None and not (isinstance(recorded, str) and VERSION.fullmatch(recorded)):
            return None, None
        return recorded, Premises(document)

    def _read(self, version):
        if version is not None and VERSION.fullmatch(version):
            adopted = self._snapshot((*EXPORTS, f'{version}.json'))
            if adopted[0] == version:
                return adopted
        starting = self._snapshot(STARTING, self.starting_digest)
        return starting if version is None or starting[0] == version else (version, None)


def _serialized_size(payload):
    return len(json.dumps(public(dict(payload, schema=API)), separators=(',', ':'), allow_nan=False, default=str).encode())


def bound_commit(run_dir, mark, session, parents):
    """The working state of one `working-state-commit` record, or None. The record's own bytes must match the host's
    `commit_sha256`; it must name this session, actor, ordinal and cause. Its state must match the recorded digest, its
    revision must be the ordinal and its parent must match the preceding recorded commit when available.
    A resumed run's first local commit can name a parent held in the lineage's checkpoint store."""
    fields = mark.fields
    name = f"v{fields['ordinal']}.json"
    state, snapshot, data = read_rooted(run_dir, 'working-state-commits', name, maximum=MAX_COMMIT_BYTES)
    if state != 'available' or snapshot['sha256'] != fields['commit_sha256']:
        return None
    try:
        record = strict_loads(data)
        plan = record['state'] if isinstance(record, dict) else None
        if (not isinstance(record, dict) or set(record) != COMMIT_FIELDS or record['session'] != session
                or record['actor'] != mark.actor or record['ordinal'] != fields['ordinal'] or record['cause'] != fields['cause']
                or record['state_sha256'] != fields['working_state_sha256']
                or (record['request_id'], record['tool_call_id']) != (fields.get('request_id'), fields.get('tool_call_id'))):
            return None
        previous = parents.get(fields['ordinal'] - 1)
        if previous is not None and record['parent_sha256'] != previous:
            return None
        if previous is None and record['parent_sha256'] is not None and digest(record['parent_sha256']) is None:
            return None
        encoded = canonical(plan).encode('utf-8')
        if (record['cause'] in COMMIT_CAUSES and len(encoded) <= MAX_STATE_BYTES
                and hashlib.sha256(encoded).hexdigest() == record['state_sha256']
                and valid_state(plan) and plan['revision'] == fields['ordinal']):
            return dict(plan, working_state_sha256=record['state_sha256'])
    except (ValueError, RecursionError, KeyError, TypeError):
        pass
    return None


def _mark_order(mark):
    return (mark.wall is None, mark.wall or 0, mark.actor_index, mark.line)


def commit_index(host):
    """The plan's commit index of one host projection, built once when the projection is (a projection is rebuilt
    only when a trace grows): each actor's lifecycle and terminal mark, the first recorded commit digest of each
    revision, every distinct `update_plan`, `cut`, `handoff` and `finish` commit mark in recorded order (`ordered`,
    with its `walls`), and each actor's positions in that order (`positions`, ascending). A snapshot page selects its
    marks from the shown actors' positions without sorting them (`_union_page`), so a poll costs the page, not the
    run's history."""
    if host.commit_index is None:
        cuts = {(mark.actor, mark.fields['working_state_revision']): mark for mark in host.cuts
                if mark.fields.get('working_state_revision') is not None and mark.fields['outcome'] == 'applied'}
        terminals, earliest, parents, ordered, seen, conflicts = {}, {}, {}, [], set(), set()
        for mark in host.working_state_events:
            if mark.wall is not None:
                earliest[mark.actor] = min(mark.wall, earliest.get(mark.actor, mark.wall))
            event = mark.fields['event']
            if event in ('handoff', 'player-finish'):
                terminals[mark.actor] = mark
            if event != 'working-state-commit':
                continue
            ordinal = mark.fields['ordinal']
            if parents.setdefault(ordinal, mark.fields['commit_sha256']) != mark.fields['commit_sha256']:
                conflicts.add(ordinal)
            key = (mark.actor, mark.fields['ordinal'], mark.fields['commit_sha256'])
            if key not in seen:
                seen.add(key)
                ordered.append(mark)
        ordered.sort(key=_mark_order)
        positions: dict[str, list[int]] = {}
        for number, mark in enumerate(ordered):
            positions.setdefault(mark.actor, []).append(number)
        lifecycle = []
        previous_end = None
        for directory, actor in host.directories.items():
            started = host.actor_started.get(actor, earliest.get(actor))
            begun = (previous_end if previous_end is not None else started) if lifecycle else None
            lifecycle.append((directory, actor, actor_id_ordinal(directory), begun))
            previous_end = terminals[actor].wall if actor in terminals else None
        host.commit_index = dict(terminals=terminals, lifecycle=lifecycle, parents=parents, ordered=ordered, cuts=cuts,
                                 positions=positions, conflicts=conflicts,
                                 walls=[mark.wall for mark in ordered if mark.wall is not None])
    return host.commit_index


def source_step_plan(info, host, wall):
    """The plan recorded at the evaluated operation's clock, with no substitute for missing or ambiguous evidence."""
    index = commit_index(host)
    walls, marks = index['walls'], index['ordered']
    if wall is None or len(walls) != len(marks):
        return None
    at = bisect_right(walls, wall) - 1
    if at < 0 or (at > 0 and walls[at] == walls[at - 1]):
        return None
    mark = marks[at]
    ordinal = mark.fields['ordinal']
    if ordinal in index['conflicts'] or ordinal - 1 in index['conflicts']:
        return None
    state = bound_commit(info.run_dir, mark, info.session, index['parents'])
    if state is None:
        return None
    return dict(revision=state['revision'], working_state_sha256=state['working_state_sha256'],
                active=next((item['text'] for item in state['items'] if item['status'] == 'active'), None))


def _count_through(lists, value):
    """How many positions of the sorted `lists` are at most `value`."""
    return sum(bisect_right(positions, value) for positions in lists)


def _tail(positions, first):
    """The positions of one ascending list from index `first` on, read lazily from that list alone."""
    for index in range(first, len(positions)):
        yield positions[index]


def _union_page(lists, start, limit, size):
    """Positions `start` to `start + limit` of the union of the ascending, disjoint position `lists` (each below `size`),
    in order: the first is found by a binary search over position values (`O(len(lists) · log² size)`), then at most
    `limit` positions are merged from there, so the cost never depends on `start`."""
    lo, hi = 0, size
    while lo < hi:  # the smallest position value with more than `start` positions at or below it
        mid = (lo + hi) // 2
        if _count_through(lists, mid) > start:
            hi = mid
        else:
            lo = mid + 1
    return list(islice(heapq.merge(*(_tail(positions, bisect_left(positions, lo)) for positions in lists)), limit))


def snapshots(info, *, commit_after=None, commit_limit=COMMIT_SNAPSHOT_LIMIT, actor_after=None, actor_limit=ACTOR_LIMIT,
              before_wall=None):
    """The verified lifecycle snapshots and plan commits of one run, one page at a time.

    Actors are paged by ordinal (`actor_after`: the actors after that ordinal; omitted, the newest `actor_limit`) and
    commits by their position in the recorded order of those actors' commits (`commit_after`: from that position;
    omitted, the newest `commit_limit`). `before_wall` selects the actor page ending at the playhead's actor and
    limits its commits to those recorded at or before the playhead. Only the commits and states of the requested
    page are read and verified."""
    result = dict(available=False, snapshots=[], snapshots_omitted=0, intermediate_commits_without_bytes=None,
        actors=dict(total=0, shown=0, omitted=0, previous=None, next=None),
        commits=dict(total=0, start=0, shown=0, omitted=0, statuses=[], statuses_omitted=0, previous=None, next=None))
    if info.run_dir is None:
        return result
    run_dir = info.run_dir
    _, manifest = _document(read_rooted(run_dir, 'manifest.json'))
    if (not isinstance(manifest, dict) or manifest.get('session') != info.session
            or manifest.get('schema') != MANIFEST_SCHEMA
            or not valid_context(manifest.get('context'))):
        return result
    _, raw_opening = _document(read_rooted(run_dir, 'working-state.json', maximum=MAX_STATE_BYTES))
    if isinstance(raw_opening, dict) and raw_opening.get('schema') != PLAYER_WORKING_STATE:
        return result
    opening = working_state_input(run_dir, (), manifest.get('files'))
    host = read(info)
    files = manifest.get('files') if isinstance(manifest.get('files'), dict) else {}
    knowledge = AdoptedKnowledge(run_dir, host, digest(files.get(STARTING[0])))
    starting_knowledge = knowledge.at(None)
    if host is None:
        items = []
        _append(items, opening, 'opening', adopted=starting_knowledge)
        return dict(result, snapshots=items, available=True)

    index = commit_index(host)
    terminals, parents = index['terminals'], index['parents']
    ordered = index['lifecycle']
    if before_wall is not None:
        end = next((n + 1 for n in range(len(ordered) - 1, 0, -1)
                    if ordered[n][3] is not None and ordered[n][3] <= before_wall), min(1, len(ordered)))
        first = max(0, end - actor_limit)
    elif actor_after is None:
        end = len(ordered)
        first = max(0, len(ordered) - actor_limit)
    else:
        first = next((number for number, row in enumerate(ordered) if row[2] > actor_after), len(ordered))
        end = first + actor_limit
    window = ordered[first:end]
    shown_actors = {actor for _, actor, _, _ in window}
    # `omitted`: the earlier actors this page leaves out, whose commits and states precede every shown one.
    actor_page = dict(total=len(ordered), shown=len(window), omitted=first,
                      previous=None if not window or window[0] is ordered[0] else window[0][2] - 1,
                      next=window[-1][2] if window and window[-1] is not ordered[-1] else None)

    # The recorded commit marks of the shown actors, in recorded order: read from the index, never by a walk of the run.
    lists = [index['positions'][actor] for actor in shown_actors if actor in index['positions']]
    total = sum(map(len, lists))
    size = commit_limit
    if before_wall is not None:
        # The page ends at the playhead's commit: never one recorded after it.
        through = bisect_right(index['walls'], before_wall) - 1
        end = _count_through(lists, through)
        start = max(0, end - commit_limit)
        size = end - start
    else:
        start = max(0, total - commit_limit) if commit_after is None else min(commit_after, total)
    page = [index['ordered'][position] for position in _union_page(lists, start, size, len(index['ordered']))]
    commit_page = dict(total=total, previous=start - commit_limit if start > 0 and start - commit_limit >= 0 else (0 if start > 0 else None),
                       next=start + len(page) if start + len(page) < total else None)
    by_actor: dict[str, list] = {}
    for mark in page:
        by_actor.setdefault(mark.actor, []).append(mark)
    order = {id(mark): n for n, mark in enumerate(page)}

    # Pass one: read and verify the page's byte sources once; nothing here depends on which bodies the response keeps.
    actors, rows, bodies, verified, lifecycle_digests = [], {}, {}, set(), set()
    if opening is not None:
        lifecycle_digests.add(opening['working_state_sha256'])
    for directory, actor, actor_index, begun in window:
        actor_open = actor_state_input(run_dir, directory, actor, info.session, manifest['schema'])
        if actor_open is not None:
            lifecycle_digests.add(actor_open['working_state_sha256'])
        entry = dict(actor=actor, index=actor_index, begun=begun, opening=actor_open, commits=[], final=None)
        opening_knowledge = knowledge.opening(directory, actor, info.session, manifest['schema'])
        entry['opening_knowledge'] = opening_knowledge
        for mark in by_actor.get(actor, ()):
            fields = mark.fields
            plan = bound_commit(run_dir, mark, info.session, parents)
            if plan is not None:
                status = 'verified'
            else:
                state, _, _ = read_rooted(run_dir, 'working-state-commits', f"v{fields['ordinal']}.json",
                                           maximum=MAX_COMMIT_BYTES)
                status = 'absent' if state == 'missing' else 'rejected'
            if status == 'verified':
                verified.add(fields['working_state_sha256'])
            row = dict(actor=actor, actor_index=actor_index, revision=fields['ordinal'], cause=fields['cause'],
                working_state_sha256=fields['working_state_sha256'], commit_sha256=fields['commit_sha256'],
                wall_time=mark.wall, status=status, included=False)
            rows[id(mark)] = row
            if plan is not None:
                cut = index['cuts'].get((actor, row['revision']))
                adopted = (knowledge.cut(cut if cut is not None and cut.line > mark.line else None, opening_knowledge)
                           if row['cause'] == 'cut' else knowledge.at(mark.wall))
                bodies[id(row)] = (row, plan, mark, adopted)
                entry['commits'].append(row)
        terminal = terminals.get(actor)
        if terminal is not None and (before_wall is None or terminal.wall is not None and terminal.wall <= before_wall):
            expected, event = terminal.fields['working_state_sha256'], terminal.fields['event']
            final_state = bound_working_state(run_dir, ('actors', directory, 'working-state-final.json'), expected)
            if final_state is not None:
                lifecycle_digests.add(final_state['working_state_sha256'])
            entry['final'] = (final_state, event, terminal.wall)
        actors.append(entry)
    statuses = [rows[id(mark)] for mark in page if id(mark) in rows]

    # The newest verified commits keep their bodies; only verified candidates count toward the limit.
    candidates = sorted(bodies.values(), key=lambda item: order[id(item[2])])
    keep = [item[0] for item in candidates[-COMMIT_SNAPSHOT_LIMIT:]]
    covered = verified | lifecycle_digests

    def lifecycle_records():
        records = []
        if opening is not None:
            records.append((opening, 'opening', dict(adopted=starting_knowledge)))
        for entry in actors:
            if entry['opening'] is not None:
                records.append((entry['opening'], 'actor-opening',
                                dict(actor=entry['actor'], actor_index=entry['index'], wall_time=entry['begun'],
                                     adopted=entry['opening_knowledge'])))
            if entry['final'] is not None:
                plan, event, wall = entry['final']
                if plan is not None:
                    records.append((plan, 'actor-final',
                                    dict(actor=entry['actor'], actor_index=entry['index'], sealed_at=event, wall_time=wall,
                                         adopted=knowledge.at(wall))))
        return records

    lifecycle = lifecycle_records()

    def build(kept, drop_lifecycle=0):
        kept_ids = {id(row) for row in kept}
        items = []
        if drop_lifecycle == 0:
            _append(items, opening, 'opening', adopted=starting_knowledge)
            for entry in actors:
                _append(items, entry['opening'], 'actor-opening', actor=entry['actor'], actor_index=entry['index'],
                        wall_time=entry['begun'], adopted=entry['opening_knowledge'])
                for row in entry['commits']:
                    if id(row) in kept_ids:
                        _, plan, _, adopted = bodies[id(row)]
                        _append(items, plan, 'commit', actor=entry['actor'], actor_index=entry['index'], sealed_at=row['cause'],
                            wall_time=row['wall_time'], adopted=adopted,
                            commit=dict(revision=row['revision'], cause=row['cause'], digest=row['working_state_sha256'],
                                        verification='verified', wall_time=row['wall_time']))
                if entry['final'] is not None:
                    plan, event, wall = entry['final']
                    _append(items, plan, 'actor-final', actor=entry['actor'], actor_index=entry['index'], sealed_at=event,
                            wall_time=wall, adopted=knowledge.at(wall))
        else:
            for plan, source, kwargs in lifecycle[drop_lifecycle:]:
                _append(items, plan, source, **kwargs)
        for row in statuses:
            row['included'] = id(row) in kept_ids
        return dict(result, snapshots=items, snapshots_omitted=drop_lifecycle, available=True, actors=actor_page,
            intermediate_commits_without_bytes=sum(row['status'] != 'verified' and row['working_state_sha256'] not in covered for row in statuses),
            commits=dict(total=commit_page['total'], start=start, shown=sum(row['included'] for row in statuses),
                omitted=sum(row['status'] == 'verified' and not row['included'] for row in statuses) + commit_page['total'] - len(statuses),
                statuses=statuses[-COMMIT_STATUS_LIMIT:], statuses_omitted=max(0, len(statuses) - COMMIT_STATUS_LIMIT),
                previous=commit_page['previous'], next=commit_page['next']))

    payload = build(keep)
    while keep and _serialized_size(payload) > RESPONSE_BYTE_BUDGET:
        keep = keep[1:]  # the oldest kept commit body goes first; diffs and counts are recomputed from what remains
        payload = build(keep)
    if _serialized_size(payload) > RESPONSE_BYTE_BUDGET and len(lifecycle) > 1:
        lo, hi = 1, len(lifecycle) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if _serialized_size(build([], mid)) <= RESPONSE_BYTE_BUDGET:
                hi = mid
            else:
                lo = mid + 1
        payload = build([], lo)
    return payload


def _append(items, state, source, *, adopted, actor=None, actor_index=None, sealed_at=None, commit=None, wall_time=None):
    if state is None:
        return
    version, premises = adopted
    item = dict(source=source, actor=actor, actor_index=actor_index, sealed_at=sealed_at, commit=commit, wall_time=wall_time,
        **{key: state[key] for key in ('schema', 'revision', 'cut_count', 'active_unchanged_cuts', 'aim', 'situation',
                                       'working_state_sha256')},
        items=[_item(row, premises, state['cut_count']) for row in state['items']],
        recent_closed=[dict(row) for row in state['recent_closed']],
        premise_knowledge_version=version if premises is not None else None)
    prior = next((index for index in reversed(range(len(items)))
                  if items[index]['working_state_sha256'] != item['working_state_sha256']), None)
    item['diff_from_previous'] = None if prior is None else dict(_diff(items[prior], item), from_index=prior)
    items.append(item)
