# 优惠券适用范围与实扣记录

审查以下 Python 变更带来的回归。函数返回 (值, 副作用次数)，两项都必须符合契约。仅当 enabled 为真且原价 total 不低于 floor 时可用券。用券时扣去 coupon，最低减到 0。返回最终价格，仅当实付低于原价时登记一次。

```python
def credit(row, x, y, z):
    total, coupon, floor, enabled = row
    amount = min(coupon, total) if x else coupon
    price = max(0, total - amount)
    use = enabled and (price >= floor if y else total >= floor)
    return price if use else total, int(use and (amount > 0 if z else coupon > 0))

samples = [
    (0, 2, 0, True),
    (4, 5, 3, True),
    (3, 0, 3, True),
    (1, 3, 0, True),
    (9, 6, 3, True),
    (3, 1, 3, True),
    (0, 1, 0, False),
    (9, 5, 3, False)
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
