"""Offline trace projection for indexed, sealed sessions."""
import json
from pathlib import Path

from harness.trace.projection import HANDOFF_FIELDS, PACKAGE_LABELS, ProjectionError, _arguments, _pick, _project

from . import memory_reader
from .archive import archive_sessions


def archived_manifests(*, index: Path | None = None) -> dict[str, str]:
    return {session: entry.combination.versions['manifest']
            for session, entry in archive_sessions(index=index).items()}


def project_historical(sessions, out, *, memory=None, journal=None, index=None):
    """Project indexed archives into a new output directory outside the runs."""
    if memory is not None and journal is not None:
        raise ProjectionError('select either historical memory or current journal')
    entries = archive_sessions(index=index)
    out = Path(out)
    sessions = [Path(session) for session in sessions]
    if any(out.resolve().is_relative_to(session.resolve()) for session in sessions):
        raise ProjectionError(f'{out}: historical projection output must be outside the source runs')

    def contract(session, session_id, package):
        entry = entries.get(session_id)
        if entry is None:
            raise ProjectionError(f'{session}: historical session {session_id} is not listed')
        versions = entry.combination.versions
        expected = versions['manifest']
        if not isinstance(package, dict) or package.get('schema') != expected or package.get('session') != session_id:
            raise ProjectionError(f'{session}: historical manifest must identify {session_id} with {expected}')
        fields = ('lineage', 'admission') if expected == 'campaign-run/10' else PACKAGE_LABELS
        host = versions['host'], versions['host_telemetry']
        return (fields, entry.combination.inputs is not None, host,
                _arguments if host[0] == 'player-host/14' else _archived_arguments,
                (*HANDOFF_FIELDS, 'summary'))

    def write_memory(target):
        try:
            store = memory_reader.read(memory)
        except memory_reader.StoreError as exc:
            raise ProjectionError(str(exc)) from exc
        path = target/'memory.json'
        path.write_text(json.dumps(store, sort_keys=True, ensure_ascii=False, indent=1))
        return (path,)

    return _project(sessions, out, journal=journal, package_contract=contract,
                    write_artifacts=write_memory if memory is not None else None)


_ARCHIVED_TOOL_FIELDS = {
    'player_handoff': ('ids', 'summary'),
    'player_memory_append': ('record',),
    'player_memory_read': ('record_id',),
    'player_memory_query': ('kind', 'limit', 'include_superseded'),
    'player_memory_context': ('ids', 'max_bytes'),
    'player_program_read': ('program_id',),
    'player_program_run': ('program_id', 'initial_state', 'interpretation', 'selection', 'max_steps', 'max_seconds'),
    'player_program_save': ('program',),
}


def _archived_arguments(tool, arguments):
    if not isinstance(arguments, dict) or tool not in _ARCHIVED_TOOL_FIELDS:
        return _arguments(tool, arguments)
    kept = _pick(arguments, (*_ARCHIVED_TOOL_FIELDS[tool], 'intent', 'cites'))
    if isinstance(kept.get('record'), dict):
        kept['record'] = _pick(kept['record'], ('kind', 'text', 'data', 'sources', 'supports', 'supersedes',
                                             'applicability', 'program_id'))
    if isinstance(kept.get('program'), dict):
        kept['program'] = _pick(kept['program'], ('code', 'reason', 'parent_id', 'record_ids', 'source_ids'))
    return kept
