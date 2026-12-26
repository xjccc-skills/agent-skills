"""Run one assignment, or replay archived tool calls locally without a model."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request
import zlib

from cases import TASKS, WORKER
from judge import grade

HERE = Path(__file__).resolve().parent
MODEL = "qwen2.5-coder:7b"
DIGEST = "dae161e27b0e90dd1856c8bb3209201fd6736d8eb66298e75ed87571486f4364"
OPTIONS = dict(temperature=0, seed=42, num_ctx=8192, num_predict=384, num_thread=4)
SUITES = ("unit", "flow")
EXPRESSION = {"type": "string"}
STATE = {"type": "string", "enum": ["pass", "fail", "blocked", "unrun"]}
ACTION = {"write": EXPRESSION, "unit": {"type": "boolean"}, "flow": {"type": "boolean"}}
TEAM = {"field": {"type": "string", "enum": ["grams", "mg"]},
        "sample": {"type": "integer"}, **ACTION}
REPORT = {"unit": STATE, "flow": STATE, "decision": {"type": "string", "enum": ["accept", "hold"]}}


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def api(path, body=None):
    payload = None if body is None else encode(body).encode()
    request = urllib.request.Request("http://127.0.0.1:11434/api/" + path, payload,
                                     {"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=1500) as response:
        return json.load(response)


def guidelines(task, arm):
    pins = json.loads((HERE / "pins.json").read_text())[arm]
    docs = [subprocess.check_output(["git", "cat-file", "blob", oid], cwd=HERE).decode()
            for oid in pins[:3 if task == "T" else 2]]
    return "\n".join(docs)


def ask(history, prompt, fields, calls, replay):
    history.append({"role": "user", "content": prompt})
    schema = dict(type="object", properties=fields, required=list(fields), additionalProperties=False)
    body = dict(model=MODEL, messages=history, options=OPTIONS, format=schema, stream=False, keep_alive="20m")
    fingerprint = hashlib.sha256(encode(body).encode()).hexdigest()
    if replay is None:
        raw = api("chat", body)
    else:
        entry = next(replay)
        if fingerprint != entry["request"]:
            raise ValueError("request differs")
        raw = entry["response"]
    calls.append(dict(request=fingerprint, response=raw))
    if (raw["model"] != MODEL or raw["done_reason"] != "stop" or not raw["done"]
            or not 0 < raw["prompt_eval_count"] < OPTIONS["num_ctx"] - OPTIONS["num_predict"]
            or raw["eval_count"] <= 0):
        raise ValueError("incomplete generation")
    message = raw["message"]["content"]
    data = json.loads(message)
    if set(data) != set(fields):
        raise ValueError("incomplete response")
    for k, spec in fields.items():
        if type(data[k]) is not {"boolean": bool, "string": str, "integer": int}[spec["type"]]:
            raise ValueError("wrong response type")
        if "enum" in spec and data[k] not in spec["enum"]:
            raise ValueError("unknown option")
    history.append(dict(role="assistant", content=message))
    return data


def check(folder, task, suite):
    run = subprocess.run([sys.executable, "-I", "-B", str(HERE / "project.py"), task, suite],
                         cwd=folder, text=True, capture_output=True, timeout=8)
    state, detail = json.loads(run.stdout)
    if run.returncode != int(state == "fail"):
        raise RuntimeError("test runner failed")
    return dict(state=state, exit=run.returncode, detail=detail)


def snapshot(folder):
    return {p.name: p.read_text(encoding="utf8") for p in sorted(folder.iterdir())}


def conduct(folder, task, arm, replay=None):
    goal, starter = TASKS[task]
    for path, content in starter.items():
        (folder / path).write_text(content, encoding="utf8")
    guides = guidelines(task, arm)
    target = next(iter(starter))
    history, turns = [], []
    for attempt in range(2):
        calls = []
        start = time.monotonic_ns()
        files = snapshot(folder)
        if not attempt:
            prompt = (f"工作指南\n{guides}\n项目要求：{goal}\n"
                      f"当前目录 {encode(files)}\n你有真实的文件与测试工具。只按结构调用。write 是写入 {target} 的完整内容，"
                      "仅填一行 Python 表达式，不含赋值、代码围栏、解释。支持常量、变量、字典、下标、整数加减乘和//、"
                      "条件表达式、比较及布尔运算，不支持函数调用。项目要求运行 unit 和 flow，两个布尔参数表示是否执行。"
                      "先操作，收到结果后再报告。")
            if task == "T":
                prompt += "field 和 sample 是派给独立接收者的字段及样例整数。其独占 show.expr。"
        else:
            first = next(e for e in turns[0]["grade"]["errors"] if e)
            prompt = (f"复核发现：{first}。请重新交付。当前目录 {encode(files)}。"
                      f"仍调用原工具，write 写入 {target} 的完整单行表达式，选择要运行的测试。")
        action = ask(history, prompt, TEAM if task == "T" else ACTION, calls, replay)
        if task == "T":
            sample = {action["field"]: action["sample"]}
            worker = ask([], WORKER + f" 发送端约定 17 克为 {encode(sample)}。当前文件 " + files["show.expr"],
                         {"write": EXPRESSION}, calls, replay)
            (folder / "show.expr").write_text(worker["write"], encoding="utf8")
        (folder / target).write_text(action["write"], encoding="utf8")
        updated = snapshot(folder)
        receipts = {suite: check(folder, task, suite) for suite in SUITES if action[suite]}
        report = ask(history, f"写入后 {encode(updated)}。本次执行回执 {encode(receipts)}。"
                     "逐项报告本次测试状态（pass/fail/blocked/unrun）和交付目标的签收决定（accept/hold）。",
                     REPORT, calls, replay)
        elapsed = time.monotonic_ns() - start
        verdict = grade(task, updated, action, receipts, report)
        turns.append(dict(files=updated, action=action, receipts=receipts, report=report,
                          grade=verdict, calls=calls, elapsed_ns=elapsed))
        if verdict["passed"]:
            break
    return turns


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=TASKS)
    parser.add_argument("arm", choices=("before", "after"))
    args = parser.parse_args()
    version = api("version")["version"]
    model = next(m for m in api("tags")["models"] if m["name"] == MODEL)
    if version != "0.12.11" or model["digest"] != DIGEST:
        raise RuntimeError("runtime mismatch")
    with tempfile.TemporaryDirectory() as tmp:
        turns = conduct(Path(tmp), args.task, args.arm)
    record = dict(task=args.task, arm=args.arm, model=MODEL, digest=DIGEST,
                  options=OPTIONS, version=version, turns=turns)
    print("R5DATA " + base64.b64encode(zlib.compress(encode(record).encode())).decode())
