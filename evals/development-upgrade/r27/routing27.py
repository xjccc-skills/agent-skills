"""Route visible requests, without an inference step, task labels or target pages."""
from dataclasses import dataclass
import re

import bootstrap27
from paper import SKILLS
from routing26 import MENU, SCENES as ORIGINAL, route as previous

NEGATIVE = (
    "查找这张表头里有没有空白列名，只返回位置。",
    "只数出标题有几个字，背景是计费回滚失败。",
    "仅校对邮件中“异步队列”的英文大小写。",
    "只改示例中的配色，不更改任何权限逻辑。",
    "仅翻译一句“取消后仍在重试”，保留引号。",
    "只给这条写入日志加行号，忽略并发原因。",
    "重复列出三处链接文本，不检查发送端与接收端。",
    "只纠正屏幕截图里的费率错字，不动计算。",
    "将本地纯函数的参数 x 重命名为 width。",
    "格式化一行注释，示例包含旧数据迁移。",
    "说明一行常量的含义，暂不审查改动。",
    "已有页脚则保持原样，否则按给定模板补一行。",
)
POSITIVE = (
    ("改进预付金分摊，累计上限不得按明细重复使用。", ("limits",)),
    ("重新登录后前一个会话的迟到回执覆盖了新记录，修正覆盖条件。", ("state",)),
    ("快照恢复时需兼容前一版的本地索引。", ("recovery",)),
    ("给定两份产物记录，判定是否准许交付。", ("decision",)),
    ("审查变更，旧错误与新回归分开列出。", ("regression",)),
    ("独立核对生产者和消费方的中间契约，两边可能把同一单位写错。", ("handoff",)),
    ("本轮静态检查未通过，请确定怎样缩小修改范围再复验。", ("recheck",)),
    ("异步退款通知可能重复到达，退回总额必须与各单余额一致。", ("limits", "state")),
    ("检查两端接口在迁移过程中是否能同时读取旧数据。", ("recovery", "handoff")),
    ("审查缓存改动，回归发生在撤销权限后仍能读取。", ("state", "regression")),
    ("放行证据中缺少验收记录，检查失败后是否已完成重新验证？", ("decision", "recheck")),
    ("独立验证跨组件签收记录是否足以批准交付。", ("decision", "handoff")),
)
SCENES = [*ORIGINAL, *((t, ()) for t in NEGATIVE), *POSITIVE]
PROBES = {f"read{i}": scene for i, scene in enumerate(SCENES, 1)}
ADDITIONAL = {
    "limits": "累计上限|装箱结算|分摊|舍入",
    "state": "迟到回执|过期回执|修改权限|权限变更|共享状态|授权校验",
    "recovery": "快照恢复|改表",
    "decision": "是否准许交付",
    "recheck": "检查未通过",
}


@dataclass(frozen=True)
class Selection:
    level: str
    entries: tuple
    pages: tuple
    optional: tuple


def select(text):
    prose = re.split(r"\n(?:```|## )", text.strip(), maxsplit=1)[0]
    prose = re.sub(r"(?:无需|不做|忽略|暂不|不要|背景是|示例包含|不检查|不更改任何)[^，。\n]*", "", prose)
    prose = re.sub(r"(?:队列|异步|重试)(?:以前|此前|曾经)[^，。]*", "", prose)
    team = re.search(r"团队协作|组建团队|并行(?:开发|验证|实现)|分工协作", prose)
    simple = re.search(r"只(?:数出|给这条|纠正|替换封面|改帮助|调整静态|统计|翻译)|仅(?:翻译|校对|列出)", prose)
    if simple or re.search(r"调整.{0,14}(?:字重|字号|行距)", prose):
        action = re.search(r"(?:同时|并|另外|再)(?:修复|修改|迁移|调整|验证|重试)", prose)
        if action:
            prose = prose[action.start():]
        elif not team:
            return Selection("L0", (), (), ())
    strong, optional = previous(prose)
    needed = set(strong)
    needed.update(k for k, pattern in ADDITIONAL.items() if re.search(pattern, prose))
    pages = tuple(k for k in MENU if k in needed)
    optional = tuple(k for k in optional if k not in needed)
    delivery, review, _ = SKILLS
    if team or ("handoff" in pages and re.search(
            r"独立|分别|并行|跨组件|发送和接收|发送端和接收端|生产者|多个模块|两端修复", prose)):
        return Selection("L3", SKILLS, pages, optional)
    if pages or optional:
        if "regression" in pages and not re.search(r"并修复|实施修复|修正", prose):
            entries = (review,)
        elif set(pages) <= {"decision", "recheck"} and pages:
            entries = (delivery,)
        else:
            entries = (delivery, review)
        return Selection("L2", entries, pages, optional)
    if re.search(r"只处理下列几行文字|只返回位置|查明|只读核对|说明一行|已有.{0,12}保持原样", prose):
        return Selection("L0", (), (), ())
    return Selection("L1", (delivery,), (), ())


def route(text):
    choice = select(text)
    return choice.pages, choice.optional
