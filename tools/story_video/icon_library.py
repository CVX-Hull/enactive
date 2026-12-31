"""Declarative sprite masks and timed crafting and layer diagrams."""

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from .schema import require
from .surface_cards import PIXEL, dashed, image_source, label, translucent


@lru_cache(maxsize=128)
def _sprite(path, bbox, polygon, tint, procedural):
    if procedural:
        size, shapes = procedural
        sprite = Image.new("RGBA", size)
        draw = ImageDraw.Draw(sprite)
        for box, color in shapes:
            draw.rectangle(box, fill=color)
        return sprite
    require(path, "icon requires either a procedural recipe or an atlas_path")
    tile = image_source(path).crop(bbox)
    rgb = np.asarray(tile).astype(np.int16)
    delta = np.max(np.abs(rgb - (26, 24, 21)), axis=2)
    alpha = np.uint8(np.clip((delta-15)*15, 0, 255))
    if polygon:
        mask = Image.new("L", tile.size)
        ImageDraw.Draw(mask).polygon(polygon, fill=255)
        alpha = np.minimum(alpha, np.asarray(mask))
    if tint == "desaturate_warm":
        amber = rgb[:, :, 0] - rgb[:, :, 2] > 28
        rgb[amber] = np.asarray(ImageOps.grayscale(tile))[amber, None]
        tile = Image.fromarray(rgb.astype(np.uint8))
    elif tint:
        tile = ImageOps.colorize(ImageOps.grayscale(tile), "#130F11", tint)
    result = tile.convert("RGBA")
    result.putalpha(Image.fromarray(alpha))
    require(result.getbbox() is not None, "empty icon sprite")
    return result.crop(result.getbbox())


