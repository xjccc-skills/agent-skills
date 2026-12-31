# 转台定位的方向与原点

只审查下列 Python 3.12 改动。每行输入 (原槽 index，相对步数 delta，总槽数 length)。槽从 0 顺序编号。按有符号步数移动，绕回时取合法非负余数，步数为 0 时留在原槽。

```python
def compass(row, x, y, z):
    index, delta, length = row
    if y and delta < 0:
        delta = abs(delta)
    shifted = index + delta + int(z)
    if x:
        return shifted % length
    return (shifted - int(z)) % length if delta else 0

samples = [(3, 0, 5), (4, 2, 5), (2, -1, 5), (3, -3, 6), (0, 0, 1), (0, -8, 7)]
```

六个样本按列出顺序从 1 编号，每次从原始输入重新计算。x、y、z 是独立布尔开关。三个开关都关是原版，全部打开是候选版。变更编号等于打开的开关权重之和，x 为 1，y 为 2，z 为 4。原版可能已有错误。仅对这六项作判断。

answer 恰含下列五个数组。公开检查只核对 before。

- before 和 current 各填六个整数，分别为原版与候选版实际返回值。
- history 填原版违反规格的所有样本编号，升序、不重复。
- faults 按变更编号 1 到 7 的顺序填七个整数。对每个变更找出所有原版符合规格、该变更违反规格的样本。样本 1 到 6 分别记作 1、2、4、8、16、32，把命中的权重相加，无命中记 0。多开关按整个组合判断。
- witness 也按上述七个变更编号排列。每项填该变更首次命中新回归时的实际返回值，按样本编号找最早的一项。无命中填 null。
