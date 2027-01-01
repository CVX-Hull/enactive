"""CDDA's declarative cinematic palette, sprites, icon atlas, and HUD regions."""

import copy
import re
from pathlib import Path

_FONTS = Path("/System/Library/Fonts/Supplemental")


def _face(path):
    return str(path) if path.is_file() else None


_ATLAS_KEYS = (
    "plank", "pocket_knife", "wooden_club", "ankle_socks",
    "thread_spool", "wooden_needle", "cotton_sheets", "bandana",
    "plant_cordage", "arm_guards", "chef_knife", "long_stick",
    "knife_spear", "water_jug", "purification_tablets",
)
_ICONS = {}
for index, key in enumerate(_ATLAS_KEYS):
    x, y = index % 4 * 256, index // 4 * 256
    _ICONS[key] = {"bbox": [x, y, x + 256, y + 256]}
_ICONS["purification_tablets"]["tint"] = "desaturate_warm"
_ICONS["electric_lighter"] = {
    "bbox": [768, 768, 1024, 1024],
    "mask_poly": [(95, 65), (127, 68), (128, 103), (86, 164), (45, 159), (45, 131)],
}
_ICONS["tools"] = {
    "bbox": [768, 768, 1024, 1024],
    "mask_poly": [(136, 86), (168, 80), (168, 53), (197, 53), (210, 204),
                  (89, 205), (89, 152), (111, 130)],
}
_egg_pixels = []
for left, top in ((0, 5), (6, 2), (12, 6)):
    for row, inset in enumerate((2, 1, 1, 0, 0, 0, 0, 1, 2)):
        _egg_pixels.append(((left + inset, top + row, left + 5 - inset, top + row),
                            "#D6BF90" if row < 6 else "#B49870"))
    _egg_pixels.append(((left + 2, top + 2, left + 3, top + 4), "#F3E6C3"))
