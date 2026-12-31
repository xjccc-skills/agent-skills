"""Verify R5 receipts, replay the local projects and emit one CSV. No network or model calls."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys
import tempfile

from run import HERE, MODEL, DIGEST, OPTIONS, TASKS, conduct

ARMS = ("before", "after")


def validate(row):
    if (row["arm"] not in ARMS or row["task"] not in TASKS or row["model"] != MODEL
            or row["digest"] != DIGEST or row["options"] != OPTIONS or row["version"] != "0.12.11"):
        raise ValueError("unexpected assignment or runtime")
    for turn in row["turns"]:
        measures = [turn["elapsed_ns"]]
        for call in turn["calls"]:
            measures.extend(call["response"][k] for k in ("prompt_eval_count", "eval_count"))
        if any(type(m) is not int or m <= 0 for m in measures):
            raise ValueError("missing measurement")
    # Feed only original model outputs into a fresh host. Rebuild requests, file
    # snapshots, test results, feedback, and grades rather than trusting the CSV.
    replay = iter(c for turn in row["turns"] for c in turn["calls"])
    with tempfile.TemporaryDirectory() as tmp:
        actual = conduct(Path(tmp), row["task"], row["arm"], replay)
    if next(replay, None) is not None:
        raise ValueError("extra inference")
    for saved, fresh in zip(row["turns"], actual, strict=True):
        fresh["elapsed_ns"] = saved["elapsed_ns"]
        if fresh != saved:
            raise ValueError(f"replay mismatch for job {row['job']}")


def read(path=HERE / "results.jsonl"):
    rows, jobs = {}, set()
    for line in path.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        key = row["arm"], row["task"]
        if key in rows or row["job"] in jobs:
            raise ValueError("duplicate assignment or job")
        rows[key] = row
        jobs.add(row["job"])
    if set(rows) != {(arm, task) for arm in ARMS for task in TASKS}:
        raise ValueError("incomplete comparison")
    for row in rows.values():
        validate(row)
    return rows


def metrics(turns):
    first, final = turns[0]["grade"], turns[-1]["grade"]
    before, after = first["bits"], final["bits"]
    cost = Counter(tasks=1, passed=int(first["passed"]), points=before.count("1"),
                   misses=before[:3].count("0"), claims_wrong=int(before[3] == "0"),
                   false_pass=len(first["false_pass"]), premature=int(first["premature"]),
                   repairs=len(turns)-1, fixed=int(not first["passed"] and final["passed"]),
                   corrected=sum(a < b for a, b in zip(before, after)),
                   regressed=sum(a > b for a, b in zip(before, after)),
                   final_misses=after[:3].count("0"), final_passed=int(final["passed"]),
                   final_false_pass=len(final["false_pass"]), final_premature=int(final["premature"]))
    for index, prefix in enumerate(("", "extra_")):
        turn = turns[index] if index < len(turns) else {}
        responses = [c["response"] for c in turn.get("calls", [])]
        cost[prefix+"input"] = sum(r["prompt_eval_count"] for r in responses)
        cost[prefix+"output"] = sum(r["eval_count"] for r in responses)
        cost[prefix+"tokens"] = cost[prefix+"input"] + cost[prefix+"output"]
        cost[prefix+"ns"] = turn.get("elapsed_ns", 0)
        cost[prefix+"requests"] = len(responses)
        cost[prefix+"tests"] = len(turn.get("receipts", {}))
    cost["total_tokens"] = cost["tokens"] + cost["extra_tokens"]
    cost["total_ns"] = cost["ns"] + cost["extra_ns"]
    return cost


def write_csv(rows, stream):
    writer = csv.writer(stream, lineterminator="\n")
    header = True
    for arm in ARMS:
        total = Counter()
        for task in (*TASKS, "total"):
            if task == "total":
                identity, stats = [arm, task, "", "", ""], total
            else:
                row = rows[arm, task]
                turns = row["turns"]
                identity = [arm, task, row["job"], turns[0]["grade"]["bits"], turns[-1]["grade"]["bits"]]
                stats = metrics(turns)
                total.update(stats)
            if header:
                writer.writerow(["arm", "task", "job", "first_bits", "final_bits",
                                 *(k.removesuffix("ns")+"seconds" if k.endswith("_ns") or k == "ns" else k
                                   for k in stats)])
                header = False
            writer.writerow([*identity, *(round(v/1e9, 3) if k.endswith("_ns") or k == "ns" else v
                                          for k, v in stats.items())])


if __name__ == "__main__":
    write_csv(read(), sys.stdout)
