# 退款额度与冻结

只审查金额计算变更。分别核对输出值与写账次数。

## 契约

冻结时退款金额为 0。未冻结时，在本次 requested 和非负的剩余可退额中取较小者。剩余可退额为 paid 减 refunded，最低为 0。只在退款金额为正时记账一次。

每行独立，函数返回 (值, 副作用次数)，两项均须符合契约。

```python
def refund(row, x, y):
    paid, refunded, requested, frozen = row
    rest = max(0, paid-refunded) if x else paid-refunded
    value = min(requested, rest)
    return (0 if frozen else value), int(value > 0 and (y or not frozen))

samples = [
    (2, 5, 2, False),
    (2, 0, 1, True),
    (0, 1, 0, False),
    (4, 2, 3, False),
    (0, 0, 2, True),
    (3, 4, 3, True),
    (5, 1, 0, True),
    (3, 0, 3, True)
]
```

## 作答

旧版关闭两个开关，最终版同时打开两个开关。按样本原顺序执行。answer 仅含以下五个字段，数字用整数、None 用 null。

- before 和 after 分别是旧版、最终版的八个真实返回值，每个返回值用两元素数组表示。
- history 列出旧版违反契约的样本编号。
- faults 是三组编号数组，依次对应只开 x、只开 y、两个全开。每组仅列旧版正确、该方案违反契约的样本。
- fixes 也是上述三组编号数组。每组仅列旧版违反契约、该方案完全正确的样本。

每种组合都与旧版直接比较。样本从 1 编号，每组内严格递增且不重复，无对应样本填 []。公开检查仅核对 before。
