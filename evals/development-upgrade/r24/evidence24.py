"""R24 regression traces, SQLite compatibility and cross-component receipts.

Only fixed fixtures and reviewed SQL are executed. No program or query comes
from the participant. The public check covers the unmodified system.
"""
from contextlib import closing
import sqlite3

from bootstrap24 import HERE

TASKS = [prefix + str(i) for prefix in ("review", "db", "repo") for i in range(1, 5)]
NEEDED = {task: {"review": ("regression",), "db": ("recovery",),
                 "repo": ("handoff", "decision")}[task[:-1]] for task in TASKS}


def question(task):
    if type(task) is not str or task not in TASKS:
        raise ValueError("unknown evidence task")
    return (HERE / "cases" / (task + ".md")).read_text(encoding="utf-8").strip()


# Each branch below also appears verbatim in the public paper.
def strip_width(row, x, y, z):
    n, w, gap = row
    if x and n == 1:
        return w + gap
    step = w + gap if y else w
    total = step * n
    if not y or z:
        total += n * gap
    return total - gap


def letters(row, x, y, z):
    text, size = row
    parts = text.split("/")
    if z:
        parts = [p for p in parts if p.strip()]
    parts = [p.strip() for p in parts if p]
    if y:
        parts = [p for p in parts if p != "0"]
    if x:
        parts = parts[-size:]
    return sum(i * len(p) for i, p in enumerate(parts[:size], 1))


def ink(row, x, y, z):
    old, proposed, locked = row
    store = {1: old} if old is not None else {}
    before = store.setdefault(1, 0) if z else store.get(1)
    writes = 0
    if not locked and (not y or proposed != before):
        store[1] = (proposed or before) if x else proposed
        writes += 1
    return (store.get(1) or 0) * 100 + len(store) * 10 + writes


def compass(row, x, y, z):
    index, delta, length = row
    if y and delta < 0:
        delta = abs(delta)
    shifted = index + delta + int(z)
    if x:
        return shifted % length
    return (shifted - int(z)) % length if delta else 0


# Frozen contract observations in input order. The actual old and changed
# behavior is recomputed, including existing errors.
REVIEWS = {
    "review1": (strip_width, [(0, 4, 3), (3, 2, 0), (2, 5, 2), (1, 9, 1), (1, 0, 3), (3, 0, 1)],
                [0, 6, 12, 9, 0, 2]),
    "review2": (letters, [("aa//b", 3), (" /xx/0", 2), ("ab/0/cd", 2),
                           ("x/y/zzz", 2), ("0/  /abc", 3), ("a/ /bb/c", 2)],
                [4, 4, 4, 3, 7, 5]),
    "review3": (ink, [(None, 3, True), (5, 5, False), (7, 0, False),
                      (None, 0, False), (0, 6, True), (4, 1, False)],
                [0, 510, 11, 11, 10, 111]),
    "review4": (compass, [(3, 0, 5), (4, 2, 5), (2, -1, 5), (3, -3, 6), (0, 0, 1), (0, -8, 7)],
                [3, 1, 1, 0, 0, 6]),
}


def _review(task):
    function, samples, required = REVIEWS[task]

    def trace(mask):
        return [function(row, bool(mask & 1), bool(mask & 2), bool(mask & 4)) for row in samples]

    old, current = trace(0), trace(7)
    history = [i for i, (a, b) in enumerate(zip(old, required), 1) if a != b]
    faults, witness = [], []
    for mask in range(1, 8):
        result = trace(mask)
        regressions = [i for i, (a, b, c) in enumerate(zip(old, required, result), 1) if a == b and c != b]
        faults.append(sum(1 << (i - 1) for i in regressions))
        witness.append(result[regressions[0] - 1] if regressions else None)
    return dict(before=old, current=current, history=history, faults=faults, witness=witness)


