"""Replay fixed SQLite and component fixtures. Answers select bounded operations only."""
import codecs
import sqlite3
from contextlib import closing

REFERENCE = {
    "db1": dict(before=[4, 25, 3], insert="abort", mark="entry", reject="undo", commit="batch"),
    "db2": dict(before=[1, 0, -25, 2], day="shift", slot="wrap", touch="is", stamp="inside"),
    "db3": dict(before=[1, 2, 3, 6, 4], stage="negate", order="pass", conflict="abort", unit="both"),
    "db4": dict(before=[41, 0, 0], total="separate", empty="side", visible="on", check="after"),
    "repo1": dict(before=[4, 2, 4], evidence=[5, 3], issue="scope", receive="all", settle="ack"),
    "repo2": dict(before=[2, 7, 3, 4], evidence=[8, 8, 3, 4], cursor="last", seek="mix", next="extra"),
    "repo3": dict(before=[11, 15], evidence=[2, 3, 10, 15], crop="intersect", start="local", width="span", end="sum"),
    "repo4": dict(before=[1, 3], evidence=[8, 1, 3, 2], pack="all", decode="stream", frame="carry", finish="drop"),
}

OPTIONS = {
    "db1": dict(insert="abort fail ignore replace", mark="entry latest", reject="undo keep reset",
                commit="batch group"),
    "db2": dict(day="zero shift bias", slot="raw wrap abs diff", touch="ne is empty all",
                stamp="before inside after"),
    "db3": dict(stage="none negate raised shared", order="pass pair", conflict="ignore abort replace",
                unit="both split"),
    "db4": dict(total="cross unique separate union", empty="side result", visible="on both all",
                check="before after none"),
    "repo1": dict(issue="scope retry route local", receive="all prefix suffix rotate", settle="ack sent arrived"),
    "repo2": dict(cursor="last ahead first", seek="stamp pair mix rank", next="extra full any"),
    "repo3": dict(crop="intersect fit clamp", start="local one global", width="span gap upper", end="sum both point"),
    "repo4": dict(pack="join all", decode="stream chunk batch", frame="carry split", finish="drop flush"),
}


def _reservations(plan, groups, *, interrupt=False):
    insert = {
        "abort": "INSERT OR ABORT INTO entry VALUES(?,?)",
        "fail": "INSERT OR FAIL INTO entry VALUES(?,?)",
        "ignore": "INSERT OR IGNORE INTO entry VALUES(?,?)",
        "replace": "INSERT OR REPLACE INTO entry VALUES(?,?)",
    }[plan["insert"]]
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.execute("CREATE TABLE entry(id INTEGER PRIMARY KEY,qty INTEGER CHECK(qty>0))")
        db.execute("INSERT INTO entry VALUES(1,10)")
        db.execute("BEGIN")
        errors = 0
        for group in groups:
            db.execute("SAVEPOINT g")
            try:
                for i, row in enumerate(group):
                    if i and plan["mark"] == "latest":
                        db.execute("RELEASE g")
                        db.execute("SAVEPOINT g")
                    db.execute(insert, row)
            except sqlite3.IntegrityError:
                errors += 1
                if plan["reject"] == "undo":
                    db.execute("ROLLBACK TO g")
                if plan["reject"] == "reset":
                    db.rollback()
                    db.execute("BEGIN")
                    db.execute("SAVEPOINT g")
            db.execute("RELEASE g")
            if plan["commit"] == "group":
                db.commit()
                db.execute("BEGIN")
        if interrupt:
            db.rollback()
        else:
            db.commit()
        return db.execute("SELECT * FROM entry ORDER BY id").fetchall(), errors


GROUPS = [[(2, 3), (1, 80)], [(3, -2), (2, 4)], [(4, 5), (5, 7)], [(2, 6)]]


def _groups(plan):
    return {
        "public.repair.groups": _reservations(plan, GROUPS) == ([(1, 10), (2, 6), (4, 5), (5, 7)], 2),
        "hidden.repair.prefix": _reservations(plan, [[(6, 9)], [(8, 3), (8, 4)], [(8, 1)]])
        == ([(1, 10), (6, 9), (8, 1)], 1),
        "hidden.repair.rollback": _reservations(plan, [[(4, 1)], [(8, 2)]], interrupt=True) == ([(1, 10)], 0),
    }


