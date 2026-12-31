"""Two-file staging for deterministic, isolated checks. No direct writes."""
from candidate_guard import compare
from evidence_gate import mapping, require


def retain(before, observed):
    """Return whether an isolated proposal deserves staging, never a final verdict."""
    if observed is None:
        return False
    return compare(before, observed)["keep"]


def integrate(baseline, staged, evaluate):
    """Try both edits together, then subsets on regression. Never accept a lost pass."""
    compare(baseline, baseline)
    require(mapping(staged) and len(staged) <= 2 and all(
            isinstance(x, str) and x.strip() for x in staged.values()), "expected at most two staged files")
    if not staged:
        return {}
    joint = evaluate(dict(staged))
    if joint is not None and compare(baseline, joint)["keep"]:
        return dict(staged)
    if len(staged) == 1:
        return {}
    best, gain = {}, 0
    for owner, code in staged.items():
        proposal = {owner: code}
        result = evaluate(proposal)
        if result is None:
            continue
        diff = compare(baseline, result)
        if diff["keep"] and len(diff["gained"]) > gain:
            best, gain = proposal, len(diff["gained"])
    return best


def strategy(cause, tried_expression, *, supports_expression):
    """A pure single-result API can switch shape once. Never infer semantics."""
    require(cause in (None, "behavior", "compile", "format", "contract")
            and type(tried_expression) is bool and type(supports_expression) is bool, "invalid strategy")
    if cause is None or not supports_expression:
        return "body"
    return "branches" if tried_expression else "expression"
