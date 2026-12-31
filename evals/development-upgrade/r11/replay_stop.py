"""Retrospective only. Count requests after the first repeated result and rejection."""
import json

from parcel11 import OWNERS
from verify11 import HERE, grade_versions, replay
from trial11 import outcomes
from repair_loop import repeated_attempt


def compare(row):
    run = replay(row)
    turns = run["turns"]
    for index, (a, b) in enumerate(zip(turns, turns[1:]), 1):
        if not repeated_attempt(outcomes(a["receipts"]), outcomes(b["receipts"]),
                                previous_rejections=a["rejected"], rejections=b["rejected"]):
            continue
        if index + 1 == len(turns):
            break
        # No job runs beyond three rounds. Reconstruct only the last round's owners.
        owners = OWNERS[run["task"]]
        bad = {r["target"] for r in b["receipts"] if not r["passed"]} | set(b["rejected"])
        count = len(owners) if bad == {"flow"} else len(bad.intersection(owners))
        if index != 1 or len(turns) != 3 or count <= 0:
            raise ValueError("unexpected third-round workload")
        responses = [c["response"] for c in run["calls"][-count:]]
        tokens = sum(r["prompt_eval_count"] + r["eval_count"] for r in responses)
        _, earlier, final = grade_versions(run["task"], [b, turns[-1]])
        return run["task"], count, tokens, earlier, final


if __name__ == "__main__":
    for line in (HERE / "results.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["arm"] == "r11" and (result := compare(row)):
            print(*result)
