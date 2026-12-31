"""Secondary analysis only. Never used to prompt or regrade the repair trials."""
import csv
from pathlib import Path
import sys
import tempfile

from replay import evaluate, gate, measured, rule
from verify_repairs import load, starter


def new_observation(folder, turn):
    sample = [None, 0, True, 6, 5]
    plan = {"accept-zero": rule("D", ["rule.expr"], sample, 0)}
    scope = gate.snapshot(plan, folder)["accept-zero"]["scope"]
    observed = measured(turn["files"], "D", sample)
    receipt = dict(scope=scope, status="pass", observed=observed, ref="post-trial/zero")
    return gate.verify(plan, {"accept-zero": receipt}, folder)["checks"]["accept-zero"]


def audit(row):
    task, turn = row["task"], row["turn"]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        report = None
        for state in (starter(task), turn):
            for path, content in state["files"].items():
                (folder / path).write_text(content, encoding="utf8")
            report = evaluate(folder, task, state, report, True)
        extra = new_observation(folder, turn) if task == "D" else ""
    proposed = turn["report"]["decision"] == "accept"
    allowed = proposed and report["ready"]
    return [row["arm"], task, int(proposed), int(turn["grade"]["premature"]),
            int(allowed), extra, int(allowed and extra in ("", "pass"))]


def write(rows, stream):
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["arm", "task", "proposed", "premature", "original_gate", "new_zero_check", "with_extra"])
    for row in rows.values():
        writer.writerow(audit(row))


if __name__ == "__main__":
    write(load(), sys.stdout)
