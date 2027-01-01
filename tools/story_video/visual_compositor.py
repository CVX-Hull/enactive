"""Compose timed visual modes, preview sheets, and the delivered MP4."""

import argparse
import bisect
from collections import deque
import contextlib
import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps, ImageStat

from .audio_mixer import measure_audio
from .gameplay_view import (
    FFMPEG, _roi_inside_box, _same_path, clip_frames, frame_pill_width, panel_clip_frames,
    render_gameplay,
)
from .icon_library import icon_chain_width, render_icon_chain, render_tile_layer_diagram, render_workbench
from .map_renderer import render_terrain_map
from .media_probe import image_source, probe_media
from .schema import (
    ContractError, FPS, GAMEPLAY_KINDS, HEADER_BAND, SAMPLE_RATE, SETTLE_S, SIZE, STAGE, TITLE_SAFE,
    load_timeline, local_path, read_document, require, sha256, validate_crop_sanity,
    validate_theme_pack, write_json,
)
from .surface_cards import (
    ART, font, label, render_chapter_ribbon, render_diegetic_card,
    render_feathered_subtitle, render_intro_stage, render_live_backdrop, render_metaphor_stage,
    render_voice_preroll_plate,
)

OVERLAYS = {
    "diegetic_card": render_diegetic_card, "intro_stage": render_intro_stage,
    "metaphor_stage": render_metaphor_stage, "workbench": render_workbench,
    "tile_layer_diagram": render_tile_layer_diagram,
}
LIVING_KINDS = {
    "full_bleed_panel", "terrain_map", "gameplay_clip",
    "workbench", "tile_layer_diagram",
}


def _ease(fraction):
    p = min(1, max(0, fraction))
    return 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2


def _motion(shot, frame, *, scale=1.0):
    verb = shot["camera_verb"]
    t = _ease((frame - shot["start_frame"]) / max(1, shot["end_frame"] - shot["start_frame"]
                                                  - math.ceil(SETTLE_S * FPS)))
    vx, vy = shot["travel_vector"]
    s = float(scale)
    if verb == "PUSH_IN":
        return 1 + .16 * t * s, 0, 0
    if verb == "PULL_BACK":
        return 1 + .16 * (1 - t) * s, 0, 0
    if verb == "TRACK":
        return 1 + .16 * s, vx * t * s, vy * t * s
    if verb == "PARALLAX_SHIFT":
        return 1 + .12 * s, .6 * (vx or 1) * t * s, .6 * vy * t * s
    if verb == "ROI_FOCUS":
        return 1 + .18 * t * s, vx * t * s, vy * t * s
    return 1, 0, 0


def _gameplay_motion(shot, frame, source=None):
    verb = shot["camera_verb"]
    if verb == "HOLD":
        return (1, 0, 0), 0.0
    t = _ease((frame - shot["start_frame"]) / max(1, shot["end_frame"] - shot["start_frame"]
                                                  - math.ceil(SETTLE_S * FPS)))
    if verb != "ROI_FOCUS":
        return _motion(shot, frame), 0.0
    payload = shot["payload"]
    entries = payload.get("frames", [])
    entry = payload
    if entries:
        idx = bisect.bisect_right([row["onset_frame"] for row in entries], frame) - 1
        entry = entries[idx]
    frame_path = entry.get("image_path") if source is None else None
    img = source if source is not None else (image_source(frame_path) if frame_path else None)
    chips = [row for row in payload.get("proof_chips", []) if row["onset_frame"] <= frame]
    if img is not None and chips:
        crop = validate_crop_sanity(payload.get("source_crop"), img.size)
        for chip in chips:
            if _same_path(chip["source_path"], frame_path) and _roi_inside_box(chip["roi"], crop):
                cw = max(1, crop[2] - crop[0])
                ch = max(1, crop[3] - crop[1])
                rcx = (chip["roi"][0] + chip["roi"][2]) / 2.0
                rcy = (chip["roi"][1] + chip["roi"][3]) / 2.0
                nx = max(-1.0, min(1.0, 2.0 * ((rcx - crop[0]) / cw) - 1.0))
                ny = max(-1.0, min(1.0, 2.0 * ((rcy - crop[1]) / ch) - 1.0))
                return (1.0 + 0.08 * t, nx * t, ny * t), t
    return (1.0 + 0.08 * t, 0.0, 0.0), t


