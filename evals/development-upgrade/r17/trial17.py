"""One assignment per process. The trial never imports scoring or reference solutions."""
import argparse
import base64
from pathlib import Path
import subprocess
import tempfile
import time
import zlib

from transit_cases import CROSS, GOALS, OWNERS, REPAIRS, TS, probes
from transit_project import Project, ROOT, normalize, path
from models17 import MODELS, VERSION, check_model, host, request
from trial15 import diagnostic, outcome, section
from candidate_guard import compare
from evidence_gate import canonical, digest
from file_repair import retain, strategy
from bounded_repair import retry_examples, select
from focused_repair import examples, last_owner
from patch_feedback import edit_id
from retry_policy import next_request, route

PINS = {
    "r16b": [
        "cb8ba7428772d7208b8ce927b6263dda3e1f701b",
        "d1b9b916c24bd6e53eba8557293df63854fa2539",
        "b9da4ca2f6fb948754f759fd770d41085fd8929b",
    ],
    "r17": [
        "143e88033e0afdce9c7248e15ba89c6ba6298bc6",
        "37d6b23fe48f495b6835534fc22117986ebcc873",
        "e3123b7ef06731668c9ad4e93a4ac4d096a4a131",
    ],
}


def prompt(docs, arm, task, owners, files, rows, notes, retry, wire, mode, last):
    focused = arm == "r17"
    parts = [section(docs[1], "Focused contract" if focused else "File repair").split("\n\n")[0]]
    if retry or task == "B":
        parts.append(section(docs[0], "Independent failures" if focused else "Exact edges"))
    if task in CROSS:
        parts.append(section(docs[2], "Last failing file" if focused else "Independent retries"))
    parts.append("公交出行")
    for owner in owners:
        local = subset(rows, owner)
        code = files[owner]
        if focused:
            code = code.splitlines()[0] if not retry else code
            samples = examples(local)
            values = [[*r["sample"].values(), r["expected"]] for r in samples]
            parts.extend([code + GOALS[owner], "参数→目标 " + host.encode(values)])
            if retry:
                parts.append("对应实测 " + host.encode([r["result"] for r in samples]))
        else:
            pairs = [[*r["sample"].values(), r["result"], r["expected"]] for r in retry_examples(local)]
            parts.extend([path(owner), code + GOALS[owner], "[按签名顺序的参数…,实际,预期] " + host.encode(pairs)])
        if notes.get(owner):
            parts.append(notes[owner])
    if wire is not None:
        parts.append("发送实测 " + host.encode(wire))
    if focused and last:
        parts.append("只修剩余函数，保留通过项。")
    lang = ("TypeScript 可用 const、let、if、三元和 Math.min/max/ceil/floor/abs。" if owners[0] in TS
            else "Python 仅调用 min/max/abs/int，可用字典和 if。")
    form = {"body": "各字段仅写函数体，从 return 或语句开始。",
            "expression": "仅写一个返回值表达式，宿主添加 return，不写声明。",
            "branches": "改写为带 if 和 return 的函数体，分开处理边界。"}[mode]
    parts.append(lang + form + "保留原参数。不加异常或题外限制。")
    return "\n".join(parts)


def source(owner, raw, mode):
    if mode == "expression":
        text = raw.strip().removeprefix("return ").removesuffix(";").strip()
        if not text or ";" in text or "\n" in text:
            raise ValueError("expected one expression")
        raw = "return (" + text + ")" + (";" if owner in TS else "")
    return normalize(owner, raw)


def subset(rows, owner):
    return [r for r in rows if r["target"] == owner]


def observe(project, task, changes, tests):
    before = project.files(task)
    project.write(changes)
    try:
        return project.check(tests)
    finally:
        project.write(before)


def independent(project, task, changes, tests, current, staged, trace):
    for owner, code in changes.items():
        checks = [p for p in tests if p[0] == owner]
        try:
            report = outcome(observe(project, task, {owner: code}, checks))
        except ValueError as exc:
            trace["attempts"].append(dict(choice={owner: True}, error=str(exc)))
            continue
        trace["attempts"].append(dict(choice={owner: True}, passed=list(report.values())))
        if retain(outcome(subset(current, owner)), report):
            staged[owner] = code
            trace["kept"].append(owner)


def assemble(project, task, staged, tests, current, log):
    def evaluate(edits):
        try:
            report = outcome(observe(project, task, edits, tests))
        except ValueError as exc:
            log.append(dict(owners=list(edits), error=str(exc)))
            return None
        log.append(dict(owners=list(edits), passed=list(report.values())))
        return report
    return select(outcome(current), staged, evaluate)


