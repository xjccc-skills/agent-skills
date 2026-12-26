"""Plan small deterministic edits. The host owns all isolation, tests and writes."""
from candidate_guard import compare
from evidence_gate import label, mapping, require


def plan(cause, previous, stalls, *, pure):
    require(cause in (None, "compile", "format", "behavior", "contract")
            and previous in (None, "expression", "branches", "body")
            and type(pure) is bool and type(stalls) is int and stalls >= 0, "invalid retry evidence")
    if stalls >= 2:
        return None
    if not pure:
        return "body"
    if cause is None:
        return "expression"
    if cause in ("compile", "format"):
        return "body" if previous == "expression" else "expression"
    return "branches" if previous != "branches" else "expression"


def select(baseline, staged, evaluate):
    """Full set, leave-one-out, then singles. Up to 2n+1 evaluations."""
    compare(baseline, baseline)
    require(mapping(staged) and len(staged) <= 5 and all(
        label(k) and isinstance(v, str) and v.strip() for k, v in staged.items()), "invalid staged files")
    names = tuple(staged)
    if not names:
        return {}
    groups = [names]
    if len(names) > 2:
        groups.extend(tuple(k for k in names if k != omitted) for omitted in names)
    if len(names) > 1:
        groups.extend((k,) for k in names)
    best, gain = {}, 0
    for group in groups:
        edits = {k: staged[k] for k in group}
        observed = evaluate(dict(edits))
        if observed is None:
            continue
        diff = compare(baseline, observed)
        if diff["keep"] and len(diff["gained"]) > gain:
            if group == names:
                return edits
            best, gain = edits, len(diff["gained"])
    return best