def _view(image, motion, resample):
    zoom, vx, vy = motion
    if zoom <= 1.0 + 1e-9:
        return image
    width, height = image.size
    w, h = min(width, width / zoom), min(height, height / zoom)
    x = max(0.0, min(width - w, (width - w) * (.5 + max(-1.0, min(1.0, vx)) / 2)))
    y = max(0.0, min(height - h, (height - h) * (.5 + max(-1.0, min(1.0, vy)) / 2)))
    return image.resize(image.size, resample, box=(x, y, x + w, y + h))


@lru_cache(maxsize=16)
def _panel(path):
    return ImageOps.fit(image_source(path), SIZE, ART)


@lru_cache(maxsize=16)
def _layer_rgba(path):
    with Image.open(path) as img:
        return ImageOps.fit(img.convert("RGBA"), SIZE, ART)


def _ribbon_bounds(ribbon, theme):
    face = theme.get("fonts", {}).get("mono")
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    width = math.ceil(probe.textlength(ribbon["text"], font=font(22, face)))
    return 112 + width


def _frame(shot, frame, timeline, theme, scene, source=None):
    payload, kind = shot["payload"], shot["kind"]
    polarity = scene["polarity"]
    colors = theme[polarity]
    active_ribbons = [
        ribbon for ribbon in timeline.get("chapter_ribbons", [])
        if ribbon["start_frame"] <= frame < ribbon["end_frame"]
    ]
    has_ribbon = bool(active_ribbons)
    ribbon_end_x = max((_ribbon_bounds(r, theme) for r in active_ribbons), default=0)
    if kind in GAMEPLAY_KINDS:
        gp_motion, roi_focus_t = _gameplay_motion(shot, frame, source)
        image, layout = render_gameplay(
            shot, frame, theme, colors, source,
            motion=gp_motion, roi_focus_t=roi_focus_t,
            has_ribbon=has_ribbon, ribbon_end_x=ribbon_end_x,
        )
    elif kind == "full_bleed_panel":
        pb = payload.get("video_playback") or {}
        motion_scale = float(pb.get("camera_motion_scale", 1.0)) if payload.get("video_path") else 1.0
        base_motion = _motion(shot, frame, scale=motion_scale)
        base_plate = (
            ImageOps.fit(source, SIZE, ART)
            if (payload.get("video_path") and source is not None)
            else _panel(payload["image_path"])
        )
        image = _view(base_plate, base_motion, ART).copy()
        layers = payload.get("layers", [])
        if layers:
            canvas = image.convert("RGBA")
            zoom, vx, vy = base_motion
            for layer_entry in layers:
                if isinstance(layer_entry, dict):
                    l_path = layer_entry["image_path"]
                    factor = float(layer_entry.get("parallax", 1.4))
                else:
                    l_path = layer_entry
                    factor = 1.4
                fg_motion = (
                    zoom,
                    max(-1.0, min(1.0, vx * factor)),
                    max(-1.0, min(1.0, vy * factor)),
                )
                fg = _view(_layer_rgba(l_path), fg_motion, ART)
                canvas = Image.alpha_composite(canvas, fg)
            image = canvas.convert("RGB")
        layout = [{"rect": [0, 0, *SIZE], "role": "full_bleed_art"}]
        if payload.get("title_overlay"):
            label(image, layout, payload["title_overlay"], (560, 74), 64, "#F8EFE0",
                  width=630, font_path=theme.get("fonts", {}).get("display"), role="title", stroke=3)
    elif kind == "terrain_map":
        image, layout = render_terrain_map(shot, frame, theme)
    else:
        backdrop = timeline["backdrops"][shot["backdrop_ref"]]
        t = _ease((frame - shot["start_frame"]) / max(1, shot["end_frame"] - shot["start_frame"]
                                                      - math.ceil(SETTLE_S * FPS)))
        bg_motion = (1 + .08 * t, .25 * t, 0)
        image = render_live_backdrop(backdrop["image_path"], polarity, theme, motion=bg_motion)
        layout = [{"rect": [0, 0, *SIZE], "role": "atmospheric_flank"}]
        if kind == "intro_stage":
            render_intro_stage(image, layout, shot, frame, theme, colors,
                               contestant=timeline.get("contestant"))
        else:
            OVERLAYS[kind](image, layout, shot, frame, theme, colors)
    left_header_used = 0
    if kind in GAMEPLAY_KINDS:
        gp_entries = payload.get("frames", [])
        gp_entry = payload
        gp_idx = 0
        if gp_entries:
            gp_idx = bisect.bisect_right([row["onset_frame"] for row in gp_entries], frame) - 1
            gp_entry = gp_entries[gp_idx]
        if gp_entry.get("clock_label"):
            left_header_used = 398
        if gp_entries:
            mono = theme.get("fonts", {}).get("mono")
            pill_w = frame_pill_width(gp_idx, len(gp_entries), mono)
            left_header_used = (410 + pill_w) if gp_entry.get("clock_label") else (HEADER_BAND[0] + pill_w)
    chain = payload.get("icon_chain")
    if chain:
        corner = payload.get("corner", "tr")
        chain_top_y = None
        if corner == "tr" and left_header_used > 0:
            chain_w = icon_chain_width(chain)
            if HEADER_BAND[2] - chain_w <= left_header_used + 12:
                chain_top_y = HEADER_BAND[3] + 8
        elif corner == "tl" and left_header_used > 0:
            chain_top_y = HEADER_BAND[3] + 8
        render_icon_chain(image, layout, chain, corner, theme, frame, top_y=chain_top_y)
    if kind != "diegetic_card":
        split_active = (
            kind in GAMEPLAY_KINDS
            and payload.get("proof_layout", "split_rail") == "split_rail"
            and any(row["onset_frame"] <= frame for row in payload.get("proof_chips", []))
        )
        dimmed_active = (
            kind in GAMEPLAY_KINDS
            and payload.get("proof_layout", "split_rail") == "dimmed_callout"
            and any(row["onset_frame"] <= frame for row in payload.get("proof_chips", []))
        )
        rev_x, rev_width, rev_y = 82, 1060, 455
        if split_active:
            rev_width = 620
        elif dimmed_active:
            proof_rects = [el["rect"] for el in layout if el["role"] == "proof"]
            if proof_rects:
                min_px = min(r[0] for r in proof_rects)
                max_px = max(r[2] for r in proof_rects)
                min_py = min(r[1] for r in proof_rects)
                max_py = max(r[3] for r in proof_rects)
                if min_px >= SIZE[0] // 2:
                    rev_x = 82
                    rev_width = max(180, min_px - 82 - 20)
                elif max_px <= SIZE[0] // 2:
                    rev_x = max_px + 20
                    rev_width = max(180, 1198 - rev_x)
                elif min_py >= 160:
                    rev_y = 100
                else:
                    rev_y = min(510, max_py + 16)
        y = rev_y
        for reveal in shot["reveals"]:
            if frame >= reveal["onset_frame"]:
                y += label(image, layout, reveal["text"], (rev_x, y), 26, width=rev_width, stroke=2) + 10
    for ribbon in active_ribbons:
        render_chapter_ribbon(image, layout, ribbon, frame, theme, polarity)
    return image, layout


