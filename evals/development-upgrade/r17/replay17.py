"""Check both directions and rescore without inference. Requires a full Git checkout."""
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import product
import json
from pathlib import Path
import sys
import tempfile

from transit_cases import OWNERS, REPAIRS
from transit_project import Project, HERE
from accept17 import score
from trial17 import PINS, MODELS, trial
from models17 import check_model
from verify16 import costs, effective, positive
from evidence_gate import canonical, unique
from candidate_guard import compare
from trial15 import outcome

ORDERS = ("forward", "reverse")


def pair(records):
    expected = list(product(MODELS, OWNERS, ORDERS, PINS))
    rows = {(r["tier"], r["task"], r["order"], r["arm"]): r for r in records}
    if len(records) != len(expected) or set(rows) != set(expected):
        raise ValueError("missing or duplicated assignment")
    jobs, weights = {}, {}
    for tier, task, order, arm in expected:
        r = rows[tier, task, order, arm]
        check_model(tier, r["digest"])
        if MODELS[tier] != r["model"] or weights.setdefault(tier, r["digest"]) != r["digest"]:
            raise ValueError("model mismatch")
        first = "r16b" if order == "forward" else "r17"
        job = positive(r["job"])
        if (jobs.setdefault((tier, task, order), job) != job
                or positive(r["position"]) != (1 if arm == first else 2)):
            raise ValueError("job or sequence mismatch")
    if len(set(weights.values())) != len(MODELS):
        raise ValueError("identical model weights")
    if len(set(jobs.values())) != len(jobs):
        raise ValueError("job reused")
    return [rows[k] for k in expected]


def archive():
    rows = []
    for tier, order in product(MODELS, ORDERS):
        lines = (HERE / "raw" / f"{tier}-{order}.jsonl").read_text().splitlines()
        for line in lines:
            row = json.loads(line, object_pairs_hook=unique)
            if (row["tier"], row["order"]) != (tier, order):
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
        if scores != [dict(A="0000", B="0000", R="1100", T="0110")[task]]:
            raise ValueError("starting project differs")
        originals = project.files(task)
        for turn in turns:
            if task in REPAIRS:
                frozen = set(OWNERS[task]) - {"showTrip", "slack"}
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
    fixed = local and scores[-1] == "1111"
    first_fixed = int(all(outcome(receipts[1]).values()) and scores[1] == "1111")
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