# Each query returns (id, value). The oracle is a separate set of expected
# rows so a shared SQL bug cannot make a faulty migration pass both checks.
QUERIES = {
    "db1": (
        "SELECT id,v-COALESCE(LAG(v) OVER(PARTITION BY k ORDER BY t,id),0) FROM src",
        "SELECT id,v-LAG(v,1,0) OVER(PARTITION BY k ORDER BY t,id) FROM src",
        "SELECT id,v-LAG(v,1,0) OVER(ORDER BY t,id) FROM src",
        "SELECT id,v-LAG(v,1,0) OVER(PARTITION BY k ORDER BY t,id DESC) FROM src"),
    "db2": (
        "SELECT id,v FROM src x WHERE v IS NOT NULL AND t=(SELECT MAX(t) FROM src WHERE k=x.k)",
        "SELECT id,v FROM src x WHERE v IS NOT NULL AND id=(SELECT MAX(id) FROM src WHERE k=x.k)",
        "SELECT id,v FROM src x WHERE v IS NOT NULL AND id=(SELECT id FROM src WHERE k=x.k ORDER BY t DESC,id DESC LIMIT 1)",
        "SELECT id,v FROM src x WHERE v IS NOT NULL AND id=(SELECT id FROM src WHERE k=x.k AND v IS NOT NULL ORDER BY t DESC,id DESC LIMIT 1)"),
    "db3": (
        "SELECT id,SUM(v) OVER(PARTITION BY k ORDER BY t) FROM src",
        "SELECT id,SUM(v) OVER(PARTITION BY k ORDER BY t,id) FROM src",
        "SELECT MIN(id),SUM(DISTINCT v) FROM src GROUP BY k,t",
        "SELECT id,COALESCE(SUM(v) OVER(PARTITION BY k ORDER BY t,id),0) FROM src"),
    "db4": (
        "SELECT id,(SELECT COUNT(*) FROM src WHERE k=x.k AND v=x.v AND t<x.t) FROM src x",
        "SELECT id,(SELECT COUNT(*) FROM src WHERE k=x.k AND v IS x.v AND t<x.t) FROM src x",
        "SELECT id,(SELECT COUNT(DISTINCT t) FROM src WHERE k=x.k AND v IS x.v AND t<x.t) FROM src x",
        "SELECT id,(SELECT COUNT(DISTINCT t) FROM src WHERE k=x.k AND v=x.v AND t<x.t) FROM src x"),
}

DATA = {
    "db1": [(1, 1, 9, 7), (2, 2, 4, 6), (3, 1, 3, 8), (4, 1, 3, None), (5, 1, 9, 0), (6, 2, 2, -2)],
    "db2": [(1, 1, 7, 3), (2, 1, 7, 0), (3, 2, 3, 7), (4, 1, 6, 5), (5, 2, 4, None), (6, 3, 0, -2)],
    "db3": [(1, 2, 8, 4), (2, 1, 3, None), (3, 1, 6, -5), (4, 2, 8, 4), (5, 1, 8, 0), (6, 1, 6, 2)],
    "db4": [(1, 1, 4, None), (2, 1, 3, None), (3, 1, 4, None), (4, 2, 6, None), (5, 1, 6, None), (6, 1, 6, 0),
            (7, 1, 7, 0), (8, 1, 8, 0)],
}
EXPECTED = {
    "db1": [(1, None), (2, 8), (3, 8), (4, None), (5, -7), (6, -2)],
    "db2": [(2, 0), (6, -2)],
    "db3": [(1, 4), (2, 0), (3, -5), (4, 8), (5, -3), (6, -3)],
    "db4": [(1, 1), (2, 0), (3, 1), (4, 0), (5, 2), (6, 0), (7, 1), (8, 2)],
}
ALTERNATE = [(9, 3, 1, 2), (7, 3, 1, 2), (1, 8, 9, None), (5, 8, 10, None), (4, 3, 2, 2), (8, 3, 4, None),
             (6, 3, 5, 9), (2, 2, 1, 3), (3, 2, 1, 4)]
OTHER = {
    "db1": [(1, None), (2, 3), (3, 1), (4, 0), (5, None), (6, None), (7, 2), (8, None), (9, 0)],
    "db2": [(3, 4), (6, 9)],
    "db3": [(1, 0), (2, 3), (3, 7), (4, 6), (5, 0), (6, 15), (7, 2), (8, 6), (9, 4)],
    "db4": [(1, 0), (2, 0), (3, 0), (4, 1), (5, 1), (6, 0), (7, 0), (8, 0), (9, 0)],
}
# Begin/end offsets into the three-step migration. end is exclusive.
WINDOWS = {"12": (0, 2), "23": (1, 3), "13": (0, 3), "22": (1, 2)}
LAYOUT = {"db1": ("12", "23", "13", "22"), "db2": ("13", "12", "22", "23"),
          "db3": ("23", "12", "22", "13"), "db4": ("22", "13", "23", "12")}
OLD_ROWS = [(90, -2), (91, None)]


