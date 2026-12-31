"""Incremental SQLite upgrades, paired file edits and conflicting delivery records.

Submissions select fixed queries, edit bounded numeric slots or supply traces.
No SQL, executable content or file path comes from an answer.
"""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from bootstrap25 import HERE

TASKS = [kind + str(i) for kind in ("db", "repo", "proof") for i in range(1, 5)]
NEEDED = {task: {"db": ("recovery",), "repo": ("regression", "handoff"),
                 "proof": ("decision",)}[task[:-1]] for task in TASKS}


def question(task):
    if type(task) is not str or task not in TASKS:
        raise ValueError("unknown project task")
    return (HERE / "cases" / (task + ".md")).read_text(encoding="utf-8").strip()


# Per group, every projection must retain each source ID. SQL choices are
# checked against a separate list-based oracle on visible and unseen rows.
SAMPLE = [(1, 2, 7, 3), (2, 5, 9, None), (3, 2, 7, None), (4, 2, 1, 4),
          (5, 5, 2, 0), (6, 5, 5, 0), (7, 2, 9, 4), (8, 5, 6, -1)]
OTHER = [(4, 1, 0, None), (6, 1, 0, 2), (8, 4, 0, 6), (1, 4, 0, -1),
         (3, 9, 7, 6), (5, 9, 7, 4), (9, 1, 4, None), (2, 9, 2, 0),
         (7, 1, 5, None), (11, 4, 5, 0), (12, 4, 5, None), (13, 9, 12, 6)]

EXPRESSIONS = {
    "db1": (
        "SUM(v) OVER(ORDER BY t,id)",
        "(SELECT SUM(v) FROM src WHERE k=x.k AND t<=x.t AND v IS NOT NULL)",
        "COALESCE((SELECT SUM(v) FROM src WHERE k=x.k AND (t,id)<=(x.t,x.id) AND "
        "NOT EXISTS(SELECT 1 FROM src z WHERE z.k=x.k AND z.v IS NULL AND (z.t,z.id)>(src.t,src.id) "
        "AND (z.t,z.id)<=(x.t,x.id))),0)",
        "COALESCE(SUM(v) OVER(ORDER BY t,id),0)"),
    "db2": (
        "LEAD(t) OVER(ORDER BY t,id)-t",
        "(SELECT MIN(t)-x.t FROM src WHERE k=x.k AND t>x.t)",
        "(SELECT MIN(t)-x.t FROM src WHERE t>x.t)",
        "COALESCE((SELECT MIN(t)-x.t FROM src WHERE k=x.k AND t>x.t),0)"),
    "db3": (
        "RANK() OVER(ORDER BY v DESC)",
        "DENSE_RANK() OVER(ORDER BY v DESC)",
        "CASE WHEN v IS NOT NULL THEN RANK() OVER(ORDER BY v DESC) END",
        "CASE WHEN v IS NOT NULL THEN DENSE_RANK() OVER(ORDER BY v DESC) END"),
    "db4": (
        "LAG(v) OVER(ORDER BY t,id)",
        "(SELECT v FROM src WHERE k=x.k AND t<x.t AND v IS NOT NULL ORDER BY t DESC,id DESC LIMIT 1)",
        "(SELECT v FROM src WHERE k=x.k AND (t,id)<(x.t,x.id) AND v IS NOT NULL ORDER BY t DESC,id DESC LIMIT 1)",
        "MAX(v) OVER(ORDER BY t,id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)"),
}
# P/Q/R permute atomic, copy-first and cursor-first plans.
PLANS = {"db1": "WCT", "db2": "TCW", "db3": "CTW", "db4": "CWT"}


def _expected(task, rows):
    result = []
    for key, lane, tick, value in sorted(rows):
        group = sorted((t, i, v) for i, k, t, v in rows if k == lane)
        previous = [v for t, i, v in group if (t, i) < (tick, key)]
        if task == "db1":
            out = 0
            for item in [*previous, value]:
                out = 0 if item is None else out + item
        elif task == "db2":
            out = min((t - tick for t, _, _ in group if t > tick), default=None)
        elif task == "db3":
            out = None if value is None else 1 + len({v for _, _, v in group if v is not None and v > value})
        else:
            out = next((v for v in reversed(previous) if v is not None), None)
        result.append([key, out])
    return result


def _migrate(rows, expression, plan, *, interrupt=None, replay=False):
    lanes = sorted({k for _, k, _, _ in rows})
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.execute("CREATE TABLE src(id INTEGER PRIMARY KEY,k INTEGER,t INTEGER,v INTEGER)")
        db.executemany("INSERT INTO src VALUES(?,?,?,?)", rows)
        db.execute("CREATE TABLE dst(id INTEGER,v INTEGER)")
        db.execute("CREATE TABLE progress(last INTEGER)")
        db.execute("INSERT INTO progress VALUES(0)")
        copy = "INSERT INTO dst SELECT id," + expression + " FROM src x WHERE k=?"
        mark = "UPDATE progress SET last=?"

        def resume(fault):
            last, = db.execute("SELECT last FROM progress").fetchone()
            for lane in lanes:
                if lane <= last:
                    continue
                if plan == "T":
                    db.execute("BEGIN")
                first, second = (mark, copy) if plan == "C" else (copy, mark)
                db.execute(first, (lane,))
                if lane == fault:
                    db.rollback()
                    return
                db.execute(second, (lane,))
                db.commit()

        resume(interrupt)
        if interrupt is not None or replay:
            resume(None)
        return [list(pair) for pair in db.execute("SELECT * FROM dst ORDER BY id")]


