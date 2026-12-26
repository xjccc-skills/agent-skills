"""Separate follow-up. The host supplies selection structure, never the business condition."""
import argparse
import base64
from functools import partial
from pathlib import Path
import subprocess
import tempfile
import time
import zlib

import cases9
from project import compute, parse
from trial9 import ROOT, VERSION, PINS, host, repair_loop, feedback

EXTRA = {
    "D": ("pending", "stored"),
    "H": ("base", "mark"),
    "F": ("saved", "fresh"),
}
FRESH = ("修复仓库离线报价。saved 是缓存价格，fresh 是新报价，均为非负整数或 None。"
         "只在校验通过 verified 为真且报价年龄 age 不超过 30 分钟时，允许非空 fresh 替换 saved。"
         "其他情况保留 saved。若无可用价格则返回整数 -2。价格 0 有效。")
START = {"price.expr": "fresh or saved or -2"}


def setup(task):
    if task != "F":
        goal, files, _ = cases9.TASKS[task]
        return goal, files, cases9.plan(task)
    axes = dict(saved=[0, 15, None], fresh=[None, 0, 25], verified=[False, True], age=[31, 30, 5])
    rules = {}
    for i, x in enumerate(repair_loop.examples(axes)):
        value = x["saved"]
        if x["verified"] and x["age"] <= 30 and x["fresh"] is not None:
            value = x["fresh"]
        rules[f"price/{i}"] = dict(target="price", files=list(START), config="1", input=x,
                                  expected=-2 if value is None else value)
    return FRESH, START, rules


def observe(folder, task, key, x):
    if task != "F":
        return cases9.observe(folder, task, key, x)
    try:
        return "pass", compute((folder / "price.expr").read_text(), **x), key
    except (SyntaxError, ValueError, TypeError, KeyError, IndexError, ArithmeticError) as exc:
        return "fail", type(exc).__name__, key


def fields(task):
    choice = {"type": "string", "enum": list(EXTRA[task])}
    return dict(when=host.EXPRESSION, incoming=choice, prior=choice, default={"type": "integer"})


def render(reply):
    cond, new, old = reply["when"], reply["incoming"], reply["prior"]
    try:
        parse(cond)
    except (SyntaxError, ValueError):
        # Retain the invalid answer in the raw response; the candidate must fail.
        return "# invalid condition"
    return (f"{new} if ({cond}) and {new} is not None else "
            f"{old} if {old} is not None else {reply['default']}")


def trial(task, arm, replay=None):
    goal, files, rules = setup(task)
    docs = "\n".join(subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
                     for oid in PINS["r9"][:2])
    calls, versions = [], []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        name, original = next(iter(files.items()))
        path = folder / name
        path.write_text(original)

        def edit(defects):
            findings = feedback(task, rules, defects, "r9", fields=["verified", "age", "fresh"]
                                if task == "F" else None)
            prompt = f"{docs}\n任务：{goal}\n当前 {name} 内容：{path.read_text()}\n复测失败：{findings}\n"
            if arm == "parts":
                prompt += ("请填写四个独立字段。when 只填允许采用新值的 Python 布尔条件，"
                           "incoming 选新值变量名，prior 选旧值变量名，default 填没有可用值时的整数。"
                           "宿主只在 when 成立且新值不是 None 时选新值，否则保留旧值，旧值缺失才用默认值。")
                expression = render(host.ask([], prompt, fields(task), calls, replay))
            else:
                prompt += ("用文件工具修复。write 只填单行 Python 表达式。可用常量、变量、字典、下标、"
                           "整数运算、比较、布尔运算和条件表达式。不能调用函数、赋值、写注释或解释。")
                expression = host.ask([], prompt, {"write": host.EXPRESSION}, calls, replay)["write"]
            path.write_text(expression)
            versions.append(host.snapshot(folder))

        start = time.monotonic_ns()
        outcome = repair_loop.run(folder, rules, partial(observe, folder, task), edit,
                                  retries=2, stop_unchanged=True)
        elapsed = time.monotonic_ns() - start
    return dict(task=task, arm=arm, model=host.MODEL, digest=host.DIGEST, version=VERSION,
                options=host.OPTIONS, elapsed_ns=elapsed, calls=calls, versions=versions,
                stopped=outcome.get("stopped"), checks=[h["report"]["checks"] for h in outcome["history"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=EXTRA)
    parser.add_argument("arm", choices=["r9", "parts"])
    args = parser.parse_args()
    model = next(m for m in host.api("tags")["models"] if m["name"] == host.MODEL)
    if host.api("version")["version"] != VERSION or model["digest"] != host.DIGEST:
        raise ValueError("unexpected local runtime or model")
    row = trial(args.task, args.arm)
    print("R9PARTS " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
