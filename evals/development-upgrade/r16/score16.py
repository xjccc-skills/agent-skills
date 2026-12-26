"""Independent, literal CLI observations. Never imported by the driver."""
from itertools import chain


def group(op, keys, cases, field=None):
    return [(op, dict(zip(keys.split(), args, strict=True)), {field: want} if field else want)
            for *args, want in cases]


GROUPS = {
    "A": [
        group("startPage", "saved pages", [(None, 24, 1), (0, 17, 1), (13, 12, 12), (7, 21, 7)]),
        group("endPage", "first pages width", [(4, 17, 1, 4), (4, 17, 4, 7), (15, 17, 4, 17)]),
        group("window", "saved pages width", [(None, 6, 3, dict(first=1, last=3)),
              (4, 6, 5, dict(first=4, last=6)), (100, 6, 2, dict(first=6, last=6))])],
    "B": [
        group("credit", "minutes idle", [(51, 12, 39), (3, 12, 0), (7, 7, 0)]),
        group("reward", "active bonus", [(39, True, 6), (8, True, 0), (40, False, 4), (20, True, 4)]),
        group("reading", "minutes idle bonus", [(38, 9, True, dict(active=29, points=4)),
              (14, 25, False, dict(active=0, points=0)), (111, 11, False, dict(active=100, points=10))])],
    "C": [
        group("snapshot", "expected observed online", [(8, 8, True, True), (8, 7, True, False),
              (14, None, True, False), (5, 5, False, False), (0, 0, True, True)], "current"),
        group("allow", "current copies blocked", [(True, 7, False, True), (False, 7, False, False),
              (True, 7, True, False), (True, 0, False, False)], "borrow"),
        group("borrow", "expected observed online copies blocked", [(17, 17, True, 3, False, True),
              (17, 18, True, 4, False, False), (17, None, True, 5, False, False),
              (8, 8, False, 4, False, False), (8, 8, True, 9, True, False)], "borrow")],
    "R": [
        group("overdue", "due actual grace", [(40, 34, 2, 0), (12, 15, 3, 0), (70, 84, 4, 10)]),
        group("charge", "days waived", [(11, False, 100), (2, False, 40), (13, True, 0), (5, False, 100)]),
        group("returnBook", "due actual grace waived", [(8, 11, 1, False, dict(days=2, cost=40)),
              (5, 15, 1, True, dict(days=9, cost=0)), (17, 16, 1, False, dict(days=0, cost=0)),
              (7, 20, 3, False, dict(days=10, cost=100))])],
    "S": [
        group("left", "total played", [(81, 70, 11), (50, 55, 0), (0, 17, 0)]),
        group("progress", "total played", [(0, 19, None), (7, 6, 85), (15, 18, 100), (13, 0, 0)]),
        group("player", "total played", [(3, 2, dict(remaining=1, percent=66)),
              (37, 38, dict(remaining=0, percent=100)), (0, 0, dict(remaining=0, percent=None))])],
    "T": [
        group("locate", "page span", [(7, 7, 0), (8, 7, 1), (14, 7, 1), (17, 7, 2)], "index"),
        group("display", "index count", [(-2, 8, None), (0, 8, 1), (7, 8, 8), (8, 8, None)], "chapter"),
        group("chapter", "page span count", [(15, 5, 3, 3), (16, 5, 3, None), (3, 9, 1, 1),
              (5, 3, 0, None), (21, 6, 4, 4)], "chapter")],
}
def score(project, task):
    groups = GROUPS[task]
    rows = project.check(list(chain.from_iterable(groups)))
    observed = iter(rows)
    values = []
    for cases in groups:
        batch = [next(observed) for _ in cases]
        if [(r["target"], r["sample"]) for r in batch] != [(t, s) for t, s, _ in cases]:
            raise ValueError("acceptance order changed")
        values.append("1" if all(r["passed"] for r in batch) else "0")
    return "".join(values)
