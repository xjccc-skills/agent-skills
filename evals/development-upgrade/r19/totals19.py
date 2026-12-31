"""One unweighted outcome per trial. Never pool duplicate measurements silently."""
from collections import defaultdict
import csv

from replay19 import HERE, archive, costs, effective, write
from metrics16 import MEASURES


def audit(rows, records):
    for row, r in zip(rows, records, strict=True):
        for k in ("tier", "task", "arm", "repeat", "model", "position", "stop", "job"):
            if str(row[k]) != str(r.get(k, "")):
                raise ValueError("assignment mismatch")
        for k, value in costs(r).items():
            if str(row[k]) != str(value):
                raise ValueError("cost differs")
        states = row["history"].split("/")
        rounds = len(r["turns"])
        if (len(states) != rounds + 1 or rounds != int(row["rounds"])
                or any(len(v) != 5 or set(v)-set("01") for v in states)
                or [states[0], states[1], states[-1]] != ["00000", row["first"], row["final"]]):
            raise ValueError("invalid score history")
        first = all(x["passed"] for x in r["turns"][0]["receipts"]) and states[1] == "11111"
        fixed = row["stop"] == "passed" and states[-1] == "11111"
        expected = dict(retries=rounds-1, retried=rounds>1, first_fixed=first, fixed=fixed,
                        effective=sum(effective(a,b) for a,b in zip(states[1:-1], states[2:], strict=True)),
                        missed=states[-1].count("0"), false_pass=row["stop"] == "passed" and not fixed,
                        retry_fixed=rounds>1 and fixed, split=len(r["turns"][0]["stages"]) == 3,
                        repeated=sum(len(s["repeated"]) for t in r["turns"] for s in t["stages"]),
                        lost=sum(x>y for a,b in zip(states,states[1:]) for x,y in zip(a,b,strict=True)))
        if any(int(row[k]) != v for k, v in expected.items()):
            raise ValueError("score differs")
        yield dict(row, nanos=r["elapsed_ns"])


def aggregate(rows):
    for tier in [*dict.fromkeys(x["tier"] for x in rows), "all"]:
        for arm in dict.fromkeys(x["arm"] for x in rows):
            selected = [r for r in rows if r["arm"] == arm and tier in ("all", r["tier"])]
            if not selected:
                continue
            sums = {k: sum(int(r[k]) for r in selected) for k in MEASURES + ("first_fixed", "repeated", "split")}
            paired = defaultdict(dict)
            for r in selected:
                series = paired[r["tier"], r["task"]]
                if int(r["repeat"]) in series:
                    raise ValueError("duplicate measurement")
                series[int(r["repeat"])] = int(r["fixed"])
            seconds = sum(r["nanos"] for r in selected) / 1e9
            fixed = sums["fixed"]
            yield dict(tier=tier, arm=arm, runs=len(selected), **sums,
                       seconds=f"{seconds:.3f}", ineffective=sums["retries"]-sums["effective"],
                       unit_tokens=round(sums["tokens"]/fixed, 2) if fixed else "",
                       unit_seconds=round(seconds/fixed, 3) if fixed else "",
                       repeat_pairs=sum(len(v) >= 2 for v in paired.values()),
                       all_repeats_fixed=sum(len(v) >= 2 and all(v.values()) for v in paired.values()))


if __name__ == "__main__":
    with (HERE / "summary.csv").open() as f:
        write(list(aggregate(list(audit(list(csv.DictReader(f)), archive())))))
