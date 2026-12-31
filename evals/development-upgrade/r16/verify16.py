"""Check model pairing and replay every request, code edit and CLI receipt offline."""
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import sys
import tempfile

from cases16 import OWNERS, REPAIRS
from project16 import HERE, Project
from models16 import MODELS, check_model
from evidence_gate import canonical, unique
from score16 import score
from trial16 import PINS, compare, outcome, trial


def positive(value):
    if type(value) is not int or value <= 0:
        raise ValueError("expected a positive integer")
    return value


def replay(record):
    task, arm, tier = record["task"], record["arm"], record["tier"]
    if task not in OWNERS or arm not in PINS or tier not in MODELS:
        raise ValueError("unknown assignment")
    try:
        run = trial(task, arm, tier, record["digest"], iter(record["calls"]))
    except StopIteration as exc:
        raise ValueError("missing response") from exc
    run.update(job=positive(record["job"]), position=positive(record["position"]),
               elapsed_ns=positive(record["elapsed_ns"]))
    if canonical(run) != canonical(record):
        raise ValueError("replay differs")
    return run


def costs(run):
    responses = [c["response"] for c in run["calls"]]
    counts = [(positive(c["prompt_eval_count"]), positive(c["eval_count"])) for c in responses]
    cut = 0 if run["task"] in REPAIRS else run["turns"][0]["end_call"]
    stages = [s for t in run["turns"] for s in t["stages"]]
    if len(stages) != len(counts):
        raise ValueError("missing stage")
    attempts = [a for s in stages for a in s["attempts"]]
    return dict(calls=len(counts), inputs=sum(x for x, _ in counts), outputs=sum(y for _, y in counts),
                tokens=sum(map(sum, counts)), retry_tokens=sum(map(sum, counts[cut:])),
                seconds=f"{run['elapsed_ns']/1e9:.3f}", builds=run["counts"]["builds"],
                batches=run["counts"]["batches"], test_inputs=run["counts"]["inputs"],
                attempts=len(attempts), invalid=sum("error" in a for a in attempts),
                rejected=sum(len(s["errors"]) for s in stages),
                truncated=sum(r.get("done_reason") != "stop" for r in responses),
                duplicates=sum(len(s["duplicates"]) for s in stages), suppressed=len(run["suppressed"]),
                staged=sum(len(s["kept"]) for s in stages),
                carried=sum(len(t["carried"]) for t in run["turns"]),
                joint=sum(len(t["joint"]) for t in run["turns"]),
                expressions=sum(s["mode"] == "expression" for s in stages),
                branches=sum(s["mode"] == "branches" for s in stages))


def effective(before, after):
    return before != after and all(a <= b for a, b in zip(before, after, strict=True))


def validate(record):
    run = replay(record)
    task, turns = run["task"], run["turns"]
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp))
        scores = [score(project, task)]
        for turn in turns:
            project.write(turn["files"])
            scores.append(score(project, task))
    receipts = [run["initial"]] + [t["receipts"] for t in turns]
    for a, b in zip(receipts, receipts[1:]):
        if compare(outcome(a), outcome(b))["lost"]:
            raise ValueError("lost a project pass")
    retry = range(1 if task in REPAIRS else 2, len(scores))
    local = all(outcome(receipts[-1]).values())
    fixed = local and scores[-1] == "111"
    return dict(tier=run["tier"], model=run["model"], sample="repair" if task in REPAIRS else "main",
                task=task, arm=run["arm"], job=run["job"], position=run["position"],
                **costs(run), initial=scores[0], first=scores[1], final=scores[-1],
                missed=scores[-1].count("0"), rounds=len(turns), retries=len(retry),
                retried=int(bool(retry)), effective=sum(effective(scores[i-1], scores[i]) for i in retry),
                same=sum(canonical(receipts[i]) == canonical(receipts[i-1]) for i in retry),
                lost=sum(a > b for x, y in zip(scores, scores[1:]) for a, b in zip(x, y)),
                retry_fixed=int(bool(retry) and fixed), stop=run["stop"],
                false_pass=int(local and not fixed), fixed=int(fixed))


def pair(records):
    expected = [(tier, task, arm) for tier in MODELS for task in OWNERS for arm in PINS]
    rows = {(r["tier"], r["task"], r["arm"]): r for r in records}
    if set(rows) != set(expected) or len(records) != len(expected):
        raise ValueError("missing or duplicated run")
    jobs, pins = {}, {}
    for tier, task, arm in expected:
        record = rows[tier, task, arm]
        check_model(tier, record["digest"])
        if record["model"] != MODELS[tier] or pins.setdefault(tier, record["digest"]) != record["digest"]:
            raise ValueError("mixed model versions")
        expected_first = "r15" if task in "ACS" else "r16"
        job = positive(record["job"])
        if jobs.setdefault((tier, task), job) != job or positive(record["position"]) != (1 if arm == expected_first else 2):
            raise ValueError("unpaired job or wrong order")
    if len(set(jobs.values())) != len(jobs) or len(set(pins.values())) != len(MODELS):
        raise ValueError("duplicate job or model")
    return [rows[k] for k in expected]


def archive():
    records = []
    for tier in MODELS:
        lines = (HERE / "raw" / (tier + ".jsonl")).read_text().splitlines()
        rows = [json.loads(line, object_pairs_hook=unique) for line in lines]
        if any(row["tier"] != tier for row in rows):
            raise ValueError("archive tier differs")
        records.extend(rows)
    return pair(records)


if __name__ == "__main__":
    records = archive()
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(validate, records))
    output = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys(), lineterminator="\n")
    output.writeheader()
    output.writerows(rows)
