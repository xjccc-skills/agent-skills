# 批量切片的末尾与试算

审查以下 Python 改动带来的回归。函数返回 (值, 副作用次数)，两项都必须符合契约。数量为满足 start <= i < stop 且 0 <= i < n 的整数个数。仅当数量大于零且不处于试算模式 dry 时写入一次。

```python
def scale(row, x, y, z):
    start, stop, n, dry = row
    first = max(0, start) if x else start
    last = min(n-1, stop) if y else stop
    amount = max(0, last - first)
    commit = int(amount > 0 and (not dry or z and first == 0))
    return amount, commit

samples = [
    (-1, 4, 3, False),
    (0, 2, 5, True),
    (0, 0, 1, False),
    (1, 6, 4, True),
    (2, 4, 4, False),
    (0, 3, 3, True)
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
