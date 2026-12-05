"""Verified lifecycle snapshots and comparisons of the recorded Strategic Board."""
from __future__ import annotations

import hashlib
import json
import stat

from harness.evaluation.core.sources import MANIFEST_SCHEMA
from harness.jsonio import canonical, strict_loads
from harness.trace.projection import valid_context
from harness.watch_terminal import actor_id_ordinal

from .catalog import API, public
from .curator import read_rooted, rooted_entries
from .telemetry import (BOARD_VALIDATOR, MAX_BOARD_BYTES, _document, _ordered_board_fields, actor_board_input,
                        bound_working_state, digest, read, working_state_input)


def _node(node):
    blocker = node['blocker'] or {}
    branch = node['join'] is not None
    return dict(id=node['id'], title=node['title'], status='open' if branch else node['status'],
        kind='branch' if branch else 'leaf', join=node['join'], parent=node['parent'], after=node['after'],
        retained_after=node['retained_after'], retained_children=node['retained_children'], priority=node['band'],
        group=node['group'], stop_when=blocker.get('stop_when'), recheck_when=blocker.get('recheck_when'), refs=node['refs'])


def _diff(before, after):
    old = {node['id']: node for node in before['nodes']}
    new = {node['id']: node for node in after['nodes']}

    def named(node):
        return dict(id=node['id'], title=node['title'])

    changed = []
    for key, node in new.items():
        if key in old and old[key] != node:
            changed.append(dict(named(node), fields=[field for field, value in node.items() if value != old[key][field]]))
    return dict(situation_changed=before['situation'] != after['situation'],
        added=[named(node) for key, node in new.items() if key not in old],
        removed=[named(node) for key, node in old.items() if key not in new], changed=changed)


COMMIT_SNAPSHOT_LIMIT = 24  # the default page of commit marks, and the most commit bodies one response keeps
ACTOR_LIMIT = 64  # the default page of actors, newest last
COMMIT_STATUS_LIMIT = 400
RESPONSE_BYTE_BUDGET = 3_600_000  # the serialized response, kept well below the gateway's 4 MiB cap
MAX_COMMIT_BYTES = 2 * MAX_BOARD_BYTES + 4096
COMMIT_FIELDS = frozenset(('session', 'actor', 'ordinal', 'parent_sha256', 'cause', 'request_id', 'tool_call_id',
                           'state_sha256', 'state'))


def _intermediate_files(run_dir, directory):
    """Names present in an actor's commit directory, symlinks included so they read as rejected, not absent. A missing
    directory is an empty set; an unreadable one or one behind a symlink is None: its commits are rejected, not absent."""
    try:
        return {name for name, status in rooted_entries(run_dir, 'actors', directory, 'working-state-commits')
                if stat.S_ISREG(status.st_mode) or stat.S_ISLNK(status.st_mode)}
    except FileNotFoundError:
        return set()
    except OSError:
        return None


def _serialized_size(payload):
    return len(json.dumps(public(dict(payload, schema=API)), separators=(',', ':'), allow_nan=False, default=str).encode())


def bound_commit(run_dir, directory, mark, session, parents):
    """The Board of one `board-commit` record, or None. The record's own bytes must match the host's `commit_sha256`;
    it must name this session, actor, ordinal and cause; its state must be a canonical, schema-valid Board whose digest is
    the recorded `state_sha256`; and its parent must be the same actor's previous recorded commit, when one was recorded."""
    fields = mark.fields
    name = f"v{fields['ordinal']}.json"
    state, snapshot, data = read_rooted(run_dir, 'actors', directory, 'working-state-commits', name, maximum=MAX_COMMIT_BYTES)
    if state != 'available' or snapshot['sha256'] != fields['commit_sha256']:
        return None
    try:
        record = strict_loads(data)
        board = record['state'] if isinstance(record, dict) else None
        if (not isinstance(record, dict) or set(record) != COMMIT_FIELDS or record['session'] != session
                or record['actor'] != mark.actor or record['ordinal'] != fields['ordinal'] or record['cause'] != fields['cause']
                or record['state_sha256'] != fields['working_state_sha256']
                or (record['request_id'], record['tool_call_id']) != (fields.get('request_id'), fields.get('tool_call_id'))):
            return None
        previous = parents.get((mark.actor, fields['ordinal'] - 1))
        if previous is not None and record['parent_sha256'] != previous:
            return None
        if previous is None and record['parent_sha256'] is not None and digest(record['parent_sha256']) is None:
            return None
        encoded = canonical(board).encode('utf-8')
        if (len(encoded) <= MAX_BOARD_BYTES and hashlib.sha256(encoded).hexdigest() == record['state_sha256']
                and BOARD_VALIDATOR.is_valid(board) and _ordered_board_fields(board) and board['version'] == fields['ordinal']
                and board['cut_count'] <= board['version'] and len(board['situation'].encode()) <= 2048):
            return dict(board, working_state_sha256=record['state_sha256'])
    except (ValueError, RecursionError, KeyError, TypeError):
        pass
    return None


