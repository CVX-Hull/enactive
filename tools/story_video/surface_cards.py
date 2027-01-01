"""Atmospheric world plates, material surfaces, and delivery typography."""

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageOps

from .media_probe import image_source, load_font
from .schema import SIZE, STAGE, SUBTITLE, require

ART = Image.Resampling.BICUBIC
PIXEL = Image.Resampling.NEAREST
font = load_font

DEFAULT_CONTESTANT_VOICE = {
    "accent": "#76D4C2",
    "panel": "#0E1A1E",
    "panel_alpha": 228,
    "ink": "#ECFBF7",
}
_METER_WEIGHTS = (0.42, 0.72, 0.94, 1.0, 0.88, 0.66, 0.38)


def label(image, layout, text, xy, size, ink="#F6EFE0", *, width=None, font_path=None,
          role="text", stroke=0):
    if not text:
        return 0
    draw = ImageDraw.Draw(image)
    face = font(size, font_path)
    if width:
        lines = []
        for line in text.splitlines():
            current = ""
            for word in line.split():
                candidate = f"{current} {word}".strip()
                if current and draw.textlength(candidate, font=face) > width:
                    lines.append(current)
                    current = word
                else:
                    current = candidate
            lines.append(current)
        text = "\n".join(lines)
    box = draw.multiline_textbbox(xy, text, font=face, spacing=6, stroke_width=stroke)
    draw.multiline_text(xy, text, fill=ink, font=face, spacing=6,
                        stroke_width=stroke, stroke_fill="#12171A")
    layout.append({"rect": list(box), "font_size": size, "role": role})
    return box[3] - xy[1]


def _composite_region(image, canvas, origin):
    ox, oy = origin
    dst_x0 = max(0, ox)
    dst_y0 = max(0, oy)
    dst_x1 = min(image.width, ox + canvas.width)
    dst_y1 = min(image.height, oy + canvas.height)
    if dst_x0 >= dst_x1 or dst_y0 >= dst_y1:
        return
    src = canvas.crop((dst_x0 - ox, dst_y0 - oy, dst_x1 - ox, dst_y1 - oy))
    if image.mode == "RGBA":
        base = image.crop((dst_x0, dst_y0, dst_x1, dst_y1))
        image.paste(Image.alpha_composite(base, src), (dst_x0, dst_y0))
    else:
        base = image.crop((dst_x0, dst_y0, dst_x1, dst_y1)).convert("RGBA")
        image.paste(Image.alpha_composite(base, src).convert(image.mode), (dst_x0, dst_y0))


def shadow_pad(blur=14, offset=(0, 8)):
    return blur * 2 + max(abs(offset[0]), abs(offset[1])) + 4


@lru_cache(maxsize=64)
def _drop_shadow_bitmap(w, h, radius, offset, blur, alpha):
    pad = shadow_pad(blur, offset)
    shadow = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (pad + offset[0], pad + offset[1], pad + offset[0] + w - 1, pad + offset[1] + h - 1),
        radius, fill=(0, 0, 0, alpha),
    )
    if blur > 0:
        shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
    return shadow


def _drop_shadow(image, box, *, radius=10, offset=(0, 8), blur=14, alpha=155):
    x, y, r, b = map(int, box)
    w, h = r - x, b - y
    if w <= 0 or h <= 0:
        return
    pad = shadow_pad(blur, offset)
    shadow = _drop_shadow_bitmap(w, h, radius, tuple(offset), blur, alpha)
    _composite_region(image, shadow, (x - pad, y - pad))


def elevated_panel(image, box, *, fill=(24, 35, 41, 248), outline=(232, 200, 140, 235),
                   outline_width=2, radius=10, shadow_offset=(0, 8), shadow_blur=14,
                   shadow_alpha=155):
    x, y, r, b = map(int, box)
    w, h = r - x, b - y
    require(w > 0 and h > 0, "elevated_panel requires a non-empty box")
    _drop_shadow(image, (x, y, r, b), radius=radius, offset=shadow_offset,
                 blur=shadow_blur, alpha=shadow_alpha)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.rounded_rectangle((0, 0, w - 1, h - 1), radius,
                           fill=fill, outline=outline, width=outline_width)
    spec_x0 = min(w - 1, radius)
    spec_x1 = max(spec_x0, w - 1 - radius)
    spec_y = min(h - 1, outline_width)
    if spec_x1 > spec_x0:
        draw.line((spec_x0, spec_y, spec_x1, spec_y), fill=(255, 255, 255, 46), width=1)
    _composite_region(image, layer, (x, y))