_ICONS["eggs"] = {"procedural": {"size": [18, 15], "rectangles": _egg_pixels}}
_ICONS["coffee_pot"] = {"procedural": {"size": [18, 18], "rectangles": [
    ((6, 2, 11, 4), "#2A3033"),
    ((5, 4, 12, 5), "#5B6B73"),
    ((3, 6, 5, 8), "#7A8991"),
    ((5, 5, 13, 15), "#8FA0A8"),
    ((6, 6, 12, 14), "#4A2E1B"),
    ((6, 6, 8, 12), "#C4CED4"),
    ((13, 6, 16, 13), "#2A3033"),
    ((13, 7, 15, 12), "#181C1E"),
    ((4, 15, 14, 16), "#2A3033"),
]}}
_ICONS["wood_axe"] = {"procedural": {"size": [18, 18], "rectangles": [
    ((3, 14, 5, 16), "#7D522D"),
    ((4, 12, 7, 15), "#9C6B3F"),
    ((6, 10, 9, 13), "#9C6B3F"),
    ((8, 8, 11, 11), "#9C6B3F"),
    ((10, 6, 13, 9), "#7D522D"),
    ((12, 4, 14, 6), "#7D522D"),
    ((7, 2, 13, 6), "#9AA6AD"),
    ((6, 3, 9, 8), "#9AA6AD"),
    ((5, 4, 7, 9), "#D6E0E6"),
    ((11, 2, 14, 4), "#6F7B82"),
]}}
_ICONS["curtain_string"] = {"procedural": {"size": [18, 18], "rectangles": [
    ((5, 2, 12, 4), "#D8C8A6"),
    ((3, 4, 6, 11), "#D8C8A6"),
    ((11, 4, 14, 11), "#A89572"),
    ((5, 10, 12, 12), "#EFE4C9"),
    ((6, 5, 11, 7), "#A89572"),
    ((5, 7, 7, 10), "#D8C8A6"),
    ((10, 7, 12, 10), "#D8C8A6"),
    ((6, 12, 8, 16), "#D8C8A6"),
    ((10, 12, 12, 17), "#A89572"),
    ((7, 15, 8, 17), "#EFE4C9"),
]}}
_ICONS["fishing_rod"] = {"procedural": {"size": [18, 18], "rectangles": [
    ((2, 15, 4, 17), "#6E4C2B"),
    ((3, 13, 6, 16), "#8A6238"),
    ((5, 11, 8, 14), "#8A6238"),
    ((7, 9, 10, 11), "#B38854"),
    ((9, 7, 12, 9), "#B38854"),
    ((11, 5, 14, 7), "#C9A16B"),
    ((13, 3, 15, 5), "#C9A16B"),
    ((5, 13, 7, 15), "#98A4AA"),
    ((15, 4, 15, 12), "#DCE8EC"),
    ((14, 12, 16, 13), "#D64F45"),
    ((14, 14, 16, 15), "#F2ECE0"),
]}}
_ICONS["yellow_perch"] = {"procedural": {"size": [18, 18], "rectangles": [
    ((1, 7, 3, 11), "#B88B32"),
    ((3, 8, 5, 10), "#B88B32"),
    ((5, 6, 14, 12), "#E0BA52"),
    ((6, 5, 13, 6), "#B88B32"),
    ((7, 12, 12, 13), "#D96B38"),
    ((7, 6, 8, 10), "#465032"),
    ((10, 6, 11, 10), "#465032"),
    ((13, 7, 14, 10), "#465032"),
    ((14, 7, 16, 11), "#E0BA52"),
    ((14, 8, 15, 9), "#1D241E"),
    ((15, 8, 15, 8), "#F4F0D8"),
    ((6, 10, 8, 11), "#F2DE8E"),
]}}
_ICONS["fireplace"] = {"procedural": {"size": [18, 18], "rectangles": [
    ((2, 3, 15, 5), "#909692"),
    ((1, 5, 16, 16), "#6E7370"),
    ((3, 7, 14, 15), "#231C18"),
    ((4, 13, 13, 15), "#6B442A"),
    ((5, 12, 12, 13), "#8A5936"),
    ((6, 9, 11, 13), "#E87832"),
    ((7, 7, 10, 11), "#E87832"),
    ((8, 9, 9, 12), "#F6C85A"),
    ((2, 15, 15, 16), "#4E5451"),
]}}


def _shape(kind, xy, fill, outline=None, width=2):
    shape = {"shape": kind, "xy": xy, "fill": fill, "width": width}
    if outline:
        shape["outline"] = outline
    return shape


