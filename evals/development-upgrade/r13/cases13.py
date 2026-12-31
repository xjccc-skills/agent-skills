"""Shared public specification. No lookup tables or decision menus for source edits."""
GOALS = {
    "night": "每日夜间从 22:00 含到次日 06:00 不含。minute 为当天第几分钟，0 到 1439。判断是否夜间。",
    "invoice": "返回字典。paid 原样保留输入（包括 None 和 0）。due 为 total 减已付，最低为 0，已付为 None 时计算中按 0。金额均为非负整数分。",
    "health": "判断车锁实测。若 observed 版本不同于 build，或不在线，或 unlocked 为 None，返回字符串 'unknown'。其余 unlocked 为真返回 'ok'，为假返回 'error'。",
    "resume": "恢复上次选择的车站。未同步时保留 saved。已同步且 deleted 时必须清空为 null，否则用非 null 的 queued，缺失时保留 saved。站号 0 有效。",
    "feed": "服务端返回字典，仅一个整数键值对 ready。可租数为 parked 减去维修数 service，最低为 0。",
    "badge": "客户端接收服务端整数字段 ready 为可租数。仅在请求数量 demand 大于 0 且不超过 ready 时返回 true。",
    "rate": "周卡收费补丁仍失败。未成年人 junior 为真时价格为 price 的一半向下取整，其余全价。返回整数分。",
    "reward": "周卡积分补丁仍失败。非负整数 points 每满 5 分可抵扣 3 分钱，不足 5 分的余数无效。返回整数分。",
}


def probes(task):
    if task == "A":
        return [("night", dict(minute=m), dict(afterHours=m>=1320 or m<360))
                for m in (0, 359, 360, 361, 720, 1319, 1320, 1439)]
    if task == "B":
        return [("invoice", dict(total=t, paid=p), dict(paid=p, due=max(0, t-(p or 0))))
                for t in (0, 100) for p in (None, 0, 30, 100, 101)]
    if task == "C":
        return [("health", dict(build=4, observed=v, online=o, unlocked=u),
                 "unknown" if v != 4 or not o or u is None else ("ok" if u else "error"))
                for v in (3, 4) for o in (False, True) for u in (None, False, True)]
    if task == "D":
        return [("resume", dict(saved=s, queued=q, synced=y, deleted=d),
                 dict(station=s if not y else (None if d else (s if q is None else q))))
                for s in (None, 0, 7) for q in (None, 0, 5) for y in (False, True) for d in (False, True)]
    if task == "T":
        counts = [(8, 3), (2, 4), (0, 0), (5, 0)]
        return ([("feed", dict(parked=p, service=s), dict(ready=max(0, p-s))) for p, s in counts]
                + [("badge", dict(ready=r, demand=d), dict(canRent=0<d<=r))
                   for r in (0, 2, 5) for d in (0, 1, 2, 6)]
                + [("flow", dict(parked=p, service=s, demand=d), dict(canRent=0<d<=max(0, p-s)))
                   for p, s in counts for d in (0, 1, 5, 6)])
    if task == "R":
        return ([("rate", dict(price=p, junior=j), p//2 if j else p) for p in (0, 5, 12) for j in (True, False)]
                + [("reward", dict(points=x), x//5*3) for x in (0, 4, 5, 7, 10)]
                + [("pass", dict(price=p, junior=j, points=x), dict(charge=max(0, (p//2 if j else p)-x//5*3)))
                   for p in (0, 35) for j in (True, False) for x in (0, 7, 80)])
    raise ValueError("unknown task")
