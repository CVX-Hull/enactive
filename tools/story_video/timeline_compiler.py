"""Compile authored speech-relative anchors into a single write-once JSON timeline.

Anchors use {turn_id, edge, offset_s?}, where edge is turn_start, turn_end,
word_start, or word_end. Word edges also take a zero-based word_index.
"""

import copy
import json
import math
import subprocess
from pathlib import Path

from .schema import (
    ContractError, FPS, SAMPLE_RATE, TRANSITIONS, local_path, nonempty, number, read_document,
    records, require, validate_box, validate_crop_sanity, validate_entity_registry,
    validate_episode_direction,
)

SAMPLES_PER_FRAME = SAMPLE_RATE // FPS


def probe_duration(path):
    output = subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-select_streams", "a:0",
        "-show_entries", "stream=duration,duration_ts,time_base:format=duration", "-of", "json", path,
    ])
    probe = json.loads(output)
    require(bool(probe["streams"]), f"no audio stream in {path}")
    stream = probe["streams"][0]
    if "duration_ts" in stream:
        numerator, denominator = map(int, stream["time_base"].split("/"))
        return stream["duration_ts"] * numerator / denominator
    return float(stream.get("duration") or probe["format"]["duration"])


def compile_timeline(direction, output_path, *, asset_root=None, measurements=None, registry=None):
    """Write resolved JSON once and return its path.

    Optional measurements map turn IDs to {duration_s, words}. Without them,
    duration comes from ffprobe and words from the turn's local JSON file.
    Registry, backdrop evidence, and speech_sources (source_ref to exact quote)
    can be embedded in the direction data. Payload step anchors accept the same
    anchor structure as reveal onsets. Sequence frames without anchors are
    distributed across the shot.
    """
    root = Path(asset_root or (Path(direction).parent if isinstance(direction, (str, Path)) else "."))
    data = copy.deepcopy(read_document(direction))
    validate_episode_direction(data)
    if registry is not None:
        data["entity_registry"] = read_document(registry)
    if "entity_registry" in data:
        validate_entity_registry(data["entity_registry"])

    turns = {}
    words = []
    word_groups = {}
    cursor = 0
    previous = None
    for turn in data["speech_turns"]:
        turn_id = turn["id"]
        path = local_path(turn["audio_path"], root)
        turn["audio_path"] = path
        measurement = (measurements or {}).get(turn_id)
        if measurement is None:
            timing_path = local_path(turn["word_timestamps_path"], root)
            turn["word_timestamps_path"] = timing_path
            timing = read_document(timing_path)
            measurement = {
                "duration_s": probe_duration(path),
                "words": timing["words"] if isinstance(timing, dict) else timing,
            }
        duration = round(SAMPLE_RATE * number(measurement["duration_s"], "audio duration", .04))
        before = round(SAMPLE_RATE * turn["pause_before_s"])
        if previous and previous["speaker"] != turn["speaker"]:
            since_last_end = cursor - previous["end_sample"]
            before = max(before, round(.35 * SAMPLE_RATE) - since_last_end)
        start = cursor + before
        end = start + duration
        turn.update(
            start_sample=start, end_sample=end, start_s=start / SAMPLE_RATE,
            end_s=end / SAMPLE_RATE, duration_s=duration / SAMPLE_RATE,
        )
        turns[turn_id] = turn
        previous = turn
        cursor = end + round(SAMPLE_RATE * turn["pause_after_s"])
        group = []
        word_end = 0.0
        for token in records(measurement["words"], "word timings"):
            require(nonempty(token.get("word")), f"{turn_id}: blank timed word")
            left = number(token.get("start_s"), "word start", word_end, measurement["duration_s"])
            right = number(token.get("end_s"), "word end", left, measurement["duration_s"])
            require(right > left, f"{turn_id}: empty word timing")
            word_end = right
            group.append({
                "turn_id": turn_id, "speaker": turn["speaker"], "word": token["word"],
                "start_s": (start + round(left * SAMPLE_RATE)) / SAMPLE_RATE,
                "end_s": (start + round(right * SAMPLE_RATE)) / SAMPLE_RATE,
            })
        require(group, f"{turn_id}: missing word timings")
        word_groups[turn_id] = group
        words.extend(group)
    require(turns and data["shots"], "timeline needs speech and visual shots")

    def resolve(anchor):
        require(isinstance(anchor, dict) and anchor.get("turn_id") in turns, f"unknown anchor {anchor}")
        turn_id = anchor["turn_id"]
        edge = anchor.get("edge")
        if edge in {"turn_start", "turn_end"}:
            base = turns[turn_id][edge[5:] + "_s"]
        else:
            index = anchor.get("word_index")
            require(edge in {"word_start", "word_end"} and type(index) is int
                    and 0 <= index < len(word_groups[turn_id]), f"invalid word anchor {anchor}")
            base = word_groups[turn_id][index][edge[5:] + "_s"]
        sample = round((base + number(anchor.get("offset_s", 0), "anchor offset")) * SAMPLE_RATE)
        require(sample >= 0, f"anchor precedes timeline: {anchor}")
        return sample

    shots = data["shots"]
    end_frame = 0
    for index, shot in enumerate(shots):
        shot_id = shot["shot_id"]
        left = resolve(shot["start_anchor"])
        right = resolve(shot["end_anchor"])
        start_frame = round(left / SAMPLES_PER_FRAME)
        next_frame = (math.ceil(right / SAMPLES_PER_FRAME) if index == len(shots) - 1
                      else round(right / SAMPLES_PER_FRAME))
        require(start_frame == end_frame and next_frame > start_frame,
                f"{shot_id}: visual timeline has a gap, overlap, or empty shot")
        require(index > 0 or shot["transition_in"] == "hard_cut", "opening shot has no outgoing image")
        shot.update(
            start_frame=start_frame, end_frame=next_frame,
            start_s=start_frame / FPS, end_s=next_frame / FPS,
            transition_frames=math.ceil(TRANSITIONS[shot["transition_in"]] * FPS),
        )
        end_frame = next_frame
        payload = shot["payload"] = copy.deepcopy(shot["payload"])

        def onset(anchor, default):
            sample = resolve(anchor) if anchor is not None else default
            frame = start_frame if sample == left else max(start_frame, math.ceil(sample / SAMPLES_PER_FRAME))
            require(sample >= left and frame < end_frame, f"{shot_id}: onset outside shot")
            return frame

        for key in ("image_path", "clip_path", "portrait_path", "thumbnail_path"):
            if key in payload:
                payload[key] = local_path(payload[key], root)
        if shot["kind"] == "full_bleed_panel" and "layers" in payload:
            layer_items = payload["layers"]
            require(isinstance(layer_items, list), f"{shot_id}: panel layers must be an array")
            resolved_layers = []
            for idx, layer_entry in enumerate(layer_items):
                if isinstance(layer_entry, str):
                    resolved_layers.append(local_path(layer_entry, root))
                elif isinstance(layer_entry, dict):
                    require(nonempty(layer_entry.get("image_path")),
                            f"{shot_id}: panel layer {idx} requires non-empty image_path")
                    resolved_layers.append({
                        **layer_entry,
                        "image_path": local_path(layer_entry["image_path"], root),
                    })
                else:
                    raise ContractError(f"{shot_id}: panel layer {idx} must be a path or object")
            payload["layers"] = resolved_layers
        shot["reveals"] = [dict(entry) for entry in shot.get("reveals", [])]
        timed = ("steps", "slots", "icon_chain", "proof_chips", "frames", "segments")
        for key in timed:
            if key in payload:
                payload[key] = [dict(entry) for entry in payload[key]]
        frames_list = payload.get("frames", [])
        playback_fps = payload.get("playback_fps")
        use_playback_fps = (
            shot["kind"] == "gameplay_clip"
            and bool(frames_list)
            and playback_fps is not None
            and not any(entry.get("step_anchor") or entry.get("onset_anchor") for entry in frames_list)
        )
        for key, entries in (("reveals", shot["reveals"]),
                             *((key, payload.get(key, [])) for key in timed if key != "segments")):
            for i, entry in enumerate(entries):
                default = left
                if key == "frames" and i:
                    if use_playback_fps:
                        step_f = max(1, round(FPS / number(playback_fps, "playback_fps", 2.0, 12.0)))
                        avail = end_frame - start_frame
                        if (len(entries) - 1) * step_f >= avail:
                            require(avail >= len(entries), f"{shot_id}: too many frames for shot duration")
                            target_f = start_frame + i * (avail - 1) // (len(entries) - 1)
                        else:
                            target_f = start_frame + i * step_f
                        default = target_f * SAMPLES_PER_FRAME
                    else:
                        default = (start_frame + i * (end_frame - start_frame) // len(entries)) * SAMPLES_PER_FRAME
                if key == "proof_chips" and shot["kind"] == "gameplay_spotlight":
                    default = (start_frame + payload.get("context_frames", 24)) * SAMPLES_PER_FRAME
                anchor = entry.get("step_anchor", entry.get("onset_anchor"))
                frame = onset(anchor, default)
                entry.update(onset_frame=frame, onset_s=frame / FPS)
                for path_key in ("image_path", "source_path"):
                    if path_key in entry:
                        entry[path_key] = local_path(entry[path_key], root)
        frames = payload.get("frames", [])
        if frames:
            require(frames[0]["onset_frame"] == start_frame and
                    all(a["onset_frame"] < b["onset_frame"] for a, b in zip(frames, frames[1:])),
                    f"{shot_id}: sequence must begin at the cut with strictly increasing onsets")
        if shot["kind"] == "gameplay_spotlight":
            earliest = min(chip["onset_frame"] for chip in payload["proof_chips"])
            require(earliest >= start_frame + payload.get("context_frames", 24),
                    f"{shot_id}: proof chip obscures the establishing beat")
        if shot["kind"] in {"gameplay_clip", "gameplay_spotlight"}:
            from .gameplay_view import capture_dimensions, image_source

            for size in capture_dimensions(shot):
                validate_crop_sanity(payload.get("source_crop"), size)
            for chip in payload.get("proof_chips", []):
                validate_box(chip["roi"], "proof ROI", image_source(chip["source_path"]).size)
        if shot["kind"] == "terrain_map":
            for node in payload["map_spec"].get("nodes", []):
                if "discovery_anchor" in node:
                    node["discovery_frame"] = onset(node["discovery_anchor"], left)
        for segment in payload.get("segments", []):
            start = onset(segment.get("start_anchor"), left)
            end = round(resolve(segment["end_anchor"]) / SAMPLES_PER_FRAME) if "end_anchor" in segment else end_frame
            require(start < end <= end_frame, f"{shot_id}: segment outside shot")
            segment.update(start_frame=start, end_frame=end)

    contestant_turns = [
        turn for turn in turns.values()
        if data["speakers"][turn["speaker"]]["role"] == "contestant"
    ]
    for turn in contestant_turns:
        first_frame = math.ceil(turn["start_sample"] / SAMPLES_PER_FRAME)
        end_identity = math.ceil(turn["end_sample"] / SAMPLES_PER_FRAME)
        for shot in shots:
            if shot["start_frame"] < end_identity and shot["end_frame"] > first_frame:
                onset_f = max(first_frame, shot["start_frame"])
                end_f = min(end_identity, shot["end_frame"])
                shot["identity_onset_frame"] = min(onset_f, shot.get("identity_onset_frame", onset_f))
                shot["identity_end_frame"] = max(end_f, shot.get("identity_end_frame", end_f))

    total_samples = end_frame * SAMPLES_PER_FRAME
    require(total_samples >= cursor, "shots truncate authored dialogue or trailing pause")

    def span(entry):
        start = resolve(entry["start_anchor"])
        end = resolve(entry["end_anchor"])
        require(start < end <= total_samples, "empty or out-of-range span")
        entry.update(start_sample=start, end_sample=end, start_s=start / SAMPLE_RATE, end_s=end / SAMPLE_RATE)

    for ribbon in data.setdefault("chapter_ribbons", []):
        span(ribbon)
        start = math.ceil(ribbon["start_sample"] / SAMPLES_PER_FRAME)
        end = math.ceil(ribbon["end_sample"] / SAMPLES_PER_FRAME)
        require(start < end, "chapter ribbon has no visible frames")
        require(all(shot["kind"] in {"full_bleed_panel", "terrain_map", "gameplay_clip", "gameplay_spotlight"}
                    for shot in shots if shot["start_frame"] < end and shot["end_frame"] > start),
                "chapter ribbon must run over a live scene")
        ribbon.update(start_frame=start, end_frame=end, start_s=start / FPS, end_s=end / FPS)
    ribbons = sorted(data["chapter_ribbons"], key=lambda ribbon: ribbon["start_frame"])
    require(all(a["end_frame"] <= b["start_frame"] for a, b in zip(ribbons, ribbons[1:])),
            "chapter ribbons overlap")

    for location in data["locations"]:
        span(location)
        location["ambience_path"] = local_path(location["ambience_path"], root)
    data["locations"].sort(key=lambda row: row["start_sample"])
    for cue in data["foley_cues"]:
        start = resolve(cue["anchor"])
        require(start < total_samples, "Foley onset outside timeline")
        cue.update(start_sample=start, start_s=start / SAMPLE_RATE,
                   audio_path=local_path(cue["audio_path"], root))
    for subtitle in data["subtitles"]:
        span(subtitle)
        require(nonempty(subtitle["text"]), "empty subtitle")
    data["subtitles"].sort(key=lambda row: row["start_sample"])
    require(all(a["end_sample"] <= b["start_sample"] for a, b in zip(data["subtitles"], data["subtitles"][1:])),
            "overlapping subtitles")

    affect = data.setdefault("affect", {"owner": "NONE", "cues": []})
    cues = records(affect["cues"], "affect cues")
    require(affect["owner"] == "NONE" and not cues, "AFFECT must be absent")

    for backdrop in data.get("backdrops", {}).values():
        if "image_path" in backdrop:
            backdrop["image_path"] = local_path(backdrop["image_path"], root)
    for receipt in data.get("receipts", {}).values():
        receipt["path"] = local_path(receipt["path"], root)
    data.update(
        schema="resolved_timeline/2", fps=FPS, sample_rate=SAMPLE_RATE,
        total_frames=end_frame, total_samples=total_samples,
        duration_s=end_frame / FPS, master_words=words,
    )
    serialized = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    output_path = Path(output_path)
    with output_path.open("x") as stream:
        stream.write(serialized)
    return output_path