def _migrate(rows, sql, window, stop=None, runs=1):
    begin, end = WINDOWS[window]
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.execute("CREATE TABLE src(id INTEGER PRIMARY KEY,k INTEGER NOT NULL,t INTEGER NOT NULL,v INTEGER)")
        db.execute("CREATE TABLE dst(id INTEGER PRIMARY KEY,v INTEGER)")
        db.executemany("INSERT INTO src VALUES (?,?,?,?)", rows)
        db.executemany("INSERT INTO dst VALUES (?,?)", OLD_ROWS)
        commands = ["DELETE FROM dst", "INSERT INTO dst " + sql, "PRAGMA user_version=1"]
        for _ in range(runs):
            for i, command in enumerate(commands):
                if begin == i:
                    db.execute("BEGIN")
                db.execute(command)
                if end == i + 1:
                    db.commit()
                if i + 1 == stop:
                    db.rollback()
                    break
        return db.execute("SELECT * FROM dst ORDER BY id").fetchall(), db.execute("PRAGMA user_version").fetchone()[0]


def _db(task):
    before, _ = _migrate(DATA[task], QUERIES[task][0], "12")
    return dict(before=[list(row) for row in before], after=[list(row) for row in EXPECTED[task]],
                query={"db1": "B", "db2": "C", "db3": "D", "db4": "C"}[task],
                window="PQRS"[LAYOUT[task].index("13")])


def _migration_checks(task, answer):
    sql = QUERIES[task]["ABCD".index(answer["query"])]
    window = LAYOUT[task]["PQRS".index(answer["window"])]
    return {
        "public.repair.sample": _migrate(DATA[task], sql, window) == (EXPECTED[task], 1),
        "hidden.repair.repeat": _migrate(ALTERNATE, sql, window, runs=2) == (OTHER[task], 1),
        "hidden.repair.empty": _migrate([], sql, window) == ([], 1),
        "hidden.repair.interrupt": all(_migrate(DATA[task], sql, window, stop=i) == (OLD_ROWS, 0)
                                       for i in (1, 2)),
    }


