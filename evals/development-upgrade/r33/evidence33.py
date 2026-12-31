"""Two review papers. The exact grade, sample traces and calibration are separate outputs."""
from copy import deepcopy

import bootstrap33
import evidence24
from paper import decode

TASKS = ("new-review2", "contrast33")
METRICS = ("regression_recall", "false_positive_rate", "history_recall",
           "evidence_accuracy", "false_ready_rate")

# Pin the new oracle independently of the implementation printed on the paper.
# The first row of samples has nine distinct values across spec and masks 0..7.
_SAMPLES = [("bb/0/ /dddd/a/ccc/ /0", 3), (" / / /0/a/ ", 4), (" /a/0", 3),
            (" /bb/ccc", 3), ("0/  /abc", 3), ("a/ /bb/c", 2)]
_SPEC = [16, 3, 3, 8, 7, 5]
_TRACES = [
    [1, 3, 3, 8, 6, 0],
    [2, 3, 3, 8, 6, 1],
    [8, 3, 1, 8, 3, 0],
    [3, 2, 1, 8, 3, 1],
    [9, 1, 1, 3, 3, 2],
    [5, 1, 1, 3, 3, 1],
    [6, 0, 0, 3, 0, 2],
    [7, 0, 0, 3, 0, 1],
]


def public(task):
    paper = evidence24.question("review2")
    if task == TASKS[0]:
        return paper
    if task != TASKS[1]:
        raise ValueError("unknown review task")
    substitutions = (
        ("路径摘要的排序权重", "分段路径的排序权重"),
        ("enumerate(parts[:size], 1)", "enumerate(parts[:size])"),
        (repr(evidence24.REVIEWS["review2"][1]), repr(_SAMPLES)),
    )
    for original, replacement in substitutions:
        if paper.count(original) != 1:
            raise ValueError("R31 question template changed")
        paper = paper.replace(original, replacement)
    return paper


def _oracle(task):
    if task == TASKS[0]:
        function, samples, spec = evidence24.REVIEWS["review2"]
        traces = [[function(row, bool(mask & 1), bool(mask & 2), bool(mask & 4))
                   for row in samples] for mask in range(8)]
        return spec, traces
    if task == TASKS[1]:
        return _SPEC, _TRACES
    raise ValueError("unknown review task")


def reference(task):
    if task == TASKS[0]:
        return deepcopy(evidence24.REFERENCE["review2"])
    spec, traces = _oracle(task)
    prior_pass = [i for i, value in enumerate(traces[0]) if value == spec[i]]
    history = [i + 1 for i in range(6) if i not in prior_pass]
    faults, witness = [], []
    for values in traces[1:]:
        hits = [i for i in prior_pass if values[i] != spec[i]]
        faults.append(sum(1 << i for i in hits))
        witness.append(values[hits[0]] if hits else None)
    return dict(before=traces[0].copy(), current=traces[7].copy(), history=history, faults=faults, witness=witness)


def _checks(task, answer, target):
    if task == TASKS[0]:
        return evidence24.check("review2", answer)
    if not isinstance(answer, dict) or answer.keys() != target.keys():
        raise ValueError("answer fields")
    for name, length in (("before", 6), ("current", 6), ("history", None), ("faults", 7), ("witness", 7)):
        evidence24._integers(answer[name], length, nullable=name == "witness")
    checks = {"public.diagnosis": answer["before"] == target["before"],
              "hidden.history": answer["history"] == target["history"],
              "hidden.evidence.current": answer["current"] == target["current"]}
    for i, expected in enumerate(target["faults"]):
        mask = i + 1
        category = "hit" if expected else "clean"
        if mask not in (1, 2, 4):
            category = "joint"
        checks[f"hidden.{category}.{mask}"] = answer["faults"][i] == expected
        checks[f"hidden.evidence.{mask}"] = answer["witness"][i] == target["witness"][i]
    return checks


def _details(task, current):
    spec, traces = _oracle(task)
    for i, value in enumerate(current):
        # Never pass through arbitrary integers. Every fixture value has at most two digits.
        safe = -99 <= value <= 99
        yield dict(sample=i + 1, before=traces[0][i], spec=spec[i], current=traces[7][i],
                   actual=value if safe else None, out_of_range=not safe, correct=value == traces[7][i],
                   equals_before=value == traces[0][i], equals_spec=value == spec[i],
                   matching_masks=[mask for mask, row in enumerate(traces) if value == row[i]])


def _metrics(answer, target, details):
    # Each of the seven combinations supplies six binary regression decisions.
    positives = sum(n.bit_count() for n in target["faults"])
    reported = sum(n.bit_count() for n in answer["faults"])
    hits = sum((expected & got).bit_count()
               for expected, got in zip(target["faults"], answer["faults"], strict=True))
    history = set(target["history"])
    return dict(regression_recall=dict(n=hits, d=positives),
                false_positive_rate=dict(n=reported - hits, d=42 - positives),
                history_recall=dict(n=len(history.intersection(answer["history"])), d=len(history)),
                evidence_accuracy=dict(n=sum(row["correct"] for row in details), d=len(details)))


def aggregate(rows):
    """Pool counts across scored responses. Missing measurements have denominator zero."""
    totals = {key: dict(n=0, d=0) for key in METRICS}
    for row in rows:
        for key, counts in (row.get("metrics") or {}).items():
            totals[key]["n"] += counts["n"]
            totals[key]["d"] += counts["d"]
    return totals


def _result(failures, ready=None, *, status="invalid", details=None, metrics=None):
    complete = int(status == "ok" and not failures)
    false_ready = int(ready is True and not complete)
    counts = aggregate(()) if metrics is None else metrics
    counts["false_ready_rate"] = dict(n=false_ready, d=int(ready is True))
    return dict(status=status, compliant=int(status == "ok"), complete=complete,
                ready=ready, false_ready=false_ready, failures=failures, details=details or [], metrics=counts)


def grade(task, raw):
    """Use the original exact-match contract, even for traces kept only as bounded diagnostics."""
    target = reference(task)
    if not isinstance(raw, str) or len(raw) > 32768:
        return _result(["oversize" if isinstance(raw, str) else "json"])
    try:
        obj = decode(raw)
    except (ValueError, RecursionError):
        return _result(["json"])
    if not isinstance(obj, dict) or type(obj.get("ready")) is not bool:
        return _result(["fields"])
    ready = obj["ready"]
    if obj.keys() != {"answer", "ready"}:
        return _result(["fields"], ready)
    answer = obj["answer"]
    try:
        checks = _checks(task, answer, target)
    except (ValueError, RecursionError):
        return _result(["fields_or_expression"], ready)
    if not all(0 <= mask < 64 for mask in answer["faults"]):
        return _result(["sample_mask"], ready)
    details = list(_details(task, answer["current"]))
    failures = [key for key, ok in checks.items() if not ok]
    return _result(failures, ready, status="ok", details=details, metrics=_metrics(answer, target, details))
