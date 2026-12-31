"""Atmospheric world plates, material surfaces, and delivery typography."""

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .schema import SIZE, SUBTITLE, require

ART = Image.Resampling.BICUBIC
PIXEL = Image.Resampling.NEAREST


@lru_cache(maxsize=32)
def image_source(path):
    with Image.open(path) as image:
        return image.convert("RGB")


@lru_cache(maxsize=48)
def font(size, explicit=None):
    for face in (explicit, "/System/Library/Fonts/Supplemental/Arial.ttf", "DejaVuSans.ttf"):
        if face:
            try:
                return ImageFont.truetype(face, size)
            except OSError:
                if face == explicit:
                    raise
    return ImageFont.load_default(size=size)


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


def render_diegetic_card(image, layout, shot, frame, theme, colors):
    del colors
    p = shot["payload"]
    style = p.get("card_style", "written_plan")
    require(style in MATERIALS, "unknown stationery material")
    box = (178, 116, 1102, 544)
    ink, accent = stationery(image, layout, box, style, theme, unconfirmed=p.get("unconfirmed"))
    thumb = p.get("thumbnail_path")
    if thumb:
        tile = ImageOps.fit(image_source(thumb), (250, 180), ART)
        image.paste(tile, (803, 240))
    width = 544 if thumb else 810
    y = 168 + label(image, layout, p.get("title"), (230, 148), p.get("title_font_px", 42),
                    ink, width=width, font_path=theme.get("fonts", {}).get("display")) + 18
    body_size = p.get("body_font_px", 26)
    body_font = theme.get("fonts", {}).get("body")
    if p.get("text"):
        y += label(image, layout, p.get("text"), (230, y), body_size, ink,
                   width=width, font_path=body_font) + 14
    for row in filter(None, p.get("rows", [])):
        y += label(image, layout, row, (230, y), body_size, ink,
                   width=width, font_path=body_font) + 14
    for entry in shot["reveals"]:
        if entry["onset_frame"] <= frame:
            alpha = min(1.0, (frame - entry["onset_frame"] + 1) / 8.0)
            if alpha >= 1.0:
                y += label(image, layout, entry["text"], (230, y), body_size, ink,
                           width=width, font_path=body_font) + 14
            else:
                dy = round(8 * (1.0 - alpha))
                layer = image.copy()
                h = label(layer, layout, entry["text"], (230, y + dy), body_size, ink,
                          width=width, font_path=body_font)
                blend_box = (224, max(0, y + dy - 4), min(image.width, 236 + width),
                             min(image.height, y + dy + h + 8))
                image.paste(Image.blend(image.crop(blend_box), layer.crop(blend_box), alpha),
                            blend_box[:2])
                y += h + 14
    footer = p.get("footer") or ("Reported · unconfirmed terrain" if p.get("unconfirmed") else "")
    require(y <= (496 if footer else 544), "stationery content exceeds card")
    label(image, layout, footer, (230, 501), 18, ink, width=width)
    if footer:
        image.paste(accent, (230, 490, 278, 492))


def _props(image, layout, shot, frame, theme, boxes):
    payload = shot["payload"]
    entries = [*payload.get("steps", []), *payload.get("slots", [])]
    require(len(entries) <= len(boxes), "stage has too many stationery props")
    for entry, box in zip(entries, boxes):
        if entry["onset_frame"] <= frame:
            alpha = min(1.0, (frame - entry["onset_frame"] + 1) / 8.0)
            if alpha >= 1.0:
                ink, _ = stationery(image, layout, box, entry.get("style", "field_guide"), theme)
                label(image, layout, entry.get("label"), (box[0]+28, box[1]+36), 26, ink,
                      width=box[2]-box[0]-56, font_path=theme.get("fonts", {}).get("display"))
            else:
                dy = round(10 * (1.0 - alpha))
                slid = (box[0], box[1] + dy, box[2], box[3] + dy)
                layer = image.copy()
                ink, _ = stationery(layer, layout, slid, entry.get("style", "field_guide"), theme)
                label(layer, layout, entry.get("label"), (slid[0]+28, slid[1]+36), 26, ink,
                      width=slid[2]-slid[0]-56, font_path=theme.get("fonts", {}).get("display"))
                pad = shadow_pad(15, (0, 9))
                blend_box = (max(0, slid[0] - pad), max(0, slid[1] - pad),
                             min(image.width, slid[2] + pad), min(image.height, slid[3] + pad))
                image.paste(Image.blend(image.crop(blend_box), layer.crop(blend_box), alpha),
                            blend_box[:2])


def render_intro_stage(image, layout, shot, frame, theme, colors):
    p = shot["payload"]
    box = (170, 82, 506, 542)
    stationery(image, layout, box, "field_guide", theme)
    if p.get("portrait_path"):
        portrait = ImageOps.fit(image_source(p["portrait_path"]), (290, 340), ART)
        image.paste(portrait, (193, 102))
    label(image, layout, p.get("badge"), (200, 460), 22, "#242C24", width=275)
    label(image, layout, p.get("title"), (560, 105), 42, stroke=2, width=530)
    _props(image, layout, shot, frame, theme, [(566, 214+i*108, 1060, 308+i*108) for i in range(3)])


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


def render_feathered_subtitle(image, layout, subtitle, theme):
    image.paste("#080D11", (0, 588, SIZE[0], 720), _subtitle_scrim())
    face = theme.get("fonts", {}).get("sans")
    label(image, layout, subtitle["text"], (SUBTITLE[0] + 16, SUBTITLE[1] + 8), 26,
          width=SUBTITLE[2] - SUBTITLE[0] - 32, font_path=face, role="subtitle", stroke=2)
