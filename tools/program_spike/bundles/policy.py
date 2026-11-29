"""Offline visual bindings for the recurring menu and prompt cases."""
from bindings import rules
from helpers.screen import action_step, changed, signature, yield_step


def run(step, exchange):
    info = exchange("frame_info")
    if info["width"] != 960 or info["height"] != 640:
        return yield_step("unrecognized_screen")
    for rule in rules:
        if signature(exchange, rule["regions"]):
            if rule["actions"]:
                box = rule["regions"][0][1]
                if step["step_index"] > 0 and changed(exchange, box, 1):
                    return yield_step("precondition_failed")
                return action_step(rule["actions"], rule["intent"])
            return yield_step("precondition_failed")
    return yield_step("unrecognized_screen")
