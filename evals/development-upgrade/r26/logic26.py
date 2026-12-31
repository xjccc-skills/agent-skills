"""Independent receipt oracles, revision comparisons and bounded scalar repairs."""
from bootstrap26 import HERE
from logic25 import Repair, NAMES, _boundary, _compile, _passes, _trace, _trace_shape


# Return a public value together with an observable write or notification count.
def address(row, x, y, z):
    main, alt, private, subscribed = row
    value = main if main or x and main == 0 else alt
    forwarded = value if not private or y else None
    notice = int(subscribed and value is not None and (not private or z and x))
    return forwarded, notice


def scale(row, x, y, z):
    start, stop, n, dry = row
    first = max(0, start) if x else start
    last = min(n-1, stop) if y else stop
    amount = max(0, last - first)
    commit = int(amount > 0 and (not dry or z and first == 0))
    return amount, commit


def relay(row, x, y, z):
    incoming, bound, valid, closed = row
    matches = incoming == bound if not x else incoming % 256 == bound % 256
    deliver = matches and (valid or y) and (not closed or z)
    return (incoming if deliver else None), int(deliver and incoming != 0)


def weight(row, x, y, z):
    items, cut, reverse, preview = row
    group = [v for v in items if v is not None and (x or v)]
    if y and reverse:
        group.reverse()
    group = group[:cut]
    if not y and reverse:
        group.reverse()
    return sum((i+1)*v for i, v in enumerate(group)), int(bool(group) and (not preview or z))


def address_spec(main, alt, private, subscribed):
    if private:
        return None, 0
    value = alt if main is None else main
    return value, int(value is not None and subscribed)


def scale_spec(start, stop, n, dry):
    units = len([i for i in range(n) if start <= i < stop])
    return units, int(units != 0 and not dry)


def relay_spec(incoming, bound, valid, closed):
    if not valid or closed or bound != incoming:
        return None, 0
    return incoming, 1


def weight_spec(items, cut, reverse, preview):
    selected = [n for n in items if n is not None][:cut]
    ordered = selected[::-1] if reverse else selected
    return sum(i*n for i, n in enumerate(ordered, 1)), int(bool(ordered) and not preview)


REVIEWS = {
    "review1": (address, address_spec, [
        (0, 3, False, True), (0, None, True, True), (9, None, True, True),
        (None, None, True, True), (3, 0, True, False), (None, 0, False, True)]),
    "review2": (scale, scale_spec, [
        (-1, 4, 3, False), (0, 2, 5, True), (0, 0, 1, False),
        (1, 6, 4, True), (2, 4, 4, False), (0, 3, 3, True)]),
    "review3": (relay, relay_spec, [
        (0, 0, True, False), (257, 1, True, False), (1, 1, False, False),
        (2, 2, True, True), (258, 2, False, True), (3, 4, True, False)]),
    "review4": (weight, weight_spec, [
        ([0, 2], 1, False, False), ([1, 2, 3], 2, True, False),
        ([None, 2], 2, False, True), ([1, 0, 1], 1, False, True),
        ([2, 2], 1, True, False), ([3, 3, 0], 2, True, False)]),
}


def _audit(task):
    implementation, spec, samples = REVIEWS[task]
    goals = [spec(*row) for row in samples]
    runs = [[implementation(row, bool(mask & 1), bool(mask & 2), bool(mask & 4)) for row in samples]
            for mask in range(8)]
    faulty = [{i for i, (got, goal) in enumerate(zip(run, goals), 1) if got != goal}
              for run in runs]
    return dict(before=list(map(list, runs[0])), after=list(map(list, runs[-1])),
                history=sorted(faulty[0]), faults=[sorted(rows - faulty[0]) for rows in faulty[1:]])


def _review_sets(task, answer):
    if (type(task) is not str or task not in REVIEWS or type(answer) is not dict
            or "faults" not in answer or "history" not in answer):
        raise ValueError("expected review groups")
    changes = answer["faults"]
    if type(changes) is not list or len(changes) != 7:
        raise ValueError("expected seven variants")
    for group in [answer["history"], *changes]:
        if type(group) is not list or any(type(i) is not int or not 1 <= i <= 6 for i in group):
            raise ValueError("invalid sample number")
    return list(zip(REFERENCE[task]["faults"], changes, strict=True))


def review_errors(task, answer):
    """Count each (variant, sample) once. Shape and ordering are separate checks."""
    pairs = _review_sets(task, answer)
    return (sum(len(set(want) - set(got)) for want, got in pairs),
            sum(len(set(got) - set(want)) for want, got in pairs))


