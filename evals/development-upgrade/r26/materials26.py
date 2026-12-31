"""Freeze sources, revisions and blind assignments before the first request."""
import csv
import re
import secrets

from bootstrap26 import HERE
import logic26
import project26
import materials25 as prior
from materials25 import ARMS, REMOVED, OWNER, revision, schedule
from materials23 import FORMAT
from materials24 import FROZEN, MODES, PACKAGE, Paper, roles
from paper import ROOT, SKILLS, INTRO, decode, digest, encode, queue as full_queue, save, validate_names
from routing26 import MENU, PROBES, route

BASE = HERE / "baseline"
BASE_HASH = "93f4e50ef0276596ee79fc6ef1800dcb3d2b2a365aaee151f7de48041715d68f"
NEW = {"next-" + t: module for module in (logic26, project26) for t in module.TASKS}
RETEST = prior.SUITES["all"]
SUITES = dict(retest=RETEST, full=list(NEW), all=[*RETEST, *NEW],
              original=prior.SUITES["original"], previous=prior.SUITES["previous"],
              plus=prior.SUITES["full"], sample=[t for t in prior.NEW if t.endswith("2")])
IMPACT = [*prior.IMPACT, "next-review2", "next-async2", "next-proof1", "next-repo1",
          "next-proof3", "next-simple1"]


def suite(task):
    if task in PROBES:
        return "probe"
    if task in NEW:
        return "full"
    return "plus" if task in prior.NEW else prior.suite(task)


def question(task):
    if task in PROBES:
        return PROBES[task][0]
    if task in NEW:
        return NEW[task].question(task[5:])
    return prior.question(task)


def expected(task):
    if task in PROBES:
        return PROBES[task][1]
    if task in NEW:
        return NEW[task].NEEDED[task[5:]]
    return prior.expected(task)


def tool_rules(keys):
    menu = "，".join(f"{k} {MENU[k]}" for k in keys)
    return ("只据所附材料作答。需要时本会话仅可调用一次 read_guides，pages 传所需代号的非空去重数组。"
            "禁止联网、读文件或声称已执行检查。可补读 " + menu)


class Book:
    def __init__(self, config):
        self.config = config
        self.text = {t: question(t) for t in config["tasks"]}
        manifest = (BASE / "manifest.json").read_bytes()
        if digest(manifest) != BASE_HASH:
            raise ValueError("unexpected R25 manifest")
        files = decode(manifest.decode())["files"]
        self.guides, self.hashes = {}, {}
        self.stamps = {}
        for key, path in PACKAGE.items():
            frozen = BASE / FROZEN[key].name
            for arm, source in (("B", frozen), ("C", path)):
                raw = source.read_bytes()
                name = source.relative_to(ROOT).as_posix()
                self.hashes[name] = digest(raw)
                if arm == "B" and files[source.name] != dict(source=path.relative_to(ROOT).as_posix(),
                                                            sha256=digest(raw)):
                    raise ValueError("changed R25 baseline")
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

    def offered(self, row):
        """A tool can return only relevant non-preloaded pages owned by this arm."""
        if row["mode"] != "demand" or self.config["reader"] != "tool":
            return {}
        catalog = self.available(row["arm"])
        if row["task"] in PROBES:
            return catalog
        _, optional = route(self.text[row["task"]])
        return {k: catalog[k] for k in optional if k in catalog}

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
            name = task.removeprefix("next-").removeprefix("plus-")
            entries = () if arm == "A" else roles(name)
        offered = self.offered(row)
        pages = ()
        if available and task not in PROBES:
            selected = expected(task) if row["mode"] == "fixed" else route(body)[0]
            pages = tuple(k for k in available if k in selected)
        guide = "\n\n".join(self.guides[arm, key] for key in (*entries, *pages))
        intro = tool_rules(offered) if offered else INTRO
        text = "\n\n".join(filter(None, (intro, guide, body, FORMAT))) + "\n"
        return Paper(text, entries, pages, len(guide.encode()), bool(offered))

    def followup(self, row, original, read, feedback):
        arm = row["arm"]
        extra = list(read)
        if (arm, "recheck") in self.guides and "recheck" not in (*extra, *original.pages):
            extra.append("recheck")
        if original.tools:
            feedback = feedback.replace(tool_rules(self.offered(row)), INTRO, 1)
        addition = "".join("\n\n" + self.guides[arm, k] for k in extra)
        return Paper(feedback + addition, original.entries, (*original.pages, *extra),
                     original.guide_bytes + len(addition.encode()), False)


def queue(plan):
    return full_queue({"trials": [r for r in plan["trials"] if not r["reuse_of"]]})


def validate(cfg):
    validate_names(cfg["models"])
    host, tasks, study = cfg["host"], cfg["tasks"], cfg["study"]
    if (type(cfg["quick"]) is not bool or cfg["quick"] and (study == "probe" or cfg["mode"] != "both")
            or study not in ARMS or cfg["mode"] not in MODES or cfg["reader"] not in ("tool", "local")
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
    for n in range(20, 27):
        for p in (HERE.parent / f"r{n}").glob("*.py"):
            if not p.name.startswith("test_"):
                sources[p.relative_to(ROOT).as_posix()] = digest(p.read_bytes())
    sources["baseline"] = BASE_HASH
    for t, text in book.text.items():
        sources["task/" + t] = digest(text.encode())
    identity = digest(encode([cfg, sources]).encode())
    rows, papers, seen = [], {}, {}
    for row in schedule(cfg):
        key = digest(encode([identity, row]).encode())[:20]
        if key in papers:
            raise ValueError("duplicate trial")
        paper = book.opening(row)
        papers[key] = paper
        item = dict(row, id=key, paper=paper.metadata(), reuse_of=None)
        rows.append(item)
        if cfg["quick"]:
            # Prefer fixed even if scheduled later, retaining a complete reference block.
            # Same arm fixes the follow-up policy. Never reuse across repetitions.
            signature = (row["model"], row["repeat"], row["task"], row["arm"],
                         encode(paper.metadata()), encode(book.offered(row)))
            other = seen.setdefault(signature, item)
            if item is not other and papers[other["id"]].text == paper.text:
                source, ref = (item, other) if row["mode"] == "fixed" else (other, item)
                ref["reuse_of"] = source["id"]
    plan = dict(version=26, config=cfg, sources=sources, trials=rows)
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
