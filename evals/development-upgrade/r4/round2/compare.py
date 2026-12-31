"""Reconcile the 7B paired R4 receipts. Does not run a model or any submitted code."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from round1.summarize import MUST, RISK, metrics, values
from round2.run import MODEL, OPTIONS, prompt_for

ARMS = ("R3", "candidate")
DIGEST = "dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364"


def validate(row, batch):
    task, arm = row["task"], row["arm"]
    if task not in RISK or arm not in ARMS or row["turn"] != batch:
        raise ValueError("Unknown assignment")
    receipt = row["receipt"]
    if (row["model"] != MODEL or receipt["model"] != MODEL or row["options"] != OPTIONS
            or row["version"] != "0.12.11" or row["digest"] != DIGEST):
        raise ValueError("Unexpected inference settings")
    bits, verdict = row["score"], row["verdict"]
    if not isinstance(bits, str) or len(bits) != 5 or not set(bits) <= set("01"):
        raise ValueError("Invalid five-bit score")
    if verdict not in ("ok", "veto", "partial") or not row["why"].strip():
        raise ValueError("Invalid disposition")
    if receipt["done"] is not True or not receipt["message"]["content"].strip():
        raise ValueError("Missing model output")
    reason = "length" if verdict == "partial" else "stop"
    if receipt["done_reason"] != reason:
        raise ValueError("Completion status mismatch")
    for count in (row["elapsed_ns"], receipt["prompt_eval_count"], receipt["eval_count"]):
        if type(count) is not int or count <= 0:
            raise ValueError("Missing measurement")
    passed = verdict == "ok" and bits.count("1") >= 4 and all(bits[int(i)-1] == "1" for i in MUST[task])
    if row["pass"] is not passed:
        raise ValueError("Pass inconsistent with score and veto")
    if bool(row.get("feedback")) != (batch == 0 and verdict == "ok" and not passed):
        raise ValueError("Unexpected or missing feedback")
    row["missed"] = [i for i in RISK[task] if bits[int(i)-1] == "0"]


def read(folder=HERE, check_prompts=False):
    rows = {}
    for batch, name in enumerate(("first.jsonl", "repair.jsonl")):
        for line in (folder / name).read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            validate(row, batch)
            task, arm = row["task"], row["arm"]
            key = task, arm, batch
            if key in rows:
                raise ValueError(f"Duplicate {key}")
            if batch:
                first = rows.get((task, arm, 0))
                if not first or first["prompt_sha256"] != row["prompt_sha256"]:
                    raise ValueError(f"Unmatched follow-up {key}")
            elif check_prompts:
                prompt = prompt_for(task, arm)
                if hashlib.sha256(prompt.encode()).hexdigest() != row["prompt_sha256"]:
                    raise ValueError(f"Incorrect prompt {key}")
            rows[key] = row
    expected = {(task, arm, 0) for task in RISK for arm in ARMS}
    expected.update((t, a, 1) for (t, a, b), row in rows.items() if b == 0 and row.get("feedback"))
    if set(rows) != expected:
        raise ValueError("Missing or extra requests")
    for attribute in ("job", "id"):
        if len({row[attribute] for row in rows.values()}) != len(rows):
            raise ValueError(f"Repeated {attribute}")
    return rows


def report(rows):
    pairs = {task for task in RISK if all(rows[task, a, 0]["verdict"] != "partial" for a in ARMS)}
    for arm in ARMS:
        total, paired = Counter(), Counter()
        for task in RISK:
            first = rows[task, arm, 0]
            repair = rows.get((task, arm, 1))
            stats = metrics(first, repair)
            stats["risks"] = len(RISK[task])
            stats["fixed"] = int(bool(repair and repair["pass"]))
            total.update(stats)
            if task in pairs:
                paired.update(stats)
            yield [arm, task, first["id"], first["score"],
                   repair["id"] if repair else "", repair["score"] if repair else ""], values(stats)
        if pairs:
            yield [arm, "paired", "", "", "", ""], values(paired)
        yield [arm, "attempted", "", "", "", ""], values(total)


def write_csv(rows, stream):
    writer = csv.writer(stream, lineterminator="\n")
    for n, (identity, data) in enumerate(report(rows)):
        if not n:
            writer.writerow(["arm", "task", "id", "score", "repair_id", "repair_score", *data.keys()])
        writer.writerow([*identity, *data.values()])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-prompts", action="store_true", help="Requires full local Git history")
    write_csv(read(check_prompts=parser.parse_args().check_prompts), sys.stdout)
