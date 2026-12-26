"""Only specifications and public tests for the digital library."""
from itertools import product

OWNERS = {"A": ("startPage", "endPage"), "B": ("credit", "reward"), "C": ("snapshot", "allow"),
          "R": ("overdue", "charge"), "S": ("left", "progress"), "T": ("locate", "display")}
TS = ("startPage", "endPage", "allow", "left", "progress", "display")
PYTHON = ("credit", "reward", "snapshot", "overdue", "charge", "locate")
REPAIRS = ("R", "S", "T")
CROSS = ("C", "T")
GOALS = {
    "startPage": "阅读起页。书共 pages 页，至少一页。saved 缺失或小于 1 返回 1，超过页数返回末页，其余原样保留。",
    "endPage": "从 first 页开始连续显示 width 页（包含 first），不得超过总页数 pages，返回最后一页页码。三个参数均为正整数，first 不超过 pages。",
    "credit": "阅读总时长 minutes 减空闲时长 idle，最低为 0。返回有效分钟整数，空闲可超过总时长。",
    "reward": "每满 10 个有效分钟得 1 分，不足部分不计，bonus 为真时所得积分翻倍。active 为非负整数，返回整数。",
    "snapshot": "仅当在线、observed 不缺失且与 expected 版本相等，记录才有效。返回只有 current 布尔字段的字典，版本 0 有效。",
    "allow": "接收记录是否有效的布尔字段 current。仅在记录有效、库存 copies 大于零且读者未被 blocked 时允许借阅，返回布尔值。",
    "overdue": "还书补丁仍失败。实际归还日 actual 减到期日 due 再减宽限天数 grace，结果最低为 0。提前归还合法，返回整数逾期天数。",
    "charge": "还书补丁仍失败。waived 为真免收，否则每个逾期日 20 分，收费最多 100 分。days 为非负整数，返回整数分。",
    "left": "听书补丁仍失败。返回剩余秒数。总时长 total 和已播 played 均为非负整数。已播可超过总长，此时剩余为 0。",
    "progress": "听书补丁仍失败。total 和 played 均为非负整数秒。总长为零返回 null，否则返回已播百分比，向下取整，最多 100。允许超播。",
    "locate": "章节补丁仍失败。页码 page 从 1 开始，每章 span 页，均为正整数。返回仅有 index 的字典，值为从 0 开始的所在章节整数下标。",
    "display": "章节补丁仍失败。接收零基下标 index，共 count 章。下标越界时返回 null，合法时返回从 1 开始的章节号。count 可为 0。",
}


def probes(task):
    if task == "A":
        return ([("startPage", dict(saved=s, pages=n), min(n, max(1, s or 1)))
                 for s, n in product((None, -1, 0, 1, 6, 11), (1, 8))]
                + [("endPage", dict(first=f, pages=8, width=w), min(8, f+w-1))
                   for f, w in product((1, 6, 8), (1, 3, 10))]
                + [("window", dict(saved=s, pages=8, width=w), dict(first=f, last=min(8, f+w-1)))
                   for s, f in ((None, 1), (0, 1), (3, 3), (9, 8)) for w in (1, 3, 10)])
    if task == "B":
        times = [(5, 8), (10, 0), (22, 2), (47, 8), (0, 0)]
        return ([("credit", dict(minutes=m, idle=i), max(m-i, 0)) for m, i in times]
                + [("reward", dict(active=a, bonus=b), a//10*(1+b))
                   for a, b in product((10, 9, 0, 19, 20), (True, False))]
                + [("reading", dict(minutes=m, idle=i, bonus=b),
                    dict(active=max(0, m-i), points=max(0, m-i)//10*(1+b)))
                   for (m, i), b in product(times, (False, True))])
    if task == "C":
        states = list(product((0, 3), (None, 0, 3), (True, False)))
        return ([("snapshot", dict(expected=a, observed=b, online=o), dict(current=o and a == b))
                 for a, b, o in states]
                + [("allow", dict(current=v, copies=n, blocked=x), dict(borrow=v and n > 0 and not x))
                   for v, n, x in product((True, False), (1, 0), (True, False))]
                + [("borrow", dict(expected=a, observed=b, online=o, copies=n, blocked=x),
                    dict(borrow=o and a == b and n > 0 and not x))
                   for a, b, o in states for n, x in ((2, False), (1, True), (0, False))])
    if task == "R":
        returns = [(12, a, g) for a, g in product((9, 12, 13, 17, 21), (0, 2))]
        return ([("overdue", dict(due=d, actual=a, grace=g), max(0, a-d-g)) for d, a, g in returns]
                + [("charge", dict(days=t, waived=w), 0 if w else min(t*20, 100))
                   for t, w in product((1, 0, 4, 5, 6), (True, False))]
                + [("returnBook", dict(due=d, actual=a, grace=g, waived=w),
                    dict(days=t, cost=0 if w else min(t*20, 100)))
                   for d, a, g in returns for t in [max(0, a-d-g)] for w in (True, False)])
    if task == "S":
        pairs = list(product((0, 6, 100), (0, 1, 5, 6, 8, 101)))
        return [(op, dict(total=t, played=p), {"left": left, "progress": pct, "player":
                 dict(remaining=left, percent=pct)}[op]) for op in ("left", "progress", "player")
                for t, p in pairs for left, pct in [(max(0, t-p), min(100, 100*p//t) if t else None)]]
    if task == "T":
        pages = [(p, s) for p, s in product((4, 1, 5, 8, 9), (4, 1))]
        return ([("locate", dict(page=p, span=s), dict(index=(p-1)//s)) for p, s in pages]
                + [("display", dict(index=i, count=c), dict(chapter=i+1 if 0 <= i < c else None))
                   for i, c in product((-1, 0, 1, 4), (0, 4))]
                + [("chapter", dict(page=p, span=s, count=c), dict(chapter=i+1 if i < c else None))
                   for p, s in pages for i in [(p-1)//s] for c in (0, 2, 10)])
    raise ValueError("unknown task")
