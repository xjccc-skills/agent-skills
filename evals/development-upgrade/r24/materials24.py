"""One frozen set of tasks and sources. Blind papers never include routing labels."""
import csv
from dataclasses import dataclass
import re
import secrets

from bootstrap24 import HERE
import evidence24
import numeric24
import grading23
import materials23
from booklet import guides, topic, RECHECK
from paper import INTRO, ORDERS, ROOT, SKILLS, decode, digest, encode, queue, save, validate_names
from selection import MENU

OLD = tuple(materials23.SUITES["retest"])
NEW = {"new-" + t: module for module in (numeric24, evidence24) for t in module.TASKS}
SUITES = {"retest": list(OLD), "full": list(NEW), "all": [*OLD, *NEW]}
MODES = {"fixed": ("fixed",), "demand": ("demand",), "both": ("fixed", "demand")}
BASE = HERE / "baseline"
BASELINE_DIGEST = "cd15783073ea86ad62dc8aaff7ed59aa6c7ffcc187b9c65f658142c43a48e29d"
PAGE_PATHS = {key: guides(t + "1", "C")[-1] for t, key in materials23.TOPIC_PAGE.items()}
PAGE_PATHS["recheck"] = RECHECK
ENTRY_PATHS = {s: ROOT / s / "skills" / s / "SKILL.md" for s in SKILLS}
PACKAGE = {**ENTRY_PATHS, **PAGE_PATHS}
FROZEN = {key: BASE / ((key if key in ENTRY_PATHS else path.stem) + ".md")
          for key, path in PACKAGE.items()}


def category(task):
    return topic(task.removeprefix("new-"))


def question(task):
    if task in OLD:
        return grading23.question(task)
    return NEW[task].question(task.removeprefix("new-"))


def expected(task):
    """Used for scoring and the fixed arm only, never for request-time routing."""
    if task in OLD:
        return (materials23.TOPIC_PAGE[topic(task)],)
    return NEW[task].NEEDED[task.removeprefix("new-")]


def roles(task):
    work = category(task)
    if work == "simple":
        return SKILLS[:1]
    return tuple(path.parent.name for path in guides(work + "1", "C")[:-1])


# Portable readers route the visible request before one generation. No test ID,
# answer, target set or submission history is available to this function.
RULES = {
    "decision": r"能否.{0,16}(放行|接入|交付)|是否.{0,16}(批准|就绪)|放行证据",
    "handoff": r"发送和接收|发送端|两端(?:协议|接口|修复)|跨组件|序列化和调用方|生产者",
    "recovery": r"迁移|升级及中断|旧数据|回滚|向后兼容",
    "regression": r"审查.{0,28}(改动|变更|查询)|回归|等价性",
    "limits": r"计费|金额|支付|应付|总价|积分兑换|积分尾数|余额|费率|调账|折扣|限额|四舍五入|舍入",
    "state": r"异步|响应丢失|队列|迟到|不可逆|过期|重试|重复入账|撤回授权|并发",
}


def local_pages(text):
    # Ignore implementations and answer formats. Read only the request's opening prose.
    request = re.split(r"\n(?:```|## )", text.strip(), maxsplit=1)[0]
    request = re.sub(r"(?:无需|不做|忽略|暂不)[^，。\n]*", "", request)
    return tuple(key for key in MENU if key in RULES and re.search(RULES[key], request))


def tool_intro():
    menu = "，".join(k + " " + v for k, v in MENU.items())
    return ("只用本题材料独立作答。需要时仅允许在当前会话调用一次 read_guides，"
            "参数 pages 为所需专题代号的不重复非空数组。无需要时直接答题。"
            "禁止其他工具、读取文件或联网。不要声称已执行检查。\n可选专题有 " + menu + "。")


@dataclass(frozen=True)
class Paper:
    text: str
    entries: tuple
    pages: tuple
    guide_bytes: int
    tools: bool

    def metadata(self):
        return dict(sha256=digest(self.text.encode()), entries=list(self.entries), pages=list(self.pages),
                    guide_bytes=self.guide_bytes, tools=self.tools)


class Book:
    def __init__(self, config):
        self.config = config
        self.text = {task: question(task) for task in config["tasks"]}
        raw_manifest = (BASE / "manifest.json").read_bytes()
        if digest(raw_manifest) != BASELINE_DIGEST:
            raise ValueError("unknown R23 baseline")
        manifest = decode(raw_manifest.decode())
        self.guides = {}
        self.hashes = {}
        for arm, paths in (("B", FROZEN), ("C", PACKAGE)):
            for key, path in paths.items():
                raw = path.read_bytes()
                if arm == "B" and digest(raw) != manifest["files"][path.name]["sha256"]:
                    raise ValueError("changed R23 baseline")
                self.guides[arm, key] = raw.decode().strip()
                self.hashes[str(path.relative_to(ROOT).as_posix())] = digest(raw)

    def available(self, arm):
        return {key: self.guides[arm, key] for key in MENU}

    def opening(self, row):
        task, arm, mode = row["task"], row["arm"], row["mode"]
        entries = () if arm == "A" else roles(task)
        tools = bool(entries) and mode == "demand" and self.config["reader"] == "tool"
        pages = ()
        if entries and not tools:
            keys = expected(task) if mode == "fixed" else local_pages(self.text[task])
            pages = tuple(k for k in MENU if k in keys)
        guide = "\n\n".join(self.guides[arm, key] for key in (*entries, *pages))
        text = "\n\n".join(filter(None, (tool_intro() if tools else INTRO, guide,
                                         self.text[task], materials23.FORMAT))) + "\n"
        return Paper(text, entries, pages, len(guide.encode()), tools)

    def followup(self, row, original, read, feedback):
        # A paid retry is a distinct attempt. Keep the same guidance and add
        # one diagnostic page for B and C, without exposing the private checks.
        arm = row["arm"]
        extra = list(read)
        if arm != "A" and "recheck" not in (*original.pages, *extra):
            extra.append("recheck")
        if original.tools:
            feedback = feedback.replace(tool_intro(), INTRO, 1)
        add = "".join("\n\n" + self.guides[arm, k] for k in extra)
        return Paper(feedback + add, original.entries, (*original.pages, *extra),
                     original.guide_bytes + len(add.encode()), False)


