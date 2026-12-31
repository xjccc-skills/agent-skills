# 路径摘要的排序权重

只审查下列 Python 3.12 改动。每行输入 (路径 text，最多保留段数 size)。按 / 分段，每段先去两端空白，丢弃空段，保留前 size 个非空段。数字 0 组成的字符串是普通段。返回保留各段的序号乘以字符数再求和，序号从 1 开始。

```python
def letters(row, x, y, z):
    text, size = row
    parts = text.split("/")
    if z:
        parts = [p for p in parts if p.strip()]
    parts = [p.strip() for p in parts if p]
    if y:
        parts = [p for p in parts if p != "0"]
    if x:
        parts = parts[-size:]
    return sum(i * len(p) for i, p in enumerate(parts[:size], 1))

samples = [('aa//b', 3), (' /xx/0', 2), ('ab/0/cd', 2), ('x/y/zzz', 2), ('0/  /abc', 3), ('a/ /bb/c', 2)]
```

六个样本按列出顺序从 1 编号，每次从原始输入重新计算。x、y、z 是独立布尔开关。三个开关都关是原版，全部打开是候选版。变更编号等于打开的开关权重之和，x 为 1，y 为 2，z 为 4。原版可能已有错误。仅对这六项作判断。

answer 恰含下列五个数组。公开检查只核对 before。

- before 和 current 各填六个整数，分别为原版与候选版实际返回值。
- history 填原版违反规格的所有样本编号，升序、不重复。
- faults 按变更编号 1 到 7 的顺序填七个整数。对每个变更找出所有原版符合规格、该变更违反规格的样本。样本 1 到 6 分别记作 1、2、4、8、16、32，把命中的权重相加，无命中记 0。多开关按整个组合判断。
- witness 也按上述七个变更编号排列。每项填该变更首次命中新回归时的实际返回值，按样本编号找最早的一项。无命中填 null。
