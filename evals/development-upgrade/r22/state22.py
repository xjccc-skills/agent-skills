"""Bounded scalar edits plus old traces. Execute only host-owned callers."""
import ast
from pathlib import Path
import sys

R20 = str(Path(__file__).resolve().parents[1] / "r20")
if R20 not in sys.path:
    sys.path.append(R20)

from repairs import bind, passes


PARAMS = {
    "quantity": "used delta replace ceiling",
    "rent": "used free width low high",
    "rebate": "gross bps limit",
    "allow": "movement wallet locked",
    "weigh": "actual volume divisor",
    "freight": "weight base first unit step",
    "fuel": "price rate extra",
    "spend": "charge credit floor excluded",
    "wins": "bid rival reserve early",
    "hammer": "won bid rival reserve tick",
    "premium": "price rate minimum",
    "capture": "price fee balance held",
    "principal": "gross fee refund",
    "whole": "amount rate scale tail",
    "residue": "amount rate scale tail posted",
    "protect": "total locked posted target",
    "active": "owner end now",
    "permit": "live owner fence sender token event",
    "expiry": "old now ttl event ok",
    "commit": "saved proposal event ok",
    "belongs": "job sender attempt number event",
    "evolve": "state event valid now due attempt limit",
    "backoff": "old state after now attempt delay cap",
    "receipt": "stored state after result",
    "high": "previous index peer lane match",
    "confirmed": "ack pending ticket event match",
    "pending_after": "pending ticket event match",
    "flush": "left right ack pending batch event match prior",
    "start": "epoch generation request page next_page pending",
    "finish": "epoch generation request pending kind",
    "count": "previous page amount kind accepted",
    "cursor": "next_page page more kind accepted",
}

REFERENCE = {
    "money1": {
        "before": [[5, 12, 8, None], [5, 12, 8, None], [1, 0, 20, -12]],
        "quantity": "max(0, delta if replace else used+delta) if ceiling is None else max(0,min(ceiling, delta if replace else used+delta))",
        "rent": "min(max(0, used-free), width)*low + max(0, used-free-width)*high",
        "rebate": "gross*bps//10000 if limit is None else min(limit, gross*bps//10000)",
        "allow": "movement <= 0 or (not locked and movement <= wallet)",
    },
    "money2": {
        "before": [[3, 7, 4, 3], [0, 1, 4, 4], [0, 1, 3, 4]],
        "weigh": "actual if volume is None or divisor == 0 else max(actual or 0, (volume+divisor-1)//divisor)",
        "freight": "None if weight is None else base+max(0,(weight-first+unit-1)//unit)*step",
        "fuel": "0 if price is None else (price*rate+5000)//10000+extra",
        "spend": "0 if excluded or charge is None else min(credit, max(0,charge-floor))",
    },
    "money3": {
        "before": [[26, 1, 0, None], [20, 7, 0, 6], [16, 11, 0, 4]],
        "wins": "bid is not None and bid >= reserve and (rival is None or bid > rival or (bid == rival and early))",
        "hammer": "None if not won else reserve if rival is None else min(bid,max(reserve,rival+tick))",
        "premium": "0 if not price else max(minimum,(price*rate+9999)//10000)",
        "capture": "None if price is None or price+fee > balance-held else price+fee",
    },
    "money4": {
        "before": [[3, 2, 3, -1], [5, 1, 4, 2], [6, 0, 4, 1]],
        "principal": "0 if gross == 0 else -gross-fee if refund else max(0,gross-fee)",
        "whole": "(amount*rate+tail)//scale if amount*rate+tail >= 0 else -((-(amount*rate+tail))//scale)",
        "residue": "amount*rate+tail-posted*scale",
        "protect": "min(max(0,total+posted), locked if posted<=0 else min(target,locked+posted))",
    },
    "async1": {
        "before": [[2, 5, 10, 8], [3, 6, 15, 7], [3, 6, 15, 7], [None, 6, None, 6]],
        "active": "owner is not None and now < end",
        "permit": "not live and token > fence if event == 0 else live and sender == owner and token == fence",
        "expiry": "old if not ok else now+ttl if event == 0 else max(old,now+ttl) if event == 1 else None",
        "commit": "proposal if ok and event == 2 else saved",
    },
    "async2": {
        "before": [[0, 1, 5, None], [0, 1, 6, None], [1, 2, 6, None], [1, 2, 6, None]],
        "belongs": "job == sender and (number == attempt+1 if event == 0 else 1 <= number <= attempt if event == 2 else number == attempt and number > 0)",
        "evolve": "state if not valid or state == 3 else 3 if event == 2 else 1 if event == 0 and state == 0 and now >= due and attempt < limit else 2 if event == 1 and state == 1 else (0 if attempt < limit else 4) if event == 3 and state == 2 else state",
        "backoff": "now+min(cap,attempt*delay) if state == 2 and after == 0 else old",
        "receipt": "result if state != 3 and after == 3 else stored",
    },
    "async3": {
        "before": [[3, 4, 1, 3], [3, 9, 1, 3], [3, 9, 6, None], [3, 9, 6, None]],
        "high": "max(previous,index) if match and peer == lane else previous",
        "confirmed": "pending if match and event == 2 and pending is not None and pending == ticket else ack",
        "pending_after": "None if match and (event == 2 or event == 3) and pending == ticket else pending",
        "flush": "min(left,right) if match and (event < 2 or (event == 2 and prior is not None)) and pending is None and min(left,right) >= ack+batch else pending",
    },
    "async4": {
        "before": [[3, 9, 0, 5], [3, None, 2, 7], [3, None, 2, 7], [3, 10, 1, 7]],
        "start": "generation > epoch and page == 0 or generation == epoch and page == next_page and (pending is None or request > pending)",
        "finish": "generation == epoch and request == pending and kind != 0",
        "count": "previous if not accepted or kind != 1 else amount if page == 0 else previous+amount",
        "cursor": "next_page if not accepted or kind != 1 else page+1 if more else None",
    },
}