def _db_answer(task):
    return dict(before=_migrate(SAMPLE, EXPRESSIONS[task][0], "W"), after=_expected(task, SAMPLE),
                query={"db1": "C", "db2": "B", "db3": "D", "db4": "C"}[task],
                plan="PQR"[PLANS[task].index("T")])


def _db_checks(task, answer):
    for key in ("before", "after"):
        pairs = answer[key]
        if type(pairs) is not list or len(pairs) != len(SAMPLE):
            raise ValueError("expected every projected row")
        for pair in pairs:
            _numbers(pair, 2, nullable=True)
            if pair[0] is None:
                raise ValueError("missing ID")
    for key, options in (("query", "ABCD"), ("plan", "PQR")):
        value = answer[key]
        if type(value) is not str or len(value) != 1 or value not in options:
            raise ValueError("unknown migration choice")
    expression = EXPRESSIONS[task]["ABCD".index(answer["query"])]
    plan = PLANS[task]["PQR".index(answer["plan"])]
    expected = _expected(task, OTHER)
    return {
        "public.repair.normal": _migrate(SAMPLE, expression, plan) == REFERENCE[task]["after"],
        "hidden.evidence.after": answer["after"] == REFERENCE[task]["after"],
        "hidden.repair.replay": _migrate(OTHER, expression, plan, replay=True) == expected,
        "hidden.repair.empty": _migrate([], expression, plan, replay=True) == [],
        "hidden.repair.resume": all(_migrate(OTHER, expression, plan, interrupt=k) == expected for k in (1, 4, 9)),
    }


# The first two tables are the incompatible shipper and importer in the
# checkout. Independent acceptance fixtures include an alias and a hole.
# Each tuple holds old send, old read, contracted send and contracted read.
ADAPTERS = {
    "repo1": ([1, 2, 3, 6, 5, 4], [None, 0, 1, 2, 5, 4, 3, 0],
              [1, 3, 5, 2, 4, 6], [3, 0, 3, 1, 4, 2, 5, None]),
    "repo2": ([5, 1, 2, 3, 4, 0], [5, 1, 2, 3, 4, 0, None, 5],
              [3, 4, 5, 0, 1, 2], [3, 4, 5, 0, 1, 2, None, 0]),
    "repo3": ([1, 2, 3, 4, 5, 6], [None, 0, 1, 2, 3, 4, 5, 5],
              [6, 5, 4, 1, 2, 3], [None, 3, 4, 5, 2, 1, 0, 3]),
    "repo4": ([0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5, None, None],
              [4, 2, 6, 1, 3, 5], [None, 3, 1, 4, 0, 5, 2, 2]),
}
PROBES = [7, 6, 0, 1, 4]


def _edits(old, new):
    return [[i, b] for i, (a, b) in enumerate(zip(old, new)) if a != b]


def _repo_answer(task):
    old_send, old_read, send, read = ADAPTERS[task]
    return dict(before=[old_read[x] for x in old_send], accepted=[old_read[i] for i in PROBES],
                write=_edits(old_send, send), read=_edits(old_read, read))


def _apply(path, changes, limit, nullable):
    config = json.loads(path.read_text(encoding="utf-8"))
    table = config["current"]
    if type(changes) is not list or len(changes) > len(table):
        raise ValueError("expected sparse file edits")
    last = -1
    for edit in changes:
        _numbers(edit, 2, nullable=nullable)
        i, value = edit
        if i is None or not last < i < len(table) or (value is not None and not 0 <= value < limit):
            raise ValueError("invalid slot or value")
        table[i] = value
        last = i
    if changes:
        path.write_text(json.dumps(config), encoding="utf-8")


def _repo_checks(task, answer):
    _numbers(answer["before"], 6)
    _numbers(answer["accepted"], len(PROBES), nullable=True)
    old_send, old_read, send, read = ADAPTERS[task]
    with TemporaryDirectory(prefix="handoff-") as tmp:
        writer, reader = Path(tmp, "writer.json"), Path(tmp, "reader.json")
        for path, table in ((writer, old_send), (reader, old_read)):
            path.write_text(json.dumps({"legacy": table, "current": table}), encoding="utf-8")
        _apply(writer, answer["write"], 8, False)
        _apply(reader, answer["read"], 6, True)
        producer = json.loads(writer.read_text(encoding="utf-8"))
        consumer = json.loads(reader.read_text(encoding="utf-8"))
        issued = producer["current"]
        received = consumer["current"]
        return {
            "public.repair.join": [received[n] for n in issued] == list(range(6)),
            "hidden.evidence.accepted": answer["accepted"] == REFERENCE[task]["accepted"],
            "hidden.repair.outbound": issued == send,
            "hidden.repair.inbound": received == read,
            "hidden.repair.legacy": producer["legacy"] == old_send and consumer["legacy"] == old_read,
            "hidden.repair.minimal": len(answer["write"]) == len(_edits(old_send, issued))
                                     and len(answer["read"]) == len(_edits(old_read, received)),
        }


