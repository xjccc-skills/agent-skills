"""Compare the same task and fixed model across the two order assignments."""
from itertools import product
from replay17 import archive, write, MODELS, ORDERS, OWNERS, PINS
from totals17 import audited


def compare():
    logs = archive()
    rows = audited()
    matched = {(r["tier"], r["task"], r["arm"], r["order"]): (r, x) for r, x in zip(rows, logs, strict=True)}
    for model, task, arm in product(MODELS, OWNERS, PINS):
        (a, left), (b, right) = [matched[model, task, arm, order] for order in ORDERS]
        same = left["turns"][-1]["files"] == right["turns"][-1]["files"]
        yield dict(tier=model, task=task, arm=arm, forward=a["final"], reverse=b["final"],
                   both_fixed=int(a["fixed"] == b["fixed"] == "1"),
                   same_fixed=int(a["fixed"] == b["fixed"]), same_files=int(same),
                   same_score=int(a["final"] == b["final"]), forward_net=a["net"], reverse_net=b["net"],
                   forward_tokens=a["tokens"], reverse_tokens=b["tokens"],
                   forward_s=a["seconds"], reverse_s=b["seconds"])


if __name__ == "__main__":
    write(list(compare()))
