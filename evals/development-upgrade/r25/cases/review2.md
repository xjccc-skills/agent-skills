# 配色表的缓存命中统计

审查缓存改动。旧色号 old 为 None 或存放天数 age 超过 3 就直接返回新色号 fresh，命中计数不变。其余情况使用旧色号，0 也是有效色号。命中且不在试览模式 preview 时，必须增加一次命中计数。返回色号和计数增量，即使新旧色号相同也按实际命中路径计数。

## Python 3.12 实现与样本

```python
def cached(row, x, y):
    old, fresh, age, preview = row
    present = old is not None if x else bool(old)
    use = present and age < (3 if y else 4)
    touch = use and (not preview or x and y)
    return old if use else fresh, int(touch)

samples = [(0, 8, 1, False), (5, 5, 3, False), (1, 9, 2, True), (None, 0, 2, False), (2, 8, 3, True), (0, 0, 3, True)]
```

仅判断列出的六个样本，按出现顺序从 1 编号，独立重置。x、y 均关闭为原版，均开启为候选版。
每次都要同时核对返回值与副作用，二者任一不符即视为违反规格。

answer 仅有四个数组。before 和 after 分别是原版和候选版六次实际返回的二元组。元组用 JSON 数组，None 用 null。
history 列出原版违反规格的所有样本编号。faults 依次包含三个编号数组，分别对应仅开 x、仅开 y、同时开启。
每个数组只列出原版符合规格、对应变更违反规格的样本。所有编号列表升序、不重复，无命中填空数组。公开检查只核对 before。
