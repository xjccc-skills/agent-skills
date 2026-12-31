"""One alternative second request on four observed, single-owner failures."""
import argparse
import base64
import json
from pathlib import Path
import tempfile
import time
import zlib

from parcel11 import (GOALS, HERE, OWNERS, check, install, path, public, render,
                      schema, snapshot, validate_artifact)
from trial11 import VERSION, feedback, host, instruction, propose

TASKS = "ABDR"


def original(task):
    if task not in TASKS:
        raise ValueError("unknown diagnostic")
    rows = (json.loads(line) for line in (HERE / "results.jsonl").read_text().splitlines())
    row, = (r for r in rows if r["arm"] == "r11" and r["task"] == task)
    return row


def prompt_for(owner, first, previous):
    example = first["receipts"][0]["sample"]
    values = ", ".join(":" + k for k in example)
    failure = first["rejected"].get(owner)
    cases = feedback(first["receipts"], owner, "r11", True)
    reason = ("SQLite 拒绝上次输出，磁盘文件已回滚。错误 " + failure if failure else
              "上次输出可以执行，结果不符合要求。逐个核对每个输入的作用。")
    return ("修复 SQLite 文件中的表达式。" + GOALS[owner] + "\n" + instruction(owner, "r11")
            + "\n只允许这些命名参数，冒号必不可少 " + values
            + "\n" + reason + "\n上次输出 " + previous
            + "\n磁盘内容 " + first["files"][owner] + "\n项目回执 " + host.encode(cases)
            + "\n重写表达式，不能重复失败写法。整数除法截断。此轮不用任何函数。"
              "只用上述参数、整数、括号、算术、比较、AND、OR、IS NULL、IS NOT NULL 或 CASE WHEN。"
              "禁止花括号、表名和 FROM。每个参数前必须有英文冒号。")


def retry(row, replay=None):
    task = row["task"]
    owner, = OWNERS[task]
    first = row["turns"][0]
    previous = row["calls"][0]["response"]["message"]["content"]
    tests = public(task)
    calls, rejected = [], {}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "parcel"
        install(folder)
        target = path(folder, owner)
        target.write_text(first["files"][owner])
        start = time.monotonic_ns()
        if check(folder, tests) != first["receipts"]:
            raise ValueError("first candidate differs")
        prompt = prompt_for(owner, first, previous)
        try:
            reply = propose(prompt, schema(owner, "r11"), calls, replay)
            proposal = render(owner, reply, "r11")
            validate_artifact(owner, proposal)
            target.write_text(proposal)
            error = next((r["error"] for r in check(folder, tests) if "error" in r), None)
            if error is not None:
                target.write_text(first["files"][owner])
                rejected[owner] = error
        except ValueError as exc:
            if str(exc) == "request differs":
                raise
            rejected[owner] = str(exc)
        receipts = check(folder, tests)
        files = snapshot(folder, task)
        elapsed = time.monotonic_ns() - start
    return dict(task=task, source=row["job"], model=host.MODEL, digest=host.DIGEST, version=VERSION,
                options=host.OPTIONS, elapsed_ns=elapsed, calls=calls, files=files, rejected=rejected,
                receipts=receipts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=TASKS)
    args = parser.parse_args()
    model = next(m for m in host.api("tags")["models"] if m["name"] == host.MODEL)
    if host.api("version")["version"] != VERSION or model["digest"] != host.DIGEST:
        raise ValueError("unexpected local inference environment")
    row = retry(original(args.task))
    print("R11RETRY " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