_INK = "#202924"
_HOUSE = [
    _shape("rectangle", [-23, -4, 23, 26], "#9E724E", _INK),
    _shape("polygon", [-29, -4, 0, -27, 29, -4, 0, 4], "#634537", _INK),
    _shape("rectangle", [-5, 9, 5, 25], "#4B392B"),
    _shape("rectangle", [10, 7, 17, 14], "#D4B896"),
]
_VEHICLE = [
    _shape("rectangle", [-24, -13, 23, 13], "#9DAEB0", _INK, 3),
    _shape("polygon", [-13, -9, 11, -9, 17, 0, 11, 9, -13, 9], "#45595F", _INK),
    *[_shape("rectangle", [x, y, x + 8, y + 5], _INK) for x in (-18, 10) for y in (-16, 11)],
]
_WATER_POI = [
    _shape("ellipse", [-26, -15, 26, 16], "#2E5B6B", _INK, 2),
    _shape("ellipse", [-19, -9, 19, 10], "#3F7889"),
    _shape("line", [-12, -2, -2, -2], "#A6D6DE", width=2),
    _shape("line", [2, 3, 13, 3], "#A6D6DE", width=2),
    _shape("rectangle", [-6, -21, 6, -5], "#8C6948", _INK, 2),
    _shape("line", [-3, -19, -3, -7], "#543E29", width=1),
    _shape("line", [3, -19, 3, -7], "#543E29", width=1),
]
_DRAWERS = {
    "house": _HOUSE,
    "water_poi": _WATER_POI,
    "lake": _WATER_POI,
    "shelter": [
        _shape("rectangle", [-29, -26, 29, 24], "#939E9B", _INK, 3),
        _shape("rectangle", [-20, -18, 20, 16], "#737F7E", "#B5C0BB"),
        _shape("rectangle", [-9, 16, 9, 30], "#C5CDCA", _INK),
    ],
    "barricade": [
        *[_shape("line", [x, 13, x + 7, -8], _INK, width=4) for x in (-25, -3, 12, 34)],
        *[_shape("rectangle", [x, -9, x + 29, 5], "#D5E4EC", _INK) for x in (-27, 9)],
        *[_shape("polygon", [x, 4, x + 5, 4, x + 11, -8, x + 6, -8], "#4A78B8") for x in (-24, -13, 12, 23)],
    ],
    "settlement": [
        _shape("rectangle", [-72, -36, 72, 47], "#554B3F", _INK),
        _shape("line", [-68, 7, 68, 7], "#A89F89", width=8),
        *[_shape("rectangle", [x - 13, y - 10, x + 13, y + 10], color, _INK)
          for x, color in zip((-47, 0, 47), ("#A18062", "#A6ADAB", "#815F50")) for y in (-17, 29)],
    ],
    "vehicle": _VEHICLE,
    "actor": [
        _shape("polygon", [-13, 14, -10, -4, 0, -9, 11, -3, 14, 14, 0, 21], "#F1CB68", _INK, 3),
        _shape("ellipse", [-8, -15, 8, 1], "#FFF0BE", _INK),
    ],
    "hostile": [
        _shape("polygon", [0, -15, 14, 12, -14, 12], "#F29883", _INK, 3),
        _shape("line", [0, -6, 0, 4], _INK, width=3),
    ],
    "unconfirmed_pin": [_shape("ellipse", [-13, -13, 13, 13], "#AB7443", _INK, 3)],
    "station": [_shape("rectangle", [-30, -14, 30, 14], "#BBC5C2", _INK, 3)],
    "junction": [_shape("polygon", [0, -10, 10, 0, 0, 10, -10, 0], "#ECD5A0", _INK)],
    "train": [
        _shape("rectangle", [-39, -11, 23, 11], "#99AEAB", _INK, 3),
        _shape("rectangle", [21, -11, 39, 11], "#435C63", _INK, 3),
        *[_shape("rectangle", [x, -6, x + 9, 3], "#D8E8DC") for x in (-32, -16, 0)],
    ],
}

CDDA_THEME_PACK_V2 = {
    "schema": "theme_pack/2",
    "nocturne": {"ink": "#EAE4D3", "accent": "#F2BD76", "dip": "#131B24"},
    "daylight": {"ink": "#FBEDCF", "accent": "#E5BC74", "dip": "#28251D"},
    "fonts": {
        "display": _face(_FONTS / "Georgia Bold.ttf"),
        "body": _face(_FONTS / "Georgia.ttf"),
        "sans": _face(_FONTS / "Arial.ttf"),
        "mono": _face(_FONTS.parent / "Menlo.ttc"),
    },
    "map_biomes": {
        "grass": "#3B4B30", "earth": "#5C4935", "forest": "#263F2B",
        "water": "#354F5A", "urban": "#575752",
    },
    "map_style": {
        "scatter_count": 190,
        "tree_colors": ["#1D311E", "#2A4426", "#4C6740"],
        "roads": {"paved": {"width": 24, "fill": "#77776B", "casing": "#242C2B", "stripe": "#DAC177"}},
    },
    "map_drawers": _DRAWERS,
    "icon_atlas": {"atlas_path": None, "icons": _ICONS},
    "card_materials": {
        "written_plan": ("#EADBBA", "#292821", "#AB743D"),
        "field_guide": ("#E3D4B0", "#2A3027", "#D4A65A"),
        "contestant_report": ("#423441", "#FAEBDD", "#E99289"),
        "recorded_play": ("#192E2B", "#ECF4E8", "#82B99F"),
    },
}


