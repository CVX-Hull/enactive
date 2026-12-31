"""Sealed gameplay sources, safe world framing, and separately sourced evidence."""

import bisect
import json
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from .icon_library import place_icon
from .schema import (
    EVIDENCE_RAIL, FPS, HEADER_BAND, PRIMARY_STAGE, PROOF_LAYOUTS, SIZE, STAGE,
    local_path, number, require, validate_box, validate_crop_sanity,
)
from .surface_cards import (
    ART, PIXEL, _drop_shadow, atmosphere, elevated_panel, focus_mask, image_source, label,
    translucent,
)

FFMPEG = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-filter_threads", "1"]


def probe_media(path):
    canonical = local_path(str(path), ".")
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
        "-show_streams", "-show_format", "-of", "json", canonical,
    ]))


@lru_cache(maxsize=32)
def video_dimensions(path):
    entry = next((row for row in probe_media(path)["streams"] if row["codec_type"] == "video"), None)
    require(entry is not None, f"missing video stream in {path}")
    return entry["width"], entry["height"]


def capture_dimensions(shot):
    p = shot["payload"]
    if p.get("clip_path"):
        return [video_dimensions(p["clip_path"])]
    entries = p.get("frames") or [p]
    return [image_source(entry["image_path"]).size for entry in entries]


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


def _render_chip_card(image, layout, chip, theme, x, y, width, max_height, *, alpha=1.0,
                      elevated=False):
    original = image_source(chip["source_path"])
    roi = validate_box(chip["roi"], "proof ROI", original.size)
    source = original.crop(roi)
    scale = number(chip.get("scale", 2), "proof scale", 1.8, 2.5)
    badge_w = 54 if chip.get("icon_id") else 0
    origin_text = chip.get("origin_label")
    origin_h = 24 if origin_text else 0
    max_det_w = max(24, width - 28 - badge_w)
    max_det_h = max(24, max_height - 50 - origin_h)
    eff_scale = min(scale, max_det_w / source.width, max_det_h / source.height)
    det_w = max(1, round(source.width * eff_scale))
    det_h = max(1, round(source.height * eff_scale))
    detail = source.resize((det_w, det_h), PIXEL)
    card_h = min(max_height, max(48, detail.height) + 50 + origin_h)
    box = (x, y, x + width, y + card_h)
    target = image if alpha >= 1.0 else image.copy()
    if elevated:
        elevated_panel(target, box, fill=(20, 30, 35, 246), outline=(232, 200, 140, 235),
                       outline_width=2, radius=9, shadow_offset=(0, 6), shadow_blur=12, shadow_alpha=150)
    else:
        translucent(target, box, (16, 26, 30, 224), (232, 200, 140, 125), radius=8)
    target.paste(detail, (x + 14, y + 10))
    if badge_w:
        place_icon(target, layout, theme, chip["icon_id"], (x + width - 56, y + 10, x + width - 12, y + 54))
    text_y = y + 12 + max(48, detail.height)
    if origin_text:
        label(target, layout, origin_text, (x + 14, text_y), 18, ink="#B8C8BE",
              width=width - 28, role="proof_origin", font_path=theme.get("fonts", {}).get("mono"))
        text_y += 22
    label(target, layout, chip["callout"], (x + 14, text_y), 22, width=width - 28)
    if alpha < 1.0:
        pad = 24 if elevated else 2
        blend_box = (max(0, box[0] - pad), max(0, box[1] - pad),
                     min(image.width, box[2] + pad), min(image.height, box[3] + pad))
        image.paste(Image.blend(image.crop(blend_box), target.crop(blend_box), alpha), blend_box[:2])
    layout.append({"rect": list(box), "role": "proof", "magnification": scale})
    return box


