"""Check three-way assignments and rescore without inference. Requires a full Git checkout."""
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import product
import json
from pathlib import Path
import sys
import tempfile

from print_cases import OWNERS, REPAIRS
from print_project import Project, HERE
from accept18 import score
from trial18 import PINS, MODELS, trial
from models18 import check_model
from verify16 import costs, effective, positive
from evidence_gate import canonical, unique
from candidate_guard import compare
from trial15 import outcome

from schedule18 import sequence


def pair(records):
    expected = list(product(MODELS, OWNERS, PINS))
    rows = {(r["tier"], r["task"], r["arm"]): r for r in records}
    if len(records) != len(expected) or set(rows) != set(expected):
        raise ValueError("missing or duplicated assignment")
    jobs = {}
    for tier, task, arm in expected:
        r = rows[tier, task, arm]
        check_model(tier, r["digest"])
        if MODELS[tier] != r["model"]:
            raise ValueError("model mismatch")
        order = sequence(task, tier)
        job = positive(r["job"])
        if (jobs.setdefault((tier, task), job) != job or r["order"] != "-".join(order)
                or positive(r["position"]) != order.index(arm) + 1):
            raise ValueError("job or sequence mismatch")
    if len(set(jobs.values())) != len(jobs):
        raise ValueError("job reused")
    return [rows[k] for k in expected]


def archive():
    rows = []
    for tier in MODELS:
        lines = (HERE / "raw" / f"{tier}.jsonl").read_text().splitlines()
        for line in lines:
            row = json.loads(line, object_pairs_hook=unique)
            if row["tier"] != tier:
                raise ValueError("archive mismatch")
            rows.append(row)
    return pair(rows)


def replay(record):
    try:
        run = trial(record["task"], record["arm"], record["tier"], record["digest"], iter(record["calls"]))
    except StopIteration as exc:
        raise ValueError("missing response") from exc
    run.update(job=positive(record["job"]), position=positive(record["position"]), order=record["order"],
               elapsed_ns=positive(record["elapsed_ns"]))
    if canonical(run) != canonical(record):
        raise ValueError("replay mismatch")
    return run


def validate(record):
    run = replay(record)
    task, turns = run["task"], run["turns"]
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp))
        scores = [score(project, task)]
        if scores != [dict(A="00000", B="00000", R="10110", T="11000")[task]]:
            raise ValueError("starting project differs")
        originals = project.files(task)
        for turn in turns:
            if task in REPAIRS:
                frozen = set(OWNERS[task]) - {"capacity", "Delay", "publish"}
                if any(turn["files"][k] != originals[k] for k in frozen):
                    raise ValueError("verified sibling changed")
            project.write(turn["files"])
            scores.append(score(project, task))
    receipts = [run["initial"]] + [t["receipts"] for t in turns]
    for a, b in zip(receipts, receipts[1:]):
        if compare(outcome(a), outcome(b))["lost"]:
            raise ValueError("lost a public pass")
    retry = range(1 if task in REPAIRS else 2, len(scores))
    local = all(outcome(receipts[-1]).values())
    fixed = local and scores[-1] == "11111"
    first_fixed = int(all(outcome(receipts[1]).values()) and scores[1] == "11111")
    return dict(first_fixed=first_fixed, tier=run["tier"], model=run["model"], sample="repair" if task in REPAIRS else "main",
                task=task, arm=run["arm"], order=run["order"], job=run["job"], position=run["position"],
                **costs(run), initial=scores[0], first=scores[1], final=scores[-1], history="/".join(scores),
                missed=scores[-1].count("0"), rounds=len(turns), retries=len(retry), retried=int(bool(retry)),
                effective=sum(effective(scores[i-1], scores[i]) for i in retry),
                same=sum(canonical(receipts[i]) == canonical(receipts[i-1]) for i in retry),
                lost=sum(a > b for x, y in zip(scores, scores[1:]) for a, b in zip(x, y, strict=True)),
                retry_fixed=int(bool(retry) and fixed), stop=run["stop"],
                false_pass=int(local and not fixed), fixed=int(fixed))


def write(rows):
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    records = archive()
    with ProcessPoolExecutor(max_workers=3) as pool:
        write(list(pool.map(validate, records)))
