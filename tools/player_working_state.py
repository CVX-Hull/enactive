"""Validate and serialize the player host's working state continuation."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from harness.contracts import PLAYER_WORKING_STATE as SCHEMA
MAX_BYTES = 16_384
SITUATION_MAX_BYTES = 1200
_SCHEMA = json.loads((Path(__file__).resolve().parents[1] / 'schemas/player-working-state.schema.json').read_bytes())
_DEFS = _SCHEMA['$defs']
_VALIDATOR = Draft202012Validator(_SCHEMA)


def empty_working_state() -> dict:
    return dict(schema=SCHEMA, cut_count=0, active_unchanged_cuts=0, revision=0, next_id=1, aim=None, situation='',
                items=[], recent_closed=[])


def _ordered(value, schema):
    if '$ref' in schema:
        return _ordered(value, _DEFS[schema['$ref'].rsplit('/', 1)[1]])
    if 'oneOf' in schema:
        for option in schema['oneOf']:
            if _VALIDATOR.evolve(schema={**option, '$defs': _DEFS}).is_valid(value):
                return _ordered(value, option)
        raise ValueError('invalid-working-state')
    if 'properties' in schema:
        return {key: _ordered(value[key], rule) for key, rule in schema['properties'].items() if key in value}
    if 'items' in schema:
        return [_ordered(item, schema['items']) for item in value]
    return int(value) if schema.get('type') == 'integer' else value


def _ordinal(identity):
    suffix = identity[1:]
    return int(suffix) if len(suffix) <= 16 else 1 << 53


def _byte_length(text):
    try:
        return len(text.encode('utf-8'))
    except UnicodeEncodeError as exc:
        raise ValueError('invalid-working-state') from exc


def _bounded_text(text):
    return bool(text.strip()) and _byte_length(text) <= 160


def _semantics(state):
    items, recent = state['items'], state['recent_closed']
    active = sum(item['status'] == 'active' for item in items)
    unchanged = state['active_unchanged_cuts']
    ids = [row['id'] for row in (*items, *recent)]
    if (len(ids) != len(set(ids)) or any(_ordinal(identity) >= state['next_id'] for identity in ids)
            or state['cut_count'] > state['revision'] or _byte_length(state['situation']) > SITUATION_MAX_BYTES
            or state['aim'] is not None and _byte_length(state['aim']) > 320
            or unchanged > state['cut_count'] or not active and unchanged != 0
            or any(older['cut_age'] < newer['cut_age'] for newer, older in zip(recent, recent[1:]))
            or active > 1
            or any(not _bounded_text(row['text']) for row in (*items, *recent))):
        raise ValueError('invalid-working-state')
    for item in items:
        ready, anchor = item['ready_when'], item['parked_at_cut']
        if any(text is not None and not _bounded_text(text) for text in (ready, item.get('abandon_when'))):
            raise ValueError('invalid-working-state')
        if item['status'] == 'parked':
            if ready is None or type(anchor) is not int or not 0 <= anchor <= state['cut_count']:
                raise ValueError('invalid-working-state')
        elif anchor is not None:
            raise ValueError('invalid-working-state')
        refs = item['refs']
        if len({(ref['kind'], ref['id']) for ref in refs}) != len(refs):
            raise ValueError('invalid-working-state')
        for ref in refs:
            if 'stamp' in ref:
                readings = ref['stamp']['readings']
                if len({reading['id'] for reading in readings}) != len(readings):
                    raise ValueError('invalid-working-state')


def _compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def validate_working_state(value: object) -> dict:
    if not _VALIDATOR.is_valid(value):
        raise ValueError('invalid-working-state')
    state = _ordered(value, _DEFS['state'])
    _semantics(state)
    state['items'].sort(key=lambda item: _ordinal(item['id']))
    for item in state['items']:
        item['refs'].sort(key=lambda ref: (ref['kind'], ref['id']))
        for ref in item['refs']:
            if 'stamp' in ref:
                ref['stamp']['readings'].sort(key=lambda reading: reading['id'])
    if len(_compact(state)) > MAX_BYTES:
        raise ValueError('working-state-capacity')
    return state


def serialize_working_state(value: object) -> bytes:
    return _compact(validate_working_state(value))


def parse_working_state(raw: bytes) -> dict:
    if len(raw) > MAX_BYTES + 1:
        raise ValueError('working-state-capacity')
    state = validate_working_state(json.loads(raw.decode('utf-8')))
    canonical = _compact(state)
    if raw not in (canonical, canonical + b'\n'):
        raise ValueError('invalid-working-state')
    return state


def working_state_sha256(value: object) -> str:
    return sha256(serialize_working_state(value)).hexdigest()


def classify_source_pins(ids, *, session=None, issued=(), indexed=(), available=None, knowledge=None):
    """Return retained pins, current provenance, and the PNG-backed retrieval subset."""
    retained, indexed, issued = set(ids), set(indexed), set(issued)
    available = indexed if available is None else set(available)
    cited = {
        source for row in (knowledge or {}).get('facts', [])
        if 'world' in row['scope'] and row['branch_relation'] in ('same', 'inherited') and not row['unverified_branch']
        for source in row['citation_source_ids']
    }
    provenance = set()
    for identity in retained:
        if identity.startswith(f'{session}-'):
            eligible = identity in issued or identity in indexed
        else:
            eligible = identity in indexed and identity in cited
        if eligible:
            provenance.add(identity)
    return {'retained': retained, 'provenance': provenance, 'retrievable': provenance & available}


COMMIT_FIELDS = frozenset({
    'session', 'actor', 'ordinal', 'parent_sha256', 'cause', 'request_id', 'tool_call_id', 'state_sha256', 'state',
})
MAX_COMMIT_BYTES = MAX_BYTES + 4096


def read_board_commit(path, *, session, tip, parent=None, event=None):
    """Verify a fsynced working-state record against its pointer and, when supplied, a host event."""
    import os
    import stat

    from harness.jsonio import strict_loads
    from harness.watch_terminal import actor_id_ordinal, is_hex64

    if not isinstance(tip, dict) or set(tip) != {'ordinal', 'commit_sha256', 'state_sha256'}:
        raise ValueError('Invalid working-state tip fields')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('working-state commit is not a regular file')
        raw = stream.read(MAX_COMMIT_BYTES + 1)
    if len(raw) > MAX_COMMIT_BYTES or sha256(raw).hexdigest() != tip['commit_sha256']:
        raise ValueError('working-state commit differs from its pointer')
    record = strict_loads(raw)
    if not _VALIDATOR.evolve(schema={**_DEFS['commit'], '$defs': _DEFS}).is_valid(record):
        raise ValueError('Invalid working-state commit')
    if (not isinstance(record, dict) or set(record) != COMMIT_FIELDS or record['session'] != session
            or type(record['ordinal']) is not int or record['ordinal'] != tip['ordinal']
            or record['state_sha256'] != tip['state_sha256']
            or record['parent_sha256'] is not None and not is_hex64(record['parent_sha256'])):
        raise ValueError('Invalid working-state commit binding')
    actor_id_ordinal(record['actor'])
    if event is not None and (record['parent_sha256'] != parent
            or any(record[key] != event.get(key) for key in ('cause', 'request_id', 'tool_call_id'))
            or record['actor'] != event.get('actor_id')):
        raise ValueError('working-state commit differs from the host event or its parent')
    state = validate_working_state(record['state'])
    if state['revision'] != tip['ordinal'] or sha256(_compact(state)).hexdigest() != tip['state_sha256']:
        raise ValueError('working-state commit state differs from its pointer')
    return state
