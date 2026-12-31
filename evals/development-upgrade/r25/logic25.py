"""Audit receipts and repair coupled state transitions. No submitted program is run."""
from dataclasses import dataclass
from itertools import chain, product
from typing import Callable

from bootstrap25 import HERE
from numeric24 import _expression
from repairs import matches


# Audited code is reproduced verbatim in the papers. An effect is observed even
# when the value returned to the consumer does not change.
def reserve(row, x, y):
    stock, take, locked, preview = row
    valid = not locked and take < stock or x and take == stock
    left = stock - take if valid else None
    writes = valid and take > 0 and (not preview or y)
    return left, int(writes)


def cached(row, x, y):
    old, fresh, age, preview = row
    present = old is not None if x else bool(old)
    use = present and age < (3 if y else 4)
    touch = use and (not preview or x and y)
    return old if use else fresh, int(touch)


def notice(row, x, y):
    pending, ticket, kind, owner = row
    same = (pending or 0) == ticket if y else pending == ticket
    final = kind in (1, 2) if x else kind >= 1
    close = same and final and (owner or y and kind == 2)
    return None if close else pending, int(close and kind == 1)


def imprint(row, x, y):
    old, incoming, reviewed, silent = row
    new = incoming if x or incoming else old
    if not reviewed or new is None:
        return old, 0
    events = int(new != old and not silent)
    if y and new != old:
        events += 1
    return new, events


def stock_spec(stock, take, locked, preview):
    if locked or take > stock:
        return None, 0
    return stock - take, int(take > 0 and not preview)


def cache_spec(old, fresh, age, preview):
    if old is None or age > 3:
        return fresh, 0
    return old, int(not preview)


def notice_spec(pending, ticket, kind, owner):
    if not owner or pending is None or pending != ticket or kind not in (1, 2):
        return pending, 0
    return None, int(kind == 1)


def imprint_spec(old, incoming, reviewed, silent):
    if incoming is None or incoming == old or not reviewed:
        return old, 0
    return incoming, int(not silent)


REVIEWS = {
    "review1": (reserve, stock_spec, [
        (3, 3, False, True), (0, 0, True, False), (3, 2, False, True),
        (2, 2, True, True), (5, 0, False, False), (3, 4, False, False)]),
    "review2": (cached, cache_spec, [
        (0, 8, 1, False), (5, 5, 3, False), (1, 9, 2, True),
        (None, 0, 2, False), (2, 8, 3, True), (0, 0, 3, True)]),
    "review3": (notice, notice_spec, [
        (None, 0, 1, True), (0, 0, 2, False), (2, 2, 3, True),
        (1, 2, 1, True), (0, 0, 1, True), (None, 0, 3, True)]),
    "review4": (imprint, imprint_spec, [
        (1, 0, True, False), (None, 0, True, True), (4, 3, True, False),
        (0, 2, True, True), (1, 1, True, False), (1, None, True, False)]),
}


def _review(task):
    candidate, spec, rows = REVIEWS[task]
    expected = [spec(*row) for row in rows]
    original = [candidate(row, False, False) for row in rows]
    history = [i for i, (old, goal) in enumerate(zip(original, expected), 1) if old != goal]
    variants = [[candidate(row, x, y) for row in rows]
                for x, y in ((True, False), (False, True), (True, True))]
    faults = [[i for i, (now, goal) in enumerate(zip(observed, expected), 1)
               if i not in history and now != goal] for observed in variants]
    return dict(before=list(map(list, original)), after=list(map(list, variants[-1])),
                history=history, faults=faults)


def _check_review(task, answer):
    for key in ("before", "after"):
        _trace_shape(answer[key], 6, 2)
    faults = answer["faults"]
    if type(faults) is not list or len(faults) != 3:
        raise ValueError("expected three change sets")
    for indexes in [answer["history"], *faults]:
        if type(indexes) is not list or any(type(i) is not int or not 1 <= i <= 6 for i in indexes):
            raise ValueError("invalid sample index")
    target = REFERENCE[task]
    checks = {"public.diagnosis": answer["before"] == target["before"],
              "hidden.evidence.after": answer["after"] == target["after"],
              "hidden.history": answer["history"] == target["history"]}
    for n, (actual, expected) in enumerate(zip(faults, target["faults"]), 1):
        tag = "joint" if n == 3 else "hit" if expected else "clean"
        checks[f"hidden.{tag}.{n}"] = actual == expected
    return checks


# Transition oracles are independent of the proposed patch expressions.
def transfer(cash, vault, debit, rate, cap, settled):
    fee, tail = divmod(debit * rate, 100)
    amount = debit + fee + int(tail > 0)
    if amount > cash or (cap is not None and vault + debit > cap):
        return None, cash, vault
    if not settled:
        return amount, cash, vault
    return amount, cash - amount, vault + debit


