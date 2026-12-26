"""Deterministically reconstruct prompts, edits and both sets of scores."""
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import product
import json
from pathlib import Path
import sys
import tempfile

from engine19 import ARMS, MODELS, PINS, VERSION, OWNERS, Project, HERE, sequence, trial, compare, outcome
from evidence_gate import canonical, unique
from verify16 import costs, effective, positive
from accept19 import score


def pair(records):
    expected = list(product(MODELS, OWNERS, [1, 2], ARMS))
    rows = {(r["tier"], r["task"], r["repeat"], r["arm"]): r for r in records}
    if len(records) != len(expected) or set(rows) != set(expected):
        raise ValueError("missing or duplicated assignment")
    jobs = {}
    for tier, task, repeat, arm in expected:
        r = rows[tier, task, repeat, arm]
        if (MODELS[tier], PINS[tier], VERSION) != (r["model"], r["digest"], r["version"]):
            raise ValueError("model or runtime mismatch")
        order = sequence(task, list(MODELS).index(tier), positive(r["repeat"]))
        job = positive(r["job"])
        if (jobs.setdefault((tier, task, repeat), job) != job
                or positive(r["position"]) != order.index(arm) + 1):
            raise ValueError("job or sequence mismatch")
    if len(set(jobs.values())) != len(jobs):
        raise ValueError("job reused")
    return [rows[k] for k in expected]


def archive():
    rows = []
    for tier in MODELS:
        for line in (HERE / "raw" / f"{tier}.jsonl").read_text().splitlines():
            record = json.loads(line, object_pairs_hook=unique)
            if record["tier"] != tier:
                raise ValueError("archive mismatch")
            rows.append(record)
    return pair(rows)


def replay(record):
    if record["arm"] not in ARMS or record["task"] not in OWNERS:
        raise ValueError("unknown assignment")
    try:
        run = trial(record["task"], record["arm"], record["model"], record["digest"],
                    record["version"], iter(record["calls"]))
    except StopIteration as exc:
        raise ValueError("missing response") from exc
    run.update(tier=record["tier"], repeat=positive(record["repeat"]), position=positive(record["position"]),
               elapsed_ns=positive(record["elapsed_ns"]))
    if "job" in record:
        run["job"] = positive(record["job"])
    if canonical(run) != canonical(record):
        raise ValueError("replay mismatch")
    return run


def validate(record):
    run = replay(record)
    task, turns = run["task"], run["turns"]
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp))
        scores = [score(project, task)]
        if scores != ["00000"]:
            raise ValueError("starting project differs")
        for turn in turns:
            project.write(turn["files"])
            scores.append(score(project, task))
    receipts = [run["initial"]] + [t["receipts"] for t in turns]
    for a, b in zip(receipts, receipts[1:]):
        if compare(outcome(a), outcome(b))["lost"]:
            raise ValueError("lost a public pass")
    retry = range(2, len(scores))
    local = all(outcome(receipts[-1]).values())
    fixed = local and scores[-1] == "11111"
    first_fixed = int(all(outcome(receipts[1]).values()) and scores[1] == "11111")
    return dict(tier=run["tier"], model=run["model"], task=task, arm=run["arm"], repeat=run["repeat"],
                job=run.get("job", ""), position=run["position"], **costs(run),
                initial=scores[0], first=scores[1], final=scores[-1], history="/".join(scores),
                missed=scores[-1].count("0"), rounds=len(turns), retries=len(retry), retried=int(bool(retry)),
                effective=sum(effective(scores[i-1], scores[i]) for i in retry),
                same=sum(canonical(receipts[i]) == canonical(receipts[i-1]) for i in retry),
                lost=sum(a > b for x, y in zip(scores, scores[1:]) for a, b in zip(x, y, strict=True)),
                repeated=sum(len(s["repeated"]) for t in turns for s in t["stages"]),
                split=int(len(turns[0]["stages"]) == 3),
                retry_fixed=int(bool(retry) and fixed), stop=run["stop"],
                false_pass=int(local and not fixed), first_fixed=first_fixed, fixed=int(fixed))


def write(rows, stream=None):
    writer = csv.DictWriter(stream or sys.stdout, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    records = archive()
    with ProcessPoolExecutor(max_workers=3) as pool:
        write(list(pool.map(validate, records)))