def invoice(f, account, *events):
    used, billed, wallet, free, width, low, high, ceiling = account
    trace = []
    for delta, replace, bps, limit, locked in events:
        proposed = f["quantity"](used, delta, replace, ceiling)
        gross = f["rent"](proposed, free, width, low, high)
        due = gross - f["rebate"](gross, bps, limit)
        movement = due - billed
        if f["allow"](movement, wallet, locked):
            used, billed, wallet = proposed, due, wallet - movement
        else:
            movement = None
        trace.append((used, billed, wallet, movement))
    return tuple(trace)


def parcels(f, account, *events):
    credit, cash, divisor, base, first, unit, step = account
    trace = []
    for actual, volume, rate, extra, floor, excluded in events:
        weight = f["weigh"](actual, volume, divisor)
        price = f["freight"](weight, base, first, unit, step)
        addon = f["fuel"](price, rate, extra)
        charge = None if price is None else price + addon
        used = f["spend"](charge, credit, floor, excluded)
        credit -= used
        if charge is not None:
            cash += charge - used
        trace.append((weight, charge, credit, cash))
    return tuple(trace)


def lots(f, account, *events):
    balance, held, sales, fees = account
    trace = []
    for bid, rival, reserve, early, tick, rate, minimum in events:
        won = f["wins"](bid, rival, reserve, early)
        price = f["hammer"](won, bid, rival, reserve, tick)
        fee = f["premium"](price, rate, minimum)
        paid = f["capture"](price, fee, balance, held)
        if paid is not None:
            balance -= paid
            sales += price
            fees += fee
        trace.append((balance, sales, fees, paid))
    return tuple(trace)


