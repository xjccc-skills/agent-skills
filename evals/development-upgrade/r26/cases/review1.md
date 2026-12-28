# 通讯录别名与私有记录

审查以下 Python 改动带来的回归。函数返回 (值, 副作用次数)，两项都必须符合契约。主编号 main 和备用编号 alt 都可为空，0 是有效编号。仅在主编号为 None 时改用备用编号。私有记录 private 一律返回 (None, 0)。其余返回所选编号，且仅当选出的编号非空且已订阅 subscribed 时通知一次。

```python
def address(row, x, y, z):
    main, alt, private, subscribed = row
    value = main if main or x and main == 0 else alt
    forwarded = value if not private or y else None
    notice = int(subscribed and value is not None and (not private or z and x))
    return forwarded, notice

samples = [
    (0, 3, False, True),
    (0, None, True, True),
    (9, None, True, True),
    (None, None, True, True),
    (3, 0, True, False),
    (None, 0, False, True)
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
