"""Editorial state maintained under the repository's session lock."""

from collections import Counter
from collections.abc import Sequence
from functools import lru_cache
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import time
from typing import NamedTuple

from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match

from harness.contracts import CURATOR_HINT_RESOLUTIONS, DELAYED_OUTCOME_QUEUE, HINT_RESOLUTION
from harness.jsonio import canonical, strict_loads

from .containers import UnsafeTree, read_tree
from .gate import journal as gate_journal
from .knowledge import Repository

LEDGER = 'hint-resolutions.jsonl'
QUEUE = 'delayed-outcomes.json'
PROPOSALS = 'hint-resolutions.json'
PROPOSAL_LIMIT = 64 << 10
MAX_OPEN, MAX_HISTORY, MAX_AGE_WINDOWS = 32, 64, 10
MIRROR_ROWS = 100
PENDING = ('open', 'deferred')
SCHEMAS = Path(__file__).resolve().parents[2] / 'schemas'


@lru_cache
def _validator(name: str, definition: str | None = None) -> Draft202012Validator:
    schema = json.loads((SCHEMAS / f'{name}.schema.json').read_bytes())
    if definition is not None:
        schema = {'$defs': schema['$defs'], '$ref': f'#/$defs/{definition}'}
    return Draft202012Validator(schema)


class Refusal(NamedTuple):
    """Bounded schema diagnostic: carries no instance value, only structure."""
    kind: str
    path: str
    validator: str

    def __str__(self) -> str:
        return f'{self.kind} at {self.path} ({self.validator})'


_PATH_KEY = re.compile(r'[a-z_]{1,32}')
_KEYWORD = re.compile(r'[A-Za-z]{1,32}')


def _proposal_refusal(validator: Draft202012Validator, index: int, item: object) -> Refusal:
    """Describe the best schema failure by proposal index, schema path and keyword only."""
    error = best_match(validator.iter_errors(item))
    parts = [f'resolutions[{index}]']
    keyword = 'schema'
    if error is not None:
        keyword = error.validator if isinstance(error.validator, str) and _KEYWORD.fullmatch(error.validator) else 'schema'
        parts += [f'[{part}]' if type(part) is int else f'.{part}' if _PATH_KEY.fullmatch(str(part)) else '.?'
                  for part in error.absolute_path]
    return Refusal('invalid hint resolution proposal', ''.join(parts), keyword)


def latest_resolutions(state: Path) -> dict[str, dict]:
    """Latest editorial outcome by hint ID, ordered by append position."""
    rows = {}
    try:
        with (state / LEDGER).open('rb') as stream:
            validator = _validator('hint-resolution', 'row')
            lines = stream.readlines()
            for index, line in enumerate(lines):
                if not line.endswith(b'\n'):
                    if index == len(lines) - 1:
                        # Ignore a single trailing unterminated partial line from a crash mid-append.
                        break
                    raise ValueError('Invalid hint resolution ledger row')
                row = strict_loads(line)
                if not validator.is_valid(row):
                    raise ValueError('Invalid hint resolution ledger row')
                rows.pop(row['hint_id'], None)
                rows[row['hint_id']] = row
    except FileNotFoundError:
        pass
    return rows


def validate_queue(queue: dict) -> dict:
    if not _validator('delayed-outcome-queue').is_valid(queue):
        raise ValueError('Invalid delayed outcome queue')
    ids = [row['hint_id'] for row in queue['open'] + queue['history']]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate hint ID in delayed outcome queue')
    return queue


def read_queue(state: Path) -> dict:
    try:
        queue = strict_loads((state / QUEUE).read_bytes())
    except FileNotFoundError:
        return dict(schema=DELAYED_OUTCOME_QUEUE, max_open=MAX_OPEN, max_history=MAX_HISTORY,
                    max_age_windows=MAX_AGE_WINDOWS, open=[], history=[])
    return validate_queue(queue)


def write_queue(state: Path, queue: dict) -> None:
    validate_queue(queue)
    atomic_write(state / QUEUE, canonical(queue) + '\n')


def atomic_write(path: Path, text: str) -> None:
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(text)
            stream.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def collect(directory: Path, refused: list[str]) -> list[dict]:
    """Collect the optional proposal file and refuse a malformed envelope."""
    try:
        files = read_tree(directory, limit=PROPOSAL_LIMIT)
        if not files:
            return []
        if files.keys() != {PROPOSALS}:
            raise ValueError('expected only hint-resolutions.json')
        document = strict_loads(files[PROPOSALS])
        if (type(document) is not dict or document.keys() != {'schema', 'resolutions'}
                or document['schema'] != CURATOR_HINT_RESOLUTIONS
                or type(document['resolutions']) is not list or len(document['resolutions']) > 64):
            raise ValueError('invalid hint resolution proposal envelope')
        return document['resolutions']
    except (UnsafeTree, ValueError, RecursionError) as exc:
        refused.append(f'resolutions: {exc}')
        return []


