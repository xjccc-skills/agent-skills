"""Same SQLite CLI, owners and budgets for both output formats."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import tempfile
import time
import zlib

from library10 import (GOALS, OWNERS, FIELDS, ROOT, TEXT, check, decode, install, path, public,
                       render, snapshot, validate_artifact)
import run as host

PINS = {
    "r9": ["e035457efa2b34a41ea5013ed7046a1d8b549c97", "dd4fe69e3145f56499f0d546ea6ab314027412d4",
           "f4470e140d143646bc00c0d8f1087461210ade0d"],
    "r10": ["9a98df0e5a0b02b4dd2d009df2b049af1b5a4d55", "c69f86597f1996a6bf5a0063f3e5976d307b43b7",
            "6a72811e5096dfd7c408644ca1908b5d9a646b9c"],
}
VERSION = "0.12.11"


def instruction(owner, arm):
    if arm == "r9":
        kind = "JSON 对象" if owner == "audit" else "单条 SQLite SELECT 语句，用 AS 指定列名，不使用 FROM"
        return f"write 填完整文件，仅含{kind}，无说明或围栏。"
    if owner == "audit":
        return "按馆名直接填写四个独立的状态字段，不加其他内容。"
    if owner == "restore":
        return ("condition 只填 SQLite 更新条件。incoming 选新值参数，prior 选旧值参数，fallback 填整数。"
                "宿主在条件成立且新值非 NULL 时采用新值，否则保留旧值，旧值缺失才用默认值。")
    return "按列分别填写 SQLite 标量表达式。宿主添加 SELECT 和 AS 列名。不要写 SELECT、AS 或分号。"


def propose(prompt, owner, arm, calls, replay):
    schema = {"write": TEXT} if arm == "r9" else FIELDS[owner]
    start = len(calls)
    try:
        host.ask([], prompt, schema, calls, replay)
    except ValueError:
        if len(calls) == start:
            raise
    response = calls[-1]["response"]
    if (response["model"] != host.MODEL or not response["done"] or response["done_reason"] != "stop"
            or not 0 < response["prompt_eval_count"] < host.OPTIONS["num_ctx"] - host.OPTIONS["num_predict"]
            or response["eval_count"] <= 0):
        raise ValueError("incomplete inference")
    reply = decode(response["message"]["content"], schema)
    return reply["write"] if arm == "r9" else render(owner, reply)


def trial(task, arm, replay=None):
    docs = "\n".join(subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
                     for oid in PINS[arm][:3 if task == "T" else 2])
    tests = public(task)
    calls, turns = [], []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "library"
        install(folder)
        start = time.monotonic_ns()
        current = check(folder, tests)
        initial = current
        errors = {}
        for _ in range(2):
            before = snapshot(folder, task)
            bad = {r["target"] for r in current if not r["passed"]} | set(errors)
            rejected = {}
            for owner in OWNERS[task]:
                if owner not in bad and bad != {"flow"}:
                    continue
                target = path(folder, owner)
                seen = [r for r in current if not r["passed"] and r["target"] in (owner, "flow")]
                intro = "" if owner == "read" else docs + "\n"
                handoff = ""
                if owner == "read":
                    wire = check(folder, [tests[0]])[0]
                    handoff = "\n发送端实测 " + host.encode(wire)
                prompt = (intro + "图书馆 CLI 项目。仅修改 " + target.name + "。" + GOALS[owner]
                          + "\n当前内容 " + target.read_text() + handoff + "\n检查反馈 "
                          + host.encode([errors.get(owner), *seen[:2]]) + "\n" + instruction(owner, arm))
                try:
                    proposal = propose(prompt, owner, arm, calls, replay)
                    if arm == "r10":
                        validate_artifact(owner, proposal)
                except (ValueError, UnicodeError) as exc:
                    if str(exc) in ("request differs", "incomplete inference"):
                        raise
                    rejected[owner] = str(exc)
                    continue
                target.write_text(proposal)
                if arm == "r10":
                    own = check(folder, [t for t in tests if t[0] == owner])
                    error = next((r["error"] for r in own if "error" in r), None)
                    if error is not None:
                        target.write_text(before[owner])
                        rejected[owner] = error
            current = check(folder, tests)
            files = snapshot(folder, task)
            turns.append(dict(files=files, rejected=rejected, receipts=current))
            if (not rejected and all(r["passed"] for r in current)) or (files == before and rejected == errors):
                break
            errors = rejected
        elapsed = time.monotonic_ns() - start
    return dict(task=task, arm=arm, model=host.MODEL, digest=host.DIGEST, version=VERSION,
                options=host.OPTIONS, elapsed_ns=elapsed, calls=calls, initial=initial, turns=turns)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=OWNERS)
    parser.add_argument("arm", choices=PINS)
    args = parser.parse_args()
    model = next(m for m in host.api("tags")["models"] if m["name"] == host.MODEL)
    if host.api("version")["version"] != VERSION or model["digest"] != host.DIGEST:
        raise ValueError("unexpected local runtime or model")
    row = trial(args.task, args.arm)
    print("R10DATA " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
