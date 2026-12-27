"""Portable R23 blind trials. Only run and resume can request generations."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
from threading import Event
from zipfile import ZIP_DEFLATED, ZipFile

import bootstrap23
from materials23 import ROOT, SUITES, prepare, verify
from records23 import Replay, check_seal, dispatch_lock, record, unknown
from report23 import compare, deliver
from trials23 import trial
import hosts
from r20 import select


def replay(out, plan, docs, papers):
    reader = Replay(out, plan)
    results = [trial(docs, row, papers[row["task"] + row["arm"]], reader.read) for row in plan["trials"]]
    reader.done()
    return results


def score(out, expected=None, *, finish=False, pack=False):
    plan, docs, papers = verify(out)
    manual = plan["config"]["host"] == "manual"
    if (not finish and not manual) or (out / "manifest.json").exists():
        check_seal(out, plan, expected)
    rows = replay(out, plan, docs, papers)
    if manual and not (out / "manifest.json").exists() and any(r["status"] == "missing" for r in rows):
        raise ValueError("fill all manual answers before sealing; submit an empty file for a blank answer")
    sealed = check_seal(out, plan, expected, finish=finish or manual)
    deliver(out, plan, rows, sealed["root"])
    print("Record root:", sealed["root"], flush=True)
    if pack:
        output = out.with_name(out.name + ".zip")
        names = ["manifest.json", "REPORT.md", "summary.csv", "components.csv",
                 "paired.csv", "breakdown.csv", "totals.csv"]
        if plan["study"] != "fixed":
            names.append("selection.csv")
        with ZipFile(output, "x", ZIP_DEFLATED) as archive:
            for folder in ("papers", "issued", "receipts", "answers"):
                archive.write(out / folder, folder + "/")
            for name in sorted([*sealed["files"], *names]):
                archive.write(out / name, name)
        print("Private local archive:", output)
    return int(any(r["status"] != "ok" for r in rows))


def dispatch(out, plan, docs, papers, jobs):
    with dispatch_lock(out):
        return run_locked(out, plan, docs, papers, jobs)


def run_locked(out, plan, docs, papers, jobs):
    stopped = Event()

    def ask(row, phase, paper):
        if stopped.is_set():
            return unknown("missing")
        return record(out, plan, row, phase, paper)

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
                print(model, row["task"], row["id"], flush=True)
                trial(docs, row, papers[row["task"] + row["arm"]], ask)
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
    out = args.out
    plan, docs, papers = verify(out)
    cfg = plan["config"]
    if cfg["host"] != args.host or not (out / "issued").is_dir():
        raise ValueError("use the original automated host")
    if (out / "manifest.json").exists():
        raise ValueError("already sealed; use score")
    args.models = cfg["models"]
    args.all = args.host == "codex" and "digests" in cfg["environment"]
    models, environment = select(args)
    if set(models) != set(cfg["models"]) or environment != cfg["environment"]:
        raise ValueError("host, models or adapter changed")
    with dispatch_lock(out):
        replay(out, plan, docs, papers)
        return run_locked(out, plan, docs, papers, args.jobs)


def compare_runs(fixed, dynamic):
    batches, roots, settings = [], [], []
    for path, mode in ((fixed, "fixed"), (dynamic, "dynamic")):
        plan, docs, papers = verify(path)
        if plan["study"] != mode:
            raise ValueError(f"expected {mode} batch")
        settings.append({k: v for k, v in plan["config"].items() if k not in ("seed", "dynamic")})
        roots.append(check_seal(path, plan)["root"])
        batches.append(replay(path, plan, docs, papers))
    if settings[0] != settings[1]:
        raise ValueError("use identical tasks, models, host and budgets")
    compare(dynamic, *batches, settings[0], roots)
    print("Comparison:", dynamic / "COMPARISON.md")
    return 0


def start(args, tasks):
    names, environment = select(args)
    batches = [(args.out, args.select_pages)]
    if args.both:
        if args.out.resolve().is_relative_to(ROOT):
            raise ValueError("choose a new directory outside the checkout")
        args.out.mkdir(parents=True)
        batches = [(args.out / "fixed", False), (args.out / "dynamic", True)]

    # Freeze both assignments against one catalog before sending any requests.
    count = limit = 0
    for path, dynamic in batches:
        plan = prepare(path, names, tasks, args.repeats, args.host, args.retry, args.effort,
                       environment, dynamic, args.max_output or 2048)
        size = len(plan["trials"])
        count += size
        limit += size * (1 + args.retry) + (size // 3 * 2 if dynamic else 0)
    print(count, "trials,", limit, "maximum calls", flush=True)

    status = 0
    for path, _ in batches:
        print("Batch:", path, flush=True)
        status |= dispatch(path, *verify(path), args.jobs)
    if args.both:
        compare_runs(args.out / "fixed", args.out / "dynamic")
    return status


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    listing = modes.add_parser("list", help="discover models without inference")
    listing.add_argument("--host", choices=("codex", "ollama"), required=True)
    manual = modes.add_parser("prepare", help="manual, single-stage anonymous papers")
    auto = modes.add_parser("run", help="start a new local batch, may consume quota")
    again = modes.add_parser("resume", help="dispatch only never-issued trials")
    for mode in (auto, manual, again):
        mode.add_argument("--out", type=Path, required=True)
    for mode in (auto, manual):
        selection = mode.add_mutually_exclusive_group()
        selection.add_argument("--suite", choices=tuple(SUITES), default="pilot")
        selection.add_argument("--tasks", nargs="+", choices=SUITES["full"])
        mode.add_argument("--repeats", type=int, default=1)
    for mode in (auto, again):
        mode.add_argument("--host", choices=("codex", "ollama", "command"), required=True)
        mode.add_argument("--program", type=Path, help="trusted executable reading one prompt on stdin")
        mode.add_argument("--jobs", type=int, default=1, help="parallel models, serial within each model")
    manual.add_argument("--models", nargs="+", default=["m01"])
    models = auto.add_mutually_exclusive_group(required=True)
    models.add_argument("--all", action="store_true")
    models.add_argument("--models", nargs="+")
    auto.add_argument("--effort", help="common Codex reasoning setting")
    auto.add_argument("--max-output", type=int, help="Ollama generation limit for the entire batch")
    auto.add_argument("--retry", action="store_true", help="one retry on invalid format or public failure")
    loading = auto.add_mutually_exclusive_group()
    loading.add_argument("--select-pages", action="store_true", help="B/C select pages before solving")
    loading.add_argument("--both", action="store_true", help="run fixed then dynamic and compare sealed batches")
    for name in ("score", "pack"):
        offline = modes.add_parser(name, help="offline regrade" if name == "score" else "regrade and zip local evidence")
        offline.add_argument("out", type=Path)
        offline.add_argument("--expect-root", help="previously retained record root")
    cross = modes.add_parser("compare", help="offline compare two sealed fixed and dynamic batches")
    cross.add_argument("fixed", type=Path)
    cross.add_argument("dynamic", type=Path)
    args = parser.parse_args(argv)
    if args.mode == "compare":
        return compare_runs(args.fixed, args.dynamic)
    if args.mode == "list":
        print(*hosts.catalog(args.host)[1], sep="\n")
        return 0
    if args.mode in ("score", "pack"):
        return score(args.out, args.expect_root, pack=args.mode == "pack")
    if args.mode != "resume":
        tasks = args.tasks or SUITES[args.suite]
    if args.mode == "prepare":
        plan = prepare(args.out, args.models, tasks, args.repeats)
        print(len(plan["trials"]), "papers. Send one per new chat. Keep plan.json private.")
        return 0
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    if args.program and not os.access(args.program, os.X_OK):
        parser.error("--program must be executable")
    if args.mode == "resume":
        return resume(args)
    if args.suite == "routing" and (args.retry or args.select_pages or args.both):
        parser.error("routing is selection only")
    if args.effort and args.host != "codex":
        parser.error("--effort is only for codex")
    if args.max_output is not None and (args.host != "ollama" or not 1 <= args.max_output < 16384):
        parser.error("--max-output must be 1..16383 for ollama")
    return start(args, tasks)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RuntimeError,
            RecursionError, subprocess.SubprocessError) as error:
        sys.exit(f"R23: {error}")
