"""Run or resume the 24 trials, or inspect the journal without invoking a host."""
import argparse
from fnmatch import fnmatchcase
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory

import bootstrap37
import campaign37
from continuation32 import _write
import host33
import journal31
from records23 import dispatch_lock
import repairs37
import report37
import session33
from r35 import _replay_pause

MARKER = "R37-issued.json"


class Session(session33.Session):
    """R33 owns the same two-phase journal and calls the supplied trial's score method."""

    @property
    def issued(self):
        return self.folder / MARKER


def open_session(folder, revision, host=None):
    if any(fnmatchcase(path.name.casefold(), pattern) for path in folder.iterdir()
           for pattern in ("r3[1-6]-issued*.json", "r3[1-6]-analysis.zip")):
        raise ValueError("请将 R37 解压到独立目录，保留往轮记录")
    private = folder / "private"
    checkpoint = private / "continuation.json"
    marker = folder / MARKER
    report = folder / report37.ARCHIVE
    if any(path.is_symlink() for path in (private, checkpoint, marker, report)):
        raise ValueError("续测记录不能是符号链接")
    if not private.exists():
        if marker.exists() or report.exists():
            raise ValueError("续测目录缺失，拒绝重建新批次")
        if host is None:
            raise ValueError("未找到本包的 private 记录，请先运行 run.command")
        version, model = host.select()
        header, trials = campaign37.build(model, version, revision, secrets.token_hex(8))
        with TemporaryDirectory(dir=folder) as temp:
            staging = Path(temp) / "private"
            staging.mkdir(mode=0o700)
            _write(staging / "continuation.json", dict(header=header, attempts=[]))
            staging.rename(private)
        return Session(folder, header, trials, [])
    if not checkpoint.is_file():
        raise ValueError("续测记录缺失，请保留原目录")
    state = journal31.read(checkpoint)
    if (not isinstance(state, dict) or state.keys() != {"header", "attempts"}
            or not isinstance(state["header"], dict)):
        raise ValueError("续测文件结构异常")
    saved = state["header"]
    header, trials = campaign37.build(saved["model"], saved["version"], revision, saved["seed"])
    if saved != header:
        raise ValueError("版本、材料、评分器或发题顺序与原批次不一致")
    return Session(folder, header, trials, state["attempts"])


def execute(folder, revision, *, live=False, host=host33):
    with dispatch_lock(folder):
        calibration = repairs37.calibrate()
        session = open_session(folder, revision, host if live else None)
        rows, events = session.replay()
        pause = _replay_pause(rows)
        if live and len(rows) < campaign37.COUNT:
            try:
                pause = session.dispatch(host)
            except KeyboardInterrupt:
                pause = "interrupted"
            # Count the durable intent even if interruption occurred before the host call.
            session = open_session(folder, revision)
            rows, events = session.replay()
        # An interrupt after the last intent leaves no next dispatch to repair its mirror.
        if (live and len(rows) == campaign37.COUNT and rows[-1]["status"] == "unknown"
                and journal31.read(session.issued) != session.progress()):
            _write(session.issued, session.progress())
        meta = report37.export(session, rows, events, pause, calibration)
    summary = meta["overall"]
    print(f'修复成功 {summary["passed"]}/{summary["scored"]}，宿主错误 {summary["errors"]}，'
          f'无回执 {summary["unknown"]}，未签发 {meta["unissued"]}。')
    rate = summary["stable_success_rate"]
    stable = f'{rate["n"]}/{rate["d"]}' if rate["d"] else "暂无完整配对"
    print(f'可运行补丁 {summary["valid"]} 份，引入回归 {summary["regressions"]} 份，'
          f'两轮均通过 {stable}，数据不足 {summary["stability"]["incomplete"]} 组。')
    print("已导出 R37-Analysis.zip，内含脱敏差异。只分享这个文件，保留本机的 private 和发题清单。")
    if meta["unissued"]:
        print(f"已暂停（{pause}）。在原目录运行 run.command 续测，只发尚未签发的卷。")
    elif summary["unknown"] or summary["errors"]:
        print("全部已签发，缺少回执或宿主报错的卷不会重发。")
    return 2 if live and (pause or summary["scored"] != campaign37.COUNT) else 0


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("action", choices=("run", "score", "smoke"))
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    if args.action == "smoke":
        from smoke37 import smoke
        return smoke(args.revision)
    return execute(Path.cwd(), args.revision, live=args.action == "run")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError,
            subprocess.SubprocessError) as exc:
        message = str(exc) if isinstance(exc, ValueError) and str(exc).startswith(
            ("请", "原", "需", "未", "续测", "R3", "已", "无法", "型号", "客户端", "官方", "事件", "版本")) else type(exc).__name__
        sys.exit(f"已停止（{message}）。请检查登录、目录权限或记录，保留原文件夹。")
