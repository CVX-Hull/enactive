"""CDDA's declarative cinematic palette, sprites, icon atlas, and HUD regions."""

import copy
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
_DRAWERS = {
    "house": _HOUSE,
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