def place_icon(image, layout, theme, icon_id, box):
    atlas = theme.get("icon_atlas", {})
    data = atlas.get("icons", {}).get(icon_id)
    require(data is not None, f"unknown icon {icon_id}")
    recipe = data.get("procedural")
    procedural = (tuple(recipe["size"]), tuple((tuple(b), c) for b, c in recipe["rectangles"])) if recipe else None
    sprite = _sprite(atlas.get("atlas_path"), tuple(data.get("bbox", [])),
                     tuple(map(tuple, data.get("mask_poly", []))), data.get("tint"), procedural)
    x, y, r, b = box
    sprite = ImageOps.contain(sprite, (r-x, b-y), PIXEL)
    xy = (x+(r-x-sprite.width)//2, y+(b-y-sprite.height)//2)
    image.paste(sprite, xy, sprite)
    layout.append({"rect": [*xy, xy[0]+sprite.width, xy[1]+sprite.height], "role": "icon",
                   "icon_id": icon_id})


def _visible(items, frame):
    return [item for item in items if frame >= item.get("onset_frame", 0)]


def render_icon_chain(image, layout, items, corner, theme, frame, *, top_y=None):
    visible = _visible(items, frame)
    if not visible:
        return
    has_labels = any(item.get("label") for item in items)
    stride = 142 if has_labels else 84
    width = stride * len(items) - (20 if not has_labels else 0) + 18
    require(width <= 1148, "icon chain exceeds Title-Safe")
    x = 66 if corner in {"tl", "bl"} else 1214-width
    y = top_y if top_y is not None else (446 if corner == "bl" else 42)
    translucent(image, (x, y, x+width, y+68))
    for i, item in enumerate(visible):
        alpha = min(1.0, (frame - item.get("onset_frame", 0) + 1) / 8.0)
        left = x+11+i*stride
        if alpha >= 1.0:
            translucent(image, (left-2, y+9, left+46, y+57), (34, 45, 47, 210), (225, 200, 148, 85), radius=7)
            place_icon(image, layout, theme, item["icon_id"], (left+1, y+12, left+43, y+54))
            if item.get("label"):
                label(image, layout, item["label"], (left+50, y+13), 18, width=79, role="icon_label")
            elif i+1 < len(visible):
                label(image, layout, "→", (left+54, y+19), 22, role="icon_label")
        else:
            dy = round(8 * (1.0 - alpha))
            layer = image.copy()
            before_len = len(layout)
            translucent(layer, (left-2, y+9+dy, left+46, y+57+dy), (34, 45, 47, 210),
                        (225, 200, 148, 85), radius=7)
            place_icon(layer, layout, theme, item["icon_id"], (left+1, y+12+dy, left+43, y+54+dy))
            if item.get("label"):
                label(layer, layout, item["label"], (left+50, y+13+dy), 18, width=79, role="icon_label")
            elif i+1 < len(visible):
                label(layer, layout, "→", (left+54, y+19+dy), 22, role="icon_label")
            rendered_bottom = max((el["rect"][3] for el in layout[before_len:]), default=y + 64 + dy)
            rendered_right = max((el["rect"][2] for el in layout[before_len:]), default=left + stride)
            box = (max(0, left - 4), max(0, y + 6 + dy),
                   min(image.width, max(left + stride, rendered_right + 4)),
                   min(image.height, max(y + 64 + dy, rendered_bottom + 4)))
            image.paste(Image.blend(image.crop(box), layer.crop(box), alpha), box[:2])


def _slot(image, layout, item, box, theme):
    x, y, r, b = box
    state = item.get("state", "ready")
    require(state in {"ready", "missing", "target"}, "invalid workbench slot state")
    translucent(image, box, (21, 30, 31, 233))
    draw = ImageDraw.Draw(image)
    if state == "missing":
        dashed(draw, (x+3, y+3, r-3, b-3), "#EC9B8D")
        label(image, layout, "?", (r-26, y+9), 22, "#FFC3AF")
    elif state == "target":
        label(image, layout, "→", (x+8, y+7), 22, "#F1CD87")
    else:
        draw.line((r-30, y+16, r-24, y+22, r-14, y+11), fill="#8ADDB1", width=3)
    if item.get("icon_id"):
        place_icon(image, layout, theme, item["icon_id"], (x+14, y+18, r-14, b-53))
    label(image, layout, item.get("label"), (x+10, b-49), 18, width=r-x-20, role="icon_label")


def render_workbench(image, layout, shot, frame, theme, colors):
    p = shot["payload"]
    translucent(image, (106, 136, 1174, 523), (16, 24, 26, 214))
    layout.append({"rect": [106, 136, 1174, 523], "role": "card"})
    label(image, layout, p.get("title"), (146, 170), 42, width=960,
          font_path=theme.get("fonts", {}).get("display"))
    slots = [*p.get("slots", []), *p.get("steps", [])]
    require(len(slots) <= 7, "workbench fits up to seven slots")
    stride = 976 // max(1, len(slots))
    for index, entry in enumerate(slots):
        if entry["onset_frame"] <= frame:
            x = 146 + index*stride
            box = (x, 254, x + min(stride-14, 215), 475)
            alpha = min(1.0, (frame - entry["onset_frame"] + 1) / 8.0)
            if alpha >= 1.0:
                _slot(image, layout, entry, box, theme)
            else:
                dy = round(12 * (1.0 - alpha))
                slid = (box[0], box[1] + dy, box[2], box[3] + dy)
                layer = image.copy()
                _slot(layer, layout, entry, slid, theme)
                blend_box = (max(0, slid[0] - 4), max(0, slid[1] - 4),
                             min(image.width, slid[2] + 4), min(image.height, slid[3] + 4))
                image.paste(Image.blend(image.crop(blend_box), layer.crop(blend_box), alpha),
                            blend_box[:2])


def render_tile_layer_diagram(image, layout, shot, frame, theme, colors):
    p = shot["payload"]
    layers = p.get("layers", ["Layer A · Storage", "Layer B · Ground"])
    require(len(layers) == 2, "tile diagram needs two layer labels")
    translucent(image, (182, 98, 1098, 554), (20, 27, 27, 226))
    layout.append({"rect": [182, 98, 1098, 554], "role": "card"})
    label(image, layout, p.get("title"), (218, 122), 32, width=844)
    for x, text, tint in zip((221, 669), layers, ((68, 84, 72, 205), (88, 65, 45, 215))):
        translucent(image, (x, 195, x+391, 452), tint)
        label(image, layout, text, (x+18, 214), 26, width=350)
    items = [*p.get("steps", []), *p.get("slots", [])]
    active = sorted(_visible(items, frame), key=lambda entry: entry["onset_frame"])
    tracks = {}
    for step in active:
        tracks.setdefault(step.get("track", step.get("icon_id")), []).append(step)
    latest = {track: entries[-1] for track, entries in tracks.items()}
    occupied = [0, 0]
    for track, item in latest.items():
        if not item.get("icon_id") or item.get("hidden"):
            continue
        layer = item.get("layer", 0)
        require(layer in {0, 1}, "unknown tile layer")
        slot = item.get("slot", occupied[layer])
        require(type(slot) is int and 0 <= slot < 3, "tile layer fits three icon positions")
        occupied[layer] += 1
        history = tracks[track]
        previous = history[-2] if len(history) >= 2 else item
        old_layer = previous.get("layer", 0)
        progress = min(1, (frame-item["onset_frame"])/10)
        ease = progress**2*(3-2*progress)
        travel = old_layer + (layer-old_layer)*ease
        y = 306 - round(33*4*ease*(1-ease)) if old_layer != layer else 306
        x = 251 + round(448*travel) + 100*slot
        place_icon(image, layout, theme, item["icon_id"], (x, y, x+79, y+87))
    fire = next((item["fire"] for item in reversed(active) if "fire" in item), p.get("fire"))
    if fire:
        draw = ImageDraw.Draw(image)
        draw.polygon(((1002, 400), (976, 381), (984, 354), (996, 367), (1011, 331),
                      (1028, 374), (1022, 393)), fill="#EB8B45")
        draw.polygon(((1003, 395), (994, 377), (1010, 358), (1018, 384)), fill="#FFE098")
        action = next((item["action_icon_id"] for item in reversed(active)
                       if "action_icon_id" in item), p.get("action_icon_id"))
        if action:
            translucent(image, (906, 349, 968, 408), (36, 37, 31, 230))
            place_icon(image, layout, theme, action, (913, 356, 961, 401))
    label(image, layout, "→", (626, 308), 32, "#ECCA91")
    quote = next((item["quote"] for item in reversed(active) if "quote" in item), p.get("quote"))
    label(image, layout, quote, (222, 478), 22, width=834, font_path=theme.get("fonts", {}).get("mono"))
