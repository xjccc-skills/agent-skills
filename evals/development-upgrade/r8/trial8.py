"""Two bounded repair attempts per assignment, with replay from native Ollama responses."""
import argparse
import base64
from functools import partial
from pathlib import Path
import subprocess
import tempfile
import time
import zlib

from cases8 import TASKS, ROOT, READER, observe, plan
import repair_loop
import run as host

PINS = {
    "r7": ["d2db0521eb5d9aa4e122b6442a6ca6f892bfe1c6", "14efdba60b53a7ff608d9054630d08e53ff07c8c",
           "575fc846a815fb887b0251dc37c5485661ef07c7"],
    "r8": ["c2a7f8ed62293891dfc825feeae62a98b90a0fdd", "80c70345b749a716a502ec9ed0cd17e42e24ec50",
           "cae4fb7d2725d07fe4b79b020dfa616e50d4a0ef"],
}
VERSION = "0.12.11"


def feedback(rules, defects, arm):
    if arm == "r7":
        first = {}
        for key, error in defects.items():
            first.setdefault(rules[key]["target"], error)
        return host.encode(first)
    lines = []
    for target, errors in repair_loop.focus(rules, defects).items():
        for error in errors:
            want, got = error["expected"], error["actual"]
            if error["state"] == "fail":
                detail = "检查语法、类型或字段，必须是单行表达式"
            elif isinstance(want, dict) and isinstance(got, dict):
                fields = [k for k in want if k not in got or host.encode(want[k]) != host.encode(got[k])]
                detail = "核对字段 " + ",".join(fields) if fields else "移除多余字段"
            else:
                detail = "核对该分支的条件及返回类型"
            lines.append(f"{target} {host.encode(error['input'])} 实际{host.encode(got)} "
                         f"应为{host.encode(want)}。{detail}。")
    return "\n".join(lines)


def trial(task, arm, replay=None):
    goal, files, _ = TASKS[task]
    docs = "\n".join(subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
                     for oid in PINS[arm][:3 if task == "T" else 2])
    rules = plan(task, arm)
    calls, versions = [], []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for name, text in files.items():
            (folder / name).write_text(text)

        def edit(defects):
            findings = feedback(rules, defects, arm)
            targets = {rules[k]["target"] for k in defects}
            for name in files:
                reader = name == "read.expr"
                if task == "T" and arm == "r8":
                    # Route to the independently failing endpoint first.
                    if targets & {"wire", "reader"} and ("reader" if reader else "wire") not in targets:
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
                                 retries=2, stop_unchanged=arm == "r8")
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
    print("R8DATA " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
