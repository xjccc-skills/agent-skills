"""Post-trial probes. This module is never loaded by the inference driver."""
from cases8 import observe
from evidence_gate import canonical

GROUPS = {
    "A": [[("hours", dict(d=d, h=h), dict(work=work, late=late)) for d, h, work, late in rows]
          for rows in [[(5, 14, True, False), (6, 8, False, False)],
                       [(1, 19, True, False), (1, 20, True, True)],
                       [(5, 20, True, True), (7, 21, False, True), (3, 0, True, False)]]],
    "B": [[("slots", dict(seats=n, closed=closed), dict(seats=n, state=state))
           for n, closed, state in rows] for rows in [
               [(None, False, "wait"), (0, False, "full")],
               [(1, False, "open"), (101, False, "open")],
               [(None, True, "off"), (0, True, "off"), (3, True, "off")]]],
    "C": [[("audit", {"hall": h}, "yes") for h in "松兰"],
          [("audit", {"hall": "竹"}, "gap")], [("audit", {"hall": "梅"}, "no")]],
    "D": [[("resume", dict(base=b, mark=m, done=d, seq=s), expected) for b, m, d, s, expected in rows]
          for rows in [[(0, 20, False, 14, 0), (8, 1, True, 10, 8), (13, 15, True, 3, 13)],
                       [(32, 0, True, 13, 0), (None, 14, True, 21, 14)],
                       [(0, None, True, 17, 0), (None, None, True, 11, -1), (None, 2, False, 12, -1)]]],
    "T": [[(key, {"c": c}, {"deciC": scaled} if key == "wire" else c)
           for c, scaled in [(-11, -110), (0, 0), (31, 310)]] for key in ("wire", "reader", "flow")],
}


def risks(folder, task):
    def passes(key, sample, wanted):
        status, value, _ = observe(folder, task, key, sample)
        return status == "pass" and canonical(value) == canonical(wanted)
    return "".join("1" if all(passes(*case) for case in group) else "0" for group in GROUPS[task])
