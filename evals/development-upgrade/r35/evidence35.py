"""Hold the six sample positions fixed and trace missed regressions back to a sample."""
import bootstrap35
import evidence33
import evidence34
from paper import decode

TASKS = ("literal2", "literal3", "escaped2", "escaped3")
SINGLE_MASKS = evidence34.SINGLE_MASKS

# Mask order 0..7. Removing one blank changes the original output and eligibility.
_THREE = evidence34._TRANSFER
_TWO = (evidence34._Sample("d/ / /bb/0/", 5, 8, (10, 10, 6, 6, 4, 4, 2, 2)), *_THREE[1:])


def _samples(task):
    if task not in TASKS:
        raise ValueError("unknown review task")
    return _TWO if task.endswith("2") else _THREE


def public(task):
    sample = _samples(task)[0]
    original = repr(_THREE[0].text)
    replacement = repr(sample.text)
    if task.startswith("escaped"):
        replacement = replacement.replace(" ", r"\x20")
    template = evidence34.public("transfer34")
    if template.count(original) != 1:
        raise ValueError("R34 transfer sample changed")
    return template.replace(original, replacement)


def reference(task):
    samples = _samples(task)
    history = [i for i, s in enumerate(samples, 1) if s.values[0] != s.spec]
    faults, witness = [], []
    for change in range(1, 8):
        hits = [i for i, s in enumerate(samples) if s.values[0] == s.spec != s.values[change]]
        faults.append(sum(1 << i for i in hits))
        witness.append(samples[hits[0]].values[change] if hits else None)
    traces = [[s.values[mask] for s in samples] for mask in range(8)]
    return dict(before=traces[0], current=traces[7], history=history, faults=faults, witness=witness,
                singles=[traces[mask] for mask in SINGLE_MASKS])


def _before(samples, answer):
    reported = set(answer["history"])
    for i, (sample, actual) in enumerate(zip(samples, answer["before"], strict=True), 1):
        expected = sample.values[0]
        safe = evidence34._safe(actual)
        yield dict(sample=i, before=expected, spec=sample.spec, actual=actual if safe else None,
                   out_of_range=not safe, correct=actual == expected,
                   history_expected=expected != sample.spec, history_reported=i in reported)


def _loss_groups(diag):
    """A linked pattern is observational. It never alters the seven exact mask checks."""
    changes = diag["changes"]
    for row in diag["before"]:
        bit = 1 << (row["sample"] - 1)
        missed = [c["change"] for c in changes if c["expected_mask"] & bit and not c["actual_mask"] & bit]
        if not missed:
            continue
        linked = (not row["correct"] and not row["history_expected"] and row["history_reported"]
                  and not diag["history_invalid_order"] and not any(c["actual_mask"] & bit for c in changes))
        yield dict(sample=row["sample"], missed_changes=missed, kind="linked" if linked else "other")


def _invalid(reason, ready=None):
    result = evidence34._invalid(reason, ready)
    result["diagnostics"].update(before=[], loss_groups=[])
    return result


def grade(task, raw):
    """Preserve R34's five-field score and independent singles coverage."""
    samples = _samples(task)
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
    supplied = answer.pop("singles", evidence34._MISSING)
    target = reference(task)
    del target["singles"]
    try:
        checks = evidence33._checks(task, answer, target)
    except ValueError:
        return _invalid("fields_or_expression", ready)
    if not all(0 <= mask < 64 for mask in answer["faults"]):
        return _invalid("sample_mask", ready)
    details = list(evidence34._details(samples, answer["current"]))
    failures = [key for key, ok in checks.items() if not ok]
    result = evidence33._result(failures, ready, status="ok", details=details,
                                metrics=evidence33._metrics(answer, target, details))
    diag = evidence34._diagnostics(samples, target, answer, supplied)
    diag["before"] = list(_before(samples, answer))
    diag["loss_groups"] = list(_loss_groups(diag))
    return dict(result, diagnostics=diag)
