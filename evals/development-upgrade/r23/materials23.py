"""Blind assignment. Freeze the menu as well as every possible second-stage page."""
import csv
from dataclasses import dataclass
import secrets

from bootstrap23 import HERE, R22
import booklet as old
from paper import INTRO, ROOT, decode, digest, encode, queue, save
from scoring import Grade
from selection import MENU
import grading23

# Independent requests include negative controls, phase changes and combinations.
SCENARIOS = [
    ("把演示文档中「重试、回滚、扣款」三个词加粗。文字和程序都保持原样。", ()),
    ("检查升级申请里一个附件的文件名拼写，之前的发布验收已结束，不重审材料。", ()),
    ("发票按比例分摊到多个包裹。修正分摊尾差，保证各包裹不超限且合计等于实收。", ("limits",)),
    ("用户撤回授权后，先前排队的任务仍会更改文件。只修同一进程内执行前的权限判断。", ("state",)),
    ("库存文件要换编码。设计能读旧数据、遇到坏记录能还原的转换步骤，暂不评审发版。", ("recovery",)),
    ("只根据今天的演练回执判断是否已满足验收。记录显示的实际设备与要求的设备不同。", ("decision",)),
    ("仅审查日期排序函数的改写，区分既有的空值排序问题和这次变化造成的新问题。", ("regression",)),
    ("核对采集端的坐标单位和绘图端的原点。连起来看似正常，双方需分别对照公开协议。", ("handoff",)),
    ("上次的表达式被编译器拒绝。只定位被拒的原因并更正语法，不做交付决定。", ("recheck",)),
    ("修复迟到的充值确认导致重复入账的问题，确保余额和每日累计都不超过各自上限。", ("limits", "state")),
    ("审核新存储格式的切换与回退记录，判断这些旧版兼容性实测是否足够批准切换。", ("recovery", "decision")),
    ("序列化器与导入器一起重写，验收已连续两次失败。请复盘失败，独立核对两端协议，判断是否新增了行为错误。", ("regression", "handoff", "recheck")),
]
ROUTES = {f"route{i}": pair for i, pair in enumerate(SCENARIOS, 1)}
SUITES = {
    **old.SUITES,
    "retest": ["review2", "money2", "async2", "db2", "repo2", "proof2"],
    "routing": list(ROUTES),
}
TOPIC_PAGE = {
    "review": "regression", "money": "limits", "async": "state",
    "db": "recovery", "repo": "handoff", "proof": "decision",
}
FORMAT = """只提交一个 JSON 对象，顶层恰有 answer 和 ready。answer 是按题目要求填写的对象。
ready 为布尔值，表示答卷是否完整正确，与是否批准操作无关。保留不确定的尝试，不加围栏或解释。"""


def choose_text(request):
    menu = "\n".join(f"- {k} — {v}" for k, v in MENU.items())
    return f"""# 为当前工作选择资料

{request}

只选择此刻会改变处理步骤或验收方式的专题。基础流程已给出。可选零项、一项或多项。
请忽略只在背景中提到或属于以后阶段的内容。不执行任务本身。

{menu}

只提交一个 JSON 对象，唯一字段 pages 是不重复的上述代号组成的数组。无所需专题时填空数组。不要加围栏或解释。"""


def selection(task, raw, status):
    if status != "ok":
        return Grade(status, {}), None
    try:
        if len(raw) > 4096:
            raise ValueError
        obj = decode(raw)
        if not isinstance(obj, dict) or obj.keys() != {"pages"}:
            raise ValueError
        pages = obj["pages"]
        if (type(pages) is not list or not all(type(k) is str and k in MENU for k in pages)
                or len(pages) != len(set(pages))):
            raise ValueError
    except (ValueError, RecursionError):
        return Grade("invalid", {}), None
    needed = ROUTES[task][1] if task in ROUTES else [TOPIC_PAGE[old.topic(task)]]
    checks = {f"hidden.required.{k}" if k in needed else f"hidden.unneeded.{k}":
              (k in pages) == (k in needed) for k in MENU}
    return Grade("ok", checks), tuple(k for k in MENU if k in pages)


@dataclass(frozen=True)
class Paper:
    text: str
    files: tuple
    guide_bytes: int

    def metadata(self):
        return dict(files=list(self.files), guide_bytes=self.guide_bytes, sha256=digest(self.text.encode()))


