"""Supplementary end-to-end grid. Does not alter the original grading rules."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import tempfile

from replay19 import Project, archive, write


def checks(task):
    if task == "A":
        for r, cap, s, v, w, off in product([None, -7, 0, 2, 17], [0, 13], [-1, 0, 1, 14],
                                            [1, 4, 13], [0, 1, 3], [False, True]):
            goal = cap if r is None else len(range(min(r, cap)))
            need = len(range(max(0, s), goal))
            minutes = len(range(0, need, v))
            x = dict(request=r, capacity=cap, stored=s, rate=v, window=w, offline=off)
            yield "plan", x, [goal, need, minutes, not off and need in range(1, w*v+1)]
    elif task == "B":
        for start, end, peak, idle, grace, credit in product([0, 2], [None, 1, 7, 8, 12], [False, True],
                                                             [0, 6, 9], [None, -7, 0, 8], [-5, 0, 7, 81]):
            units = len(range(start, end or 0))
            charge = sum((8 if i < 5 else 11) if peak else 6 for i in range(units))
            fee = 2 * len(range(5 if grace is None else len(range(grace)), idle))
            x = dict(start=start, end=end, peak=peak, idle=idle, grace=grace, credit=credit)
            yield "receipt", x, [units, charge, fee, fee + len(range(max(credit, 0), charge))]
    else:
        raise ValueError("unknown task")


def inspect(project, task):
    tests = list(checks(task))
    errors = []
    for index in range(0, len(tests), 64):
        batch = tests[index:index+64]
        try:
            errors.extend(row for row in project.check(batch) if not row["passed"])
        except ValueError:
            for item in batch:
                try:
                    errors.extend(row for row in project.check([item]) if not row["passed"])
                except ValueError as exc:
                    errors.append(dict(sample=item[1], error=str(exc)))
    return dict(cases=len(tests), failed=len(errors),
                first=json.dumps(errors[0], separators=(",", ":")) if errors else "")


def evaluate(record):
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp))
        project.write(record["turns"][-1]["files"])
        info = {k: record[k] for k in ("job", "tier", "task", "arm", "repeat")}
        return dict(**info, **inspect(project, record["task"]))


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=3) as pool:
        write(list(pool.map(evaluate, archive())))
