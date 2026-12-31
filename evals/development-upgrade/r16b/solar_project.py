"""Exercise isolated copies of the real solar monitor command-line programs."""
import json
from pathlib import Path
import shutil
import sys
import textwrap

from solar_cases import OWNERS, PYTHON, TS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r15"))
sys.path.insert(0, str(HERE.parent / "r16"))
from project15 import ROOT, invoke, validate
from evidence_gate import canonical, digest
from patch_feedback import function_body


def path(name):
    if name not in PYTHON + TS:
        raise ValueError("unknown owner")
    return f"web/{name}.ts" if name in TS else f"service/{name}.py"


def normalize(name, raw, *, expanded=True):
    header = (HERE / path(name)).read_text().splitlines()[0]
    body, wrapped = function_body(header, raw, "ts" if name in TS else "py")
    if name in TS:
        return header + "\n" + textwrap.indent(body, "  ") + "\n}\n", wrapped
    source = header + "\n" + textwrap.indent(body, "    ") + "\n"
    validate(source, name, expanded)
    return source, wrapped


class Project:
    def __init__(self, folder, *, expanded=True):
        self.folder = folder
        self.build_flags = ("--expanded",) if expanded else ()
        for name in ("service", "web"):
            shutil.copytree(HERE / name, folder / name, ignore=shutil.ignore_patterns("build", "__pycache__"))
        self.compiled = None
        self.counts = dict(builds=0, inputs=0, batches=0)

    def files(self, task):
        return {k: (self.folder / path(k)).read_text() for k in OWNERS[task]}

    def write(self, edits):
        for owner, code in edits.items():
            (self.folder / path(owner)).write_text(code)

    def fingerprint(self, language):
        entries = {p.name: p.read_text() for p in (self.folder / language).iterdir() if p.is_file()}
        if language == "web":
            for dep in ("build.cjs", "package-lock.json"):
                entries[dep] = (HERE / dep).read_text()
        return digest([entries, self.build_flags])

    def run(self, operation, samples):
        data = json.dumps([dict(op=operation, **item) for item in samples])
        if operation in TS + ("panel", "update", "race"):
            root = self.folder / "web"
            node = shutil.which("node")
            key = self.fingerprint("web")
            if key != self.compiled:
                self.compiled = None
                self.counts["builds"] += 1
                invoke([node, str(HERE / "build.cjs"), str(root), *self.build_flags], root)
                self.compiled = key
            output = invoke([node, "build/cli.js", data], root)
        else:
            root = self.folder / "service"
            for name in PYTHON:
                validate((root / (name + ".py")).read_text(), name, bool(self.build_flags))
            output = invoke([sys.executable, "-I", "-B", "cli.py"], root, data)
        self.counts["inputs"] += len(samples)
        self.counts["batches"] += 1
        results = json.loads(output)
        if not isinstance(results, list) or len(results) != len(samples):
            raise ValueError("malformed output")
        if operation in PYTHON:
            kind = bool if operation == "valid" else int
            if any(type(x) is not kind for x in results):
                raise ValueError("wire field or type mismatch")
        if operation in ("supply", "telemetry"):
            fields = {"available": int, "exported": int} if operation == "supply" else {"validData": bool}
            for obj in results:
                if type(obj) is not dict or fields.keys() != obj.keys() or any(
                        type(obj[k]) is not kind for k, kind in fields.items()):
                    raise ValueError("wire field or type mismatch")
        return results

    def connected(self, target, samples):
        if target == "grid":
            messages = self.run("supply", [{k: v for k, v in x.items() if k != "target"} for x in samples])
            badges = self.run("badge", [dict(exported=m["exported"], target=x["target"])
                                        for m, x in zip(messages, samples, strict=True)])
            return [[m["available"], m["exported"], b] for m, b in zip(messages, badges, strict=True)]
        if target in ("update", "race"):
            def deliver(inputs):
                flags = self.run("telemetry", [dict(sample=x["sample"], fault=x["fault"]) for x in inputs])
                return [dict(sample=x["sample"], current=x["current"], incoming=x["incoming"], **flag)
                        for x, flag in zip(inputs, flags, strict=True)]
            if target == "race":
                older = deliver([x["older"] for x in samples])
                latest = deliver([x["latest"] for x in samples])
                payload = [dict(older=o, latest=n, previous=x["previous"])
                           for o, n, x in zip(older, latest, samples, strict=True)]
            else:
                payload = [dict(previous=x["previous"], **m) for x, m in zip(samples, deliver(samples), strict=True)]
            return self.run(target, payload)
        return self.run(target, samples)

    def check(self, cases):
        rows = []
        for target in dict.fromkeys(op for op, _, _ in cases):
            batch = [(x, want) for op, x, want in cases if op == target]
            samples = [x for x, _ in batch]
            results = self.connected(target, samples)
            for (x, want), actual in zip(batch, results):
                rows.append(dict(target=target, sample=x, expected=want, result=actual,
                                 passed=canonical(want) == canonical(actual)))
        return rows
