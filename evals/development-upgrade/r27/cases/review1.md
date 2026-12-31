# 候选名单的筛选与截取

审查以下 Python 变更带来的回归。函数返回 (值, 副作用次数)，两项都必须符合契约。按原顺序略过 None，去重保留每个值的首次出现，再取前 count 个候选。返回候选之和。publish 为真时每个选中项产生一次通知，其他时候不通知。0 有效。

```python
def shortlist(row, x, y, z):
    values, count, publish = row
    if x:
        values = [v for v in values if v is not None]
    if y:
        values = list(dict.fromkeys(values))
    selected = [v for v in values[:count] if v is not None]
    if z:
        selected = list(dict.fromkeys(selected))
    return sum(selected), len(selected) if publish else 0

samples = [
    ([None, 3, 2], 2, True),
    ([1, 1, 2], 2, True),
    ([0, None, 0, 2], 2, False),
    ([None, 0, 0], 2, True),
    ([1, 1, 0], 2, False),
    ([1, None, 1], 2, True),
    ([1, 2, 2, None], 2, True),
    ([0, 0, None], 2, False)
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
