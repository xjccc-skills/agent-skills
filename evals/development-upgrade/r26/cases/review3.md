# 断线后到达的异步回执

审查以下 Python 改动带来的回归。函数返回 (值, 副作用次数)，两项都必须符合契约。异步回执标识 incoming 必须完整匹配当前绑定的 bound，且通过校验 valid、通道未关闭 closed 才投递。投递时返回原标识并写入一次，标识 0 有效。其余返回 (None, 0)。

```python
def relay(row, x, y, z):
    incoming, bound, valid, closed = row
    matches = incoming == bound if not x else incoming % 256 == bound % 256
    deliver = matches and (valid or y) and (not closed or z)
    return (incoming if deliver else None), int(deliver and incoming != 0)

samples = [
    (0, 0, True, False),
    (257, 1, True, False),
    (1, 1, False, False),
    (2, 2, True, True),
    (258, 2, False, True),
    (3, 4, True, False)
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
