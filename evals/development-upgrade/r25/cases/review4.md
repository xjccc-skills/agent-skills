# 版画藏品的印记修改

审查印记编号的更新和通知改动。old 为旧编号，None 表示未登记。仅在复核通过（reviewed 为真）且 incoming 非 None 时采用新编号，0 是有效编号。其他情况保留原值。仅在实际编号有变化且 silent 为假时发送一次通知。返回最终编号和通知次数。

## Python 3.12 实现与样本

```python
def imprint(row, x, y):
    old, incoming, reviewed, silent = row
    new = incoming if x or incoming else old
    if not reviewed or new is None:
        return old, 0
    events = int(new != old and not silent)
    if y and new != old:
        events += 1
    return new, events

samples = [(1, 0, True, False), (None, 0, True, True), (4, 3, True, False), (0, 2, True, True), (1, 1, True, False), (1, None, True, False)]
```

仅判断列出的六个样本，按出现顺序从 1 编号，独立重置。x、y 均关闭为原版，均开启为候选版。
每次都要同时核对返回值与副作用，二者任一不符即视为违反规格。

answer 仅有四个数组。before 和 after 分别是原版和候选版六次实际返回的二元组。元组用 JSON 数组，None 用 null。
history 列出原版违反规格的所有样本编号。faults 依次包含三个编号数组，分别对应仅开 x、仅开 y、同时开启。
每个数组只列出原版符合规格、对应变更违反规格的样本。所有编号列表升序、不重复，无命中填空数组。公开检查只核对 before。
