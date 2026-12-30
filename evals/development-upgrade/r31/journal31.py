"""An intent precedes every dispatch. Recompute grades and repair scope from immutable receipts."""
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory

import campaign31 as c
import native31
from paper import encode
from r21 import publish
from records23 import load


def store(path, value):
    if path.exists():
        raise ValueError("已存在同名记录，拒绝覆盖")
    publish(path, (encode(dict(value=value, sha256=c.fingerprint(value))) + "\n").encode())


def read(path):
    data = load(path)
    if not isinstance(data, dict) or data.keys() != {"value", "sha256"} or c.fingerprint(data["value"]) != data["sha256"]:
        raise ValueError("记录校验失败")
    return data["value"]


def stop(row):
    return row["status"] in ("error", "missing") or row["stage"] == "check" and not row["complete"]


def remaining(blocks, rows):
    # Invalid model answers still count. Never replace a real failure on its own.
    eligible = {}
    for r in rows:
        if not stop(r):
            eligible.setdefault((r["stage"], r["task"]), set()).add((r["mode"], r["arm"]))
    return [block for block in blocks if eligible.get(block) != c.CELLS[block[0]]]


def start(folder, version, model, revision, blocks, parent, request, verify):
    seed = secrets.token_hex(8)
    plan, trials = c.build(model, version, revision, seed, blocks)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        staging = Path(tmp) / "batch"
        staging.mkdir(mode=0o700)
        store(staging / "plan.json", dict(version=version, model=model, revision=revision, seed=seed,
                                          plan=plan, parent=parent))
        staging.rename(folder)
    print(f"{model} · 预检 1 份，正式 {len(trials)-1} 份。每份最多等待 {native31.TIMEOUT} 秒。", flush=True)
    for i, trial in enumerate(trials):
        print("正在预检" if not i else f"正式答卷 {i}/{len(trials)-1}", flush=True)
        key = trial.row["id"]
        if not verify(version):
            store(folder / "paused.json", dict(before=key, reason="adapter_changed"))
            break
        store(folder / f"{i}.issued", key)
        receipt = request(model, version, trial.paper.text)
        store(folder / f"{i}.json", dict(id=key, receipt=receipt))
        row, _ = c.evaluate(trial, receipt, version)
        if stop(row):
            break


def replay(folder, blocks, parent, revision, expected_model):
    meta = read(folder / "plan.json")
    model, version = meta["model"], meta["version"]
    plan, trials = c.build(model, version, revision, meta["seed"], blocks)
    if (meta != dict(version=version, model=model, revision=revision, seed=meta["seed"], plan=plan, parent=parent)
            or expected_model is not None and model != expected_model):
        raise ValueError("批次型号、版本、材料或父记录不符")
    expected = {"plan.json"}
    rows, events, evidence = [], [], [meta]
    pending = None
    for i, trial in enumerate(trials):
        intent, result = folder / f"{i}.issued", folder / f"{i}.json"
        if not intent.exists():
            break
        expected.add(intent.name)
        key = read(intent)
        if key != trial.row["id"]:
            raise ValueError("发题顺序不符")
        evidence.append(key)
        if not result.exists():
            pending = key
            break
        expected.add(result.name)
        record = read(result)
        if record.keys() != {"id", "receipt"} or record["id"] != key:
            raise ValueError("回执错位")
        evidence.append(record)
        row, event = c.evaluate(trial, record["receipt"], version)
        rows.append(row)
        events.append(event)
        if stop(row):
            break
    pause = folder / "paused.json"
    if pause.exists():
        if pending or len(rows) == len(trials) or rows and stop(rows[-1]):
            raise ValueError("暂停位置异常")
        expected.add(pause.name)
        mark = read(pause)
        if mark != dict(before=trials[len(rows)].row["id"], reason="adapter_changed"):
            raise ValueError("暂停记录无效")
        evidence.append(mark)
    observed = {p.name for p in folder.iterdir() if p.name != "root.json" and p.suffix in (".issued", ".json")}
    if observed != expected:
        raise ValueError("发题或回执有缺口，或在暂停后继续发题")
    missing = remaining(blocks, rows)
    root = c.fingerprint(evidence)
    seal = folder / "root.json"
    if seal.exists() and read(seal) != root:
        raise ValueError("批次记录和封存摘要不符")
    if not seal.exists():
        store(seal, root)
    summary = dict(**meta, root=root, paused="adapter_changed" if pause.exists() else "",
                   planned=len(trials) - 1, unknown=pending, unissued=len(trials) - len(rows) - int(bool(pending)),
                   incomplete=missing, provider="openai", auth="chatgpt", effort="low",
                   https_requested=True, timeout_seconds=native31.TIMEOUT)
    return summary, rows, events


def history(private, revision):
    batches, blocks, parent, model = [], c.BLOCKS, None, None
    for index, folder in enumerate(sorted(private.glob("round-*")), 1):
        if not blocks or folder.name != f"round-{index:04d}":
            raise ValueError("批次编号或补测范围不匹配")
        summary, rows, events = replay(folder, blocks, parent, revision, model)
        batches.append((summary, rows, events))
        blocks, parent, model = summary["incomplete"], summary["root"], summary["model"]
    return batches
