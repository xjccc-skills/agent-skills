# 墨色设置的意外落盘

只审查下列 Python 3.12 改动。每行输入 (旧值 old，新值 proposed，锁定标志 locked)。旧值为 None 表示键不存在。锁定或新旧相同则不能更改字典，也不计写入。其他情况保存新值并计一次写入，0 是合法值。观察值为最终颜色数值乘 100，加最终键数乘 10，再加 writes 计数。缺失颜色按 0 计算。代码中 setdefault 可能改变键数，只有显式的 writes 增加才算入计数。

```python
def ink(row, x, y, z):
    old, proposed, locked = row
    store = {1: old} if old is not None else {}
    before = store.setdefault(1, 0) if z else store.get(1)
    writes = 0
    if not locked and (not y or proposed != before):
        store[1] = (proposed or before) if x else proposed
        writes += 1
    return (store.get(1) or 0) * 100 + len(store) * 10 + writes

samples = [(None, 3, True), (5, 5, False), (7, 0, False), (None, 0, False), (0, 6, True), (4, 1, False)]
```

六个样本按列出顺序从 1 编号，每次从原始输入重新计算。x、y、z 是独立布尔开关。三个开关都关是原版，全部打开是候选版。变更编号等于打开的开关权重之和，x 为 1，y 为 2，z 为 4。原版可能已有错误。仅对这六项作判断。

answer 恰含下列五个数组。公开检查只核对 before。

- before 和 current 各填六个整数，分别为原版与候选版实际返回值。
- history 填原版违反规格的所有样本编号，升序、不重复。
- faults 按变更编号 1 到 7 的顺序填七个整数。对每个变更找出所有原版符合规格、该变更违反规格的样本。样本 1 到 6 分别记作 1、2、4、8、16、32，把命中的权重相加，无命中记 0。多开关按整个组合判断。
- witness 也按上述七个变更编号排列。每项填该变更首次命中新回归时的实际返回值，按样本编号找最早的一项。无命中填 null。
