"""Per-actor HTTP adapter. It owns no native writer, process or provider key."""
from __future__ import annotations

import hashlib
from http.client import HTTPException
import re
import time
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import uuid

from .computer.protocol import OPERATION_SCHEMA, ControlError, canonical, closed, decode_json, read_json
from .contracts import COMPUTER_SOURCE, MAX_SOURCE_IMAGE_BYTES, PLAYER_SOURCE_READ

from .player_view import actor_result
from .watch_terminal import actor_id_ordinal, is_hex32

ADAPTER_CLOSE_REASON = 'Actor adapter closed'
EFFECT_TOOLS = {'computer_observe','computer_input','player_handoff'}
RESPONSE_FAILURES = (OSError, HTTPException, ValueError, RecursionError)


def _service_error(value, operation_id):
    closed(value, {'schema', 'error', 'reason', 'operation_id', 'submission'})
    if (not isinstance(value['error'], str) or not value['error']
            or not isinstance(value['reason'], str) or len(value['reason']) > 600
            or (value['operation_id'] != operation_id
                and not (value['operation_id'] is None and value['submission'] == 'none'))
            or value['submission'] not in ('none', 'uncertain')):
        raise ControlError('Invalid player service error')
    if value['submission'] == 'uncertain':
        raise ControlError('Service retained a possible original operation: ' + value['reason'])


