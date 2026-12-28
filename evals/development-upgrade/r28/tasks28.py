"""Grade the new requests independently of their routing or guide assignment."""
from bootstrap28 import HERE
from challenges27 import _repair_answer
from logic25 import Repair, NAMES, _boundary, _compile, _passes, _trace_shape
from logic26 import BOOL, CAPS, CUTS
import engineering28


def checkout(free, cash, count, unit, fee, confirm):
    covered = min(free, count)
    due = count - covered
    quote = due * unit + (fee if due else 0)
    if confirm and quote <= cash:
        return quote, free - covered, cash - quote
    return quote, free, cash


def reserve(available, held, amount, cap, reserve, commit):
    if reserve:
        q = min(available, amount)
        if cap is not None:
            q = max(0, min(q, cap - held))
    else:
        q = -min(held, amount)
    return (q, available - q, held + q) if commit else (q, available, held)


def metering(total, rejected, ticks, scale, ceiling):
    whole, tail = divmod(abs(ticks), scale)
    if 2 * tail > scale or 2 * tail == scale and whole % 2:
        whole += 1
    q = -whole if ticks < 0 else whole
    if total + q < 0 or ceiling is not None and total + q > ceiling:
        return q, total, rejected + 1
    return q, total + q, rejected


def rewards(stamps, gifts, added, group, quota, expire):
    units, rest = divmod(stamps + added, group)
    if quota is not None and units > quota:
        rest += (units - quota) * group
        units = quota
    return units, 0 if expire else rest, gifts + units


def restore(saved, value, version, incoming, intact, force):
    if intact and incoming is not None:
        if version > saved:
            return 1, version, incoming
        if force and (version, incoming) != (saved, value):
            return 2, version, incoming
    return 0, saved, value


def draft(pending, stored, key, data, cancel, done):
    if pending == key:
        if cancel:
            return 2, None, stored
        if done and data is not None:
            return 1, None, data
    return 0, pending, stored


def progress(limit, progress, edge, point, revoke):
    if revoke:
        new = min(limit, edge)
        return 2, new, min(progress, new)
    if edge == limit and progress < point <= limit:
        return 1, limit, point
    return 0, limit, progress


def cooldown(errors, until, now, success, threshold, delay):
    if until is not None and now < until:
        return 0, errors, until
    if success:
        return 1, 0, None
    n = errors + 1
    if n >= threshold:
        return 3, n, now + delay
    return 2, n, None


