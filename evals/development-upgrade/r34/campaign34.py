"""Three papers, four frozen material sets, two independently signed passes."""
from bootstrap34 import HERE
import campaign33
import evidence33
import evidence34
from paper import digest
import routing30

CELLS = ("bare", "review_demand", "without_demand", "all_demand")
COUNT = len(CELLS) * len(evidence34.TASKS) * 2


class Trial(campaign33.Trial):
    def score(self, reply):
        if reply.status != "ok":
            return super().score(reply)  # Transport failure, no grade.
        return evidence34.grade(self.row["task"], reply.raw)


def _papers(templates):
    original = evidence33.public("new-review2")
    route = routing30.select(original)
    base = {t.row["cell"]: t for t in templates
            if t.row["task"] == "new-review2" and t.row["repeat"] == 1}
    for task in evidence34.TASKS:
        body = evidence34.public(task)
        if routing30.select(body) != route:
            raise ValueError("题面改变了按需选页")
        for cell in CELLS:
            template = base[cell]
            if template.text.count(original) != 1:
                raise ValueError("原题无法唯一定位")
            text = template.text.replace(original, body)
            fields = {k: template.row[k] for k in ("mode", "arm", "level", "entries", "pages", "guide_bytes")}
            yield (task, cell), Trial(dict(fields, task=task, cell=cell, prompt_bytes=len(text.encode()),
                                            body_sha256=digest(body.encode()), input_sha256=digest(text.encode())), text)


def build(model, version, revision, seed):
    # Reuse the exact R33 host validation and menus. Only the task body is substituted.
    original, templates = campaign33.build(model, version, revision, seed)
    code = {f.name: digest(f.read_bytes()) for f in HERE.glob("*.py") if not f.name.startswith("test_")}
    header = {k: v for k, v in original.items() if k not in ("plan", "code")}
    header.update(code=campaign33.fingerprint(code), parent_code=original["code"])
    papers = dict(_papers(templates))
    if COUNT != 24 or len({p.text for p in papers.values()}) != COUNT // 2:
        raise ValueError("试卷数量或独立输入数量异常")
    trials = []
    for repeat in (1, 2):
        for index, task in enumerate(evidence34.TASKS):
            offset = (int(seed, 16) + index) % len(CELLS)
            order = CELLS[offset:] + CELLS[:offset]
            if repeat == 2:
                order = order[::-1]
            for position, cell in enumerate(order, 1):
                paper = papers[task, cell]
                row = dict(paper.row, ordinal=len(trials) + 1, repeat=repeat, position=position)
                row["id"] = campaign33.fingerprint([header, row])[:20]
                trials.append(Trial(row, paper.text))
    if len({t.row["id"] for t in trials}) != COUNT:
        raise ValueError("发题计划重复或不完整")
    header["plan"] = campaign33.fingerprint([header, [t.row for t in trials]])
    return header, trials
