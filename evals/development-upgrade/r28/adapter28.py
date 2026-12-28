"""Pin the native catalog and keep the R20–27 evidence readers unchanged."""
import os
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic_ns

import bootstrap28
import hosts
from paper import decode, digest, encode, validate_names
import r20
from r21 import publish
import receipts26
import records23
from transport28 import PROVIDER, request
from trials24 import read_log


def _metadata(args, root):
    # debug models has no --ignore-user-config. Give only discovery an empty home.
    result = subprocess.run(["codex", *args], cwd=root, stdin=subprocess.DEVNULL,
                            capture_output=True, encoding="utf-8", timeout=hosts.TIMEOUT,
                            env=dict(os.environ, CODEX_HOME=root, HOME=root, USERPROFILE=root))
    if result.returncode:
        raise ValueError("isolated Codex catalog unavailable; check support for debug models --bundled")
    return result.stdout


def catalog(host):
    """Return native visible IDs and their advertised effort levels, without inference."""
    if host != "codex":
        return hosts.catalog(host)
    with TemporaryDirectory(prefix="catalog-") as root:
        raw = _metadata(["debug", "models", "--bundled", "-c", PROVIDER], root)
        version = _metadata(["--version"], root).strip()
    payload = decode(raw)
    items = payload.get("models") if isinstance(payload, dict) else None
    if not version or not isinstance(items, list) or not all(isinstance(m, dict) for m in items):
        raise ValueError("invalid Codex catalog")
    visible = [m for m in items if m.get("visibility") == "list" and m.get("supported_in_api") is True]
    validate_names([m.get("slug") for m in visible])
    levels = {}
    for model in visible:
        choices = model.get("supported_reasoning_levels", [])
        if not isinstance(choices, list) or not all(isinstance(c, dict) for c in choices):
            raise ValueError("invalid Codex reasoning levels")
        supported = validate_names([c.get("effort") for c in choices]) if choices else []
        default = model.get("default_reasoning_level")
        if default is not None:
            validate_names([default])
        levels[model["slug"]] = dict(supported=sorted(supported), default=default)
    return version, levels


def select(args):
    """Check all identifiers and the common effort before creating any dispatch marker."""
    if args.host != "codex":
        return r20.select(args)
    if args.program:
        raise ValueError("--program is only for command")
    version, levels = catalog(args.host)
    names = validate_names(list(levels) if args.all else args.models)
    unknown = [name for name in names if name not in levels]
    if unknown:
        raise ValueError("not in the isolated Codex catalog: " + ", ".join(unknown))
    if args.effort is not None:
        unsupported = [name for name in names if args.effort not in levels[name]["supported"]]
        if unsupported:
            raise ValueError("choose a common --effort or omit it for: " + ", ".join(unsupported))
    selected = {name: levels[name] for name in names}
    return names, dict(version=version, provider=PROVIDER, selection="all" if args.all else "models",
                       catalog_sha256=digest(encode(selected).encode()))


def record(out, plan, book, row, phase, paper):
    """Use the native transport only for Codex; preserve the existing replay envelope."""
    cfg = plan["config"]
    if cfg["host"] != "codex":
        return receipts26.record(out, plan, book, row, phase, paper)
    path = out / "receipts" / f'{row["id"]}.{phase}.json'
    if path.exists():
        raise ValueError("duplicate receipt")
    started = monotonic_ns()
    pages = book.offered(row) if paper.tools else None
    raw, usage, status, diag, keys = request(cfg, row["model"], paper.text, pages)
    data = dict(trial=row["id"], model=row["model"], phase=phase, plan=plan["fingerprint"],
                paper=paper.metadata(), raw=raw, status=status, usage=usage,
                ns=monotonic_ns() - started, diag=diag)
    if paper.tools:
        data["reads"] = read_log(row["arm"], book, keys)
    envelope = dict(record=data, sha256=digest(encode(data).encode()))
    publish(path, (encode(envelope) + "\n").encode())
    return records23.parse(records23.load(path), plan, row, phase, paper), keys
