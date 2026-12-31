"""Exercise isolated copies of the real picking and shipment command-line programs."""
import ast
import json
from pathlib import Path
import shutil
import sys
import textwrap

from cases15 import OWNERS, PYTHON, TS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r13"))
from project13 import ROOT, invoke, validate_python
from evidence_gate import canonical, digest
from patch_feedback import function_body


def path(name):
    if name not in PYTHON + TS:
        raise ValueError("unknown owner")
    return f"web/{name}.ts" if name in TS else f"service/{name}.py"


class LocalUpdates(ast.NodeTransformer):
    def visit_AugAssign(self, node):
        if not isinstance(node.target, ast.Name) or not isinstance(node.op, (ast.Add, ast.Sub)):
            raise ValueError("unsupported update")
        expression = ast.BinOp(ast.Name(node.target.id, ast.Load()), node.op, node.value)
        return ast.copy_location(ast.Assign([node.target], expression), node)


def validate(code, name, expanded):
    if expanded:
        # Verify the same local arithmetic as a simple assignment. Run the original source.
        try:
            tree = ast.parse(code)
            tree = LocalUpdates().visit(tree)
            code = ast.unparse(ast.fix_missing_locations(tree))
        except (SyntaxError, ValueError, RecursionError) as exc:
            raise ValueError("invalid Python update or syntax") from exc
    validate_python(code, name)


def normalize(name, raw, *, expanded=False):
    header = (HERE / path(name)).read_text().splitlines()[0]
    body, wrapped = function_body(header, raw, "ts" if name in TS else "py")
    if name in TS:
        return header + "\n" + textwrap.indent(body, "  ") + "\n}\n", wrapped
    source = header + "\n" + textwrap.indent(body, "    ") + "\n"
    validate(source, name, expanded)
    return source, wrapped


class Project:
    def __init__(self, folder, *, expanded=False):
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
        if operation in TS:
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
        if operation == "stock" and any(type(x) is not dict or set(x) != {"units"}
                                        or type(x["units"]) is not int or not 0 <= x["units"] < 2**53
                                        for x in results):
            raise ValueError("expected units as a nonnegative safe integer")
        return results

    def check(self, cases):
        rows = []
        for target in dict.fromkeys(op for op, _, _ in cases):
            batch = [(x, want) for op, x, want in cases if op == target]
            samples = [x for x, _ in batch]
            if target == "flow":
                sent = self.run("stock", [dict(cases=x["cases"], per_case=x["per_case"], loose=x["loose"]) for x in samples])
                results = self.run("topup", [dict(units=msg["units"], bundle=x["bundle"])
                                               for msg, x in zip(sent, samples)])
            else:
                results = self.run(target, samples)
            for (x, want), actual in zip(batch, results):
                rows.append(dict(target=target, sample=x, expected=want, result=actual,
                                 passed=canonical(want) == canonical(actual)))
        return rows
