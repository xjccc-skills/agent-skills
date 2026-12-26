"""Supplementary sweep on final sources only. Never used for selection or official scores."""
import csv
from itertools import product
import json
from pathlib import Path
import sys
import tempfile

from project14 import HERE, Project
from evidence_gate import unique


def sweep(task):
    if task == "A":
        for a, duration, t, mute in product((0, 12, 37), (0, 1, 8), range(50), (True, False)):
            yield "active", dict(tick=t, start=a, end=a+duration, muted=mute), dict(show=t in range(a, a+duration) and not mute)
    elif task == "B":
        for n, d in product((None, 0, 1, 2, 32, 2**62+1), (0, 1, 31, 32, 33, 2**61+3)):
            left = None if n is None else (n-d if d <= n else 0)
            yield "remaining", dict(total=n, done=d), dict(total=n, left=left)
    elif task == "C":
        for v, n, e in product((4, 5, 6), range(4), range(4)):
            status = ("good" if e == 0 else "bad") if n and v == 5 else "unknown"
            yield "verdict", dict(revision=5, checked=v, clips=n, errors=e), status
    elif task == "D":
        for p, n, f in product((None, *range(-3, 14)), range(12), (True, False)):
            position = p if p in range(n) and not f else None
            yield "seek", dict(mark=p, length=n, finished=f), dict(position=position)
    elif task == "T":
        for k, delta, cap in product((1, 2, 59, 60, 901, 2**45), (-1, 0, 1), (None, 0, 59, 60, 61)):
            ms = 1000*k+delta
            seconds = k+int(delta > 0)
            over = seconds-cap if cap is not None and seconds > cap else 0
            yield "flow", dict(ms=ms, cap=cap), dict(over=over)
    elif task == "R":
        for start, width, fps in product((0, 1, 125, 999, 2**53+1, 2**60+17), (1, 29, 1000), (24, 25, 60, 120)):
            end = start+width
            first = divmod(start*fps, 1000)[0]
            last = divmod(end*fps-1, 1000)[0]
            yield "trim", dict(start=start, end=end, fps=fps), dict(first=first, frames=last-first+1)
    elif task == "S":
        for n, d in product(range(8), range(-13, 14)):
            for i in range(max(1, n)):
                selected = divmod(i+d, n)[1] if n else None
                yield "rotate", dict(index=i, offset=d, count=n), dict(selected=selected)
    else:
        raise ValueError("unknown task")


def audit(record):
    task = record["task"]
    with tempfile.TemporaryDirectory() as tmp:
        p = Project(Path(tmp))
        p.write(record["turns"][-1]["files"])
        cases = list(sweep(task))
        errors = []
        for i in range(0, len(cases), 64):
            errors.extend(row for row in p.check(cases[i:i+64]) if not row["passed"])
        return (task, record["arm"], len(cases), len(errors),
                json.dumps(errors[0], separators=(",", ":")) if errors else "")


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["task", "arm", "cases", "failed", "first_failure"])
    for line in (HERE / "results.jsonl").read_text().splitlines():
        writer.writerow(audit(json.loads(line, object_pairs_hook=unique)))
