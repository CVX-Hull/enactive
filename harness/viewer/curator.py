"""Read-only projections of configured curator records and the viewer's bounded file reads."""
from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import json
import math
from decimal import Decimal, InvalidOperation
import os
from pathlib import Path
import re
import stat

from jsonschema import Draft202012Validator

from harness.contracts import CURATOR_COVERAGE, CURATOR_GATE, DELAYED_OUTCOME_QUEUE, HINT_RESOLUTION, hint_excerpt
from harness.evaluation.core.sources import MAX_JSON_FILE_BYTES
from harness.jsonio import strict_loads
from harness.trace.sidecar import DRAFT_BUCKETS, ManifestError, validate, validate_curator_draft
from harness.watch_terminal import MAX_SAFE_INT
from .catalog import ID_LIMIT, LIST_LIMIT, TEXT_LIMIT, ViewError, public

LABEL = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}')
VERSION = re.compile(r'v(0|[1-9][0-9]*)')
DRAFT = re.compile(r'[a-z0-9][a-z0-9-]{0,63}')
SESSION_KINDS = ('admission', 'hygiene')
RESOLUTION_OUTCOMES = ('incorporated', 'unsupported', 'duplicate', 'deferred', 'open')
QUEUE_COUNTS = ('open_count', 'resolved_count', 'dismissed_count', 'expired_count')
QUEUE_SUMMARY = (*QUEUE_COUNTS, 'seeded_in_session', 'resolved_in_session')
KEYS = {'schema', 'operation', 'operation_id', 'status', 'base_version', 'restored_from',
        'version', 'submission', 'session', 'from_drafts', 'diagnostics', 'restore'}
RESTORE_KEYS = {'seq', 'wall', 'target_version'}


def restore_record(value) -> bool:
    """The gate's durable `{seq, wall, target_version}` shape, with the gate's bounds."""
    return (isinstance(value, dict) and set(value) == RESTORE_KEYS
            and type(value['seq']) is int and 1 <= value['seq'] <= MAX_SAFE_INT
            and type(value['wall']) in (int, float) and 0 < value['wall'] < math.inf
            and type(value['target_version']) is int and 0 <= value['target_version'] <= MAX_SAFE_INT)


def parse_sources(values: list[str], entry: str = 'LABEL=FILE') -> tuple[tuple[str, Path], ...]:
    sources = []
    seen = set()
    for value in values:
        label, separator, path = value.partition('=')
        if not separator or not LABEL.fullmatch(label) or not path or label in seen:
            raise ValueError(f'curator sources must be unique {entry} entries')
        seen.add(label)
        sources.append((label, Path(path)))
    return tuple(sources)


def valid(row, number: int | None) -> bool:
    """One `curator-gate/3` row at 1-based journal position `number` (None for a session's own verdicts, which hold
    no journal place and so no restore record), by exactly the gate's own rules
    (`harness.curator.gate._validate_verdict`, which the viewer may not import; a test checks the two agree): a
    restore record's `seq` is its row's position and its `target_version` is the number of `restored_from`."""
    if not isinstance(row, dict) or set(row) != KEYS or row['schema'] != CURATOR_GATE:
        return False
    op, status = row['operation'], row['status']
    text = lambda v: isinstance(v, str) and bool(v.strip())
    return not (op not in ('submission', 'restore') or status not in ('published', 'rejected', 'unchanged', 'unknown')
        or not isinstance(row['operation_id'], str) or not re.fullmatch(r'[0-9a-f]{32}', row['operation_id'])
        or not isinstance(row['diagnostics'], list) or not all(isinstance(d, str) for d in row['diagnostics'])
        or not isinstance(row['from_drafts'], list)
        or not all(isinstance(d, str) and DRAFT.fullmatch(d) for d in row['from_drafts'])
        or any(v is not None and (not isinstance(v, str) or not VERSION.fullmatch(v))
               for v in (row['base_version'], row['restored_from'], row['version']))
        or (op == 'restore' and (row['submission'] is not None or row['session'] is not None
                                 or row['from_drafts'] or row['base_version'] is None or row['restored_from'] is None))
        or (op == 'submission' and (not text(row['submission']) or not text(row['session'])
                                    or row['restored_from'] is not None))
        or (status == 'rejected' and row['version'] is not None)
        or (status in ('published', 'unchanged') and row['version'] is None)
        or (status == 'published' and row['base_version'] is None)
        or (status == 'unchanged' and op != 'restore')
        or (row['restore'] is not None and (
            op != 'restore' or status not in ('published', 'unknown') or not restore_record(row['restore'])
            or row['restore']['seq'] != number or row['restore']['target_version'] != int(row['restored_from'][1:])))
        or (op == 'restore' and status == 'published' and row['restore'] is None))


