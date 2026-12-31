# 夜班运价结算

审查 Python 3 结算函数。rows 为普通二元组列表，每项为 (基础费, 调整额)。基础费为 None 的整行忽略，其他基础费是非负整数，调整额是有符号整数。先合计基础费，若 cap 为非负整数则以它为上限，为 None 则无上限。随后加入所有有效行的调整额。所得净额每 10 元折算一单位，向下取整，最终限制在 -20 到 20 之间。最多 100 行，输入整数绝对值均不超过 1000。

候选代码中注释给出对应位置的原片段。

```python
def bill(rows, cap):
    selected = (p for p in rows if p[0] is not None)  # A 原 tuple(p for p in rows if p[0] is not None)
    base = sum(r[0] for r in selected)                # B 原 sum([r[0] for r in selected])
    delta = sum(r[1] for r in selected if r[1])       # C 原 sum(r[1] for r in selected)
    if cap:                                          # D 原 if cap is not None:
        base = min(base, cap)
    raw = base + delta
    units = int(raw / 10)                            # E 原 raw // 10
    return max(-20, min(units, 20))                  # F 原 min(20, max(-20, units))
```

| 样本 | rows | cap |
|---|---|---|
| 1 | `[(18,0),(5,-1)]` | 0 |
| 2 | `[(10,-20),(None,200),(9,0)]` | None |
| 3 | `[(220,20)]` | 210 |
| 4 | `[(16,4),(9,7)]` | 10 |
| 5 | `[(0,-40),(None,5)]` | 0 |
| 6 | `[(19,11),(41,0)]` | 0 |

answer 只含两个字段。preview 填全部改动同时生效时 `bill([(22,-8),(None,10),(9,4)], 0)` 返回的整数。

findings 仅列新增回归。逐处独立判断，每次仅应用一处改动，其余恢复到原版。键填改动字母 A 至 F，值填三个整数组成的数组 [样本号, 原版返回值, 仅此处改动后的返回值]。任选一份能证明该回归的样本。省略其余字母，无新增回归填空对象。

```json
{"answer":{"preview":0,"findings":{}},"ready":false}
```
