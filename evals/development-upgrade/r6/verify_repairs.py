"""Replay R6 from preserved responses, without invoking a model. Requires pinned Git blobs."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys
import tempfile

from repair import ARMS, CASES, HERE, collect, run, starter


def validate(row):
    if (row["model"] != run.MODEL or row["digest"] != run.DIGEST or row["options"] != run.OPTIONS
            or row["version"] != "0.12.11" or row["arm"] not in ARMS or row["task"] not in CASES):
        raise ValueError("unexpected model, runtime or task")
    turn = row["turn"]
    counts = [turn["elapsed_ns"], row["job"]]
    for call in turn["calls"]:
        counts.extend(call["response"][k] for k in ("prompt_eval_count", "eval_count"))
    if any(type(n) is not int or n <= 0 for n in counts):
        raise ValueError("invalid measurement")
    calls = iter(turn["calls"])
    with tempfile.TemporaryDirectory() as tmp:
        replayed = collect(Path(tmp), row["task"], row["arm"], calls)
    replayed["elapsed_ns"] = turn["elapsed_ns"]
    if next(calls, None) is not None or replayed != turn:
        raise ValueError("replay differs from stored turn")


def load(path=HERE / "results.jsonl"):
    rows, jobs = {}, set()
    for line in path.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        key = row["arm"], row["task"]
        if key in rows or row["job"] in jobs:
            raise ValueError("duplicate job or task")
        jobs.add(row["job"])
        rows[key] = row
    if set(rows) != {(arm, task) for arm in ARMS for task in CASES}:
        raise ValueError("unpaired comparison")
    for row in rows.values():
        validate(row)
    return rows


def metrics(task, turn):
    grade = turn["grade"]
    prior = starter(task)["grade"]["bits"][:3]
    current = grade["bits"][:3]
    calls = [c["response"] for c in turn["calls"]]
    inputs = sum(c["prompt_eval_count"] for c in calls)
    outputs = sum(c["eval_count"] for c in calls)
    return Counter(attempts=1, requests=len(calls), inputs=inputs, outputs=outputs,
                   tokens=inputs+outputs, ns=turn["elapsed_ns"], tests=len(turn["receipts"]),
                   missed=current.count("0"), corrected=sum(a < b for a, b in zip(prior, current)),
                   regressed=sum(a > b for a, b in zip(prior, current)),
                   wrong_status=int(grade["bits"][3] == "0"), false_pass=len(grade["false_pass"]),
                   premature=int(grade["premature"]), points=grade["bits"].count("1"),
                   passed=int(grade["passed"]), unresolved=int(not grade["passed"]))


def write(rows, stream):
    writer = csv.writer(stream, lineterminator="\n")
    first = True
    for arm in ARMS:
        total = Counter()
        for task in (*CASES, "total"):
            if task == "total":
                identity, counts = [arm, task, "", ""], total
            else:
                row = rows[arm, task]
                counts = metrics(task, row["turn"])
                total.update(counts)
                identity = [arm, task, row["job"], row["turn"]["grade"]["bits"]]
            if first:
                writer.writerow(["arm", "task", "job", "bits",
                                 *("seconds" if k == "ns" else k for k in counts)])
                first = False
            writer.writerow([*identity, *(round(v/1e9, 3) if k == "ns" else v for k, v in counts.items())])


if __name__ == "__main__":
    write(load(), sys.stdout)
