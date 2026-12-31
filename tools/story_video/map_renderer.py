"""Illustrated world cartography with timed routes and screen-space labels.

map_spec uses world-pixel positions, nodes with id/kind/position, and roads
with kind and points (coordinates or node IDs). Segments use the same points
plus mode, optional entity_id, and a compiled frame span. A segment of kind
"threat" with node_id gates its marker. Camera keys are cx, cy, zoom and follow.
"""

import json
import math
import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageColor, ImageDraw

from .schema import FPS, SIZE, TITLE_SAFE, require
from .surface_cards import ART, font, label

WORLD = (2560, 1440)
DEFAULT_BIOMES = {
    "grass": "#3F5037", "earth": "#534433", "forest": "#2A412F",
    "water": "#334E56", "urban": "#575550",
}
DEFAULT_ROADS = {
    "paved": {"width": 26, "fill": "#797970", "casing": "#242C2B", "stripe": "#D9BB70"},
    "track": {"width": 14, "fill": "#8B7456", "casing": "#574935"},
    "rail": {"width": 8, "fill": "#BDB29A", "dash": 20},
}
ROUTE_COLORS = {"foot": "#F5C353", "vehicle": "#8BD5F0", "retreat": "#F3938A"}


def _ease(p):
    p = max(0, min(1, p))
    return p*p*(3-2*p)


def _curve(points):
    require(len(points) >= 2, "a map path needs at least two points")
    pts = np.array([points[0], *points, points[-1]], dtype=float)
    curve = [pts[1]]
    for a, b, c, d in zip(pts, pts[1:], pts[2:], pts[3:]):
        for t in np.linspace(0, 1, max(8, math.ceil(np.linalg.norm(c-b)/8)) + 1)[1:]:
            curve.append(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3))
    curve = np.array(curve)
    distances = np.r_[0, np.cumsum(np.linalg.norm(np.diff(curve, axis=0), axis=1))]
    require(distances[-1] > 0, "empty map path")
    distances, indices = np.unique(distances, return_index=True)
    return curve[indices], distances


def _sample(curve, end=1, spacing=8):
    pts, lengths = curve
    length = lengths[-1]*end
    taps = np.r_[np.arange(0, length, spacing), length]
    return np.column_stack([np.interp(taps, lengths, pts[:, axis]) for axis in (0, 1)])


def _points(row, nodes):
    return [nodes[p]["position"] if isinstance(p, str) else p for p in row["points"]]


def _lines(draw, coords, color, width, dash=0):
    points = list(map(tuple, coords))
    if len(points) < 2:
        return
    if dash:
        for i in range(0, len(points)-1, 2*dash):
            draw.line(points[i:i+dash+1], color, width, joint="curve")
    else:
        draw.line(points, color, width, joint="curve")


