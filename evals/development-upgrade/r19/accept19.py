"""Held-out CLI expectations. Each group scores only when every literal case passes."""
from itertools import chain


def group(op, keys, *examples):
    return [(op, dict(zip(keys.split(), row[:-1], strict=True)), row[-1]) for row in examples]


GROUPS = {
    "A": [
        group("target", "request capacity", (None, 80, 80), (0, 9, 0), (-8, 17, 0), (26, 12, 12), (8, 33, 8)),
        group("deficit", "goal stored", (9, -6, 9), (11, 7, 4), (12, 12, 0), (4, 11, 0)),
        group("duration", "need rate", (0, 4, 0), (7, 10, 1), (60, 15, 4), (61, 15, 5)),
        group("fits", "minutes window offline", (0, 1, False, False), (10, 10, False, True),
              (3, 10, True, False), (6, 5, False, False), (1, 2, False, True)),
        group("plan", "request capacity stored rate window offline",
              (None, 41, 8, 7, 5, False, [41, 33, 5, True]),
              (11, 8, -3, 4, 10, True, [8, 8, 2, False]),
              (0, 12, 9, 3, 8, False, [0, 0, 0, False]),
              (35, 49, 3, 6, 5, False, [35, 32, 6, False]))],
    "B": [
        group("usage", "start end", (8, None, 0), (6, 1, 0), (11, 11, 0), (12, 19, 7)),
        group("energy", "units peak", (4, True, 32), (7, True, 62), (11, True, 106), (10, False, 60)),
        group("parking", "idle grace", (8, None, 6), (4, 9, 0), (10, -7, 20), (8, 0, 16), (11, 2, 18)),
        group("balance", "charge fee credit", (0, 12, 18, 12), (60, 2, -8, 62),
              (40, 4, 41, 4), (37, 7, 30, 14)),
        group("receipt", "start end peak idle grace credit",
              (7, 16, True, 8, None, 12, [9, 84, 6, 78]),
              (20, None, False, 4, 0, 8, [0, 0, 8, 8]),
              (9, 12, False, 4, 9, -1, [3, 18, 0, 18]),
              (6, 5, True, 10, -2, 15, [0, 0, 20, 20]))],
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
