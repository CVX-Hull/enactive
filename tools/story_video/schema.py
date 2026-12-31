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
STAGE = (64, 72, 1192, 592)
SUBTITLE = (64, 616, 1192, 680)
FONT_SIZES = frozenset({18, 22, 26, 32, 42, 64})
POLARITIES = {"nocturne", "daylight"}
FORMATS = {
    "series_ep1", "series_ep2+", "series_episode", "standalone_episode", "short_highlight",
    "long_in_depth", "case_study", "multi_start_comparison", "edited_montage",
}
SHOT_KINDS = {
    "full_bleed_panel", "terrain_map", "gameplay_clip", "gameplay_spotlight",
    "workbench", "diegetic_card", "intro_stage", "metaphor_stage", "tile_layer_diagram",
}
GAMEPLAY_KINDS = {"gameplay_spotlight", "gameplay_clip"}
OVERLAY_KINDS = {"workbench", "diegetic_card", "intro_stage", "metaphor_stage", "tile_layer_diagram"}
TRANSITIONS = {"hard_cut": 0, "dissolve": 0.35, "dip_to_dark": 0.70}
CAMERA_VERBS = {"HOLD", "PUSH_IN", "PULL_BACK", "TRACK", "PARALLAX_SHIFT"}
SETTLE_S = 0.35
PANEL_FIELDS = (
    "event_evidence", "observed_state", "spatial_relations", "game_mechanic",
    "physical_interpretation", "permitted_vs_forbidden",
)
ENTITY_ID = re.compile(r"(?:char|veh|loc|item|person|goal|term|contestant):[^\s@:]+")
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


def validate_entity_registry(registry):
    fields(registry, ("schema", "entities"), "entity registry")
    require(registry["schema"] == "entity_registry/2", "unsupported entity registry schema")
    fields(registry["entities"], (), "entities")
    for entity_id, entity in registry["entities"].items():
        require(ENTITY_ID.fullmatch(entity_id), f"invalid entity ID {entity_id}")
        fields(entity, ("variants",), entity_id)
        fields(entity["variants"], (), f"{entity_id} variants")
        for variant_id, variant in entity["variants"].items():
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
    require(isinstance(direction["exposition_policy"], dict) or nonempty(direction["exposition_policy"]),
            "missing exposition policy")
    fields(direction["contestant"], ("id", "display_name"), "contestant")
    contestant_id = direction["contestant"]["id"]
    require(nonempty(contestant_id) and ENTITY_ID.fullmatch(contestant_id)
            and contestant_id.startswith("contestant:") and nonempty(direction["contestant"]["display_name"]),
            "invalid contestant")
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
        if kind == "terrain_map":
            fields(payload.get("map_spec"), (), "map_spec")
            records(payload.get("segments", []), "segments")
        if kind == "gameplay_clip":
            sequence = records(payload.get("frames", []), "gameplay frames")
            require(bool(sequence) != nonempty(payload.get("clip_path")),
                    "gameplay_clip needs exactly one of frames or clip_path")
            for entry in sequence:
                require(nonempty(entry.get("image_path")), "gameplay frame requires image_path")
        for key in ("steps", "slots"):
            records(payload.get(key, []), key)
        chain = payload.get("icon_chain", [])
        require(not chain or kind in {"full_bleed_panel", "gameplay_clip"}, "unsupported icon chain")
        require(payload.get("corner", "tr") in {"tl", "tr", "bl"}, "invalid icon chain corner")
        for item in records(chain, "icon chain"):
            require(nonempty(item.get("icon_id")), "icon chain item requires icon_id")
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
            validate_box(chip["roi"], "proof ROI")
            number(chip.get("scale", 2), "proof scale", 1.8, 2.5)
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


def validate_theme_pack(theme):
    fields(theme, ("schema", *POLARITIES), "theme pack")
    require(theme["schema"] == "theme_pack/2", "unsupported theme pack schema")
    for polarity in POLARITIES:
        fields(theme[polarity], ("ink", "accent", "dip"), polarity)


def load_timeline(path):
    document = read_document(Path(path))
    require(document["schema"] == "resolved_timeline/2" and document["fps"] == FPS
            and document["sample_rate"] == SAMPLE_RATE, "unsupported resolved timeline")
    records(document.get("speech_turns"), "speech turns", "id")
    return document
