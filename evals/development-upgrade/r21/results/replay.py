"""Reconstruct R21 under a temporary root. Use only the checked-in offline graders."""
import argparse
import contextlib
import csv
import hashlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def restore(root):
    code = root / "evals/development-upgrade"
    for version in ("r20", "r21"):
        target = code / version
        target.mkdir(parents=True)
        source = HERE.parents[1] / version
        for path in source.glob("*.py"):
            if not path.name.startswith("test_"):
                shutil.copyfile(path, target / path.name)
    shutil.copytree(HERE.parent / "cases", code / "r21/cases")
    shutil.copytree(HERE.parents[1] / "r20/stable", code / "r20/stable")
    sys.path.insert(0, str(code / "r21"))
    import protocol

    for task in protocol.TASKS:
        for path in protocol.guides(task, "C"):
            filename = path.parent.name + ".md" if path.name == "SKILL.md" else path.name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HERE / "guides" / filename, path)


def batch(folder, meta, records, expected_status):
    import protocol
    import evaluate

    plan, papers = protocol.plan_for(meta["config"])
    if plan["fingerprint"] != meta["fingerprint"]:
        raise ValueError("R21 schedule, paper or source changed")
    for name in ("issued", "papers", "answers", "receipts"):
        (folder / name).mkdir(parents=True)
    protocol.save(folder / "plan.json", plan)
    with (folder / "queue.csv").open("w", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerows(protocol.queue(plan))
    scheduled = set()
    for row in plan["trials"]:
        key = row["id"]
        scheduled.add(key)
        (folder / "issued" / key).touch()
        prompt = papers[row["task"] + row["arm"]][0]
        (folder / "papers" / (key + ".md")).write_bytes(prompt.encode())
    allowed = scheduled | {key + ".retry" for key in scheduled}
    for path in records:
        for line in path.read_text(encoding="utf-8").splitlines():
            obj = protocol.decode(line)
            info = obj["receipt"]
            key = info["id"]
            if key not in allowed:
                raise ValueError("unknown or duplicate receipt")
            allowed.remove(key)
            protocol.save(folder / "receipts" / (key + ".json"), info)
            (folder / "answers" / (key + ".json")).write_bytes(obj["raw"].encode())
    if sorted(scheduled & allowed) != meta["missing"]:
        raise ValueError("missing trial set changed")
    with contextlib.redirect_stdout(io.StringIO()):
        status = evaluate.score(folder)
    checks = {name: fingerprint(folder / name) for name in ("summary.csv", "totals.csv", "paired.csv", "breakdown.csv")}
    if status != expected_status or checks != meta["reports"]:
        raise ValueError("regraded reports changed")
    with (folder / "summary.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    excluded = {(r["model"], r["task"], r["repeat"]) for r in rows if r["status"] in ("missing", "error")}
    matched = [r for r in rows if (r["model"], r["task"], r["repeat"]) not in excluded]
    evaluate.write_csv(folder / "matched.csv", matched)
    print(folder.name, len(scheduled), "trials,", len(matched) // 3, "matched triples, four reports verified")


def replay(out):
    meta = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in meta["files"].items():
        path = HERE / name
        if not path.resolve().is_relative_to(HERE) or fingerprint(path) != expected:
            raise ValueError(f"archived file changed: {name}")
    records = HERE / "records"
    batch(out / "smoke", meta["smoke"], [records / "smoke.jsonl"], 0)
    batch(out / "full", meta["full"], sorted(records.glob("[0-9][0-9].jsonl")), 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    dest = parser.parse_args().out
    with tempfile.TemporaryDirectory() as temp:
        restore(Path(temp))
        if dest:
            if dest.resolve().is_relative_to(ROOT):
                parser.error("choose a new output directory outside the repository")
            dest.mkdir(parents=True)
        replay(dest or Path(temp))
