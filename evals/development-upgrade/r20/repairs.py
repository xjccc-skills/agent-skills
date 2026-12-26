"""Score bounded edits to four functions and their caller. Never run submitted code."""
import ast
import operator as op


PARAMS = {
    "owner": "account draft epoch sender target session",
    "finish": "mine pending token final",
    "accept": "mine final ok revision saved version seen",
    "visible": "accepted revision edited pending text canonical",
    "paid": "net gross coupon",
    "cursor": "total done delta",
    "share": "amount total count",
    "transfer": "before after budget frozen",
}

REFERENCE = {
    "sync": {
        "owner": "account == sender and draft == target and epoch == session",
        "finish": "None if mine and final and token == pending else pending",
        "accept": "mine and final and ok and revision >= saved and version > seen",
        "visible": "canonical if accepted and revision == edited and pending is None else text",
    },
    "ledger": {
        "paid": "max(0, net) if net is not None else max(0, (gross - max(0, coupon or 0) + 5) // 10)",
        "cursor": "total if delta is None else max(0, min(total, max(0, min(done, total)) + delta))",
        "share": "0 if not total else amount // total * count + min(count, amount % total)",
        "transfer": "None if after > before and (frozen or (budget is not None and after-before > budget)) else after-before",
    },
}

BINARY = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.FloorDiv: op.floordiv, ast.Mod: op.mod}
UNARY = {ast.Not: op.not_, ast.USub: op.neg, ast.UAdd: op.pos}
COMPARE = {ast.Eq: op.eq, ast.NotEq: op.ne, ast.Lt: op.lt, ast.Gt: op.gt, ast.LtE: op.le,
           ast.GtE: op.ge, ast.Is: op.is_, ast.IsNot: op.is_not}


def bind(node, names):
    """Validate all branches before evaluating any example. Inputs are scalar fixtures."""
    def child(part):
        return bind(part, names)

    match node:
        case ast.Name(id=name) if name in names:
            return op.itemgetter(name)
        case ast.Constant(value=value) if type(value) in (bool, int, type(None)):
            return lambda env: value
        case ast.UnaryOp() if type(node.op) in UNARY:
            operand = child(node.operand)
            return lambda env: UNARY[type(node.op)](operand(env))
        case ast.BinOp() if type(node.op) in BINARY:
            left, right = child(node.left), child(node.right)
            return lambda env: BINARY[type(node.op)](left(env), right(env))
        case ast.IfExp():
            test, yes, no = child(node.test), child(node.body), child(node.orelse)
            return lambda env: yes(env) if test(env) else no(env)
        case ast.BoolOp():
            operands = list(map(child, node.values))

            def boolean(env):
                for operand in operands:
                    value = operand(env)
                    if bool(value) == isinstance(node.op, ast.Or):
                        break
                return value

            return boolean
        case ast.Compare():
            first = child(node.left)
            steps = []
            for operation, right in zip(node.ops, node.comparators, strict=True):
                if type(operation) not in COMPARE:
                    raise ValueError("unsupported comparison")
                if isinstance(operation, (ast.Is, ast.IsNot)) and not (
                        isinstance(right, ast.Constant) and right.value is None):
                    raise ValueError("identity tests require None on the right")
                steps.append((COMPARE[type(operation)], child(right)))

            def compare(env):
                value = first(env)
                for check, operand in steps:
                    other = operand(env)
                    if not check(value, other):
                        return False
                    value = other
                return True

            return compare
        case ast.Call(func=ast.Name(id="min" | "max"), keywords=[], args=args) if len(args) >= 2:
            choose = min if node.func.id == "min" else max
            operands = list(map(child, args))
            return lambda env: choose(part(env) for part in operands)
    raise ValueError("unsupported expression")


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
        # A wrong result can feed the next event repeatedly. All fixture fields fit in 64 bits.
        if type(value) is int and value.bit_length() > 256:
            raise ArithmeticError("out-of-range state")
        return value

    return invoke


