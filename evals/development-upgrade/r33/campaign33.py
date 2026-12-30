"""Counterbalanced repetitions of six frozen material combinations, with no arm labels sent."""
from dataclasses import dataclass
import re

from bootstrap33 import HERE
import campaign31
import evidence33
import grade32
import native31
import native32
from paper import digest
import routing30

# R32 ordinals 4, 5, 6, 16, 20, 18. Stage is essential: the C arms differ.
CELLS = {
    "bare": ("pilot", "demand", "A"),
    "review_fixed": ("pilot", "fixed", "C"),
    "review_demand": ("pilot", "demand", "C"),
    "without_fixed": ("impact", "fixed", "R"),
    "without_demand": ("impact", "demand", "R"),
    "all_demand": ("impact", "demand", "C"),
}
REPEATS = 2
COUNT = len(CELLS) * len(evidence33.TASKS) * REPEATS
fingerprint = campaign31.fingerprint


@dataclass(frozen=True)
class Trial:
    row: dict
    text: str

    def score(self, reply):
        if reply.status != "ok":
            return dict(status="error", compliant=None, complete=None, ready=None,
                        false_ready=None, metrics={}, failures=[], details=[])
        return evidence33.grade(self.row["task"], reply.raw)


def _materials(model, version, revision, seed):
    old = evidence33.TASKS[0]
    blocks = (("pilot", old), ("impact", old))
    # Reuse the exact local R31/R32 prompt assembler. Its check paper is never scheduled.
    source, templates = campaign31.build(model, version, revision, seed, blocks)
    lookup = {(t.block[0], t.row["mode"], t.row["arm"]): t.paper for t in templates if t.block in blocks}
    original = evidence33.public(old)
    route = routing30.select(original)
    papers = {}
    for task in evidence33.TASKS:
        body = evidence33.public(task)
        if routing30.select(body) != route:
            raise ValueError("新旧题的按需选页不一致")
        for cell, key in CELLS.items():
            paper = lookup[key]
            if paper.tools or paper.text.count(original) != 1:
                raise ValueError("原题无法独立替换")
            prefix, suffix = paper.text.split(original)
            text = prefix + body + suffix
            fields = dict(task=task, cell=cell, mode=key[1], arm=key[2], level=route.level,
                          entries=list(paper.entries), pages=list(paper.pages), guide_bytes=paper.guide_bytes,
                          prompt_bytes=len(text.encode()), input_sha256=digest(text.encode()),
                          body_sha256=digest(body.encode()))
            papers[task, cell] = fields, text
    if len({f["input_sha256"] for f, _ in papers.values()}) != len(papers):
        raise ValueError("不同材料组合产生了相同输入")
    return source, papers


def build(model, version, revision, seed):
    if (not all(isinstance(v, str) for v in (model, version, revision, seed))
            or not native31.MODEL.fullmatch(model) or not native31.VERSION.fullmatch(version)
            or not re.fullmatch("[a-f0-9]{40}", revision) or not re.fullmatch("[a-f0-9]{16}", seed)):
        raise ValueError("批次元数据无效")
    source, papers = _materials(model, version, revision, seed)
    files = {f.name: digest(f.read_bytes()) for f in HERE.glob("*.py") if not f.name.startswith("test_")}
    header = dict(model=model, version=version, revision=revision, seed=seed, effort="low",
                  strategy=native32.STRATEGY, source=source, code=fingerprint(files))
    trials = []
    cells = list(CELLS)
    for repeat in range(1, REPEATS + 1):
        for j, task in enumerate(evidence33.TASKS):
            offset = (int(seed, 16) + j * 3) % len(cells)
            order = cells[offset:] + cells[:offset]
            if repeat == 2:
                order.reverse()
            for position, cell in enumerate(order, 1):
                fields, text = papers[task, cell]
                row = dict(fields, ordinal=len(trials) + 1, repeat=repeat, position=position)
                row["id"] = fingerprint([header, row])[:20]
                trials.append(Trial(row, text))
    if len({t.row["id"] for t in trials}) != COUNT:
        raise ValueError("发题计划重复或不完整")
    header["plan"] = fingerprint([header, [t.row for t in trials]])
    return header, trials


def evaluate(trial, receipt, version):
    # The same transport gate is used on collection and offline replay.
    score, event = grade32.evaluate(trial, receipt, version)
    return dict(trial.row, **score, elapsed_ns=receipt["ns"]), event
