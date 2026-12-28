"""Build blind papers. Only fixed loading and the probe control can see target pages."""
import csv
import re
import secrets

from bootstrap28 import HERE
import materials27 as prior
import routing27
import routing28
import tasks28
from grading27 import SCRIPT
from materials23 import FORMAT
from materials24 import FROZEN, MODES, PACKAGE, Paper, roles
from materials25 import ARMS, OWNER, REMOVED, revision, schedule
from materials26 import tool_rules
from paper import ROOT, SKILLS, INTRO, decode, digest, encode, save, validate_names
from routing28 import PROBES

BASE = HERE / "baseline"
BASE_HASH = "e09fc112841e217ceda67a5a9c98ff822685191e51685cebb53cbffc18dbaf6c"
RETEST = prior.SUITES["all"]
NEW = [*tasks28.NEW, *tasks28.ENGINEERING]
SUITES = dict(retest=RETEST, full=NEW, all=[*RETEST, *NEW], focus=prior.SUITES["focus"],
              engineering=[*prior.ENGINEERING, *tasks28.ENGINEERING], edge=list(tasks28.NEW),
              projects=list(tasks28.ENGINEERING), hard=prior.NEW, legacy=prior.ENGINEERING,
              **{k: prior.SUITES[k] for k in ("original", "previous", "plus", "next", "sample")})
IMPACT = [*prior.IMPACT, "edge-review1", "edge-money1", "edge-async1", "eng13", "eng17", "eng21"]


def suite(task):
    if task in PROBES:
        return "probe"
    if task in NEW:
        return "projects" if task in tasks28.ENGINEERING else "edge"
    old = prior.suite(task)
    return {"full": "hard", "engineering": "legacy"}.get(old, old)


def question(task):
    if task in PROBES:
        return PROBES[task][0]
    return tasks28.question(task) if task in NEW else prior.question(task)


def expected(task):
    if task in PROBES:
        return PROBES[task][1]
    return tasks28.pages(task) if task in NEW else prior.expected(task)


def probe_text(task, text, arm):
    instruction = "只考虑当前请求，自行判断需读哪些专题。"
    if arm == "P":
        keys = expected(task)
        instruction = ("必须一次读取 " + "、".join(keys) + "，不要读取其他页。" if keys else "禁止读页。")
    return (text + "\n\n" + instruction + "本题只核对专题选择，不提交开发成果。"
            "answer 为所需专题代号到该页末尾本批校验码的对象，无需读页时交空对象。")


class Book(prior.Book):
    def __init__(self, config):
        self.config = config
        self.text = {t: question(t) for t in config["tasks"]}
        # Compute both routers against the same visible prose, before adding any instructions.
        self.choices = {(arm, t): router.select(text) for t, text in self.text.items()
                        for arm, router in (("B", routing27), ("C", routing28))}
        manifest = (BASE / "manifest.json").read_bytes()
        if digest(manifest) != BASE_HASH:
            raise ValueError("unexpected R27 manifest")
        files = decode(manifest.decode())["files"]
        self.guides, self.hashes, self.stamps = {}, {}, {}
        for key, path in PACKAGE.items():
            frozen = BASE / FROZEN[key].name
            for arm, source in (("B", frozen), ("C", path)):
                raw = source.read_bytes()
                self.hashes[source.relative_to(ROOT).as_posix()] = digest(raw)
                if arm == "B" and files[source.name] != dict(source=path.relative_to(ROOT).as_posix(),
                                                            sha256=digest(raw)):
                    raise ValueError("changed R27 baseline")
                self.guides[arm, key] = raw.decode().strip()
            for arm, removed in REMOVED.items():
                if OWNER[key] != removed:
                    self.guides[arm, key] = self.guides["C", key]
        if config["study"] == "probe":
            for key in routing28.MENU:
                code = digest(encode([config["seed"], key]).encode())[:12]
                self.stamps[key] = code
                for arm in ARMS["probe"]:
                    self.guides[arm, key] = self.guides["C", key] + "\n本批校验码 " + code

    def choice(self, row):
        return self.choices["B" if row["arm"] == "B" else "C", row["task"]]

    def offered(self, row):
        if row["mode"] != "demand" or self.config["reader"] != "tool":
            return {}
        catalog = self.available(row["arm"])
        route = self.choice(row)
        if row["task"] in PROBES:
            if not self.config["guarded"]:
                return catalog
            keys = (*route.pages, *route.optional)[:2]
        else:
            keys = route.optional
        return {key: catalog[key] for key in keys if key in catalog}

    def entry_text(self, row, entries):
        parts = (self.guides[row["arm"], k] for k in entries)
        if row["mode"] == "demand":
            parts = (s.split("\n## ", 1)[0].strip() for s in parts)
        return "\n\n".join(parts)

    def entries(self, row):
        task, arm = row["task"], row["arm"]
        if arm == "A" or task in PROBES:
            return ()
        if self.config["study"] == "impact":
            return tuple(k for k in SKILLS if (arm, k) in self.guides)
        if row["mode"] == "demand":
            return self.choice(row).entries
        return roles("repo1" if task in SUITES["engineering"] else task.split("-")[-1])

    def opening(self, row):
        task, arm = row["task"], row["arm"]
        body, pages = self.text[task], ()
        catalog = self.available(arm)
        if task in PROBES:
            body = probe_text(task, body, arm)
        elif catalog:
            selected = expected(task) if row["mode"] == "fixed" else self.choice(row).pages
            pages = tuple(k for k in catalog if k in selected)
        entries = self.entries(row)
        guide = "\n\n".join(filter(None, (self.entry_text(row, entries), *(catalog[k] for k in pages))))
        offered = self.offered(row)
        text = "\n\n".join(filter(None, (tool_rules(offered) if offered else INTRO, guide, body, FORMAT)))
        return Paper(text + "\n", entries, pages, len(guide.encode()), bool(offered))


