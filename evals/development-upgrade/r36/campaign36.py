"""Reissue the same eight blinded R35 prompts in three balanced rounds."""
from bootstrap36 import HERE
import campaign35
from campaign33 import fingerprint
from paper import digest

CELLS = campaign35.CELLS
TASKS = ("literal3", "escaped3")
# Each pair is (menu, first notation). Repeat the four menus in the same
# order with the other notation. Across rounds each prompt visits both halves.
ROUNDS = (
    ((0, 0), (1, 1), (2, 1), (3, 0)),
    ((2, 1), (3, 0), (1, 0), (0, 1)),
    ((1, 0), (0, 1), (3, 1), (2, 0)),
)
REPEATS = len(ROUNDS)
COUNT = REPEATS * len(CELLS) * len(TASKS)


def _schedule(seed):
    turn, offset = divmod(int(seed, 16), len(CELLS))
    menus = CELLS[offset:] + CELLS[:offset]
    for repeat, block in enumerate(ROUNDS, 1):
        for half in range(2):
            for slot, (menu, first) in enumerate(block, 1):
                task = TASKS[(first + half + turn) % 2]
                yield task, menus[menu], repeat, half * len(CELLS) + slot


def build(model, version, revision, seed):
    original, templates = campaign35.build(model, version, revision, seed)
    papers = {(t.row["task"], t.row["cell"]): t for t in templates
              if t.row["task"] in TASKS and t.row["repeat"] == 1}
    if len({t.text for t in papers.values()}) != len(TASKS) * len(CELLS):
        raise ValueError("R36 需要八份不同的三段题输入")

    header = {k: v for k, v in original.items() if k not in ("code", "plan")}
    code = {p.name: digest(p.read_bytes()) for p in HERE.glob("*.py") if not p.name.startswith("test_")}
    header.update(code=fingerprint(code), r35_code=original["code"])
    trials = []
    for task, cell, repeat, position in _schedule(seed):
        paper = papers[task, cell]
        row = dict(paper.row, ordinal=len(trials) + 1, repeat=repeat, position=position)
        del row["id"]
        row["id"] = fingerprint([header, row])[:20]
        trials.append(campaign35.Trial(row, paper.text))
    if len(trials) != COUNT or len({t.row["id"] for t in trials}) != COUNT:
        raise ValueError("R36 发题计划重复或不完整")
    header["plan"] = fingerprint([header, [t.row for t in trials]])
    return header, trials
