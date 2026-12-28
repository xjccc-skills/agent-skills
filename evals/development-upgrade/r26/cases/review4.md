# 预览列表的排序与计权

审查以下 Python 改动带来的回归。函数返回 (值, 副作用次数)，两项都必须符合契约。从 items 中仅移除 None。取前 cut 个，再按 reverse 决定是否反转这段结果。返回各项乘以最终位置（从 1 开始）的和，空段为 0。仅当所取段非空且非预览 preview 时写入一次。

```python
def weight(row, x, y, z):
    items, cut, reverse, preview = row
    group = [v for v in items if v is not None and (x or v)]
    if y and reverse:
        group.reverse()
    group = group[:cut]
    if not y and reverse:
        group.reverse()
    return sum((i+1)*v for i, v in enumerate(group)), int(bool(group) and (not preview or z))

samples = [
    ([0, 2], 1, False, False),
    ([1, 2, 3], 2, True, False),
    ([None, 2], 2, False, True),
    ([1, 0, 1], 1, False, True),
    ([2, 2], 1, True, False),
    ([3, 3, 0], 2, True, False)
]
```

开关 x、y、z 的权重分别为 1、2、4，启用时为 True，未启用为 False。组号是启用权重之和，0 为旧版，7 为最终版。各次调用相互独立，每组均从给出的原始样本开始。

answer 仅含四个数组，None 填 null，副作用次数用整数，布尔值不能代替整数。

- before 和 after 分别按样本顺序列出旧版与最终版的六个实际返回值，每项为两元素数组。
- history 列出旧版违反契约的样本编号。
- faults 按组号 1 至 7 各列一个数组。逐组列出旧版符合契约、该组违反契约的样本编号。联合改动也直接与旧版比较。旧版已错的样本一律不计入 faults。

样本从 1 开始编号。每组编号严格升序、不重复，无错填 []。

## 公开检查

核对 before 的全部六项记录。
