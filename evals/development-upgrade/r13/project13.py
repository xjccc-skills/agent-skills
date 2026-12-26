"""Run real project entry points on bounded, isolated model edits."""
import ast
import json
import resource
from pathlib import Path
import shutil
import subprocess
import sys
import textwrap

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "development-delivery/skills/development-delivery/scripts"), str(HERE.parent / "r5")]
from evidence_gate import canonical, digest

TS = ("night", "resume", "badge")
PY = ("invoice", "health", "feed", "rate", "reward")
OWNERS = {"A": ("night",), "B": ("invoice",), "C": ("health",), "D": ("resume",),
          "T": ("feed", "badge"), "R": ("rate", "reward")}


def location(owner):
    if owner not in TS + PY:
        raise ValueError("unknown source file")
    return "web/" + owner + ".ts" if owner in TS else "service/" + owner + ".py"


def source(owner, body):
    if not isinstance(body, str) or not 0 < len(body.encode()) <= 1400 or len(body.splitlines()) > 24:
        raise ValueError("bad body length")
    header = (HERE / location(owner)).read_text().splitlines()[0]
    code = textwrap.dedent(body).strip("\n")
    if owner in TS:
        return header + "\n" + textwrap.indent(code, "  ") + "\n}\n"
    return header + "\n" + textwrap.indent(code, "    ") + "\n"


def validate_python(code, owner):
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError):
        raise ValueError("Python syntax") from None
    if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef) or tree.body[0].name != owner:
        raise ValueError("unexpected module")
    fn = tree.body[0]
    valid = (ast.If, ast.Return, ast.Assign, ast.Constant, ast.Name, ast.Load, ast.Store, ast.Dict,
             ast.IfExp, ast.Call, ast.UnaryOp, ast.BoolOp, ast.BinOp, ast.Compare, ast.USub, ast.Not,
             ast.And, ast.Or, ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Div, ast.Mod, ast.Is,
             ast.IsNot, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE)
    nodes = [n for stmt in fn.body for n in ast.walk(stmt)]
    names = {a.arg for a in fn.args.args} | {"max", "min", "abs", "int"}
    for n in nodes:
        if isinstance(n, ast.Assign):
            if len(n.targets) != 1 or not isinstance(n.targets[0], ast.Name):
                raise ValueError("expected local assignment")
            names.add(n.targets[0].id)
    if len(nodes) > 180:
        raise ValueError("body too large")
    for n in nodes:
        if not isinstance(n, valid):
            raise ValueError("unsupported Python " + type(n).__name__)
        if isinstance(n, ast.Name) and (n.id not in names or n.id.startswith("_")):
            raise ValueError("unknown name")
        if isinstance(n, ast.Call) and (not isinstance(n.func, ast.Name) or n.func.id not in ("min", "max", "abs", "int")):
            raise ValueError("unsupported call")
        if isinstance(n, ast.Constant) and type(n.value) not in (str, int, bool, type(None)):
            raise ValueError("expected scalar")


def install(folder):
    for name in ("service", "web"):
        shutil.copytree(HERE / name, folder / name, ignore=shutil.ignore_patterns("build", "__pycache__"))


def files(folder, task):
    return {o: (folder / location(o)).read_text() for o in OWNERS[task]}


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (384*1024**2, 384*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (4, 4))


def invoke(cmd, cwd, payload=None):
    process = subprocess.run(cmd, cwd=cwd, text=True, input=payload, capture_output=True, timeout=20,
                             preexec_fn=limits if cmd[0] == sys.executable else None,
                             env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
    if process.returncode:
        if process.returncode == 2 and "build.cjs" in cmd[1]:
            raise ValueError(process.stdout.strip()[:120] or "compile failed")
        raise ValueError("project execution failed")
    return process.stdout


class Project:
    def __init__(self, folder, reuse):
        self.folder = folder
        self.reuse = reuse
        self.compiled = None
        self.counts = dict(builds=0, build_hits=0, batches=0, inputs=0, cached=0)
        self.cache = {}
        install(folder)

    def sources(self, language):
        # All source and configuration files in these two flat projects.
        root = self.folder / language
        inputs = {p.name: p.read_text() for p in root.iterdir() if p.is_file()}
        if language == "web":
            for name in ("build.cjs", "package-lock.json"):
                inputs[name] = (HERE / name).read_text()
        return digest(inputs)

    def run(self, language, items):
        payload = json.dumps(items)
        node = shutil.which("node")
        if language == "web":
            root = self.folder / "web"
            key = self.sources("web")
            if not self.reuse or self.compiled != key:
                self.counts["builds"] += 1
                self.compiled = None
                invoke([node, str(HERE / "build.cjs"), str(root)], root)
                self.compiled = key
            else:
                self.counts["build_hits"] += 1
            cmd = [node, "build/cli.js", payload]
            payload = None
        else:
            root = self.folder / "service"
            for owner in PY:
                validate_python((self.folder / location(owner)).read_text(), owner)
            cmd = [sys.executable, "-I", "-B", "cli.py"]
        self.counts["batches"] += 1
        self.counts["inputs"] += len(items)
        results = json.loads(invoke(cmd, root, payload))
        if not isinstance(results, list) or len(results) != len(items):
            raise ValueError("missing results")
        for item, value in zip(items, results):
            if item["op"] == "feed" and (type(value) is not dict or set(value) != {"ready"}
                                         or type(value["ready"]) is not int):
                raise ValueError("expected ready as an integer")
        return results

    def check(self, task, probes, *, fresh=True):
        key = digest([task, self.sources("web"), self.sources("service"), probes])
        if self.reuse and not fresh and key in self.cache:
            self.counts["cached"] += len(probes)
            return self.cache[key]
        rows = []
        for op in dict.fromkeys(t for t, _, _ in probes):
            cases = [(sample, want) for t, sample, want in probes if t == op]
            if op == "flow":
                sent = self.run("service", [dict(op="feed", parked=x["parked"], service=x["service"]) for x, _ in cases])
                batch = [dict(op="badge", ready=w["ready"], demand=x["demand"])
                         for w, (x, _) in zip(sent, cases)]
                results = self.run("web", batch)
            else:
                results = self.run("web" if op in TS else "service", [dict(op=op, **x) for x, _ in cases])
            for (sample, expected), result in zip(cases, results):
                rows.append(dict(target=op, sample=sample, result=result, expected=expected,
                                 passed=canonical(result) == canonical(expected)))
        if self.reuse:
            self.cache[key] = rows
        return rows
