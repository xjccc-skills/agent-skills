# 切片分段与空区间的计数

审查以下 Python 变更带来的回归。函数返回 (值, 副作用次数)，两项都必须符合契约。左闭右开区间从 begin 到 end，若 end 不大于 begin 则为空。每段最多 unit 个整数位置（unit 为正整数），返回完整覆盖该区间所需的最少段数。若至少需要一段，或 count_empty 为真，则登记一次，否则不登记。

```python
def cuts(row, x, y, z):
    begin, end, unit, count_empty = row
    length = end - begin + int(x)
    groups = (length + unit - 1) // unit if y else length // unit
    if z:
        groups = max(groups, 0)
    return groups, int(groups > 0 or count_empty and groups == 0)

samples = [
    (1, 1, 3, True),
    (1, 4, 3, False),
    (5, 3, 4, True),
    (4, 2, 1, True),
    (1, 3, 3, True),
    (0, 5, 1, False),
    (0, 4, 4, True),
    (2, 2, 1, False)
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
