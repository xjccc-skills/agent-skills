"""R21 state repairs. Interpret bounded expressions against fixed, independent traces."""
import ast
from pathlib import Path
import sys

R20 = str(Path(__file__).resolve().parents[1] / "r20")
if R20 not in sys.path:
    sys.path.append(R20)

from repairs import bind, passes


PARAMS = {
    "meter": "units buy sell",
    "balance": "raw change floor cap",
    "cent": "raw",
    "post": "target posted threshold closing",
    "pool": "gross bps fee",
    "cut": "amount size start index",
    "rotate": "size start amount",
    "recover": "part debt protected",
    "valid": "stock expiry now",
    "offer": "price stock rate cash_min",
    "payment": "price discount cash credit locked",
    "rebate": "paid rate limit",
    "added": "start end left right cursor",
    "advance": "start end left right cursor",
    "blocks": "elapsed free step",
    "bill": "count base rate cap",
    "admit": "active incoming closed kind",
    "progress": "old reported kind accepted",
    "status": "previous kind accepted",
    "artifact": "previous result kind accepted",
    "slot": "session sender expected index total",
    "consume": "expected buffered offset ok",
    "retain": "buffered offset ok",
    "notify": "before after step total",
    "route": "tenant key origin row deleted",
    "wins": "match revision rank gone version priority deleted",
    "field": "old accepted deleted patch value",
    "clear": "pending match token final",
}

REFERENCE = {
    "money1": {
        "meter": "(units or 0) * (buy if (units or 0) >= 0 else sell)",
        "balance": "max(floor, raw + change) if cap is None else max(floor, min(cap, raw + change))",
        "cent": "(raw + 499 + (raw // 1000) % 2) // 1000",
        "post": "target - posted if target != posted and (closing or max(target-posted, posted-target) >= threshold) else None",
    },
    "money2": {
        "pool": "max(0, gross - (gross * bps + 9999) // 10000 - max(0, fee or 0))",
        "cut": "0 if not size else amount // size + ((index - start) % size < amount % size)",
        "rotate": "(start + amount) % size if size else 0",
        "recover": "min(max(0, debt), max(0, part - max(0, protected)))",
    },
    "money3": {
        "valid": "0 if expiry is not None and now >= expiry else max(0, stock)",
        "offer": "max(0, min(stock, price * rate // 1000, price - max(0, cash_min)))",
        "payment": "0 if price == discount else None if locked or cash + credit < price - discount else price - discount",
        "rebate": "0 if paid is None else (paid * rate + 500) // 1000 if limit is None else min(limit, (paid * rate + 500) // 1000)",
    },
    "money4": {
        "added": "max(0, min(end, right) - max(start, left, cursor))",
        "advance": "max(cursor, min(right, end)) if max(left, start) < min(right, end) else cursor",
        "blocks": "max(0, (elapsed - free + step - 1) // step)",
        "bill": "0 if not count else base + rate * count if cap is None else min(cap, base + rate * count)",
    },
    "async1": {
        "admit": "incoming > active if kind == 0 else incoming == active and not closed",
        "progress": "old if not accepted else 0 if kind == 0 else 100 if kind == 2 else max(old, min(99, reported)) if kind == 1 and reported is not None else old",
        "status": "previous if not accepted else 0 if kind < 2 else kind",
        "artifact": "result if accepted and kind == 2 else None if accepted and kind == 0 else previous",
    },
    "async2": {
        "slot": "index - expected if sender == session and expected <= index < min(total, expected + 2) else None",
        "consume": "expected + 1 + buffered if offset == 0 and ok else expected",
        "retain": "buffered if not ok or offset is None else offset == 1",
        "notify": "after if after > before and (after == total or after // step > before // step) else None",
    },
    "async3": {
        "route": "tenant == origin and (row == key or (row is None and deleted))",
        "wins": "match and (version > revision or (version == revision and (deleted > gone or (deleted == gone and priority > rank))))",
        "field": "old if not accepted else None if deleted else old if patch and value is None else value",
        "clear": "None if match and final and token == pending else pending",
    },
}


def settlement(f, account, *readings):
    raw, posted, floor, cap, threshold = account
    trace = []
    for units, buy, sell, closing in readings:
        change = f["meter"](units, buy, sell)
        raw = f["balance"](raw, change, floor, cap)
        moved = f["post"](f["cent"](raw), posted, threshold, closing)
        if moved is not None:
            posted += moved
        trace.append((raw, posted, moved))
    return tuple(trace)


