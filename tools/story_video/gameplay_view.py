"""Sealed gameplay sources, safe world framing, and separately sourced evidence."""

import bisect
import math
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from .icon_library import place_icon
from .media_probe import capture_dimensions, image_source, probe_media, video_dimensions
from .schema import (
    ContractError, EVIDENCE_RAIL, FPS, GUTTER, HEADER_BAND, PRIMARY_STAGE, PROOF_LAYOUTS,
    SIZE, STAGE, local_path, number, require, validate_box, validate_crop_sanity,
)
from .surface_cards import (
    ART, PIXEL, _drop_shadow, atmosphere, elevated_panel, focus_mask, font, label,
    shadow_pad, translucent,
)

FFMPEG = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-filter_threads", "1"]
LANCZOS = Image.Resampling.LANCZOS


def frame_pill_width(index, total, font_path=None):
    """Dynamic pixel width for the header `Frame X/Y` counter pill."""
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    pill_text = f"Frame {index + 1}/{total}"
    return math.ceil(probe.textlength(pill_text, font=font(18, font_path))) + 28


def _parse_positive_duration(value):
    if value is None:
        return None
    if isinstance(value, str) and value.strip().upper() in ("", "N/A", "NAN", "INF", "-INF"):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(parsed) or parsed <= 0:
        return None
    return parsed


def _video_duration_s(path):
    info = probe_media(path)
    stream = next((row for row in info.get("streams", ()) if row.get("codec_type") == "video"), None)
    require(stream is not None, f"missing video stream in {path}")
    for candidate in (stream.get("duration"), info.get("format", {}).get("duration")):
        parsed = _parse_positive_duration(candidate)
        if parsed is not None:
            return parsed
    return 0.0


def _read_ffmpeg_frames(cmd, width, height, max_frames, *, exact=False, shot_id="clip"):
    frame_bytes = width * height * 3
    frames = []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        try:
            for _ in range(max_frames):
                raw = proc.stdout.read(frame_bytes)
                if len(raw) < frame_bytes:
                    require(not exact, f"{shot_id}: clip stream truncated")
                    break
                frames.append(Image.frombytes("RGB", (width, height), raw))
        finally:
            proc.stdout.close()
            if proc.poll() is None:
                proc.terminate()
            proc.wait()
    return frames


