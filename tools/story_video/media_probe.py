"""Renderer-agnostic media probing, image loading, and font-metric helpers."""

import json
import subprocess
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont

from .schema import local_path, require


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


def video_has_audio(path):
    """Return True if the probed local media container carries any audio stream."""
    return any(row.get("codec_type") == "audio" for row in probe_media(path).get("streams", ()))


@lru_cache(maxsize=32)
def image_source(path):
    with Image.open(path) as image:
        return image.convert("RGB")


def capture_dimensions(shot):
    p = shot["payload"]
    if p.get("clip_path"):
        return [video_dimensions(p["clip_path"])]
    entries = p.get("frames") or [p]
    return [image_source(entry["image_path"]).size for entry in entries]


@lru_cache(maxsize=48)
def load_font(size, explicit=None):
    for face in (explicit, "/System/Library/Fonts/Supplemental/Arial.ttf", "DejaVuSans.ttf"):
        if face:
            try:
                return ImageFont.truetype(face, size)
            except OSError:
                if face == explicit:
                    raise
    return ImageFont.load_default(size=size)


_PROBE_DRAW = ImageDraw.Draw(Image.new("RGB", (1, 1)))


def measure_text_width(text, size, font_path=None):
    """Measure single-line text width in pixels without importing renderer modules."""
    if not text:
        return 0.0
    return float(_PROBE_DRAW.textlength(str(text), font=load_font(size, font_path)))
