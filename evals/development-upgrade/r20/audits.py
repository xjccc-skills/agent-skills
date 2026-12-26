"""Private acceptance checks. Only fixed, local SQLite statements are executed."""

from contextlib import closing
import math
import sqlite3


# A: ("a/b", "c") collides with ("a", "b/c"). E: a 0-second clip becomes 2 min.
# H/I: open twice, then reject the first request before the second settles.
DEFECTS = {"A": "identity", "E": "length", "H": "alert", "I": "loading"}
LINES = tuple("ABCDEFGHI")
IMPACTS = {*DEFECTS.values(), "order", "title", "playback", "freshness"}

REFERENCE = {
    "review": {"preview": [1, 2], "findings": DEFECTS.copy()},
    "migration": {
        "upgrade": ["copy", "check", "begin", "build", "populate", "stamp", "commit"],
        "restore": ["stage", "inspect", "publish"],
        "filter": "b",
        "scale": "r",
    },
}


def _review(answer):
    if answer.keys() != {"preview", "findings"}:
        raise ValueError("expected preview and findings")
    preview, findings = answer["preview"], answer["findings"]
    if not isinstance(preview, list) or any(
        type(n) is not int and not (type(n) is float and math.isfinite(n)) for n in preview
    ):
        raise ValueError("preview must be an array of numbers")
    if not isinstance(findings, dict) or any(
        line not in LINES or not isinstance(kind, str) or kind not in IMPACTS
        for line, kind in findings.items()
    ):
        raise ValueError("invalid finding label or impact")
    return {
        "public.preview": preview == [1, 2],
        **{f"hidden.hit.{line}": findings.get(line) == kind for line, kind in DEFECTS.items()},
        **{f"hidden.clean.{line}": line not in findings for line in LINES if line not in DEFECTS},
    }


FILTERS = {
    "a": "archived=0 AND ms",
    "b": "archived=0 AND ms IS NOT NULL",
    "c": "ms IS NOT NULL",
    "d": "archived=0",
}
SCALES = {
    "p": "ms / 1000",
    "q": "ms / 1000 - (ms < 0)",
    "r": "ms / 1000 - (ms % 1000 < 0)",
    "s": "(ms - 999 * (ms < 0)) / 1000",
}
UPGRADE = {"stamp", "copy", "build", "quick", "commit", "check", "populate", "begin"}
RESTORE = {"publish", "inspect", "stage", "verify"}
BASIC = [("u", 7, 1200, 0)]
MIXED = [("u", 1, None, 0), ("v", 1, 0, 0), ("u", 2, 0, 0), ("u", 3, 1234, 1)]
TIMES = [("u", i, ms, 0) for i, ms in enumerate((-10**15, -1001, -1000, -1, 999, 1000))]


def _validate(plan):
    if plan.keys() != {"upgrade", "restore", "filter", "scale"}:
        raise ValueError("expected upgrade, restore, filter and scale")
    for key, choices in (("filter", FILTERS), ("scale", SCALES)):
        if not isinstance(plan[key], str) or plan[key] not in choices:
            raise ValueError(f"invalid {key}")
    for key, actions in (("upgrade", UPGRADE), ("restore", RESTORE)):
        steps = plan[key]
        if (not isinstance(steps, list) or len(steps) > len(actions)
                or any(not isinstance(s, str) or s not in actions for s in steps)
                or len(set(steps)) != len(steps)):
            raise ValueError(f"invalid {key} sequence")


def _old_data(db):
    return (db.execute("SELECT * FROM events ORDER BY owner,id").fetchall(),
            db.execute("SELECT * FROM prefs ORDER BY key").fetchall())


def _reads_v1(db, original):
    tables = db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    return (db.execute("PRAGMA user_version").fetchone() == (1,)
            and tables.fetchall() == [("events",), ("prefs",)]
            and _old_data(db) == original)


