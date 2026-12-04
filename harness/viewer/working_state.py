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


def _intermediate_files(run_dir, directory):
    try:
        return {name for name, status in rooted_entries(run_dir, 'actors', directory, 'working-state-commits')
                if stat.S_ISREG(status.st_mode)}
    except OSError:
        return set()


def snapshots(info):
    result = dict(available=False, snapshots=[], intermediate_commits_without_bytes=None)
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

    def append(board, source, *, actor=None, actor_index=None, sealed_at=None):
        if board is None:
            return
        item = dict(source=source, actor=actor, actor_index=actor_index, sealed_at=sealed_at,
            **{key: board[key] for key in ('schema', 'version', 'cut_count', 'situation', 'tombstones', 'working_state_sha256')},
            nodes=[_node(node) for node in board['nodes'] if node['terminal_cut'] is None])
        prior = next((index for index in reversed(range(len(items)))
                      if items[index]['working_state_sha256'] != item['working_state_sha256']), None)
        item['diff_from_previous'] = None if prior is None else dict(_diff(items[prior], item), from_index=prior)
        items.append(item)

    append(working_state_input(run_dir, (), manifest.get('files')), 'opening')
    host = read(info)
    if host is not None:
        terminals = {mark.actor: mark.fields for mark in host.working_state_events
                     if mark.fields['event'] in ('handoff', 'player-finish')}
        _, provenance = _document(read_rooted(run_dir, 'working-state-provenance.json', maximum=4096))
        for directory, actor in host.directories.items():
            if not directory.isascii() or not directory.isdecimal() or len(directory) != 3:
                continue
            index = int(directory)
            append(actor_board_input(run_dir, directory, actor, info.session, MANIFEST_SCHEMA),
                   'actor-opening', actor=actor, actor_index=index)
            terminal = terminals.get(actor)
            if terminal is None:
                continue
            expected = terminal['working_state_sha256']
            append(bound_working_state(run_dir, ('actors', directory, 'working-state-final.json'), expected),
                   'actor-final', actor=actor, actor_index=index, sealed_at=terminal['event'])
            if terminal['event'] == 'player-finish' and actor == host.actors[-1] and provenance == dict(
                    schema='player-working-state-provenance/1', session=info.session, actor_id=actor, actor_index=index,
                    kind='finish', working_state_sha256=expected) and type(provenance['actor_index']) is int:
                append(bound_working_state(run_dir, ('working-state-final.json',), expected),
                       'admission-final', actor=actor, actor_index=index, sealed_at='player-finish')

        files = {actor: _intermediate_files(run_dir, directory) for directory, actor in host.directories.items()}
        persisted = {item['working_state_sha256'] for item in items}
        result['intermediate_commits_without_bytes'] = sum(
            mark.fields['event'] == 'working-state-commit' and mark.fields['cause'] in ('cut', 'reflection')
            and mark.fields['working_state_sha256'] not in persisted
            and f"v{mark.fields['version']}.json" not in files[mark.actor] for mark in host.working_state_events)
    return dict(result, available=True)
