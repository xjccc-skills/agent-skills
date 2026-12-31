"""Offline preparation and scoring. Only run and resume issue model requests."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
import secrets
from pathlib import Path
import subprocess
import sys
from threading import Event

from materials28 import ROOT, ARMS, SUITES, IMPACT, PROBES, build, revision, prepare, verify
from records23 import check_seal, dispatch_lock, unknown
from report28 import deliver
from receipts26 import Replay
from trials28 import trial
from r24 import pack
from r26 import preview
from adapter28 import catalog, record, select


def replay(out, plan, book, papers):
    reader = Replay(out, plan, book)
    rows = []
    for row in plan["trials"]:
        key = row["id"]
        if row["reuse_of"]:
            if key in reader.issued:
                raise ValueError("reused material has its own dispatch")
            continue
        result = trial(book, row, papers[key], reader.read)
        # A first dispatch marker covers the whole trial. A missing earned retry
        # may have reached the host, but there is no independent retry marker.
        result["unissued"] = int(not reader.manual and key not in reader.issued)
        result["first_unknown"] = int(key in reader.issued and not result["first_sent"])
        result["retry_unknown"] = int(bool(result["retry_reason"]) and not result["retry_sent"])
        if result["first_unknown"] and result["read_state"] == "unissued":
            result["read_state"] = "unverified"
        rows.append(result)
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


def progress(out):
    """Recheck receipts before resuming. Never infer that a lost response was free."""
    plan, book, papers = verify(out)
    if (out / "manifest.json").exists():
        check_seal(out, plan)
    rows = replay(out, plan, book, papers)
    for model in plan["config"]["models"]:
        group = [r for r in rows if r["model"] == model]
        unissued = sum(r["unissued"] for r in group)
        issued = 0 if plan["config"]["host"] == "manual" else len(group) - unissued
        print(model, "unique", len(group), "issued", issued, "unissued", unissued,
              "first unknown", sum(r["first_unknown"] for r in group),
              "retry unknown", sum(r["retry_unknown"] for r in group),
              "first receipts", sum(r["first_sent"] for r in group),
              "retry receipts", sum(r["retry_sent"] for r in group), "missing results",
              sum(r["status"] == "missing" for r in group), "host errors",
              sum(r["status"] == "error" for r in group))
    return 0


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
                    if row["model"] != model or row["reuse_of"]:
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
    args.all = args.host == "codex" and cfg["environment"].get("selection") == "all"
    args.effort = cfg["effort"]
    names, environment = select(args)
    if set(names) != set(cfg["models"]) or environment != cfg["environment"]:
        raise ValueError("host, catalog, local weights or adapter changed")
    return dispatch(args.out, args.jobs, resume=True)


def routes():
    """Audit visible-text rules separately from model requests and tool capability."""
    from routing28 import select
    passed = 0
    for key, (text, target) in PROBES.items():
        choice = select(text)
        ok = set(choice.pages) == set(target)
        passed += ok
        print(key, choice.level, choice.entries, choice.pages, choice.optional, "ok" if ok else ("expected", target))
    print("exact", passed, "/", len(PROBES))
    return int(passed != len(PROBES))


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("routes", help="audit the page router offline")
    listing = commands.add_parser("list", help="list visible model identifiers without inference")
    listing.add_argument("--host", choices=("codex", "ollama"), required=True)
    manual = commands.add_parser("prepare", help="anonymous local papers, no inference")
    run = commands.add_parser("run", help="new automated batch, may consume quota")
    again = commands.add_parser("resume", help="issue only previously unissued papers")
    for action in (manual, run, again):
        action.add_argument("--out", type=Path, required=True)
    budget = commands.add_parser("budget", help="preview requests and materials without inference")
    for action in (manual, run, budget):
        action.add_argument("--guarded", action="store_true", help="probe with visible-text menu filtering")
        action.add_argument("--study", choices=tuple(ARMS), default="main")
        choices = action.add_mutually_exclusive_group()
        choices.add_argument("--suite", choices=tuple(SUITES))
        choices.add_argument("--tasks", choices=[*SUITES["all"], *PROBES], nargs="+")
        loading = action.add_mutually_exclusive_group()
        loading.add_argument("--both", action="store_const", const="both", dest="mode")
        loading.add_argument("--on-demand", action="store_const", const="demand", dest="mode")
        action.set_defaults(mode="fixed")
        policy = action.add_mutually_exclusive_group()
        policy.add_argument("--quick", action="store_true", help="reuse identical inputs within a pair")
        policy.add_argument("--strict", action="store_false", dest="quick", help="issue all papers (default)")
        action.set_defaults(quick=False)
        action.add_argument("--repeats", type=int, default=1)
    manual.add_argument("--models", nargs="+", default=["m01"])
    for action in (run, again, budget):
        action.add_argument("--host", choices=("codex", "ollama", "command"), required=True)
        action.add_argument("--program", type=Path, help="trusted executable for the command host")
        action.add_argument("--jobs", type=int, default=1, help="concurrent models, serial within one model")
    for action in (run, budget):
        models = action.add_mutually_exclusive_group(required=True)
        models.add_argument("--models", nargs="+")
        models.add_argument("--all", action="store_true", help="use all listed entries, including aliases")
        action.add_argument("--effort", help="common Codex reasoning setting")
        action.add_argument("--max-output", type=int, default=2048, help="Ollama generation budget per attempt")
        action.add_argument("--reader", choices=("local", "tool"),
                         help="local routes the visible request, tool allows a same-session read_guides call")
        action.add_argument("--retry", action="store_true", help="one extra attempt on invalid format or public failure")
    status = commands.add_parser("progress", help="verify per-model checkpoints without sending or sealing")
    status.add_argument("out", type=Path)
    for name in ("score", "pack"):
        offline = commands.add_parser(name, help="verify and regrade, no inference")
        offline.add_argument("out", type=Path)
        offline.add_argument("--expect-root", help="previously retained record root")
    return parser, parser.parse_args(argv)


def main(argv=None):
    parser, args = arguments(argv)
    if args.command == "routes":
        return routes()
    if args.command == "progress":
        return progress(args.out)
    if args.command == "list":
        print(*catalog(args.host)[1], sep="\n")
        return 0
    if args.command in ("score", "pack"):
        return score(args.out, args.expect_root, archive=args.command == "pack")
    if args.command != "prepare":
        if args.jobs <= 0 or args.program and not os.access(args.program, os.X_OK):
            parser.error("positive --jobs and executable --program required")
        if args.command == "resume":
            return resume(args)
    if args.command != "budget" and (args.out.resolve().is_relative_to(ROOT) or args.out.exists()):
        parser.error("use a new batch path outside the repository")
    if args.guarded and args.study != "probe":
        parser.error("--guarded requires --study probe")
    if args.study == "impact" and args.suite:
        parser.error("use --study impact alone or specify --tasks for a custom subset")
    if args.quick and args.mode != "both":
        parser.error("--quick requires --both")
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
            args.reader = "tool" if args.study == "probe" else "local"
        if args.reader == "tool" and (args.host == "command" or args.mode == "fixed"):
            parser.error("tool requires --both or --on-demand with codex or ollama")
        names, environment = select(args)
    config = dict(models=names, quick=args.quick, guarded=args.guarded, environment=environment, tasks=tasks, study=args.study,
                   repeats=args.repeats, mode=args.mode, host=args.host, reader=args.reader,
                   retry=args.retry, effort=args.effort, max_output=args.max_output)
    if args.command == "budget":
        plan, _, _ = build(dict(config, seed=secrets.token_hex(8), revision=revision()))
    else:
        plan = prepare(args.out, **config)
    size = preview(plan)
    if args.command == "budget":
        return 0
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
        sys.exit(f"R28: {error}")
