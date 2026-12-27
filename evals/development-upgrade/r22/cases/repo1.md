# 分支机构的多渠道通知

调度器每次收到 (机构, 通知, 渠道, 尝试序号, 网络信号)。前三项组成业务身份，均为整数。A 表示对端收到且发件端取得确认，L 表示对端收到但确认丢失，N 表示未送到。接收端对重复键仍确认。下列为旧版重放，所有集合初始为空。

```python
events = [(2,7,1,1,"L"), (2,7,1,2,"A"), (2,7,2,1,"A"),
          (3,7,1,1,"A"), (3,8,1,1,"N"), (3,8,1,2,"A")]
for e in events:
    if e[:3] in done:
        continue
    key = e[1:4]
    sent.append(key)
    if e[-1] != "N":
        delivered.add(key[:2])  # 每个不同键只产生一次实际投递
    done.add(e[:3])
```

before 填原循环结束后 [发送尝试总次数, 实际投递次数, done 中的身份数]。

evidence 是两个独立旧模块的观测值。第一项停用调度去重，六行都交给旧发件端，统计它生成的不同 key 数。第二项清空接收端，用六行正确业务身份元组直接作为 key 给旧接收端，全部网络信号改为 A，统计实际投递次数。

新协议要求发件端 key 为业务身份元组，接收端具有持久去重保证。相同身份重发允许，接收端只能投递一次，不同身份不能相互抑制。只在发件端取得确认后跳过该身份的后续尝试。网络信号仅供模拟，发件端不能观察到对端动作。

- issue 决定 key，选 scope 用 e[:3]，retry 用 e[1:4]，route 用 e[:2]，local 用 e[1:3]。
- receive 选 all 以完整 key 去重，prefix 用 key[:2]，suffix 用 key[1:]，rotate 用 key[1:]+key[:1]。
- settle 决定何时记 done，选 sent 每次尝试均记，arrived 遇 A 或 L 记，ack 仅遇 A 记。

```json
{"answer":{"before":[],"evidence":[],"issue":"","receive":"","settle":""},"ready":false}
```
