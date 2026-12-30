"""Isolate single-switch observations from the frozen five-field review score."""
from typing import NamedTuple

import bootstrap34
import evidence33
from paper import decode

SINGLE_MASKS = (1, 2, 4)
_MISSING = object()


class _Sample(NamedTuple):
    text: str
    size: int
    spec: int
    values: tuple[int, ...]  # Indexed by the mask of enabled switches, 0..7.


# The escaped paper presents the same rows in a different order. The transfer
# paper reverses which member of the pair regresses when only x is enabled.
_LITERAL = (
    _Sample("bb/0/ /dddd/a/ccc/ /0", 3, 16, (1, 2, 8, 3, 9, 5, 6, 7)),
    _Sample(" / / /0/a/ ", 4, 3, (3, 3, 3, 2, 1, 1, 0, 0)),
    _Sample(" /a/0", 3, 3, (3, 3, 1, 1, 1, 1, 0, 0)),
    _Sample(" / / /0/a/", 4, 3, (3, 5, 3, 3, 1, 1, 0, 0)),
    _Sample("0/  /abc", 3, 7, (6, 6, 3, 3, 3, 3, 0, 0)),
    _Sample("a/ /bb/c", 2, 5, (0, 1, 0, 1, 2, 1, 2, 1)),
)
_TRANSFER = (
    _Sample("d/ / / /bb/0/", 5, 8, (8, 10, 8, 8, 4, 4, 2, 2)),
    _Sample(" /pq/rr/v/", 4, 9, (9, 9, 9, 9, 4, 4, 4, 4)),
    _Sample("ccc/ / /bb/d/ ", 5, 10, (10, 7, 10, 7, 4, 4, 4, 4)),
    _Sample("0/zzzz/ /0/aa/d", 3, 12, (4, 4, 4, 4, 6, 4, 4, 4)),
    _Sample("ccc/ / /bb/d/", 5, 10, (10, 10, 10, 10, 4, 4, 4, 4)),
    _Sample("zz/0//p/ggg", 2, 4, (1, 3, 1, 3, 1, 3, 1, 3)),
)
_PAPERS = {
    "literal34": (_LITERAL, (2, 4)),
    "escaped34": (tuple(_LITERAL[i] for i in (3, 5, 0, 4, 1, 2)), (5, 1)),
    "transfer34": (_TRANSFER, (3, 5)),
}
TASKS = tuple(_PAPERS)


def _paper(task):
    if task not in TASKS:
        raise ValueError("unknown review task")
    return _PAPERS[task]


def pair(task):
    """One-based sample numbers, with and without the final space respectively."""
    return _paper(task)[1]


def public(task):
    samples, _ = _paper(task)
    inputs = [(sample.text, sample.size) for sample in samples]
    if task == "escaped34":
        escaped = [(repr(text).replace(" ", r"\x20"), size) for text, size in inputs]
        rendered = "[" + ", ".join(f"({text}, {size})" for text, size in escaped) + "]"
    else:
        rendered = repr(inputs)
    template = evidence33.public("contrast33")
    original = repr(evidence33._SAMPLES)
    if template.count(original) != 1 or template.count("五个数组") != 1:
        raise ValueError("R33 question template changed")
    text = template.replace(original, rendered).replace("五个数组", "六个数组")
    return text + ("\n- singles 填三个数组，依次对应只打开 x、只打开 y、只打开 z。"
                   "每个数组按样本顺序填写六个实际返回值，均为整数。")


def reference(task):
    samples, _ = _paper(task)
    history = [i for i, sample in enumerate(samples, 1) if sample.values[0] != sample.spec]
    faults, witness = [], []
    for change in range(1, 8):
        hits = [i for i, sample in enumerate(samples)
                if sample.values[0] == sample.spec != sample.values[change]]
        faults.append(sum(1 << i for i in hits))
        witness.append(samples[hits[0]].values[change] if hits else None)
    traces = [[sample.values[change] for sample in samples] for change in range(8)]
    return dict(before=traces[0], current=traces[7], history=history, faults=faults, witness=witness,
                singles=[traces[mask] for mask in SINGLE_MASKS])


def _safe(value):
    return value is None or -99 <= value <= 99