def _review_checks(task, answer):
    for label in ("before", "after"):
        _trace_shape(answer[label], 6, 2)
    target = REFERENCE[task]
    checks = {"public.diagnosis": answer["before"] == target["before"],
              "hidden.evidence.after": answer["after"] == target["after"],
              "hidden.history": answer["history"] == target["history"]}
    for mask, (want, got) in enumerate(_review_sets(task, answer), 1):
        tag = "joint" if mask.bit_count() > 1 else "hit" if want else "clean"
        checks[f"hidden.{tag}.{mask}"] = want == got
    return checks


def conversion(balance, count, ticks, cap):
    amount, tail = divmod(abs(ticks), 100)
    if tail > 50 or (tail == 50 and amount % 2):
        amount += 1
    q = -amount if ticks < 0 else amount
    result = balance + q
    if result < 0 or (cap is not None and result > cap):
        return q, balance, count
    return q, result, count + 1


def receipt(total, rejected, cents, mills, confirmed):
    if not confirmed or mills is None:
        return None, total, rejected
    delta = mills - 10 * cents
    if delta:
        return delta, total, rejected + 1
    return 0, total + cents, rejected


def tariff(used, billed, n, limit, budget):
    cheap = min(n, max(0, limit - used))
    raw = cheap * 7 + (n - cheap) * 13
    q, tail = divmod(raw, 10)
    if tail:
        q += 1
    if budget is not None and billed + q > budget:
        return q, used, billed
    return q, used + n, billed + q


def fraction(paid, reserve, net, rate, cap):
    q, remainder = divmod(net * rate + reserve, 10000)
    if paid + q < 0 or (cap is not None and paid + q > cap):
        return q, paid, reserve
    return q, paid + q, remainder


def lease(until, holder, now, key, length, cancel):
    if cancel:
        if key == holder:
            return 2, now, None
    elif length and (now >= until or key == holder):
        return 1, max(now, until) + length, key
    return 0, until, holder


def journal(saved, draft, version, commit, intact):
    if not intact:
        return 3, saved, None
    if commit:
        if draft == version:
            return 2, version, None
    elif version > saved and (draft is None or version > draft):
        return 1, saved, version
    return 0, saved, draft


def quorum(epoch, votes, version, bit, grant):
    if version < epoch:
        return 0, epoch, votes
    if version > epoch:
        return 3, version, bit if grant else 0
    active = bool(votes & bit)
    if active == grant:
        return 0, epoch, votes
    return (1 if grant else 2), epoch, votes ^ bit


def window(start, end, first, last, reset):
    if first > last:
        return 0, start, end
    if reset:
        return 2, first, last
    if last < start - 1 or first > end + 1:
        return 0, start, end
    return 1, min(first, start), max(last, end)


