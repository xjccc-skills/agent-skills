"""Supplementary final-state tests. No part of prompt generation or frozen scoring."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import tempfile

from replay import Project, archive, write


def probes(task):
    if task == "A":
        for age, w, c in product([None, -1, 0, 8, 9], [0, 1, 18, 19, 20, 29, 57, 58, 100, 102], [0, 1, 7, 100, 200]):
            pct = divmod(100*min(w, c), c)[0] if c else None
            ok = age in range(9)
            yield "panel", dict(age=age, ttl=8, stored=w, capacity=c), [ok, pct, ok and pct in range(20)]
    elif task == "B":
        for start, end, q in product([0, 25, 750], [0, 1, 25, 249, 250, 251, 275, 500, 749, 750, 751], [None, 0, 1, 3]):
            wh = end - (start if start <= end else 0)
            units = len(range(0, wh, 250))
            extra = 0 if q is None else len(range(q, units))
            yield "meter", dict(start=start, end=end, quota=q), [wh, units, extra]
    elif task == "R":
        for made, used, reserve, limit, paused, goal in product([0, 5, 12], [0, 4], [0, 2, 7], [0, 3, 12],
                                                                [False, True], [0, 3, 4]):
            available = len(range(used+reserve, made))
            amount = 0 if paused else len(range(available)[:limit])
            yield ("grid", dict(made=made, used=used, reserve=reserve, limit=limit, paused=paused, target=goal),
                   [available, amount, amount >= max(1, goal)])
    elif task == "T":
        for old, new, bad, before, seq in product([0, 13, 1001], [None, -2, 0, 1, 1000, 1001],
                                                  [False, True], [None, 55], [1, 3, 4]):
            latest = dict(sample=new, fault=bad, incoming=5, current=3)
            older = dict(sample=old, fault=False, incoming=seq, current=3)
            ok = new in range(1001) and not bad
            now = new if ok else before
            take = not ok and seq > 3 and old in range(1001)
            previous = [old in range(1001), take, old if take else now]
            yield ("race", dict(older=older, latest=latest, previous=before),
                   [[ok, ok, now], previous, 5 if ok else seq if take else 3])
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
