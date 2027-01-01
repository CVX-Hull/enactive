"""Illustrated world cartography with hillshading, weather, TOD grading, and labels.

map_spec uses world-pixel positions, nodes with id/kind/position, and roads
with kind and points (coordinates or node IDs). Segments use the same points
plus mode, optional entity_id, and a compiled frame span. A segment of kind
"threat" with node_id gates its marker. Camera keys are cx, cy, zoom and follow.
Optional `environment` and `environment_end` drive verified cartouche chrome,
smooth time-of-day color grading, and lightweight animated weather overlays.
"""

import json
import math
import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter

from .schema import FPS, SIZE, TITLE_SAFE, require
from .surface_cards import ART, elevated_panel, font, label

WORLD = (2560, 1440)
TERRAIN_DIV = 4
TERRAIN_SIZE = (WORLD[0] // TERRAIN_DIV, WORLD[1] // TERRAIN_DIV)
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

# (rgb_gain, rgb_bias, saturation, glow_strength)
_PHASE_GRADES = {
    "dawn": ((0.96, 0.86, 0.92), (16, 6, 12), 0.92, 0.35),
    "morning": ((1.03, 1.00, 0.94), (6, 4, 0), 1.04, 0.0),
    "afternoon": ((1.00, 0.99, 0.97), (0, 0, 0), 1.00, 0.0),
    "dusk": ((0.90, 0.72, 0.74), (16, 3, 10), 0.88, 0.65),
    "night": ((0.56, 0.62, 0.78), (4, 8, 18), 0.72, 0.95),
}
_LIGHTING_MOD = {
    "bright": ((1.03, 1.02, 1.00), (2, 2, 0), 1.03, 0.0),
    "dim": ((0.88, 0.90, 0.93), (0, 2, 5), 0.90, 0.25),
    "dark": ((0.64, 0.69, 0.82), (2, 6, 14), 0.78, 0.75),
    "very_dark": ((0.52, 0.57, 0.73), (5, 8, 18), 0.68, 1.00),
}
_WEATHER_MOD = {
    "clear": (1.02, 1.02),
    "cloudy": (0.93, 0.90),
    "overcast": (0.86, 0.82),
    "fog": (0.90, 0.78),
    "drizzle": (0.85, 0.80),
    "rain": (0.78, 0.74),
    "storm": (0.68, 0.68),
    "snow": (0.98, 0.72),
}


def _ease(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3.0 - 2.0 * p)


def _curve(points):
    require(len(points) >= 2, "a map path needs at least two points")
    pts = np.array([points[0], *points, points[-1]], dtype=float)
    curve = [pts[1]]
    for a, b, c, d in zip(pts, pts[1:], pts[2:], pts[3:]):
        for t in np.linspace(0, 1, max(8, math.ceil(np.linalg.norm(c - b) / 8)) + 1)[1:]:
            curve.append(.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                               + (-a + 3 * b - 3 * c + d) * t ** 3))
    curve = np.array(curve)
    distances = np.r_[0, np.cumsum(np.linalg.norm(np.diff(curve, axis=0), axis=1))]
    require(distances[-1] > 0, "empty map path")
    distances, indices = np.unique(distances, return_index=True)
    return curve[indices], distances


def _sample(curve, end=1, spacing=8):
    pts, lengths = curve
    length = lengths[-1] * end
    taps = np.r_[np.arange(0, length, spacing), length]
    return np.column_stack([np.interp(taps, lengths, pts[:, axis]) for axis in (0, 1)])


def _points(row, nodes):
    return [nodes[p]["position"] if isinstance(p, str) else p for p in row["points"]]


