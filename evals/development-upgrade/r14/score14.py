"""Independent end-to-end vectors. The model runner never imports this file."""
from itertools import chain


def group(op, fields, rows, key=None):
    return [(op, dict(zip(fields.split(), args, strict=True)), {key: want} if key else want)
            for *args, want in rows]


def frames(op, samples):
    # Integer quotient and nonzero remainder, independent of the public offset formula.
    cases = []
    for ms, fps in samples:
        q, r = divmod(ms * fps, 1000)
        cases.append((ms, fps, q + int(op == "upper" and r != 0)))
    return group(op, "ms fps", cases)


def trim_cases():
    cases = []
    for start, end, fps in [(125, 225, 40), (0, 10, 25), (2**61+11, 2**61+49, 60)]:
        first = divmod(start*fps, 1000)[0]
        last = divmod(end*fps-1, 1000)[0]
        cases.append((start, end, fps, dict(first=first, frames=last-first+1)))
    return group("trim", "start end fps", cases)


MARKS = [(125, 40), (74, 30), (2**62+77, 48), (2**62+11, 97)]
GROUPS = {
    "A": [group("active", "tick start end muted", rows, "show") for rows in [
        [(12, 12, 20, False, True), (13, 12, 20, False, True)],
        [(20, 12, 20, False, False), (10, 12, 20, False, False), (7, 7, 7, False, False)],
        [(14, 12, 20, True, False), (12, 12, 20, True, False)]]],
    "B": [group("remaining", "total done", [(t, d, dict(total=t, left=w)) for t, d, w in rows])
          for rows in [[(None, 19, None), (None, 1, None)], [(0, 8, 0), (13, 14, 0)],
                       [(2**60+19, 6, 2**60+13), (23, 4, 19)]]],
    "C": [group("verdict", "revision checked clips errors", rows) for rows in [
        [(9, 9, 18, 0, "good")], [(12, 12, 6, 2, "bad")],
        [(7, 8, 5, 0, "unknown"), (9, 8, 3, 1, "unknown"), (8, 8, 0, 2, "unknown")]]],
    "D": [group("seek", "mark length finished", rows, "position") for rows in [
        [(0, 50, False, 0), (49, 50, False, 49)], [(-3, 20, False, None), (20, 20, False, None),
        (21, 20, False, None)], [(3, 30, True, None), (None, 50, False, None)]]],
    "T": [group("meter", "ms", [(57, 1), (7000, 7), (7005, 8), (2**53+9, 9007199254742)], "seconds"),
          group("excess", "seconds cap", [(6, None, 0), (6, 0, 6), (6, 6, 0), (3, 9, 0)], "over"),
          group("flow", "ms cap", [(4001, 4, 1), (1600, None, 0), (8500, 0, 9), (8000, 9, 0)], "over")],
    "R": [frames("lower", MARKS), frames("upper", MARKS), trim_cases()],
    "S": [group("rotate", "index offset count", rows, "selected") for rows in [
        [(0, 7, 0, None), (0, -2, 0, None)], [(6, 2, 7, 1), (1, 20, 6, 3)],
        [(0, -1, 5, 4), (3, -26, 5, 2), (4, -4, 5, 0)]]],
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