def _draw_viewport_frame(image, layout, vp_rect):
    matte = (vp_rect[0] - 2, vp_rect[1] - 2, vp_rect[2] + 2, vp_rect[3] + 2)
    _drop_shadow(image, matte, radius=4, offset=(0, 6), blur=12, alpha=145)
    ImageDraw.Draw(image).rectangle(matte, outline="#2B3B42", width=2)
    layout.append({"rect": [max(0, matte[0]), max(0, matte[1]),
                            min(SIZE[0], matte[2]), min(SIZE[1], matte[3])],
                   "role": "viewport_matte"})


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
    crop = validate_crop_sanity(payload.get("source_crop"), source.size)
    world = source.crop(crop)
    tone = colors["dip"]
    image = (_still_plate(path, crop, tone).copy() if path
             else atmosphere(world, tone, blur=18, dim=.44))

    all_chips = payload.get("proof_chips", [])
    proof_layout = payload.get("proof_layout", "split_rail")
    require(proof_layout in PROOF_LAYOUTS, f"invalid proof_layout {proof_layout!r}")
    chips = [row for row in all_chips if row["onset_frame"] <= frame]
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
        translucent(image, (HEADER_BAND[0], HEADER_BAND[1], 398, HEADER_BAND[3] - 2), radius=8)
        label(image, layout, entry["clock_label"], (HEADER_BAND[0] + 14, HEADER_BAND[1] + 6),
              18, width=306, font_path=mono)
    if entries:
        pill_x = 410 if entry.get("clock_label") else HEADER_BAND[0]
        translucent(image, (pill_x, HEADER_BAND[1], pill_x + 152, HEADER_BAND[3] - 2),
                    (16, 24, 28, 175), radius=8)
        label(image, layout, f"Frame {index + 1}/{len(entries)}",
              (pill_x + 14, HEADER_BAND[1] + 6), 18, width=124, font_path=mono)

    vis_box = _visible_crop_box(crop, motion)
    draw = ImageDraw.Draw(image)
    frame_source_path = entry.get("image_path")

    if mode == "split_rail":
        has_caption = bool(entry.get("caption"))
        if chips:
            elevated_panel(image, EVIDENCE_RAIL)
            layout.append({"rect": list(EVIDENCE_RAIL), "role": "evidence_rail"})
            rail_x0 = EVIDENCE_RAIL[0] + 16
            inner_w = EVIDENCE_RAIL[2] - EVIDENCE_RAIL[0] - 32
            cur_y = EVIDENCE_RAIL[1] + 16
            bottom_limit = (EVIDENCE_RAIL[3] - 78) if has_caption else (EVIDENCE_RAIL[3] - 16)
            gap = 14
            slot_h = max(84, (bottom_limit - cur_y - gap * (len(all_chips) - 1)) // max(1, len(all_chips)))
            for chip in chips:
                alpha = min(1.0, (frame - chip["onset_frame"] + 1) / 6.0)
                chip_box = _render_chip_card(
                    image, layout, chip, theme, rail_x0, cur_y, inner_w, slot_h, alpha=alpha,
                )
                roi = validate_box(chip["roi"], "proof ROI", image_source(chip["source_path"]).size)
                if _same_path(chip["source_path"], frame_source_path) and _roi_inside_box(roi, vis_box):
                    roi_screen = _map_roi_to_screen(roi, vis_box, vp_rect)
                    draw.rectangle(roi_screen, outline=(242, 200, 118), width=2)
                    layout.append({"rect": list(roi_screen), "role": "proof_source_roi"})
                    mid_x = (vp_rect[2] + EVIDENCE_RAIL[0]) // 2
                    roi_cy = (roi_screen[1] + roi_screen[3]) // 2
                    chip_cy = (chip_box[1] + chip_box[3]) // 2
                    _draw_leader(draw, layout, [
                        (roi_screen[2], roi_cy), (mid_x, roi_cy),
                        (mid_x, chip_cy), (chip_box[0], chip_cy),
                    ])
                cur_y = chip_box[3] + gap
        if has_caption:
            if not chips:
                elevated_panel(image, (EVIDENCE_RAIL[0], EVIDENCE_RAIL[3] - 76,
                                       EVIDENCE_RAIL[2], EVIDENCE_RAIL[3]))
                layout.append({"rect": [EVIDENCE_RAIL[0], EVIDENCE_RAIL[3] - 76,
                                        EVIDENCE_RAIL[2], EVIDENCE_RAIL[3]], "role": "evidence_rail"})
            label(image, layout, entry["caption"], (EVIDENCE_RAIL[0] + 16, EVIDENCE_RAIL[3] - 62),
                  22, width=EVIDENCE_RAIL[2] - EVIDENCE_RAIL[0] - 32, role="caption")
    elif mode == "dimmed_callout":
        if chips:
            primary = chips[0]
            p_roi = validate_box(primary["roi"], "proof ROI", image_source(primary["source_path"]).size)
            primary_in_frame = (
                _same_path(primary["source_path"], frame_source_path) and _roi_inside_box(p_roi, vis_box)
            )
            roi_screen = None
            if primary_in_frame:
                roi_screen = _map_roi_to_screen(p_roi, vis_box, vp_rect)
                focus_mask(image, roi_screen)
                layout.append({"rect": list(roi_screen), "role": "proof_source_roi"})
                roi_cx = (roi_screen[0] + roi_screen[2]) / 2.0
                if roi_cx >= SIZE[0] / 2.0:
                    left_space = roi_screen[0] - 84 - 28
                    right_space = 1196 - roi_screen[2] - 28
                    if left_space >= 180 or left_space >= right_space:
                        card_w = max(180, min(420, left_space))
                        card_x = 84
                        place_left = True
                    else:
                        card_w = max(180, min(420, right_space))
                        card_x = 1196 - card_w
                        place_left = False
                else:
                    right_space = 1196 - roi_screen[2] - 28
                    left_space = roi_screen[0] - 84 - 28
                    if right_space >= 180 or right_space >= left_space:
                        card_w = max(180, min(420, right_space))
                        card_x = 1196 - card_w
                        place_left = False
                    else:
                        card_w = max(180, min(420, left_space))
                        card_x = 84
                        place_left = True
            else:
                overlay = Image.new("RGBA", image.size, (6, 10, 14, 155))
                image.paste(Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB"))
                card_w = 420
                card_x = 1196 - card_w
                place_left = False
            draw = ImageDraw.Draw(image)
            cur_y = STAGE[1] + 16
            gap = 12
            slot_h = max(84, (STAGE[3] - 16 - cur_y - gap * (len(all_chips) - 1)) // max(1, len(all_chips)))
            for idx, chip in enumerate(chips):
                alpha = min(1.0, (frame - chip["onset_frame"] + 1) / 6.0)
                chip_box = _render_chip_card(
                    image, layout, chip, theme, card_x, cur_y, card_w, slot_h,
                    alpha=alpha, elevated=True,
                )
                if idx == 0 and roi_screen is not None:
                    roi_cy = (roi_screen[1] + roi_screen[3]) // 2
                    chip_cy = (chip_box[1] + chip_box[3]) // 2
                    if place_left:
                        sx0, sx1 = roi_screen[0], chip_box[2]
                    else:
                        sx0, sx1 = roi_screen[2], chip_box[0]
                    mid_x = (sx0 + sx1) // 2
                    _draw_leader(draw, layout, [(sx0, roi_cy), (mid_x, roi_cy),
                                                (mid_x, chip_cy), (sx1, chip_cy)])
                cur_y = chip_box[3] + gap
        if entry.get("caption"):
            cap_x0 = max(ribbon_end_x + 16, 764) if has_ribbon else 66
            if 1214 - cap_x0 >= 220:
                translucent(image, (cap_x0, 554, min(1214, cap_x0 + 450), 594), radius=8)
                label(image, layout, entry["caption"], (cap_x0 + 14, 561), 22,
                      width=min(1214, cap_x0 + 450) - cap_x0 - 28, role="caption")
    else:
        if entry.get("caption"):
            cap_x0 = max(ribbon_end_x + 16, 764) if has_ribbon else 66
            if 1214 - cap_x0 >= 220:
                cap_r = min(1214, cap_x0 + 450)
                translucent(image, (cap_x0, 554, cap_r, 594), radius=8)
                label(image, layout, entry["caption"], (cap_x0 + 14, 561), 22,
                      width=cap_r - cap_x0 - 28, role="caption")
    return image, layout