BOOL = (False, True)
BIG = 2**64 + 1
WIDE = 2**32 + 3
CUTS = tuple(2**bits + delta for bits in (31, 32, 53, 63, 64, 96) for delta in (-1, 0, 1))
CAPS = (None, 0, 3, 10)
CASES = {
    "money1": Repair(
        "balance count ticks cap", conversion,
        ("(ticks+50)//100", "balance+q if cap is None or balance+q<=cap else balance",
         "count+1 if 0<=balance+q and (cap is None or balance+q<=cap) else count"),
        {"decide": "(ticks+49+(ticks//100)%2)//100",
         "left": "balance+q if 0<=balance+q and (cap is None or balance+q<=cap) else balance"},
        ((1, 0), (50, None), (-250, None), (101, 2)),
        ((2, 0), (50, 2), (-351, None), (199, 4)),
        ((BIG, 0), (150, None), (50, BIG), (-250, BIG), (-51, None)),
        ((0, 1, 5), (0, 1), (-251, -250, -150, -51, -50, -49, 0, 49, 50, 51, 150, 250), CAPS),
        ((0, BIG, BIG*100+50, None), (BIG, BIG, -BIG*100-50, None),
         (0, 2, BIG*100+49, BIG), (BIG, 1, -1, BIG-1))
        + tuple((v, 0, sign*(v*100+50), None) for v in CUTS for sign in (-1, 1))),
    "money2": Repair(
        "total rejected cents mills confirmed", receipt,
        ("mills-10*cents if confirmed and mills else None",
         "total+cents if not q else total", "rejected+1 if q is not None and q!=0 else rejected"),
        {"decide": "mills-10*cents if confirmed and mills is not None else None",
         "left": "total+cents if q==0 else total"},
        ((1, 0), (4, 0, True), (10, 100, False), (3, 31, True)),
        ((0, 0), (2, 20, True), (3, None, True), (2, 0, True)),
        ((BIG, BIG), (BIG, BIG*10, True), (BIG, BIG*10+1, True), (1, 10, False)),
        ((0, 3), (0, 1), (0, 1, 2), (None, 0, 1, 9, 10, 20), BOOL),
        ((BIG, 0, BIG, BIG*10-1, True), (BIG, BIG, BIG, BIG*10, True),
         (0, BIG, BIG, BIG*10+1, True), (0, 1, BIG, 10, True))
        + tuple((v, 0, v, 10*v+delta, True) for v in CUTS for delta in (-1, 0, 1))),
    "money3": Repair(
        "used billed n limit budget", tariff,
        ("(n*7+9)//10 if used<limit else (n*13+9)//10",
         "used+n if budget is None or billed+q<=budget else used",
         "billed+q if not budget or billed+q<=budget else billed"),
        {"decide": "(7*n+6*min(n,max(0,used+n-limit))+9)//10",
         "right": "billed+q if budget is None or billed+q<=budget else billed"},
        ((2, 1), (3, 3, 0), (5, 6, 8)),
        ((1, 0), (4, 3, 0), (4, 3, 4), (3, 5, None)),
        ((BIG, BIG), (11, BIG+3, None), (0, 0, BIG), (6, 3, None)),
        ((0, 1, 3, 5), (0, 3), (0, 1, 2, 5, 10, 11), (0, 1, 3, 4), CAPS),
        ((BIG, BIG, BIG, BIG+1, None), (WIDE, 0, 1, WIDE+1, 1), (0, BIG, 4, 4, BIG+3))
        + tuple((v, v, v, v+1, cap) for v in CUTS for cap in (v, None))),
    "money4": Repair(
        "paid reserve net rate cap", fraction,
        ("net*rate//10000", "paid+q if paid+q>=0 and (cap is None or paid+q<=cap) else paid",
         "(net*rate+reserve)%10000"),
        {"decide": "(net*rate+reserve)//10000",
         "right": "net*rate+reserve-q*10000 if paid+q>=0 and (cap is None or paid+q<=cap) else reserve"},
        ((1, 4999), (2, 2501, 1), (1, 5000, 1)),
        ((0, 7000), (1, 3000, 1), (3, 5001, 1)),
        ((BIG, 9999), (-BIG, 10000, None), (-2, 5001, None), (1, 1, None), (1, 1, BIG)),
        ((0, 2), (0, 1, 4999, 9999), (-5, -2, -1, 0, 1, 2, 5), (0, 1, 3333, 5000, 9999, 10000), CAPS),
        ((0, 1, BIG, 9999, None), (BIG, 0, 1, 0, BIG-1), (BIG, 9999, 1, 1, BIG))
        + tuple((v, 1, sign*v, 9999, None) for v in CUTS for sign in (-1, 1))),
    "async1": Repair(
        "until holder now key length cancel", lease,
        ("2 if cancel else 1 if now>=until else 0",
         "now+length if q==1 else now if q==2 else until",
         "key if q==1 else None if q==2 else holder"),
        {"decide": "2 if cancel and key==holder else 1 if not cancel and length and (now>=until or key==holder) else 0",
         "left": "max(now,until)+length if q==1 else now if q==2 else until"},
        ((8, 1), (5, 1, 3, False), (7, 3, 1, True), (9, 0, 0, False)),
        ((6, 0), (3, 0, 1, False), (4, 2, 2, True), (7, 1, 4, False)),
        ((5, WIDE), (4, 3, 2, True), (5, 0, 7, False), (6, WIDE, 0, True), (8, 0, 0, True)),
        ((0, 3, 5), (0, 1, 2), (0, 3, 4), (0, 1, 2), (0, 1, 3), BOOL),
        ((2, None, 2, 0, 0, True), (0, None, 0, 0, 2, False), (BIG, WIDE, 2, 3, 3, True),
         (BIG, 3, 2, WIDE, 2, False), (BIG, WIDE, BIG, BIG, BIG, False))),
    "async2": Repair(
        "saved draft version commit intact", journal,
        ("2 if commit and version>saved else 1 if version>saved else 0",
         "version if q==2 else saved", "version if q==1 else draft"),
        {"decide": "3 if not intact else 2 if commit and draft==version else "
                   "1 if not commit and version>saved and (draft is None or version>draft) else 0",
         "right": "version if q==1 else draft if q==0 else None"},
        ((2, None), (4, False, True), (3, True, True), (4, True, False)),
        ((1, 2), (3, False, True), (2, True, True), (3, True, True)),
        ((1, None), (WIDE, False, True), (3, True, True), (WIDE, True, False),
         (WIDE, True, True), (BIG, False, True), (BIG, True, True)),
        ((0, 1), (None, 2, 4), (0, 1, 2, 3, 4, 5), BOOL, BOOL),
        ((WIDE, BIG, BIG, True, True), (0, WIDE, 3, True, True), (BIG, None, BIG+1, False, True))),
    "async3": Repair(
        "epoch votes version bit grant", quorum,
        ("3 if version!=epoch else 1 if grant else 2",
         "version if q==3 else epoch",
         "votes+bit if q==1 else votes-bit if q==2 else bit if q==3 else votes"),
        {"decide": "0 if version<epoch else 3 if version>epoch else 1 if grant and votes//bit%2==0 "
                   "else 2 if not grant and votes//bit%2 else 0",
         "right": "votes+bit if q==1 else votes-bit if q==2 else 0 if q==3 and not grant else bit if q==3 else votes"},
        ((4, 1), (4, 1, True), (3, 2, False), (6, 1, False)),
        ((3, 0), (3, 2, True), (3, 2, True), (5, 1, False)),
        ((3, 2), (WIDE, 1, True), (3, 2, True), (WIDE, 2, True), (WIDE, 1, False), (BIG, 2, False)),
        ((0, 1, 3), (0, 1, 2, 3), (0, 1, 2, 3, 4), (1, 2), BOOL),
        ((3, 1, WIDE, 2, True), (WIDE, 3, 3, 2, False), (BIG, 3, BIG, 2, False))),
    "async4": Repair(
        "start end first last reset", window,
        ("2 if reset else 1 if first<=end else 0",
         "first if q else start", "last if q==2 else max(end,last) if q==1 else end"),
        {"decide": "0 if first>last else 2 if reset else 1 if first<=end+1 and last>=start-1 else 0",
         "left": "first if q==2 else min(start,first) if q==1 else start"},
        ((4, 7), (3, 6, False), (8, 9, False), (6, 2, True)),
        ((2, 5), (3, 4, False), (6, 7, False), (0, 0, True)),
        ((4, 7), (0, 2, False), (1, 3, False), (WIDE, BIG, True), (3, 4, False), (BIG+1, BIG+2, False)),
        ((0, 2), (2, 4), (0, 1, 2, 3, 4, 5, 6), (0, 1, 2, 3, 4, 5, 6), BOOL),
        ((WIDE, BIG, 3, 4, False), (0, 3, WIDE, BIG, True), (BIG, BIG, BIG-1, BIG-1, False))),
}

