"""Rebuild candidate trials and score every retained file version offline."""
import csv
import json
from pathlib import Path
import sys
import tempfile

from theater12 import HERE, OWNERS, install, path
from candidate_guard import compare
from evidence_gate import canonical, unique
from score12 import GROUPS, score
from trial12 import PINS, passed, trial


def positive(value):
    if type(value) is not int or value <= 0:
        raise ValueError("expected positive integer")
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


def grade_versions(task, turns):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "theater"
        install(folder)
        scores = [score(folder, task)]
        for turn in turns:
            for owner in OWNERS[task]:
                path(folder, owner).write_text(turn["files"][owner])
            scores.append(score(folder, task))
        return scores


def evidence(task, turns):
    if task != "C":
        return dict(claim_errors="", false_ok="", saved_errors="", saved_false_ok="")
    expected = {x["hall"]: y for group in GROUPS["C"] for _, x, y in group}

    def count(data):
        if data is None:
            return "", ""
        if data.keys() != expected.keys():
            raise ValueError("incomplete decisions")
        errors = [k for k in expected if expected[k] != data[k]]
        return len(errors), sum(data[k] == "ok" for k in errors)

    raw, yes = count(turns[0]["claims"])
    saved, saved_yes = count(json.loads(turns[-1]["files"]["audit"]))
    return dict(claim_errors=raw, false_ok=yes, saved_errors=saved, saved_false_ok=saved_yes)


def costs(run):
    turns = run["turns"]
    stages = [s for t in turns for s in t["stages"].values()]
    attempts = [a for stage in stages for a in stage["attempts"]]
    common = len(run["initial"]) * (len(turns) + 1)
    preflight = sum(len(a["result"]) for a in attempts)
    rollback = sum(t["rolled_back"] for t in turns) * len(run["initial"])
    handoffs = 0
    if run["task"] == "T":
        prior = run["initial"]
        rejected = {}
        for turn in turns:
            bad = {r["target"] for r in prior if not r["passed"]} | set(rejected)
            handoffs += "read" in bad or bad == {"flow"}
            prior, rejected = turn["receipts"], turn["rejected"]
    counts = [(positive(c["response"]["prompt_eval_count"]), positive(c["response"]["eval_count"]))
              for c in run["calls"]]
    first_retry = 0 if run["task"] == "R" else turns[0]["end_call"]
    return dict(calls=len(counts), inputs=sum(x for x, _ in counts), outputs=sum(y for _, y in counts),
                tokens=sum(map(sum, counts)), retry_tokens=sum(map(sum, counts[first_retry:])),
                seconds=f"{run['elapsed_ns'] / 1e9:.3f}", common=common, preflight=preflight, rollback=rollback,
                handoffs=handoffs, tests=common + preflight + rollback + handoffs, candidates=len(attempts),
                extra_candidates=len(attempts)-len(stages),
                alternative_kept=sum(bool(s["chosen"]) for t in turns if not t["rolled_back"]
                                     for s in t["stages"].values()),
                candidate_regressions=sum(a["lost"] > 0 for a in attempts),
                execution_errors=sum(a["error"] is not None for a in attempts))


def validate(record):
    run = replay(record)
    task, turns = run["task"], run["turns"]
    scores = grade_versions(task, turns)
    last = turns[-1]
    receipts = [run["initial"]] + [t["receipts"] for t in turns]
    lost_public = sum(len(compare(passed(a), passed(b))["lost"]) for a, b in zip(receipts, receipts[1:]))
    if run["arm"] == "r12" and lost_public:
        raise ValueError("guard failed to preserve a public pass")
    retry = range(1 if task == "R" else 2, len(scores))
    local = not last["rejected"] and all(r["passed"] for r in last["receipts"])
    fixed = local and scores[-1] == "111"
    return dict(sample="repair" if task == "R" else "main", task=task, arm=run["arm"], job=run["job"],
                **costs(run), initial=scores[0], first=scores[1], final=scores[-1], missed=scores[-1].count("0"),
                rounds=len(turns), retries=len(retry), retried=int(bool(retry)),
                same=sum(canonical(receipts[i]) == canonical(receipts[i-1]) for i in retry),
                improved=sum(scores[i].count("1") > scores[i-1].count("1") for i in retry),
                lost=sum(a > b for i in retry for a, b in zip(scores[i-1], scores[i])), lost_public=lost_public,
                retry_fixed=int(bool(retry) and fixed), rejected=sum(len(t["rejected"]) for t in turns),
                stop=run["stopped"], false_pass=int(local and not fixed), fixed=int(fixed),
                **evidence(task, turns))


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
