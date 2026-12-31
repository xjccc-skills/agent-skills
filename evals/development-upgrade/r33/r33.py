"""Run or resume the 24 trials, or inspect the journal without invoking a host."""
import argparse
from pathlib import Path
import subprocess
import sys

import bootstrap33
import campaign33
import host33
from records23 import dispatch_lock
import report33
from session33 import open_session


def execute(folder, revision, *, live=False, host=host33):
    with dispatch_lock(folder):
        session = open_session(folder, revision, host if live else None)
        rows, events = session.replay()
        pause = ""
        if live and len(rows) < campaign33.COUNT:
            try:
                pause = session.dispatch(host)
            except KeyboardInterrupt:
                pause = "interrupted"
            # The on-disk intent determines whether an interrupted call can be retried.
            session = open_session(folder, revision)
            rows, events = session.replay()
        meta = report33.export(session, rows, events, pause)
    summary = meta["overall"]
    print(f'整卷通过 {summary["passed"]}/{summary["scored"]}，宿主错误 {summary["errors"]}，'
          f'无回执 {summary["unknown"]}，未签发 {meta["unissued"]}。')
    print("已导出 R33-Analysis.zip。只分享这个文件，保留本机的 private 和发题清单。")
    if pause:
        print(f"已暂停（{pause}）。再次运行只发尚未签发的卷。")
    return 2 if live and (pause or summary["scored"] != campaign33.COUNT) else 0


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("action", choices=("run", "score", "smoke"))
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    if args.action == "smoke":
        from smoke33 import smoke
        return smoke(args.revision)
    return execute(Path.cwd(), args.revision, live=args.action == "run")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, subprocess.SubprocessError) as exc:
        message = str(exc) if isinstance(exc, ValueError) and str(exc).startswith(
            ("请", "原", "需", "未", "续测", "R3", "已", "无法", "型号", "客户端", "官方", "事件", "版本")) else type(exc).__name__
        sys.exit(f"已停止（{message}）。请检查登录、目录权限或记录，保留原文件夹。")
