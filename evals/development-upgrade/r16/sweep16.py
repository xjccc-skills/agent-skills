"""Supplementary integration-only boundary sweep, never used during model selection."""
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import product
import json
from pathlib import Path
import sys
import tempfile

from verify16 import archive
from project16 import Project


def cases(task):
    if task == "A":
        for saved, pages, width in product((None, -1, 0, 1, 3, 7, 20), (1, 2, 6, 12), (1, 2, 5, 20)):
            first = 1 if not saved or saved < 1 else min(saved, pages)
            shown = list(range(first, pages+1))[:width]
            yield "window", dict(saved=saved, pages=pages, width=width), dict(first=shown[0], last=shown[-1])
    elif task == "B":
        for minutes, idle, bonus in product((0, 1, 9, 10, 11, 39, 60), (0, 1, 10, 15, 61), (False, True)):
            active = minutes-idle if minutes > idle else 0
            tens, _ = divmod(active, 10)
            yield "reading", dict(minutes=minutes, idle=idle, bonus=bonus), dict(active=active, points=tens*(2 if bonus else 1))
    elif task == "C":
        for version, seen, online, n, blocked in product((0, 4), (None, 0, 4, 8), (False, True), (0, 1, 10), (False, True)):
            ok = online and version == seen and not blocked and n > 0
            yield ("borrow", dict(expected=version, observed=seen, online=online, copies=n, blocked=blocked),
                   dict(borrow=ok))
    elif task == "R":
        for actual, grace, waived in product(range(6, 23), (0, 1, 4), (False, True)):
            days = len(range(10+grace, actual))
            cost = 0 if waived else len(range(days)[:5])*20
            yield "returnBook", dict(due=10, actual=actual, grace=grace, waived=waived), dict(days=days, cost=cost)
    elif task == "S":
        for total, played in product((0, 1, 3, 7, 25, 100, 121), (0, 1, 2, 7, 22, 29, 105, 122)):
            want = divmod(100*min(total, played), total)[0] if total else None
            yield "player", dict(total=total, played=played), dict(remaining=max(total-played, 0), percent=want)
    elif task == "T":
        for page, span, count in product(range(1, 15), (1, 3, 5, 8), (0, 1, 3, 7)):
            chapter = len(range(0, page, span))
            yield "chapter", dict(page=page, span=span, count=count), dict(chapter=chapter if chapter <= count else None)
    else:
        raise ValueError("unknown task")


def run(row):
    checks = list(cases(row["task"]))
    failed = []
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp))
        project.write(row["turns"][-1]["files"])
        for i in range(0, len(checks), 64):
            batch = checks[i:i+64]
            try:
                failed.extend(r for r in project.check(batch) if not r["passed"])
            except ValueError:
                for check in batch:
                    try:
                        failed.extend(r for r in project.check([check]) if not r["passed"])
                    except ValueError as exc:
                        failed.append(dict(target=check[0], sample=check[1], error=str(exc)))
    return (row["tier"], row["task"], row["arm"], len(checks), len(failed),
            json.dumps(failed[0], separators=(",", ":")) if failed else "")


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["tier", "task", "arm", "cases", "failed", "first_failure"])
    with ProcessPoolExecutor(max_workers=3) as pool:
        writer.writerows(pool.map(run, archive()))
