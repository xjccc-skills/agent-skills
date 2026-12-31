# 志愿者班次的迟到回执

审查异步回执处理改动。pending 是等待回执的编号，None 表示没有待处理项，0 是有效编号。只在所属人匹配（owner 为真）、有待处理项、编号 ticket 匹配且 kind 为 1 或 2 时清空 pending。仅成功确认（1）通知一次，撤销（2）不通知。忽略其他事件。返回处理后的 pending 和通知次数。

## Python 3.12 实现与样本

```python
def notice(row, x, y):
    pending, ticket, kind, owner = row
    same = (pending or 0) == ticket if y else pending == ticket
    final = kind in (1, 2) if x else kind >= 1
    close = same and final and (owner or y and kind == 2)
    return None if close else pending, int(close and kind == 1)

samples = [(None, 0, 1, True), (0, 0, 2, False), (2, 2, 3, True), (1, 2, 1, True), (0, 0, 1, True), (None, 0, 3, True)]
```

仅判断列出的六个样本，按出现顺序从 1 编号，独立重置。x、y 均关闭为原版，均开启为候选版。
每次都要同时核对返回值与副作用，二者任一不符即视为违反规格。

answer 仅有四个数组。before 和 after 分别是原版和候选版六次实际返回的二元组。元组用 JSON 数组，None 用 null。
history 列出原版违反规格的所有样本编号。faults 依次包含三个编号数组，分别对应仅开 x、仅开 y、同时开启。
每个数组只列出原版符合规格、对应变更违反规格的样本。所有编号列表升序、不重复，无命中填空数组。公开检查只核对 before。
