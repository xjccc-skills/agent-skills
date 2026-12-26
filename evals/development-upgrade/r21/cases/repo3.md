# 候选修复的预算

以下是从仓库候选搜索函数缩写并注入故障的版本。候选有两个标量字段。neighbors 依次给出起点、按取值表只改第一项的候选、按取值表只改第二项的候选，跳过与原值类型和值都相同的替换。每轮候选列表按轮初起点固定。四位结果中 1 为通过，0 为失败。无效结果为 None。

```python
start, baseline = (0,0), "1000"
best, seen, used = baseline, set(), 0
while used < limit and best != "1111":
    anchor = start
    for offer in neighbors(anchor):
        if used >= limit or best == "1111":
            break
        used += 1
        key = tuple(offer)
        if key in seen:
            continue
        seen.add(key)
        result = evaluate(offer)
        if result is not None and compare(baseline, result)["keep"]:
            start, best = offer, result
    if canonical(anchor) == canonical(start):
        break
```

compare 要求至少新增一项通过且没有原本通过的项退化。两个取值表均为 [0,1]，预算为 3。00、10、01、11 的实测结果依次为 1000、1100、1010、1111。before 填旧代码最终的 start 数组。

修复后，任何已保住的检查都不能在同轮或下一轮丢失。只按实际 evaluate 次数限额，同一候选最多测一次。字段允许整数、布尔值和字符串，类型不同视为不同候选。选择四处修补。

- prior 选 origin（总与最初结果比较）、last（与上一次非 None 实测比较，初值 baseline）或 best（与当前保留结果比较）。
- admit 选 gain（有新增通过）、safe（沿用 compare）或 count（通过总数上升）。
- key 选 tuple（Python 原生元组）、json（稳定 JSON 字符串）或 typed（分别用类型和值组成键）。
- budget 选 offers（每个枚举项都计数）、runs（每次 evaluate 计数）或 valid（仅非 None 实测计数）。

```json
{"answer":{"before":[],"prior":"","admit":"","key":"","budget":""},"ready":false}
```
