"""Mechanical wire and public controls; no game facts or semantic eligibility."""
from __future__ import annotations

from typing import Any

from collections.abc import Iterable
import math
from pathlib import Path
import re

from harness.contracts import (
    COMPUTER_OPERATION as OPERATION_SCHEMA,
    COMPUTER_READY as READY_SCHEMA,
    COMPUTER_RECEIPT,
    COMPUTER_REQUEST as SCHEMA,
    COMPUTER_SESSION as SESSION_SCHEMA,
    COMPUTER_SOURCE,
    COMPUTER_START as START_SCHEMA,
    COMPUTER_STATUS as STATUS_SCHEMA,
    COMPUTER_TARGET,
    COMPUTER_WIRE as WIRE_SCHEMA,
)
from harness.jsonio import canonical, strict_loads

DEFAULT_STORAGE_POLICY = dict(finish_bytes=1024 * 1024 * 1024, recent_frame_seconds=300, pin_all_frames=False)
# A request's first command event must be emitted within START_SECONDS. Once one
# is emitted, the rest may follow until the operation deadline less this margin.
# Both bounds end at least the margin before the deadline, so the native side
# stops emitting before the custodian stops collecting (#396).
MAX_COMBINED_WAIT_SECONDS = 12
START_SECONDS = 5.
COLLECTION_MARGIN_SECONDS = .25
MAX_HEADER_BYTES = 65536
MAX_FRAME_BYTES = 64 * 1024 * 1024
GEOMETRY_KEYS = {"width", "height", "window_width", "window_height", "viewport"}
NAMED_KEYS = (
    "ENTER", "ESC", "UP", "DOWN", "LEFT", "RIGHT", "TAB", "BACKSPACE",
    "SPACE", "PAGEUP", "PAGEDOWN", "HOME", "END", "DELETE",
)
PRINTABLE_ASCII_KEY_PATTERN = r"^[ -~]$"


class ControlError(ValueError):
    pass


class NoDispatch(ControlError):
    """Verified local refusal before publishing this request's input bytes."""


def read_json(path: Path, maximum: int = 65536) -> Any:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ControlError("Missing or invalid bounded regular artifact")
    with path.open('rb') as stream:
        return decode_json(stream.read(maximum + 1), maximum)


def decode_json(data: bytes | str, maximum: int = 65536) -> Any:
    encoded = data.encode('utf-8') if isinstance(data, str) else data
    if len(encoded) > maximum:
        raise ControlError('JSON exceeds its byte bound')
    return strict_loads(encoded, ControlError)


def closed(value: object, keys: Iterable[str]) -> None:
    if type(value) is not dict or set(value) != set(keys):
        raise ControlError("Invalid mechanical object fields")


def integer(value: object, low: int, high: int) -> None:
    if type(value) is not int or not low <= value <= high:
        raise ControlError("Integer outside mechanical bound")


def actor_id_ordinal(actor_id: object) -> int:
    match = re.fullmatch(r'actor-([1-9][0-9]*)', actor_id) if isinstance(actor_id, str) else None
    if match is None:
        raise ControlError('Actor ID must be actor-<positive decimal ordinal>')
    try:
        return int(match[1])
    except ValueError as exc:
        raise ControlError('Actor ordinal exceeds integer representation') from exc


DELIVERY_REMAINING = ('none', 'refused', 'not_attempted', 'unresolved')
OBSERVATION_STATUSES = ('captured', 'refused', 'unresolved', 'skipped')
COMPLETED_REASON = 'Basic operations completed; application effect is not certified'


def validate_delivery(value: object) -> dict[str, Any]:
    """`{actions, delivered, remaining, reason}`: the delivered prefix and what became of the rest."""
    closed(value, {'actions', 'delivered', 'remaining', 'reason'})
    integer(value['actions'], 0, 1 << 16)
    integer(value['delivered'], 0, value['actions'])
    remaining, reason = value['remaining'], value['reason']
    if remaining not in DELIVERY_REMAINING or (remaining == 'none') != (value['delivered'] == value['actions']):
        raise ControlError('Delivery remainder disagrees with its delivered prefix')
    if (reason is None) != (remaining == 'none') or reason is not None and not isinstance(reason, str):
        raise ControlError('Only an undelivered remainder carries a reason')
    return value


def validate_observation(value: object) -> dict[str, Any]:
    closed(value, {'status', 'reason'})
    if value['status'] not in OBSERVATION_STATUSES:
        raise ControlError('Unsupported observation status')
    if (value['reason'] is None) != (value['status'] == 'captured') or (
            value['reason'] is not None and not isinstance(value['reason'], str)):
        raise ControlError('Only an uncaptured observation carries a reason')
    return value


