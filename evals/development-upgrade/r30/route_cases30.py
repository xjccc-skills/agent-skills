"""Offline expectations. Production selection never reads these labels."""
import bootstrap30
from paper import SKILLS
from routing28 import SCENES, Selection

DELIVERY, REVIEW, _ = SKILLS
BOTH = (DELIVERY, REVIEW)

# Role annotations for the numbered R28 scenarios. Keep L1 code edits distinct
# from the many L0 text and fact checks sharing the same empty topic set.
LOCAL = {17, 21, 22, 24, 57, 81, 88, 89, 92}
PROOF = {5, 8, 39, 42, 64, 67, 71, 113, 114, 115, 119, 120, 139, 140}
AUDIT = {6, 11, 40, 45, 65, 70, 109, 110, 111, 112, 124}
TEAM = {7, 41, 44, 47, 66, 72, 116, 117, 137, 138, 141, 142, 143}
OPTIONS = {4: ("handoff",), 7: ("decision",), 41: ("decision",), 63: ("regression",),
           107: ("handoff",), 136: ("handoff",)}


def scenes():
    for i, (text, pages) in enumerate(SCENES, 1):
        if not pages:
            level, entries = ("L1", (DELIVERY,)) if i in LOCAL else ("L0", ())
        elif i in TEAM:
            level, entries = "L3", SKILLS
        elif i in AUDIT:
            level, entries = "L2", (REVIEW,)
        elif i in PROOF:
            level, entries = "L2", (DELIVERY,)
        else:
            level, entries = "L2", BOTH
        yield text, Selection(level, entries, pages, OPTIONS.get(i, ()))


# Kept out of the dispatch corpus, prior audit reproductions and training examples.
# These static expectations are not additional model observations.
HOLDOUT = (
    ("仅核对文案末尾是否有问号。", Selection("L0", (), (), ())),
    ("请格式化文件头的一行注释。", Selection("L0", (), (), ())),
    ("只翻译“让团队验证队列”。", Selection("L0", (), (), ())),
    ("本地函数的参数 hours 改名为 duration。", Selection("L1", (DELIVERY,), (), ())),
    ("修正本地返回值的默认分支。", Selection("L1", (DELIVERY,), (), ())),
    ("评估验收是否达标。请勿发布。", Selection("L2", (DELIVERY,), ("decision",), ())),
    ("不更改代码，仅审查撤销权限后仍能访问的变更。", Selection("L2", (REVIEW,), ("state", "regression"), ())),
    ("只审查跨仓库的写入细节。", Selection("L2", (REVIEW,), ("regression", "handoff"), ("state",))),
    ("禁止使用团队。修复发送端和接收端的中间契约。", Selection("L2", BOTH, ("handoff",), ())),
    ("请不要并行处理，修复旧数据跨模块迁移。", Selection("L2", BOTH, ("recovery", "handoff"), ())),
    ("核对旧客户端迁移后的行为。", Selection("L2", BOTH, ("recovery",), ("handoff",))),
    ("修正‘异步队列’的问题，再审查变更。", Selection("L2", BOTH, ("state", "regression"), ())),
    ("检查服务端点名称。", Selection("L2", BOTH, (), ("handoff",))),
    ("请安排子代理核对旧数据迁移。", Selection("L3", SKILLS, ("recovery",), ())),
    ("先审查，完成后修复跨模块契约。", Selection("L3", SKILLS, ("regression", "handoff"), ())),
    ("请用团队独立验收两端接口。", Selection("L3", SKILLS, ("handoff",), ("decision",))),
)
