"""One assignment per process. The trial never imports scoring or reference solutions."""
import argparse
import base64
from pathlib import Path
import subprocess
import tempfile
import time
import zlib

from solar_cases import CROSS, GOALS, OWNERS, REPAIRS, TS, probes
from solar_project import Project, ROOT, normalize, path
from models16 import MODELS, VERSION, check_model, host, request
from trial15 import diagnostic, outcome, section
from candidate_guard import compare
from evidence_gate import canonical, digest
from file_repair import retain, strategy
from bounded_repair import plan as adaptive, select
from patch_feedback import contrast, edit_id
from retry_policy import next_request, route

PINS = {
    "r16": [
        "55249b5060d86db7db46e270cbfe99199a37a740",
        "f295b47dc4777faa5ab9d4b1682fd0dbbc6239b2",
        "f20429df437006321ef528b9a5b89ffe1f183867",
    ],
    "r16b": [
        "cb8ba7428772d7208b8ce927b6263dda3e1f701b",
        "66aa4467a416ddd85dfd4c97aa76b7140d77b375",
        "b5460c926bed28ff0433444aac080a48cee824c0",
    ],
}
OTHER = "ce298d984115b93bb1b191b47fee6b39e4e9fbd5f18e651c02f9fa74e0edcd13"


def guidance(docs, arm, task, retry):
    newer = arm == "r16b"
    parts = [section(docs[1], "Adaptive edits" if newer else "File repair")]
    if newer or retry or task == "B":
        parts.append(section(docs[0], "Exact edges" if newer else "Domain checks"))
    if task in CROSS:
        parts.append(section(docs[2], "Independent retries" if newer else "Partial delivery"))
    return "\n".join(parts)


def prompt(docs, arm, task, owners, files, rows, notes, retry, wire, mode):
    text = guidance(docs, arm, task, retry) + "\n光伏监测。"
    for owner in owners:
        own = [r for r in rows if r["target"] == owner]
        text += "\n" + path(owner) + "\n" + files[owner] + GOALS[owner]
        pairs = [[*r["sample"].values(), r["result"], r["expected"]] for r in contrast(own)]
        text += "\n[按签名顺序的参数…,实际,预期] " + host.encode(pairs)
        if notes.get(owner):
            text += "\n" + notes[owner]
    if wire is not None:
        text += "\n发送实测 " + host.encode(wire)
    lang = ("TypeScript 可用 const、let、if、三元和 Math.min/max/ceil/floor/abs。" if owners[0] in TS
            else "Python 仅调用 min/max/abs/int，可用字典和 if。")
    if arm == "r16b":
        form = {"expression": "只写返回值表达式。不要 return、函数头、lambda、声明或解释。",
                "body": "格式被拒。只写以 return 开始的函数体，不要签名。",
                "branches": "行为错误。用 if 与 return 分支修复失败输入，保留对照。"}[mode]
        return text + "\n" + lang + form + "原参数，勿加异常或额外限制。"
    form = {"body": "各字段仅写函数体，从 return 或语句开始。",
            "expression": "换一种写法。仅写一个返回值表达式，宿主添加 return，不写声明。",
            "branches": "改写为带 if 和 return 的函数体，分开处理边界。"}[mode]
    return text + "\n" + lang + form + "保留原参数。不加异常或题外限制。"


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


def dispatch(project, task, arm, group, current, tests, state, retry, wire, staged):
    updated = arm == "r16b"
    base = project.files(task)
    plans = {}
    mode = "body"
    for owner in group:
        cause = state.causes.get(owner)
        observed = digest([base[owner], wire, subset(current, owner)])
        if updated:
            last, count = state.stalls.get(owner, (None, 0))
            if last != (observed, cause):
                count = 0
            form = adaptive(cause, state.forms.get(owner), count, pure=True)
            if form is None:
                state.suppressed.append(owner)
                continue
            state.scope[owner] = (observed, count)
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
    text = prompt(state.docs, arm, task, owners, base, current, state.notes, retry, wire, mode)
    trace = dict(owners=owners, wire=wire, mode=mode, errors={}, wrapped=[], duplicates=[],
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
        if updated:
            evidence, count = state.scope[owner]
            repeats = cause == state.causes.get(owner)
            state.stalls[owner] = ((evidence, cause), count+1 if repeats else 1)
        state.notes[owner] = note
        state.causes[owner] = trace["causes"][owner] = cause
    return trace


class Session:
    def __init__(self, tier, docs, replay):
        self.tier, self.docs, self.replay = tier, docs, replay
        self.requested, self.seen, self.expressions = set(), set(), set()
        self.notes, self.causes = {}, {}
        self.stalls, self.scope, self.forms = {}, {}, {}
        self.calls, self.suppressed = [], []


def run_case(project, task, arm, state):
    tests, turns, staged = probes(task), [], {}
    initial = current = project.check(tests)
    updated = arm == "r16b"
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
        pending = route(OWNERS[task], checks, retry=not updated and task in CROSS and i > 0)
        if not pending:
            stop = "integration_hold"
            break
        groups = [[o] for o in pending] if task in CROSS or i > 0 else [pending]
        for group in groups:
            wire = None
            if task in CROSS and group[0] in TS:
                op = "supply" if task == "R" else "telemetry"
                sample = (dict(made=10, used=2, reserve=3, limit=5, paused=False)
                          if task == "R" else dict(sample=0, fault=False))
                edits = {k: v for k, v in staged.items() if k not in TS}
                try:
                    wire = observe(project, task, edits, [(op, sample, None)])[0]["result"]
                except ValueError:
                    wire = {"unavailable": True}
            trace = dispatch(project, task, arm, group, current, tests, state, i > 0 or task in REPAIRS, wire, staged)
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
    if tier == "other" and model_digest != OTHER:
        raise ValueError("unexpected weight digest")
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
    print("R16BDATA " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
