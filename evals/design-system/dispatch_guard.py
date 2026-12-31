"""Pause new work without revoking claims or retrying uncertain requests."""
import argparse
import json
from pathlib import Path
import tempfile
from threading import Lock


def _limit(value):
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("暂停阈值应为非负整数")
    return number


def options(parser):
    parser.add_argument("--pause-errors", type=_limit, default=2,
                        help="pause the batch after consecutive request or browser failures (default 2, 0 disables)")
    parser.add_argument("--pause-invalid", type=_limit, default=3,
                        help="pause a model after consecutive invalid outputs (default 3, 0 disables)")


class DispatchGuard:
    """One invocation, one host. Lock only claim creation and short counter updates."""

    def __init__(self, args):
        self.errors = args.pause_errors
        self.invalid = args.pause_invalid
        self._lock = Lock()
        self._stopped = False
        self._consecutive = 0
        self._by_model = {}
        self._invalid = {}
        self.paused = []

    def describe(self):
        def threshold(n):
            return f"连续 {n} 次" if n else "关闭"
        print(f"整批错误暂停 · {threshold(self.errors)}　单型号无效暂停 · {threshold(self.invalid)}")

    def stop(self):
        with self._lock:
            self._stopped = True

    def claim(self, model: str, marker: Path) -> bool:
        with self._lock:
            if self._stopped:
                return False
            if self.errors and self._consecutive >= self.errors:
                reason = f"连续 {self.errors} 次请求或渲染失败，暂停整批"
            elif self.invalid and self._invalid.get(model, 0) >= self.invalid:
                reason = f"{model} 连续 {self.invalid} 份输出无效，暂停该型号"
            else:
                marker.touch(exist_ok=False)
                return True
            if reason not in self.paused:
                print(reason, flush=True)
                self.paused.append(reason)
            return False

    def record(self, model: str, outcome: str):
        # A healthy worker must not mask repeated failures on a concurrent worker.
        with self._lock:
            failed = outcome == "missing"
            # Once the limit is reached, a late success already in flight cannot reopen this model.
            streak = self._invalid.get(model, 0)
            if self.invalid and streak < self.invalid:
                self._invalid[model] = streak + 1 if outcome == "invalid" else 0
            self._by_model[model] = self._by_model.get(model, 0) + 1 if failed else 0
            if self.errors and self._consecutive < self.errors:
                self._consecutive = max(self._consecutive + 1, self._by_model[model]) if failed else 0


def require_directories(out, *folders):
    for folder in folders:
        path = out / folder
        if path.is_symlink() or not path.is_dir():
            raise ValueError(f"批次目录 {folder}/ 缺失或不是独立目录，请恢复原批次")


def _issued(out):
    return {p.name for p in (out / "issued").iterdir() if p.is_file()}


def checkpoint(out, paused):
    # Written before the partial report. After an interruption newer markers are also final.
    state = dict(issued=sorted(_issued(out)), paused=list(paused))
    with tempfile.NamedTemporaryFile(dir=out, mode="w", encoding="utf-8", delete=False) as stream:
        json.dump(state, stream, ensure_ascii=False)
    Path(stream.name).replace(out / "dispatch.json")


def check_progress(out, report):
    path = out / "dispatch.json"
    if not path.exists():
        if (out / report).exists():
            raise ValueError("已有报告但缺少签发记录，请恢复原批次")
        return []
    saved = json.loads(path.read_bytes())
    if (not isinstance(saved, dict) or not isinstance(saved.get("issued"), list)
            or not all(isinstance(v, str) for v in saved["issued"])
            or not isinstance(saved.get("paused"), list) or not all(isinstance(v, str) for v in saved["paused"])
            or not set(saved["issued"]) <= _issued(out)):
        raise ValueError("缺少签发标记或暂停记录无效，停止派发")
    return saved["paused"]