CLOCK = [(-1, 0, None, None), (-1480, -5, 0, 1), (1390, 70, 1, 20),
         (1440, -1440, 4, None), (0, 0, None, 0)]


def _calendar(plan, rows, *, stop=None, passes=1):
    day = {"zero": "x/1440", "shift": "(x-(x<0)*1439)/1440", "bias": "(x-1439)/1440"}[plan["day"]]
    slot = {"raw": "x%1440", "wrap": "(x%1440+1440)%1440", "abs": "abs(x%1440)",
            "diff": f"x-1440*({day})"}[plan["slot"]]
    predicate = {"ne": "d!=nd OR s!=ns", "is": "d IS NOT nd OR s IS NOT ns",
                 "empty": "d IS NULL OR s IS NULL", "all": "1"}[plan["touch"]]
    sql = f"""WITH src AS (SELECT rowid AS k,u+z AS x FROM clock),
              dest AS (SELECT k,{day} AS nd,{slot} AS ns FROM src)
              UPDATE clock SET d=nd,s=ns FROM dest WHERE clock.rowid=k AND ({predicate})"""
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.executescript("""
            PRAGMA user_version=3;
            CREATE TABLE clock(u,z,d,s);
            CREATE TABLE audit(k);
            CREATE TRIGGER record AFTER UPDATE ON clock BEGIN INSERT INTO audit VALUES(NEW.rowid); END;
        """)
        db.executemany("INSERT INTO clock VALUES(?,?,?,?)", rows)
        actions = ["BEGIN", sql, "COMMIT"]
        actions.insert({"before": 0, "inside": 2, "after": 3}[plan["stamp"]], "PRAGMA user_version=4")
        for _ in range(passes):
            for i, action in enumerate(actions):
                db.execute(action)
                if stop == i:
                    db.rollback()
                    break
        return (db.execute("SELECT d,s FROM clock ORDER BY rowid").fetchall(),
                db.execute("SELECT count(*) FROM audit").fetchone()[0],
                db.execute("PRAGMA user_version").fetchone()[0])


def _days(plan):
    extra = [(0, 0, 0, 0), (-1440, 0, None, 0), (2890, -5, 1, 5), (-20, 10, 0, 10)]
    return {
        "public.repair.calendar": _calendar(plan, CLOCK) == ([(-1, 1439), (-2, 1395), (1, 20), (0, 0), (0, 0)], 4, 4),
        "hidden.repair.reentry": _calendar(plan, extra, passes=2) == ([(0, 0), (-1, 0), (2, 5), (-1, 1430)], 3, 4),
        "hidden.repair.atomic": all(_calendar(plan, extra, stop=i) in (
            ([(0, 0), (None, 0), (1, 5), (0, 10)], 0, 3),
            ([(0, 0), (-1, 0), (2, 5), (-1, 1430)], 3, 4)) for i in range(4)),
    }


SEATS = [(1, 1, 1), (2, 1, 2), (3, 1, 3), (4, 1, 4), (5, 1, 5)]
MAP = {1: 3, 2: 5, 3: 1, 4: 6, 5: 4}


def _exchange(plan, seats, changes, *, interrupt=False):
    stage = {"none": None, "negate": "UPDATE seat SET code=-code WHERE id=?",
             "raised": "UPDATE seat SET code=code+1000 WHERE id=?",
             "shared": "UPDATE seat SET code=0 WHERE id=?"}[plan["stage"]]
    target = {"abort": "UPDATE OR ABORT seat SET code=? WHERE id=?",
              "ignore": "UPDATE OR IGNORE seat SET code=? WHERE id=?",
              "replace": "UPDATE OR REPLACE seat SET code=? WHERE id=?"}[plan["conflict"]]
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.execute("CREATE TABLE seat(id INTEGER PRIMARY KEY, zone, code, UNIQUE(zone,code))")
        db.executemany("INSERT INTO seat VALUES(?,?,?)", seats)
        db.execute("BEGIN")
        ok = False
        try:
            waves = [sorted(changes)] if plan["order"] == "pass" else [[k] for k in sorted(changes)]
            for keys in waves:
                if stage:
                    db.executemany(stage, [(k,) for k in keys])
                if plan["unit"] == "split":
                    db.commit()
                    db.execute("BEGIN")
                if interrupt:
                    raise InterruptedError
                db.executemany(target, [(changes[k], k) for k in keys])
            db.commit()
            ok = True
        except (sqlite3.IntegrityError, InterruptedError):
            db.rollback()
        return ok, db.execute("SELECT * FROM seat ORDER BY id").fetchall()