def _lines_rounded(draw, coords, color, width, dash=0):
    points = [tuple(pt) for pt in coords]
    if len(points) < 2:
        return
    radius = max(1.0, width / 2.0)
    if dash:
        for i in range(0, len(points) - 1, 2 * dash):
            seg = points[i:i + dash + 1]
            if len(seg) >= 2:
                draw.line(seg, color, width, joint="curve")
                for ex, ey in (seg[0], seg[-1]):
                    draw.ellipse((ex - radius, ey - radius, ex + radius, ey + radius), fill=color)
    else:
        draw.line(points, color, width, joint="curve")
        # Round caps + joint aprons keep bends and road intersections clean.
        for ex, ey in points[::max(1, len(points) // 16)]:
            draw.ellipse((ex - radius, ey - radius, ex + radius, ey + radius), fill=color)
        for ex, ey in (points[0], points[-1]):
            draw.ellipse((ex - radius, ey - radius, ex + radius, ey + radius), fill=color)


def _smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / max(1e-6, edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _draw_water_region(base_img, polygon, water_rgb, earth_rgb):
    pts = [tuple(p) for p in polygon]
    if len(pts) < 3:
        return
    bank_rgb = tuple(int(round(0.72 * e + 0.28 * w)) for e, w in zip(earth_rgb, water_rgb))
    shallow_rgb = tuple(min(255, int(round(w * 1.18 + 14))) for w in water_rgb)
    deep_rgb = tuple(max(0, int(round(w * 0.84))) for w in water_rgb)

    mask = Image.new("L", WORLD, 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    # Build crisp outer bank + shallows contour rings via fast MaxFilter/MinFilter on downsampled mask.
    sm = mask.resize(TERRAIN_SIZE, Image.Resampling.BILINEAR)
    bank_sm = sm.filter(ImageFilter.MaxFilter(5))
    inner_sm = sm.filter(ImageFilter.MinFilter(7))
    deep_sm = inner_sm.filter(ImageFilter.MinFilter(9))

    bank_m = bank_sm.resize(WORLD, Image.Resampling.BILINEAR)
    water_m = sm.resize(WORLD, Image.Resampling.BILINEAR)
    deep_m = deep_sm.resize(WORLD, Image.Resampling.BILINEAR)

    base_img.paste(Image.new("RGB", WORLD, bank_rgb), (0, 0), bank_m)
    base_img.paste(Image.new("RGB", WORLD, shallow_rgb), (0, 0), water_m)
    base_img.paste(Image.new("RGB", WORLD, deep_rgb), (0, 0), deep_m)


def _find_road_junctions(roads):
    junctions = []
    if len(roads) < 2:
        return junctions
    # Sparse sampling keeps junction detection O(1) ms.
    sampled = [pts[::4] for _, pts in roads]
    for i in range(len(sampled)):
        a = sampled[i]
        for j in range(i + 1, len(sampled)):
            b = sampled[j]
            d2 = np.sum((a[:, None, :] - b[None, :, :]) ** 2, axis=2)
            hits = np.argwhere(d2 < 34.0 ** 2)
            if hits.size:
                mid = np.mean(a[hits[:, 0]], axis=0)
                junctions.append((float(mid[0]), float(mid[1])))
    return junctions


@lru_cache(maxsize=8)
def _base(serialized):
    data = json.loads(serialized)
    rng = np.random.default_rng(data["seed"])
    props = random.Random(data["seed"])
    palette = {**DEFAULT_BIOMES, **data["biomes"]}
    colors = {name: ImageColor.getrgb(value) for name, value in palette.items()}
    tw, th = TERRAIN_SIZE

    elev = np.zeros((th, tw), dtype=np.float32)
    moist = np.zeros((th, tw), dtype=np.float32)
    for grid_h, grid_w, weight in ((6, 10, 0.56), (12, 22, 0.28), (28, 48, 0.16)):
        n_e = Image.fromarray(rng.random((grid_h, grid_w)).astype(np.float32))
        n_m = Image.fromarray(rng.random((grid_h, grid_w)).astype(np.float32))
        elev += weight * np.asarray(n_e.resize((tw, th), ART))
        moist += weight * np.asarray(n_m.resize((tw, th), ART))

    # NW directional hillshade for tactile illustrated cartography.
    gy, gx = np.gradient(elev * 18.0)
    light = np.clip((-gx * 0.72 - gy * 0.69) + 0.5, 0.0, 1.0)
    shade = 0.87 + 0.24 * light

    grass = np.array(colors["grass"], dtype=np.float32)
    forest = np.array(colors["forest"], dtype=np.float32)
    earth = np.array(colors["earth"], dtype=np.float32)
    w_forest = _smoothstep(0.56, 0.36, moist)[:, :, None]
    w_earth = _smoothstep(0.62, 0.80, elev)[:, :, None]
    pixels = grass[None, None, :] * (1.0 - w_forest) + forest[None, None, :] * w_forest
    pixels = pixels * (1.0 - w_earth) + earth[None, None, :] * w_earth
    pixels *= shade[:, :, None]

    # Non-water regions first, keeping water strictly above forest/earth.
    water_regions = []
    urban_mask = np.zeros((th, tw), dtype=bool)
    for region in data["regions"]:
        if region["kind"] == "water":
            water_regions.append(region)
            continue
        rmask = Image.new("L", (tw, th), 0)
        ImageDraw.Draw(rmask).polygon([(x / TERRAIN_DIV, y / TERRAIN_DIV) for x, y in region["polygon"]], fill=255)
        soft = np.asarray(rmask.filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32) / 255.0
        col = np.array(colors[region["kind"]], dtype=np.float32) * shade[:, :, None]
        pixels = pixels * (1.0 - soft[:, :, None]) + col * soft[:, :, None]
        if region["kind"] == "urban":
            urban_mask |= np.asarray(rmask) > 127

    pixels += rng.normal(0.0, 2.2, (th, tw, 1))
    image = Image.fromarray(np.uint8(np.clip(pixels, 0, 255))).resize(WORLD, ART)

    # Layer 2: water with bank and shallows contour rings (never clipped by forest).
    water_mask = np.zeros((th, tw), dtype=bool)
    for region in water_regions:
        _draw_water_region(image, region["polygon"], colors["water"], colors["earth"])
        wmask = Image.new("L", (tw, th), 0)
        ImageDraw.Draw(wmask).polygon([(x / TERRAIN_DIV, y / TERRAIN_DIV) for x, y in region["polygon"]], fill=255)
        water_mask |= np.asarray(wmask.filter(ImageFilter.MaxFilter(5))) > 64

    draw = ImageDraw.Draw(image)
    nodes = {node["id"]: node for node in data["nodes"]}
    roads = [(road["kind"], _sample(_curve(_points(road, nodes)))) for road in data["roads"]]
    moving = {"actor", "vehicle", "hostile", "train", "unconfirmed_pin"}
    clearance = [line for _, line in roads] + [
        np.array([node["position"]])
        for node in nodes.values() if node.get("kind") not in moving
    ]
    clearance = np.concatenate(clearance) if clearance else np.empty((0, 2))
    config = data["style"]

    # Layer 3: track roads (rounded caps).
    for kind, road in roads:
        if kind != "track":
            continue
        rstyle = {**DEFAULT_ROADS["track"], **config.get("roads", {}).get("track", {})}
        w = rstyle["width"]
        if rstyle.get("casing"):
            _lines_rounded(draw, road, rstyle["casing"], w + 7)
        _lines_rounded(draw, road, rstyle["fill"], w)

    # Layer 4: paved roads (rounded caps + junction aprons).
    paved_roads = [(k, r) for k, r in roads if k == "paved"]
    for _, road in paved_roads:
        rstyle = {**DEFAULT_ROADS["paved"], **config.get("roads", {}).get("paved", {})}
        _lines_rounded(draw, road, rstyle["casing"], rstyle["width"] + 9)
    for jx, jy in _find_road_junctions(paved_roads):
        rstyle = {**DEFAULT_ROADS["paved"], **config.get("roads", {}).get("paved", {})}
        jr = rstyle["width"] * 0.85 + 5
        draw.ellipse((jx - jr, jy - jr, jx + jr, jy + jr), fill=rstyle["casing"])
    for _, road in paved_roads:
        rstyle = {**DEFAULT_ROADS["paved"], **config.get("roads", {}).get("paved", {})}
        _lines_rounded(draw, road, rstyle["fill"], rstyle["width"])
    for jx, jy in _find_road_junctions(paved_roads):
        rstyle = {**DEFAULT_ROADS["paved"], **config.get("roads", {}).get("paved", {})}
        jr = rstyle["width"] * 0.85
        draw.ellipse((jx - jr, jy - jr, jx + jr, jy + jr), fill=rstyle["fill"])
    for _, road in paved_roads:
        rstyle = {**DEFAULT_ROADS["paved"], **config.get("roads", {}).get("paved", {})}
        if rstyle.get("stripe"):
            _lines_rounded(draw, road, rstyle["stripe"], 3, 2)

    # Layer 5: rail roads.
    for kind, road in roads:
        if kind != "rail":
            continue
        rstyle = {**DEFAULT_ROADS["rail"], **config.get("roads", {}).get("rail", {})}
        if rstyle.get("casing"):
            _lines_rounded(draw, road, rstyle["casing"], rstyle["width"] + 6)
        _lines_rounded(draw, road, rstyle["fill"], rstyle["width"], max(1, rstyle["dash"] // 8))

    # Layer 6: directional tree canopies with sun/moon-azimuth contact shadows.
    tree = config.get("tree_colors", ["#172C22", "#294B30", "#527049"])
    shadow_layer = Image.new("RGBA", WORLD, (0, 0, 0, 0))
    sh_draw = ImageDraw.Draw(shadow_layer)
    tree_specs = []
    for _ in range(config.get("scatter_count", 190)):
        cx, cy = (props.randrange(n) for n in WORLD)
        for _ in range(props.randint(3, 8)):
            x = round(props.gauss(cx, 31) / 4) * 4
            y = round(props.gauss(cy, 24) / 4) * 4
            if not (24 <= x < WORLD[0] - 24 and 28 <= y < WORLD[1] - 18):
                continue
            gx_i, gy_i = min(tw - 1, x // TERRAIN_DIV), min(th - 1, y // TERRAIN_DIV)
            if water_mask[gy_i, gx_i] or urban_mask[gy_i, gx_i]:
                continue
            if clearance.size and np.any(np.sum((clearance - (x, y)) ** 2, axis=1) < 62 ** 2):
                continue
            roll = props.random()
            if roll < 0.12:
                sh_draw.ellipse((x - 8, y - 3, x + 17, y + 10), fill=(12, 18, 16, 72))
                tree_specs.append(("rock", x, y, roll))
            else:
                rad = 14 if roll < 0.72 else 17
                sh_draw.ellipse((x - rad + 7, y - rad * 0.55 + 9,
                                 x + rad + 11, y + rad * 0.72 + 11), fill=(10, 16, 14, 78))
                tree_specs.append(("tree", x, y, rad))

    image = Image.alpha_composite(image.convert("RGBA"), shadow_layer).convert("RGB")
    draw = ImageDraw.Draw(image)
    for kind_p, x, y, val in tree_specs:
        if kind_p == "rock":
            draw.polygon(((x - 11, y), (x - 5, y - 8), (x + 6, y - 9), (x + 13, y), (x + 7, y + 6)),
                         fill="#62675B", outline="#303F35")
        else:
            r = val
            draw.rectangle((x - 2, y - 2, x + 2, y + 8), fill="#523E2A")
            draw.ellipse((x - r, y - r - 4, x + r, y + r - 6), fill=tree[0])
            draw.ellipse((x - r + 2, y - r - 6, x + r - 3, y + r - 10), fill=tree[1])
            draw.ellipse((x - r + 3, y - r - 6, x + r * 0.35, y - 2), fill=tree[2])

    water_boxes = [
        (min(pt[0] for pt in reg["polygon"]), min(pt[1] for pt in reg["polygon"]),
         max(pt[0] for pt in reg["polygon"]), max(pt[1] for pt in reg["polygon"]))
        for reg in water_regions if len(reg["polygon"]) >= 3
    ]
    return image, tuple(water_boxes)


@lru_cache(maxsize=8)
def _cloud_shadow_tile(seed):
    rng = np.random.default_rng(seed + 101)
    small = rng.random((18, 32)).astype(np.float32)
    mask = Image.fromarray(np.uint8(np.clip((small - 0.35) * 140, 0, 120)))
    return mask.resize(SIZE, ART)


@lru_cache(maxsize=8)
def _fog_layer(seed, layer_idx):
    rng = np.random.default_rng(seed + 200 + layer_idx * 17)
    w, h = 64, 36
    raw = rng.random((h, w)).astype(np.float32)
    wisp = Image.fromarray(np.uint8(np.clip((raw - 0.38) * 185, 0, 110))).resize(SIZE, ART)
    return wisp.filter(ImageFilter.GaussianBlur(8))


@lru_cache(maxsize=8)
def _rain_layer(seed, density):
    rng = random.Random(seed + 300 + density)
    layer = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for _ in range(density):
        x = rng.randrange(SIZE[0])
        y = rng.randrange(SIZE[1])
        length = rng.randint(14, 28)
        dx = -round(length * 0.28)
        alpha = rng.randint(60, 128)
        draw.line((x, y, x + dx, y + length), fill=(198, 224, 238, alpha), width=1)
    return layer


@lru_cache(maxsize=8)
def _snow_layer(seed):
    rng = random.Random(seed + 400)
    layer = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for _ in range(180):
        x = rng.randrange(SIZE[0])
        y = rng.randrange(SIZE[1])
        r = rng.choice((1, 1, 2))
        alpha = rng.randint(110, 210)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(238, 244, 252, alpha))
    return layer


@lru_cache(maxsize=1)
def _lantern_sprite():
    size = 156
    yy, xx = np.ogrid[-1:1:size * 1j, -1:1:size * 1j]
    dist = np.sqrt(xx * xx + yy * yy)
    alpha = np.uint8((np.clip(1.0 - dist, 0.0, 1.0) ** 2.2) * 145)
    rgba = np.zeros((size, size, 4), dtype=np.uint8)
    rgba[..., 0] = 255
    rgba[..., 1] = 196
    rgba[..., 2] = 104
    rgba[..., 3] = alpha
    return Image.fromarray(rgba, mode="RGBA")


def _env_params(env):
    if not env:
        return (1.0, 1.0, 1.0), (0.0, 0.0, 0.0), 1.0, 0.0, "clear"
    phase = env.get("time_phase")
    lighting = env.get("lighting")
    weather = env.get("weather") or "clear"
    gain, bias, sat, glow = _PHASE_GRADES.get(phase, _PHASE_GRADES["afternoon"])
    if lighting in _LIGHTING_MOD:
        lg, lb, ls, lglow = _LIGHTING_MOD[lighting]
        gain = tuple(0.45 * a + 0.55 * b for a, b in zip(gain, lg))
        bias = tuple(0.45 * a + 0.55 * b for a, b in zip(bias, lb))
        sat = 0.45 * sat + 0.55 * ls
        glow = max(glow, lglow)
    w_bright, w_sat = _WEATHER_MOD.get(weather, (1.0, 1.0))
    gain = tuple(c * w_bright for c in gain)
    sat *= w_sat
    return gain, bias, sat, glow, weather


def _build_grade_lut(gain, bias):
    lut = []
    for g, b in zip(gain, bias):
        lut.extend(int(max(0, min(255, round(v * g + b)))) for v in range(256))
    return lut


def _interp_minutes(m0, m1, t):
    if m0 is None:
        return m1
    if m1 is None:
        return m0
    delta = (m1 - m0) % 1440.0
    return (m0 + delta * t) % 1440.0


def _format_minutes(minutes):
    total = int(round(minutes)) % 1440
    hour24, minute = divmod(total, 60)
    suffix = "AM" if hour24 < 12 else "PM"
    hour12 = hour24 % 12 or 12
    return f"{hour12}:{minute:02d} {suffix}"


def _format_cartouche(env_start, env_end, t):
    if not env_start and not env_end:
        return None
    active = (env_end if (env_end and t >= 0.5) else env_start) or env_end
    parts = []
    if active.get("day_label"):
        parts.append(active["day_label"])
    if env_start and env_end and env_start.get("clock_minutes") is not None and env_end.get("clock_minutes") is not None:
        parts.append(_format_minutes(_interp_minutes(env_start["clock_minutes"], env_end["clock_minutes"], t)))
    elif active.get("time_label"):
        parts.append(active["time_label"])
    elif active.get("clock_minutes") is not None:
        parts.append(_format_minutes(active["clock_minutes"]))
    if active.get("weather"):
        parts.append(active["weather"].replace("_", " ").capitalize())
    elif active.get("lighting"):
        parts.append(active["lighting"].replace("_", " ").capitalize())
    if active.get("moon_phase") and (
        active.get("time_phase") in ("dusk", "night") or active.get("lighting") in ("dark", "very_dark")
    ):
        parts.append(active["moon_phase"].replace("_", " ").capitalize())
    if active.get("temperature") is not None:
        temp = active["temperature"]
        val = temp["value"]
        shown = f"{int(round(val))}" if abs(val - round(val)) < 0.05 else f"{val:.1f}"
        parts.append(f"{shown}°{temp['unit']}")
    return " · ".join(parts) if parts else None


def _symbol(draw, x, y, kind, theme, scale=1):
    art = theme.get("map_drawers", {}).get(kind)
    if not art:
        art = [
            {"shape": "ellipse", "xy": [-8, -8, 8, 8], "fill": "#EBD9A3", "outline": "#14231F"},
        ]
    for shape in art:
        coords = [round((x if i % 2 == 0 else y) + value * scale) for i, value in enumerate(shape["xy"])]
        options = {key: shape[key] for key in ("fill", "outline") if key in shape}
        require(shape["shape"] in {"ellipse", "rectangle", "polygon", "line"}, "unknown map sprite primitive")
        options["width"] = max(1, round(shape.get("width", 2) * scale))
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
            _lines_rounded(draw, path + normal * 4 * side, "#192726", 6)
            _lines_rounded(draw, path + normal * 4 * side, color, 3)
        return
    dash = 3 if mode == "retreat" else 0
    _lines_rounded(draw, path, "#172624", 8, dash)
    _lines_rounded(draw, path, color, 4, dash)
    if mode == "retreat" and len(path) > 3:
        tip = path[-1]
        back = path[-4] - tip
        back /= max(1e-9, np.linalg.norm(back))
        normal = back[::-1] * (-1, 1)
        draw.polygon([tuple(tip + back * -5), tuple(tip + back * 14 + normal * 8),
                      tuple(tip + back * 14 - normal * 8)], fill=color, outline="#182624")


def _apply_weather_overlay(image, weather, seed, frame, water_boxes, box, scale):
    if weather == "clear" and water_boxes:
        draw = ImageDraw.Draw(image)
        for idx, (wx0, wy0, wx1, wy1) in enumerate(water_boxes):
            sx0 = (wx0 - box[0]) * scale
            sy0 = (wy0 - box[1]) * scale
            sx1 = (wx1 - box[0]) * scale
            sy1 = (wy1 - box[1]) * scale
            if sx1 < 0 or sy1 < 0 or sx0 > SIZE[0] or sy0 > SIZE[1]:
                continue
            for g in range(5):
                phase = (frame * 0.14 + idx * 1.9 + g * 1.37) % (2 * math.pi)
                if math.sin(phase) < 0.25:
                    continue
                gx = sx0 + ((g * 0.21 + 0.12 + 0.03 * math.sin(frame * 0.05 + g)) % 0.8 + 0.1) * (sx1 - sx0)
                gy = sy0 + ((g * 0.33 + 0.18) % 0.72 + 0.14) * (sy1 - sy0)
                if 0 <= gx < SIZE[0] - 12 and 0 <= gy < SIZE[1] - 4:
                    draw.line((gx - 5, gy, gx + 5, gy), fill="#C9E8EE", width=1)
    elif weather in ("cloudy", "overcast"):
        tile = _cloud_shadow_tile(seed)
        shifted = ImageChops.offset(tile, (frame * 2) % SIZE[0], (frame // 2) % SIZE[1])
        dark = Image.new("RGB", SIZE, (16, 22, 26))
        strength = 0.32 if weather == "cloudy" else 0.50
        alpha_mask = shifted.point(lambda p: round(p * strength))
        image.paste(dark, (0, 0), alpha_mask)
    elif weather == "fog":
        mist = Image.new("RGB", SIZE, (206, 218, 218))
        for idx, speed in ((0, 1), (1, 3)):
            layer = _fog_layer(seed, idx)
            shifted = ImageChops.offset(layer, (frame * speed) % SIZE[0], (idx * 90) % SIZE[1])
            alpha_mask = shifted.point(lambda p: round(p * (0.48 if idx == 0 else 0.34)))
            image.paste(mist, (0, 0), alpha_mask)
    elif weather in ("drizzle", "rain", "storm"):
        density = {"drizzle": 140, "rain": 280, "storm": 460}[weather]
        rain = _rain_layer(seed, density)
        dx = (-frame * (3 if weather == "drizzle" else 6)) % SIZE[0]
        dy = (frame * (10 if weather == "drizzle" else 17)) % SIZE[1]
        shifted = ImageChops.offset(rain, dx, dy)
        image.paste(shifted, (0, 0), shifted)
        if water_boxes:
            draw = ImageDraw.Draw(image)
            for idx, (wx0, wy0, wx1, wy1) in enumerate(water_boxes):
                sx0, sy0 = (wx0 - box[0]) * scale, (wy0 - box[1]) * scale
                sx1, sy1 = (wx1 - box[0]) * scale, (wy1 - box[1]) * scale
                if sx1 < 0 or sy1 < 0 or sx0 > SIZE[0] or sy0 > SIZE[1]:
                    continue
                for r_i in range(3):
                    age = (frame + idx * 7 + r_i * 11) % 24
                    rad = 3 + age * 0.8
                    rx = sx0 + (0.25 + 0.25 * r_i) * (sx1 - sx0)
                    ry = sy0 + (0.30 + 0.2 * ((idx + r_i) % 3)) * (sy1 - sy0)
                    if 0 <= rx < SIZE[0] and 0 <= ry < SIZE[1]:
                        draw.ellipse((rx - rad, ry - rad * 0.6, rx + rad, ry + rad * 0.6),
                                     outline="#9ECBD6", width=1)
        if weather == "storm" and (frame % 97) in (0, 1):
            image.paste(Image.blend(image, Image.new("RGB", SIZE, "#C8D8E8"), 0.14))
    elif weather == "snow":
        snow = _snow_layer(seed)
        dx = round(math.sin(frame / 28.0) * 26) + frame
        dy = frame * 3
        shifted = ImageChops.offset(snow, dx % SIZE[0], dy % SIZE[1])
        image.paste(shifted, (0, 0), shifted)


def _apply_lantern_glow(image, node_positions, frame, glow_strength):
    if glow_strength <= 0.05 or not node_positions:
        return
    sprite = _lantern_sprite()
    half = sprite.width // 2
    for idx, (sx, sy) in enumerate(node_positions):
        flicker = 0.82 + 0.18 * math.sin(frame * 0.43 + idx * 1.7)
        strength = min(1.0, glow_strength * flicker)
        px0, py0 = round(sx - half), round(sy - half)
        x0, y0 = max(0, px0), max(0, py0)
        x1, y1 = min(SIZE[0], px0 + sprite.width), min(SIZE[1], py0 + sprite.height)
        if x0 >= x1 or y0 >= y1:
            continue
        sub = sprite.crop((x0 - px0, y0 - py0, x1 - px0, y1 - py0))
        if strength < 0.99:
            r, g, b, a = sub.split()
            a = a.point(lambda p: round(p * strength))
            sub = Image.merge("RGBA", (r, g, b, a))
        region = image.crop((x0, y0, x1, y1)).convert("RGBA")
        image.paste(Image.alpha_composite(region, sub).convert("RGB"), (x0, y0))


def _draw_compass_rose(image, layout, theme):
    cx, cy, r = 1164, 92, 30
    draw = ImageDraw.Draw(image)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill="#1D2C29", outline="#B5BE9F", width=2)
    # 4-point compass star (N highlighted in warm gold).
    draw.polygon(((cx, cy - r + 5), (cx + 6, cy), (cx, cy - 5), (cx - 6, cy)), fill="#F6E8BD")
    draw.polygon(((cx, cy + r - 5), (cx + 6, cy), (cx, cy + 5), (cx - 6, cy)), fill="#7D8C7B")
    draw.polygon(((cx + r - 5, cy), (cx, cy - 6), (cx + 5, cy), (cx, cy + 6)), fill="#A8B294")
    draw.polygon(((cx - r + 5, cy), (cx, cy - 6), (cx - 5, cy), (cx, cy + 6)), fill="#A8B294")
    draw.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill="#1D2C29", outline="#F6E8BD", width=1)
    # Cardinal labels using ladder-valid 18px glyphs tucked cleanly inside TITLE_SAFE.
    mono = theme.get("fonts", {}).get("mono")
    label(image, layout, "N", (cx - 5, cy - r - 22), 18, "#F6E8BD", font_path=mono, stroke=1, role="map_label")
    label(image, layout, "S", (cx - 5, cy + r - 1), 18, "#CBD4BE", font_path=mono, stroke=1, role="map_label")
    label(image, layout, "W", (cx - r - 15, cy - 11), 18, "#CBD4BE", font_path=mono, stroke=1, role="map_label")
    label(image, layout, "E", (cx + r + 3, cy - 11), 18, "#CBD4BE", font_path=mono, stroke=1, role="map_label")
    return (cx - r - 18, cy - r - 24, cx + r + 18, cy + r + 22)


def _draw_scale_bar(image, layout, scale, theme):
    # Base calibration: 1 world pixel ~ 0.5 m; snap bar to a clean metric step.
    px_per_m = max(0.05, scale / 0.5)
    target_px = 110.0
    meters = target_px / px_per_m
    step = min((50, 100, 200, 250, 500, 1000), key=lambda m: abs(m - meters))
    bar_w = max(56, min(150, round(step * px_per_m)))
    x1 = TITLE_SAFE[2] - 10
    x0 = x1 - bar_w
    y_bar = 576
    elevated_panel(image, (x0 - 12, y_bar - 28, x1 + 10, y_bar + 12),
                   fill=(18, 28, 30, 224), outline=(170, 182, 152, 180),
                   outline_width=1, radius=6, shadow_offset=(0, 3), shadow_blur=6, shadow_alpha=100)
    draw = ImageDraw.Draw(image)
    mid = (x0 + x1) // 2
    draw.rectangle((x0, y_bar - 2, mid, y_bar + 4), fill="#EAE4D3", outline="#192320")
    draw.rectangle((mid, y_bar - 2, x1, y_bar + 4), fill="#33433E", outline="#EAE4D3")
    mono = theme.get("fonts", {}).get("mono")
    txt = f"{step} m" if step < 1000 else f"{step // 1000} km"
    tw = math.ceil(draw.textlength(txt, font=font(18, mono)))
    label(image, layout, txt, (x0 + (bar_w - tw) // 2, y_bar - 25), 18, "#EAE4D3",
          font_path=mono, role="map_label")
    return (x0 - 14, y_bar - 30, x1 + 12, y_bar + 14)


def render_terrain_map(shot, frame, theme):
    p = shot["payload"]
    spec = p["map_spec"]
    seed = spec.get("seed", 17)
    nodes = {row["id"]: row for row in spec.get("nodes", [])}
    style = theme.get("map_style", {})
    base, water_boxes = _base(json.dumps({
        "seed": seed, "biomes": theme.get("map_biomes", {}),
        "regions": spec.get("regions", []), "style": style,
        "nodes": list(nodes.values()), "roads": spec.get("roads", []),
    }, sort_keys=True))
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
        progress = _ease((frame - start) / max(1, end - start - 1))
        path = _sample(_route(json.dumps(_points(segment, nodes))), progress)
        journeys.append((path, segment.get("mode", "foot")))
        for entity_id in filter(None, (segment.get("entity_id"), segment.get("vehicle_id"))):
            pawns[entity_id] = path[-1]
        if segment.get("follow", True):
            weight = _ease((frame - start) / (.65 * FPS))
            if tracked is None:
                tracked = (*path[-1], weight)
            else:
                tx, ty, w = tracked
                px, py = path[-1]
                tracked = (tx + (px - tx) * weight, ty + (py - ty) * weight, w + (1 - w) * weight)
    box, scale = _camera(spec, tracked, segments=p.get("segments", []), shot=shot, frame=frame)
    image = base.resize(SIZE, ART, box=box)

    env_start = spec.get("environment")
    env_end = spec.get("environment_end")
    dur = max(1, shot["end_frame"] - shot["start_frame"] - 1)
    env_t = _ease((frame - shot["start_frame"]) / dur)
    glow_strength = 0.0
    if env_start or env_end:
        g0, b0, _s0, gl0, w0 = _env_params(env_start or env_end)
        g1, b1, _s1, gl1, w1 = _env_params(env_end or env_start)
        gain = tuple(a + (b - a) * env_t for a, b in zip(g0, g1))
        bias = tuple(a + (b - a) * env_t for a, b in zip(b0, b1))
        glow_strength = gl0 + (gl1 - gl0) * env_t
        active_weather = w1 if env_t >= 0.5 else w0
        image = image.point(_build_grade_lut(gain, bias))
        _apply_weather_overlay(image, active_weather, seed, frame, water_boxes, box, scale)

    def project(points):
        return (np.asarray(points) - np.array(box[:2])) * scale

    if glow_strength > 0.05:
        hearth_pts = []
        for nid, nd in nodes.items():
            if nd.get("kind") in ("shelter", "house"):
                disc = threats.get(nid, nd.get("discovery_frame", shot["start_frame"]))
                if frame >= disc:
                    sx, sy = project(pawns.get(nid, nd["position"]))
                    if -80 <= sx <= SIZE[0] + 80 and -80 <= sy <= SIZE[1] + 80:
                        hearth_pts.append((float(sx), float(sy)))
        _apply_lantern_glow(image, hearth_pts, frame, glow_strength)

    draw = ImageDraw.Draw(image)
    layout = [{"rect": [0, 0, *SIZE], "role": "terrain_map"}]
    colors = {**ROUTE_COLORS, **style.get("route_colors", {})}
    for path, mode in journeys:
        _journey(draw, project(path), mode, colors)

    compass_rect = _draw_compass_rose(image, layout, theme)
    scale_rect = _draw_scale_bar(image, layout, scale, theme)
    cartouche_rect = None
    cartouche_text = _format_cartouche(env_start, env_end, env_t)
    if cartouche_text:
        mono = theme.get("fonts", {}).get("mono")
        ctw = math.ceil(ImageDraw.Draw(image).textlength(cartouche_text, font=font(18, mono)))
        cx0, cy0 = TITLE_SAFE[0] + 4, TITLE_SAFE[1] + 6
        cx1, cy1 = min(compass_rect[0] - 16, cx0 + ctw + 28), cy0 + 34
        elevated_panel(image, (cx0, cy0, cx1, cy1),
                       fill=(16, 25, 29, 232), outline=(212, 192, 144, 210),
                       outline_width=1, radius=8, shadow_offset=(0, 3), shadow_blur=6, shadow_alpha=120)
        label(image, layout, cartouche_text, (cx0 + 14, cy0 + 6), 18, "#F2ECE0",
              font_path=mono, role="map_label")
        cartouche_rect = (cx0, cy0, cx1, cy1)

    draw = ImageDraw.Draw(image)
    occupied = [compass_rect, scale_rect, (64, 535, 1216, 684)]
    if cartouche_rect is not None:
        occupied.append(cartouche_rect)

    markers = []
    for node_id, node in nodes.items():
        discovery = threats.get(node_id, node.get("discovery_frame", shot["start_frame"]))
        kind = node.get("kind", "junction")
        if frame < discovery or (kind == "hostile" and node_id not in threats and "discovery_frame" not in node):
            continue
        x, y = project(pawns.get(node_id, node["position"]))
        if not -60 <= x <= SIZE[0] + 60 or not -60 <= y <= SIZE[1] + 60:
            continue
        if kind == "actor" and any(
            np.linalg.norm(pawns.get(e, n["position"]) - np.asarray(pawns.get(node_id, node["position"]))) < 22
            for e, n in nodes.items() if n.get("kind") in {"vehicle", "train"}
        ):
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
            radius = 18 + 9 * (.5 + .5 * math.sin((frame - discovery) / 5))
            ring_color = "#F29D88" if kind == "hostile" else "#F2BD76"
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), outline=ring_color, width=3)
        _symbol(draw, x, y, kind, theme, max(.65, scale) * pop_scale)
        if kind == "unconfirmed_pin" and TITLE_SAFE[0] + 10 < x < TITLE_SAFE[2] - 14 and TITLE_SAFE[1] + 10 < y < TITLE_SAFE[3] - 20:
            if x + 9 <= compass_rect[0] or x - 6 >= compass_rect[2] or y - 12 >= compass_rect[3] or y + 14 <= compass_rect[1]:
                label(image, layout, "?", (x - 5, y - 11), 18, role="map_label")
        markers.append((x, y, node.get("label"), kind))

    occupied.extend((x - 26, y - 19, x + 26, y + 19) for x, y, _, _ in markers)
    face = theme.get("fonts", {}).get("body")
    for x, y, name, kind in markers:
        if not name:
            continue
        size = 22 if kind in {"settlement", "station"} else 18
        tw = math.ceil(draw.textlength(name, font=font(size, face)))
        for dx, dy in ((30, -14), (-tw - 34, -14), (-tw / 2, -45), (-tw / 2, 24),
                       (34, -47), (34, 22), (-tw - 34, 22), (-tw - 34, -47)):
            a, b = x + dx, y + dy
            rect = (a - 3, b - 3, a + tw + 4, b + size + 8)
            if (TITLE_SAFE[0] <= rect[0] and TITLE_SAFE[1] <= rect[1] and rect[2] <= TITLE_SAFE[2]
                    and rect[3] <= TITLE_SAFE[3] and all(rect[0] >= r or rect[2] <= l or rect[1] >= bot
                                                         or rect[3] <= t for l, t, r, bot in occupied)):
                label(image, layout, name, (a, b), size, font_path=face, stroke=2, role="map_label")
                occupied.append(rect)
                break
    return image, layout
