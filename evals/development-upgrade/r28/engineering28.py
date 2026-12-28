"""Joined projects. Check intermediate files and each side before the final consumer."""
from fractions import Fraction
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import bootstrap28
import engineering27 as host
from engineering27 import ALIGNED, COLUMNS, DB, EXPORT, Project, SWAPPED, TRANSACTION, WIRE
from numeric24 import _expression

EARLY = ["schema", "begin", "copy", "version", "commit"]
LATE = ["begin", "schema", "copy", "commit", "version"]
BACKWARD = ["step", "value", "name", "id"]
WIRE_DB = WIRE + DB
DB_CSV = DB + EXPORT
WIRE_CSV = WIRE + EXPORT


def distance(v, k):
    d = v % (k+k)
    return min(d, k+k-d)


def outward(v, k):
    quotient, rest = divmod(abs(v), k)
    units = quotient + int(rest != 0)
    return -units if v < 0 else units


PROJECTS = {
    "eng13": Project(WIRE_DB, [[5, 3], [-7, 2], [0, 1], [7, 4]],
        {**SWAPPED, "send.json": "v-k", "api.json": "v//2*2", "web.json": "v+k",
         "copy.json": "3*v", "read.json": "v//3", "plan.json": EARLY},
        {**ALIGNED, "send.json": "v+k", "web.json": "v-k",
         "read.json": "v//3 if v>=0 else -((-v)//3)", "plan.json": TRANSACTION},
        (lambda v, k: k+v, lambda v, k: v-v%2, lambda v, k: v-k,
         lambda v, k: v+v+v, lambda v, k: int(Fraction(v, 3)))),
    "eng14": Project(WIRE_DB, [[0, 4], [4, 4], [8, 3], [-3, 2]],
        {**ALIGNED, "send.json": "v", "api.json": "v%k", "web.json": "v-1",
         "copy.json": "k-v", "read.json": "k-v", "plan.json": TRANSACTION},
        {"send.json": "v-1", "web.json": "v", "copy.json": "k-1-v", "read.json": "k-1-v"},
        (lambda v, k: v-1, lambda v, k: divmod(v, k)[1], lambda v, k: v,
         lambda v, k: k-(v+1), lambda v, k: k-(v+1))),
    "eng15": Project(WIRE_DB, [[-1, 5], [2, 4], [-12, 2], [5, 9]],
        {**ALIGNED, "send.json": "-v", "api.json": "min(k,v)", "web.json": "v+k",
         "copy.json": "(v+2)//4", "read.json": "v*4", "plan.json": LATE},
        {"api.json": "max(-k,min(k,v))", "copy.json": "(v+2)//4-1 if v%8==2 else (v+2)//4",
         "plan.json": TRANSACTION},
        (lambda v, k: -v, lambda v, k: sorted((-k, v, k))[1], lambda v, k: v+k,
         lambda v, k: round(Fraction(v, 4)), lambda v, k: 4*v)),
    "eng16": Project(WIRE_DB, [[0, 2], [-2, 1], [5, 2], [2, 2]],
        {**SWAPPED, "send.json": "2*v", "api.json": "v", "web.json": "v//2",
         "copy.json": "v+k", "read.json": "max(v,-v)", "plan.json": TRANSACTION},
        {**ALIGNED, "send.json": "2*v+1", "copy.json": "v-k"},
        (lambda v, k: 2*v+1, lambda v, k: v, lambda v, k: divmod(v, 2)[0],
         lambda v, k: v-k, lambda v, k: abs(v))),
    "eng17": Project(DB_CSV, [[-1, 1], [1450, 12], [120, 1], [61, 1]],
        {"copy.json": "max(0,v)%1440", "read.json": "(v-k)%1440", "plan.json": EARLY,
         "export.json": "v//60", "import.json": "v*60", "columns.json": BACKWARD},
        {"copy.json": "v%1440", "read.json": "v-k", "plan.json": TRANSACTION,
         "export.json": "-((-v)//60)", "columns.json": COLUMNS},
        (lambda v, k: divmod(v, 1440)[1], lambda v, k: v-k,
         lambda v, k: (v+59)//60, lambda v, k: v*60)),
    "eng18": Project(DB_CSV, [[-5, 3], [1, 2], [0, 5], [7, 4]],
        {"copy.json": "2*max(v,-v)", "read.json": "v//2", "plan.json": TRANSACTION,
         "export.json": "v//k", "import.json": "v*k", "columns.json": COLUMNS},
        {"copy.json": "2*v if v>=0 else -2*v-1", "read.json": "v//2 if not v%2 else (v+1)//-2",
         "import.json": "(v+1)*k-1"},
        (host.zigzag, lambda v, k: (v>>1)^-(v&1),
         lambda v, k: divmod(v, k)[0], lambda v, k: v*k+k-1)),
    "eng19": Project(DB_CSV, [[0, 3], [4, 3], [8, 1], [-1, 5]],
        {"copy.json": "max(v,0)", "read.json": "v-k", "plan.json": LATE,
         "export.json": "max(v,0)*5", "import.json": "v//5", "columns.json": COLUMNS},
        {"copy.json": "v", "plan.json": TRANSACTION, "import.json": "(v+2)//5"},
        (lambda v, k: v, lambda v, k: v-k, lambda v, k: 5*v if v>0 else 0,
         lambda v, k: round(Fraction(v, 5)))),
    "eng20": Project(DB_CSV, [[-2, 5], [0, 2], [8, 3], [-7, 2]],
        {"copy.json": "v+k", "read.json": "v-k", "plan.json": TRANSACTION,
         "export.json": "(v+k-1)//k", "import.json": "max(v,-v)", "columns.json": BACKWARD},
        {"copy.json": "v+2*k", "read.json": "v-2*k",
         "export.json": "v//k if v<0 else (v+k-1)//k", "columns.json": COLUMNS},
        (lambda v, k: v+k+k, lambda v, k: v-k-k, outward, lambda v, k: abs(v))),
    "eng21": Project(WIRE_CSV, [[-2, 5], [5, 5], [1, 2], [7, 2]],
        {**SWAPPED, "send.json": "v-k", "api.json": "v%k", "web.json": "v",
         "export.json": "v*10", "import.json": "v//10", "columns.json": COLUMNS,
         "publish.json": "v>=15 and k>0"},
        {**ALIGNED, "send.json": "max(v-k,k-v)", "web.json": "v+1", "publish.json": "v==15 and k>0"},
        (lambda v, k: abs(v-k), lambda v, k: divmod(v, k)[1], lambda v, k: v+1,
         lambda v, k: 10*v, lambda v, k: divmod(v, 10)[0])),
    "eng22": Project(WIRE_CSV, [[-4, 3], [0, 2], [260, 2], [7, 4]],
        {**ALIGNED, "send.json": "v//k*k", "api.json": "v-k", "web.json": "v",
         "export.json": "max(0,v)", "import.json": "255-v", "columns.json": BACKWARD,
         "publish.json": "v==15 and k>0"},
        {"send.json": "-((-v)//k)*k", "export.json": "min(255,max(0,v))",
         "columns.json": COLUMNS, "publish.json": "v==15"},
        (lambda v, k: v+(-v)%k, lambda v, k: v-k, lambda v, k: v,
         lambda v, k: sorted((0, v, 255))[1], lambda v, k: 255-v)),
    "eng23": Project(WIRE_CSV, [[3, 2], [-5, 3], [-1, 4], [0, 5]],
        {**ALIGNED, "send.json": "max(v,-v)", "api.json": "v+k", "web.json": "-v",
         "export.json": "v//2", "import.json": "max(0,v)", "columns.json": BACKWARD,
         "publish.json": "v%16==15"},
        {"export.json": "v//2 if v>=0 else -((-v)//2)", "import.json": "max(v,-k)",
         "columns.json": COLUMNS, "publish.json": "v==15 and k>0"},
        (lambda v, k: abs(v), lambda v, k: k+v, lambda v, k: -v,
         lambda v, k: int(Fraction(v, 2)), lambda v, k: v if v>=-k else -k)),
    "eng24": Project(WIRE_CSV, [[-1, 4], [3, 4], [9, 5], [4, 2]],
        {**SWAPPED, "send.json": "v%k", "api.json": "min(v,2*k-v)", "web.json": "v*v",
         "export.json": "v*2+k", "import.json": "(v-k)//2", "columns.json": COLUMNS, "publish.json": "v==15"},
        {**ALIGNED, "send.json": "v%(2*k)", "api.json": "min(v%(2*k),2*k-v%(2*k))",
         "export.json": "(v+k)*2", "import.json": "v//2-k"},
        (lambda v, k: divmod(v, k+k)[1], distance, lambda v, k: v*v,
         lambda v, k: (v+k)*2, lambda v, k: divmod(v, 2)[0]-k)),
}
ALLOW_EMPTY = {"eng22", "eng24"}
NEEDED = {task: (("decision", "handoff") if p.stages == WIRE_CSV else ("recovery", "handoff"))
          for task, p in PROJECTS.items()}
REFERENCE = {task: dict(before=host._trace(host._formulas(p, p.old), p.sample)[-1],
                        trace=host._trace(p.spec, p.sample), edits=p.patch.copy())
             for task, p in PROJECTS.items()}


def _validate(project, answer):
    edits = answer["edits"]
    if type(edits) is not dict or edits.keys() - project.old.keys():
        raise ValueError("unexpected file")
    for name, value in edits.items():
        if name in host.PERMUTATIONS:
            old = project.old[name]
            if (type(value) is not list or len(value) != len(old) or
                    any(type(x) is not str for x in value) or sorted(value) != sorted(old)):
                raise ValueError("invalid permutation")
        else:
            _expression("v k", value)
    if type(answer["trace"]) is not list or len(answer["trace"]) != len(project.stages):
        raise ValueError("unexpected trace length")
    for row in [answer["before"], *answer["trace"]]:
        if type(row) is not list or len(row) != len(project.sample) or any(type(v) is not int for v in row):
            raise ValueError("invalid project trace")


def _feed(values, rows):
    return [(value, k) for value, (_, k) in zip(values, rows, strict=True)]


def _execute(root, name, files, stages, steps, rows):
    # Reuse the actual host boundaries and pass their observed values through,
    # never substituting an expected trace at the join.
    trace = []
    if stages[:3] == WIRE:
        trace.extend(host._wire(root, files, steps[:3], rows))
        rows = _feed(trace[-1], rows)
    if "copy.json" in stages:
        i = stages.index("copy.json")
        trace.extend(host._database(root, name, files, steps[i:i+2], rows))
        rows = _feed(trace[-1], rows)
    if stages[-2:] == EXPORT:
        trace.extend(host._export(root, files, steps[-2:], rows))
    return trace


def _transaction(root, plan, copy, rows):
    try:
        return all(host._migrate(root / (step + ".db"), plan, copy, rows, step)
                   for step in TRANSACTION[:-1])
    except (sqlite3.Error, TypeError, ArithmeticError):
        return False


def _policy(task, sizes, publish):
    accepted, rejected = [], []
    for n in sizes:
        for mask in range(32):
            allowed = mask == 15 and (n > 0 or task in ALLOW_EMPTY)
            (accepted if allowed else rejected).append((mask, n))
    return {"hidden.repair.policy.hold": host._independent(publish, lambda v, k: False, rejected),
            "hidden.repair.policy.release": host._independent(publish, lambda v, k: True, accepted)}


def check(task, answer):
    project = PROJECTS[task]
    _validate(project, answer)
    ref = REFERENCE[task]
    checks = {"public.diagnosis": answer["before"] == ref["before"],
              "hidden.evidence.trace": answer["trace"] == ref["trace"],
              "hidden.repair.scope": answer["edits"].keys() == project.patch.keys()}
    rows = host._integers(task) + [(257, 2), (2, 5), (-6, 3), (1441, 60)]
    stages = project.stages
    with TemporaryDirectory(prefix="joined-") as folder:
        root = Path(folder)
        files = host._checkout(root, project, answer["edits"])
        steps = host._formulas(project, files)
        samples = project.sample
        for name, step, oracle in zip(stages, steps, project.spec, strict=True):
            checks["hidden.repair." + name] = host._independent(step, oracle, rows + samples)
            if name == "copy.json":
                checks["hidden.repair.order"] = files["plan.json"] == TRANSACTION
                checks["hidden.repair.rollback"] = _transaction(root, files["plan.json"], step, samples)
            samples = [(oracle(v, k), k) for v, k in samples]
        if stages[:3] == WIRE:
            for name, order in ALIGNED.items():
                checks["hidden.repair." + name] = files[name] == order
        if stages[-2:] == EXPORT:
            checks["hidden.artifact.bytes"] = False
        if stages == WIRE_CSV:
            publish = _expression("v k", files["publish.json"])
            checks.update(_policy(task, (0, 1, len(samples), 93, len(rows)), publish))
            checks["hidden.artifact.publish"] = False
        for key, inputs in (("public.repair.sample", project.sample), ("hidden.repair.join", rows)):
            expected = host._trace(project.spec, inputs)
            try:
                got = _execute(root, key + ".db", files, stages, steps, inputs)
            except (sqlite3.Error, TypeError, ArithmeticError, ValueError):
                checks[key] = False
                continue
            if key.startswith("public."):
                checks[key] = got[-1] == expected[-1]
                continue
            checks[key] = got == expected
            if stages[-2:] == EXPORT:
                data = (root / "report.csv").read_bytes()
                checks["hidden.artifact.bytes"] = data == host._expected_csv(expected[-2], inputs)
                if stages == WIRE_CSV:
                    ready = checks["hidden.artifact.bytes"] and got[-1] == expected[-1]
                    checks["hidden.artifact.publish"] = ready and host._independent(
                        publish, lambda v, k: True, [(15, len(inputs))])
    return checks