def focus_mask(image, roi_box, *, dim_alpha=175, border_color=(242, 200, 118, 255)):
    x, y, r, b = map(int, roi_box)
    overlay = Image.new("RGBA", image.size, (6, 10, 14, dim_alpha))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle((x, y, r, b), fill=(0, 0, 0, 0))
    draw.rectangle((x, y, r, b), outline=border_color, width=2)
    _composite_region(image, overlay, (0, 0))


@lru_cache(maxsize=16)
def _vignette(size, amount):
    w, h = size
    y, x = np.ogrid[-1:1:h*1j, -1:1:w*1j]
    strength = np.clip((x*x + y*y - .12) / 1.35, 0, 1)
    return Image.fromarray(np.uint8(255 * amount * strength))


def vignette(image, amount):
    return Image.composite(Image.new("RGB", image.size), image, _vignette(image.size, amount))


@lru_cache(maxsize=24)
def _atmosphere(path, tone, blur, dim):
    return atmosphere(image_source(path), tone, blur, dim)


def atmosphere(source, tone="#141C21", blur=6, dim=.38):
    plate = ImageOps.fit(source, SIZE, ART).filter(ImageFilter.GaussianBlur(blur))
    plate = vignette(Image.blend(plate, Image.new("RGB", SIZE, tone), dim), .34)
    return Image.blend(plate, _grain(), .024)


@lru_cache(maxsize=1)
def _grain():
    noise = np.random.default_rng(41).integers(0, 256, (SIZE[1], SIZE[0]), dtype=np.uint8)
    return Image.fromarray(noise).convert("RGB")


def render_live_backdrop(image_path, polarity, theme, blur_radius=16, dim=.52, motion=(1, 0, 0)):
    plate = _atmosphere(image_path, theme[polarity]["dip"], blur_radius, dim)
    zoom, vx, vy = motion
    if zoom <= 1.001 and abs(vx) <= 1e-4 and abs(vy) <= 1e-4:
        return plate.copy()
    width, height = plate.size
    w, h = width / zoom, height / zoom
    x = (width - w) * (.5 + max(-1.0, min(1.0, vx)) / 2.0)
    y = (height - h) * (.5 + max(-1.0, min(1.0, vy)) / 2.0)
    return plate.resize(plate.size, ART, box=(x, y, x + w, y + h))


def translucent(image, box, color=(16, 24, 28, 210), outline=(242, 211, 151, 105), radius=12):
    x, y, r, b = box
    layer = Image.new("RGBA", (r-x, b-y))
    ImageDraw.Draw(layer).rounded_rectangle((0, 0, r-x-1, b-y-1), radius,
                                            fill=color, outline=outline)
    image.paste(layer, (x, y), layer)


MATERIALS = {
    "written_plan": ("#E9DBBA", "#292A24", "#A67436"),
    "field_guide": ("#E6D8B5", "#23271F", "#D8AC60"),
    "contestant_report": ("#382A38", "#FFF0E2", "#E3938B"),
    "recorded_play": ("#213935", "#ECF4E8", "#98D4BC"),
}


