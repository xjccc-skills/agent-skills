"""Independent scoring probes. Kept outside the inference driver."""
from parcel11 import check

GROUPS = {
    "A": [[("lane", dict(ticket=t), dict(manual=want)) for t in tickets]
          for tickets, want in [([2, 102, 9872], 1), ([7, 27, 907], 1), ([20, 70, 123, 9], 0)]],
    "B": [[("invoice", dict(amount=a, local=l, vip=v), dict(amount=a, waive=w)) for a, l, v, w in cases]
          for cases in [[(None, 1, 1, 0), (0, 0, 1, 0)], [(500, 0, 1, 1), (550, 1, 0, 1), (822, 1, 1, 1)],
                        [(321, 1, 1, 0), (501, 0, 0, 0), (499, 0, 1, 0)]]],
    "C": [[("audit", dict(hall=name), want) for name in pair]
          for pair, want in [(("iris", "elm"), "ok"), (("oak", "ash"), "unknown"), (("reed", "lime"), "bad")]],
    "D": [[("restore", dict(saved=a, scan=b, locked=l, signed=s, manual=m), {"bin": y})
           for a, b, l, s, m, y in cases] for cases in [
               [(0, 7, 1, 1, 1, 0), (23, 6, 0, 0, 0, 23), (11, 1, 1, 0, 1, 11)],
               [(8, 0, 0, 0, 1, 0), (None, 2, 0, 1, 0, 2), (9, 3, 0, 1, 1, 3)],
               [(0, None, 0, 0, 1, 0), (None, 6, 1, 0, 1, -1), (None, None, 0, 1, 1, -1)]]],
    "T": [[(t, dict(code=c) if t == "read" else dict(zone=z, slot=s),
            dict(code=c) if t == "send" else dict(zone=z, slot=s))
           for z, s, c in [(5, 1, 501), (6, 80, 680), (7, 0, 700)]] for t in ("send", "read", "flow")],
    "R": [[("boxes", dict(items=n, rush=r), dict(billable=y)) for n, r, y in cases] for cases in [
        [(0, 0, 0), (0, 1, 0), (4, 0, 0)], [(18, 0, 2), (30, 1, 5), (36, 0, 5)],
        [(14, 0, 2), (25, 1, 5), (19, 0, 3), (2, 1, 1)]]],
}


def score(folder, task):
    probes = [p for group in GROUPS[task] for p in group]
    receipts = iter(check(folder, probes))
    return "".join("1" if all([next(receipts)["passed"] for _ in group]) else "0" for group in GROUPS[task])
