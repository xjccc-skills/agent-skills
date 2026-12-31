"""Check complete pairs, reconstruct each request and score every version offline."""
import csv
import json
from pathlib import Path
import sys
import tempfile

from cases9 import HERE, TASKS
from score9 import risks
from trial9 import PINS, trial


def measurements(calls):
    counts = dict(prompt_eval_count=0, eval_count=0, prompt_eval_duration=0, eval_duration=0)
    for call in calls:
        for field in counts:
            value = call["response"][field]
            if type(value) is not int or value <= 0:
                raise ValueError(f"invalid {field}")
            counts[field] += value
    return counts


def classify(task, versions, initial, score):
    scores = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for files in [initial, *versions]:
            if files.keys() != initial.keys():
                raise ValueError("unexpected candidate paths")
            for name in initial:
                (folder / name).write_text(files[name])
            scores.append(score(folder, task))
    return scores


def validate(record):
    task, arm = record["task"], record["arm"]
    if task not in TASKS or arm not in PINS:
        raise ValueError("unknown assignment")
    return replay_and_score(record, trial, TASKS[task][1], risks)


def replay_and_score(record, driver, initial, score):
    task, arm = record["task"], record["arm"]
    if type(record["elapsed_ns"]) is not int or record["elapsed_ns"] <= 0:
        raise ValueError("invalid duration")
    calls = iter(record["calls"])
    try:
        candidate = driver(task, arm, calls)
    except StopIteration as exc:
        raise ValueError("missing response") from exc
    candidate.update(elapsed_ns=record["elapsed_ns"], job=record["job"])
    if next(calls, None) is not None or candidate != record:
        raise ValueError("replay differs")
    counts = measurements(candidate["calls"])
    inputs, outputs = counts["prompt_eval_count"], counts["eval_count"]
    versions = candidate["versions"]
    scores = classify(task, versions, initial, score)
    before, first, final = scores[0], scores[1], scores[-1]
    local = all(v == "pass" for v in candidate["checks"][-1].values())
    return dict(sample="repeat" if task == "H" else "new", task=task, arm=arm, job=record["job"],
                calls=len(candidate["calls"]), inputs=inputs, outputs=outputs, tokens=inputs + outputs,
                seconds=f"{record['elapsed_ns'] / 1e9:.3f}",
                prompt_s=f"{counts['prompt_eval_duration'] / 1e9:.3f}",
                output_s=f"{counts['eval_duration'] / 1e9:.3f}",
                tests=sum(map(len, candidate["checks"])), initial=before, first=first, final=final,
                missed=final.count("0"), rounds=len(versions),
                unchanged=sum(a == b for a, b in zip([initial, *versions], versions)),
                stopped=int(candidate["stopped"] == "unchanged"),
                regressed=sum(a > b for a, b in zip(before, final)),
                lost_on_second=sum(a > b for a, b in zip(first, final)),
                false_pass=int(local and final != "111"), fixed=int(local and final == "111"))


def write(records, stream):
    pairs = {(r["task"], r["arm"]): r for r in records}
    jobs = {r["job"] for r in records}
    expected = [(task, arm) for task in TASKS for arm in PINS]
    if (set(expected) != pairs.keys() or len(records) != len(expected) or len(jobs) != len(records)
            or any(type(job) is not int or job <= 0 for job in jobs)):
        raise ValueError("missing or duplicated trial")
    rows = [validate(pairs[k]) for k in expected]
    writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    write([json.loads(line) for line in (HERE / "results.jsonl").read_text().splitlines()], sys.stdout)
