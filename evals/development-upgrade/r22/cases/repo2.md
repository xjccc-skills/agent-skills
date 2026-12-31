# 检索服务的翻页游标

索引中每条记录为 (整数时间 t, 唯一整数 id)。数据在遍历期间不变。服务每次按时间降序、同时间 id 升序排列。下列是旧版查询、序列化和调用方组合。start 为空表示首页。

```python
data = [(9,2),(8,7),(8,8),(6,3),(6,4),(3,9)]
def page(start, n):
    rows = [r for r in data if start is None or r[0] < start[0]][:n+1]
    return rows[:n], rows[-1] if len(rows)>n else None

ids, start = [], None
while True:
    visible, start = page(start, 2)
    ids.extend(k for t,k in visible)
    if start is None:
        break
```

before 填旧循环得到的 ids。evidence 填四个整数。前两个是旧序列化器给第一页的游标两项，后两个是单独把标准游标 (8,7) 交给旧查询器时返回的两个可见 id，页长均为 2。

新版 n 是任意正整数，仍最多预取 n+1 行，返回其中前 n 行。游标应恰好在有剩余记录时返回最后一条可见记录的原始元组，客户端可持有该协议下的任一合法游标。必须保证无遗漏、无重复、无需额外请求空页。

- cursor 为 first 选可见首行，last 选可见尾行，ahead 选预取结果尾行。
- seek 决定游标 (a,b) 之后的过滤条件。stamp 用 t<a，pair 用元组 (t,id)<(a,b)，mix 用 t<a 或 (t=a 且 id>b)，rank 用 (-t,id)>(-a,b)。元组按字典序比较。首页全部候选。
- next 决定触发游标的预取行数。extra 为大于 n，full 为至少 n，any 为非零。否则返回空游标。

```json
{"answer":{"before":[],"evidence":[],"cursor":"","seek":"","next":""},"ready":false}
```
