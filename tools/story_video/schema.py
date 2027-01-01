"""Current authored schemas and the shared timing and geometry constants."""

import hashlib
import json
import math
import re
from datetime import datetime
from pathlib import Path

FPS = 30
SAMPLE_RATE = 48_000
SIZE = (1280, 720)
TITLE_SAFE = (64, 36, 1216, 684)
GRID_COLUMNS = 12
GRID_UNIT = 8
COLUMN_WIDTH = 72
GUTTER = 24
HEADER_BAND = (66, 40, 1214, 76)
PRIMARY_STAGE = (76, 84, 724, 548)
EVIDENCE_RAIL = (748, 84, 1204, 548)
STAGE = (76, 84, 1204, 548)
SUBTITLE = (64, 600, 1216, 684)
PROOF_LAYOUTS = frozenset({"split_rail", "dimmed_callout"})
FONT_SIZES = frozenset({18, 22, 26, 32, 42, 64})
POLARITIES = {"nocturne", "daylight"}
FORMATS = {
    "series_ep1", "series_ep2_same_world", "series_ep2_new_world", "series_episode",
    "standalone_episode", "short_highlight", "long_in_depth", "case_study",
    "multi_start_comparison", "edited_montage",
}
SHOT_KINDS = {
    "full_bleed_panel", "terrain_map", "gameplay_clip", "gameplay_spotlight",
    "workbench", "diegetic_card", "intro_stage", "metaphor_stage", "tile_layer_diagram",
}
GAMEPLAY_KINDS = {"gameplay_spotlight", "gameplay_clip"}
OVERLAY_KINDS = {"workbench", "diegetic_card", "intro_stage", "metaphor_stage", "tile_layer_diagram"}
TRANSITIONS = {"hard_cut": 0, "dissolve": 0.35, "dip_to_dark": 0.70}
CAMERA_VERBS = {"HOLD", "PUSH_IN", "PULL_BACK", "TRACK", "PARALLAX_SHIFT", "ROI_FOCUS"}
SETTLE_S = 0.35
PANEL_FIELDS = (
    "event_evidence", "observed_state", "spatial_relations", "game_mechanic",
    "physical_interpretation", "permitted_vs_forbidden",
)
ENTITY_ID = re.compile(
    r"(?:char|veh|loc|item|person|goal|term|contestant|creature|structure|skill|event):[^\s@:]+"
)
ENTITY_CLASSES = frozenset({"named", "generic"})
ENTITY_ORIGIN_MODES = frozenset({
    "starting_state", "acquired_on_screen", "crafted_from",
    "narrated_discovery", "world_fixture", "meta_frame",
})
ENTITY_STATUSES = frozenset({"paid_off", "parked", "unresolved", "incidental"})
ENTITY_SURFACES = frozenset({"vo", "callout", "map_node", "card", "ribbon"})
VIDEO_PLAYBACK_MODES = frozenset({"hold_last", "ping_pong", "slow_stretch", "trim"})
PANEL_VIDEO_FIELDS = (
    "video_path", "video_receipt_ref", "source_keyframe_sha256",
    "video_playback", "video_audit_receipt",
)
TIME_PHASES = frozenset({"dawn", "morning", "afternoon", "dusk", "night"})
LIGHTING_STATES = frozenset({"bright", "dim", "dark", "very_dark"})
WEATHER_STATES = frozenset({"clear", "cloudy", "overcast", "fog", "drizzle", "rain", "storm", "snow"})
WIND_LEVELS = frozenset({"calm", "breeze", "windy", "gale"})
MOON_PHASES = frozenset({
    "new", "waxing_crescent", "first_quarter", "waxing_gibbous",
    "full", "waning_gibbous", "last_quarter", "waning_crescent",
})
_SHA256_HEX = re.compile(r"^[0-9a-f]{64}$")
_NARRATIVE_ENTITY_FIELDS = (
    "entity_class", "canonical_name", "first_discovered_clock", "introduced_at",
    "origin_mode", "depends_on_entities", "status",
)
# INTERFACE is allocated silently until timed native game audio exists.
BUSES = ("NARRATOR", "GAME_VO", "EFFECT", "ZONE", "AFFECT", "INTERFACE")
ACTIVE_BUSES = ("NARRATOR", "GAME_VO", "EFFECT", "ZONE", "AFFECT")


