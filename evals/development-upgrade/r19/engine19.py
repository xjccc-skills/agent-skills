"""Free local inference or deterministic replay. No grading imports."""
import hashlib
import json
from pathlib import Path
import re
import tempfile
import time

from station import OWNERS, GOALS, TS, probes
from workspace19 import HERE, Project, normalize
from trial18 import assemble, diagnostic, examples, observe, outcome, subset, edit_id, compare, host
from models18 import MODELS, PINS, VERSION
from batch_repair import batch_size, behavior, boundary_pair
from evidence_gate import canonical, digest
from focused_repair import retry_witness
from output_contract import decode
from file_repair import retain

GUIDES = json.loads((HERE / "guidance.json").read_text())
ARMS = list(GUIDES)


def sequence(task, index, repeat):
    offset = (index + list(OWNERS).index(task)) % len(ARMS)
    order = ARMS[offset:] + ARMS[:offset]
    return order if repeat % 2 else order[::-1]


def check_model(name):
    if not re.fullmatch(r"[a-zA-Z0-9_./:-]+", name) or "cloud" in name.lower():
        raise ValueError("expected a local Ollama model name")
    tags = host.api("tags")["models"]
    item = next((x for x in tags if x["name"] == name), None)
    if item is None or not re.fullmatch("[a-f0-9]{64}", item["digest"]):
        raise ValueError(f"not installed locally, use the exact name from ollama list ({name})")
    info = host.api("show", dict(model=name))
    if (any(x.get(k) for k in ("remote_host", "remote_model") for x in (info, item))
            or not info.get("model_info", {}).get("general.architecture")):
        raise ValueError("expected local weights")
    return item["digest"]


def request(model, text, fields, calls, replay):
    spec = {k: {"type": "string"} for k in fields}
    schema = dict(type="object", properties=spec, required=list(spec), additionalProperties=False)
    body = dict(model=model, messages=[dict(role="user", content=text)], options=host.OPTIONS,
                format=schema, stream=False, keep_alive="20m")
    key = hashlib.sha256(host.encode(body).encode()).hexdigest()
    if replay is None:
        raw = host.api("chat", body)
    else:
        entry = next(replay)
        if key != entry["request"]:
            raise RuntimeError("request differs")
        raw = entry["response"]
    if (raw["model"] != model or raw["done"] is not True
            or not 0 < raw["prompt_eval_count"] < host.OPTIONS["num_ctx"] - host.OPTIONS["num_predict"]
            or raw["eval_count"] <= 0):
        raise RuntimeError("incomplete native counters")
    calls.append(dict(request=key, response=raw))
    if raw.get("done_reason") != "stop":
        raise ValueError("incomplete response")
    return decode(raw["message"]["content"], spec)


