"""Run one isolated assignment or replay native tool responses offline."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import tempfile
import time
import zlib

from parcel11 import (GOALS, OWNERS, ROOT, check, install, path, public, render, review_scans,
                      schema, snapshot, validate_artifact)
from output_contract import decode
from repair_loop import same_results
import run as host

PINS = {
    "r10": ["9a98df0e5a0b02b4dd2d009df2b049af1b5a4d55", "c69f86597f1996a6bf5a0063f3e5976d307b43b7",
            "6a72811e5096dfd7c408644ca1908b5d9a646b9c"],
    "r11": ["9c72dd9ac2c35b0a414b690fea50c9ae5b0397c5", "279b09fbc74d245899f629f9f0ebe9415bb8a634",
            "98991f9b95c04f3bf7fdc4e774bee00b87e85e46"],
}
VERSION = "0.12.11"


def section(text, heading):
    return text.split("\n## " + heading + "\n", 1)[1].split("\n## ", 1)[0].strip()


def guidance(docs, arm, owner, retry):
    if arm == "r10":
        return "" if owner == "read" else "\n".join(docs)
    cc, dd = docs[:2]
    parts = [section(dd, "Local work")]
    if owner in ("invoice", "boxes"):
        parts.append(section(cc, "Behavior"))
    if owner in ("audit", "restore"):
        parts.append(section(dd, "Evidence" if owner == "audit" else "Recovery"))
    if owner in ("send", "read"):
        parts.append(section(docs[2], "Handoff"))
    if retry:
        parts.extend([section(dd, "Retry"), section(cc, "Repair")])
    return "\n".join(parts)


def instruction(owner, arm):
    if owner == "audit":
        return "逐站填写状态。仅输出指定字段。"
    if owner == "restore":
        return ("condition 只填 SQLite 更新条件。incoming 选新值参数，prior 选旧值参数，fallback 填整数。"
                "宿主在条件成立且新值非 NULL 时采用新值，否则保留旧值，旧值缺失才用默认值。")
    keep = "宿主原样保留 amount，仅填 waive。" if owner == "invoice" and arm == "r11" else ""
    return keep + "按列分别填 SQLite 整数表达式。宿主添加 SELECT 和 AS。允许 CASE，函数仅 coalesce、ifnull、abs。不要写 SELECT、AS 或分号。"


def feedback(rows, owner, arm, retry):
    own = [r for r in rows if r["target"] == owner]
    failed = [r for r in own if not r["passed"]]
    if owner == "audit":
        return [] if not retry else [r["sample"]["hall"] for r in failed]
    if arm == "r10" or not retry or not failed:
        return failed[:2]
    anchor = failed[0]
    adjacent = [r for r in own if r["expected"] != anchor["expected"] and
                sum(v != r["sample"][k] for k, v in anchor["sample"].items()) == 1]
    return [anchor, *(adjacent or failed[1:])[:1]]


def propose(prompt, fields, calls, replay):
    start = len(calls)
    try:
        host.ask([], prompt, fields, calls, replay)
    except ValueError:
        if len(calls) == start:
            raise
    response = calls[-1]["response"]
    if (response["model"] != host.MODEL or response["done"] is not True or response["done_reason"] != "stop"
            or not 0 < response["prompt_eval_count"] < host.OPTIONS["num_ctx"] - host.OPTIONS["num_predict"]
            or response["eval_count"] <= 0):
        raise RuntimeError("incomplete inference")
    return decode(response["message"]["content"], fields)


def outcomes(rows):
    return {str(i): r for i, r in enumerate(rows)}


def trial(task, arm, replay=None):
    docs = [subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT).decode()
            for oid in PINS[arm][:3 if task == "T" else 2]]
    tests = public(task)
    calls, turns = [], []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "parcel"
        install(folder)
        start = time.monotonic_ns()
        initial = current = check(folder, tests)
        errors = {}
        stopped = "budget"
        for index in range(2 if task == "R" else 3):
            before = snapshot(folder, task)
            bad = {r["target"] for r in current if not r["passed"]} | set(errors)
            rejected, claims, audit = {}, None, None
            retry = index > 0 or task == "R"
            for owner in OWNERS[task]:
                if owner not in bad and bad != {"flow"}:
                    continue
                target = path(folder, owner)
                intro = guidance(docs, arm, owner, retry)
                wire = check(folder, tests[:1])[0] if owner == "read" else None
                seen = feedback(current, owner, arm, retry)
                prompt = (intro + "\n包裹分拣 CLI。仅修改 " + target.name + "。" + GOALS[owner]
                          + "\n当前文件 " + target.read_text()
                          + ("\n发送端实测 " + host.encode(wire) if wire else "")
                          + "\n检查反馈 " + host.encode([errors.get(owner), *seen]) + "\n" + instruction(owner, arm))
                try:
                    reply = propose(prompt, schema(owner, arm), calls, replay)
                    if owner == "audit":
                        claims = reply
                        if arm == "r11":
                            audit = review_scans(folder, claims)
                            reply = audit["decisions"]
                    proposal = render(owner, reply, arm)
                    if owner != "audit":
                        validate_artifact(owner, proposal)
                except ValueError as exc:
                    if str(exc) == "request differs":
                        raise
                    rejected[owner] = str(exc)
                    continue
                target.write_text(proposal)
                own = check(folder, [t for t in tests if t[0] == owner])
                error = next((r["error"] for r in own if "error" in r), None)
                if error is not None:
                    target.write_text(before[owner])
                    rejected[owner] = error
            previous = current
            current = check(folder, tests)
            files = snapshot(folder, task)
            turns.append(dict(files=files, rejected=rejected, receipts=current, claims=claims, audit=audit))
            if not rejected and all(r["passed"] for r in current):
                stopped = "passed"
                break
            if arm == "r11" and retry and not rejected and same_results(outcomes(previous), outcomes(current)):
                stopped = "equivalent"
                break
            if files == before and rejected == errors:
                stopped = "unchanged"
                break
            errors = rejected
        elapsed = time.monotonic_ns() - start
    return dict(task=task, arm=arm, model=host.MODEL, digest=host.DIGEST, version=VERSION,
                options=host.OPTIONS, elapsed_ns=elapsed, calls=calls, initial=initial, turns=turns, stopped=stopped)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=OWNERS)
    parser.add_argument("arm", choices=PINS)
    args = parser.parse_args()
    model = next(m for m in host.api("tags")["models"] if m["name"] == host.MODEL)
    if host.api("version")["version"] != VERSION or model["digest"] != host.DIGEST:
        raise ValueError("unexpected local runtime or model")
    row = trial(args.task, args.arm)
    print("R11DATA " + base64.b64encode(zlib.compress(host.encode(row).encode())).decode())
