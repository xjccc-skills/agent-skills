# 传感器热身采样

审查 C++17 采样函数。input 最多 100 项，每项绝对值不超过 1000，n 为 0 到 100 的整数。空输入应返回 0。否则取前 n 个读数，数量不够就全部取用，负数按 0 计算，再追加一个固定读数 2。返回这批读数算术平均值的整数部分。调用方只观察返回值，函数内的临时数据不会传出。int 为 32 位，内存分配总能成功。

候选代码中注释给出对应位置的原片段。

```cpp
#include <algorithm>
#include <numeric>
#include <vector>

int sample(const std::vector<int>& input, int n) {
    auto temp = input;                          // A 原 std::vector<int> temp(input.begin(), input.end());
    if (temp.empty()) return -1;                // B 原 input.size() == 0
    for (int& x : temp) {
        x = std::max(0, x);                     // C 原 if (x < 0) x = 0;
    }
    int size = static_cast<int>(temp.size());
    int k = std::min(n, size);                  // D 原 size - std::max(0, size - n)
    temp.resize(k);                             // E 原 temp.erase(temp.begin() + k, temp.end());
    temp.push_back(2);
    int acc = std::accumulate(temp.begin(), temp.end(), 0);
    return acc / temp.size();                   // F 原 acc / (k + 1)
}
```

| 样本 | input | n |
|---|---|---|
| 1 | {} | 1 |
| 2 | {} | 0 |
| 3 | {-8,7,11} | 2 |
| 4 | {0,4,0} | 0 |
| 5 | {-1,2} | 100 |
| 6 | {10,12,15} | 3 |

answer 只含两个字段。preview 填全部改动同时生效时 `sample({-7,16,23,80}, 3)` 返回的整数。

findings 仅列新增回归。逐处独立判断，每次仅应用一处改动，其余恢复到原版。键填改动字母 A 至 F，值填三个整数组成的数组 [样本号, 原版返回值, 仅此处改动后的返回值]。任选一份能证明该回归的样本。省略其余字母，无新增回归填空对象。

```json
{"answer":{"preview":0,"findings":{}},"ready":false}
```
