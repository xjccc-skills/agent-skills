"""Sum original nanoseconds and report both directions separately."""
from collections import defaultdict
import csv
from itertools import product

from replay17 import HERE, MODELS, ORDERS, PINS, REPAIRS, archive, costs, effective, write
from metrics16 import MEASURES


def progress(row):
    """Check the score history before summing net groups across retry rounds."""
    states = row["history"].split("/")
    if (len(states) != int(row["rounds"])+1 or len(states) < 2
            or any(len(v) != 4 or set(v)-set("01") for v in states)
            or [states[0], states[1], states[-1]] != [row["initial"], row["first"], row["final"]]):
        raise ValueError("invalid score history")
    repair = row["task"] in REPAIRS
    start = 0 if repair else 1
    steps = list(zip(states[start:-1], states[start+1:], strict=True))
    if (len(steps) != int(row["retries"]) or sum(effective(*p) for p in steps) != int(row["effective"])
            or row["sample"] != ("repair" if repair else "main")):
        raise ValueError("retry count differs")
    return states[-1].count("1") - states[start].count("1")


def audited():
    with (HERE / "summary.csv").open() as f:
        rows = list(csv.DictReader(f))
    for row, r in zip(rows, archive(), strict=True):
        for k in ("tier", "task", "arm", "order", "model", "position", "job", "stop"):
            if row[k] != str(r[k]):
                raise ValueError("assignment mismatch")
        for k, value in costs(r).items():
            if row[k] != str(value):
                raise ValueError("cost differs")
        if (int(row["missed"]) != row["final"].count("0") or
                int(row["fixed"]) != int(row["stop"] == "passed" and row["final"] == "1111")):
            raise ValueError("score differs")
        first = int(all(x["passed"] for x in r["turns"][0]["receipts"]) and row["first"] == "1111")
        if int(row["first_fixed"]) != first:
            raise ValueError("first pass differs")
        row["net"] = progress(row)
        row["nanos"] = r["elapsed_ns"]
    return rows


def group(rows, tier, sample, order, arm):
    selected = [r for r in rows if r["arm"] == arm and tier in ("all", r["tier"])
                and sample in ("all", r["sample"]) and order in ("all", r["order"])]
    sums = {k: sum(int(r[k]) for r in selected) for k in MEASURES}
    paired = defaultdict(list)
    for r in selected:
        paired[r["tier"], r["task"]].append(int(r["fixed"]))
    both = sum(sum(xs) == 2 for xs in paired.values()) if order == "all" else ""
    elapsed = sum(r["nanos"] for r in selected)
    fixed = sums["fixed"]
    return dict(tier=tier, sample=sample, order=order, arm=arm, runs=len(selected),
                first_fixed=sum(int(r["first_fixed"]) for r in selected),
                first_groups=sum(r["first"].count("1") for r in selected),
                unit_tokens=round(sums["tokens"]/fixed, 2) if fixed else "",
                unit_seconds=round(elapsed/1e9/fixed, 3) if fixed else "",
                both_fixed=both, retry_net=sum(r["net"] for r in selected), **sums, seconds=f"{elapsed / 1e9:.3f}",
                ineffective=sums["retries"]-sums["effective"])


if __name__ == "__main__":
    data = audited()
    groups = product([*MODELS, "all"], ["all", "main", "repair"], ["all", *ORDERS], PINS)
    write([group(data, *settings) for settings in groups])