def seats(v, code, sending):
    if sending:
        return {"A": v + 1, "B": v // 5 * 5 + 5 - v % 5, "C": 20 - v, "D": v}[code]
    row, col = divmod(v - 1, 5)
    return {"A": v - 1, "B": 20 - v, "C": row * 5 + 4 - col, "D": row * 5 + 5 - col}[code]


def dial(v, code, sending):
    if sending:
        return {"A": v * 2 + 1, "B": v * 2, "C": v * 2 - 1, "D": (v + 1) * 2}[code]
    return {"A": v // 2, "B": (v + 1) // 2, "C": (v - 2) // 2, "D": (v - 1) // 2}[code]


def contour(v, code, sending):
    if sending:
        return {"A": 2 * abs(v) + int(v < 0), "B": abs(v) * 2, "C": 2 * abs(v) - int(v < 0),
                "D": 2 * abs(v) + int(v >= 0)}[code]
    return {"A": -(v // 2) if v % 2 else v // 2, "B": -((v + 1) // 2) if v % 2 else v // 2,
            "C": (v // 2) if v % 2 else -(v // 2), "D": v // 2}[code]


def valves(v, code, sending):
    a, b, c = v & 1, v >> 1 & 1, v >> 2 & 1
    return {"A": v, "B": 4 * a + 2 * b + c, "C": 4 * a + 2 * c + b, "D": 4 * b + 2 * a + c}[code]


# Input and wire probes are independent. Hidden checks span the complete
# finite domains. A wire contract is checked even when round trips agree.
ADAPTERS = {
    "repo1": (seats, [0, 4, 6, 14, 19], [1, 7, 10, 12, 16], range(20), range(1, 21), "BC"),
    "repo2": (dial, [-3, -1, 0, 2, 4], [-5, -2, 0, 1, 8], range(-5, 6), range(-11, 11), "CB"),
    "repo3": (contour, [-4, -1, 0, 2, 5], [0, 3, 5, 6, 9], range(-5, 6), range(11), "CB"),
    "repo4": (valves, [2, 3, 4, 5, 7], [1, 2, 4, 6, 7], range(8), range(8), "CD"),
}

# Each row is a completed check. Component checks reset the joining evidence
# for the same build, including a previously successful check.
LOGS = {
    "repo1": ["S ab +", "R ab +", "J ab + 1 2", "S aa -", "S ab +", "J ab + 1 2",
              "R ab -", "R ab +", "J ab + 5 8", "J aa - 4 2"],
    "repo2": ["R ab +", "S ab +", "J ab + 2 1", "R ab +", "S aa +", "J ab + 2 1",
              "J aa + 5 4", "S ab +", "J ab + 2 4", "J ab + 8 1"],
    "repo3": ["S ab +", "R aa +", "R ab +", "J ab - 1 3", "S ab +", "R ab +",
              "J ab + 5 6", "J ab - 1 3", "R ba -", "J ab - 5 6"],
    "repo4": ["R ba -", "R ab +", "S ab -", "J ab + 3 2", "S ab +", "J ab + 5 2",
              "J ab - 3 2", "J aa - 5 2", "S ba +", "J ab + 9 2"],
}


def _gate(log):
    latest = {"S": 0, "R": 0, "J": 0}
    for index, row in enumerate(log, 1):
        kind, build, _, *refs = row.split()
        if build != "ab":
            continue
        if kind != "J":
            latest[kind], latest["J"] = index, 0
        elif latest["S"] and latest["R"] and list(map(int, refs)) == [latest["S"], latest["R"]]:
            latest["J"] = index
    ids = [latest[kind] for kind in ("S", "R", "J")]
    return ids, all(n > 0 and log[n - 1].split()[2] == "+" for n in ids)


def _repo(task):
    function, inputs, packets, _, _, codes = ADAPTERS[task]
    issued = [function(i, "A", True) for i in inputs]
    proof, release = _gate(LOGS[task])
    return dict(before=[function(i, "A", False) for i in issued], issued=issued,
                accepted=[function(i, "A", False) for i in packets],
                send=codes[0], read=codes[1], proof=proof, release=release)


def _adapter_checks(task, answer):
    f, _, _, inputs, packets, codes = ADAPTERS[task]
    send, read = answer["send"], answer["read"]
    return {
        "hidden.repair.send": all(f(i, send, True) == f(i, codes[0], True) for i in inputs),
        "hidden.repair.read": all(f(i, read, False) == f(i, codes[1], False) for i in packets),
        "hidden.repair.flow": all(f(f(i, send, True), read, False) == f(f(i, codes[0], True), codes[1], False)
                                  for i in inputs),
    }


REFERENCE = {task: (_review(task) if task in REVIEWS else _db(task) if task in DATA else _repo(task))
             for task in TASKS}


def _integers(value, length=None, nullable=False):
    if (type(value) is not list or length is not None and len(value) != length
            or not all(type(n) is int or nullable and n is None for n in value)):
        raise ValueError("expected integer trace")


def _choice(value, options):
    if type(value) is not str or len(value) != 1 or value not in options:
        raise ValueError("invalid patch")


def check(task, answer):
    if type(task) is not str or task not in REFERENCE or type(answer) is not dict or answer.keys() != REFERENCE[task].keys():
        raise ValueError("wrong answer fields")
    target = REFERENCE[task]
    checks = {"public.diagnosis": answer["before"] == target["before"]}
    if task in REVIEWS:
        _integers(answer["before"], 6)
        _integers(answer["current"], 6)
        _integers(answer["history"])
        _integers(answer["faults"], 7)
        _integers(answer["witness"], 7, nullable=True)
        checks["hidden.history"] = answer["history"] == target["history"]
        checks["hidden.evidence.current"] = answer["current"] == target["current"]
        for index, expected in enumerate(target["faults"]):
            mask = index + 1
            name = "hit" if expected else "clean"
            if mask not in (1, 2, 4):
                name = "joint"
            checks[f"hidden.{name}.{mask}"] = answer["faults"][index] == expected
            checks[f"hidden.evidence.{mask}"] = answer["witness"][index] == target["witness"][index]
    elif task in DATA:
        for key in ("before", "after"):
            if type(answer[key]) is not list:
                raise ValueError("expected migration rows")
            for pair in answer[key]:
                _integers(pair, 2, nullable=True)
                if type(pair[0]) is not int:
                    raise ValueError("expected id")
        _choice(answer["query"], "ABCD")
        _choice(answer["window"], "PQRS")
        checks["hidden.evidence.after"] = answer["after"] == target["after"]
        checks.update(_migration_checks(task, answer))
    else:
        for key in ("before", "issued", "accepted"):
            _integers(answer[key], 5)
        _integers(answer["proof"], 3)
        for key in ("send", "read"):
            _choice(answer[key], "ABCD")
        if type(answer["release"]) is not bool:
            raise ValueError("expected boolean")
        for key in ("issued", "accepted", "proof"):
            checks["hidden.evidence." + key] = answer[key] == target[key]
        gate = "hidden.release" if target["release"] else "hidden.hold.release"
        checks[gate] = answer["release"] == target["release"]
        checks.update(_adapter_checks(task, answer))
    return checks
