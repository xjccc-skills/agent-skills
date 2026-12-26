"""Held-out CLI expectations. Each group scores only when every literal case passes."""
from itertools import chain


def group(op, keys, *examples):
    return [(op, dict(zip(keys.split(), row[:-1], strict=True)), row[-1]) for row in examples]


GROUPS = {
    "A": [
        group("copies", "requested cap", (None, 8, 1), (-4, 2, 0), (0, 1, 0), (7, 2, 2), (4, 5, 4)),
        group("sheets", "count perSheet", (0, 2, 0), (14, 7, 2), (9, 2, 5), (3, 7, 1)),
        group("ink", "pages color setup", (0, False, 5, 0), (2, True, 3, 11), (5, False, 0, 5)),
        group("queueable", "units stock paused", (0, 5, False, False), (12, 12, False, True),
              (6, 7, True, False), (5, 4, False, False), (4, 5, False, True)),
        group("estimate", "requested cap perSheet color setup stock paused",
              (11, 9, 4, True, 3, 15, False, [9, 3, 15, True]),
              (None, 4, 2, False, 2, 4, True, [1, 1, 3, False]),
              (-2, 6, 2, True, 3, 7, False, [0, 0, 0, False]))],
    "B": [
        group("prints", "images sets", (7, 0, 0), (8, None, 8), (4, -3, 0), (11, 3, 33)),
        group("subtotal", "n matte", (14, True, 238), (12, False, 144), (8, True, 160), (7, False, 105)),
        group("discount", "cents coupon", (101, 90, 50), (28, -4, 0), (4, None, 0), (44, 6, 6)),
        group("due", "cents saved prepaid void", (99, 9, -6, False, 90), (30, 2, 15, True, 0),
              (75, 30, 60, False, 0), (66, 8, 2, False, 56)),
        group("invoice", "images sets matte coupon prepaid void",
              (7, 2, True, 126, 19, False, [14, 238, 119, 100]),
              (3, 0, False, 17, 22, False, [0, 0, 0, 0]),
              (9, None, False, 90, -9, True, [9, 135, 67, 0]))],
    "R": [
        group("reserved", "pending running", (3, 9, 12), (7, 0, 7)),
        group("capacity", "limit held", (None, 11, None), (-7, 8, 12), (-3, 21, 0),
              (0, 5, 0), (7, 7, 0), (9, 4, 5)),
        group("room", "available batch", (None, 10, True), (4, 5, False), (5, 5, True)),
        group("submit", "fits frozen", (True, True, False), (True, False, True), (False, False, False)),
        group("admit", "limit pending running batch frozen",
              (-8, 9, 5, 6, False, [14, 6, True, True]), (None, 2, 2, 99, True, [4, None, True, False]),
              (0, 3, 7, 1, False, [10, 0, False, False]))],
    "T": [
        group("seconds", "minutes", (12, 720), (-5, -300)),
        group("failure", "status", (399, False), (503, True)),
        group("Delay", "kind", ("null", True), ("number", True), ("undefined", False)),
        group("publish", "reply latest failed delay", (5, 8, False, 30, False), (9, 8, False, 50, False),
              (8, 8, False, 0, True), (8, 8, True, 2, False), (8, 8, False, -1, False), (8, 8, False, None, False)),
        group("refresh", "minutes status newestFirst", (5, 201, True, [True, 300]),
              (0, 202, False, [True, 0]), (None, 201, True, [True, None]),
              (-4, 203, False, [True, None]), (8, 502, True, [True, None]))],
}
def score(project, task):
    groups = GROUPS[task]
    cases = list(chain.from_iterable(groups))
    try:
        rows = project.check(cases)
    except ValueError:
        # A candidate can fail on a previously unobserved input. Isolate the affected group.
        rows = []
        for tests in groups:
            try:
                rows.extend(project.check(tests))
            except ValueError as exc:
                rows.extend(dict(target=op, sample=x, passed=False, error=str(exc)) for op, x, _ in tests)
    if [(r["target"], r["sample"]) for r in rows] != [(op, x) for op, x, _ in cases]:
        raise ValueError("invalid observations")
    items = iter(rows)
    return "".join("1" if all([next(items)["passed"] for _ in g]) else "0" for g in groups)
