"""Apply bounded patches to isolated projects and inspect each real file boundary."""
from contextlib import closing
import csv
from dataclasses import dataclass
from fractions import Fraction
from io import BytesIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from typing import Callable
from wsgiref.util import setup_testing_defaults

from bootstrap27 import HERE
from numeric24 import _expression

WIRE = ("send.json", "api.json", "web.json")
DB = ("copy.json", "read.json")
EXPORT = ("export.json", "import.json")
TRANSACTION = ["begin", "schema", "copy", "version", "commit"]
COLUMNS = ["id", "name", "value", "step"]
FIELDS = ["value", "step"]
ALIGNED = {"send_fields.json": FIELDS, "api_fields.json": FIELDS}
SWAPPED = {"send_fields.json": FIELDS[::-1], "api_fields.json": FIELDS[::-1]}
PERMUTATIONS = ("plan.json", "columns.json", *ALIGNED)


@dataclass(frozen=True)
class Project:
    stages: tuple[str, ...]
    sample: list[list[int | None]]
    old: dict
    patch: dict
    spec: tuple[Callable, ...]


def zigzag(v, k):
    return abs(v) * 2 - int(v < 0)


def half_away(v, k):
    whole, tail = divmod(abs(v) * 100, k)
    rounded = whole + (tail * 2 >= k)
    return -rounded if v < 0 else rounded