@lru_cache(maxsize=8)
def _base(serialized):
    data = json.loads(serialized)
    rng = np.random.default_rng(data["seed"])
    props = random.Random(data["seed"])
    palette = {**DEFAULT_BIOMES, **data["biomes"]}
    colors = {name: ImageColor.getrgb(value) for name, value in palette.items()}
    w, h = (n//8 for n in WORLD)
    field = np.zeros((h, w))
    for scale, weight in ((8, .8), (17, .32), (33, .14)):
        noise = Image.fromarray(rng.random((scale//2+2, scale+2)).astype(np.float32))
        field += weight*np.asarray(noise.resize((w, h), ART))
    pixels = np.empty((h, w, 3), dtype=float)
    pixels[:] = colors["grass"]
    pixels[field < .45] = colors["forest"]
    pixels[field > .77] = colors["earth"]
    for region in data["regions"]:
        mask = Image.new("1", (w, h))
        ImageDraw.Draw(mask).polygon([(x/8, y/8) for x, y in region["polygon"]], fill=1)
        pixels[np.asarray(mask)] = colors[region["kind"]]
    pixels += (rng.normal(0, 4, (h, w)) + (field-.55)*8)[:, :, None]
    image = Image.fromarray(np.uint8(np.clip(pixels, 0, 255))).resize(WORLD, Image.Resampling.NEAREST)
    draw = ImageDraw.Draw(image)
    nodes = {node["id"]: node for node in data["nodes"]}
    roads = [(road["kind"], _sample(_curve(_points(road, nodes)))) for road in data["roads"]]
    moving = {"actor", "vehicle", "hostile", "train", "unconfirmed_pin"}
    clearance = [line for _, line in roads] + [np.array([node["position"]])
                                               for node in nodes.values() if node.get("kind") not in moving]
    clearance = np.concatenate(clearance) if clearance else np.empty((0, 2))
    config = data["style"]
    tree = config.get("tree_colors", ["#172C22", "#294B30", "#527049"])
    for _ in range(config.get("scatter_count", 190)):
        cx, cy = (props.randrange(n) for n in WORLD)
        for _ in range(props.randint(3, 8)):
            x = round(props.gauss(cx, 31)/4)*4
            y = round(props.gauss(cy, 24)/4)*4
            if not (24 <= x < WORLD[0]-24 and 28 <= y < WORLD[1]-14):
                continue
            if np.any(np.sum((clearance-(x, y))**2, axis=1) < 66**2):
                continue
            ground = pixels[y//8, x//8]
            if np.linalg.norm(ground-colors["water"]) < 17 or np.linalg.norm(ground-colors["urban"]) < 12:
                continue
            roll = props.random()
            if roll < .12:
                draw.polygon(((x-11, y), (x-5, y-8), (x+6, y-9), (x+13, y), (x+7, y+6)),
                             fill="#62675B", outline="#303F35")
                continue
            draw.rectangle((x-3, y-6, x+3, y+9), fill="#5D4A35")
            widths = (4, 8, 12, 8, 15, 13, 19) if roll < .72 else (8, 13, 17, 17, 12)
            for index, half in enumerate(widths):
                top = y - 4*len(widths) + 4*index
                draw.rectangle((x-half, top, x+half, top+3), fill=tree[index % 2])
                draw.rectangle((x-half+3, top, x-1, top+2), fill=tree[2])
    for kind, road in roads:
        style = {**DEFAULT_ROADS.get(kind, DEFAULT_ROADS["track"]), **config.get("roads", {}).get(kind, {})}
        width = style["width"]
        if style.get("casing"):
            _lines(draw, road, style["casing"], width+9)
        _lines(draw, road, style["fill"], width, max(1, style["dash"]//8) if style.get("dash") else 0)
        if style.get("stripe"):
            _lines(draw, road, style["stripe"], 3, 2)
    return image


def _symbol(draw, x, y, kind, theme, scale=1):
    art = theme.get("map_drawers", {}).get(kind)
    if not art:
        art = [
            {"shape": "ellipse", "xy": [-8, -8, 8, 8], "fill": "#EBD9A3", "outline": "#14231F"},
        ]
    for shape in art:
        coords = [round((x if i % 2 == 0 else y)+value*scale) for i, value in enumerate(shape["xy"])]
        options = {key: shape[key] for key in ("fill", "outline") if key in shape}
        require(shape["shape"] in {"ellipse", "rectangle", "polygon", "line"}, "unknown map sprite primitive")
        options["width"] = max(1, round(shape.get("width", 2)*scale))
        getattr(draw, shape["shape"])(coords, **options)


@lru_cache(maxsize=16)
def _route(serialized):
    return _curve(json.loads(serialized))


def _all_spec_points(spec, segments=()):
    pts = [node["position"] for node in spec.get("nodes", [])]
    nodes = {row["id"]: row for row in spec.get("nodes", [])}
    for segment in segments:
        if segment.get("kind") == "threat":
            continue
        for pt in _points(segment, nodes):
            pts.append(pt)
    return pts


def _camera(spec, tracked, *, segments=(), shot=None, frame=None):
    camera = spec.get("camera", {})
    auto_fit = bool(camera.get("auto_fit")) or camera.get("cx") is None or camera.get("cy") is None
    if auto_fit:
        pts = _all_spec_points(spec, segments)
        if pts:
            xs = [pt[0] for pt in pts]
            ys = [pt[1] for pt in pts]
            cx = (min(xs) + max(xs)) / 2.0
            cy = (min(ys) + max(ys)) / 2.0
            span_w = max(120.0, max(xs) - min(xs))
            span_h = max(120.0, max(ys) - min(ys))
            fit_zoom = min(WORLD[0] * 0.68 / span_w, WORLD[1] * 0.68 / span_h)
            zoom = max(1.0, min(4.0, fit_zoom))
            if not camera.get("auto_fit") and camera.get("zoom") is not None:
                zoom = camera["zoom"]
        else:
            cx, cy = WORLD[0] / 2, WORLD[1] / 2
            zoom = 1 if camera.get("zoom") is None else camera["zoom"]
    else:
        cx, cy = camera["cx"], camera["cy"]
        zoom = 1 if camera.get("zoom") is None else camera["zoom"]
    if camera.get("follow", True) and tracked is not None:
        x, y, weight = tracked
        cx += (x - cx) * weight
        cy += (y - cy) * weight
        zoom += (camera.get("follow_zoom", max(zoom, 1.45)) - zoom) * weight
    if shot is not None and frame is not None:
        dur = max(1, shot["end_frame"] - shot["start_frame"])
        p = _ease((frame - shot["start_frame"]) / dur)
        verb = shot.get("camera_verb", "HOLD")
        vx, vy = shot.get("travel_vector", [0, 0])
        if verb == "PUSH_IN":
            zoom *= 1.0 + 0.10 * p
        elif verb == "PULL_BACK":
            zoom *= 1.10 - 0.10 * p
        elif verb == "TRACK":
            zoom = max(zoom, 1.08)
            cx += vx * 120.0 * p
            cy += vy * 120.0 * p
        elif verb == "PARALLAX_SHIFT":
            zoom = max(zoom, 1.08)
            cx += (vx or 0.5) * 90.0 * p
            cy += vy * 90.0 * p
        elif verb == "ROI_FOCUS":
            zoom *= 1.0 + 0.12 * p
            cx += vx * 80.0 * p
            cy += vy * 80.0 * p
        zoom = max(1.0, min(5.0, zoom))
    require(1 <= zoom <= 5, "map camera zoom outside range")
    w, h = (n / zoom for n in WORLD)
    x = min(WORLD[0] - w, max(0, cx - w / 2))
    y = min(WORLD[1] - h, max(0, cy - h / 2))
    return (x, y, x + w, y + h), SIZE[0] / w


def _journey(draw, path, mode, colors):
    if len(path) < 2:
        return
    color = colors[mode]
    if mode == "vehicle":
        slope = np.gradient(path, axis=0)
        normal = slope[:, ::-1] * (-1, 1)
        normal /= np.maximum(1e-9, np.linalg.norm(normal, axis=1)[:, None])
        for side in (-1, 1):
            _lines(draw, path+normal*4*side, "#192726", 6)
            _lines(draw, path+normal*4*side, color, 3)
        return
    dash = 3 if mode == "retreat" else 0
    _lines(draw, path, "#172624", 8, dash)
    _lines(draw, path, color, 4, dash)
    if mode == "retreat" and len(path) > 3:
        tip = path[-1]
        back = path[-4]-tip
        back /= max(1e-9, np.linalg.norm(back))
        normal = back[::-1]*(-1, 1)
        draw.polygon([tuple(tip+back*-5), tuple(tip+back*14+normal*8),
                      tuple(tip+back*14-normal*8)], fill=color, outline="#182624")


def render_terrain_map(shot, frame, theme):
    p = shot["payload"]
    spec = p["map_spec"]
    nodes = {row["id"]: row for row in spec.get("nodes", [])}
    style = theme.get("map_style", {})
    base = _base(json.dumps({"seed": spec.get("seed", 17), "biomes": theme.get("map_biomes", {}),
                             "regions": spec.get("regions", []), "style": style,
                             "nodes": list(nodes.values()), "roads": spec.get("roads", [])}, sort_keys=True))
    pawns, threats, journeys = {}, {}, []
    tracked = None
    for segment in sorted(p.get("segments", []), key=lambda row: row["start_frame"]):
        start, end = segment["start_frame"], segment["end_frame"]
        if segment.get("kind") == "threat":
            node_id = segment["node_id"]
            threats[node_id] = min(start, threats.get(node_id, start))
            continue
        if frame < start:
            continue
        progress = _ease((frame-start)/max(1, end-start-1))
        path = _sample(_route(json.dumps(_points(segment, nodes))), progress)
        journeys.append((path, segment.get("mode", "foot")))
        for entity_id in filter(None, (segment.get("entity_id"), segment.get("vehicle_id"))):
            pawns[entity_id] = path[-1]
        if segment.get("follow", True):
            # Blend from the preceding target for a continuous handoff.
            weight = _ease((frame-start)/(.65*FPS))
            if tracked is None:
                tracked = (*path[-1], weight)
            else:
                tx, ty, w = tracked
                px, py = path[-1]
                tracked = (tx+(px-tx)*weight, ty+(py-ty)*weight, w+(1-w)*weight)
    box, scale = _camera(spec, tracked, segments=p.get("segments", []), shot=shot, frame=frame)
    image = base.resize(SIZE, ART, box=box)
    draw = ImageDraw.Draw(image)
    layout = [{"rect": [0, 0, *SIZE], "role": "terrain_map"}]

    def project(points):
        return (np.asarray(points)-np.array(box[:2]))*scale

    colors = {**ROUTE_COLORS, **style.get("route_colors", {})}
    for path, mode in journeys:
        _journey(draw, project(path), mode, colors)
    compass = (1116, 40, 1222, 136)
    markers = []
    for node_id, node in nodes.items():
        discovery = threats.get(node_id, node.get("discovery_frame", shot["start_frame"]))
        kind = node.get("kind", "junction")
        if frame < discovery or (kind == "hostile" and node_id not in threats and "discovery_frame" not in node):
            continue
        x, y = project(pawns.get(node_id, node["position"]))
        if not -60 <= x <= SIZE[0]+60 or not -60 <= y <= SIZE[1]+60:
            continue
        if kind == "actor" and any(np.linalg.norm(pawns.get(e, n["position"])-np.asarray(pawns.get(node_id, node["position"]))) < 22
                                   for e, n in nodes.items() if n.get("kind") in {"vehicle", "train"}):
            y -= 21
        pop_scale = 1.0
        age = frame - discovery
        if discovery > shot["start_frame"] and 0 <= age < 10:
            u = age / 9.0
            pop_scale = 0.4 + (1.12 - 0.4) * (u / 0.55) if u <= 0.55 else 1.12 - 0.12 * ((u - 0.55) / 0.45)
            ring_r = round(18 + 22 * u)
            ring_alpha = round(210 * (1.0 - u))
            ring_color = (242, 157, 136, ring_alpha) if kind == "hostile" else (242, 189, 118, ring_alpha)
            ring_layer = Image.new("RGBA", (ring_r * 2 + 8, ring_r * 2 + 8), (0, 0, 0, 0))
            ImageDraw.Draw(ring_layer).ellipse((4, 4, ring_r * 2 + 4, ring_r * 2 + 4),
                                               outline=ring_color, width=3)
            ox, oy = round(x - ring_r - 4), round(y - ring_r - 4)
            rx0, ry0 = max(0, ox), max(0, oy)
            rx1, ry1 = min(SIZE[0], ox + ring_layer.width), min(SIZE[1], oy + ring_layer.height)
            if rx0 < rx1 and ry0 < ry1:
                sub_ring = ring_layer.crop((rx0 - ox, ry0 - oy, rx1 - ox, ry1 - oy))
                base_reg = image.crop((rx0, ry0, rx1, ry1)).convert("RGBA")
                image.paste(Image.alpha_composite(base_reg, sub_ring).convert("RGB"), (rx0, ry0))
                draw = ImageDraw.Draw(image)
        if node_id in threats or kind == "hostile":
            radius = 18 + 9*(.5+.5*math.sin((frame-discovery)/5))
            ring_color = "#F29D88" if kind == "hostile" else "#F2BD76"
            draw.ellipse((x-radius, y-radius, x+radius, y+radius), outline=ring_color, width=3)
        _symbol(draw, x, y, kind, theme, max(.65, scale) * pop_scale)
        if kind == "unconfirmed_pin" and TITLE_SAFE[0]+10 < x < TITLE_SAFE[2]-14 and TITLE_SAFE[1]+10 < y < TITLE_SAFE[3]-20:
            if x+9 <= compass[0] or x-6 >= compass[2] or y-12 >= compass[3] or y+14 <= compass[1]:
                label(image, layout, "?", (x-5, y-11), 18, role="map_label")
        markers.append((x, y, node.get("label"), kind))
    draw.ellipse((1140, 55, 1208, 123), fill="#213430", outline="#A8B294", width=2)
    draw.polygon(((1174, 61), (1165, 86), (1183, 86)), fill="#F6E8BD")
    label(image, layout, "N ↑", (1156, 90), 18, stroke=1, role="map_label")
    occupied = [compass, (64, 535, 1216, 684)]
    occupied.extend((x-26, y-19, x+26, y+19) for x, y, _, _ in markers)
    face = theme.get("fonts", {}).get("body")
    for x, y, name, kind in markers:
        if not name:
            continue
        size = 22 if kind in {"settlement", "station"} else 18
        tw = math.ceil(draw.textlength(name, font=font(size, face)))
        for dx, dy in ((30, -14), (-tw-34, -14), (-tw/2, -45), (-tw/2, 24),
                       (34, -47), (34, 22), (-tw-34, 22), (-tw-34, -47)):
            a, b = x+dx, y+dy
            rect = (a-3, b-3, a+tw+4, b+size+8)
            if (TITLE_SAFE[0] <= rect[0] and TITLE_SAFE[1] <= rect[1] and rect[2] <= TITLE_SAFE[2]
                    and rect[3] <= TITLE_SAFE[3] and all(rect[0] >= r or rect[2] <= l or rect[1] >= bot
                                                         or rect[3] <= t for l, t, r, bot in occupied)):
                label(image, layout, name, (a, b), size, font_path=face, stroke=2, role="map_label")
                occupied.append(rect)
                break
    return image, layout
