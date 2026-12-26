"""Bounded alternatives and regression checks for a trusted, isolated host."""
from evidence_gate import canonical, mapping, require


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
