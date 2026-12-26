"""Copy only the two CLI projects. No user repository is exposed to model code."""
import json
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import textwrap

from station import OWNERS, PYTHON, TS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r18"))
from print_project import Project as Base, ROOT, invoke, validate
from evidence_gate import digest
from patch_feedback import function_body


def path(owner):
    if owner not in TS + PYTHON:
        raise ValueError("unknown file")
    return f"web/{owner}.ts" if owner in TS else f"service/{owner}.py"


def normalize(owner, raw):
    header = (HERE / path(owner)).read_text().splitlines()[0]
    body, wrapped = function_body(header, raw, "ts" if owner in TS else "py")
    if owner in TS:
        return header + "\n" + textwrap.indent(body, "  ") + "\n}\n", wrapped
    code = header + "\n" + textwrap.indent(body, "    ") + "\n"
    validate(code, owner, True)
    return code, wrapped


def run_python(root, data):
    cmd = [sys.executable, "-I", "-B", "cli.py"]
    if sys.platform != "darwin":
        return invoke(cmd, root, data)

    # Darwin does not support the Linux address-space limit used by the older host.
    def limit_cpu():
        resource.setrlimit(resource.RLIMIT_CPU, (4, 4))

    result = subprocess.run(cmd, cwd=root, text=True, input=data, capture_output=True, timeout=20,
                            preexec_fn=limit_cpu, env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
    if result.returncode:
        raise ValueError("project execution failed")
    return result.stdout


class Project(Base):
    def __init__(self, folder):
        self.folder = folder
        self.compiled = None
        self.counts = dict(builds=0, inputs=0, batches=0)
        for name in ("service", "web"):
            shutil.copytree(HERE / name, folder / name, ignore=shutil.ignore_patterns("build", "__pycache__"))

    def files(self, task):
        return {k: (self.folder / path(k)).read_text() for k in OWNERS[task]}

    def write(self, edits):
        for owner, code in edits.items():
            (self.folder / path(owner)).write_text(code)

    def connected(self, target, samples):
        data = json.dumps([dict(op=target, **item) for item in samples])
        if target in TS + ("plan",):
            root = self.folder / "web"
            key = digest({p.name: p.read_text() for p in root.glob("*.ts")})
            node = shutil.which("node")
            if key != self.compiled:
                self.compiled = None
                self.counts["builds"] += 1
                invoke([node, str(HERE / "build.cjs"), str(root), "--expanded", "--scalar-parameter-assignment"], root)
                self.compiled = key
            output = invoke([node, "build/cli.js", data], root)
        else:
            root = self.folder / "service"
            for owner in PYTHON:
                validate((root / (owner + ".py")).read_text(), owner, True)
            output = run_python(root, data)
        self.counts["inputs"] += len(samples)
        self.counts["batches"] += 1
        results = json.loads(output)
        if not isinstance(results, list) or len(results) != len(samples):
            raise ValueError("malformed output")
        if target in PYTHON and any(type(x) is not int for x in results):
            raise ValueError("wire field or type mismatch")
        return results
