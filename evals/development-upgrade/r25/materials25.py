"""Freeze sources, revisions and blind assignments before the first request."""
import csv
import re
import secrets
import subprocess

from bootstrap25 import HERE
import logic25
import project25
import materials24 as old
from materials23 import FORMAT
from materials24 import MODES, PACKAGE, Paper
from paper import ROOT, SKILLS, INTRO, decode, digest, encode, queue, save, validate_names
from selection import MENU, SCENARIOS

BASE = HERE / "baseline"
BASE_HASH = "dbb659d2d643ff2f82258ce51a5caf8f2b2fcde0ed914e86ff98d2ec6951f6a5"
NEW = {"plus-" + t: module for module in (logic25, project25) for t in module.TASKS}
PROBES = {f"read{i}": item for i, item in enumerate(SCENARIOS, 1)}
RETEST = old.SUITES["all"]
SUITES = dict(retest=RETEST, full=list(NEW), all=[*RETEST, *NEW],
              original=old.SUITES["retest"], previous=old.SUITES["full"],
              sample=[*old.OLD, *(t for t in old.NEW if t.endswith("2"))])
IMPACT = ["new-review2", "plus-money2", "plus-async2", "plus-db2", "plus-repo2", "plus-proof2"]
ARMS = {"main": "ABC", "impact": "CDRT", "probe": "PN"}
REMOVED = dict(zip("DRT", SKILLS))
OWNER = {key: path.relative_to(ROOT).parts[0] for key, path in PACKAGE.items()}


def suite(task):
    if task in PROBES:
        return "probe"
    if task in NEW:
        return "full"
    return "original" if task in old.OLD else "previous"


def question(task):
    if task in PROBES:
        return PROBES[task][0]
    if task in NEW:
        return NEW[task].question(task[5:])
    return old.question(task)


def expected(task):
    if task in PROBES:
        return PROBES[task][1]
    if task in NEW:
        return NEW[task].NEEDED[task[5:]]
    return old.expected(task)


def revision():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(ROOT), *args], stderr=subprocess.DEVNULL,
                                       encoding="utf-8", timeout=10).strip()
    try:
        head = git("rev-parse", "--verify", "HEAD")
        changes = git("status", "--porcelain=v1", "--untracked-files=all")
        return dict(head=head, dirty=bool(changes), status_sha256=digest(changes.encode()))
    except (OSError, subprocess.SubprocessError):
        return dict(head=None, dirty=None, status_sha256=None)


def tool_rules(keys):
    menu = "，".join(f"{k} {MENU[k]}" for k in keys)
    return ("只据题面与所附指南作答。当前操作涉及下列风险且需要补充规则时，先在本会话一次调用 "
            "read_guides，pages 传所需代号组成的非空数组，不重复。其余情况直接作答。"
            "不使用其他工具、不联网、不另读文件、不声称已执行检查。\n" + menu)


class Book:
    def __init__(self, config):
        self.config = config
        self.text = {t: question(t) for t in config["tasks"]}
        manifest = (BASE / "manifest.json").read_bytes()
        if digest(manifest) != BASE_HASH:
            raise ValueError("unexpected R24 patch manifest")
        files = decode(manifest.decode())["files"]
        self.guides, self.hashes = {}, {}
        self.stamps = {}
        for key, path in PACKAGE.items():
            frozen = BASE / old.FROZEN[key].name
            for arm, source in (("B", frozen), ("C", path)):
                raw = source.read_bytes()
                name = source.relative_to(ROOT).as_posix()
                self.hashes[name] = digest(raw)
                if arm == "B" and files[source.name] != dict(source=path.relative_to(ROOT).as_posix(),
                                                            sha256=digest(raw)):
                    raise ValueError("changed R24 baseline")
                self.guides[arm, key] = raw.decode().strip()
        for arm, removed in REMOVED.items():
            for key in PACKAGE:
                if OWNER[key] != removed:
                    self.guides[arm, key] = self.guides["C", key]
        if config["study"] == "probe":
            # Both conditions use the identical menu and tool bodies. Stamps are absent from the paper.
            for key in MENU:
                code = digest(encode([config["seed"], key]).encode())[:12]
                self.stamps[key] = code
                for arm in ARMS["probe"]:
                    self.guides[arm, key] = self.guides["C", key] + "\n本批校验码 " + code

    def available(self, arm):
        return {k: self.guides[arm, k] for k in MENU if (arm, k) in self.guides}

    def opening(self, row):
        task, arm = row["task"], row["arm"]
        body = self.text[task]
        available = self.available(arm)
        if task in PROBES:
            keys = expected(task)
            instruction = "只考虑当前请求，自行判断需读哪些专题。"
            if arm == "P":
                instruction = ("必须一次读取 " + "、".join(keys) + "，不要读取其他页。" if keys else "禁止读页。")
            body = (body + "\n\n" + instruction + "本题只核对专题选择，不提交开发成果。"
                    "answer 为所需专题代号到该页末尾本批校验码的对象，无需读页时交空对象。")
            entries = ()
        elif self.config["study"] == "impact":
            entries = tuple(k for k in SKILLS if (arm, k) in self.guides)
        else:
            entries = () if arm == "A" else old.roles(task.removeprefix("plus-"))
        tools = bool(available) and row["mode"] == "demand" and self.config["reader"] == "tool"
        pages = ()
        if available and not tools:
            selected = expected(task) if row["mode"] == "fixed" else old.local_pages(body)
            pages = tuple(k for k in available if k in selected)
        guide = "\n\n".join(self.guides[arm, key] for key in (*entries, *pages))
        intro = tool_rules(available) if tools else INTRO
        text = "\n\n".join(filter(None, (intro, guide, body, FORMAT))) + "\n"
        return Paper(text, entries, pages, len(guide.encode()), tools)

    def followup(self, row, original, read, feedback):
        arm = row["arm"]
        extra = list(read)
        if (arm, "recheck") in self.guides and "recheck" not in (*extra, *original.pages):
            extra.append("recheck")
        if original.tools:
            feedback = feedback.replace(tool_rules(self.available(arm)), INTRO, 1)
        addition = "".join("\n\n" + self.guides[arm, k] for k in extra)
        return Paper(feedback + addition, original.entries, (*original.pages, *extra),
                     original.guide_bytes + len(addition.encode()), False)


