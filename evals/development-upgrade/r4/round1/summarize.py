"""Recompute R4 arm-level and task-level metrics using only archived native receipts."""
from collections import Counter
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = ("空白", "R2", "R3")
# Positions in the frozen five-bit R4 rubric, numbered from 1.
RISK = {"K2": "2", "M7": "123", "R6": "23", "Q4": "234", "T9": "234"}
MUST = {"K2": "124", "M7": "1234", "R6": "125", "Q4": "1234", "T9": "234"}


def read(directory=HERE):
    records = {}
    lines = [(turn, line) for turn, name in enumerate(("first.jsonl", "repair.jsonl"))
             for line in (directory / name).read_text(encoding="utf-8").splitlines()]
    for batch, line in lines:
        row = json.loads(line)
        task, group, turn = row["task"], row["arm"], row["turn"]
        key = task, group, turn
        if key in records or task not in RISK or group not in ARMS or turn != batch:
            raise ValueError(f"Invalid or duplicate assignment: {key}")
        if turn and row["prompt_sha256"] != records[task, group, 0]["prompt_sha256"]:
            raise ValueError(f"Changed prompt: {key}")
        receipt, bits = row["receipt"], row["score"]
        if len(bits) != 5 or not set(bits) <= set("01") or row["verdict"] not in ("veto", "ok", "partial"):
            raise ValueError(f"Invalid score: {key}")
        if receipt["model"] != row["model"] or row["model"] != "qwen2.5-coder:1.5b":
            raise ValueError(f"Unexpected model: {key}")
        if not receipt["done"] or not receipt["message"]["content"].strip():
            raise ValueError(f"Missing output: {key}")
        if (receipt["done_reason"] == "stop") != (row["verdict"] != "partial"):
            raise ValueError(f"Completion mismatch: {key}")
        for value in (row["elapsed_ns"], receipt["prompt_eval_count"], receipt["eval_count"]):
            if type(value) is not int or value <= 0:
                raise ValueError(f"Invalid measurement: {key}")
        row["missed"] = [i for i in RISK[task] if bits[int(i) - 1] == "0"]
        passed = row["verdict"] == "ok" and bits.count("1") >= 4 and all(
            bits[int(i) - 1] == "1" for i in MUST[task]
        )
        if passed != row["pass"]:
            raise ValueError(f"Pass mismatch: {key}")
        records[key] = row

    expected = {(task, arm, 0) for task in RISK for arm in ARMS}
    if not expected.issubset(records):
        raise ValueError("Missing first turn")
    for task, arm, _ in list(expected):
        row = records[task, arm, 0]
        eligible = row["verdict"] == "ok" and not row["pass"]
        if eligible != bool(row.get("feedback")):
            raise ValueError(f"Feedback mismatch: {row['id']}")
        if eligible:
            expected.add((task, arm, 1))
    if set(records) != expected:
        raise ValueError("Unexpected or missing follow-up")
    if len({row["id"] for row in records.values()}) != len(records):
        raise ValueError("Duplicate answer ID")
    if len({(r["digest"], r["version"], json.dumps(r["options"], sort_keys=True))
            for r in records.values()}) != 1:
        raise ValueError("Mixed runtime or model configurations")
    return records


def metrics(first, repair):
    receipt = first["receipt"]
    final = repair or first
    extra = repair["receipt"] if repair else {}
    return Counter(
        input=receipt["prompt_eval_count"], output=receipt["eval_count"],
        tokens=receipt["prompt_eval_count"] + receipt["eval_count"],
        ns=first["elapsed_ns"], points=first["score"].count("1"),
        passed=int(first["pass"]), missed=len(first["missed"]),
        veto=int(first["verdict"] == "veto"), partial=int(first["verdict"] == "partial"),
        repairs=int(repair is not None),
        extra_tokens=extra.get("prompt_eval_count", 0) + extra.get("eval_count", 0),
        extra_ns=repair["elapsed_ns"] if repair else 0,
        final_passed=int(final["pass"]), final_missed=len(final["missed"]),
    )


def report(records):
    common = {task for task in RISK
              if all(records[task, arm, 0]["verdict"] != "partial" for arm in ARMS)}
    for arm in ARMS:
        total = Counter()
        matched = Counter()
        for task in RISK:
            first = records[task, arm, 0]
            repair = records.get((task, arm, 1))
            result = metrics(first, repair)
            total.update(result)
            if task in common:
                matched.update(result)
            yield [arm, task, first["id"], first["score"],
                   repair["id"] if repair else "", repair["score"] if repair else ""], result
        yield [arm, "共同完整题", "", "", "", ""], matched
        yield [arm, "全部尝试", "", "", "", ""], total


def values(stats):
    row = {k: round(v / 1e9, 3) if k in ("ns", "extra_ns") else v
           for k, v in stats.items()}
    row["seconds"] = row.pop("ns")
    row["extra_seconds"] = row.pop("extra_ns")
    row["total_tokens"] = row["tokens"] + row["extra_tokens"]
    row["total_seconds"] = round((stats["ns"] + stats["extra_ns"]) / 1e9, 3)
    return row


if __name__ == "__main__":
    import sys
    writer = csv.writer(sys.stdout, lineterminator="\n")
    for n, (identity, stats) in enumerate(report(read())):
        data = values(stats)
        if n == 0:
            writer.writerow(["arm", "task", "id", "score", "repair_id", "repair_score", *data.keys()])
        writer.writerow([*identity, *data.values()])
