def render(summary):
    return "\n".join([f'{summary["count"]} entries'] +
                     [f"{key}: {value:+d}" for key, value in summary["balances"].items()])
