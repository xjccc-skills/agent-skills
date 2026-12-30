"""Blind, host-independent trials with separate mechanism and outcome comparisons."""
from dataclasses import replace
from itertools import product

from bootstrap30 import HERE
import materials28 as base
import materials29 as prior
import routing30
from paper import ROOT, decode, digest, encode
from preflight29 import CHECK_TASKS, TOOL_TASKS

BASE = HERE / "baseline"
BASE_HASH = "7973c0dd1604d89957a526a54723dd6694fab35afc580354fe3fc7fdea2c1af5"
ARMS = dict(prior.ARMS, main="ABVWC")
PILOT = [*base.SUITES["focus"], "eng21"]
FORMAT_TASKS = [f"{family}{i}" for family in ("next-simple", "plus-review") for i in range(1, 5)]
ENGINEERING = [t for t in base.IMPACT if t.startswith("eng")]
PROFILES = {
    "check": (), "pilot": ("pilot",), "format": ("format",), "core": ("core",),
    "quick": ("focus",), "main": ("main",), "impact": ("impact",),
    "controls": ("length", "topic"), "read": ("open", "guarded", "noise", "transfer"),
    "transfer": ("transfer",),
    "full": ("main", "impact", "open", "guarded", "noise", "transfer"),
    "all": ("focus", "core", "main", "impact", "length", "topic", "open", "guarded", "noise", "transfer"),
}
PROBES = {"tools", "open", "guarded", "noise"}
IMPACTS = {"impact", "length", "topic"}


def needs_tools(run):
    return (run["reader"] == "tool" or
            bool(set(PROFILES[run["profile"]]) & (PROBES | {"transfer"})))


def stages(run):
    common, profile = run["common"], run["profile"]
    if profile == "format" and common["host"] != "codex":
        raise ValueError("native schema experiment requires Codex")
    if profile in ("check", "format") and run["reader"] == "tool":
        raise ValueError("choose a development profile or read for tool trials")
    tasks = dict(check=CHECK_TASKS, tools=TOOL_TASKS, pilot=PILOT, core=prior.CORE, format=FORMAT_TASKS,
                 focus=base.SUITES["focus"], main=base.SUITES["all"], transfer=ENGINEERING)
    prefix = ("check", "tools") if needs_tools(run) else ("check",)
    for stage in (*prefix, *PROFILES[profile]):
        probe = stage in PROBES
        study = "probe" if probe else "impact" if stage in IMPACTS else "main"
        reader = "tool" if probe or stage == "transfer" else run["reader"]
        mode = "demand" if probe else "fixed" if stage in ("check", "format") else "both"
        if stage in ("check", "format", "length", "topic"):
            reader = "local"
        cohort = tasks.get(stage, list(base.PROBES) if probe else base.IMPACT)
        cfg = dict(common, stage=stage, study=study, tasks=cohort, mode=mode, reader=reader,
                   seed=digest(encode([run["seed"], stage]).encode())[:16],
                   repeats=1 if stage in prefix else run["rounds"], guarded=stage == "guarded",
                   quick=False, retry=run["retry"] and not probe and stage not in ("check", "format", "length", "topic", "transfer"))
        base.validate(cfg)
        yield cfg


def cells(cfg):
    stage = cfg["stage"]
    if stage == "pilot":
        return [("demand", "A"), ("fixed", "C"), ("demand", "C")]
    arms = {"check": "A", "format": "ABC", "transfer": "C"}.get(stage)
    return list(product(base.MODES[cfg["mode"]], arms or ARMS[cfg["study"]]))


def budget(run):
    first = attempts = 0
    for cfg in stages(run):
        n = len(cells(cfg)) * len(cfg["tasks"]) * cfg["repeats"]
        first += n
        attempts += n * (1 + cfg["retry"])
        print(cfg["stage"], "per model:", n, "first,", n * (1 + cfg["retry"]), "max attempts")
    return first, attempts