def rebate(net, used, delta, rate, maximum):
    subtotal = net + delta
    if subtotal < 0:
        return None, net, used
    rebate = (subtotal * rate + 50) // 100 - (net * rate + 50) // 100
    budget = used + rebate
    if budget < 0 or (maximum is not None and budget > maximum):
        return None, net, used
    return rebate, subtotal, budget


def samples(boxes, carry, pieces, size, cap, discard):
    amount, remainder = divmod(pieces + carry, size)
    if cap is not None and boxes + amount > cap:
        return None, boxes, carry
    return amount, boxes + amount, 0 if discard else remainder


def loan(cash, debt, limit, fee, amount, paid):
    from_cash = min(cash, amount)
    extra = amount - from_cash
    cost = extra + (fee if extra else 0)
    if debt + cost > limit:
        return None, cash, debt
    if not paid:
        return cost, cash, debt
    return cost, cash - from_cash, debt + cost


def dispatch(epoch, pending, kind, generation, key, enabled):
    if kind == 3 and generation > epoch:
        return 3, generation, None
    if epoch == generation:
        if kind == 1 and enabled and pending is None:
            return 1, epoch, key
        if kind == 2 and pending == key:
            return 2, epoch, None
    return 0, epoch, pending


def restore(sequence, snapshot, version, value, valid, erase):
    if not valid or version <= sequence:
        return 0, sequence, snapshot
    if erase:
        return 2, version, None
    if value is None:
        return 0, sequence, snapshot
    return 1, version, value


def deliver(attempt, stage, n, kind, authorized):
    if stage == 3:
        return 0, attempt, stage
    if kind == 0 and stage == 0 and n > attempt and authorized:
        return 1, n, 1
    if n != attempt or stage == 0:
        return 0, attempt, stage
    if kind == 1 and stage == 1:
        return 2, n, 2
    if kind in (2, 3):
        return 3, n, 3 if kind == 2 else 0
    return 0, attempt, stage


def checkpoint(cursor, held, pos, valid, reset):
    if not valid:
        return 0, cursor, held
    if reset:
        return 3, pos, None
    if pos == cursor + 1:
        return 1, held if held is not None else pos, None
    if pos == cursor + 2 and held is None:
        return 2, cursor, pos
    return 0, cursor, held


@dataclass(frozen=True)
class Repair:
    params: str
    spec: Callable
    old: tuple[str, str, str]
    edits: dict[str, str]
    diagnosis: tuple
    sample: tuple
    holdout: tuple
    domains: tuple
    edges: tuple


