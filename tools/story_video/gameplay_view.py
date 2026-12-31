"""Sealed gameplay sources, safe world framing, and separately sourced evidence."""

import bisect
import json
import subprocess
from functools import lru_cache

from PIL import Image, ImageOps

from .icon_library import place_icon
from .schema import FPS, SIZE, local_path, number, require, validate_box, validate_crop_sanity
from .surface_cards import PIXEL, atmosphere, image_source, label, translucent, vignette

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


def _proof_chip(image, layout, chip, theme, y):
    original = image_source(chip["source_path"])
    roi = validate_box(chip["roi"], "proof ROI", original.size)
    source = original.crop(roi)
    scale = number(chip.get("scale", 2), "proof scale", 1.8, 2.5)
    detail = source.resize(tuple(round(n*scale) for n in source.size), PIXEL)
    badge_w = 54 if chip.get("icon_id") else 0
    width = max(300, detail.width + 28 + badge_w)
    height = max(48, detail.height) + 53
    x, right, bottom = 1214-width, 1214, y+height
    require(x >= 66 and bottom <= 532, "proof chip exceeds available Title-Safe area")
    translucent(image, (x, y, right, bottom))
    image.paste(detail, (x+14, y+12))
    if badge_w:
        place_icon(image, layout, theme, chip["icon_id"], (right-56, y+10, right-12, y+54))
    label(image, layout, chip["callout"], (x+14, bottom-38), 22, width=width-28)
    layout.append({"rect": [x, y, right, bottom], "role": "proof", "magnification": scale})
    return bottom + 8


def render_gameplay(shot, frame, theme, colors, source=None):
    payload = shot["payload"]
    entries = payload.get("frames", [])
    entry, index = payload, 0
    if entries:
        index = bisect.bisect_right([row["onset_frame"] for row in entries], frame)-1
        entry = entries[index]
    path = entry.get("image_path") if source is None else None
    if source is None:
        source = image_source(path)
    crop = validate_crop_sanity(payload.get("source_crop"), source.size)
    world = source.crop(crop)
    tone = colors["dip"]
    image = (_still_plate(path, crop, tone).copy() if path
             else atmosphere(world, tone, blur=18, dim=.44))
    viewport = ImageOps.contain(world, SIZE, PIXEL)
    x, y = (SIZE[0]-viewport.width)//2, (SIZE[1]-viewport.height)//2
    chips = [row for row in payload.get("proof_chips", []) if row["onset_frame"] <= frame]
    image.paste(vignette(viewport, payload.get("scrim", .40)) if chips else viewport, (x, y))
    layout = [{"rect": [0, 0, *SIZE], "role": "atmospheric_flank"},
              {"rect": [x, y, x+viewport.width, y+viewport.height], "role": "world_viewport",
               "crop_ratios": [(crop[2]-crop[0])/source.width, (crop[3]-crop[1])/source.height]}]
    if entry.get("clock_label"):
        face = theme.get("fonts", {}).get("mono")
        translucent(image, (66, 40, 398, 81))
        label(image, layout, entry["clock_label"], (82, 47), 18, width=306, font_path=face)
    if entries:
        y = 87 if entry.get("clock_label") else 40
        face = theme.get("fonts", {}).get("mono")
        translucent(image, (66, y, 218, y+36), (16, 24, 28, 170), radius=16)
        label(image, layout, f"Frame {index+1}/{len(entries)}", (80, y+6),
              18, width=124, font_path=face)
    if entry.get("caption"):
        translucent(image, (66, 452, 484, 530))
        label(image, layout, entry["caption"], (82, 462), 22, width=383)
    y = 128 if payload.get("icon_chain") and payload.get("corner", "tr") == "tr" else 44
    for chip in chips:
        y = _proof_chip(image, layout, chip, theme, y)
    return image, layout
