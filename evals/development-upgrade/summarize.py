"""Recount the two archived, independent smoke tests without calling a model."""

import csv
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read_json(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def read_answers(name, cases, variants, model):
    expected = [(case["id"], variant) for i, case in enumerate(cases)
                for variant in (variants if i % 2 == 0 else variants[::-1])]
    rows = [json.loads(line) for line in (HERE / name).read_text(encoding="utf-8").splitlines()]
    if [(r["case"], r["variant"]) for r in rows] != expected or len(set(expected)) != len(expected):
        raise ValueError(f"{name}: unexpected, missing or repeated trial")
    for row in rows:
        r = row["response"]
        if (r["model"] != model or r["done"] is not True or r["done_reason"] not in ("stop", "length")
                or not r["message"]["content"].strip() or "error" in row):
            raise ValueError(f"{name}: incomplete response for {row['case']}")
        elapsed = row["wall_seconds"]
        if type(elapsed) not in (float, int) or not math.isfinite(elapsed) or elapsed < 0:
            raise ValueError(f"{name}: invalid elapsed time for {row['case']}")
        counts = [r[k] for k in ("prompt_eval_count", "prompt_eval_cached_count", "eval_count")]
        if any(type(n) is not int or n < 0 for n in counts) or counts[1] > counts[0]:
            raise ValueError(f"{name}: inconsistent usage")
    return rows


def report(rows, variants, points, maximum):
    for variant in variants:
        group = [r for r in rows if r["variant"] == variant]
        score = sum(points[(r["case"], variant)] for r in group)
        inputs, cached, outputs = (sum(r["response"][k] for r in group)
                                   for k in ("prompt_eval_count", "prompt_eval_cached_count", "eval_count"))
        elapsed = sum(r["wall_seconds"] for r in group)
        capped = sum(r["response"]["done_reason"] == "length" for r in group)
        print(f"{variant}: {score}/{maximum}, requests={len(group)}, capped={capped}, input={inputs}, "
              f"cached={cached}, uncached={inputs-cached}, output={outputs}, wall={elapsed:.3f}s")


def main():
    protocol = read_json("protocol.json")
    cases = read_json("cases.json")
    arms = ("old", "new")
    rows = read_answers("raw.jsonl", cases, arms, protocol["request"]["model"])
    points = {}
    with (HERE / "scoring.tsv").open(encoding="utf-8", newline="") as file:
        for item in csv.DictReader(file, delimiter="\t"):
            key = item["case"], item["variant"]
            scores = [item["criterion_1"], item["criterion_2"]]
            if key in points or not set(scores) <= {"0", "1"} or not item["evidence"].strip():
                raise ValueError(f"Invalid rating for {key}")
            points[key] = sum(map(int, scores))
    if set(points) != {(r["case"], r["variant"]) for r in rows} or any(len(c["rubric"]) != 2 for c in cases):
        raise ValueError("Ratings do not cover the two criteria per answer")
    report(rows, arms, points, 2 * len(cases))

    routing = read_json("routing.json")
    arms = ("descriptions", "rules")
    rows = read_answers("routing-raw.jsonl", routing["cases"], arms, routing["settings"]["model"])
    expected = {c["id"]: c["expected"] for c in routing["cases"]}
    choices = routing["settings"]["format"]["properties"]["choice"]["enum"]
    points = {}
    for r in rows:
        choice = json.loads(r["response"]["message"]["content"])["choice"]
        if choice not in choices or expected[r["case"]] not in choices:
            raise ValueError(f"Unknown skill combination for {r['case']}")
        key = r["case"], r["variant"]
        points[key] = int(choice == expected[r["case"]])
        if not points[key]:
            print(f"{key}: chose {choice}, expected {expected[r['case']]}")
    report(rows, arms, points, len(expected))


if __name__ == "__main__":
    main()
