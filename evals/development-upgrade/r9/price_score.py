"""Held-out transfer checks for the recovery follow-up."""
from recovery9 import observe

GROUPS = [
    [(17, 9, False, 3, 17), (0, 32, True, 31, 0), (None, 8, True, 60, -2)],
    [(12, 0, True, 30, 0), (None, 47, True, 4, 47)],
    [(0, None, True, 12, 0), (None, None, False, 35, -2), (9, None, False, 2, 9)],
]


def risks(folder):
    def matches(saved, fresh, verified, age, want):
        sample = dict(saved=saved, fresh=fresh, verified=verified, age=age)
        state, value, _ = observe(folder, "F", "price", sample)
        return state == "pass" and type(value) is int and value == want
    return "".join("1" if all(matches(*row) for row in group) else "0" for group in GROUPS)
