"""Atmospheric world plates, material surfaces, and delivery typography."""

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .schema import SIZE, require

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


def render_live_backdrop(image_path, polarity, theme, blur_radius=6, dim=.38):
    return _atmosphere(image_path, theme[polarity]["dip"], blur_radius, dim).copy()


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
    "recorded_play": ("#182C29", "#ECF4E8", "#78BEA2"),
}


def dashed(draw, box, fill, step=14):
    x, y, r, b = box
    for left in range(x, r, step):
        for edge in (y, b):
            draw.line((left, edge, min(left+step//2, r), edge), fill=fill, width=2)
    for top in range(y, b, step):
        for edge in (x, r):
            draw.line((edge, top, edge, min(top+step//2, b)), fill=fill, width=2)


def stationery(image, layout, box, style, theme, *, unconfirmed=False):
    x, y, r, b = box
    paper, ink, accent = theme.get("card_materials", {}).get(style, MATERIALS[style])
    translucent(image, (x+7, y+9, r+7, b+9), (4, 8, 10, 130), None)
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
        d.line((x+14, y+15, r-14, y+15), fill=accent, width=3)
    layout.append({"rect": list(box), "role": "card"})
    return ink, accent


def render_diegetic_card(image, layout, shot, frame, theme, colors):
    del colors
    p = shot["payload"]
    style = p.get("card_style", "written_plan")
    require(style in MATERIALS, "unknown stationery material")
    box = (178, 116, 1102, 566)
    ink, accent = stationery(image, layout, box, style, theme, unconfirmed=p.get("unconfirmed"))
    thumb = p.get("thumbnail_path")
    if thumb:
        tile = ImageOps.fit(image_source(thumb), (250, 180), ART)
        image.paste(tile, (803, 252))
    width = 544 if thumb else 810
    y = 168 + label(image, layout, p.get("title"), (230, 148), p.get("title_font_px", 42),
                    ink, width=width, font_path=theme.get("fonts", {}).get("display")) + 18
    rows = [p.get("text"), *p.get("rows", []),
            *(entry["text"] for entry in shot["reveals"] if entry["onset_frame"] <= frame)]
    for row in filter(None, rows):
        y += label(image, layout, row, (230, y), p.get("body_font_px", 26), ink,
                   width=width, font_path=theme.get("fonts", {}).get("body")) + 14
    footer = p.get("footer") or ("Reported · unconfirmed terrain" if p.get("unconfirmed") else "")
    require(y <= (514 if footer else 566), "stationery content exceeds card")
    label(image, layout, footer, (230, 519), 18, ink, width=width)
    if footer:
        image.paste(accent, (230, 508, 278, 510))


def _props(image, layout, shot, frame, theme, boxes):
    payload = shot["payload"]
    entries = [*payload.get("steps", []), *payload.get("slots", [])]
    require(len(entries) <= len(boxes), "stage has too many stationery props")
    for entry, box in zip(entries, boxes):
        if entry["onset_frame"] <= frame:
            ink, _ = stationery(image, layout, box, entry.get("style", "field_guide"), theme)
            label(image, layout, entry.get("label"), (box[0]+28, box[1]+36), 26, ink,
                  width=box[2]-box[0]-56, font_path=theme.get("fonts", {}).get("display"))


def render_intro_stage(image, layout, shot, frame, theme, colors):
    p = shot["payload"]
    box = (170, 82, 506, 552)
    stationery(image, layout, box, "field_guide", theme)
    if p.get("portrait_path"):
        portrait = ImageOps.fit(image_source(p["portrait_path"]), (290, 348), ART)
        image.paste(portrait, (193, 102))
    label(image, layout, p.get("badge"), (200, 468), 22, "#242C24", width=275)
    label(image, layout, p.get("title"), (560, 105), 42, stroke=2, width=530)
    _props(image, layout, shot, frame, theme, [(566, 221+i*111, 1060, 319+i*111) for i in range(3)])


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
    layer = image.copy()
    face = theme.get("fonts", {}).get("mono")
    width = math.ceil(ImageDraw.Draw(layer).textlength(ribbon["text"], font=font(22, face)))
    require(width <= 1060, "chapter ribbon exceeds Title-Safe")
    box = (66, 540, 107 + width, 581)
    translucent(layer, box)
    ImageDraw.Draw(layer).rectangle((68, 549, 71, 571), fill=ink)
    label(layer, layout, ribbon["text"], (83, 547), 22, font_path=face, role="chapter")
    image.paste(Image.blend(image.crop(box), layer.crop(box), strength), box[:2])


@lru_cache(maxsize=1)
def _subtitle_scrim():
    mask = Image.new("L", (1, 132))
    mask.putdata([round(192 * (i / 131) ** 1.35) for i in range(132)])
    return mask.resize((SIZE[0], 132))


def render_feathered_subtitle(image, layout, subtitle, theme):
    image.paste("#080D11", (0, 588, SIZE[0], 720), _subtitle_scrim())
    face = theme.get("fonts", {}).get("sans")
    label(image, layout, subtitle["text"], (80, 603), 26, width=1120, font_path=face,
          role="subtitle", stroke=2)
