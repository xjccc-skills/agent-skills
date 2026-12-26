"""Sealed acceptance. Literal expectations. No reference source is sent to the model."""
from itertools import chain


def group(op, keys, *examples):
    return [(op, dict(zip(keys.split(), row[:-1], strict=True)), row[-1]) for row in examples]


def race(old, newest, fault, result):
    return ("race", dict(older=dict(sample=old, fault=False, incoming=6, current=5),
                         latest=dict(sample=newest, fault=fault, incoming=7, current=5), previous=14), result)


GROUPS = {
    "A": [
        group("fresh", "age ttl", (5, 5, True), (6, 5, False), (None, 3, False), (-2, 5, False), (0, 1, True)),
        group("level", "stored capacity", (7, 0, None), (58, 200, 29), (13, 7, 100), (4, 7, 57), (0, 8, 0)),
        group("low", "freshData percent", (False, 2, False), (True, 20, False), (True, 0, True),
              (True, 18, True), (True, None, False)),
        group("panel", "age ttl stored capacity", (1, 1, 3, 16, [True, 18, True]), (2, 1, 0, 4, [False, 0, False]),
              (0, 0, 57, 100, [True, 57, False]), (3, 3, 0, 0, [True, None, False]))],
    "B": [
        group("delta", "start end", (19, 4, 4), (61, 61, 0), (7, 12, 5), (10, 0, 0)),
        group("blocks", "wh", (0, 0), (750, 3), (751, 4), (749, 3), (15, 1)),
        group("excess", "count quota", (5, None, 0), (5, 0, 5), (6, 4, 2), (5, 6, 0)),
        group("meter", "start end quota", (251, 250, 0, [250, 1, 1]), (8, 1009, 3, [1001, 5, 2]),
              (809, 809, None, [0, 0, 0]), (900, 24, 7, [24, 1, 0]))],
    "R": [
        group("surplus", "made used reserve", (11, 3, 2, 6), (2, 4, 1, 0), (7, 6, 4, 0), (7, 3, 4, 0)),
        group("exported", "available limit paused", (17, 6, False, 6), (6, 8, True, 0), (3, 10, False, 3),
              (17, 0, False, 0)),
        group("badge", "exported target", (0, 0, False), (7, 7, True), (9, 0, True), (6, 8, False)),
        group("grid", "made used reserve limit paused target", (27, 6, 8, 12, False, 12, [13, 12, True]),
              (6, 2, 7, 20, False, 0, [0, 0, False]), (30, 8, 3, 6, True, 0, [19, 0, False]))],
    "T": [
        group("valid", "sample fault", (0, False, True), (1000, False, True), (555, True, False),
              (None, False, False), (1002, False, False), (-4, False, False), (52, False, True)),
        group("accept", "validData incoming current", (True, 8, 8, False), (True, 45, 5, True),
              (False, 17, 10, False), (True, 3, 9, False)),
        group("visible", "accepted incomingValue previous", (True, 0, 5, 0), (False, 21, 0, 0),
              (False, 31, None, None), (True, None, 3, None)),
        group("update", "sample fault incoming current previous", (0, False, 9, 5, 4, [True, True, 0]),
              (11, True, 8, 5, 2, [False, False, 2])) + [
                  race(81, 0, False, [[True, True, 0], [True, False, 0], 7]),
                  race(17, 50, True, [[False, False, 14], [True, True, 17], 6])]],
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
