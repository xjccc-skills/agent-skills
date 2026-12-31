# 目录索引的覆盖与写入次数

审查以下 Python 变更带来的回归。函数返回 (值, 副作用次数)，两项都必须符合契约。仅在 primary 为 None 时改用 fallback，两者皆空则返回 None 且不写入。否则返回所选编号除以 100 的余数。仅当 write 为真，且 previous 为 None 或 previous 除以 100 的余数不同于返回值，才写入一次。write 为假绝不写入。0 是有效编号。

```python
def indexer(row, x, y, z):
    primary, fallback, previous, write = row
    key = primary or fallback if x else primary if primary is not None else fallback
    code = key if y or key is None else key % 100
    changed = code != (previous % 100 if z and previous is not None else previous)
    return code, int(write and changed and code is not None)

samples = [
    (0, 100, 0, True),
    (0, 2, 100, True),
    (101, 2, 1, True),
    (None, None, 0, True),
    (0, None, None, True),
    (102, 0, 102, False),
    (3, None, 103, True),
    (0, 0, 0, True)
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