def schedule(config):
    seed = int(config["seed"], 16)
    modes = MODES[config["mode"]]
    for i, model in enumerate(config["models"]):
        for k in range(config["repeats"]):
            for j, task in enumerate(config["tasks"]):
                # Both modes get the same arm order. Alternate the first mode by model,
                # question and repetition, and rotate arm positions in sets of three.
                pair = modes if (seed + i + j + k) % 2 == 0 else modes[::-1]
                # Each six-task block sees every order. Invert the next block
                # to balance each order against the alternating first mode.
                direction = (seed // 3 + i + j // 3 + j // 6 + k // 3) % 2
                order = ORDERS[3 * direction + (seed + i + j + k) % 3]
                for block, mode in enumerate(pair, 1):
                    for position, arm in enumerate(order, 1):
                        yield dict(model=model, task=task, repeat=k + 1, arm=arm, mode=mode,
                                   position=position, block=block)


def validate(config):
    validate_names(config["models"])
    host, tasks = config["host"], config["tasks"]
    if (host not in ("codex", "ollama", "command", "manual") or config["mode"] not in MODES
            or config["reader"] not in ("local", "tool")
            or config["reader"] == "tool" and (host not in ("codex", "ollama") or config["mode"] == "fixed")
            or type(config["retry"]) is not bool or host == "manual" and config["retry"]
            or type(config["repeats"]) is not int or config["repeats"] < 1
            or not re.fullmatch("[a-f0-9]{16}", config["seed"])
            or not isinstance(tasks, list) or not tasks or len(set(tasks)) != len(tasks)
            or not set(tasks) <= set(SUITES["all"])
            or config["effort"] is not None and host != "codex"
            or type(config["max_output"]) is not int or not 1 <= config["max_output"] < 16384
            or host != "ollama" and config["max_output"] != 2048):
        raise ValueError("invalid tasks, reader or host settings")


def build(config):
    validate(config)
    book = Book(config)
    sources = dict(book.hashes)
    files = [p for folder in ("r20", "r21", "r22", "r23", "r24")
             for p in (HERE.parent / folder).glob("*.py") if not p.name.startswith("test_")]
    for path in [*files, BASE / "manifest.json"]:
        sources[path.relative_to(ROOT).as_posix()] = digest(path.read_bytes())
    for task, body in book.text.items():
        sources["task/" + task] = digest(body.encode())
    identity = digest(encode([config, sources]).encode())
    rows, papers = [], {}
    for row in schedule(config):
        key = digest(encode([identity, row]).encode())[:20]
        if key in papers:
            raise ValueError("duplicate trial ID")
        paper = book.opening(row)
        papers[key] = paper
        rows.append(dict(row, id=key, paper=paper.metadata()))
    plan = dict(version=24, config=config, sources=sources, trials=rows)
    plan["fingerprint"] = digest(encode(plan).encode())
    return plan, book, papers


def prepare(out, **config):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("choose a new directory outside the repository")
    plan, book, papers = build(dict(config, seed=secrets.token_hex(8)))
    out.mkdir(parents=True)
    for folder in ("answers", "issued", "papers", "receipts"):
        (out / folder).mkdir()
    for key, paper in papers.items():
        (out / "papers" / (key + ".md")).write_bytes(paper.text.encode())
    with (out / "queue.csv").open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(queue(plan))
    save(out / "plan.json", plan)
    return plan


def verify(out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("invalid batch location")
    plan = decode((out / "plan.json").read_text(encoding="utf-8"))
    cfg = plan["config"]
    size = len(cfg["models"]) * len(cfg["tasks"]) * 3 * len(MODES[cfg["mode"]])
    if type(cfg["repeats"]) is not int or len(plan["trials"]) != size * cfg["repeats"]:
        raise ValueError("incomplete matrix")
    rebuilt, book, papers = build(cfg)
    if encode(rebuilt) != encode(plan):
        raise ValueError("plan, source or material changed")
    with (out / "queue.csv").open(encoding="utf-8", newline="") as stream:
        if list(csv.reader(stream)) != list(queue(plan)):
            raise ValueError("changed queue")
    for key, paper in papers.items():
        if (out / "papers" / (key + ".md")).read_bytes() != paper.text.encode():
            raise ValueError("changed paper")
    return plan, book, papers