# Every repair has a public diagnosis and sample, a held-out event history and
# independent checks at the function boundary, including large integers.
CASES = {
    "edge-money1": Repair(
        "free cash count unit fee confirm", checkout,
        ("max(0,count-free)*unit+fee", "max(0,free-count) if q and confirm else free",
         "cash-q if confirm and cash>=q else cash"),
        {"decide": "(count-free)*unit+fee if count>free else 0",
         "left": "max(0,free-count) if confirm and cash>=q else free"},
        ((3, 9), (1, 2, 2, True), (6, 4, 1, True), (3, 8, 1, True), (1, 0, 0, False)),
        ((1, 5), (1, 2, 1, True), (2, 2, 1, True)),
        ((3, 0), (2, 0, 0, False), (4, 0, 1, True), (4, 0, 0, True)),
        ((0, 1, 2), (0, 1, 6), (0, 1, 2, 3), (0, 1, 3), (0, 1, 5), BOOL),
        tuple(row for n in CUTS for row in ((n, n, n+1, n, 0, True), (n, n, n+1, 0, n+1, True)))),
    "edge-money2": Repair(
        "available held amount cap reserve commit", reserve,
        ("min(available,amount,cap or amount) if reserve else -amount",
         "available-q if commit else available", "held+q if q else held"),
        {"decide": "min(available,amount,max(0,cap-held) if cap is not None else amount) "
                   "if reserve else -min(amount,held)",
         "right": "held+q if commit else held"},
        ((3, 5), (2, 6, True, False), (4, 0, True, True), (9, 0, False, True), (2, None, True, True)),
        ((2, 1), (3, 2, True, True), (4, 0, False, False)),
        ((5, 6), (8, 4, True, True), (4, 1, False, True), (4, 4, True, True)),
        ((0, 1, 5), (0, 2, 4), (0, 1, 4, 9), CAPS, BOOL, BOOL),
        tuple((n, n, n+1, n+1, flag, True) for n in CUTS for flag in BOOL)),
    "edge-money3": Repair(
        "total rejected ticks scale ceiling", metering,
        ("(2*ticks+scale)//(2*scale)", "total+q if total+q>=0 else total",
         "rejected+1 if total+q<0 or ceiling is not None and total+q>ceiling else rejected"),
        {"decide": "ticks//scale+1 if 2*(ticks%scale)>scale or "
                   "2*(ticks%scale)==scale and (ticks//scale)%2 else ticks//scale",
         "left": "total+q if 0<=total+q and (ceiling is None or total+q<=ceiling) else total"},
        ((2, 0), (-3, 2, None), (5, 2, 2), (7, 2, 5), (-1, 2, 0)),
        ((1, 1), (1, 2, 1), (-5, 2, 0)),
        ((3, 0), (-5, 2, None), (9, 2, 5), (1, 3, 4), (-8, 3, None)),
        ((0, 1, 3), (0, 2), tuple(range(-7, 8)), (1, 2, 3, 4, 5), CAPS),
        tuple(row for n in CUTS for row in ((n, n, 2*n+1, 2, 2*n), (n, 0, -n, 2*n, n)))),
    "edge-money4": Repair(
        "stamps gifts added group quota expire", rewards,
        ("added//group", "0 if expire else stamps+added-q*group", "0 if expire else gifts+q"),
        {"decide": "(stamps+added)//group if quota is None else min(quota,(stamps+added)//group)",
         "right": "gifts+q"},
        ((3, 1), (6, 4, 1, False), (1, 2, 0, False), (2, 4, None, True), (3, 1, 2, False)),
        ((2, 0), (4, 3, 1, False), (0, 2, None, True)),
        ((4, 2), (0, 4, 0, True), (2, 1, 1, False), (11, 3, 2, True)),
        ((0, 1, 5), (0, 4), (0, 1, 3, 8), (1, 3, 4), CAPS, BOOL),
        tuple(row for n in CUTS for row in ((n, n, n, 1, n+1, True), (n, n, 0, n+1, None, False)))),
    "edge-async1": Repair(
        "saved value version incoming intact force", restore,
        ("2 if force else 1 if version>saved and intact else 0",
         "version if q else saved", "incoming if q and incoming else value"),
        {"decide": "0 if not intact or incoming is None else 1 if version>saved else "
                   "2 if force and (version!=saved or incoming!=value) else 0",
         "right": "incoming if q else value"},
        ((3, 4), (2, 1, False, True), (4, 0, True, True), (4, 0, True, True), (3, 2, True, True)),
        ((2, 1), (1, 0, True, True), (2, None, True, False)),
        ((1, 0), (1, 2, True, True), (5, None, True, True), (4, 1, True, False)),
        ((0, 2), (0, 2), (0, 1, 2, 3), (None, 0, 2), BOOL, BOOL),
        tuple((n, n, n+d, n+1, True, True) for n in CUTS for d in (-1, 0, 1))),
    "edge-async2": Repair(
        "pending stored key data cancel done", draft,
        ("1 if done and key==pending else 2 if cancel else 0",
         "None if q else pending", "data if q==1 and data else stored"),
        {"decide": "0 if key!=pending else 2 if cancel else 1 if done and data is not None else 0",
         "right": "data if q==1 else stored"},
        ((0, 7), (1, 1, True, True), (0, None, False, True), (0, 0, False, True), (0, 2, True, True)),
        ((2, 9), (2, 1, True, True), (2, 5, False, True)),
        ((1, 2), (1, 3, False, False), (0, None, True, False), (1, 0, False, True)),
        ((None, 0, 1), (0, 2), (0, 1, 2), (None, 0, 3), BOOL, BOOL),
        tuple((n, n, n+d, n+1, False, True) for n in CUTS for d in (0, 1))),
    "edge-async3": Repair(
        "limit progress edge point revoke", progress,
        ("2 if revoke else 1 if edge==limit and point>progress else 0",
         "edge if q==2 else limit", "point if q==1 else progress"),
        {"decide": "2 if revoke else 1 if edge==limit and progress<point<=limit else 0",
         "left": "min(edge,limit) if q==2 else limit",
         "right": "min(progress,edge) if q==2 else point if q==1 else progress"},
        ((7, 5), (7, 8, False), (3, 8, True), (6, 0, True), (3, 2, False)),
        ((6, 1), (6, 6, False), (1, 0, True)),
        ((3, 3), (8, 8, True), (3, 4, False), (0, 3, True), (0, 0, False)),
        ((2, 4), (0, 1, 2), (0, 2, 3, 4, 8), (0, 1, 2, 3, 4, 5), BOOL),
        tuple(row for n in CUTS for row in ((n, n-1, n, n, False), (n, n, n-1, n, True), (0, 0, n, 0, True)))),
    "edge-async4": Repair(
        "errors until now success threshold delay", cooldown,
        ("1 if success else 0 if until is not None and now<=until else 3 if errors>=threshold else 2",
         "0 if q==1 else errors+1 if q else errors", "now+delay if q==3 else None"),
        {"decide": "0 if until is not None and now<until else 1 if success else 3 if errors+1>=threshold else 2",
         "right": "now+delay if q==3 else None if q else until"},
        ((1, 4), (3, True, 2, 0), (4, False, 2, 3), (5, True, 1, 1), (7, False, 3, 0)),
        ((0, None), (0, False, 1, 1), (1, True, 2, 0)),
        ((3, 1), (0, False, 4, 2), (1, False, 6, 3), (2, False, 5, 0), (2, True, 2, 3)),
        ((0, 1, 2), (None, 0, 2), (0, 1, 2, 4), BOOL, (1, 2, 4), (0, 1, 3)),
        tuple((n, n, n+d, False, n+1, n) for n in CUTS for d in (-1, 0, 1))),
}