def royalties(f, group, *batches):
    size, start, index, debt = group
    trace = []
    for gross, bps, fee, protected in batches:
        amount = f["pool"](gross, bps, fee)
        part = f["cut"](amount, size, start, index)
        start = f["rotate"](size, start, amount)
        withheld = f["recover"](part, debt, protected)
        debt -= withheld
        trace.append((start, debt, part - withheld))
    return tuple(trace)


def checkout(f, wallet, *orders):
    cash, credit, stock, expiry = wallet
    trace = []
    for now, price, rate, cash_min, locked, bonus_rate, limit in orders:
        stock = f["valid"](stock, expiry, now)
        discount = f["offer"](price, stock, rate, cash_min)
        paid = f["payment"](price, discount, cash, credit, locked)
        bonus = f["rebate"](paid, bonus_rate, limit)
        if paid is not None:
            cash -= paid
            stock -= discount
        cash += bonus
        trace.append((cash, stock, paid))
    return tuple(trace)


def parking(f, tariff, *visits):
    left, right, free, step, base, rate, cap = tariff
    cursor, elapsed, charged = left, 0, 0
    trace = []
    for start, end in visits:
        elapsed += f["added"](start, end, left, right, cursor)
        cursor = f["advance"](start, end, left, right, cursor)
        count = f["blocks"](elapsed, free, step)
        due = f["bill"](count, base, rate, cap)
        trace.append((cursor, elapsed, due - charged))
        charged = due
    return tuple(trace)


def exports(f, state, *events):
    active, previous, percent, link = state
    trace = []
    for incoming, kind, reported, result in events:
        accepted = f["admit"](active, incoming, previous != 0, kind)
        if accepted:
            active = incoming
        percent = f["progress"](percent, reported, kind, accepted)
        previous = f["status"](previous, kind, accepted)
        link = f["artifact"](link, result, kind, accepted)
        trace.append((active, previous, percent, link))
    return tuple(trace)


def receive(f, stream, *packets):
    session, total, step, expected, buffered = stream
    trace = []
    for sender, index, ok in packets:
        offset = f["slot"](session, sender, expected, index, total)
        after = f["consume"](expected, buffered, offset, ok)
        buffered = f["retain"](buffered, offset, ok)
        ack = f["notify"](expected, after, step, total)
        expected = after
        trace.append((expected, buffered, ack))
    return tuple(trace)


def catalog(f, entry, *notices):
    tenant, key, revision, rank, gone, value, pending = entry
    trace = []
    for origin, row, version, priority, deleted, patch, data, token, final in notices:
        match = f["route"](tenant, key, origin, row, deleted)
        accepted = f["wins"](match, revision, rank, gone, version, priority, deleted)
        value = f["field"](value, accepted, deleted, patch, data)
        pending = f["clear"](pending, match, token, final)
        if accepted:
            revision, rank, gone = version, priority, deleted
        trace.append((revision, rank, gone, value, pending))
    return tuple(trace)


CALLERS = {
    "money1": settlement, "money2": royalties, "money3": checkout, "money4": parking,
    "async1": exports, "async2": receive, "async3": catalog,
}


def expression(name, source):
    """Use the frozen R20 grammar without altering its table of parameter names."""
    if (type(source) is not str or not 1 <= len(source) <= 500 or not source.isascii()
            or any(c in source for c in "#\r\n")):
        raise ValueError("expected a single Python expression")
    params = PARAMS[name].split()
    try:
        tree = ast.parse(source.strip(" \t"), mode="eval")
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("invalid expression") from exc
    if len(list(ast.walk(tree))) > 120:
        raise ValueError("expression too complex")
    evaluate = bind(tree.body, params)

    def invoke(*args):
        value = evaluate(dict(zip(params, args, strict=True)))
        if type(value) is int and value.bit_length() > 256:
            raise ArithmeticError("out-of-range state")
        return value

    return invoke


