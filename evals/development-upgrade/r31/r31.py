"""R31 Mac entry point. Offline operations never enumerate models or launch a host."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import campaign31 as c
import journal31
import native31
from records23 import dispatch_lock
import report31


def execute(base, action, revision, requested=None, *, select=native31.select,
            request=native31.request, verify=native31.verified):
    private = base / "private"
    private.mkdir(mode=0o700, exist_ok=True)
    with dispatch_lock(private):
        batches = journal31.history(private, revision)
        if not batches and action != "run":
            raise ValueError("没有可复算或补测的批次，请先运行 run")
        previous = batches[-1][0] if batches else {}
        model = previous.get("model", requested)
        if requested is not None and requested != model:
            raise ValueError("同一系列不允许换型号")
        blocks = previous.get("incomplete", c.BLOCKS)
        if action == "repair" and not blocks:
            raise ValueError("所有对照组均有可评分记录，无需补测")
        if action == "repair" or action == "run" and not batches:
            version, name = select(model)
            folder = private / f"round-{len(batches)+1:04d}"
            try:
                journal31.start(folder, version, name, revision, blocks, previous.get("root"), request, verify)
            except KeyboardInterrupt:
                print("已中断。没有回执的已发请求会单独标记。")
            batches = journal31.history(private, revision)
        if not batches:
            raise ValueError("未生成计划")
        report31.export(base, batches)
        latest, rows, _ = batches[-1]
        if latest["incomplete"]:
            reason = "登录或 CLI 版本变化" if latest["paused"] else "批次中断"
            if rows and journal31.stop(rows[-1]):
                reason = rows[-1]["reason"] or "预检未通过"
            print(f"已暂停（{reason}）。原批次不会重发。排查后用 repair 单独补测。")
            return 0 if action == "score" else 2
        print("所有对照组已收齐，分批结果见 REPORT.md。")
        return 0


def smoke(revision):
    from test_runner28 import answer
    from test_transport31 import ANSWER, END, START, VERSION, stream
    from transport31 import capture
    model = "gpt-offline"
    _, trials = c.build(model, VERSION, revision, "0" * 16, c.BLOCKS)
    answers = {t.paper.text: answer(t.row["task"]) for t in trials}

    def mock(name, version, prompt):
        message = dict(ANSWER, item=dict(ANSWER["item"], text=answers[prompt]))
        return dict(saved=capture(stream([*START, message, END]), 0, version), ns=1, failure="")

    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        code = execute(base, "run", revision, select=lambda _: (VERSION, model), request=mock, verify=lambda _: True)
        [(meta, rows, events)] = journal31.history(base / "private", revision)
        if (code or meta["incomplete"] or len(rows) != 21 or len(events) != 21
                or not all(r["complete"] for r in rows) or len(list(report31.pairs(rows))) != 22):
            raise ValueError("模拟收卷或离线复算失败")
    print("离线自检通过。1+20 份均为模拟数据，未调用模型，不计入实测。")


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("action", choices=("run", "score", "repair", "smoke"))
    parser.add_argument("--revision", required=True)
    parser.add_argument("--model")
    args = parser.parse_args()
    if args.action in ("score", "smoke") and args.model is not None:
        parser.error("离线操作不接受 --model")
    if args.action == "smoke":
        return smoke(args.revision)
    return execute(Path.cwd(), args.action, args.revision, args.model)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        sys.exit(f"已停止（{type(exc).__name__}）。请保留目录，核对版本、ChatGPT 登录和文件完整性。")
