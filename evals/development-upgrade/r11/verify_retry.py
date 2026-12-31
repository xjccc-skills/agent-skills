"""Reconstruct each alternative second request from the archived first attempt."""
import csv
import json
import sys

from retry11 import HERE, TASKS, original, retry
from evidence_gate import canonical, unique
from verify11 import grade_versions, positive, replay


def metrics(call, version, score):
    response = call["response"]
    tokens = positive(response["prompt_eval_count"]) + positive(response["eval_count"])
    passed = not version["rejected"] and all(r["passed"] for r in version["receipts"])
    return dict(tokens=tokens, api_s=f"{positive(response['total_duration']) / 1e9:.3f}",
                rejected=len(version["rejected"]), score=score, fixed=int(passed and score == "111"))


def compare(record):
    row = replay(original(record["task"]))
    try:
        rerun = retry(row, iter(record["calls"]))
    except StopIteration as exc:
        raise ValueError("missing diagnostic response") from exc
    rerun.update(elapsed_ns=positive(record["elapsed_ns"]), job=positive(record["job"]))
    if canonical(rerun) != canonical(record):
        raise ValueError("diagnostic replay differs")
    first, second = row["turns"][:2]
    _, baseline, prior, new = grade_versions(row["task"], [first, second, rerun])
    result = dict(task=row["task"], source=row["job"], job=record["job"], first=baseline,
                  diagnostic_s=f"{record['elapsed_ns'] / 1e9:.3f}")
    for prefix, call, version, value in [("original", row["calls"][1], second, prior),
                                         ("alternative", rerun["calls"][0], rerun, new)]:
        for name, v in metrics(call, version, value).items():
            result[prefix + "_" + name] = v
    return result


def write(records, stream):
    if (sorted(r["task"] for r in records) != sorted(TASKS)
            or len({positive(r["job"]) for r in records}) != len(TASKS)):
        raise ValueError("incomplete diagnostic")
    rows = [compare(r) for r in sorted(records, key=lambda r: r["task"])]
    writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    lines = (HERE / "retry.jsonl").read_text().splitlines()
    write([json.loads(line, object_pairs_hook=unique) for line in lines], sys.stdout)