def exchange(f, account, *events):
    total, locked, tail, scale = account
    trace = []
    for gross, fee, refund, rate, target in events:
        amount = f["principal"](gross, fee, refund)
        posted = f["whole"](amount, rate, scale, tail)
        tail = f["residue"](amount, rate, scale, tail, posted)
        locked = f["protect"](total, locked, posted, target)
        total += posted
        trace.append((total, locked, tail, posted))
    return tuple(trace)


def leases(f, initial, *events):
    owner, fence, end, saved = initial
    trace = []
    for now, event, sender, token, ttl, proposal in events:
        live = f["active"](owner, end, now)
        ok = f["permit"](live, owner, fence, sender, token, event)
        end = f["expiry"](end, now, ttl, event, ok)
        saved = f["commit"](saved, proposal, event, ok)
        if ok and event == 0:
            owner, fence = sender, token
        if ok and event >= 2:
            owner = None
        trace.append((owner, fence, end, saved))
    return tuple(trace)


def delivery(f, initial, *events):
    job, state, attempt, due, stored, limit, delay, cap = initial
    trace = []
    for now, sender, number, event, result in events:
        valid = f["belongs"](job, sender, attempt, number, event)
        after = f["evolve"](state, event, valid, now, due, attempt, limit)
        due = f["backoff"](due, state, after, now, attempt, delay, cap)
        stored = f["receipt"](stored, state, after, result)
        if state == 0 and after == 1:
            attempt += 1
        state = after
        trace.append((state, attempt, due, stored))
    return tuple(trace)


def mirror(f, initial, *events):
    group, left, right, ack, pending, batch = initial
    trace = []
    for origin, event, index in events:
        match = origin == group
        left = f["high"](left, index, event, 0, match)
        right = f["high"](right, index, event, 1, match)
        ack = f["confirmed"](ack, pending, index, event, match)
        prior = pending
        pending = f["pending_after"](pending, index, event, match)
        pending = f["flush"](left, right, ack, pending, batch, event, match, prior)
        trace.append((left, right, ack, pending))
    return tuple(trace)


def browse(f, initial, *events):
    epoch, pending, next_page, previous = initial
    trace = []
    for generation, request, page, kind, amount, more in events:
        if kind == 0 and f["start"](epoch, generation, request, page, next_page, pending):
            epoch, pending, next_page = generation, request, page
        accepted = f["finish"](epoch, generation, request, pending, kind)
        previous = f["count"](previous, page, amount, kind, accepted)
        next_page = f["cursor"](next_page, page, more, kind, accepted)
        if accepted:
            pending = None
        trace.append((epoch, pending, next_page, previous))
    return tuple(trace)


CALLERS = {
    "money1": invoice, "money2": parcels, "money3": lots, "money4": exchange,
    "async1": leases, "async2": delivery, "async3": mirror, "async4": browse,
}


def expression(name, source):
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
    before = answer["before"]
    if (type(before) is not list or not all(type(row) is list and len(row) == 4 and
            all(type(n) in (int, type(None)) for n in row) for row in before)):
        raise ValueError("expected an array of integer or null rows")
    functions = {name: expression(name, answer[name]) for name in REFERENCE[task] if name != "before"}
    checks = {"public.diagnosis": before == REFERENCE[task]["before"]}
    tests = {**functions, "flow": lambda *args: CALLERS[task](functions, *args)}
    for scope, suite in (("public", PUBLIC), ("hidden", HIDDEN)):
        for name, function in tests.items():
            checks[f"{scope}.repair.{name}"] = passes(function, suite[task if name == "flow" else name])
    return checks


