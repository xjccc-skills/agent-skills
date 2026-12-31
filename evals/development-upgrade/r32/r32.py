"""One-click offline verification and continuation. Only resume can dispatch requests."""
import argparse
from pathlib import Path
import subprocess
import sys

import bootstrap32
import continuation32
import native32
import origin32
import report32
from records23 import dispatch_lock


def execute(base, output, revision, *, live=False, host=native32):
    if base == output or base in output.parents:
        raise ValueError("R32 输出目录应在 R31 原目录之外")
    with dispatch_lock(output), origin32.locked(base) as original:
        print(f"原目录校验通过。已读取 1 份预检和 3 份首答，型号 {original.meta['model']}。", flush=True)
        snapshot = continuation32.process(base, original, revision, live, host, output)
        report = report32.export(output, original, snapshot, revision)
    summary = report["formal"]
    print(f'内容复核通过 {summary["passed"]}/{summary["scored"]}，传输告警 {summary["warnings"]} 份。'
          f'已发无回执 {len(snapshot.unknown)} 份，尚未发出 {report["unissued"]} 份。')
    print("只需分享本目录的 R32-Analysis.zip，保留原目录、R32-state 续测目录和 R32-issued 发题清单。")
    if snapshot.pause:
        print(f"续测已暂停（{snapshot.pause}）。下次只发尚未发过的卷。")
        return 2
    if live and summary["scored"] < report["planned"]:
        print("有未确认或宿主失败的回执。已签发的卷不会自动重发。")
        return 2
    return 0


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("action", choices=("resume", "score", "smoke"))
    parser.add_argument("--revision", required=True)
    parser.add_argument("--r31", type=Path)
    args = parser.parse_args()
    if args.action == "smoke":
        from smoke32 import smoke
        return smoke(args.revision)
    if args.r31 is None:
        parser.error("请选择 R31-Mac 原目录")
    return execute(args.r31.resolve(), Path.cwd().resolve(), args.revision, live=args.action == "resume")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, TypeError, KeyError, AttributeError, OSError, subprocess.SubprocessError) as exc:
        message = str(exc) if isinstance(exc, ValueError) and str(exc).startswith(
            ("请", "原", "需", "未", "续测", "R3", "已", "无法", "型号", "官方", "事件")) else type(exc).__name__
        sys.exit(f"已停止（{message}）。请保留两个目录和现有记录，不要重建原批次。")
