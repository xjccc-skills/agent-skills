"""Library rules evaluated on an empty in-memory SQLite database."""
import json
from pathlib import Path
import sqlite3

HERE = Path(__file__).resolve().parent
OUTPUTS = {"hours": ("available",), "member": ("credits", "priority"),
           "restore": ("desk",), "send": ("seconds",), "read": ("minutes",)}
HALLS = ("east", "west", "north", "south")


def authorize(action, arg1, arg2, database, trigger):
    ok = action == sqlite3.SQLITE_SELECT or (
        action == sqlite3.SQLITE_FUNCTION and arg2 in ("coalesce", "ifnull", "abs"))
    return sqlite3.SQLITE_OK if ok else sqlite3.SQLITE_DENY


def unique(pairs):
    if len(pairs) != len(dict(pairs)):
        raise ValueError("duplicate key")
    return dict(pairs)


def query(name, params):
    if name not in OUTPUTS:
        raise ValueError("unknown query")
    source = (HERE / "rules" / (name + ".sql")).read_text()
    if source.lower().split(maxsplit=1)[:1] != ["select"]:
        raise ValueError("expected SELECT")
    db = sqlite3.connect(":memory:")
    try:
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 2048)
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8192)
        db.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 32)
        db.set_authorizer(authorize)
        db.set_progress_handler(lambda: 1, 5000)
        cursor = db.execute(source, params)
        if tuple(d[0] for d in cursor.description) != OUTPUTS[name]:
            raise ValueError("expected columns " + ",".join(OUTPUTS[name]))
        rows = cursor.fetchmany(2)
        if len(rows) != 1 or any(v is not None and type(v) is not int for v in rows[0]):
            raise ValueError("expected one row of integer or null values")
        return dict(zip(OUTPUTS[name], rows[0]))
    finally:
        db.close()


def dispatch(target, params):
    if target == "flow":
        return query("read", query("send", params))
    if target == "audit":
        data = json.loads((HERE / "rules/audit.json").read_text(), object_pairs_hook=unique)
        if (type(data) is not dict or set(data) != set(HALLS)
                or any(v not in ("ok", "unknown", "bad") for v in data.values())):
            raise ValueError("invalid hall decisions")
        return data[params["hall"]]
    return query(target, params)
