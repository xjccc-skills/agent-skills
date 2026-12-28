"""Offline preparation and scoring. Only run and resume issue model requests."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
from threading import Event

from materials25 import ROOT, ARMS, SUITES, IMPACT, PROBES, prepare, verify
from records23 import check_seal, dispatch_lock, unknown
from report25 import deliver
from trials24 import Replay, record
from trials25 import trial
from r24 import pack
from r20 import select
import hosts


def replay(out, plan, book, papers):
    reader = Replay(out, plan, book)
    rows = [trial(book, row, papers[row["id"]], reader.read) for row in plan["trials"]]
    reader.done()
    return rows


def score(out, expected=None, *, finish=False, archive=False):
    plan, book, papers = verify(out)
    manual = plan["config"]["host"] == "manual"
    if (out / "manifest.json").exists() or not (manual or finish):
        check_seal(out, plan, expected)
    rows = replay(out, plan, book, papers)
    if manual and any(r["status"] == "missing" for r in rows):
        raise ValueError("missing manual answers; use an empty file only for a submitted blank")
    sealed = check_seal(out, plan, expected, finish=manual or finish)
    deliver(out, plan, rows, sealed["root"])
    print("Record root:", sealed["root"], "\nComparison:", out / "REPORT.md", flush=True)
    if archive:
        pack(out, sealed)
    if plan["config"]["study"] == "probe" and any(not r["complete"] for r in rows if r["arm"] == "P"):
        print("Required read control failed. Inspect REPORT.md before running the development study.")
        return 1
    return int(any(row["status"] != "ok" for row in rows))


def dispatch(out, jobs, resume=False):
    with dispatch_lock(out):
        plan, book, papers = verify(out)
        if resume:
            replay(out, plan, book, papers)
        stopped = Event()

        def ask(row, phase, paper):
            if stopped.is_set():
                return unknown("missing"), []
            return record(out, plan, book, row, phase, paper)

        def run_model(model):
            try:
                for row in plan["trials"]:
                    if stopped.is_set():
                        return
                    if row["model"] != model:
                        continue
                    try:
                        (out / "issued" / row["id"]).touch(exist_ok=False)
                    except FileExistsError:
                        continue
                    print(model, row["id"], flush=True)
                    trial(book, row, papers[row["id"]], ask)
            except BaseException:
                stopped.set()
                raise

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            try:
                list(pool.map(run_model, plan["config"]["models"]))
            finally:
                stopped.set()
        return score(out, finish=True)


def resume(args):
    plan, _, _ = verify(args.out)
    cfg = plan["config"]
    if cfg["host"] != args.host or (args.out / "manifest.json").exists():
        raise ValueError("resume only an unsealed batch on its original host")
    args.models = cfg["models"]
    args.all = args.host == "codex" and "digests" in cfg["environment"]
    names, environment = select(args)
    if set(names) != set(cfg["models"]) or environment != cfg["environment"]:
        raise ValueError("host, catalog, local weights or adapter changed")
    return dispatch(args.out, args.jobs, resume=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="list visible model identifiers without inference")
    listing.add_argument("--host", choices=("codex", "ollama"), required=True)
    manual = commands.add_parser("prepare", help="anonymous local papers, no inference")
    run = commands.add_parser("run", help="new automated batch, may consume quota")
    again = commands.add_parser("resume", help="issue only previously unissued papers")
    for action in (manual, run, again):
        action.add_argument("--out", type=Path, required=True)
    for action in (manual, run):
        action.add_argument("--study", choices=tuple(ARMS), default="main")
        choices = action.add_mutually_exclusive_group()
        choices.add_argument("--suite", choices=tuple(SUITES))
        choices.add_argument("--tasks", choices=[*SUITES["all"], *PROBES], nargs="+")
        loading = action.add_mutually_exclusive_group()
        loading.add_argument("--both", action="store_const", const="both", dest="mode")
        loading.add_argument("--on-demand", action="store_const", const="demand", dest="mode")
        action.set_defaults(mode="fixed")
        action.add_argument("--repeats", type=int, default=1)
    manual.add_argument("--models", nargs="+", default=["m01"])
    for action in (run, again):
        action.add_argument("--host", choices=("codex", "ollama", "command"), required=True)
        action.add_argument("--program", type=Path, help="trusted executable for the command host")
        action.add_argument("--jobs", type=int, default=1, help="concurrent models, serial within one model")
    models = run.add_mutually_exclusive_group(required=True)
    models.add_argument("--models", nargs="+")
    models.add_argument("--all", action="store_true", help="use all listed entries, including aliases")
    run.add_argument("--effort", help="common Codex reasoning setting")
    run.add_argument("--max-output", type=int, default=2048, help="Ollama generation budget per attempt")
    run.add_argument("--reader", choices=("local", "tool"),
                     help="local routes the visible request, tool allows a same-session read_guides call")
    run.add_argument("--retry", action="store_true", help="one extra attempt on invalid format or public failure")
    for name in ("score", "pack"):
        offline = commands.add_parser(name, help="verify and regrade, no inference")
        offline.add_argument("out", type=Path)
        offline.add_argument("--expect-root", help="previously retained record root")
    args = parser.parse_args(argv)
    if args.command == "list":
        print(*hosts.catalog(args.host)[1], sep="\n")
        return 0
    if args.command in ("score", "pack"):
        return score(args.out, args.expect_root, archive=args.command == "pack")
    if args.command != "prepare":
        if args.jobs <= 0 or args.program and not os.access(args.program, os.X_OK):
            parser.error("positive --jobs and executable --program required")
        if args.command == "resume":
            return resume(args)
    if args.out.resolve().is_relative_to(ROOT) or args.out.exists():
        parser.error("use a new batch path outside the repository")
    if args.study == "probe":
        if (args.command == "prepare" or args.host == "command" or args.reader == "local"
                or args.mode == "both" or args.suite or args.retry):
            parser.error("probe requires a native tool host without --both, --suite or --retry")
        args.mode = "demand"
        tasks = args.tasks or list(PROBES)
        if not any(PROBES.get(t, (None, ()))[1] for t in tasks):
            parser.error("probe requires at least one positive read control")
    else:
        tasks = args.tasks or (SUITES[args.suite] if args.suite else
                               IMPACT if args.study == "impact" else SUITES["retest"])
    if (not set(tasks) <= set(PROBES if args.study == "probe" else SUITES["all"])
            or len(set(tasks)) != len(tasks) or args.repeats <= 0):
        parser.error("select distinct tasks for this study and positive repetitions")
    if args.command == "prepare":
        names, environment = args.models, {}
        args.host, args.reader, args.retry, args.effort, args.max_output = "manual", "local", False, None, 2048
    else:
        if not args.reader:
            args.reader = "tool" if args.mode != "fixed" and args.host in ("codex", "ollama") else "local"
        if args.reader == "tool" and (args.host == "command" or args.mode == "fixed"):
            parser.error("tool requires --both or --on-demand with codex or ollama")
        names, environment = select(args)
    plan = prepare(args.out, models=names, environment=environment, tasks=tasks, study=args.study,
                   repeats=args.repeats, mode=args.mode, host=args.host, reader=args.reader,
                   retry=args.retry, effort=args.effort, max_output=args.max_output)
    size = len(plan["trials"])
    if args.command == "prepare":
        print(size, "anonymous papers. Keep plan.json private.")
        return 0
    print(size, "trials,", size * (1 + args.retry), "maximum answer attempts. Tool turns may add usage.", flush=True)
    return dispatch(args.out, args.jobs)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RuntimeError,
            RecursionError, subprocess.SubprocessError) as error:
        sys.exit(f"R25: {error}")