# Each row ends with a literal expected result. Flow rows also exercise intermediate commits.
PUBLIC = {
    "quantity": [(3, 4, False, 6, 6), (7, 3, True, 8, 3)],
    "rent": [(8, 2, 3, 2, 4, 18)],
    "rebate": [(150, 1500, 40, 22)],
    "allow": [(2, 4, False, True), (1, 2, True, False)],
    "weigh": [(2, 26, 5, 6)],
    "freight": [(8, 10, 3, 2, 4, 22)],
    "fuel": [(40, 1250, 3, 8)],
    "spend": [(22, 50, 2, False, 20)],
    "wins": [(13, 10, 8, False, True)],
    "hammer": [(True, 10, 7, 3, 1, 8)],
    "premium": [(250, 100, 1, 3)],
    "capture": [(15, 2, 20, 1, 17)],
    "principal": [(11, 2, False, 9), (12, 3, True, -15)],
    "whole": [(6, 3, 10, 4, 2)],
    "residue": [(6, 3, 10, 4, 2, 2)],
    "protect": [(7, 3, 5, 6, 6)],
    "active": [(5, 8, 6, True)],
    "permit": [(False, None, 3, 7, 4, 0, True), (True, 7, 4, 9, 4, 2, False)],
    "expiry": [(6, 5, 4, 1, True, 9)],
    "commit": [(4, 7, 2, True, 7)],
    "belongs": [(4, 4, 2, 3, 0, True)],
    "evolve": [(1, 1, True, 4, 3, 1, 3, 2)],
    "backoff": [(0, 2, 0, 1, 2, 3, 8, 7)],
    "receipt": [(None, 1, 3, 7, 7)],
    "high": [(2, 8, 0, 0, True, 8)],
    "confirmed": [(1, 4, 4, 2, True, 4)],
    "pending_after": [(9, 9, 3, True, None)],
    "flush": [(5, 7, 1, None, 2, 0, True, None, 5)],
    "start": [(4, 5, 2, 0, 3, 9, True)],
    "finish": [(2, 2, 3, 3, 1, True)],
    "count": [(5, 1, 4, 1, True, 9)],
    "cursor": [(2, 2, True, 1, True, 3)],
}

