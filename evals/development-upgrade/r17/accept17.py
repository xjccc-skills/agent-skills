"""Held-out CLI expectations. Each group scores only when every literal case passes."""
from itertools import chain


def group(op, keys, *examples):
    return [(op, dict(zip(keys.split(), row[:-1], strict=True)), row[-1]) for row in examples]


GROUPS = {
    "A": [
        group("departure", "planned delay", (7, -9, 0), (86401, 12, 86413), (10, None, 10), (13, -2, 11)),
        group("waitTime", "departureSec now", (901, 900, 1), (300, 700, 0), (950, 890, 1),
              (623, 502, 3), (180, 180, 0)),
        group("soon", "minutes canceled", (0, False, False), (3, True, False), (2, False, True),
              (5, False, True), (7, False, False)),
        group("board", "planned delay now canceled", (101, -4, 96, False, [97, 1, True]),
              (125, 175, 0, True, [300, 5, False]), (10, -41, 452, False, [0, 0, False]),
              (701, None, 400, False, [701, 6, False]))],
    "B": [
        group("zones", "origin destination", (9, 3, 7), (11, 11, 1), (7, 8, 2)),
        group("fare", "count student", (6, True, 247), (6, False, 495), (9, True, 360), (1, False, 120)),
        group("payable", "price credit", (531, 600, 0), (77, None, 77), (74, 5, 69), (87, 0, 87)),
        group("ticket", "origin destination student credit", (6, 5, True, 4, [2, 97, 93]),
              (8, 8, False, 121, [1, 120, 0]), (4, 10, False, None, [7, 570, 570]))],
    "R": [
        group("remaining", "seats taken", (20, 18, 2), (12, 15, 0)),
        group("boarding", "active locked", (True, False, True), (False, False, False), (True, True, False)),
        group("showTrip", "boardable free group", (True, 5, 5, True), (True, 8, 0, False),
              (True, 3, -4, False), (False, 9, 2, False), (True, 1, None, True), (True, 2, 8, False)),
        group("offer", "seats taken active locked group", (11, 9, True, False, 2, [2, True, True]),
              (9, 2, True, False, 0, [7, True, False]), (8, 6, True, True, 2, [2, False, False]),
              (14, 13, True, False, None, [1, True, True]))],
    "T": [
        group("slack", "arrival onward walk", (None, 71, 3, None), (0, 300, 29, 271), (61, 72, 11, 0),
              (70, 75, 6, -1), (100, 80, 9, -29)),
        group("connect", "slack canceled", (0, False, True), (None, False, False), (-14, False, False), (9, True, False)),
        group("platform", "possible bay", (True, 0, 0), (False, 17, None), (True, 21, 21)),
        group("change", "arrival onward walk canceled bay", (20, 40, 20, False, 0, [0, True, 0]),
              (None, 17, 9, False, 7, [None, False, None]), (0, 14, 16, False, 8, [-2, False, None]),
              (15, 30, 10, True, 2, [5, False, None]))],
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
