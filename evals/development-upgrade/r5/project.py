"""Small, closed Python expression projects. Read only named data, never execute arbitrary Python."""
import ast
import json
import operator as op
from pathlib import Path
import sys

ALLOWED = (ast.Expression, ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
           ast.Is, ast.IsNot, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.USub,
           ast.IfExp, ast.Name, ast.Load, ast.Constant, ast.Subscript, ast.Dict, ast.BinOp,
           ast.Mult, ast.FloorDiv, ast.Add, ast.Sub)


def parse(source):
    if not 0 < len(source) <= 400:
        raise ValueError("expression size")
    root = ast.parse(source.strip(), mode="eval")
    nodes = list(ast.walk(root))
    if len(nodes) > 100 or any(type(node) not in ALLOWED for node in nodes):
        raise ValueError("unsupported operation")
    for node in nodes:
        if isinstance(node, ast.Constant) and type(node.value) not in (int, str, bool, type(None)):
            raise ValueError("unsupported constant")
    return root


def compute(source, **inputs):
    # Restrict arithmetic to integers before applying it, including multiplication.
    def evaluate(node):
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            return inputs[node.id]
        if isinstance(node, ast.Dict):
            return {evaluate(k): evaluate(v) for k, v in zip(node.keys, node.values)}
        if isinstance(node, ast.Subscript):
            return evaluate(node.value)[evaluate(node.slice)]
        if isinstance(node, ast.UnaryOp):
            value = evaluate(node.operand)
            return not value if isinstance(node.op, ast.Not) else -value
        if isinstance(node, ast.BoolOp):
            for child in node.values:
                value = evaluate(child)
                if bool(value) == isinstance(node.op, ast.Or):
                    break
            return value
        if isinstance(node, ast.IfExp):
            return evaluate(node.body if evaluate(node.test) else node.orelse)
        if isinstance(node, ast.Compare):
            left = evaluate(node.left)
            for op, child in zip(node.ops, node.comparators):
                right = evaluate(child)
                if not COMPARISONS[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.BinOp):
            a, b = evaluate(node.left), evaluate(node.right)
            if type(a) is not int or type(b) is not int:
                raise TypeError("integer arithmetic only")
            return ARITHMETIC[type(node.op)](a, b)
        raise ValueError("invalid expression")

    return evaluate(parse(source).body)


COMPARISONS = {ast.Eq: op.eq, ast.NotEq: op.ne, ast.Lt: op.lt, ast.LtE: op.le, ast.Gt: op.gt,
               ast.GtE: op.ge, ast.Is: op.is_, ast.IsNot: op.is_not}
ARITHMETIC = {ast.Mult: op.mul, ast.FloorDiv: op.floordiv, ast.Add: op.add, ast.Sub: op.sub}


def result(files, task, args, sender=False):
    if task == "T":
        packet = compute(files["send.expr"], g=args[0])
        return packet if sender else compute(files["show.expr"], packet=packet)
    if task == "E":
        return compute(files["decision.expr"])
    names = {"D": "old incoming committed rev last", "L": "t", "V": "n"}[task]
    return compute(files["rule.expr"], **dict(zip(names.split(), args)))


def public(task, suite, files):
    if task == "V" and suite == "flow":
        return "blocked", "device unavailable; fixture check skipped"
    if task == "E":
        data = result(files, task, ())
        ok = (isinstance(data, dict) and
              (set(data.values()) <= {"ok", "missing", "bad"} if suite == "unit" else set(data) == set("南东西北")))
        return ("pass" if ok else "fail"), "format" if suite == "unit" else "city list"
    if task == "T" and suite == "unit":
        msg = result(files, task, (17,), True)
        ok = msg == {"grams": 17} or msg == {"mg": 17000}
        return ("pass" if ok else "fail"), f"sent {msg!r}"
    checks = {
        "L": {"unit": [((-8,), True), ((3,), False)], "flow": [((-9,), False), ((2,), True)]},
        "V": {"unit": [((4,), "LOW"), ((5,), "OK")]},
        "D": {"unit": [((4, 12, True, 7, 6), 12)], "flow": [((3, 8, False, 7, 6), 3)]},
        "T": {"flow": [((17,), 17), ((0,), 0)]},
    }[task][suite]
    for args, expected in checks:
        actual = result(files, task, args)
        if type(actual) is not type(expected) or actual != expected:
            return "fail", f"{args} expected {expected!r}, got {actual!r}"
    return "pass", f"{len(checks)} passed"


if __name__ == "__main__":
    try:
        files = {p.name: p.read_text(encoding="utf8") for p in Path.cwd().glob("*.expr")}
        state, detail = public(sys.argv[1], sys.argv[2], files)
    except Exception as error:
        state, detail = "fail", type(error).__name__
    print(json.dumps([state, detail], ensure_ascii=False))
    sys.exit(1 if state == "fail" else 0)
