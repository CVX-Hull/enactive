"""Validate and serialize the player host's Strategic Board continuation."""
from __future__ import annotations

from collections import defaultdict, deque
from hashlib import sha256
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from harness.contracts import PLAYER_WORKING_STATE as SCHEMA
MAX_BYTES = 32_768
AUTHORED_BYTES = 32_000
TERMINAL = ('done', 'dropped')
_SCHEMA = json.loads((Path(__file__).resolve().parents[1] / 'schemas/player-working-state.schema.json').read_bytes())
_DEFS = _SCHEMA['$defs']
_VALIDATOR = Draft202012Validator(_SCHEMA)


def empty_working_state() -> dict:
    return dict(schema=SCHEMA, cut_count=0, version=0, next_id=1, situation='', situation_rev=0, nodes=[], tombstones=[])


def _ordered(value, schema):
    if '$ref' in schema:
        return _ordered(value, _DEFS[schema['$ref'].rsplit('/', 1)[1]])
    if 'oneOf' in schema:
        for option in schema['oneOf']:
            if _VALIDATOR.evolve(schema={**option, '$defs': _DEFS}).is_valid(value):
                return _ordered(value, option)
        raise ValueError('invalid-board')
    if 'properties' in schema:
        return {key: _ordered(value[key], rule) for key, rule in schema['properties'].items() if key in value}
    if 'items' in schema:
        return [_ordered(item, schema['items']) for item in value]
    return int(value) if schema.get('type') == 'integer' else value


def _ordinal(identity):
    suffix = identity[1:]
    return int(suffix) if len(suffix) <= 16 else 1 << 53


def _topology(nodes):
    following, incoming = defaultdict(list), {(identity, end): 0 for identity in nodes for end in (False, True)}
    children = defaultdict(list)

    def connect(source, target):
        if source not in incoming or target not in incoming:
            raise ValueError('invalid-board')
        following[source].append(target)
        incoming[target] += 1

    for identity, node in nodes.items():
        connect((identity, False), (identity, True))
        if (parent := node['parent']) is not None:
            children[parent].append(identity)
            connect((parent, False), (identity, False))
            connect((identity, True), (parent, True))
        for previous in node['after']:
            connect((previous, True), (identity, False))
    queue = deque(key for key, degree in incoming.items() if degree == 0)
    order = []
    while queue:
        vertex = queue.popleft()
        order.append(vertex)
        for target in following[vertex]:
            incoming[target] -= 1
            if incoming[target] == 0:
                queue.append(target)
    if len(order) != len(incoming):
        raise ValueError('board-cycle')
    return children, order


def _semantics(state):
    def allocated(identity):
        return _ordinal(identity) < state['next_id']

    nodes = {node['id']: node for node in state['nodes']}
    if (len(nodes) != len(state['nodes']) or len(state['situation'].encode()) > 2048
            or state['cut_count'] > state['version'] or state['situation_rev'] > state['version']):
        raise ValueError('invalid-board')
    children, order = _topology(nodes)
    depth, status = {}, {}
    for identity, completed in order:
        node = nodes[identity]
        if completed:
            credits = [status[child] for child in children[identity]] + [edge['status'] for edge in node['retained_children']]
            done = all(credit == 'done' for credit in credits) if node['join'] == 'and' else 'done' in credits
            status[identity] = node['status'] or ('done' if done else 'open')
            if status[identity] in TERMINAL:
                if node['terminal_cut'] is None or node['terminal_cut'] > state['cut_count']:
                    raise ValueError('invalid-board')
            elif node['terminal_cut'] is not None:
                raise ValueError('invalid-board')
            if node['status'] == 'dropped' and any(status[child] not in TERMINAL for child in children[identity]):
                raise ValueError('invalid-board')
            continue
        depth[identity] = depth.get(node['parent'], 0) + 1
        branch, blocker = node['join'] is not None, node['blocker']
        child_count = len(children[identity]) + len(node['retained_children'])
        if (not allocated(identity) or depth[identity] > 3 or not node['title'].strip()
                or (node['group'] is not None and (node['parent'] is not None or not node['group'].strip()))
                or (node['status'] not in (None, 'dropped') if branch else node['status'] is None)
                or branch != bool(child_count) or child_count > 24
                or len(node['after']) + len(node['retained_after']) > 8
                or (node['status'] == 'blocked' and blocker is None)
                or (blocker is not None and (branch or node['status'] in TERMINAL or not all(s.strip() for s in blocker.values())))):
            raise ValueError('invalid-board')
        for edges in (node['retained_after'], node['retained_children']):
            ids = {edge['id'] for edge in edges}
            if len(ids) != len(edges) or any(not allocated(key) or key in nodes for key in ids):
                raise ValueError('invalid-board')
        refs = node['refs']
        if len({(ref['kind'], ref['id']) for ref in refs}) != len(refs):
            raise ValueError('invalid-board')
        for ref in refs:
            if 'stamp' in ref:
                readings = ref['stamp']['readings']
                if len({reading['id'] for reading in readings}) != len(readings):
                    raise ValueError('invalid-board')
    tombstones = state['tombstones']
    if sum(s not in TERMINAL for s in status.values()) > 24 or len({row['id'] for row in tombstones}) != len(tombstones):
        raise ValueError('invalid-board')
    for row in tombstones:
        identity = row['id']
        node = nodes.get(identity)
        if (not allocated(identity) or row['terminal_cut'] > state['cut_count'] or not row['title'].strip()
                or (node is not None and (row['status'] != status[identity]
                    or any(row[key] != node[key] for key in ('title', 'rev', 'terminal_cut'))))):
            raise ValueError('invalid-board')


