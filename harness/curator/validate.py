"""Validate the ordered prefix of submissions in a staged curator workspace."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from . import check, hint_resolutions


def validate(workspace: Path, submission: str | None, backing: Path | None = None) -> dict:
    if submission is not None and (Path(submission).name != submission or submission in ('', '.', '..')):
        raise ValueError('submission must be a directory name')
    if backing is None:
        configured = os.environ.get('CURATOR_KNOWLEDGE_BACKING')
        if configured is not None:
            backing = Path(configured)
        else:
            raise ValueError('knowledge backing is required')
    knowledge = backing
    context = json.loads((knowledge / 'validation-context.json').read_bytes())
    metadata = json.loads((knowledge / 'knowledge.json').read_bytes())
    if metadata['schema'] != 'curator-knowledge/7':
        raise ValueError('expected curator-knowledge/7')
    records = [json.loads(line) for line in (knowledge / 'facts.jsonl').read_text(encoding='utf-8').split('\n')
               if line.strip()]
    provenance = json.loads((knowledge / 'provenance.json').read_bytes())
    base = context['base_version']
    reserved_ids = set(context['reserved_ids'])
    reserved_state_keys = set(context.get('reserved_state_keys', ()))
    reservations = context['reserved_sessions']
    session_id = context.get('session_id', workspace.name)
    labels = context['session_labels']
    frames = context['window_frames']
    kind = context['session_kind']
    axes = set(context['declared_axes'])
    if (not check.VERSION.fullmatch(base) or kind not in check.SESSION_KINDS
            or not all(isinstance(value, dict) for value in (reservations, labels, frames))
            or set(reservations) != set(check.empty_reservations())):
        raise ValueError('invalid validation context')
    prefixes = knowledge / 'publication-prefixes'
    history = {path.stem: json.loads(path.read_bytes()) for path in prefixes.glob('v*.json')
               if check.VERSION.fullmatch(path.stem)}
    stamp = knowledge / 'coverage.json'
    base_coverage = json.loads(stamp.read_bytes()) if stamp.is_file() else None
    check.validate_snapshot(records, provenance, metadata['game'], base, history=history, coverage=base_coverage)
    if submission is None:
        result = dict(ok=True, all_passed=True, submission=None, prefix=[], diagnostics=[], scope_changes=[])
    else:
        folder = os.open(workspace / 'submissions', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            result = _prefix(folder, submission, records, provenance, metadata['game'], base,
                             reserved_ids, reserved_state_keys, reservations, session_id, labels, frames, kind, axes,
                             history, base_coverage, context.get('publication_coverage'))
        finally:
            os.close(folder)
    refusals = []
    proposals = hint_resolutions.collect(workspace / 'resolutions', refusals)
    versions = set(context['published_hint_versions'])
    for row in result['prefix']:
        if row['status'] != 'passed':
            break
        versions.add(row['candidate_version'])
    hint_resolutions.check_proposals(proposals, context['eligible_hints'], versions, refusals)
    result['resolutions'] = dict(ok=not refusals, diagnostics=[item._asdict() for item in refusals])
    return result


def _prefix(folder: int, submission: str, records: list, provenance: dict, game: str, base: str,
            reserved_ids: set, reserved_state_keys: set, reservations: dict, session_id: str,
            labels: dict, frames: dict, kind: str, axes: set, history: dict, base_coverage: dict | None, coverage: dict | None) -> dict:
    with os.scandir(folder) as entries:
        directories = sorted(entry.name for entry in entries
                             if entry.is_dir(follow_symlinks=False) or entry.is_symlink())
    prefix = []
    history[base] = records, provenance, base_coverage
    for name in directories:
        data, diagnostics, digest = check.read_submission(name, dir_fd=folder)
        candidate = None
        if not diagnostics:
            candidate, diagnostics = check.evaluate(
                data, base_records=records, base_provenance=provenance, game=game,
                base_version=base, reserved_ids=reserved_ids, reserved_sessions=reservations, session_id=session_id,
                window_frames=frames, session_kind=kind, session_labels=labels, declared_axes=axes,
                reserved_state_keys=reserved_state_keys, history=history, coverage=coverage)
        row = dict(id=name, path=f'submissions/{name}/submission.json',
                   sha256=digest, status='passed' if candidate else 'rejected',
                   base_version=base, candidate_version=candidate.version if candidate else None,
                   diagnostics=diagnostics, scope_changes=candidate.scope_changes if candidate else [])
        prefix.append(row)
        if name == submission:
            return dict(ok=candidate is not None, all_passed=all(r['status'] == 'passed' for r in prefix),
                        submission=submission, prefix=prefix, diagnostics=diagnostics, scope_changes=row['scope_changes'])
        if candidate:
            records, provenance, reservations = candidate.records, candidate.provenance, candidate.reservations
            history[candidate.version] = records, provenance, coverage
            reserved_ids.update(check.owner(record) for record in records)
            reserved_state_keys.update(check.state_keys(records))
            base = candidate.version
    raise ValueError(f'submission {submission!r} is missing')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--submission')
    parser.add_argument('--backing', type=Path)
    args = parser.parse_args()
    try:
        result = validate(args.workspace, args.submission, args.backing)
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(json.dumps(result))


if __name__ == '__main__':
    main()
