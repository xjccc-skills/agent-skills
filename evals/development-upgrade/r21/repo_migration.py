"""Fixed declarative repairs. Never evaluate candidate SQL, source or filenames.

Frozen repository excerpts (agent-skills, paths relative to the repository root):
* repo1: 2cd93c7 evals/development-upgrade/r6/{replay.py:extra,repair.py:collect}
  and development-delivery/skills/development-delivery/scripts/evidence_gate.py:
  snapshot, verify. Historical failure fixed in 8672c6e. Hold other scope inputs
  constant and compare the canonical case preimages, without file I/O.
* repo2: 06e25c0 evals/workflow-v5.1/eval.py:review_intake, finding_issue.
  Inject early reservation, incomplete anchors and an incomplete path check.
  Precompute the envelope/row validation and path states in the fixtures.
* repo3: 6557ccc development-delivery/skills/development-delivery/scripts/
  candidate_guard.py:compare, alternatives, refine. Inject baseline comparison,
  tuple keys and an offer counter. Two scalar decisions replace full mappings.
These are standalone replay slices, not claims of bugs in the current checkout.
"""
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


REFERENCE = {
    "db1": dict(before=[4, 6], group="tenant_key", winner="revision_id",
                tombstones="after", publish="reset"),
    "db2": dict(before=[14, 1], steps=["open", "reserve", "apply", "mark", "close"],
                identity="tenant_event", guard="inserted"),
    "db3": dict(before=[0, 0], steps=["off", "begin", "build", "copy", "drop", "rename",
                                      "index", "check", "stamp", "commit", "on"],
                failure="rollback_on"),
    "repo1": dict(failure="snapshot", expected="flag", proof="exact", feedback="raw"),
    "repo2": dict(before=["invalid", "duplicate", "duplicate", "valid"],
                  identity="claim", reserve="valid", path="either", failure="keep"),
    "repo3": dict(before=[0, 1], prior="best", admit="safe", key="json", budget="runs"),
}

OPTIONS = {
    "db1": dict(group="key tenant tenant_key", winner="id revision_id revision_first anti_join",
                tombstones="before after retain", publish="append replace reset outside"),
    "db2": dict(identity="event tenant_event row", guard="inserted changed exists always"),
    "db3": dict(failure="rollback_on on_rollback rollback commit_on"),
    "repo1": dict(failure="snapshot verify collect sender", expected="wire flag integer",
                  proof="wire exact loose mass shared typed", feedback="raw proof copy"),
    "repo2": dict(identity="text raw claim locus", reserve="first valid", path="exists either none",
                  failure="abort skip keep"),
    "repo3": dict(prior="origin last best", admit="gain safe count", key="tuple json typed",
                  budget="offers runs valid"),
}