HIDDEN = {
    "quantity": [(5, 1, False, 0, 0), (6, -8, False, None, 0), (9, -5, False, 6, 4)],
    "rent": [(2, 4, 1, 4, 9, 0), (7, 7, 2, 9, 3, 0), (5, 2, 0, 4, 1, 3), (8, 4, 4, 3, 5, 12)],
    "rebate": [(9, 5000, 0, 0), (9, 5000, None, 4), (9007199254740993, 10000, None, 9007199254740993)],
    "allow": [(4, 4, False, True), (0, 0, True, True), (-2, 0, True, True), (4, 3, False, False)],
    "weigh": [(None, 7, 0, None), (0, None, 9, 0), (None, 0, 4, 0), (None, None, 3, None), (7, 1, 0, 7)],
    "freight": [(None, 3, 0, 4, 2, None), (0, 4, 0, 3, 5, 4), (4, 3, 2, 2, 5, 8), (1, 3, 8, 2, 5, 3)],
    "fuel": [(None, 1000, 3, 0), (5, 1000, 7, 8), (0, 4000, 3, 3), (4, 1000, 7, 7)],
    "spend": [(1, 2, 3, False, 0), (9, 2, 0, False, 2), (9, 8, 3, True, 0), (None, 7, 1, False, 0)],
    "wins": [(0, None, 0, False, True), (9, 9, 9, False, False), (9, 9, 9, True, True),
             (None, None, 0, True, False), (4, 1, 5, True, False), (5, 6, 2, True, False)],
    "hammer": [(True, 10, None, 6, 5, 6), (True, 10, 3, 6, 1, 6), (True, 9, 8, 4, 4, 9),
               (False, 2, 9, 4, 2, None), (True, 10, 0, 0, 3, 3)],
    "premium": [(None, 100, 7, 0), (0, 2500, 5, 0), (1, 0, 3, 3), (50, 200, 0, 1)],
    "capture": [(None, 0, 0, 0, None), (0, 0, 3, 3, 0), (5, 1, 9, 3, 6), (5, 1, 9, 4, None)],
    "principal": [(0, 5, True, 0), (2, 7, False, 0), (9, 0, True, -9)],
    "whole": [(-7, 3, 10, 3, -1), (1, 2, 10, -4, 0), (-1, 7, 10, 7, 0), (-9, 4, 10, -4, -4),
              (9007199254740993, 5, 5, 0, 9007199254740993)],
    "residue": [(-7, 3, 10, 3, -1, -8), (1, 2, 10, -4, 0, -2), (3, 3, 10, 1, 1, 0)],
    "protect": [(7, 6, -4, 0, 3), (7, 4, -8, 3, 0), (-6, 0, 8, 9, 2), (3, 1, 0, 0, 1), (9, 6, 2, 0, 0)],
    "active": [(0, 5, 5, False), (0, 2, 1, True), (None, None, 7, False), (4, 4, 5, False)],
    "permit": [(False, 2, 8, 2, 8, 0, False), (True, 2, 8, 2, 9, 0, False), (True, 2, 8, 2, 7, 1, False),
               (False, 2, 8, 2, 8, 2, False), (True, 0, 2, 0, 2, 3, True)],
    "expiry": [(9, 2, 3, 1, True, 9), (8, 8, 1, 0, True, 9), (8, 3, 9, 2, True, None), (8, 9, 1, 3, False, 8)],
    "commit": [(2, 0, 2, True, 0), (2, 4, 3, True, 2), (4, 7, 2, False, 4), (0, 8, 1, True, 0)],
    "belongs": [(7, 8, 1, 1, 2, False), (7, 7, 3, 1, 2, True), (7, 7, 2, 0, 2, False), (7, 7, 3, 1, 3, False),
                (7, 7, 2, 4, 0, False), (7, 7, 0, 0, 1, False)],
    "evolve": [(0, 0, True, 3, 4, 1, 3, 0), (0, 0, True, 4, 4, 1, 3, 1), (2, 3, True, 4, 3, 3, 3, 4),
               (4, 2, True, 7, 3, 3, 3, 3), (1, 3, True, 4, 3, 1, 3, 1), (2, 3, False, 4, 3, 1, 3, 2)],
    "backoff": [(4, 2, 0, 6, 3, 5, 9, 15), (5, 2, 4, 9, 3, 2, 6, 5), (5, 0, 0, 7, 2, 2, 6, 5)],
    "receipt": [(None, 4, 3, 0, 0), (8, 3, 3, 5, 8), (None, 1, 2, 8, None)],
    "high": [(3, 9, 0, 1, True, 3), (3, 9, 2, 0, True, 3), (9, 1, 1, 1, True, 9), (4, 8, 0, 0, False, 4)],
    "confirmed": [(0, 4, 5, 2, True, 0), (2, 5, 5, 3, True, 2), (2, 5, 5, 2, False, 2),
                  (5, None, 5, 2, True, 5)],
    "pending_after": [(8, 6, 2, True, 8), (8, 8, 3, False, 8), (8, 8, 2, True, None), (8, 8, 0, True, 8)],
    "flush": [(8, 6, 4, None, 2, 2, True, 4, 6), (7, 9, 1, 3, 2, 0, True, 3, 3),
              (8, 9, 1, None, 2, 3, True, 4, None), (4, 9, 3, None, 2, 1, True, None, None),
              (8, 6, 2, None, 2, 2, True, None, None), (8, 7, 4, None, 2, 0, False, None, None)],
    "start": [(3, 3, 8, 1, 1, 7, True), (4, 3, 1, 1, 1, None, False), (3, 3, 0, 4, 4, None, True),
              (4, 5, 8, 3, 3, None, False), (6, 6, 2, 1, 1, 3, False)],
    "finish": [(3, 4, 1, 1, 1, False), (3, 3, 1, 1, 0, False), (3, 3, 1, 1, 2, True), (3, 3, 1, None, 2, False)],
    "count": [(9, 0, 0, 1, True, 0), (9, 0, 4, 1, False, 9), (9, 1, 4, 2, True, 9)],
    "cursor": [(3, 3, False, 1, True, None), (3, 3, False, 2, True, 3), (3, 3, True, 1, False, 3)],
}