def _sheet(path, entries, width):
    cols = min(3, max(1, len(entries)))
    height = width * 9 // 16
    stride = height + 76
    sheet = Image.new("RGB", (cols * (width + 16) + 16, math.ceil(max(1, len(entries)) / cols) * stride + 16),
                      "#171C21")
    for index, (frame, shot, scene, sample) in enumerate(entries):
        x, y = 16 + index % cols * (width + 16), 16 + index // cols * stride
        sheet.paste(frame.resize((width, height), Image.Resampling.LANCZOS), (x, y))
        labels = (shot["shot_id"], f"{shot['kind']}  ·  {sample / FPS:.2f}s",
                  f"{scene['polarity']}  ·  {shot['camera_verb']}")
        draw = ImageDraw.Draw(sheet)
        for line_index, line in enumerate(labels):
            face = font(18)
            if draw.textlength(line, font=face) > width:
                line += "…"
                while draw.textlength(line, font=face) > width:
                    line = line[:-2] + "…"
            draw.text((x, y + height + 2 + line_index * 22), line, font=face, fill="#EAE4D3")
    with Path(path).open("xb") as stream:
        sheet.save(stream, format="PNG")


def _source_progress(shot):
    """Measure captured changes, independent of the cut's pan, zoom and overlays."""
    payload = shot["payload"]
    frames = payload.get("frames")
    if shot["kind"] != "gameplay_clip" or not frames or not payload.get("camera_path"):
        return False
    # Compare the same pixels throughout. Ignore HUD changes outside the view.
    boxes = [box for move in payload["camera_path"] for box in move]
    left, top, right, bottom = zip(*boxes)
    common = (max(left), max(top), min(right), min(bottom))
    if common[2] <= common[0] or common[3] <= common[1]:
        return False
    # Do not credit observations hidden by the outgoing shot or dip.
    # Count a capture only if it reaches at least half opacity.
    transition = shot.get("transition_frames", 0)
    threshold = .75 if shot.get("transition_in") == "dip_to_dark" else .5
    visible_from = shot["start_frame"] + math.ceil(max(0, transition - 1) * threshold)
    distinct = set()
    for index, entry in enumerate(frames):
        if index + 1 < len(frames) and frames[index + 1]["onset_frame"] <= visible_from:
            continue
        image = image_source(entry["image_path"])
        image = image.crop(common)
        distinct.add(hashlib.sha256(image.tobytes()).digest())
    return len(distinct) >= 2 and len(distinct) * FPS >= 2 * (shot["end_frame"] - shot["start_frame"])


