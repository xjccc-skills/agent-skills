"""Warehouse comparison. No access to hidden tests, scores or reference edits."""
import argparse
import base64
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zlib

from cases15 import GOALS, OWNERS, REPAIRS, TS, probes
from project15 import HERE, ROOT, Project, normalize, path
from candidate_guard import compare, restage
from evidence_gate import canonical, digest
from patch_feedback import contrast, edit_id
from retry_policy import classify, next_request, route
sys.path.insert(0, str(HERE.parent / "r14"))
from trial14 import VERSION, host, guidance as previous_guidance, outcome, propose, section, stage

PINS = {
    "r14": ["fa6700cc21d2db7eb1507c81512e935b487a0af5", "f48d645108fc625904a8b98473d2b87c544a88cf",
            "9d485e755097f26da95a56c1f8ee420401329b42"],
    "r15": ["6ce08225751a7afcdcee2155622dc096b3014a91", "25a409c9e60fca879b12695591a34121911ffbce",
            "bcfde330d3427232397bbde3da937b01561d24a2"],
}


def guidance(docs, arm, task, retry):
    if arm == "r14":
        return previous_guidance(docs, arm, task, retry)
    parts = [section(docs[1], "Source response")]
    if retry or task == "B":
        parts.append(section(docs[0], "Repair checks"))
    if task == "T":
        parts.append(section(docs[2], "Targeted handoff"))
    if task in ("C", "D"):
        parts.append(section(docs[1], "Evidence" if task == "C" else "Recovery"))
    return "\n".join(parts)


def prompt(docs, arm, task, owners, files, rows, notes, retry, wire, plans):
    text = guidance(docs, arm, task, retry) + "\n仓库拣货项目。"
    for owner in owners:
        own = [r for r in rows if r["target"] == owner]
        text += "\n" + path(owner) + "\n" + files[owner] + GOALS[owner]
        pairs = [[*r["sample"].values(), r["result"], r["expected"]] for r in contrast(own)]
        text += "\n[按签名顺序的参数…,实际,预期] " + host.encode(pairs)
        if owner in notes:
            if arm == "r14":
                text += "\n上次 " + host.encode(notes[owner])
            else:
                text += "\n" + plans[owner]["instruction"]
                if notes[owner]:
                    text += " " + notes[owner]
    if wire is not None:
        text += "\n发送实测 " + host.encode(wire)
    if arm == "r14":
        lang = "TypeScript 标量运算，可用 const、if、三元。" if owners[0] in TS else "Python 标量、字典、if，仅可调用 min/max/abs/int。"
        return text + "\n" + lang + "只填函数体，直接写语句和 return。"
    lang = ("TypeScript 可用 const、let、if、三元和 Math.min/max/ceil/floor/abs。" if owners[0] in TS
            else "Python 仅调用 min/max/abs/int，可用字典和 if。")
    return text + "\n" + lang + "字段填源码，以 return 或语句开头，不含函数签名。"


def apply_reply(project, task, arm, local, prior, answer, trace, seen):
    scope = digest([project.fingerprint("service"), project.fingerprint("web"), local])
    changes = {}
    for owner, raw in answer.items():
        try:
            code, wrapped = normalize(owner, raw, expanded=arm == "r15")
        except ValueError as exc:
            trace["errors"][owner] = str(exc)
            continue
        if wrapped:
            trace["wrapped"].append(owner)
        key = edit_id(scope, owner, code)
        if key in seen or code == project.files(task)[owner]:
            trace["duplicates"].append(owner)
            if len(answer) == 1:
                trace["skipped"].append(owner)
                continue
        seen.add(key)
        changes[owner] = code
    if changes:
        stage(project, task, local, prior, changes, trace)


def diagnostic(trace, owner):
    error = trace["errors"].get(owner)
    if error:
        invalid = error.startswith(("unsupported Python", "invalid Python", "Python syntax", "unknown name"))
        return classify(malformed=not invalid or error.endswith(" Expr"), invalid_code=invalid), error
    for attempt in trace["attempts"]:
        if "error" in attempt and attempt["choice"].get(owner):
            message = attempt["error"]
            contract = message.startswith("expected units")
            return classify(invalid_code=not contract, wrong_contract=contract), message
    return classify(), ""


def stage_peer(project, tests, retained, candidate, rows):
    """Save an endpoint only when it passed alone and its peer still needs a repair."""
    checks = {name: outcome([r for r in rows if r["target"] == name]) for name in retained}
    passed = [name for name, report in checks.items() if report and all(report.values())]
    if len(passed) != 1 or retained[passed[0]] == candidate[passed[0]]:
        return None
    owner = passed[0]
    receipt = dict(scope=peer_scope(project, owner, tests),
                   artifact=digest(candidate[owner]), checks=checks[owner])
    return owner, candidate[owner], receipt


