"""Declarative editorial_plan/1 schema, loader, and episode_direction/2 compiler."""

from __future__ import annotations

from collections.abc import Mapping
import copy
import json
import os
from pathlib import Path
import re
import wave

from .audio_mixer import validate_speech_gains
from .evidence_adapter import (
    historical_quote_sources,
    index_operations,
    load_ref_index,
    lookup_session_capture,
    resolve_historical_sessions,
    verify_receipt_file,
)
from .media_probe import measure_text_width, video_has_audio
from .schema import (
    CAMERA_VERBS,
    ENTITY_ID,
    FORMATS,
    FPS,
    PANEL_VIDEO_FIELDS,
    POLARITIES,
    SAMPLE_RATE,
    SHOT_KINDS,
    SUBTITLE,
    TRANSITIONS,
    ContractError,
    fields,
    local_path,
    nonempty,
    number,
    read_document,
    records,
    require,
    sha256,
    validate_contestant,
    validate_entity_registry,
    validate_episode_direction,
    validate_exposition_policy,
    validate_map_environment,
    validate_panel_brief,
    validate_video_audit_receipt,
    validate_video_playback,
    write_json,
)
from .speech_synthesis import FREEZE_SCHEMA

EDITORIAL_PLAN_SCHEMA = "editorial_plan/1"
SOURCE_MODES = frozenset({"historical", "derived", "synthetic_fixture"})
_DEFAULT_BANDS = {"nocturne": [12, 128], "daylight": [75, 225]}


def _bezier_curve(a, b, bend: float, steps: int = 8) -> list[list[float]]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    c = (a[0] + dx / 3 - dy * bend, a[1] + dy / 3 + dx * bend)
    d = (a[0] + 2 * dx / 3 - 0.6 * dy * bend, a[1] + 2 * dy / 3 + 0.6 * dx * bend)
    return [
        [
            (1 - u) ** 3 * a[i]
            + 3 * (1 - u) ** 2 * u * c[i]
            + 3 * (1 - u) * u * u * d[i]
            + u ** 3 * b[i]
            for i in range(2)
        ]
        for u in (j / steps for j in range(steps + 1))
    ]


def _resolve_plan_path(raw: str | Path, root: Path) -> Path:
    return Path(local_path(str(raw), root, contain=True))


def _resolve_clock(value):
    if isinstance(value, str) and re.search(r"\d", value) and "T" not in value:
        parts = list(map(int, re.findall(r"\d+", value)))
        if len(parts) == 4:
            day, hour, minute, second = parts
            return (day - 1) * 86400 + hour * 3600 + minute * 60 + second
    return value


def _make_anchor(turn_id: str, edge: str = "turn_start", offset_s: float = 0, **extra) -> dict:
    return {"turn_id": turn_id, "edge": edge, "offset_s": offset_s, **extra}


def _find_word_bounded(haystack: str, needle: str) -> int:
    if not needle:
        return -1
    prefix = r"(?<!\w)" if needle[0].isalnum() else ""
    suffix = r"(?!\w)" if needle[-1].isalnum() else ""
    match = re.search(prefix + re.escape(needle) + suffix, haystack)
    return match.start() if match else -1


def _find_word_index(words: list[dict], phrase: str, turn_id: str) -> int:
    tokens = [word["word"].strip(".,:;?!").lower() for word in words]
    needle = phrase.lower().split()
    require(bool(needle), f"{turn_id}: empty word anchor phrase")
    for idx in range(len(tokens) - len(needle) + 1):
        if tokens[idx:idx + len(needle)] == needle:
            return idx
    raise ContractError(f"{turn_id}: word anchor phrase not found: {phrase!r}")


