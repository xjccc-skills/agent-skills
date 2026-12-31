"""Route only visible prose. Probe labels are never consulted by the router."""
import re

import bootstrap26
from materials24 import RULES
from selection import MENU, SCENARIOS

# Keep identifiers 1..12 stable. Half the suite now requires no supplemental page.
NO_PAGE = (
    "只纠正菜单中的一个错字，不改菜单操作。",
    "只替换封面年份。内文示例包含数据库迁移和计费。",
    "调整帮助页中“恢复购买”四字的字重。点击逻辑保持原样。",
    "只把英文注释中的 retry 改为 retrying。不得改代码。",
    "仅给超长函数调用换行，格式化结果不改变参数或求值顺序。",
    "核对索引中的两个章节链接是否指向现有标题，暂不检查正文。",
    "只从给定数字中取最小值。输入是非空整数列表，无单位。",
    "说明一个纯函数中提前返回的含义，无需审查变更。",
    "把示例变量 user 改名为 member 并同步三处引用。",
    "按已有设计把只读标签的圆角改为 6，保持其他属性。",
    "找出静态图标目录中的同名文件，只列位置。",
    "补齐这三个固定月份的中文简称，不涉及日期计算。",
    "仅翻译这一行提示，原文为“回滚后重试”。",
    "按原样核对文案中是否已有句号。不要判断是否就绪。",
    "仅列出当前三个文件的扩展名，文件名包含支付、权限与迁移。",
    "修复拼写错误，交付审批以后再做。",
    "从样例文本里抄录版本字符串，忽略旧数据和兼容方案。",
    "只统计这段日志有多少行。记录里提到了三次检查失败。",
    "只调整静态示例的空行数，保留示例里所有并发代码。",
    "我想了解这段文字的主旨，暂不实施升级或回滚。",
    "为演示截图拟一个标题，背景是两端协议升级。",
    "查明这里是否已经有目标注释，已存在就保持原样。",
    "仅校对测试说明里的标点。上周的异步故障已经解决。",
)
POSITIVE = (
    ("退款先按原单比例分摊，再受可退余额限制，厘到分要统一舍入。", ("limits",)),
    ("用户撤销权限后，迟到的上传仍能写入。请修正完成分支。", ("state",)),
    ("离线存档升级后要能让旧读取器打开，替换时断电也要能恢复。", ("recovery",)),
    ("已提供产物与三张签收单。仅判断这些记录是否足够批准交付。", ("decision",)),
    ("只审查合并排序变更，区分原本就丢失的条目和本次新增问题。", ("regression",)),
    ("分别验收采集器和消费者，检查跨组件字节顺序约定是否一致。", ("handoff",)),
    ("第一次检查失败了，请按现有错误重新确定最小修复范围和复验项。", ("recheck",)),
    ("异步扣费有重复通知。修正重试逻辑，同时确保金额与每日限额一致。", ("limits", "state")),
    ("两个独立模块协作迁移。验证中间契约和旧数据恢复路径。", ("recovery", "handoff")),
    ("审查价格计算改动，辨别新回归并核对分项舍入后的总价。", ("limits", "regression")),
    ("判断回滚演练与验收证据能否支持放行。", ("recovery", "decision")),
    ("独立检查发送端和接收端，定位两端协议联调检查失败的原因后复查。", ("handoff", "recheck")),
    ("修复迟到的异步升级事件，要求迁移中断时旧数据仍可恢复。", ("state", "recovery")),
)
SCENES = [*SCENARIOS, *((text, ()) for text in NO_PAGE), *POSITIVE]
PROBES = {f"read{i}": scene for i, scene in enumerate(SCENES, 1)}

ESSENTIAL = {
    "limits": RULES["limits"] + r"|额度|费用|按比例|总额|款项",
    "state": RULES["state"] + r"|乱序|撤销权限|连续落盘|解锁|重复到达",
    "regression": RULES["regression"] + r"|审查重构|新引入",
    "handoff": RULES["handoff"] + r"|中间契约|中间数据",
    "recovery": r"迁移|旧数据|断点恢复|旧客户端|旧读取器|向后兼容|降级演练|回滚演练",
    "decision": RULES["decision"] + r"|验收是否|能否支持发版|批准交付",
    "recheck": r"检查失败|没有通过.{0,10}检查|没通过.{0,10}检查|重新验证",
}
POSSIBLE = {
    "limits": r"上限|下限|比例|精度|阈值|总数",
    "state": r"写入|落盘|等待|通知|授权|中断|撤销",
    "recovery": r"恢复|升级|数据库|还原|替换文件|原子替换",
    "decision": r"接入|候选版本|验收|签收|放行",
    "regression": r"改动带来|重构|兼容",
    "handoff": r"协议|端点|客户端|服务端|组件|序列化",
    "recheck": r"检查失败|复验|报错|校验未过",
}


def route(text):
    """Return strong matches to preload, then at most two weaker follow-up choices."""
    prose = re.split(r"\n(?:```|## )", text.strip(), maxsplit=1)[0]
    prose = re.sub(r"(?:无需|不做|忽略|暂不|不要|背景是|示例包含)[^，。\n]*", "", prose)
    if re.search(r"只(?:纠正|替换封面|改帮助|调整静态|统计|翻译)|仅(?:翻译|校对|列出)|只要文案", prose):
        return (), ()
    strong = tuple(k for k in MENU if re.search(ESSENTIAL[k], prose))
    optional = tuple(k for k in MENU if k not in strong and re.search(POSSIBLE[k], prose))
    return strong, optional[:2]
