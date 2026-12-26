"""Post-run diagnostic for rejected local declarations. No generated edits or new calls."""
import json
from pathlib import Path
import tempfile

from cases14 import TS, probes
from project14 import HERE, Project, normalize
from score14 import score
from audit14 import sweep
from evidence_gate import unique


def inspect(record):
    task = record["task"]
    start = 0
    prior = {}
    for turn in record["turns"]:
        calls = record["calls"][start:turn["end_call"]]
        for stage, call in zip(turn["stages"], calls, strict=True):
            if not any("error" in a for a in stage["attempts"]):
                continue
            if len(stage["owners"]) != 1:
                continue
            owner = stage["owners"][0]
            if owner not in TS:
                continue
            answer = json.loads(call["response"]["message"]["content"], object_pairs_hook=unique)
            code, _ = normalize(owner, answer[owner])
            if "let " not in code:
                continue
            with tempfile.TemporaryDirectory() as tmp:
                p = Project(Path(tmp), allow_local_let=True)
                p.write(prior)
                p.write({owner: code})
                checks = p.check(probes(task))
                extra = list(sweep(task))
                failures = sum(not r["passed"] for i in range(0, len(extra), 64)
                               for r in p.check(extra[i:i+64]))
                print(task, record["arm"], owner, "project", sum(r["passed"] for r in checks),
                      len(checks), "independent", score(p, task), "extra failures", failures, len(extra))
        prior = turn["files"]
        start = turn["end_call"]


if __name__ == "__main__":
    for line in (HERE / "results.jsonl").read_text().splitlines():
        inspect(json.loads(line, object_pairs_hook=unique))
