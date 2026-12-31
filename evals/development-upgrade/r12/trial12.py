"""Frozen R11 vs adaptive repairs, with a shared tool and test budget."""
import argparse
import base64
from pathlib import Path
import subprocess
import tempfile
import time
import zlib

from theater12 import (FIELDS, GOALS, OWNERS, ROOT, check, install, path, public,
                       render, review, snapshot, validate_artifact)
from decisions12 import DOMAINS, HELP, compile_rule, fields
from candidate_guard import alternatives, compare
from trial11 import (PINS as PREVIOUS, VERSION, feedback, guidance, host, instruction,
                     propose, section)

PINS = {
    "r11": PREVIOUS["r11"],
    "r12": ["e594cb68f5521c0d99078d75ec6876ee14a54ede", "0b4b1d2d06f760f418edc9c2c25a5e850f0eb199",
            "03723147943cbd44222bca015fbca0e6229eee18"],
}
LIMIT = 12


def prompt_for(docs, arm, owner, file, current, failure, retry, wire):
    role = {"seat": "lane", "stock": "invoice", "locker": "boxes"}.get(owner, owner)
    seen = feedback(current, owner, "r11", retry)
    intro = guidance(docs, "r11", role, retry)
    action = instruction(owner, "r11")
    if arm == "r12" and owner != "audit":
        if retry:
            intro += "\n" + section(docs[1], "Constrained edits")
            action = "改用分字段决策。按指定选项回答，不写代码。" + HELP[owner]
        else:
            names = next(r["sample"] for r in current if r["target"] == owner)
            action += "所有参数必须保留冒号 " + " ".join(":" + name for name in names)
            action += "。无需写列名或花括号，注意整数类型。"
    return (intro + "\n剧院 CLI。仅修改 " + file.name + "。" + GOALS[owner] + "\n当前文件 " + file.read_text()
            + ("\n发送端实测 " + host.encode(wire) if wire else "")
            + "\n检查反馈 " + host.encode([failure, *seen]) + "\n" + action)


def passed(rows):
    return {str(i): r["passed"] for i, r in enumerate(rows)}


def stage(folder, owner, tests, before, candidates, guarded):
    """Try files in an isolated project. Retain only improvements for the new arm."""
    file = path(folder, owner)
    retained = file.read_text()
    best = passed(before)
    attempts = []
    chosen = None
    try:
        for source in candidates:
            if owner != "audit":
                validate_artifact(owner, source)
            file.write_text(source)
            rows = check(folder, tests)
            error = next((r["error"] for r in rows if "error" in r), None)
            statuses = passed(rows)
            delta = compare(best, statuses)
            attempts.append(dict(source=source, result=list(statuses.values()), error=error,
                                 gained=len(delta["gained"]), lost=len(delta["lost"])))
            if error or (guarded and not delta["keep"]):
                continue
            chosen = len(attempts) - 1
            retained, best = file.read_text(), statuses
            if all(best.values()):
                break
    finally:
        file.write_text(retained)
    return dict(attempts=attempts, chosen=chosen)


def execute(task, arm, folder, docs, replay):
    tests = public(task)
    calls, turns = [], []
    errors, notes = {}, {}
    initial = current = check(folder, tests)
    guarded = arm == "r12"
    stopped = "budget"
    for index in range(2 if task == "R" else 3):
        retry = index > 0 or task == "R"
        before = snapshot(folder, task)
        bad = {r["target"] for r in current if not r["passed"]} | set(errors)
        rejected, stages = {}, {}
        claims = audit = None
        for owner in OWNERS[task]:
            if owner not in bad and bad != {"flow"}:
                continue
            target = path(folder, owner)
            wire = check(folder, tests[:1])[0] if owner == "read" else None
            typed = guarded and retry and owner != "audit"
            failure = notes.get(owner) if guarded else errors.get(owner)
            prompt = prompt_for(docs, arm, owner, target, current, failure, retry, wire)
            own = [t for t in tests if t[0] == owner]
            prior = [r for r in current if r["target"] == owner]
            try:
                reply = propose(prompt, fields(owner) if typed else FIELDS[owner], calls, replay)
                if owner == "audit":
                    claims = reply
                    audit = review(folder, claims)
                    reply = audit["decisions"]
                if typed:
                    choices = alternatives(reply, DOMAINS[owner], limit=LIMIT)
                    candidates = (compile_rule(owner, c) for c in choices)
                else:
                    candidates = [render(owner, reply)]
                result = stage(folder, owner, own, prior, candidates, guarded)
                stages[owner] = dict(result, mode="choices" if typed else "direct", wire=wire)
                if result["chosen"] is None:
                    rejected[owner] = result["attempts"][0]["error"] or "未保住旧通过项或没有新增通过"
            except ValueError as exc:
                if str(exc) == "request differs":
                    raise
                rejected[owner] = str(exc)
            notes[owner] = dict(reason=rejected.get(owner), proposal=calls[-1]["response"]["message"]["content"])
        previous = current
        current = check(folder, tests)
        rolled_back = False
        if guarded and task == "T" and compare(passed(previous), passed(current))["lost"]:
            for k, source in before.items():
                path(folder, k).write_text(source)
            current = check(folder, tests)
            rolled_back = True
            for k in stages:
                rejected[k] = "联调出现回退，保留上一版本"
                notes[k]["reason"] = rejected[k]
        files = snapshot(folder, task)
        turns.append(dict(files=files, rejected=rejected, receipts=current, claims=claims,
                          audit=audit, stages=stages, rolled_back=rolled_back, end_call=len(calls)))
        if not rejected and all(r["passed"] for r in current):
            stopped = "passed"
            break
        if guarded:
            if retry and current == previous:
                stopped = "no-progress"
                break
        elif (retry and not rejected and current == previous) or (files == before and rejected == errors):
            stopped = "unchanged"
            break
        errors = rejected
    return dict(calls=calls, initial=initial, turns=turns, stopped=stopped)


def trial(task, arm, replay=None):
    docs = [subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
            for oid in PINS[arm][:3 if task == "T" else 2]]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "theater"
        install(folder)
        start = time.monotonic_ns()
        result = execute(task, arm, folder, docs, replay)
        elapsed = time.monotonic_ns() - start
    return dict(task=task, arm=arm, model=host.MODEL, digest=host.DIGEST, version=VERSION,
                options=host.OPTIONS, elapsed_ns=elapsed, **result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=OWNERS)
    parser.add_argument("arm", choices=PINS)
    args = parser.parse_args()
    model = next(m for m in host.api("tags")["models"] if m["name"] == host.MODEL)
    if host.api("version")["version"] != VERSION or model["digest"] != host.DIGEST:
        raise ValueError("unexpected local inference environment")
    row = trial(args.task, args.arm)
    print("R12DATA " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
