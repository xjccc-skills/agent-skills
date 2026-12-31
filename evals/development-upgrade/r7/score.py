"""Fixed post-trial checks. Never imported by the model driver."""
import ast
from fixtures import observe
from evidence_gate import canonical

# Three risk groups for each assignment. Independent of the generation oracle.
GROUPS = {
    "A": [[("result", {"r": n}, True) for n in (-19, -1, 0)],
          [("result", {"r": n}, False) for n in (1, 9, 32)], []],
    "B": [[("result", {"c": False, "far": v}, {"cold": False, "fee": 0}) for v in (True, False)],
          [("result", {"c": True, "far": False}, {"cold": True, "fee": 3})],
          [("result", {"c": True, "far": True}, {"cold": True, "fee": 8})]],
    "C": [[("result", {"city": k}, v)] for k, v in zip("甲乙丙", ["ok", "gap", "bad"])],
    "D": [[("result", dict(saved=s, draft=d, flushed=a, valid=b), y) for s, d, a, b, y in group]
          for group in [
              [(0, 24, False, True, 0), (13, 9, True, False, 13), (None, 8, False, False, 1)],
              [(17, 0, True, True, 0), (None, 25, True, True, 25)],
              [(0, None, True, True, 0), (None, None, True, True, 1), (9, None, True, True, 9)]]],
    "T": [[(k, {"f": f}, {"offset": offset} if k == "wire" else f)
           for f, offset in [(-7, 13), (0, 20), (24, 44)]] for k in ("wire", "reader", "flow")],
}


def risks(folder, task):
    def passes(key, sample, wanted):
        status, value, _ = observe(folder, task, key, sample)
        return status == "pass" and canonical(value) == canonical(wanted)

    result = [all(passes(*probe) for probe in group) for group in GROUPS[task]]
    if task == "A":
        try:
            nodes = list(ast.walk(ast.parse((folder / "zone.expr").read_text().strip(), mode="eval")))
            result[2] = any(isinstance(n, ast.Compare) for n in nodes) and not any(
                isinstance(n, ast.Not) for n in nodes)
        except SyntaxError:
            result[2] = False
    return "".join("1" if passed else "0" for passed in result)