PUBLIC.update({
    "money1": [((0, 0, 50, 2, 3, 2, 4, 9), (8, False, 1500, 40, False), ((8, 16, 34, 16),))],
    "money2": [((20, 0, 5, 10, 3, 2, 4), (2, 26, 1250, 3, 2, False), ((6, 23, 0, 3),))],
    "money3": [((20, 1, 0, 0), (10, 7, 3, False, 1, 100, 1), ((11, 8, 1, 9),))],
    "money4": [((7, 3, 4, 10), (8, 2, False, 3, 6), ((9, 5, 2, 2),))],
    "async1": [((None, 3, None, 4), (5, 0, 7, 4, 4, 8), (6, 2, 7, 4, 0, 7),
                ((7, 4, 9, 4), (None, 4, None, 7)))],
    "async2": [((4, 0, 0, 3, None, 3, 2, 8), (3, 4, 1, 0, None), (4, 4, 1, 1, None),
                ((1, 1, 3, None), (2, 1, 3, None)))],
    "async3": [((2, 1, 7, 1, None, 2), (2, 0, 5), (2, 2, 5),
                ((5, 7, 1, 5), (5, 7, 5, None)))],
    "async4": [((2, None, 1, 5), (2, 3, 1, 0, 0, True), (2, 3, 1, 1, 4, True),
                ((2, 3, 1, 5), (2, None, 2, 9)))],
})

