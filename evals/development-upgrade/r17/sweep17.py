"""Additional end-to-end probes, evaluated on final candidates only."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import tempfile

from replay17 import Project, archive, write


def probes(task):
    if task == "A":
        for plan, offset, now, canceled in product([0, 321, 86715], [None, -22, 0, 1, 61],
                                                   [0, 20, 21, 320, 321, 322], [False, True]):
            sec = plan if offset is None else plan + offset
            at = sec if sec > 0 else 0
            minutes = len(range(now, at, 60))
            inputs = dict(planned=plan, delay=offset, now=now, canceled=canceled)
            yield "board", inputs, [at, minutes, not canceled and 0 < at-now <= 300]
    elif task == "B":
        for a, b, student, credit in product([1, 2, 7, 12], [1, 3, 6, 7, 11], [False, True],
                                             [None, 0, 97, 98, 120, 850]):
            start, end = sorted((a, b))
            count = len(range(start, end+1))
            price = 120 + sum(75 for _ in range(start, end))
            if student:
                price, _ = divmod(price, 2)
            due = price if credit is None else len(range(credit, price))
            yield "ticket", dict(origin=a, destination=b, student=student, credit=credit), [count, price, due]
    elif task == "R":
        for seats, taken, active, locked, group in product([0, 1, 7], [0, 2, 6, 7, 8], [False, True],
                                                           [False, True], [None, -3, 0, 1, 2, 5, 7]):
            free = len(range(taken, seats))
            ok = active and not locked
            fits = free != 0 if group is None else group in range(1, free+1)
            inputs = dict(seats=seats, taken=taken, active=active, locked=locked, group=group)
            yield "offer", inputs, [free, ok, ok and fits]
    elif task == "T":
        for arrival, onward, walk, canceled, bay in product([None, 0, 42, 60, 61], [0, 60, 135], [0, 18, 19, 60],
                                                            [False, True], [None, 0, 22]):
            ready = None if arrival is None else arrival + walk
            ok = ready is not None and ready <= onward and not canceled
            inputs = dict(arrival=arrival, onward=onward, walk=walk, canceled=canceled, bay=bay)
            yield "change", inputs, [None if ready is None else onward-ready, ok, bay if ok else None]
    else:
        raise ValueError("unknown task")


def inspect(project, task):
    tests = list(probes(task))
    errors = []
    for i in range(0, len(tests), 64):
        batch = tests[i:i+64]
        try:
            errors.extend(r for r in project.check(batch) if not r["passed"])
        except ValueError:
            for one in batch:
                try:
                    errors.extend(r for r in project.check([one]) if not r["passed"])
                except ValueError as exc:
                    errors.append(dict(sample=one[1], error=str(exc)))
    return dict(cases=len(tests), failed=len(errors), first=json.dumps(errors[0], separators=(",", ":")) if errors else "")


def evaluate(r):
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp))
        project.write(r["turns"][-1]["files"])
        return dict(tier=r["tier"], task=r["task"], arm=r["arm"], order=r["order"], job=r["job"],
                    **inspect(project, r["task"]))


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=3) as pool:
        write(list(pool.map(evaluate, archive())))