def peer_scope(project, owner, tests):
    return digest([owner, path(owner), tests, "units:int", project.fingerprint("service"),
                   project.fingerprint("web")])


def recover_peer(project, tests, saved):
    owner, code, receipt = saved
    baseline = project.files("T")
    local = [x for x in tests if x[0] == owner]

    def observe(source):
        project.write({owner: source})
        try:
            return outcome(project.check(local))
        finally:
            project.write(baseline)

    if restage(receipt, peer_scope(project, owner, tests), code, observe):
        project.write({owner: code})
        return owner
    return None


def run_case(project, task, arm, docs, replay, *, recover=False):
    tests = probes(task)
    initial = current = project.check(tests)
    calls, turns, seen, requested = [], [], set(), set()
    notes, causes, skipped = {}, {}, []
    new = arm == "r15"
    saved = None
    stop = "budget"
    for i in range(2 if task in REPAIRS else 3):
        retry = i > 0 or task in REPAIRS
        before = project.files(task)
        stages = []
        checks = {o: [r["passed"] for r in current if r["target"] == o] for o in OWNERS[task]}
        if saved is not None:
            restored = recover_peer(project, tests, saved)
            saved = None
            if restored:
                checks[restored] = [True] * len(checks[restored])
        pending = route(OWNERS[task], checks, retry=new and task == "T" and i > 0)
        if not pending:
            stop = "integration_hold"
            break
        groups = [[o] for o in pending] if task == "T" else [pending]
        for group in groups:
            wire = project.check(tests[1:2])[0]["result"] if group == ["topup"] else None
            plans, owners = {}, []
            for k in group:
                own = [r for r in current if r["target"] == k]
                scope = digest([before[k], wire, task])
                plan = next_request(scope, k, own, causes.get(k), requested)
                if new and plan is None:
                    skipped.append(dict(owner=k, turn=i+1, reason="unchanged evidence and strategy"))
                    continue
                owners.append(k)
                if new:
                    plans[k] = plan
                    requested.add(plan["key"])
            if not owners:
                continue
            local = tests if task != "T" else [x for x in tests if x[0] in owners]
            prior = current if task != "T" else [r for r in current if r["target"] in owners]
            text = prompt(docs, arm, task, owners, before, current, notes, retry, wire, plans)
            trace = dict(owners=owners, wire=wire, plans=plans, errors={}, wrapped=[], duplicates=[],
                         skipped=[], attempts=[], chosen=None, causes={})
            stages.append(trace)
            names = {k: k + "_body" if new else k for k in owners}
            try:
                reply = propose(text, {v: {"type": "string"} for v in names.values()}, calls, replay)
            except ValueError as exc:
                if str(exc) == "request differs":
                    raise
                trace["errors"] = {k: str(exc) for k in owners}
            else:
                answer = {k: reply[v] for k, v in names.items()}
                apply_reply(project, task, arm, local, prior, answer, trace, seen)
            for k in owners:
                cause, note = diagnostic(trace, k)
                trace["causes"][k] = causes[k] = cause
                if new:
                    notes[k] = note
                else:
                    notes[k] = trace["errors"].get(k) or next(
                        (a["error"] for a in trace["attempts"] if "error" in a), "换用分支逐项处理边界，勿重复旧逻辑")
        if not stages:
            project.write(before)
            stop = "no_new_plan"
            break
        receipt = project.check(tests)
        lost = compare(outcome(current), outcome(receipt))["lost"]
        if lost:
            candidate = project.files(task)
            project.write(before)
            if task == "T" and new and recover:
                saved = stage_peer(project, tests, before, candidate, receipt)
            receipt = project.check(tests)
            for owner in pending:
                causes[owner] = "contract"
        after = project.files(task)
        turns.append(dict(files=after, receipts=receipt, stages=stages, rolled_back=lost, end_call=len(calls)))
        if all(outcome(receipt).values()):
            stop = "passed"
            break
        if not new and retry and after == before:
            stop = "stalled"
            break
        current = receipt
    project.compiled = None
    if canonical(project.check(tests)) != canonical(current if not turns else turns[-1]["receipts"]):
        raise RuntimeError("fresh verification differs")
    return dict(initial=initial, calls=calls, turns=turns, stop=stop, counts=project.counts, suppressed=skipped)


def trial(task, arm, replay=None, *, recover=False):
    docs = [subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
            for oid in PINS[arm][:3 if task == "T" else 2]]
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp), expanded=arm == "r15")
        start = time.monotonic_ns()
        result = run_case(project, task, arm, docs, replay, recover=recover)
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
    print("R15DATA " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
