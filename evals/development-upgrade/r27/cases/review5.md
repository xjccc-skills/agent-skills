# 传感器读数的顺序与通知

审查以下 Python 变更带来的回归。函数返回 (值, 副作用次数)，两项都必须符合契约。返回 values 中按原顺序第一个不低于 cutoff 的值，无可选项则返回 None。选中任意值（包括 0 和负数）且 muted 为假才通知一次。

```python
def ingest(row, x, y, z):
    values, cutoff, muted = row
    above = [v for v in values if (v >= cutoff if x else v > cutoff)]
    if y:
        above.sort(reverse=True)
    chosen = above[0] if above else None
    active = bool(chosen) if z else chosen is not None
    return chosen, int(active and not muted)

samples = [
    ([0, 1], 0, False),
    ([0, 0], -1, False),
    ([2, 3, 0], 1, False),
    ([1], 1, True),
    ([0, -1], -1, True),
    ([-1, 0], -2, False),
    ([0, 1], 2, False),
    ([0, 0], -2, True)
]
```

开关 x、y、z 的权重分别为 1、2、4。开为 True，关为 False。方案编号是开启权重之和，0 为旧版，7 为最终版。每个方案独立运行每一个原始样本。

answer 仅含以下五个数组。None 填 null，次数用整数，布尔值不能代替整数。

- before 和 after 按样本顺序分别列出旧版和最终版的八个实际返回值，每项为两元素数组。
- history 列出旧版违反契约的样本编号。
- faults 按方案 1 至 7 各列一个数组。只计旧版符合契约、该方案违反契约的样本。每个联合方案都直接与旧版比较，旧版已错的样本不计入任何 faults。
- witnesses 同样按方案 1 至 7 各列一项。若对应 faults 为空则填 null，否则针对其中编号最小的样本填写 [[契约值, 契约次数], [方案实际值, 方案实际次数]]。

样本从 1 开始编号。history 和各方案的样本编号均需严格升序、不重复，无错填 []。

## 公开检查

核对 before 的全部八项记录。
