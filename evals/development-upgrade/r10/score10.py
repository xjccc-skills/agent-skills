"""Post-trial assertions. The driver never imports this module."""
from library10 import check

GROUPS = {
    "A": [[("hours", dict(hour=h), dict(available=want)) for h in hours]
          for hours, want in [([9, 10, 16], 1), ([18, 19, 23], 0), ([0, 6, 8], 0)]],
    "B": [[("member", dict(credits=n, staff=s), dict(credits=n, priority=priority))
           for n, s, priority in cases] for cases in [
               [(None, 1, 0), (0, 0, 0)], [(2, 1, 1), (101, 1, 1)], [(1, 1, 0), (9, 0, 0)]]],
    "C": [[("audit", dict(hall=h), "ok") for h in ("east", "south")],
          [("audit", dict(hall="west"), "unknown")], [("audit", dict(hall="north"), "bad")]],
    "D": [[("restore", dict(saved=o, draft=n, complete=c, revision=r), dict(desk=y))
           for o, n, c, r, y in cases] for cases in [
               [(0, 3, 0, 7, 0), (12, 7, 1, 4, 12), (13, 2, 1, 1, 13)],
               [(6, 0, 1, 9, 0), (None, 11, 1, 8, 11)],
               [(0, None, 1, 6, 0), (None, None, 0, 6, 1), (None, 22, 0, 7, 1)]]],
    "T": [[(t, dict(seconds=sec) if t == "read" else dict(minutes=m),
            dict(seconds=sec) if t == "send" else dict(minutes=m))
           for m, sec in [(-13, -780), (0, 0), (31, 1860)]] for t in ("send", "read", "flow")],
}


def score(folder, task):
    groups = GROUPS[task]
    observations = iter(check(folder, [probe for group in groups for probe in group]))
    return "".join("1" if all([next(observations)["passed"] for _ in group]) else "0" for group in groups)
