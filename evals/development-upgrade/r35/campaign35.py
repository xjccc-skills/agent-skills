"""Four matched inputs per menu, then two independent repeats of the three-blank case."""
from bootstrap35 import HERE
import campaign33
import campaign34
import evidence34
import evidence35
from paper import digest
import routing30

CELLS = campaign34.CELLS
COUNT = 24
# Each four-trial block visits every paper and every menu once. Across the
# four blocks each (paper, menu) occurs once and each paper and each menu occupies all four slots.
# Numbers index TASKS and the seed-rotated CELLS, respectively.
BLOCKS = (
    ((0, 0), (1, 2), (2, 3), (3, 1)),
    ((1, 1), (0, 3), (3, 2), (2, 0)),
    ((2, 2), (3, 0), (0, 1), (1, 3)),
    ((3, 3), (2, 1), (1, 0), (0, 2)),
)


class Trial(campaign33.Trial):
    def score(self, reply):
        if reply.status != "ok":
            return super().score(reply)
        return evidence35.grade(self.row["task"], reply.raw)


def _schedule(seed):
    offset = int(seed, 16) % len(CELLS)
    menus = CELLS[offset:] + CELLS[:offset]
    for block in BLOCKS:
        for position, (paper, menu) in enumerate(block, 1):
            task = evidence35.TASKS[paper]
            yield task, menus[menu], 1, position
    # Each menu sees the opposite representation first on the repeat.
    # Each block visits all four menus, leaving at least four trials between identical prompts.
    repeats = (((3, 2), (1, 1), (3, 3), (1, 0)), ((1, 3), (3, 0), (1, 2), (3, 1)))
    for block in repeats:
        for position, (paper, menu) in enumerate(block, 1):
            yield evidence35.TASKS[paper], menus[menu], 2, position


def build(model, version, revision, seed):
    # The R34 transfer prompt is the unchanged literal-three control.
    original, templates = campaign34.build(model, version, revision, seed)
    header = {key: value for key, value in original.items() if key not in ("code", "plan")}
    code = {p.name: digest(p.read_bytes()) for p in HERE.glob("*.py") if not p.name.startswith("test_")}
    header.update(code=campaign33.fingerprint(code), baseline_code=original["code"])
    base = {t.row["cell"]: t for t in templates if t.row["task"] == "transfer34" and t.row["repeat"] == 1}
    original_body = evidence34.public("transfer34")
    route = routing30.select(original_body)
    trials = []
    for task, cell, repeat, position in _schedule(seed):
        template = base[cell]
        body = evidence35.public(task)
        if routing30.select(body) != route or template.text.count(original_body) != 1:
            raise ValueError("R35 题面或按需选页发生意外变化")
        text = template.text.replace(original_body, body)
        row = dict(template.row, task=task, repeat=repeat, position=position, ordinal=len(trials) + 1,
                   prompt_bytes=len(text.encode()), input_sha256=digest(text.encode()),
                   body_sha256=digest(body.encode()))
        del row["id"]
        row["id"] = campaign33.fingerprint([header, row])[:20]
        trials.append(Trial(row, text))
    if (len(trials) != COUNT or len({t.row["id"] for t in trials}) != COUNT
            or len({t.text for t in trials}) != 16):
        raise ValueError("R35 签发数量、题面或输入组合异常")
    header["plan"] = campaign33.fingerprint([header, [t.row for t in trials]])
    return header, trials
