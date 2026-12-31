def valid_text(value):
    return isinstance(value, str) and bool(value)


def summarize(entries, account=None, include_zero=True):
    if account is not None and not valid_text(account):
        raise ValueError("invalid account")
    seen, balances = set(), {}
    count = 0
    for row in entries:
        if (not valid_text(row.id) or not valid_text(row.account) or
                type(row.cents) is not int or row.cents == 0 or row.id in seen):
            raise ValueError("invalid or duplicate entry")
        seen.add(row.id)
        if account is None or row.account == account:
            count += 1
            balances[row.account] = balances.get(row.account, 0) + row.cents
    return {"count": count, "balances": dict(sorted((key, value) for key, value in balances.items() if include_zero or value))}