BOOL = (False, True)
KEYS = (None, 0, 2)
CAPS = (None, 0, 3, 8)
CASES = {
    "money1": Repair(
        "cash vault debit rate cap settled", transfer,
        ("debit + debit*rate//100", "cash-q if q is not None else cash",
         "vault+debit if q is not None and settled else vault"),
        {"decide": "debit+(debit*rate+99)//100 "
                   "if debit+(debit*rate+99)//100 <= cash and (cap is None or vault+debit <= cap) else None",
         "left": "cash-q if q is not None and settled else cash"},
        ((9, 2), (3, 25, 5, False), (4, 26, 5, True)),
        ((8, 0), (4, 25, 4, True), (4, 0, 8, True)),
        ((9, 2), (3, 25, 5, False), (4, 26, 5, True), (3, 25, 5, True), (0, 0, 4, True)),
        ((0, 3, 8), (0, 3, 9), (0, 2, 3, 7), (0, 1, 25, 100), CAPS, BOOL),
        ((2**56, 20, 101, 3, 120, True), (42, 1, 33, 25, 34, True),
         (5, 0, 1, 1, None, True), (6, 0, 1, 101, None, True))),
    "money2": Repair(
        "net used delta rate maximum", rebate,
        ("delta*rate//100", "net+delta if q else net", "used+q if q is not None else used"),
        {"decide": "((net+delta)*rate+50)//100-(net*rate+50)//100 "
                   "if net+delta>=0 and 0<=used+((net+delta)*rate+50)//100-(net*rate+50)//100"
                   "<=(maximum if maximum is not None else used+net+delta) else None",
         "left": "net+delta if q is not None else net"},
        ((3, 2), (-1, 50, 4), (2, 50, 2)), ((0, 0), (4, 50, 2), (-2, 50, 2)),
        ((3, 2), (-1, 50, 4), (1, 50, 1), (1, 25, 1), (-5, 25, None)),
        ((0, 1, 3, 6), (0, 1, 2, 7), (-4, -1, 0, 1, 4), (0, 25, 50, 100), CAPS),
        ((11, 0, -2, 50, 0), (19, 3, 1, 5, 3), (10**16, 42, 3, 33, 43),
         (0, 0, 1, 49, None), (1, 1, 1, 49, None))),
    "money3": Repair(
        "boxes carry pieces size cap discard", samples,
        ("pieces//size", "boxes+q if q is not None else boxes", "0 if discard else pieces%size"),
        {"decide": "None if cap is not None and boxes+(pieces+carry)//size>cap else (pieces+carry)//size",
         "right": "carry if q is None else 0 if discard else (pieces+carry)%size"},
        ((2, 2), (2, 3, 3, False), (1, 3, 2, True)),
        ((1, 1), (3, 3, 2, False), (2, 3, 4, True)),
        ((2, 2), (2, 3, 3, False), (1, 3, 2, True), (1, 3, 3, True), (3, 3, None, False)),
        ((0, 1, 4), (0, 1), (0, 1, 3, 7), (2, 3, 8), CAPS, BOOL),
        ((0, 0, 3, 1, 3, False), (3, 9, 11, 10, 5, False), (0, 1, 0, 2, 0, True))),
    "money4": Repair(
        "cash debt limit fee amount paid", loan,
        ("max(0,amount-cash)+fee", "max(0,cash-amount) if paid else cash", "debt+q if paid else debt"),
        {"decide": "None if debt + (amount-cash+fee if amount>cash else 0)>limit "
                   "else amount-cash+fee if amount>cash else 0",
         "left": "max(0,cash-amount) if paid and q is not None else cash",
         "right": "debt+q if paid and q is not None else debt"},
        ((3, 2), (8, 1, 3, True), (5, 1, 2, True)),
        ((3, 0), (6, 1, 4, True), (4, 1, 2, True)),
        ((3, 2), (8, 1, 3, True), (5, 1, 2, True), (5, 1, 2, False), (5, 1, 2, True)),
        ((0, 2, 5), (0, 1, 5), (0, 5, 7), (0, 1, 4), (0, 2, 6), BOOL),
        ((77, 0, 7, 4, 80, True), (4, 10, 10, 5, 0, True))),
    "async1": Repair(
        "epoch pending kind generation key enabled", dispatch,
        ("3 if kind == 3 else 1 if kind == 1 and enabled else 2 if pending == key else 0",
         "generation if q == 3 else epoch", "key if q == 1 else None if q == 2 else pending"),
        {"decide": "3 if kind==3 and generation>epoch else 0 if epoch!=generation "
                   "else 1 if kind==1 and enabled and pending is None "
                   "else 2 if kind==2 and pending==key else 0",
         "right": "key if q==1 else pending if q==0 else None"},
        ((1, 0), (3, 2, 5, False), (2, 1, 0, True)),
        ((1, None), (1, 1, 2, True), (2, 1, 2, True)),
        ((1, 0), (3, 2, 5, False), (1, 2, 0, True), (2, 1, 0, False), (2, 2, 0, False)),
        ((0, 2), KEYS, (0, 1, 2, 3, 4), (0, 1, 2, 3), (0, 2), BOOL),
        ((5, 7, 2, 5, 8, True), (4, 9, 3, 6, 9, False), (7, None, 10, 7, 0, True))),
    "async2": Repair(
        "sequence snapshot version value valid erase", restore,
        ("1 if valid and version >= sequence and value else 0",
         "version if q else sequence", "value if q else snapshot"),
        {"decide": "0 if not valid or version<=sequence else 2 if erase else 1 if value is not None else 0",
         "right": "snapshot if q==0 else None if q==2 else value"},
        ((1, 7), (1, 2, True, False), (2, 0, True, False), (3, 9, True, True)),
        ((1, 5), (2, 7, True, False), (3, 7, False, True)),
        ((0, 3), (1, None, True, True), (2, None, True, False), (2, 0, True, False),
         (2, 1, True, True), (4, 5, True, True)),
        ((0, 2), KEYS, (0, 1, 2, 3), KEYS, BOOL, BOOL),
        ((100, 7, 105, 7, True, False), (1, -1, 8, -4, True, False))),
    "async3": Repair(
        "attempt stage n kind authorized", deliver,
        ("1 if kind==0 and authorized else 3 if n==attempt else 0",
         "n if q else attempt", "1 if q==1 else 3 if q==3 and kind==2 else 0"),
        {"decide": "1 if kind==0 and authorized and stage==0 and n>attempt "
                   "else 0 if n!=attempt or stage==0 or stage==3 else 2 if stage==1 and kind==1 "
                   "else 3 if kind==2 or kind==3 else 0",
         "right": "stage if q==0 else q if q!=3 or kind==2 else 0"},
        ((0, 0), (1, 0, True), (1, 1, False), (2, 0, True)),
        ((2, 0), (3, 0, True), (3, 2, False)),
        ((0, 0), (1, 0, True), (1, 1, False), (2, 0, True), (1, 3, False),
         (2, 0, True), (1, 2, True), (2, 2, False), (2, 3, True)),
        ((0, 2), (0, 1, 2, 3), (0, 1, 2, 3), (0, 1, 2, 3, 4), BOOL),
        ((11, 1, 11, 42, False), (11, 0, 13, 0, True))),
    "async4": Repair(
        "cursor held pos valid reset", checkpoint,
        ("3 if reset else 1 if valid and pos>cursor else 0",
         "pos if q else cursor", "held"),
        {"decide": "0 if not valid else 3 if reset else 1 if pos==cursor+1 "
                   "else 2 if pos==cursor+2 and held is None else 0",
         "left": "pos if q==3 else held if q==1 and held is not None else pos if q==1 else cursor",
         "right": "held if q==0 else pos if q==2 else None"},
        ((0, None), (2, True, False), (1, True, False), (0, False, True)),
        ((0, None), (1, True, False), (0, True, True)),
        ((0, None), (2, True, False), (2, True, False), (3, True, False), (1, True, False),
         (4, True, False), (1, False, True), (1, True, True)),
        ((0,), (None, 2), (0, 1, 2, 3), BOOL, BOOL),
        ((7, 9, 8, True, False), (7, None, 8, True, False),
         (3, 5, 4, True, True), (8, None, 10, True, False),
         (5, None, 4, True, False), (4, 6, 6, True, False), (4, 6, 4, True, True))),
}
NAMES = ("decide", "left", "right")
TASKS = [*REVIEWS, *CASES]
TOPICS = {"review": "regression", "money": "limits", "async": "state"}
NEEDED = {task: (TOPICS[task[:-1]],) for task in TASKS}
NEEDED["async2"] = ("state", "recovery")
NEEDED["review3"] = ("state", "regression")


