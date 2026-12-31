"""Paired repair host. Models receive only the current assignment and public evidence."""
import argparse
import base64
from functools import partial
from pathlib import Path
import subprocess
import tempfile
import time
import zlib

from cases9 import FIELDS, TASKS, READER, observe, plan
import trial8
from trial8 import ROOT, VERSION, host, repair_loop

PINS = {
    "r8": trial8.PINS["r8"],
    "r9": ["e035457efa2b34a41ea5013ed7046a1d8b549c97", "dd4fe69e3145f56499f0d546ea6ab314027412d4",
           "f4470e140d143646bc00c0d8f1087461210ade0d"],
}


def feedback(task, rules, defects, arm, *, fields=None):
    if fields is None:
        fields = FIELDS[task]
    if arm == "r8" or not fields:
        return trial8.feedback(rules, defects, "r8")
    lines = []
    pairs = repair_loop.contrasts(rules, defects, fields=fields)
    for target, errors in repair_loop.focus(rules, defects).items():
        first = errors[0]
        lines.append(f"{target} {host.encode(first['input'])} 实际{host.encode(first['actual'])}"
                     f" 应为{host.encode(first['expected'])}")
        if target in pairs:
            pair = pairs[target]
            a, b = (rules[pair[k]] for k in ("failed", "reference"))
            field = pair["field"]
            fixed = {k: v for k, v in a["input"].items() if k != field}
            values = [f"{field}={host.encode(r['input'][field])} 应为{host.encode(r['expected'])}"
                      for r in (a, b)]
            context = host.encode(fixed) + " 固定，" if fixed else ""
            lines.append("契约对照 " + context + "，".join(values))
    if task in ("D", "H", "F"):
        lines.append("先按全部前提决定能否替换，否则保留旧值。仅在所选值为 None 时用默认值。")
    return "\n".join(lines)


def trial(task, arm, replay=None):
    goal, files, _ = TASKS[task]
    docs = "\n".join(subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
                     for oid in PINS[arm][:3 if task == "T" else 2])
    rules = plan(task)
    calls, versions = [], []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, text in files.items():
            (folder / name).write_text(text)

        def edit(defects):
            findings = feedback(task, rules, defects, arm)
            targets = {rules[k]["target"] for k in defects}
            for name in files:
                reader = name == "read.expr"
                if task == "T" and targets & {"wire", "reader"}:
                    if ("reader" if reader else "wire") not in targets:
                        continue
                job = READER if reader else docs + "\n任务：" + goal
                path = folder / name
                prompt = (f"{job}\n当前 {name} 内容：{path.read_text()}\n复测失败：{findings}\n"
                          "用文件工具修复。write 只填单行 Python 表达式。可用常量、变量、字典、下标、"
                          "整数运算、比较、布尔运算和条件表达式。不能调用函数、赋值、写注释或解释。")
                reply = host.ask([], prompt, {"write": host.EXPRESSION}, calls, replay)
                path.write_text(reply["write"])
            versions.append(host.snapshot(folder))

        start = time.monotonic_ns()
        result = repair_loop.run(folder, rules, partial(observe, folder, task), edit,
                                 retries=2, stop_unchanged=True)
        elapsed = time.monotonic_ns() - start
    return dict(task=task, arm=arm, model=host.MODEL, digest=host.DIGEST, version=VERSION,
                options=host.OPTIONS, elapsed_ns=elapsed, calls=calls, versions=versions,
                stopped=result.get("stopped"), checks=[h["report"]["checks"] for h in result["history"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("arm", choices=PINS)
    args = parser.parse_args()
    model = next(m for m in host.api("tags")["models"] if m["name"] == host.MODEL)
    if host.api("version")["version"] != VERSION or model["digest"] != host.DIGEST:
        raise ValueError("unexpected local runtime or model")
    row = trial(args.task, args.arm)
    print("R9DATA " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