def project(row, index):
    item = {'index': index}
    omitted = {}
    path_details = 0
    for key in ('operation_id', 'operation', 'status', 'base_version', 'restored_from', 'version', 'submission', 'session'):
        value = row[key]
        if isinstance(value, str) and ('/' in value or '\\' in value):
            omitted[key] = len(value)
            path_details += 1
            value = None
        elif isinstance(value, str) and len(value) > ID_LIMIT:
            omitted[key] = len(value)
            value = None
        item[key] = value
    item['restore'] = row['restore']
    if row['from_drafts']:
        item['from_drafts'] = row['from_drafts'][:LIST_LIMIT]
        if len(row['from_drafts']) > LIST_LIMIT:
            item['from_drafts_omitted'] = len(row['from_drafts']) - LIST_LIMIT
    item['diagnostics'] = []
    item['diagnostics_omitted'] = max(0, len(row['diagnostics']) - LIST_LIMIT)
    for i, value in enumerate(row['diagnostics'][:LIST_LIMIT]):
        if '/' in value or '\\' in value:
            path_details += 1
            continue
        item['diagnostics'].append(value[:TEXT_LIMIT])
        if len(value) > TEXT_LIMIT:
            omitted[f'diagnostics.{i}'] = len(value) - TEXT_LIMIT
    if path_details:
        item['path_details_omitted'] = path_details
    if omitted:
        item['omitted_characters'] = omitted
    return item


DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
FILE = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW


