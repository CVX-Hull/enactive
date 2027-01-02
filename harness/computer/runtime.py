"""Serialized basic control, original receipts and ephemeral actor custody."""
from __future__ import annotations

import copy
import hashlib
import math
from collections.abc import Callable
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time
from typing import Any
import uuid

from harness.contracts import COMPUTER_RECEIPT, COMPUTER_SOURCE

from .channel import NativeChannel
from .protocol import (
    COLLECTION_MARGIN_SECONDS, GEOMETRY_KEYS, MAX_HEADER_BYTES, OPERATION_SCHEMA, READY_SCHEMA,
    STATUS_SCHEMA, ControlError, NoDispatch, operation_outcome, validate_actions,
)
from .store import SessionStore


class OperationExpired(ControlError):
    pass


def _unresolved_or(reply: dict[str, Any], determined: str) -> str:
    """A native partial or unknown report leaves the request's effect unresolved."""
    return 'unresolved' if reply['disposition'] in ('partial', 'unknown') else determined


def request_identity(value: str | None) -> str:
    if value is None:
        return uuid.uuid4().hex
    if not isinstance(value, str) or re.fullmatch('[0-9a-f]{32}', value) is None:
        raise ControlError('Operation ID must be 32 lowercase hexadecimal characters')
    return value


