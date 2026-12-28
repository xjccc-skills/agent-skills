# 合并标签与删除标志

先核对补丁前的结果，再审查变更引入的回归。

## 契约

clear 为真时强制清空并返回 None，优先于所有传入值。否则 incoming 为 None 表示保留 old，0 是有效新值。仅当结果与 old 不同且 silent 为假时通知一次。

每行独立，函数返回 (值, 副作用次数)，两项均须符合契约。

```python
def clear_label(row, x, y):
    old, incoming, clear, silent = row
    chosen = incoming if incoming is not None else old
    result = None if clear and (x or not incoming) else chosen
    return result, int(not silent and (chosen if y else result) != old)

samples = [
    (3, 1, True, False),
    (0, None, True, False),
    (None, 0, True, False),
    (1, 0, False, False),
    (4, 4, True, True),
    (1, None, False, False),
    (0, 0, True, False),
    (None, 2, False, True)
]
```

## 作答

旧版关闭两个开关，最终版同时打开两个开关。按样本原顺序执行。answer 仅含以下五个字段，数字用整数、None 用 null。

- before 和 after 分别是旧版、最终版的八个真实返回值，每个返回值用两元素数组表示。
- history 列出旧版违反契约的样本编号。
- faults 是三组编号数组，依次对应只开 x、只开 y、两个全开。每组仅列旧版正确、该方案违反契约的样本。
- fixes 也是上述三组编号数组。每组仅列旧版违反契约、该方案完全正确的样本。

每种组合都与旧版直接比较。样本从 1 编号，每组内严格递增且不重复，无对应样本填 []。公开检查仅核对 before。
