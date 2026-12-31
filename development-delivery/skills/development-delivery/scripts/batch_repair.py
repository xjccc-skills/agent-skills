"""Bounded decisions on one owner's checked observations."""
from copy import deepcopy

from evidence_gate import canonical, digest, label, require
from focused_repair import examples


def batch_size(passed):
    require(isinstance(passed, list) and passed and all(type(x) is bool for x in passed),
            "expected checked local outcomes")
    return 2 if all(passed) else 1


def behavior(scope, rows):
    require(label(scope), "missing snapshot")
    examples(rows)
    return digest([scope, [[r[k] for k in ("target", "sample", "expected", "result")] for r in rows]])


def boundary_pair(rows):
    chosen = examples(rows)
    if not chosen:
        return []
    first = chosen[0]
    contrasts = []
    for r in rows:
        if canonical(r["expected"]) == canonical(first["expected"]):
            continue
        changed = [(v, r["sample"][k]) for k, v in first["sample"].items()
                   if canonical(v) != canonical(r["sample"][k])]
        if len(changed) == 1:
            a, b = changed[0]
            gap = abs(a-b) if type(a) is type(b) is int else 0
            contrasts.append(((not r["passed"], gap), r))
    if not contrasts:
        return chosen[:2]
    return [first, deepcopy(min(contrasts, key=lambda item: item[0])[1])]
