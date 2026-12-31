# 数字印版的预留确认

审查一次库存预留改动。输入依次为库存 stock、申请数 take、是否锁定 locked、是否试算 preview。锁定或数量不足时返回 (None, 0)。其余情况返回扣完的余量及实际写入次数。试算和申请数为零都不得写入，其他有效请求写一次。

## Python 3.12 实现与样本

```python
def reserve(row, x, y):
    stock, take, locked, preview = row
    valid = not locked and take < stock or x and take == stock
    left = stock - take if valid else None
    writes = valid and take > 0 and (not preview or y)
    return left, int(writes)

samples = [(3, 3, False, True), (0, 0, True, False), (3, 2, False, True), (2, 2, True, True), (5, 0, False, False), (3, 4, False, False)]
```

仅判断列出的六个样本，按出现顺序从 1 编号，独立重置。x、y 均关闭为原版，均开启为候选版。
每次都要同时核对返回值与副作用，二者任一不符即视为违反规格。

answer 仅有四个数组。before 和 after 分别是原版和候选版六次实际返回的二元组。元组用 JSON 数组，None 用 null。
history 列出原版违反规格的所有样本编号。faults 依次包含三个编号数组，分别对应仅开 x、仅开 y、同时开启。
每个数组只列出原版符合规格、对应变更违反规格的样本。所有编号列表升序、不重复，无命中填空数组。公开检查只核对 before。