def dashed(draw, box, fill, step=14):
    x, y, r, b = box
    for left in range(x, r, step):
        for edge in (y, b):
            draw.line((left, edge, min(left+step//2, r), edge), fill=fill, width=2)
    for top in range(y, b, step):
        for edge in (x, r):
            draw.line((edge, top, edge, min(top+step//2, b)), fill=fill, width=2)


def _corner_brackets(draw, box, color, length=18, width=2):
    x, y, r, b = box
    for cx, dx in ((x, length), (r, -length)):
        for cy, dy in ((y, length), (b, -length)):
            draw.line((cx, cy, cx + dx, cy), fill=color, width=width)
            draw.line((cx, cy, cx, cy + dy), fill=color, width=width)


def stationery(image, layout, box, style, theme, *, unconfirmed=False):
    x, y, r, b = box
    paper, ink, accent = theme.get("card_materials", {}).get(style, MATERIALS[style])
    _drop_shadow(image, box, radius=9, offset=(0, 9), blur=15, alpha=150)
    d = ImageDraw.Draw(image)
    d.rounded_rectangle(box, 9, fill=paper, outline=accent, width=2)
    if style == "written_plan":
        for row in range(y+53, b-16, 27):
            d.line((x+15, row, r-15, row), fill="#CAB894")
        for left in (x+12, r-35):
            d.polygon(((left, y+20), (left+19, y+8), (left+24, y+17), (left+5, y+29)), fill="#B58E53")
        d.line((x+12, y+36, x+12, b-14), fill=accent, width=4)
        if unconfirmed:
            dashed(d, (x+5, y+5, r-5, b-5), accent)
    elif style == "field_guide":
        d.rounded_rectangle(box, 9, outline="#234637", width=18)
        dashed(d, (x+8, y+8, r-8, b-8), "#A7AA78", 10)
        d.polygon(((r-58, y+2), (r-38, y+2), (r-38, y+49), (r-48, y+42), (r-58, y+49)), fill=accent)
        d.polygon(((r-43, b-19), (r-19, b-43), (r-19, b-19)), fill="#A4926F")
        d.polygon(((r-43, b-19), (r-43, b-43), (r-19, b-43)), fill="#F8EDCE")
    else:
        bar_fill = "#182B28" if style == "recorded_play" else "#2A1F2B"
        d.rounded_rectangle((x + 4, y + 4, r - 4, min(b - 4, y + 28)), 5, fill=bar_fill)
        d.line((x + 12, min(b - 4, y + 29), r - 12, min(b - 4, y + 29)), fill=accent, width=2)
        for dot_i in range(3):
            cx = x + 18 + dot_i * 12
            cy = y + 16
            d.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=accent if dot_i == 0 else "#5A6C68")
        _corner_brackets(d, (x + 8, y + 8, r - 8, b - 8), accent, length=14, width=2)
    layout.append({"rect": list(box), "role": "card"})
    return ink, accent


def _measure_wrapped(draw, text, face, max_width, spacing=6):
    if not text:
        return [], 0, 0
    lines = []
    for raw_line in str(text).splitlines():
        current = ""
        for word in raw_line.split():
            candidate = f"{current} {word}".strip()
            if current and draw.textlength(candidate, font=face) > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
    joined = "\n".join(lines)
    bb = draw.multiline_textbbox((0, 0), joined, font=face, spacing=spacing)
    return lines, math.ceil(bb[2] - bb[0]), math.ceil(bb[3] - bb[1])


def render_diegetic_card(image, layout, shot, frame, theme, colors):
    del colors
    p = shot["payload"]
    style = p.get("card_style", "written_plan")
    require(style in MATERIALS, "unknown stationery material")
    thumb = p.get("thumbnail_path")
    pad_x = 40
    pad_top = 34
    pad_bottom = 30
    thumb_w, thumb_h, thumb_gap = (250, 180, 28) if thumb else (0, 0, 0)
    max_card_w = min(924, STAGE[2] - STAGE[0] - 48)
    max_text_w = max_card_w - pad_x * 2 - (thumb_w + thumb_gap if thumb else 0)
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    title_size = p.get("title_font_px", 42)
    title_font = font(title_size, theme.get("fonts", {}).get("display"))
    body_size = p.get("body_font_px", 26)
    body_font = font(body_size, theme.get("fonts", {}).get("body"))
    footer = p.get("footer") or ("Reported · unconfirmed terrain" if p.get("unconfirmed") else "")
    footer_font = font(18)

    sections = []
    max_line_w = 0
    if p.get("title"):
        _, tw, th = _measure_wrapped(probe, p["title"], title_font, max_text_w)
        sections.append(("title", p["title"], th, 16))
        max_line_w = max(max_line_w, tw)
    if p.get("text"):
        _, bw, bh = _measure_wrapped(probe, p["text"], body_font, max_text_w)
        sections.append(("body", p["text"], bh, 12))
        max_line_w = max(max_line_w, bw)
    for row in filter(None, p.get("rows", [])):
        _, rw, rh = _measure_wrapped(probe, row, body_font, max_text_w)
        sections.append(("body", row, rh, 12))
        max_line_w = max(max_line_w, rw)
    for entry in shot["reveals"]:
        _, ew, eh = _measure_wrapped(probe, entry["text"], body_font, max_text_w)
        sections.append(("reveal", entry, eh, 12))
        max_line_w = max(max_line_w, ew)
    footer_h = 0
    if footer:
        _, fw, fh = _measure_wrapped(probe, footer, footer_font, max_text_w)
        footer_h = fh
        max_line_w = max(max_line_w, fw)

    text_w = max(240 if not thumb else 300, min(max_text_w, max_line_w + 16))
    text_col_h = sum(h + gap for _, _, h, gap in sections) - (sections[-1][3] if sections else 0)
    content_h = max(text_col_h, thumb_h if thumb else 0)
    if footer:
        content_h += 28 + footer_h
    card_w = min(STAGE[2] - STAGE[0], text_w + pad_x * 2 + (thumb_w + thumb_gap if thumb else 0))
    card_h = pad_top + content_h + pad_bottom
    require(card_h <= STAGE[3] - STAGE[1], "stationery content exceeds card")
    stage_cx = (STAGE[0] + STAGE[2]) // 2
    stage_cy = (STAGE[1] + STAGE[3]) // 2
    x0 = stage_cx - card_w // 2
    y0 = max(STAGE[1], min(STAGE[3] - card_h, stage_cy - card_h // 2))
    box = (x0, y0, x0 + card_w, y0 + card_h)

    ink, accent = stationery(image, layout, box, style, theme, unconfirmed=p.get("unconfirmed"))
    content_x = x0 + pad_x
    content_y = y0 + pad_top
    if thumb:
        tile = ImageOps.fit(image_source(thumb), (thumb_w, thumb_h), ART)
        tx = box[2] - pad_x - thumb_w
        ty = content_y + max(0, (text_col_h - thumb_h) // 2)
        image.paste(tile, (tx, ty))
    y = content_y
    display_path = theme.get("fonts", {}).get("display")
    body_path = theme.get("fonts", {}).get("body")
    for kind, val, h, gap in sections:
        if kind == "title":
            label(image, layout, val, (content_x, y), title_size, ink, width=text_w, font_path=display_path)
            y += h + gap
        elif kind == "body":
            label(image, layout, val, (content_x, y), body_size, ink, width=text_w, font_path=body_path)
            y += h + gap
        else:
            entry = val
            if entry["onset_frame"] <= frame:
                alpha = min(1.0, (frame - entry["onset_frame"] + 1) / 8.0)
                if alpha >= 1.0:
                    label(image, layout, entry["text"], (content_x, y), body_size, ink,
                          width=text_w, font_path=body_path)
                else:
                    dy = round(8 * (1.0 - alpha))
                    layer = image.copy()
                    label(layer, layout, entry["text"], (content_x, y + dy), body_size, ink,
                          width=text_w, font_path=body_path)
                    blend_box = (max(0, content_x - 6), max(0, y + dy - 4),
                                 min(image.width, content_x + text_w + 6),
                                 min(image.height, y + dy + h + 8))
                    image.paste(Image.blend(image.crop(blend_box), layer.crop(blend_box), alpha),
                                blend_box[:2])
            y += h + gap
    if footer:
        body_bottom = content_y + max(text_col_h, thumb_h if thumb else 0)
        rule_y = body_bottom + 14
        image.paste(accent, (content_x, rule_y, content_x + 48, rule_y + 2))
        label(image, layout, footer, (content_x, body_bottom + 28), 18, ink, width=text_w)
    content_bbox = [content_x, content_y, box[2] - pad_x, box[3] - pad_bottom]
    card_area = max(1, (box[2] - box[0]) * (box[3] - box[1]))
    content_area = max(0, (content_bbox[2] - content_bbox[0]) * (content_bbox[3] - content_bbox[1]))
    for el in reversed(layout):
        if el["role"] == "card" and el["rect"] == list(box):
            el["content_bbox"] = content_bbox
            el["content_fill_ratio"] = round(content_area / card_area, 3)
            break


def _voice_tokens(theme):
    raw = theme.get("contestant_voice") or {}
    return {
        "accent": raw.get("accent") or DEFAULT_CONTESTANT_VOICE["accent"],
        "panel": raw.get("panel") or DEFAULT_CONTESTANT_VOICE["panel"],
        "panel_alpha": int(raw.get("panel_alpha", DEFAULT_CONTESTANT_VOICE["panel_alpha"])),
        "ink": raw.get("ink") or DEFAULT_CONTESTANT_VOICE["ink"],
    }


def draw_voice_emblem(draw, box, accent_color):
    """Draw an abstract 18x18 geometric diamond/voice mark (never a portrait)."""
    x0, y0, x1, y1 = box
    cx = (x0 + x1) / 2.0
    cy = (y0 + y1) / 2.0
    rx = (x1 - x0) / 2.0 - 1.0
    ry = (y1 - y0) / 2.0 - 1.0
    outer = [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]
    draw.polygon(outer, outline=accent_color, width=2)
    inner_r = max(2.0, rx * 0.42)
    draw.polygon([(cx, cy - inner_r), (cx + inner_r, cy), (cx, cy + inner_r), (cx - inner_r, cy)],
                 fill=accent_color)


def draw_voice_meter(draw, box, accent_color, level=0.25, *, resting=False):
    """Draw a compact 7-bar audio-RMS voice meter inside box (typically 34x14 px)."""
    x0, y0, x1, y1 = box
    h = max(2, y1 - y0)
    cy = (y0 + y1) / 2.0
    bar_w = 3
    gap = 2
    lvl = max(0.0, min(1.0, float(level)))
    for i, weight in enumerate(_METER_WEIGHTS):
        bx0 = x0 + i * (bar_w + gap)
        bx1 = bx0 + bar_w - 1
        if bx1 > x1:
            break
        bar_scale = (0.28 + 0.42 * weight) if resting else (0.14 + 0.86 * lvl * weight)
        bh = max(2, round(h * bar_scale))
        by0 = round(cy - bh / 2.0)
        by1 = min(y1, by0 + bh - 1)
        draw.rounded_rectangle((bx0, by0, bx1, max(by0, by1)), 1, fill=accent_color)


def _render_voice_chip(image, layout, xy, display_name, theme, *, level=0.35, resting=True):
    tokens = _voice_tokens(theme)
    accent = tokens["accent"]
    panel_rgb = ImageColor.getrgb(tokens["panel"])
    mono_path = theme.get("fonts", {}).get("mono")
    tag_text = f"Voice · {display_name}"
    tag_face = font(18, mono_path)
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    tw = math.ceil(probe.textlength(tag_text, font=tag_face))
    chip_w = 12 + 18 + 8 + tw + 10 + 34 + 12
    chip_h = 34
    x0, y0 = xy
    box = (x0, y0, x0 + chip_w, y0 + chip_h)
    elevated_panel(image, box, fill=(*panel_rgb, tokens["panel_alpha"]),
                   outline=(*ImageColor.getrgb(accent), 175), outline_width=1,
                   radius=8, shadow_offset=(0, 3), shadow_blur=6, shadow_alpha=110)
    draw = ImageDraw.Draw(image)
    draw_voice_emblem(draw, (x0 + 12, y0 + 8, x0 + 30, y0 + 26), accent)
    label(image, layout, tag_text, (x0 + 38, y0 + 5), 18, accent, font_path=mono_path, role="speaker_tag")
    layout[-1]["surface"] = "intro_stage"
    meter_box = (x0 + 38 + tw + 10, y0 + 10, x0 + 38 + tw + 44, y0 + 24)
    draw_voice_meter(draw, meter_box, accent, level=level, resting=resting)
    layout.append({"rect": list(meter_box), "role": "voice_meter", "surface": "intro_stage"})
    return box


def _props(image, layout, shot, frame, theme, boxes):
    payload = shot["payload"]
    entries = [*payload.get("steps", []), *payload.get("slots", [])]
    require(len(entries) <= len(boxes), "stage has too many stationery props")
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    disp_path = theme.get("fonts", {}).get("display")
    for entry, box in zip(entries, boxes):
        if entry["onset_frame"] <= frame:
            alpha = min(1.0, (frame - entry["onset_frame"] + 1) / 8.0)
            _, _, th = _measure_wrapped(probe, entry.get("label"), font(26, disp_path),
                                        box[2] - box[0] - 56)
            text_y = box[1] + max(16, (box[3] - box[1] - th) // 2 - 2)
            if alpha >= 1.0:
                ink, _ = stationery(image, layout, box, entry.get("style", "field_guide"), theme)
                label(image, layout, entry.get("label"), (box[0] + 28, text_y), 26, ink,
                      width=box[2] - box[0] - 56, font_path=disp_path)
            else:
                dy = round(10 * (1.0 - alpha))
                slid = (box[0], box[1] + dy, box[2], box[3] + dy)
                layer = image.copy()
                ink, _ = stationery(layer, layout, slid, entry.get("style", "field_guide"), theme)
                label(layer, layout, entry.get("label"), (slid[0] + 28, text_y + dy), 26, ink,
                      width=slid[2] - slid[0] - 56, font_path=disp_path)
                pad = shadow_pad(15, (0, 9))
                blend_box = (max(0, slid[0] - pad), max(0, slid[1] - pad),
                             min(image.width, slid[2] + pad), min(image.height, slid[3] + pad))
                image.paste(Image.blend(image.crop(blend_box), layer.crop(blend_box), alpha),
                            blend_box[:2])


def render_intro_stage(image, layout, shot, frame, theme, colors, *, contestant=None):
    del colors
    p = shot["payload"]
    box = (170, 88, 506, 540)
    stationery(image, layout, box, "field_guide", theme)
    if p.get("portrait_path"):
        portrait = ImageOps.fit(image_source(p["portrait_path"]), (290, 340), ART)
        image.paste(portrait, (193, 108))
    label(image, layout, p.get("badge"), (200, 466), 22, "#242C24", width=275)
    title_h = label(image, layout, p.get("title"), (560, 102), 42, stroke=2, width=540)
    cursor_y = 102 + max(42, title_h) + 14
    c_name = (contestant or {}).get("display_name") or p.get("contestant_name")
    if c_name:
        chip_box = _render_voice_chip(image, layout, (560, cursor_y), c_name, theme, resting=True)
        cursor_y = chip_box[3] + 24
    else:
        cursor_y = max(cursor_y + 10, 214)
    entries = [*p.get("steps", []), *p.get("slots", [])]
    if entries:
        probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        disp_font = font(26, theme.get("fonts", {}).get("display"))
        max_rule_w = 540
        rule_widths = []
        rule_heights = []
        for entry in entries:
            _, lw, lh = _measure_wrapped(probe, entry.get("label"), disp_font, max_rule_w - 56)
            rule_widths.append(lw)
            rule_heights.append(lh)
        rule_w = min(max_rule_w, max(180, max(rule_widths) + 56))
        rule_h = max(68, min(86, max(rule_heights) + 38))
        gap = 18
        total_h = len(entries) * rule_h + (len(entries) - 1) * gap
        avail_bottom = STAGE[3] - 8
        start_y = cursor_y
        if start_y + total_h > avail_bottom:
            rule_h = max(60, (avail_bottom - start_y - (len(entries) - 1) * gap) // len(entries))
        boxes = [
            (560, start_y + i * (rule_h + gap), 560 + rule_w, start_y + i * (rule_h + gap) + rule_h)
            for i in range(len(entries))
        ]
        _props(image, layout, shot, frame, theme, boxes)


def render_metaphor_stage(image, layout, shot, frame, theme, colors):
    progress = frame - shot["start_frame"]
    for index, phase in enumerate((0, 58, 116, 174, 232, 290)):
        page = Image.new("RGBA", (144, 164), (214, 204, 181, 74))
        draw = ImageDraw.Draw(page)
        for y in range(24, 148, 13):
            draw.line((15, y, 125, y), fill=(55, 55, 49, 115), width=2)
        tile = page.rotate(-14 + 28 * math.sin((progress+phase)/75), ART, expand=True)
        xy = (110 + index*183 + round(30*math.sin((progress+phase)/29)),
              60 + (round(progress*2.3) + phase) % 450)
        image.paste(tile, xy, tile)
    label(image, layout, shot["payload"].get("title"), (180, 105), 42, stroke=2, width=900)
    _props(image, layout, shot, frame, theme, [(x, 298, x+450, 486) for x in (162, 668)])


def render_chapter_ribbon(image, layout, ribbon, frame, theme, polarity):
    strength = min(1, (frame-ribbon["start_frame"]+1)/9, (ribbon["end_frame"]-frame)/9)
    ink = theme[ribbon.get("polarity", polarity)]["accent"]
    face = theme.get("fonts", {}).get("mono")
    width = math.ceil(ImageDraw.Draw(image).textlength(ribbon["text"], font=font(22, face)))
    require(width <= 1060, "chapter ribbon exceeds Title-Safe")
    box = (66, 554, 112 + width, 594)
    if strength >= 1.0:
        elevated_panel(image, box, fill=(18, 28, 33, 240), outline=(232, 200, 140, 210),
                       outline_width=1, radius=8, shadow_offset=(0, 5), shadow_blur=10, shadow_alpha=135)
        ImageDraw.Draw(image).rectangle((72, 560, 78, 588), fill=ink)
        label(image, layout, ribbon["text"], (90, 561), 22, font_path=face, role="chapter")
    else:
        layer = image.copy()
        elevated_panel(layer, box, fill=(18, 28, 33, 240), outline=(232, 200, 140, 210),
                       outline_width=1, radius=8, shadow_offset=(0, 5), shadow_blur=10, shadow_alpha=135)
        ImageDraw.Draw(layer).rectangle((72, 560, 78, 588), fill=ink)
        label(layer, layout, ribbon["text"], (90, 561), 22, font_path=face, role="chapter")
        pad = shadow_pad(10, (0, 5))
        blend_box = (max(0, box[0] - pad), max(0, box[1] - pad),
                     min(image.width, box[2] + pad), min(image.height, box[3] + pad))
        image.paste(Image.blend(image.crop(blend_box), layer.crop(blend_box), strength), blend_box[:2])


@lru_cache(maxsize=1)
def _subtitle_scrim():
    mask = Image.new("L", (1, 132))
    mask.putdata([round(192 * (i / 131) ** 1.35) for i in range(132)])
    return mask.resize((SIZE[0], 132))


def _curly_quote(text):
    stripped = str(text).strip()
    if stripped.startswith("“") and stripped.endswith("”"):
        return stripped
    return f"“{stripped}”"


def _quote_plate_alpha_dy(voice_span, frame):
    if not voice_span or frame is None:
        return 1.0, 0
    preroll = voice_span.get("preroll_start_frame", voice_span["start_frame"])
    end_in = voice_span["start_frame"] + 2
    if frame >= end_in:
        return 1.0, 0
    span_len = max(1, end_in - preroll)
    t = max(0.0, min(1.0, (frame - preroll + 1) / (span_len + 1)))
    return 0.25 + 0.75 * t, round(2 * (1.0 - t))


def render_voice_preroll_plate(image, layout, voice_span, theme, *, envelope_value=0.0, frame=None):
    """Draw the subtle entering contestant micro-header plate during preroll before subtitle onset."""
    tokens = _voice_tokens(theme)
    accent = tokens["accent"]
    panel_rgb = ImageColor.getrgb(tokens["panel"])
    mono_path = theme.get("fonts", {}).get("mono")
    speaker_name = str(voice_span["speaker_name"]).upper()
    v_label = voice_span.get("voice_label")
    header_text = f"{speaker_name} · {v_label}" if v_label else speaker_name
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    tag_w = math.ceil(probe.textlength(header_text, font=font(18, mono_path)))
    plate_w = min(SUBTITLE[2] - SUBTITLE[0] - 8, 4 + 14 + 18 + 8 + tag_w + 10 + 34 + 18)
    alpha, dy = _quote_plate_alpha_dy(voice_span, frame)
    plate_x0 = (SUBTITLE[0] + SUBTITLE[2] - plate_w) // 2
    plate_y0 = SUBTITLE[1] + 20 + dy
    plate_y1 = min(SUBTITLE[3] - 2, plate_y0 + 38)
    box = (plate_x0, plate_y0, plate_x0 + plate_w, plate_y1)
    target = image if alpha >= 1.0 else image.copy()
    elevated_panel(target, box, fill=(*panel_rgb, tokens["panel_alpha"]),
                   outline=(*ImageColor.getrgb(accent), 140), outline_width=1,
                   radius=9, shadow_offset=(0, 4), shadow_blur=8, shadow_alpha=120)
    draw = ImageDraw.Draw(target)
    draw.rectangle((plate_x0, plate_y0 + 4, plate_x0 + 4, plate_y1 - 4), fill=accent)
    hx = plate_x0 + 18
    hy = plate_y0 + 10
    draw_voice_emblem(draw, (hx, hy, hx + 18, hy + 18), accent)
    label(target, layout, header_text, (hx + 26, hy - 2), 18, accent,
          font_path=mono_path, role="speaker_tag")
    mx = hx + 26 + tag_w + 10
    meter_box = (mx, hy + 2, mx + 34, hy + 16)
    draw_voice_meter(draw, meter_box, accent, level=envelope_value)
    layout.append({"rect": list(meter_box), "role": "voice_meter"})
    if alpha < 1.0:
        pad = shadow_pad(8, (0, 4))
        bb = (max(0, box[0] - pad), max(0, box[1] - pad),
              min(image.width, box[2] + pad), min(image.height, box[3] + pad))
        image.paste(Image.blend(image.crop(bb), target.crop(bb), alpha), bb[:2])


def render_feathered_subtitle(image, layout, subtitle, theme, *,
                              voice_span=None, envelope_value=0.0, frame=None):
    image.paste("#080D11", (0, 588, SIZE[0], 720), _subtitle_scrim())
    face = theme.get("fonts", {}).get("sans")
    is_contestant = subtitle.get("speaker_role") == "contestant"
    if not is_contestant:
        before = len(layout)
        label(image, layout, subtitle["text"], (SUBTITLE[0] + 16, SUBTITLE[1] + 8), 26,
              width=SUBTITLE[2] - SUBTITLE[0] - 32, font_path=face, role="subtitle", stroke=2)
        for el in layout[before:]:
            if el["role"] == "subtitle":
                el["speaker_role"] = "narrator"
                el["quoted"] = False
        return

    tokens = _voice_tokens(theme)
    accent = tokens["accent"]
    ink = tokens["ink"]
    panel_rgb = ImageColor.getrgb(tokens["panel"])
    mono_path = theme.get("fonts", {}).get("mono")
    speaker_name = str(
        (voice_span or {}).get("speaker_name") or subtitle.get("speaker_name") or "CONTESTANT"
    ).upper()
    v_label = (voice_span or {}).get("voice_label")
    header_text = f"{speaker_name} · {v_label}" if v_label else speaker_name
    quoted_text = _curly_quote(subtitle["text"])

    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    max_plate_w = SUBTITLE[2] - SUBTITLE[0] - 8
    max_inner_w = max_plate_w - 40
    header_text_w = math.ceil(probe.textlength(header_text, font=font(18, mono_path)))
    header_w = 18 + 8 + header_text_w + 10 + 34
    q_size = 26
    q_face = font(q_size, face)
    q_lines, q_w, q_h = _measure_wrapped(probe, quoted_text, q_face, max_inner_w, spacing=4)
    if len(q_lines) > 1:
        q_size = 22
        q_face = font(q_size, face)
        q_lines, q_w, q_h = _measure_wrapped(probe, quoted_text, q_face, max_inner_w, spacing=4)
    if len(q_lines) > 2:
        q_size = 18
        q_face = font(q_size, face)
        q_lines, q_w, q_h = _measure_wrapped(probe, quoted_text, q_face, max_inner_w, spacing=4)
    require(len(q_lines) <= 2, "contestant subtitle exceeds two wrapped lines inside SUBTITLE")
    q_rendered = "\n".join(q_lines)
    content_w = max(header_w, q_w)
    plate_w = min(max_plate_w, content_w + 40)
    alpha, dy = _quote_plate_alpha_dy(voice_span, frame)

    plate_x0 = (SUBTITLE[0] + SUBTITLE[2] - plate_w) // 2
    header_top_pad = 6
    gap_above_quote = 4
    quote_bot_pad = 8
    plate_h = min(SUBTITLE[3] - SUBTITLE[1] - 4, header_top_pad + 22 + gap_above_quote + q_h + quote_bot_pad)
    plate_y0 = max(SUBTITLE[1] + 2, min(SUBTITLE[3] - plate_h - 2, SUBTITLE[1] + 2 + dy))
    plate_y1 = plate_y0 + plate_h
    box = (plate_x0, plate_y0, plate_x0 + plate_w, plate_y1)

    target = image if alpha >= 1.0 else image.copy()
    elevated_panel(target, box, fill=(*panel_rgb, tokens["panel_alpha"]),
                   outline=(*ImageColor.getrgb(accent), 140), outline_width=1,
                   radius=9, shadow_offset=(0, 4), shadow_blur=10, shadow_alpha=135)
    draw = ImageDraw.Draw(target)
    draw.rectangle((plate_x0, plate_y0 + 4, plate_x0 + 4, plate_y1 - 4), fill=accent)

    hx = plate_x0 + 18
    hy = plate_y0 + header_top_pad
    draw_voice_emblem(draw, (hx, hy + 2, hx + 18, hy + 20), accent)
    before_tag = len(layout)
    label(target, layout, header_text, (hx + 26, hy), 18, accent,
          font_path=mono_path, role="speaker_tag")
    tag_bottom = max((el["rect"][3] for el in layout[before_tag:]), default=hy + 21)
    mx = hx + 26 + header_text_w + 10
    meter_box = (mx, hy + 4, mx + 34, hy + 18)
    draw_voice_meter(draw, meter_box, accent, level=envelope_value)
    layout.append({"rect": list(meter_box), "role": "voice_meter"})

    quote_y = max(tag_bottom + gap_above_quote, hy + 22 + gap_above_quote)
    max_quote_y = max(SUBTITLE[1] + 24, SUBTITLE[3] - q_h - 4)
    quote_y = min(quote_y, max_quote_y)
    bb = draw.multiline_textbbox((hx, quote_y), q_rendered, font=q_face, spacing=4)
    draw.multiline_text((hx, quote_y), q_rendered, fill=ink, font=q_face, spacing=4)
    layout.append({
        "rect": list(bb),
        "font_size": q_size,
        "role": "subtitle",
        "speaker_role": "contestant",
        "quoted": True,
        "line_count": len(q_lines),
    })

    if alpha < 1.0:
        pad = shadow_pad(10, (0, 4))
        bb_blend = (max(0, box[0] - pad), max(0, box[1] - pad),
                    min(image.width, box[2] + pad), min(image.height, box[3] + pad))
        image.paste(Image.blend(image.crop(bb_blend), target.crop(bb_blend), alpha), bb_blend[:2])