class ComputerRuntime:
    """No game interpretation, recovery phases, restored custody or semantic veto."""

    def __init__(self, directory: Path, session: str, channel: NativeChannel, process: Any,
                 storage: dict[str, Any] | None = None, *,
                 free_bytes_fn: Callable[[Path], int] | None = None) -> None:
        self.directory, self.session = directory, session
        self.channel, self.process = channel, process
        self.store = SessionStore(directory, session, storage)
        self.serial = threading.RLock()
        self._custody = threading.RLock()
        self._actors: dict[str, str] = {}
        self._tokens: dict[str, str] = {}
        self._current_actor: str | None = None
        self._handoff_id: str | None = None
        self._last: dict[str, Any] | None = None
        self._latest_source: dict[str, Any] | None = None
        self._storage = dict(self.store.storage, available_bytes=None, wal_bytes=0, evicted_count=0,
                             finish_up_id=None)
        self._free_bytes_fn = free_bytes_fn
        self._closed = False

    def add_actor(self) -> dict[str, str]:
        with self.serial:
            if not self.lease_healthy():
                raise ControlError('Stopped run cannot mint actor custody')
            if self._current_actor is not None and self.actor_stage(self._current_actor) != 'quiescent':
                raise ControlError('Prior actor is not quiescent')
            identity, token = f'actor-{len(self._actors) + 1}', secrets.token_urlsafe(32)
            digest = hashlib.sha256(token.encode()).hexdigest()
            self.store.add_actor(identity, digest)
            with self._custody:
                if not self.lease_healthy():
                    raise ControlError('Lease stopped during actor admission')
                self._actors[identity] = 'active'
                self._tokens[digest] = identity
                self._current_actor = identity
                self._handoff_id = None
            return dict(actor_id=identity, token=token)

    def lease_healthy(self) -> bool:
        return (not self.channel.stopped.is_set() and self.channel.fault is None
                and self.process.poll() is None)

    def retire_actor(self, actor_id: str) -> dict:
        """Revoke an idle writer under the same lock as original dispatch."""
        with self.serial:
            if self.actor_stage(actor_id) == 'quiescent':
                return dict(retired=True)
            try:
                if (self.actor_stage(actor_id) == 'active' and self.lease_healthy()
                        and self.store.deliveries_settled(actor_id)):
                    self.store.set_actor_stage(actor_id, 'quiescent')
                    with self._custody:
                        if self.lease_healthy():
                            self._actors[actor_id] = 'quiescent'
                            return dict(retired=True)
            except (sqlite3.Error, ValueError):
                pass
            return self.stop('Actor retirement could not establish idle custody')

    def authorize(self, token: str, *, write: bool = False) -> str:
        if not isinstance(token, str) or len(token) > 256:
            raise ControlError('Actor capability unavailable')
        digest = hashlib.sha256(token.encode()).hexdigest()
        with self._custody:
            identity = self._tokens.get(digest)
            if identity is None:
                raise ControlError('Unknown ephemeral actor capability')
            if write and self._actors[identity] != 'active':
                raise ControlError('Actor sealed; original collection/read only')
            return identity

    def actor_stage(self, actor_id: str) -> str | None:
        with self._custody:
            return self._actors.get(actor_id)

    def status(self) -> dict[str, Any]:
        with self._custody:
            actors = [dict(actor_id=identity, stage=stage) for identity, stage in self._actors.items()]
        last = copy.deepcopy(self._last)
        latest = self._source_availability(self._latest_source)
        if last is not None:
            last['source'] = self._source_availability(last['source'])
        return dict(schema=STATUS_SCHEMA, session=self.session, target=self.channel.target(),
                    stop=self.channel.stop_status(), actors=actors, last_operation=last, latest_source=latest,
                    seq=last['seq'] if last else 0, settled_through=self.store.settled_through(),
                    storage=dict(self._storage, wal_bytes=self.store.wal_bytes()), native_returncode=self.process.poll())

    def ready(self, port: int) -> dict[str, Any]:
        """Current ready artifact for the launch owner to publish."""
        target = self.channel.target()
        if target is None or target['window_id'] == 0 or not self.lease_healthy():
            raise ControlError('Owned mechanical target is not ready')
        return dict(schema=READY_SCHEMA, session=self.session, pid=self.process.pid,
                    viewer_url=f'http://127.0.0.1:{port}/', ready_wall=time.time(),
                    seq=self._last['seq'] if self._last else 0, settled_through=self.store.settled_through(),
                    storage=dict(self._storage, wal_bytes=self.store.wal_bytes()))

    def _guard(self, actor_id: str) -> None:
        if self.actor_stage(actor_id) != 'active':
            raise ControlError('Actor is not the active writer')
        if self.channel.stopped.is_set() or self.channel.fault is not None:
            raise ControlError('Input fenced; original collection only')
        if self.process.poll() is not None:
            self.stop('Owned native child exited')
            raise ControlError('Owned native child exited')
        target = self.channel.target()
        if target is None or target['window_id'] == 0 or target['paused']:
            raise ControlError('Owned mechanical target is not available')

    def stop(self, reason: str = 'Operator Pause', *, automatic: bool = False,
             preserve_automatic: bool = False, cause: str = 'other') -> dict[str, Any]:
        return self.channel.stop(reason, automatic=automatic, preserve_automatic=preserve_automatic, cause=cause)

    def stop_actor(self, token: str, reason: str) -> dict[str, Any]:
        # A lost handoff response/cancel must still fence the currently sealed
        # actor. A retired actor cannot revoke its successor. This arbitration
        # shares the custody lock with the transition to quiescence, but never
        # waits for the executor, application or database lock to request Stop.
        with self._custody:
            actor_id=self.authorize(token)
            if self._actors[actor_id] not in ('active','sealed'):
                raise ControlError('Retired actor cannot stop a successor')
            return self.stop(reason)

    def _source_availability(self, metadata: dict[str, Any] | None) -> dict[str, Any] | None:
        if metadata is None:
            return None
        status = self.store.source_status(metadata['source_id'])
        state = status['state']
        path = status['path']
        if path is not None and not path.is_file():
            state = ('evicted' if self.store.source_status(metadata['source_id'])['state'] == 'evicted'
                     else 'missing')
        return dict(metadata, state=state)

    def source(self, source_id: str) -> tuple[dict[str, Any], bytes | None]:
        try:
            state, metadata, png = self.store.read_source_bytes(source_id)
        except (OSError, ValueError):
            self.stop('Retained current source integrity/storage failed')
            raise
        if metadata is None:
            return dict(source_id=source_id, state='missing'), None
        if state == 'missing':
            self.stop('Retained current source pixels are missing')
        return dict(metadata, state=state), png

    def _capture(self, frame: dict[str, Any], png: bytes, operation: dict[str, Any],
                 received_wall: float | None) -> dict[str, Any]:
        if received_wall is None:
            raise ControlError('Original native receipt time is unavailable')
        metadata = dict(schema=COMPUTER_SOURCE, source_id=f"{self.session}-{frame['capture_id']}",
            session=self.session, capture_id=frame['capture_id'], sha256=hashlib.sha256(png).hexdigest(),
            media_type='image/png', presented_ms=frame['presented_ms'], received_wall=received_wall,
            **{k:frame[k] for k in GEOMETRY_KEYS})
        # Reserve room for a new PNG, its staging footprint and operation metadata.
        needed = 0 if self.store.has_source(metadata['source_id']) else 2 * len(png) + MAX_HEADER_BYTES
        self._storage = self.store.evict_oldest_unpinned(needed_bytes=needed, free_bytes_fn=self._free_bytes_fn)
        metadata = self.store.put_source(metadata, png, operation['actor_id'], operation['seq'])
        if self._latest_source is None or metadata['capture_id'] >= self._latest_source['capture_id']:
            self._latest_source = copy.deepcopy(metadata)
        return metadata

    def _native(self, operation: dict[str, Any], kind: str, value: dict[str, Any] | None,
                deadline: float, action_index: int | None = None
                ) -> tuple[dict[str, Any], dict[str, Any] | None, bytes | None]:
        identity = self.channel.allocate_id()
        # The request kind and action ordinal are durable before any byte is published.
        self.store.native_intent(operation['operation_id'], identity, kind, action_index)
        try:
            reply, png = self.channel.send_prepared(identity, kind, value, deadline)
        except NoDispatch as exc:
            reply, png = dict(schema='computer-local/1', id=identity, session=self.session,
                disposition='rejected', emitted_events=0, reason=str(exc), frame=None), None
        operation['receipts'].append(reply)
        timing = self.channel.timing(identity)
        metadata = None
        if reply.get('frame') is not None and png is not None:
            metadata = self._capture(reply['frame'], png, operation, timing.get('receipt_received_wall'))
        self.store.native_result(identity, reply, metadata['source_id'] if metadata else None, timing)
        if reply['schema'] == COMPUTER_RECEIPT:
            self.channel.release(identity)
        if metadata is not None and metadata['state'] != 'retained':
            png = None
        return reply, metadata, png

    def _wait(self, actor_id: str, seconds: float, deadline: float) -> None:
        end = time.monotonic() + seconds
        if end > deadline:
            raise OperationExpired('Wait does not fit the original operation deadline')
        while time.monotonic() < end:
            self._guard(actor_id)
            time.sleep(min(.02, max(0., end - time.monotonic())))

    def observe(self, actor_id: str, *, deadline_monotonic: float | None = None,
                operation_id: str | None = None) -> tuple[dict[str, Any], bytes | None]:
        return self._execute(actor_id, [], None, 'observe', operation_id, deadline_monotonic)

    def input(self, actor_id: str, actions: list[dict[str, Any]], *, source_id: str | None = None,
              deadline_monotonic: float | None = None,
              operation_id: str | None = None) -> tuple[dict[str, Any], bytes | None]:
        try:
            prepared=copy.deepcopy(validate_actions(actions))
        except (ValueError,TypeError) as exc:
            raise NoDispatch(str(exc)) from exc
        identity=request_identity(operation_id)
        try:
            return self._execute(actor_id, prepared, source_id,
                                 'input', identity, deadline_monotonic)
        except ControlError as exc:
            if not self.store.operation_exists(identity,actor_id):
                raise NoDispatch(str(exc)) from exc
            raise

    def _execute(self, actor_id: str, actions: list[dict[str, Any]], source_id: str | None,
                 kind: str, supplied_id: str | None, deadline: float | None
                 ) -> tuple[dict[str, Any], bytes | None]:
        identity = request_identity(supplied_id)
        if deadline is not None and (type(deadline) not in (int, float) or not -math.inf < deadline < math.inf):
            raise ControlError('Operation deadline must be finite')
        started = time.monotonic()
        original = min(started + 15., deadline if deadline is not None else math.inf)
        with self.serial:
            # Queueing never restarts the caller's original operation horizon.
            try:
                existing = self.store.operation(identity, actor_id)
            except ControlError:
                existing = None
            if existing is not None:
                return self.result(actor_id, identity)
            self._guard(actor_id)
            # Inside the collection margin nothing can be published (#396): refuse
            # here, before intent is stored, rather than fence inside the loop.
            if time.monotonic() >= original - COLLECTION_MARGIN_SECONDS:
                raise OperationExpired('Original operation deadline expired before dispatch')
            geometry = None
            if any(a['type'] == 'click' for a in actions):
                if source_id is None or not self.store.has_source(source_id, actor_id):
                    raise ControlError('Pointer requires a source issued to this actor')
                metadata, pixels = self.source(source_id)
                if pixels is None:
                    raise ControlError(f"Pointer source pixels are {metadata['state']}")
                geometry = {k:metadata[k] for k in GEOMETRY_KEYS}
                for a in actions:
                    if a['type'] == 'click' and (a['x'] >= geometry['width'] or a['y'] >= geometry['height']):
                        raise ControlError('Pointer exceeds original full-image coordinates')
            delivery = (dict(actions=len(actions), delivered=0, remaining='none', reason=None)
                        if kind == 'input' else None)
            result = dict(schema=OPERATION_SCHEMA, operation_id=identity, session=self.session,
                actor_id=actor_id, kind=kind, status='pending', created_wall=time.time(),
                receipts=[], source=None, storage=self._storage.copy(),
                reason='Original operation in progress', handoff=None, delivery=delivery, observation=None)
            try:
                seq = self.store.begin(result, actions, deadline=original,
                                       source_id=source_id if geometry is not None else None)
                if seq is None:
                    return self.result(actor_id, identity)
                result['seq'] = seq
            except (OSError,sqlite3.Error) as exc:
                self.stop('Cannot retain original intent; no input submitted')
                raise NoDispatch('Original intent storage failed before input') from exc
            png = None
            # Delivery and observation are separate facts: a delivered prefix stays delivered whatever
            # happens to the screenshot, and an unresolved request is never counted either way.
            observing = delivery is None
            in_native = False
            try:
                for index, action in enumerate(actions):
                    self._guard(actor_id)
                    if time.monotonic() >= original - COLLECTION_MARGIN_SECONDS:
                        raise OperationExpired('Original operation deadline exhausted')
                    if action['type'] == 'wait':
                        self._wait(actor_id, action['seconds'], original)
                    else:
                        if action['type'] == 'click':
                            action = dict(action, geometry=geometry)
                        in_native = True
                        reply, _, _ = self._native(result, 'input', action, original, index)
                        in_native = False
                        if reply['disposition'] != 'delivered':
                            delivery.update(remaining=_unresolved_or(reply, 'refused'), reason=reply['reason'])
                            break
                    delivery['delivered'] += 1
                observing = True
                # The post-input screenshot is an observation, not a goal verdict. It
                # is skipped, not attempted, when no collection margin remains (#396).
                if self.channel.stopped.is_set():
                    result['observation'] = dict(status='skipped', reason='Input fenced before observation')
                elif time.monotonic() >= original - COLLECTION_MARGIN_SECONDS:
                    result['observation'] = dict(status='skipped', reason='No collection margin remains')
                else:
                    in_native = True
                    reply, metadata, png = self._native(result, 'observe', None, original)
                    in_native = False
                    result['source'] = metadata
                    result['observation'] = (dict(status='captured', reason=None) if metadata is not None else
                                             dict(status=_unresolved_or(reply, 'refused'), reason=reply['reason']))
            except BaseException as exc:
                expired = isinstance(exc, OperationExpired)
                reason = str(exc) if expired else f'{type(exc).__name__}: {str(exc)[:500]}'
                if not observing:
                    delivery.update(remaining='unresolved' if in_native else 'not_attempted', reason=reason)
                    result['observation'] = dict(status='skipped', reason='Delivery ended before observation')
                else:
                    result['observation'] = dict(status='unresolved' if in_native else 'skipped', reason=reason)
                status_now, _ = operation_outcome(kind, delivery, result['observation'])
                incomplete = status_now in ('partial', 'unknown')
                self.stop(
                    reason if expired else 'Operation failed; original intent/receipts remain collectible',
                    automatic=incomplete,
                    cause='operation_incomplete' if incomplete else 'other',
                )
                if not isinstance(exc, Exception):
                    raise
            finally:
                result['status'], result['reason'] = operation_outcome(kind, delivery, result['observation'])
                # Partial or unknown delivery permanently fences input before the
                # serialized operation is released, whatever the native disposition was.
                if result['status'] in ('partial', 'unknown'):
                    self.stop(
                        f"Input {result['status']}: {result['reason']}"[:600],
                        automatic=True, cause='operation_incomplete',
                    )
                self._finish(result)
            return result, png

    def result(self, actor_id: str, identity: str) -> tuple[dict[str, Any], bytes | None]:
        with self.serial:
            return self._result(actor_id, identity)

    def _result(self, actor_id: str, identity: str) -> tuple[dict[str, Any], bytes | None]:
        request_identity(identity)
        value = self.store.operation(identity, actor_id)
        self._collect_native(value)
        value = self.store.operation(identity, actor_id)
        if value['source'] is None:
            return value, None
        value['source'], png = self.source(value['source']['source_id'])
        return value, png

    def _collect_native(self, value: dict[str, Any]) -> None:
        identity = value['operation_id']
        for native_id, prior in self.store.native_records(identity):
            collected = self.channel.collect(native_id)
            if collected is None:
                continue
            if prior is None:
                reply, png = collected
                timing = self.channel.timing(native_id)
                metadata = (self._capture(reply['frame'], png, value, timing.get('receipt_received_wall'))
                            if reply['frame'] is not None and png is not None else None)
                self.store.record_collection(native_id, reply, metadata['source_id'] if metadata else None, timing)
            self.channel.release(native_id)

    def _finish(self, result: dict[str, Any], *, seal_actor: bool = False) -> None:
        result['storage'] = self._storage.copy()
        try:
            result['settled_through'] = self.store.finish(result, seal_actor=seal_actor)
            self.store.checkpoint_wal()
        except BaseException:
            self.stop('Original terminal storage failed; no new input')
            raise
        self._last = copy.deepcopy(result)

    def seal_actor(self, actor_id: str, identity: str, context_id: str, context_sha256: str) -> dict[str, Any]:
        request_identity(identity)
        request_identity(context_id)
        if not isinstance(context_sha256, str) or re.fullmatch('[0-9a-f]{64}', context_sha256) is None:
            raise ControlError('Handoff context requires its original SHA256')
        with self.serial:
            self._guard(actor_id)
            if not self.store.deliveries_settled():
                raise ControlError('Unsettled input cannot become a handoff')
            now = time.time()
            issuance = dict(schema='player-handoff/1', operation_id=identity, session=self.session,
                actor_id=actor_id, context_id=context_id, context_sha256=context_sha256,
                sealed_wall=now, grants_authority=False)
            result = dict(schema=OPERATION_SCHEMA, operation_id=identity, session=self.session,
                actor_id=actor_id, kind='handoff', status='sealed', created_wall=now,
                receipts=[], source=None, storage=self._storage.copy(),
                reason='Actor sealed; successor requires actual host/MCP quiescence', handoff=issuance,
                delivery=None, observation=None)
            seq = self.store.begin(result, None, deadline=time.monotonic())
            if seq is None:
                return self.store.operation(identity, actor_id)
            result['seq'] = seq
            self._finish(result, seal_actor=True)
            with self._custody:
                self._actors[actor_id] = 'sealed'
                self._handoff_id = identity
            return result

    def confirm_quiescent(self, actor_id: str, identity: str, *, host_quiescent: bool) -> None:
        """Driver-only: actual owned-host/group checks precede this call."""
        with self.serial:
            if (not host_quiescent or not self.lease_healthy()
                    or self.actor_stage(actor_id) != 'sealed'
                    or self._handoff_id != identity):
                raise ControlError('Original handoff/host quiescence does not permit succession')
            self.store.set_actor_stage(actor_id, 'quiescent')
            with self._custody:
                if not self.lease_healthy() or self._actors[actor_id] != 'sealed':
                    raise ControlError('Cancellation during quiescence prevents succession')
                self._actors[actor_id] = 'quiescent'

    def close(self) -> dict[str, Any]:
        self.channel.close()
        with self.serial:
            if not self._closed and self._last is not None:
                self._collect_native(self._last)
            seal = self.store.seal_and_close()
            self._closed = True
            return seal
