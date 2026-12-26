"""Supplementary comparisons. Never add the two diagnostic controls to new-task totals."""
import csv
import json
import sys

from cases9 import HERE
import price_score
import recovery9
import score9
import verify9


def score(folder, task):
    return price_score.risks(folder) if task == "F" else score9.risks(folder, task)


def validate(row):
    task = row["task"]
    if task not in recovery9.EXTRA or row["arm"] not in ("parts", "r9"):
        raise ValueError("unexpected recovery assignment")
    _, initial, _ = recovery9.setup(task)
    result = verify9.replay_and_score(row, recovery9.trial, initial, score)
    result["sample"] = "transfer" if task == "F" else "diagnostic"
    return result


def write(main, extra, stream):
    keys = [("H", "parts"), ("D", "parts"), ("F", "r9"), ("F", "parts")]
    rows = {(r["task"], r["arm"]): r for r in extra}
    jobs = {r["job"] for r in extra}
    if (len(jobs) != len(extra) or len(extra) != len(keys) or rows.keys() != set(keys)
            or any(type(j) is not int or j <= 0 for j in jobs) or jobs & {r["job"] for r in main}):
        raise ValueError("invalid supplementary trials")
    results = []
    for task, arm in keys:
        if task != "F":
            prior, = (r for r in main if r["task"] == task and r["arm"] == "r9")
            results.append(dict(verify9.validate(prior), sample="reused"))
        results.append(validate(rows[task, arm]))
    writer = csv.DictWriter(stream, fieldnames=results[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)


if __name__ == "__main__":
    def read(name):
        return [json.loads(line) for line in (HERE / name).read_text().splitlines()]

    write(read("results.jsonl"), read("recovery.jsonl"), sys.stdout)
