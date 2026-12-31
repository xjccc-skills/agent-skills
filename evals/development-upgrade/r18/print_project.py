"""Exercise isolated copies of the real photo printing command-line programs."""
import json
import re
from pathlib import Path
import shutil
import sys
import textwrap

from print_cases import OWNERS, PYTHON, TS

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
    if name == "Delay":
        match = re.fullmatch(r"\s*((?:export\s+)?type\s+Delay\s*=\s*)?((?:number|null|undefined)(?:\s*\|\s*(?:number|null|undefined)){0,2})\s*;?\s*", raw)
        if not match:
            raise ValueError("expected a scalar union")
        return f"export type Delay = {match[2]};\n", bool(match[1])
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
        self.build_flags = ("--expanded", "--scalar-parameter-assignment") if expanded else ()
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
        if operation in TS + ("estimate", "admit", "refresh"):
            root = self.folder / "web"
            node = shutil.which("node")
            key = self.fingerprint("web")
            if key != self.compiled:
                self.compiled = None
                self.counts["builds"] += 1
                meta = invoke([node, str(HERE / "build.cjs"), str(root), *self.build_flags], root)
                self.allowed = json.loads(meta)
                self.compiled = key
            if operation == "Delay":
                self.counts["inputs"] += len(samples)
                self.counts["batches"] += 1
                return [self.allowed[item["kind"]] for item in samples]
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
            kind = bool if operation == "failure" else int
            nullable = operation in ("capacity", "seconds")
            if any(type(x) is not kind and not (nullable and x is None) for x in results):
                raise ValueError("wire field or type mismatch")
        return results

    def connected(self, target, samples):
        if target == "admit":
            sent = self.run("quota", [{k: x[k] for k in ("pending", "running", "limit")} for x in samples])
            answers = self.run("admit", [dict(available=m["available"], batch=x["batch"], frozen=x["frozen"])
                                         for x, m in zip(samples, sent, strict=True)])
            return [[m["held"], m["available"], *a] for m, a in zip(sent, answers, strict=True)]
        if target == "refresh":
            sent = self.run("quote", [dict(minutes=x["minutes"], status=x["status"], revision=8) for x in samples])
            old = self.run("quote", [dict(minutes=9, status=200, revision=7)])[0]
            answers = self.run("refresh", [dict(older=old, newer=m, newestFirst=x["newestFirst"])
                                           for x, m in zip(samples, sent, strict=True)])
            exact = self.allowed == {"number": True, "null": True, "undefined": False}
            return [[exact, a] for a in answers]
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
