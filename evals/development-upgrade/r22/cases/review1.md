# 排练室预约增减

审查 JavaScript 重构。排练室编号从 0 到 slots − 1，各室预约数初始为零。按到达顺序处理 [编号, 增量]。越界编号或 null 增量忽略。增量可正可负，每次更新后该室至少为零。返回所有室的总数，无事件应返回 0。调用方只观察返回值。

下列是候选代码，A 到 F 的注释分别给出该行的原版写法。语义只需在表中六个样本上判定。

```js
function booked(slots, edits) {
  if (!edits.length) return -1                   // A 原 if (edits.length === 0) return -1
  const counts = new Map(Array.from({length: slots}, (_, i) => [i, 0]))
  for (const [i, delta] of edits) {
    if (i < 0 || i > slots) continue            // B 原 if (i < 0 || i >= slots) continue
    if (!delta) continue                        // C 原 if (delta === null) continue
    let n = counts.get(i)
    if (n === undefined) n = 0                  // D 原 if (!counts.has(i)) continue
    counts.set(i, Math.max(0, n) + delta)       // E 原 counts.set(i, Math.max(0, n + delta))
  }
  return [...counts.values()].filter(x => x > 0).reduce((a,b) => a+b, 0)  // F 原 return [...counts.values()].reduce((a,b) => a+b, 0)
}
```

| 样本 | slots | edits |
|---|---|---|
| 1 | 2 | `[]` |
| 2 | 0 | `[[0,4],[-1,7]]` |
| 3 | 2 | `[[2,5],[1,4],[1,-7],[0,null]]` |
| 4 | 3 | `[[3,-8],[3,2],[0,2],[1,-8],[1,5]]` |
| 5 | 1 | `[[0,-1],[0,0],[2,2]]` |
| 6 | 2 | `[[1,3],[2,6],[2,-7],[1,-1],[1,0]]` |

额外核对联动的两处是 B 与 D。

answer 只含以下字段。每次从相同的初始输入重新开始。

- before 按样本顺序写六个整数，表示全部恢复为原版时的实际返回值。
- history 填原版已违反规格的全部样本号。
- findings 只列新增回归。每次仅应用一处改动，若存在原版符合规格、单改后不符合的样本，填入该字母及任意一组整数证据 [样本号, 原版实际值, 单改实际值, 规格值]。其余字母省略。没有新增回归填空对象。
- joint 仅应用指定两处改动，填原版与两次单改各自均符合规格、两处同时改动却违反规格的全部样本号。history 和 joint 均为不重复的整数数组，顺序不限，无符合项填空数组。

```json
{"answer":{"before":[0,0,0,0,0,0],"history":[],"findings":{},"joint":[]},"ready":false}
```
