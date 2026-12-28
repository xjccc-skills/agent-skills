# 迟到事件与空增量

审查异步消费端的变更，定位仅在组合时出现的回归。

## 契约

仅接受 received 恰好等于 previous 加一的序号，接受时返回 received，否则返回 previous。仅接受且 delta 非零时触发一次更新，delta 可为负数。

每行独立，函数返回 (值, 副作用次数)，两项均须符合契约。

```python
def receive(row, x, y):
    previous, received, delta = row
    accept = received > previous if x else received == previous+1
    result = received if accept and (not x or not y or delta) else previous
    return result, int(accept and (delta != 0 if y else delta > 0))

samples = [
    (0, 1, 0),
    (2, 3, -1),
    (3, 5, 1),
    (2, 2, 3),
    (5, 3, 0),
    (0, 2, 0),
    (1, 2, 2),
    (0, 1, -3)
]
```

## 作答

旧版关闭两个开关，最终版同时打开两个开关。按样本原顺序执行。answer 仅含以下五个字段，数字用整数、None 用 null。

- before 和 after 分别是旧版、最终版的八个真实返回值，每个返回值用两元素数组表示。
- history 列出旧版违反契约的样本编号。
- faults 是三组编号数组，依次对应只开 x、只开 y、两个全开。每组仅列旧版正确、该方案违反契约的样本。
- fixes 也是上述三组编号数组。每组仅列旧版违反契约、该方案完全正确的样本。

每种组合都与旧版直接比较。样本从 1 编号，每组内严格递增且不重复，无对应样本填 []。公开检查仅核对 before。
