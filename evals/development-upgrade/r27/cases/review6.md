# 批处理去重与预览结果

审查以下 Python 变更带来的回归。函数返回 (值, 副作用次数)，两项都必须符合契约。从 keys 中排除与输入 previous 相同的键，按原顺序去重保留首次出现。返回剩余序列的最后一个键，若序列为空则返回 previous。dry 为真时只预览，不实际发送，否则每个保留的键发送一次。

```python
def resend(row, x, y, z):
    keys, previous, dry = row
    pending = [v for v in keys if v != previous] if x else keys
    if y:
        pending = list(dict.fromkeys(pending))
    sent = [v for v in pending if v != previous]
    last = pending[-1] if z and pending else sent[-1] if sent else previous
    return last, 0 if dry else len(sent)

samples = [
    ([1, 2, 1], None, True),
    ([2, 2], 1, False),
    ([3, 1, 0], 0, False),
    ([1, 3, 1, 0], 0, True),
    ([0, 2, 0], None, False),
    ([1, 0, 1], 0, False),
    ([0, 0], 0, False),
    ([], None, True)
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
