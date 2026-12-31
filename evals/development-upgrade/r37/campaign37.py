"""Matched repair attempts with one preselected material set per isolated session."""
from dataclasses import dataclass
import re

from bootstrap37 import HERE
from campaign33 import fingerprint
from materials28 import FORMAT, OWNER, PACKAGE
import native31
import native32
from paper import INTRO, SKILLS, digest
import repairs37
import routing30

DELIVERY, REVIEW, TEAM = SKILLS
MENUS = {"bare": (), "review_demand": (REVIEW,), "without_demand": (DELIVERY, TEAM), "all_demand": SKILLS}
CELLS = tuple(MENUS)
TASKS = repairs37.TASKS
REPEATS = 2
COUNT = len(TASKS) * len(CELLS) * REPEATS


@dataclass(frozen=True)
class Trial:
    row: dict
    text: str

    def score(self, reply):
        if reply.status != "ok":
            return dict(status="error", ready=None, complete=None, checks=[], failures=[])
        return repairs37.grade(self.row["task"], reply.raw)


def _schedule(seed):
    # Cycle through tasks. Reverse each task's four menus on its second visit
    # to the block so every material comparison changes order within that task.
    turn, shift = divmod(int(seed, 16), len(CELLS))
    size = COUNT // REPEATS
    for repeat in (1, 2):
        for i in range(size):
            task = TASKS[(i + turn) % len(TASKS)]
            block, offset = divmod(i, len(TASKS))
            if repeat == 2:
                block = len(CELLS) - 1 - block
            slot = block * len(TASKS) + offset
            yield task, CELLS[(slot + shift) % len(CELLS)], repeat, i + 1


def _paper(body, cell):
    choice = routing30.select(body)
    # Fixed experimental menus, with the same demand excerpts and page owners as R35/R36.
    entries = MENUS[cell]
    pages = [k for k in choice.pages if OWNER[k] in entries]
    excerpts = [PACKAGE[k].read_text(encoding="utf-8").strip().split("\n## ", 1)[0].strip() for k in entries]
    excerpts.extend(PACKAGE[k].read_text(encoding="utf-8").strip() for k in pages)
    guide = "\n\n".join(excerpts)
    prompt = "\n\n".join(filter(None, (INTRO, guide, body, FORMAT))) + "\n"
    fields = dict(mode="demand", level=choice.level, entries=list(entries), pages=pages,
                  guide_bytes=len(guide.encode()), prompt_bytes=len(prompt.encode()),
                  input_sha256=digest(prompt.encode()), body_sha256=digest(body.encode()))
    return fields, prompt


def build(model, version, revision, seed):
    if (not all(isinstance(v, str) for v in (model, version, revision, seed))
            or not native31.MODEL.fullmatch(model) or not native31.VERSION.fullmatch(version)
            or not re.fullmatch("[0-9a-f]{40}", revision) or not re.fullmatch("[0-9a-f]{16}", seed)):
        raise ValueError("R37 批次标识无效")
    code = {f"r{n}/{p.name}": digest(p.read_bytes()) for n in range(20, 38)
            for p in (HERE.parent / f"r{n}").glob("*.py") if not p.name.startswith("test_")}
    header = dict(model=model, version=version, revision=revision, seed=seed, code=fingerprint(code),
                  strategy=native32.STRATEGY, effort="low")
    papers = {}
    for task in TASKS:
        body = repairs37.public(task)
        starter_hash = fingerprint(repairs37.starter(task))
        for cell in CELLS:
            fields, prompt = _paper(body, cell)
            papers[task, cell] = dict(fields, starter_sha256=starter_hash), prompt
    if len({text for _, text in papers.values()}) != COUNT // 2:
        raise ValueError("R37 分组材料意外重合")
    trials = []
    for task, cell, repeat, position in _schedule(seed):
        base, text = papers[task, cell]
        row = dict(base, ordinal=len(trials) + 1, task=task, cell=cell, repeat=repeat, position=position)
        row["id"] = fingerprint([header, row])[:20]
        trials.append(Trial(row, text))
    if len({t.row["id"] for t in trials}) != COUNT:
        raise ValueError("R37 签发计划不完整")
    header["plan"] = fingerprint([header, [t.row for t in trials]])
    return header, trials