def _build_subtitles(
    turn_id: str,
    words: list[dict],
    policy: Mapping[str, object],
    *,
    speaker_role: str | None = None,
    speaker_name: str | None = None,
) -> list[dict]:
    size = int(policy.get("font_size", 26))
    font_path = policy.get("font_path")
    width = int(policy.get("max_width_px", SUBTITLE[2] - SUBTITLE[0] - 96))
    pause_break_s = float(policy.get("pause_break_s", 0.65))
    no_break_tokens = set(policy.get("no_break_tokens", ()))
    groups = []
    start = 0
    while start < len(words):
        chunk = []
        end = start
        for idx in range(start, len(words)):
            candidate = " ".join([*chunk, words[idx]["word"]])
            if measure_text_width(candidate, size, font_path) > width:
                break
            if chunk and words[idx]["start_s"] - words[idx - 1]["end_s"] > pause_break_s:
                break
            chunk.append(words[idx]["word"])
            end = idx + 1
            if re.search(r"[.!?][”\"]?$", chunk[-1]) and chunk[-1] not in no_break_tokens:
                break
        require(end > start, f"{turn_id}: subtitle word too wide")
        if end < len(words) and not re.search(r"[.!?]$", chunk[-1]):
            for idx in range(end - 1, start + max(3, len(chunk) // 2) - 1, -1):
                if words[idx]["word"].endswith((",", ";", ":")):
                    end = idx + 1
                    break
        while end < len(words) and end > start + 1 and words[end - 1]["word"].lower() in {"a", "an", "the"}:
            end -= 1
        if len(words) - end == 1 and end > start + 3:
            end -= 2
        entry = {
            "start_anchor": _make_anchor(turn_id, "word_start", word_index=start),
            "end_anchor": _make_anchor(turn_id, "word_end", word_index=end - 1),
            "text": " ".join(word["word"] for word in words[start:end]),
            "turn_id": turn_id,
        }
        if speaker_role is not None:
            entry["speaker_role"] = speaker_role
        if speaker_name is not None:
            entry["speaker_name"] = speaker_name
        groups.append(entry)
        start = end
    return groups


def validate_editorial_plan(plan: Mapping[str, object]) -> None:
    """Validate structural requirements of an ``editorial_plan/1`` document."""
    fields(plan, ("schema", "format_profile", "exposition_policy", "contestant", "speakers", "shots"),
           "editorial plan")
    require(plan["schema"] == EDITORIAL_PLAN_SCHEMA, "unsupported editorial plan schema")
    require(plan.get("source_mode", "historical") in SOURCE_MODES,
            f"invalid editorial source_mode {plan.get('source_mode')!r}")
    profile = plan["format_profile"]
    require((profile.get("kind") if isinstance(profile, dict) else profile) in FORMATS,
            "invalid format profile")
    validate_exposition_policy(plan["exposition_policy"])
    validate_contestant(plan["contestant"])
    speakers = plan["speakers"]
    fields(speakers, (), "speakers")
    for speaker_id, speaker in speakers.items():
        fields(speaker, ("role",), speaker_id)
        require(speaker["role"] in {"narrator", "contestant"}, f"invalid speaker role {speaker_id}")
    require(sorted(s["role"] for s in speakers.values()) == ["contestant", "narrator"],
            "declare one narrator and one contestant")
    has_script = nonempty(plan.get("script_path")) or isinstance(plan.get("script"), dict)
    has_turns = isinstance(plan.get("speech_turns"), list)
    require(has_script != has_turns, "editorial plan requires exactly one of script/script_path or speech_turns")
    if has_script:
        require(nonempty(plan.get("freeze_path")) or isinstance(plan.get("freeze"), dict),
                "script-backed editorial plan requires freeze or freeze_path")
    shots = records(plan["shots"], "shots", "shot_id")
    require(bool(shots), "editorial plan requires at least one shot")
    for shot in shots:
        fields(shot, ("kind", "start"), shot["shot_id"])
        require(shot["kind"] in SHOT_KINDS, f"{shot['shot_id']}: invalid shot kind {shot['kind']!r}")
        if "transition_in" in shot:
            require(shot["transition_in"] in TRANSITIONS, f"{shot['shot_id']}: invalid transition_in")
        if "camera_verb" in shot:
            require(shot["camera_verb"] in CAMERA_VERBS, f"{shot['shot_id']}: invalid camera_verb")
        if "polarity" in shot and shot["polarity"] is not None:
            require(shot["polarity"] in POLARITIES, f"{shot['shot_id']}: invalid polarity")
    if "speech_gains_db" in plan and plan["speech_gains_db"] is not None:
        require(isinstance(plan["speech_gains_db"], Mapping), "speech_gains_db must be an object")


class _MapResolver:
    """Resolve declarative world points, cubic Bezier curves, and composed paths."""

    def __init__(self, spec: Mapping[str, object] | None):
        self.spec = dict(spec or {})
        self.points: dict[str, list[float]] = {
            key: list(value) for key, value in self.spec.get("points", {}).items()
        }
        self.curves: dict[str, list[list[float]]] = {}
        for name, curve in self.spec.get("curves", {}).items():
            a = self.point(curve["from"])
            b = self.point(curve["to"])
            bend = number(curve.get("bend", 0.0), f"curve {name} bend")
            steps = int(curve.get("steps", 8))
            require(steps >= 1, f"curve {name} steps must be >= 1")
            self.curves[name] = _bezier_curve(a, b, bend, steps)
        self.paths: dict[str, list[list[float]]] = {}
        for name, path_spec in self.spec.get("paths", {}).items():
            self.paths[name] = self.resolve_path(path_spec)

    def point(self, ref) -> list[float]:
        if isinstance(ref, str):
            require(ref in self.points, f"unknown map point {ref!r}")
            return list(self.points[ref])
        require(isinstance(ref, (list, tuple)) and len(ref) == 2, f"invalid map coordinate {ref!r}")
        return [number(ref[0], "map x"), number(ref[1], "map y")]

    def _slice_seq(self, seq: list[list[float]], item: Mapping[str, object]) -> list[list[float]]:
        pts = list(reversed(seq)) if item.get("reverse") else list(seq)
        if "slice" in item:
            sl = item["slice"]
            require(isinstance(sl, list) and len(sl) in (2, 3), f"invalid path slice {sl!r}")
            start, stop = sl[0], sl[1]
            step = sl[2] if len(sl) == 3 else None
            pts = pts[start:stop:step]
        return [list(p) for p in pts]

    def resolve_path(self, path_spec) -> list[list[float]]:
        if isinstance(path_spec, str):
            if path_spec in self.paths:
                return [list(p) for p in self.paths[path_spec]]
            if path_spec in self.curves:
                return [list(p) for p in self.curves[path_spec]]
            raise ContractError(f"unknown map path or curve {path_spec!r}")
        require(isinstance(path_spec, list) and bool(path_spec), "map path must be a non-empty array")
        out: list[list[float]] = []
        for item in path_spec:
            if isinstance(item, dict):
                if "curve" in item:
                    name = item["curve"]
                    require(name in self.curves, f"unknown map curve {name!r}")
                    out.extend(self._slice_seq(self.curves[name], item))
                elif "path" in item:
                    name = item["path"]
                    require(name in self.paths, f"unknown map path {name!r}")
                    out.extend(self._slice_seq(self.paths[name], item))
                elif "point" in item:
                    out.append(self.point(item["point"]))
                else:
                    raise ContractError(f"unsupported map path entry {item!r}")
            else:
                out.append(self.point(item))
        return out

    def roads(self) -> list[dict]:
        return [
            {"kind": road["kind"], "points": self.resolve_path(road["points"])}
            for road in self.spec.get("roads", [])
        ]

    def regions(self) -> list[dict]:
        return copy.deepcopy(self.spec.get("regions", []))


def compile_editorial_plan(
    plan: str | Path | Mapping[str, object],
    *,
    asset_root: str | Path | None = None,
    archive_index: Path | None = None,
) -> tuple[dict, dict | None, dict[str, float]]:
    """Compile an ``editorial_plan/1`` document into ``episode_direction/2``.

    Returns ``(direction, measurements, speech_gains_db)``.
    Historical gameplay captures strictly require indexed ``historical_sessions``
    verified through ``harness.historical``.
    """
    source_path = Path(plan).resolve() if isinstance(plan, (str, Path)) else None
    data = copy.deepcopy(read_document(plan))
    validate_editorial_plan(data)
    source_mode = data.get("source_mode", "historical")
    root = Path(asset_root).resolve() if asset_root is not None else (
        source_path.parent if source_path is not None else Path.cwd()
    )
    assets = dict(data.get("assets") or {})
    if assets.get("clip_root"):
        raw_clip_root = Path(assets["clip_root"])
        clip_root = raw_clip_root.resolve() if raw_clip_root.is_absolute() else (root / raw_clip_root).resolve()
        require(clip_root.is_relative_to(root), f"clip_root escapes asset_root {root}: {assets['clip_root']}")
    else:
        clip_root = root
    excluded = {tuple(map(str, pair)) for pair in assets.get("excluded_captures", ())}
    default_crop = assets.get("gameplay_crop")

    session_receipts: dict[str, dict[str, dict[str, str]]] = {}
    session_dirs: list[Path] = []
    historical_quotes: dict[str, str] = {}
    ambiguous_hist_quotes: set[str] = set()
    if data.get("historical_sessions"):
        require(isinstance(data["historical_sessions"], Mapping), "historical_sessions must be an object")
        for raw_dir in data["historical_sessions"].values():
            cand = Path(raw_dir)
            session_dirs.append(cand.resolve() if cand.is_absolute() else (root / cand).resolve())
        session_receipts = resolve_historical_sessions(
            data["historical_sessions"], root=root, index=archive_index,
        )
        if source_mode == "historical":
            for sess_label, raw_dir in data["historical_sessions"].items():
                cand = Path(raw_dir)
                target = cand.resolve() if cand.is_absolute() else (root / cand).resolve()
                for q_ref, q_text in historical_quote_sources(
                    target, session_label=sess_label, index=archive_index,
                ).items():
                    if q_ref in ambiguous_hist_quotes:
                        continue
                    if q_ref in historical_quotes and historical_quotes[q_ref] != q_text:
                        ambiguous_hist_quotes.add(q_ref)
                        del historical_quotes[q_ref]
                    else:
                        historical_quotes[q_ref] = q_text
    all_session_receipts: dict[str, dict[str, str]] = {}
    verified_by_path: dict[str, tuple[str, dict[str, str]]] = {}
    session_labels_by_path: dict[str, set[str]] = {}
    verified_op_receipts: dict[str, dict[str, str]] = {}
    ambiguous_bare_op_refs: set[str] = set()
    for session_label, session_map in session_receipts.items():
        for ref, row in session_map.items():
            require(ref not in all_session_receipts or all_session_receipts[ref] == row,
                    f"inconsistent historical session receipt {ref}")
            all_session_receipts[ref] = row
            verified_by_path[row["path"]] = (ref, row)
            session_labels_by_path.setdefault(row["path"], set()).add(session_label)
            op_receipt = {"path": row["path"], "sha256": row["sha256"]}
            # Session-qualified operation refs stay unique within each session store.
            for op_key in (
                f"op:{session_label}:{row['operation_id']}",
                *((f"op:{session_label}:{row['seq']}",) if "seq" in row else ()),
            ):
                require(
                    op_key not in verified_op_receipts or verified_op_receipts[op_key] == op_receipt,
                    f"inconsistent historical operation receipt {op_key}",
                )
                verified_op_receipts[op_key] = op_receipt
            # Bare op:<operation_id> may repeat across distinct session stores; mark it
            # ambiguous and reject only when a plan actually cites it.
            bare_key = f"op:{row['operation_id']}"
            if bare_key in ambiguous_bare_op_refs:
                continue
            if bare_key in verified_op_receipts and verified_op_receipts[bare_key] != op_receipt:
                ambiguous_bare_op_refs.add(bare_key)
                del verified_op_receipts[bare_key]
            else:
                verified_op_receipts[bare_key] = op_receipt
    verified_op_refs = set(verified_op_receipts)
    capture_inodes: set[tuple[int, int]] = set()
    if source_mode == "historical":
        for cap_path in verified_by_path:
            try:
                cap_stat = os.stat(cap_path)
            except OSError as exc:
                raise ContractError(f"verified historical capture missing or unreadable: {cap_path}: {exc}") from exc
            capture_inodes.add((cap_stat.st_dev, cap_stat.st_ino))

    def assert_not_capture_alias(candidate: Path, label: str) -> None:
        try:
            cand_stat = os.stat(candidate)
            with open(candidate, "rb") as _probe:
                _probe.read(1)
        except OSError as exc:
            raise ContractError(f"{label}: file missing or unreadable: {candidate}: {exc}") from exc
        require(
            str(candidate) not in verified_by_path
            and (cand_stat.st_dev, cand_stat.st_ino) not in capture_inodes
            and not _is_in_session_dir(candidate),
            f"{label}: cannot reference or alias a capture",
        )

    references: dict[str, dict] = {}
    if data.get("ref_index") is not None:
        references = dict(data["ref_index"].get("references", data["ref_index"]))
    elif nonempty(data.get("ref_index_path")):
        references = load_ref_index(data["ref_index_path"], root=root)
    operations = index_operations(references)

    registry = None
    if data.get("entity_registry") is not None:
        registry = data["entity_registry"]
    elif nonempty(data.get("entity_registry_path")):
        registry = read_document(_resolve_plan_path(data["entity_registry_path"], root))
    if registry is not None:
        validate_entity_registry(registry)

    raw_briefs: dict = {}
    if data.get("panel_briefs") is not None:
        raw_briefs = dict(data["panel_briefs"].get("panels", data["panel_briefs"]))
    elif nonempty(data.get("panel_briefs_path")):
        loaded = read_document(_resolve_plan_path(data["panel_briefs_path"], root))
        raw_briefs = dict(loaded.get("panels", loaded))

    raw_clips: dict = {}
    if data.get("clip_manifest") is not None:
        raw_clips = dict(data["clip_manifest"].get("clips", data["clip_manifest"]))
    elif nonempty(data.get("clip_manifest_path")):
        loaded = read_document(_resolve_plan_path(data["clip_manifest_path"], root))
        raw_clips = dict(loaded.get("clips", loaded))

    receipts: dict[str, dict[str, str]] = {}

    def check_not_excluded(row_path: str, source_id: str, label: str) -> None:
        cap_suffix = source_id.rsplit("-", 1)[-1]
        for sess_label in sorted(session_labels_by_path.get(row_path, ())):
            require(
                (sess_label, source_id) not in excluded
                and (sess_label, cap_suffix) not in excluded,
                f"{label}: excluded capture ({sess_label}, {cap_suffix})",
            )

    def lock(ref: str, path: str | Path, digest: str | None = None, *, base: Path | None = None,
             kind: str | None = None) -> str:
        verified = verify_receipt_file(path, base or root, digest)
        if kind is not None:
            verified = {**verified, "kind": kind}
        existing = receipts.get(ref)
        if existing is not None:
            require(
                existing["path"] == verified["path"] and existing["sha256"] == verified["sha256"]
                and (kind is None or existing.get("kind") in (None, kind)),
                f"inconsistent receipt {ref}",
            )
            if kind is not None and "kind" not in existing:
                existing["kind"] = kind
        else:
            receipts[ref] = verified
        return ref

    def capture_receipt(session: str, capture: str | int) -> tuple[str, str, object]:
        capture_str = str(capture)
        require((session, capture_str) not in excluded, f"excluded capture ({session}, {capture_str})")
        require(bool(session_receipts),
                f"capture ({session}, {capture_str}) requires indexed historical_sessions")
        src_ref, verified_row = lookup_session_capture(session_receipts, session, capture_str)
        check_not_excluded(verified_row["path"], verified_row["source_id"], f"capture ({session}, {capture_str})")
        verified = {"path": verified_row["path"], "sha256": verified_row["sha256"]}
        ref = src_ref
        game_time = None
        if (session, capture_str) in operations:
            op_ref, record = operations[(session, capture_str)]
            source = json.loads(record["text"])["source"]
            require(
                source["source_id"] == verified_row["source_id"]
                and source["sha256"] == verified_row["sha256"],
                f"ref_index mismatch for historical capture ({session}, {capture_str})",
            )
            if source_mode == "historical":
                allowed_for_row = {
                    f"op:{verified_row['operation_id']}",
                    f"op:{session}:{verified_row['operation_id']}",
                }
                if "seq" in verified_row:
                    allowed_for_row.add(f"op:{session}:{verified_row['seq']}")
                require(
                    op_ref in allowed_for_row and op_ref not in ambiguous_bare_op_refs,
                    f"ref_index operation {op_ref} does not match capture ({session}, {capture_str}) "
                    f"operation {verified_row['operation_id']}",
                )
            ref = op_ref
            game_time = record.get("game_time")
        require(ref not in receipts or receipts[ref] == verified, f"inconsistent receipt {ref}")
        receipts[ref] = verified
        return ref, verified["path"], game_time

    def capture_receipt_from_path(raw: str) -> str:
        file = Path(raw)
        session = file.parent.parent.name.rsplit("-", 1)[-1]
        capture_id = file.stem.rsplit("-", 1)[-1]
        return capture_receipt(session, capture_id)[0]

    def resolve_panel(panel_id: str) -> Path:
        panel_map = assets.get("panel_map") or {}
        if panel_id in panel_map:
            return _resolve_plan_path(panel_map[panel_id], root)
        template = assets.get("panel_template")
        require(nonempty(template), f"panel {panel_id!r} missing from assets.panel_map and no panel_template set")
        rel = template.format(panel=panel_id)
        return _resolve_plan_path(rel, root)

    def resolve_ambience(source_key: str) -> str:
        overrides = assets.get("ambience_map") or {}
        if source_key in overrides:
            return str(_resolve_plan_path(overrides[source_key], root))
        amb_dir = assets.get("ambience_dir")
        require(nonempty(amb_dir), f"ambience {source_key!r} missing from assets.ambience_map and no ambience_dir")
        return str(_resolve_plan_path(Path(amb_dir) / f"{source_key}.mp3", root))

    def resolve_foley(foley_key: str) -> str:
        mapping = assets.get("foley_paths") or {}
        if foley_key in mapping:
            return str(_resolve_plan_path(mapping[foley_key], root))
        return str(_resolve_plan_path(foley_key, root))

    def resolve_portrait(key: str) -> str:
        mapping = assets.get("portrait_paths") or {}
        if key in mapping:
            return str(_resolve_plan_path(mapping[key], root))
        return str(_resolve_plan_path(key, root))

    def _is_in_session_dir(resolved: Path) -> bool:
        return any(resolved.is_relative_to(base) for base in session_dirs)

    def require_historical_capture(raw_path: str | Path, label: str) -> str:
        try:
            resolved = _resolve_plan_path(raw_path, root)
        except OSError as exc:
            raise ContractError(f"{label}: cannot resolve historical capture {raw_path}: {exc}") from exc
        hit = verified_by_path.get(str(resolved))
        require(hit is not None,
                f"{label}: historical gameplay capture is not verified by historical_sessions: {resolved}")
        ref, row = hit
        check_not_excluded(row["path"], row["source_id"], label)
        verified = verify_receipt_file(row["path"], Path(row["path"]).parent, row["sha256"])
        require(ref not in receipts or receipts[ref] == verified, f"inconsistent receipt {ref}")
        receipts[ref] = verified
        return ref

    def lock_extra(ref: str, path: str | Path, digest: str | None = None) -> str:
        if source_mode == "historical":
            require(not ref.startswith(("source:", "op:")),
                    f"extra_receipts cannot self-attest historical capture ref {ref}")
            resolved = _resolve_plan_path(path, root)
            require(str(resolved) not in verified_by_path and not _is_in_session_dir(resolved),
                    f"extra_receipts cannot self-attest historical session file {resolved}")
        return lock(ref, path, digest)

    extra = data.get("extra_receipts") or {}
    if isinstance(extra, list):
        for item in extra:
            fields(item, ("ref", "path"), "extra receipt")
            lock_extra(item["ref"], item["path"], item.get("sha256"))
    elif isinstance(extra, dict):
        for ref, item in extra.items():
            if isinstance(item, dict):
                lock_extra(ref, item["path"], item.get("sha256"))
            else:
                lock_extra(ref, item)

    speakers = data["speakers"]
    if source_mode == "historical":
        require(not data.get("speech_sources"), "historical mode cannot supply self-attested speech_sources")
        speech_sources = {}
    else:
        speech_sources = dict(data.get("speech_sources") or {})
    subtitle_policy = dict(data.get("subtitle_policy") or {})
    generate_subtitles = "subtitles" not in data and bool(subtitle_policy.get("generate", True))
    if subtitle_policy.get("font_path"):
        subtitle_policy["font_path"] = str(_resolve_plan_path(subtitle_policy["font_path"], root))

    turns_list: list[dict] = []
    turn_index: dict[str, dict] = {}
    turn_ids_seen: set[str] = set()
    tags_seen: set[str] = set()
    scene_meta: dict[str, dict] = {}
    words_by_id: dict[str, list[dict]] = {}
    measurements: dict[str, dict] | None = {}
    captions: list[dict] = []
    total_samples = 0
    previous = None

    def accumulate_timing(entry: dict, duration_s: float) -> None:
        nonlocal total_samples, previous
        samples = round(duration_s * SAMPLE_RATE)
        before = round(entry["pause_before_s"] * SAMPLE_RATE)
        if previous and previous["speaker"] != entry["speaker"]:
            before = max(before, round(0.35 * SAMPLE_RATE) - round(previous["pause_after_s"] * SAMPLE_RATE))
        total_samples += before + samples + round(entry["pause_after_s"] * SAMPLE_RATE)
        previous = entry

    def register_turn(turn_id: str, entry: dict, scene_info: dict, words: list[dict] | None,
                      duration_s: float | None, tag: str | None = None):
        require(turn_id not in turn_ids_seen, f"duplicate speech turn ID {turn_id!r}")
        require(turn_id not in tags_seen, f"speech turn ID {turn_id!r} collides with an existing tag")
        turn_ids_seen.add(turn_id)
        turns_list.append(entry)
        turn_index[turn_id] = entry
        scene_meta[turn_id] = scene_info
        if tag is not None:
            require(nonempty(tag), f"{turn_id}: blank turn tag")
            require(tag not in turn_ids_seen and tag not in tags_seen,
                    f"{turn_id}: turn tag {tag!r} collides with an existing turn ID or tag")
            tags_seen.add(tag)
            turn_index[tag] = entry
            scene_meta[tag] = scene_info
        if words is not None:
            words_by_id[turn_id] = words
        if duration_s is not None and words is not None and measurements is not None:
            measurements[turn_id] = {"duration_s": duration_s, "words": words}
            accumulate_timing(entry, duration_s)
        elif duration_s is not None and measurements is None:
            accumulate_timing(entry, duration_s)
        if generate_subtitles and words is not None:
            role = speakers[entry["speaker"]]["role"]
            s_name = (
                data["contestant"]["display_name"]
                if role == "contestant"
                else speakers[entry["speaker"]].get("display_name", "Narrator")
            )
            captions.extend(_build_subtitles(
                turn_id, words, subtitle_policy, speaker_role=role, speaker_name=s_name,
            ))

    if nonempty(data.get("script_path")) or isinstance(data.get("script"), dict):
        script = data["script"] if isinstance(data.get("script"), dict) else read_document(
            _resolve_plan_path(data["script_path"], root)
        )
        freeze = data["freeze"] if isinstance(data.get("freeze"), dict) else read_document(
            _resolve_plan_path(data["freeze_path"], root)
        )
        require(freeze.get("schema") == FREEZE_SCHEMA,
                f"unsupported freeze schema {freeze.get('schema')!r}; expected {FREEZE_SCHEMA}")
        freeze_root = root if isinstance(data.get("freeze"), dict) else _resolve_plan_path(
            data["freeze_path"], root
        ).parent
        script_turns = [(sc, t) for sc in script["scenes"] for t in sc["speech_turns"]]
        for (sc, turn), frozen in zip(script_turns, freeze["turns"], strict=True):
            turn_id = turn["turn_id"]
            speaker = turn["speaker"]
            require((turn_id, speaker) == (frozen["turn_id"], frozen["speaker"]),
                    f"{turn_id}: frozen speech order differs from script")
            if "voice_id" in speakers[speaker]:
                require(frozen["voice_id"] == speakers[speaker]["voice_id"], f"{turn_id}: frozen voice differs")
            if "model_id" in freeze:
                require(frozen["model_id"] == freeze["model_id"], f"{turn_id}: frozen model differs")
            if speakers[speaker]["role"] == "contestant":
                if source_mode == "historical":
                    ref = turn.get("source_ref")
                    require(
                        turn.get("verbatim") is True and nonempty(ref) and ref in historical_quotes,
                        f"{turn_id}: historical contestant quote cannot be verified from inline plan/ref_index",
                    )
                    sealed = historical_quotes[ref]
                    pos = _find_word_bounded(sealed, turn["text"])
                    require(pos >= 0, f"{turn_id}: historical contestant quote differs from verified source {ref}")
                    matched = sealed[pos:pos + len(turn["text"])]
                    require(ref not in speech_sources or speech_sources[ref] == matched,
                            f"{turn_id}: conflicting quote text for {ref}")
                    speech_sources[ref] = matched
                else:
                    ref = turn["source_ref"]
                    if ref not in speech_sources:
                        sealed = references[ref.split("@")[0]]["text"]
                        pos = _find_word_bounded(sealed, turn["text"])
                        require(turn["verbatim"] and pos >= 0, f"{turn_id}: sealed quote differs")
                        speech_sources[ref] = sealed[pos:pos + len(turn["text"])]
            wav = _resolve_plan_path(frozen["wav_path"], freeze_root)
            timing = _resolve_plan_path(frozen["words_path"], freeze_root)
            measured = read_document(timing)
            require(measured["text"] == turn["text"], f"{turn_id}: frozen speech text differs")
            with wave.open(str(wav)) as stream:
                samples = stream.getnframes()
                duration = samples / SAMPLE_RATE
                require(
                    stream.getframerate() == SAMPLE_RATE
                    and round(duration, 4) == round(frozen["duration_s"], 4)
                    and round(measured.get("duration_s", duration), 4) == round(duration, 4),
                    f"{turn_id}: WAV timing differs",
                )
            words = list(measured["words"])
            require(
                sha256(wav) == frozen["wav_sha256"]
                and measured["turn_id"] == turn_id
                and len(words) == frozen["word_count"],
                f"{turn_id}: freeze differs",
            )
            if words[-1]["end_s"] > duration:
                require(round(words[-1]["end_s"], 4) == round(duration, 4),
                        f"{turn_id}: final word extends past audio")
                words[-1] = {**words[-1], "end_s": duration}
            entry = {
                **turn,
                "id": turn_id,
                "audio_path": str(wav),
                "word_timestamps_path": str(timing),
            }
            auto_tag = turn_id.split("_")[0] if "_" in turn_id else None
            register_turn(turn_id, entry, sc, words, duration, tag=auto_tag)
    else:
        inline_measurements = data.get("measurements")
        if inline_measurements is None:
            measurements = None
        for turn in records(data["speech_turns"], "speech turns", "id"):
            turn_id = turn["id"]
            speaker = turn["speaker"]
            audio_path = str(_resolve_plan_path(turn["audio_path"], root))
            timing_path = str(_resolve_plan_path(turn["word_timestamps_path"], root))
            timing = read_document(timing_path)
            words = timing["words"] if isinstance(timing, dict) else timing
            duration = None
            if inline_measurements is not None and turn_id in inline_measurements:
                duration = float(inline_measurements[turn_id]["duration_s"])
                words = list(inline_measurements[turn_id]["words"])
            elif measurements is not None or Path(audio_path).suffix.lower() == ".wav":
                with wave.open(audio_path) as stream:
                    duration = stream.getnframes() / SAMPLE_RATE
            entry = {
                **turn,
                "audio_path": audio_path,
                "word_timestamps_path": timing_path,
            }
            scene_info = {
                "scene_id": turn.get("scene_id", "default"),
                "polarity": turn.get("polarity", "nocturne"),
                "hud_lighting": turn.get("hud_lighting", "Editorial setup"),
                "hud_weather": turn.get("hud_weather", "Editorial setup"),
            }
            if speakers[speaker]["role"] == "contestant":
                if source_mode == "historical":
                    ref = turn.get("source_ref")
                    require(
                        turn.get("verbatim") is True and nonempty(ref) and ref in historical_quotes,
                        f"{turn_id}: historical contestant quote cannot be verified from inline plan/ref_index",
                    )
                    sealed = historical_quotes[ref]
                    pos = _find_word_bounded(sealed, turn["text"])
                    require(pos >= 0, f"{turn_id}: historical contestant quote differs from verified source {ref}")
                    matched = sealed[pos:pos + len(turn["text"])]
                    require(ref not in speech_sources or speech_sources[ref] == matched,
                            f"{turn_id}: conflicting quote text for {ref}")
                    speech_sources[ref] = matched
                elif turn.get("source_ref"):
                    ref = turn["source_ref"]
                    if ref not in speech_sources and ref.split("@")[0] in references:
                        sealed = references[ref.split("@")[0]]["text"]
                        pos = _find_word_bounded(sealed, turn["text"])
                        require(turn["verbatim"] and pos >= 0, f"{turn_id}: sealed quote differs")
                        speech_sources[ref] = sealed[pos:pos + len(turn["text"])]
            register_turn(turn_id, entry, scene_info, words, duration, tag=turn.get("tag"))

    gains = validate_speech_gains(data.get("speech_gains_db"), [t["id"] for t in turns_list])

    def resolve_anchor(spec) -> dict:
        require(isinstance(spec, dict), f"anchor spec must be an object: {spec!r}")
        if "turn_id" in spec:
            return dict(spec)
        turn_key = spec.get("turn")
        require(turn_key in turn_index, f"unknown turn reference in anchor: {spec!r}")
        turn_id = turn_index[turn_key]["id"]
        offset_s = number(spec.get("offset_s", 0), "anchor offset_s")
        if "word" in spec:
            idx = _find_word_index(words_by_id[turn_id], spec["word"], turn_id)
            edge = spec.get("edge", "word_start")
            return _make_anchor(turn_id, edge, offset_s, word_index=idx)
        if "word_index" in spec:
            edge = spec.get("edge", "word_start")
            return _make_anchor(turn_id, edge, offset_s, word_index=spec["word_index"])
        edge = spec.get("edge", "turn_start")
        return _make_anchor(turn_id, edge, offset_s)

    def resolve_turn_ref(turn_key) -> str:
        require(turn_key in turn_index, f"unknown turn reference: {turn_key!r}")
        return turn_index[turn_key]["id"]

    # Build legacy panel briefs declared purely as data.
    legacy_briefs: dict[str, tuple[dict, list[str]]] = {}
    for panel_id, item in (data.get("legacy_panel_briefs") or {}).items():
        evidence = [capture_receipt(item["session"], num) for num in item["captures"]]
        primary, before, after = (row[1] for row in evidence)
        brief = {
            "schema": "panel_brief/1",
            "verdict": "APPROVED",
            "event_evidence": {
                "op_refs": [row[0] for row in evidence],
                "fact_refs": list(item.get("facts", ())),
                "game_time_s": _resolve_clock(item["clock"]),
                "primary_capture": primary,
                "before_capture": before,
                "after_capture": after,
            },
            "observed_state": item["observed_state"],
            "spatial_relations": item["spatial_relations"],
            "game_mechanic": item["game_mechanic"],
            "physical_interpretation": item["physical_interpretation"],
            "permitted_vs_forbidden": item["permitted_vs_forbidden"],
        }
        validate_panel_brief(brief)
        legacy_briefs[panel_id] = (brief, list(item.get("variants", ())))

    backdrops: dict[str, dict] = {}
    for bd in data.get("backdrops", []):
        name = bd["name"]
        if "panel" in bd:
            panel_id = bd["panel"]
            art_path = resolve_panel(panel_id)
            if source_mode == "historical":
                assert_not_capture_alias(art_path, f"backdrop {name}")
            ref = lock(f"panel:{panel_id}", art_path)
            backdrops[name] = {
                "image_path": str(art_path),
                "receipt_ref": ref,
                "first_discovered_clock": _resolve_clock(bd["discovered_clock"]),
            }
        elif "session" in bd and "capture" in bd:
            ref, path, clock_val = capture_receipt(bd["session"], bd["capture"])
            backdrops[name] = {
                "image_path": path,
                "receipt_ref": ref,
                "first_discovered_clock": _resolve_clock(bd.get("discovered_clock", clock_val)),
            }
        else:
            img_path = _resolve_plan_path(bd["image_path"], root)
            bd_ref = bd["receipt_ref"]
            if source_mode == "historical":
                source_kind = bd.get("source_kind")
                if source_kind == "derived":
                    require(
                        not bd_ref.startswith(("source:", "op:")),
                        f"backdrop {name}: derived backdrop cannot reference or alias a capture",
                    )
                    assert_not_capture_alias(img_path, f"backdrop {name}")
                    ref = lock(bd_ref, img_path, bd.get("sha256"))
                else:
                    require(
                        source_kind in (None, "capture"),
                        f"backdrop {name}: invalid source_kind {source_kind!r}",
                    )
                    ref = require_historical_capture(img_path, f"backdrop {name}")
            else:
                ref = lock(bd_ref, img_path, bd.get("sha256"))
            backdrops[name] = {
                "image_path": str(img_path),
                "receipt_ref": ref,
                "first_discovered_clock": _resolve_clock(bd["discovered_clock"]),
            }

    map_helper = _MapResolver(data.get("map"))
    auto_foley = dict(data.get("auto_foley") or {})
    color_script: dict[str, dict] = {}
    shots_out: list[dict] = []
    foley_out: list[dict] = []

    for index, raw_shot in enumerate(data["shots"]):
        kind = raw_shot["kind"]
        start_anchor = resolve_anchor(raw_shot["start"])
        if shots_out and "end_anchor" not in shots_out[-1]:
            shots_out[-1]["end_anchor"] = start_anchor
        turn_key = raw_shot["start"].get("turn") or raw_shot["start"].get("turn_id")
        scene = scene_meta[turn_key]
        polarity = raw_shot.get("polarity") or scene["polarity"]
        band = list(raw_shot.get("target_brightness_band") or _DEFAULT_BANDS[polarity])
        scene_id = raw_shot.get("scene_id") or f"{scene['scene_id']}:{polarity}:{band[0]}-{band[1]}"
        color_script.setdefault(scene_id, {
            "scene_id": scene_id,
            "polarity": polarity,
            "hud_lighting": raw_shot.get("hud_lighting") or scene.get("hud_lighting") or "Editorial setup",
            "hud_weather": raw_shot.get("hud_weather") or scene.get("hud_weather") or "Editorial setup",
            "target_brightness_band": band,
        })
        transition_in = raw_shot.get("transition_in", "hard_cut" if index == 0 else "dissolve")
        payload = copy.deepcopy(raw_shot.get("payload") or {})
        reveals = [
            {"text": r["text"], "onset_anchor": resolve_anchor(r["onset"])}
            if "onset" in r else dict(r)
            for r in raw_shot.get("reveals", [])
        ]
        variants = list(raw_shot.get("entity_variants_used", ()))
        refs = list(raw_shot.get("receipt_refs", ()))
        attestation = raw_shot.get("visual_attestation_mode")
        backdrop_ref = raw_shot.get("backdrop_ref")
        clock_val = (
            _resolve_clock(raw_shot["game_clock"])
            if "game_clock" in raw_shot
            else _resolve_clock(turn_index[turn_key].get("game_clock", 0))
        )

        if kind == "full_bleed_panel" and "panel" in raw_shot:
            panel_id = raw_shot["panel"]
            art_path = resolve_panel(panel_id)
            if panel_id in legacy_briefs:
                brief, leg_variants = legacy_briefs[panel_id]
                variants = leg_variants if not variants else variants
            else:
                brief = raw_shot.get("panel_brief") or raw_briefs.get(panel_id)
                require(brief is not None, f"{raw_shot['shot_id']}: missing panel brief for {panel_id}")
                observed = brief.get("observed_state", {})
                if isinstance(observed, dict) and not variants:
                    variants = [
                        observed[key] for key in ("actor_variant", "location_variant", "vehicle_variant")
                        if "@" in observed.get(key, "")
                    ]
            validate_panel_brief(brief)
            evidence = brief["event_evidence"]
            ref_dict: dict[str, None] = {}
            if isinstance(evidence, dict):
                for key, val in evidence.items():
                    if key.endswith("_capture"):
                        if source_mode == "historical":
                            require(
                                nonempty(val),
                                f"{raw_shot['shot_id']}: panel evidence {key} must be a non-empty capture path",
                            )
                            cap_ref = require_historical_capture(val, raw_shot["shot_id"])
                            evidence[key] = receipts[cap_ref]["path"]
                            ref_dict[cap_ref] = None
                        elif nonempty(val) and session_receipts:
                            ref_dict[capture_receipt_from_path(val)] = None
            art_ref = lock(f"panel:{panel_id}", art_path)
            ref_dict[art_ref] = None
            refs = list(dict.fromkeys([*refs, *ref_dict.keys()]))
            chain = []
            for item in raw_shot.get("icon_chain", ()):
                if isinstance(item, str):
                    chain.append({"icon_id": item})
                else:
                    entry = dict(item)
                    if "step" in entry:
                        entry["step_anchor"] = resolve_anchor(entry.pop("step"))
                    chain.append(entry)
            payload.update(
                image_path=str(art_path),
                image_receipt_ref=art_ref,
                panel_brief=brief,
                icon_chain=chain,
                corner=raw_shot.get("corner", payload.get("corner", "tr")),
            )
            if "title_overlay" in raw_shot:
                payload["title_overlay"] = raw_shot["title_overlay"]
            clock_val = _resolve_clock(evidence["game_time_s"]) if isinstance(evidence, dict) and "game_time_s" in evidence else clock_val
            attestation = attestation or "dramatization"

        elif kind == "intro_stage" and "portrait_key" in raw_shot:
            portrait = resolve_portrait(raw_shot["portrait_key"])
            ref_name = raw_shot.get("portrait_receipt_ref", f"appearance:{raw_shot['portrait_key']}")
            refs.append(lock(ref_name, portrait))
            payload["portrait_path"] = portrait

        elif kind == "gameplay_spotlight" and "session" in raw_shot and "capture" in raw_shot:
            ref, path, cap_clock = capture_receipt(raw_shot["session"], raw_shot["capture"])
            chips = [{
                "source_path": path,
                "roi": list(raw_shot["roi"]),
                "callout": raw_shot["callout"],
                "scale": raw_shot.get("scale", 2),
                **({"icon_id": raw_shot["icon_id"]} if raw_shot.get("icon_id") else {}),
                **({"origin_label": raw_shot["origin_label"]} if raw_shot.get("origin_label") else {}),
            }]
            refs.append(ref)
            for extra_chip in raw_shot.get("extra_chips", ()):
                ex_ref, ex_path, _ = capture_receipt(extra_chip.get("session", raw_shot["session"]),
                                                     extra_chip["capture"])
                refs.append(ex_ref)
                chip = {
                    "source_path": ex_path,
                    "roi": list(extra_chip["roi"]),
                    "callout": extra_chip["callout"],
                    "scale": extra_chip.get("scale", 1.8),
                }
                if extra_chip.get("icon_id"):
                    chip["icon_id"] = extra_chip["icon_id"]
                if extra_chip.get("origin_label"):
                    chip["origin_label"] = extra_chip["origin_label"]
                chips.append(chip)
            payload.update(
                image_path=path,
                proof_chips=chips,
                context_frames=raw_shot.get("context_frames", 18),
            )
            crop = raw_shot.get("source_crop", default_crop)
            if crop is not None:
                payload["source_crop"] = list(crop)
            clock_val = (
                _resolve_clock(cap_clock)
                if "game_clock" not in raw_shot and cap_clock is not None
                else clock_val
            )
            attestation = attestation or "raw_capture"

        elif kind == "gameplay_clip" and "frame_span" in raw_shot:
            span = raw_shot["frame_span"]
            fields(span, ("session", "start_capture", "end_capture"), f"{raw_shot['shot_id']} frame_span")
            sess_label = span["session"]
            require(sess_label in session_receipts,
                    f"{raw_shot['shot_id']}: unloaded historical session {sess_label!r}")

            def _capture_num(value):
                require(not isinstance(value, bool),
                        f"{raw_shot['shot_id']}: boolean is not a valid capture identifier")
                if isinstance(value, int):
                    require(value >= 0, f"{raw_shot['shot_id']}: negative capture identifier {value!r}")
                    return value
                require(isinstance(value, str),
                        f"{raw_shot['shot_id']}: non-numeric capture identifier {value!r}")
                text = value.strip()
                require(bool(text) and not text.startswith("-"),
                        f"{raw_shot['shot_id']}: invalid capture identifier {value!r}")
                match = re.fullmatch(r"(?:[^\s-]+-)*([0-9]+)", text)
                require(match is not None,
                        f"{raw_shot['shot_id']}: non-numeric capture identifier {value!r}")
                return int(match.group(1))

            lo = _capture_num(span["start_capture"])
            hi = _capture_num(span["end_capture"])
            require(lo <= hi, f"{raw_shot['shot_id']}: frame_span start_capture exceeds end_capture")
            candidates = []
            for src_ref, row in session_receipts[sess_label].items():
                cap_suffix = row["source_id"].rsplit("-", 1)[-1]
                if not re.fullmatch(r"[0-9]+", cap_suffix):
                    continue
                cap_num = int(cap_suffix)
                if not (lo <= cap_num <= hi):
                    continue
                if ((sess_label, row["source_id"]) in excluded
                        or (sess_label, cap_suffix) in excluded):
                    continue
                candidates.append((cap_num, row["source_id"], src_ref, row))
            candidates.sort(key=lambda item: (item[0], item[1]))
            dedup = bool(span.get("deduplicate", False))
            frames_out = []
            prev_sha = None
            for _, _, src_ref, row in candidates:
                if dedup and row["sha256"] == prev_sha:
                    continue
                prev_sha = row["sha256"]
                verified = {"path": row["path"], "sha256": row["sha256"]}
                require(src_ref not in receipts or receipts[src_ref] == verified,
                        f"inconsistent receipt {src_ref}")
                receipts[src_ref] = verified
                refs.append(src_ref)
                frames_out.append({"image_path": verified["path"]})
            require(len(frames_out) >= 2,
                    f"{raw_shot['shot_id']}: frame_span yielded fewer than two verified captures")
            payload["frames"] = frames_out
            if "playback_fps" in raw_shot:
                payload["playback_fps"] = raw_shot["playback_fps"]
            crop = raw_shot.get("source_crop", default_crop)
            if crop is not None:
                payload["source_crop"] = list(crop)
            attestation = attestation or "raw_capture"

        elif kind == "gameplay_clip" and "clip_key" in raw_shot:
            clip_key = raw_shot["clip_key"]
            require(clip_key in raw_clips, f"{raw_shot['shot_id']}: unknown clip_key {clip_key!r}")
            clip = raw_clips[clip_key]
            frames_out = []
            require(len(clip["frames"]) == clip["frame_count"] > 1, f"{clip_key}: invalid sealed sequence")
            for row in clip["frames"]:
                verified = verify_receipt_file(row["rel_path"], clip_root, row["sha256"])
                require(Path(verified["path"]).stem == row["source_id"], f"{clip_key}: frame identity mismatch")
                ref = f"source:{row['source_id']}"
                if source_mode == "historical":
                    require(ref in all_session_receipts,
                            f"{clip_key}: historical clip frame {ref} is not verified by historical_sessions")
                    hist_row = all_session_receipts[ref]
                    require(
                        hist_row["path"] == verified["path"] and hist_row["sha256"] == verified["sha256"],
                        f"{clip_key}: historical clip frame {ref} differs from verified session receipt",
                    )
                require(ref not in receipts or receipts[ref] == verified, f"inconsistent receipt {ref}")
                receipts[ref] = verified
                refs.append(ref)
                frames_out.append({"image_path": verified["path"]})
            payload["frames"] = frames_out
            if "playback_fps" in raw_shot:
                payload["playback_fps"] = raw_shot["playback_fps"]
            crop = raw_shot.get("source_crop", default_crop)
            if crop is not None:
                payload["source_crop"] = list(crop)
            attestation = attestation or "raw_capture"

        elif kind == "diegetic_card" and "text_from_turn" in raw_shot:
            src_turn_id = resolve_turn_ref(raw_shot["text_from_turn"])
            text = turn_index[src_turn_id]["text"]
            split = raw_shot.get("split")
            if split:
                pos = text.lower().index(split.lower())
                reveals.append({
                    "text": text[pos:],
                    "onset_anchor": resolve_anchor({"turn": src_turn_id, "word": split}),
                })
                text = text[:pos].rstrip()
            payload["text"] = text
            style = payload.get("card_style", "written_plan")
            if style in auto_foley:
                foley_out.append({"anchor": start_anchor, "audio_path": resolve_foley(auto_foley[style])})

        elif kind == "terrain_map" and "nodes" in raw_shot:
            nodes_out = []
            for node in raw_shot["nodes"]:
                entry = {
                    "id": node["id"],
                    "kind": node["kind"],
                    "position": map_helper.point(node["position"] if "position" in node else node["point"]),
                    "label": node.get("label"),
                }
                if node.get("entity_id") is not None:
                    entry["entity_id"] = node["entity_id"]
                if "discovery" in node:
                    entry["discovery_anchor"] = resolve_anchor(node["discovery"])
                nodes_out.append(entry)
            segments_out = []
            for seg in raw_shot.get("segments", ()):
                if seg.get("kind") == "threat":
                    segments_out.append({
                        "kind": "threat",
                        "node_id": seg["node_id"],
                        "start_anchor": resolve_anchor(seg["start"]),
                    })
                else:
                    s_out = {
                        "points": map_helper.resolve_path(seg["points"]),
                        "mode": seg.get("mode", "foot"),
                        "entity_id": seg.get("entity_id", map_helper.spec.get("actor_id")),
                        "follow": bool(seg.get("follow", True)),
                        "start_anchor": resolve_anchor(seg["start"]),
                    }
                    if "end" in seg and seg["end"] is not None:
                        s_out["end_anchor"] = resolve_anchor(seg["end"])
                    if "vehicle_id" in seg:
                        s_out["vehicle_id"] = seg["vehicle_id"]
                    segments_out.append(s_out)
            cam = dict(raw_shot.get("camera") or {})
            cx, cy = (map_helper.point(cam["center"]) if "center" in cam else (cam.get("cx"), cam.get("cy")))
            any_follow = any(seg.get("follow") for seg in segments_out if seg.get("kind") != "threat")
            cam_follow = bool(cam["follow"]) if "follow" in cam else any_follow
            cam_spec = {"cx": cx, "cy": cy, "zoom": cam.get("zoom", 1.0), "follow": cam_follow}
            if "auto_fit" in cam:
                cam_spec["auto_fit"] = bool(cam["auto_fit"])
            if "follow_zoom" in cam:
                cam_spec["follow_zoom"] = cam["follow_zoom"]
            payload = {
                "map_spec": {
                    "seed": raw_shot.get("seed", map_helper.spec.get("seed", 17)),
                    "nodes": nodes_out,
                    "roads": map_helper.roads(),
                    "regions": map_helper.regions(),
                    "camera": cam_spec,
                },
                "segments": segments_out,
            }
            for env_key in ("environment", "environment_end"):
                env_val = raw_shot.get(env_key)
                if env_val is None and isinstance(raw_shot.get("payload"), Mapping):
                    raw_ms = raw_shot["payload"].get("map_spec")
                    if isinstance(raw_ms, Mapping):
                        env_val = raw_ms.get(env_key)
                if env_val is not None:
                    validate_map_environment(env_val, f"{raw_shot['shot_id']}.map_spec.{env_key}")
                    payload["map_spec"][env_key] = copy.deepcopy(dict(env_val))
            for item in raw_shot.get("refs", ()):
                refs.append(capture_receipt(item["session"], item["capture"])[0])
            attestation = attestation or "illustrated_route"

        # Resolve any declarative step/slot anchors inside payload.
        for key in ("steps", "slots"):
            if key in payload:
                resolved_items = []
                for item in payload[key]:
                    entry = dict(item)
                    if "step" in entry:
                        entry["step_anchor"] = resolve_anchor(entry.pop("step"))
                    resolved_items.append(entry)
                payload[key] = resolved_items

        if kind == "full_bleed_panel":
            owner_key = raw_shot.get("panel") or raw_shot["shot_id"]
            panel_video_map = assets.get("panel_video_map") or {}
            raw_video = (
                raw_shot.get("video_path")
                if raw_shot.get("video_path") is not None
                else payload.get("video_path")
                if payload.get("video_path") is not None
                else (panel_video_map.get(raw_shot["panel"]) if "panel" in raw_shot else None)
            )
            if raw_video is not None:
                video_path = _resolve_plan_path(raw_video, root)
                if source_mode == "historical":
                    assert_not_capture_alias(video_path, f"{raw_shot['shot_id']} video")
                video_ref = (
                    raw_shot.get("video_receipt_ref")
                    or payload.get("video_receipt_ref")
                    or f"panel:{owner_key}:video"
                )
                if source_mode == "historical":
                    require(
                        video_ref.startswith("panel:")
                        or (not video_ref.startswith(("source:", "op:"))
                            and receipts.get(video_ref, {}).get("kind") == "artwork"),
                        f"{raw_shot['shot_id']} video: receipt_ref must be designated artwork",
                    )
                lock(video_ref, video_path, kind="artwork")
                video_sha = receipts[video_ref]["sha256"]
                art_ref_for_video = payload.get("image_receipt_ref")
                if art_ref_for_video and art_ref_for_video in receipts:
                    keyframe_sha = receipts[art_ref_for_video]["sha256"]
                elif payload.get("image_path"):
                    keyframe_sha = sha256(_resolve_plan_path(payload["image_path"], root))
                else:
                    raise ContractError(f"{raw_shot['shot_id']}: video panel requires image_path keyframe")
                explicit_kf_sha = (
                    raw_shot.get("source_keyframe_sha256")
                    if raw_shot.get("source_keyframe_sha256") is not None
                    else payload.get("source_keyframe_sha256")
                )
                if explicit_kf_sha is not None:
                    require(explicit_kf_sha == keyframe_sha,
                            f"{raw_shot['shot_id']}: source_keyframe_sha256 does not match keyframe receipt")
                audit_rec = (
                    raw_shot.get("video_audit_receipt")
                    if raw_shot.get("video_audit_receipt") is not None
                    else payload.get("video_audit_receipt")
                    if payload.get("video_audit_receipt") is not None
                    else (assets.get("panel_video_audits") or {}).get(owner_key)
                )
                require(audit_rec is not None,
                        f"{raw_shot['shot_id']}: video-backed full_bleed_panel requires video_audit_receipt")
                validate_video_audit_receipt(audit_rec, f"{raw_shot['shot_id']}.video_audit_receipt")
                require(audit_rec["source_keyframe_sha256"] == keyframe_sha,
                        f"{raw_shot['shot_id']}: video_audit_receipt keyframe SHA-256 mismatch")
                require(audit_rec["clip_sha256"] == video_sha,
                        f"{raw_shot['shot_id']}: video_audit_receipt clip SHA-256 mismatch")
                require(not video_has_audio(video_path),
                        f"{raw_shot['shot_id']}: video-backed panel clip must not contain audio streams")
                playback = (
                    raw_shot.get("video_playback")
                    if raw_shot.get("video_playback") is not None
                    else payload.get("video_playback")
                )
                if playback is not None:
                    validate_video_playback(playback, f"{raw_shot['shot_id']}.video_playback")
                    payload["video_playback"] = dict(playback)
                payload.update(
                    video_path=str(video_path),
                    video_receipt_ref=video_ref,
                    source_keyframe_sha256=keyframe_sha,
                    video_audit_receipt=copy.deepcopy(dict(audit_rec)),
                )
                if video_ref not in refs:
                    refs.append(video_ref)
            elif any(raw_shot.get(k) is not None or payload.get(k) is not None for k in PANEL_VIDEO_FIELDS):
                raise ContractError(f"{raw_shot['shot_id']}: full_bleed_panel video fields require video_path")
        elif any(raw_shot.get(k) is not None or payload.get(k) is not None for k in PANEL_VIDEO_FIELDS):
            raise ContractError(f"{raw_shot['shot_id']}: panel video fields are only valid on full_bleed_panel")

        if kind == "full_bleed_panel" and payload.get("layers") is not None:
            layer_items = payload["layers"]
            require(isinstance(layer_items, list), f"{raw_shot['shot_id']}: panel layers must be an array")
            owner_key = raw_shot.get("panel") or raw_shot["shot_id"]
            locked_layers = []
            for idx, layer_entry in enumerate(layer_items):
                if isinstance(layer_entry, str):
                    layer_raw = layer_entry
                    layer_meta = {}
                else:
                    fields(layer_entry, ("image_path",), f"{raw_shot['shot_id']} panel layer {idx}")
                    layer_raw = layer_entry["image_path"]
                    layer_meta = dict(layer_entry)
                layer_path = _resolve_plan_path(layer_raw, root)
                if source_mode == "historical":
                    assert_not_capture_alias(layer_path, f"{raw_shot['shot_id']} layer {idx}")
                layer_ref = layer_meta.get("receipt_ref") or f"panel:{owner_key}:layer:{idx}"
                if source_mode == "historical":
                    require(
                        layer_ref.startswith("panel:")
                        or (not layer_ref.startswith(("source:", "op:"))
                            and receipts.get(layer_ref, {}).get("kind") == "artwork"),
                        f"{raw_shot['shot_id']} layer {idx}: receipt_ref must be designated artwork",
                    )
                lock(layer_ref, layer_path, kind="artwork")
                layer_meta.update(image_path=str(layer_path), receipt_ref=layer_ref)
                locked_layers.append(layer_meta)
                if layer_ref not in refs:
                    refs.append(layer_ref)
            payload["layers"] = locked_layers

        shot_out = {
            "shot_id": raw_shot["shot_id"],
            "scene_id": scene_id,
            "kind": kind,
            "start_anchor": start_anchor,
            "transition_in": transition_in,
            "camera_verb": raw_shot.get("camera_verb", "HOLD"),
            "travel_vector": list(raw_shot.get("travel_vector", [0, 0])),
            "game_clock": clock_val,
            "entity_variants_used": variants,
            "backdrop_ref": backdrop_ref,
            "reveals": reveals,
            "payload": payload,
            "receipt_refs": refs,
            "visual_attestation_mode": attestation,
        }
        if "end" in raw_shot and raw_shot["end"] is not None:
            shot_out["end_anchor"] = resolve_anchor(raw_shot["end"])
        shots_out.append(shot_out)

    # Default final shot end to the end of the final speech turn plus trailing pause.
    last_turn = turns_list[-1]
    end_anchor = _make_anchor(last_turn["id"], "turn_end", last_turn["pause_after_s"])
    if "end_anchor" not in shots_out[-1]:
        shots_out[-1]["end_anchor"] = end_anchor

    locations_out: list[dict] = []
    for raw_loc in data.get("locations", ()):
        start_anchor = resolve_anchor(raw_loc["start"])
        if locations_out and "end_anchor" not in locations_out[-1]:
            locations_out[-1]["end_anchor"] = start_anchor
        amb_path = (
            str(_resolve_plan_path(raw_loc["ambience_path"], root))
            if nonempty(raw_loc.get("ambience_path"))
            else resolve_ambience(raw_loc["source"])
        )
        loc_out = {
            "loc_id": raw_loc["loc_id"],
            "start_anchor": start_anchor,
            "ambience_path": amb_path,
        }
        if "end" in raw_loc and raw_loc["end"] is not None:
            loc_out["end_anchor"] = resolve_anchor(raw_loc["end"])
        locations_out.append(loc_out)
    if locations_out and "end_anchor" not in locations_out[-1]:
        frame_samples = SAMPLE_RATE // FPS
        padding = (-total_samples) % frame_samples if total_samples else 0
        locations_out[-1]["end_anchor"] = {
            **end_anchor,
            "offset_s": end_anchor["offset_s"] + padding / SAMPLE_RATE,
        }

    for raw_cue in data.get("foley_cues", ()):
        path = (
            str(_resolve_plan_path(raw_cue["audio_path"], root))
            if nonempty(raw_cue.get("audio_path"))
            else resolve_foley(raw_cue["foley"])
        )
        foley_out.append({"anchor": resolve_anchor(raw_cue["anchor"]), "audio_path": path})

    ribbons_out: list[dict] = []
    for ribbon in data.get("chapter_ribbons", ()):
        start_anchor = resolve_anchor(ribbon["start"])
        if "end" in ribbon:
            ribbon_end = resolve_anchor(ribbon["end"])
        else:
            dur = number(ribbon["duration_s"], "ribbon duration_s", 0.04)
            ribbon_end = {**start_anchor, "offset_s": start_anchor["offset_s"] + dur}
        ribbons_out.append({
            "text": ribbon["text"],
            "start_anchor": start_anchor,
            "end_anchor": ribbon_end,
            "polarity": ribbon.get("polarity", "daylight"),
        })

    if "subtitles" in data:
        captions = []
        for sub in data["subtitles"]:
            sa = resolve_anchor(sub["start"]) if "start" in sub else dict(sub["start_anchor"])
            ea = resolve_anchor(sub["end"]) if "end" in sub else dict(sub["end_anchor"])
            entry = {
                "start_anchor": sa,
                "end_anchor": ea,
                "text": sub["text"],
            }
            sub_turn_id = sub.get("turn_id") or sa.get("turn_id")
            if sub_turn_id in turn_index:
                turn_obj = turn_index[sub_turn_id]
                role = speakers[turn_obj["speaker"]]["role"]
                entry["turn_id"] = turn_obj["id"]
                entry["speaker_role"] = role
                entry["speaker_name"] = (
                    data["contestant"]["display_name"]
                    if role == "contestant"
                    else speakers[turn_obj["speaker"]].get("display_name", "Narrator")
                )
            captions.append(entry)

    # In historical mode, enforce reader-issued verification across every shot and registry ref
    # regardless of whether shorthand keys (session/capture/clip_key) or direct payloads were used.
    if source_mode == "historical":
        for shot in shots_out:
            shot_id = shot["shot_id"]
            kind = shot["kind"]
            payload = shot["payload"]
            added_refs: list[str] = []
            if kind == "gameplay_spotlight":
                require("clip_path" not in payload,
                        f"{shot_id}: gameplay_spotlight does not accept clip_path")
                frame_entries = payload.get("frames", ())
                require(nonempty(payload.get("image_path")) or bool(frame_entries),
                        f"{shot_id}: historical gameplay_spotlight requires image_path or frames")
                if nonempty(payload.get("image_path")):
                    ref = require_historical_capture(payload["image_path"], shot_id)
                    payload["image_path"] = receipts[ref]["path"]
                    added_refs.append(ref)
                for entry in frame_entries:
                    ref = require_historical_capture(entry["image_path"], shot_id)
                    entry["image_path"] = receipts[ref]["path"]
                    added_refs.append(ref)
                for chip in payload.get("proof_chips", ()):
                    ref = require_historical_capture(chip["source_path"], shot_id)
                    chip["source_path"] = receipts[ref]["path"]
                    added_refs.append(ref)
            elif kind == "gameplay_clip":
                require("clip_path" not in payload,
                        f"{shot_id}: historical gameplay_clip requires reader-verified frames, not raw clip_path")
                require("image_path" not in payload,
                        f"{shot_id}: gameplay_clip does not accept direct image_path")
                frame_entries = payload.get("frames", ())
                require(bool(frame_entries), f"{shot_id}: historical gameplay_clip requires frames")
                for entry in frame_entries:
                    ref = require_historical_capture(entry["image_path"], shot_id)
                    entry["image_path"] = receipts[ref]["path"]
                    added_refs.append(ref)
                for chip in payload.get("proof_chips", ()):
                    ref = require_historical_capture(chip["source_path"], shot_id)
                    chip["source_path"] = receipts[ref]["path"]
                    added_refs.append(ref)
            elif kind == "full_bleed_panel":
                brief = payload.get("panel_brief")
                evidence = brief.get("event_evidence") if isinstance(brief, dict) else None
                resolved_art = _resolve_plan_path(payload["image_path"], root)
                assert_not_capture_alias(resolved_art, shot_id)
                payload["image_path"] = str(resolved_art)
                if payload.get("video_path") is not None:
                    resolved_vid = _resolve_plan_path(payload["video_path"], root)
                    assert_not_capture_alias(resolved_vid, f"{shot_id} video")
                    payload["video_path"] = str(resolved_vid)
                if isinstance(evidence, dict):
                    for key, val in evidence.items():
                        if key.endswith("_capture"):
                            require(
                                nonempty(val),
                                f"{shot_id}: panel evidence {key} must be a non-empty capture path",
                            )
                            ref = require_historical_capture(val, shot_id)
                            evidence[key] = receipts[ref]["path"]
                            added_refs.append(ref)
            elif kind == "terrain_map":
                map_spec = payload.get("map_spec") or {}
                for env_key in ("environment", "environment_end"):
                    env_obj = map_spec.get(env_key)
                    if env_obj is None:
                        continue
                    validate_map_environment(env_obj, f"{shot_id}.map_spec.{env_key}")
                    env_ref = env_obj.get("source_receipt_ref")
                    require(nonempty(env_ref),
                            f"{shot_id}: historical map_spec.{env_key} requires source_receipt_ref")
                    require(env_ref in all_session_receipts or env_ref in verified_op_receipts,
                            f"{shot_id}: unverified map_spec.{env_key} source_receipt_ref {env_ref}")
                    if env_ref in verified_op_receipts:
                        env_verified = verified_op_receipts[env_ref]
                    else:
                        row = all_session_receipts[env_ref]
                        env_verified = {"path": row["path"], "sha256": row["sha256"]}
                    env_row = verified_by_path[env_verified["path"]][1]
                    check_not_excluded(env_verified["path"], env_row["source_id"], shot_id)
                    require(env_ref not in receipts or receipts[env_ref] == env_verified,
                            f"inconsistent receipt {env_ref}")
                    receipts[env_ref] = env_verified
                    added_refs.append(env_ref)
            if added_refs:
                shot["receipt_refs"] = list(dict.fromkeys([*shot["receipt_refs"], *added_refs]))
        known_hist_refs = set(all_session_receipts) | verified_op_refs
        if registry is not None:
            for entity_id, entity in registry["entities"].items():
                for variant_id, variant in entity.get("variants", {}).items():
                    for key in ("event_evidence_refs", "appearance_refs"):
                        for ref in variant[key]:
                            if ref.startswith(("source:", "op:")):
                                require(
                                    ref in known_hist_refs,
                                    f"{entity_id}@{variant_id}: unverified historical {key} ref {ref}",
                                )
        for shot in shots_out:
            brief = shot["payload"].get("panel_brief")
            if brief is None:
                continue
            evidence = brief.get("event_evidence")
            if isinstance(evidence, dict):
                for ref in evidence.get("op_refs", ()):
                    require(
                        ref.startswith("op:") and ref in verified_op_receipts,
                        f"{shot['shot_id']}: unknown panel operation {ref}",
                    )
                    op_verified = verified_op_receipts[ref]
                    op_row = verified_by_path[op_verified["path"]][1]
                    check_not_excluded(op_verified["path"], op_row["source_id"], shot["shot_id"])
                    require(ref not in receipts or receipts[ref] == op_verified,
                            f"inconsistent receipt {ref}")
                    receipts[ref] = op_verified
                    if ref not in shot["receipt_refs"]:
                        shot["receipt_refs"].append(ref)
    elif references:
        for shot in shots_out:
            brief = shot["payload"].get("panel_brief")
            if brief is None:
                continue
            evidence = brief.get("event_evidence")
            if isinstance(evidence, dict):
                for ref in evidence.get("op_refs", ()):
                    require(ref.startswith("op:") and ref in references,
                            f"{shot['shot_id']}: unknown panel operation {ref}")

    direction = {
        "schema": "episode_direction/2",
        "format_profile": data["format_profile"],
        "exposition_policy": data["exposition_policy"],
        "title": data.get("title", ""),
        "contestant": data["contestant"],
        "speakers": speakers,
        "speech_turns": turns_list,
        "speech_sources": speech_sources,
        "color_script": list(color_script.values()),
        "locations": locations_out,
        "foley_cues": foley_out,
        "shots": shots_out,
        "chapter_ribbons": ribbons_out,
        "subtitles": captions,
        "affect": data.get("affect", {"owner": "NONE", "cues": []}),
        "receipts": receipts,
        "backdrops": backdrops,
    }
    if registry is not None:
        direction["entity_registry"] = registry
    validate_episode_direction(direction)
    return direction, (measurements if measurements else None), gains


def write_editorial_direction(
    plan: str | Path | Mapping[str, object],
    output_path: str | Path,
    *,
    asset_root: str | Path | None = None,
    archive_index: Path | None = None,
    exclusive: bool = True,
) -> tuple[dict, dict | None, dict[str, float]]:
    """Compile an ``editorial_plan/1`` file and write ``episode_direction/2`` JSON."""
    out = Path(output_path).resolve()
    if isinstance(plan, (str, Path)):
        require(out != Path(plan).resolve(), f"output path aliases input plan: {output_path}")
    direction, measurements, gains = compile_editorial_plan(
        plan, asset_root=asset_root, archive_index=archive_index,
    )
    write_json(out, direction, exclusive=exclusive)
    return direction, measurements, gains
