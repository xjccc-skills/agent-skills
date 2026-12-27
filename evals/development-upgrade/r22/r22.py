"""R22 paired local trials. Only run and resume request generations."""
import argparse
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

from booklet import SUITES, TASKS, digest, prepare, verify
import hosts
from judge import followup, grade, pinned_recheck, score
from r20 import select
from r21 import attempt


def dispatch(out, plan, jobs):
    config = plan["config"]
    recheck = pinned_recheck(plan)
    stopped = Event()
    claims = out / "issued"
    claims.mkdir(exist_ok=True)

    def run_model(model):
        try:
            dispatch_rows(model)
        except BaseException:
            stopped.set()
            raise

    def dispatch_rows(model):
        for row in plan["trials"]:
            if stopped.is_set():
                return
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
            if config["retry"] and not stopped.is_set():
                retry, _ = followup(row, prompt, raw, grade(row["task"], raw, status), recheck)
                if retry and not stopped.is_set():
                    attempt(out, config, row, retry, ".retry")

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        try:
            list(pool.map(run_model, config["models"]))
        finally:
            # Signal before executor shutdown waits for outstanding requests.
            stopped.set()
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
    if set(models) != set(cfg["models"]) or environment != cfg["environment"]:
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
        selection.add_argument("--suite", choices=tuple(SUITES), default="pilot")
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
        tasks = args.tasks or SUITES[args.suite]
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
    if args.suite == "routing" and args.retry:
        parser.error("use routing without --retry")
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
        sys.exit(f"R22: {error}")