def resolve(repo: Repository, session_id: str, hints: tuple[dict, ...], proposals: list[dict],
            prior: dict[str, dict], refused: list[str], *,
            open_questions: dict[str, dict] | None = None) -> tuple[list[dict], dict[str, dict]]:
    """Validate editorial proposals against published facts and synthesize open rows."""
    current = {hint['hint_id']: hint for hint in hints}
    queued = open_questions or {}
    known = current.keys() | {hint_id for hint_id, row in prior.items() if row['outcome'] in PENDING} | queued.keys()
    duplicates = Counter(item['hint_id'] for item in proposals if type(item) is dict
                         and type(item.get('hint_id')) is str)
    accepted = {}
    cited_facts = {}
    facts_by_version = {}
    published_versions = None
    stamp = dict(schema=HINT_RESOLUTION, session_id=session_id, recorded_wall=time.time())
    validator = _validator('hint-resolution', 'proposal')
    for index, item in enumerate(proposals):
        if not validator.is_valid(item):
            refused.append(f'resolutions: {_proposal_refusal(validator, index, item)}')
            continue
        hint_id = item['hint_id']
        outcome, version, ids = item['outcome'], item['publication_version'], item['fact_ids']
        try:
            if duplicates[hint_id] != 1:
                raise ValueError('duplicate hint ID')
            if hint_id not in known:
                raise ValueError('hint was neither answered in the window nor pending in the ledger')
            expected_about = (current[hint_id]['about'] if hint_id in current
                              else queued[hint_id]['about'] if hint_id in queued
                              else prior[hint_id]['about'])
            if item['about'] != expected_about:
                raise ValueError('about must match the player hint')
            if outcome == 'incorporated':
                if published_versions is None:
                    published_versions = {row['version'] for row in gate_journal(repo) if row['status'] == 'published'}
                if version not in published_versions:
                    raise ValueError('publication did not pass the gate')
            elif outcome == 'duplicate' and ids:
                version = repo.published()
            if ids:
                if version not in facts_by_version:
                    facts_by_version[version] = {row['id']: row for row in repo.facts(version)}
                facts = facts_by_version[version]
                if set(ids) - facts.keys():
                    raise ValueError('one or more fact IDs are absent from the publication')
                if outcome == 'incorporated':
                    cited_facts[hint_id] = {fact_id: facts[fact_id] for fact_id in ids}
            accepted[hint_id] = dict(item, **stamp)
        except ValueError as exc:
            refused.append(f'resolutions: {hint_id!r}: {exc}')
    for hint_id, hint in current.items():
        if hint_id not in accepted and hint_id not in prior:
            accepted[hint_id] = dict(stamp, hint_id=hint_id, about=hint['about'],
                                     outcome='open', publication_version=None, fact_ids=[])
    return list(accepted.values()), cited_facts


def append(state: Path, rows: list[dict]) -> None:
    if rows:
        with (state / LEDGER).open('a', encoding='utf-8') as stream:
            stream.write(''.join(canonical(row) + '\n' for row in rows))
            stream.flush()
            os.fsync(stream.fileno())


def _question(hint: dict, world: str | None, session_id: str) -> dict | None:
    text = ' '.join(hint['text'].split())
    text = ''.join(char for char in text if char.isprintable())
    text = text.encode('utf-8')[:256].decode('utf-8', errors='ignore').strip()
    if not text:
        return None
    return dict(question_id=hint['hint_id'], hint_id=hint['hint_id'], world=world,
                about=hint['about'], question_text=text, source_ids=hint['source_ids'],
                seeded_session=session_id, windows_elapsed=0, status='open',
                resolved_session=None, resolved_by_fact_id=None, resolved_in_version=None, resolved_citations=[])


def advance(queue: dict, session_id: str, session_kind: str, hints: Sequence[dict], worlds: dict[str, str | None],
            prior: dict[str, dict], resolutions: list[dict], facts: dict[str, dict], window_frames: set[str], *,
            active_world: str | None = None, age: bool = True) -> tuple[dict, dict]:
    """Advance only questions sourced from answered player calls."""
    opened, history = queue['open'], queue['history']
    terminal_prior = {hint_id for hint_id, row in prior.items() if row['outcome'] not in PENDING}
    seen = {row['hint_id'] for row in opened + history} | terminal_prior
    seeded = []
    for hint in hints:
        hint_id = hint['hint_id']
        if hint['kind'] == 'question' and hint_id not in seen:
            item = _question(hint, worlds.get(hint_id), session_id)
            if item is not None:
                seeded.append(item)
                seen.add(hint_id)
    by_hint = {row['hint_id']: row for row in resolutions}
    pending, completed = [], []
    verified_world = active_world if isinstance(active_world, str) and active_world else None
    for row in opened + seeded:
        hint_id = row['hint_id']
        resolution = by_hint.get(hint_id, {})
        outcome = resolution.get('outcome')
        if outcome in ('unsupported', 'duplicate'):
            completed.append(dict(row, status='dismissed', resolved_session=session_id))
            continue
        if session_kind == 'admission':
            if verified_world is not None and row['world'] == verified_world:
                cited = [(fid, sorted(window_frames.intersection(fact['citations'])))
                         for fid, fact in facts.get(hint_id, {}).items()]
                match = next(((fid, frames) for fid, frames in cited if frames), None)
                if match is not None:
                    fact_id, citations = match
                    completed.append(dict(row, status='resolved', resolved_session=session_id,
                                          resolved_by_fact_id=fact_id, resolved_in_version=resolution['publication_version'],
                                          resolved_citations=citations))
                    continue
            if age and row['seeded_session'] != session_id:
                row = dict(row, windows_elapsed=row['windows_elapsed'] + 1)
                if row['windows_elapsed'] >= MAX_AGE_WINDOWS:
                    completed.append(dict(row, status='expired', resolved_session=session_id))
                    continue
        pending.append(row)
    overflow = max(0, len(pending) - MAX_OPEN)
    completed.extend(dict(row, status='expired', resolved_session=session_id) for row in pending[:overflow])
    history = (history + completed)[-MAX_HISTORY:]
    queue = dict(queue, open=pending[overflow:], history=history)
    counts = Counter(row['status'] for row in history)
    summary = dict(open_count=len(queue['open']), resolved_count=counts['resolved'],
                   dismissed_count=counts['dismissed'], expired_count=counts['expired'],
                   seeded_in_session=len(seeded), resolved_in_session=sum(row['status'] == 'resolved' for row in completed))
    return queue, summary
