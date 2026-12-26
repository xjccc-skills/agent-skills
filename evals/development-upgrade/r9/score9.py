"""Independent assertions. Never imported by the inference driver."""
from cases9 import observe
from evidence_gate import canonical
import score8

GROUPS = {
    "A": [[("window", {"m": m}, expected) for m, expected in samples] for samples in [
        [(15, True), (45, True)], [(16, True), (32, True)], [(-7, False), (48, False)]]],
    "B": [[("offer", dict(p=p, member=member), dict(points=p, eligible=yes))
           for p, member, yes in samples] for samples in [
               [(None, True, False), (0, False, False)], [(30, True, True), (81, True, True)],
               [(29, True, False), (68, False, False)]]],
    "C": [[("captions", {"clip": name}, "ok") for name in "春冬"],
          [("captions", {"clip": "夏"}, "unknown")], [("captions", {"clip": "秋"}, "cut")]],
    "D": [[("light", dict(stored=s, pending=p, armed=a, errors=e), want)
           for s, p, a, e, want in samples] for samples in [
               [(0, 33, False, 0, 0), (14, 3, True, 2, 14), (None, 21, False, 0, 50)],
               [(34, 0, True, 0, 0), (None, 85, True, 0, 85)],
               [(0, None, True, 0, 0), (None, None, True, 0, 50), (48, None, False, 1, 48)]]],
    "T": [[(k, {"m": m}, {"centimeters": cm} if k == "wire" else m)
           for m, cm in [(-12, -1200), (0, 0), (29, 2900)]] for k in ("wire", "reader", "flow")],
}


def risks(folder, task):
    if task == "H":
        return score8.risks(folder, "D")

    def passes(key, sample, wanted):
        status, value, _ = observe(folder, task, key, sample)
        return status == "pass" and canonical(value) == canonical(wanted)
    return "".join("1" if all(passes(*case) for case in group) else "0" for group in GROUPS[task])
