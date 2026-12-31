"""Post-run boundary sweep on the actual retained files, excluded from feedback."""
import csv
from itertools import product
import json
from pathlib import Path
import sys
import tempfile

from project15 import HERE, Project
from evidence_gate import unique


def sweep(task):
    if task == "A":
        for q, n, f in product(range(-2, 13), range(10), (False, True)):
            yield "express", dict(qty=q, limit=n, fragile=f), dict(enabled=q in range(1, n+1) and not f)
    elif task == "B":
        for s, c in product((0, 1, 5, 16, 2**58+1), (None, 0, 1, 11, 16, 2**58)):
            yield "allocation", dict(stock=s, cap=c), dict(cap=c, picked=c if c is not None and c < s else s)
    elif task == "C":
        for b, v, ok in product(range(4), range(4), (True, False, None)):
            state = {True: "clear", False: "reject", None: "hold"}[ok] if b == v else "hold"
            yield "inspection", dict(batch=b, report=v, passed=ok), state
    elif task == "D":
        for s, n, b in product((None, -1, 0, 1, 3, 10), range(16), (1, 2, 5, 8)):
            pages = len(range(0, n, b))
            want = 1 if s is None or s < 1 else min(pages, s)
            yield "page", dict(saved=s, items=n, size=b), dict(current=want if n else None)
    elif task == "T":
        for c, p, l, b in product(range(4), (3, 5, 11), range(3), (1, 2, 3, 8)):
            total = sum([p]*c) + l
            missing = next(i for i in range(b) if (total+i) % b == 0)
            yield "flow", dict(cases=c, per_case=p, loose=l, bundle=b), dict(missing=missing)
    elif task == "R":
        for q, b, r in product((0, 1, 12, 13, 2**53+3, 2**62+11), (1, 2, 7, 13), (0, 1, 8)):
            count, tail = divmod(q, b)
            count += int(tail != 0)
            charge = (count-r)*25 if count > r else 0
            yield "shipment", dict(qty=q, capacity=b, returned=r), dict(boxes=count, charge=charge)
    elif task == "S":
        for row, col, w in product(range(-1, 7), range(-1, 10), (1, 3, 8)):
            labels = list(range(row*w+1, row*w+w+1))
            if row % 2:
                labels.reverse()
            want = labels[col] if row >= 0 and col in range(w) else None
            yield "shelf", dict(row=row, col=col, width=w), dict(bin=want)
    else:
        raise ValueError("unknown task")


def audit(record):
    task = record["task"]
    with tempfile.TemporaryDirectory() as tmp:
        p = Project(Path(tmp), expanded=record["arm"] == "r15")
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