class ContractError(ValueError):
    """An input cannot satisfy the current contract."""


def require(condition, message):
    if not condition:
        raise ContractError(message)


def read_document(source):
    return json.loads(Path(source).read_text()) if isinstance(source, (str, Path)) else source


def write_json(path, document, *, exclusive=False):
    mode = "x" if exclusive else "w"
    with Path(path).open(mode, encoding="utf-8") as stream:
        stream.write(json.dumps(document, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def local_path(path, root, *, contain=False):
    require(isinstance(path, str) and bool(path.strip()), "expected a local file path")
    require("://" not in path and not path.startswith(("pipe:", "file:")), f"non-local path {path}")
    base = Path(root).resolve()
    candidate = Path(path)
    if contain:
        require(not candidate.is_absolute() or candidate.resolve().is_relative_to(base),
                f"path escapes root {base}: {path}")
    resolved = (base / candidate).resolve()
    if contain:
        require(resolved.is_relative_to(base), f"path escapes root {base}: {path}")
    require(resolved.is_file(), f"missing local file {resolved}")
    return str(resolved)


def number(value, name, minimum=None, maximum=None):
    require(type(value) in (int, float) and math.isfinite(value), f"{name} must be finite")
    require(minimum is None or value >= minimum, f"{name} below {minimum}")
    require(maximum is None or value <= maximum, f"{name} above {maximum}")
    return value


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def fields(value, names, label):
    require(isinstance(value, dict), f"{label} must be an object")
    missing = set(names) - value.keys()
    require(not missing, f"{label} missing {', '.join(sorted(missing))}")


def records(values, label, key=None):
    require(isinstance(values, list), f"{label} must be an array")
    seen = set()
    for value in values:
        fields(value, (key,) if key else (), label)
        if key:
            require(nonempty(value[key]) and value[key] not in seen, f"duplicate or blank {label} {key}")
            seen.add(value[key])
    return values


def clock(value):
    if type(value) in (int, float):
        return number(value, "day minute", 0)
    require(nonempty(value), "clock must be numeric day minutes or ISO datetime")
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise ContractError(f"invalid ISO clock {value}") from exc


def clock_le(left, right):
    try:
        return clock(left) <= clock(right)
    except TypeError as exc:
        raise ContractError("incomparable clock representations") from exc


def validate_panel_brief(brief):
    fields(brief, ("schema", *PANEL_FIELDS, "verdict"), "panel brief")
    require(brief["schema"] == "panel_brief/1", "unsupported panel brief schema")
    for key in PANEL_FIELDS:
        require(nonempty(brief[key]) or isinstance(brief[key], (list, dict)) and bool(brief[key]),
                f"empty panel brief {key}")
    require(brief["verdict"] == "APPROVED", "panel brief must be APPROVED")


def _require_sha256(value, label):
    require(isinstance(value, str) and bool(_SHA256_HEX.fullmatch(value)),
            f"{label} must be a 64-char lowercase hex SHA-256")


def validate_video_playback(playback, label="video_playback"):
    fields(playback, (), label)
    mode = playback.get("mode", "hold_last")
    require(mode in VIDEO_PLAYBACK_MODES, f"{label}.mode invalid: {mode!r}")
    if "source_offset_s" in playback and playback["source_offset_s"] is not None:
        number(playback["source_offset_s"], f"{label}.source_offset_s", 0)
    if "speed" in playback and playback["speed"] is not None:
        val = number(playback["speed"], f"{label}.speed")
        require(val > 0, f"{label}.speed must be > 0")
    if "camera_motion_scale" in playback and playback["camera_motion_scale"] is not None:
        number(playback["camera_motion_scale"], f"{label}.camera_motion_scale", 0.0, 1.0)


def validate_video_audit_receipt(receipt, label="video_audit_receipt"):
    fields(
        receipt,
        ("schema", "verdict", "model_id", "prompt_sha256", "source_keyframe_sha256",
         "clip_sha256", "has_audio_stream", "reviewer", "notes"),
        label,
    )
    require(receipt["schema"] == "panel_video_audit/1", f"{label}: unsupported schema")
    require(receipt["verdict"] == "APPROVED", f"{label}: verdict must be APPROVED")
    require(nonempty(receipt["model_id"]), f"{label}: model_id must be non-empty")
    _require_sha256(receipt["prompt_sha256"], f"{label}.prompt_sha256")
    _require_sha256(receipt["source_keyframe_sha256"], f"{label}.source_keyframe_sha256")
    _require_sha256(receipt["clip_sha256"], f"{label}.clip_sha256")
    require(receipt["has_audio_stream"] is False, f"{label}: has_audio_stream must be False")
    require(nonempty(receipt["reviewer"]), f"{label}: reviewer must be non-empty")
    require(isinstance(receipt["notes"], str), f"{label}: notes must be a string")


def validate_map_environment(env, label="map_spec.environment"):
    fields(env, (), label)
    checks = (
        ("time_phase", TIME_PHASES),
        ("lighting", LIGHTING_STATES),
        ("weather", WEATHER_STATES),
        ("wind_level", WIND_LEVELS),
        ("moon_phase", MOON_PHASES),
    )
    for key, allowed in checks:
        if key in env and env[key] is not None:
            require(env[key] in allowed, f"{label}.{key} invalid: {env[key]!r}")
    if "clock_minutes" in env and env["clock_minutes"] is not None:
        number(env["clock_minutes"], f"{label}.clock_minutes", 0, 1440)
    for str_key in ("day_label", "time_label", "place_label", "source_receipt_ref"):
        if str_key in env and env[str_key] is not None:
            require(nonempty(env[str_key]), f"{label}.{str_key} must be a non-empty string")
    if "temperature" in env and env["temperature"] is not None:
        temp = env["temperature"]
        fields(temp, ("value", "unit"), f"{label}.temperature")
        number(temp["value"], f"{label}.temperature.value")
        require(temp["unit"] in {"C", "F"}, f"{label}.temperature.unit must be 'C' or 'F'")


def validate_contestant(contestant):
    fields(contestant, ("id", "display_name"), "contestant")
    contestant_id = contestant["id"]
    require(nonempty(contestant_id) and ENTITY_ID.fullmatch(contestant_id)
            and contestant_id.startswith("contestant:") and nonempty(contestant["display_name"]),
            "invalid contestant")
    if "avatar_name" in contestant and contestant["avatar_name"] is not None:
        require(nonempty(contestant["avatar_name"]), "contestant avatar_name must be a non-empty string")
    if "voice_label" in contestant and contestant["voice_label"] is not None:
        require(nonempty(contestant["voice_label"]), "contestant voice_label must be a non-empty string")


def validate_exposition_policy(policy):
    require(isinstance(policy, dict) or nonempty(policy), "missing exposition policy")
    if not isinstance(policy, dict):
        return
    for key in ("audience", "opening_grammar"):
        if key in policy and policy[key] is not None:
            require(nonempty(policy[key]), f"exposition_policy.{key} must be a non-empty string")
    if "required_beats" in policy and policy["required_beats"] is not None:
        beats = policy["required_beats"]
        require(isinstance(beats, list) and all(map(nonempty, beats)),
                "exposition_policy.required_beats must be an array of non-empty strings")
    if "plain_language_rules" in policy and policy["plain_language_rules"] is not None:
        rules = policy["plain_language_rules"]
        require(isinstance(rules, dict) or (isinstance(rules, list) and all(map(nonempty, rules))),
                "exposition_policy.plain_language_rules must be an object or array of non-empty strings")
    for flag in ("ban_opening_spoilers", "require_entity_ledger", "strict_cinema_gate", "strict_entity_triage"):
        if flag in policy and policy[flag] is not None:
            require(type(policy[flag]) is bool, f"exposition_policy.{flag} must be a boolean")


def validate_entity_registry(registry):
    fields(registry, ("schema", "entities"), "entity registry")
    require(registry["schema"] == "entity_registry/3", "unsupported entity registry schema")
    if "non_entity_terms" in registry and registry["non_entity_terms"] is not None:
        for entry in records(registry["non_entity_terms"], "non_entity_terms"):
            fields(entry, ("term", "reason"), "non_entity_term")
            require(nonempty(entry["term"]) and nonempty(entry["reason"]),
                    "non_entity_terms entries require non-empty term and reason")
    entities = fields_map = registry["entities"]
    fields(fields_map, (), "entities")
    narrative_mode = registry.get("mode") == "narrative"
    for entity_id, entity in entities.items():
        require(ENTITY_ID.fullmatch(entity_id), f"invalid entity ID {entity_id}")
        fields(entity, (), entity_id)
        is_narrative = narrative_mode or "canonical_name" in entity
        if is_narrative:
            fields(entity, _NARRATIVE_ENTITY_FIELDS, entity_id)
        if "entity_class" in entity:
            require(entity["entity_class"] in ENTITY_CLASSES, f"{entity_id}: invalid entity_class")
        if "canonical_name" in entity:
            require(nonempty(entity["canonical_name"]), f"{entity_id}: empty canonical_name")
        if "aliases" in entity and entity["aliases"] is not None:
            require(isinstance(entity["aliases"], list) and all(map(nonempty, entity["aliases"])),
                    f"{entity_id}: aliases must be an array of non-empty strings")
        if "origin_mode" in entity:
            require(entity["origin_mode"] in ENTITY_ORIGIN_MODES, f"{entity_id}: invalid origin_mode")
        if "first_discovered_clock" in entity:
            first_clock = entity["first_discovered_clock"]
            if first_clock is None:
                require(entity.get("origin_mode") == "meta_frame",
                        f"{entity_id}: null first_discovered_clock is only allowed for meta_frame")
            else:
                clock(first_clock)
        if "introduced_at" in entity:
            intro = entity["introduced_at"]
            require(isinstance(intro, dict), f"{entity_id}: introduced_at must be an object")
            has_turn = "turn_id" in intro and intro["turn_id"] is not None
            has_shot = "shot_id" in intro and intro["shot_id"] is not None
            require(has_turn or has_shot, f"{entity_id}: introduced_at requires turn_id or shot_id")
            if has_turn:
                require(nonempty(intro["turn_id"]), f"{entity_id}: blank introduced_at.turn_id")
            if has_shot:
                require(nonempty(intro["shot_id"]), f"{entity_id}: blank introduced_at.shot_id")
            if "surface" in intro and intro["surface"] is not None:
                require(intro["surface"] in ENTITY_SURFACES, f"{entity_id}: invalid introduced_at.surface")
        if "depends_on_entities" in entity:
            deps = entity["depends_on_entities"]
            require(isinstance(deps, list), f"{entity_id}: depends_on_entities must be an array")
            if entity.get("origin_mode") == "crafted_from":
                require(bool(deps), f"{entity_id}: crafted_from requires non-empty depends_on_entities")
            for dep_id in deps:
                require(nonempty(dep_id) and ENTITY_ID.fullmatch(dep_id),
                        f"{entity_id}: invalid dependency entity ID {dep_id!r}")
                require(dep_id in entities, f"{entity_id}: unknown dependency entity {dep_id!r}")
        if "acquisition_evidence_refs" in entity and entity["acquisition_evidence_refs"] is not None:
            refs = entity["acquisition_evidence_refs"]
            require(isinstance(refs, list) and all(map(nonempty, refs)),
                    f"{entity_id}: acquisition_evidence_refs must contain non-empty strings")
        if "status" in entity:
            require(entity["status"] in ENTITY_STATUSES, f"{entity_id}: invalid status")
        if "allow_retroactive" in entity:
            require(type(entity["allow_retroactive"]) is bool,
                    f"{entity_id}: allow_retroactive must be a boolean")
            if entity["allow_retroactive"]:
                require(nonempty(entity.get("retroactive_reason")),
                        f"{entity_id}: allow_retroactive requires non-empty retroactive_reason")
        if "resolution_anchor" in entity and entity["resolution_anchor"] is not None:
            require(isinstance(entity["resolution_anchor"], dict) and bool(entity["resolution_anchor"]),
                    f"{entity_id}: resolution_anchor must be a non-empty object")
        if "closure_note" in entity and entity["closure_note"] is not None:
            require(nonempty(entity["closure_note"]), f"{entity_id}: closure_note must be non-empty")
        variants = entity.get("variants", {})
        fields(variants, (), f"{entity_id} variants")
        for variant_id, variant in variants.items():
            label = f"{entity_id}@{variant_id}"
            fields(variant, ("valid_clock_range", "event_evidence_refs", "appearance_refs"), label)
            bounds = variant["valid_clock_range"]
            require(isinstance(bounds, list) and len(bounds) == 2 and clock_le(*bounds),
                    f"invalid clock range for {label}")
            for key in ("event_evidence_refs", "appearance_refs"):
                require(isinstance(variant[key], list) and all(map(nonempty, variant[key])),
                        f"{label} {key} must contain reference IDs")
            require(not set(variant["event_evidence_refs"]) & set(variant["appearance_refs"]),
                    f"{label} event and appearance references must be distinct")


def validate_episode_direction(direction):
    arrays = ("speech_turns", "color_script", "locations", "foley_cues", "shots", "subtitles")
    fields(direction, ("schema", "format_profile", "exposition_policy", "contestant", "speakers",
                       *arrays), "episode direction")
    require(direction["schema"] == "episode_direction/2", "unsupported episode direction schema")
    profile = direction["format_profile"]
    require((profile.get("kind") if isinstance(profile, dict) else profile) in FORMATS, "invalid format profile")
    validate_exposition_policy(direction["exposition_policy"])
    validate_contestant(direction["contestant"])
    speakers = direction["speakers"]
    fields(speakers, (), "speakers")
    for speaker_id, speaker in speakers.items():
        fields(speaker, ("role",), speaker_id)
        require(speaker["role"] in {"narrator", "contestant"}, f"invalid speaker role {speaker_id}")
    require(sorted(speaker["role"] for speaker in speakers.values()) == ["contestant", "narrator"],
            "declare one narrator and one contestant")
    turns = records(direction["speech_turns"], "speech turns", "id")
    for turn in turns:
        fields(turn, ("speaker", "text", "verbatim", "source_ref", "audio_path", "word_timestamps_path",
                      "pause_before_s", "pause_after_s", "delivery"), turn["id"])
        require(turn["speaker"] in speakers and nonempty(turn["text"]) and type(turn["verbatim"]) is bool,
                f"invalid speech turn {turn['id']}")
        require(nonempty(turn["audio_path"]) and nonempty(turn["word_timestamps_path"]),
                f"{turn['id']}: missing audio or word timing path")
        for key in ("pause_before_s", "pause_after_s"):
            number(turn[key], key, 0)
    scenes = records(direction["color_script"], "color script", "scene_id")
    for scene in scenes:
        fields(scene, ("polarity", "hud_lighting", "hud_weather", "target_brightness_band"), "scene")
        require(scene["polarity"] in POLARITIES, "invalid scene polarity")
        require(nonempty(scene["hud_lighting"]) and nonempty(scene["hud_weather"]),
                "color script needs HUD lighting and weather")
        band = scene["target_brightness_band"]
        require(isinstance(band, list) and len(band) == 2, "invalid brightness band")
        number(band[0], "minimum brightness", 0, 255)
        number(band[1], "maximum brightness", band[0], 255)
    scene_ids = {scene["scene_id"] for scene in scenes}
    for shot in records(direction["shots"], "shots", "shot_id"):
        fields(shot, ("scene_id", "kind", "start_anchor", "end_anchor", "transition_in", "camera_verb",
                      "travel_vector", "game_clock", "entity_variants_used", "payload"), shot["shot_id"])
        require(shot["scene_id"] in scene_ids and shot["kind"] in SHOT_KINDS, "invalid shot scene or kind")
        require(shot["transition_in"] in TRANSITIONS and shot["camera_verb"] in CAMERA_VERBS,
                "invalid transition or camera verb")
        vector = shot["travel_vector"]
        require(isinstance(vector, list) and len(vector) == 2, "travel_vector must be [x, y]")
        for component in vector:
            number(component, "travel component", -1, 1)
        clock(shot["game_clock"])
        fields(shot["payload"], (), "shot payload")
        require(isinstance(shot["entity_variants_used"], list)
                and all(map(nonempty, shot["entity_variants_used"])), "invalid entity variant references")
        payload = shot["payload"]
        kind = shot["kind"]
        ref = shot.get("backdrop_ref")
        require(ref is None or nonempty(ref), "invalid backdrop reference")
        require(kind not in OVERLAY_KINDS or nonempty(ref),
                f"{shot['shot_id']}: live backdrop_ref required")
        require("loupes" not in shot, "use payload.proof_chips")
        for reveal in records(shot.get("reveals", []), "reveals"):
            fields(reveal, ("text", "onset_anchor"), "reveal")
            require(nonempty(reveal["text"]), "reveal text must not be empty")
        if kind in {"full_bleed_panel", "gameplay_spotlight"}:
            require(nonempty(payload.get("image_path")), f"{kind} requires image_path")
        has_panel_video_field = any(k in payload and payload[k] is not None for k in PANEL_VIDEO_FIELDS)
        if has_panel_video_field:
            require(kind == "full_bleed_panel",
                    f"{shot['shot_id']}: panel video fields are only valid on full_bleed_panel")
            require(nonempty(payload.get("video_path")),
                    f"{shot['shot_id']}: full_bleed_panel video fields require video_path")
            if payload.get("video_receipt_ref") is not None:
                require(nonempty(payload["video_receipt_ref"]),
                        f"{shot['shot_id']}: video_receipt_ref must be non-empty")
            if payload.get("source_keyframe_sha256") is not None:
                _require_sha256(payload["source_keyframe_sha256"],
                                f"{shot['shot_id']}.source_keyframe_sha256")
            if payload.get("video_playback") is not None:
                validate_video_playback(payload["video_playback"], f"{shot['shot_id']}.video_playback")
            if payload.get("video_audit_receipt") is not None:
                validate_video_audit_receipt(payload["video_audit_receipt"],
                                             f"{shot['shot_id']}.video_audit_receipt")
        if "layers" in payload and payload["layers"] is not None:
            require(kind in {"full_bleed_panel", "tile_layer_diagram"},
                    "layers requires full_bleed_panel or tile_layer_diagram")
            layer_items = payload["layers"]
            if kind == "tile_layer_diagram":
                require(isinstance(layer_items, list) and len(layer_items) == 2
                        and all(map(nonempty, layer_items)),
                        f"{shot['shot_id']}: tile_layer_diagram layers must be two non-empty strings")
            else:
                require(isinstance(layer_items, list), "panel layers must be an array")
                for idx, layer_entry in enumerate(layer_items):
                    if isinstance(layer_entry, str):
                        require(nonempty(layer_entry),
                                f"{shot['shot_id']}: panel layer {idx} path must be non-empty")
                    else:
                        fields(layer_entry, ("image_path",), f"{shot['shot_id']} panel layer {idx}")
                        require(nonempty(layer_entry["image_path"]),
                                f"{shot['shot_id']}: panel layer {idx} image_path must be non-empty")
                        if "parallax" in layer_entry and layer_entry["parallax"] is not None:
                            number(layer_entry["parallax"], f"panel layer {idx} parallax")
                        if "receipt_ref" in layer_entry and layer_entry["receipt_ref"] is not None:
                            require(nonempty(layer_entry["receipt_ref"]),
                                    f"{shot['shot_id']}: panel layer {idx} receipt_ref must be non-empty")
        if kind == "terrain_map":
            map_spec = payload.get("map_spec")
            fields(map_spec, (), "map_spec")
            if map_spec.get("environment") is not None:
                validate_map_environment(map_spec["environment"], f"{shot['shot_id']}.map_spec.environment")
            if map_spec.get("environment_end") is not None:
                validate_map_environment(map_spec["environment_end"],
                                         f"{shot['shot_id']}.map_spec.environment_end")
            records(payload.get("segments", []), "segments")
        if kind == "gameplay_clip":
            sequence = records(payload.get("frames", []), "gameplay frames")
            require(bool(sequence) != nonempty(payload.get("clip_path")),
                    "gameplay_clip needs exactly one of frames or clip_path")
            for entry in sequence:
                require(nonempty(entry.get("image_path")), "gameplay frame requires image_path")
            if "playback_fps" in payload and payload["playback_fps"] is not None:
                rate = number(payload["playback_fps"], "playback_fps", maximum=FPS)
                require(rate > 0, "playback_fps must be positive")
        for key in ("steps", "slots"):
            records(payload.get(key, []), key)
        chain = payload.get("icon_chain", [])
        require(not chain or kind in {"full_bleed_panel", "gameplay_clip"}, "unsupported icon chain")
        require(payload.get("corner", "tr") in {"tl", "tr", "bl"}, "invalid icon chain corner")
        for item in records(chain, "icon chain"):
            require(nonempty(item.get("icon_id")), "icon chain item requires icon_id")
        if "proof_layout" in payload and payload["proof_layout"] is not None:
            require(kind in GAMEPLAY_KINDS, "proof_layout requires gameplay")
            require(payload["proof_layout"] in PROOF_LAYOUTS, "invalid proof_layout")
        chips = records(payload.get("proof_chips", []), "proof chips")
        require(not chips or kind in GAMEPLAY_KINDS, "proof chips require gameplay")
        if kind == "gameplay_spotlight":
            require(chips, "gameplay_spotlight requires a proof chip")
            context = payload.get("context_frames", 24)
            require(type(context) is int and 18 <= context <= 30, "context_frames must be 18–30")
            number(payload.get("scrim", .40), "spotlight vignette", .35, .45)
        for chip in chips:
            fields(chip, ("source_path", "roi", "callout"), "proof chip")
            require(nonempty(chip["source_path"]), "proof chip needs a sealed source_path")
            require(nonempty(chip["callout"]) and len(chip["callout"].split()) <= 5,
                    "proof callout must have one to five words")
            if "origin_label" in chip and chip["origin_label"] is not None:
                require(nonempty(chip["origin_label"]) and 1 <= len(chip["origin_label"].split()) <= 4,
                        "proof origin_label must have one to four words")
            validate_box(chip["roi"], "proof ROI")
            number(chip.get("scale", 2), "proof scale", 1.8, 2.5)
        if "camera_path" in payload:
            require(kind in GAMEPLAY_KINDS and shot["camera_verb"] == "TRACK"
                    and not payload.get("clip_path"),
                    "camera_path requires TRACK on source images")
            require(not chips or (len(chips) == 1 and payload.get("proof_layout") == "dimmed_callout"),
                    "a camera path supports one inset in dimmed_callout layout")
            require(not any(entry.get("caption") or entry.get("clock_label")
                            for entry in payload.get("frames") or [payload]),
                    "camera path captures cannot carry interface labels")
        if "source_crop" in payload:
            require(kind in GAMEPLAY_KINDS, "source_crop requires gameplay")
            validate_box(payload["source_crop"], "crop_sanity")
    for ribbon in records(direction.get("chapter_ribbons", []), "chapter ribbons"):
        fields(ribbon, ("text", "start_anchor", "end_anchor"), "ribbon")
        require(nonempty(ribbon["text"]), "empty chapter ribbon")
        require(ribbon.get("polarity", "daylight") in POLARITIES, "invalid ribbon polarity")
    for location in records(direction["locations"], "locations"):
        fields(location, ("loc_id", "ambience_path", "start_anchor", "end_anchor"), "location")
        loc_id = location["loc_id"]
        require(nonempty(loc_id) and ENTITY_ID.fullmatch(loc_id) and loc_id.startswith("loc:"),
                "invalid location ID")
    for cue in records(direction["foley_cues"], "Foley cues"):
        fields(cue, ("anchor", "audio_path"), "Foley cue")
    for subtitle in records(direction["subtitles"], "subtitles"):
        fields(subtitle, ("start_anchor", "end_anchor", "text"), "subtitle")


def validate_box(box, label, source_size=None):
    require(isinstance(box, (list, tuple)) and len(box) == 4
            and all(type(n) is int for n in box), f"{label}: expected four integer coordinates")
    x, y, right, bottom = box
    require(0 <= x < right and 0 <= y < bottom, f"{label}: empty or negative box")
    if source_size is not None:
        require(right <= source_size[0] and bottom <= source_size[1], f"{label}: outside source")
    return tuple(box)


def validate_crop_sanity(source_crop, source_size):
    box = source_crop if source_crop is not None else (0, 0, *source_size)
    x, y, right, bottom = validate_box(box, "crop_sanity", source_size)
    w, h = right - x, bottom - y
    require(5 * w >= 2 * source_size[0] and 5 * h >= 2 * source_size[1]
            and 5 * max(w, h) <= 12 * min(w, h),
            "crop_sanity: capture must retain 40% of each dimension with aspect at most 2.4")
    return x, y, right, bottom


def gameplay_crops(payload, dimensions):
    """Check both ends of each linear camera move against its actual source."""
    crops = []
    path = payload.get("camera_path")
    if "camera_path" in payload:
        require(isinstance(path, list) and len(path) == len(dimensions),
                "camera_path needs one move per capture")
    for index, size in enumerate(dimensions):
        bounds = validate_crop_sanity(payload.get("source_crop"), size)
        if path is None:
            crops.append((bounds, size))
            continue
        move = path[index]
        require(isinstance(move, list) and len(move) == 2, "expected two camera rectangles")
        for box in move:
            require(isinstance(box, list), "expected a camera rectangle")
            x, y, r, b = validate_crop_sanity(box, size)
            require(bounds[0] <= x and bounds[1] <= y and r <= bounds[2] and b <= bounds[3],
                    "camera rectangle outside source_crop")
            require((r-x) * SIZE[1] == (b-y) * SIZE[0], "camera rectangle must match canvas aspect")
            crops.append((box, size))
    return crops


def validate_theme_pack(theme):
    fields(theme, ("schema", *POLARITIES), "theme pack")
    require(theme["schema"] == "theme_pack/2", "unsupported theme pack schema")
    for polarity in POLARITIES:
        fields(theme[polarity], ("ink", "accent", "dip"), polarity)
    if theme.get("contestant_voice") is not None:
        cv = theme["contestant_voice"]
        fields(cv, (), "theme.contestant_voice")
        for key in ("accent", "panel", "ink"):
            if key in cv and cv[key] is not None:
                require(nonempty(cv[key]), f"theme.contestant_voice.{key} must be non-empty")
        if "panel_alpha" in cv and cv["panel_alpha"] is not None:
            number(cv["panel_alpha"], "theme.contestant_voice.panel_alpha", 0, 255)


def load_timeline(path):
    document = read_document(Path(path))
    require(document["schema"] == "resolved_timeline/2" and document["fps"] == FPS
            and document["sample_rate"] == SAMPLE_RATE, "unsupported resolved timeline")
    records(document.get("speech_turns"), "speech turns", "id")
    return document