def sync(functions, state, *notices):
    account, draft, epoch, edited, pending, saved, seen, text = state
    trace = []
    for sender, target, session, token, final, ok, revision, version, canonical in notices:
        mine = functions["owner"](account, draft, epoch, sender, target, session)
        pending = functions["finish"](mine, pending, token, final)
        accepted = functions["accept"](mine, final, ok, revision, saved, version, seen)
        text = functions["visible"](accepted, revision, edited, pending, text, canonical)
        if accepted:
            saved, seen = revision, version
        trace.append((pending, saved, seen, text))
    return tuple(trace)


def ledger(functions, invoice, *changes):
    net, gross, coupon, total, done = invoice
    amount = functions["paid"](net, gross, coupon)
    done = functions["cursor"](total, done, 0)
    trace = []
    for delta, budget, frozen in changes:
        new = functions["cursor"](total, done, delta)
        before = functions["share"](amount, total, done)
        after = functions["share"](amount, total, new)
        moved = functions["transfer"](before, after, budget, frozen)
        if moved is not None:
            done = new
        trace.append((done, moved))
    return tuple(trace)


CALLERS = {"sync": sync, "ledger": ledger}

# Literal oracles. The last field of every row is the expected result.
PUBLIC = {
    "owner": [(1, 2, 3, 1, 2, 3, True), (1, 2, 3, 1, 2, 4, False)],
    "finish": [(True, 5, 5, True, None), (True, 5, 4, True, 5)],
    "accept": [(True, True, True, 3, 2, 9, 8, True), (True, True, True, 2, 2, 8, 8, False)],
    "visible": [(True, 4, 4, None, 70, 42, 42), (True, 3, 4, None, 70, 42, 70)],
    "sync": [
        ((1, 2, 3, 4, 5, 2, 8, 70), (1, 2, 3, 5, True, True, 4, 9, 42), ((None, 4, 9, 42),)),
        ((1, 2, 3, 4, 5, 2, 8, 70), (1, 2, 3, 4, True, True, 3, 9, 41), ((5, 3, 9, 70),)),
    ],
    "paid": [(0, 120, 0, 0), (None, 100, 15, 9)],
    "cursor": [(6, 2, None, 6), (6, 8, -1, 5)],
    "share": [(11, 4, 2, 6), (11, 4, 4, 11)],
    "transfer": [(5, 8, 2, False, None), (8, 5, 0, True, -3)],
    "ledger": [
        ((None, 120, 10, 4, 0), (2, 6, False), (None, 2, False), ((2, 6), (2, None))),
        ((0, 100, 0, 3, 1), (1, 0, True), ((2, 0),)),
    ],
}

