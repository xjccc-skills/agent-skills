def render(summary, include_zero=True):
    if not isinstance(summary, dict) or set(summary) != {"count", "balances"}:
        raise ValueError("invalid summary")
    count, balances = summary["count"], summary["balances"]
    if (type(count) is not int or count < 0 or not isinstance(balances, dict) or
            any(not isinstance(k, str) or not k or type(v) is not int for k, v in balances.items())):
        raise ValueError("invalid summary")
    lines = [f"{count} entries"]
    for key, value in sorted(balances.items()):
        if include_zero or value:
            lines.append(f"{key}: {value:+d}" if value else f"{key}: 0")
    return "\n".join(lines)
