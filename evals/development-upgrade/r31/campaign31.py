"""Freeze comparison units and reuse the strict scorer for initial and offline runs."""
from dataclasses import dataclass
import re

from bootstrap31 import HERE
from materials24 import Paper
import materials30 as m
import native31
from paper import digest, encode
import records23
import scoring30
import transport31

CHECK = ("check", "next-simple2")
BLOCKS = (("pilot", "plus-money2"), ("pilot", "new-review2"), ("pilot", "plus-review3"),
          ("pilot", "eng21"), ("impact", "new-review2"))
CELLS = {"check": {("fixed", "A")}, "pilot": {("demand", "A"), ("fixed", "C"), ("demand", "C")},
         "impact": {(mode, arm) for mode in ("fixed", "demand") for arm in "CDRT"}}


def fingerprint(data):
    return digest(encode(data).encode())


@dataclass(frozen=True)
class Trial:
    book: m.Book
    row: dict
    paper: Paper

    @property
    def block(self):
        return self.book.config["stage"], self.row["task"]

    def score(self, reply):
        data = scoring30.trial(self.book, self.row, self.paper, lambda *_: (reply, []))
        return dict(data, stage=self.block[0], retry_unissued=0)


def build(model, version, revision, seed, blocks):
    if (not native31.MODEL.fullmatch(model) or not native31.VERSION.fullmatch(version)
            or not re.fullmatch("[a-f0-9]{40}", revision) or not re.fullmatch("[a-f0-9]{16}", seed)):
        raise ValueError("试验标识无效")
    sources = {p.name: digest(p.read_bytes()) for p in HERE.glob("*.py") if not p.name.startswith("test_")}
    common = dict(host="codex", models=[model], version=version, revision=revision, code=fingerprint(sources),
                  reader="local", repeats=1, guarded=False, quick=False, retry=False, effort="low", max_output=2048)
    trials, plans = [], []
    for stage in CELLS:
        tasks = [task for s, task in (CHECK, *blocks) if s == stage]
        if not tasks:
            continue
        cfg = dict(common, stage=stage, study="impact" if stage == "impact" else "main", tasks=tasks,
                   mode="fixed" if stage == "check" else "both", seed=fingerprint([seed, stage])[:16])
        plan, book, papers = m.build(cfg)
        plans.append(plan["fingerprint"])
        if set(m.cells(cfg)) != CELLS[stage] or len(papers) != len(tasks) * len(CELLS[stage]):
            raise ValueError("分组计划已变化")
        for row in plan["trials"]:
            paper = papers[row["id"]]
            if paper.tools or row["reuse_of"] is not None:
                raise ValueError("首答必须逐题独立")
            trials.append(Trial(book, row, paper))
    return fingerprint(plans), trials


def evaluate(trial, receipt, version):
    if (not isinstance(receipt, dict) or receipt.keys() != {"ns", "failure", "saved"} or type(receipt["ns"]) is not int
            or receipt["ns"] < 0 or receipt["failure"] not in native31.FAILURES):
        raise ValueError("回执结构无效")
    saved = receipt["saved"]
    result = transport31.replay(saved, version)
    if result["reason"] == "invalid_record" or receipt["failure"] and not saved["returncode"]:
        raise ValueError("事件证据无效")
    usage = result["usage"] or dict.fromkeys(records23.COUNTERS)
    reply = records23.Reply(result["raw"], result["status"], usage, receipt["ns"], result["diag"])
    score = trial.score(reply)
    score["reason"] = receipt["failure"] or result["reason"]
    safe = dict(id=trial.row["id"], events=saved["events"], returncode=saved["returncode"],
                ns=receipt["ns"], reason=score["reason"])
    return score, safe
