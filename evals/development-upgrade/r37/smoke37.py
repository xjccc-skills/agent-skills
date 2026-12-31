"""Synthetic responses are confined to a temporary batch, never the user's journal."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bootstrap37
import campaign37
import repairs37
from paper import decode, encode
from test_transport31 import START, ANSWER, END, VERSION, stream
import transport31


class Synthetic:
    model = "gpt-offline"

    def __init__(self):
        self.calls = []

    def select(self, pinned=None):
        return VERSION, self.model

    def verified(self, version):
        return version == VERSION

    def request(self, model, version, prompt):
        if model != self.model or version != VERSION:
            raise ValueError("模拟型号不匹配")
        self.calls.append(prompt)
        task, = (task for task in repairs37.TASKS if repairs37.public(task) in prompt)
        raw = encode(dict(answer=repairs37.reference(task), ready=True))
        final = dict(ANSWER, item=dict(ANSWER["item"], phase="final_answer", text=raw))
        saved = transport31.capture(stream([*START, final, END]), 0, version)
        return dict(ns=1, failure="", saved=saved)


def smoke(revision):
    import r37
    host = Synthetic()
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        out = Path(tmp)
        if r37.execute(out, revision, live=True, host=host):
            raise ValueError("离线试验失败")
        r37.execute(out, revision, live=True, host=None)
        r37.execute(out, revision, host=None)
        with ZipFile(out / "R37-Analysis.zip") as z:
            meta = decode(z.read("status.json").decode())
            summary = meta["overall"]
            if (len(host.calls) != campaign37.COUNT or len(set(host.calls)) != 12
                    or summary["passed"] != 24 or meta["pairs"] != 30 or meta["repeats"] != 12
                    or summary["regressions"] or summary["stability"]["both_pass"] != 12
                    or len(decode(z.read("R37-Diff.json").decode())["rows"]) != 24
                    or len(z.read("checks.csv").splitlines()) != 265):
                raise ValueError("离线修复或配对数量不符")
    print("离线自检通过。24 份模拟修复、264 项行为检查、30 对组间比较、12 对重复输入。未调用模型。")
