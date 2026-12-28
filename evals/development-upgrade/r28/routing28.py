"""Select guides and a single optional menu using only the visible request."""
import re

import bootstrap28
from paper import SKILLS
from routing26 import ESSENTIAL, POSSIBLE
from routing27 import ADDITIONAL, MENU, SCENES as ORIGINAL, Selection
from scenes28 import ADDED

SCENES = [*ORIGINAL, *ADDED]
PROBES = {f"read{i}": scene for i, scene in enumerate(SCENES, 1)}

# Reuse R27's topic vocabulary, without its whole-request mechanical shortcut.
EXTENDED = {
    **ADDITIONAL,
    "state": ADDITIONAL["state"] + r"|权限(?:检查|校验|验证|失效|不足)|鉴权|无权|越权|未授权",
    "handoff": r"互操作|跨模块|跨仓库|跨文件|发送与接收|(?:两个|多个)独立模块",
    "regression": r"(?<!做)审查",
}
TOPICS = {k: re.compile(ESSENTIAL[k] + "|" + EXTENDED[k]) for k in MENU}
# Inclusive numeric endpoints are not service endpoints.
HINTS = {**POSSIBLE, "handoff": r"协议|(?<!含)端点|客户端|服务端|组件|序列化"}
TEAM = re.compile(
    r"development-team|团队(?:协作|合作|并行)|(?:组建|用)团队|并行(?:开发|验证|实现|修改|修复)|分工协作"
)
INDEPENDENT = re.compile(r"独立|分别|并行|跨组件|跨模块|跨仓库|发送[和与]接收|发送端和接收端|生产者|多个模块|两端修复")
SOLO = re.compile(
    r"单人(?=处理|完成|修复|修改|实现|审查|验证)|(?:无需|暂不|不要|不用|禁止|不得|不能|不需要|不允许|不可|不)"
    r"(?:调用|组建|使用|启用|启动|用)?\s*(?:团队|并行|分工|子代理|development-team)"
)
CHANGE = re.compile(
    r"修复|修正|修补|修改|更改|改进|实现|重写|调整|改造|迁移|重命名|改名|改为|替换(?:文件|函数|代码|逻辑)"
    r"|补齐|新增(?!回归|错误|问题)|添加|编写|创建|改写"
)
CHECK = re.compile(r"检查|验证|测试|诊断|排查")
ACTION = re.compile(rf"核对|审查|处理|重试|{CHECK.pattern}|{CHANGE.pattern}|{TEAM.pattern}")
EXCLUDED = re.compile(
    r"无需|不需要|不允许|不做|忽略|暂不|不要|不用|禁止|(?:不得|不能|不可)(?=修复|修改|更改|审查|实施)"
    r"|不(?:检查|核对|更改|修复|修改|改|审查|判断|迁移|处理|涉及|实施|进行修复)"
    r"|下次再|以后再"
)
BACKGROUND = re.compile(
    r"(?:背景|示例|原文|例子)(?:是|为|[：:]|包含|里说)|举例|保留示例|文件名包含|提到了?"
)
HISTORY = re.compile(
    r"^(?:队列|异步|重试)(?:以前|此前|曾经)|(?:仅供参考|只是背景|只是举例|稍后再做)$|(?<!是否)已(?:经)?(?:完成|解决|取消)了?$"
)
TEXT_ONLY = re.compile(
    r"(?:只|仅)(?:数出|给这条|调整静态|统计|列出|处理标点|处理下列几行文字|替换封面|翻译|校对|改(?:帮助|示例|标题|文案))"
    r"|(?:只|仅)?纠正(?=.{0,24}(?:错别?字|拼写错误))|修复(?:错别?字|拼写错误)"
    r"|^(?:翻译|校对|调整.{0,14}?(?:字重|字号|行距))"
)


# Ignore technical appendices, not arbitrary later task headings.
APPENDIX = re.compile(
    r"契约|公开.*(?:检查|样例)|交卷|作答|旧代码诊断|.*(?:调用约定|调用规则|与样例|与输入|实现与样本)"
)
QUOTED = re.compile(r'`[^`\n]*`|“[^”]*”|‘[^’]*’|"[^"\n]*"')
OBJECT = re.compile(rf"(?:{CHANGE.pattern}|{CHECK.pattern}|审查|处理|核对|使用|调用|启用)\s*$")


def _object(match):
    # Keep the target of a command ("修复‘队列’") but mask quoted examples
    # before looking for any verbs or punctuation inside them.
    if OBJECT.search(match.string, max(0, match.start() - 32), match.start()):
        return match[0][1:-1]
    return " "


def _prose(text):
    appendix = False
    for line in re.sub(r"```[\s\S]*?(?:```|$)", " ", text).splitlines():
        line = line.strip()
        if line.startswith("## "):
            line = line[3:].strip()
            appendix = bool(APPENDIX.fullmatch(line))
        if line.startswith("answer "):
            appendix = True
        if not appendix:
            yield QUOTED.sub(_object, line)