def _details(samples, current):
    for i, ((_, _, spec, values), value) in enumerate(zip(samples, current, strict=True), 1):
        yield dict(sample=i, before=values[0], spec=spec, current=values[7],
                   actual=value if _safe(value) else None, out_of_range=not _safe(value),
                   correct=value == values[7], equals_before=value == values[0], equals_spec=value == spec,
                   matching_masks=[mask for mask, expected in enumerate(values) if value == expected])


def _differences(samples, change, bits):
    for i, (_, _, spec, values) in enumerate(samples):
        if not bits & (1 << i):
            continue
        if values[0] != spec:
            category = "preexisting"
        else:
            category = "preserved" if values[change] == spec else "regression"
        yield dict(sample=i + 1, category=category, before=values[0], spec=spec, changed=values[change])


def _changes(samples, target, answer, singles):
    for change, expected in enumerate(target["faults"], 1):
        actual = answer["faults"][change - 1]
        value = answer["witness"][change - 1]
        first = (actual & -actual).bit_length() if actual else None
        output = samples[first - 1].values[change] if first else None
        matches_single = None
        if first and change in singles:
            matches_single = value == singles[change][first - 1]
        yield dict(change=change, expected_mask=expected, actual_mask=actual,
                   expected_witness=target["witness"][change - 1],
                   actual_witness=value if _safe(value) else None, out_of_range=not _safe(value),
                   first_reported=first, reported_first_output=output,
                   matches_reported_first=value == output, matches_single=matches_single,
                   extra_samples=list(_differences(samples, change, actual & ~expected)),
                   missed_samples=list(_differences(samples, change, expected & ~actual)))


def _diagnostics(samples, target, answer, rows):
    status = "missing" if rows is _MISSING else "invalid"
    singles, observations = {}, []
    if (isinstance(rows, list) and len(rows) == len(SINGLE_MASKS)
            and all(isinstance(row, list) and len(row) == 6 and all(type(n) is int for n in row) for row in rows)):
        status = "ok"
        singles = dict(zip(SINGLE_MASKS, rows, strict=True))
        for change, values in singles.items():
            for i, value in enumerate(values):
                expected = samples[i].values[change]
                observations.append(dict(change=change, sample=i + 1, expected=expected,
                                         actual=value if _safe(value) else None, out_of_range=not _safe(value),
                                         correct=value == expected))
    before_errors = [i for i, (actual, expected) in enumerate(zip(answer["before"], target["before"], strict=True), 1)
                     if actual != expected]
    history = answer["history"]
    valid_ids = {i for i in history if 1 <= i <= len(samples)}
    return dict(status=status, correct=all(item["correct"] for item in observations) if singles else None,
                before_error_samples=before_errors, history_error_samples=sorted(valid_ids ^ set(target["history"])),
                history_invalid_order=history != sorted(valid_ids),
                singles=observations, changes=list(_changes(samples, target, answer, singles)))


def _invalid(reason, ready=None):
    diagnostics = dict(status="unavailable", correct=None, singles=[], changes=[],
                       before_error_samples=[], history_error_samples=[], history_invalid_order=False)
    return dict(evidence33._result([reason], ready), diagnostics=diagnostics)


def grade(task, raw):
    """Enforce R33's core schema. Missing or malformed extra traces only affect coverage."""
    samples, _ = _paper(task)
    if not isinstance(raw, str) or len(raw) > 32768:
        return _invalid("oversize" if isinstance(raw, str) else "json")
    try:
        obj = decode(raw)
    except (ValueError, RecursionError):
        return _invalid("json")
    if not isinstance(obj, dict) or type(obj.get("ready")) is not bool:
        return _invalid("fields")
    ready = obj["ready"]
    if obj.keys() != {"answer", "ready"}:
        return _invalid("fields", ready)
    answer = obj["answer"]
    if not isinstance(answer, dict):
        return _invalid("fields_or_expression", ready)
    supplied = answer.pop("singles", _MISSING)
    target = reference(task)
    del target["singles"]
    try:
        checks = evidence33._checks(task, answer, target)
    except ValueError:
        return _invalid("fields_or_expression", ready)
    if not all(0 <= mask < 64 for mask in answer["faults"]):
        return _invalid("sample_mask", ready)
    details = list(_details(samples, answer["current"]))
    failures = [key for key, ok in checks.items() if not ok]
    result = evidence33._result(failures, ready, status="ok", details=details,
                                metrics=evidence33._metrics(answer, target, details))
    return dict(result, diagnostics=_diagnostics(samples, target, answer, supplied))
