"""Blind local model comparison. Only run and resume can send model requests."""
import argparse
from datetime import datetime
import os
from pathlib import Path
import secrets
import subprocess
import sys

import campaign29 as campaign
import materials29 as m
from adapter28 import catalog, select
from materials28 import revision
from r28 import routes
from records23 import dispatch_lock


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("routes", help="check all 144 page selections offline")
    listing = commands.add_parser("list", help="discover model IDs without inference")
    listing.add_argument("--host", default="ollama", choices=("ollama", "codex"))
    for name in ("score", "pack", "progress"):
        action = commands.add_parser(name, help="offline, never dispatch")
        action.add_argument("out", type=Path)
        if name != "progress":
            action.add_argument("--expect-root")
    for name in ("budget", "run", "resume"):
        action = commands.add_parser(name)
        action.add_argument("--host", default="ollama", choices=("ollama", "codex", "command"))
        action.add_argument("--program", type=Path, help="trusted command adapter")
        if name == "resume":
            action.add_argument("out", type=Path)
            continue
        if name == "run":
            action.add_argument("--out", type=Path, help="new directory, default ~/r29-<timestamp>")
        else:
            action.add_argument("--offline", action="store_true", help="per-model count without a host")
        models = action.add_mutually_exclusive_group()
        models.add_argument("--all", action="store_true", help="all visible models (default only for Ollama)")
        models.add_argument("--models", nargs="+")
        action.add_argument("--profile", choices=tuple(m.PROFILES), default="quick")
        action.add_argument("--reader", choices=("local", "tool"), default="local")
        action.add_argument("--no-tools", action="store_true", help="exclude native tool studies")
        action.add_argument("--rounds", type=int, default=1, help="rounds per core, main or impact task")
        action.add_argument("--focus-rounds", type=int, default=4)
        action.add_argument("--effort", help="common Codex reasoning setting")
        action.add_argument("--max-output", type=int, default=2048, help="Ollama output limit per attempt")
    return parser.parse_args(argv)


def selection(args):
    if args.program and not os.access(args.program, os.X_OK):
        raise ValueError("--program must be executable")
    if args.host == "ollama" and not args.models:
        args.all = True
    if not args.models and not args.all:
        raise ValueError("specify model IDs with --models or select a native catalog with --all")
    return select(args)


def configure(args):
    if args.rounds < 1 or args.focus_rounds < 1:
        raise ValueError("rounds must be positive")
    if getattr(args, "offline", False):
        models, env = args.models or ["offline"], {}
    else:
        models, env = selection(args)
    common = dict(host=args.host, models=models, environment=env, revision=revision(),
                  max_output=args.max_output, effort=args.effort)
    return dict(common=common, seed=secrets.token_hex(8), profile=args.profile,
                rounds=args.rounds, focus_rounds=args.focus_rounds, reader=args.reader,
                tools=not args.no_tools and args.host != "command", all=args.all)


def resume(args):
    index = campaign.index_for(args.out)
    run = index["run"]
    cfg = run["common"]
    if cfg["host"] != args.host:
        raise ValueError("resume only on the original host")
    args.models, args.effort = cfg["models"], cfg["effort"]
    args.all = args.host == "codex" and run["all"]
    models, env = selection(args)
    if set(models) != set(cfg["models"]) or env != cfg["environment"]:
        raise ValueError("models, weights, adapter or host changed")
    # Verify every existing receipt and plan before any new inference.
    campaign.progress(args.out)
    return index


def main(argv=None):
    args = arguments(argv)
    if args.command == "routes":
        return routes()
    if args.command == "list":
        print(*catalog(args.host)[1], sep="\n")
        return 0
    if args.command == "progress":
        campaign.progress(args.out)
        return 0
    if args.command in ("score", "pack"):
        index = campaign.index_for(args.out)
        batches = campaign.collect(args.out, index, expected=args.expect_root)
        status = campaign.report(args.out, batches)
        if args.command == "pack":
            campaign.pack(args.out, batches)
        return status
    if args.command in ("budget", "run"):
        run = configure(args)
        m.budget(run, per_model_only=getattr(args, "offline", False) and not args.models)
        if args.command == "budget":
            return 0
        if args.out is None:
            args.out = Path.home() / datetime.now().strftime("r29-%Y%m%d-%H%M%S")
        print("Private output:", args.out, flush=True)
        index = campaign.create(args.out, run)
    with dispatch_lock(args.out):
        if args.command == "resume":
            index = resume(args)
        batches = campaign.collect(args.out, index, dispatch=True)
        return campaign.report(args.out, batches)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RuntimeError,
            RecursionError, subprocess.SubprocessError) as error:
        sys.exit(f"R29: {error}")
