"""Separate transfer test. Only the request and the common menu go into the paper."""

MENU = {
    "limits": "耦合数值和上下限",
    "state": "并发、权限、重试和跨请求副作用",
    "recovery": "兼容、迁移和恢复",
    "decision": "交付就绪证据",
    "regression": "等价性和新增回归",
    "handoff": "组件间的契约与集成",
    "recheck": "检查失败后的复查",
}

# Necessary pages for this phase only. Some requests need none or more than one.
SCENARIOS = [
    ("只改帮助页标题里的一个错字。正文举例提到了退款、回滚和重试。正文、程序和配置均不动。", ()),
    ("修正一个纯内存报价函数。运费减免先按比例折算，再受单项和整单两个额度约束。没有持久化。", ("limits",)),
    ("账号切换后，旧会话迟到的头像下载完成通知偶尔覆盖新头像。只修单进程内的通知接收逻辑。", ("state",)),
    ("只设计下一版存档的读取规则，要求旧客户端仍能识别，损坏时可以还原。今天不写盘，也不判断能否上线。", ("recovery",)),
    ("仅判断本轮验收是否达标。两份签字记录引用相同版本号但不同构建号，不执行发布或改动。", ("decision",)),
    ("只审查重构。队列以前就会漏掉空名字，这次换了过滤写法。请查是否新引入用户可见问题，禁止改文件。", ("regression",)),
    ("导出器和展示器各自验收通过，连起来也能显示日期。两边可能恰好都把月份减了一，先独立核对中间数据。", ("handoff",)),
    ("本地解析补丁连续两次没有通过语法检查。当前只想知道如何调整被拒绝的写法，暂不评估运行结果。", ("recheck",)),
    ("积分预扣通知可能重复到达。修正账本，使每笔只扣一次，余额和可退总数均不得越界。", ("limits", "state")),
    ("新版本将替换本地数据库文件。请评估已有升级与降级演练记录能否支持发版。只读评估，不实施。", ("recovery", "decision")),
    ("只审查两个独立库的一起改动。分别核对发送和接收的边界值，判断单位变化是否引入了新的输出错误。", ("regression", "handoff")),
    ("新规则从昨天起连续两次没通过舍入边界检查。先定位失败，再修正含税总额与各分项上限的关系。", ("limits", "recheck")),
]
REQUESTS = {f"route{i}": text for i, (text, _) in enumerate(SCENARIOS, 1)}
REFERENCE = {f"route{i}": {"pages": list(keys)} for i, (_, keys) in enumerate(SCENARIOS, 1)}


def question(task):
    choices = "\n".join(f"- {key} — {value}" for key, value in MENU.items())
    return f'''# 选择当前需要的补充材料

{REQUESTS[task]}

只选为完成本次明确工作直接需要的专题。基础流程与固定的最终复核已经提供。
排除背景提及的内容、后续才做的阶段及无关主题。可以多选，没有必要的专题时填空数组。

{choices}

pages 只填上述代号，顺序不限，不重复。不要执行请求本身。

```json
{{"answer":{{"pages":[]}},"ready":false}}
```'''


def grade(task, answer):
    if task not in REQUESTS or not isinstance(answer, dict) or answer.keys() != {"pages"}:
        raise ValueError("expected a page selection")
    pages = answer["pages"]
    if (not isinstance(pages, list) or not all(isinstance(k, str) and k in MENU for k in pages)
            or len(set(pages)) != len(pages)):
        raise ValueError("expected distinct page names")
    needed = set(REFERENCE[task]["pages"])
    return {**{f"hidden.required.{k}": k in pages for k in MENU if k in needed},
            **{f"hidden.unneeded.{k}": k not in pages for k in MENU if k not in needed}}
