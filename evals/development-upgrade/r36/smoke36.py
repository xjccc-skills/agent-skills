"""Synthetic responses are confined to a temporary batch, never the user's journal."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import bootstrap36
import campaign36
from paper import decode
from smoke35 import Synthetic


def smoke(revision):
    import r36
    host = Synthetic()
    with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
        out = Path(tmp)
        if r36.execute(out, revision, live=True, host=host):
            raise ValueError("离线试验失败")
        r36.execute(out, revision, live=True, host=None)
        r36.execute(out, revision, host=None)
        with ZipFile(out / "R36-Analysis.zip") as z:
            meta = decode(z.read("status.json").decode())
            if (len(host.calls) != campaign36.COUNT or len(set(host.calls)) != 8
                    or meta["overall"]["passed"] != 24 or meta["pairs"] != 24 or meta["repeats"] != 24
                    or len(decode(z.read("R36-Diff.json").decode())["rows"]) != 24
                    or meta["overall"]["singles"] != dict(n=432, d=432)
                    or meta["overall"]["before"] != dict(n=144, d=144)
                    or meta["overall"]["misses"] != 0 or meta["factor_pairs"] != 12
                    or meta["stability"]["all_pass"] != 8 or meta["strict_stability"] != meta["stability"]
                    or meta["overall"]["witness_accuracy"] != dict(n=168, d=168)
                    or meta["overall"]["witness_consistency"] != dict(n=168, d=168)
                    or len(z.read("stability.csv").splitlines()) != 9
                    or len(z.read("witnesses.csv").splitlines()) != 169
                    or len(z.read("before.csv").splitlines()) != 145
                    or len(z.read("samples.csv").splitlines()) != 145):
                raise ValueError("离线样本或配对数量不符")
    print("离线自检通过。8 种输入各 3 轮，共 24 份模拟答卷、168 项首证、432 项单开输出。未调用模型。")