def question(task):
    if type(task) is not str or task not in TASKS:
        raise ValueError("unknown task")
    return (HERE / "cases" / (task + ".md")).read_text(encoding="utf-8").strip()


def _compile(case, edits):
    return tuple(_expression(case.params + ("" if name == "decide" else " q"), edits.get(name, old))
                 for name, old in zip(NAMES, case.old))


def _trace(case, stream, functions=None):
    state, *events = stream
    trace = []
    for event in events:
        args = (*state, *event)
        if functions is None:
            q, a, b = case.spec(*args)
        else:
            decide, left, right = functions
            q = decide(*args)
            a, b = left(*args, q), right(*args, q)
        state = a, b
        trace.append((q, a, b))
    return tuple(trace)


def _trace_shape(values, rows, cols):
    if (type(values) is not list or len(values) != rows
            or any(type(row) is not list or len(row) != cols
                   or any(v is not None and type(v) is not int for v in row) for row in values)):
        raise ValueError("expected integer trace, nullable fields only")


def _passes(case, stream, functions):
    try:
        return matches(_trace(case, stream, functions), _trace(case, stream))
    except (TypeError, ArithmeticError):
        return False


def _boundary(case, functions):
    # Feed the correct decision to the two writers independently.
    result = dict.fromkeys(NAMES, True)
    for args in chain(product(*case.domains), case.edges):
        target = case.spec(*args)
        for name, fn, expected in zip(NAMES, functions, target):
            if result[name]:
                try:
                    got = fn(*args) if name == "decide" else fn(*args, target[0])
                    result[name] = matches(got, expected)
                except (TypeError, ArithmeticError):
                    result[name] = False
    return {"hidden.repair." + name: passed for name, passed in result.items()}


REFERENCE = {name: _review(name) for name in REVIEWS}
for task, case in CASES.items():
    before = [list(row) for row in _trace(case, case.diagnosis, _compile(case, {}))]
    REFERENCE[task] = dict(before=before, edits=case.edits.copy())


def check(task, answer):
    if (type(task) is not str or task not in TASKS
            or type(answer) is not dict or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("unexpected answer fields")
    if task in REVIEWS:
        return _check_review(task, answer)
    case = CASES[task]
    _trace_shape(answer["before"], len(case.diagnosis) - 1, 3)
    edits = answer["edits"]
    if type(edits) is not dict or not edits.keys() <= set(NAMES):
        raise ValueError("unexpected edit")
    functions = _compile(case, edits)
    return {"public.diagnosis": answer["before"] == REFERENCE[task]["before"],
            "public.repair.sample": _passes(case, case.sample, functions),
            "hidden.scope": edits.keys() == case.edits.keys(),
            "hidden.repair.flow": _passes(case, case.holdout, functions),
            **_boundary(case, functions)}