def cdda_theme_pack(*, atlas_path: str | Path | None = None) -> dict:
    """Return a fresh copy of the CDDA theme pack with an optional local icon atlas path."""
    theme = copy.deepcopy(CDDA_THEME_PACK_V2)
    if atlas_path is not None:
        theme["icon_atlas"]["atlas_path"] = str(Path(atlas_path).resolve())
    return theme


def hud_regions(width, height, *, sidebar_width=320, map_viewport=608):
    """Return source-pixel boxes (left, top, right, bottom) for the selected layout."""
    if not 0 < sidebar_width < width or min(height, width - sidebar_width, map_viewport) <= 0:
        raise ValueError("invalid HUD dimensions")
    sidebar = width - sidebar_width
    split = round(height * .63)
    view_width, view_height = min(sidebar, map_viewport), min(height, map_viewport + 32)
    x, y = (sidebar - view_width) // 2, (height - view_height) // 2
    pane_split = width // 2
    return {
        "message_log": (sidebar, split, width, height),
        "look_status": (sidebar, 0, width, split),
        "advanced_inventory_left": (0, 0, pane_split, height),
        "advanced_inventory_right": (pane_split, 0, width, height),
        "map_viewport": (x, y, x + view_width, y + view_height),
    }


_CDDA_WEATHER_MAP = {
    "clear": "clear",
    "sunny": "clear",
    "cloudy": "cloudy",
    "overcast": "overcast",
    "fog": "fog",
    "foggy": "fog",
    "mist": "fog",
    "drizzle": "drizzle",
    "light drizzle": "drizzle",
    "rain": "rain",
    "raining": "rain",
    "light rain": "rain",
    "heavy rain": "rain",
    "thunderstorm": "storm",
    "lightning storm": "storm",
    "acid storm": "storm",
    "storm": "storm",
    "squall": "storm",
    "snow": "snow",
    "flurries": "snow",
    "snowstorm": "snow",
    "blizzard": "snow",
}
_CDDA_LIGHTING_MAP = {
    "bright": "bright",
    "very bright": "bright",
    "normal": "dim",
    "shaded": "dim",
    "dim": "dim",
    "cloudy": "dim",
    "dark": "dark",
    "very dark": "very_dark",
    "pitch dark": "very_dark",
}
_CDDA_MOON_MAP = {
    "new moon": "new",
    "waxing crescent": "waxing_crescent",
    "first quarter": "first_quarter",
    "half moon": "first_quarter",
    "waxing gibbous": "waxing_gibbous",
    "full moon": "full",
    "waning gibbous": "waning_gibbous",
    "last quarter": "last_quarter",
    "waning crescent": "waning_crescent",
}
_CDDA_WIND_MAP = {
    "calm": "calm",
    "light air": "breeze",
    "light breeze": "breeze",
    "gentle breeze": "breeze",
    "moderate breeze": "windy",
    "fresh breeze": "windy",
    "strong breeze": "windy",
    "near gale": "gale",
    "gale": "gale",
    "strong gale": "gale",
    "storm": "gale",
    "hurricane": "gale",
}
_TEMP_RE = re.compile(r"^(-?\d+(?:\.\d+)?)\s*([CF])$", re.IGNORECASE)


def _time_phase_from_minutes(clock_minutes, lighting_enum):
    if clock_minutes is not None:
        m = float(clock_minutes) % 1440.0
        if 300 <= m < 420:
            return "dawn"
        if 420 <= m < 720:
            return "morning"
        if 720 <= m < 1020:
            return "afternoon"
        if 1020 <= m < 1200:
            return "dusk"
        return "night"
    if lighting_enum in ("dark", "very_dark"):
        return "night"
    if lighting_enum == "dim":
        return "dusk"
    if lighting_enum == "bright":
        return "afternoon"
    return None


