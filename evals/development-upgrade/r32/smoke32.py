"""Offline-only fixtures. Archived event shapes carry synthetic texts, never private answers."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from bootstrap32 import HERE
import campaign31 as c
import journal31
import origin32
from paper import decode, encode
from records23 import dispatch_lock, load
from test_runner28 import answer
from test_transport31 import START, ANSWER, END, stream
import transport31


def fixture(base):
    status = load(HERE / "history" / "status.json")
    meta = {key: status[key] for key in ("model", "version", "revision", "seed", "plan")}
    meta["parent"] = None
    plan, trials = c.build(meta["model"], meta["version"], meta["revision"], meta["seed"], c.BLOCKS)
    if plan != meta["plan"]:
        raise ValueError("模拟计划不匹配")
    private = base / "private"
    private.mkdir(parents=True)
    with dispatch_lock(private):
        folder = private / "round-0001"
        folder.mkdir()
        journal31.store(folder / "plan.json", meta)
        evidence = [meta]
        for i, event in enumerate(load(HERE / "history" / "events.json")):
            trial = trials[i]
            key = event["id"]
            saved = dict(events=event["events"], returncode=event["returncode"], answer=answer(trial.row["task"]))
            record = dict(id=key, receipt=dict(ns=event["ns"], failure="", saved=saved))
            journal31.store(folder / f"{i}.issued", key)
            journal31.store(folder / f"{i}.json", record)
            evidence.extend((key, record))
        journal31.store(folder / "root.json", c.fingerprint(evidence))
    original = origin32.inspect(base)
    (base / "R31-Review.json").write_text(encode(original.review), encoding="utf-8")
    return original


class Synthetic:
    def __init__(self, original):
        self.original = original
        self.calls = []

    def select(self, model):
        return self.original.meta["version"], model

    def verified(self, version):
        return version == self.original.meta["version"]

    def request(self, model, version, prompt):
        trial = self.original.trials[origin32.PREFIX + len(self.calls)]
        if model != trial.row["model"] or prompt != trial.paper.text:
            raise ValueError("续测发出错误的题目或型号")
        self.calls.append(trial.row["id"])
        message = dict(ANSWER, item=dict(ANSWER["item"], text=answer(trial.row["task"])))
        saved = transport31.capture(stream([*START, message, END]), 0, version)
        return dict(saved=saved, ns=1, failure="")


def smoke(revision):
    import r32
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        base = Path(tmp) / "R31-Mac"
        out = Path(tmp) / "R32-Mac"
        out.mkdir()
        host = Synthetic(fixture(base))
        if r32.execute(base, out, revision, live=True, host=host):
            raise ValueError("续测演练中断")
        r32.execute(base, out, revision, live=True, host=None)
        r32.execute(base, out, revision, live=False, host=None)
        with ZipFile(out / "R32-Analysis.zip") as z:
            status = decode(z.read("status.json").decode())
            if (len(set(host.calls)) != 17 or status["formal"]["passed"] != 20
                    or status["previous"]["tokens"] != 40831 or status["formal"]["warnings"] != 1
                    or len(z.read("pairs.csv").splitlines()) != 23 or len(z.read("strict-pairs.csv").splitlines()) != 20):
                raise ValueError("演练计分或重复启动检查失败")
    print("离线自检通过。17 份模拟题，不调用模型，临时演练结果已清除。")
