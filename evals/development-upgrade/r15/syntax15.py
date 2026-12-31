"""Compare both compiler policies on identical initial responses. No new requests."""
import csv
import json
from pathlib import Path
import sys
import tempfile

from cases15 import OWNERS, probes
from project15 import HERE, Project, normalize
from evidence_gate import unique
from score15 import score


def evaluate(row, expanded):
    task = row["task"]
    sources = {}
    for call in row["calls"][:row["turns"][0]["end_call"]]:
        raw = json.loads(call["response"]["message"]["content"], object_pairs_hook=unique)
        for key, body in raw.items():
            owner = key.removesuffix("_body")
            if owner not in OWNERS[task] or owner in sources:
                raise ValueError("unexpected first response")
            try:
                sources[owner] = normalize(owner, body, expanded=expanded)[0]
            except ValueError as exc:
                return ("rejected", str(exc))
    if set(sources) != set(OWNERS[task]):
        raise ValueError("missing first response")
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp), expanded=expanded)
        project.write(sources)
        try:
            results = project.check(probes(task))
            return ("passed" if all(x["passed"] for x in results) else "failed", score(project, task))
        except ValueError as exc:
            return ("rejected", str(exc))


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["task", "arm", "old_project", "old_score_or_reason", "new_project", "new_score_or_reason"])
    for line in (HERE / "results.jsonl").read_text().splitlines():
        record = json.loads(line, object_pairs_hook=unique)
        writer.writerow([record["task"], record["arm"], *evaluate(record, False), *evaluate(record, True)])
