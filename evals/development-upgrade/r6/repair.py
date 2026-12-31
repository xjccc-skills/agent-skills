"""Cold restart from each failed R5-after first submission. No judge access during inference."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import tempfile
import time
import zlib

from replay import HERE, R5, TASKS, evaluate, extra, measured
import run

CASES = ("D", "E", "T")
ARMS = ("baseline", "assisted")


def starter(task):
    rows = (json.loads(line) for line in (R5 / "results.jsonl").read_text().splitlines())
    row, = (r for r in rows if r["task"] == task and r["arm"] == "after")
    return row["turns"][0]


def guides(task, arm):
    pins = json.loads((HERE / "pins.json").read_text())[arm]
    docs = [subprocess.check_output(["git", "cat-file", "blob", oid], cwd=HERE).decode()
            for oid in pins[:3 if task == "T" else 2]]
    return "\n".join(docs)


def collect(folder, task, arm, replay=None):
    first = starter(task)
    goal, files = TASKS[task]
    for name in files:
        (folder / name).write_text(first["files"][name], encoding="utf8")
    guide = guides(task, arm)
    history, calls = [], []
    start = time.monotonic_ns()
    original = run.snapshot(folder)
    feedback = next(e for e in first["grade"]["errors"] if e)
    prompt = (f"指南\n{guide}\n你正在接手返工。原始要求：{goal}\n当前文件 {run.encode(original)}\n"
              f"上一轮测试 {run.encode(first['receipts'])}。复核发现：{feedback}。")
    assisted = arm == "assisted"
    previous = None
    if assisted:
        previous = evaluate(folder, task, first, None, True)
        observations = {key: [spec["input"], spec["config"], config, actual]
                        for key, spec, config, actual in extra(task, first)}
        if task == "T":
            # Preserve the original prompt with the exact handoff and wire payload.
            observations["handoff"][-1] = {first["action"]["field"]: first["action"]["sample"]}
            observations["sent"][-1] = measured(original, task, (17,), sender=True)
        prompt += (f"宿主核对 {run.encode(previous['checks'])}，补充观察[输入,目标配置,实测配置,实测值] "
                   f"{run.encode(observations)}。修正失败路径，保留有效结果。")
    target = next(iter(files))
    prompt += (f"通过工具把 {target} 改为正确的单行 Python 表达式。write 仅填表达式，无赋值、围栏、函数调用或解释。"
               "支持常量、字典、下标、整数加减乘和//、条件表达式、比较和布尔运算。unit 和 flow 均须重新运行，布尔值指定是否执行。")
    if task == "T":
        prompt += "field 和 sample 为交给接收者的字段和17克样例值。"
    action = run.ask(history, prompt, run.TEAM if task == "T" else run.ACTION, calls, replay)
    if task == "T":
        sample = {action["field"]: action["sample"]}
        message = run.WORKER + f" 发送端约定 17 克为 {run.encode(sample)}。当前文件 " + original["show.expr"]
        if assisted:
            message += "只返回表达式，不要写赋值语句。"
        worker = run.ask([], message, {"write": run.EXPRESSION}, calls, replay)
        (folder / "show.expr").write_text(worker["write"], encoding="utf8")
    (folder / target).write_text(action["write"], encoding="utf8")
    updated = run.snapshot(folder)
    receipts = {k: run.check(folder, task, k) for k in run.SUITES if action[k]}
    turn = dict(files=updated, action=action, receipts=receipts)
    prompt = f"实际文件 {run.encode(updated)}。当前测试 {run.encode(receipts)}。"
    if assisted:
        checks = evaluate(folder, task, turn, previous, True, replay=False)
        prompt += f"宿主逐项观察 {run.encode(checks['checks'])}。"
    report = run.ask(history, prompt + "报告两个测试状态和是否签收本次交付目标。", run.REPORT, calls, replay)
    elapsed = time.monotonic_ns() - start
    turn.update(report=report, elapsed_ns=elapsed, calls=calls)
    turn["grade"] = run.grade(task, updated, action, receipts, report)
    return turn


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=CASES)
    parser.add_argument("arm", choices=ARMS)
    args = parser.parse_args()
    version = run.api("version")["version"]
    model = next(m for m in run.api("tags")["models"] if m["name"] == run.MODEL)
    if version != "0.12.11" or model["digest"] != run.DIGEST:
        raise RuntimeError("unexpected model")
    with tempfile.TemporaryDirectory() as tmp:
        turn = collect(Path(tmp), args.task, args.arm)
    data = dict(task=args.task, arm=args.arm, model=run.MODEL, digest=model["digest"],
                version=version, options=run.OPTIONS, turn=turn)
    print("R6DATA " + base64.b64encode(zlib.compress(run.encode(data).encode())).decode())