def _validate(task, answer):
    if (type(task) is not str or task not in REFERENCE
            or type(answer) is not dict or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("expected the exact answer fields")
    for field, domain in OPTIONS[task].items():
        if type(answer[field]) is not str or answer[field] not in domain.split():
            raise ValueError(f"invalid {field}")
    if "steps" in answer:
        steps = answer["steps"]
        if (type(steps) is not list or not all(type(x) is str for x in steps)
                or sorted(steps) != sorted(REFERENCE[task]["steps"])):
            raise ValueError("expected each step exactly once")
    if "before" in answer:
        trace = answer["before"]
        if type(trace) is not list:
            raise ValueError("expected an array")
        if task == "repo2":
            valid = all(type(x) is str and x in ("invalid", "duplicate", "valid") for x in trace)
        else:
            valid = all(type(x) is int for x in trace)
        if not valid:
            raise ValueError("invalid original trace")


# All identifiers, statements and data come from fixed host fixtures.
HISTORY = [(1, "A", "p", 3, "x"), (2, "B", "p", 1, "b"), (3, "A", "p", 3, "y"),
           (4, "A", "q", 1, "z"), (5, "A", "q", 2, None), (6, "A", "p", 2, "w")]


def _rebuild(plan, rows, *, stale=False, interrupt=False):
    keys = {"key": ("k",), "tenant": ("t",), "tenant_key": ("t", "k")}[plan["group"]]
    before = "WHERE v IS NOT NULL" if plan["tombstones"] == "before" else ""
    after = "AND v IS NOT NULL" if plan["tombstones"] == "after" else ""
    if plan["winner"] == "anti_join":
        match = " AND ".join(f"n.{col}=s.{col}" for col in keys)
        select = (f"SELECT t,k,id FROM src s WHERE NOT EXISTS (SELECT 1 FROM src n "
                  f"WHERE {match} AND (n.rev,n.id)>(s.rev,s.id)) {after}")
    else:
        order = {"id": "id DESC", "revision_id": "rev DESC,id DESC",
                 "revision_first": "rev DESC,id ASC"}[plan["winner"]]
        select = (f"SELECT t,k,id FROM (SELECT *,row_number() OVER "
                  f"(PARTITION BY {','.join(keys)} ORDER BY {order}) AS pos FROM src) "
                  f"WHERE pos=1 {after}")
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.execute("CREATE TABLE log(id INTEGER PRIMARY KEY,t,k,rev,v)")
        db.execute("CREATE TABLE live(t,k,id,PRIMARY KEY(t,k))")
        db.executemany("INSERT INTO log VALUES(?,?,?,?,?)", rows)
        if stale:
            db.executemany("INSERT INTO live VALUES(?,?,?)", [("A", "p", 0), ("A", "q", -1)])
        if plan["publish"] == "outside":
            db.execute("DELETE FROM live")
        db.execute("BEGIN")
        if plan["publish"] == "reset":
            db.execute("DELETE FROM live")
        insert = "REPLACE" if plan["publish"] == "replace" else "INSERT"
        try:
            db.execute(f"WITH src AS (SELECT * FROM log {before}) {insert} INTO live {select}")
        except sqlite3.IntegrityError:
            return None
        db.execute("ROLLBACK" if interrupt else "COMMIT")
        return [r[0] for r in db.execute("SELECT id FROM live ORDER BY id")]


def _snapshot(plan):
    return {
        "public.rebuild": _rebuild(plan, HISTORY) == [2, 3],
        "hidden.partitions": _rebuild(plan, HISTORY[:2] + HISTORY[3:4]) == [1, 2, 4],
        "hidden.order": _rebuild(plan, [HISTORY[i] for i in (0, 2, 5)]) == [3],
        "hidden.deletion": _rebuild(plan, HISTORY[3:5]) == [],
        "hidden.replace": _rebuild(plan, HISTORY[:1], stale=True) == [1],
        "hidden.recovery": _rebuild(plan, HISTORY[:1], stale=True, interrupt=True) == [-1, 0],
    }


EVENTS = [(1, "A", "x", 2), (3, "A", "x", 2), (7, "B", "x", -4), (9, "A", "y", 0)]


def _consume(plan, path, events, stop=None):
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        cursor = db.execute("SELECT pos FROM progress").fetchone()[0]
        for row, tenant, event, delta in events:
            if row <= cursor:
                continue
            receipt = {"tenant_event": (tenant, event), "event": ("", event),
                       "row": ("", row)}[plan["identity"]]
            inserted = False
            for action in plan["steps"]:
                if action == "open":
                    db.execute("BEGIN")
                elif action == "close":
                    db.execute("COMMIT")
                elif action == "mark":
                    db.execute("UPDATE progress SET pos=?", (row,))
                elif action == "reserve":
                    result = db.execute("INSERT OR IGNORE INTO seen VALUES(?,?)", receipt)
                    inserted = result.rowcount == 1
                elif action == "apply":
                    allowed = {"inserted": inserted, "always": True,
                               "changed": db.execute("SELECT changes()").fetchone()[0] == 1,
                               "exists": db.execute("SELECT 1 FROM seen WHERE t=? AND e=?", receipt).fetchone() is not None}
                    if allowed[plan["guard"]]:
                        db.execute("UPDATE balance SET total=total+? WHERE t=?", (delta, tenant))
                if stop == (row, action):
                    return  # Connection.close rolls back any open transaction.


def _durable(path):
    with closing(sqlite3.connect(path)) as db:
        return (tuple(r[0] for r in db.execute("SELECT total FROM balance ORDER BY t")),
                db.execute("SELECT pos FROM progress").fetchone()[0],
                tuple(db.execute("SELECT t,e FROM seen ORDER BY t,e")))


def _resume(plan, events, expected, stop=None):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "ledger.db"
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            db.executescript("""
                CREATE TABLE balance(t PRIMARY KEY,total);
                INSERT INTO balance VALUES('A',10),('B',10);
                CREATE TABLE progress(pos);
                INSERT INTO progress VALUES(0);
                CREATE TABLE seen(t,e,PRIMARY KEY(t,e));
            """)
        try:
            _consume(plan, path, events, stop)
            if stop and _durable(path) != ((12, 10), 3, (("A", "x"),)):
                return False
            _consume(plan, path, events)
            return _durable(path) == expected
        except sqlite3.OperationalError:
            return False


def _ledger(plan):
    expected = ((12, 6), 9, (("A", "x"), ("A", "y"), ("B", "x")))
    return {
        "public.duplicates": _resume(plan, EVENTS[:2], ((12, 10), 3, (("A", "x"),))),
        "hidden.cross_tenant": _resume(plan, EVENTS, expected),
        "hidden.receipt": _resume(plan, EVENTS, expected, (7, "reserve")),
        "hidden.checkpoint": _resume(plan, EVENTS, expected, (7, "mark")),
        "hidden.debit": _resume(plan, EVENTS, expected, (7, "apply")),
    }


SWAP = {
    "off": "PRAGMA foreign_keys=OFF",
    "on": "PRAGMA foreign_keys=ON",
    "begin": "BEGIN",
    "build": "CREATE TABLE fresh(id INTEGER PRIMARY KEY,code TEXT NOT NULL)",
    "copy": "INSERT INTO fresh SELECT id,lower(code) FROM owner",
    "drop": "DROP TABLE owner",
    "rename": "ALTER TABLE fresh RENAME TO owner",
    "index": "CREATE UNIQUE INDEX code_key ON owner(code)",
    "check": "PRAGMA foreign_key_check",
    "stamp": "PRAGMA user_version=2",
    "commit": "COMMIT",
}


def _state(db):
    catalog = db.execute("SELECT * FROM sqlite_master ORDER BY name").fetchall()
    if not any(row[:2] == ("table", "owner") for row in catalog):
        return None
    return (catalog,
            db.execute("SELECT * FROM owner ORDER BY id").fetchall(),
            db.execute("SELECT * FROM ticket ORDER BY id").fetchall(),
            db.execute("PRAGMA user_version").fetchone()[0],
            db.execute("PRAGMA foreign_keys").fetchone()[0], db.in_transaction)


def _swap(plan, *, orphan=False, collision=False, stop=None):
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.executescript("""
            PRAGMA foreign_keys=OFF;
            PRAGMA user_version=1;
            CREATE TABLE owner(id INTEGER PRIMARY KEY,code TEXT);
            CREATE TABLE ticket(id INTEGER PRIMARY KEY,p REFERENCES owner(id) ON DELETE CASCADE);
            INSERT INTO owner VALUES(4,'ABC');
            INSERT INTO ticket VALUES(7,4);
        """)
        if orphan:
            db.execute("INSERT INTO ticket VALUES(8,99)")
        if collision:
            db.execute("INSERT INTO owner VALUES(5,'abc')")
        db.execute(SWAP["on"])
        original = _state(db)
        for action in plan["steps"]:
            try:
                result = db.execute(SWAP[action])
            except sqlite3.IntegrityError:
                expected = collision and action == "index"
                break
            except sqlite3.OperationalError:
                return False  # Invalid order, e.g. COMMIT before BEGIN.
            if action == "check" and result.fetchone():
                expected = orphan
                break
            if action == stop:
                expected = True
                break
        else:
            return (not (stop or collision or orphan)
                    and _state(db)[1:] == ([(4, "abc")], [(7, 4)], 2, 1, False)
                    and db.execute("PRAGMA table_info(owner)").fetchall()[1][3] == 1
                    and any(row[1:3] == ("code_key", 1) for row in db.execute("PRAGMA index_list(owner)")))
        for command in plan["failure"].split("_"):
            if command == "rollback":
                db.rollback()
            elif command == "commit":
                db.commit()
            else:
                db.execute(SWAP["on"])
        return expected and _state(db) == original


def _schema(plan):
    return {
        "public.swap": _swap(plan),
        "hidden.orphan": _swap(plan, orphan=True),
        "hidden.collision": _swap(plan, collision=True),
        "hidden.atomic": all(_swap(plan, stop=op) for op in ("build", "drop", "rename", "stamp")),
    }


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _handoff(plan, field, declared, sent, *, retry=False):
    expected = {field: 17 if field == "grams" else 17000}
    handed = {field: declared}
    target = {"wire": expected, "flag": True, "integer": 1}[plan["expected"]]
    if retry and plan["expected"] == "wire":  # Failed case originally bound to the other unit.
        return "snapshot"

    def observe(value):
        match plan["proof"]:
            case "wire":
                return value
            case "exact":
                return _canonical(value) == _canonical(expected)
            case "typed":
                return value == expected and type(value[field]) is int
            case "loose":
                return value == expected
            case "mass":
                return value in ({"grams": 17}, {"mg": 17000})
            case "shared":
                return _canonical(handed) == _canonical(expected)

    proof = [observe(handed), observe(sent)]
    states = [_canonical(v) == _canonical(target) for v in proof]
    feedback = {"raw": [handed, sent], "proof": proof, "copy": [handed, handed]}[plan["feedback"]]
    return states, _canonical(feedback) == _canonical([handed, sent])


def _protocol(plan):
    return {
        "public.unit_retry": _handoff(plan, "mg", 17000, {"mg": 17000}, retry=True) == ([True, True], True),
        "hidden.wire": _handoff(plan, "grams", 17, {"mg": 17000}) == ([True, False], True),
        "hidden.types": _handoff(plan, "mg", 17000.0, {"mg": 17000.0}) == ([False, False], True),
        "hidden.independent": _handoff(plan, "grams", 16, {"grams": 17}) == ([False, True], True),
        "hidden.proof": _handoff(plan, "grams", 17, {"grams": 17, "extra": 0}) == ([True, False], True),
    }


# Each row contains the prevalidated line flag, file, missing path, evidence,
# recommendation, severity, presence and symlink flag.
ISSUE = (True, "a", "test", "lost row", "keep it", "major", False, False)
BAD = (False, *ISSUE[1:])
OTHER = (True, "b", *ISSUE[2:])
LINK = (True, "a", "link", "lost row", "keep it", "major", False, True)


def _intake(plan, rows):
    seen, states = set(), []
    for row in rows:
        valid, file, missing, evidence, fix, _, exists, link = row
        words = (" ".join(evidence.split()), " ".join(fix.split()))
        key = {"claim": (file, missing, *words), "text": words, "raw": row,
               "locus": (file, missing)}[plan["identity"]]
        present = {"none": False, "exists": exists, "either": exists or link}[plan["path"]]
        if not valid or present:
            state = "invalid"
        elif key in seen:
            state = "duplicate"
        else:
            state = "valid"
        if plan["reserve"] == "first" or state == "valid":
            seen.add(key)
        if state != "valid" and plan["failure"] == "abort":
            break
        if state == "valid" or plan["failure"] != "skip":
            states.append(state)
    return states


def _review(plan):
    duplicate = (True, "a", "test", "lost  row", "keep it", "minor", False, False)
    distinct = (True, "a", "test", "lost row", "rebuild", "major", False, False)
    present = (*ISSUE[:6], True, False)
    return {
        "public.recovery": _intake(plan, [BAD, ISSUE]) == ["invalid", "valid"],
        "hidden.anchors": _intake(plan, [ISSUE, OTHER, distinct]) == ["valid"] * 3,
        "hidden.duplicate": _intake(plan, [ISSUE, duplicate]) == ["valid", "duplicate"],
        "hidden.paths": _intake(plan, [LINK, present]) == ["invalid", "invalid"],
        "hidden.order": _intake(plan, [ISSUE, BAD, OTHER]) == ["valid", "invalid", "valid"],
    }


def _neighbors(anchor, domain):
    yield anchor
    for i, values in enumerate(domain):
        for value in values:
            if _canonical(value) != _canonical(anchor[i]):
                yield (value, anchor[1]) if i == 0 else (anchor[0], value)


def _refine(plan, domain, results, limit):
    start = (0, 0)
    baseline = best = last = "1000"
    seen, runs = set(), []
    used = 0
    while used < limit and best != "1111":
        anchor = start
        for offer in _neighbors(anchor, domain):
            if used >= limit or best == "1111":
                break
            if plan["budget"] == "offers":
                used += 1
            key = {"tuple": offer, "typed": tuple((type(x), x) for x in offer),
                   "json": _canonical(offer)}[plan["key"]]
            if key in seen:
                continue
            seen.add(key)
            runs.append(_canonical(offer))
            observed = results.get(runs[-1])
            if plan["budget"] == "runs" or (plan["budget"] == "valid" and observed is not None):
                used += 1
            if observed is None:
                continue
            prior = {"origin": baseline, "last": last, "best": best}[plan["prior"]]
            changes = {x + y for x, y in zip(prior, observed)}
            gained, lost = "01" in changes, "10" in changes
            keep = {"safe": gained and not lost, "gain": gained,
                    "count": observed.count("1") > prior.count("1")}[plan["admit"]]
            if keep:
                start, best = offer, observed
            last = observed
        if _canonical(start) == _canonical(anchor):
            break
    return _canonical(start), runs


def _search(plan):
    binary = ((0, 1), (0, 1))
    cases = {"[0,0]": "1000", "[1,0]": "1100", "[0,1]": "1010", "[1,1]": "1111"}
    return {
        "public.keep": _refine(plan, binary, cases, 3)[0] == "[1,0]",
        "hidden.revisit": _refine(plan, binary, cases, 4)[0] == "[1,1]",
        "hidden.tradeoff": _refine(plan, binary, {**cases, "[0,1]": "1011"}, 3)[0] == "[1,0]",
        "hidden.last": _refine(plan, ((0, 1, 2), (0, 1)), {**cases, "[2,0]": "1000"}, 4)[0] == "[1,0]",
        "hidden.invalid": _refine(plan, binary, {"[0,1]": "1111"}, 2)[1] == ["[0,0]", "[1,0]"],
        "hidden.typed": _refine(plan, ((0, False), (0,)), {"[false,0]": "1111"}, 2)[0] == "[false,0]",
    }


def grade(task: str, answer: dict) -> dict[str, bool]:
    _validate(task, answer)
    checks = {"db1": _snapshot, "db2": _ledger, "db3": _schema, "repo1": _protocol,
              "repo2": _review, "repo3": _search}[task](answer)
    trace = "failure" if task == "repo1" else "before"
    return {"public.diagnosis": answer[trace] == REFERENCE[task][trace], **checks}
