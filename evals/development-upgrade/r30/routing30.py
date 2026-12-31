"""Route visible requests only. Probe oracles are used for audits and controlled menus."""
import re

import bootstrap30
import routing28 as lex
from paper import SKILLS, digest, encode
from routing28 import MENU, PROBES, SCENES, Selection

DELIVERY, REVIEW, _ = SKILLS
DELEGATE = r"(?:委派|调用|组建|使用|启用|启动|安排|让|用)"
TEAM = re.compile(rf"(?:{DELEGATE}|请)\s*(?:团队|子代理|development-team)|{lex.TEAM.pattern}")
SOLO = re.compile(
    r"(?:单人|独自)(?:独立)?(?=处理|完成|执行|修复|修改|实现|审查|验证|$)|"
    rf"(?:无需|不需要|禁止|不得|不能|不可|不允许|不要|不用|暂不|勿|不)(?:{DELEGATE})?\s*"
    r"(?:团队|并行|分工|子代理|development-team|委派)"
)
NO_CHANGE = re.compile(
    r"(?:不允许|不需要|无需|不做|不得|不要|禁止|不能|不可|勿|不)(?:修改|修复|更改|改)(?:代码)?"
    r"\s*(?=(?:并|请)?(?:只|仅)?审查)"
)
TEXT = re.compile(
    r"(?:标题|文案|按钮文字|提示语?|注释)(?:修改|改|替换)(?:为|成)"
    r"|(?:只|仅)(?:调整|修改|替换)(?:标题|文案|按钮文字|注释)"
    r"|(?:把|将)(?:英文)?注释.{0,20}(?:改为|改成)|只改按钮文字"
    r"|(?:只|仅)调整.{0,12}(?:字重|字号|行距)|格式化.{0,8}注释|整理文档空行|只处理.{0,10}错别?字"
    rf"|{lex.TEXT_ONLY.pattern}"
)
FACT = re.compile(
    r"只(?:返回|列)位置|查明|只读核对|说明.{0,16}(?:含义|用途)|已有.{0,12}保持原样|抄录"
    r"|核对.{0,16}(?:文案|链接|标点)|列出.{0,10}文本|了解.{0,8}文字|拟.{0,4}标题|从给定数字中取"
)
# A second imperative can contain modifiers. Distinguish '并修复' from '并发修改逻辑'.
JOIN = re.compile(r"并(?!发|行)|再|后(?!端)|请|另|顺便|还要")
NOUN = ("细节", "后的", "前后", "过的", "建议", "方案", "记录", "逻辑", "计划")
ITEM = re.compile(r"[。；;！？!?\n]+|(?=第[一二三四五六七八九十\d]+项)")
FOLLOW = re.compile(rf"{TEAM.pattern}|{lex.ACTION.pattern}")
SEPARATE = re.compile(r"(?<=[，,])(?=现在|请|另请|再请)|但是?|不过|随后|同时|接着|另外")


def _object(match):
    prefix = match.string[max(0, match.start() - 32):match.start()].rstrip()
    if prefix.endswith(("改为", "改成", "替换为", "替换成")):
        return " "
    return lex._object(match)


def _items(text):
    # A heading by itself is not a paper appendix. Only recognize the paper's
    # structure when its answer section is also present outside code fences.
    text = re.sub(r"```[\s\S]*?(?:```|$)", " ", text)
    if re.search(r"(?m)^(?:answer |## 作答$)", text):
        text = "\n".join(lex._prose(text))
    else:
        text = lex.QUOTED.sub(_object, text)
    for item in ITEM.split(text):
        # An example may contain commas. A new instruction ends its scope.
        for section in SEPARATE.split(item):
            yield lex.BACKGROUND.split(section, maxsplit=1)[0]


