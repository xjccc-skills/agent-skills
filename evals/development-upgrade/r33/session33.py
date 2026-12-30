"""One local batch. Publish intents before inference and never replay an issued ID."""
from dataclasses import dataclass
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory

import bootstrap33
import campaign33 as campaign
from continuation32 import _write
import journal31


@dataclass
class Session:
    folder: Path
    header: dict
    trials: list
    attempts: list

    @property
    def checkpoint(self):
        return self.folder / "private" / "continuation.json"

    @property
    def issued(self):
        return self.folder / "R33-issued.json"

    def save(self):
        _write(self.checkpoint, dict(header=self.header, attempts=self.attempts))

    def progress(self):
        return dict(plan=self.header["plan"], ids=[x["id"] for x in self.attempts])

    def verify(self):
        if (not isinstance(self.attempts, list) or len(self.attempts) > len(self.trials)
                or self.issued.is_symlink() or self.attempts and not self.issued.is_file()):
            raise ValueError("续测进度缺失，请保留原目录")
        for record, trial in zip(self.attempts, self.trials):
            if (not isinstance(record, dict) or record.keys() != {"id", "receipt"}
                    or record["id"] != trial.row["id"]):
                raise ValueError("续测题号与原顺序不一致")
        if not self.issued.exists():
            return  # An atomic initial checkpoint can exist before the first progress file.
        actual = journal31.read(self.issued)
        if actual != self.progress():
            # A crash between writing an intent and its mirror can leave one unknown.
            if (not self.attempts or self.attempts[-1]["receipt"] is not None
                    or actual != dict(plan=self.header["plan"], ids=self.progress()["ids"][:-1])):
                raise ValueError("续测进度不一致，已停止以免重复发题")

    def replay(self):
        self.verify()
        rows, events = [], []
        for attempt, trial in zip(self.attempts, self.trials):
            if attempt["receipt"] is None:
                rows.append(dict(trial.row, status="unknown", transport="unknown", complete=None))
                continue
            row, event = campaign.evaluate(trial, attempt["receipt"], self.header["version"])
            rows.append(row)
            events.append(event)
        return rows, events

    def dispatch(self, host):
        version, model = self.header["version"], self.header["model"]
        if host.select(model) != (version, model):
            raise ValueError("客户端版本或型号变化，无法混入原批次")
        # Reconcile a single interrupted publication before reserving another ID.
        # Only the caller holding the batch lock and having verified both files gets here.
        _write(self.issued, self.progress())
        print(f"型号 {model} · {version}，已签发 {len(self.attempts)}/{campaign.COUNT}。", flush=True)
        for trial in self.trials[len(self.attempts):]:
            if not host.verified(version):
                return "adapter_changed"
            print(f"正在测试 {trial.row['ordinal']}/{campaign.COUNT}", flush=True)
            attempt = dict(id=trial.row["id"], receipt=None)
            self.attempts.append(attempt)
            self.save()
            _write(self.issued, self.progress())
            receipt = host.request(model, version, trial.text)
            attempt["receipt"] = receipt
            self.save()
            row, _ = campaign.evaluate(trial, receipt, version)
            if row["transport"] == "error":
                return row["reason"] or "host_error"
        return ""


def open_session(folder, revision, host=None):
    private = folder / "private"
    checkpoint = private / "continuation.json"
    marker = folder / "R33-issued.json"
    if any(path.is_symlink() for path in (private, checkpoint, marker)):
        raise ValueError("续测记录不能是符号链接")
    if not private.exists():
        if marker.exists() or (folder / "R33-Analysis.zip").exists():
            raise ValueError("续测目录缺失，拒绝重建新批次")
        if host is None:
            raise ValueError("未找到本包的 private 记录，请先运行 run.command")
        version, model = host.select()
        header, trials = campaign.build(model, version, revision, secrets.token_hex(8))
        with TemporaryDirectory(dir=folder) as temp:
            staging = Path(temp) / "private"
            staging.mkdir(mode=0o700)
            _write(staging / "continuation.json", dict(header=header, attempts=[]))
            staging.rename(private)
        return Session(folder, header, trials, [])
    if not checkpoint.is_file():
        raise ValueError("续测记录缺失，请保留原目录")
    state = journal31.read(checkpoint)
    if not isinstance(state, dict) or state.keys() != {"header", "attempts"}:
        raise ValueError("续测文件结构异常")
    saved = state["header"]
    header, trials = campaign.build(saved["model"], saved["version"], revision, saved["seed"])
    if saved != header:
        raise ValueError("版本、材料、评分器或发题顺序与原批次不一致")
    return Session(folder, header, trials, state["attempts"])
