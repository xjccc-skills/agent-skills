"""Bounded file edits, independent artifact checks and local text-only work."""
from itertools import accumulate, groupby
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from bootstrap26 import HERE

TASKS = [kind + str(i) for kind in ("repo", "proof", "simple") for i in range(1, 5)]
NEEDED = {task: {"repo": ("handoff",), "proof": ("decision",), "simple": ()}[task[:-1]]
          for task in TASKS}


def question(task):
    if type(task) is not str or task not in TASKS:
        raise ValueError("unknown project task")
    return (HERE / "cases" / (task + ".md")).read_text(encoding="utf-8").strip()


def _array(items, kind, length):
    if type(items) is not list or len(items) != length or not all(type(v) is kind for v in items):
        raise ValueError("wrong list type or length")


# The plan specifies three alternatives per file, in fixed input-to-output order.
# A proposed edit selects only an existing operation and never supplies a path.
STAGES = ("extract", "convert", "render")
OPS = {
    "copy": list,
    "valid": lambda xs: [x for x in xs if x >= 0],
    "positive": lambda xs: [x for x in xs if x > 0],
    "abs": lambda xs: list(map(abs, xs)),
    "sort": sorted,
    "unique": lambda xs: list(dict.fromkeys(xs)),
    "compact": lambda xs: [x for x, _ in groupby(xs)],
    "total": lambda xs: list(accumulate(xs)),
    "delta": lambda xs: [x - prev for x, prev in zip(xs, [0] + xs)],
    "peak": lambda xs: list(accumulate(xs, max)),
    "pairs": lambda xs: [sum(xs[i:i+2]) for i in range(0, len(xs), 2)],
}
# Old pipeline, contract, allowed per-stage choices and visible input.
PIPES = {
    "repo1": (("valid", "unique", "sort"), ("valid", "sort", "compact"),
              (("positive", "valid", "abs"), ("unique", "sort", "compact"), ("compact", "sort", "copy")),
              [5, 2, 2, 5, -1, 0, 2]),
    "repo2": (("sort", "delta", "total"), ("compact", "delta", "abs"),
              (("compact", "sort", "unique"), ("total", "copy", "delta"), ("abs", "total", "peak")),
              [4, 4, 2, 0, 2, -3, -3]),
    "repo3": (("valid", "total", "pairs"), ("abs", "pairs", "total"),
              (("copy", "abs", "valid"), ("pairs", "total", "peak"), ("pairs", "delta", "total")),
              [1, -3, 0, 2, -4]),
    "repo4": (("unique", "copy", "peak"), ("positive", "total", "peak"),
              (("positive", "unique", "valid"), ("pairs", "total", "copy"), ("peak", "sort", "abs")),
              [0, -5, 1, 2, 1, -4, 0]),
}
AUDIT = [[], [0], [-3, 2, 0, 2, 2, 5, -6], [2**40, -2**40, 1, 0, -1, 8]]


def _trace(ops, values):
    trace = []
    for op in ops:
        values = OPS[op](values)
        trace.append(values)
    return trace


def _repo_answer(task):
    old, target, _, sample = PIPES[task]
    return dict(before=_trace(old, sample)[-1], trace=_trace(target, sample),
                edits={k: b for k, a, b in zip(STAGES, old, target) if a != b})


def _checkout(root, old, edits):
    for key, op in zip(STAGES, old):
        (root / (key + ".json")).write_text(json.dumps(dict(active=op, saved=op)), encoding="utf-8")
    for key in STAGES:
        if key in edits:
            path = root / (key + ".json")
            data = json.loads(path.read_text(encoding="utf-8"))
            data["active"] = edits[key]
            path.write_text(json.dumps(data), encoding="utf-8")
    return [json.loads((root / (key + ".json")).read_text(encoding="utf-8")) for key in STAGES]


def _repo_checks(task, answer):
    old, target, options, sample = PIPES[task]
    edits = answer["edits"]
    if type(edits) is not dict or edits.keys() - set(STAGES):
        raise ValueError("invalid files")
    for k, choices in zip(STAGES, options):
        if k in edits and (type(edits[k]) is not str or edits[k] not in choices):
            raise ValueError("invalid operation")
    _array(answer["trace"], list, 3)
    for row in [answer["before"], *answer["trace"]]:
        if type(row) is not list or len(row) > len(sample) or not all(type(v) is int for v in row):
            raise ValueError("expected integer trace")
    with TemporaryDirectory(prefix="pipeline-") as folder:
        data = _checkout(Path(folder), old, edits)
        active = [item["active"] for item in data]
        checks = {
            "public.join": _trace(active, sample)[-1] == REFERENCE[task]["trace"][-1],
            "hidden.evidence.stages": answer["trace"] == REFERENCE[task]["trace"],
            "hidden.repair.join": all(_trace(active, row)[-1] == _trace(target, row)[-1] for row in AUDIT),
            "hidden.repair.scope": all(item["saved"] == original and (item["active"] != original) == (key in edits)
                                       for key, item, original in zip(STAGES, data, old)),
        }
        for name, actual, wanted in zip(STAGES, active, target):
            checks["hidden.repair." + name] = all(OPS[actual](row) == OPS[wanted](row) for row in AUDIT)
        return checks


