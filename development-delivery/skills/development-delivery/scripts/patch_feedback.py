"""Select public counterexamples and compare proposed edits on a fixed scope."""
import ast
from copy import deepcopy
import textwrap

from evidence_gate import canonical, digest, mapping, require


def function_body(header, proposal, language):
    """Unwrap only a matching single declaration. The host must still validate the body."""
    require(language in ("py", "ts") and isinstance(header, str) and header.strip()
            and "\n" not in header and isinstance(proposal, str) and proposal.strip()
            and len(proposal.encode()) <= 4096, "invalid function edit")
    raw = textwrap.dedent(proposal).strip("\n")
    wrapped = False
    if language == "py" and raw.lstrip().startswith(("def ", "async def ", "@")):
        require(raw.startswith(header), "signature mismatch")
        try:
            module = ast.parse(raw)
        except (SyntaxError, ValueError, RecursionError) as exc:
            raise ValueError("invalid declaration") from exc
        require(len(module.body) == 1 and isinstance(module.body[0], ast.FunctionDef),
                "expected a single declaration")
        raw = raw[len(header):]
        wrapped = True
    if language == "ts" and raw.lstrip().startswith(("function ", "export ", "async ")):
        prefix = header if raw.startswith("export ") else header.removeprefix("export ")
        require(raw.startswith(prefix) and raw.rstrip().endswith("}"), "signature mismatch")
        raw = raw.rstrip()[len(prefix):-1]
        wrapped = True
    body = textwrap.dedent(raw).strip()
    require(body and len(body.encode()) <= 1400 and len(body.splitlines()) <= 24, "invalid body size")
    return body, wrapped


def edit_id(scope, owner, body):
    """A repeated normalized file on the same base cannot supply a new observation."""
    require(all(isinstance(v, str) and v.strip() for v in (scope, owner, body)), "invalid edit")
    return digest([scope, owner, [line.rstrip() for line in body.strip().splitlines()]])


def contrast(rows):
    """Use one target's public checks only. Prefer a passing one-field control."""
    require(rows and all(mapping(r) and mapping(r.get("sample")) and "expected" in r
                         and type(r.get("passed")) is bool for r in rows), "invalid observations")
    require(all(r["sample"].keys() == rows[0]["sample"].keys()
                and r["target"] == rows[0]["target"] for r in rows), "mixed checks")
    failed = [r for r in rows if not r["passed"]]
    if not failed:
        return []
    first = failed[0]
    candidates = []
    for row in rows:
        changed = [k for k in first["sample"]
                   if canonical(first["sample"][k]) != canonical(row["sample"][k])]
        if len(changed) == 1 and canonical(first["expected"]) != canonical(row["expected"]):
            a, b = first["sample"][changed[0]], row["sample"][changed[0]]
            gap = abs(a - b) if type(a) is type(b) is int else 0
            candidates.append(((not row["passed"], gap), row))
    if candidates:
        return deepcopy([first, min(candidates, key=lambda item: item[0])[1]])
    return deepcopy(failed[:2])
