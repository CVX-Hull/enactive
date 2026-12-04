"""Verified lifecycle snapshots and comparisons of the recorded Strategic Board."""
from __future__ import annotations

import stat

from harness.evaluation.core.sources import BOARD_MANIFEST_SCHEMAS, MANIFEST_SCHEMA, archive_sessions
from harness.trace.projection import valid_context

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


COMMIT_SNAPSHOT_LIMIT = 24  # 24 * ~40 KiB projected Board stays far below the gateway's 4 MiB body cap
COMMIT_STATUS_LIMIT = 400


def _intermediate_files(run_dir, directory):
    """Names present in an actor's commit directory, symlinks included so they read as rejected, not absent."""
    try:
        return {name for name, status in rooted_entries(run_dir, 'actors', directory, 'working-state-commits')
                if stat.S_ISREG(status.st_mode) or stat.S_ISLNK(status.st_mode)}
    except OSError:
        return set()


def snapshots(info):
    result = dict(available=False, snapshots=[], intermediate_commits_without_bytes=None,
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

    items = result['snapshots']

    def append(board, source, *, actor=None, actor_index=None, sealed_at=None, commit=None, wall_time=None):
        if board is None:
            return
        item = dict(source=source, actor=actor, actor_index=actor_index, sealed_at=sealed_at, commit=commit, wall_time=wall_time,
            **{key: board[key] for key in ('schema', 'version', 'cut_count', 'situation', 'tombstones', 'working_state_sha256')},
            nodes=[_node(node) for node in board['nodes'] if node['terminal_cut'] is None])
        prior = next((index for index in reversed(range(len(items)))
                      if items[index]['working_state_sha256'] != item['working_state_sha256']), None)
        item['diff_from_previous'] = None if prior is None else dict(_diff(items[prior], item), from_index=prior)
        items.append(item)

    append(working_state_input(run_dir, (), manifest.get('files')), 'opening')
    host = read(info)
    if host is not None:
        terminals = {mark.actor: mark for mark in host.working_state_events
                     if mark.fields['event'] in ('handoff', 'player-finish')}
        _, provenance = _document(read_rooted(run_dir, 'working-state-provenance.json', maximum=4096))
        commit_marks = {}
        for mark in host.working_state_events:
            if mark.fields['event'] == 'working-state-commit' and mark.fields['cause'] in ('cut', 'reflection'):
                commit_marks.setdefault(mark.actor, []).append(mark)
        total = sum(map(len, commit_marks.values()))
        shown_from = max(0, total - COMMIT_SNAPSHOT_LIMIT)  # the newest commits keep their bodies
        order = {id(mark): n for n, mark in enumerate(sorted(
            (mark for marks in commit_marks.values() for mark in marks), key=lambda m: (m.wall is None, m.wall or 0, m.actor_index, m.line)))}
        statuses, verified = [], set()
        for directory, actor in host.directories.items():
            if not directory.isascii() or not directory.isdecimal() or len(directory) != 3:
                continue
            index = int(directory)
            append(actor_board_input(run_dir, directory, actor, info.session, MANIFEST_SCHEMA),
                   'actor-opening', actor=actor, actor_index=index)
            present = _intermediate_files(run_dir, directory)
            for mark in sorted(commit_marks.get(actor, ()), key=lambda m: (m.fields['version'], m.line)):
                fields = mark.fields
                name = f"v{fields['version']}.json"
                board = None
                if name not in present:
                    status = 'absent'
                else:
                    board = bound_working_state(run_dir, ('actors', directory, 'working-state-commits', name),
                                                fields['working_state_sha256'])
                    status = 'rejected' if board is None else 'verified'
                body = status == 'verified' and order[id(mark)] >= shown_from
                if status == 'verified':
                    verified.add(fields['working_state_sha256'])
                statuses.append(dict(actor=actor, actor_index=index, version=fields['version'], cause=fields['cause'],
                    working_state_sha256=fields['working_state_sha256'], wall_time=mark.wall, status=status, included=body))
                if body:
                    append(board, 'commit', actor=actor, actor_index=index, sealed_at=fields['cause'], wall_time=mark.wall,
                           commit=dict(version=fields['version'], cause=fields['cause'], digest=fields['working_state_sha256'],
                                       verification='verified', wall_time=mark.wall))
            terminal = terminals.get(actor)
            if terminal is None:
                continue
            expected, event, wall = terminal.fields['working_state_sha256'], terminal.fields['event'], terminal.wall
            append(bound_working_state(run_dir, ('actors', directory, 'working-state-final.json'), expected),
                   'actor-final', actor=actor, actor_index=index, sealed_at=event, wall_time=wall)
            if event == 'player-finish' and actor == host.actors[-1] and provenance == dict(
                    schema='player-working-state-provenance/1', session=info.session, actor_id=actor, actor_index=index,
                    kind='finish', working_state_sha256=expected) and type(provenance['actor_index']) is int:
                append(bound_working_state(run_dir, ('working-state-final.json',), expected),
                       'admission-final', actor=actor, actor_index=index, sealed_at='player-finish', wall_time=wall)

        covered = verified | {item['working_state_sha256'] for item in items}
        result['intermediate_commits_without_bytes'] = sum(
            row['status'] != 'verified' and row['working_state_sha256'] not in covered for row in statuses)
        result['commits'] = dict(total=len(statuses), shown=sum(row['included'] for row in statuses),
            omitted=sum(row['status'] == 'verified' and not row['included'] for row in statuses),
            statuses=statuses[-COMMIT_STATUS_LIMIT:], statuses_omitted=max(0, len(statuses) - COMMIT_STATUS_LIMIT))
    return dict(result, available=True)
