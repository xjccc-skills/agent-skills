"""One atomic call record includes the original reply, metrics and exact material identity."""
from contextlib import contextmanager
from dataclasses import dataclass
import os
from time import monotonic_ns

import bootstrap23
from paper import decode, digest, encode
from hosts import COUNTERS, counts
from r21 import publish
from evaluate import tokens
import host23


@dataclass(frozen=True)
class Reply:
    raw: str
    status: str
    usage: dict
    ns: int | None
    diag: dict

    @property
    def tokens(self):
        return tokens(self.usage)


def unknown(status, raw=""):
    return Reply(raw, status, dict.fromkeys(COUNTERS), None, {})


def load(path):
    return decode(path.read_text(encoding="utf-8"))


def record(out, plan, row, phase, paper):
    start = monotonic_ns()
    raw, usage, status, diag = host23.request(plan["config"], row["model"], paper.text)
    elapsed = monotonic_ns() - start
    data = dict(trial=row["id"], model=row["model"], phase=phase, plan=plan["fingerprint"],
                paper=paper.metadata(), raw=raw, status=status, usage=usage, ns=elapsed, diag=diag)
    path = out / "receipts" / f'{row["id"]}.{phase}.json'
    if path.exists():
        raise ValueError("duplicate receipt")
    publish(path, (encode(dict(record=data, sha256=digest(encode(data).encode()))) + "\n").encode())
    return parse(load(path), plan, row, phase, paper)


def parse(saved, plan, row, phase, paper):
    data = saved["record"]
    if (saved["sha256"] != digest(encode(data).encode()) or data["trial"] != row["id"]
            or data["plan"] != plan["fingerprint"] or data["model"] != row["model"]
            or data["phase"] != phase or data["paper"] != paper.metadata()
            or type(data["raw"]) is not str or type(data["ns"]) is not int or not 0 <= data["ns"] < 2**63
            or data["status"] not in ("ok", "truncated", "error")):
        raise ValueError(f'changed receipt {row["id"]}.{phase}')
    diag, status = data["diag"], data["status"]
    host23.validate_diag(diag, status)
    if (diag["terminal"] != "unobserved") != (plan["config"]["host"] == "codex"):
        raise ValueError("unexpected host event source")
    usage = counts(data["usage"])
    if status == "error" and (data["raw"] or any(x is not None for x in usage.values())):
        raise ValueError("host error with answer or usage")
    if status == "ok" and diag["reconnects"] and tokens(usage) is None:
        raise ValueError("missing usage after reconnection")
    return Reply(data["raw"], status, usage, data["ns"], diag)


def inventory(out, plan):
    files = {"plan.json", "queue.csv"} | {f'papers/{r["id"]}.md' for r in plan["trials"]}
    for folder in ("issued", "receipts", "answers"):
        for path in (out / folder).iterdir():
            if path.name.endswith(".part"):
                continue  # never a committed response
            if not path.is_file() or path.is_symlink():
                raise ValueError(f"unexpected file in {folder}")
            files.add(path.relative_to(out).as_posix())
    hashes = {}
    for name in sorted(files):
        path = out / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("invalid input file")
        hashes[name] = digest(path.read_bytes())
    return dict(files=hashes, root=digest(encode(hashes).encode()))


def check_seal(out, plan, expected=None, *, finish=False):
    path = out / "manifest.json"
    manifest = inventory(out, plan)
    if expected is not None and manifest["root"] != expected:
        raise ValueError("independent root mismatch")
    if path.exists():
        if load(path) != manifest:
            raise ValueError("sealed inputs changed")
    elif finish:
        publish(path, (encode(manifest) + "\n").encode())
    else:
        raise ValueError("no final manifest; resume an interrupted batch first")
    return manifest


class Replay:
    """Reject unissued or out-of-sequence calls, including unearned retries."""
    def __init__(self, out, plan):
        self.out, self.plan = out, plan
        self.manual = plan["config"]["host"] == "manual"
        self.ids = {r["id"] for r in plan["trials"]}
        self.issued = {p.name for p in (out / "issued").iterdir()}
        if self.issued - self.ids or (self.manual and self.issued):
            raise ValueError("unexpected dispatch markers")
        self.unread = {p for name in ("answers", "receipts") for p in (out / name).iterdir()
                       if not p.name.endswith(".part")}

    def read(self, row, phase, paper):
        key = row["id"]
        path = (self.out / "answers" / (key + ".json") if self.manual else
                self.out / "receipts" / f"{key}.{phase}.json")
        if path not in self.unread:
            return unknown("missing")
        self.unread.remove(path)
        if self.manual:
            try:
                return unknown("ok", path.read_bytes().decode())
            except UnicodeError:
                return unknown("invalid")
        if key not in self.issued:
            raise ValueError("response without a dispatch marker")
        return parse(load(path), self.plan, row, phase, paper)

    def done(self):
        if self.unread:
            raise ValueError("unexpected response or follow-up")

@contextmanager
def dispatch_lock(out):
    """The OS releases the lock even after a crash. Never seal another process's partial batch."""
    with (out / ".dispatch.lock").open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("could not lock batch; check for an active dispatcher") from exc
        if (out / "manifest.json").exists():
            raise ValueError("already sealed; use score")
        yield
