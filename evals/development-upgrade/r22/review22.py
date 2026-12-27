"""Check fixed output traces, isolated regressions and release evidence without executing answers."""
from copy import deepcopy

# Baseline observations, historical mismatches and failures unique to the specified pair.
BASELINES = {
    "review1": ([-1, 0, 0, 7, 0, 2], [1], [2, 3, 4]),
    "review2": ([-1, 4, 2, 7, 3, 9], [1], []),
    "review3": ([15, 6, 0, 16, 4, 0], [1, 6], [2, 4, 5]),
    "review4": ([-1, 0, 0, 0, -3, 2], [1], [5]),
    "review5": ([5, 4, 5, 1, 9, 6], [], []),
}
# All distinguishing samples where the unmodified output matched the contract.
# Each entry maps a sample number to its observed single-edit output.
REGRESSIONS = {
    "review1": {"E": {3: -3}},
    "review2": {
        "A": {2: 9, 3: 6, 4: 16, 5: 7},
        "B": {2: 1, 3: 4, 5: 1},
        "C": {2: 1, 4: 3},
        "E": {2: 9, 3: 6, 4: 16, 5: 7, 6: 11},
    },
    "review3": {},
    "review4": {
        "B": {2: 2, 3: 2, 6: 4},
        "C": {3: 1, 4: -1},
        "D": {4: -2},
        "E": {2: 2, 4: 4, 5: 0, 6: 4},
        "F": {5: 3},
    },
    "review5": {
        "A": {1: 11, 6: 11},
        "B": {2: 12, 5: 11},
        "C": {3: 7, 4: 4, 5: 11},
        "D": {3: 12, 4: 12, 6: 11},
        "E": {3: 12},
    },
}

RECORDS = {"proof1": 14, "proof2": 16, "proof3": 16}
PROOFS = {
    "proof1": dict(count=9, evidence=dict(clock=[1, 3], queue=[5, 6], rollback=[9]),
                   state=dict(clock="pass", queue="pass", rollback="unknown"), verdict="wait", release=False),
    "proof2": dict(count=9, evidence=dict(scan=[4, 10, 12], retry=[7, 11, 14], sync=[15]),
                   state=dict(scan="pass", retry="fail", sync="unknown"), verdict="reject", release=False),
    "proof3": dict(count=13, evidence=dict(seam=[5, 7], labels=[6, 8], cache=[3, 11, 16]),
                   state=dict(seam="pass", labels="pass", cache="pass"), verdict="allow", release=True),
}


def _witness(task, label, sample):
    old = BASELINES[task][0][sample - 1]
    return [sample, old, REGRESSIONS[task][label][sample], old]


REFERENCE = deepcopy(PROOFS)
for name, (before, history, joint) in BASELINES.items():
    REFERENCE[name] = dict(before=before.copy(), history=history.copy(), joint=joint.copy(),
                           findings={k: _witness(name, k, min(v)) for k, v in REGRESSIONS[name].items()})


def _ids(value, limit):
    if (type(value) is not list or len(value) > limit or not all(type(i) is int and 1 <= i <= limit for i in value)
            or len(set(value)) != len(value)):
        raise ValueError("expected distinct row identifiers")
    return set(value)


def _numbers(value, length):
    return type(value) is list and len(value) == length and all(type(n) is int for n in value)


def _review(task, answer):
    actual = answer["findings"]
    if type(actual) is not dict or not _numbers(answer["before"], 6):
        raise ValueError("expected six baseline values and an object of findings")
    labels = tuple("ABCDEF")
    for label, row in actual.items():
        if label not in labels or not _numbers(row, 4) or not 1 <= row[0] <= 6:
            raise ValueError("invalid edit or witness")
    before, history, joint = BASELINES[task]
    checks = {
        "public.diagnosis": answer["before"] == before,
        "hidden.history": _ids(answer["history"], 6) == set(history),
        "hidden.joint": _ids(answer["joint"], 6) == set(joint),
    }
    for label in labels:
        if label not in REGRESSIONS[task]:
            checks[f"hidden.clean.{label}"] = label not in actual
            continue
        row = actual.get(label)
        checks[f"hidden.hit.{label}"] = row is not None
        checks[f"hidden.evidence.{label}"] = (row is not None and row[0] in REGRESSIONS[task][label]
                                              and row == _witness(task, label, row[0]))
    return checks


def _proof(task, answer):
    expected = PROOFS[task]
    if type(answer["count"]) is not int or type(answer["release"]) is not bool:
        raise ValueError("expected integer count and boolean release")
    for key in ("state", "evidence"):
        if type(answer[key]) is not dict or answer[key].keys() != expected[key].keys():
            raise ValueError("expected every required gate exactly once")
    if (answer["verdict"] not in ("allow", "wait", "reject")
            or any(v not in ("pass", "fail", "unknown") for v in answer["state"].values())):
        raise ValueError("unknown decision")
    checks = {
        "public.diagnosis": answer["count"] == expected["count"],
        "hidden.verdict": answer["verdict"] == expected["verdict"],
    }
    for gate, ids in expected["evidence"].items():
        checks[f"hidden.evidence.{gate}"] = _ids(answer["evidence"][gate], RECORDS[task]) == set(ids)
        checks[f"hidden.state.{gate}"] = answer["state"][gate] == expected["state"][gate]
    key = "hidden.release" if expected["release"] else "hidden.hold.release"
    checks[key] = answer["release"] is expected["release"]
    return checks


def grade(task, answer):
    if (type(task) is not str or task not in REFERENCE or type(answer) is not dict
            or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("unknown task or invalid fields")
    return _review(task, answer) if task in BASELINES else _proof(task, answer)