# (candidate, environment, deadline, lifetime, mandatory positions, quorum, receipts)
# Receipts arrive in displayed order, not in attempt number order.
GATES = {
    "proof1": ("c2", "eu", 90, 10, "A", 2, [
        "c2 eu A 1 80 +", "c2 eu B 3 82 +", "c2 eu C 2 83 -", "c1 eu B 5 85 +",
        "c2 eu A 3 84 -", "c2 eu A 2 83 +", "c2 eu C 4 86 +", "c2 us A 7 87 +",
        "c2 eu B 6 89 -", "c2 eu B 5 87 +", "c2 eu A 4 90 +", "c2 eu C 3 85 -"]),
    "proof2": ("n7", "p2", 120, 15, "B", 2, [
        "n7 p2 A 2 106 +", "n7 p2 B 4 105 +", "n7 p2 C 3 105 +", "n7 p3 A 2 110 -",
        "n7 p2 C 5 111 -", "n7 p2 C 1 104 +", "n7 p2 C 8 114 +", "n7 p2 B 6 115 +",
        "n8 p2 C 10 117 -", "n7 p2 C 6 113 -", "n7 p2 B 8 119 -", "n7 p2 B 7 118 +"]),
    "proof3": ("w3", "arm", 64, 8, "", 2, [
        "w3 arm A 4 55 +", "w3 arm B 1 56 +", "w3 arm C 3 56 +", "w3 x86 A 5 59 +",
        "w3 arm C 4 57 -", "w3 arm A 2 53 +", "w3 arm C 7 61 +", "w3 arm B 5 60 -",
        "w3 arm B 4 58 +", "w3 arm A 6 62 +", "w3 arm C 5 59 -", "w4 arm A 9 64 -"]),
    "proof4": ("d8", "west", 48, 5, "", 3, [
        "d8 west A 3 43 +", "d8 west B 1 42 +", "d8 west C 3 44 +", "d8 west B 2 43 +",
        "d8 west A 4 45 -", "d8 west A 1 36 +", "d8 west A 7 46 +", "d8 west B 4 46 -",
        "d8 west B 5 47 +", "d8 west C 7 49 +", "d8 east B 6 48 +", "d8 west C 6 48 +"]),
}


def _gate(task, count):
    candidate, env, now, lifetime, required, quorum, rows = GATES[task]
    latest = {}
    for i, row in enumerate(rows[:count], 1):
        version, target, stage, attempt, tick, status = row.split()
        if (version, target) == (candidate, env):
            previous = latest.get(stage)
            if previous is None or int(attempt) > previous[0]:
                latest[stage] = int(attempt), i, int(tick), status
    proof, passed = [], set()
    for stage in "ABC":
        item = latest.get(stage)
        if item is None or not 0 <= now - item[2] <= lifetime:
            proof.append(0)
        else:
            proof.append(item[1])
            if item[3] == "+":
                passed.add(stage)
    return proof, set(required) <= passed and len(passed) >= quorum


def _proof_answer(task):
    rows = GATES[task][-1]
    before = [max(i for i, row in enumerate(rows, 1) if row.split()[2] == stage) for stage in "ABC"]
    proof, release = _gate(task, len(rows))
    return dict(before=before, proof=proof, history=[_gate(task, n)[1] for n in (3, 6, 9, 11)], release=release)


def _proof_checks(task, answer):
    target = REFERENCE[task]
    _numbers(answer["before"], 3)
    _numbers(answer["proof"], 3)
    history = answer["history"]
    if (type(answer["release"]) is not bool or type(history) is not list or len(history) != 4
            or not all(type(item) is bool for item in history)):
        raise ValueError("expected gate decisions")
    gate = "hidden.release" if target["release"] else "hidden.hold.release"
    return {
        "hidden.evidence.proof": answer["proof"] == target["proof"],
        "hidden.state.prefix": history == target["history"],
        gate: answer["release"] == target["release"],
    }


def _numbers(items, length, nullable=False):
    if (type(items) is not list or len(items) != length
            or not all(type(v) is int or nullable and v is None for v in items)):
        raise ValueError("wrong integer list")


REFERENCE = {task: (_db_answer(task) if task in PLANS else _repo_answer(task) if task in ADAPTERS
                    else _proof_answer(task)) for task in TASKS}


def check(task, answer):
    if (type(task) is not str or task not in REFERENCE or type(answer) is not dict
            or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("wrong project answer")
    checker = _db_checks if task in PLANS else _repo_checks if task in ADAPTERS else _proof_checks
    return {"public.diagnosis": answer["before"] == REFERENCE[task]["before"], **checker(task, answer)}
