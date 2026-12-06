"""Indexed state and writes for the incremental evaluator."""
from __future__ import annotations

import math
import struct

from .records import EventRow, RecordWriter, dumps, loads


class LiveRows:
    def __init__(self, writer: RecordWriter):
        self.writer = writer
        self.db = writer.connection
        self._state = {}
        self._saved = {}
        self._samples = {}
        self._dirty_samples = set()
        self._events = {}

    def get(self, domain, key, default=None):
        identity = domain, key
        if identity not in self._state:
            row = self.db.execute('SELECT value FROM live_state WHERE domain=? AND key=?', identity).fetchone()
            self._saved[identity] = row[0] if row else None
            self._state[identity] = loads(row[0]) if row else default
        return self._state[identity]

    def put(self, domain, key, state):
        self.get(domain, key)
        self._state[domain, key] = state

    def flush(self):
        self.flush_events()
        self.db.executemany('DELETE FROM live_state WHERE domain=? AND key=?', [
            identity for identity, state in self._state.items() if state is None and self._saved[identity] is not None])
        self.db.executemany('INSERT OR REPLACE INTO live_state VALUES(?,?,?)', [
            (*identity, value) for identity, state in self._state.items()
            if state is not None and self._saved[identity] != (value := dumps(state))])
        self.db.executemany('INSERT OR REPLACE INTO live_samples VALUES(?,?,?)', [
            (*identity, dumps(self._samples[identity])) for identity in sorted(self._dirty_samples)])

    def event(self, key: str, row: EventRow | None, *, wall=None, timed=False):
        self._events[key] = row, wall, timed

    def flush_events(self):
        for key, (event, wall, timed) in self._events.items():
            if event is not None and timed:
                seq = self.step_at(wall)
                self._events[key] = EventRow(seq, seq, event.kind, event.source, event.confidence, event.payload), wall, timed
        ordered = sorted(self._events.items(), key=lambda item: item[1][0].sort_key() if item[1][0] else ())
        for key, (event, wall, timed) in ordered:
            identity = self.get('event', key)
            if event is None:
                if identity is not None:
                    self.db.execute('DELETE FROM live_event_walls WHERE event_id=?', (identity,))
                    self.db.execute('DELETE FROM events WHERE id=?', (identity,))
                    self.put('event', key, None)
                continue
            data = (event.seq_start, event.seq_end, event.kind, event.source, event.confidence, dumps(event.payload))
            if identity is None:
                identity = self.db.execute(
                    'INSERT INTO events(seq_start,seq_end,kind,source,confidence,payload) VALUES(?,?,?,?,?,?)',
                    data).lastrowid
                self.put('event', key, identity)
            else:
                self.db.execute('UPDATE events SET seq_start=?,seq_end=?,kind=?,source=?,confidence=?,payload=? '
                                'WHERE id=? AND (seq_start,seq_end,kind,source,confidence,payload) IS NOT (?,?,?,?,?,?)',
                                (*data, identity, *data))
            if timed and self._saved['event', key] is None:
                self.db.execute('INSERT OR IGNORE INTO live_event_walls VALUES(?,?)', (identity, wall))
        self._events.clear()

    def step_at(self, wall):
        if wall is not None:
            row = self.db.execute(
                'SELECT seq FROM steps WHERE wall <= ? ORDER BY wall DESC, seq DESC LIMIT 1', (wall,)).fetchone()
            if row:
                return row[0]
        order = 'seq' if wall is None else 'wall, seq'
        row = self.db.execute(f'SELECT seq FROM steps ORDER BY {order} LIMIT 1').fetchone()
        return row[0] if row else 0

    def rebind_events(self, min_wall, previous_wall):
        """Only events whose predecessor can change (plus events recorded before any step)."""
        if previous_wall is None:
            pending = self.db.execute('SELECT event_id, wall FROM live_event_walls')
        else:
            # Only the unsettled tail may move, including when a later operation's wall
            # clock steps backwards. Earlier associations were already settled.
            pending = self.db.execute('SELECT event_id, wall FROM live_event_walls WHERE wall >= ?',
                                      (max(min_wall, previous_wall),))
        for identity, wall in pending:
            seq = self.step_at(wall)
            self.db.execute('UPDATE events SET seq_start=?,seq_end=? WHERE id=? AND seq_start!=?',
                            (seq, seq, identity, seq))

    def clock(self, seq, value, abstain, version, *, amend=False):
        self.db.execute('INSERT OR REPLACE INTO readings VALUES(?,?,?,?,NULL,?)',
                        (seq, 'core.game_time', version, dumps(value) if value is not None else None, abstain))
        if value is not None or amend:
            self.db.execute('UPDATE steps SET game_time=? WHERE seq=? AND game_time IS NOT ?', (value, seq, value))

    def human_rungs(self, ladder):
        state = self.get('timeline', 'human_rungs', {})
        cursor = state.get('cursor', 0)
        expected = {rung.id for rung in ladder if rung.evidence == 'human'}
        for identity, payload in self.db.execute(
                "SELECT id,payload FROM events WHERE source='human' AND kind='milestone' AND id>? ORDER BY id", (cursor,)):
            rung = loads(payload).get('rung')
            if isinstance(rung, str) and rung in expected:
                state.setdefault('rungs', {})[rung] = True
            state['cursor'] = identity
        return state.get('rungs', {})

    def _sample_node(self, identity):
        if identity not in self._samples:
            row = self.db.execute('SELECT histogram FROM live_samples WHERE series=? AND prefix=?', identity).fetchone()
            self._samples[identity] = loads(row[0]) if row else {'values': {}}
        return self._samples[identity]

    def sample(self, series, value, amount=1):
        """An exact rank index over nonnegative IEEE doubles.

        Each leaf stores a small bucket of distinct values. A full bucket splits on its
        next byte. At most eight indexed branches lie between any sample and the root.
        """
        if value is not None:
            self._change_sample(series, b'', struct.pack('>d', float(value) + 0.0), amount)

    def _change_sample(self, series, prefix, wire, amount):
        identity = series, prefix
        node = self._sample_node(identity)
        self._dirty_samples.add(identity)
        if 'values' in node:
            values = node['values']
            key = wire.hex()
            count = values.get(key, 0) + amount
            if count:
                values[key] = count
            else:
                del values[key]
            if len(values) <= 16:
                return
            node.clear()
            node['children'] = {}
            for key, count in values.items():
                self._change_sample(series, prefix, bytes.fromhex(key), count)
            return
        digit = wire[len(prefix):len(prefix) + 1]
        key = digit.hex()
        children = node['children']
        children[key] = children.get(key, 0) + amount
        self._change_sample(series, prefix + digit, wire, amount)

    def quantile(self, series, fraction, *, median=False):
        root = self._sample_node((series, b''))
        count = sum(next(iter(root.values())).values())
        if not count:
            return None, 0

        def select(rank):
            node, prefix = root, b''
            while 'children' in node:
                for digit, size in sorted(node['children'].items()):
                    if rank <= size:
                        prefix += bytes.fromhex(digit)
                        node = self._sample_node((series, prefix))
                        break
                    rank -= size
            for wire, size in sorted(node['values'].items()):
                if rank <= size:
                    return struct.unpack('>d', bytes.fromhex(wire))[0]
                rank -= size
            raise ValueError('evaluation sample rank is out of range')

        rank = math.ceil(fraction * count)
        value = select(rank)
        if median and count % 2 == 0:
            value = (value + select(rank + 1)) / 2
        return value, count
