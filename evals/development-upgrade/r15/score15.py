"""Hidden CLI examples, fixed independently of public project checks."""
from itertools import chain


def group(op, fields, rows, key=None):
    return [(op, dict(zip(fields.split(), args, strict=True)), {key: want} if key else want)
            for *args, want in rows]


HUGE = 2**61+37
FULL, REM = divmod(HUGE, 13)
BOXES = FULL + int(REM > 0)
GROUPS = {
    "A": [group("express", "qty limit fragile", rows, "enabled") for rows in [
        [(1, 9, False, True), (9, 9, False, True)], [(0, 8, False, False), (-2, 9, False, False),
        (10, 9, False, False)], [(2, 8, True, False), (9, 9, True, False)]]],
    "B": [group("allocation", "stock cap", [(s, c, dict(cap=c, picked=v)) for s, c, v in rows])
          for rows in [[(27, None, 27), (0, None, 0)], [(73, 0, 0), (7, 12, 7)],
                       [(HUGE, HUGE-1, HUGE-1), (19, 14, 14)]]],
    "C": [group("inspection", "batch report passed", rows) for rows in [
        [(41, 41, True, "clear")], [(22, 22, False, "reject")],
        [(23, 24, True, "hold"), (16, 11, False, "hold"), (9, 9, None, "hold")]]],
    "D": [group("page", "saved items size", rows, "current") for rows in [
        [(None, 33, 7, 1), (-4, 20, 5, 1), (3, 23, 5, 3)],
        [(8, 35, 7, 5), (8, 36, 7, 6), (9, 1, 12, 1)], [(4, 0, 13, None), (None, 0, 1, None)]]],
    "T": [group("stock", "cases per_case loose", [(7, 9, 3, 66), (1, 15, 0, 15), (0, 12, 8, 8)], "units"),
          group("topup", "units bundle", [(12, 6, 0), (31, 6, 5), (44, 9, 1), (0, 6, 0)], "missing"),
          group("flow", "cases per_case loose bundle", [(3, 10, 4, 9, 2), (1, 14, 1, 5, 0),
          (0, 10, 7, 8, 1), (3, 10, 0, 11, 3)], "missing")],
    "R": [group("cartons", "qty capacity", [(0, 8, 0), (16, 8, 2), (17, 8, 3), (HUGE, 13, BOXES)]),
          group("deposit", "boxes returned", [(9, 2, 175), (3, 9, 0), (HUGE, HUGE-2, 50)]),
          group("shipment", "qty capacity returned", [(28, 5, 2, dict(boxes=6, charge=100)),
          (17, 4, 9, dict(boxes=5, charge=0)), (HUGE, 13, BOXES-3, dict(boxes=BOXES, charge=75))])],
    "S": [group("shelf", "row col width", rows, "bin") for rows in [
        [(-3, 1, 6, None), (4, -2, 6, None), (2, 7, 7, None)], [(0, 4, 7, 5), (4, 2, 6, 27)],
        [(3, 0, 7, 28), (5, 5, 6, 31), (3, 1, 4, 15)]]],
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
