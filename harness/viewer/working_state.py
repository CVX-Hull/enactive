"""Verified lifecycle snapshots and comparisons of the recorded Strategic Board."""
from __future__ import annotations

import json
import stat

from harness.evaluation.core.sources import BOARD_MANIFEST_SCHEMAS, MANIFEST_SCHEMA, archive_sessions
from harness.trace.projection import valid_context

from .catalog import API, public
from .curator import read_rooted, rooted_entries
from .telemetry import _document, actor_board_input, bound_working_state, read, working_state_input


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


COMMIT_SNAPSHOT_LIMIT = 24
COMMIT_STATUS_LIMIT = 400
RESPONSE_BYTE_BUDGET = 3_600_000  # the serialized response, kept well below the gateway's 4 MiB cap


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


def snapshots(info):
    result = dict(available=False, snapshots=[], snapshots_omitted=0, intermediate_commits_without_bytes=None,
        commits=dict(total=0, shown=0, omitted=0, statuses=[], statuses_omitted=0))
    if info.run_dir is None:
        return result
    run_dir = info.run_dir
    _, manifest = _document(read_rooted(run_dir, 'manifest.json'))
    if (not isinstance(manifest, dict) or manifest.get('session') != info.session
            or manifest.get('schema') not in BOARD_MANIFEST_SCHEMAS
            or (manifest['schema'] != MANIFEST_SCHEMA
                and ((entry := archive_sessions().get(info.session)) is None
                     or entry.combination.versions['manifest'] != manifest['schema']))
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
    commit_marks = {}
    for mark in host.working_state_events:
        if mark.fields['event'] == 'working-state-commit' and mark.fields['cause'] in ('cut', 'reflection'):
            commit_marks.setdefault(mark.actor, []).append(mark)
    order = {id(mark): n for n, mark in enumerate(sorted(
        (mark for marks in commit_marks.values() for mark in marks), key=lambda m: (m.wall is None, m.wall or 0, m.actor_index, m.line)))}

    # Pass one: read and verify every byte source once; nothing here depends on which bodies the response keeps.
    actors, statuses, bodies, verified, lifecycle_digests = [], [], {}, set(), set()
    if opening is not None:
        lifecycle_digests.add(opening['working_state_sha256'])
    previous_wall = None
    for directory, actor in host.directories.items():
        if not directory.isascii() or not directory.isdecimal() or len(directory) != 3:
            continue
        index = int(directory)
        own_walls = [mark.wall for mark in host.working_state_events if mark.actor == actor and mark.wall is not None]
        started = host.actor_started.get(actor)
        begun = (previous_wall if previous_wall is not None else started if started is not None
                 else min(own_walls) if own_walls else None) if actors else None
        actor_open = actor_board_input(run_dir, directory, actor, info.session, manifest['schema'])
        if actor_open is not None:
            lifecycle_digests.add(actor_open['working_state_sha256'])
        entry = dict(actor=actor, index=index, begun=begun, opening=actor_open, commits=[], final=None)
        present = _intermediate_files(run_dir, directory)
        # Collapse identical (version, digest) repeats; conflicting digests for the same version are each checked against the
        # file so a bad mark cannot hide a matching verified commit and the conflict stays visible in `commits.statuses`.
        seen = set()
        for mark in sorted(commit_marks.get(actor, ()), key=lambda m: (m.fields['version'], m.line)):
            fields = mark.fields
            pair = (fields['version'], fields['working_state_sha256'])
            if pair in seen:
                continue
            seen.add(pair)
            name = f"v{fields['version']}.json"
            board = None
            if present is None:
                status = 'rejected'
            elif name not in present:
                status = 'absent'
            else:
                board = bound_working_state(run_dir, ('actors', directory, 'working-state-commits', name), fields['working_state_sha256'])
                status = 'verified' if board is not None and board['version'] == fields['version'] else 'rejected'
                board = board if status == 'verified' else None
            if status == 'verified':
                verified.add(fields['working_state_sha256'])
            row = dict(actor=actor, actor_index=index, version=fields['version'], cause=fields['cause'],
                working_state_sha256=fields['working_state_sha256'], wall_time=mark.wall, status=status, included=False)
            statuses.append(row)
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
            previous_wall = terminal.wall
        else:
            previous_wall = None
        actors.append(entry)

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
        return dict(result, snapshots=items, snapshots_omitted=drop_lifecycle, available=True,
            intermediate_commits_without_bytes=sum(row['status'] != 'verified' and row['working_state_sha256'] not in covered for row in statuses),
            commits=dict(total=len(statuses), shown=sum(row['included'] for row in statuses),
                omitted=sum(row['status'] == 'verified' and not row['included'] for row in statuses),
                statuses=statuses[-COMMIT_STATUS_LIMIT:], statuses_omitted=max(0, len(statuses) - COMMIT_STATUS_LIMIT)))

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
