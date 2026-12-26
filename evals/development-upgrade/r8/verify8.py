"""Reproduce prompts and files from native responses, then score in a separate pass."""
import csv
import json
from pathlib import Path
import sys
import tempfile

from cases8 import HERE, TASKS
from score8 import risks
from trial8 import PINS, trial


def validate(row):
    task, arm = row["task"], row["arm"]
    if task not in TASKS or arm not in PINS:
        raise ValueError("unknown assignment")
    if type(row["elapsed_ns"]) is not int or row["elapsed_ns"] <= 0:
        raise ValueError("invalid duration")
    calls = iter(row["calls"])
    try:
        rerun = trial(task, arm, calls)
    except StopIteration as exc:
        raise ValueError("missing response") from exc
    rerun.update(elapsed_ns=row["elapsed_ns"], job=row["job"])
    if next(calls, None) is not None or row != rerun:
        raise ValueError("replay differs")
    measurements = [c["response"] for c in rerun["calls"]]
    counts = [r[k] for r in measurements for k in ("prompt_eval_count", "eval_count")]
    if any(type(n) is not int or n <= 0 for n in counts):
        raise ValueError("invalid token count")

    initial = TASKS[task][1]
    versions = [initial, *rerun["versions"]]
    scores = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for files in versions:
            for name in initial:
                (folder / name).write_text(files[name])
            scores.append(risks(folder, task))
    local = all(state == "pass" for state in rerun["checks"][-1].values())
    before, final = scores[0], scores[-1]
    return dict(task=task, arm=arm, job=row["job"], calls=len(measurements),
                inputs=sum(counts[::2]), outputs=sum(counts[1::2]), tokens=sum(counts),
                seconds=f"{row['elapsed_ns'] / 1e9:.3f}", tests=sum(map(len, rerun["checks"])),
                initial=before, first=scores[1], final=final, missed=final.count("0"),
                rounds=len(versions) - 1, unchanged=sum(a == b for a, b in zip(versions, versions[1:])),
                stopped=int(row["stopped"] == "unchanged"),
                recovered=sum(a < b for a, b in zip(before, final)),
                regressed=sum(a > b for a, b in zip(before, final)),
                lost_on_second=sum(a > b for a, b in zip(scores[1], final)),
                false_pass=int(local and final != "111"), fixed=int(local and final == "111"))


def write(records, stream):
    keys = {(r["task"], r["arm"]) for r in records}
    jobs = {r["job"] for r in records}
    if (len(keys) != len(records) or len(jobs) != len(records)
            or any(type(job) is not int or job <= 0 for job in jobs)
            or keys != {(t, arm) for t in TASKS for arm in PINS}):
        raise ValueError("incomplete or duplicated pairs")
    rows = [validate(r) for r in sorted(records, key=lambda r: (r["task"], r["arm"]))]
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    write([json.loads(line) for line in (HERE / "results.jsonl").read_text().splitlines()], sys.stdout)
