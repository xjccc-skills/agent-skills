"""Dispatch only verified, unissued phases while holding the stage lock."""
from datetime import datetime, timezone
from subprocess import SubprocessError

import adapter30
from scoring30 import Replay, host_failed, record, trial


def pending(row):
    return row["unissued"] or row["retry_unissued"]


def issue(folder, plan, book, papers, previous, unavailable):
    """Quarantine changed models across stages. A host failure pauses the run."""
    waiting = {row["id"]: row for row in previous if pending(row)}
    reader = Replay(folder, plan, book)
    cfg = plan["config"]

    def ask(row, phase, paper):
        key, model = row["id"], row["model"]
        if phase == "first" and waiting[key]["retry_unissued"]:
            # A failed retry preflight left a verified first answer and no retry marker.
            return reader.read(row, phase, paper)

        try:
            adapter30.verify(cfg, model)
        except (ValueError, OSError, SubprocessError):
            print(datetime.now(timezone.utc).isoformat(), folder.name, model, key, phase,
                  "preflight failed, not issued", flush=True)
            raise
        marker = folder / "issued" / key
        if phase == "first":
            marker.touch(exist_ok=False)
        else:
            # Mark the one allowed retry. A lost receipt must never authorize a resend.
            if marker.is_symlink() or not marker.is_file():
                raise ValueError("invalid first dispatch marker")
            with marker.open("r+b") as stream:
                if stream.read():
                    raise ValueError("retry already issued")
                stream.write(b"retry\n")

        print(folder.name, model, key, phase, flush=True)
        reply, reads = record(folder, plan, book, row, phase, paper)
        if host_failed(reply):
            raise ValueError(f"host failed during {folder.name}/{key}.{phase}, resume after recovery")
        return reply, reads

    for row in plan["trials"]:
        model, key = row["model"], row["id"]
        if key not in waiting or model in unavailable:
            continue
        try:
            trial(book, row, papers[key], ask)
        except adapter30.Unavailable as error:
            unavailable.add(model)
            print(folder.name, model, "paused:", error, flush=True)