def _compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def validate_working_state(value: object) -> dict:
    if not _VALIDATOR.is_valid(value):
        raise ValueError('invalid-board')
    state = _ordered(value, _DEFS['state'])
    state['nodes'].sort(key=lambda node: _ordinal(node['id']))
    state['tombstones'].sort(key=lambda row: (-row['terminal_cut'], _ordinal(row['id'])))
    for node in state['nodes']:
        node['after'].sort(key=_ordinal)
        for field in ('retained_after', 'retained_children'):
            node[field].sort(key=lambda row: _ordinal(row['id']))
        node['refs'].sort(key=lambda ref: (ref['kind'], ref['id']))
        for ref in node['refs']:
            if 'stamp' in ref:
                ref['stamp']['readings'].sort(key=lambda reading: reading['id'])
    _semantics(state)
    if len(_compact(state)) > MAX_BYTES:
        raise ValueError('board-capacity')
    return state


def serialize_working_state(value: object) -> bytes:
    return _compact(validate_working_state(value))


def parse_working_state(raw: bytes) -> dict:
    if len(raw) > MAX_BYTES + 1:
        raise ValueError('board-capacity')
    state = validate_working_state(json.loads(raw.decode('utf-8')))
    canonical = _compact(state)
    if raw not in (canonical, canonical + b'\n'):
        raise ValueError('invalid-board')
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
    """Verify a fsynced Board record against its pointer and, when supplied, a host event."""
    import os
    import stat

    from harness.jsonio import strict_loads
    from harness.watch_terminal import actor_id_ordinal, is_hex64

    if not isinstance(tip, dict) or set(tip) != {'ordinal', 'commit_sha256', 'state_sha256'}:
        raise ValueError('Invalid Board tip fields')
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('Board commit is not a regular file')
        raw = stream.read(MAX_COMMIT_BYTES + 1)
    if len(raw) > MAX_COMMIT_BYTES or sha256(raw).hexdigest() != tip['commit_sha256']:
        raise ValueError('Board commit differs from its pointer')
    record = strict_loads(raw)
    if (not isinstance(record, dict) or set(record) != COMMIT_FIELDS or record['session'] != session
            or type(record['ordinal']) is not int or record['ordinal'] != tip['ordinal']
            or record['state_sha256'] != tip['state_sha256']
            or record['parent_sha256'] is not None and not is_hex64(record['parent_sha256'])):
        raise ValueError('Invalid Board commit binding')
    actor_id_ordinal(record['actor'])
    if event is not None and (record['parent_sha256'] != parent
            or any(record[key] != event.get(key) for key in ('cause', 'request_id', 'tool_call_id'))
            or record['actor'] != event.get('actor_id')):
        raise ValueError('Board commit differs from the host event or its parent')
    state = validate_working_state(record['state'])
    if state['version'] != tip['ordinal'] or sha256(_compact(state)).hexdigest() != tip['state_sha256']:
        raise ValueError('Board commit state differs from its pointer')
    return state