def grade(task: str, answer: dict) -> dict[str, bool]:
    if (type(task) is not str or task not in REFERENCE
            or type(answer) is not dict or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("expected exact repair fields")
    functions = {name: expression(name, answer[name]) for name in REFERENCE[task]}
    checks = {**functions, "flow": lambda *args: CALLERS[task](functions, *args)}
    return {f"{scope}.{name}": passes(function, suite[task if name == "flow" else name])
            for scope, suite in (("public", PUBLIC), ("hidden", HIDDEN))
            for name, function in checks.items()}


# Each row ends in an independently specified expected return, including every state transition.
PUBLIC = {
    "meter": [(3, 125, 80, 375), (-2, 125, 80, -160), (None, 11, 8, 0)],
    "balance": [(6, -9, -2, 8, -2), (6, 3, -2, 8, 8)],
    "cent": [(1500, 2), (2500, 2), (-900, -1)],
    "post": [(2, 1, 2, False, None), (1, 4, 3, False, -3)],
    "money1": [
        ((0, 0, -5000, 5000, 2), (1, 1499, 0, False), (1, 1, 0, False),
         ((1499, 0, None), (1500, 2, 2))),
    ],
    "pool": [(101, 100, 4, 95), (3, 0, 4, 0)],
    "cut": [(8, 3, 2, 0, 3), (8, 3, 2, 1, 2)],
    "rotate": [(3, 2, 8, 1), (4, 2, 4, 2)],
    "recover": [(7, 8, 2, 5), (3, 1, 0, 1)],
    "money2": [
        ((3, 2, 0, 2), (8, 0, 0, 1), (4, 0, 0, 0), ((1, 0, 1), (2, 0, 1))),
    ],
    "valid": [(8, 9, 8, 8), (8, 9, 9, 0)],
    "offer": [(11, 10, 500, 1, 5), (10, 10, 900, 3, 7)],
    "payment": [(9, 2, 5, 1, False, None), (9, 3, 5, 1, False, 6)],
    "rebate": [(6, 250, None, 2), (6, 500, 2, 2)],
    "money3": [
        ((5, 1, 4, 10), (1, 12, 1000, 0, False, 500, None),
         (2, 10, 1000, 0, False, 500, None), ((5, 4, None), (2, 0, 6))),
    ],
    "added": [(8, 13, 10, 40, 10, 3), (12, 19, 10, 40, 13, 6)],
    "advance": [(11, 15, 10, 40, 19, 19), (20, 50, 10, 40, 19, 40)],
    "blocks": [(3, 3, 5, 0), (9, 3, 5, 2)],
    "bill": [(0, 2, 4, 10, 0), (3, 2, 4, 10, 10)],
    "money4": [
        ((10, 40, 3, 5, 2, 4, 10), (8, 13), (12, 19), ((13, 3, 0), (19, 9, 10))),
    ],
    "admit": [(2, 1, False, 2, False), (2, 3, True, 0, True)],
    "progress": [(50, 20, 1, True, 50), (50, 110, 1, True, 99)],
    "status": [(0, 2, True, 2), (0, 3, True, 3)],
    "artifact": [(5, None, 0, True, None), (None, 8, 2, True, 8)],
    "async1": [
        ((2, 0, 50, None), (1, 2, None, 3), (2, 2, None, 8),
         ((2, 0, 50, None), (2, 2, 100, 8))),
    ],
    "slot": [(2, 2, 3, 4, 6, 1), (2, 2, 3, 5, 6, None)],
    "consume": [(3, True, 0, True, 5), (3, False, 1, True, 3)],
    "retain": [(False, 1, True, True), (True, 0, True, False)],
    "notify": [(3, 5, 4, 7, 5), (2, 3, 4, 7, None)],
    "async2": [
        ((2, 6, 3, 1, False), (2, 2, True), (2, 1, True),
         ((1, True, None), (3, False, 3))),
    ],
    "route": [(4, 0, 4, 0, False, True), (4, 0, 5, None, True, False)],
    "wins": [(True, 3, 8, False, 3, 1, True, True), (True, 3, 8, False, 2, 9, False, False)],
    "field": [(2, True, False, True, None, 2), (2, True, True, False, 4, None)],
    "clear": [(5, True, 5, True, None), (5, True, 4, True, 5)],
    "async3": [
        ((1, 4, 3, 1, False, 7, 5), (1, 4, 4, 0, False, False, 8, 6, True),
         (1, 4, 3, 9, False, False, 9, 5, True), ((4, 0, False, 8, 5), (4, 0, False, 8, None))),
    ],
}


HIDDEN = {
    "meter": [(0, 15, 9, 0), (-1, 7, 0, 0), (4, 0, 6, 0), (-2, 1, 510, -1020),
              (3, 3002399751580331, 0, 9007199254740993), (None, 50, 70, 0)],
    "balance": [(-20, 4, -8, 12, -8), (20, -5, -9, 10, 10), (-5, 7, -20, 0, 0),
                (-7, -1, -8, None, -8), (15, 2, 4, None, 17), (0, -1, 0, 0, 0), (-1, 1, -1, 2, 0)],
    "cent": [(-3500, -4), (-2500, -2), (-1500, -2), (-501, -1), (-500, 0), (-499, 0),
             (0, 0), (499, 0), (500, 0), (501, 1), (2501, 3), (9007199254740993500, 9007199254740994)],
    "post": [(7, 7, 0, True, None), (0, 0, 0, False, None), (1, 0, 2, True, 1), (0, 1, 2, False, None),
             (-4, -2, 2, False, -2), (3, -1, 4, False, 4), (-9, 0, 12, True, -9)],
    "money1": [
        ((-1499, -1, -2500, 0, 2), (-1, 0, 1, False), (-1, 0, 2000, False),
         (1, 5000, 0, False), (None, 8, 3, True), (0, 1, 1, True),
         ((-1500, -1, None), (-2500, -1, None), (0, -1, None), (0, 0, 1), (0, 0, None))),
        ((500, 0, -2000, None, 0), (0, 0, 9, False), (-2, 9, 1000, False),
         (4, 1000, 1, False), ((500, 0, None), (-1500, -2, -2), (2500, 2, 4))),
        ((9007199254740992500, 9007199254740992, 0, None, 3), (1, 1000, 0, True),
         ((9007199254740993500, 9007199254740994, 2),)),
    ],
    "pool": [(42, 10000, -1, 0), (100, 100, None, 99), (100, 0, -5, 100), (0, 500, 9, 0),
             (5, 1, 1, 3), (9, 5000, 8, 0), (9007199254740993, 1, None, 9006298534815518)],
    "cut": [(0, 0, -1, 0, 0), (4, 0, 2, 0, 0), (1, 4, -1, 3, 1), (1, 4, 3, 0, 0),
            (8, 4, 5, 1, 2), (11, 4, 3, 1, 3), (9, 1, -1, 0, 9),
            (9007199254740993, 2, 1, 1, 4503599627370497)],
    "rotate": [(0, -1, 9, 0), (1, 6, 3, 0), (3, -1, 0, 2), (5, 15, 3, 3), (4, -1, 11, 2)],
    "recover": [(2, 3, 6, 0), (0, 1, -3, 0), (7, 1, 5, 1), (7, 8, -1, 7),
                (4, -3, 1, 0), (6, 0, 0, 0), (4, 3, 1, 3)],
    "money2": [
        ((4, -1, 0, 5), (12, 1, None, 1), (2, 0, -1, 0), (4, 0, 0, 9),
         (13, 0, 0, 0), ((2, 3, 1), (0, 3, 0), (0, 3, 1), (1, 0, 1))),
        ((0, 8, 0, 3), (10, 10, 1, -2), (11, 0, None, 0), ((0, 3, 0), (0, 3, 0))),
        ((2, 1, 1, -3), (1, 10000, 5, 0), (9007199254740993, 0, None, 0),
         ((1, -3, 0), (0, -3, 4503599627370497))),
    ],
    "valid": [(-4, None, 3, 0), (3, None, 8, 3), (3, 0, 0, 0), (8, 5, 7, 0),
              (0, 12, 9, 0), (6, 11, 10, 6)],
    "offer": [(10, 9, 1000, 20, 0), (11, 2, 900, 0, 2), (3, 4, 1000, -1, 3),
              (3, 8, 0, -2, 0), (9007199254740993, 9007199254740993, 500, 0, 4503599627370496)],
    "payment": [(0, 0, -3, 3, True, 0), (3, 3, 0, 0, True, 0), (3, 0, 9, 1, True, None),
                (4, 2, -2, 4, False, 2), (5, 2, -2, 4, False, None), (6, 0, 6, 0, False, 6)],
    "rebate": [(None, 900, None, 0), (0, 1000, 0, 0), (1, 499, None, 0), (1, 500, None, 1),
               (7, 500, 0, 0), (9, 700, 8, 6), (9007199254740993, 500, None, 4503599627370497)],
    "money3": [
        ((0, 0, 3, 0), (0, 2, 1000, 0, True, 0, None), ((0, 0, None),)),
        ((-3, 3, 8, None), (0, 4, 1000, 0, True, 500, None), (1, 4, 500, 0, False, 500, 1),
         (2, 4, 1000, -1, False, 0, None), ((-3, 4, 0), (-3, 4, None), (-3, 0, 0))),
        ((10, 0, 11, 3), (2, 9, 1000, 4, False, 250, 2), (3, 8, 1000, 0, False, 500, 6),
         (4, 7, 500, 0, False, 500, 0), (5, 0, 0, 8, True, 0, None),
         ((7, 6, 4), (7, 0, None), (0, 0, 7), (0, 0, 0))),
        ((5, 0, 9, 11), (4, 9, 500, 0, True, 1000, None), (5, 9, 500, 0, False, 500, None),
         ((5, 9, None), (3, 5, 5))),
    ],
    "added": [(1, 5, 2, 9, 7, 0), (4, 2, 0, 6, 0, 0), (12, 23, 0, 10, 0, 0),
              (4, 9, 0, 8, 1, 4), (-4, 11, 0, 10, 5, 5), (0, 12, 1, 1, 1, 0)],
    "advance": [(7, 7, 1, 9, 2, 2), (8, 6, 1, 9, 2, 2), (12, 20, 1, 9, 3, 3),
                (-5, 0, 0, 8, 0, 0), (-1, 3, 1, 10, 1, 3), (1, 10, 1, 10, 10, 10)],
    "blocks": [(0, 11, 2, 0), (6, 3, 3, 1), (7, 3, 3, 2), (1, 0, 5, 1),
               (9007199254740993, 0, 2, 4503599627370497)],
    "bill": [(0, 5, 2, None, 0), (3, 1, 4, None, 13), (2, 5, 1, 0, 0),
             (1, 9, 0, 4, 4), (1, 0, 3, 3, 3), (2, 3, 4, 21, 11)],
    "money4": [
        ((1, 24, 3, 4, 5, 3, None), (-1, 4), (1, 2), (3, 8), (9, 9), (10, 9),
         (12, 14), (14, 30), (35, 42),
         ((4, 3, 0), (4, 3, 0), (8, 7, 8), (8, 7, 0), (8, 7, 0), (14, 9, 3), (24, 19, 6), (24, 19, 0))),
        ((0, 30, 0, 3, 4, 2, 7), (1, 2), (1, 9), (5, 20), ((2, 1, 6), (9, 8, 1), (20, 19, 0))),
        ((5, 9, 0, 1, 1, 1, 0), (3, 10), ((9, 4, 0),)),
    ],
    "admit": [(0, 0, False, 1, True), (2, 2, False, 0, False), (2, 7, False, 2, False),
              (2, 2, True, 2, False), (3, 2, True, 0, False), (4, 5, False, 0, True), (2, 2, False, 4, True)],
    "progress": [(33, 4, 0, False, 33), (100, None, 0, True, 0), (12, None, 1, True, 12),
                 (34, 50, 1, True, 50), (4, -9, 1, True, 4), (6, 55, 2, True, 100),
                 (40, 99, 3, True, 40), (5, 99, 4, True, 5), (42, 77, 2, False, 42)],
    "status": [(3, 0, True, 0), (0, 1, True, 0), (0, 4, True, 4), (4, 2, False, 4), (2, 0, False, 2)],
    "artifact": [(None, 0, 2, True, 0), (7, 8, 2, False, 7), (0, None, 0, False, 0),
                 (None, 6, 1, True, None), (None, 6, 3, True, None), (None, 6, 4, True, None)],
    "async1": [
        ((0, 2, 100, 0), (0, 0, 0, None), (1, 2, None, 4), (3, 0, 2, 4), (3, 1, 122, 4),
         (3, 0, None, None), (3, 4, 100, 8), (3, 2, None, 9),
         ((0, 2, 100, 0), (0, 2, 100, 0), (3, 0, 0, None), (3, 0, 99, None),
          (3, 0, 99, None), (3, 4, 99, None), (3, 4, 99, None))),
        ((1, 0, 55, None), (1, 1, 7, None), (2, 0, None, None), (1, 3, None, 1),
         (2, 1, None, None), (2, 1, 77, None), (2, 3, None, 2), (4, 0, None, None), (4, 2, None, 0),
         ((1, 0, 55, None), (2, 0, 0, None), (2, 0, 0, None), (2, 0, 0, None),
          (2, 0, 77, None), (2, 3, 77, None), (4, 0, 0, None), (4, 2, 100, 0))),
    ],
    "slot": [(0, 0, 0, 0, 1, 0), (7, 6, 4, 4, 6, None), (7, 7, 4, 3, 9, None),
             (3, 3, 2, 3, 3, None), (1, 1, 2, 2, 2, None), (0, 0, 0, -1, 0, None)],
    "consume": [(0, True, 0, True, 2), (0, False, 0, True, 1), (3, True, None, True, 3), (2, True, 0, False, 2),
                (2, False, 0, False, 2), (2, True, 1, True, 2)],
    "retain": [(True, 0, False, True), (False, 1, False, False), (True, None, True, True),
               (True, 1, True, True), (False, 0, True, False), (False, None, True, False)],
    "notify": [(0, 0, 1, 0, None), (5, 5, 1, 5, None), (3, 4, 7, 4, 4),
               (1, 3, 1, 9, 3), (4, 5, 4, 9, None), (0, 1, 1, 2, 1)],
    "async2": [
        ((0, 5, 2, 1, False), (0, 2, True), (0, 2, True), (1, 1, True), (0, 1, False),
         (0, 1, True), (0, 2, True), (0, 3, True), (0, 5, True), (0, 4, True), (0, 5, True),
         ((1, True, None), (1, True, None), (1, True, None), (1, True, None), (3, False, 3),
          (3, False, None), (4, False, 4), (4, False, None), (5, False, 5), (5, False, None))),
        ((2, 3, 5, 0, False), (2, 1, False), (2, 0, True), (2, 2, True), (2, 1, True),
         ((0, False, None), (1, False, None), (1, True, None), (3, False, 3))),
        ((0, 0, 1, 0, False), (0, 0, True), ((0, False, None),)),
    ],
    "route": [(1, 0, 1, None, False, False), (1, 8, 1, None, True, True), (1, 8, 1, 0, True, False),
              (1, 0, 2, 0, False, False), (0, 0, 0, 0, True, True)],
    "wins": [(False, 0, 0, False, 4, 4, True, False), (True, 2, 9, True, 3, 0, False, True),
             (True, 2, 1, True, 2, 9, False, False), (True, 2, 0, False, 2, 0, False, False),
             (True, 2, 4, True, 2, 5, True, True), (True, 2, 3, False, 2, 4, False, True),
             (True, 2, 9, False, 2, 0, True, True), (True, 3, 9, True, 2, 0, False, False)],
    "field": [(7, False, True, False, 9, 7), (7, True, False, True, 0, 0),
              (7, True, False, False, None, None), (7, True, True, True, None, None), (0, True, False, True, None, 0)],
    "clear": [(0, True, 0, True, None), (0, True, 0, False, 0), (1, False, 1, True, 1),
              (3, True, None, True, 3), (None, True, 0, True, None)],
    "async3": [
        ((7, 0, 2, 8, False, 9, 0), (8, 0, 9, 1, True, False, 2, 0, True),
         (7, None, 2, 0, True, True, 8, 0, False), (7, 0, 2, 9, False, False, 7, 0, True),
         (7, 0, 3, 0, False, True, 0, None, True),
         ((2, 8, False, 9, 0), (2, 0, True, None, 0), (2, 0, True, None, None), (3, 0, False, 0, None))),
        ((1, 2, 3, 4, False, 0, 8), (1, None, 4, 8, False, True, 9, 8, True),
         (1, 2, 3, 4, False, False, 7, 6, True), (1, 2, 3, 5, False, True, None, 6, True),
         (1, 2, 4, 0, False, False, None, 8, False), (1, 2, 4, 0, False, True, 9, 8, True),
         ((3, 4, False, 0, 8), (3, 4, False, 0, 8), (3, 5, False, 0, 8),
          (4, 0, False, None, 8), (4, 0, False, None, None))),
    ],
}