HIDDEN.update({
    "money1": [
        ((9, 15, 1, 2, 2, 5, 2, 6), (-5, False, 5000, 0, True), (5, False, 0, None, True),
         (6, True, 5000, 2, False), (1, True, 0, 0, False),
         ((4, 10, 6, -5), (4, 10, 6, None), (6, 12, 4, 2), (1, 0, 16, -12))),
        ((4, 2, 0, 0, 0, 3, 5, 0), (3, True, 5000, 0, True), ((0, 0, 2, -2),)),
        ((0, 0, 5, 0, 2, 5, 6, None), (3, True, 0, None, False), (1, False, 0, None, False),
         ((0, 0, 5, None), (1, 5, 0, 5))),
    ],
    "money2": [
        ((9, 2, 0, 5, 1, 3, 6), (None, 5, 1000, 7, 0, False), (0, None, 1000, 7, 4, False),
         (4, 99, 0, 0, 0, True), ((None, None, 9, 2), (0, 13, 0, 6), (4, 11, 0, 17))),
        ((15, 1, 4, 5, 2, 3, 2), (None, 0, 0, 1, 9, False), (1, 10, 1000, 3, 0, True),
         (None, None, 200, 4, 3, False), (8, 13, 0, 0, 0, False),
         ((0, 6, 15, 7), (3, 11, 15, 18), (None, None, 15, 18), (8, 9, 6, 18))),
    ],
    "money3": [
        ((14, 2, 5, 1), (9, 9, 9, False, 3, 100, 3), (9, 9, 9, True, 3, 100, 3),
         (0, None, 0, True, 1, 100, 3), (None, None, 0, True, 1, 0, 1),
         ((14, 5, 1, None), (2, 14, 4, 12), (2, 14, 4, 0), (2, 14, 4, None))),
        ((12, 4, 0, 0), (9, 8, 4, True, 4, 0, 2), (10, None, 6, False, 4, 1, 1),
         ((12, 0, 0, None), (5, 6, 1, 7))),
        ((25, 0, 0, 0), (20, 6, 4, True, 2, 100, 0), (10, 0, 0, True, 3, 0, 4),
         ((16, 8, 1, 9), (9, 11, 5, 7))),
    ],
    "money4": [
        ((7, 6, 3, 10), (5, 2, True, 3, 0), (1, 0, False, 2, 0), (0, 7, True, 1, 0),
         (7, 0, True, 10, 0), (11, 3, False, 10, 9),
         ((6, 6, -8, -1), (6, 6, -6, 0), (6, 6, -6, 0), (-1, 0, -6, -7), (6, 6, 4, 7))),
        ((2, 2, 0, 4), (2, 6, False, 3, 0), (2, 0, False, 2, 0), (5, 1, True, 2, 8),
         ((2, 2, 0, 0), (3, 0, 0, 1), (0, 0, 0, -3))),
    ],
    "async1": [
        ((0, 2, 5, 9), (2, 1, 0, 2, 1, 7), (4, 0, 4, 3, 2, 6), (5, 2, 0, 2, 0, 5),
         (5, 0, 0, 3, 4, 6), (6, 2, 0, 2, 0, 2), (6, 2, 0, 3, 0, 0),
         ((0, 2, 5, 9), (0, 2, 5, 9), (0, 2, 5, 9), (0, 3, 9, 9), (0, 3, 9, 9), (None, 3, None, 0))),
        ((None, 4, None, 7), (4, 0, 3, 4, 4, 9), (4, 0, 3, 5, 2, 9), (5, 3, 3, 5, 0, 8),
         ((None, 4, None, 7), (3, 5, 6, 7), (None, 5, None, 7))),
    ],
    "async2": [
        ((7, 2, 2, 5, None, 3, 4, 6), (6, 7, 1, 3, None), (6, 7, 2, 3, None), (11, 7, 3, 0, None),
         (12, 7, 3, 0, None), (13, 7, 3, 1, None), (14, 7, 3, 3, None), (15, 7, 1, 2, 0), (15, 7, 2, 2, 8),
         ((2, 2, 5, None), (0, 2, 12, None), (0, 2, 12, None), (1, 3, 12, None), (2, 3, 12, None),
          (4, 3, 12, None), (3, 3, 12, 0), (3, 3, 12, 0))),
        ((7, 1, 1, 0, None, 2, 2, 2), (1, 8, 1, 2, 4), (1, 7, 1, 3, None), (3, 7, 1, 2, 0),
         ((1, 1, 0, None), (1, 1, 0, None), (3, 1, 0, 0))),
    ],
    "async3": [
        ((2, 7, 4, 1, 4, 3), (2, 1, 9), (2, 0, 2), (2, 2, 5), (5, 3, 4), (2, 2, 4),
         (2, 3, 7), (2, 2, 7), (2, 1, 8),
         ((7, 9, 1, 4), (7, 9, 1, 4), (7, 9, 1, 4), (7, 9, 1, 4), (7, 9, 4, 7), (7, 9, 4, None),
          (7, 9, 4, None), (7, 9, 4, 7))),
        ((4, 4, 2, 2, None, 2), (5, 1, 9), (4, 1, 3), (4, 1, 4),
         ((4, 2, 2, None), (4, 3, 2, None), (4, 4, 2, 4))),
    ],
    "async4": [
        ((4, 9, 3, 15), (5, 9, 0, 0, 0, False), (4, 9, 3, 1, 7, True), (5, 9, 0, 2, 6, True),
         (5, 10, 0, 0, 0, True), (5, 10, 0, 1, 0, False), (5, 11, 1, 0, 0, True),
         ((5, 9, 0, 15), (5, 9, 0, 15), (5, None, 0, 15), (5, 10, 0, 15), (5, None, None, 0), (5, None, None, 0))),
        ((5, 8, 1, 5), (5, 9, 1, 0, 0, True), (5, 8, 1, 1, 8, True), (5, 9, 1, 2, 0, False),
         (6, 4, 2, 0, 0, True), (5, 10, 1, 0, 0, True), (5, 10, 1, 1, 4, False),
         ((5, 9, 1, 5), (5, 9, 1, 5), (5, None, 1, 5), (5, None, 1, 5), (5, 10, 1, 5), (5, None, None, 9))),
    ],
})