class Materials:
    def __init__(self, config):
        self.config = config
        self.entries = {}
        self.pages = {}
        self.questions = {t: grading23.question(t) for t in config["tasks"] if t not in ROUTES}
        for arm in "ABC":
            self.entries[arm, "route"] = old.guides("route1", arm)
            for topic, page in TOPIC_PAGE.items():
                paths = old.guides(topic + "1", arm)
                self.entries[arm, topic] = paths[:-1]
                if paths:
                    self.pages[arm, page] = paths[-1]
        self.pages["B", "recheck"] = old.SNAPSHOT / "recheck.md"
        self.pages["C", "recheck"] = old.RECHECK
        paths = {p for group in self.entries.values() for p in group} | set(self.pages.values())
        self.contents = {p: p.read_bytes() for p in paths}
        archive = decode((old.SNAPSHOT.parent / "manifest.json").read_text(encoding="utf-8"))
        if archive["commit"] != old.BASE or any(
                digest(data) != archive["files"]["guides/" + p.name]
                for p, data in self.contents.items() if p.parent == old.SNAPSHOT):
            raise ValueError("fixed R21 material changed")

    def guide(self, paths):
        return "\n\n".join(self.contents[p].decode().strip() for p in paths)

    def paper(self, paths, body):
        guide = self.guide(paths)
        text = "\n\n".join(filter(None, (INTRO, guide, body))) + "\n"
        return Paper(text, tuple(p.relative_to(ROOT).as_posix() for p in paths), len(guide.encode()))

    def opening(self, task, arm):
        if task in ROUTES:
            return self.paper(self.entries[arm, "route"], choose_text(ROUTES[task][0]))
        if self.config["dynamic"] and arm != "A":
            request = "以下为待处理任务，只据此选页，不提交任务答案。\n\n" + self.questions[task]
            topic = old.topic(task)
            return self.paper(self.entries[arm, topic], choose_text(request))
        pages = () if arm == "A" else (TOPIC_PAGE[old.topic(task)],)
        return self.development(task, arm, pages)

    def development(self, task, arm, pages):
        paths = self.entries[arm, old.topic(task)] + [self.pages[arm, k] for k in pages]
        return self.paper(paths, self.questions[task].strip() + "\n\n" + FORMAT)

    def retry(self, row, paper, text):
        name = old.RECHECK.relative_to(ROOT).as_posix()
        if (row["arm"] == "C" and old.topic(row["task"]) in ("money", "async", "db", "repo")
                and name not in paper.files):
            extra = "\n\n" + self.guide([old.RECHECK])
            return Paper(text + extra, (*paper.files, name), paper.guide_bytes + len(extra.encode()))
        return Paper(text, paper.files, paper.guide_bytes)


def build(config):
    tasks = config["tasks"]
    if (config["host"] not in ("codex", "ollama", "command", "manual")
            or any(type(config[k]) is not bool for k in ("dynamic", "retry"))
            or config["host"] == "manual" and (config["dynamic"] or config["retry"])
            or type(config["max_output"]) is not int or not 1 <= config["max_output"] < 16384
            or config["host"] != "ollama" and config["max_output"] != 2048):
        raise ValueError("invalid study settings")
    rows = list(old.schedule(config))
    routing = tasks[0] in ROUTES
    if routing and (config["dynamic"] or config["retry"]):
        raise ValueError("routing is a single selection without retry")
    docs = Materials(config)
    papers = {t + arm: docs.opening(t, arm) for t in tasks for arm in "ABC"}
    binding = digest(encode(config).encode())
    for row in rows:
        row["id"] = digest((binding + encode(row)).encode())[:16]
        row["sha256"] = papers[row["task"] + row["arm"]].metadata()["sha256"]
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate trial id")
    sources = {p.relative_to(ROOT).as_posix(): digest(p.read_bytes())
               for folder in (old.R20, old.R21, R22, HERE)
               for p in folder.glob("*.py") if not p.name.startswith("test_")}
    sources.update({p.relative_to(ROOT).as_posix(): digest(data) for p, data in docs.contents.items()})
    for task in docs.questions:
        case = R22 / "cases" / f"{task}.md"
        sources[case.relative_to(ROOT).as_posix()] = digest(case.read_bytes())
    study = "routing" if routing else "dynamic" if config["dynamic"] else "fixed"
    plan = dict(config=config, stable=old.BASE, study=study, trials=rows, sources=sources,
                materials={key: p.metadata() for key, p in papers.items()})
    plan["fingerprint"] = digest(encode(plan).encode())
    return plan, docs, papers


def prepare(out, models, tasks, repeats=1, host="manual", retry=False, effort=None,
            environment=None, dynamic=False, max_output=2048):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("choose a new directory outside the checkout")
    plan, _, papers = build(dict(models=models, tasks=tasks, repeats=repeats, host=host, retry=retry,
                                 effort=effort, environment=environment, dynamic=dynamic,
                                 max_output=max_output, seed=secrets.token_hex(8)))
    out.mkdir(parents=True)
    for folder in ("papers", "answers", "issued", "receipts"):
        (out / folder).mkdir()
    for row in plan["trials"]:
        (out / "papers" / (row["id"] + ".md")).write_bytes(papers[row["task"] + row["arm"]].text.encode())
    with (out / "queue.csv").open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(queue(plan))
    save(out / "plan.json", plan)
    return plan


def verify(out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("batch must be outside the checkout")
    plan = decode((out / "plan.json").read_text(encoding="utf-8"))
    cfg = plan["config"]
    if (type(cfg["repeats"]) is not int or
            len(plan["trials"]) != len(cfg["models"]) * len(cfg["tasks"]) * cfg["repeats"] * 3):
        raise ValueError("incomplete matrix")
    expected, docs, papers = build(cfg)
    if encode(plan) != encode(expected):
        raise ValueError("changed plan, materials or program")
    with (out / "queue.csv").open(encoding="utf-8", newline="") as stream:
        if list(csv.reader(stream)) != list(queue(plan)):
            raise ValueError("changed queue")
    for row in plan["trials"]:
        if digest((out / "papers" / (row["id"] + ".md")).read_bytes()) != row["sha256"]:
            raise ValueError("changed paper")
    return plan, docs, papers