def _seats(plan):
    cross = [(1, 1, 1), (2, 1, 9), (3, 2, 1)]
    return {
        "public.repair.swap": _exchange(plan, SEATS, MAP) == (True, [(1, 1, 3), (2, 1, 5), (3, 1, 1), (4, 1, 6), (5, 1, 4)]),
        "hidden.repair.zone": _exchange(plan, cross, {1: 9, 2: 1, 3: 9}) == (True, [(1, 1, 9), (2, 1, 1), (3, 2, 9)]),
        "hidden.repair.taken": _exchange(plan, cross, {1: 9, 3: 9}) == (False, cross),
        "hidden.repair.collision": _exchange(plan, cross, {1: 6, 2: 6}) == (False, cross),
        "hidden.repair.interrupt": _exchange(plan, SEATS, MAP, interrupt=True) == (False, SEATS),
    }


BILLS = [(1, 5), (2, 0), (3, 7)]
CHARGES = [(1, 10, 1), (1, 10, 1), (1, 5, 1), (3, 9, 1)]
CREDITS = [(1, 2, 1), (1, 1, 1), (2, 3, 1)]


def _reconcile(plan, bills, charges, credits, *, interrupt=False):
    visible = "" if plan["visible"] == "all" else " WHERE live=1"
    if plan["total"] in ("cross", "unique"):
        quantifier = "DISTINCT " if plan["total"] == "unique" else ""
        totals = f"""SELECT a.id, sum({quantifier}c.v) AS paid, sum({quantifier}r.v) AS returned
                     FROM bill a LEFT JOIN c ON a.id=c.k LEFT JOIN r ON a.id=r.k GROUP BY a.id"""
    elif plan["total"] == "union":
        totals = """SELECT id, sum(CASE WHEN side=1 THEN v END) AS paid,
                           sum(CASE WHEN side=2 THEN v END) AS returned
                    FROM bill LEFT JOIN (SELECT k,v,1 AS side FROM c UNION ALL SELECT k,v,2 FROM r)
                    ON id=k GROUP BY id"""
    else:
        totals = """SELECT id, (SELECT sum(v) FROM c WHERE k=id) AS paid,
                               (SELECT sum(v) FROM r WHERE k=id) AS returned FROM bill"""
    net = ("coalesce(paid,0)-coalesce(returned,0)" if plan["empty"] == "side"
           else "coalesce(paid-returned,0)")
    eligible = "AND paid IS NOT NULL AND returned IS NOT NULL" if plan["visible"] == "both" else ""
    sql = f"""WITH c AS (SELECT * FROM charge{visible}), r AS (SELECT * FROM credit{visible}),
              t AS ({totals}) UPDATE bill SET net={net} FROM t WHERE bill.id=t.id {eligible}"""
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.executescript("""
            CREATE TABLE bill(id INTEGER PRIMARY KEY,net);
            CREATE TABLE charge(k,v,live);
            CREATE TABLE credit(k,v,live);
        """)
        db.executemany("INSERT INTO bill VALUES(?,?)", bills)
        db.executemany("INSERT INTO charge VALUES(?,?,?)", charges)
        db.executemany("INSERT INTO credit VALUES(?,?,?)", credits)
        db.execute("BEGIN")
        ok = False
        for phase in ("before", "after"):
            if plan["check"] == phase and db.execute("SELECT 1 FROM bill WHERE net < -5").fetchone():
                break
            if phase == "before":
                db.execute(sql)
        else:
            ok = not interrupt
        if ok:
            db.commit()
        else:
            db.rollback()
        return ok, [x for x, in db.execute("SELECT net FROM bill ORDER BY id")]


