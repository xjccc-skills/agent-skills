"""Synthetic responses are confined to a temporary batch, never the user's journal."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bootstrap35
import campaign35
import evidence35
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
        task, = (task for task in evidence35.TASKS if evidence35.public(task) in prompt)
        raw = encode(dict(answer=evidence35.reference(task), ready=True))
        final = dict(ANSWER, item=dict(ANSWER["item"], phase="final_answer", text=raw))
        saved = transport31.capture(stream([*START, final, END]), 0, version)
        return dict(ns=1, failure="", saved=saved)


def smoke(revision):
    import r35
    host = Synthetic()
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        out = Path(tmp)
        if r35.execute(out, revision, live=True, host=host):
            raise ValueError("离线试验失败")
        r35.execute(out, revision, live=True, host=None)
        r35.execute(out, revision, host=None)
        with ZipFile(out / "R35-Analysis.zip") as z:
            meta = decode(z.read("status.json").decode())
            if (len(host.calls) != campaign35.COUNT or len(set(host.calls)) != 16
                    or meta["overall"]["passed"] != 24 or meta["pairs"] != 24 or meta["repeats"] != 8
                    or len(decode(z.read("R35-Diff.json").decode())["rows"]) != 24
                    or meta["overall"]["singles"] != dict(n=432, d=432)
                    or meta["overall"]["before"] != dict(n=144, d=144)
                    or meta["overall"]["misses"] != 0 or meta["factor_pairs"] != 16
                    or len(z.read("before.csv").splitlines()) != 145
                    or len(z.read("samples.csv").splitlines()) != 145):
                raise ValueError("离线样本或配对数量不符")
    print("离线自检通过。24 份模拟首答、144 行样本、432 项单开输出、16 对主对照、8 对重复输入。未调用模型。")
