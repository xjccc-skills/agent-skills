"""Public contract and probes. Hidden checks live in a separate module."""
from itertools import product

OWNERS = dict(A=("copies", "sheets", "ink", "queueable"), B=("prints", "subtotal", "discount", "due"),
              R=("reserved", "capacity", "room", "submit"), T=("seconds", "failure", "Delay", "publish"))
CROSS = REPAIRS = ("R", "T")
TS = OWNERS["A"] + ("room", "submit", "Delay", "publish")
PYTHON = OWNERS["B"] + ("reserved", "capacity", "seconds", "failure")
GOALS = {
    "copies": "请求份数缺失默认一份，显式零或负数不印。返回不超过非负上限 cap 的份数。",
    "sheets": "非负份数，每张可印 perSheet 份（正整数）。返回用纸张数，末张不足也算一张。",
    "ink": "零页不耗墨。否则每页彩色四单位、黑白一单位，另加一次非负准备量 setup。",
    "queueable": "仅未暂停且耗墨量为正且库存足够才可入队，刚好够也允许。",
    "prints": "非负图片数乘套数。套数缺失默认一套，显式零或负数都按零套。",
    "subtotal": "照片总数非负。每张普通15分、磨砂20分，满10张起全部照片每张优惠3分，返回合计分。",
    "discount": "原价分非负。券面额缺失或负数都按零，返回实际优惠分，最多为原价一半向下取整。",
    "due": "作废则应付零，否则原价减实际优惠再减预付，最低零。负预付按零，返回整数分。",
    "capacity": "返回剩余冲印配额。limit 缺失表示无限，返回 None。零表示禁用。负数用默认额度20。有限额度扣除非负已占用 held 后最低为零。",
    "Delay": "共享响应字段必须精确允许数字秒数和 JSON 空值 null，不允许 undefined。",
    "publish": "仅响应版本等于最新请求且未失败且延迟为非负数时发布。null 不发布，零有效。",
}


def check(op, keys, fn, *axes):
    return [(op, dict(zip(keys.split(), args, strict=True)), fn(*args)) for args in product(*axes)]


def probes(task):
    if task == "A":
        def count(r, c):
            return min(c, max(0, 1 if r is None else r))

        def pages(n, p):
            return (n+p-1)//p

        def units(n, c, s):
            return n*(4 if c else 1)+s if n else 0

        def ok(u, stock, paused):
            return not paused and 0 < u <= stock

        def estimate(r, c, p, color, setup, stock, paused):
            n = count(r, c)
            h = pages(n, p)
            u = units(h, color, setup)
            return [n, h, u, ok(u, stock, paused)]

        return (check("copies", "requested cap", count, [None, 0, -1, 1, 5], [3, 0])
                + check("sheets", "count perSheet", pages, [0, 1, 3, 4], [3])
                + check("ink", "pages color setup", units, [0, 1, 3], [True, False], [2])
                + check("queueable", "units stock paused", ok, [0, 2, 3, 4], [3], [True, False])
                + check("estimate", "requested cap perSheet color setup stock paused", estimate,
                        [None, 0, 4], [5], [3], [True, False], [1], [5], [False, True]))
    if task == "B":
        def prints(i, s):
            return i * (1 if s is None else max(0, s))

        def subtotal(n, m):
            return n*((20 if m else 15) - (3 if n >= 10 else 0))

        def discount(c, coupon):
            return min(c//2, max(0, coupon or 0))

        def due(c, d, p, v):
            return 0 if v else max(0, c-d-max(0, p))

        def invoice(i, s, m, q, p, v):
            n = prints(i, s)
            c = subtotal(n, m)
            d = discount(c, q)
            return [n, c, d, due(c, d, p, v)]

        return (check("prints", "images sets", prints, [3], [None, -2, 0, 1, 2])
                + check("subtotal", "n matte", subtotal, [0, 9, 10, 11], [True, False])
                + check("discount", "cents coupon", discount, [15, 20], [None, -2, 0, 4, 12])
                + check("due", "cents saved prepaid void", due, [15], [2], [-1, 0, 13, 22], [True, False])
                + check("invoice", "images sets matte coupon prepaid void", invoice,
                        [5], [None, 0, 2], [True, False], [40], [-1, 15], [True, False]))
    if task == "R":
        def capacity(limit, held):
            return None if limit is None else max(0, (20 if limit < 0 else limit)-held)

        def room(available, batch):
            return batch > 0 and (available is None or available >= batch)

        def admit(limit, p, r, batch, frozen):
            a = capacity(limit, p+r)
            fits = room(a, batch)
            return [p+r, a, fits, fits and not frozen]

        return (check("reserved", "pending running", lambda p, r: p+r, [1, 0], [2])
                + check("capacity", "limit held", capacity, [None, 0, -1, 6], [0, 3, 22])
                + check("room", "available batch", room, [None, 0, 3], [0, 3])
                + check("submit", "fits frozen", lambda x, y: x and not y, [True, False], [True, False])
                + check("admit", "limit pending running batch frozen", admit,
                        [None, 0, -1, 6], [2], [1], [3], [True, False]))
    if task == "T":
        def publish(reply, latest, failed, delay):
            return reply == latest and not failed and delay is not None and delay >= 0

        def refresh(minutes, status, newestFirst):
            return [True, minutes*60 if status < 400 and minutes is not None and minutes >= 0 else None]

        return (check("seconds", "minutes", lambda m: m*60 if m is not None else None, [None, 0, 3])
                + check("failure", "status", lambda s: s >= 400, [200, 400])
                + check("Delay", "kind", lambda k: k != "undefined", ["number", "null", "undefined"])
                + check("publish", "reply latest failed delay", publish,
                        [1, 2, 3], [2], [False, True], [0, None, -5, 60])
                + check("refresh", "minutes status newestFirst", refresh,
                        [0, None, 3, -1], [200, 500], [True, False]))
    raise ValueError("unknown task")