def _work(text):
    """Keep work on either side of a text-only edit, even without punctuation."""
    prose = "\n".join(_prose(text))
    parts = []
    for part in re.split(r"[，,。；;！？!?\n]+|但是?|不过|随后|同时|接着|另外", prose):
        part = part.strip()
        if not part or HISTORY.search(part):
            continue
        part = BACKGROUND.split(part, maxsplit=1)[0]
        part = re.sub(r"(?:无需|不需要|不允许|不做|不得|不要|禁止|不能|不可|不)"
                      r"(?:修改|修复|更改)(?:代码)?\s*(?=(?:并|请)?(?:只|仅)审查)", "", part)
        parts.append(part)

    # “不要用团队修复...” normally restricts delegation. An explicit
    # review-only scope keeps a negated repair out of the work list.
    review_only = any(re.search(r"(?:只|仅)审查", part) for part in parts)
    active = []
    mechanical = solo = False
    for part in parts:
        limit = SOLO.search(part)
        if limit:
            solo = True
            if not review_only:
                part = SOLO.sub(" ", part)
            elif re.match(r"\s*(?:并|请)?(?:只|仅)审查", part[limit.end():]):
                part = part[:limit.start()] + part[limit.end():]
            elif not limit[0].startswith("单人"):
                part = part[:limit.start()]
        part = EXCLUDED.split(part, maxsplit=1)[0]
        edit = TEXT_ONLY.search(part)
        if not edit:
            active.append(part)
            continue
        mechanical = True
        active.append(part[:edit.start()])
        # A topic used as the object of a text edit ("翻译重试提示")
        # is not a separate request. A later imperative is.
        for follow in ACTION.finditer(part, edit.end()):
            if follow.start() > edit.end() and part[follow.start() - 1] not in "的中":
                active.append(part[follow.start():])
                break
    return active, mechanical, solo


def _implementation(part):
    # A heading or the subject in “审查修复后的变更” does not request edits.
    if part.startswith("#"):
        return False
    review = part.find("审查")
    for match in CHANGE.finditer(part):
        # A change mentioned inside the review target is not an additional
        # instruction unless the speaker joins it as another action.
        if review >= 0 and match.start() > review:
            link = part[review + 2:match.start()]
            # A list of targets (“迁移改动和修复变更”) differs from
            # an imperative (“并修复改动中的问题”).
            if part.startswith(("改动", "变更"), match.end()):
                if re.search(r"(?:并|再|后|请)(?:一起|直接|立即|自动|按需|自行|尽快)?\s*$", link):
                    return True
                continue
            if not re.search(r"并(?!发|行)|再|后(?!端)|请|顺便|还要|(?:另|也|[+、]|及|和)\s*$", link):
                continue
        if part.startswith(("后的", "前后", "过的", "建议", "方案", "记录", "改动", "变更"), match.end()):
            continue
        return True
    return False


def _requests_team(part):
    # Ignore the subject of a review, even if a team is mentioned inside it.
    prefix, _, target = part.partition("审查")
    if any(not prefix.startswith(("方案", "逻辑", "记录", "改动"), match.end())
           for match in TEAM.finditer(prefix)):
        return True
    # An explicit second action can follow the target without a comma.
    return bool(re.search(r"(?:并|后|再|请|另)(?:请)?(?:调用|使用|组建|启用|用)\s*(?:团队|子代理|development-team)", target))


def select(text):
    active, mechanical, solo = _work(text)
    request = "\n".join(active)
    pages = tuple(k for k in MENU if TOPICS[k].search(request))
    optional = tuple(k for k in MENU if k not in pages and re.search(HINTS[k], request))[:2]
    delivery, review, _ = SKILLS
    implement = any(_implementation(part) for part in active)
    audit = "regression" in pages or ("审查" in request and "decision" not in pages)
    audit_only = audit and not implement
    parallel = "handoff" in pages and INDEPENDENT.search(request) and not audit_only
    team = any(map(_requests_team, active)) if audit_only else bool(TEAM.search(request))
    if not solo and (team or parallel):
        return Selection("L3", SKILLS, pages, optional)
    if audit_only:
        return Selection("L2", (review,), pages, optional)
    if pages or optional or audit:
        proof_only = pages and set(pages) <= {"decision", "recheck"} and not audit
        entries = (delivery,) if proof_only else (delivery, review)
        return Selection("L2", entries, pages, optional)
    simple = mechanical or re.search(r"只返回位置|查明|只读核对|说明一行|已有.{0,12}保持原样", request)
    if simple and not implement and not CHECK.search(request):
        return Selection("L0", (), (), ())
    return Selection("L1", (delivery,), (), ())


def route(text):
    choice = select(text)
    return choice.pages, choice.optional
