"""Rebuild and regrade the two archived R20 batches in isolation, without inference."""
import argparse
import contextlib
import csv
import io
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def restore(root):
    code = root / "evals/development-upgrade/r20"
    code.mkdir(parents=True)
    for name in ("paper", "hosts", "r20", "repairs", "audits", "scoring"):
        shutil.copyfile(HERE.parent / f"{name}.py", code / f"{name}.py")
    for folder in ("cases", "stable"):
        shutil.copytree(HERE.parent / folder, code / folder)
    for entry in (HERE / "entries").glob("*.md"):
        dest = root / entry.stem / "skills" / entry.stem
        dest.mkdir(parents=True)
        shutil.copyfile(entry, dest / "SKILL.md")
    sys.path.insert(0, str(code))


def replay(out):
    import paper
    import scoring

    runs = paper.decode((HERE / "runs.json").read_text(encoding="utf-8"))
    for name in ("calls.jsonl", "paired.csv", "breakdown.csv", "exceptions.csv", "host-errors.csv"):
        if paper.digest((HERE / name).read_bytes()) != runs["artifacts"][name]:
            raise ValueError(f"archived file changed: {name}")
    calls = [paper.decode(line) for line in (HERE / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    for batch, size, exit_code in (("smoke", 28, 0), ("full", 330, 1)):
        folder = out / batch
        plan, papers = paper.plan_for(runs[batch]["config"])
        if plan["fingerprint"] != runs[batch]["fingerprint"]:
            raise ValueError(f"{batch} source, inputs or schedule changed")
        for name in ("papers", "answers", "receipts"):
            (folder / name).mkdir(parents=True)
        paper.save(folder / "plan.json", plan)
        with (folder / "queue.csv").open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerows(paper.queue(plan))
        allowed = set()
        for row in plan["trials"]:
            allowed.update((row["id"], row["id"] + ".retry"))
            (folder / "papers" / (row["id"] + ".md")).write_bytes(papers[row["task"], row["arm"]].encode())
        records = [r for r in calls if r["batch"] == batch]
        if len(records) != size or len(calls) != 358:
            raise ValueError("unexpected call count")
        for record in records:
            info = record["receipt"]
            key = info["id"]
            if key not in allowed:
                raise ValueError("unknown or duplicate receipt")
            allowed.remove(key)
            paper.save(folder / "receipts" / (key + ".json"), info)
            (folder / "answers" / (key + ".json")).write_bytes(record["raw"].encode())
        with contextlib.redirect_stdout(io.StringIO()):
            status = scoring.score(folder)
        digests = {k: paper.digest((folder / k).read_bytes()) for k in ("summary.csv", "totals.csv", "paired.csv")}
        if status != exit_code or digests != runs[batch]["reports"]:
            raise ValueError(f"{batch} results changed")
        print(batch, len(plan["trials"]), "trials,", size, "calls, three reports verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    target = parser.parse_args().out
    with tempfile.TemporaryDirectory() as temp:
        restore(Path(temp))
        if target:
            if target.resolve().is_relative_to(ROOT):
                parser.error("choose a new folder outside the checkout")
            target.mkdir(parents=True)
        replay(target or Path(temp))
