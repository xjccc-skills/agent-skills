"""Fixed acceptance probes. Never read by the trial driver."""
from theater12 import check

GROUPS = {
    "A": [[("seat", dict(seat=t), dict(center=y)) for t in seats]
          for seats, y in [([18, 19], 1), ([22, 23, 24], 1), ([1, 16, 26, 44], 0)]],
    "B": [[("stock", dict(capacity=c, sold=s, held=h), dict(capacity=c, available=y)) for c, s, h, y in cases]
          for cases in [[(None, 1, 3, None), (0, 0, 0, 0)], [(30, 2, 6, 22), (18, 3, 1, 14)],
                        [(3, 4, 0, 0), (8, 7, 3, 0), (9, 6, 3, 0)]]],
    "C": [[("audit", dict(hall=name), want) for name in pair]
          for pair, want in [(("deck", "foyer"), "ok"), (("wing", "box"), "unknown"), (("pit", "balcony"), "bad")]],
    "D": [[("restore", dict(saved=a, cursor=b, same=s, duration=d), dict(position=y))
           for a, b, s, d, y in cases] for cases in [
               [(2, 8, 0, 15, 2), (1, -3, 1, 4, 1), (6, 15, 1, 15, 6), (4, 18, 1, 11, 4)],
               [(7, 0, 1, 10, 0), (None, 14, 1, 15, 14), (2, 3, 1, 4, 3)],
               [(None, None, 0, 6, 0), (None, 9, 1, 5, 0), (5, None, 1, 8, 5)]]],
    "T": [[(t, dict(frame=f) if t == "read" else dict(seconds=s),
            dict(frame=f) if t == "send" else dict(seconds=s))
           for s, f in [(-8, -72), (-5, 0), (1, 144), (19, 576)]] for t in ("send", "read", "flow")],
    "R": [[("locker", dict(minutes=m), dict(blocks=y)) for m, y in cases] for cases in [
        [(1, 0), (8, 0), (10, 0)], [(12, 1), (25, 1), (39, 2), (55, 3), (56, 4)],
        [(84, 5), (87, 6), (106, 6), (230, 6)]]],
}


def score(folder, task):
    probes = [p for group in GROUPS[task] for p in group]
    receipts = iter(check(folder, probes))
    return "".join("1" if all([next(receipts)["passed"] for _ in group]) else "0" for group in GROUPS[task])
