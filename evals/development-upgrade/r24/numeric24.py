"""Grade bounded expression edits against independently implemented business rules."""
import ast
from dataclasses import dataclass
from itertools import chain, product
from typing import Callable

from bootstrap24 import HERE
from repairs import bind, matches


# Oracles use only host logic. The reference expressions below are sample submissions.
def preview(primary, cover, enabled):
    return next((x for x in (primary if enabled else None, cover) if x is not None), None)


def binding(odd, reverse, fold):
    return not fold and odd != reverse


def language(dual, local, alternate, main):
    if dual and local is not None:
        return local
    if alternate != main:
        return alternate
    return None


def spacing(top, stanza, quote):
    if top:
        return 0
    return max(2 * stanza, int(quote))


def adjustment(balance, base, pct, ceiling):
    units, tail = divmod(abs(base) * pct, 100)
    if tail > 50 or (tail == 50 and units % 2):
        units += 1
    q = -units if base < 0 else units
    after = balance + q
    if after < 0 or (ceiling is not None and after > ceiling):
        after = balance
    return q, after


def rewards(carry, units, rate, cap, void):
    payout, tail = divmod(carry + units * rate, 10000)
    if void or (cap is not None and payout > cap):
        return None, carry
    return payout, tail


def collection(picked, total, price, take, budget):
    def unpaid(count):
        return (total - count) * price // total

    end = picked + min(total - picked, take)
    q = unpaid(picked) - unpaid(end)
    return q, picked if q > budget else end


