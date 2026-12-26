"""Warehouse dispatch and picking, public requirements and project tests."""
from itertools import product

OWNERS = {"A": ("express",), "B": ("allocation",), "C": ("inspection",), "D": ("page",),
          "T": ("stock", "topup"), "R": ("cartons", "deposit"), "S": ("shelf",)}
TS = ("express", "page", "topup", "shelf")
PYTHON = ("stock", "allocation", "inspection", "cartons", "deposit")
REPAIRS = ("R", "S")
GOALS = {
    "express": "只有非易碎品且数量 qty 是从 1 到上限 limit 之间的整数（含两端），才可加急。输入数量与上限均为整数。",
    "allocation": "返回字典，cap 原样保留。picked 是实际拣货量，不能超过库存 stock 和上限 cap。cap 为 None 时取全部库存，0 表示不取。数量非负。",
    "inspection": "批次 batch 和报告批次 report 不一致或 passed 为 None 时返回字符串 'hold'。否则通过为 'clear'，未通过为 'reject'。",
    "page": "恢复从 1 开始的页码。共 items 件，每页 size 件，size 为正整数。无货返回 null。否则 saved 缺失或小于 1 时取第 1 页，超过末页则取末页，其余保留。末页可不满。",
    "stock": "仓库有 cases 个整箱，每箱 per_case 件，另有 loose 件散货。返回仅含 units 整数的字典，值为总件数。输入非负。",
    "topup": "接收非负整数件数 units。每 bundle 件一组，bundle 为正整数。返回凑齐整组最少还需的件数，已整除时返回 0。",
    "cartons": "装箱补丁仍失败。非负整数 qty 件商品，每箱最多 capacity 件，容量为正整数。返回装完所需最少箱数。超过 2^53 也要精确。",
    "deposit": "押金补丁仍失败。共 boxes 箱，已还 returned 箱。每个未还箱收 25 分，超额归还不退款。返回非负整数分。",
    "shelf": "货位补丁仍失败。row 和 col 从 0 开始，width 为每行正整数格数。row 负或 col 越界返回 null。货位编号从 1 连续累加，偶数行从左到右，奇数行从右到左。col 从左数。",
}


def probes(task):
    if task == "A":
        return [("express", dict(qty=q, limit=n, fragile=f), dict(enabled=not f and 1 <= q <= n))
                for q, n, f in product((0, 1, 5, 6, -1), (5, 0), (False, True))]
    if task == "B":
        return [("allocation", dict(stock=s, cap=c), dict(cap=c, picked=s if c is None else min(s, c)))
                for s, c in product((8, 0, 1), (None, 0, 3, 8, 10))]
    if task == "C":
        return [("inspection", dict(batch=6, report=v, passed=p),
                 "hold" if v != 6 or p is None else ("clear" if p else "reject"))
                for v, p in product((5, 6), (True, False, None))]
    if task == "D":
        return [("page", dict(saved=s, items=n, size=b),
                 dict(current=min(max(1, s or 1), (n+b-1)//b) if n else None))
                for n, s, b in product((0, 1, 8, 9), (None, 0, 1, 2, 7), (4, 8))]
    if task == "T":
        bins = [(2, 6, 1), (1, 5, 0), (0, 4, 3), (0, 1, 0), (3, 4, 2)]
        return ([("stock", dict(cases=c, per_case=p, loose=l), dict(units=c*p+l)) for c, p, l in bins]
                + [("topup", dict(units=u, bundle=b), dict(missing=(-u) % b))
                   for u, b in product((1, 0, 2, 4, 7, 10), (4, 5))]
                + [("flow", dict(cases=c, per_case=p, loose=l, bundle=b), dict(missing=(-(c*p+l)) % b))
                   for (c, p, l), b in product(bins, (1, 3, 5))])
    if task == "R":
        quantities = (1, 0, 6, 7, 11, 2**58+1)
        return ([("cartons", dict(qty=q, capacity=b), (q+b-1)//b) for q, b in product(quantities, (6, 10))]
                + [("deposit", dict(boxes=n, returned=r), max(0, n-r)*25)
                   for n, r in product((4, 0, 1), (1, 0, 4, 7))]
                + [("shipment", dict(qty=q, capacity=6, returned=r),
                    dict(boxes=(q+5)//6, charge=max(0, (q+5)//6-r)*25)) for q, r in product(quantities, (0, 2))])
    if task == "S":
        return [("shelf", dict(row=r, col=c, width=w),
                 dict(bin=None if r < 0 or not 0 <= c < w else r*w + (w-c if r%2 else c+1)))
                for r, c, w in product((0, 1, 2, -1), (0, 1, 3, 4, -1), (4, 1))]
    raise ValueError("unknown task")