def _cinema_metrics(timeline, shot_records, static_hold, min_crop_ratio, *,
                    moving_frames=None, total_pairs=None):
    shots = timeline["shots"]
    total = timeline["total_frames"]
    digest_by_path = {}
    for row in timeline.get("receipts", {}).values():
        if row.get("path") and row.get("sha256"):
            digest_by_path[str(Path(row["path"]).resolve())] = row["sha256"]
    max_raw_run = run = 0
    limited_frames = limited_run = max_limited_run = 0
    eff_fps_values = []
    for shot in shots:
        if shot["kind"] in GAMEPLAY_KINDS:
            run += 1
            max_raw_run = max(max_raw_run, run)
        else:
            run = 0
        if shot["kind"] in GAMEPLAY_KINDS and not _source_progress(shot):
            limited_frames += shot["end_frame"] - shot["start_frame"]
            limited_run += 1
            max_limited_run = max(max_limited_run, limited_run)
        else:
            limited_run = 0
        if shot["kind"] == "gameplay_clip" and shot["payload"].get("frames"):
            unique_digests = set()
            for entry in shot["payload"]["frames"]:
                raw_p = entry["image_path"]
                resolved_p = str(Path(raw_p).resolve())
                digest = digest_by_path.get(resolved_p)
                if digest is None:
                    try:
                        digest = sha256(resolved_p)
                    except OSError:
                        digest = resolved_p
                unique_digests.add(digest)
            dur_s = max(1e-6, (shot["end_frame"] - shot["start_frame"]) / FPS)
            eff_fps_values.append(len(unique_digests) / dur_s)
    return {
        "flat_slide_pct": sum(shot["end_frame"]-shot["start_frame"] for shot in shots
                              if shot["kind"] in OVERLAYS and not shot.get("backdrop_ref")) / total,
        "living_visual_pct": sum(shot["end_frame"]-shot["start_frame"] for shot in shots
                                 if shot["kind"] in LIVING_KINDS) / total,
        "max_static_hold_s": static_hold / FPS,
        "min_crop_ratio": min_crop_ratio,
        "panel_count": sum(shot["kind"] == "full_bleed_panel" for shot in shots),
        "clip_count": sum(shot["kind"] == "gameplay_clip" for shot in shots),
        "map_count": sum(shot["kind"] == "terrain_map" for shot in shots),
        "icon_count": sum(len(row["icon_ids"]) for row in shot_records),
        "moving_frame_pct": (moving_frames / total_pairs) if total_pairs else None,
        "asl_s": (total / FPS) / max(1, len(shots)),
        "hold_verb_pct": sum(shot["camera_verb"] == "HOLD" for shot in shots) / max(1, len(shots)),
        "raw_gameplay_pct": sum(shot["end_frame"] - shot["start_frame"] for shot in shots
                                if shot["kind"] in GAMEPLAY_KINDS) / total,
        "max_consecutive_raw_gameplay_shots": max_raw_run,
        "low_cadence_gameplay_pct": limited_frames / total,
        "max_consecutive_low_cadence_shots": max_limited_run,
        "gameplay_clip_min_eff_fps": min(eff_fps_values) if eff_fps_values else None,
    }


