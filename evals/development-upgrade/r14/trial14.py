"""Run one paired assignment. No access to the scoring module or reference edits."""
import argparse
import base64
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zlib

from cases14 import GOALS, OWNERS, REPAIRS, TS, probes
from project14 import HERE, ROOT, Project, normalize, path
from candidate_guard import compare, refine
from evidence_gate import canonical, digest
from patch_feedback import contrast, edit_id
sys.path.insert(0, str(HERE.parent / "r11"))
from trial11 import VERSION, host, propose, section


PINS = {
    "r13": ["60c8904fd10a1f8e0ee5f8dac6476c4a811687c7", "58210ccaf88dcb00c3bab77b68ec3ae474fb1924",
            "d285a71eab732e9ca609abe840c1533a3be2f543"],
    "r14": ["fa6700cc21d2db7eb1507c81512e935b487a0af5", "255ea581a230f04816802c1fbe24895b93d7053b",
            "9d485e755097f26da95a56c1f8ee420401329b42"],
}


def guidance(docs, arm, task, retry):
    cc, dd = docs[:2]
    new = arm == "r14"
    parts = [section(dd, "Focused edit" if new else "Scoped implementation")]
    if retry or task == "B":
        parts.append(section(cc, "Boundary review" if new else "Patch review"))
    if task == "T":
        parts.append(section(docs[2], "Paired checks" if new else "Resume a writer"))
    if task in ("C", "D"):
        parts.append(section(dd, "Evidence" if task == "C" else "Recovery"))
    return "\n".join(parts)


def prompt(docs, arm, task, owners, files, rows, notes, retry, wire):
    new = arm == "r14"
    text = guidance(docs, arm, task, retry) + "\n播客剪辑项目。"
    for owner in owners:
        own = [r for r in rows if r["target"] == owner]
        text += "\n" + path(owner) + "\n" + files[owner] + GOALS[owner]
        if new:
            pairs = [[*r["sample"].values(), r["result"], r["expected"]] for r in contrast(own)]
            text += "\n[按签名顺序的参数…,实际,预期] " + host.encode(pairs)
        else:
            bad = [r for r in own if not r["passed"]]
            text += "\n失败 " + host.encode([dict(x=r["sample"], got=r["result"], want=r["expected"])
                                                 for r in bad[:2]])
        if owner in notes:
            text += "\n上次 " + host.encode(notes[owner])
    if wire is not None:
        text += "\n发送实测 " + host.encode(wire)
    if new:
        lang = "TypeScript 标量运算，可用 const、if、三元。" if owners[0] in TS else "Python 标量、字典、if，仅可调用 min/max/abs/int。"
        return text + "\n" + lang + "只填函数体，直接写语句和 return。"
    lang = ("TypeScript。允许 const、if、条件表达式和标量运算。" if owners[0] in TS else
            "Python。允许局部变量、if、字典和标量运算，函数仅 min、max、abs、int。")
    return (text + "\n" + lang + "按函数名返回完整函数体，包含 return，不含签名、注释、导入或围栏。"
            "首行直接以 return 或语句开始，保留参数原名。")


def outcome(rows):
    return {str(i): r["passed"] for i, r in enumerate(rows)}


def stage(project, task, tests, rows, changes, trace):
    baseline = project.files(task)
    original = {key: False for key in changes}
    domains = {key: [False, True] for key in changes}
    checks = outcome(rows)

    def evaluate(choice):
        if not any(choice.values()):
            return checks
        project.write({k: changes[k] for k in choice if choice[k]})
        try:
            report = outcome(project.check(tests))
            trace["attempts"].append(dict(choice=choice, passed=list(report.values())))
            return report
        except ValueError as exc:
            trace["attempts"].append(dict(choice=choice, error=str(exc)))
            return None
        finally:
            project.write(baseline)

    chosen = refine(original, domains, checks, evaluate, limit=4)["choice"]
    if chosen:
        project.write({k: changes[k] for k in chosen if chosen[k]})
    trace["chosen"] = chosen


def apply_reply(project, task, arm, local, prior, owners, answer, trace, seen):
    # Scope is local to a single pinned process and cannot be exported or restored.
    scope = digest([project.fingerprint("service"), project.fingerprint("web"), local])
    changes = {}
    for owner in owners:
        try:
            code, wrapped = normalize(owner, answer[owner])
        except ValueError as exc:
            trace["errors"][owner] = str(exc)
            continue
        if wrapped:
            trace["wrapped"].append(owner)
        key = edit_id(scope, owner, code)
        if key in seen or code == project.files(task)[owner]:
            trace["duplicates"].append(owner)
            if arm == "r14" and len(owners) == 1:
                trace["skipped"].append(owner)
                continue
        seen.add(key)
        changes[owner] = code
    if changes:
        stage(project, task, local, prior, changes, trace)


def run_case(project, task, arm, docs, replay):
    tests = probes(task)
    initial = current = project.check(tests)
    calls, turns, notes, seen = [], [], {}, set()
    stop = "budget"
    for i in range(2 if task in REPAIRS else 3):
        retry = i > 0 or task in REPAIRS
        before = project.files(task)
        stages = []
        failed = {r["target"] for r in current if not r["passed"]}
        groups = [(o,) for o in OWNERS[task]] if task == "T" else [OWNERS[task]]
        for group in groups:
            owners = [k for k in group if k in failed]
            if not owners:
                continue
            local = tests if task != "T" else [x for x in tests if x[0] in owners]
            prior = current if task != "T" else [r for r in current if r["target"] in owners]
            wire = project.check(tests[1:2])[0]["result"] if owners == ["excess"] else None
            text = prompt(docs, arm, task, owners, before, current, notes, retry, wire)
            trace = dict(owners=owners, wire=wire, errors={}, wrapped=[], duplicates=[], skipped=[], attempts=[], chosen=None)
            stages.append(trace)
            try:
                answer = propose(text, {key: {"type": "string"} for key in owners}, calls, replay)
            except ValueError as exc:
                if str(exc) == "request differs":
                    raise
                trace["errors"] = {k: str(exc) for k in owners}
            else:
                apply_reply(project, task, arm, local, prior, owners, answer, trace, seen)
            for k in owners:
                note = trace["errors"].get(k) or next((a["error"] for a in trace["attempts"] if "error" in a), None)
                notes[k] = note or ("换用分支逐项处理边界，勿重复旧逻辑" if arm == "r14" else "复查行为和边界")
        receipt = project.check(tests)
        lost = compare(outcome(current), outcome(receipt))["lost"]
        if lost:
            project.write(before)
            receipt = project.check(tests)
        after = project.files(task)
        turns.append(dict(files=after, receipts=receipt, stages=stages, rolled_back=lost, end_call=len(calls)))
        if all(outcome(receipt).values()):
            stop = "passed"
            break
        if retry and after == before:
            stop = "stalled"
            break
        current = receipt
    project.compiled = None
    if canonical(project.check(tests)) != canonical(turns[-1]["receipts"]):
        raise RuntimeError("fresh verification differs")
    return dict(initial=initial, calls=calls, turns=turns, stop=stop, counts=project.counts)


def trial(task, arm, replay=None):
    docs = [subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
            for oid in PINS[arm][:3 if task == "T" else 2]]
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp))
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
    print("R14DATA " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
