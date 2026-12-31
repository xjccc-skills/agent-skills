"""Task descriptions and public controls for the bus client and trip service."""
from itertools import product

OWNERS = dict(A=("departure", "waitTime", "soon"), B=("zones", "fare", "payable"),
              R=("remaining", "boarding", "showTrip"), T=("slack", "connect", "platform"))
CROSS = REPAIRS = ("R", "T")
TS = ("departure", "waitTime", "soon", "showTrip", "connect", "platform")
PYTHON = ("zones", "fare", "payable", "remaining", "boarding", "slack")
GOALS = {
    "departure": "发车秒数为计划秒数 planned 加偏移 delay，结果至少为零。偏移可为负数，缺失当零。不跨日取模。",
    "waitTime": "返回距发车还有多少整分钟。输入均为秒。已到或已过返回零，正的剩余秒数不足一分钟也算一分钟，向上取整。",
    "soon": "只有未取消且等待分钟数在 1 到 5 之间（含两端）才提醒。零不提醒。",
    "zones": "票价区编号为整数。返回起点到终点包含两端的区数，可反向乘车，同一区算一个。",
    "fare": "至少乘一个区。首区 120 分，之后每区加 75 分。学生按总价的一半向下取整，返回整数分。",
    "payable": "实际支付分数为票价扣除抵扣额，最低零。抵扣额缺失则支付原价。票价和抵扣额均为非负整数。",
    "remaining": "剩余座位不得为负。",
    "boarding": "仅运营且未锁定才可上车。",
    "showTrip": "仅 boardable 为真且余座足够整组时显示。group 缺失按一人，明确为零或负数时拒绝。余座刚好够也显示。",
    "slack": "返回换乘后还剩的秒数。到达时刻 arrival 缺失时返回 None，零是有效时刻。下一班时刻 onward 减到达时刻再扣步行秒数 walk。负的余量原样保留。",
    "connect": "未取消且换乘余量不缺失且非负时可换乘。",
    "platform": "可换乘时返回站台号，否则为空。",
}


def check(op, keys, fn, *axes):
    return [(op, dict(zip(keys.split(), args, strict=True)), fn(*args)) for args in product(*axes)]


def probes(task):
    if task == "A":
        def at(p, d):
            return max(0, p+(d or 0))
        def wait(a, n):
            return (max(a-n, 0)+59)//60
        def alert(m, c):
            return not c and m in range(1, 6)
        def board(p, d, n, c):
            a = at(p, d)
            m = wait(a, n)
            return [a, m, alert(m, c)]
        return (check("departure", "planned delay", at, [0, 90, 86400], [None, -100, -3, 0, 12])
                + check("waitTime", "departureSec now", wait, [0, 1, 59, 60, 61, 120, 121], [0, 60])
                + check("soon", "minutes canceled", alert, [0, 1, 4, 5, 6], [False, True])
                + check("board", "planned delay now canceled", board, [0, 300], [None, -8, 1], [0, 60], [False, True]))
    if task == "B":
        def zones(a, b):
            return abs(b-a)+1
        def price(n, s):
            return (120+75*(n-1))//(2 if s else 1)
        def pay(p, c):
            return max(0, p-(c or 0))
        def ticket(a, b, s, c):
            n = zones(a, b)
            p = price(n, s)
            return [n, p, pay(p, c)]
        return (check("zones", "origin destination", zones, [1, 4], [1, 2, 4])
                + check("fare", "count student", price, [1, 2, 3, 4], [False, True])
                + check("payable", "price credit", pay, [0, 120], [None, 0, 30, 120, 150])
                + check("ticket", "origin destination student credit", ticket, [1, 3], [1, 4], [True, False], [None, 70, 350]))
    if task == "R":
        def visible(b, f, g):
            size = 1 if g is None else g
            return b and 0 < size <= f
        def offer(s, t, a, l, g):
            free, ok = max(0, s-t), a and not l
            return [free, ok, visible(ok, free, g)]
        return (check("remaining", "seats taken", lambda s, t: max(0, s-t), [0, 3], [0, 2, 4])
                + check("boarding", "active locked", lambda a, l: a and not l, [False, True], [False, True])
                + check("showTrip", "boardable free group", visible, [True, False], [0, 1, 3], [None, 0, -1, 1, 3, 4])
                + check("offer", "seats taken active locked group", offer, [4], [1, 3, 6], [True, False],
                        [False, True], [None, 0, 1, 3]))
    if task == "T":
        def left(a, o, w):
            return None if a is None else o-a-w
        def ok(s, c):
            return not c and s is not None and s >= 0
        def change(a, o, w, c, b):
            s = left(a, o, w)
            return [s, ok(s, c), b if ok(s, c) else None]
        return (check("slack", "arrival onward walk", left, [None, 0, 5, 11], [10], [0, 5, 7])
                + check("connect", "slack canceled", ok, [None, -1, 0, 1], [True, False])
                + check("platform", "possible bay", lambda p, b: b if p else None, [True, False], [None, 0, 1])
                + check("change", "arrival onward walk canceled bay", change, [None, 0, 7, 9], [10], [0, 3], [True, False], [0, 4]))
    raise ValueError("unknown task")