_GEOMETRY_ROLES = frozenset({
    "world_viewport", "evidence_rail", "proof", "proof_source_roi",
    "card", "workbench_slot", "icon_chain", "chapter",
    "speaker_tag", "voice_meter", "subtitle",
})


def _rect_area(rect):
    return max(0, rect[2] - rect[0]) * max(0, rect[3] - rect[1])


def _overlap_area(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    return max(0, x1 - x0) * max(0, y1 - y0)


def _state_signature(layout):
    items = []
    for el in layout:
        role = el["role"]
        rect = el["rect"]
        if role == "map_label":
            r_key = (round(rect[0] / 16), round(rect[1] / 16),
                     round(rect[2] / 16), round(rect[3] / 16))
        else:
            r_key = tuple(rect)
        items.append((
            role, r_key, el.get("font_size"), el.get("icon_id"),
            el.get("speaker_role"), el.get("quoted"), el.get("surface"),
        ))
    return json.dumps(items, sort_keys=False)


def _build_layout_geometry(layout):
    canvas_area = float(SIZE[0] * SIZE[1])
    stage_area = float((STAGE[2] - STAGE[0]) * (STAGE[3] - STAGE[1]))
    subject = None
    for candidate_role in ("world_viewport", "proof_source_roi", "card"):
        subject = next((el for el in layout if el["role"] == candidate_role), None)
        if subject is not None:
            break
    out = []
    for el in layout:
        role = el["role"]
        if role not in _GEOMETRY_ROLES:
            continue
        x0, y0, x1, y1 = el["rect"]
        area = _rect_area(el["rect"])
        entry = {
            "role": role,
            "bbox_px": [x0, y0, x1, y1],
            "norm_bbox": [round(x0 / SIZE[0], 4), round(y0 / SIZE[1], 4),
                          round(x1 / SIZE[0], 4), round(y1 / SIZE[1], 4)],
            "area_pct_frame": round(area / canvas_area * 100.0, 2),
            "area_pct_stage": round(area / stage_area * 100.0, 2),
        }
        if subject is not None and el is not subject:
            s_rect = subject["rect"]
            s_area = max(1, _rect_area(s_rect))
            cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            scx, scy = (s_rect[0] + s_rect[2]) / 2.0, (s_rect[1] + s_rect[3]) / 2.0
            ov = _overlap_area(el["rect"], s_rect)
            overhang = max(
                0,
                s_rect[0] - x0,
                x1 - s_rect[2],
                s_rect[1] - y0,
                y1 - s_rect[3],
            )
            if ov > 0:
                side = "overlap"
            elif abs(cx - scx) >= abs(cy - scy):
                side = "right" if cx > scx else "left"
            else:
                side = "below" if cy > scy else "above"
            entry["rel_to_subject"] = {
                "subject_id": subject["role"],
                "dx_px": round(cx - scx, 1),
                "dy_px": round(cy - scy, 1),
                "side": side,
                "size_ratio": round(area / s_area, 3),
                "overlap_area_px": int(ov),
                "overhang_px": int(overhang),
            }
        for key in ("content_fill_ratio", "eff_scale", "requested_scale", "resample", "content_bbox"):
            if key in el:
                entry[key] = el[key]
        out.append(entry)
    return out


def _preview_static(shot):
    p = shot["payload"]
    if (p.get("clip_path") or (shot["kind"] == "full_bleed_panel" and p.get("video_path"))
            or shot["kind"] == "metaphor_stage"
            or (shot["kind"] == "full_bleed_panel" and shot["camera_verb"] != "HOLD")):
        return 0
    points = {shot["start_frame"], shot["end_frame"]}
    for items in (shot["reveals"], *(p.get(key, []) for key in
                  ("frames", "steps", "slots", "icon_chain", "proof_chips"))):
        points.update(item["onset_frame"] for item in items)
    intervals = []
    for segment in p.get("segments", []):
        start, end = segment["start_frame"], segment["end_frame"]
        if segment.get("kind") == "threat":
            end = shot["end_frame"]
        points.update((start, end))
        intervals.append((start, end))
    points = sorted(points)
    return max((b-a for a, b in zip(points, points[1:])
                if not any(start <= a < end for start, end in intervals)), default=0)


def compose_video(timeline_path, master_wav, theme_pack, output_dir, *,
                  audio_telemetry=None, animatic_only=False, allow_existing_dir=False):
    """Render one settled preview per shot or encode the full measured episode."""
    from .audit_checks import (
        audit_pre_render, check_brightness_envelope, check_cinema_metrics, check_layout_and_typography,
    )

    timeline = load_timeline(timeline_path)
    digest = sha256(timeline_path)
    theme_root = Path(theme_pack).resolve().parent if isinstance(theme_pack, (str, Path)) else None
    theme_pack = read_document(theme_pack)
    validate_theme_pack(theme_pack)
    if theme_root is not None:
        atlas = theme_pack.get("icon_atlas", {})
        if atlas.get("atlas_path"):
            atlas["atlas_path"] = local_path(atlas["atlas_path"], theme_root)
        for key, path in theme_pack.get("fonts", {}).items():
            if path:
                theme_pack["fonts"][key] = local_path(path, theme_root)
    pre = audit_pre_render(timeline_path)
    require(pre["passed"], f"pre-render audit failed: {pre['hard_failures']}")
    min_crop_ratio = next(check["min_crop_ratio"] for check in pre["checks"] if check["check"] == "crop_sanity")
    if not animatic_only:
        require(audio_telemetry and master_wav and audio_telemetry["timeline_sha256"] == digest
                and audio_telemetry["wav_sha256"] == sha256(master_wav),
                "audio master was produced from a different timeline or has changed")
    output = Path(output_dir).resolve()
    if not allow_existing_dir:
        require(not output.exists() or (output.is_dir() and not any(output.iterdir())),
                f"compose output directory must be fresh and empty: {output}")
    output.mkdir(parents=True, exist_ok=True)
    mp4 = output / "episode.mp4"
    scenes = {scene["scene_id"]: scene for scene in timeline["color_script"]}
    subtitles = timeline["subtitles"]
    subtitle_starts = [sub["start_s"] for sub in subtitles]
    shot_records, previews = [], []
    outgoing = None
    max_hold = hold = 0
    luma_window = deque(maxlen=8)
    moving_frames = total_pairs = 0

    def render(encoder=None):
        nonlocal outgoing, max_hold, hold, moving_frames, total_pairs
        turns_by_id = {t["id"]: t for t in timeline.get("speech_turns", ())}
        spf = SAMPLE_RATE // FPS
        for shot in timeline["shots"]:
            scene = scenes[shot["scene_id"]]
            colors = theme_pack[scene["polarity"]]
            first, last = shot["start_frame"], shot["end_frame"] - 1
            samples = [last] if animatic_only else range(first, last + 1)
            if shot["payload"].get("clip_path"):
                clip = clip_frames(shot, last if animatic_only else None)
            elif shot["kind"] == "full_bleed_panel" and shot["payload"].get("video_path"):
                clip = panel_clip_frames(shot, last if animatic_only else None)
            else:
                clip = None
            voice_spans = shot.get("contestant_voice_spans", ())
            states, icons = {}, set()
            crop_ratio = 1
            history = None
            settled_layout = []
            with contextlib.closing(clip) if clip else contextlib.nullcontext():
                for frame in samples:
                    image, layout = _frame(shot, frame, timeline, theme_pack, scene, next(clip) if clip else None)
                    history = image
                    step, transition = frame - first, shot["transition_frames"]
                    if not animatic_only and step < transition:
                        p = step / (transition - 1)
                        if shot["transition_in"] == "dissolve":
                            image = Image.blend(outgoing, image, p)
                        else:
                            dark = Image.new("RGB", SIZE, colors["dip"])
                            image = (Image.blend(outgoing, dark, 2 * p) if p <= .5
                                     else Image.blend(dark, image, 2 * p - 1))
                    else:
                        image = image.copy()
                    if not animatic_only:
                        luma = np.asarray(
                            image.crop((0, 0, SIZE[0], 588))
                            .resize((128, 72), Image.Resampling.BOX)
                            .convert("L"),
                            dtype=np.float32,
                        )
                        if luma_window:
                            mad = float(np.mean(np.abs(luma - luma_window[0])))
                            is_moving = mad >= 0.22
                            moving_frames += int(is_moving)
                            total_pairs += 1
                            hold = 1 if is_moving else hold + 1
                        else:
                            hold = 1
                        max_hold = max(max_hold, hold)
                        luma_window.append(luma)
                    active_span = next(
                        (sp for sp in voice_spans if sp["preroll_start_frame"] <= frame < sp["end_frame"]),
                        None,
                    )
                    env_val = 0.0
                    if active_span is not None:
                        t_obj = turns_by_id.get(active_span["turn_id"])
                        env = t_obj.get("voice_envelope") if t_obj else None
                        if env:
                            t_start_f = math.ceil(t_obj["start_sample"] / spf)
                            idx_e = frame - t_start_f
                            if 0 <= idx_e < len(env):
                                env_val = float(env[idx_e])
                    sub = bisect.bisect_right(subtitle_starts, frame / FPS) - 1
                    if sub >= 0 and frame / FPS < subtitles[sub]["end_s"]:
                        sub_obj = subtitles[sub]
                        if sub_obj.get("speaker_role") == "contestant":
                            render_feathered_subtitle(
                                image, layout, sub_obj, theme_pack,
                                voice_span=active_span, envelope_value=env_val, frame=frame,
                            )
                        else:
                            render_feathered_subtitle(image, layout, sub_obj, theme_pack)
                    elif active_span is not None and active_span["preroll_start_frame"] <= frame < active_span["start_frame"]:
                        render_voice_preroll_plate(
                            image, layout, active_span, theme_pack,
                            envelope_value=env_val, frame=frame,
                        )
                    signature = _state_signature(layout)
                    if signature not in states:
                        states[signature] = {"first_frame": frame, "elements": layout}
                    for element in layout:
                        if element["role"] == "icon":
                            icons.add(element["icon_id"])
                        if "crop_ratios" in element:
                            crop_ratio = min(crop_ratio, *element["crop_ratios"])
                    if encoder:
                        encoder.stdin.write(image.tobytes())
                    if frame == last:
                        settled_layout = layout
                        previews.append((image, shot, scene, frame))
            outgoing = history
            shot_records.append({
                "shot_id": shot["shot_id"], "kind": shot["kind"], "camera_verb": shot["camera_verb"],
                "start_frame": first, "end_frame": last + 1, "settled_frame": last,
                "transition_in": shot["transition_in"], "transition_frames": shot["transition_frames"],
                "settled_brightness": ImageStat.Stat(image.convert("L")).mean[0],
                "min_crop_ratio": crop_ratio, "icon_ids": sorted(icons),
                "layout_states": list(states.values()),
                "layout_geometry": _build_layout_geometry(settled_layout),
            })

    if animatic_only:
        render()
        max_hold = max(map(_preview_static, timeline["shots"]))
    else:
        staging = Path(tempfile.mkdtemp(prefix=".episode-", dir=output))
        staged_mp4 = staging / "episode.mp4"
        cmd = [*FFMPEG, "-n", "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", "1280x720",
               "-framerate", str(FPS), "-i", "-", "-protocol_whitelist", "file,pipe", "-i", str(Path(master_wav).resolve()),
               "-map", "0:v", "-map", "1:a", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
               "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-threads", "4",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-c:a", "aac", "-b:a", "256k", "-ar", str(SAMPLE_RATE), "-ac", "2",
               "-map_metadata", "-1", "-movflags", "+faststart", str(staged_mp4)]
        try:
            with subprocess.Popen(cmd, stdin=subprocess.PIPE) as encoder:
                try:
                    render(encoder)
                finally:
                    encoder.stdin.close()
                require(encoder.wait() == 0, "MP4 encoding failed")
            try:
                os.link(staged_mp4, mp4)
            except FileExistsError:
                raise ContractError(f"refusing to overwrite existing output: {mp4}") from None
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    manifest = {
        "schema": "animatic_manifest/1" if animatic_only else "render_manifest/2",
        "timeline_sha256": digest, "fps": FPS, "size": list(SIZE), "title_safe": list(TITLE_SAFE),
        "frame_count": timeline["total_frames"], "shots": shot_records,
        "cinema_metrics": _cinema_metrics(
            timeline, shot_records, max_hold, min_crop_ratio,
            moving_frames=None if animatic_only else moving_frames,
            total_pairs=None if animatic_only else total_pairs,
        ),
    }
    layout_check = check_layout_and_typography(timeline, manifest)
    require(not layout_check["hard_failures"], f"render layout failed: {layout_check['hard_failures']}")
    manifest["cinema_advisories"] = check_cinema_metrics(manifest)["advisories"]
    if animatic_only:
        for before, after in zip(shot_records, shot_records[1:]):
            jump = abs(before["settled_brightness"] - after["settled_brightness"])
            if after["transition_in"] == "hard_cut" and jump > 45:
                manifest["cinema_advisories"].append(f"{after['shot_id']}: estimated brightness jump {jump:.2f}")
        _sheet(output / "animatic_contact_sheet.png", previews, 640)
        _sheet(output / "animatic_360px_sheet.png", previews, 360)
        write_json(output / "animatic_manifest.json", manifest, exclusive=True)
        return manifest

    _sheet(output / "contact_sheet.png", previews, 384)
    _sheet(output / "mobile_360px_sheet.png", previews, 360)
    proof_entries = [entry for entry in previews if entry[1]["kind"] in GAMEPLAY_KINDS | {"diegetic_card"}]
    _sheet(output / "proofs_sheet.png", proof_entries, 384)
    manifest.update(
        mp4_sha256=sha256(mp4), receipts=timeline.get("receipts", {}),
        audio={**audio_telemetry, "mp4": measure_audio(mp4)}, media=probe_media(mp4),
        brightness=check_brightness_envelope(timeline, mp4)["transitions"],
    )
    write_json(output / "render_manifest.json", manifest, exclusive=True)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline")
    parser.add_argument("output_dir")
    parser.add_argument("--theme-pack", required=True, help="local theme_pack/2 JSON")
    parser.add_argument("--master-wav")
    parser.add_argument("--audio-telemetry")
    parser.add_argument("--animatic-only", action="store_true")
    args = parser.parse_args(argv)
    telemetry = read_document(args.audio_telemetry) if args.audio_telemetry else None
    if not args.animatic_only and not (args.master_wav and telemetry):
        parser.error("encoding requires --master-wav and --audio-telemetry")
    compose_video(args.timeline, args.master_wav, args.theme_pack, args.output_dir,
                  audio_telemetry=telemetry, animatic_only=args.animatic_only)


if __name__ == "__main__":
    main()
