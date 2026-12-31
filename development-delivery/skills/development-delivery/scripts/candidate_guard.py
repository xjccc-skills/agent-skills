"""Bounded alternatives and regression checks for a trusted, isolated host."""
from evidence_gate import canonical, digest, label, mapping, require


def compare(before, after):
    """Compare actual check outcomes on the same stable plan. Never approve delivery here."""
    require(mapping(before) and before and mapping(after) and before.keys() == after.keys(),
            "check IDs must match a nonempty baseline")
    require(all(type(v) is bool for report in (before, after) for v in report.values()),
            "expected boolean outcomes")
    gained = sorted(k for k in before if after[k] and not before[k])
    lost = sorted(k for k in before if before[k] and not after[k])
    return dict(gained=gained, lost=lost, keep=bool(gained) and not lost)


def alternatives(decisions, choices, *, limit):
    """Yield the worker's choice first, then bounded single-field alternatives."""
    require(type(limit) is int and limit > 0, "invalid candidate budget")
    require(mapping(decisions) and decisions and mapping(choices) and choices.keys() == decisions.keys(),
            "expected one domain for each decision")
    for key, domain in choices.items():
        require(isinstance(domain, list) and domain
                and all(type(v) in (str, int, bool) for v in domain), "expected scalar choices")
        values = {canonical(v) for v in domain}
        require(len(values) == len(domain) and canonical(decisions[key]) in values,
                "unknown decision or duplicate choice")
    yield dict(decisions)
    count = 1
    for key, domain in choices.items():
        for value in domain:
            if count >= limit:
                return
            if canonical(value) != canonical(decisions[key]):
                yield {**decisions, key: value}
                count += 1


def refine(decisions, choices, baseline, evaluate, *, limit):
    """Try unseen single edits around each improvement on a fixed, isolated plan.

    The host evaluates a fresh copy and returns all boolean outcomes, or None
    for an invalid candidate. A caller must retest the returned choice jointly.
    """
    compare(baseline, baseline)
    require(type(limit) is int and limit > 0, "invalid candidate budget")
    best, outcomes = None, dict(baseline)
    seen = set()
    while len(seen) < limit and not all(outcomes.values()):
        start = decisions if best is None else best
        for proposal in alternatives(start, choices, limit=limit):
            key = canonical(proposal)
            if key in seen:
                continue
            seen.add(key)
            result = evaluate(dict(proposal))
            if result is not None and compare(outcomes, result)["keep"]:
                best, outcomes = proposal, dict(result)
            if len(seen) >= limit or all(outcomes.values()):
                break
        if best is None or canonical(best) == canonical(start):
            break
    return dict(choice=best, checks=outcomes, attempts=len(seen))


def restage(receipt, scope, artifact, observe):
    """Recheck a trusted isolated proposal. No write, approval or cached test result."""

    require(mapping(receipt) and set(receipt) == {"scope", "artifact", "checks"}
            and label(scope) and label(receipt["scope"]) and label(receipt["artifact"])
            and isinstance(artifact, str) and artifact.strip(), "invalid staged proposal")
    prior = receipt["checks"]
    compare(prior, prior)
    if (receipt["scope"] != scope or receipt["artifact"] != digest(artifact)
            or not all(prior.values())):
        return False
    current = observe(artifact)
    if current is None:
        return False
    compare(prior, current)
    return all(current.values())