def cdda_weather_to_environment(raw_obs: dict, *, source_receipt_ref: str) -> dict:
    """Convert raw CDDA sidebar environment observations into neutral map_spec.environment.

    Never fabricates missing temperature values (`-` or `None` maps to `None`).
    """
    if not isinstance(source_receipt_ref, str) or not source_receipt_ref.strip():
        raise ValueError("source_receipt_ref must be a non-empty string")
    if not isinstance(raw_obs, dict):
        raise ValueError("raw_obs must be a dict")
    weather_raw = str(raw_obs.get("weather") or "").strip().lower()
    lighting_raw = str(raw_obs.get("lighting") or "").strip().lower()
    moon_raw = str(raw_obs.get("moon") or "").strip().lower()
    wind_raw = str(raw_obs.get("wind") or "").strip().lower()
    weather = _CDDA_WEATHER_MAP.get(weather_raw)
    if weather_raw and weather is None:
        raise ValueError(f"unsupported CDDA weather string: {raw_obs.get('weather')!r}")
    lighting = _CDDA_LIGHTING_MAP.get(lighting_raw)
    if lighting_raw and lighting is None:
        raise ValueError(f"unsupported CDDA lighting string: {raw_obs.get('lighting')!r}")
    moon = _CDDA_MOON_MAP.get(moon_raw)
    if moon_raw and moon is None:
        raise ValueError(f"unsupported CDDA moon string: {raw_obs.get('moon')!r}")
    wind = _CDDA_WIND_MAP.get(wind_raw)
    if wind_raw and wind is None:
        raise ValueError(f"unsupported CDDA wind string: {raw_obs.get('wind')!r}")
    clock_minutes = raw_obs.get("clock_minutes")
    if clock_minutes is None and raw_obs.get("game_time_s") is not None:
        clock_minutes = (int(raw_obs["game_time_s"]) % 86400) // 60
    raw_temp = raw_obs.get("temperature")
    temperature = None
    if isinstance(raw_temp, dict) and raw_temp.get("value") is not None:
        unit = str(raw_temp.get("unit", "")).upper()
        if unit not in ("C", "F"):
            raise ValueError(f"invalid temperature unit: {unit!r}")
        temperature = {"value": float(raw_temp["value"]), "unit": unit}
    elif isinstance(raw_temp, str):
        stripped = raw_temp.strip()
        if stripped not in ("", "-", "--"):
            match = _TEMP_RE.match(stripped)
            if not match:
                raise ValueError(f"unrecognized temperature string: {raw_temp!r}")
            temperature = {"value": float(match[1]), "unit": match[2].upper()}
    day_label = None
    if raw_obs.get("day_number") is not None:
        day_label = f"Day {int(raw_obs['day_number'])}"
    elif raw_obs.get("date_text"):
        m_day = re.search(r"day\s+(\d+)", str(raw_obs["date_text"]), re.IGNORECASE)
        day_label = f"Day {int(m_day[1])}" if m_day else str(raw_obs["date_text"]).strip()
    time_label = None
    if raw_obs.get("time_text"):
        t_clean = str(raw_obs["time_text"]).strip()
        m_t = re.match(r"^(\d{1,2}:\d\d):\d\d\s*(AM|PM)$", t_clean, re.IGNORECASE)
        time_label = f"{m_t[1]} {m_t[2].upper()}" if m_t else t_clean
    env = {
        "time_phase": _time_phase_from_minutes(clock_minutes, lighting),
        "lighting": lighting,
        "weather": weather,
        "wind_level": wind,
        "moon_phase": moon,
        "clock_minutes": int(clock_minutes) if clock_minutes is not None else None,
        "day_label": day_label,
        "time_label": time_label,
        "place_label": str(raw_obs["place"]).strip() if raw_obs.get("place") else None,
        "temperature": temperature,
        "source_receipt_ref": source_receipt_ref,
    }
    return env