def panel_clip_frames(shot, sample=None):
    """Decode silent video frames for a video-backed `full_bleed_panel` shot."""
    payload = shot["payload"]
    path = local_path(str(payload["video_path"]), ".")
    width, height = video_dimensions(path)
    pb = payload.get("video_playback") or {}
    mode = pb.get("mode", "hold_last")
    offset = number(pb.get("source_offset_s", 0.0), "video_playback.source_offset_s", 0)
    speed = number(pb.get("speed", 1.0), "video_playback.speed", None, 4.0)
    require(speed > 0, "video_playback.speed must be > 0")
    total_count = shot["end_frame"] - shot["start_frame"]
    target_idx = None if sample is None else sample - shot["start_frame"]
    base_cmd = [*FFMPEG, "-protocol_whitelist", "file,pipe", "-noautorotate",
                "-ss", str(offset), "-i", path, "-map", "0:v:0", "-an"]
    tail = ["-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "-"]

    if mode == "trim":
        filters = f"setpts=PTS/{speed},fps={FPS}"
        if target_idx is not None:
            filters += f",select=eq(n\\,{target_idx})"
            cmd = [*base_cmd, "-vf", filters, "-frames:v", "1", *tail]
            got = _read_ffmpeg_frames(cmd, width, height, 1, exact=True, shot_id=shot["shot_id"])
            yield got[0]
            return
        cmd = [*base_cmd, "-vf", filters, "-frames:v", str(total_count), *tail]
        frame_bytes = width * height * 3
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
            try:
                for _ in range(total_count):
                    raw = proc.stdout.read(frame_bytes)
                    require(len(raw) == frame_bytes, f"{shot['shot_id']}: panel clip truncated in trim mode")
                    yield Image.frombytes("RGB", (width, height), raw)
            finally:
                proc.stdout.close()
                if proc.poll() is None:
                    proc.terminate()
                proc.wait()
        return

    if mode == "slow_stretch":
        raw_dur = max(0.0, _video_duration_s(path) - offset)
        require(raw_dur > 0, f"{shot['shot_id']}: panel clip has zero remaining duration")
        target_dur = total_count / FPS
        factor = max(0.05, target_dur / raw_dur)
        stop_dur = max(1.0, target_dur + 1.0)
        filters = f"setpts={factor:.6f}*PTS,fps={FPS},tpad=stop_mode=clone:stop_duration={stop_dur:.3f}"
        if target_idx is not None:
            filters += f",select=eq(n\\,{target_idx})"
            cmd = [*base_cmd, "-vf", filters, "-frames:v", "1", *tail]
            got = _read_ffmpeg_frames(cmd, width, height, 1, exact=False, shot_id=shot["shot_id"])
            if got:
                yield got[0]
                return
            # Fallback to holding the final decoded frame when a rounding edge skips select.
            fb_cmd = [*base_cmd, "-vf", f"setpts={factor:.6f}*PTS,fps={FPS}", *tail]
            all_fb = _read_ffmpeg_frames(fb_cmd, width, height, total_count, exact=False, shot_id=shot["shot_id"])
            require(bool(all_fb), f"{shot['shot_id']}: panel clip yielded no frames")
            yield all_fb[min(target_idx, len(all_fb) - 1)]
            return
        cmd = [*base_cmd, "-vf", filters, "-frames:v", str(total_count), *tail]
        frame_bytes = width * height * 3
        last = None
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
            try:
                for _ in range(total_count):
                    raw = proc.stdout.read(frame_bytes)
                    if len(raw) == frame_bytes:
                        last = Image.frombytes("RGB", (width, height), raw)
                    require(last is not None, f"{shot['shot_id']}: panel clip yielded no frames")
                    yield last
            finally:
                proc.stdout.close()
                if proc.poll() is None:
                    proc.terminate()
                proc.wait()
        return

    filters = f"setpts=PTS/{speed},fps={FPS}"
    if mode == "hold_last":
        cmd = [*base_cmd, "-vf", filters, "-frames:v", str(total_count), *tail]
        frame_bytes = width * height * 3
        last = None
        emitted = 0
        with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
            try:
                for i in range(total_count):
                    raw = proc.stdout.read(frame_bytes)
                    if len(raw) == frame_bytes:
                        last = Image.frombytes("RGB", (width, height), raw)
                    require(last is not None, f"{shot['shot_id']}: panel clip yielded no frames")
                    if target_idx is None:
                        yield last
                        emitted += 1
                    elif i == target_idx:
                        yield last
                        return
            finally:
                proc.stdout.close()
                if proc.poll() is None:
                    proc.terminate()
                proc.wait()
        if target_idx is not None:
            require(last is not None, f"{shot['shot_id']}: panel clip yielded no frames")
            yield last
        else:
            for _ in range(total_count - emitted):
                yield last
        return

    # mode == "ping_pong"
    cmd = [*base_cmd, "-vf", filters, "-frames:v", str(total_count), *tail]
    decoded = _read_ffmpeg_frames(cmd, width, height, total_count, exact=False, shot_id=shot["shot_id"])
    require(bool(decoded), f"{shot['shot_id']}: panel clip yielded no frames")
    n = len(decoded)
    cycle = 1 if n == 1 else 2 * (n - 1)

    def _idx(i):
        if n == 1:
            return 0
        pos = i % cycle
        return pos if pos < n else cycle - pos

    if target_idx is not None:
        yield decoded[_idx(target_idx)]
    else:
        for i in range(total_count):
            yield decoded[_idx(i)]


def clip_frames(shot, sample=None):
    path = local_path(str(shot["payload"]["clip_path"]), ".")
    width, height = video_dimensions(path)
    offset = number(shot["payload"].get("clip_start_s", 0), "clip source offset", 0)
    count = shot["end_frame"] - shot["start_frame"]
    filters = f"fps={FPS}"
    if sample is not None:
        filters += f",select=eq(n\\,{sample-shot['start_frame']})"
        count = 1
    cmd = [*FFMPEG, "-protocol_whitelist", "file,pipe", "-noautorotate", "-ss", str(offset),
           "-i", path, "-map", "0:v:0", "-an", "-vf", filters, "-frames:v", str(count),
           "-pix_fmt", "rgb24", "-threads", "1", "-f", "rawvideo", "-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        try:
            for _ in range(count):
                frame = proc.stdout.read(width * height * 3)
                require(len(frame) == width * height * 3, f"{shot['shot_id']}: clip stream truncated")
                yield Image.frombytes("RGB", (width, height), frame)
        finally:
            proc.stdout.close()
            if proc.poll() is None:
                proc.terminate()
            proc.wait()


@lru_cache(maxsize=24)
def _still_plate(path, crop, tone):
    return atmosphere(image_source(path).crop(crop), tone, blur=18, dim=.44)


def _warp_pixel_art(world, target_size, motion):
    zoom, vx, vy = motion
    if zoom <= 1.001 and abs(vx) <= 1e-4 and abs(vy) <= 1e-4:
        return ImageOps.contain(world, target_size, PIXEL)
    up = world.resize((world.width * 2, world.height * 2), PIXEL)
    cw, ch = up.width / zoom, up.height / zoom
    cx = (up.width - cw) * (0.5 + max(-1.0, min(1.0, vx)) / 2.0)
    cy = (up.height - ch) * (0.5 + max(-1.0, min(1.0, vy)) / 2.0)
    fit_w, fit_h = target_size
    scale = min(fit_w / cw, fit_h / ch)
    out_size = (max(1, round(cw * scale)), max(1, round(ch * scale)))
    return up.resize(out_size, ART, box=(cx, cy, cx + cw, cy + ch))


def _visible_crop_box(crop, motion):
    zoom, vx, vy = motion
    cw = crop[2] - crop[0]
    ch = crop[3] - crop[1]
    sub_w = cw / zoom
    sub_h = ch / zoom
    sub_x = (cw - sub_w) * (0.5 + max(-1.0, min(1.0, vx)) / 2.0)
    sub_y = (ch - sub_h) * (0.5 + max(-1.0, min(1.0, vy)) / 2.0)
    return (crop[0] + sub_x, crop[1] + sub_y, crop[0] + sub_x + sub_w, crop[1] + sub_y + sub_h)


def _roi_inside_box(roi, vis_box):
    return (vis_box[0] <= roi[0] < roi[2] <= vis_box[2]
            and vis_box[1] <= roi[1] < roi[3] <= vis_box[3])


def _roi_intersection(roi, vis_box):
    x0 = max(roi[0], vis_box[0])
    y0 = max(roi[1], vis_box[1])
    x1 = min(roi[2], vis_box[2])
    y1 = min(roi[3], vis_box[3])
    if x0 < x1 and y0 < y1:
        return (x0, y0, x1, y1)
    return None


def _fit_single_line(text, face, max_width):
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    cleaned = " ".join(str(text).splitlines()).strip()
    if probe.textlength(cleaned, font=face) <= max_width:
        return cleaned
    trimmed = cleaned
    while trimmed and probe.textlength(trimmed + "…", font=face) > max_width:
        trimmed = trimmed[:-1].rstrip()
    return (trimmed + "…") if trimmed else "…"


def _map_roi_to_screen(roi, vis_box, vp_rect):
    sub_w = max(1e-6, vis_box[2] - vis_box[0])
    sub_h = max(1e-6, vis_box[3] - vis_box[1])
    vw = vp_rect[2] - vp_rect[0]
    vh = vp_rect[3] - vp_rect[1]
    sx = round(vp_rect[0] + (roi[0] - vis_box[0]) / sub_w * vw)
    sy = round(vp_rect[1] + (roi[1] - vis_box[1]) / sub_h * vh)
    sr = round(vp_rect[0] + (roi[2] - vis_box[0]) / sub_w * vw)
    sb = round(vp_rect[1] + (roi[3] - vis_box[1]) / sub_h * vh)
    sx = max(vp_rect[0], min(vp_rect[2] - 1, sx))
    sy = max(vp_rect[1], min(vp_rect[3] - 1, sy))
    sr = max(sx + 1, min(vp_rect[2], sr))
    sb = max(sy + 1, min(vp_rect[3], sb))
    return (sx, sy, sr, sb)


def _draw_leader(draw, layout, points, color=(242, 200, 118)):
    draw.line(points, fill=color, width=2)
    xs = [pt[0] for pt in points]
    ys = [pt[1] for pt in points]
    rect = [max(0, min(xs) - 1), max(0, min(ys) - 1),
            min(SIZE[0], max(xs) + 2), min(SIZE[1], max(ys) + 2)]
    layout.append({"rect": rect, "role": "leader"})


def _same_path(left, right):
    if not left or not right:
        return False
    return Path(left).resolve() == Path(right).resolve()


def _measure_chip_card(chip, theme, max_width, max_height):
    original = image_source(chip["source_path"])
    roi = validate_box(chip["roi"], "proof ROI", original.size)
    source = original.crop(roi)
    scale = number(chip.get("scale", 2), "proof scale", 1.8, 2.5)
    badge_w = 54 if chip.get("icon_id") else 0
    origin_text = chip.get("origin_label")
    origin_h = 24 if origin_text else 0
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    callout_face = font(22)
    max_text_w = max(24, max_width - 28)
    lines = []
    current = ""
    for word in chip["callout"].split():
        candidate = f"{current} {word}".strip()
        if current and probe.textlength(candidate, font=callout_face) > max_text_w:
            lines.append(current)
            current = word
        else:
            current = candidate
    lines.append(current)
    callout_joined = "\n".join(lines)
    callout_bbox = probe.multiline_textbbox((0, 0), callout_joined, font=callout_face, spacing=6)
    callout_w = math.ceil(callout_bbox[2] - callout_bbox[0])
    callout_h = max(26, callout_bbox[3] - callout_bbox[1])
    origin_w = 0
    if origin_text:
        mono = theme.get("fonts", {}).get("mono")
        fitted_origin = _fit_single_line(origin_text, font(18, mono), max_text_w)
        origin_w = math.ceil(probe.textlength(fitted_origin, font=font(18, mono)))
    chrome_h = 12 + origin_h + callout_h + 12
    require(max_height >= 48 + chrome_h, "proof chip exceeds available height budget")
    max_det_w = max(24, max_width - 28 - badge_w)
    max_det_h = max(24, max_height - chrome_h)
    eff_scale = min(scale, max_det_w / source.width, max_det_h / source.height)
    det_w = max(1, round(source.width * eff_scale))
    det_h = max(1, round(source.height * eff_scale))
    card_w = min(max_width, max(det_w + badge_w, callout_w, origin_w, 96) + 28)
    card_h = max(48, det_h) + chrome_h
    require(card_h <= max_height, "proof chip exceeds available height budget")
    content_area = det_w * det_h + max(callout_w, origin_w) * (callout_h + origin_h) + (44 * 44 if badge_w else 0)
    return {
        "source": source,
        "card_w": card_w,
        "card_h": card_h,
        "det_w": det_w,
        "det_h": det_h,
        "eff_scale": eff_scale,
        "requested_scale": scale,
        "badge_w": badge_w,
        "origin_h": origin_h,
        "origin_text": origin_text,
        "callout_h": callout_h,
        "content_area": content_area,
    }


def _render_chip_card(image, layout, chip, theme, x, y, max_width, max_height, *, alpha=1.0,
                      elevated=False, fixed_width=None):
    m = _measure_chip_card(chip, theme, max_width, max_height)
    card_w = fixed_width if fixed_width is not None else m["card_w"]
    card_h = m["card_h"]
    eff_scale = m["eff_scale"]
    resample = LANCZOS if eff_scale < 1.0 else PIXEL
    detail = m["source"].resize((m["det_w"], m["det_h"]), resample)
    box = (x, y, x + card_w, y + card_h)
    target = image if alpha >= 1.0 else image.copy()
    if elevated:
        elevated_panel(target, box, fill=(20, 30, 35, 246), outline=(232, 200, 140, 235),
                       outline_width=2, radius=9, shadow_offset=(0, 6), shadow_blur=12, shadow_alpha=150)
    else:
        translucent(target, box, (16, 26, 30, 224), (232, 200, 140, 125), radius=8)
    target.paste(detail, (x + 14, y + 10))
    if m["badge_w"]:
        place_icon(target, layout, theme, chip["icon_id"], (x + card_w - 56, y + 10, x + card_w - 12, y + 54))
    text_w = max(24, card_w - 28)
    text_y = y + 12 + max(48, detail.height)
    if m["origin_text"]:
        mono = theme.get("fonts", {}).get("mono")
        fitted_origin = _fit_single_line(m["origin_text"], font(18, mono), text_w)
        label(target, layout, fitted_origin, (x + 14, text_y), 18, ink="#B8C8BE",
              role="proof_origin", font_path=mono)
        text_y += m["origin_h"]
    label(target, layout, chip["callout"], (x + 14, text_y), 22, width=text_w)
    if alpha < 1.0:
        pad = shadow_pad(12, (0, 6)) if elevated else 2
        blend_box = (max(0, box[0] - pad), max(0, box[1] - pad),
                     min(image.width, box[2] + pad), min(image.height, box[3] + pad))
        image.paste(Image.blend(image.crop(blend_box), target.crop(blend_box), alpha), blend_box[:2])
    fill_ratio = round(min(1.0, m["content_area"] / max(1, card_w * card_h)), 3)
    layout.append({
        "rect": list(box),
        "role": "proof",
        "magnification": round(eff_scale, 4),
        "eff_scale": round(eff_scale, 4),
        "requested_scale": round(m["requested_scale"], 4),
        "resample": "lanczos" if eff_scale < 1.0 else "nearest",
        "content_fill_ratio": fill_ratio,
    })
    return box


def _draw_viewport_frame(image, layout, vp_rect):
    matte = (vp_rect[0] - 2, vp_rect[1] - 2, vp_rect[2] + 2, vp_rect[3] + 2)
    _drop_shadow(image, matte, radius=4, offset=(0, 6), blur=12, alpha=145)
    ImageDraw.Draw(image).rectangle(matte, outline="#2B3B42", width=2)
    layout.append({"rect": [max(0, matte[0]), max(0, matte[1]),
                            min(SIZE[0], matte[2]), min(SIZE[1], matte[3])],
                   "role": "viewport_matte"})


def _tracked_view(shot, frame, theme, source, index, has_ribbon):
    """Interpolate only within a capture. The next capture has its own registration."""
    payload = shot["payload"]
    entries = payload.get("frames") or [payload]
    entry = entries[index]
    start = entry.get("onset_frame", shot["start_frame"])
    end = entries[index + 1]["onset_frame"] if index + 1 < len(entries) else shot["end_frame"]
    t = (frame - start) / max(1, end - start)
    a, b = payload["camera_path"][index]
    rect = tuple(x + t * (y - x) for x, y in zip(a, b))
    image = source.resize(SIZE, PIXEL, box=rect)
    layout = [{"rect": [0, 0, *SIZE], "role": "world_viewport",
               "proof_layout": "dimmed_callout", "source_box": list(rect),
               "crop_ratios": [(rect[2] - rect[0]) / source.width,
                               (rect[3] - rect[1]) / source.height]}]
    for chip in payload.get("proof_chips", []):
        if frame < chip["onset_frame"]:
            continue
        # Keep the magnification out of its source, even during zooms.
        left, top = STAGE[0], STAGE[1] if has_ribbon else HEADER_BAND[1] + 4
        if _same_path(chip["source_path"], entry["image_path"]):
            visible = _roi_intersection(chip["roi"], rect)
            if visible:
                region = _map_roi_to_screen(visible, rect, (0, 0, *SIZE))
                layout.append({"role": "proof_source_roi", "rect": list(region)})
                if region[1] < top + 182:
                    top = STAGE[3] - 180
                    require(region[3] <= top, "tracked proof would cover its source ROI")
        alpha = min(1.0, (frame - chip["onset_frame"] + 1) / 4)
        _render_chip_card(image, layout, chip, theme, left, top, 820, 180, alpha=alpha)
    return image, layout


def render_gameplay(shot, frame, theme, colors, source=None, *, motion=(1, 0, 0),
                    roi_focus_t=0.0, has_ribbon=False, ribbon_end_x=0):
    del roi_focus_t
    payload = shot["payload"]
    entries = payload.get("frames", [])
    entry, index = payload, 0
    if entries:
        index = bisect.bisect_right([row["onset_frame"] for row in entries], frame) - 1
        entry = entries[index]
    path = entry.get("image_path") if source is None else None
    if source is None:
        source = image_source(path)
    if "camera_path" in payload:
        return _tracked_view(shot, frame, theme, source, index, has_ribbon)
    crop = validate_crop_sanity(payload.get("source_crop"), source.size)
    world = source.crop(crop)
    tone = colors["dip"]
    image = (_still_plate(path, crop, tone).copy() if path
             else atmosphere(world, tone, blur=18, dim=.44))

    all_chips = payload.get("proof_chips", [])
    proof_layout = payload.get("proof_layout", "split_rail")
    require(proof_layout in PROOF_LAYOUTS, f"invalid proof_layout {proof_layout!r}")
    chips = [row for row in all_chips if row["onset_frame"] <= frame]
    has_caption = bool(entry.get("caption"))
    if all_chips and proof_layout == "split_rail":
        mode = "split_rail"
        stage_box = PRIMARY_STAGE
    elif all_chips and proof_layout == "dimmed_callout":
        mode = "dimmed_callout"
        stage_box = STAGE
    else:
        mode = "clean_viewport"
        stage_box = STAGE

    target_size = (stage_box[2] - stage_box[0], stage_box[3] - stage_box[1])
    viewport = _warp_pixel_art(world, target_size, motion)
    rail_w = 0
    rail_x0 = EVIDENCE_RAIL[0]
    rail_slot_h = 0
    rail_inner_max_w = EVIDENCE_RAIL[2] - EVIDENCE_RAIL[0] - 28
    rail_gap = 12
    rail_pad = 14
    all_rail_measurements = []
    if mode == "split_rail":
        avail_bottom = (EVIDENCE_RAIL[3] - 64) if has_caption else EVIDENCE_RAIL[3]
        avail_h = avail_bottom - EVIDENCE_RAIL[1] - rail_pad * 2 - rail_gap * max(0, len(all_chips) - 1)
        require(avail_h > 0, "split_rail has too many proof_chips for EVIDENCE_RAIL")
        rail_slot_h = avail_h // len(all_chips)
        collapse_chrome = len(all_chips) == 1 and not has_caption
        chip_max_w = (EVIDENCE_RAIL[2] - EVIDENCE_RAIL[0]) if collapse_chrome else rail_inner_max_w
        for chip in all_chips:
            min_h = 48 + 50 + (24 if chip.get("origin_label") else 0)
            require(rail_slot_h >= min_h,
                    "split_rail proof_chips exceed EVIDENCE_RAIL vertical budget")
            all_rail_measurements.append(_measure_chip_card(chip, theme, chip_max_w, rail_slot_h))
        max_chip_w = max(m["card_w"] for m in all_rail_measurements)
        cap_w = 0
        if has_caption:
            cap_w = min(rail_inner_max_w, math.ceil(ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(
                entry["caption"], font=font(22),
            )) + 8)
        rail_w = (max_chip_w if collapse_chrome else max(max_chip_w, cap_w) + rail_pad * 2)
        group_w = viewport.width + GUTTER + rail_w
        group_x0 = (STAGE[0] + STAGE[2] - group_w) // 2
        vx = max(STAGE[0], group_x0)
        rail_x0 = vx + viewport.width + GUTTER
    else:
        vx = stage_box[0] + (target_size[0] - viewport.width) // 2
    vy = stage_box[1] + (target_size[1] - viewport.height) // 2
    vp_rect = (vx, vy, vx + viewport.width, vy + viewport.height)

    layout = [{"rect": [0, 0, *SIZE], "role": "atmospheric_flank"}]
    _draw_viewport_frame(image, layout, vp_rect)
    image.paste(viewport, (vx, vy))
    layout.append({
        "rect": list(vp_rect),
        "role": "world_viewport",
        "proof_layout": mode,
        "crop_ratios": [(crop[2] - crop[0]) / source.width, (crop[3] - crop[1]) / source.height],
    })

    mono = theme.get("fonts", {}).get("mono")
    if entry.get("clock_label"):
        clock_text = _fit_single_line(entry["clock_label"], font(18, mono), 306)
        translucent(image, (HEADER_BAND[0], HEADER_BAND[1], 398, HEADER_BAND[3] - 2), radius=8)
        label(image, layout, clock_text, (HEADER_BAND[0] + 14, HEADER_BAND[1] + 6),
              18, font_path=mono)
    if entries:
        pill_x = 410 if entry.get("clock_label") else HEADER_BAND[0]
        pill_text = f"Frame {index + 1}/{len(entries)}"
        pill_w = frame_pill_width(index, len(entries), mono)
        translucent(image, (pill_x, HEADER_BAND[1], pill_x + pill_w, HEADER_BAND[3] - 2),
                    (16, 24, 28, 175), radius=8)
        label(image, layout, pill_text, (pill_x + 14, HEADER_BAND[1] + 6), 18, font_path=mono)

    vis_box = _visible_crop_box(crop, motion)
    draw = ImageDraw.Draw(image)
    frame_source_path = entry.get("image_path")

    if mode == "split_rail":
        vp_cy = (vp_rect[1] + vp_rect[3]) // 2
        if chips:
            collapse_chrome = len(all_chips) == 1 and not has_caption
            if collapse_chrome:
                chip = chips[0]
                m = _measure_chip_card(chip, theme, rail_w, rail_slot_h)
                card_y0 = max(STAGE[1], min(STAGE[3] - m["card_h"], vp_cy - m["card_h"] // 2))
                alpha = min(1.0, (frame - chip["onset_frame"] + 1) / 6.0)
                chip_box = _render_chip_card(
                    image, layout, chip, theme, rail_x0, card_y0, rail_w, rail_slot_h,
                    alpha=alpha, elevated=True, fixed_width=rail_w,
                )
                layout.append({
                    "rect": list(chip_box),
                    "role": "evidence_rail",
                    "content_bbox": [chip_box[0] + 14, chip_box[1] + 10,
                                     chip_box[2] - 14, chip_box[3] - 10],
                    "content_fill_ratio": layout[-1]["content_fill_ratio"],
                })
                roi = validate_box(chip["roi"], "proof ROI", image_source(chip["source_path"]).size)
                clipped = _roi_intersection(roi, vis_box) if _same_path(chip["source_path"], frame_source_path) else None
                if clipped is not None:
                    roi_screen = _map_roi_to_screen(clipped, vis_box, vp_rect)
                    draw.rectangle(roi_screen, outline=(242, 200, 118), width=2)
                    layout.append({"rect": list(roi_screen), "role": "proof_source_roi"})
                    mid_x = (vp_rect[2] + chip_box[0]) // 2
                    roi_cy = (roi_screen[1] + roi_screen[3]) // 2
                    chip_cy = (chip_box[1] + chip_box[3]) // 2
                    _draw_leader(draw, layout, [
                        (roi_screen[2], roi_cy), (mid_x, roi_cy),
                        (mid_x, chip_cy), (chip_box[0], chip_cy),
                    ])
            else:
                inner_w = max(24, rail_w - rail_pad * 2)
                vis_measurements = [_measure_chip_card(c, theme, inner_w, rail_slot_h) for c in chips]
                stack_h = sum(m["card_h"] for m in vis_measurements) + rail_gap * (len(chips) - 1)
                cap_h = 46 if has_caption else 0
                panel_h = min(STAGE[3] - STAGE[1], rail_pad * 2 + stack_h + cap_h)
                panel_y0 = max(STAGE[1], min(STAGE[3] - panel_h, vp_cy - panel_h // 2))
                rail_box = (rail_x0, panel_y0, rail_x0 + rail_w, panel_y0 + panel_h)
                elevated_panel(image, rail_box)
                content_area = sum(m["card_w"] * m["card_h"] for m in vis_measurements) + (
                    inner_w * 30 if has_caption else 0
                )
                layout.append({
                    "rect": list(rail_box),
                    "role": "evidence_rail",
                    "content_bbox": [rail_box[0] + rail_pad, rail_box[1] + rail_pad,
                                     rail_box[2] - rail_pad, rail_box[3] - rail_pad],
                    "content_fill_ratio": round(min(1.0, content_area / max(1, rail_w * panel_h)), 3),
                })
                cur_y = panel_y0 + rail_pad
                for chip in chips:
                    alpha = min(1.0, (frame - chip["onset_frame"] + 1) / 6.0)
                    chip_box = _render_chip_card(
                        image, layout, chip, theme, rail_x0 + rail_pad, cur_y, inner_w, rail_slot_h,
                        alpha=alpha, fixed_width=inner_w,
                    )
                    roi = validate_box(chip["roi"], "proof ROI", image_source(chip["source_path"]).size)
                    clipped = _roi_intersection(roi, vis_box) if _same_path(chip["source_path"], frame_source_path) else None
                    if clipped is not None:
                        roi_screen = _map_roi_to_screen(clipped, vis_box, vp_rect)
                        draw.rectangle(roi_screen, outline=(242, 200, 118), width=2)
                        layout.append({"rect": list(roi_screen), "role": "proof_source_roi"})
                        mid_x = (vp_rect[2] + rail_box[0]) // 2
                        roi_cy = (roi_screen[1] + roi_screen[3]) // 2
                        chip_cy = (chip_box[1] + chip_box[3]) // 2
                        _draw_leader(draw, layout, [
                            (roi_screen[2], roi_cy), (mid_x, roi_cy),
                            (mid_x, chip_cy), (chip_box[0], chip_cy),
                        ])
                    cur_y = chip_box[3] + rail_gap
                if has_caption:
                    cap_text = _fit_single_line(entry["caption"], font(22), inner_w)
                    label(image, layout, cap_text, (rail_x0 + rail_pad, rail_box[3] - 42),
                          22, role="caption")
        elif has_caption:
            inner_w = max(24, rail_w - rail_pad * 2)
            panel_h = 64
            panel_y0 = max(STAGE[1], min(STAGE[3] - panel_h, vp_cy - panel_h // 2))
            rail_box = (rail_x0, panel_y0, rail_x0 + rail_w, panel_y0 + panel_h)
            elevated_panel(image, rail_box)
            layout.append({"rect": list(rail_box), "role": "evidence_rail"})
            cap_text = _fit_single_line(entry["caption"], font(22), inner_w)
            label(image, layout, cap_text, (rail_x0 + rail_pad, panel_y0 + 19), 22, role="caption")
    elif mode == "dimmed_callout":
        if chips:
            primary = min(chips, key=lambda c: c["onset_frame"])
            p_roi = validate_box(primary["roi"], "proof ROI", image_source(primary["source_path"]).size)
            p_clipped = (
                _roi_intersection(p_roi, vis_box)
                if _same_path(primary["source_path"], frame_source_path) else None
            )
            vp_area = max(1, (vp_rect[2] - vp_rect[0]) * (vp_rect[3] - vp_rect[1]))
            max_proof_area = int(0.35 * vp_area)
            gap = 12
            roi_screen = None
            place_mode = "right"
            card_top = STAGE[1] + 16
            card_bottom = STAGE[3] - 16
            anchor_cy = (vp_rect[1] + vp_rect[3]) // 2
            if p_clipped is not None:
                roi_screen = _map_roi_to_screen(p_clipped, vis_box, vp_rect)
                focus_mask(image, roi_screen)
                layout.append({"rect": list(roi_screen), "role": "proof_source_roi"})
                anchor_cy = (roi_screen[1] + roi_screen[3]) // 2
                left_space = roi_screen[0] - STAGE[0] - 24
                right_space = STAGE[2] - roi_screen[2] - 24
                roi_cx = (roi_screen[0] + roi_screen[2]) / 2.0
                if max(left_space, right_space) >= 180:
                    if roi_cx >= SIZE[0] / 2.0 and left_space >= 180:
                        max_card_w = min(380, left_space)
                        place_mode = "left"
                    elif right_space >= 180:
                        max_card_w = min(380, right_space)
                        place_mode = "right"
                    else:
                        max_card_w = min(380, left_space)
                        place_mode = "left"
                else:
                    above_space = roi_screen[1] - STAGE[1] - 16
                    below_space = STAGE[3] - roi_screen[3] - 16
                    if max(above_space, below_space) < 96:
                        raise ContractError(
                            "dimmed_callout ROI leaves insufficient room for non-overlapping callout; use split_rail"
                        )
                    max_card_w = min(400, STAGE[2] - STAGE[0] - 16)
                    if above_space >= below_space:
                        place_mode = "above"
                        card_top = STAGE[1] + 8
                        card_bottom = roi_screen[1] - 16
                    else:
                        place_mode = "below"
                        card_top = roi_screen[3] + 16
                        card_bottom = STAGE[3] - 8
            else:
                overlay = Image.new("RGBA", image.size, (6, 10, 14, 155))
                image.paste(Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB"))
                max_card_w = min(380, STAGE[2] - vp_rect[2] - 24 if STAGE[2] - vp_rect[2] >= 204 else 380)
                place_mode = "right"
            avail_h = card_bottom - card_top - gap * (len(all_chips) - 1)
            require(avail_h > 0, "dimmed_callout has too many proof_chips for available area")
            slot_h = avail_h // len(all_chips)
            ordered_chips = [primary, *(c for c in chips if c is not primary)]
            # Keep proof area compact relative to viewport area when feasible without under-sizing taller chips.
            prelim = [_measure_chip_card(chip, theme, max_card_w, slot_h) for chip in ordered_chips]
            all_min_h = max(48 + 12 + m0["origin_h"] + m0["callout_h"] + 12 for m0 in prelim)
            capped_slot_h = slot_h
            for m0 in prelim:
                if m0["card_w"] * m0["card_h"] > max_proof_area:
                    target_h = max(all_min_h, max_proof_area // max(1, m0["card_w"]))
                    capped_slot_h = min(capped_slot_h, target_h)
            capped_slot_h = min(slot_h, max(all_min_h, capped_slot_h))
            measured = [_measure_chip_card(c, theme, max_card_w, capped_slot_h) for c in ordered_chips]
            card_w = max(m["card_w"] for m in measured)
            stack_h = sum(m["card_h"] for m in measured) + gap * (len(ordered_chips) - 1)
            if place_mode == "left":
                card_x = max(STAGE[0], roi_screen[0] - 24 - card_w)
                cur_y = max(STAGE[1], min(STAGE[3] - stack_h, anchor_cy - stack_h // 2))
            elif place_mode == "right":
                if roi_screen is not None:
                    card_x = min(STAGE[2] - card_w, roi_screen[2] + 24)
                else:
                    card_x = min(STAGE[2] - card_w, vp_rect[2] + 24 if vp_rect[2] + 24 + card_w <= STAGE[2] else STAGE[2] - card_w)
                cur_y = max(STAGE[1], min(STAGE[3] - stack_h, anchor_cy - stack_h // 2))
            else:
                card_x = max(STAGE[0], min(STAGE[2] - card_w, (SIZE[0] - card_w) // 2))
                cur_y = card_bottom - stack_h if place_mode == "above" else card_top
            draw = ImageDraw.Draw(image)
            for idx, chip in enumerate(ordered_chips):
                alpha = min(1.0, (frame - chip["onset_frame"] + 1) / 6.0)
                chip_box = _render_chip_card(
                    image, layout, chip, theme, card_x, cur_y, max_card_w, capped_slot_h,
                    alpha=alpha, elevated=True, fixed_width=card_w,
                )
                if idx == 0 and roi_screen is not None:
                    roi_cx_i = (roi_screen[0] + roi_screen[2]) // 2
                    roi_cy_i = (roi_screen[1] + roi_screen[3]) // 2
                    chip_cx_i = (chip_box[0] + chip_box[2]) // 2
                    chip_cy_i = (chip_box[1] + chip_box[3]) // 2
                    if place_mode == "left":
                        mid_x = (roi_screen[0] + chip_box[2]) // 2
                        _draw_leader(draw, layout, [(roi_screen[0], roi_cy_i), (mid_x, roi_cy_i),
                                                    (mid_x, chip_cy_i), (chip_box[2], chip_cy_i)])
                    elif place_mode == "right":
                        mid_x = (roi_screen[2] + chip_box[0]) // 2
                        _draw_leader(draw, layout, [(roi_screen[2], roi_cy_i), (mid_x, roi_cy_i),
                                                    (mid_x, chip_cy_i), (chip_box[0], chip_cy_i)])
                    elif place_mode == "above":
                        mid_y = (roi_screen[1] + chip_box[3]) // 2
                        _draw_leader(draw, layout, [(roi_cx_i, roi_screen[1]), (roi_cx_i, mid_y),
                                                    (chip_cx_i, mid_y), (chip_cx_i, chip_box[3])])
                    else:
                        mid_y = (roi_screen[3] + chip_box[1]) // 2
                        _draw_leader(draw, layout, [(roi_cx_i, roi_screen[3]), (roi_cx_i, mid_y),
                                                    (chip_cx_i, mid_y), (chip_cx_i, chip_box[1])])
                cur_y = chip_box[3] + gap
        if entry.get("caption"):
            cap_x0 = max(ribbon_end_x + 16, 764) if has_ribbon else 66
            if 1214 - cap_x0 >= 220:
                cap_r = min(1214, cap_x0 + 450)
                cap_text = _fit_single_line(entry["caption"], font(22), cap_r - cap_x0 - 28)
                translucent(image, (cap_x0, 554, cap_r, 594), radius=8)
                label(image, layout, cap_text, (cap_x0 + 14, 561), 22, role="caption")
    else:
        if entry.get("caption"):
            cap_x0 = max(ribbon_end_x + 16, 764) if has_ribbon else 66
            if 1214 - cap_x0 >= 220:
                cap_r = min(1214, cap_x0 + 450)
                cap_text = _fit_single_line(entry["caption"], font(22), cap_r - cap_x0 - 28)
                translucent(image, (cap_x0, 554, cap_r, 594), radius=8)
                label(image, layout, cap_text, (cap_x0 + 14, 561), 22, role="caption")
    return image, layout