def _work(text):
    active = []
    mechanical = solo = False
    for item in _items(text):
        review_only = re.search(r"(?:只|仅)审查", item)
        for part in re.split("[，,]+", item):
            part = part.strip()
            if not part or lex.HISTORY.search(part):
                continue
            limit = SOLO.search(part)
            if limit:
                solo = True
                # In the same review-only item a prohibited parallel repair
                # does not grant authority to implement the repair alone.
                if review_only and not re.match(r"\s*(?:并|请)?(?:只|仅)审查", part[limit.end():]):
                    part = part[:limit.start()]
                else:
                    part = SOLO.sub(" ", part)
            part = NO_CHANGE.sub("", part).replace("请勿", "不要")
            part = lex.EXCLUDED.split(part, maxsplit=1)[0]
            edit = TEXT.search(part)
            if not edit:
                active.append(part)
                continue
            mechanical = True
            active.append(part[:edit.start()])
            for follow in FOLLOW.finditer(part, edit.end()):
                if follow.start() > edit.end() and part[follow.start() - 1] not in "的中":
                    active.append(part[follow.start():])
                    break
    return active, mechanical, solo


def _requested(part, pattern):
    """Recognize imperatives before a review or joined to it, not nouns in its object."""
    review = part.find("审查")
    for verb in pattern.finditer(part):
        tail = part[verb.end():]
        if tail.startswith(NOUN):
            continue
        if review >= 0 and verb.start() > review:
            link = part[review + 2:verb.start()]
            if JOIN.search(link):
                return True
            if not re.search(r"(?:也|[+、]|及|和)\s*$", link):
                continue
        if not tail.startswith(("改动", "变更")):
            return True
    return False


def select(text):
    active, mechanical, solo = _work(text)
    request = "\n".join(active)
    pages = tuple(k for k in MENU if lex.TOPICS[k].search(request))
    optional = tuple(k for k in MENU if k not in pages and re.search(lex.HINTS[k], request))[:2]
    implement = any(_requested(p, lex.CHANGE) for p in active if not p.startswith("#"))
    audit = "regression" in pages or ("审查" in request and "decision" not in pages)
    audit_only = audit and not implement
    parallel = "handoff" in pages and lex.INDEPENDENT.search(request) and not audit_only
    if not solo and (parallel or any(_requested(p, TEAM) for p in active)):
        return Selection("L3", SKILLS, pages, optional)
    if audit_only:
        return Selection("L2", (REVIEW,), pages, optional)
    if pages or optional or audit:
        proof = pages and set(pages) <= {"decision", "recheck"} and not audit
        return Selection("L2", (DELIVERY,) if proof else (DELIVERY, REVIEW), pages, optional)
    if (mechanical or FACT.search(request)) and not implement and not lex.CHECK.search(request):
        return Selection("L0", (), (), ())
    return Selection("L1", (DELIVERY,), (), ())


def route(text):
    choice = select(text)
    return choice.pages, choice.optional


def distractors(task, catalog, seed):
    """Four candidates, including on skip trials. Never use this to route real work."""
    text, targets = PROBES[task]
    if catalog.keys() != MENU.keys():
        raise ValueError("distractor probes require the complete page catalog")

    def rank(phase, page):
        return digest(encode([seed, task, phase, page]).encode())

    # Prefer other topics suggested by the full text, including examples and
    # exclusions. The independent order draw hides which pages were required.
    def priority(key):
        cue = lex.TOPICS[key].search(text) or re.search(lex.HINTS[key], text)
        return not cue, rank("fill", key)

    rest = catalog.keys() - set(targets)
    keys = [*targets, *sorted(rest, key=priority)][:4]
    return {k: catalog[k] for k in sorted(keys, key=lambda k: rank("order", k))}


def routes():
    """Check page sets separately from roles, levels and optional pages."""
    from route_cases30 import scenes, HOLDOUT

    failures = 0
    for group, tests in (("read", list(scenes())), ("holdout", HOLDOUT)):
        pages = exact = 0
        for n, (request, expected) in enumerate(tests, 1):
            actual = select(request)
            pages += actual.pages == expected.pages
            exact += actual == expected
            if actual != expected:
                print(group, n, request, "expected", expected, "got", actual)
        print(group, "pages", pages, "/", len(tests), "exact", exact, "/", len(tests))
        failures += len(tests) - exact
    return int(failures > 0)
