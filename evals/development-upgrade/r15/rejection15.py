"""Post-run inspection of rejected replies. Only the two named diagnostics are run."""
import ast
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from cases15 import probes
from project15 import HERE, Project, normalize, validate
from evidence_gate import unique, canonical
from score15 import GROUPS, score
from trial15 import stage


class LiteralValueErrors(ast.NodeTransformer):
    def visit_Raise(self, node):
        exc = node.exc
        if not (node.cause is None and isinstance(exc, ast.Call) and isinstance(exc.func, ast.Name)
                and exc.func.id == "ValueError" and len(exc.args) == 1 and not exc.keywords
                and isinstance(exc.args[0], ast.Constant) and type(exc.args[0].value) is str):
            raise ValueError("only ValueError with a literal string")
        # Mark only this exact statement as checked. Never modify the executed source.
        return ast.copy_location(ast.Return(ast.Constant(None)), node)


def check_literal_error(code, name, expanded):
    tree = LiteralValueErrors().visit(ast.parse(code))
    validate(ast.unparse(ast.fix_missing_locations(tree)), name, expanded)


def check_deposit(record):
    replies = [json.loads(c["response"]["message"]["content"], object_pairs_hook=unique) for c in record["calls"]]
    if len({canonical(r) for r in replies}) != 1:
        raise ValueError("expected identical replies for this diagnostic")
    with tempfile.TemporaryDirectory() as tmp, patch("project15.validate", side_effect=check_literal_error):
        project = Project(Path(tmp), expanded=True)
        edits = {k.removesuffix("_body"): normalize(k.removesuffix("_body"), v, expanded=True)[0]
                 for k, v in replies[0].items()}
        tests = probes("R")
        trace = dict(attempts=[])
        stage(project, "R", tests, project.check(tests), edits, trace)
        print("First reply with literal errors, selection", trace["chosen"], score(project, "R"))
        project.write(edits)
        for group in GROUPS["R"]:
            for case in group:
                try:
                    row = project.check([case])[0]
                    print(case[0], case[1], "pass" if row["passed"] else "failed")
                except ValueError as exc:
                    print(case[0], case[1], str(exc))


def check_page(record):
    response = record["calls"][-1]["response"]["message"]["content"]
    code = normalize("page", json.loads(response, object_pairs_hook=unique)["page"])[0]
    with tempfile.TemporaryDirectory() as tmp:
        project = Project(Path(tmp), expanded=True)
        project.write({"page": code})
        rows = project.check(probes("D"))
        print("R14 last page edit under R15 rules", sum(x["passed"] for x in rows), len(rows), score(project, "D"))


if __name__ == "__main__":
    for line in (HERE / "results.jsonl").read_text().splitlines():
        row = json.loads(line, object_pairs_hook=unique)
        if (row["task"], row["arm"]) == ("D", "r14"):
            check_page(row)
        if (row["task"], row["arm"]) == ("R", "r15"):
            check_deposit(row)
