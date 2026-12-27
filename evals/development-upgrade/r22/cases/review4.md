# 温差校准

审查 C++17 函数。温度按时间排序，相邻两次读数之差取后者减前者。将每个差除以 4 并向负无穷方向取整。忽略绝对值不超过 1 的商。对其余商，先把每个商限制在闭区间 [-4,4]，再累加成带符号总和。读数不足两次时应返回 0。int 为 32 位，整数除法向零截断。

下列是候选代码，A 到 F 的注释分别给出该行的原版写法。语义只需在表中六个样本上判定。

```cpp
#include <algorithm>
#include <cstdlib>
#include <vector>
int drift(const std::vector<int>& a) {
    if (a.size() <= 1) return 0;                // A 原 if (a.size() < 2) return -1;
    int total = 0;
    for (int i = 1; i < int(a.size()); ++i) {
        int gap = a[i] - a[i-1];
        int q = gap / 4;                        // B 原 int q = gap / 4 - (gap % 4 < 0);
        if (std::abs(q) < 1) continue;          // C 原 if (-1 <= q && q <= 1) continue;
        int x = std::min(4, q);                 // D 原 int x = std::clamp(q, -4, 4);
        total = std::max(0, total + x);         // E 原 total += x;
    }
    return std::abs(total);                     // F 原 return total;
}
```

| 样本 | a |
|---|---|
| 1 | `{72}` |
| 2 | `{30,25,33}` |
| 3 | `{10,18,12,17}` |
| 4 | `{22,1,26,22}` |
| 5 | `{28,32,29,17}` |
| 6 | `{20,13,14,23,31}` |

额外核对联动的两处是 B 与 C。

answer 只含以下字段。每次从相同的初始输入重新开始。

- before 按样本顺序写六个整数，表示全部恢复为原版时的实际返回值。
- history 填原版已违反规格的全部样本号。
- findings 只列新增回归。每次仅应用一处改动，若存在原版符合规格、单改后不符合的样本，填入该字母及任意一组整数证据 [样本号, 原版实际值, 单改实际值, 规格值]。其余字母省略。没有新增回归填空对象。
- joint 仅应用指定两处改动，填原版与两次单改各自均符合规格、两处同时改动却违反规格的全部样本号。history 和 joint 均为不重复的整数数组，顺序不限，无符合项填空数组。

```json
{"answer":{"before":[0,0,0,0,0,0],"history":[],"findings":{},"joint":[]},"ready":false}
```