HIDDEN = {
    "owner": [(11, 8, 9, 11, 8, 9, True), (0, 0, 0, 0, 0, 0, True), (2, 5, 1, 3, 5, 1, False),
              (4, 8, 7, 4, 9, 7, False), (3, 5, 0, 3, 5, 1, False)],
    "finish": [(True, 0, 0, True, None), (False, 8, 8, True, 8), (True, 3, 3, False, 3),
               (True, None, 0, True, None), (True, 0, 4, True, 0)],
    "accept": [(True, True, True, 4, 2, 8, 4, True), (True, True, True, 4, 2, 8, 8, False),
               (True, True, True, 0, 0, 6, 5, True), (True, True, True, 2, 3, 7, 6, False),
               (True, True, True, 8, 7, 0, 3, False), (False, True, True, 7, 6, 5, 4, False),
               (True, False, True, 3, 1, 6, 4, False), (True, True, False, 7, 0, 4, 0, False)],
    "visible": [(True, 2, 2, 0, 5, 9, 5), (False, 2, 2, None, 7, 8, 7),
                (True, 0, 0, None, 4, 0, 0), (True, 2, 3, 7, 0, 4, 0)],
    "sync": [
        # Two saves resolve in either order.
        ((2, 4, 1, 8, 0, 3, 5, 20), (2, 4, 1, 9, True, True, 7, 6, 31),
         (2, 4, 1, 0, True, True, 8, 7, 0), ((0, 7, 6, 20), (None, 8, 7, 0))),
        ((2, 4, 1, 8, 0, 3, 5, 20), (2, 4, 1, 0, True, True, 8, 7, 0),
         (2, 4, 1, 9, True, True, 7, 6, 31), ((None, 8, 7, 0), (None, 8, 7, 0))),
        # Other accounts, reopened documents, progress, same-revision retry and failure.
        ((1, 2, 7, 4, 0, 2, 8, 9), (2, 2, 7, 0, True, True, 4, 14, 7),
         (1, 2, 6, 0, True, True, 4, 12, 6), (1, 2, 7, 0, False, True, 4, 10, 5),
         (1, 2, 7, 3, True, True, 4, 9, 4), (1, 2, 7, 0, True, False, 4, 11, 2),
         ((0, 2, 8, 9), (0, 2, 8, 9), (0, 2, 8, 9), (0, 4, 9, 9), (None, 4, 9, 9))),
        ((9, 8, 7, 5, 1, 3, 5, 10), (9, 8, 7, 1, True, True, 4, 6, 33),
         (9, 8, 7, 2, True, True, 3, 7, 21), ((None, 4, 6, 10), (None, 4, 6, 10))),
    ],
    "paid": [(-2, 250, None, 0), (7, 1200, 99, 7), (None, 154, -10, 15),
             (None, 155, None, 16), (None, 201, 87, 11), (None, 32, 999, 0),
             (None, 90071992547409934, 0, 9007199254740993)],
    "cursor": [(0, 3, None, 0), (4, -7, 2, 2), (5, 2, 0, 2), (6, 2, -5, 0),
               (8, 6, 7, 8), (9, 9, -3, 6), (7, 2, 2, 4)],
    "share": [(15, 0, 0, 0), (5, 8, 0, 0), (5, 8, 7, 5), (10, 4, 3, 8),
              (16, 4, 2, 8), (10, 4, 1, 3), (9007199254740995, 2, 1, 4503599627370498)],
    "transfer": [(4, 7, 3, False, 3), (1, 5, None, False, 4), (2, 3, 0, False, None),
                 (4, 4, 0, True, 0), (4, 7, None, True, None), (5, 0, None, True, -5)],
    "ledger": [
        ((None, 147, 22, 5, -2), (1, 2, False), (2, 6, False), (None, None, True),
         (-1, 0, True), (None, None, False), ((0, None), (2, 6), (2, None), (1, -3), (5, 10))),
        ((2, 111, 0, 4, 99), (-2, None, True), (-1, 0, True), (2, 0, False),
         (None, 1, False), ((2, 0), (1, -1), (1, None), (4, 1))),
        ((None, 15, None, 0, 9), (None, None, False), ((0, 0),)),
    ],
}


def matches(actual, expected):
    # False, 0 and None represent different wire values, also inside a trace.
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, tuple):
        return len(actual) == len(expected) and all(map(matches, actual, expected))
    return actual == expected


def passes(function, examples):
    try:
        return all(matches(function(*args), expected) for *args, expected in examples)
    except (TypeError, ArithmeticError):
        return False


def grade(task: str, answer: dict) -> dict[str, bool]:
    if (type(task) is not str or task not in REFERENCE
            or type(answer) is not dict or answer.keys() != REFERENCE[task].keys()):
        raise ValueError("expected exact repair fields")
    functions = {name: expression(name, answer[name]) for name in REFERENCE[task]}
    caller = CALLERS[task]
    checks = {**functions, task: lambda *args: caller(functions, *args)}
    return {f"{scope}.{name}": passes(function, suite[name])
            for scope, suite in (("public", PUBLIC), ("hidden", HIDDEN))
            for name, function in checks.items()}