def operation_outcome(kind: str, delivery: dict[str, Any] | None,
                      observation: dict[str, Any] | None) -> tuple[str, str]:
    """Derive an operation's summary status and reason from its delivery and observation facts.

    Input is `completed` when every action was delivered, whatever the observation; `partial` when a
    delivered prefix was followed by a determined (refused or never attempted) remainder; `refused`
    when nothing was delivered; and `unknown` while any request's effect is unresolved."""
    if kind == 'input':
        validate_delivery(delivery)
        validate_observation(observation)
        remaining = delivery['remaining']
        if remaining == 'unresolved':
            return 'unknown', delivery['reason']
        if remaining != 'none':
            return ('partial' if delivery['delivered'] else 'refused'), delivery['reason']
        if observation['status'] == 'captured':
            return 'completed', COMPLETED_REASON
        return 'completed', f"{COMPLETED_REASON}; no observation: {observation['reason']}"
    if kind != 'observe' or delivery is not None:
        raise ControlError('Only input and observation derive an outcome')
    validate_observation(observation)
    status = observation['status']
    if status == 'captured':
        return 'completed', 'Observation captured'
    return ('unknown' if status == 'unresolved' else 'refused'), observation['reason']


def validate_storage_policy(value: object) -> dict[str, Any]:
    closed(value, DEFAULT_STORAGE_POLICY)
    finish = value['finish_bytes']
    if type(finish) is not int or finish < 0:
        raise ControlError('Storage finish_bytes must be a non-negative integer')
    recent = value['recent_frame_seconds']
    if type(recent) not in (int, float) or not 0 <= recent < math.inf:
        raise ControlError('Storage recent_frame_seconds must be finite and non-negative')
    if type(value['pin_all_frames']) is not bool:
        raise ControlError('Storage pin_all_frames must be Boolean')
    return dict(value)


def validate_native_id(value: object) -> str:
    if not isinstance(value, str) or re.fullmatch(r'[0-9a-f]{32}', value) is None:
        raise ControlError('Native ID must be 32 lowercase hexadecimal characters')
    return value


def geometry(value: object) -> dict[str, Any]:
    closed(value, GEOMETRY_KEYS)
    for field in GEOMETRY_KEYS - {"viewport"}:
        integer(value[field], 1, 16384)
    v = value["viewport"]
    if type(v) is not list or len(v) != 4:
        raise ControlError("Invalid viewport")
    for n in v:
        integer(n, 0, 16384)
    if v[2] < 1 or v[3] < 1 or v[0] + v[2] > value["width"] or v[1] + v[3] > value["height"]:
        raise ControlError("Viewport exceeds captured output")
    return value


def validate_input(value: object) -> dict[str, Any]:
    if type(value) is not dict:
        raise ControlError("Input must be an object")
    kind = value.get("type")
    if kind == "key":
        closed(value, {"type", "key", "modifiers"})
        key = value["key"]
        if not isinstance(key, str) or not (
            key in NAMED_KEYS or re.fullmatch(PRINTABLE_ASCII_KEY_PATTERN, key)
        ):
            raise ControlError("Unsupported basic key")
        mods = value["modifiers"]
        if type(mods) is not list or len(mods) != len(set(mods)) or any(x not in ("CTRL", "ALT", "SHIFT") for x in mods):
            raise ControlError("Invalid modifiers")
    elif kind == "text":
        closed(value, {"type", "text"})
        text = value["text"]
        if not isinstance(text, str) or not text or len(text.encode("utf-8")) > 31 or any(ord(c) < 32 or ord(c) == 127 for c in text):
            raise ControlError("Text must be 1..31 UTF8 bytes without controls")
    elif kind == "click":
        closed(value, {"type", "x", "y", "button", "geometry"})
        geometry(value["geometry"])
        integer(value["x"], 0, value["geometry"]["width"] - 1)
        integer(value["y"], 0, value["geometry"]["height"] - 1)
        if value["button"] not in ("left", "right"):
            raise ControlError("Unsupported pointer button")
    else:
        raise ControlError("Unknown basic input")
    return value


def frame(value: object) -> dict[str, Any]:
    closed(value, {"name", "capture_id", "presented_ms", *GEOMETRY_KEYS})
    if not isinstance(value["name"], str) or re.fullmatch(r"frame-[1-9][0-9]*\.png", value["name"]) is None:
        raise ControlError("Invalid frame basename")
    integer(value["capture_id"], 1, 2**53 - 1)
    integer(value["presented_ms"], 1, 2**53 - 1)
    geometry({k: value[k] for k in GEOMETRY_KEYS})
    return value


def state(value: object, *, session: str, pid: int) -> dict[str, Any]:
    closed(value, {"schema", "session", "pid", "window_id", "paused", "takeover_generation", "latest_frame", "error"})
    if value["schema"] != COMPUTER_TARGET or value["session"] != session or value["pid"] != pid:
        raise ControlError("Target/session identity differs")
    integer(value["window_id"], 0, 2**32 - 1)
    integer(value["takeover_generation"], 0, 2**53 - 1)
    if type(value["paused"]) is not bool or not isinstance(value["error"], str):
        raise ControlError("Invalid target health")
    if value["latest_frame"] is not None:
        frame(value["latest_frame"])
    return value


