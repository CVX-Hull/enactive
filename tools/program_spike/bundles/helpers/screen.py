"""Reusable pixel signatures and passive envelope builders."""
def signature(exchange, regions):
    for name, box, minimum in regions:
        if exchange("match", box[0], box[1], box[2], box[3], name)["score"] < minimum:
            return False
    return True


def changed(exchange, box, minimum):
    count = exchange("region_diff", box[0], box[1], box[2], box[3])
    return count >= minimum


def yield_step(reason):
    return {"schema": "program-step-output/1", "kind": "yield", "reason_code": reason,
            "detail": reason.replace("_", " "), "emissions": {"intent": "Return control"}}


def action_step(actions, intent):
    return {"schema": "program-step-output/1", "kind": "actions", "actions": actions,
            "source_id": None, "declared_risks": ["high"] * len(actions),
            "emissions": {"intent": intent}, "state": None}
