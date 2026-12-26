"""Supplemental end-to-end probes. Never used to decide the frozen scores."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import json
from pathlib import Path
import tempfile

from replay18 import Project, archive, write


def probes(task):
    flags = (False, True)
    if task == "A":
        for r, cap, p, color, setup, stock, paused in product(
                [None, -8, 0, 3, 8, 17], [0, 8], [2, 4], flags, [0, 2], [0, 4, 6], flags):
            count = len(range(min(cap, r if r is not None else 1)))
            pages = len(range(0, count, p))
            units = sum(4 if color else 1 for _ in range(pages)) + (setup if pages else 0)
            x = dict(requested=r, cap=cap, perSheet=p, color=color, setup=setup, stock=stock, paused=paused)
            yield "estimate", x, [count, pages, units, not paused and units in range(1, stock+1)]
    elif task == "B":
        for i, s, m, q, p, v in product([0, 3, 9, 10], [None, -1, 0, 2], flags, [None, -2, 12, 71], [-4, 0, 64], flags):
            n = i * len(range(1 if s is None else s))
            cents = n * (20 if m else 15)
            if n > 9:
                cents -= n * 3
            saved = min(divmod(cents, 2)[0], len(range(q or 0)))
            amount = 0 if v else len(range(saved + len(range(p)), cents))
            x = dict(images=i, sets=s, matte=m, coupon=q, prepaid=p, void=v)
            yield "invoice", x, [n, cents, saved, amount]
    elif task == "R":
        for limit, p, r, batch, frozen in product([None, -9, 0, 7, 20, 21], [0, 1, 8, 19], [0, 2, 8], [0, 1, 7, 20], flags):
            held = p+r
            free = None if limit is None else len(range(held, 20 if limit < 0 else limit))
            fits = batch != 0 and (free is None or batch <= free)
            x = dict(limit=limit, pending=p, running=r, batch=batch, frozen=frozen)
            yield "admit", x, [held, free, fits, fits and not frozen]
    elif task == "T":
        for minutes, status, newest in product([None, -7, -1, 0, 1, 8, 9, 10, 31], [200, 399, 400, 502], flags):
            delay = None
            if status <= 399 and minutes is not None and minutes >= 0:
                delay = sum(60 for _ in range(minutes))
            yield "refresh", dict(minutes=minutes, status=status, newestFirst=newest), [True, delay]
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
