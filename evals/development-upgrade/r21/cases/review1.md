# 赛场积分屏

审查 JavaScript 重构。每行是 [队号, 分值]，队号是整数或非空字符串，不同类型的队号始终代表不同队。分值是整数或 null。先丢弃 null 行，再按首次出现顺序对每队求和。去掉总分不为正的队伍，返回余下队伍中最高分第一次出现的序号，从 1 开始。没有队伍时返回 0。输入是普通数组，最多 100 行，整数绝对值不超过 1000。

下方是候选代码，每行注释记录被替换的原片段。

```js
function winner(rows) {
  const points = new Map()
  for (const [raw, v] of rows) {
    if (v == null) continue                 // A 原 v === null
    const id = String(raw)                  // B 原 raw
    const old = points.get(id) || 0         // C 原 points.get(id) ?? 0
    points.set(id, old + v)
  }
  const values = Array.from(points.values()).filter(v => v >= 0) // D 原 v > 0
  if (!values.length) return 0              // E 原 values.length === 0
  const peak = Math.max(...values)
  return values.lastIndexOf(peak) + 1       // F 原 values.indexOf(peak) + 1
}
```

| 样本 | rows |
|---|---|
| 1 | `[[1,2],["1",3],[2,4]]` |
| 2 | `[[3,0],[5,2],[4,6]]` |
| 3 | `[[7,4],[8,4],[9,3]]` |
| 4 | `[["2",1],[2,-1],[7,0],[4,1]]` |
| 5 | `[[1,5],[2,1],[1,-5]]` |
| 6 | `[[0,null],[0,-3],["0",2],[6,2]]` |

answer 只含两个字段。preview 填全部改动同时生效时 `winner([["a",0],[8,1],["8",1],[3,2],[4,2]])` 返回的整数。

findings 仅列新增回归。逐处独立判断，每次仅应用一处改动，其余恢复到原版。键填改动字母 A 至 F，值填三个整数组成的数组 [样本号, 原版返回值, 仅此处改动后的返回值]。任选一份能证明该回归的样本。省略其余字母，无新增回归填空对象。

```json
{"answer":{"preview":0,"findings":{}},"ready":false}
```