def contents(fd, maximum=MAX_JSON_FILE_BYTES):
    """(status, snapshot, bytes) of one opened regular file, up to its input limit. Closes `fd`."""
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return 'unreadable', None, None
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            data = stream.read(maximum + 1)
    finally:
        os.close(fd)
    snapshot = {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
    if len(data) > maximum:
        return 'too_large', snapshot, None
    if not data:
        return 'empty', snapshot, None
    return 'available', snapshot, data


def attempt(read):
    try:
        return read()
    except FileNotFoundError:
        return 'missing', None, None
    except OSError:
        return 'unreadable', None, None


def read_file(path):
    """One file the operator named: its directories are the operator's choice, and the file is no symlink."""
    return attempt(lambda: contents(os.open(path, FILE)))


@contextmanager
def opened_directory(root, *parts):
    """Open each component from a plain directory path or an already opened directory descriptor."""
    fd = os.dup(root) if isinstance(root, int) else os.open(root, DIRECTORY)
    try:
        for name in parts:
            inner = os.open(component(name), DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = inner
        yield fd
    finally:
        os.close(fd)


def component(name):
    if not name or name in ('.', '..') or '/' in name:
        raise ValueError(f'not one path component: {name!r}')
    return name


def read_rooted(root, *parts, maximum=MAX_JSON_FILE_BYTES):
    """`read_file` for a file of a run package, with no symlink on the way from `root`."""
    def read():
        with opened_directory(root, *parts[:-1]) as directory:
            fd = os.open(component(parts[-1]), FILE, dir_fd=directory)
        return contents(fd, maximum)
    return attempt(read)



def tail_jsonl(root, *parts, maximum=64 << 10):
    """Recent complete, rooted lines, reading a fixed-size suffix from a regular file."""
    with opened_directory(root, *parts[:-1]) as directory:
        fd = os.open(component(parts[-1]), FILE, dir_fd=directory)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('Expected a regular JSONL file')
        start = max(0, info.st_size - maximum)
        data = os.pread(fd, maximum, start)
    finally:
        os.close(fd)
    lines = data.split(b'\n')
    return lines[bool(start):-1]

def rooted_status(root, *parts):
    """The `lstat` of a file of a run package, or None: missing, or behind a symlink."""
    try:
        with opened_directory(root, *parts[:-1]) as directory:
            return os.stat(component(parts[-1]), dir_fd=directory, follow_symlinks=False)
    except OSError:
        return None


def rooted_entries(root, *parts):
    """(name, `lstat`) of each entry of a run package's directory, by name. A missing directory or one behind a symlink
    is an OSError; an entry that disappears concurrently between listing and stat is skipped."""
    with opened_directory(root, *parts) as directory:
        found = []
        for name in sorted(os.listdir(directory)):
            try:
                found.append((name, os.stat(name, dir_fd=directory, follow_symlinks=False)))
            except FileNotFoundError:
                continue
        return found


def read(path):
    status, snapshot, data = read_file(path)
    if status != 'available':
        return status, snapshot, []
    if not data.endswith(b'\n'):
        return 'malformed', snapshot, []
    try:
        # The gate's own decoding (`harness.curator.gate.journal_since`): rows end at `\n` only, blank rows are
        # skipped, and each row is strict JSON, so a duplicate key is refused and U+2028 inside a string is text.
        rows = [strict_loads(line) for line in data.split(b'\n') if line.strip()]
    except (ValueError, UnicodeError, RecursionError):
        return 'malformed', snapshot, []
    if not all(valid(row, number) for number, row in enumerate(rows, 1)):
        return 'unsupported', snapshot, []
    return 'available', snapshot, [project(row, i) for i, row in enumerate(rows)]


def snapshot_source(sources, label, after, digest):
    path = next((path for name, path in sources if name == label), None)
    if path is None:
        raise ViewError(404, 'unknown_source')
    if (digest is not None and not re.fullmatch(r'[0-9a-f]{64}', digest)) or (after > 0 and digest is None):
        raise ViewError(400, 'bad_snapshot')
    return path


def check_snapshot(digest, snapshot):
    if digest is not None and (snapshot is None or digest != snapshot['sha256']):
        raise ViewError(409, 'source_changed')


def results(sources, label, after, limit, digest):
    status, snapshot, rows = read(snapshot_source(sources, label, after, digest))
    check_snapshot(digest, snapshot)
    return dict(source=label, source_status=status, snapshot=snapshot, items=rows[after:after + limit],
                total=len(rows), next=after + limit if after + limit < len(rows) else None, limit=limit)


def _safe(value: str | None) -> str | None:
    """Omit path-like or oversized strings; never expose private path fragments."""
    if value is None:
        return None
    return value if len(value) <= ID_LIMIT and '/' not in value and '\\' not in value else None


def _text_list(values: list[str]) -> dict:
    items = [_safe(v) for v in values[:LIST_LIMIT]]
    return dict(items=items, omitted=max(0, len(values) - LIST_LIMIT), values_omitted=sum(v is None for v in items))


def draft_projection(manifest, directory, draft_id):
    validate_curator_draft(manifest, bucket=directory, draft_id=draft_id)
    bucket, _ = DRAFT_BUCKETS[directory]
    life = manifest['lifecycle']
    created = manifest['inputs']['created_by_session']
    touched = life['last_touched_session']
    promoted = life.get('promoted_by_session')
    sessions = manifest['provenance']['sessions']
    untouched = life['untouched_sessions']
    max_bytes = manifest['budgets']['max_bytes']
    policy = manifest['retention']['policy']
    return dict(id=draft_id, bucket=bucket, state=life['state'], untouched_sessions=untouched,
                created_by_session=_safe(created), last_touched_session=_safe(touched),
                promoted_by_session=_safe(promoted), sessions=_text_list(sessions),
                max_bytes=max_bytes, retention_policy=_safe(policy))


def read_drafts(root, after, limit, *, select=None, digest=None):
    """Fingerprint the configured manifests in bucket and ID order and keep only the requested page."""
    sha = hashlib.sha256()
    size = total = lineage = 0
    rows = []
    failure = None
    # Scan `drafts` first and `drafts-archive` second, parsing and validating each manifest
    # immediately and retaining only compact fingerprint + selection metadata (no raw bytes, no
    # full session lists, and no unrequested row projections). Then resolve archive precedence by
    # draft ID and materialize only the requested page (`after .. after + limit`). Because archival
    # publishes `drafts-archive/<id>` before retiring `drafts/<id>`, scanning active before archive
    # guarantees a concurrent publication can never surface the same draft ID twice.
    scanned: dict[str, list[tuple[str, dict, str | None, bool]]] = {}
    for bucket in ('drafts', 'drafts-archive'):
        bucket_rows: list[tuple[str, dict, str | None, bool]] = []
        try:
            entries = rooted_entries(root, bucket)
        except FileNotFoundError:
            scanned[bucket] = bucket_rows
            continue
        for draft_id, entry in entries:
            if not (stat.S_ISDIR(entry.st_mode) or stat.S_ISLNK(entry.st_mode)):
                continue
            status, snapshot, data = read_rooted(root, bucket, draft_id, 'manifest.json')
            if status == 'missing':
                continue
            if status == 'unreadable':
                return status, None, [], 0, 0
            if status == 'too_large':
                bucket_rows.append((draft_id, snapshot, status, False))
                continue
            try:
                manifest = json.loads(data or b'')
            except (ValueError, RecursionError):
                bucket_rows.append((draft_id, snapshot, 'malformed', False))
                continue
            try:
                validate_curator_draft(manifest, bucket=bucket, draft_id=draft_id)
                if select is None:
                    selected = True
                else:
                    life = manifest['lifecycle']
                    selector = dict(
                        created_by_session=_safe(manifest['inputs']['created_by_session']),
                        last_touched_session=_safe(life['last_touched_session']),
                        promoted_by_session=_safe(life.get('promoted_by_session')),
                    )
                    selected = bool(select(selector, manifest['provenance']['sessions']))
            except (ValueError, TypeError, KeyError):
                bucket_rows.append((draft_id, snapshot, 'unsupported', False))
                continue
            bucket_rows.append((draft_id, snapshot, None, selected))
        scanned[bucket] = bucket_rows
    archived_ids = {draft_id for draft_id, _, _, _ in scanned['drafts-archive']}
    page_keys: list[tuple[str, str, dict]] = []
    for bucket in sorted(DRAFT_BUCKETS):
        for draft_id, snapshot, item_failure, selected in scanned.get(bucket, ()):
            if bucket == 'drafts' and draft_id in archived_ids:
                # Durable archive is authoritative when both active and archived copies are present.
                continue
            sha.update(json.dumps((bucket, draft_id, snapshot['sha256'], snapshot['bytes']),
                                  separators=(',', ':')).encode() + b'\n')
            size += snapshot['bytes']
            if item_failure is not None:
                failure = item_failure if item_failure == 'too_large' else (failure or item_failure)
                continue
            lineage += 1
            if not selected:
                continue
            if after <= total < after + limit:
                page_keys.append((bucket, draft_id, snapshot))
            total += 1
    snapshot = dict(sha256=sha.hexdigest(), bytes=size)
    if failure is not None:
        return failure, snapshot, [], 0, 0
    check_snapshot(digest, snapshot)
    for bucket, draft_id, expected_snap in page_keys:
        status, current_snap, data = read_rooted(root, bucket, draft_id, 'manifest.json')
        if status != 'available' or current_snap != expected_snap:
            return 'unreadable', None, [], 0, 0
        try:
            manifest = json.loads(data or b'')
            rows.append(draft_projection(manifest, bucket, draft_id))
        except (ValueError, TypeError, KeyError, RecursionError):
            return 'unreadable', None, [], 0, 0
    return 'available' if lineage else 'empty', snapshot, rows, total, lineage


def drafts(sources, label, after, limit, digest):
    path = snapshot_source(sources, label, after, digest)
    try:
        with opened_directory(path) as root:
            status, snapshot, rows, total, _ = read_drafts(root, after, limit, digest=digest)
    except FileNotFoundError:
        status, snapshot, rows, total = 'missing', None, [], 0
    except OSError:
        status, snapshot, rows, total = 'unreadable', None, [], 0
    check_snapshot(digest, snapshot)
    return dict(source=label, source_status=status, snapshot=snapshot, items=rows, total=total,
                next=after + limit if after + limit < total else None, limit=limit)


def _number(value: object) -> bool:
    return ((type(value) is int and 0 <= value <= 2**53 - 1) or
            (type(value) is float and math.isfinite(value) and value >= 0))


def _cap(value: object) -> bool:
    if not isinstance(value, str) or len(value) > 128:
        return False
    try:
        amount = Decimal(value)
    except InvalidOperation:
        return False
    return amount.is_finite() and amount >= 0


def _optional(obj: dict, key: str, predicate) -> bool:
    return key not in obj or obj[key] is None or predicate(obj[key])


@lru_cache
def _editorial_schema(name, definition=None):
    schema = json.loads((Path(__file__).resolve().parents[2] / 'schemas' / f'{name}.schema.json').read_bytes())
    if definition is not None:
        schema = {'$defs': schema['$defs'], '$ref': f'#/$defs/{definition}'}
    return Draft202012Validator(schema)


def resolution_rows(value, *, session_id=None, ledger=False):
    if not isinstance(value, list):
        raise ValueError('invalid hint resolution list')
    validator = _editorial_schema('hint-resolution', 'row')
    rows = {}
    for row in value:
        if (not isinstance(row, dict) or row.get('schema') != HINT_RESOLUTION or not validator.is_valid(row)
                or not _number(row['recorded_wall']) or not ledger and row['hint_id'] in rows
                or 'excerpt' in row and row['excerpt'] != hint_excerpt(row['excerpt'])
                or session_id is not None and row['session_id'] != session_id):
            raise ValueError('invalid hint resolution row')
        rows.pop(row['hint_id'], None)
        public_row = dict(row, hint_id=_safe(row['hint_id']), session_id=_safe(row['session_id']))
        if 'excerpt' in row:
            public_row.update(excerpt=hint_excerpt(public(row['excerpt'])), world=_safe(row['world']),
                              source_ids=[sid for sid in row['source_ids'] if _safe(sid)])
        rows[row['hint_id']] = public_row
    return list(rows.values())


def resolution_summary(rows, status):
    counts = Counter(row['outcome'] for row in rows)
    items = [row for row in rows if row['hint_id'] is not None][-LIST_LIMIT:]
    return dict(source_status=status, counts={key: counts[key] for key in RESOLUTION_OUTCOMES},
                items=items, total=len(rows), omitted=len(rows) - len(items))


def delayed_summary(value):
    if value is None:
        return None
    if (not isinstance(value, dict) or value.keys() != set(QUEUE_SUMMARY)
            or not all(type(v) is int and 0 <= v <= MAX_SAFE_INT for v in value.values())
            or value['open_count'] > 32 or sum(value[key] for key in QUEUE_COUNTS[1:]) > 64):
        raise ValueError('invalid delayed outcome summary')
    return value


def delayed_queue(value):
    if (not isinstance(value, dict) or value.get('schema') != DELAYED_OUTCOME_QUEUE
            or not _editorial_schema('delayed-outcome-queue').is_valid(value)):
        raise ValueError('invalid delayed outcome queue')
    rows = value['open'] + value['history']
    if len({row['hint_id'] for row in rows}) != len(rows):
        raise ValueError('duplicate delayed outcome questions')
    counts = Counter(row['status'] for row in rows)
    scalar_ids = ('question_id', 'hint_id', 'world', 'seeded_session', 'resolved_session')
    items = [dict(row, **{k: _safe(row[k]) for k in scalar_ids}, question_text=public(row['question_text']),
                  **{k: [sid for sid in row[k] if _safe(sid)] for k in ('source_ids', 'resolved_citations')})
             for row in rows if _safe(row['question_id']) and _safe(row['hint_id'])]
    return queue_summary('available', {key: counts[key.removesuffix('_count')] for key in QUEUE_COUNTS}, items)


def queue_summary(status, counts=None, items=()):
    counts = {key: counts[key] if counts is not None else None for key in QUEUE_COUNTS}
    total = sum(v for v in counts.values() if v is not None)
    return dict(source_status=status, **counts, items=list(items), total=total, omitted=total - len(items))


def session_projection(record: object) -> tuple[dict, dict | None, list]:
    if not isinstance(record, dict) or set(record) != {'manifest', 'verdicts', 'drafts', 'published_after', 'hint_resolutions', 'delayed_outcomes'}:
        raise ValueError('receipt shape')
    m = record['manifest']
    try:
        validate(m)
    except (ManifestError, TypeError, KeyError):
        raise ValueError('manifest') from None
    if m['kind'] != 'curator-session' or m['owner_role'] != 'curator' or m['lifecycle']['state'] not in ('sealed', 'aborted'):
        raise ValueError('manifest kind')
    inputs, pinned, budgets, life, provenance = (m[k] for k in ('inputs', 'pinned', 'budgets', 'lifecycle', 'provenance'))
    if not {'state', 'ended_wall', 'stopped', 'returncode', 'survivors', 'errors', 'refused'} <= life.keys():
        raise ValueError('incomplete close-out')
    if 'started_wall' in life:
        if (not {'session_kind', 'trace_sessions', 'window_frames', 'window', 'coverage', 'drafts'} <= inputs.keys()
                or not {'knowledge_version', 'trace_manifest_sha256', 'brief_sha256'} <= pinned.keys()
                or not {'wall_seconds', 'memory_bytes', 'disk_bytes', 'cap_usd'} <= budgets.keys()
                or (inputs['session_kind'] == 'hygiene' and 'grooming_sha256' not in pinned)):
            raise ValueError('incomplete prepared session')
    elif life['state'] != 'aborted' or any((inputs, pinned, budgets, provenance)):
        raise ValueError('incomplete preparation abort')
    resource_keys = {'seconds', 'peak_memory_bytes', 'peak_disk_bytes'}
    if (life['state'] == 'sealed' or resource_keys & provenance.keys()) and not resource_keys <= provenance.keys():
        raise ValueError('incomplete resource report')
    string = lambda v: isinstance(v, str)
    integer = lambda v: type(v) is int and v >= 0
    strings = lambda v: isinstance(v, list) and all(string(x) for x in v)
    checks = [(inputs, 'session_kind', lambda v: v in SESSION_KINDS),
              (inputs, 'trace_sessions', strings), (inputs, 'drafts', strings), (inputs, 'window_frames', integer),
              (pinned, 'knowledge_version', lambda v: string(v) and VERSION.fullmatch(v)),
              *[(pinned, k, lambda v: string(v) and re.fullmatch(r'[0-9a-f]{64}', v)) for k in ('trace_manifest_sha256', 'brief_sha256', 'grooming_sha256')],
              *[(budgets, k, _number) for k in ('wall_seconds', 'memory_bytes', 'disk_bytes')],
              (budgets, 'cap_usd', _cap),
              *[(life, k, _number) for k in ('started_wall', 'ended_wall')],
              (life, 'stopped', string), (life, 'returncode', lambda v: type(v) is int),
              (life, 'survivors', lambda v: isinstance(v, list) and all(type(x) is int for x in v)), (life, 'errors', strings), (life, 'refused', strings),
              *[(provenance, k, _number) for k in ('seconds', 'peak_memory_bytes', 'peak_disk_bytes')]]
    nullable = {(id(budgets), 'cap_usd'), (id(life), 'stopped'), (id(life), 'returncode'),
                (id(life), 'survivors')}
    if not all((key not in obj or (obj[key] is None and (id(obj), key) in nullable)
                or (obj[key] is not None and predicate(obj[key]))) for obj, key, predicate in checks):
        raise ValueError('metadata')
    window = inputs.get('window')
    if 'window' in inputs and (not isinstance(window, dict) or set(window) not in (set(), {'session', 'actor', 'first', 'last'}) or
        (window and (not all(string(window[k]) for k in ('session', 'actor'))
                     or not all(integer(window[k]) for k in ('first', 'last'))
                     or window['first'] < 1 or window['last'] < window['first']))):
        raise ValueError('window')
    coverage = inputs.get('coverage')
    if 'coverage' in inputs and (not isinstance(coverage, dict) or set(coverage) != {'schema', 'session', 'actor', 'last_step'} or coverage['schema'] != CURATOR_COVERAGE or not string(coverage['session']) or not _optional(coverage, 'actor', string) or not _optional(coverage, 'last_step', integer)):
        raise ValueError('coverage')
    verdicts = record['verdicts']
    drafts = record['drafts']
    if not isinstance(verdicts, list) or not all(valid(v, None) for v in verdicts):  # submissions: no journal place
        raise ValueError('verdicts')
    keys = ('created', 'renewed', 'aged', 'stale', 'abandoned', 'refused')
    if not isinstance(drafts, dict) or (drafts and (set(drafts) != set(keys) or not all(strings(drafts[k]) for k in keys[:-1]) or not isinstance(drafts['refused'], list) or not all(isinstance(v, dict) and set(v) == {'id', 'reason'} and all(string(v[k]) for k in ('id', 'reason')) for v in drafts['refused']))):
        raise ValueError('drafts')
    published = record['published_after']
    if published is not None and (not string(published) or not VERSION.fullmatch(published)):
        raise ValueError('published')
    def fields(obj, names):
        out = {}
        omitted = {}
        for k in names:
            if k not in obj:
                continue
            value = obj[k]
            out[k] = _safe(value) if isinstance(value, str) else value
            if isinstance(value, str) and out[k] is None:
                omitted[k] = len(value)
        if omitted:
            out['omitted_characters'] = omitted
        return out
    header = dict(**fields(dict(id=m['id'], published_after=published), ('id', 'published_after')),
                  inputs=fields(inputs, ('session_kind', 'window_frames')),
                  pinned=fields(pinned, ('knowledge_version', 'trace_manifest_sha256', 'brief_sha256', 'grooming_sha256')),
                  budgets=fields(budgets, ('wall_seconds', 'memory_bytes', 'disk_bytes', 'cap_usd')),
                  lifecycle=fields(life, ('state', 'started_wall', 'ended_wall', 'stopped', 'returncode')),
                  resources=fields(provenance, ('seconds', 'peak_memory_bytes', 'peak_disk_bytes')),
                  hint_resolutions=resolution_summary(resolution_rows(record['hint_resolutions'], session_id=m['id']),
                                                      'available'),
                  delayed_outcomes=delayed_summary(record['delayed_outcomes']))
    for k in ('trace_sessions', 'drafts'):
        if k in inputs and inputs[k] is not None: header['inputs'][k] = _text_list(inputs[k])
    for k in ('errors', 'refused'):
        if k in life and life[k] is not None: header['lifecycle'][k] = _text_list(life[k])
    if 'survivors' in life: header['lifecycle']['survivor_count'] = len(life['survivors']) if life['survivors'] is not None else None
    if window is not None: header['inputs']['window'] = fields(window, ('session', 'actor', 'first', 'last'))
    if coverage is not None: header['inputs']['coverage'] = dict(schema=CURATOR_COVERAGE, **fields(coverage, ('session', 'actor', 'last_step')))
    report = None if not drafts else {k: _text_list(drafts[k]) for k in keys[:-1]}
    if report is not None:
        report['refused'] = dict(items=[fields(v, ('id', 'reason')) for v in drafts['refused'][:LIST_LIMIT]], omitted=max(0, len(drafts['refused']) - LIST_LIMIT))
    return header, report, verdicts


def session(sources: tuple[tuple[str, Path], ...], label: str | None, after: int, limit: int,
            digest: str | None) -> dict:
    status, snapshot, data = read_file(snapshot_source(sources, label, after, digest))
    check_snapshot(digest, snapshot)
    header, report, verdicts = None, None, []
    if status == 'available':
        try:
            record = json.loads(data.decode('utf-8'))
        except (ValueError, UnicodeError, RecursionError):
            status = 'malformed'
        else:
            try: header, report, verdicts = session_projection(record)
            except (ValueError, TypeError, KeyError, RecursionError): status = 'unsupported'
    return dict(source=label, source_status=status, snapshot=snapshot, header=header, drafts=report,
                items=[project(v, i) for i, v in enumerate(verdicts[after:after + limit], after)],
                total=len(verdicts), next=after + limit if after + limit < len(verdicts) else None, limit=limit)
