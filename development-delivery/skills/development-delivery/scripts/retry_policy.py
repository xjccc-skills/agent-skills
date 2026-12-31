"""Request selection for fixed, trusted local checks. No calls or writes."""
from evidence_gate import digest, label, mapping, require

ACTIONS = {
    "format": "Return executable statements with return, not a value or declaration.",
    "compile": "Correct the indicated syntax or type. Use supported operations only.",
    "contract": "Restore the required field, type and unit. Recheck both endpoints.",
    "behavior": "Split the failed case from the passing control. Preserve both edges.",
}


def classify(*, malformed=False, invalid_code=False, wrong_contract=False):
    flags = (malformed, invalid_code, wrong_contract)
    require(all(type(value) is bool for value in flags), "expected checked flags")
    return next((name for name, flag in zip(("format", "compile", "contract"), flags) if flag), "behavior")


def route(order, checks, *, retry):
    """Initial ownership is independent. On retries choose the first unresolved owner."""
    require(isinstance(order, (tuple, list)) and order and all(map(label, order))
            and len(set(order)) == len(order) and mapping(checks) and set(order) == checks.keys()
            and type(retry) is bool, "invalid owner plan")
    require(all(isinstance(rows, list) and rows and all(type(v) is bool for v in rows)
                for rows in checks.values()), "missing observations")
    pending = [owner for owner in order if not all(checks[owner])]
    return pending[:1] if retry else pending


def next_request(scope, owner, observations, cause, attempted):
    """Call once per scope, owner, evidence and strategy. Caller records actual requests."""
    require(label(scope) and label(owner) and isinstance(observations, list) and observations
            and all(mapping(r) for r in observations) and isinstance(attempted, set)
            and (cause is None or label(cause) and cause in ACTIONS), "invalid retry state")
    strategy = "initial" if cause is None else cause
    key = digest([scope, owner, observations, strategy])
    if key in attempted:
        return None
    return dict(key=key, strategy=strategy, instruction=ACTIONS.get(cause, ""))