# The per-stage oracles below are independent of the candidate expression interpreter.
PROJECTS = {
    "eng1": Project(WIRE, [[25, 15], [6, 10], [-19, 7], [80, 30]],
        {**SWAPPED, "send.json": "v+k", "api.json": "v//15*15", "web.json": "v-k"},
        {**ALIGNED, "send.json": "v-k", "web.json": "v+k"},
        (lambda v, k: v-k, lambda v, k: v-v%15, lambda v, k: v+k)),
    "eng2": Project(WIRE, [[-3, 4], [0, 3], [7, 4], [1, 4]],
        {**ALIGNED, "send.json": "2*v+k", "api.json": "(2*v+k)//(2*k)", "web.json": "2*max(v,-v)"},
        {"send.json": "2*v-k",
         "api.json": "v//k+1 if 2*(v%k)>k or 2*(v%k)==k and (v//k)%2 else v//k",
         "web.json": "2*v if v>=0 else -2*v-1"},
        (lambda v, k: v+v-k, lambda v, k: round(Fraction(v, k)), zigzag)),
    "eng3": Project(WIRE, [[0, 4], [-7, 4], [-4, 3], [15, 5]],
        {**ALIGNED, "send.json": "k-1-v%k", "api.json": "v//k", "web.json": "1+(v+k//2)%k"},
        {"send.json": "v+k-1-2*(v%k)", "api.json": "v//k if v>=0 else -((-v)//k)"},
        (lambda v, k: (v//k+1)*k-1-v%k, lambda v, k: int(Fraction(v, k)),
         lambda v, k: (v+(k>>1))%k+1)),
    "eng4": Project(WIRE, [[None, 4], [0, 5], [-8, 3], [5, 3]],
        {**SWAPPED, "send.json": "max(-k,min(k,v)) if v else None", "api.json": "v%k if v is not None else None",
         "web.json": "k-1-v%k if v else -1"},
        {**ALIGNED, "send.json": "None if v is None else max(-k,min(k,v))", "web.json": "-1 if v is None else k-1-v%k"},
        (lambda v, k: None if v is None else sorted((-k, v, k))[1],
         lambda v, k: None if v is None else divmod(v, k)[1],
         lambda v, k: -1 if v is None else (-1-v)%k)),
    "eng5": Project(DB, [[70, 15], [-45, 15], [59, 60], [90, 30]],
        {"copy.json": "(v+k)//60", "read.json": "v*60-k",
         "plan.json": ["schema", "begin", "copy", "version", "commit"]},
        {"copy.json": "(v-k)//60", "read.json": "v*60+k", "plan.json": TRANSACTION},
        (lambda v, k: divmod(v-k, 60)[0], lambda v, k: k+60*v)),
    "eng6": Project(DB, [[0, 4], [9, 3], [-9, 4], [10, 4]],
        {"copy.json": "v//k+1", "read.json": "v*k", "plan.json": TRANSACTION},
        {"copy.json": "-((-v)//k)", "read.json": "(v-1)*k+1"},
        (lambda v, k: (v+k-1)//k, lambda v, k: v*k-k+1)),
    "eng7": Project(DB, [[1, 4], [5, 5], [8, 3], [-2, 3]],
        {"copy.json": "2*max(v-k,k-v)", "read.json": "v//2+k",
         "plan.json": ["begin", "schema", "copy", "commit", "version"]},
        {"copy.json": "2*(v-k) if v>=k else 2*(k-v)-1", "read.json": "k+(v//2 if v%2==0 else -(v//2)-1)",
         "plan.json": TRANSACTION},
        (lambda v, k: zigzag(v-k, k), lambda v, k: k+((v>>1)^-(v&1)))),
    "eng8": Project(DB, [[1, 8], [4, 6], [-2, 7], [22, 9]],
        {"copy.json": "max(0,min(v,k))", "read.json": "v*100//k",
         "plan.json": ["schema", "copy", "begin", "version", "commit"]},
        {"read.json": "(200*v+k)//(2*k)", "plan.json": TRANSACTION},
        (lambda v, k: sorted((0, v, k))[1], lambda v, k: (100*v+k//2)//k)),
    "eng9": Project(EXPORT, [[-4, 5], [1, 8], [0, 7], [9, 8]],
        {"export.json": "v*k", "import.json": "max(v,-v)//k",
         "columns.json": ["id", "value", "name", "step"], "publish.json": "v>=15"},
        {"export.json": "max(v,-v)*k", "import.json": "v//k",
         "columns.json": COLUMNS, "publish.json": "v==15 and k>0"},
        (lambda v, k: abs(v)*k, lambda v, k: divmod(v, k)[0])),
    "eng10": Project(EXPORT, [[-1, 4], [4, 4], [5, 3], [6, 3]],
        {"export.json": "v%k", "import.json": "v%k",
         "columns.json": ["name", "id", "step", "value"], "publish.json": "v==15"},
        {"export.json": "v%(2*k)", "import.json": "min(v%(2*k),2*k-v%(2*k))", "columns.json": COLUMNS},
        (lambda v, k: divmod(v, k+k)[1], lambda v, k: k-abs(v%(k+k)-k))),
    "eng11": Project(EXPORT, [[-1, 8], [3, 8], [5, 9], [0, 2]],
        {"export.json": "v//k*100", "import.json": "v*(k//100)",
         "columns.json": COLUMNS, "publish.json": "v%16==15 and k>0"},
        {"export.json": "(200*v+k)//(2*k) if v>=0 else -((-200*v+k)//(2*k))",
         "import.json": "v*k//100", "publish.json": "v==15 and k>0"},
        (half_away, lambda v, k: divmod(v*k, 100)[0])),
    "eng12": Project(EXPORT, [[0, 2], [-7, 4], [4, 3], [8, 4]],
        {"export.json": "-((-v)//k)", "import.json": "v*k+k//2",
         "columns.json": ["step", "id", "value", "name"], "publish.json": "v==15 and k>0"},
        {"export.json": "v//k", "import.json": "v*k+(k-1)//2",
         "columns.json": COLUMNS, "publish.json": "v==15"},
        (lambda v, k: divmod(v, k)[0], lambda v, k: ((2*v+1)*k-1)//2)),
}
TASKS = list(PROJECTS)
NEEDED = {t: {WIRE: ("handoff",), DB: ("recovery", "handoff"), EXPORT: ("decision", "handoff")}[p.stages]
          for t, p in PROJECTS.items()}


def question(task):
    if type(task) is not str or task not in PROJECTS:
        raise ValueError("unknown engineering task")
    return (HERE / "cases" / (task + ".md")).read_text(encoding="utf-8").strip()


def _formulas(project, files):
    return tuple(_expression("v k", files[name]) for name in project.stages)


def _trace(steps, sample):
    values = [v for v, _ in sample]
    trace = []
    for step in steps:
        values = [step(v, k) for v, (_, k) in zip(values, sample, strict=True)]
        trace.append(values)
    return trace


REFERENCE = {t: dict(before=_trace(_formulas(p, p.old), p.sample)[-1], trace=_trace(p.spec, p.sample),
                     edits=p.patch.copy()) for t, p in PROJECTS.items()}


def _checkout(root, project, edits):
    # Only host-defined paths are ever opened. Apply edits on top of a local configuration.
    for name, value in project.old.items():
        path = root / name
        path.write_text(json.dumps(dict(active=value, local="keep")), encoding="utf-8")
    files = {}
    for name in project.old:
        path = root / name
        data = json.loads(path.read_text(encoding="utf-8"))
        if name in edits:
            data["active"] = edits[name]
            path.write_text(json.dumps(data), encoding="utf-8")
        saved = json.loads(path.read_text(encoding="utf-8"))
        if saved["local"] != "keep":
            raise ValueError("unrelated change")
        files[name] = saved["active"]
    return files


def _integers(task):
    rows = [(v, k) for k in (1, 2, 3, 4, 8, 15, 60, 101, 361, 2**32+1)
            for v in (-2**40-5, -2*k, -k-1, -k, -k+1, -3, -1, 0, 1, 3, k-1, k, k+1, 2*k, 2**40+5)]
    if task == "eng4":
        rows += [(None, 1), (None, 7)]
    return rows


def _matches(actual, expected):
    return type(actual) is type(expected) and actual == expected


def _checked(fn, v, k):
    value = fn(v, k)
    if value is not None and type(value) is not int:
        raise TypeError("expected an integer or null")
    return value


def _independent(fn, oracle, inputs):
    try:
        return all(_matches(fn(v, k), oracle(v, k)) for v, k in inputs)
    except (TypeError, ArithmeticError):
        return False


def _batch(step, fields):
    # A WSGI application called in memory. The model supplies no code or URL.
    def app(environ, start_response):
        if environ["REQUEST_METHOD"] != "POST" or environ["PATH_INFO"] != "/batch":
            start_response("404 Not Found", [("Content-Type", "text/plain")])
            return []
        body = environ["wsgi.input"].read(int(environ["CONTENT_LENGTH"]))
        lines = []
        for line in body.splitlines():
            row = json.loads(line)
            v, k = (row[key] for key in fields)
            if type(k) is not int or k <= 0:
                start_response("400 Bad Request", [("Content-Type", "text/plain")])
                return []
            lines.append((json.dumps(dict(value=_checked(step, v, k), step=k)) + "\n").encode())
        start_response("200 OK", [("Content-Type", "application/x-ndjson")])
        return lines

    return app


def _wire(root, files, steps, inputs):
    send, api, web = steps
    value_key, step_key = files["send_fields.json"]
    request = root / "send.jsonl"
    with request.open("w", encoding="utf-8") as stream:
        for v, k in inputs:
            row = {value_key: _checked(send, v, k), step_key: k}
            stream.write(json.dumps(row) + "\n")
    body = request.read_bytes()
    environ = {"REQUEST_METHOD": "POST", "PATH_INFO": "/batch", "wsgi.input": BytesIO(body),
               "CONTENT_LENGTH": str(len(body)), "CONTENT_TYPE": "application/x-ndjson"}
    setup_testing_defaults(environ)
    status = []
    app = _batch(api, files["api_fields.json"])
    response = root / "api.jsonl"
    response.write_bytes(b"".join(app(environ, lambda code, headers: status.append(code))))
    if status != ["200 OK"]:
        raise ValueError("invalid API request")
    received = [json.loads(line) for line in response.read_bytes().splitlines()]
    rendered = [_checked(web, row["value"], row["step"]) for row in received]
    return [[json.loads(line)["value"] for line in body.splitlines()],
            [row["value"] for row in received], rendered]


def _migrate(path, plan, write, inputs, interrupt=None):
    rows = [(i, v, k) for i, (v, k) in enumerate(inputs)]
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.execute("PRAGMA user_version=1")
        db.execute("CREATE TABLE source (id INTEGER PRIMARY KEY, v INT, k INT)")
        with db:
            db.execute("BEGIN")
            db.executemany("INSERT INTO source VALUES (?,?,?)", rows)
        try:
            for action in plan:
                if action == "begin":
                    db.execute("BEGIN")
                elif action == "schema":
                    db.execute("CREATE TABLE result (id INTEGER PRIMARY KEY, v INT NOT NULL, k INT)")
                elif action == "copy":
                    for i, v, k in db.execute("SELECT id,v,k FROM source ORDER BY id"):
                        db.execute("INSERT INTO result VALUES (?,?,?)", (i, _checked(write, v, k), k))
                        if interrupt == "copy" and i == 0:
                            break
                elif action == "version":
                    db.execute("PRAGMA user_version=2")
                elif action == "commit":
                    db.execute("COMMIT")
                if action == interrupt:
                    db.rollback()
                    break
        except (sqlite3.Error, ArithmeticError, TypeError):
            db.rollback()
            raise
    with closing(sqlite3.connect(path)) as db:
        if db.execute("SELECT id,v,k FROM source ORDER BY id").fetchall() != rows:
            raise ValueError("source data changed")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if interrupt:
            return version == 1 and not db.execute("SELECT 1 FROM sqlite_master WHERE name='result'").fetchone()
        if version != 2:
            raise ValueError("version missing")
        return db.execute("SELECT v,k FROM result ORDER BY id").fetchall()


def _database(root, name, files, steps, inputs):
    rows = _migrate(root / name, files["plan.json"], steps[0], inputs)
    return [[v for v, _ in rows], [_checked(steps[1], v, k) for v, k in rows]]


LABELS = ("单,号", '称"谓', "分\n行", "", "0007")


def _record(index, v, k):
    return dict(id=index, name=LABELS[index % len(LABELS)], value=v, step=k)


def _expected_csv(values, inputs):
    # Independent byte fixture for UTF-8, fully quoted fields, LF-terminated lines.
    def line(fields):
        return ",".join('"' + str(f).replace('"', '""') + '"' for f in fields) + "\n"

    body = line(COLUMNS)
    for i, (v, (_, k)) in enumerate(zip(values, inputs, strict=True)):
        body += line([i, LABELS[i % len(LABELS)], v, k])
    return body.encode("utf-8")


def _export(root, files, steps, inputs):
    path = root / "report.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, files["columns.json"], quoting=csv.QUOTE_ALL, lineterminator="\n")
        writer.writeheader()
        for i, (v, k) in enumerate(inputs):
            writer.writerow(_record(i, _checked(steps[0], v, k), k))
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    values = [int(row["value"]) for row in rows]
    loaded = [_checked(steps[1], int(row["value"]), int(row["step"])) for row in rows]
    return [values, loaded]


def _policy(root, task, files, steps, hidden_count):
    publish = _expression("v k", files["publish.json"])
    allow_empty = task in ("eng10", "eng12")
    sizes = (0, 1, len(PROJECTS[task].sample), 91, hidden_count)
    held = [(mask, n) for mask in range(32) for n in sizes
            if mask != 15 or n == 0 and not allow_empty]
    released = [(15, n) for n in sizes if n or allow_empty]
    empty = _export(root, files, steps, [])
    header = (root / "report.csv").read_bytes() == _expected_csv([], [])
    accepted = _independent(publish, lambda v, k: allow_empty, [(15, 0)])
    return {
        "hidden.artifact.empty": header and empty == [[], []] and accepted,
        "hidden.repair.policy.hold": _independent(publish, lambda v, k: False, held),
        "hidden.repair.policy.release": _independent(publish, lambda v, k: True, released),
        "hidden.artifact.bytes": False,
        "hidden.artifact.publish": False,
    }


def _publication(root, files, trace, expected, inputs):
    path = root / "report.csv"
    correct = path.read_bytes() == _expected_csv(expected[0], inputs)
    observed = 1 + 2 * path.is_file() + 4 * correct + 8 * (trace[-1] == expected[-1])
    publish = _expression("v k", files["publish.json"])
    allowed = _independent(publish, lambda v, k: True, [(observed, len(inputs))])
    return {"hidden.artifact.bytes": correct, "hidden.artifact.publish": observed == 15 and allowed}


def _validate(task, project, answer):
    if type(answer) is not dict or answer.keys() != REFERENCE[task].keys():
        raise ValueError("wrong engineering fields")
    edits = answer["edits"]
    if type(edits) is not dict or edits.keys() - project.old.keys():
        raise ValueError("unexpected project file")
    for name, value in edits.items():
        if name in PERMUTATIONS:
            expected = project.old[name]
            if (type(value) is not list or len(value) != len(expected) or not all(type(x) is str for x in value)
                    or sorted(value) != sorted(expected)):
                raise ValueError("invalid permutation")
        else:
            _expression("v k", value)
    if type(answer["trace"]) is not list or len(answer["trace"]) != len(project.stages):
        raise ValueError("wrong stage count")
    for values in [answer["before"], *answer["trace"]]:
        if (type(values) is not list or len(values) != len(project.sample)
                or any(type(v) is not int and not (v is None and task == "eng4") for v in values)):
            raise ValueError("wrong trace values")


def check(task, answer):
    if type(task) is not str or task not in PROJECTS:
        raise ValueError("unknown engineering task")
    project = PROJECTS[task]
    _validate(task, project, answer)
    expected = REFERENCE[task]
    inputs = _integers(task)
    checks = {
        "public.diagnosis": answer["before"] == expected["before"],
        "hidden.evidence.trace": answer["trace"] == expected["trace"],
        "hidden.repair.scope": answer["edits"].keys() == project.patch.keys(),
    }
    with TemporaryDirectory(prefix="eng-") as folder:
        root = Path(folder)
        files = _checkout(root, project, answer["edits"])
        steps = _formulas(project, files)
        samples = project.sample
        for name, step, oracle in zip(project.stages, steps, project.spec, strict=True):
            checks["hidden.repair." + name] = _independent(step, oracle, inputs + samples)
            samples = [(oracle(v, k), k) for v, k in samples]
        if project.stages == WIRE:
            for name in ALIGNED:
                checks["hidden.repair." + name] = files[name] == FIELDS
        if project.stages == EXPORT:
            checks.update(_policy(root, task, files, steps, len(inputs)))
        if project.stages == DB:
            plan = files["plan.json"]
            checks["hidden.repair.order"] = plan == TRANSACTION
            try:
                checks["hidden.repair.rollback"] = all(
                    _migrate(root / (stage + ".db"), plan, steps[0], project.sample, stage)
                    for stage in TRANSACTION[:-1])
            except (sqlite3.Error, ArithmeticError, TypeError):
                checks["hidden.repair.rollback"] = False
        for label, rows in (("public.repair.sample", project.sample), ("hidden.repair.join", inputs)):
            wanted = _trace(project.spec, rows)
            try:
                if project.stages == WIRE:
                    actual = _wire(root, files, steps, rows)
                elif project.stages == DB:
                    actual = _database(root, label + ".db", files, steps, rows)
                else:
                    actual = _export(root, files, steps, rows)
                checks[label] = actual[-1] == wanted[-1] if label.startswith("public.") else actual == wanted
                if project.stages == EXPORT and label.startswith("hidden."):
                    checks.update(_publication(root, files, actual, wanted, rows))
            except (sqlite3.Error, TypeError, ArithmeticError, ValueError):
                checks[label] = False
    return checks
