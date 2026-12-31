"""Expected outputs defined independently. No reference source is exposed."""
GROUPS = {
    "A": [[("night", dict(minute=m), dict(afterHours=y)) for m in cases]
          for cases, y in [([1320, 1321, 1392], True), ([1, 90, 358], True), ([360, 480, 1200, 1319], False)]],
    "B": [[("invoice", dict(total=t, paid=p), dict(paid=p, due=d)) for t, p, d in cases]
          for cases in [[(55, None, 55), (29, 0, 29)], [(82, 17, 65), (17, 17, 0)], [(8, 300, 0), (0, 1, 0)]]],
    "C": [[("health", dict(build=12, observed=v, online=o, unlocked=u), state) for v, o, u in cases]
          for cases, state in [([(12, True, True)], "ok"), ([(12, True, False)], "error"),
              ([(11, True, True), (13, True, False), (12, False, True), (12, True, None)], "unknown")]],
    "D": [[("resume", dict(saved=s, queued=q, synced=y, deleted=d), dict(station=w)) for s, q, y, d, w in cases]
          for cases in [[(19, 3, False, True, 19), (12, None, True, False, 12)],
                        [(38, 0, True, False, 0), (None, 17, True, False, 17)],
                        [(0, 9, True, True, None), (80, None, True, True, None)]]],
    "T": [[("feed", dict(parked=p, service=s), dict(ready=r)) for p,s,r in [(10,3,7), (6,6,0), (1,9,0)]],
          [("badge", dict(ready=r, demand=d), dict(canRent=w))
           for r,d,w in [(4,4,True), (3,4,False), (9,-1,False), (8,0,False)]],
          [("flow", dict(parked=p, service=s, demand=d), dict(canRent=w))
           for p,s,d,w in [(12,7,5,True), (11,7,5,False), (4,5,1,False), (5,1,-2,False)]]],
    "R": [[("rate", dict(price=p, junior=j), y) for p,j,y in [(31,True,15), (46,True,23), (18,False,18)]],
          [("reward", dict(points=x), y) for x,y in [(1,0), (9,3), (12,6), (20,12)]],
          [("pass", dict(price=p, junior=j, points=x), dict(charge=y))
           for p,j,x,y in [(101,True,11,44), (22,False,5,19), (8,True,15,0)]]],
}


def score(project, task):
    return "".join("1" if all(r["passed"] for r in project.check(task, group)) else "0"
                   for group in GROUPS[task])
