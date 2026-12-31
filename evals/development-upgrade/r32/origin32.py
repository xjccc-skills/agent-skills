"""Read one sealed R31 run without creating or rewriting any R31 files."""
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl

import bootstrap32
import campaign31 as c
import grade32
import grading27
import journal31
from paper import decode, encode
from replay31 import archived_guides

BASE = "1de92ab53f249e09a4b9bc3bdde2530edbfa3574"
PREFIX = 4  # One passed gate and the original three first answers.
REMAINING = 17


@dataclass(frozen=True)
class Origin:
    meta: dict
    root: str
    trials: list
    rows: list
    events: list
    review: dict
    review_found: bool


@contextmanager
def locked(base):
    private = base / "private"
    lock = private / ".dispatch.lock"
    # R31 creates the lock before publishing its first plan. Never create a missing lock here.
    if any(p.is_symlink() for p in (private, lock, private / "round-0001")):
        raise ValueError("请直接选择原始 R31 目录，私有批次不能是符号链接")
    if not lock.is_file():
        raise ValueError("请选择上次实际运行的 R31-Mac 文件夹，保留原 private 目录")
    with lock.open("rb") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("原批次正在写入，请等它结束后再运行") from exc
        yield inspect(base)


def _sealed(private):
    folder = private / "round-0001"
    if list(private.glob("round-*")) != [folder]:
        raise ValueError("需要唯一的 R31 首批记录，不能与其他补测批次混用")
    if any(p.is_symlink() for p in folder.iterdir()):
        raise ValueError("原始证据不能是符号链接")
    expected = {"plan.json", "root.json"} | {f"{i}.{ext}" for i in range(PREFIX) for ext in ("issued", "json")}
    if {p.name for p in folder.iterdir() if not p.name.startswith(".")} != expected:
        raise ValueError("原批次必须恰有一份预检、三份已发且已回收的首答和封存记录")
    meta = journal31.read(folder / "plan.json")
    evidence = [meta]
    for i in range(PREFIX):
        evidence.extend(journal31.read(folder / f"{i}.{ext}") for ext in ("issued", "json"))
    root = journal31.read(folder / "root.json")
    if c.fingerprint(evidence) != root:
        raise ValueError("R31 封存摘要不符，未发题")
    if (meta.keys() != {"version", "model", "revision", "seed", "plan", "parent"}
            or meta["parent"] is not None or meta["revision"] != BASE):
        raise ValueError("需要对应的 R31 原版首批计划")
    return meta, root, list(zip(evidence[1::2], evidence[2::2], strict=True))


def _diagnostic(row, raw):
    nodes = None
    if row["compliant"]:
        nodes = grading27.constraints(row["task"], decode(raw)["answer"]).get("nodes")
    return dict(mode=row["mode"], arm=row["arm"], official=row["original_status"],
                transport_reason=row["reason"], text_only=row["transport"] == "warning",
                text_pass=bool(row["complete"]), compliant=bool(row["compliant"]), issue=row["issue"],
                peak_nodes=nodes, unlimited_pass=row["unlimited_pass"], failed_checks=decode(row["first_failures"]))


def original_plan(meta):
    with archived_guides():
        return c.build(meta["model"], meta["version"], meta["revision"], meta["seed"], c.BLOCKS)


def inspect(base):
    meta, root, records = _sealed(base / "private")
    version = meta["version"]
    plan, trials = original_plan(meta)
    if plan != meta["plan"] or len(trials) != PREFIX + REMAINING:
        raise ValueError("原计划、题面或评分器与 R31 不符")
    rows, events, details = [], [], []
    for i, (key, record) in enumerate(records):
        trial = trials[i]
        if key != trial.row["id"] or record.keys() != {"id", "receipt"} or record["id"] != key:
            raise ValueError("原始题号或回执错位")
        receipt = record["receipt"]
        strict, _ = c.evaluate(trial, receipt, version)
        row, event = grade32.evaluate(trial, receipt, version)
        if i < PREFIX - 1 and journal31.stop(strict):
            raise ValueError("R31 的预检未通过或发题顺序异常")
        if row["transport"] == "error" or row["status"] in ("missing", "error"):
            raise ValueError("原回执缺少可信末答，无法离线补判")
        row.update(source="R31", original_status=strict["status"], original_complete=strict["complete"],
                   cli=version, ordinal=i)
        rows.append(row)
        events.append(event)
        if i:
            details.append(_diagnostic(row, receipt["saved"]["answer"]))
    strict_rows = [r for r in rows[1:] if r["original_status"] not in ("error", "missing")]
    review = dict(revision=BASE, task=trials[1].row["task"], official_unchanged=True,
                  official_scored=len(strict_rows), official_passed=sum(r["original_complete"] for r in strict_rows),
                  paired_blocks=int(len(strict_rows) == 3), local_diagnostic=details)
    path = base / "R31-Review.json"
    if path.exists() and encode(journal31.load(path)) != encode(review):
        raise ValueError("已有离线补判文件与原卷重算结果不一致，请核对目录")
    return Origin(meta, root, trials, rows, events, review, path.exists())