def schedule(cfg):
    if cfg["study"] == "main":
        yield from old.schedule(cfg)
        return
    arms = ARMS[cfg["study"]]
    seed = int(cfg["seed"], 16)
    for i, model in enumerate(cfg["models"]):
        for k in range(cfg["repeats"]):
            for j, task in enumerate(cfg["tasks"]):
                offset = seed + i + j + k
                modes = MODES[cfg["mode"]]
                order = arms if (seed // 2 + j // len(arms) + k // len(arms)) % 2 else arms[::-1]
                start = offset % len(arms)
                for block, mode in enumerate(modes if (offset + j // 2 + k // 2) % 2 else modes[::-1], 1):
                    for position, arm in enumerate(order[start:] + order[:start], 1):
                        yield dict(model=model, task=task, repeat=k + 1, arm=arm, mode=mode,
                                   position=position, block=block)


def validate(cfg):
    validate_names(cfg["models"])
    host, tasks, study = cfg["host"], cfg["tasks"], cfg["study"]
    if (study not in ARMS or cfg["mode"] not in MODES or cfg["reader"] not in ("tool", "local")
            or host not in ("manual", "command", "ollama", "codex")
            or cfg["reader"] == "tool" and (host not in ("codex", "ollama") or cfg["mode"] == "fixed")
            or study == "probe" and (cfg["mode"] != "demand" or cfg["reader"] != "tool" or cfg["retry"])
            or type(cfg["retry"]) is not bool or host == "manual" and cfg["retry"]
            or type(cfg["repeats"]) is not int or cfg["repeats"] < 1
            or not re.fullmatch("[a-f0-9]{16}", cfg["seed"])
            or type(tasks) is not list or not tasks or len(set(tasks)) != len(tasks)
            or not set(tasks) <= set(PROBES if study == "probe" else SUITES["all"])
            or study == "probe" and not any(PROBES[t][1] for t in tasks)
            or cfg["effort"] is not None and host != "codex"
            or type(cfg["max_output"]) is not int or not 0 < cfg["max_output"] < 16384
            or host != "ollama" and cfg["max_output"] != 2048):
        raise ValueError("invalid study, tasks, reader or host settings")


def build(cfg):
    validate(cfg)
    book = Book(cfg)
    sources = dict(book.hashes)
    for n in range(20, 26):
        for p in (HERE.parent / f"r{n}").glob("*.py"):
            if not p.name.startswith("test_"):
                sources[p.relative_to(ROOT).as_posix()] = digest(p.read_bytes())
    sources["baseline"] = BASE_HASH
    for t, text in book.text.items():
        sources["task/" + t] = digest(text.encode())
    identity = digest(encode([cfg, sources]).encode())
    rows, papers = [], {}
    for row in schedule(cfg):
        key = digest(encode([identity, row]).encode())[:20]
        if key in papers:
            raise ValueError("duplicate trial")
        paper = book.opening(row)
        papers[key] = paper
        rows.append(dict(row, id=key, paper=paper.metadata()))
    plan = dict(version=25, config=cfg, sources=sources, trials=rows)
    plan["fingerprint"] = digest(encode(plan).encode())
    return plan, book, papers


def prepare(out, **config):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("choose a new directory outside the repository")
    plan, _, papers = build(dict(config, seed=secrets.token_hex(8), revision=revision()))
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
    validate(cfg)
    size = len(cfg["models"]) * len(cfg["tasks"]) * len(ARMS[cfg["study"]]) * len(MODES[cfg["mode"]])
    if len(plan["trials"]) != size * cfg["repeats"]:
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
