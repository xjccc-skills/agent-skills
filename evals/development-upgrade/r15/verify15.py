"""Reconstruct both applications, replay requests, then run independent acceptance."""
import csv
import json
from pathlib import Path
import sys
import tempfile

from cases15 import OWNERS, REPAIRS
from project15 import HERE, Project
from evidence_gate import canonical, unique
from score15 import GROUPS, score
from trial15 import PINS, compare, outcome, trial


def positive(value):
    if type(value) is not int or value <= 0:
        raise ValueError("expected a positive integer")
    return value


def replay(record):
    task, arm = record["task"], record["arm"]
    if task not in OWNERS or arm not in PINS:
        raise ValueError("unknown assignment")
    try:
        run = trial(task, arm, iter(record["calls"]))
    except StopIteration as exc:
        raise ValueError("missing response") from exc
    run.update(job=positive(record["job"]), elapsed_ns=positive(record["elapsed_ns"]))
    if canonical(run) != canonical(record):
        raise ValueError("replay differs")
    return run


def independent(run):
    scores = []
    task = run["task"]
    errors, false_ok = "", ""
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp), expanded=run["arm"] == "r15")
        scores.append(score(project, task))
        for turn in run["turns"]:
            project.write(turn["files"])
            scores.append(score(project, task))
        if task == "C":
            checks = project.check([p for group in GROUPS["C"] for p in group])
            errors = sum(not x["passed"] for x in checks)
            false_ok = sum(not x["passed"] and x["result"] == "clear" for x in checks)
    return scores, errors, false_ok


def costs(run):
    counts = [(positive(c["response"]["prompt_eval_count"]), positive(c["response"]["eval_count"]))
              for c in run["calls"]]
    cut = 0 if run["task"] in REPAIRS else run["turns"][0]["end_call"]
    stages = [s for t in run["turns"] for s in t["stages"]]
    if len(stages) != len(counts):
        raise ValueError("missing stage")
    candidates = [a for s in stages for a in s["attempts"]]
    return dict(calls=len(counts), inputs=sum(x for x, _ in counts), outputs=sum(y for _, y in counts),
                tokens=sum(map(sum, counts)), retry_tokens=sum(map(sum, counts[cut:])),
                seconds=f"{run['elapsed_ns'] / 1e9:.3f}", builds=run["counts"]["builds"],
                batches=run["counts"]["batches"],
                test_inputs=run["counts"]["inputs"],
                candidates=len(candidates), invalid=sum("error" in a for a in candidates),
                wrapped=sum(len(s["wrapped"]) for s in stages),
                rejected=sum(len(s["errors"]) for s in stages),
                duplicates=sum(len(s["duplicates"]) for s in stages),
                skipped=sum(len(s["skipped"]) for s in stages),
                suppressed=len(run["suppressed"]),
                rewrites=sum(p["strategy"] != "initial" for s in stages for p in s["plans"].values()),
                joint_rollback=sum(bool(t["rolled_back"]) for t in run["turns"]))


def effective(before, after):
    return "1" in after and before != after and all(a <= b for a, b in zip(before, after, strict=True))


def validate(record):
    run = replay(record)
    task, turns = run["task"], run["turns"]
    scores, errors, false_ok = independent(run)
    rows = [run["initial"]] + [t["receipts"] for t in turns]
    for a, b in zip(rows, rows[1:]):
        if compare(outcome(a), outcome(b))["lost"]:
            raise ValueError("lost a project pass")
    retry = range(1 if task in REPAIRS else 2, len(scores))
    local = all(outcome(rows[-1]).values())
    fixed = local and scores[-1] == "111"
    return dict(sample="repair" if task in REPAIRS else "main", task=task, arm=run["arm"], job=run["job"],
                **costs(run), initial=scores[0], first=scores[1], final=scores[-1], missed=scores[-1].count("0"),
                rounds=len(turns), retries=len(retry), retried=int(bool(retry)),
                same=sum(canonical(rows[i]) == canonical(rows[i-1]) for i in retry),
                effective=sum(effective(scores[i-1], scores[i]) for i in retry),
                improved=sum(scores[i].count("1") > scores[i-1].count("1") for i in retry),
                lost=sum(a > b for old, new in zip(scores, scores[1:]) for a, b in zip(old, new)),
                retry_fixed=int(bool(retry) and fixed), stop=run["stop"],
                false_pass=int(local and not fixed), fixed=int(fixed), evidence_errors=errors, false_ok=false_ok)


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
