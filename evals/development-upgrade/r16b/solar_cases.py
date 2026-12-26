"""Public requirements and checks only. The independent oracle lives outside the trial."""
from itertools import product

OWNERS = dict(A=("fresh", "level", "low"), B=("delta", "blocks", "excess"),
              R=("surplus", "exported", "badge"), T=("valid", "accept", "visible"))
CROSS = REPAIRS = ("R", "T")
TS = ("fresh", "level", "low", "badge", "accept", "visible")
PYTHON = ("delta", "blocks", "excess", "surplus", "exported", "valid")
GOALS = {
    "fresh": "仅当 age 非缺失且在 0 到 ttl 之间（含两端）返回 true。ttl 非负。",
    "level": "电量百分比。capacity 为零返回 null。否则 stored 占 capacity 百分之几，向下取整且最多 100。两数均为 0 到 100000 的整数。",
    "low": "仅当数据 freshData 有效且 percent 不缺失且严格小于 20 时返回 true，0 有效。",
    "delta": "读表差值。两读数非负。若发生重置（end 小于 start）返回 end，否则返回 end 减 start。",
    "blocks": "每 250 Wh 算一块，不满一块也计一块。wh 是非负整数，零计零块。返回整数。",
    "excess": "返回超出 quota 的块数，最低为零。配额缺失表示不限，此时返回零。quota 为零有效。",
    "surplus": "补丁仍失败。发电量 made 扣除 used 和 reserve 后的可用电量，最低为零。均为非负整数。",
    "exported": "补丁仍失败。若 paused 返回整数零。否则返回 available 和 limit 中较小值，两数均非负，零有效。",
    "badge": "补丁仍失败。仅当 exported 严格大于零且不小于 target 时返回 true。target 非负。",
    "valid": "补丁仍失败。仅当 sample 不缺失且介于 0 和 1000 之间含端点，且未 fault 时返回布尔真。",
    "accept": "补丁仍失败。异步响应，仅当 validData 为真且 incoming 严格大于 current 时返回 true。两序号为非负整数。",
    "visible": "补丁仍失败。accepted 为真则显示 incomingValue（可能为零），否则保留 previous。两值均可为 null。",
}


def checks(op, keys, values, expected):
    return [(op, dict(zip(keys.split(), args, strict=True)), expected(*args)) for args in values]


def probes(task):
    if task == "A":
        def ok(a, t):
            return a is not None and 0 <= a <= t
        def pct(w, c):
            return min(100, (100*w)//c) if c else None
        def alarm(f, p):
            return f and p is not None and p < 20
        def panel(a, t, w, c):
            return [ok(a, t), pct(w, c), alarm(ok(a, t), pct(w, c))]
        return (checks("fresh", "age ttl", product([None, -1, 0, 2, 3], [0, 2]), ok)
                + checks("level", "stored capacity", product([0, 1, 2, 28, 29, 30, 111], [0, 3, 100]), pct)
                + checks("low", "freshData percent", product([True, False], [None, 0, 19, 20, 21]), alarm)
                + checks("panel", "age ttl stored capacity", product([None, -1, 0, 2, 3], [2], [0, 19, 20, 29], [0, 100]), panel))
    if task == "B":
        def diff(a, b):
            return b-a if b >= a else b
        def units(w):
            return (w+249)//250
        def over(n, q):
            return max(n-q, 0) if q is not None else 0
        def meter(a, b, q):
            w = diff(a, b)
            return [w, units(w), over(units(w), q)]
        return (checks("delta", "start end", product([0, 10], [0, 1, 10, 20]), diff)
                + checks("blocks", "wh", product([0, 1, 249, 250, 251, 500, 501]), units)
                + checks("excess", "count quota", product([0, 2, 3], [None, 0, 2, 4]), over)
                + checks("meter", "start end quota", product([10, 800], [1, 10, 260, 261, 510], [None, 0, 1, 2]), meter))
    if task == "R":
        def net(m, u, r):
            return max(0, m-u-r)
        def sent(a, l, p):
            return 0 if p else min(a, l)
        def goal(e, t):
            return e > 0 and e >= t
        def grid(m, u, r, l, p, t):
            e = sent(net(m, u, r), l, p)
            return [net(m, u, r), e, goal(e, t)]
        return (checks("surplus", "made used reserve", product([0, 20], [0, 12], [0, 8, 11]), net)
                + checks("exported", "available limit paused", product([0, 3, 9], [0, 3, 5], [False, True]), sent)
                + checks("badge", "exported target", product([0, 4, 5], [0, 4, 6]), goal)
                + checks("grid", "made used reserve limit paused target", product([4, 10], [2], [0, 3], [0, 5, 9],
                                                                                 [False, True], [0, 5]), grid))
    if task == "T":
        def usable(s, f):
            return not f and s is not None and 0 <= s <= 1000
        def newer(v, i, c):
            return v and i > c
        def value(a, x, y):
            return x if a else y
        def update(s, f, i, c, y):
            v = usable(s, f)
            a = newer(v, i, c)
            return [v, a, value(a, s, y)]
        return (checks("valid", "sample fault", product([None, -1, 0, 1, 999, 1000, 1001], [False, True]), usable)
                + checks("accept", "validData incoming current", product([True, False], [1, 2, 3], [2]), newer)
                + checks("visible", "accepted incomingValue previous", product([True, False], [None, 0, 3], [None, 7]), value)
                + checks("update", "sample fault incoming current previous", product([None, -1, 0, 1000, 1001],
                                                                                   [False, True], [1, 2, 3], [2], [7]), update))
    raise ValueError("unknown task")