class PlayerClient:
    def __init__(self, config) -> None:
        value=read_json(config)
        closed(value,{'schema','base_url','session','actor_id','token'})
        if value['schema'] != 'player-adapter/2':
            raise ControlError('Unsupported player adapter; old mission profiles cannot run')
        url=urlsplit(value['base_url'])
        if (url.scheme != 'http' or url.hostname != '127.0.0.1' or not url.port
                or url.username or url.password or url.path or url.query or url.fragment):
            raise ControlError('Only the selected loopback computer service is supported')
        if not is_hex32(value['session']):
            raise ControlError('Invalid mechanical session identity')
        actor_id_ordinal(value['actor_id'], error=ControlError)
        if not isinstance(value['token'],str) or re.fullmatch('[A-Za-z0-9_-]{32,128}',value['token']) is None:
            raise ControlError('Invalid actor capability')
        self.config=value
        self.sealed=False
        self.stop_requested=False
        self.pending_handoff=None

    def _post(self, path: str, value: dict, *, timeout: float = 30., maximum: int = 8*1024*1024,
              image: bool = False) -> Any:
        request=Request(self.config['base_url']+path,data=canonical(value).encode('utf-8'),
            headers={'Content-Type':'application/json','Authorization':'Bearer '+self.config['token']},method='POST')
        try:
            with urlopen(request,timeout=timeout) as response:
                data=response.read(maximum+1)
        except HTTPError as exc:
            with exc:
                data=exc.read(1048577)
            return decode_json(data,1048576)
        if len(data)>maximum:
            raise ControlError('Response exceeds frozen adapter byte capacity')
        return data if image else decode_json(data,maximum)

    def stop(self, reason: str=ADAPTER_CLOSE_REASON) -> dict:
        self.stop_requested=True
        try:
            return self._post('/api/actor-stop',{'session':self.config['session'],'reason':reason[:600]},timeout=2.)
        except RESPONSE_FAILURES:
            return dict(stop_requested=True,native_pause_confirmed=False,reason='Actor stop sent or unavailable; confirmation unknown')

    def retire(self) -> dict:
        try:
            return self._post('/api/actor-retire',{'session':self.config['session']},timeout=2.)
        except RESPONSE_FAILURES:
            return self.stop('Idle retirement confirmation unavailable')

    def close(self) -> None:
        if not self.sealed and not self.stop_requested:
            self.retire()

    def _handoff(self, name, args, value) -> None:
        if name == 'player_handoff':
            # A submitted handoff whose outcome is not yet known stays collectable by its original ID,
            # whether the transport lost the reply or the service reported it pending or unknown.
            uncertain=(value.get('schema') == 'player-transport/1' and value.get('status') == 'unknown'
                       or value.get('schema') == OPERATION_SCHEMA and value.get('kind') == 'handoff'
                       and value.get('status') in ('pending','unknown'))
            if uncertain and isinstance(value.get('operation_id'),str):
                self.pending_handoff=value['operation_id']
        original = self.pending_handoff if name == 'computer_result' else value.get('operation_id')
        if name not in ('player_handoff','computer_result') or original is None:
            return
        if name == 'computer_result' and args.get('operation_id') != original:
            return
        issued=value.get('handoff')
        if (value.get('schema') == OPERATION_SCHEMA and value.get('kind') == 'handoff'
                and value.get('status') == 'sealed' and isinstance(issued,dict)
                and issued.get('schema') == 'player-handoff/1'
                and value.get('operation_id') == original == issued.get('operation_id')
                and value.get('session') == self.config['session'] == issued.get('session')
                and value.get('actor_id') == self.config['actor_id'] == issued.get('actor_id')
                and issued.get('grants_authority') is False):
            self.sealed=True

    def call(self, name: str, args: dict) -> tuple[dict,bytes|None,bool]:
        if name in EFFECT_TOOLS and self.stop_requested:
            return dict(schema='player-error/1', error='ControlError', operation_id=None, submission='none',
                        reason='Actor stop requested; only original operations may be collected'), None, True
        identity=uuid.uuid4().hex
        kind='handoff' if name == 'player_handoff' else name
        try:
            response=self._post('/api/tool',dict(operation_id=identity,tool=name,arguments=args))
            # Any other JSON value is an unsupported reply, inside the uncertainty fence below.
            if not isinstance(response,dict):
                raise ControlError('Unsupported player response')
            if response.get('schema') == 'player-error/1':
                _service_error(response, identity)
                return response,None,True
            closed(response,{'schema','value'})
            if response['schema'] != 'player-response/1' or not isinstance(response['value'],dict):
                raise ControlError('Unsupported player response')
            value=response['value']
            if name in EFFECT_TOOLS:
                if (value.get('schema') != OPERATION_SCHEMA or value.get('operation_id') != identity
                        or value.get('session') != self.config['session'] or value.get('actor_id') != self.config['actor_id']
                        or value.get('kind') != kind.removeprefix('computer_')):
                    raise ControlError('Response does not identify the submitted operation')
                # Catch malformed application records before MCP projects them.
                canonical(actor_result(value)).encode('utf-8')
        except (*RESPONSE_FAILURES, KeyError, TypeError) as exc:
            if name in EFFECT_TOOLS:
                self.stop('Uncertain actor HTTP operation; original collection only')
            # A failed collection names the original it was collecting and the same collector, never this request.
            collecting=name in ('computer_result','player_result') and isinstance(args.get('operation_id'),str)
            value=dict(schema='player-transport/1',operation_id=args['operation_id'] if collecting else identity,
                session=self.config['session'],actor_id=self.config['actor_id'],kind=kind,status='unknown',reason=str(exc)[:600],
                collect_with=name if collecting else 'computer_result' if name in EFFECT_TOOLS else 'player_result',
                input_replayed=False)
            self._handoff(name,args,value)
            return value,None,False
        self._handoff(name,args,value)
        if value.get('schema') == PLAYER_SOURCE_READ:
            if value.get('status') != 'available':
                return value, None, False
            metadata = value.get('source')
            if not isinstance(metadata, dict) or metadata.get('schema') != COMPUTER_SOURCE:
                raise ControlError('Unsupported player source metadata')
            try:
                png = self._post('/api/player-source', {'source_id': metadata['source_id']}, image=True, maximum=MAX_SOURCE_IMAGE_BYTES)
                if not isinstance(png, bytes):
                    reason = png.get('reason') if isinstance(png, dict) else None
                    if reason not in ('unknown-or-out-of-scope', 'missing', 'integrity-failed', 'image-limit', 'evicted'):
                        reason = 'missing'
                    return dict(schema=PLAYER_SOURCE_READ, status=reason if reason in ('evicted', 'missing') else 'unavailable',
                                source_id=value['source_id'], reason=reason, read_wall=value['read_wall']), None, False
                if hashlib.sha256(png).hexdigest() != metadata['sha256']:
                    return dict(schema=PLAYER_SOURCE_READ, status='unavailable', source_id=value['source_id'],
                                reason='integrity-failed', read_wall=value['read_wall']), None, False
            except ControlError as exc:
                reason = 'image-limit' if 'byte capacity' in str(exc) else 'integrity-failed'
                return dict(schema=PLAYER_SOURCE_READ, status='unavailable', source_id=value['source_id'],
                            reason=reason, read_wall=value['read_wall']), None, False
            except RESPONSE_FAILURES:
                return dict(schema=PLAYER_SOURCE_READ, status='unavailable', source_id=value['source_id'],
                            reason='missing', read_wall=value['read_wall']), None, False
            return value, png, False
        metadata=value.get('source')
        png=None
        if value.get('schema') == OPERATION_SCHEMA and isinstance(metadata, dict) and metadata.get('state') == 'retained':
            try:
                png=self._post('/api/player-source',{'source_id':metadata['source_id']},image=True,maximum=MAX_SOURCE_IMAGE_BYTES)
                if isinstance(png, dict) and (state := png.get('reason')) in ('evicted', 'missing'):
                    return dict(value, source=dict(metadata, state=state)), None, False
                if not isinstance(png,bytes) or hashlib.sha256(png).hexdigest() != metadata['sha256']:
                    raise ControlError('Exact source image unavailable or digest differs')
            except (*RESPONSE_FAILURES, KeyError):
                # The operation's exact delivery remains known. Never replay it
                # merely because a separate immutable-image read failed.
                png=None
                value=dict(value,image_unavailable=True,image_limit_bytes=MAX_SOURCE_IMAGE_BYTES,
                           image_note='This adapter could not return verified source pixels.')
        return value,png,False
