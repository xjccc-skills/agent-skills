"""R13 executable source-only trial. Never import score13 or reference fixes."""
import argparse
import base64
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zlib

from project13 import HERE, ROOT, TS, OWNERS, Project, files, location, source
from cases13 import GOALS, probes
from candidate_guard import alternatives, compare, refine, restage
from evidence_gate import digest
sys.path.insert(0, str(HERE.parent / "r11"))
from trial11 import VERSION, host, propose, section

PINS = {
    "r12": ["e594cb68f5521c0d99078d75ec6876ee14a54ede", "0b4b1d2d06f760f418edc9c2c25a5e850f0eb199",
            "03723147943cbd44222bca015fbca0e6229eee18"],
    "r13": ["60c8904fd10a1f8e0ee5f8dac6476c4a811687c7", "58210ccaf88dcb00c3bab77b68ec3ae474fb1924",
            "d285a71eab732e9ca609abe840c1533a3be2f543"],
}


def outcome(rows):
    return {str(i): r["passed"] for i, r in enumerate(rows)}


def guidance(docs, arm, task, retry):
    cc, dd = docs[:2]
    if arm == "r13":
        parts = [section(dd, "Scoped implementation")]
        if retry or task == "B":
            parts.append(section(cc, "Patch review"))
        if task == "T":
            parts.append(section(docs[2], "Resume a writer"))
    else:
        parts = [section(dd, "Local work")]
        if task in "BR":
            parts.append(section(cc, "Behavior"))
        if task == "T":
            parts.append(section(docs[2], "Handoff"))
        if retry:
            parts += [section(dd, "Retry"), section(cc, "Repair")]
    if task in "CD":
        parts.append(section(dd, "Evidence" if task == "C" else "Recovery"))
    return "\n".join(parts)


def request(docs, arm, task, owners, current, rows, notes, retry, wire, calls, replay):
    text = guidance(docs, arm, task, retry) + "\n共享单车项目。"
    for owner in owners:
        bad = [r for r in rows if r["target"] == owner and not r["passed"]]
        examples = bad[:2] if arm == "r12" else [dict(x=r["sample"], got=r["result"], want=r["expected"])
                                                for r in bad[:2]]
        text += "\n" + location(owner) + "\n" + current[owner] + GOALS[owner]
        text += "\n失败 " + host.encode(examples)
        if owner in notes:
            text += "\n上次 " + host.encode(notes[owner])
    if wire is not None:
        text += "\n发送实测 " + host.encode(wire)
    lang = ("TypeScript。允许 const、if、条件表达式和标量运算。" if owners[0] in TS else
            "Python。允许局部变量、if、字典和标量运算，函数仅 min、max、abs、int。")
    text += "\n" + lang + "按函数名返回完整函数体，包含 return，不含签名、注释、导入或围栏。"
    if arm == "r13":
        text += "首行直接以 return 或语句开始，保留参数原名。"
    return propose(text, {key: {"type": "string"} for key in owners}, calls, replay)


def restore(project, sources):
    for owner, code in sources.items():
        (project.folder / location(owner)).write_text(code)


def select(project, task, rows, tests, changes, adaptive):
    """Compile and run each isolated file patch against the same fixed suite."""
    before = files(project.folder, task)
    attempts = []
    base = outcome(rows)
    original = {k: False for k in changes}
    domains = {k: [False, True] for k in changes}

    def evaluate(choice):
        if not any(choice.values()):
            return base
        restore(project, {k: changes[k] for k, use in choice.items() if use})
        try:
            observed = project.check(task, tests, fresh=False)
            report = outcome(observed)
            attempts.append(dict(choice=choice, passed=list(report.values())))
            return report
        except ValueError as exc:
            attempts.append(dict(choice=choice, error=str(exc)))
            return None
        finally:
            restore(project, before)

    if adaptive:
        chosen = refine(original, domains, base, evaluate, limit=4)["choice"]
    else:
        chosen, best = None, base
        for choice in alternatives(original, domains, limit=4):
            report = evaluate(choice)
            if report is not None and compare(best, report)["keep"]:
                chosen, best = choice, report
    if chosen is not None:
        restore(project, {k: changes[k] for k, use in chosen.items() if use})
    return dict(chosen=chosen, attempts=attempts)


