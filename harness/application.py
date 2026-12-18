"""Composition of mechanical control and fallible player services."""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path
import threading
import time
from typing import Any
import uuid

from .computer.protocol import ControlError, canonical, closed
from .contracts import SOURCE_AVAILABILITY, SOURCE_RECALL_NOTE
from .computer.runtime import ComputerRuntime
from .player.contracts import PlayerError, common_arguments, hint_about, hint_kind, references
from .player.journal import Journal
from .player.knowledge import Knowledge
from .player.source_index import IMAGE_LIMIT, SOURCE_READ_SCHEMA, SourceIndex, SourceUnavailable
from .player_tools import tool_specs

READ_TOOLS = {'computer_result', 'player_source', 'player_result', 'player_knowledge_read', 'player_knowledge_query'}


class Application:
    """One serialized playing-service caller; operator Pause bypasses this lock."""
    def __init__(
        self,
        runtime: ComputerRuntime,
        journal: Journal,
        context_directory: Path,
        *,
        knowledge: Path,
        source_index: SourceIndex | None = None,
        board_source_ids: tuple[str, ...] | set[str] | list[str] = (),
    ) -> None:
        self.runtime, self.journal = runtime, journal
        self.knowledge = Knowledge(knowledge)
        self.knowledge_lock = threading.Lock()
        self.source_index = source_index
        self._disclosed_sources: set[str] = set()
        self._sync_disclosed(self.knowledge)
        # Frames the frozen Board pins are disclosed to the player as retrievable sources.
        for ref in board_source_ids:
            if isinstance(ref, str) and (self.source_index is not None and self.source_index.contains(ref)):
                self._disclosed_sources.add(ref)
        self.context_directory = context_directory
        context_directory.mkdir(mode=0o700)
        self.serial = threading.RLock()
        self.host: dict[str, Any] | None = None

    def source_availability(self, source_ids: set[str] | list[str]) -> dict[str, Any]:
        """The custody-owned `player-source-availability/1` projection of Board source pins.

        A current-session pin is indexed when the session store has its row and available while custody's
        verified read returns its retained pixels (digest checked; an integrity failure fences custody
        exactly as a source read does); an ancestor pin is indexed when the frozen source index lists it
        and available while its indexed bytes still verify. Nothing walks directories outside these two owners."""
        session = self.runtime.session
        indexed, available = [], []
        for identity in sorted(set(source_ids)):
            if not isinstance(identity, str):
                continue
            if identity.startswith(session + '-'):
                if self.runtime.store.source_status(identity)['metadata'] is None:
                    continue
                indexed.append(identity)
                try:
                    _, pixels = self.runtime.source(identity)
                except (OSError, ValueError):
                    continue
                if pixels is not None:
                    available.append(identity)
            elif self.source_index is not None and self.source_index.contains(identity):
                indexed.append(identity)
                try:
                    self.source_index.read_verified(identity)
                except (OSError, SourceUnavailable):
                    continue
                available.append(identity)
        return dict(schema=SOURCE_AVAILABILITY, session=session, indexed=indexed, available=available)

    def _sync_disclosed(self, knowledge: Knowledge) -> None:
        for fact in knowledge.value.get('facts', ()):
            for src_id in fact.get('citation_source_ids', ()):
                self._disclosed_sources.add(src_id)
            depiction = fact.get('depiction_source_id')
            if isinstance(depiction, str):
                self._disclosed_sources.add(depiction)

    def _clock_label(self, identity: str) -> str | None:
        with self.knowledge_lock:
            clocks = self.knowledge.value.get('frame_clocks', {})
            label = clocks.get(identity)
            return label if isinstance(label, str) else None

    def set_knowledge(self, knowledge: Knowledge) -> None:
        """Serve a newer delivered version to every later knowledge read; each result names its version.

        The swap has a lock of its own, held only for the assignment, so the driver that adopts a
        version never waits for a tool call in progress and a read sees one whole version."""
        with self.knowledge_lock:
            self.knowledge = knowledge
            self._sync_disclosed(knowledge)

    def status(self) -> dict[str, Any]:
        return dict(self.runtime.status(), host=copy.deepcopy(self.host), player_claims=[])

    def stop(self, reason: str = 'Operator Pause') -> dict[str, Any]:
        return self.runtime.stop(reason)

    def submission_status(self, actor_id: str, identity: str) -> str:
        if self.runtime.store.operation_exists(identity, actor_id):
            return 'uncertain'
        with self.serial:
            return 'uncertain' if self.journal.hint_exists(identity, actor_id) else 'none'

    def read_player_source(self, identity: str, actor_id: str | None = None) -> tuple[dict[str, Any], bytes | None]:
        """Resolve `identity` under uniform frozen-eligibility + live-disclosure rules (`player-source-read/3`).

        Current-session frames stay clickable (`issue_source` called); ancestor/historical frames never
        call `issue_source` (`clickable: false`) and return structured `status: "unavailable"` on failure
        without tripping live `runtime.stop`. Every available frame names the actor and operation that captured
        it (`origin`, never the reader) and carries the fixed recall label, so a recalled frame never reads as a
        new observation.
        """
        now = time.time()
        with self.serial:
            if not isinstance(identity, str) or not identity or len(identity) > 128:
                return dict(schema=SOURCE_READ_SCHEMA, status='unavailable', source_id=str(identity)[:128],
                            reason='unknown-or-out-of-scope', read_wall=now), None
            # 1. Current mechanical session runtime store (clickable).
            if self.runtime.store.has_source(identity):
                value, png = self.runtime.source(identity)
                state = value['state']
                if state == 'retained' and actor_id is not None and png is not None:
                    state = self.runtime.store.issue_source(actor_id, identity)
                if state != 'retained':
                    return dict(schema=SOURCE_READ_SCHEMA, status=state, source_id=identity,
                                reason=state, read_wall=now), None
                if len(png) > IMAGE_LIMIT:
                    return dict(schema=SOURCE_READ_SCHEMA, status='unavailable', source_id=identity,
                                reason='image-limit', read_wall=now), None
                captured = self._capture_origin(identity)
                if captured is None:
                    return dict(schema=SOURCE_READ_SCHEMA, status='unavailable', source_id=identity,
                                reason='integrity-failed', read_wall=now), None
                value.pop('state')
                self._disclosed_sources.add(identity)
                envelope: dict[str, Any] = dict(
                    schema=SOURCE_READ_SCHEMA,
                    status='available',
                    source_id=identity,
                    source=value,
                    origin=dict(session=self.runtime.session, actor=captured[0], op_seq=captured[1],
                                scope='current-session'),
                    recall=SOURCE_RECALL_NOTE,
                    clickable=True,
                    read_wall=now,
                )
                clock = self._clock_label(identity)
                if clock is not None:
                    envelope['clock_label'] = clock
                return envelope, png

            # 2. Frozen same-lineage ancestor index (gated by live disclosure, never clickable, never stops live runtime).
            with self.knowledge_lock:
                disclosed = identity in self._disclosed_sources
            if self.source_index is not None and self.source_index.contains(identity):
                if not disclosed:
                    return dict(schema=SOURCE_READ_SCHEMA, status='unavailable', source_id=identity,
                                reason='unknown-or-out-of-scope', read_wall=now), None
                try:
                    value, png, origin = self.source_index.read_verified(identity, max_bytes=IMAGE_LIMIT)
                except SourceUnavailable as exc:
                    return dict(schema=SOURCE_READ_SCHEMA, status='evicted' if exc.reason == 'evicted' else 'unavailable',
                                source_id=identity, reason=exc.reason, read_wall=now), None
                envelope = dict(
                    schema=SOURCE_READ_SCHEMA,
                    status='available',
                    source_id=identity,
                    source=value,
                    origin=dict(origin, scope='ancestor-session'),
                    recall=SOURCE_RECALL_NOTE,
                    clickable=False,
                    read_wall=now,
                )
                clock = self._clock_label(identity)
                if clock is not None:
                    envelope['clock_label'] = clock
                return envelope, png

            return dict(schema=SOURCE_READ_SCHEMA, status='unavailable', source_id=identity,
                        reason='unknown-or-out-of-scope', read_wall=now), None

    def _capture_origin(self, identity: str) -> tuple[str, int] | None:
        """The actor and session operation sequence that captured a current-session frame, from the store's own
        operation join (the same join the lineage source index records for ancestors)."""
        store = self.runtime.store
        with store.lock:
            row = store.connection.execute(
                'SELECT operations.actor, sources.op_seq FROM sources JOIN operations ON operations.seq = sources.op_seq '
                'WHERE sources.id = ?', (identity,)).fetchone()
        return (row[0], row[1]) if row is not None and isinstance(row[0], str) and type(row[1]) is int else None

    def _journal_source(self, identity: str) -> tuple[str, dict | None, bytes | None]:
        envelope, png = self.read_player_source(identity)
        status = envelope['status']
        if status == 'available':
            return 'retained', envelope['source'], png
        if envelope['reason'] in ('integrity-failed', 'image-limit'):
            raise PlayerError(f'Source unavailable: {envelope["reason"]}')
        return ('evicted' if status == 'evicted' else 'missing'), None, None

    def source(self, identity: str, actor_id: str | None = None) -> tuple[dict[str, Any], bytes]:
        """Authenticated `/api/player-source` image lookup using the exact same eligibility & disclosure gate."""
        envelope, png = self.read_player_source(identity, actor_id)
        if envelope['status'] != 'available' or png is None:
            raise SourceUnavailable(envelope['reason'], f'Source unavailable: {envelope["reason"]}')
        return envelope['source'], png

    def snapshot(self, actor_id: str, summary: str) -> tuple[str, str]:
        if not isinstance(summary, str) or len(summary) > 8192:
            raise PlayerError('Handoff summary must be within 8192 characters')
        identity = uuid.uuid4().hex
        packet = dict(schema='player-handoff-context/2', context_id=identity, session=self.runtime.session,
                      actor_id=actor_id, summary=summary, summary_is_hint=True, created_wall=time.time(),
                      grants_authority=False)
        data = (canonical(packet) + '\n').encode('utf-8')
        with (self.context_directory / (identity + '.json')).open('xb') as stream:
            stream.write(data)
        return identity, hashlib.sha256(data).hexdigest()

    def call(self, token: str, name: str, args: dict[str, Any], identity: str) -> tuple[dict[str, Any], bytes | None]:
        actor = self.runtime.authorize(token, write=name not in READ_TOOLS)
        with self.serial:
            self.runtime.authorize(token, write=name not in READ_TOOLS)
            if name not in tool_specs():
                raise ControlError('Unknown current tool')
            semantic, intent, cites = common_arguments(args)
            fresh = self.journal.record_call(identity, actor, name, args)
            if name in ('computer_observe', 'computer_input', 'player_handoff') and not fresh:
                if self.runtime.store.operation_exists(identity, actor):
                    return self.runtime.result(actor, identity)
            if self.runtime.store.operation_exists(identity) and name not in ('computer_observe', 'computer_input', 'player_handoff'):
                raise ControlError('Original public identity belongs to another service; collect it, never dispatch')
            if name == 'computer_observe':
                closed(semantic, set())
                return self.runtime.observe(actor, operation_id=identity)
            if name == 'computer_input':
                if not {'actions'} <= semantic.keys() or semantic.keys() - {'actions', 'source_id'}:
                    raise ControlError('Input requires actions and optional source_id')
                return self.runtime.input(actor, semantic['actions'], source_id=semantic.get('source_id'), operation_id=identity)
            if name == 'computer_result':
                closed(semantic, {'operation_id'})
                return self.runtime.result(actor, semantic['operation_id'])
            if name == 'computer_stop':
                closed(semantic, set())
                return self.runtime.stop('Player chose permanent stop'), None
            if name == 'player_source':
                closed(semantic, {'source_id'})
                envelope, png = self.read_player_source(semantic['source_id'], actor)
                return envelope, png
            if name == 'player_knowledge_read':
                if not {'id_or_title'} <= semantic.keys() or semantic.keys() - {'id_or_title', 'by'}:
                    raise PlayerError('Knowledge read requires id_or_title and optional by')
                if not isinstance(semantic['id_or_title'], str):
                    raise PlayerError('Knowledge argument must be text')
                with self.knowledge_lock:
                    knowledge = self.knowledge
                return knowledge.read(semantic['id_or_title'], by=semantic.get('by', 'any')), None
            if name == 'player_knowledge_query':
                closed(semantic, {'query'})
                if not isinstance(semantic['query'], str):
                    raise PlayerError('Knowledge argument must be text')
                with self.knowledge_lock:
                    knowledge = self.knowledge
                return knowledge.query(semantic['query']), None
            if name == 'player_hint':
                if not {'text'} <= semantic.keys() or semantic.keys() - {'text', 'source_ids', 'about', 'kind'}:
                    raise PlayerError('Hint requires text and accepts source_ids, about and kind')
                ids = references(semantic.get('source_ids', []))
                about = hint_about(semantic.get('about', []))
                kind = hint_kind(semantic['kind']) if 'kind' in semantic else None
                if self.journal.hint_exists(identity, actor):
                    return self.journal.service_result(identity, actor)['value'], None
                for source_id in ids:
                    self.journal.register_source(source_id, self._journal_source)
                return self.journal.hint(identity, actor, semantic['text'], ids, intent, cites, about=about, kind=kind), None
            if name == 'player_result':
                closed(semantic, {'operation_id'})
                return self.journal.service_result(semantic['operation_id'], actor), None
            if name == 'player_handoff':
                closed(semantic, {'summary'})
                context_id, sha = self.snapshot(actor, semantic['summary'])
                return self.runtime.seal_actor(actor, identity, context_id, sha), None
            raise ControlError('Unknown current tool')