def validate(cfg):
    validate_names(cfg["models"])
    host, tasks, study = cfg["host"], cfg["tasks"], cfg["study"]
    if study not in ARMS or cfg["mode"] not in MODES or cfg["reader"] not in ("tool", "local"):
        raise ValueError("invalid study, mode or reader")
    if (type(tasks) is not list or not tasks or not all(isinstance(t, str) for t in tasks)
            or len(set(tasks)) != len(tasks) or not set(tasks) <= set(PROBES if study == "probe" else SUITES["all"])):
        raise ValueError("choose distinct tasks from the same study")
    if (type(cfg["repeats"]) is not int or cfg["repeats"] < 1 or not re.fullmatch("[a-f0-9]{16}", cfg["seed"])
            or any(type(cfg[k]) is not bool for k in ("guarded", "quick", "retry"))):
        raise ValueError("invalid schedule or study flags")
    if cfg["quick"] and (study == "probe" or cfg["mode"] != "both"):
        raise ValueError("quick requires both loading modes on development tasks")
    if cfg["guarded"] and study != "probe":
        raise ValueError("only probes support guarded menus")
    if study == "probe" and (cfg["mode"] != "demand" or cfg["reader"] != "tool" or cfg["retry"]
                             or not any(PROBES[t][1] for t in tasks)):
        raise ValueError("a probe needs a positive read control, demand mode, tools and no retries")
    if host not in ("manual", "command", "ollama", "codex") or host == "manual" and cfg["retry"]:
        raise ValueError("invalid host or retry setting")
    if cfg["reader"] == "tool" and (host not in ("codex", "ollama") or cfg["mode"] == "fixed"):
        raise ValueError("native tool support and demand mode required")
    if cfg["effort"] is not None and (host != "codex" or not re.fullmatch(r"[a-z0-9_-]{1,32}", cfg["effort"])):
        raise ValueError("invalid effort")
    limit = cfg["max_output"]
    if type(limit) is not int or not 0 < limit < 16384 or host != "ollama" and limit != 2048:
        raise ValueError("invalid output budget")


def build(cfg):
    validate(cfg)
    book = Book(cfg)
    sources = dict(book.hashes)
    for n in range(20, 29):
        for p in (HERE.parent / f"r{n}").glob("*.py"):
            if not p.name.startswith("test_"):
                sources[p.relative_to(ROOT).as_posix()] = digest(p.read_bytes())
    sources[SCRIPT.relative_to(ROOT).as_posix()] = digest(SCRIPT.read_bytes())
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
    plan = dict(version=28, config=cfg, sources=sources, trials=rows)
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
        csv.writer(stream).writerows(prior.queue(plan))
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
        if list(csv.reader(stream)) != list(prior.queue(plan)):
            raise ValueError("changed queue")
    for key, paper in papers.items():
        if (out / "papers" / (key + ".md")).read_bytes() != paper.text.encode():
            raise ValueError("changed paper")
    return plan, book, papers