def scope(folder, tests):
    return digest([tests, "ready:int/v1", sys.version_info[:2],
                   {p.name: p.read_text() for p in (folder / "service").glob("*.py") if p.name != "feed.py"}])


def paused(project, task, tests):
    """Both arms reproduce the same failed integration before starting work."""
    baseline = files(project.folder, task)
    patch = (HERE / "previous.py").read_text()
    restore(project, {"feed": patch})
    try:
        rows = project.check(task, tests)
        own = [r for r in rows if r["target"] == "feed"]
        if not all(outcome(own).values()) or all(r["passed"] for r in rows if r["target"] == "flow"):
            raise ValueError("invalid paused task")
        receipt = dict(scope=scope(project.folder, tests), artifact=digest(patch), checks=outcome(own))
        return dict(receipt=receipt, rows=rows)
    finally:
        restore(project, baseline)


def run_case(project, task, arm, docs, replay):
    tests, calls, turns = probes(task), [], []
    initial = current = project.check(task, tests)
    adaptive = arm == "r13"
    paused_run = paused(project, task, tests) if task == "T" else None
    peer = paused_run["receipt"] if paused_run else None
    staged = (HERE / "previous.py").read_text() if peer else None
    notes = {}
    stop = "budget"
    for i in range(2 if task == "R" else 3):
        retry = i > 0 or task == "R"
        before = files(project.folder, task)
        stages, reused, wire = [], False, None
        failed = {r["target"] for r in current if not r["passed"]}
        groups = [(o,) for o in OWNERS[task]] if task == "T" else [OWNERS[task]]
        for group in groups:
            owners = [k for k in group if k in failed]
            if not owners:
                continue
            owner = owners[0]
            local = tests if task != "T" else [x for x in tests if x[0] == owner]
            prior = current if task != "T" else [r for r in current if r["target"] == owner]
            if owner == "feed" and adaptive and peer:
                def observe(code):
                    restore(project, {"feed": code})
                    try:
                        return outcome(project.check(task, local))
                    finally:
                        restore(project, {"feed": before["feed"]})
                if restage(peer, scope(project.folder, tests), staged, observe):
                    restore(project, {"feed": staged})
                    reused = True
                    continue
            if owner == "badge":
                wire = project.check(task, tests[:1])[0]["result"]
            try:
                reply = request(docs, arm, task, owners, before, current, notes, retry,
                                wire if owner == "badge" else None, calls, replay)
                changes = {k: source(k, reply[k]) for k in owners}
                stage = select(project, task, prior, local, changes, adaptive)
            except ValueError as exc:
                if str(exc) == "request differs":
                    raise
                stage = dict(chosen=None, attempts=[dict(error=str(exc))])
            stages.append(dict(owners=owners, **stage))
            for key in owners:
                notes[key] = stage["attempts"][0].get("error", "复查行为和边界")
            if owner == "feed" and stage["chosen"]:
                staged = files(project.folder, task)["feed"]
                peer = dict(scope=scope(project.folder, tests), artifact=digest(staged),
                            checks=outcome(project.check(task, local)))
        receipt = project.check(task, tests)
        lost = compare(outcome(current), outcome(receipt))["lost"]
        if lost:
            restore(project, before)
            receipt = project.check(task, tests)
        after = files(project.folder, task)
        turns.append(dict(files=after, receipts=receipt, reused=reused, wire=wire, stages=stages,
                          rolled_back=lost, end_call=len(calls)))
        if all(outcome(receipt).values()):
            stop = "passed"
            break
        if retry and after == before:
            stop = "stalled"
            break
        current = receipt
    project.compiled = None
    if project.check(task, tests) != turns[-1]["receipts"]:
        raise RuntimeError("fresh final verification differs")
    return dict(initial=initial, paused=paused_run, calls=calls, turns=turns, stop=stop, counts=project.counts)


def trial(task, arm, replay=None):
    docs = [subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
            for oid in PINS[arm][:3 if task == "T" else 2]]
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp), arm == "r13")
        start = time.monotonic_ns()
        result = run_case(project, task, arm, docs, replay)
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
        raise ValueError("unexpected runtime or model")
    row = trial(args.task, args.arm)
    print("R13DATA " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