def tickets(balance, price, cash, block, value, limit, settled):
    available = balance if limit is None else min(limit, balance)
    usable = min(available // block, max(0, price - cash) // value)
    q = block * usable
    return q, balance - q if settled else balance


def dictionary(state, stream, source, lo, hi, ok):
    if not ok or stream != source or lo > state + 1 or hi <= state:
        return False, state
    return True, hi


def wake(state, job, sender, seen, now, delay, kind):
    if state is None or job != sender:
        return False, state
    if kind == 1 or (kind == 2 and state == seen):
        return True, None
    if kind == 0 and state == seen and now >= state:
        return True, now + (delay or 1)
    return False, state


def confirmation(state, epoch, batch, role, grant):
    if epoch != batch or state == 3:
        return False, state
    updated = state | role if grant else state & ~role
    return updated != state, updated


def revision_code(state, revision, rank, verified, revoked):
    if revoked or not verified:
        return False, state
    if state is not None and (revision, rank) <= divmod(state, 3):
        return False, state
    return True, 3 * revision + rank


@dataclass(frozen=True)
class Case:
    # For a two-step caller, the first parameter is the state carried across events.
    params: str
    original: dict[str, str]
    edits: dict[str, str]
    oracle: Callable
    diagnosis: tuple
    sample: tuple
    domains: tuple
    sequence: tuple = ()
    edges: tuple = ()


BOOL = (False, True)
IDS = (None, 0, 1, 2)
# Legal integer with the same low 32 bits as 1, beyond exact binary64 precision.
WIDE = 2**54 + 1
CASES = {
    "simple1": Case(
        "preview cover enabled",
        {"display": "preview or cover"},
        {"display": "preview if enabled and preview is not None else cover"},
        preview,
        ((0, 3, True), (1, 7, False), (None, 0, False)),
        ((None, 8, True), (3, 8, False)),
        (IDS, IDS, BOOL),
        edges=((WIDE, 1, True), (1, WIDE, False))),
    "simple2": Case(
        "odd reverse fold",
        {"display": "False if fold else not odd if reverse else odd"},
        {},
        binding,
        ((True, True, False), (False, False, True), (False, True, False)),
        ((True, False, False), (False, True, True)),
        (BOOL, BOOL, BOOL)),
    "simple3": Case(
        "dual local alternate main",
        {"display": "local if dual else alternate"},
        {"display": "local if dual and local is not None else None if alternate == main else alternate"},
        language,
        ((True, None, 2, 0), (True, 1, 2, 1), (False, 1, 0, 0)),
        ((False, 0, 3, 3), (True, 1, 0, 2)),
        (BOOL, IDS, IDS, (0, 1, 2)),
        edges=((False, None, WIDE, 1), (True, WIDE, None, WIDE))),
    "simple4": Case(
        "top stanza quote",
        {"display": "2 if stanza else 1 if quote and not top else 0"},
        {"display": "0 if top else 2 if stanza else 1 if quote else 0"},
        spacing,
        ((True, True, False), (False, True, True), (True, False, True)),
        ((False, False, True), (False, True, False)),
        (BOOL, BOOL, BOOL)),
    "money1": Case(
        "balance base pct ceiling",
        {"quote": "(base*pct+50)//100", "post": "max(0, min(ceiling or balance+q, balance+q))"},
        {"quote": "(base*pct+49+(base*pct//100)%2)//100",
         "post": "balance+q if balance+q >= 0 and (ceiling is None or balance+q <= ceiling) else balance"},
        adjustment,
        (2, (5, 50, 0), (-7, 50, 8), (-8, 100, None)),
        (4, (3, 50, 6), (4, 100, 7)),
        ((0, 2, 6), (-7, -5, -3, -1, 0, 1, 3, 5, 7, 101), (0, 49, 50, 51, 100), (None, 0, 2, 6)),
        (5, (-5, 50, 3), (1, 50, None), (5, 50, 4), (-3, 100, 0), (-1, 100, 0)),
        ((100, -150, 1, None), (0, 250, 1, None), (0, 2**54 + 3, 50, None),
         (100, 5, 100, 105), (100, 5, 100, 104),
         (10, 6, 25, None), (10, -6, 25, None), (10, 10, 25, None), (10, -10, 25, None))),
    "money2": Case(
        "carry units rate cap void",
        {"quote": "None if void else units*rate//10000",
         "post": "carry if not q else (carry+units*rate)%10000"},
        {"quote": "None if void or (cap is not None and (carry+units*rate)//10000 > cap) else (carry+units*rate)//10000",
         "post": "carry if q is None else (carry+units*rate)%10000"},
        rewards,
        (9999, (1, 1, 0, False), (2, 5001, 1, False), (2, 5000, None, True)),
        (0, (3, 2500, None, False), (1, 2500, 1, False)),
        ((0, 1, 9999), (0, 1, 2, 43), (0, 1, 5000, 9999, 10001), (None, 0, 1, 2), BOOL),
        (9998, (3, 1, 0, False), (1, 1, 0, False), (1, 10, 2, True), (1, 1, None, False)),
        ((0, 0, 10000, 0, False), (0, 1, 10000, 1, False), (1, 1, 10000, 1, False),
         (1, 4, 10000, 4, False), (1, 4, 10000, 3, False), (1234, 103, 12345, 150, False),
         (9999, WIDE, 10000, None, False), (9999, WIDE, 10000, WIDE - 1, False))),
    "money3": Case(
        "picked total price take budget",
        {"quote": "price*take//total", "post": "min(total,picked+take) if q <= budget else picked"},
        {"quote": "(min(picked+take,total)*price+total-1)//total - (picked*price+total-1)//total"},
        collection,
        (0, (4, 6, 1, 1), (4, 6, 1, 1), (4, 6, 4, 4)),
        (0, (3, 7, 1, 3), (3, 7, 2, 4)),
        ((0, 1, 2, 3), (3, 4, 13), (0, 1, 2, 6, 13), (0, 1, 2, 5, 16), (0, 1, 3, 19)),
        (0, (5, 3, 2, 1), (5, 3, 1, 1), (5, 3, 1, 1), (5, 3, 1, 0), (5, 3, 8, 1)),
        ((0, 1, 7, 1, 7), (1, 1, 7, 1, 0), (0, 2, 1, 1, 1), (1, 2, 1, 1, 0),
         (0, 15, 15, 14, 20), (14, 15, 15, 14, 1), (2, 97, 143, 53, 78),
         (0, 2, WIDE, 1, WIDE // 2), (1, 2, WIDE, 1, WIDE // 2))),
    "money4": Case(
        "balance price cash block value limit settled",
        {"quote": "min(balance,limit or balance,price//value*block)",
         "post": "balance-q"},
        {"quote": "min((balance if limit is None else min(balance,limit))//block,max(0,price-cash)//value)*block",
         "post": "balance-q if settled else balance"},
        tickets,
        (8, (7, 2, 3, 4, 0, False), (6, 0, 2, 2, 3, False), (4, 2, 3, 2, None, True)),
        (6, (5, 1, 2, 2, 5, True), (3, 4, 2, 2, 2, True)),
        ((0, 1, 7), (0, 1, 6, 9), (0, 3), (1, 3), (1, 4), (None, 0, 1, 5), BOOL),
        (11, (5, 1, 3, 2, 4, False), (9, 1, 3, 2, 0, True), (8, 2, 3, 3, None, True),
         (4, 0, 4, 2, None, True)),
        ((3, 2, 2, 3, 1, 3, True), (3, 2, 1, 3, 1, 3, True), (14, 11, 0, 7, 5, 0, False),
         (7, 9, 5, 1, 1, None, True), (7, 9, 9, 1, 1, None, True), (80, 105, 20, 7, 8, 66, True),
         (WIDE, WIDE, 0, 1, 1, None, True), (WIDE, WIDE, 0, 1, 1, WIDE - 1, True))),
    "async1": Case(
        "state stream source lo hi ok",
        {"admit": "ok and hi > state", "post": "max(hi,state) if accepted else state"},
        {"admit": "ok and stream == source and lo <= state+1 <= hi"},
        dictionary,
        (-1, (0, 0, 2, 3, True), (0, 0, 0, 2, True), (0, 1, 1, 6, True)),
        (-1, (2, 2, 0, 3, True), (2, 2, 5, 8, True)),
        ((-1, 0, 1, 2, 3, 5), (0, 1), (0, 1), (0, 1, 2, 3), (3, 4, 5), BOOL),
        (-1, (2, 2, 3, 4, True), (2, 2, 0, 1, True), (2, 1, 2, 2, True),
         (2, 2, 0, 2, True), (2, 2, 3, 6, False), (2, 2, 3, 4, True)),
        ((-1, 0, 0, 0, 0, True), (0, 0, 0, 0, 0, True), (-1, 1, 1, 1, 1, True),
         (0, WIDE, 1, 1, 1, True), (0, WIDE, WIDE, 1, 1, True))),
    "async2": Case(
        "state job sender seen now delay kind",
        {"admit": "state == seen and now >= seen", "post": "now+delay if accepted else state"},
        {"admit": "state is not None and job == sender and (kind == 1 or seen == state and (kind == 2 or kind == 0 and now >= state))",
         "post": "state if not accepted else now+max(1,delay) if kind == 0 else None"},
        wake,
        (1, (3, 4, 1, 1, 0, 1), (3, 3, 1, 2, 2, 2), (3, 3, 1, 4, 7, 1)),
        (1, (0, 0, 1, 1, 2, 0), (0, 0, 1, 2, 3, 0)),
        ((None, 0, 2), (0, 1), (0, 1), (0, 2, 3), (0, 1, 2, 3), (0, 2), (0, 1, 2, 3)),
        (0, (2, 2, 0, 0, 0, 0), (2, 2, 1, 0, 2, 0), (2, 2, 0, 2, 1, 1),
         (2, 2, 1, 2, 3, 0), (2, 2, 1, 3, 0, 1)),
        # Separate unsupported event kinds, mismatched nonzero IDs and longer delays.
        ((2, 1, 1, 2, 3, 3, 4), (2, 1, 2, 2, 3, 3, 0), (2, 1, 1, 2, 3, 3, 0),
         (4, 5, 5, 4, 7, 11, 9), (4, 5, 5, 4, 7, 11, 0), (4, 6, 5, 4, 7, 11, 0),
         (4, 5, 6, 4, 7, 11, 1), (4, 5, 6, 4, 7, 11, 2), (1, 3, 3, 1, 1, 1, 0),
         (1, WIDE, 1, 1, 1, 1, 1), (1, WIDE, WIDE, 1, 1, 1, 1))),
    "async3": Case(
        "state epoch batch role grant",
        {"admit": "epoch == batch and state != role", "post": "role if grant and accepted else 0"},
        {"admit": "state != 3 and epoch == batch and grant != (state == role)",
         "post": "state if not accepted else state+role if grant else 0"},
        confirmation,
        (0, (7, 7, 1, True), (7, 7, 2, True), (7, 6, 2, False)),
        (0, (2, 2, 2, True), (2, 2, 2, False)),
        ((0, 1, 2, 3), (0, 1, 2), (0, 1, 2), (1, 2), BOOL),
        (0, (0, 0, 2, True), (0, 0, 2, True), (0, 0, 1, False),
         (0, 0, 1, True), (0, 0, 2, False), (0, 0, 1, True)),
        ((0, WIDE, 1, 1, True), (0, WIDE, WIDE, 1, True), (0, 4, 1, 1, True))),
    "async4": Case(
        "state revision rank verified revoked",
        {"admit": "verified and (not state or revision >= state//3)",
         "post": "revision*3+rank if accepted else state"},
        {"admit": "verified and not revoked and (state is None or revision*3+rank > state)"},
        revision_code,
        (None, (0, 0, True, False), (0, 0, True, True), (2, 1, True, False), (2, 0, True, False)),
        (2, (1, 0, True, False), (0, 2, True, False)),
        ((None, 0, 1, 2, 3, 5, 8), (0, 1, 2, 3), (0, 1, 2), BOOL, BOOL),
        (None, (0, 0, True, False), (0, 0, True, False), (0, 1, True, True),
         (0, 2, True, False), (1, 0, True, False), (1, 1, False, False)),
        ((WIDE, 1, 0, True, False), (1, WIDE, 0, True, False))),
}
TASKS = list(CASES)
NEEDED = {t: () if t.startswith("simple") else ("limits",) if t.startswith("money") else ("state",)
          for t in TASKS}


def _case(task):
    if type(task) is not str or task not in CASES:
        raise ValueError("unknown numeric task")
    return CASES[task]


def _params(case, name):
    if name == "post":
        return case.params + (" q" if "quote" in case.original else " accepted")
    return case.params


def _expression(params, source):
    if (type(source) is not str or not 1 <= len(source) <= 500 or not source.isascii()
            or any(char in source for char in "#\r\n")):
        raise ValueError("expected one bounded expression")
    try:
        tree = ast.parse(source.strip(" \t"), mode="eval")
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("invalid expression") from exc
    if sum(1 for _ in ast.walk(tree)) > 120:
        raise ValueError("expression too complex")
    names = params.split()
    evaluate = bind(tree.body, names)

    def invoke(*args):
        result = evaluate(dict(zip(names, args, strict=True)))
        if type(result) is int and result.bit_length() > 256:
            raise ArithmeticError("out-of-range state")
        return result

    return invoke


def _compile(case, edits):
    return {name: _expression(_params(case, name), edits.get(name, original))
            for name, original in case.original.items()}


def _trace(case, inputs, functions=None):
    """When no implementation is supplied, generate expectations from the spec."""
    if not case.sequence:
        display = case.oracle if functions is None else functions["display"]
        return tuple(display(*args) for args in inputs)
    state, *events = inputs
    trace = []
    for event in events:
        if functions is None:
            result, state = case.oracle(state, *event)
        else:
            result = functions[next(iter(case.original))](state, *event)
            state = functions["post"](state, *event, result)
        trace.append((result, state))
    return tuple(trace)


def _before(case):
    values = _trace(case, case.diagnosis, _compile(case, {}))
    return [list(pair) for pair in values] if case.sequence else list(values)


REFERENCE = {task: {"before": _before(case), "edits": dict(case.edits)} for task, case in CASES.items()}


def question(task):
    _case(task)
    return (HERE / "cases" / (task + ".md")).read_text(encoding="utf-8").strip()


def _diagnosis(case, before):
    if type(before) is not list:
        raise ValueError("expected an array")
    if case.sequence:
        if any(type(row) is not list or len(row) != 2 for row in before):
            raise ValueError("expected pairs")
        actual = tuple(tuple(row) for row in before)
        values = [v for row in before for v in row]
    else:
        actual = tuple(before)
        values = before
    if any(type(v) not in (bool, int, type(None)) for v in values):
        raise ValueError("expected scalar outputs")
    return matches(actual, _trace(case, case.diagnosis, _compile(case, {})))


def _trace_passes(case, inputs, functions):
    expected = _trace(case, inputs)
    try:
        return matches(_trace(case, inputs, functions), expected)
    except (ArithmeticError, TypeError):
        return False


def _boundary_checks(case, functions):
    """Exercise post independently with correct first results to isolate coupled failures."""
    first = next(iter(case.original))
    passed = dict.fromkeys(case.original, True)
    for args in chain(product(*case.domains), case.edges):
        expected = case.oracle(*args)
        calls = {first: (args, expected)}
        if case.sequence:
            calls = {first: (args, expected[0]), "post": ((*args, expected[0]), expected[1])}
        for name, (params, value) in calls.items():
            if passed[name]:
                try:
                    passed[name] = matches(functions[name](*params), value)
                except (ArithmeticError, TypeError):
                    passed[name] = False
        if not any(passed.values()):
            break
    return {"hidden.repair." + k: v for k, v in passed.items()}


def check(task, answer):
    case = _case(task)
    if type(answer) is not dict or answer.keys() != {"before", "edits"}:
        raise ValueError("expected before and edits")
    edits = answer["edits"]
    if type(edits) is not dict or not edits.keys() <= case.original.keys():
        raise ValueError("unexpected edit")
    diagnosis = _diagnosis(case, answer["before"])
    functions = _compile(case, edits)
    results = {
        "public.diagnosis": diagnosis,
        "public.repair.sample": _trace_passes(case, case.sample, functions),
        "hidden.scope": edits.keys() == case.edits.keys(),
        **_boundary_checks(case, functions),
    }
    if case.sequence:
        results["hidden.repair.flow"] = _trace_passes(case, case.sequence, functions)
    return results
