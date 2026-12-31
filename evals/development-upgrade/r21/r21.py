"""R21 local blind trials. Only run and resume dispatch requests."""
import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from protocol import PILOT, TASKS, digest, encode, prepare, verify
import hosts
from evaluate import correction, grade, score
from r20 import select


def diagnostic(error):
    # Allowlist stable categories. Never log a prompt, local path, host transcript or exception text.
    known = {
        "expected one completed turn": "turn_incomplete",
        "unexpected turn event": "turn_event",
        "invalid item or non-text tool activity": "item_or_tool",
        "unfinished response": "message_incomplete",
        "missing text": "missing_text",
        "invalid token usage": "usage_invalid",
        "inconsistent token usage": "usage_inconsistent",
        "runner changed": "adapter_changed",
        "local weights changed": "weights_changed",
        "incomplete Ollama response": "local_incomplete",
        "invalid Ollama response": "local_invalid",
    }
    return known.get(str(error), type(error).__name__)


def publish(path, data):
    temp = path.with_suffix(".part")
    temp.write_bytes(data)
    temp.replace(path)


def attempt(out, config, row, prompt, suffix=""):
    key = row["id"] + suffix
    start = time.monotonic_ns()
    try:
        raw, usage, status = hosts.request(config, row["model"], prompt)
        if not isinstance(raw, str):
            raise ValueError("missing text")
        data = raw.encode()
        error = None
    except (ValueError, RuntimeError, OSError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as exc:
        error = diagnostic(exc)
        data, usage, status = b"", {}, "error"
        print("Host error:", key, error, file=sys.stderr)
    elapsed = time.monotonic_ns() - start
    info = dict(id=key, model=row["model"], prompt=digest(prompt.encode()), answer=digest(data),
                usage=usage, elapsed_ns=elapsed, status=status, error=error)
    publish(out / "answers" / (key + ".json"), data)
    publish(out / "receipts" / (key + ".json"), (encode(info) + "\n").encode())
    return data.decode(), status


def dispatch(out, plan, jobs):
    config = plan["config"]
    claims = out / "issued"
    claims.mkdir(exist_ok=True)

    def run_model(model):
        for row in plan["trials"]:
            if row["model"] != model:
                continue
            # Claim before sending. After interruption even uncertain work stays in the denominator.
            try:
                (claims / row["id"]).touch(exist_ok=False)
            except FileExistsError:
                continue
            prompt = (out / "papers" / (row["id"] + ".md")).read_bytes().decode()
            if digest(prompt.encode()) != row["sha256"]:
                raise ValueError("changed paper")
            print(model, row["task"], row["id"], flush=True)
            raw, status = attempt(out, config, row, prompt)
            if config["retry"]:
                followup = correction(prompt, raw, grade(row["task"], raw, status))
                if followup:
                    attempt(out, config, row, followup, ".retry")

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(run_model, config["models"]))
    return score(out)


def resume(args):
    plan = verify(args.out)
    cfg = plan["config"]
    if cfg["host"] != args.host or not (args.out / "issued").is_dir():
        raise ValueError("expected a previously dispatched run on the same host")
    # Never execute a path supplied by the archived plan. Re-select a trusted adapter explicitly.
    args.models = cfg["models"]
    args.all = args.host == "codex" and "digests" in cfg["environment"]
    models, environment = select(args)
    if models != cfg["models"] or environment != cfg["environment"]:
        raise ValueError("host, models or adapter changed")
    for row in plan["trials"]:
        key = row["id"]
        if not (args.out / "issued" / key).exists() and any(
                (args.out / folder / (key + suffix)).exists()
                for folder in ("answers", "receipts") for suffix in (".json", ".retry.json")):
            raise ValueError("results found without original dispatch marker")
    return dispatch(args.out, plan, args.jobs)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    listing = modes.add_parser("list", help="list visible clients without inference")
    listing.add_argument("--host", choices=("codex", "ollama"), required=True)
    manual = modes.add_parser("prepare", help="write anonymous papers for manual chats")
    auto = modes.add_parser("run", help="start a new batch, may consume quota")
    again = modes.add_parser("resume", help="only dispatch unissued trials in an interrupted local batch")
    for mode in (auto, manual, again):
        mode.add_argument("--out", type=Path, required=True)
    for mode in (auto, manual):
        selection = mode.add_mutually_exclusive_group()
        selection.add_argument("--suite", choices=("pilot", "full"), default="pilot")
        selection.add_argument("--tasks", nargs="+", choices=TASKS)
        mode.add_argument("--repeats", type=int, default=1)
    for mode in (auto, again):
        mode.add_argument("--host", choices=("codex", "ollama", "command"), required=True)
        mode.add_argument("--program", type=Path, help="trusted executable reading one prompt on stdin")
        mode.add_argument("--jobs", type=int, default=1, help="models in parallel, serial within each model")
    manual.add_argument("--models", nargs="+", default=["m01"])
    names = auto.add_mutually_exclusive_group(required=True)
    names.add_argument("--all", action="store_true")
    names.add_argument("--models", nargs="+")
    auto.add_argument("--effort", help="common Codex reasoning setting if supported")
    auto.add_argument("--retry", action="store_true", help="one optional correction on public failure")
    modes.add_parser("score", help="offline regrade").add_argument("out", type=Path)
    args = parser.parse_args(argv)
    if args.mode == "list":
        print(*hosts.catalog(args.host)[1], sep="\n")
        return 0
    if args.mode == "score":
        return score(args.out)
    if args.mode != "resume":
        tasks = args.tasks or (TASKS if args.suite == "full" else PILOT)
    if args.mode == "prepare":
        plan = prepare(args.out, args.models, tasks, args.repeats)
        print(len(plan["trials"]), "papers. Send one file per new chat. Keep plan.json private.")
        return 0
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    if args.program and not os.access(args.program, os.X_OK):
        parser.error("--program must be executable")
    if args.mode == "resume":
        return resume(args)
    if args.effort and args.host != "codex":
        parser.error("--effort is only for codex")
    models, environment = select(args)
    plan = prepare(args.out, models, tasks, args.repeats, args.host, args.retry, args.effort, environment)
    count = len(plan["trials"])
    print(count, "trials,", count * (1 + args.retry), "maximum calls", flush=True)
    return dispatch(args.out, plan, args.jobs)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RuntimeError,
            RecursionError, subprocess.SubprocessError) as error:
        sys.exit(f"R21: {error}")
