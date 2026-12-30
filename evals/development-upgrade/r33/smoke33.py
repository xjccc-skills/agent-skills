"""Synthetic responses are confined to a temporary batch, never the user's journal."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bootstrap33
import campaign33
import evidence33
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
        task, = (task for task in evidence33.TASKS if evidence33.public(task) in prompt)
        raw = encode(dict(answer=evidence33.reference(task), ready=True))
        final = dict(ANSWER, item=dict(ANSWER["item"], phase="final_answer", text=raw))
        saved = transport31.capture(stream([*START, final, END]), 0, version)
        return dict(ns=1, failure="", saved=saved)


def smoke(revision):
    import r33
    host = Synthetic()
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        out = Path(tmp)
        if r33.execute(out, revision, live=True, host=host):
            raise ValueError("离线试验失败")
        r33.execute(out, revision, live=True, host=None)
        r33.execute(out, revision, host=None)
        with ZipFile(out / "R33-Analysis.zip") as z:
            meta = decode(z.read("status.json").decode())
            if (len(host.calls) != campaign33.COUNT or len(set(host.calls)) != 12
                    or meta["overall"]["passed"] != 24 or meta["pairs"] != 24 or meta["repeats"] != 12
                    or len(z.read("samples.csv").splitlines()) != 145):
                raise ValueError("离线样本或配对数量不符")
    print("离线自检通过。24 份模拟首答、144 行样本、12 对重复输入。未调用模型。")