def receipt(value: object, *, identity: str, session: str) -> dict[str, Any]:
    closed(value, {"schema", "id", "session", "disposition", "emitted_events", "reason", "frame"})
    if value["schema"] != COMPUTER_RECEIPT or value["id"] != identity or value["session"] != session:
        raise ControlError("Receipt identity differs")
    if value["disposition"] not in ("delivered", "rejected", "partial", "unknown"):
        raise ControlError("Invalid delivery disposition")
    integer(value["emitted_events"], 0, 8)
    if value["disposition"] == "rejected" and value["emitted_events"] != 0:
        raise ControlError("Emitted input cannot be rejected as undelivered")
    if not isinstance(value["reason"], str):
        raise ControlError("Invalid receipt reason")
    if value["frame"] is not None:
        frame(value["frame"])
    return value


def finite_seconds(value: object, maximum: float) -> int | float:
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= maximum:
        raise ControlError("Invalid bounded wait")
    return value


def action_schema() -> dict[str, Any]:
    """The public proposal shape; only the runtime attaches pointer geometry."""
    def obj(properties, required=None):
        return {"type":"object", "properties":properties,
                "required":list(properties) if required is None else required,
                "additionalProperties":False}
    key_schema = {
        "type": "string",
        "description": "One printable ASCII character or a named key. CTRL, ALT, and SHIFT belong only in modifiers.",
        "anyOf": [
            {"enum": list(NAMED_KEYS)},
            # Python regex search can match $ before a final newline.
            {"type": "string", "maxLength": 1, "pattern": PRINTABLE_ASCII_KEY_PATTERN},
        ],
    }
    return {"oneOf":[
        obj({"type":{"const":"key"}, "key":key_schema,
             "modifiers":{"type":"array", "items":{"enum":["CTRL","ALT","SHIFT"]}, "uniqueItems":True, "maxItems":3}}),
        obj({"type":{"const":"text"}, "text":{"type":"string", "minLength":1, "maxLength":31}}),
        obj({"type":{"const":"click"}, "x":{"type":"integer","minimum":0,"maximum":16383},
             "y":{"type":"integer","minimum":0,"maximum":16383}, "button":{"enum":["left","right"]}}),
        obj({"type":{"const":"wait"}, "seconds":{"type":"number","minimum":0,"maximum":2}})
    ]}


def validate_actions(actions: object) -> list[dict[str, Any]]:
    """Validate public controls without inventing a geometry or semantic gate."""
    if type(actions) is not list or not 1 <= len(actions) <= 32:
        raise ControlError("Choose 1..32 basic operations")
    for action in actions:
        if type(action) is not dict:
            raise ControlError("Input must be an object")
        if action.get("type") == "wait":
            closed(action,{"type","seconds"}); finite_seconds(action["seconds"],2)
        elif action.get("type") == "click":
            closed(action,{"type","x","y","button"})
            integer(action["x"],0,16383); integer(action["y"],0,16383)
            if action["button"] not in ("left","right"):
                raise ControlError("Unsupported pointer button")
        else:
            validate_input(action)
    if sum(a["seconds"] for a in actions if a["type"] == "wait") > MAX_COMBINED_WAIT_SECONDS:
        raise ControlError("Combined waits exceed the 12-second budget inside the 14.75-second operation horizon")
    return actions


def wire_header(value: object) -> dict[str, Any]:
    closed(value,{"schema","kind","value","payload_bytes"})
    if value["schema"] != WIRE_SCHEMA or value["kind"] not in ("request","state","receipt") or type(value["value"]) is not dict:
        raise ControlError("Unsupported native wire packet")
    integer(value["payload_bytes"],0,MAX_FRAME_BYTES)
    if value["kind"] != "receipt" and value["payload_bytes"]:
        raise ControlError("Only a capture receipt may carry image bytes")
    return value


def encode_packet(kind: str, value: dict[str, Any], png: bytes = b"") -> bytes:
    import struct
    header=wire_header(dict(schema=WIRE_SCHEMA,kind=kind,value=value,payload_bytes=len(png)))
    data=canonical(header).encode("utf-8")
    if len(data)>MAX_HEADER_BYTES:
        raise ControlError("Native header exceeds its byte bound")
    return struct.pack("!I",len(data))+data+png


SOURCE_KEYS = {'schema', 'source_id', 'session', 'capture_id', 'sha256', 'media_type',
               'presented_ms', 'received_wall', *GEOMETRY_KEYS}


def source(value: object) -> dict[str, Any]:
    """Immutable captured-image provenance, never game truth or custody."""
    closed(value, SOURCE_KEYS)
    if (value['schema'] != COMPUTER_SOURCE or not isinstance(value['session'], str)
            or re.fullmatch('[0-9a-f]{32}', value['session']) is None):
        raise ControlError('Unsupported source contract')
    integer(value['capture_id'], 1, 2**53 - 1)
    if value['source_id'] != f"{value['session']}-{value['capture_id']}":
        raise ControlError('Source identity differs')
    if (not isinstance(value['sha256'], str) or re.fullmatch('[0-9a-f]{64}', value['sha256']) is None
            or value['media_type'] != 'image/png'):
        raise ControlError('Invalid image provenance')
    integer(value['presented_ms'], 1, 2**53 - 1)
    finite_seconds(value['received_wall'], 1e12)
    geometry({k:value[k] for k in GEOMETRY_KEYS})
    return value
