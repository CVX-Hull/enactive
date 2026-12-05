"""Offline trace projection for indexed, sealed sessions."""
from pathlib import Path

from harness.trace.projection import PACKAGE_LABELS, ProjectionError, _project

from .archive import archive_sessions


def archived_manifests(*, index: Path | None = None) -> dict[str, str]:
    return {session: entry.combination.versions['manifest']
            for session, entry in archive_sessions(index=index).items()}


def project_historical(sessions, out, *, memory=None, journal=None, index=None):
    """Project indexed archives into a new output directory outside the runs."""
    manifests = archived_manifests(index=index)
    out = Path(out)
    sessions = [Path(session) for session in sessions]
    if any(out.resolve().is_relative_to(session.resolve()) for session in sessions):
        raise ProjectionError(f'{out}: historical projection output must be outside the source runs')

    def contract(session, session_id, package):
        expected = manifests.get(session_id)
        if expected is None:
            raise ProjectionError(f'{session}: historical session {session_id} is not listed')
        if not isinstance(package, dict) or package.get('schema') != expected or package.get('session') != session_id:
            raise ProjectionError(f'{session}: historical manifest must identify {session_id} with {expected}')
        fields = ('lineage', 'admission') if expected == 'campaign-run/10' else PACKAGE_LABELS
        return fields, expected in ('campaign-run/13', 'campaign-run/14', 'campaign-run/15')

    return _project(sessions, out, memory=memory, journal=journal, package_contract=contract)