def prompt(arm, group, files, current, notes, retry, last, mode):
    docs = GUIDES[arm]
    parts = []
    if docs:
        parts.append(docs[1])
        if arm == "r18" or retry:
            parts.append(docs[0])
        if arm == "r19" and len(group) > 1:
            parts.append(docs[2])
    parts.append("充电站排程与结算")
    for owner in group:
        rows = subset(current, owner)
        samples = boundary_pair(rows) if arm == "r19" and retry else examples(rows)
        code = files[owner]
        parts.extend([(code if retry else code.splitlines()[0]) + GOALS[owner],
                      "参数→目标 " + host.encode([[*r["sample"].values(), r["expected"]] for r in samples])])
        if retry:
            parts.append("对应实测 " + host.encode([r["result"] for r in samples]))
        if notes.get(owner):
            parts.append(notes[owner])
    if docs and last:
        parts.append("只修剩余文件，保留通过项。")
    lang = ("TypeScript 可用 const、let、if、三元和 Math.min/max/ceil/floor/abs。" if group[0] in TS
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


class Session:
    def __init__(self, task, arm, model, replay):
        self.task, self.arm, self.model, self.replay = task, arm, model, replay
        self.tests = probes(task)
        self.calls, self.suppressed = [], []
        self.seen, self.outputs, self.stalled = set(), set(), set()
        self.forms, self.notes = {}, {}

    def evaluate(self, project, current, owner, code, staged, trace):
        local = subset(current, owner)
        before = project.files(self.task)[owner]
        scope = digest([self.task, owner, before, local])
        key = edit_id(scope, owner, code)
        if key in self.seen or code == before:
            trace["duplicates"].append(owner)
            return
        self.seen.add(key)
        checks = [r for r in self.tests if r[0] == owner]
        try:
            observed = observe(project, self.task, {owner: code}, checks)
        except ValueError as exc:
            trace["attempts"].append(dict(choice={owner: True}, error=str(exc)))
            return
        report = outcome(observed)
        trace["attempts"].append(dict(choice={owner: True}, passed=list(report.values())))
        if retain(outcome(local), report):
            staged[owner] = code
            trace["kept"].append(owner)
        else:
            trace["discarded"][owner] = retry_witness(local, observed)
            signature = behavior(scope, observed)
            if signature in self.outputs:
                trace["repeated"].append(owner)
                if self.arm == "r19":
                    self.stalled.add(scope)
            self.outputs.add(signature)

    def dispatch(self, project, current, group, staged, retry, last):
        mode = self.forms.get(group[0], "body")
        trace = dict(owners=group, mode=mode, errors={}, wrapped=[], duplicates=[], repeated=[],
                     attempts=[], discarded={}, kept=[], causes={})
        text = prompt(self.arm, group, project.files(self.task), current, self.notes, retry, last, mode)
        fields = {k: k + ("_expr" if mode == "expression" else "_body") for k in group}
        try:
            reply = request(self.model, text, fields.values(), self.calls, self.replay)
        except ValueError as exc:
            trace["errors"] = {k: str(exc) for k in group}
        else:
            for owner, field in fields.items():
                try:
                    code, wrapped = source(owner, reply[field], mode)
                except ValueError as exc:
                    trace["errors"][owner] = str(exc)
                    continue
                if wrapped:
                    trace["wrapped"].append(owner)
                self.evaluate(project, current, owner, code, staged, trace)
        for owner in group:
            cause, note = diagnostic(trace, owner)
            if note == "wire field or type mismatch":
                cause = "contract"
            if self.arm != "blank" and trace["discarded"].get(owner):
                note = "未采纳候选 " + host.encode(trace["discarded"][owner])
            if self.arm != "blank" and owner in trace["duplicates"]:
                note = "上次重复了原实现或已尝试的修改。"
            self.notes[owner] = note
            trace["causes"][owner] = cause
            branches = mode == "expression" or (mode == "body" and cause in ("behavior", "contract"))
            self.forms[owner] = "branches" if branches else "expression"
        return trace

    def run(self, project):
        initial = current = project.check(self.tests)
        turns = []
        stop = "budget"
        for turn in range(3):
            before = project.files(self.task)
            pending = [k for k in before if not all(outcome(subset(current, k)).values())]
            if not pending:
                stop = "integration_hold"
                break
            staged, stages, joint = {}, [], []
            width = 1 if turn else (2 if self.arm == "r19" else len(pending))
            last = len(pending) == 1
            while pending and len(self.calls) < 9:
                group, pending = pending[:width], pending[width:]
                owner = group[0]
                if digest([self.task, owner, before[owner], subset(current, owner)]) in self.stalled:
                    self.suppressed.append(owner)
                    continue
                stage = self.dispatch(project, current, group, staged, bool(turn), last)
                stages.append(stage)
                if not turn and self.arm == "r19" and len(group) == 2:
                    width = batch_size([any(a["choice"].get(k) and all(a.get("passed", [False]))
                                           for a in stage["attempts"]) for k in group])
            if not stages:
                stop = "budget" if len(self.calls) >= 9 else "repeated_behavior"
                break
            selected = assemble(project, self.task, staged, self.tests, current, joint)
            project.write(selected)
            receipt = project.check(self.tests)
            if compare(outcome(current), outcome(receipt))["lost"]:
                raise RuntimeError("public regression after selection")
            for k in selected:
                self.notes.pop(k, None)
            current = receipt
            turns.append(dict(files=project.files(self.task), receipts=current, stages=stages,
                              carried=[], joint=joint, end_call=len(self.calls)))
            if all(outcome(current).values()):
                stop = "passed"
                break
        project.compiled = None
        if canonical(project.check(self.tests)) != canonical(current):
            raise RuntimeError("fresh retest differs")
        return dict(initial=initial, turns=turns, stop=stop, counts=project.counts,
                    suppressed=self.suppressed, calls=self.calls)


def trial(task, arm, model, model_digest, version, replay=None):
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp))
        start = time.monotonic_ns()
        result = Session(task, arm, model, replay).run(project)
        elapsed = time.monotonic_ns() - start
    return dict(task=task, arm=arm, model=model, digest=model_digest,
                version=version, options=host.OPTIONS, elapsed_ns=elapsed, **result)