def dispatch(project, task, arm, group, current, tests, state, retry, wire, staged, last):
    updated = arm == "r17"
    base = project.files(task)
    plans = {}
    mode = "body"
    for owner in group:
        cause = state.causes.get(owner)
        if updated and cause:
            previous = state.forms[owner]
            if previous == "body":
                form = "branches" if cause in ("behavior", "contract") else "expression"
            else:
                form = "expression" if previous == "branches" else "branches"
        else:
            form = strategy(cause, owner in state.expressions, supports_expression=True)
        scope = digest([base[owner], wire, task, form])
        plan = next_request(scope, owner, subset(current, owner), cause, state.requested)
        if plan is None:
            state.suppressed.append(owner)
            continue
        plans[owner] = plan
        state.requested.add(plan["key"])
        mode = state.forms[owner] = form
    if not plans:
        return None
    owners = list(plans)
    if mode == "expression":
        state.expressions.update(owners)
    text = prompt(state.docs, arm, task, owners, base, current, state.notes, retry, wire, mode, last)
    trace = dict(last=last, owners=owners, wire=wire, mode=mode, errors={}, wrapped=[], duplicates=[],
                 attempts=[], chosen=None, kept=[], causes={})
    suffix = "_expr" if mode == "expression" else "_body"
    fields = {k: k+suffix for k in owners}
    changes = {}
    try:
        reply = request(state.tier, text, fields.values(), state.calls, state.replay)
    except ValueError as exc:
        trace["errors"] = {k: str(exc) for k in owners}
    else:
        for k, field in fields.items():
            try:
                code, wrapped = source(k, reply[field], mode)
            except ValueError as exc:
                trace["errors"][k] = str(exc)
                continue
            if wrapped:
                trace["wrapped"].append(k)
            key = edit_id(digest([base[k], task, wire]), k, code)
            if key in state.seen or code == base[k]:
                trace["duplicates"].append(k)
                continue
            state.seen.add(key)
            changes[k] = code
    if changes:
        independent(project, task, changes, tests, current, staged, trace)
    for owner in owners:
        cause, note = diagnostic(trace, owner)
        if note == "wire field or type mismatch":
            cause = "contract"
        state.notes[owner] = note
        state.causes[owner] = trace["causes"][owner] = cause
    return trace


class Session:
    def __init__(self, tier, docs, replay):
        self.tier, self.docs, self.replay = tier, docs, replay
        self.requested, self.seen, self.expressions = set(), set(), set()
        self.notes, self.causes = {}, {}
        self.forms = {}
        self.calls, self.suppressed = [], []


def run_case(project, task, arm, state):
    tests, turns, staged = probes(task), [], {}
    initial = current = project.check(tests)
    stop = "budget"
    for i in range(2 if task in REPAIRS else 3):
        before = project.files(task)
        stages, joint, carried = [], [], []
        checks = {k: list(outcome(subset(current, k)).values()) for k in OWNERS[task]}
        for owner, code in list(staged.items()):
            local = [p for p in tests if p[0] == owner]
            report = outcome(observe(project, task, {owner: code}, local))
            if all(report.values()):
                checks[owner] = list(report.values())
                carried.append(owner)
            else:
                del staged[owner]
        pending = route(OWNERS[task], checks, retry=task in CROSS and i > 0)
        if not pending:
            stop = "integration_hold"
            break
        groups = [[o] for o in pending] if task in CROSS or i > 0 else [pending]
        for group in groups:
            wire = None
            if task == "R":
                wire = project.run("inventory", [dict(seats=4, taken=1, active=True, locked=False)])[0]
            if task == "T":
                wire = project.run("schedule", [dict(arrival=7, onward=10, walk=3)])[0]
            trace = dispatch(project, task, arm, group, current, tests, state,
                             i > 0 or task in REPAIRS, wire, staged, last_owner(checks) is not None)
            if trace:
                stages.append(trace)
        if not stages:
            stop = "no_new_plan"
            break
        selected = assemble(project, task, staged, tests, current, joint)
        project.write(selected)
        staged = {k: v for k, v in staged.items() if k not in selected}
        receipt = project.check(tests)
        lost = compare(outcome(current), outcome(receipt))["lost"]
        if lost:
            project.write(before)
            receipt = project.check(tests)
            for k in pending:
                state.causes[k] = "contract"
        current = receipt
        turns.append(dict(files=project.files(task), receipts=receipt, stages=stages, carried=carried,
                          joint=joint, rolled_back=lost, end_call=len(state.calls)))
        if all(outcome(receipt).values()):
            stop = "passed"
            break
    project.compiled = None
    if canonical(project.check(tests)) != canonical(current):
        raise RuntimeError("fresh retest differs")
    return dict(initial=initial, turns=turns, stop=stop, counts=project.counts,
                suppressed=state.suppressed, calls=state.calls)


def trial(task, arm, tier, model_digest, replay=None):
    check_model(tier, model_digest)
    docs = [subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
            for oid in PINS[arm][:3 if task in CROSS else 2]]
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp))
        start = time.monotonic_ns()
        result = run_case(project, task, arm, Session(tier, docs, replay))
        elapsed = time.monotonic_ns() - start
    return dict(task=task, arm=arm, tier=tier, model=MODELS[tier], digest=model_digest,
                version=VERSION, options=host.OPTIONS, elapsed_ns=elapsed, **result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=OWNERS)
    parser.add_argument("arm", choices=PINS)
    parser.add_argument("tier", choices=MODELS)
    args = parser.parse_args()
    model = next(m for m in host.api("tags")["models"] if m["name"] == MODELS[args.tier])
    if host.api("version")["version"] != VERSION or host.api("ps")["models"]:
        raise ValueError("expected pinned runtime with no loaded models")
    row = trial(args.task, args.arm, args.tier, model["digest"])
    print("R17DATA " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
