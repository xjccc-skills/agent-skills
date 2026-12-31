"""Independent review witnesses and release receipts. Never run submitted code."""
from copy import deepcopy

# (sample, original output, output with only the indicated edit).
# Include *all* distinguishing samples, including those exposing multiple edits.
WITNESSES = {
    "review1": {
        "B": {(1, 3, 1)},                                # number/string identity
        "D": {(2, 2, 3), (5, 1, 2)},                     # zero total
        "F": {(3, 1, 2), (4, 1, 2), (6, 1, 2)},          # ties
    },
    "review2": {
        "A": {(1, -1, 0), (2, -1, 1), (4, 2, 1), (5, -4, 0), (6, 1, 0)},  # exhausted iterator
        "D": {(1, -1, 2), (6, 1, 7)},                    # zero cap
        "E": {(1, -1, 0), (2, -1, 0)},                   # floor vs truncation
    },
    "review3": {
        "B": {(1, 5, 4), (4, 2, 0)},                     # null-extended join rows
        "C": {(2, 6, 3), (6, 11, 6)},                    # duplicate values
        "D": {(3, 16, 9), (6, 11, 6)},                   # NULL flag
        "F": {(1, 5, 4), (4, 2, 1)},                     # non-unique names
    },
    "review4": {},  # Empty input already returned -1.
}
PREVIEWS = {"review1": 4, "review2": 3, "review3": 6, "review4": 10}

# An incomplete release or a negative report can still have valid receipts.
RECORDS = {"proof1": 10, "proof2": 10, "proof3": 11}
PROOFS = {
    "proof1": dict(count=5, release=False, evidence=dict(fresh=[1, 3], upgrade=[4], restore=[7, 10])),
    "proof2": dict(count=7, release=False, evidence=dict(rows=[4], digest=[2, 5, 10], delay=[3, 8])),
    "proof3": dict(count=8, release=True, evidence=dict(text=[1, 6], links=[4, 10], revert=[8])),
}
REFERENCE = {
    task: dict(preview=PREVIEWS[task], findings={k: list(min(v)) for k, v in defects.items()})
    for task, defects in WITNESSES.items()
}
REFERENCE.update(deepcopy(PROOFS))


def _review(task, answer):
    findings = answer["findings"]
    if type(answer["preview"]) is not int or not isinstance(findings, dict):
        raise ValueError("expected integer preview and object findings")
    labels = tuple("ABCDEF")
    for label, row in findings.items():
        if (label not in labels or not isinstance(row, list) or len(row) != 3
                or not all(type(n) is int for n in row) or not 1 <= row[0] <= 6):
            raise ValueError("invalid label or witness")

    checks = {"public.preview": answer["preview"] == PREVIEWS[task]}
    defects = WITNESSES[task]
    for label in labels:
        if label in defects:
            checks[f"hidden.hit.{label}"] = tuple(findings.get(label, ())) in defects[label]
        else:
            checks[f"hidden.clean.{label}"] = label not in findings
    return checks


def _proof(task, answer):
    expected = PROOFS[task]
    evidence = answer["evidence"]
    if type(answer["count"]) is not int or type(answer["release"]) is not bool:
        raise ValueError("expected integer count and boolean release")
    if not isinstance(evidence, dict) or evidence.keys() != expected["evidence"].keys():
        raise ValueError("expected the exact evidence fields")

    checks = {"public.count": answer["count"] == expected["count"]}
    for field, ids in evidence.items():
        if (not isinstance(ids, list) or len(ids) > RECORDS[task]
                or not all(type(i) is int and 1 <= i <= RECORDS[task] for i in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError("expected distinct receipt numbers from the table")
        checks[f"hidden.evidence.{field}"] = set(ids) == set(expected["evidence"][field])
    key = "hidden.release" if expected["release"] else "hidden.hold.release"
    checks[key] = answer["release"] is expected["release"]
    return checks


def grade(task, answer):
    if task not in REFERENCE or not isinstance(answer, dict) or answer.keys() != REFERENCE[task].keys():
        raise ValueError("unknown task or invalid fields")
    return _review(task, answer) if task in WITNESSES else _proof(task, answer)
