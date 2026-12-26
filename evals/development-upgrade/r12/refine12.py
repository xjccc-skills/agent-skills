"""Post-trial diagnostic. Reuse first typed decisions, never call the model."""
import csv
import json
from pathlib import Path
import sys
import tempfile

from theater12 import HERE, OWNERS, check, install, path, public, snapshot
from candidate_guard import refine
from decisions12 import DOMAINS, compile_rule, fields
from output_contract import decode
from trial12 import LIMIT, passed
from verify12 import grade_versions, replay


def diagnostic(record):
    run = replay(record)
    task = run["task"]
    owner, = OWNERS[task]
    turns = run["turns"]
    i = next((i for i, t in enumerate(turns) if t["stages"].get(owner, {}).get("mode") == "choices"), None)
    if i is None:
        return None
    stage = turns[i]["stages"][owner]
    calls = run["calls"]
    proposal = decode(calls[i]["response"]["message"]["content"], fields(owner))
    tests = public(task)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "theater"
        install(folder)
        target = path(folder, owner)
        if i:
            target.write_text(turns[i-1]["files"][owner])
        original = target.read_text()

        def evaluate(decision):
            try:
                target.write_text(compile_rule(owner, decision))
                rows = check(folder, tests)
                return None if any("error" in r for r in rows) else passed(rows)
            finally:
                target.write_text(original)

        result = refine(proposal, DOMAINS[owner], passed(check(folder, tests)), evaluate, limit=LIMIT)
        if result["choice"] is not None:
            target.write_text(compile_rule(owner, result["choice"]))
        candidate = {"files": snapshot(folder, task)}
        final = passed(check(folder, tests))
        if result["checks"] != final:
            raise ValueError("retained candidate differs")
    _, prior, new = grade_versions(task, [turns[i], candidate])
    later = calls[i+1:] if all(final.values()) and new == "111" else []
    return dict(task=task, job=run["job"], original_candidates=len(stage["attempts"]),
                revised_candidates=result["attempts"], original_pass=sum(r["passed"] for r in turns[i]["receipts"]),
                revised_pass=sum(final.values()), total=len(tests), original_score=prior, revised_score=new,
                later_calls=len(later), later_tokens=sum(c["response"]["prompt_eval_count"] +
                                                      c["response"]["eval_count"] for c in later))


if __name__ == "__main__":
    records = [json.loads(line) for line in (HERE / "results.jsonl").read_text().splitlines()]
    rows = [d for r in records if r["arm"] == "r12" and r["task"] in "ABDR" and (d := diagnostic(r))]
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
