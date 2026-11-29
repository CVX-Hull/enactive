"""Offline visual fixture geometry and portable synthetic counterparts."""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from time import perf_counter

from PIL import Image, ImageDraw

from .bundle import step_input, write_bundle
from .envelope import canonical


SOURCES = Path(__file__).with_name("bundles")
SIZE = (960, 640)


@dataclass(frozen=True)
class Template:
    disclosure: tuple[int, int]
    crop: tuple[int, int, int, int]
    search: tuple[int, int, int, int]
    minimum: int = 10000
    mask: tuple[int, int, int, int] | None = None


# Each crop is x, y, width, height in the original 960×640 frame.
TEMPLATES = {
    "waiting": Template((1, 3086), (380, 2, 160, 38), (380, 2, 160, 38)),
    "freezing": Template((1, 3086), (205, 300, 240, 14), (205, 300, 240, 14)),
    "cancel": Template((2, 5847), (443, 300, 130, 15), (392, 298, 201, 19)),
    "route": Template((2, 3221), (326, 298, 298, 44), (322, 294, 306, 52)),
    "consume": Template((2, 8486), (14, 144, 100, 16), (14, 144, 100, 16)),
    "clean": Template((2, 8486), (32, 243, 87, 11), (30, 218, 91, 59)),
    "wait_title": Template((1, 2974), (285, 174, 389, 24), (281, 170, 397, 32),
                           mask=(14, 1, 166, 21)),
    "wait_options": Template((1, 2974), (291, 203, 124, 149), (287, 199, 132, 157)),
}


def key(name, *mods):
    return {"type": "key", "key": name, "modifiers": list(mods)}


ROUTE = [key("Y", "SHIFT"), {"type": "wait", "seconds": 2}]
CLEAN = [key("ENTER")]
RULE_GROUPS = [
    (("waiting", "freezing"), [], ""),
    (("cancel",), [], ""),
    (("route",), ROUTE, "Confirm the recognized overmap destination"),
    (("consume", "clean"), CLEAN, "Select the highlighted clean water"),
    (("consume",), [], ""),
    (("wait_title", "wait_options"), [], ""),
]


def policy_rules():
    return [{
        "regions": [[name, list(TEMPLATES[name].search), TEMPLATES[name].minimum] for name in names],
        "actions": actions, "intent": intent,
    } for names, actions, intent in RULE_GROUPS]


def png_bytes(image):
    data = BytesIO()
    image.save(data, "PNG")
    return data.getvalue()


def crop_templates(reference):
    assets = {}
    for name, spec in TEMPLATES.items():
        with Image.open(BytesIO(reference[spec.disclosure])) as image:
            x, y, w, h = spec.crop
            crop = image.convert("RGBA").crop((x, y, x + w, y + h))
        if spec.mask:
            ImageDraw.Draw(crop).rectangle(spec.mask, fill=(0, 0, 0, 0))
        assets[name] = png_bytes(crop)
    return assets


def policy_bundle(root, language, reference):
    entry = f"policy.{language}"
    data = {entry: (SOURCES / entry).read_bytes()}
    helper = f"helpers/screen.{language}"
    data[helper] = (SOURCES / helper).read_bytes()
    rules = policy_rules()
    if language == "py":
        data["helpers/__init__.py"] = b""
        data["bindings.py"] = f"rules = {rules!r}\n".encode()
    else:
        data["bindings.js"] = f"export const rules = {canonical(rules)};\n".encode()
    names = {}
    for name, png in crop_templates(reference).items():
        path = f"templates/{name}.png"
        data[path] = png
        names[name] = path
    return write_bundle(root, entry, data, names)


@dataclass(frozen=True)
class Case:
    label: str
    family: str
    png: bytes
    actions: list | None
    reason: str | None = None


def pattern(image, name, *, shift=(0, 0), clock=0):
    x, y, w, h = TEMPLATES[name].crop
    x += shift[0]
    y += shift[1]
    drawing = ImageDraw.Draw(image)
    color = tuple((sum(name.encode()) * k) % 193 + 35 for k in (7, 11, 13))
    drawing.rectangle((x, y, x + w - 1, y + h - 1), fill=(10, 14, 19, 255))
    drawing.rectangle((x + 1, y + 1, x + w - 2, y + h - 2), outline=(*color, 255))
    drawing.text((x + 3, y + 2), name, fill=(*color, 255))
    if name == "wait_title":
        drawing.text((x + 52, y + 3), str(clock), fill=(255, 230, 250, 255))


def scene(names, *, shift=None, clock=0, background=(29, 47, 40, 255)):
    image = Image.new("RGBA", SIZE, background)
    for name in names:
        pattern(image, name, shift=(shift or {}).get(name, (0, 0)), clock=clock)
    return png_bytes(image)


def synthetic():
    ref = {spec.disclosure: scene(tuple(n for n, s in TEMPLATES.items()
                                       if s.disclosure == spec.disclosure))
           for spec in TEMPLATES.values()}
    cases = [
        Case("clean-selected-translated", "water", scene(("consume", "clean"), shift={"clean": (0, 16)}), CLEAN),
        Case("water-purifying", "water", scene(("consume",)), None, "precondition_failed"),
        Case("premature-decant", "water", scene(("consume",), background=(40, 29, 47, 255)),
             None, "precondition_failed"),
        Case("travel-confirm-translated", "overmap", scene(("route",), shift={"route": (2, 2)}), ROUTE),
        Case("travel-confirm-repeat", "overmap", scene(("route",)), ROUTE),
        Case("miner-interrupt", "overmap", scene(("cancel",)), None, "precondition_failed"),
        Case("hurt-interrupt", "overmap", scene(("cancel",), shift={"cancel": (-34, 0)}),
             None, "precondition_failed"),
        Case("ambiguous-modal", "overmap", scene(()), None, "unrecognized_screen"),
        Case("freezing-while-waiting", "monitored-wait", scene(("waiting", "freezing")),
             None, "precondition_failed"),
        Case("wait-menu-clock-changed", "wait-menu", scene(("wait_title", "wait_options"), clock=92385),
             None, "precondition_failed"),
        Case("wait-before-warming-batch", "monitored-wait", scene(("wait_title", "wait_options"), clock=47),
             None, "precondition_failed"),
        Case("memorial", "monitored-wait", scene(("waiting",)), None, "unrecognized_screen"),
    ]
    return ref, cases


def execute_case(driver, case):
    return driver.run_step(step_input(driver.manifest, case.label), case.png)


def agrees(case, output):
    if case.actions is None:
        return output["kind"] == "yield" and (case.reason is None or output["reason_code"] == case.reason)
    return output["kind"] == "actions" and output["actions"] == case.actions


def replay(driver, cases, repeats=5):
    result = {}
    for case in cases:
        start = perf_counter()
        outputs = [execute_case(driver, case) for _ in range(repeats)]
        result[case.label] = {
            "family": case.family, "deterministic": len({canonical(x) for x in outputs}) == 1,
            "oracle_agreement": agrees(case, outputs[0]), "output": outputs[0],
            "replays": repeats, "total_ms": (perf_counter() - start) * 1000,
        }
    return result
