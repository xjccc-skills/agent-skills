from lower import lower
from upper import upper
from remaining import remaining
from verdict import verdict
from meter import meter


def dispatch(op, **data):
    if op == "trim":
        first = lower(data["start"], data["fps"])
        stop = upper(data["end"], data["fps"])
        return {"first": first, "frames": stop - first}
    return {"lower": lower, "upper": upper, "remaining": remaining,
            "verdict": verdict, "meter": meter}[op](**data)
