"""Check project-defined observations without running project or model-supplied code."""
import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import sys

STATES = {"pass", "fail", "blocked", "skipped", "unrun"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def canonical(value, *, allow_float=True):
    """One representation for JSON comparisons and the scopes bound to them."""
    if isinstance(value, Decimal):
        require(value.is_finite(), "expected a finite decimal")
        # normalize() can round to the ambient Decimal precision. Strip only
        # insignificant zeros, without expanding large exponents. Uppercase E
        # also separates these tokens from old float-based receipt scopes.
        sign, digits, exponent = value.as_tuple()
        coefficient = "".join(map(str, digits)).rstrip("0")
        scale = exponent + len(digits) - len(coefficient) if coefficient else 0
        return ("-" if sign else "") + (coefficient or "0") + "E" + str(scale)
    if isinstance(value, dict):
        require(all(isinstance(k, str) for k in value), "expected JSON object keys")
        items = (json.dumps(k) + ":" + canonical(value[k], allow_float=allow_float) for k in sorted(value))
        return "{" + ",".join(items) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonical(v, allow_float=allow_float) for v in value) + "]"
    require(allow_float or not isinstance(value, float), "use Decimal from source text for plan numbers")
    return json.dumps(value, allow_nan=False)


def digest(value, *, allow_float=True):
    return hashlib.sha256(canonical(value, allow_float=allow_float).encode()).hexdigest()


def label(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def mapping(value):
    return isinstance(value, dict) and all(label(key) for key in value)


def file_id(root, name):
    require(label(name) and not Path(name).is_absolute(), "expected a relative input file")
    path = (root / name).resolve(strict=True)
    require(path.is_relative_to(root) and path.is_file(), "input outside project or not a file")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot(plan, root, previous=None):
    """Bind receipts to specific requirements and the declared dependency contents."""
    require(mapping(plan) and plan, "expected nonempty project plan")
    root = root.resolve(strict=True)
    required, epochs = {}, {}
    if previous is not None:
        require(mapping(previous) and set(previous) == {"checks", "pending", "ready", "epochs"},
                "expected previous gate report")
        required = previous["pending"]
        checks = previous["checks"]
        require(mapping(checks) and checks and mapping(required) and
                set(required) == {k for k, state in checks.items() if state != "pass"}
                and previous["ready"] is (not required), "inconsistent prior report")
        require(checks.keys() <= plan.keys(), "cannot drop a previous check on retry")
        epochs = previous["epochs"]
        require(mapping(epochs) and epochs.keys() == checks.keys() and
                all(label(v) for v in epochs.values()), "invalid check epochs")
    scopes = {}
    for key, rule in plan.items():
        require(mapping(rule) and set(rule) == {"target", "config", "input", "expected", "files"},
                f"{key}: invalid requirement")
        require(label(rule["target"]) and label(rule["config"]), f"{key}: target and config required")
        files = rule["files"]
        require(isinstance(files, list) and all(label(f) for f in files) and
                len(files) == len(set(files)), f"{key}: invalid files")
        case = digest([key, rule["target"], rule["input"], rule["expected"]], allow_float=False)
        if key in required:
            require(required[key] == case, f"{key}: retry changed failed case or expectation")
        contents = {name: file_id(root, name) for name in files}
        epoch = epochs.get(key, "initial")
        if key in required:
            epoch = digest([epoch, case])
        scopes[key] = {"case": case, "epoch": epoch,
                       "scope": digest([case, rule["config"], contents, epoch])}
    return scopes


def verify(plan, receipts, root, previous=None, claims=None):
    scopes = snapshot(plan, root, previous)
    require(mapping(receipts) and receipts.keys() <= plan.keys(), "unexpected receipt")
    if claims is not None:
        require(mapping(claims) and claims.keys() <= plan.keys() and
                all(isinstance(x, str) and x in STATES for x in claims.values()), "invalid claim")
    checks, pending = {}, {}
    for key, binding in scopes.items():
        state = "unrun"
        if key in receipts:
            record = receipts[key]
            require(mapping(record) and set(record) == {"scope", "status", "observed", "ref"}
                    and label(record["ref"]) and label(record["scope"])
                    and isinstance(record["status"], str) and record["status"] in STATES,
                    f"{key}: invalid host receipt")
            state = record["status"]
            if record["scope"] != binding["scope"]:
                state = "stale"
            elif state == "pass" and canonical(record["observed"]) != canonical(plan[key]["expected"]):
                state = "mismatch"
        if claims and key in claims and claims[key] != state:
            state = f"{state} (reported {claims[key]})"
        checks[key] = state
        if state != "pass":
            pending[key] = binding["case"]
    return {"ready": not pending, "checks": checks, "pending": pending,
            "epochs": {key: value["epoch"] for key, value in scopes.items()}}


def reconcile(plan, receipts, root, *, claims, previous=None):
    """Derive per-target decisions from host evidence, retaining conflicts for review."""
    report = verify(plan, receipts, root, previous)
    require(mapping(claims) and claims.keys() <= plan.keys()
            and all(isinstance(v, str) and v in {"ok", "bad", "unknown"} for v in claims.values()),
            "invalid decision claims")
    decisions = {key: "ok" if state == "pass" else "bad" if state in {"fail", "mismatch"} else "unknown"
                 for key, state in report["checks"].items()}
    conflicts = {key: {"reported": value, "verified": decisions[key]}
                 for key, value in claims.items() if value != decisions[key]}
    return dict(report=report, decisions=decisions, conflicts=conflicts,
                ready=report["ready"] and not conflicts)


def read(path):
    try:
        obj = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique, parse_float=Decimal)
    except InvalidOperation as exc:
        raise ValueError("decimal outside supported range") from exc
    canonical(obj)
    require(mapping(obj), "expected a JSON object")
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--claims", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--snapshot", action="store_true")
    mode.add_argument("--receipts", type=Path)
    args = parser.parse_args()
    try:
        plan = read(args.plan)
        previous = read(args.previous) if args.previous else None
        if args.snapshot:
            require(not args.claims, "claims require receipts")
            print(canonical(snapshot(plan, args.root, previous)))
            return 0
        claims = read(args.claims) if args.claims else None
        report = verify(plan, read(args.receipts), args.root, previous, claims)
        print(canonical(report))
        return 0 if report["ready"] else 1
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"invalid evidence: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