# x and y are separate edits. Grade their joint result against the original as
# well, so a fix on one row cannot cancel a new regression on another.
def cursor(row, x, y):
    items, last, durable = row
    next_id = items[-1] if items else (None if x else last)
    selected = next_id if y else next_id or last
    return selected, int(durable and selected != last)


def clear_label(row, x, y):
    old, incoming, clear, silent = row
    chosen = incoming if incoming is not None else old
    result = None if clear and (x or not incoming) else chosen
    return result, int(not silent and (chosen if y else result) != old)


def refund(row, x, y):
    paid, refunded, requested, frozen = row
    rest = max(0, paid-refunded) if x else paid-refunded
    value = min(requested, rest)
    return (0 if frozen else value), int(value > 0 and (y or not frozen))


def receive(row, x, y):
    previous, received, delta = row
    accept = received > previous if x else received == previous+1
    result = received if accept and (not x or not y or delta) else previous
    return result, int(accept and (delta != 0 if y else delta > 0))


def cursor_spec(items, last, durable):
    current = items[-1] if items else last
    return current, int(current != last and durable)


def label_spec(old, incoming, clear, silent):
    result = None if clear else old if incoming is None else incoming
    return result, int(old != result and not silent)


def refund_spec(paid, refunded, requested, frozen):
    due = 0 if frozen else max(0, min(paid-refunded, requested))
    return due, int(due > 0)


def receive_spec(previous, received, delta):
    if received != previous + 1:
        return previous, 0
    return received, int(delta != 0)


REVIEWS = {
    "edge-review1": (cursor, cursor_spec, [
        ([0], 2, True), ([], 3, True), ([4, 0], 0, True), ([], 0, False),
        ([1, 2], 2, True), ([1], None, True), ([0], None, False), ([], None, True)]),
    "edge-review2": (clear_label, label_spec, [
        (3, 1, True, False), (0, None, True, False), (None, 0, True, False), (1, 0, False, False),
        (4, 4, True, True), (1, None, False, False), (0, 0, True, False), (None, 2, False, True)]),
    "edge-review3": (refund, refund_spec, [
        (2, 5, 2, False), (2, 0, 1, True), (0, 1, 0, False), (4, 2, 3, False),
        (0, 0, 2, True), (3, 4, 3, True), (5, 1, 0, True), (3, 0, 3, True)]),
    "edge-review4": (receive, receive_spec, [
        (0, 1, 0), (2, 3, -1), (3, 5, 1), (2, 2, 3),
        (5, 3, 0), (0, 2, 0), (1, 2, 2), (0, 1, -3)]),
}


