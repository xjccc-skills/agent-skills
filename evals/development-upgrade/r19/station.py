"""Public examples for the charge scheduler and settlement CLI."""
from itertools import product

TS = ("target", "deficit", "duration", "fits")
PYTHON = ("usage", "energy", "parking", "balance")
OWNERS = {"A": TS, "B": PYTHON}
GOALS = {
    "target": "返回目标电量 Wh。request 缺失时充满，明确指定时限制在零到容量 capacity 之间。容量非负。",
    "deficit": "返回还需补充的 Wh，即目标减已有电量，至少为零。已有电量读数为负时按零。",
    "duration": "需求 Wh 非负，速率为每分钟 Wh，正整数。返回所需整分钟，不足一分钟向上取整。",
    "fits": "只有在线、所需分钟数为正且能在窗口内完成才返回真。时间刚好够也允许。",
    "usage": "表计非负。结束读数缺失或比开始读数小，计费量为零。否则返回结束减开始。",
    "energy": "非负计费量，普通时段每单位6分。高峰时前5单位每单位8分，仅超过5的部分每单位11分。返回总分。",
    "parking": "闲置分钟非负。免费分钟缺失默认5，显式为零或负值按零。超出免费分钟的部分每分钟2分。",
    "balance": "电费和停车费非负。非负抵扣只能抵电费，负抵扣按零。返回抵扣后电费加全额停车费。",
}


def cases(op, keys, calc, *axes):
    return [(op, dict(zip(keys.split(), args, strict=True)), calc(*args)) for args in product(*axes)]


def probes(task):
    if task == "A":
        def target(r, cap):
            return cap if r is None else min(cap, max(0, r))

        def deficit(goal, stored):
            return max(0, goal - max(0, stored))

        def duration(n, rate):
            return (n+rate-1)//rate

        def fits(m, w, offline):
            return not offline and 0 < m <= w

        def plan(r, cap, stored, rate, window, offline):
            g = target(r, cap)
            n = deficit(g, stored)
            m = duration(n, rate)
            return [g, n, m, fits(m, window, offline)]

        return (cases("target", "request capacity", target, [None, -1, 0, 4, 9], [6, 0])
                + cases("deficit", "goal stored", deficit, [5, 0], [-3, 0, 2, 5, 7])
                + cases("duration", "need rate", duration, [0, 1, 3, 4, 5], [3])
                + cases("fits", "minutes window offline", fits, [0, 2, 3, 5], [3], [False, True])
                + cases("plan", "request capacity stored rate window offline", plan,
                        [None, 0, 9], [7], [-2, 1, 8], [3], [2], [True, False]))
    if task == "B":
        def usage(start, end):
            return 0 if end is None else max(0, end-start)

        def energy(u, peak):
            return min(5, u)*8 + max(0, u-5)*11 if peak else u*6

        def parking(idle, grace):
            return max(0, idle-(5 if grace is None else max(0, grace)))*2

        def balance(charge, fee, credit):
            return max(0, charge-max(0, credit))+fee

        def receipt(start, end, peak, idle, grace, credit):
            u = usage(start, end)
            c = energy(u, peak)
            f = parking(idle, grace)
            return [u, c, f, balance(c, f, credit)]

        return (cases("usage", "start end", usage, [5, 0], [None, 0, 4, 5, 9])
                + cases("energy", "units peak", energy, [0, 1, 5, 6, 8], [True, False])
                + cases("parking", "idle grace", parking, [2, 7], [None, -1, 0, 3, 7])
                + cases("balance", "charge fee credit", balance, [6], [0, 3], [-1, 0, 4, 6, 10])
                + cases("receipt", "start end peak idle grace credit", receipt,
                        [4], [None, 10], [True, False], [7], [None, 0], [2, 90]))
    raise ValueError("unknown task")
