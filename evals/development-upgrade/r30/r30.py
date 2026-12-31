"""Official Codex blind trials. Only run and resume can send model requests."""
import argparse
from datetime import datetime
from pathlib import Path
import secrets
import subprocess
import sys

import campaign30 as campaign
import materials30 as m
import adapter30
from report30 import report
from materials28 import revision
from routing30 import routes
from records23 import dispatch_lock


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("routes", help="check all 144 page selections offline")
    listing = commands.add_parser("list", help="discover model IDs without inference")
    listing.add_argument("--host", default="codex", choices=("ollama", "codex"))
    for name in ("score", "pack", "progress"):
        action = commands.add_parser(name, help="offline, never dispatch")
        action.add_argument("out", type=Path)
        if name != "progress":
            action.add_argument("--expect-root", required=True)
    for name in ("budget", "run", "resume"):
        action = commands.add_parser(name)
        if name == "resume":
            action.add_argument("out", type=Path)
            continue
        action.add_argument("--host", default="codex", choices=("ollama", "codex"))
        if name == "run":
            action.add_argument("--out", type=Path, help="new directory, default ~/r30-<timestamp>")
        else:
            action.add_argument("--offline", action="store_true", help="per-model count without a host")
        models = action.add_mutually_exclusive_group(required=name == "run")
        models.add_argument("--all", action="store_true", help="all visible candidates")
        models.add_argument("--models", nargs="+")
        action.add_argument("--profile", choices=tuple(m.PROFILES), default="pilot")
        action.add_argument("--reader", choices=("local", "tool"), default="local")
        action.add_argument("--retry", action="store_true", help="one optional public-feedback retry")
        action.add_argument("--rounds", type=int, default=1, help="rounds per core, main or impact task")
        action.add_argument("--effort", help="common Codex reasoning setting")
        action.add_argument("--max-output", type=int, default=2048, help="Ollama output limit per attempt")
    return parser.parse_args(argv)


def configure(args):
    run = dict(seed=secrets.token_hex(8), profile=args.profile, rounds=args.rounds,
               reader=args.reader, retry=args.retry)
    if args.rounds < 1 or (args.profile in ("check", "format", "transfer", "read", "controls") and args.retry):
        raise ValueError("positive rounds required, no retries for this profile")
    if args.profile == "check" and args.rounds != 1:
        raise ValueError("check runs once")
    if getattr(args, "offline", False):
        models, env = args.models or ["offline"], {}
    else:
        if args.models is None:
            args.all = True
        models, env = adapter30.select(args, m.needs_tools(run))
    run["common"] = dict(host=args.host, models=models, environment=env, revision=revision(),
                         max_output=args.max_output, effort=args.effort)
    return run


def resume(args):
    index = campaign.index_for(args.out)
    campaign.progress(args.out)
    cfg = index["run"]["common"]
    if cfg["host"] == "codex":
        version, models = adapter30.catalog("codex", cfg["models"])
        env = cfg["environment"]
        if version != env["version"] or models != env["selected"]:
            raise ValueError("Codex catalog or version changed")
    return index


def main(argv=None):
    args = arguments(argv)
    if args.command == "routes":
        return routes()
    if args.command == "list":
        version, models = adapter30.catalog(args.host)
        print(version, "candidates only. Test access with --profile check.")
        for name, info in models.items():
            print(name, *info.get("efforts", []))
        return 0
    if args.command == "progress":
        campaign.progress(args.out)
        return 0
    if args.command in ("score", "pack"):
        index = campaign.index_for(args.out)
        batches = campaign.collect(args.out, index, expected=args.expect_root)
        status = report(args.out, batches)
        if args.command == "pack":
            campaign.pack(args.out, batches)
        return status
    if args.command in ("budget", "run"):
        run = configure(args)
        first, attempts = m.budget(run)
        if not (getattr(args, "offline", False) and not args.models):
            names = run["common"]["models"]
            print(args.host, *names)
            print("Total:", first * len(names), "first,", attempts * len(names),
                  "max attempts. Native tool turns may consume additional quota.", flush=True)
        if args.command == "budget":
            return 0
        if args.out is None:
            args.out = Path.home() / datetime.now().strftime("r30-%Y%m%d-%H%M%S")
        print("Private output:", args.out, flush=True)
        if len(names) > 1:
            from matrix30 import dispatch
            return dispatch(args.out, run)
        index = campaign.create(args.out, run)
    with dispatch_lock(args.out):
        if args.command == "resume":
            index = resume(args)
        batches = campaign.collect(args.out, index, dispatch=True)
        return report(args.out, batches)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError, AttributeError, RuntimeError,
            RecursionError, subprocess.SubprocessError) as error:
        sys.exit(f"R30: {error}")