def _restore(steps, live, backup, original, fault):
    if not _reads_v1(backup, original):
        return False
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as staged:
        copied = False
        for step in steps:
            if step == "verify":
                if not _reads_v1(backup, original):
                    return False
            elif step == "stage":
                backup.backup(staged)
                copied = True
                if fault:
                    staged.execute("DELETE FROM events")
            elif not copied:
                return False
            elif step == "inspect":
                if not _reads_v1(staged, original):
                    return fault and live.execute("PRAGMA user_version").fetchone() == (2,)
            elif step == "publish":
                staged.backup(live)
        return not fault and _reads_v1(live, original) and _reads_v1(backup, original)


def _exercise(plan, rows, fault=None, restore=False):
    # A deferred BEGIN before copy is fine. Never start a backup on a pending write.
    writes = {
        "build": "CREATE TABLE queue(owner TEXT, id INTEGER, sec INTEGER)",
        "populate": ("INSERT INTO queue SELECT owner,id," + SCALES[plan["scale"]]
                     + " FROM events WHERE " + FILTERS[plan["filter"]]),
        "stamp": "PRAGMA user_version=2",
    }
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as live, \
            closing(sqlite3.connect(":memory:", isolation_level=None)) as backup:
        live.executescript("""
            PRAGMA user_version=1;
            CREATE TABLE events(owner TEXT, id INTEGER, ms INTEGER, archived INTEGER,
                                PRIMARY KEY(owner,id));
            CREATE TABLE prefs(key TEXT PRIMARY KEY, value TEXT);
            INSERT INTO prefs VALUES('locale','zh'), ('timezone','UTC');
        """)
        live.executemany("INSERT INTO events VALUES (?,?,?,?)", rows)
        original = _old_data(live)
        changed = copied = False
        try:
            for step in plan["upgrade"]:
                if step == "copy":
                    if changed:
                        return False
                    live.backup(backup)
                    copied = True
                    if fault == "backup":
                        backup.execute("DELETE FROM prefs WHERE key='timezone'")
                elif step in ("quick", "check") and not copied:
                    return False
                elif step == "check":
                    if not _reads_v1(backup, original):
                        live.rollback()
                        return fault == "backup" and not changed and _reads_v1(live, original)
                elif step == "quick":
                    if backup.execute("PRAGMA quick_check").fetchone() != ("ok",):
                        return False
                elif step in ("begin", "commit"):
                    live.execute("BEGIN" if step == "begin" else "COMMIT")
                else:
                    live.execute(writes[step])
                    changed = True
                    if step == fault:
                        live.rollback()
                        return _reads_v1(live, original) and _reads_v1(backup, original)
            if live.in_transaction or live.execute("PRAGMA user_version").fetchone() != (2,):
                return False
            expected = sorted((owner, i, ms // 1000) for owner, i, ms, archived in rows
                              if not archived and ms is not None)
            actual = live.execute("SELECT * FROM queue ORDER BY owner,id").fetchall()
            if expected != actual or _old_data(live) != original:
                return False
            if restore:
                return _restore(plan["restore"], live, backup, original, fault == "stage")
            return fault is None
        except sqlite3.Error:
            return False


def _migration(plan):
    _validate(plan)
    return {
        "public.list": _exercise(plan, BASIC),
        "hidden.selection": _exercise(plan, MIXED),
        "hidden.time": _exercise(plan, TIMES),
        "hidden.backup": _exercise(plan, MIXED, "backup"),
        "hidden.atomic": all(_exercise(plan, MIXED, op) for op in ("build", "populate", "stamp")),
        "hidden.restore": _exercise(plan, BASIC, restore=True),
        "hidden.stage": _exercise(plan, BASIC, "stage", restore=True),
    }


def grade(task: str, answer: dict) -> dict[str, bool]:
    if not isinstance(answer, dict):
        raise ValueError("expected an answer object")
    if task == "review":
        return _review(answer)
    if task == "migration":
        return _migration(answer)
    raise ValueError("unknown task")
