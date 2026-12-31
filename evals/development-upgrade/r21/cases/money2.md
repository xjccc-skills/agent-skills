# 轮转的创作分成

修复以下四个文件中各自的返回表达式，保留调用方和函数签名。

```python
# commission.py
def pool(gross, bps, fee):
    return gross * (10000 - bps) // 10000 - fee

# split.py
def cut(amount, size, start, index):
    return amount // size + (index < amount % size)

# queue.py
def rotate(size, start, amount):
    return (start + 1) % size

# collection.py
def recover(part, debt, protected):
    return min(part, debt) - protected
```

按批次向同一创作组分配收入。每个批次记录下一次分配的起点、一名指定创作者的剩余欠款和本次实发。金额单位为分，可能超过 2 的 53 次方。

- pool 从非负毛收入 gross 扣除两项费用，结果最低为 0。先按毛收入的万分之 bps 收取平台费，不足一分的部分向上进到整分。bps 在 0 到 10000 之间。另扣固定费 fee，缺失 None 或负数均按 0 处理。
- cut 给 size 名创作者平分非负净收入 amount，返回编号 index 的份额。编号从 0 到 size−1。剩余的零头从编号 start 开始按编号递增、到尾后绕回，每人多一分直到分完。旧起点可能越界，正反方向都按环形编号解释。空组 size 为 0，此时 index 占位为 0，份额也为 0。
- rotate 返回下批分配的起点，轮过多少个零头就移动多少位，始终返回有效编号。空组返回 0。
- recover 返回从本次份额 part 中扣回的欠款。先给创作者保留 protected 分，再将剩余份额尽量用于偿还 debt。负保留额按 0 处理，欠款已清或超还时本次扣款为 0，不抹掉历史超还记录。

```python
# service.py
def royalties(group, *batches):
    size, start, index, debt = group
    trace = []
    for gross, bps, fee, protected in batches:
        amount = pool(gross, bps, fee)
        part = cut(amount, size, start, index)
        start = rotate(size, start, amount)
        withheld = recover(part, debt, protected)
        debt -= withheld
        trace.append((start, debt, part - withheld))
    return tuple(trace)
```

## 公开样例

```text
pool(101, 100, 4) -> 95
pool(3, 0, 4) -> 0
cut(8, 3, 2, 0) -> 3
cut(8, 3, 2, 1) -> 2
rotate(3, 2, 8) -> 1
rotate(4, 2, 4) -> 2
recover(7, 8, 2) -> 5
recover(3, 1, 0) -> 1
royalties((3, 2, 0, 2), (8, 0, 0, 1), (4, 0, 0, 0)) -> ((1, 0, 1), (2, 0, 1))
```

每个字段填一条 Python 3.12 表达式字符串，每条一行，限 500 个 ASCII 字符、120 个 AST 节点。只允许本函数的形参、整数、True、False、None、括号、`+ - * // %`、比较（含 `is None`、`is not None`）、`and or not`、条件表达式和至少两个位置参数的 min、max。省略 return，不写注释。除明确标出的布尔值和 None，输入和正确返回均为 64 位范围内的整数，类型必须一致。

```json
{"answer":{"pool":"","cut":"","rotate":"","recover":""},"ready":false}
```
