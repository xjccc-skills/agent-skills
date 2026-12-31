"""Resume the original trial sequence. Each intent is durable before the CLI is started."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from bootstrap32 import HERE
import campaign31 as c
import grade32
import journal31
import native31
import native32
from origin32 import PREFIX, REMAINING
from paper import digest, encode
from records23 import dispatch_lock


@dataclass(frozen=True)
class Snapshot:
    rows: list
    events: list
    unknown: list
    issued: int
    pause: str = ""


def state_path(base, origin):
    # Independent of the unzip location, so two launchers sharing R31 also share a lock.
    return base.parent / ("R32-state-" + origin.meta["plan"][:16])


def binding(origin, revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("R32 版本无效")
    code = {f.name: digest(f.read_bytes()) for f in HERE.glob("*.py") if not f.name.startswith("test_")}
    return dict(revision=revision, implementation=c.fingerprint(code), plan=origin.meta["plan"],
                original=origin.root, review=c.fingerprint(origin.review), strategy=native32.STRATEGY)


def _write(target, data):
    folder = target.parent
    payload = encode(dict(value=data, sha256=c.fingerprint(data))).encode()
    with TemporaryDirectory(dir=folder) as tmp:
        path = Path(tmp) / "checkpoint"
        with path.open("xb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        path.replace(target)
        fd = os.open(folder, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _save(folder, header, attempts):
    _write(folder / "continuation.json", dict(header=header, attempts=attempts))


def _markers(folder, output):
    name = folder.name.replace("R32-state-", "R32-issued-") + ".json"
    return (folder.parent / name, output / name)


def _progress(header, attempts):
    return dict(batch=c.fingerprint(header), ids=[a["id"] for a in attempts])


def _check_markers(markers, header, attempts):
    # The shared marker covers a fresh launcher. The launcher marker also survives
    # moving the old folder separately. Either can catch loss or rollback of the journal.
    for path in markers:
        if path.is_symlink():
            raise ValueError("续测进度文件不能是符号链接")
        if path.exists():
            mark = journal31.read(path)
            count = len(mark["ids"])
            if count > len(attempts) or mark != _progress(header, attempts[:count]):
                raise ValueError("续测状态缺失或倒退，已停止以免重复发题")
        elif path == markers[0] and attempts and any(a["receipt"] is not None for a in attempts):
            raise ValueError("续测发题记录不完整，已停止以免重复发题")


def _open(folder, header):
    if folder.is_symlink():
        raise ValueError("续测目录不能是符号链接")
    if not folder.exists():
        with TemporaryDirectory(dir=folder.parent) as tmp:
            ready = Path(tmp) / "new"
            ready.mkdir(mode=0o700)
            _save(ready, header, [])
            try:
                ready.rename(folder)
            except OSError:
                if not folder.is_dir() or folder.is_symlink():
                    raise
    return dispatch_lock(folder)


def load_attempts(folder, header):
    checkpoint = folder / "continuation.json"
    if not checkpoint.is_file() or checkpoint.is_symlink():
        raise ValueError("续测状态缺失，请保留现场，不能从头发题")
    state = journal31.read(checkpoint)
    if state.keys() != {"header", "attempts"} or state["header"] != header:
        raise ValueError("续测版本、原始批次或离线判定与上次不一致")
    attempts = state["attempts"]
    if not isinstance(attempts, list) or len(attempts) > REMAINING:
        raise ValueError("发题记录数量异常")
    return attempts


def replay(origin, attempts, pause=""):
    rows, events, unknown = origin.rows.copy(), origin.events.copy(), []
    for i, attempt in enumerate(attempts, PREFIX):
        trial = origin.trials[i]
        if (attempt.keys() != {"id", "cli", "receipt"} or attempt["id"] != trial.row["id"]
                or not native31.VERSION.fullmatch(attempt["cli"])):
            raise ValueError("续测题号、版本或顺序异常")
        if attempt["receipt"] is None:
            unknown.append(i)
            continue
        row, event = grade32.evaluate(trial, attempt["receipt"], attempt["cli"])
        row.update(source="R32", original_status=None, original_complete=None, cli=attempt["cli"], ordinal=i)
        rows.append(row)
        events.append(event)
    return Snapshot(rows, events, unknown, len(attempts), pause)


def _issue(origin, folder, header, attempts, host, markers):
    model = origin.meta["model"]
    version, selected = host.select(model)
    if selected != model or not native31.VERSION.fullmatch(version):
        raise ValueError("型号或版本校验失败")
    print(f"继续使用 {model}，{version}。原预检和三份首答不重发。", flush=True)
    for trial in origin.trials[PREFIX + len(attempts):]:
        if not host.verified(version):
            return "adapter_changed"
        print(f"续测 {len(attempts)+1}/{REMAINING}，正式卷 {PREFIX+len(attempts)}/20", flush=True)
        intent = dict(id=trial.row["id"], cli=version, receipt=None)
        attempts.append(intent)
        _save(folder, header, attempts)
        for path in markers:
            _write(path, _progress(header, attempts))
        receipt = host.request(model, version, trial.paper.text)
        intent["receipt"] = receipt
        _save(folder, header, attempts)
        row, _ = grade32.evaluate(trial, receipt, version)
        if row["transport"] == "error":
            return row["reason"] or "host_error"
    return ""


def process(base, origin, revision, live, host, output):
    folder = state_path(base, origin)
    header = binding(origin, revision)
    markers = _markers(folder, output)
    if not folder.exists():
        _check_markers(markers, header, [])
        if not live:
            return replay(origin, [])
    with _open(folder, header):
        attempts = load_attempts(folder, header)
        _check_markers(markers, header, attempts)
        prior = replay(origin, attempts)
        if not live or len(attempts) == REMAINING:
            return prior
        try:
            pause = _issue(origin, folder, header, attempts, host, markers)
        except KeyboardInterrupt:
            pause = "interrupted"
        # Reload durable intents even if a signal interrupted response collection.
        return replay(origin, load_attempts(folder, header), pause)
