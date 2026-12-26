"""Reconstruct requests, files and CLI receipts before scoring the ten jobs offline."""
import csv
import json
from pathlib import Path
import sys
import tempfile

from library10 import HERE, OWNERS, install, path, snapshot
from evidence_gate import canonical, unique
from score10 import score
from trial10 import PINS, trial


def positive(value):
    if type(value) is not int or value <= 0:
        raise ValueError("expected positive integer")
    return value


def replay(row):
    task, arm = row["task"], row["arm"]
    if task not in OWNERS or arm not in PINS:
        raise ValueError("unknown assignment")
    calls = iter(row["calls"])
    try:
        run = trial(task, arm, calls)
    except StopIteration as exc:
        raise ValueError("missing response") from exc
    run.update(job=positive(row["job"]), elapsed_ns=positive(row["elapsed_ns"]))
    if canonical(run) != canonical(row):
        raise ValueError("replay differs")
    return run


def validate(row):
    run = replay(row)
    task, turns, calls = run["task"], run["turns"], run["calls"]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "library"
        install(folder)
        previous = snapshot(folder, task)
        before = score(folder, task)
        scores, unchanged = [], 0
        for turn in turns:
            files = turn["files"]
            unchanged += files == previous
            for owner in OWNERS[task]:
                path(folder, owner).write_text(files[owner])
            scores.append(score(folder, task))
            previous = files
    first, final = scores[0], scores[-1]
    last = turns[-1]
    retried = len(turns) == 2
    same_outcomes = canonical(turns[0]["receipts"]) == canonical(last["receipts"])
    local = not last["rejected"] and all(r["passed"] for r in last["receipts"])
    inputs = sum(positive(c["response"]["prompt_eval_count"]) for c in calls)
    outputs = sum(positive(c["response"]["eval_count"]) for c in calls)
    return dict(task=task, arm=run["arm"], job=run["job"], calls=len(calls),
                inputs=inputs, outputs=outputs, tokens=inputs + outputs,
                seconds=f"{run['elapsed_ns'] / 1e9:.3f}",
                tests=len(run["initial"]) + sum(len(t["receipts"]) for t in turns),
                initial=before, first=first, final=final, missed=final.count("0"),
                rounds=len(turns), unchanged=unchanged,
                retry_same_results=int(retried and same_outcomes),
                retry_gained=sum(a < b for a, b in zip(first, final)),
                rejected=sum(len(t["rejected"]) for t in turns),
                execution_errors=sum(any("error" in r for r in t["receipts"]) for t in turns),
                regressed=sum(a > b for a, b in zip(before, final)),
                lost_on_second=sum(a > b for a, b in zip(first, final)),
                false_pass=int(local and final != "111"), fixed=int(local and final == "111"))


def write(records, stream):
    pairs = {(r["task"], r["arm"]): r for r in records}
    expected = [(task, arm) for task in OWNERS for arm in PINS]
    if (pairs.keys() != set(expected) or len(records) != len(expected)
            or len({positive(r["job"]) for r in records}) != len(records)):
        raise ValueError("missing or duplicated trial")
    rows = [validate(pairs[k]) for k in expected]
    writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    lines = (HERE / "results.jsonl").read_text().splitlines()
    write([json.loads(line, object_pairs_hook=unique) for line in lines], sys.stdout)