def snapshots(info, *, commit_after=None, commit_limit=COMMIT_SNAPSHOT_LIMIT, actor_after=None, actor_limit=ACTOR_LIMIT):
    """The verified lifecycle snapshots and Board commits of one run, one page at a time.

    Actors are paged by ordinal (`actor_after`: the actors after that ordinal; omitted, the newest `actor_limit`) and
    commits by their position in the recorded order of those actors' commits (`commit_after`: from that position;
    omitted, the newest `commit_limit`). Only the commits and Boards of the requested page are read and verified, so a
    poll costs the page, not the run's history; the recorded commit marks themselves are the bounded index."""
    result = dict(available=False, snapshots=[], snapshots_omitted=0, intermediate_commits_without_bytes=None,
        actors=dict(total=0, shown=0, previous=None, next=None),
        commits=dict(total=0, shown=0, omitted=0, statuses=[], statuses_omitted=0, previous=None, next=None))
    if info.run_dir is None:
        return result
    run_dir = info.run_dir
    _, manifest = _document(read_rooted(run_dir, 'manifest.json'))
    if (not isinstance(manifest, dict) or manifest.get('session') != info.session
            or manifest.get('schema') != MANIFEST_SCHEMA
            or not valid_context(manifest.get('context'))):
        return result
    opening = working_state_input(run_dir, (), manifest.get('files'))
    host = read(info)
    if host is None:
        items = []
        _append(items, opening, 'opening')
        return dict(result, snapshots=items, available=True)

    terminals = {mark.actor: mark for mark in host.working_state_events if mark.fields['event'] in ('handoff', 'player-finish')}
    _, provenance = _document(read_rooted(run_dir, 'working-state-provenance.json', maximum=4096))
    ordered = [(directory, actor, actor_id_ordinal(directory)) for directory, actor in host.directories.items()]
    if actor_after is None:
        window = ordered[-actor_limit:]
    else:
        window = [row for row in ordered if row[2] > actor_after][:actor_limit]
    shown_actors = {actor for _, actor, _ in window}
    actor_page = dict(total=len(ordered), shown=len(window),
                      previous=None if not window or window[0] is ordered[0] else window[0][2] - 1,
                      next=window[-1][2] if window and window[-1] is not ordered[-1] else None)

    # The recorded commit marks of the shown actors, in recorded order, each distinct (actor, ordinal, commit) once.
    seen_marks, marks = set(), []
    parents: dict[tuple[str, int], str] = {}
    for mark in host.working_state_events:
        if mark.fields['event'] != 'working-state-commit':
            continue
        parents.setdefault((mark.actor, mark.fields['ordinal']), mark.fields['commit_sha256'])
        if mark.fields['cause'] not in ('cut', 'reflection') or mark.actor not in shown_actors:
            continue
        key = (mark.actor, mark.fields['ordinal'], mark.fields['commit_sha256'])
        if key not in seen_marks:
            seen_marks.add(key)
            marks.append(mark)
    marks.sort(key=lambda m: (m.wall is None, m.wall or 0, m.actor_index, m.line))
    start = max(0, len(marks) - commit_limit) if commit_after is None else min(commit_after, len(marks))
    page = marks[start:start + commit_limit]
    commit_page = dict(total=len(marks), previous=start - commit_limit if start > 0 and start - commit_limit >= 0 else (0 if start > 0 else None),
                       next=start + len(page) if start + len(page) < len(marks) else None)
    by_actor: dict[str, list] = {}
    for mark in page:
        by_actor.setdefault(mark.actor, []).append(mark)
    order = {id(mark): n for n, mark in enumerate(page)}

    # Pass one: read and verify the page's byte sources once; nothing here depends on which bodies the response keeps.
    actors, rows, bodies, verified, lifecycle_digests = [], {}, {}, set(), set()
    if opening is not None:
        lifecycle_digests.add(opening['working_state_sha256'])
    walls = {actor: terminals[actor].wall for actor in terminals}
    shown = {directory for directory, _, _ in window}
    previous_actor = None
    for directory, actor in host.directories.items():
        index = actor_id_ordinal(directory)
        own_walls = [mark.wall for mark in host.working_state_events if mark.actor == actor and mark.wall is not None]
        started = host.actor_started.get(actor)
        previous_wall = walls.get(previous_actor) if previous_actor is not None else None
        begun = (previous_wall if previous_wall is not None else started if started is not None
                 else min(own_walls) if own_walls else None) if previous_actor is not None else None
        previous_actor = actor
        if directory not in shown:
            continue
        actor_open = actor_board_input(run_dir, directory, actor, info.session, manifest['schema'])
        if actor_open is not None:
            lifecycle_digests.add(actor_open['working_state_sha256'])
        entry = dict(actor=actor, index=index, begun=begun, opening=actor_open, commits=[], final=None)
        present = _intermediate_files(run_dir, directory)
        for mark in by_actor.get(actor, ()):
            fields = mark.fields
            name = f"v{fields['ordinal']}.json"
            board = None
            if present is None:
                status = 'rejected'
            elif name not in present:
                status = 'absent'
            else:
                board = bound_commit(run_dir, directory, mark, info.session, parents)
                status = 'verified' if board is not None else 'rejected'
            if status == 'verified':
                verified.add(fields['working_state_sha256'])
            row = dict(actor=actor, actor_index=index, version=fields['ordinal'], cause=fields['cause'],
                working_state_sha256=fields['working_state_sha256'], commit_sha256=fields['commit_sha256'],
                wall_time=mark.wall, status=status, included=False)
            rows[id(mark)] = row
            if board is not None:
                bodies[id(row)] = (row, board, mark)
                entry['commits'].append(row)
        terminal = terminals.get(actor)
        if terminal is not None:
            expected, event = terminal.fields['working_state_sha256'], terminal.fields['event']
            final_board = bound_working_state(run_dir, ('actors', directory, 'working-state-final.json'), expected)
            if final_board is not None:
                lifecycle_digests.add(final_board['working_state_sha256'])
            entry['final'] = (final_board, event, terminal.wall)
            admission = None
            if event == 'player-finish' and actor == host.actors[-1] and provenance == dict(
                    schema='player-working-state-provenance/1', session=info.session, actor_id=actor, actor_index=index,
                    kind='finish', working_state_sha256=expected) and type(provenance['actor_index']) is int:
                admission = bound_working_state(run_dir, ('working-state-final.json',), expected)
                if admission is not None:
                    lifecycle_digests.add(admission['working_state_sha256'])
            entry['admission'] = admission
        actors.append(entry)
    statuses = [rows[id(mark)] for mark in page if id(mark) in rows]

    # The newest verified commits keep their bodies; only verified candidates count toward the limit.
    candidates = sorted(bodies.values(), key=lambda item: order[id(item[2])])
    keep = [item[0] for item in candidates[-COMMIT_SNAPSHOT_LIMIT:]]
    covered = verified | lifecycle_digests

    def lifecycle_records():
        records = []
        if opening is not None:
            records.append((opening, 'opening', {}))
        for entry in actors:
            if entry['opening'] is not None:
                records.append((entry['opening'], 'actor-opening',
                                dict(actor=entry['actor'], actor_index=entry['index'], wall_time=entry['begun'])))
            if entry['final'] is not None:
                board, event, wall = entry['final']
                if board is not None:
                    records.append((board, 'actor-final',
                                    dict(actor=entry['actor'], actor_index=entry['index'], sealed_at=event, wall_time=wall)))
                if entry.get('admission') is not None:
                    records.append((entry['admission'], 'admission-final',
                                    dict(actor=entry['actor'], actor_index=entry['index'], sealed_at='player-finish', wall_time=wall)))
        return records

    lifecycle = lifecycle_records()

    def build(kept, drop_lifecycle=0):
        kept_ids = {id(row) for row in kept}
        items = []
        if drop_lifecycle == 0:
            _append(items, opening, 'opening')
            for entry in actors:
                _append(items, entry['opening'], 'actor-opening', actor=entry['actor'], actor_index=entry['index'], wall_time=entry['begun'])
                for row in entry['commits']:
                    if id(row) in kept_ids:
                        _append(items, bodies[id(row)][1], 'commit', actor=entry['actor'], actor_index=entry['index'], sealed_at=row['cause'],
                            wall_time=row['wall_time'], commit=dict(version=row['version'], cause=row['cause'], digest=row['working_state_sha256'],
                                                                  verification='verified', wall_time=row['wall_time']))
                if entry['final'] is not None:
                    board, event, wall = entry['final']
                    _append(items, board, 'actor-final', actor=entry['actor'], actor_index=entry['index'], sealed_at=event, wall_time=wall)
                    if entry.get('admission') is not None:
                        _append(items, entry['admission'], 'admission-final', actor=entry['actor'], actor_index=entry['index'],
                            sealed_at='player-finish', wall_time=wall)
        else:
            for board, source, kwargs in lifecycle[drop_lifecycle:]:
                _append(items, board, source, **kwargs)
        for row in statuses:
            row['included'] = id(row) in kept_ids
        return dict(result, snapshots=items, snapshots_omitted=drop_lifecycle, available=True, actors=actor_page,
            intermediate_commits_without_bytes=sum(row['status'] != 'verified' and row['working_state_sha256'] not in covered for row in statuses),
            commits=dict(total=commit_page['total'], shown=sum(row['included'] for row in statuses),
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


def _append(items, board, source, *, actor=None, actor_index=None, sealed_at=None, commit=None, wall_time=None):
    if board is None:
        return
    item = dict(source=source, actor=actor, actor_index=actor_index, sealed_at=sealed_at, commit=commit, wall_time=wall_time,
        **{key: board[key] for key in ('schema', 'version', 'cut_count', 'situation', 'tombstones', 'working_state_sha256')},
        nodes=[_node(node) for node in board['nodes'] if node['terminal_cut'] is None])
    prior = next((index for index in reversed(range(len(items)))
                  if items[index]['working_state_sha256'] != item['working_state_sha256']), None)
    item['diff_from_previous'] = None if prior is None else dict(_diff(items[prior], item), from_index=prior)
    items.append(item)
