"""Plan small deterministic edits. The host owns all isolation, tests and writes."""
from copy import deepcopy

from candidate_guard import compare
from patch_feedback import contrast
from evidence_gate import label, mapping, require


def plan(cause, previous, stalls, *, pure):
    """Opt-in expression-first trial. Keep normal source editing outside this planner."""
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


def retry_examples(rows):
    """Keep the original public contrast. Add at most one missed direction or missing value."""
    require(isinstance(rows, list) and all(mapping(r) and "result" in r for r in rows),
            "missing observed results")
    examples = contrast(rows)

    def symptom(row):
        got, want = row["result"], row["expected"]
        if got is None or want is None:
            return "absent" if got is None else "unexpected value"
        if type(got) is type(want) is int:
            return "high" if got > want else "low"
        if type(got) is type(want) is bool:
            return "unexpected true" if got else "unexpected false"
        return None

    represented = {None} | {symptom(row) for row in examples if not row["passed"]}
    for row in rows:
        if not row["passed"] and symptom(row) not in represented:
            examples.append(deepcopy(row))
            break
    return examples