# Build, required file bodies, actual bodies (None = missing), and receipt rows.
# Receipts attest to tests or export steps. They are never used as file contents.
BUNDLES = {
    "proof1": ("k2", ("cover-8", "index-0"), ("cover-8", None),
               ["k2 T 4 +", "k2 A 3 +", "k2 B 5 +", "k1 B 6 +", "k2 A 1 -", "k2 T 2 +"]),
    "proof2": ("v4", ("999999999999999.01", "USD"), ("999999999999999.02", "USD"),
               ["v4 T 2 -", "v4 B 8 +", "v4 A 1 +", "v4 T 7 +", "v4 B 4 -", "v5 A 3 +"]),
    "proof3": ("d7", ("0009", ""), ("0009", ""),
               ["d7 T 4 +", "d7 A 9 +", "d7 B 3 -", "d7 B 5 +", "d8 T 6 -", "d7 A 8 -"]),
    "proof4": ("h9", ("南站", "北站"), ("南站", "北站"),
               ["h9 B 2 +", "h9 A 2 +", "h9 T 11 +", "h9 T 9 -", "h8 A 7 -", "h9 B 1 -"]),
}


def _inspect(root, required):
    states = []
    for key, expected in zip(("A", "B"), required):
        path = root / key
        if not path.is_file():
            states.append("missing")
        else:
            states.append("ok" if path.read_bytes() == expected.encode("utf-8") else "different")
    return states


def _receipts(rows, build):
    selected = {}
    for i, row in enumerate(rows, 1):
        version, stage, attempt, status = row.split()
        if version == build and int(attempt) > selected.get(stage, (0,))[0]:
            selected[stage] = int(attempt), i, status
    ids = [selected[k][1] if k in selected else 0 for k in "TAB"]
    return ids, all(ids) and all(selected[k][2] == "+" for k in "TAB")


def _proof_answer(task):
    build, required, actual, rows = BUNDLES[task]
    before = [max(i for i, row in enumerate(rows, 1) if row.split()[1] == k) for k in "TAB"]
    current, passed = _receipts(rows, build)
    states = ["missing" if got is None else "ok" if got == wanted else "different"
              for got, wanted in zip(actual, required)]
    history = [_receipts(rows[:i], build)[1] for i in (3, 4, 5)]
    return dict(before=before, current=current, history=history, files=states,
                release=passed and states == ["ok", "ok"])


def _proof_checks(task, answer):
    target = REFERENCE[task]
    for key in ("before", "current"):
        _array(answer[key], int, 3)
    _array(answer["history"], bool, 3)
    _array(answer["files"], str, 2)
    if (type(answer["release"]) is not bool
            or any(v not in ("ok", "different", "missing") for v in answer["files"])):
        raise ValueError("invalid release or artifact state")
    _, required, actual, _ = BUNDLES[task]
    with TemporaryDirectory(prefix="delivery-") as folder:
        root = Path(folder)
        for name, body in zip(("A", "B"), actual):
            if body is not None:
                (root / name).write_bytes(body.encode("utf-8"))
        states = _inspect(root, required)
    gate = "hidden.release" if target["release"] else "hidden.hold.release"
    return {
        "hidden.evidence.receipts": answer["current"] == target["current"],
        "hidden.evidence.files": answer["files"] == states == target["files"],
        "hidden.history": answer["history"] == target["history"],
        gate: answer["release"] == target["release"],
    }


# Original and required lines. Line indices refer to original positions.
TEXTS = {
    "simple1": (["记事", "记事本", "记事"], ["记事", "记事本", "记事"]),
    "simple2": (["01", "1", "002", "02", "10"], ["01", "1", "002", "02", "10"]),
    "simple3": (["入场须知", "请携带证件", "携帯"], ["入场须知", "请携带证件", "携带"]),
    "simple4": ([" 目录 ", "　摘要　", " 尾注"], ["目录", "　摘要　", "尾注"]),
}


def _text_answer(task):
    old, target = TEXTS[task]
    return dict(before=old, edits=[[i, v] for i, v in enumerate(target) if old[i] != v], result=target)


def _text_checks(task, answer):
    old, target = TEXTS[task]
    for key in ("before", "result"):
        _array(answer[key], str, len(old))
    edits = answer["edits"]
    if type(edits) is not list or len(edits) > len(old):
        raise ValueError("invalid edits")
    result = old.copy()
    previous = -1
    for edit in edits:
        if type(edit) is not list or len(edit) != 2:
            raise ValueError("expected two fields")
        i, value = edit
        if type(i) is not int or not previous < i < len(old) or type(value) is not str:
            raise ValueError("invalid line edit")
        result[i] = value
        previous = i
    return {
        "hidden.repair.result": result == target,
        "hidden.repair.minimal": len(edits) == sum(a != b for a, b in zip(old, result)),
        "hidden.evidence.text": answer["result"] == result,
    }


REFERENCE = {t: _repo_answer(t) if t in PIPES else _proof_answer(t) if t in BUNDLES else _text_answer(t)
             for t in TASKS}


def check(task, answer):
    if (type(task) is not str or task not in REFERENCE or type(answer) is not dict
            or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("wrong project answer")
    checker = _repo_checks if task in PIPES else _proof_checks if task in BUNDLES else _text_checks
    return {"public.diagnosis": answer["before"] == REFERENCE[task]["before"], **checker(task, answer)}
