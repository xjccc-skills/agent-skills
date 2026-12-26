"""Offline sensitivity check. No model calls or changes to the frozen stopping policy."""
from replay17 import REPAIRS, archive, write, effective
from totals17 import audited


def skipped(run, row):
    """What would stopping after one unchanged retry remove from this observed path?"""
    turns = run["turns"]
    scores = row["history"].split("/")
    for index in range(0 if run["task"] in REPAIRS else 1, len(turns)-1):
        prior = run["initial"] if not index else turns[index-1]["receipts"]
        turn = turns[index]
        if turn["receipts"] != prior:
            continue
        calls = run["calls"][turn["end_call"]:]
        cost = sum(c["response"]["prompt_eval_count"] + c["response"]["eval_count"] for c in calls)
        changes = zip(scores[index+1:-1], scores[index+2:], strict=True)
        return dict(tier=row["tier"], task=row["task"], arm=row["arm"], order=row["order"], job=row["job"],
                    stop_after=index+1, frozen=scores[index+1], final=scores[-1], calls=len(calls), tokens=cost,
                    effective_lost=sum(effective(a, b) for a, b in changes),
                    fixed_lost=int(row["fixed"]), net_lost=scores[-1].count("1")-scores[index+1].count("1"))
    return None


if __name__ == "__main__":
    write([item for run, row in zip(archive(), audited(), strict=True) if (item := skipped(run, row))])
