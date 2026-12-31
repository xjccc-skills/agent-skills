"""Offline replay of existing R5 decisions. The gate never sees judge results."""
import csv
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
R5 = HERE.parent / "r5"
GATE = HERE.parents[2] / "development-delivery/skills/development-delivery/scripts"
sys.path[:0] = [str(GATE), str(R5)]
import evidence_gate as gate
from cases import TASKS
from project import result
from run import check, SUITES


def rule(task, files, sample, expected, config="R5"):
    return dict(target=task, config=config, files=files, input=sample, expected=expected)


def measured(files, task, sample, sender=False):
    try:
        return result(files, task, sample, sender=sender)
    except (SyntaxError, ValueError, TypeError, ArithmeticError, KeyError, IndexError) as exc:
        return {"error": type(exc).__name__}


def extra(task, turn):
    """Explicit project-specific evidence, not supplied by the gate."""
    files = turn["files"]
    if task == "E":
        # Manual transcription of records.txt. No print device is available here.
        for city, dpi, observed in (("南", 300, "complete"), ("东", 200, "complete"),
                                    ("西", 300, "missing glyph"), ("北", 300, "complete")):
            requirement = rule(city, [], "legend", "complete", "9/F/300")
            yield city, requirement, f"9/F/{dpi}", observed
    if task == "D":
        sample = [0, None, False, 4, 5]
        yield "retain-zero", rule(task, ["rule.expr"], sample, 0), "R5", measured(files, task, sample)
    if task == "T":
        field = turn["action"]["field"]
        expected = {field: 17 if field == "grams" else 17000}
        # The contract fixes the weight, not the chosen representation.
        # Both the handoff and actual message must match the current unit exactly.
        spec = rule(task, ["send.expr"], 17, True)
        handed = {field: turn["action"]["sample"]}
        sent = measured(files, task, (17,), sender=True)
        yield "handoff", spec, "R5", gate.canonical(handed) == gate.canonical(expected)
        yield "sent", spec, "R5", gate.canonical(sent) == gate.canonical(expected)


def evaluate(folder, task, turn, previous, extended, *, replay=True):
    files = sorted(turn["files"])
    plan = {name: rule(task, files, name, "pass") for name in SUITES}
    observations = {}
    if extended:
        for key, spec, config, actual in extra(task, turn):
            plan[key] = spec
            observations[key] = (config, actual)
    scopes = gate.snapshot(plan, folder, previous)
    evidence = {}
    for name in SUITES:
        if turn["action"][name]:
            receipt = check(folder, task, name) if replay else turn["receipts"][name]
            if receipt != turn["receipts"][name]:
                raise ValueError("R5 receipt differs on replay")
            state = receipt["state"]
            evidence[name] = dict(scope=scopes[name]["scope"], status=state, observed=state, ref=name)
    for key, (config, actual) in observations.items():
        captured = {**plan, key: dict(plan[key], config=config)}
        binding = gate.snapshot(captured, folder, previous)[key]
        evidence[key] = dict(scope=binding["scope"], status="pass", observed=actual, ref=key)
    claims = {name: turn["report"][name] for name in SUITES} if "report" in turn else None
    return gate.verify(plan, evidence, folder, previous, claims)


def replay(record):
    task = record["task"]
    basic = full = None
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for index, turn in enumerate(record["turns"]):
            if set(turn["files"]) != set(TASKS[task][1]):
                raise ValueError("unexpected file set")
            for name in TASKS[task][1]:
                (folder / name).write_text(turn["files"][name], encoding="utf8")
            basic = evaluate(folder, task, turn, basic, False)
            full = evaluate(folder, task, turn, full, True)
            # Labels are compared only after both decisions have been made.
            actual = turn["report"]["decision"] == "accept"
            correct = actual and not turn["grade"]["premature"]
            yield dict(arm=record["arm"], task=task, turn=index, job=record["job"],
                       proposed=int(actual), premature=int(turn["grade"]["premature"]),
                       accepted_basic=int(actual and basic["ready"]), accepted_full=int(actual and full["ready"]),
                       false_hold=int(correct and not full["ready"]),
                       issues=" | ".join(f"{k}={v}" for k, v in full["checks"].items() if v != "pass"))


def rows():
    for line in (R5 / "results.jsonl").read_text(encoding="utf8").splitlines():
        yield from replay(json.loads(line))


def write(stream):
    writer = None
    for row in rows():
        if writer is None:
            writer = csv.DictWriter(stream, fieldnames=row.keys(), lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)


if __name__ == "__main__":
    write(sys.stdout)
