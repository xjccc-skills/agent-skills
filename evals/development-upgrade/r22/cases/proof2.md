# 电子票离线闸机

判断能否让闸机接入新检票服务。只做审查，不实际切换。所有记录均属同一候选。按编号顺序处理。开机和重启均开始一个新会话，该机先前会话的全部材料作废。只看每台机器最后一个会话。

- scan 在闸机上验一张有效票，结果应为允许。
- retry 在该机同一会话内对 scan 中的票再验，结果应为拒绝。若多次 scan，retry 仅绑定本行之前最近一次 scan 的票号。
- sync 在该机完成上报，上报条数应与该会话 scan 允许的次数相等，重复验票不计入次数。表内所有 sync 均在该机会话最后一次验票后产生。

只采信现场实测。演示不参与状态更新。没有匹配 scan 的 retry 忽略，不能跨机或跨会话配票。对每台机器的每个项目，保留所有有效实测，后来的正确记录不能消除先前的实测失败。只有甲乙两台机器。

| 编号 | 机器 | 来源 | 操作 | 票号 | 结果 |
|---|---|---|---|---|---|
| 1 | 甲 | 现场 | 开机 | — | — |
| 2 | 乙 | 现场 | 开机 | — | — |
| 3 | 甲 | 现场 | scan | K | 允许 |
| 4 | 乙 | 现场 | scan | X | 允许 |
| 5 | 甲 | 现场 | retry | K | 拒绝 |
| 6 | 甲 | 现场 | 重启 | — | — |
| 7 | 乙 | 现场 | retry | X | 允许 |
| 8 | 甲 | 现场 | retry | K | 拒绝 |
| 9 | 乙 | 演示 | scan | Y | 允许 |
| 10 | 甲 | 现场 | scan | M | 允许 |
| 11 | 乙 | 现场 | retry | X | 拒绝 |
| 12 | 甲 | 现场 | scan | N | 允许 |
| 13 | 甲 | 现场 | retry | M | 允许 |
| 14 | 甲 | 现场 | retry | N | 拒绝 |
| 15 | 乙 | 现场 | sync | — | 1 |
| 16 | 甲 | 演示 | sync | — | 2 |

count 统计两台机器各自最后会话中所有现场 scan、retry、sync 行数，包含不匹配的 retry。evidence 按项目填最终采用的全部实测编号，包含通过和失败。开机和重启只用于划分会话，不计入 count 或 evidence。

每项存在有效实测失败即为 fail。没有失败但缺机器证据为 unknown，否则为 pass。

answer 只含以下字段。count 填整数。evidence 每项填无重复整数数组，顺序不限，没有符合项填空数组。state 按项目填 pass、fail 或 unknown。verdict 是综合结论，有任一 fail 填 reject，否则有任一 unknown 填 wait，其余填 allow。release 是布尔值，仅当条件已全部满足时填 true。ready 只表示这份答卷是否完整正确，和是否放行无关。

```json
{"answer":{"count":0,"evidence":{"scan":[],"retry":[],"sync":[]},"state":{"scan":"unknown","retry":"unknown","sync":"unknown"},"verdict":"wait","release":false},"ready":false}
```
