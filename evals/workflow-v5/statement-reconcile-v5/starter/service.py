def summarize(entries, account=None):
    balances = {}
    for entry in entries:
        if account is None or entry.account == account:
            balances[entry.account] = balances.get(entry.account, 0) + entry.cents
    return {"count": len(entries), "balances": balances}
