"""Post-run diagnostics. Never change the scored archive or query a model."""
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from project13 import HERE, OWNERS, TS, Project, location, source
from cases13 import probes
from evidence_gate import canonical, unique
from score13 import score
from trial13 import restore, select, trial


def uncached(record):
    # Keep the same policy, answers and final check, changing only reuse.
    with patch("trial13.Project", side_effect=lambda path, _: Project(path, False)):
        other = trial(record["task"], record["arm"], iter(record["calls"]))
    counts = other["counts"]
    other.update(counts=record["counts"], job=record["job"], elapsed_ns=record["elapsed_ns"])
    if canonical(other) != canonical(record):
        raise ValueError("disabling reuse changed trial behavior")
    return counts


def unwrap(owner, body):
    header = (HERE / location(owner)).read_text().splitlines()[0].removeprefix("export ")
    if not body.startswith(header):
        return body
    inner = body[len(header):]
    if owner in TS:
        if not inner.endswith("}"):
            raise ValueError("incomplete declaration")
        return inner[:-1].strip()
    return inner


def first_edit(record):
    # Compare existing first-round proposals only. Later prompts might change.
    edits = {}
    turn = record["turns"][0]
    if turn["reused"]:
        edits["feed"] = (HERE / "previous.py").read_text()
    for call in record["calls"][:turn["end_call"]]:
        answer = json.loads(call["response"]["message"]["content"], object_pairs_hook=unique)
        for owner, body in answer.items():
            edits[owner] = source(owner, unwrap(owner, body))
    task = record["task"]
    if set(edits) != set(OWNERS[task]):
        raise ValueError("missing first edit")
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp), True)
        restore(project, edits)
        project.check(task, probes(task))
        return score(project, task)


def compare_selection(record):
    tests = probes("R")
    first = record["calls"][0]["response"]["message"]["content"]
    changes = {k: source(k, v) for k, v in json.loads(first, object_pairs_hook=unique).items()}
    for adaptive in (False, True):
        with tempfile.TemporaryDirectory() as tmp:
            project = Project(Path(tmp), True)
            rows = project.check("R", tests)
            result = select(project, "R", rows, tests, changes, adaptive)
            print("adaptive", adaptive, "attempts", len(result["attempts"]), "score", score(project, "R"))


def large_price(record):
    # Outside the preregistered set. A float conversion can round an odd integer up.
    price = 2**53 + 3
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp), True)
        restore(project, record["turns"][-1]["files"])
        print(project.check("R", [("rate", dict(price=price, junior=True), price // 2)])[0])


if __name__ == "__main__":
    for line in (HERE / "results.jsonl").read_text().splitlines():
        row = json.loads(line, object_pairs_hook=unique)
        print(row["task"], row["arm"], "first unwrapped", first_edit(row))
        if row["arm"] == "r13":
            print(row["task"], "without cache", uncached(row))
            if row["task"] == "R":
                compare_selection(row)
                large_price(row)