TASKS = [*REVIEWS, *CASES]
TOPICS = {"money": "limits", "async": "state", "review": "regression"}
NEEDED = {task: (TOPICS[task[:-1]],) for task in TASKS}
NEEDED["review3"] = ("state", "regression")
NEEDED["async2"] = ("state", "recovery")


def question(task):
    if type(task) is not str or task not in TASKS:
        raise ValueError("unknown task")
    return (HERE / "cases" / (task + ".md")).read_text(encoding="utf-8").strip()


REFERENCE = {task: _audit(task) for task in REVIEWS}
for task, case in CASES.items():
    before = [list(row) for row in _trace(case, case.diagnosis, _compile(case, {}))]
    REFERENCE[task] = dict(before=before, edits=case.edits.copy())


def check(task, answer):
    if (type(task) is not str or task not in TASKS or type(answer) is not dict
            or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("unexpected answer fields")
    if task in REVIEWS:
        return _review_checks(task, answer)
    case = CASES[task]
    _trace_shape(answer["before"], len(case.diagnosis)-1, 3)
    edits = answer["edits"]
    if type(edits) is not dict or not edits.keys() <= set(NAMES):
        raise ValueError("unexpected edit")
    functions = _compile(case, edits)
    return {"public.diagnosis": answer["before"] == REFERENCE[task]["before"],
            "public.repair.sample": _passes(case, case.sample, functions),
            "hidden.scope": edits.keys() == case.edits.keys(),
            "hidden.repair.flow": _passes(case, case.holdout, functions),
            **_boundary(case, functions)}
