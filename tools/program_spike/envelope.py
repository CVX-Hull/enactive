"""Closed, offline-only program envelopes and bundle verification."""
import hashlib
import json
import re
import stat
from pathlib import PurePosixPath


CAPABILITY_VERSION = "pixel-abi/1"
CAPABILITIES = ("frame_info", "match", "pixels", "region_diff", "region_hash")
REASONS = frozenset({
    "completed", "precondition_failed", "unrecognized_screen",
    "high_risk_approval_needed", "budget_exhausted", "slot_unavailable", "error",
})
SUBMITTED = frozenset({
    "schema", "slug", "parent_revision", "summary", "scope", "entrypoint", "files",
    "tests", "declared_slots", "declared_budgets", "declared_risk_class",
    "evidence_facts", "host_capabilities",
})


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def canonical_ascii(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def closed(value, required, optional=()):
    require(type(value) is dict and set(required) <= value.keys() <= set(required) | set(optional),
            f"Expected fields {sorted(required)} and optional {sorted(optional)}")


def integer(value, low, high):
    return type(value) is int and low <= value <= high


def string(value, limit):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def slug(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", value) is not None


def strings(values, count, limit):
    return (type(values) is list and len(values) <= count
            and all(string(v, limit) for v in values) and len(set(values)) == len(values))


def bounded_json(value, limit):
    require(len(canonical(value)) <= limit, "JSON exceeds byte bound")


def validate_pin(pin):
    closed(pin, ("slug", "revision", "artifact_sha256"))
    require(slug(pin["slug"]) and isinstance(pin["revision"], str)
            and re.fullmatch(re.escape(pin["slug"]) + r"@v[1-9][0-9]*", pin["revision"])
            and digest(pin["artifact_sha256"]), "Invalid program pin")


def validate_input(value):
    closed(value, ("schema", "program_pin", "step_index", "frame", "objective", "delivered_knowledge",
                   "last_result", "budget_remaining", "state"))
    require(value["schema"] == "program-step-input/1", "Unsupported step input version")
    validate_pin(value["program_pin"])
    require(integer(value["step_index"], 0, 2**53 - 1), "Invalid step index")
    frame = value["frame"]
    closed(frame, ("source_id", "width", "height"))
    require(string(frame["source_id"], 128) and all(integer(frame[k], 1, 16384)
            for k in ("width", "height")), "Invalid frame metadata")
    require(string(value["objective"], 8192), "Invalid objective")
    knowledge = value["delivered_knowledge"]
    closed(knowledge, ("version", "commit", "repository_id", "articles", "facts", "history"))
    for key in ("version", "commit", "repository_id"):
        require(knowledge[key] is None or string(knowledge[key], 128), "Invalid knowledge pin")
    for key in ("articles", "facts", "history"):
        require(type(knowledge[key]) is dict, "Invalid knowledge object")
    bounded_json(knowledge, 256 * 1024)
    budgets = value["budget_remaining"]
    closed(budgets, ("steps", "wall_ms"))
    require(all(integer(v, 0, 2**53 - 1) for v in budgets.values()), "Invalid step budget")
    last = value["last_result"]
    if last is not None:
        optional = ("source_id", "width", "height", "image_unavailable", "operation_id", "reason")
        closed(last, ("schema", "status"), optional)
        require(last["schema"] == "player-computer-result/2" and string(last["status"], 32),
                "Unsupported last result")
        frame_keys = {"source_id", "width", "height"} & last.keys()
        if frame_keys:
            require(len(frame_keys) == 3 and string(last["source_id"], 128)
                    and all(integer(last[k], 1, 16384) for k in ("width", "height")),
                    "Invalid result frame")
        require("image_unavailable" not in last or type(last["image_unavailable"]) is bool,
                "Invalid result image flag")
        require("operation_id" not in last or string(last["operation_id"], 128), "Invalid result ID")
        require("reason" not in last or string(last["reason"], 512), "Invalid result reason")
    require(value["step_index"] != 0 or (last is None and value["state"] is None),
            "Initial step requires null result and state")
    bounded_json(last, 32 * 1024)
    bounded_json(value["state"], 4096)
    return value


def validate_action(action, frame):
    require(type(action) is dict, "Invalid basic action")
    kind = action.get("type")
    if kind == "key":
        closed(action, ("type", "key", "modifiers"))
        key = action["key"]
        require(type(key) is str and (len(key) == 1 and 32 <= ord(key) <= 126 or key in {
            "ENTER", "ESC", "UP", "DOWN", "LEFT", "RIGHT", "TAB", "BACKSPACE",
            "SPACE", "PAGEUP", "PAGEDOWN", "HOME", "END", "DELETE",
        }), "Invalid key")
        mods = action["modifiers"]
        require(strings(mods, 3, 5) and set(mods) <= {"CTRL", "ALT", "SHIFT"}, "Invalid modifiers")
    elif kind == "text":
        closed(action, ("type", "text"))
        value = action["text"]
        require(type(value) is str and 1 <= len(value.encode()) <= 31
                and all(ord(c) >= 32 and ord(c) != 127 for c in value), "Invalid text")
    elif kind == "wait":
        closed(action, ("type", "seconds"))
        seconds = action["seconds"]
        require(type(seconds) in (int, float) and 0 <= seconds <= 2, "Invalid wait")
    elif kind == "click":
        closed(action, ("type", "x", "y", "button"))
        require(action["button"] in ("left", "right") and integer(action["x"], 0, frame["width"] - 1)
                and integer(action["y"], 0, frame["height"] - 1), "Invalid click")
    else:
        raise ValueError("Unsupported basic action")


def yield_output(reason="unrecognized_screen"):
    return {"schema": "program-step-output/1", "kind": "yield", "reason_code": reason,
            "detail": reason.replace("_", " "), "emissions": {"intent": "Return control"}}


def validate_output(value, step, declared_slots=()):
    require(type(value) is dict and value.get("schema") == "program-step-output/1",
            "Unsupported step output version")
    keys = ("schema", "kind", "emissions")
    kind = value.get("kind")
    if kind == "actions":
        closed(value, (*keys, "actions", "source_id", "declared_risks", "state"))
        actions, risks, source = (value[k] for k in ("actions", "declared_risks", "source_id"))
        require(type(actions) is list and 1 <= len(actions) <= 32, "Expected 1..32 actions")
        require(type(risks) is list and len(risks) == len(actions)
                and all(r in ("low", "high") for r in risks), "Invalid declared risks")
        frame = step["frame"]
        require(source is None or source == frame["source_id"], "Invalid action source")
        for action in actions:
            validate_action(action, frame)
            require(action["type"] != "click" or source is not None, "Click requires frame source")
        require(sum(a["seconds"] for a in actions if a["type"] == "wait") <= 15, "Excessive waits")
    elif kind == "yield":
        closed(value, (*keys, "reason_code", "detail"), ("summary",))
        require(type(value["reason_code"]) is str and value["reason_code"] in REASONS
                and string(value["detail"], 512), "Invalid yield")
        require("summary" not in value or string(value["summary"], 2048), "Invalid summary")
    elif kind == "slot_request":
        closed(value, (*keys, "slot", "request", "state"))
        require(value["slot"] in declared_slots, "Undeclared slot")
        closed(value["request"], ("prompt",), ("region",))
        require(string(value["request"]["prompt"], 2048), "Invalid slot prompt")
        if "region" in value["request"]:
            region = value["request"]["region"]
            closed(region, ("x", "y", "width", "height"))
            require(all(integer(v, 0, 16384) for v in region.values())
                    and 0 < region["width"] <= step["frame"]["width"] - region["x"]
                    and 0 < region["height"] <= step["frame"]["height"] - region["y"], "Invalid slot region")
    else:
        raise ValueError("Unsupported step output kind")
    emissions = value["emissions"]
    closed(emissions, ("intent",), ("cites",))
    require(string(emissions["intent"], 512) and emissions["intent"].splitlines() == [emissions["intent"]],
            "Invalid intent")
    require(strings(emissions.get("cites", []), 16, 128), "Invalid citations")
    if "state" in value:
        bounded_json(value["state"], 4096)
    return yield_output("slot_unavailable") if kind == "slot_request" else value


def artifact_digest(submitted):
    return hashlib.sha256(canonical(submitted).encode()).hexdigest()


def safe_path(path):
    if not isinstance(path, str) or not path or "\\" in path:
        return False
    parts = PurePosixPath(path)
    return (not parts.is_absolute() and str(parts) == path and parts.parts
            and all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", p) for p in parts.parts)
            and "manifest.json" not in parts.parts)


def verify_bundle(root):
    require(stat.S_ISDIR(root.lstat().st_mode), "Bundle must be a directory")
    manifest_path = root / "manifest.json"
    require(stat.S_ISREG(manifest_path.lstat().st_mode) and manifest_path.stat().st_size <= 65536,
            "Invalid manifest file")
    manifest = json.loads(manifest_path.read_bytes(), object_pairs_hook=unique_object)
    closed(manifest, SUBMITTED | {"artifact_sha256"})
    submitted = {k: manifest[k] for k in SUBMITTED}
    require(manifest["schema"] == "curator-program/1" and slug(manifest["slug"]), "Unsupported bundle")
    require(manifest["artifact_sha256"] == artifact_digest(submitted), "Artifact digest mismatch")
    require(string(manifest["summary"], 512) and (manifest["parent_revision"] is None or (
        type(manifest["parent_revision"]) is str and re.fullmatch(
            re.escape(manifest["slug"]) + r"@v[1-9][0-9]*", manifest["parent_revision"]))),
        "Invalid bundle identity")
    closed(manifest["scope"], ("game",))
    require(slug(manifest["scope"]["game"]), "Invalid scope")
    closed(manifest["declared_budgets"], ("steps", "wall_ms"))
    require(all(integer(v, 1, 10000) for v in manifest["declared_budgets"].values())
            and manifest["declared_risk_class"] in ("high", "low")
            and strings(manifest["evidence_facts"], 128, 128)
            and strings(manifest["declared_slots"], 16, 64), "Invalid declarations")
    host = manifest["host_capabilities"]
    closed(host, ("host_capability_version", "functions", "templates"))
    require(host["host_capability_version"] == CAPABILITY_VERSION
            and strings(host["functions"], len(CAPABILITIES), 32)
            and set(host["functions"]) <= set(CAPABILITIES), "Unknown host capabilities")
    require(type(host["templates"]) is dict and len(host["templates"]) <= 32, "Invalid templates")
    entries = {}
    total = 0
    for field in ("files", "tests"):
        require(type(manifest[field]) is list and len(manifest[field]) <= 128, "Invalid file list")
        previous = ""
        for entry in manifest[field]:
            closed(entry, ("path", "sha256", "bytes"))
            path = entry["path"]
            require(safe_path(path) and previous < path and path not in entries and digest(entry["sha256"])
                    and integer(entry["bytes"], 0, 4 * 1024 * 1024), "Invalid file entry")
            require(path.startswith("tests/") == (field == "tests"), "Invalid test placement")
            entries[path] = entry
            total += entry["bytes"]
            previous = path
    require(total <= 16 * 1024 * 1024 and safe_path(manifest["entrypoint"])
            and manifest["entrypoint"] in entries and not manifest["entrypoint"].startswith("tests/"),
            "Invalid entrypoint or bundle size")
    for key, path in host["templates"].items():
        require(string(key, 64) and safe_path(path) and path in entries and path.endswith(".png")
                and not path.startswith("tests/"), "Template is not a pinned asset")
    payload = {}
    for path in root.rglob("*"):
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        relative = path.relative_to(root).as_posix()
        require(stat.S_ISREG(mode) and path.stat().st_nlink == 1, "Bundle entry is not a regular file")
        if relative == "manifest.json":
            continue
        require(relative in entries and path.stat().st_size == entries[relative]["bytes"],
                "Unexpected file or size mismatch")
        data = path.read_bytes()
        require(hashlib.sha256(data).hexdigest() == entries[relative]["sha256"], "File digest mismatch")
        payload[relative] = data
    require(payload.keys() == entries.keys(), "Missing bundle files")
    return manifest, payload


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON field")
    return obj
