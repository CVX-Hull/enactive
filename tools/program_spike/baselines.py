"""Predeclared offline baselines with no adaptive search or helper composition."""
from .abi import PixelABI, decode_png
from .envelope import yield_output
from .fixtures import CLEAN, ROUTE, TEMPLATES


def always_yield(frame):
    return yield_output()


def fixed_rule_table(reference):
    rules = []
    for label, actions, intent in [
        ("route", ROUTE, "Confirm the recognized overmap destination"),
        ("clean", CLEAN, "Select the highlighted clean water"),
    ]:
        template = TEMPLATES[label]
        checksum = PixelABI(decode_png(reference[template.disclosure])).region_hash(*template.crop)
        rules.append((template.crop, checksum, actions, intent))

    def fixed(frame):
        abi = PixelABI(frame)
        if abi.frame_info() == {"width": 960, "height": 640}:
            for box, checksum, actions, intent in rules:
                if abi.region_hash(*box) == checksum:
                    return {"schema": "program-step-output/1", "kind": "actions", "actions": actions,
                            "source_id": None, "declared_risks": ["high"] * len(actions),
                            "emissions": {"intent": intent}, "state": None}
        return yield_output()

    return fixed