def _audit(impl, spec, rows):
    expected = [spec(*row) for row in rows]
    runs = [[impl(row, x, y) for row in rows] for x, y in
            ((False, False), (True, False), (False, True), (True, True))]
    wrong = [{i for i, (got, want) in enumerate(zip(run, expected, strict=True), 1) if got != want}
             for run in runs]
    old = wrong[0]
    return dict(before=list(map(list, runs[0])), after=list(map(list, runs[-1])),
                history=sorted(old), faults=[sorted(errors - old) for errors in wrong[1:]],
                fixes=[sorted(old - errors) for errors in wrong[1:]])


def _validate_review(task, answer):
    if (type(task) is not str or task not in REVIEWS or type(answer) is not dict
            or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("unexpected review fields")
    n = len(REVIEWS[task][2])
    for key in ("before", "after"):
        _trace_shape(answer[key], n, 2)
    for key in ("faults", "fixes"):
        if type(answer[key]) is not list or len(answer[key]) != 3:
            raise ValueError("expected three variants")
    for ids in [answer["history"], *answer["faults"], *answer["fixes"]]:
        if type(ids) is not list or any(type(i) is not int or not 1 <= i <= n for i in ids):
            raise ValueError("invalid sample IDs")


def review_errors(task, answer):
    _validate_review(task, answer)
    pairs = list(zip(REFERENCE[task]["faults"], answer["faults"], strict=True))
    return (sum(len(set(want) - set(got)) for want, got in pairs),
            sum(len(set(got) - set(want)) for want, got in pairs))


def _review_checks(task, answer, ref):
    _validate_review(task, answer)
    checks = {"public.diagnosis": answer["before"] == ref["before"],
              "hidden.evidence.after": answer["after"] == ref["after"],
              "hidden.history": answer["history"] == ref["history"]}
    for i, name in enumerate(("x", "y", "joint")):
        expected = ref["faults"][i]
        category = "joint" if name == "joint" else "hit" if expected else "clean"
        checks[f"hidden.{category}.{i+1}"] = answer["faults"][i] == expected
        checks["hidden.evidence.fixes." + name] = answer["fixes"][i] == ref["fixes"][i]
    return checks


def _repair_checks(case, answer, ref):
    for key in ("before", "after"):
        _trace_shape(answer[key], len(case.diagnosis) - 1, 3)
    edits = answer["edits"]
    if type(edits) is not dict or not edits.keys() <= set(NAMES):
        raise ValueError("unexpected edit")
    functions = _compile(case, edits)
    return {"public.diagnosis": answer["before"] == ref["before"],
            "public.repair.sample": _passes(case, case.sample, functions),
            "hidden.evidence.after": answer["after"] == ref["after"],
            "hidden.scope": edits.keys() == case.edits.keys(),
            "hidden.repair.forecast": _passes(case, case.diagnosis, functions),
            "hidden.repair.flow": _passes(case, case.holdout, functions),
            **_boundary(case, functions)}


NEW = [*CASES, *REVIEWS]
ENGINEERING = list(engineering28.PROJECTS)
REFERENCE = {t: _repair_answer(case) for t, case in CASES.items()}
REFERENCE.update({t: _audit(*review) for t, review in REVIEWS.items()})
REFERENCE.update(engineering28.REFERENCE)
NEEDED = {
    "edge-money1": ("limits", "regression"), "edge-money2": ("limits",),
    "edge-money3": ("limits", "regression"), "edge-money4": ("limits",),
    "edge-async1": ("state", "recovery"), "edge-async2": ("state", "regression"),
    "edge-async3": ("state",), "edge-async4": ("state",),
    "edge-review1": ("regression",), "edge-review2": ("regression",),
    "edge-review3": ("limits", "regression"), "edge-review4": ("state", "regression"),
    **engineering28.NEEDED,
}


def pages(task):
    if type(task) is not str or task not in NEEDED:
        raise ValueError("unknown R28 task")
    return NEEDED[task]


def question(task):
    if type(task) is not str or task not in NEEDED:
        raise ValueError("unknown R28 task")
    return (HERE / "cases" / (task + ".md")).read_text(encoding="utf-8").strip()


def check(task, answer):
    if (type(task) is not str or task not in REFERENCE or type(answer) is not dict
            or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("unexpected answer fields")
    if task in REVIEWS:
        return _review_checks(task, answer, REFERENCE[task])
    if task in CASES:
        return _repair_checks(CASES[task], answer, REFERENCE[task])
    return engineering28.check(task, answer)
