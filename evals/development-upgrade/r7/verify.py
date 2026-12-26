"""Recreate the files, requests, tests, independent scores and paired summary offline."""
import csv
from functools import partial
import json
from pathlib import Path
import sys
import tempfile

from fixtures import HERE, TASKS, observe, plan
from repair_loop import run
from score import risks
from trial import order, trial


def validate(row):
    task, arm = row["task"], row["arm"]
    calls = iter(row["calls"])
    rerun = trial(None, task, arm, calls)
    if next(calls, None) is not None or any(row[k] != rerun[k] for k in ("versions", "checks")):
        raise ValueError("unexpected call, candidate or test state")
    elapsed = row["elapsed_ns"]
    if type(elapsed) is not int or elapsed <= 0:
        raise ValueError("invalid elapsed time")
    prompt = completion = 0
    for call in row["calls"]:
        counts = call["usage"]
        a, b = counts["prompt_tokens"], counts["completion_tokens"]
        if (type(a) is not int or type(b) is not int or a <= 0 or b < 0
                or a + b != counts["total_tokens"] or call["finish"] not in ("stop", "length")):
            raise ValueError("invalid model usage")
        prompt += a
        completion += b
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        scores = []
        for files in rerun["versions"]:
            for name in TASKS[task][1]:
                (folder / name).write_text(files[name])
            scores.append(risks(folder, task))
        # Apply both plans to the same final bytes, without changing trial scores.
        decisions = {
            group: run(folder, plan(task, group == "r7"), partial(observe, folder, task),
                       None, retries=0)["ready"]
            for group in ("r6", "r7")
        }
    passed = all(s == "pass" for s in row["checks"][-1].values())
    if passed != decisions[arm]:
        raise ValueError("final replay decision changed")
    first, final = scores[0], scores[-1]
    return dict(task=task, arm=arm, calls=len(row["calls"]), input=prompt, output=completion,
                tokens=prompt + completion, seconds=f"{elapsed / 1e9:.3f}",
                tests=sum(map(len, row["checks"])), initial=first, final=final,
                missed=final.count("0"), retry=len(scores) - 1,
                unchanged=int(len(scores) == 2 and row["versions"][0] == row["versions"][1]),
                fixed=int(first != "111" and final == "111"),
                regressed=sum(i == "1" and j == "0" for i, j in zip(first, final)),
                local_pass=int(passed), false_pass=int(passed and final != "111"),
                basic=int(decisions["r6"]), expanded=int(decisions["r7"]))


def write(records, stream):
    if [(r["task"], r["arm"]) for r in records] != list(order()):
        raise ValueError("missing, duplicate or reordered pair")
    rows = [validate(r) for r in records]
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    write([json.loads(line) for line in (HERE / "results.jsonl").read_text().splitlines()], sys.stdout)