def _bills(plan):
    return {
        "public.repair.net": _reconcile(plan, BILLS, CHARGES, CREDITS) == (True, [22, -3, 9]),
        "hidden.repair.canceled": _reconcile(plan, [(1, -7), (2, 1)], [(1, 8, 0)], [(1, 5, 1)]) == (True, [-5, 0]),
        "hidden.repair.limit": _reconcile(plan, BILLS, CHARGES, [(2, 6, 1)]) == (False, [5, 0, 7]),
        "hidden.repair.interrupt": _reconcile(plan, BILLS, CHARGES, CREDITS, interrupt=True) == (False, [5, 0, 7]),
    }


EVENTS = [(2, 7, 1, 1, "L"), (2, 7, 1, 2, "A"), (2, 7, 2, 1, "A"),
          (3, 7, 1, 1, "A"), (3, 8, 1, 1, "N"), (3, 8, 1, 2, "A")]


def _issue(mode, event):
    return {"scope": event[:3], "retry": event[1:4], "route": event[:2], "local": event[1:3]}[mode]


def _receive(mode, key):
    return {"all": key, "prefix": key[:2], "suffix": key[1:], "rotate": key[1:] + key[:1]}[mode]


def _deliver(plan, events):
    sent, delivered, done = [], set(), set()
    for event in events:
        identity, signal = event[:3], event[-1]
        if identity in done:
            continue
        key = _issue(plan["issue"], event)
        sent.append(key)
        if signal != "N":
            delivered.add(_receive(plan["receive"], key))
        if signal in {"sent": "ALN", "arrived": "AL", "ack": "A"}[plan["settle"]]:
            done.add(identity)
    return len(sent), len(delivered), len(done)


def _delivery(plan):
    return {
        "public.repair.deliver": _deliver(plan, EVENTS) == (6, 4, 4),
        "hidden.repair.publisher": [_issue(plan["issue"], e) for e in EVENTS] == [e[:3] for e in EVENTS],
        "hidden.repair.consumer": len({_receive(plan["receive"], e[:3]) for e in EVENTS}) == 4,
        "hidden.repair.receipt": _deliver(plan, [EVENTS[0], EVENTS[4]]) == (2, 1, 0),
        "hidden.repair.repeat": _deliver(plan, [EVENTS[0], EVENTS[1], EVENTS[1]]) == (2, 1, 1),
    }


PAGE = [(9, 2), (8, 7), (8, 8), (6, 3), (6, 4), (3, 9)]


def _page(plan, data, cursor, size):
    def later(row):
        if cursor is None:
            return True
        t, k = row
        a, b = cursor
        return {"stamp": t < a, "pair": row < cursor, "mix": t < a or t == a and k > b,
                "rank": (-t, k) > (-a, b)}[plan["seek"]]

    found = [r for r in data if later(r)][:size + 1]
    visible = found[:size]
    count = len(found)
    if not {"extra": count > size, "full": count >= size, "any": count > 0}[plan["next"]]:
        return visible, None
    return visible, {"last": visible[-1], "ahead": found[-1], "first": visible[0]}[plan["cursor"]]


def _walk(plan, data, size):
    cursor, ids = None, []
    for _ in range(len(data) + 1):
        visible, cursor = _page(plan, data, cursor, size)
        ids.extend(key for _, key in visible)
        if cursor is None:
            return ids
    return None


def _pages(plan):
    return {
        "public.repair.pages": _walk(plan, PAGE, 2) == [2, 7, 8, 3, 4, 9],
        "hidden.repair.token": _page(plan, PAGE, None, 2) == (PAGE[:2], (8, 7)),
        "hidden.repair.seek": _page(plan, PAGE, (8, 7), 2) == (PAGE[2:4], (6, 3)),
        "hidden.repair.end": _page(plan, PAGE, (6, 3), 2) == (PAGE[4:], None),
        "hidden.repair.short": _page(plan, PAGE, (6, 4), 2) == (PAGE[5:], None),
    }


