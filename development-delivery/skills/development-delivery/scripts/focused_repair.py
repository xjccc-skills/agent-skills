"""Compact public observations for fully specified, deterministic edits."""
from copy import deepcopy

from evidence_gate import canonical, mapping, require
from patch_feedback import contrast


def _difference(row):
    got, want = row["result"], row["expected"]
    if type(got) is type(want) is int:
        return "high" if got > want else "low"
    return type(got).__name__, canonical(want)


def examples(rows):
    """One local failure, a distinct error, and a passing control when possible."""
    require(isinstance(rows, list) and rows and all(
        mapping(r) and "result" in r and "expected" in r
        and r.get("passed") is (canonical(r["result"]) == canonical(r["expected"]))
        for r in rows), "invalid local observations")
    near = contrast(rows)
    if not near:
        return []
    first = near[0]

    def distance(r):
        return sum(canonical(v) != canonical(r["sample"][k]) for k, v in first["sample"].items())

    failed = [r for r in rows if not r["passed"] and canonical(r["sample"]) != canonical(first["sample"])]
    passing = [r for r in rows if r["passed"]]
    selected = [first]
    if failed:
        selected.append(max(failed, key=lambda r: (_difference(r) != _difference(first),
                                                   canonical(r["expected"]) != canonical(first["expected"]),
                                                   distance(r))))
    if passing:
        selected.append(next((r for r in near if r["passed"]), None) or min(passing, key=distance))
    return deepcopy(selected)


def last_owner(checks):
    require(mapping(checks) and checks and all(
        isinstance(v, list) and v and all(type(x) is bool for x in v)
        for v in checks.values()), "incomplete owner evidence")
    pending = [name for name, flags in checks.items() if not all(flags)]
    return pending[0] if len(pending) == 1 else None


def retry_witness(active, proposed):
    """Compare one isolated candidate against matching public checks only."""
    examples(active)
    examples(proposed)
    require(len(active) == len(proposed), "different test counts")
    failures = []
    for current, candidate in zip(active, proposed):
        require(all(canonical(current[k]) == canonical(candidate[k])
                    for k in ("target", "sample", "expected")), "different test scope")
        if not candidate["passed"]:
            failures.append((current, candidate))
    if not failures:
        return None
    current, candidate = max(failures, key=lambda pair: (
        pair[0]["passed"], canonical(pair[0]["result"]) != canonical(pair[1]["result"])))
    return deepcopy(dict(sample=current["sample"], active=current["result"],
                         proposed=candidate["result"], expected=current["expected"]))
