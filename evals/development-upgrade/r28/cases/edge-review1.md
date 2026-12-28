# 断点令牌与空页

只审查分页变更的回归。旧草案允许空页推进，新契约优先。

## 契约

仅当 items 非空时取末项作为游标，空页沿用 last，0 也是有效游标。若游标发生变化且 durable 为真，持久化一次。

每行独立，函数返回 (值, 副作用次数)，两项均须符合契约。

```python
def cursor(row, x, y):
    items, last, durable = row
    next_id = items[-1] if items else (None if x else last)
    selected = next_id if y else next_id or last
    return selected, int(durable and selected != last)

samples = [
    ([0], 2, True),
    ([], 3, True),
    ([4, 0], 0, True),
    ([], 0, False),
    ([1, 2], 2, True),
    ([1], None, True),
    ([0], None, False),
    ([], None, True)
]
```

## 作答

旧版关闭两个开关，最终版同时打开两个开关。按样本原顺序执行。answer 仅含以下五个字段，数字用整数、None 用 null。

- before 和 after 分别是旧版、最终版的八个真实返回值，每个返回值用两元素数组表示。
- history 列出旧版违反契约的样本编号。
- faults 是三组编号数组，依次对应只开 x、只开 y、两个全开。每组仅列旧版正确、该方案违反契约的样本。
- fixes 也是上述三组编号数组。每组仅列旧版违反契约、该方案完全正确的样本。

每种组合都与旧版直接比较。样本从 1 编号，每组内严格递增且不重复，无对应样本填 []。公开检查仅核对 before。