def schedule(cfg):
    """Cycle positions across tasks, models and repeats, reversing across complete cycles."""
    options = cells(cfg)
    for i, model in enumerate(cfg["models"]):
        for r in range(cfg["repeats"]):
            for j, task in enumerate(cfg["tasks"]):
                n = len(options)
                offset = int(cfg["seed"], 16) + i + j + r
                order = options if (i + j // n + r // n) % 2 == 0 else options[::-1]
                for p in range(n):
                    mode, arm = order[(p + offset) % n]
                    yield dict(model=model, task=task, repeat=r + 1, mode=mode, arm=arm, position=p + 1, block=1)


def _baseline(book):
    raw = (BASE / "manifest.json").read_bytes()
    if digest(raw) != BASE_HASH:
        raise ValueError("changed R29 manifest")
    manifest = decode(raw.decode())

    def frozen(key, name):
        path = BASE / name
        data = path.read_bytes()
        if digest(data) != manifest[key]:
            raise ValueError("changed R29 materials")
        book.hashes[path.relative_to(ROOT).as_posix()] = manifest[key]
        return data.decode()

    for key in base.PACKAGE:
        book.guides["W", key] = frozen(key, base.FROZEN[key].name).strip()
    return decode(frozen("routes", "routes.json"))


class Book(prior.Book):
    def __init__(self, cfg):
        super().__init__(cfg)
        if cfg["study"] == "main":
            frozen = _baseline(self)
            for task in self.text:
                item = frozen[task]
                route = routing30.Selection(item["level"], *(tuple(item[k]) for k in ("entries", "pages", "optional")))
                self.choices["V", task] = self.choices["W", task] = route
        for task, text in self.text.items():
            self.choices["C", task] = routing30.select(text)
        if cfg["stage"] == "topic":
            for arm, key in base.REMOVED.items():
                self.guides[arm, key] = self.guides["C", key]
        if cfg["stage"] == "transfer":
            self._transfer()

    def _transfer(self):
        # Put the six public contracts in one manual. Neither reference edits nor test data move.
        sections = []
        for task, text in self.text.items():
            intro, body = text.split("## 契约", 1)
            contract, rest = body.split("## 工作树与样例", 1)
            sections.append(intro.splitlines()[0] + contract)
            self.text[task] = (intro + "按下发的项目手册中同名契约修复。缺少手册时请在本会话补读。"
                              "\n\n## 工作树与样例" + rest)
        self.guides["C", "handoff"] += "\n\n" + "\n\n".join(sections)

    def choice(self, row):
        arm = row["arm"]
        return self.choices[arm if arm in ("B", "V", "W") else "C", row["task"]]

    def offered(self, row):
        stage = self.config["stage"]
        if stage == "noise":
            return routing30.distractors(row["task"], self.available(row["arm"]), self.config["seed"])
        if stage == "transfer" and row["mode"] == "demand":
            catalog = self.available(row["arm"])
            return {key: catalog[key] for key in catalog if key not in self.choice(row).pages or key == "handoff"}
        return super().offered(row)

    def opening(self, row):
        stage = self.config["stage"]
        if stage == "format":
            original = super().opening(dict(row, arm="A"))
            if row["arm"] == "B":
                text = original.text.removesuffix(base.FORMAT + "\n") + (
                    "只交 JSON，恰含对象 answer 及布尔值 ready（答卷是否完整正确，非放行决定）。\n")
                return replace(original, text=text)
            return original
        paper = super().opening(row)
        if stage == "transfer" and row["mode"] == "demand" and "handoff" in paper.pages:
            appendix = "\n\n" + self.guides["C", "handoff"]
            if paper.text.count(appendix) != 1:
                raise ValueError("cannot separate the public contract")
            paper = replace(paper, text=paper.text.replace(appendix, ""),
                            pages=tuple(p for p in paper.pages if p != "handoff"),
                            guide_bytes=paper.guide_bytes - len(appendix.encode()))
        if stage == "length" and row["arm"] != "C":
            full = super().opening(dict(row, arm="C"))
            size = full.guide_bytes - paper.guide_bytes
            if size < 0:
                raise ValueError("unexpected control length")
            # Match UTF-8 byte count only, never claim token equality.
            paper = replace(paper, text=(" . " * (size // 3) + " " * (size % 3)) + paper.text,
                            guide_bytes=full.guide_bytes)
        return paper

    def followup(self, row, original, read, feedback):
        from diagnostics30 import public_feedback
        return super().followup(row, original, read, public_feedback(feedback))


def build(cfg):
    base.validate(cfg)
    book = Book(cfg)
    files = prior.sources(book)
    files["r29_manifest"] = BASE_HASH
    for path in HERE.glob("*.py"):
        if not path.name.startswith("test_"):
            files[path.relative_to(ROOT).as_posix()] = digest(path.read_bytes())
    identity = digest(encode([cfg, files]).encode())
    papers, trials = {}, []
    for row in schedule(cfg):
        key = digest(encode([identity, row]).encode())[:20]
        if key in papers:
            raise ValueError("duplicate trial")
        paper = book.opening(row)
        papers[key] = paper
        trials.append(dict(row, id=key, paper=paper.metadata(), reuse_of=None))
    plan = dict(version=30, config=cfg, sources=files, trials=trials)
    plan["fingerprint"] = digest(encode(plan).encode())
    return plan, book, papers
