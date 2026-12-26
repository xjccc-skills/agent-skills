"""Post-trial check of whether the first verified sender could have been restaged."""
import json
from pathlib import Path
import subprocess
import tempfile

from theater12 import HERE, ROOT, check, install, path, public, snapshot
from decisions12 import DOMAINS, compile_rule, fields
from candidate_guard import alternatives
from score12 import score
from trial12 import LIMIT, PINS, prompt_for, propose, stage
from verify12 import replay


def restage(row, docs):
    first, second = row["turns"]
    sender = first["stages"]["send"]
    if not first["rolled_back"] or sender["chosen"] is None:
        raise ValueError("no staged sender")
    attempt = sender["attempts"][sender["chosen"]]
    if not all(attempt["result"]) or attempt["error"]:
        raise ValueError("sender lacked independent proof")
    tests = public("T")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "theater"
        install(folder)
        if snapshot(folder, "T") != first["files"]:
            raise ValueError("baseline changed")
        path(folder, "send").write_text(attempt["source"])
        own = check(folder, [t for t in tests if t[0] == "send"])
        if not all(r["passed"] for r in own):
            raise ValueError("sender no longer valid")
        notes = dict(reason=first["rejected"]["read"],
                     proposal=row["calls"][1]["response"]["message"]["content"])
        prompt = prompt_for(docs, "r12", "read", path(folder, "read"), first["receipts"],
                            notes, True, own[0])
        # A changed receiver prompt invalidates the recorded response.
        reply = propose(prompt, fields("read"), [], iter([row["calls"][3]]))
        choices = alternatives(reply, DOMAINS["read"], limit=LIMIT)
        stage(folder, "read", [t for t in tests if t[0] == "read"],
              [r for r in first["receipts"] if r["target"] == "read"],
              (compile_rule("read", c) for c in choices), True)
        if snapshot(folder, "T") != second["files"] or not all(r["passed"] for r in check(folder, tests)):
            raise ValueError("integrated behavior changed")
        if score(folder, "T") != "111":
            raise ValueError("hidden regression")
    response = row["calls"][2]["response"]
    return response["prompt_eval_count"] + response["eval_count"]


if __name__ == "__main__":
    rows = map(json.loads, (HERE / "results.jsonl").read_text().splitlines())
    row, = (r for r in rows if r["arm"] == "r12" and r["task"] == "T")
    docs = [subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
            for oid in PINS["r12"]]
    print("T", restage(replay(row), docs))
