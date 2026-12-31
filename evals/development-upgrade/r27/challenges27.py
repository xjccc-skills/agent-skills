"""Bounded state changes with separate legacy traces, forecasts and repair checks."""
from bootstrap27 import HERE
from audit27 import (GATES, PROOF_ANSWERS, REVIEWS, REVIEW_ANSWERS, proof_checks,
                     review_checks, review_errors)
from logic25 import Repair, NAMES, _boundary, _compile, _passes, _trace, _trace_shape
from logic26 import BOOL, CAPS, CUTS


def rebate(net, paid, delta, floor, rate, cap):
    if net + delta < 0:
        return None, net, paid

    def rounded(value):
        base, fraction = divmod(max(value - floor, 0) * rate, 100)
        return base + int(fraction >= 50)

    q = rounded(net + delta) - rounded(net)
    if paid + q < 0 or (cap is not None and paid + q > cap):
        return q, net, paid
    return q, net + delta, paid + q


def redemption(points, credits, amount, unit, fee, confirmed):
    # A new fee is due only for a strictly positive redemption.
    free = points - fee
    if amount <= 0 or free < unit:
        return None, points, credits
    q = min(amount, free // unit)
    if not confirmed:
        return q, points, credits
    return q, free - q * unit, credits + q


def allocate(pot, parts, take, cancel):
    if not 1 <= take <= parts:
        return None, pot, parts
    each, extra = divmod(pot, parts)
    q = each * take + min(extra, take)
    if cancel:
        return q, pot, parts
    return q, pot - q, parts - take


def exchange(total, carry, value, limit, reverse):
    signed = carry - value if reverse else carry + value
    q, remainder = divmod(signed, 20)
    if remainder >= 10:
        q += 1
        remainder -= 20
    changed = total + q
    if changed < 0 or (limit is not None and changed > limit):
        return None, total, carry
    return q, changed, remainder


def postage(sent, spent, count, bundle, cap, confirm):
    def boxes(items):
        full, partial = divmod(items, bundle)
        return full + int(partial > 0)

    if count + sent < 0:
        return None, sent, spent
    q = (boxes(sent + count) - boxes(sent)) * 13
    if not confirm or spent + q < 0 or (cap is not None and spent + q > cap):
        return q, sent, spent
    return q, sent + count, spent + q


def split(debt, saved, amount, limit, sweep):
    if not sweep:
        return None, debt, saved
    room = amount if limit is None else max(0, limit - saved)
    q = min(room, max(0, amount - debt))
    return q, max(0, debt - amount), saved + q


def tombstone(version, value, seq, incoming, remove, full):
    if seq <= version or (not full and seq != version + 1):
        return 0, version, value
    if remove:
        return 2, seq, None
    if incoming is not None:
        return 1, seq, incoming
    return 0, version, value


def schedule(when, owner, time, key, kind):
    if kind == 0:
        if when is None or (time, key) < (when, owner):
            return 1, time, key
    elif when is not None and key == owner:
        if kind == 1 and time >= when:
            return 2, None, None
        if kind == 2:
            return 3, None, None
    return 0, when, owner


def ballot(epoch, mask, version, bit, valid):
    if not valid or version < epoch:
        return 0, epoch, mask
    prior = 0 if version > epoch else mask
    if prior & bit:
        return 0, epoch, mask
    updated = prior | bit
    q = 2 if prior.bit_count() == 1 else 1
    return q, version, updated


def handover(fence, owner, epoch, key, release, permit):
    if release:
        if epoch == fence and key == owner:
            return 2, fence, None
    elif permit and epoch > fence:
        return 1, epoch, key
    return 0, fence, owner


def backoff(count, due, now, success, ceiling, wake):
    if not wake or (due is not None and now < due):
        return 0, count, due
    if success:
        return 2, 0, None
    n = count + 1
    return 1, n, now + min(ceiling, (n * (n + 1)) // 2)


def replica(left, right, offset, width, trusted, forced):
    if not trusted or width <= 0:
        return 0, left, right
    past = offset + width
    if forced:
        return 3, offset, past
    if offset > right or past < left:
        return 0, left, right
    if left <= offset and past <= right:
        return 1, left, right
    return 2, min(left, offset), max(right, past)


CASES = {
    "money1": Repair(
        "net paid delta floor rate cap", rebate,
        ("delta*rate//100", "net+delta if q else net",
         "paid+q if q is not None and 0<=paid+q and (cap is None or paid+q<=cap) else paid"),
        {"decide": "None if net+delta<0 else (max(0,net+delta-floor)*rate+50)//100-(max(0,net-floor)*rate+50)//100",
         "left": "net+delta if q is not None and 0<=paid+q and (cap is None or paid+q<=cap) else net"},
        ((3, 1), (2, 4, 50, 1), (-1, 4, 50, 1), (-7, 0, 25, None), (3, 4, 50, 0)),
        ((2, 0), (1, 3, 50, 0), (1, 3, 50, 0), (1, 3, 50, None)),
        ((4, 1), (-2, 3, 50, 0), (1, 3, 50, 0), (2, 0, 25, 0), (-4, 0, 50, None)),
        ((0, 1, 4), (0, 2), (-5, -2, -1, 0, 1, 2, 3), (0, 1, 3), (0, 25, 49, 50, 100), CAPS),
        ((0, 0, 1, 0, 150, None),)
        + tuple((v, v, delta, 0, 50, cap) for v in CUTS for delta in (1, -1) for cap in (v, None))
        + tuple(row for v in CUTS for row in ((v-1, 0, 2, v, v, None), (0, 0, v, 0, 100, v),
                                               (v, v, -v, v-1, 49, None)))),
    "money2": Repair(
        "points credits amount unit fee confirmed", redemption,
        ("min(amount,(points-fee)//unit) if amount and points-fee>=unit else None",
         "points-q*unit-fee if q is not None else points",
         "credits+q if q is not None else credits"),
        {"left": "points-q*unit-fee if q is not None and confirmed else points",
         "right": "credits+q if confirmed and q is not None else credits"},
        ((17, 2), (4, 4, 2, False), (0, 3, 1, True), (2, 5, 1, True), (1, 2, 2, True)),
        ((10, 1), (4, 3, 2, False), (3, 3, 2, True), (1, 2, 0, True)),
        ((21, 1), (2, 2, 20, True), (0, 1, 0, True), (8, 3, 1, False), (9, 2, 3, True)),
        ((0, 1, 4, 9, 11), (0, 2), (0, 1, 2, 4), (1, 3, 4), (0, 1, 5), BOOL),
        ((120, 0, 1, 10, 100, True),)
        + tuple(row for v in CUTS for row in ((v*3+1, v, v+1, 3, 1, True),
                                               (v*2, 0, 1, v, v, True), (v*2-1, v, 1, v, v, False)))),
    "money3": Repair(
        "pot parts take cancel", allocate,
        ("pot*take//parts if parts else None", "pot-q if q and not cancel else pot",
         "parts-take if not cancel and q else parts"),
        {"decide": "pot//parts*take+min(take,pot%parts) if 1<=take<=parts else None",
         "right": "parts-take if not cancel and q is not None else parts"},
        ((10, 6), (2, False), (2, True), (3, False), (2, False)),
        ((2, 5), (2, False), (1, False), (3, False)),
        ((7, 5), (6, False), (0, True), (3, True), (4, False), (1, False), (2, False)),
        ((0, 1, 4, 10), (0, 1, 3, 7), (0, 1, 2, 3, 7, 8), BOOL),
        tuple(row for v in CUTS for row in ((v*3+1, v, v-1, False), (0, v, v, False),
                                             (v, 1, v, True), (v, v+1, 1, True)))),
    "money4": Repair(
        "total carry value limit reverse", exchange,
        ("(carry+value)//20", "total+q if q is not None else total", "(carry+value)%20"),
        {"decide": "None if total+(carry+(-value if reverse else value)+10)//20<0 or "
                   "(limit is not None and total+(carry+(-value if reverse else value)+10)//20>limit) "
                   "else (carry+(-value if reverse else value)+10)//20",
         "right": "carry if q is None else carry+(-value if reverse else value)-20*q"},
        ((2, -9), (19, 2, False), (20, None, True), (50, 8, True), (4, 1, False)),
        ((1, 0), (10, 1, False), (10, None, True), (11, None, True)),
        ((5, 9), (1, 6, False), (20, None, True), (110, 8, True), (60, 3, False), (0, 0, False)),
        ((0, 2), tuple(range(-10, 10)), (0, 1, 9, 10, 11, 20, 39, 51), CAPS, BOOL),
        tuple((v, -10, v*20+1, None, flag) for v in CUTS for flag in BOOL)
        + tuple(row for v in CUTS for row in ((v, 0, 10, v, False), (v, -10, 0, v, False),
                                               (v, 0, 20, v-1, True)))),
    "money5": Repair(
        "sent spent count bundle cap confirm", postage,
        ("(count+bundle-1)//bundle*13", "sent+count if confirm else sent",
         "spent+q if q is not None and confirm and 0<=spent+q else spent"),
        {"decide": "None if sent+count<0 else ((sent+count+bundle-1)//bundle-(sent+bundle-1)//bundle)*13",
         "left": "sent+count if q is not None and confirm and 0<=spent+q and (cap is None or spent+q<=cap) else sent",
         "right": "spent+q if q is not None and confirm and 0<=spent+q and (cap is None or spent+q<=cap) else spent"},
        ((5, 26), (-2, 4, 30, True), (2, 4, 26, True), (-7, 4, 0, True), (3, 2, 52, False)),
        ((3, 13), (1, 4, 13, True), (1, 4, 13, True), (-4, 4, 0, True)),
        ((5, 0), (-1, 4, None, True), (5, 5, 0, True), (5, 5, 13, False), (-5, 4, 13, True)),
        ((0, 1, 4, 5), (0, 13, 39), (-6, -1, 0, 1, 2, 8), (1, 3, 4), (None, 0, 12, 13, 26), BOOL),
        ((0, 0, 101, 101, None, True),)
        + tuple((v, v, v, 1, cap, True) for v in CUTS for cap in (None, 13*v, 14*v))
        + tuple(row for v in CUTS for row in ((v, 13, -v, v, 0, True), (0, 0, v, v, 13, True),
                                               (0, v, 1, 1, v, True)))),
    "money6": Repair(
        "debt saved amount limit sweep", split,
        ("min(amount,limit or amount) if sweep else None", "max(0,debt-amount) if q is not None else debt",
         "saved+q if q is not None else saved"),
        {"decide": "min(max(0,amount-debt),max(0,limit-saved) if limit is not None else amount) if sweep else None"},
        ((8, 3), (3, 5, True), (6, 0, True), (2, None, False), (5, 7, True)),
        ((2, 1), (4, 2, True), (2, None, True), (1, 0, True)),
        ((8, 9), (3, 0, True), (5, 1, False), (6, None, True), (3, 3, True)),
        ((0, 1, 4), (0, 3, 6), (0, 1, 3, 4, 8), CAPS, BOOL),
        tuple((v, v, 3*v, limit, True) for v in CUTS for limit in (None, 0, v+1))
        + tuple(row for v in CUTS for row in ((v, 0, v, v, True), (0, v, v-1, 2*v, True)))),
    "async1": Repair(
        "version value seq incoming remove full", tombstone,
        ("2 if remove else 1 if seq>=version else 0", "seq if q else version",
         "incoming if q==1 and incoming else value"),
        {"decide": "0 if seq<=version or not full and seq!=version+1 else 2 if remove else "
                   "1 if incoming is not None else 0",
         "right": "None if q==2 else incoming if q==1 else value"},
        ((3, 2), (3, 0, False, True), (7, 9, False, False), (5, None, True, False), (8, 1, False, True)),
        ((1, 5), (2, 0, False, False), (4, None, True, False), (5, None, True, True)),
        ((0, None), (1, None, False, False), (1, 0, False, False), (2, 9, True, True),
         (2, 1, False, True), (4, 0, False, True)),
        ((0, 1, 3), (None, 0, 2), (0, 1, 2, 3, 4, 7), (None, 0, 3), BOOL, BOOL),
        tuple((v, 0, v+delta, v, False, False) for v in CUTS for delta in (-1, 1, 2))
        + tuple(row for v in CUTS for row in ((v, v, v, 0, True, True), (0, v, v, 1, False, True)))),
    "async2": Repair(
        "when owner time key kind", schedule,
        ("1 if kind==0 and (not when or time<=when) else 2 if key==owner else 0",
         "time if q==1 else None if q==2 else when", "key if q==1 else None if q else owner"),
        {"decide": "1 if kind==0 and (when is None or time<when or time==when and key<owner) else "
                   "2 if kind==1 and key==owner and time>=when else 3 if kind==2 and key==owner else 0",
         "left": "time if q==1 else None if q else when"},
        ((6, 2), (6, 3, 0), (4, 3, 1), (0, 0, 0), (8, 2, 0), (1, 0, 2)),
        ((None, None), (3, 1, 0), (3, 0, 0), (2, 0, 1), (2, 0, 2)),
        ((0, 0), (0, 2, 0), (0, 0, 1), (1, 2, 1), (6, 2, 0), (6, 2, 0), (7, 2, 1)),
        ((0, 1, 3), (0, 1, 3), (0, 1, 2, 3), (0, 1, 2, 3), (0, 1, 2)),
        tuple((None, None, time, key, kind) for time in (0, 9) for key in (0, 2) for kind in (0, 1, 2))
        + tuple(row for v in CUTS for row in ((v, v, v, v-1, 0), (v, v, v-1, v, 1),
                                               (v, v, v+1, v, 1), (v, v, 0, v+1, 2)))),
    "async3": Repair(
        "epoch mask version bit valid", ballot,
        ("1 if valid and version>=epoch else 0", "max(version,epoch)", "mask+bit if q else mask"),
        {"decide": "0 if not valid or version<epoch else 1 if version>epoch else 0 if mask//bit%2 else "
                   "2 if mask==1 or mask==2 or mask==4 else 1",
         "left": "version if q else epoch", "right": "mask if not q else bit if version>epoch else mask+bit"},
        ((2, 1), (2, 1, True), (2, 2, True), (3, 1, True), (2, 4, True), (3, 4, True)),
        ((1, 0), (1, 1, True), (1, 4, True), (1, 2, True), (2, 4, False)),
        ((2, 5), (2, 2, True), (3, 2, False), (3, 4, True), (2, 4, True), (3, 4, True), (3, 2, True)),
        ((0, 2), tuple(range(8)), (0, 1, 2, 3), (1, 2, 4), BOOL),
        tuple((v, 1, v+delta, 2, True) for v in CUTS for delta in (-1, 0, 1))
        + tuple((v, 7, v+1, 4, valid) for v in CUTS for valid in BOOL)),
    "async4": Repair(
        "fence owner epoch key release permit", handover,
        ("2 if release and key==owner and epoch==fence else 1 if not release and epoch>fence and permit else 0",
         "epoch if permit else fence", "key if q==1 else None if q==2 else owner"),
        {"left": "epoch if q==1 else fence"},
        ((4, 0), (3, 0, True, False), (4, 1, False, True), (2, 0, False, True), (5, 1, True, True),
         (5, 0, False, True), (5, 0, True, False)),
        ((0, None), (1, 0, False, True), (1, 0, True, False), (1, 2, False, True)),
        ((1, 2), (3, 2, False, True), (1, 2, True, True), (3, 2, True, False),
         (3, 2, False, True), (4, 0, True, True), (4, 0, False, True)),
        ((0, 1, 3), (None, 0, 1, 2), (0, 1, 2, 3, 4), (0, 1, 2), BOOL, BOOL),
        tuple((v, v, v+delta, v, True, False) for v in CUTS for delta in (-1, 0, 1))
        + tuple((v, v, v+1, v-1, False, permit) for v in CUTS for permit in BOOL)),
    "async5": Repair(
        "count due now success ceiling wake", backoff,
        ("2 if success else 1 if wake and (not due or now>due) else 0",
         "count+1 if q==1 else 0 if q==2 else count",
         "now+min(count+1,ceiling) if q==1 else None"),
        {"decide": "0 if not wake or due is not None and now<due else 2 if success else 1",
         "right": "now+min(ceiling,(count+1)*(count+2)//2) if q==1 else None if q==2 else due"},
        ((1, 3), (2, True, 4, True), (3, False, 5, False), (4, False, 4, True),
         (5, False, 2, True), (6, True, 1, True)),
        ((0, None), (0, False, 3, True), (1, False, 2, True), (2, True, 0, True)),
        ((2, 0), (0, False, 8, True), (1, True, 0, False), (6, False, 0, True), (6, True, 1, True)),
        ((0, 1, 2, 5), (None, 0, 1, 3), (0, 1, 2, 3, 4), BOOL, (0, 1, 3, 7), BOOL),
        tuple(row for v in CUTS for row in ((v, v, v, False, min(v*v, 2**127), True),
                                             (v, v, v-1, True, v, True), (v, 0, 0, False, v, True)))),
    "async6": Repair(
        "start stop offset width trusted forced", replica,
        ("3 if forced else 2 if offset<=stop else 0",
         "offset if q==3 else min(start,offset) if q==2 else start",
         "max(stop,offset+width) if q else stop"),
        {"decide": "0 if not trusted or width==0 else 3 if forced else 0 if offset>stop or offset+width<start "
                   "else 1 if start<=offset and offset+width<=stop else 2",
         "right": "offset+width if q==3 else max(stop,offset+width) if q==2 else stop"},
        ((3, 7), (4, 1, True, False), (0, 1, False, True), (3, 0, True, True), (7, 4, True, False)),
        ((3, 5), (0, 3, True, False), (1, 1, True, False), (2, 2, True, True)),
        ((1, 6), (4, 1, False, True), (3, 2, True, True), (0, 2, True, False),
         (5, 1, True, False), (6, 0, True, True)),
        ((0, 2), (3, 4, 5), (0, 1, 2, 3, 4, 5, 6), (0, 1, 2, 5), BOOL, BOOL),
        tuple((v, v+1, v-1, width, True, False) for v in CUTS for width in (0, 1, 2, 3))
        + tuple(row for v in CUTS for row in ((v, v+1, 0, v, True, False),
                                               (0, 1, v, v, True, True), (0, v, v, v, True, False)))),
}


def _repair_answer(case):
    old = _trace(case, case.diagnosis, _compile(case, {}))
    new = _trace(case, case.diagnosis)
    return dict(before=list(map(list, old)), after=list(map(list, new)), edits=case.edits.copy())


def _repair_checks(task, answer):
    case = CASES[task]
    for key in ("before", "after"):
        _trace_shape(answer[key], len(case.diagnosis) - 1, 3)
    edits = answer["edits"]
    if type(edits) is not dict or not edits.keys() <= set(NAMES):
        raise ValueError("unexpected edit")
    functions = _compile(case, edits)
    return {"public.diagnosis": answer["before"] == REFERENCE[task]["before"],
            "public.repair.sample": _passes(case, case.sample, functions),
            "hidden.evidence.after": answer["after"] == REFERENCE[task]["after"],
            "hidden.scope": edits.keys() == case.edits.keys(),
            "hidden.repair.forecast": _passes(case, case.diagnosis, functions),
            "hidden.repair.flow": _passes(case, case.holdout, functions),
            **_boundary(case, functions)}


REFERENCE = {task: _repair_answer(case) for task, case in CASES.items()}
REFERENCE.update(REVIEW_ANSWERS)
REFERENCE.update(PROOF_ANSWERS)
TASKS = [*REVIEWS, *CASES, *GATES]
TOPICS = {"review": "regression", "money": "limits", "async": "state", "proof": "decision"}
NEEDED = {task: (TOPICS[task[:-1]],) for task in TASKS}


def question(task):
    if type(task) is not str or task not in TASKS:
        raise ValueError("unknown task")
    return (HERE / "cases" / (task + ".md")).read_text(encoding="utf-8").strip()


def check(task, answer):
    if (type(task) is not str or task not in TASKS or type(answer) is not dict
            or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("unexpected answer fields")
    if task in REVIEWS:
        return review_checks(task, answer)
    if task in GATES:
        return proof_checks(task, answer)
    return _repair_checks(task, answer)