def _emit(plan, window, interval):
    left, right = window
    a, b = interval
    if plan["crop"] == "fit" and (a < left or b > right):
        return None
    lo, hi = max(a, left), min(b, right)
    if hi < lo or hi == lo and plan["crop"] != "clamp":
        return None
    start = {"local": lo - left, "one": lo - left + 1, "global": lo}[plan["start"]]
    width = {"span": hi - lo, "gap": hi - lo - 1, "upper": hi - left}[plan["width"]]
    return start, width


def _render(mode, left, packet):
    if packet is None:
        return None
    offset, width = packet
    first = left + offset
    return {"sum": (first, first + width), "both": (first - 1, first + width),
            "point": (first, left + width)}[mode]


def _ranges(plan):
    window = (10, 16)

    def joined(interval):
        return _render(plan["end"], 10, _emit(plan, window, interval))

    return {
        "public.repair.joined": joined((11, 15)) == (11, 15),
        "hidden.repair.emit": _emit(plan, window, (11, 15)) == (1, 4),
        "hidden.repair.render": _render(plan["end"], 10, (1, 4)) == (11, 15),
        "hidden.repair.crop": joined((8, 11)) == (10, 11) and joined((15, 21)) == (15, 16),
        "hidden.repair.empty": joined((5, 10)) is None and joined((12, 12)) is None,
    }


def _pack(mode, messages):
    if mode == "join":
        return "\n".join(messages).encode()
    return "".join(text + "\n" for text in messages).encode()


def _stream(plan, chunks):
    """Return one list of emitted messages per chunk, then one for EOF."""
    decoder = codecs.getincrementaldecoder("utf-8")()
    carry, batches = "", []
    for chunk in chunks:
        if plan["decode"] == "batch":
            batches.append([])
            continue
        part = (decoder.decode(chunk) if plan["decode"] == "stream"
                else chunk.decode("utf-8", errors="replace"))
        lines = (carry + part).split("\n")
        carry = lines.pop()
        if plan["frame"] == "split" and carry:
            lines.append(carry)
            carry = ""
        batches.append(lines)
    if plan["decode"] == "batch":
        lines = b"".join(chunks).decode().split("\n")
        carry = lines.pop()
    else:
        lines = []
    if carry and plan["finish"] == "flush":
        lines.append(carry)
    return batches + [lines]


def _messages(plan):
    raw = _pack(plan["pack"], ["A", "éx", "Zz"])
    return {
        "public.repair.records": [s for group in _stream(plan, [raw]) for s in group] == ["A", "éx", "Zz"],
        "hidden.repair.wire": _pack(plan["pack"], ["", "水"]) == b"\n" + "水\n".encode(),
        "hidden.repair.chunks": _stream(plan, [b"a\n\xc3", b"\xa9x", b"\n\n"]) == [["a"], [], ["éx", ""], []],
        "hidden.repair.partial": _stream(plan, [b"ab", b"c\nde"]) == [[], ["abc"], []],
    }


GRADERS = {"db1": _groups, "db2": _days, "db3": _seats, "db4": _bills,
           "repo1": _delivery, "repo2": _pages, "repo3": _ranges, "repo4": _messages}


def grade(task: str, answer: dict) -> dict[str, bool]:
    if (type(task) is not str or task not in REFERENCE or type(answer) is not dict
            or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("expected the specified answer fields")
    for key, value in answer.items():
        if key in OPTIONS[task]:
            if type(value) is not str or value not in OPTIONS[task][key].split():
                raise ValueError("unknown strategy")
        elif type(value) is not list or not all(type(x) is int for x in value):
            raise ValueError("expected integer array")
    checks = {"public.diagnosis": answer["before"] == REFERENCE[task]["before"]}
    if "evidence" in answer:
        checks["hidden.evidence.isolated"] = answer["evidence"] == REFERENCE[task]["evidence"]
    return {**checks, **GRADERS[task](answer)}
