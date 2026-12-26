"""Replay frozen R11 responses with real CLI checks and independent scoring."""
import csv
import json
from pathlib import Path
import sys
import tempfile

from parcel11 import HERE, OWNERS, install, path
from evidence_gate import canonical, unique
from score11 import GROUPS, score
from trial11 import PINS, trial


def positive(value):
    if type(value) is not int or value <= 0:
        raise ValueError("expected positive integer")
    return value


def replay(record):
    task, arm = record["task"], record["arm"]
    if task not in OWNERS or arm not in PINS:
        raise ValueError("unrecognized assignment")
    try:
        run = trial(task, arm, iter(record["calls"]))
    except StopIteration as exc:
        raise ValueError("missing response") from exc
    run.update(job=positive(record["job"]), elapsed_ns=positive(record["elapsed_ns"]))
    if canonical(run) != canonical(record):
        raise ValueError("replay differs")
    return run


def grade_versions(task, turns):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "parcel"
        install(folder)
        scores = [score(folder, task)]
        for turn in turns:
            for owner in OWNERS[task]:
                path(folder, owner).write_text(turn["files"][owner])
            scores.append(score(folder, task))
        return scores


def evidence_metrics(task, turns):
    def counts(data):
        if task != "C" or data is None:
            return "", ""
        expected = {x["hall"]: y for group in GROUPS["C"] for _, x, y in group}
        if data.keys() != expected.keys():
            raise ValueError("incomplete decisions")
        errors = [key for key in expected if data[key] != expected[key]]
        return len(errors), sum(data[k] == "ok" for k in errors)

    initial, first_yes = counts(turns[0]["claims"])
    last, last_yes = counts(turns[-1]["claims"])
    final, final_yes = counts(json.loads(turns[-1]["files"]["audit"]) if task == "C" else None)
    return dict(first_claim_errors=initial, first_false_ok=first_yes, last_claim_errors=last,
                last_false_ok=last_yes, saved_errors=final, saved_false_ok=final_yes)


def validate(record):
    run = replay(record)
    task, turns, calls = run["task"], run["turns"], run["calls"]
    scores = grade_versions(task, turns)
    last = turns[-1]
    receipts = [run["initial"]] + [t["receipts"] for t in turns]
    retry = range(1 if task == "R" else 2, len(scores))
    local = not last["rejected"] and all(r["passed"] for r in last["receipts"])
    fixed = local and scores[-1] == "111"
    inputs = sum(positive(c["response"]["prompt_eval_count"]) for c in calls)
    outputs = sum(positive(c["response"]["eval_count"]) for c in calls)
    return dict(sample="repair" if task == "R" else "main", task=task, arm=run["arm"], job=run["job"],
                calls=len(calls), inputs=inputs, outputs=outputs, tokens=inputs + outputs,
                seconds=f"{run['elapsed_ns'] / 1e9:.3f}", tests=sum(map(len, receipts)),
                initial=scores[0], first=scores[1], final=scores[-1], missed=scores[-1].count("0"),
                rounds=len(turns), retries=len(retry), retried=int(bool(retry)),
                same=sum(canonical(receipts[i]) == canonical(receipts[i-1]) for i in retry),
                no_gain=sum(scores[i].count("1") <= scores[i-1].count("1") for i in retry),
                lost=sum(a > b for i in retry for a, b in zip(scores[i-1], scores[i])),
                retry_fixed=int(bool(retry) and fixed), rejected=sum(len(t["rejected"]) for t in turns),
                stop=run["stopped"], false_pass=int(local and not fixed), fixed=int(fixed),
                **evidence_metrics(task, turns))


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
